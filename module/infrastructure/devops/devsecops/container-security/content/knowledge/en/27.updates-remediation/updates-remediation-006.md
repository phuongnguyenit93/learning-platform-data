# Rollback and the Risk of Reverting to Vulnerable Images

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security from build, SBOMs, registries, and vulnerability scanning to Kubernetes, runtime monitoring, least privilege, and incident response.  
> **Chapter:** Updates and Remediation.  
> **Topic:** Evaluating **rollbacks when a patch or new image causes an outage** while the previous version carries a CVE, dangerous configuration, or supply-chain flaw; choosing recovery paths that restore service without silently restoring an insecure state.  
> **Practice scope:** Kubernetes Linux, container images/OCI, CI/CD, registries, GitOps, and workload controllers. Examples use `registry.example.invalid`, hypothetical namespace `rollback-lab`, CVE `CVE-20XX-DEMO`, and digests like `sha256:<64-real-hex>`—all placeholders. Act only in authorized learning environments; production actions default to **read-only**, and mutating commands are illustrative examples requiring approval.

## 1. Opening scenario: restoring 200 OK while reopening a CVE

Payment application `payments-api` runs image A. A new advisory reveals a high-rated vulnerability in image A's TLS library. Developers update the dependency, build image B, generate an SBOM, scan, and sign image B. Deployment begins a rolling update. After shifting 20% of traffic, requests to a partner bank fail because the TLS library update breaks compatibility with a legacy endpoint.

SRE considers running `kubectl rollout undo deployment/payments-api` to restore A. That decision **may fix the functional outage while restoring affected software**. Once A is redeployed, the security ticket is no longer "remediated," even though the rollback controller reports success.

Multiple issues collide simultaneously:

- The previous revision is vulnerable A; the new revision B is patched yet functionally broken.
- A may still reside in the registry for rollback, yet retention does not mean A is approved to return.
- An image signature policy might accept A because A's signature is valid; a signature does not prove an image remains safe under newer CVE intelligence.
- Autoscalers and StatefulSets/CronJobs may spawn workload A independently of the Deployment being modified.
- Some Pods on B still serve traffic while Pods on A start up; actual security state is **mixed**.
- If admission policy blocks returning to A, `rollout undo` may fail to create healthy Pods even after changing the Pod template.
- Database migrations in B may be incompatible with A; technical rollback can corrupt data.
- In some scenarios, isolating the failing endpoint, throttling traffic, using patched fallback C, or shipping **forward-fix B'** is safer than reverting to A.

**Core message:** Rollback is a deployment-version action, not a security certification. You must verify simultaneously **whether the service recovered** and **whether vulnerability exposure returned**.

## 2. Learning objectives

After this lesson, learners can:

1. Distinguish rolling back to an old revision, traffic rollback, config rollback, image rollback, data rollback, and forward-fix.
2. Identify exactly which image digest holds the CVE, which digest holds the patch, and which artifact Pods currently run.
3. Construct decision tables weighing rollback to a vulnerable build, rollback to an older patched build, forward-fix, halting release, and isolating features.
4. Read Kubernetes Deployment revisions, Pod templates, container statuses, GitOps commits, and registry image metadata without reading Secrets.
5. State the limits of `kubectl rollout undo`, `rollout history`, ReplicaSet revisions, and `rollout status`.
6. Explain why a Ready Pod, signed image, or green pipeline does not prove a CVE is resolved.
7. Distinguish image references using mutable tags, OCI index digests, and platform-specific manifest digests.
8. Set admission/RBAC/VEX/exception constraints for controlled emergency rollbacks.
9. Select mitigations reducing exploitability while forward-fixes are built.
10. Prepare safe rollbacks across database schemas, session state, API contracts, and StatefulSet data.
11. Audit all Deployments, Jobs, CronJobs, StatefulSets, DaemonSets, init/sidecars, and node pools in scope.
12. Establish monitoring, canaries, SLOs, and end-to-end evidence after any rollback.
13. Design tabletops and labs without deploying exploitable containers or disrupting production.
14. Issue GO, HOLD, BLOCK, MITIGATE, FORWARD_FIX, or ROLLBACK decisions with clear owners and expiries.
15. Assemble evidence packs preventing premature closure of remediation tickets when a vulnerable image returns.

## 3. Concepts: rollback is not always the same action

| Action | What changes? | Risk when old image is vulnerable |
|---|---|---|
| **Image rollback** | Pod template reverts from digest B to A | Directly restores affected bytes of A |
| **Revision rollback** | Controller reverts to prior Pod template | May also revert image, env, SA, probes, and `securityContext` |
| **Traffic rollback** | Routes requests back to blue/old backend | Image A may resume serving traffic even without Pod recreation |
| **Config rollback** | Restores ConfigMap/feature flag/values | May reopen an exploit path while the image stays B |
| **Data/schema rollback** | Returns database/storage to prior state | May lose data or break app image compatibility |
| **GitOps revert** | Reverts source-of-truth to prior commit | May pull image A back upon reconciliation |
| **Node pool rollback** | Reverts to older OS/kernel/container runtime | May restore host-level CVEs outside the app image |
| **Forward-fix** | Produces B' keeping the patch and fixing B's regression | Needs new build/scan/test/rollout; preserves security goal |
| **Isolation/mitigation** | Restricts exploit path, endpoint, or privileges | May degrade features and cannot be declared patched |

### 3.1. Defining builds A, B, C, and B'

In this lesson:

- **A:** functioning app version, confirmed or suspected to carry an impacting CVE.
- **B:** new patched image updating dependencies/base, yet suffering a functional regression.
- **C:** fallback build *distinct from A*, holding evidence of meeting patch/security policies and app compatibility.
- **B':** forward-fix evolved from B resolving the regression **without dropping the security patch**.

If C does not exist and B' is not ready, the decision may be **HOLD/ISOLATE** or a short-lived risk-accepted rollback under proper authority. Never label rollback "safe" by default.

### 3.2. Which endpoint counts as recovered?

Distinguish:

- **Availability restored:** endpoints/probes/SLOs function again.
- **Security restored:** zero active affected vulnerable artifacts remain in scope and policies pass.
- **Data integrity restored:** transactions/DB schemas/volumes remain uncorrupted and intact.
- **Release controlled:** exact commit/digest/signature, owner approval, and audit trail recorded.
- **Incident closed:** full evidence, risk acceptances or remediation, monitoring, and follow-up complete.

Restoring availability alone does not close a security finding.

## 4. Four decision axes: availability, exposure, data, and supply chain

Every rollback must be evaluated across four axes simultaneously:

1. **Availability:** 5xx rates, p95/p99 latency, throughput, dependency connections, and recovery time.
2. **Security exposure:** CVE affected range, exploitability, public reachability, privileges, data access, network controls, active exploitation.
3. **Data correctness:** migrations, transaction schemas, durable state, checkpoints, API backward compatibility, and idempotency.
4. **Artifact trust:** image digest, signed provenance, scanner freshness, SBOM, registry integrity, admission, and runtime `imageID`.

### 4.1. Illustrative risk matrix

| Option | Availability | CVE returns? | Data | Conditions to consider |
|---|---|---|---|---|
| Keep failing B | Poor | No (for patched CVE) | May drop transactions | Only briefly under tight SLO limits |
| Roll back to vulnerable A | May improve | **Yes** | Compatibility must be checked | Emergency acceptance + mitigations |
| Switch to patched, verified C | May improve | No (for evaluated finding) | Test compatibility | **Preferred when available** |
| Forward-fix B' | Achievable post-test | Keeps patch | Full testing | Preferred when C unavailable |
| Keep B, isolate failing endpoint | May reduce features | Keeps patch | Protect transactions | Acceptable partial degradation |
| Temporarily disable vulnerable service | Reduced/unavailable | Caps exposure | Operational plan needed | When exploit risk is unacceptable |

This is not an automated decision table. Every cell demands real evidence, approvers, and deadlines; in certain regulated environments, rolling back to A may be strictly forbidden.

### 4.2. "Can roll back" differs from "allowed to roll back"

Kubernetes may let you revert a revision even while organizational policy forbids image A due to CVEs, malware, revoked signers, or compliance violations. Policies should block dangerous requests with an audited exception path rather than leaving "undo" as a default emergency bypass.

## 5. Threat model: who does a returning vulnerable image harm?

Suppose image A contains an internet-facing data-decoding library with a memory safety bug:

- **Attacker capability:** send crafted requests to the affected endpoint/code path.
- **Workload privileges:** app runs non-root with dropped capabilities and seccomp, yet still holds read access to certain customer records.
- **Kubernetes exposure:** public Deployment or exposed route through an API gateway.
- **Credential access:** mounted ServiceAccount token/cloud identity or secret volumes; broader permissions widen blast radius.
- **Node impact:** subsequent container escape depends on kernel/runtime/host hardening; do not assume every app CVE grants host root.
- **Operational dependency:** rollbacks often occur under incident stress where approvals/logging risk being skipped.

### 5.1. Threat models must bind to digests, not generic tags

A CVE may affect a package in digest A yet not in digest C. `orders-api:stable` can shift across digests, so saying "roll back to stable" is insufficient to evaluate risk.

### 5.2. Never equate "critical CVE" with instant exploitability

Exploitation may require specific inputs, reachable code paths, authentication, user interaction, or configurations. Conversely, lacking reachability proof does not prove zero risk. Combine vendor advisories, scanners, SBOMs, exposure, and compensating controls weighted by confidence.

### 5.3. Privilege reduction does not replace patching

Non-root, seccomp, read-only rootfs, network policies, and short-lived tokens reduce impact, yet do not turn a vulnerable library into a patched one. When reverting to A, classify status as **vulnerable with mitigations**, never **remediated**.

## 6. Minimum evidence before deciding on a rollback

```yaml
# DATA FIXTURE — not a Kubernetes manifest.
rollback_review_id: RB-LAB-001
service: payments-api
environment: production
reason: patched_image_regression
current_release:
  image_digest: sha256:<B-image-digest>
  patch_evidence: SBOM-and-scan-for-B
  observed_error_rate: 12-percent
rollback_candidate:
  image_digest: sha256:<A-image-digest>
  known_finding: CVE-20XX-DEMO
  affected_package: libexample
  fixed_version: "2.0.2"
  observed_installed_version: "2.0.1"
security:
  internet_exposed: true
  exploit_status: unknown
  serviceaccount_scope: restricted
  mitigations: [restrict_affected_endpoint]
options: [safe_fallback_C, forward_fix_Bprime, isolation, risk_accepted_A]
decision: HOLD
owner: payments-platform
security_approver: security-review
expiry: "2027-01-01T00:00:00Z"
```

**All CVE names, digests, and metrics are synthetic**, not an evaluation of any production service.

### 6.1. Fields that must not be omitted

- Exact old/new/fallback digests, OCI platform index, and child manifests.
- CVE/advisory and affected/fixed versions per exact distro or language ecosystem.
- Does the app execute the vulnerable code path, and is it publicly exposed?
- Severity, exploit intelligence, and active compensating controls.
- Node/Pod workload scope, ServiceAccount privileges, and data classification.
- SLO/availability impact and rollback compatibility.
- Authorized approvers and exception expiry.
- Post-action validation/monitoring.
- Whether B'/C exists to replace A as quickly as possible.

## 7. Decision lifecycle: fixing regressions without restoring CVEs

```mermaid
flowchart TD
    F["Patched release B fails health/SLO"]
    Stop["Pause rollout + preserve evidence"]
    Q{"Approved patched fallback C exists?"}
    C["Canary C + verify digest/health"]
    P{"Can forward-fix B' within safe window?"}
    FP["Build/test/sign B' + canary"]
    M{"Can isolate failing or vulnerable path?"}
    I["Scoped mitigation / reduced service"]
    A{"Emergency return to vulnerable A allowed?"}
    Risk["Time-boxed approval, restrictions and live monitoring"]
    Block["HOLD/BLOCK: do not silently restore A"]
    Check["Verify runtime images + app SLO + CVE exposure"]
    F --> Stop --> Q
    Q -->|Yes| C --> Check
    Q -->|No| P
    P -->|Yes| FP --> Check
    P -->|No| M
    M -->|Yes| I --> Check
    M -->|No| A
    A -->|Yes, documented| Risk --> Check
    A -->|No| Block
```

### 7.1. Do not stall decisions waiting for 100% perfect data

In real incidents, time-to-decision matters. Use streamlined checklists, approved emergency runbooks, and available trusted data; mark unknowns explicitly as **UNKNOWN** with guardrails rather than guessing PASS.

### 7.2. "Fallback C exists" requires real evidence

C requires an exact digest, recent advisory scan, image provenance, compatibility tests, cold-pull availability, and passing admission policy. A stale `known-good` dashboard label is insufficient if new findings emerged against C since its last check.

## 8. Kubernetes Deployment: what does `rollout undo` actually do?

`kubectl rollout undo deployment/<name>` instructs the Deployment to revert its Pod template to an older revision (usually the immediate predecessor, or `--to-revision`). The controller then replaces Pods toward that template. It **does not** revert image bytes in the registry and does not roll back databases, independent ConfigMaps, or external traffic routing.

### 8.1. Revisions track Pod template history, not registry version history

Deployment revisions map to ReplicaSets and controller annotations, subject to `revisionHistoryLimit`/garbage collection. A retained revision describes only the template; the image digest may no longer be pullable after registry cleanup.

### 8.2. Read commands and controlled mutation

```bash
# Read-only; substitute namespace and workload name in an authorized environment.
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab describe deployment payments-api
kubectl -n rollback-lab get rs -l app=payments-api -o wide

# MUTATING COMMAND: illustrative; run ONLY in sandbox with approval.
# kubectl -n rollback-lab rollout undo deployment/payments-api --to-revision=2
```

Never copy an `undo` command into production merely because version B failed. First inspect which digest revision 2 references, its CVE state, admission policies, and data compatibility.

### 8.3. `rollout status` does not check security

`kubectl rollout status` reports controller rollout progress; it neither scans CVEs, verifies signers, knows whether A is vulnerable, nor inspects workloads/sidecars in other controllers.

### 8.4. `rollout undo` is not always safe

If the rollback candidate violates admission rules, vanished from the registry, lacks CPU capacity, or fails readiness, the rollout can stall halfway. If the database moved to an incompatible schema, app A may crash or read/corrupt data. Image selection cannot rely solely on controller history.

## 9. Explaining mixed states after rollback

### 9.1. Changing the Pod template does not swap all Pods instantaneously

As a Deployment shifts from B back to A, you may simultaneously observe:

- Older Pods on A scaled back up.
- Pods on B still serving during replacement.
- New Pods on A stuck Pending/`ImagePullBackOff`.
- Old ReplicaSets at `replicas=0` retained in history.
- Sidecars running different revisions or patch states.
- External canary/blue-green routes still pointing to B.

### 9.2. Security time windows

Record when the first Pod A **resumes serving traffic** and when the last Pod A **stops serving/running** after remediation. A finding may reopen even if one vulnerable replica ran for minutes; record duration and exposure context.

### 9.3. Exact sources of truth

- GitOps commit / deployment object: **desired state**.
- ReplicaSet/Pod template: **controller revision**.
- Pod `status.containerStatuses[*].imageID`: **actual runtime image identity** (CRI-dependent format).
- Service Endpoints/traffic metrics: **which backends actually receive requests**.
- Registry/SBOM/scanner: **artifact patch state**.

Combine all of them rather than trusting a single dashboard.

## 10. When must rollback to A be blocked?

Typical BLOCK/HOLD conditions:

1. Known exploited vulnerability with a reachable production path and no effective mitigation.
2. A contains malicious code/artifacts or its signature/provenance was revoked.
3. Registry cannot verify A's exact bytes (only mutable tag `old` exists).
4. Scanner report for A is empty/errored or fixed-version status is UNKNOWN.
5. A requires out-of-policy `privileged`/`hostPath`, Node IAM, or overly broad ServiceAccount permissions.
6. Database/schema/transaction state cannot roll back safely.
7. A is incompatible with current APIs/peer services and risks corruption.
8. A lacks support for a production architecture (amd64/arm64) or holds critical flaws on one platform.
9. A embeds exposed tokens/secrets in image layers that remain unrevoked.
10. Security owner/incident commander rejects the risk and no emergency exception path exists.
11. Observability is insufficient to confirm runtime images/traffic post-rollback.
12. No plan/owner/deadline exists to return to a patched build.

An exception is a **conditional decision**, not a blanket bypass. If risk exceeds organizational thresholds, keep the patched version in degraded mode, switch to C/B', or temporarily pause the service.
## 11. Immutable digests vs. mutable tags when reverting to older builds

### 11.1. Why aren't tags sufficient for rollback?

A tag like `payments-api:stable` might point to B today and A or C tomorrow. If a runbook says "roll back to `stable`," nobody can prove which bytes will run a month later. Even tags like `v1.7.2` can be mutable unless locked by registry policy.

### 11.2. OCI digests must be verified against the registry

Use `registry.example.invalid/payments/api@sha256:<valid-digest>` to bind deployment requests to a concrete artifact. A digest is the content address of a manifest/index, yet **is not itself a signature, CVE verdict, or risk approval**. Verify output identity, scan/SBOM/signature subjects, and registry authorization.

### 11.3. Multi-platform builds require child manifests

An OCI image index can include `linux/amd64` and `linux/arm64`, each with its own child digest. If `A-arm64` differs in vulnerability impact from `A-amd64`, an amd64 scan report cannot make rolling back A safe everywhere. Runtime `imageID` may return child digests, index digests, or CRI-specific formats; normalize before comparing.

### 11.4. Registry existence does not mean trustworthy

An image retained for rollback may be end-of-support, affected by newer CVEs, have a revoked signer, or fail current admission rules. Registry retention **supports technical recoverability**, not bypassing security policies.

### 11.5. Never delete A recklessly

Deleting digest A while Pods still run or forensics are needed breaks recovery, triggers cold-pull failures on new nodes, and destroys evidence. Instead, use release metadata/policies to **forbid deploying A** as needed, retaining artifacts with owners and safe post-expiry cleanup.

## 12. GitOps revert: rollbacks can recur after SRE already patched

In Argo CD/Flux or similar GitOps setups, Git revisions and rendered manifests serve as source-of-truth. If SRE edits a live Deployment to B' while Git still references A, reconciliation can revert it back to A later.

### 12.1. Safe GitOps rollback sequence

1. Identify current live revision, desired Git commit, and release owner.
2. Inspect whether the candidate commit alters images, `securityContext`, ServiceAccounts, Ingress, NetworkPolicies, or Secret references.
3. Render Helm/Kustomize for the exact target environment/namespace/cluster.
4. Verify all images/candidate digests, SBOMs/scans/signatures, and exceptions.
5. Run manifest security policy tests.
6. Review database migrations and backward compatibility.
7. Commit/approve rollback or forward-fix on the protected source branch.
8. Reconcile under monitoring; observe sync/health and traffic.
9. Read back actual Pod `imageID`s, old ReplicaSets, and policy states.
10. Record risk and reopen remediation if vulnerable A became active.

### 12.2. Do not revert "everything" if only one field failed

Reverting an entire commit can erase security hardening added alongside the fix: `allowPrivilegeEscalation: false`, `seccompProfile`, dropped capabilities, egress policies, or image signature annotations. Source rollbacks should not undo unrelated security improvements.

### 12.3. Helm release history and chart versions

`helm rollback` can restore prior release manifests/configs, not just images. Older chart versions may change PVC templates, hooks, RBAC, or admission labels. Render/diff manifests and run security gates beforehand; Kubernetes admission might block a subset of restored objects.

### 12.4. There is no single rollback button for distributed systems

Application images, gateways, database schemas, queue consumers, feature flags, and cloud IAM follow distinct lifecycles. Runbooks must define atomically controlled boundaries and coordination sequences; reverting image A does not revert all dependencies.

## 13. Revision history, edit permissions, and reproducibility

### 13.1. Revision numbers apply only to one controller

`--to-revision=2` on Deployment X does not match `revision=2` in cluster Y or a service's Helm release. Never hardcode revision numbers in shared runbooks; inspect runtime history for the exact workload/namespace.

### 13.2. `revisionHistoryLimit`

ReplicaSet history can be garbage-collected after successful rollouts per controller limits. Never treat `kubectl rollout history` as a permanent artifact/provenance store. Git, registries, CI release records, and evidence stores provide long-term auditability.

### 13.3. Inspecting full old Pod templates

An older revision may hold image A, env vars pointing to external secrets, initContainer images, `securityContext`, resource requests, and volumes differing from B. During rollback, diff the full template to avoid re-granting privileges or mounting sensitive paths.

### 13.4. Restoring historical manifests from Git still requires fresh verification

An old commit that passed scanning months ago may fail today after CVE database updates. Before promoting: re-scan the exact archived digest, verify current signer/provenance validity, evaluate against current admission policies, and test functional and architectural compatibility.

### 13.5. Required CI release record fields

`source_commit`, `builder_id`, `base_digest`, `image_digest`, `SBOM_subject`, `scanner_db_timestamp`, `signature_identity`, `test_ids`, `GitOps_revision`, `rollout_id`, `platform_children`, `expiry/status`. Never store tokens/passwords in evidence.

## 14. StatefulSet rollback: state and schemas are harder than Pod templates

StatefulSets involve ordered updates, partitions, PVCs, and quorum. Image A may have run against database schema v1 while image B migrated to v2. Reverting to image A may leave A unable to read v2 or corrupting writes.

### 14.1. Two mandatory questions

- **Binary compatibility:** Can A read/write database schema v2 accurately? Are APIs/clients backward/forward compatible?
- **Data rollback:** If data restoration is needed, are there verified backups/checkpoints, defined RPO/RTO, and transactional restore procedures?

### 14.2. Partitions and ordinals

StatefulSet update strategies can update only select ordinals, leaving A and B coexisting indefinitely. During rollback, inspect each Pod/ordinal, `currentRevision`/`updateRevision`, and actual `imageID`; never declare the cluster reverted or patched from one controller summary.

### 14.3. PVCs do not roll back with the image

Image rollback **does not** revert PersistentVolume contents. Certain migrations are irreversible (dropped columns, irreversible encryption changes). Without a verified rollback path, prefer forward-fix B' or reduced functionality over reverting to A.

### 14.4. Operator-managed stateful workloads

Database Operators manage custom resources with their own lifecycles; editing a StatefulSet live may be reverted by the Operator. Follow supported operator upgrade/rollback workflows, test in staging, and protect quorum.

## 15. CronJobs and Jobs: history can quietly respawn vulnerable images

### 15.1. CronJob templates do not change already-created Jobs

If a CronJob sits on revision A, rolling back/reverting can cause future scheduled Jobs to keep spawning A. Already-created Jobs from template A preserve their own PodSpec image. Patching Deployment B' does not make the CronJob safe.

### 15.2. Running Jobs risk data loss on forced rollback

Never delete a training/ETL/payment-reconciliation Job just to swap images without checkpoints, idempotency keys, transaction boundaries, and reprocessing plans. Use operational controls approved for that workload class.

### 15.3. Rollback candidates for batch images

Check data-processing library versions, schema compatibility, and fixed CVE states. If A holds a CVE yet batch Jobs process no untrusted input, risk may differ from an internet API—assess explicitly rather than assuming zero risk.

### 15.4. Evidence documentation

Record CronJob `spec.jobTemplate` digest, Job UIDs, active Pods, run windows, and actual runtime `imageID`s; if A remains scheduled post-rollback, the ticket stays OPEN/EXCEPTION_ACCEPTED.

## 16. DaemonSets and privileged components: wider blast radius than apps

CNI, CSI, logging, runtime monitoring, device plugins, and GPU Operators often run DaemonSets with elevated host/network/kernel access. Rolling back their images can reintroduce vulnerabilities into **node-wide security infrastructure** and disrupt multiple workloads.

### 16.1. Differences from app Deployments

- Requires platform owner and change approval separate from app teams.
- Driver/kernel/CRI mismatches can break rollbacks.
- Pod security exceptions must stay tightly scoped rather than relaxed across tenant namespaces.
- DaemonSet rollouts across nodes alter network/storage/device paths.
- Requires canary node pools, maintenance windows, health checks, and host telemetry.
- Reverting security agents can reopen detection blind spots.

### 16.2. Never allow app deployers to patch system namespaces

RBAC/admission must protect privileged DaemonSets. An attacker compromising an app's CI must not be able to run a cluster-wide `helm rollback` reverting the monitoring agent to a flawed build.

### 16.3. Node kernel/CRI CVEs cannot be fixed by app rollbacks

App image B' can be completely patched while the underlying node remains vulnerable. Reverting node/kernel images to handle driver regressions requires separate platform incident review and node runtime verification.

## 17. Traffic rollback differs from Pod image rollback

### 17.1. Blue-green

When B (green) and A (blue) run in parallel, a traffic rollback simply points Service/Ingress/Gateway back to blue. Kubernetes Pod images do not change, yet vulnerable A **resumes serving requests**, restoring exposure immediately.

### 17.2. Canary rollout

If 20% of traffic routes to B while 80% remains on A during canary, A's risk is not yet eliminated. Canaries validate functionality; they are not patch closure. Track when the last A backend leaves serving endpoints.

### 17.3. Traffic weight is not complete security isolation

A backend at `weight=0` may remain reachable via direct Pod IP, admin paths, internal services, health endpoints, or mTLS bypasses depending on setup. Before claiming "A is isolated," verify network paths and policy enforcement—not just load balancer weights.

### 17.4. Avoid false assurance from dashboards

Measure request rates per backend version and live endpoint/Pod UID mappings rather than overall success rates alone. If health looks green while A still handles traffic, security goals remain unmet.

## 18. Admission policy: signatures alone cannot stop CVEs from returning

Image A may have been validly signed at build time yet later disclose a severe vulnerability. Admission checks validating signatures/signers alone will not necessarily reject A after a new advisory.

### 18.1. Multiple conditions must pass together

- **Origin/integrity:** trusted signer, trust root, and provenance.
- **Fresh scan:** artifact digest and scanner DB/advisory window defined.
- **Risk gate:** zero unreviewed affected critical findings within scope.
- **Policy state:** A is absent from revoked/denylisted image digests.
- **Platform:** OCI index and child architectures verified.
- **Pod privileges:** does not restore out-of-policy `privileged`/`hostPath`/SA settings.
- **Exceptions:** if present, issuer/owner, subject digest, CVE, scope, and expiry verified.
- **Runtime:** admission PASS alone does not prove rollout completion.

### 18.2. Policy tests do not exploit CVEs

Use synthetic registry findings/fixtures referencing digest A to assert admission DENYs Pod template A, ALLOWs approved C/B', and HOLDs unknowns—without running real vulnerable images.

### 18.3. Understanding admission scope

Validating/mutating admission webhooks, imagePolicy controllers, and policy engines vary in coverage and availability. Some controllers spawn Pods indirectly; verify those pathways and bypass policies. A **fail-open** webhook during an outage can let image A slip through; evaluate `failurePolicy` alongside operational needs.

### 18.4. Auditing denials

When a rollback is denied, log policy ID, digest, CVE, user/SA, namespace, and approval path; never recommend disabling admission or granting `cluster-admin` as a workaround.

## 19. VEX, severity, and exceptions: never grant unbounded waivers

### 19.1. What is VEX?

VEX (Vulnerability Exploitability eXchange) communicates whether a product/artifact is affected by a vulnerability with verifiable technical justification. A `not_affected` VEX requires technical justification; it is not an arbitrary "ignore all CVEs" toggle.

### 19.2. A returning image A requires fresh point-in-time evaluation

At initial release, A may have appeared unaffected under available knowledge. Once a vendor confirms an exploit path, prior exemptions expire. Re-scan A with fresh intelligence, assess exposure/mitigations, and update approvals.

### 19.3. Short-lived risk acceptance record

```yaml
# ILLUSTRATIVE POLICY RECORD; do not apply to Kubernetes.
exception_id: RB-EXCEPTION-001
cve: CVE-20XX-DEMO
subject_digest: sha256:<exact-old-artifact>
namespace: payments-production
workload: payments-api
reason: critical_availability_regression
current_risk: confirmed_affected
allowed_duration_hours: 4
required_controls:
  - restrict_vulnerable_endpoint
  - short_lived_credentials
  - heightened_runtime_alerts
approvers: [incident_commander, security_risk_owner]
replacement_target: patched_release_Bprime
expires_at: "2026-12-14T18:00:00Z"
```

This is synthetic data, not an automatic Kubernetes bypass mechanism. Real exception engines must enforce expiry against trusted clocks, revoke cleanly by scope, and alert before expiration.

### 19.4. What if C has no known CVE yet a new scan flags one?

Vulnerability intelligence evolves over time; neither are old digests inherently vulnerable nor are "previously approved" images permanently safe. Base decisions on live advisories, package/fixed versions, and latest trust evidence.

## 20. RBAC, separation of duties, and emergency rollback authority

### 20.1. Rollback permission can become vulnerability-restoration permission

An actor permitted to `patch/update deployments`, modify GitOps/image releases, or `create pods` can reintroduce an old image unless admission guards against it. Restricting `get secrets` alone does not prevent an actor from launching a Pod referencing secrets in that namespace under certain conditions.

### 20.2. Separation of roles

| Role | Appropriate permissions | Should not hold by default |
|---|---|---|
| App developer | Fix/rollback PR proposals, testing | Patch production DaemonSets/Nodes |
| CI builder | Build & push staging artifacts | Registry admin / delete all releases |
| Security reviewer | CVE/SBOM/policy exception review | Full data-plane admin |
| Release controller | Deploy approved digests to workloads | Arbitrarily override admission/signatures |
| SRE on-call | Diagnose/roll out per approved runbooks | Permanent unrestricted `cluster-admin` |
| Incident commander | Coordinated emergency decisions | Single-person bypass across all controls |
| Auditor | Read evidence/release records | Pull raw secrets/model data |

### 20.3. Time-bound break-glass

If a severe outage forces emergency privileges, grant them JIT with MFA/identity, workload scope, ticket, TTL, audit logging, and post-incident review. Never put `kubectl --as=system:admin` into standard runbooks as a routine policy bypass.

### 20.4. Admission does not replace human reviewers

Policies check digests and exceptions, yet data compatibility, business harm, and exploit paths require human judgment when evidence is incomplete. Establish approval matrices before incidents so teams do not debate authority mid-outage.
## 21. Protecting services when safe rollback is impossible

If B breaks the service while A carries an unacceptable CVE, opt for temporary feature degradation instead of restoring A.

### 21.1. Restricting the exploit path

- Temporarily disable the vendor-identified vulnerable endpoint/feature via tested feature flags.
- Block untrusted inbound traffic at the API gateway, Ingress, or WAF per threat model.
- Restrict source networks, rate limits, auth rules, and suspicious payload patterns where appropriate.
- Narrow egress to downstream endpoints and secret access.
- Isolate sensitive-data workloads onto dedicated node/network tiers.
- Enable runtime detections for observable exploitation behavior without capturing raw secrets.
- Enter temporary degraded availability mode (read-only/partial service) to safeguard data.

### 21.2. Reject unverified compensating controls

NetworkPolicies or WAFs may fail to stop exploits arriving over trusted internal paths or encoded payloads. Every mitigation requires positive/negative testing, an owner, expiry, and documented residual risk. Never declare "patched" merely for adding a firewall rule.

### 21.3. Sequenced protection

Pause B's rollout if causing outages; isolate the failing path where possible; build B' or deploy patched C. If reverting to A is the sole viable path for an essential service, obtain emergency approval, enforce exposure limits, and lock in a replacement deadline **before** routing traffic back.

### 21.4. Never silence telemetry during rollback

Vulnerable build A needs stricter monitoring, not less. Verify node sensors, Kubernetes audit `pods/exec`, network egress anomalies, Secret access logs, and image changes. Alert immediately whenever any workload reverts to a denied digest.

## 22. Calculating exposure windows and "last Pod A serving traffic"

### 22.1. Three distinct timestamps

- **T0:** advisory/CVE disclosed or vulnerability introduced; not necessarily when exploitation began.
- **T1:** A is redeployed or traffic routes back to A.
- **T2:** last Pod A stops running and leaves reachability scope.

The new exposure window spans T1 to T2, while pre-T1 exposure is tracked separately. Metrics demand UTC timestamps and evidence of endpoint membership/Pod `imageID`s.

### 22.2. Counting Pods alone is insufficient

Ten completely isolated Pods on A carry different exposure from one public Pod on A. Even one Pod on A receiving 1% of traffic retains attack surface. Combine Pod UID/revision counts with traffic routes, network paths, and workload sensitivity.

### 22.3. Arithmetic example

Traffic switches back to A at 10:20 UTC. B' finishes replacing A at 11:05 UTC. Assuming zero alternate access paths, the restored exposure window is 45 minutes. However, if a Job in another namespace keeps running A until 14:30, remediation scope must include that Job.

### 22.4. Useful metrics

`active_vulnerable_pods`, `vulnerable_traffic_requests`, `rollback_exception_remaining_time`, `time_since_advisory`, `patch_to_runtime_lead_time`, and `unknown_image_ids`. These are **illustrative metric design names**, not built-in Kubernetes metrics.

## 23. Evidence when restoring A: more than a dashboard screenshot

### 23.1. Retain before rollback

- Change/incident ID, requester, approvers, timestamps.
- A/B/C/B' digests and current scanner/advisory states.
- GitOps commit, current controller revision, rendered PodSpec.
- Current Pod UIDs, actual `imageID`s, Nodes/architectures, and traffic backends.
- SLOs/error rates/latency and business impact of B.
- Migration/database state and revert/compatibility plan.
- Scanner DB timestamp and SBOM/provenance/signature subjects.
- VEX/exception justification, expiry, and owner if A is permitted.
- Monitoring coverage, audit/alert destinations, and escalation paths.

### 23.2. Retain after rollback

- New Pod UIDs/owners/revisions/`imageID`s and OCI index→child digest mappings.
- Active serving endpoints and last B/A switch timestamp.
- App SLOs, database integrity checks, and synthetic transactions.
- Policy admission/denial events and runtime alerts.
- Effective network/feature isolation controls.
- Remaining exception duration and target B'/C schedule.
- Report of remaining running vulnerable instances.

### 23.3. Never collect Secrets to prove `imageID`

`kubectl get pods -o json` and registry artifact metadata usually suffice for identity. Never run `kubectl exec ... env` or dump Secret volumes just to check image versions. Save sanitized evidence in access-controlled stores.

## 24. Runtime image verification: desired vs. actual

### 24.1. Read-only commands for authorized environments

```bash
kubectl config current-context
kubectl -n rollback-lab get deployments,replicasets,pods -o wide
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab get pods -l app=payments-api \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase,IMAGES:.spec.containers[*].image
```

If `rollback-lab` is unavailable or RBAC denies access, use offline JSON fixtures—never switch arbitrarily to production namespaces.

### 24.2. Inspecting actual `imageID`s

```bash
kubectl -n rollback-lab get pods -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

This summarizes output; real investigations require **joining by container name**, separating `initContainerStatuses` and `ephemeralContainerStatuses`, and checking Node OS/architecture. Never infer "patched" from a blank `imageID`.

### 24.3. OCI index vs. platform child

When a Pod template pins multi-arch index B, runtime `imageID` may report the amd64 or arm64 child manifest digest rather than the literal index digest. Map digests via verified registry manifests/indexes instead of demanding identical string literals.

### 24.4. `imageID` does not prove SLO health

A Pod may show the exact `imageID` of B' while crashing, receiving zero traffic, or failing filesystem migrations. Verify Ready/Available controllers, endpoints, logs/metrics, and business tests. Conversely, a Ready Pod on A must never be marked security PASS.

### 24.5. Runtime verification does not replace registry scanning

Container status identifies the artifact, not whether it holds vulnerabilities. Join with SBOMs/advisories/scanners/provenance by digest and timestamp.

## 25. Auditing all containers and controllers in scope

### 25.1. Container types

Inspect `spec.containers`, `spec.initContainers`, `spec.ephemeralContainers` (where present and permitted), corresponding container statuses, sidecars, and injected service-mesh proxies. Rolling back an app image `B → A` does not automatically revert sidecars, whereas reverting an entire Helm release might.

### 25.2. Controller types

- Deployment/ReplicaSet: revisions and desired/actual Pods.
- StatefulSet: ordinals, PVCs, partitions, `updateRevision`.
- CronJob/Job: future templates, active Jobs, historic Pods still running.
- DaemonSet: privileged node-level agents, per-node coverage.
- Standalone Pods: no controller to manage rollbacks.
- Operators/CRDs: custom reconciliation logic and workload image fields.
- GitOps/Helm: desired images and environment-specific overlays.
- Node OS/kernel/CRI: separate patch plane.

### 25.3. Multi-cluster/multi-region

A rollback in region A does not mean region B shares the same state. Risk acceptances must bind to exact region/cluster scopes and time windows rather than blanket "payments-api" approvals across environments.

### 25.4. Dormant workloads

A nightly CronJob still matters even if zero active Pods exist when the ticket closes. If its template still references A, the next run restores the CVE. Also check restart/scale-out/redeploy paths and disaster recovery manifests.

## 26. Node, kernel, and container runtime rollbacks

### 26.1. Two distinct image layers

App container images A/B carry user-space; node images/OSes carry the kernel and CRI. Rolling back app digests **does not patch** the node kernel; conversely, rolling back a node OS to fix a driver regression can reintroduce host vulnerabilities.

### 26.2. Node rollback is an infrastructure change

- Node pool provisioned image revisions.
- Kernel, containerd/CRI-O, kubelet, CNI, CSI, and eBPF sensor compatibility.
- GPU or specialized device drivers/firmware.
- Bootstrap configs, node IAM, and metadata service restrictions.
- Disk encryption, module signing, and attestation where present.
- Workload drain/PodDisruptionBudgets, stateful availability, and zone failovers.

### 26.3. Never roll back kernels via privileged app Pods

Application containers must never receive `privileged`, `hostPID`, or `hostPath` `/lib/modules` to self-modify drivers. Follow platform-approved node image/maintenance processes, canaries, and recovery workflows.

### 26.4. Host flaws can impact co-located app images together

If a kernel/node compromise threatens multiple workloads, risk assessment spans beyond one Deployment. When host integrity is suspect, rolling back app images never proves a node is clean; follow runbooks for forensics, credential revocation, and node reimaging/rotation.

## 27. Registry availability and artifact retention during rollback

### 27.1. A digest in template history might not be pullable

Image A/C may have vanished from the registry, been purged by retention policies, lost signatures during copying, missed mirror replication, or lacked an arm64 child manifest. Controller rollbacks will leave Pods stuck Pending/`ImagePullBackOff` even though the revision exists.

### 27.2. Test cold pulls on canary nodes

Never test only on nodes with warm caches. On an approved fresh sandbox node, test registry auth, TLS trust, target OCI digest, platform compatibility, and image startup. Never escalate IAM to registry-admin to solve pull failures.

### 27.3. Quarantine over reckless deletion

When A carries a CVE, retain the digest for forensics while blocking deployments via release/admission policies. Manage retention alongside rollback/incident/legal-hold needs; never delete artifacts needed for forensics or still used by running Pods.

### 27.4. Registry tag mutations are audit events

If tag `stable` shifts back to A without approval, it could indicate a release-process failure or an attack. Audit publisher identities, manifest mutations, GitOps changes, pipeline permissions, and admission decisions rather than blaming controller auto-regression blindly.

## 28. Compatibility: applications, APIs, databases, and message schemas

### 28.1. Expand–contract for databases

Expand–contract migrations let multiple app versions read/write compatible schemas during rollouts, yet not every migration is reversible. If B deleted or transformed data, old A may fail even when its Pod starts cleanly.

### 28.2. Message queues and event consumers

Rolling back a consumer from B to A can expose A to newer event schemas it cannot parse, causing retry storms, dead-letter spikes, or data loss. Enforce schema compatibility, idempotency, offset/checkpoint plans, and quiesce/rollback ordering.

### 28.3. Secret/credential formats

Image B may adopt workload identity or new token formats while A expects revoked static credentials. Never restore risky old secrets just to "keep A running." Separate functional rollbacks from credential lifecycles; test in staging with synthetic data.

### 28.4. TLS/crypto compatibility

When B fails because a newer crypto library rejects legacy ciphers/TLS configs, the better fix is updating partner configs or upstream dependencies rather than restoring vulnerable library A. Inspect vendor advisories and protocol negotiation without weakening TLS security indiscriminately.

### 28.5. Data consistency

If rolled-back A processed transactions under an incompatible schema, audit data integrity beyond HTTP 200 metrics. Incidents may require pausing writes, reconciling logs, and restoring from verified backups.

## 29. Limitations of `rollout pause` and `undo`

### 29.1. Pause halts progression; it does not patch artifacts

`kubectl rollout pause deployment/<name>` pauses further Deployment rollout updates until resumed per Kubernetes semantics; running Pods keep serving and may include A. It neither isolates traffic nor revokes credentials.

### 29.2. Undo can create a new revision

Undo modifies the current Pod template to match a previous template, often driving a new rollout with updated revision bookkeeping. Never imagine it as an atomic 1ms pointer swap.

### 29.3. Status and availability

`rollout status --timeout=...` succeeds once controller rollout conditions pass; it does not know A holds a CVE, traffic bypasses routes, or CronJobs still run A. Check security gates separately.

### 29.4. Never auto-undo on every error

If B throws brief errors from a transient downstream dependency rather than the release itself, reverting to A raises risk without fixing root cause. Inspect golden signals, correlated deploy markers, and canary baselines before deciding.

### 29.5. Illustrative read-only commands

```bash
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab rollout status deployment/payments-api --timeout=120s
kubectl -n rollback-lab get deployment payments-api \
  -o jsonpath='{.status.updatedReplicas}{"\t"}{.status.availableReplicas}{"\n"}'
```

`--timeout` can fail even during a healthy rollback due to capacity or slow image pulls; inspect events rather than blindly re-running undo.

## 30. Using security controls safely as compensating controls

| Control | What it can reduce | What it does not prove |
|---|---|---|
| NetworkPolicy | Restricts Pod ingress/egress when enforced by CNI | Does not patch code paths or block every internal path |
| RBAC | Limits API operations or exec/debug | Does not block exploits arriving over business APIs |
| Non-root/seccomp/capabilities | Limits post-compromise impact | Does not guarantee app memory safety |
| Read-only root FS | Limits file mutations on root layer | Does not fully block exfiltration/exec |
| Workload identity scope | Shrinks exposed data/permissions | Does not patch TLS libraries |
| WAF/API gateway | Can block known payloads/paths | Does not guarantee coverage of all exploit variants |
| Runtime monitoring | Detects behavior per rules/telemetry | Does not prevent all incidents |
| Admission signatures | Blocks unsigned/unknown origins | Signed A can still be vulnerable |
| Image CVE denylist | Stops new Pods using known-bad digests per policy | Does not terminate already-running Pods on A |
| Node isolation | Limits co-tenancy/blast radius | Does not make A CVE-free |

### 30.1. Align controls with the exploit path

If a CVE exploits an internet-facing API endpoint, network/WAF controls reduce risk. If attackers already hold API credentials or internal network paths, those same controls may fail. If the flaw is a kernel container escape, an app-level WAF does virtually nothing at the host layer.

### 30.2. Verify controls

Every mitigation needs an expected threat, exact config, tests (positive/negative as appropriate), owner, monitoring, and expiry. An unenforced NetworkPolicy is just YAML, not real exposure reduction.

### 30.3. Expiry and accountability

Timeboxed exceptions must fire alerts ahead of expiry, escalate if forward-fixes lag, and re-evaluate automatically whenever new vendor advisories or exploit intelligence emerge. Never keep vulnerable A running indefinitely simply because "we put a WAF in front."
## 31. Forward-fix B': keeping the patch while fixing the regression

**Forward-fix** keeps B's dependency/security patch while fixing the logic or config causing B to fail. It is typically preferred when A holds an exploited CVE or policy forbids rolling back vulnerable images.

### 31.1. Streamlined pipeline

1. Preserve B's source commit and scan/provenance evidence.
2. Reproduce B's regression in staging with synthetic data.
3. Diff A and B across security patches, configs, dependency APIs, and feature changes.
4. Fix the exact fault in B'—never blindly revert the patched dependency back to the vulnerable version.
5. Build from protected source with pinned approved base digests/lockfiles.
6. Generate an SBOM and diff before/after package versions; confirm the CVE fix remains intact.
7. Scan the exact final digest and per-platform variants; sign and attest.
8. Run unit/integration/contract/TLS/DB tests, load/smoke checks, and security tests.
9. Canary B', compare golden signals against A/B, and verify runtime digests.
10. Promote all traffic, retire A, and close exceptions with evidence.

### 31.2. Reverting a commit does not guarantee keeping the patch

If B's PR bundled a security update with a feature change, reverting the entire PR strips the patch. Use change isolation, governed feature flags, and minimal B' corrections paired with tests proving the fixed package stays present.

### 31.3. B' not ready yet does not mean default to A

While building B', you can keep B running with the failing feature disabled, shift traffic to C, or use graceful degradation. Decide by impact + exposure and approvals—not simply by "how many hours until B' finishes" without verification.

## 32. Safe fallback C: preparing before an outage hits

### 32.1. Why prepare C?

When B fixes a CVE yet breaks compatibility, reverting to A reopens the CVE. C is an already security- and functionally-verified build—typically a prior stable patched release or an alternate secure build.

### 32.2. Requirements for C

- Exact signed immutable digest, never merely `fallback-latest`.
- Fresh CVE scan/advisory review, SBOM components, and VEX/exception evidence.
- Variants covering every required production platform.
- Canary/staging verified API/DB/data schema compatibility with current state.
- Pullable across all regional registries and architectures.
- Passes admission policies without needing emergency bypasses.
- Runtime manifests/GitOps variants pre-reviewed without **silent production deployment**.
- Cold pulls and rollback readiness tested in staging.
- Expiry on "pre-approved" status forcing re-review when DBs/advisories update.

### 32.3. C can become unsafe when new advisories arrive

If a new CVE is disclosed in C, C stops being an automatically safe fallback. Re-scan C during incidents and record freshness; maintain fallback inventories just like production releases.

### 32.4. Evaluating C's risk posture

If C contains another lower-severity vulnerability, weigh scope/reachability and organizational policy rather than calling it zero-risk. Compare combined security impact and functional behavior, documenting any accepted findings.

## 33. Monitoring rollbacks using both app and security signals

### 33.1. Application signals

- HTTP/gRPC success/error rates and p50/p95/p99 latency.
- Startup/readiness/liveness failures, crash loops, and restart counts.
- DB connection errors, transaction integrity, and reconciliation lag.
- Queue backlogs, dead-letter counts, and duplicate processing.
- Auth failures, TLS negotiation errors, and downstream call failures.
- CPU/memory/ephemeral storage pressure and node capacity.
- Customer experience and business-critical operations.

### 33.2. Security signals

- Active Pods/`imageID`s running known affected digests.
- Newly created Pods using denylisted/revoked images.
- Changes to Deployment images, GitOps revisions, and Service backends.
- Unexpected `pods/exec`, ephemeral debug containers, or privilege escalations.
- Network destination/egress anomalies and sensitive data access.
- Admission policy denials and created/extended exceptions.
- Runtime detector health and dropped-event rates.
- Registry tag mutations or digest promotions outside protected CI.

### 33.3. Do not equate every alert with an attack

During rollbacks, startup scripts, probes, and data migrations can spike process/network events. Correlate against change windows/digests—yet never blanket-allowlist all events from A while A remains vulnerable.

### 33.4. Alerting on active exceptions

When A is granted a 4-hour exception, configure alerts at minimum for: 50% TTL elapsed with B' unready; imminent expiry; digest A appearing outside approved namespaces/clusters; A Pod counts scaling beyond plan; mitigations failing; or security telemetry going dark.

## 34. Acceptance canary for rollbacks: tests must include security negative controls

### 34.1. Positive functional tests

B'/C running in staging passes API contracts/TLS/databases, readiness, realistic synthetic transactions, concurrency baselines, and resource budgets. Even an approved rollback to A requires integrity verification—never HTTP 200 alone.

### 34.2. Negative security tests

- Unapproved digest A → DENIED outside exception scope.
- Exception for A scoped to namespace X → Pod in namespace Y DENIED.
- Expired exception → request DENIED (in offline policy tests).
- Signed, scanned, fixed-package B' → ALLOWED.
- Unsigned C or revoked signer → DENIED.
- Reverted Pod template restoring `privileged`/`hostPath` → DENIED.
- GitOps commit containing unpinned mutable tag → release gate FAIL.
- Sidecar still on vulnerable A → remediation closure HELD.

### 34.3. Limitations of dry-run

`kubectl apply --dry-run=server` checks schema/admission where policies/webhooks support dry-run, yet **creates no real Pods and executes no image pulls, readiness probes, traffic, or scanners**. Never treat dry-run PASS as proof a rollback completed.

### 34.4. Per-cohort testing

Where production runs amd64 + arm64 or managed serverless nodes, test across every key platform/behavior. An approved image index with an un-scanned arm64 child remains a coverage gap.

## 35. Data privacy, incident evidence, and chain of custody

### 35.1. Data you do not need to collect during rollbacks

Never capture raw Kubernetes Secret data, `/proc/*/environ`, private model weights, full DB dumps, customer payloads, or auth headers merely to prove `imageID`. Kubernetes metadata, CI artifact references, and signed scanner reports suffice for most identity checks.

### 35.2. Chain of custody

When a security incident involves A:

- Record incident ID and UTC timeline.
- Preserve GitOps history, API audits, and registry scan/provenance logs.
- Hash or store immutable references for evidence artifacts.
- Separate permissions: analyst read, scoped incident-owner write, audited access.
- Record who collected what, when, from which system, and under what retention policy.
- If forensic data contains PII/secrets, store it per data-classification controls.
- Ensure artifacts trace cleanly to exact image digests and Pod UIDs.
- Never upload unredacted logs to public tickets or chats.

### 35.3. Data touched by Pod A does not vanish when the Pod dies

Secrets may persist in object stores, PVCs, caches, databases, or logs. If rolled-back A is exploited, deleting the Pod is insufficient; assess access, revoke/rotate credentials, and investigate impact per incident runbook.

## 36. Supply-chain compromise differs from ordinary CVEs

### 36.1. When a signer or builder is suspected compromised

An image B' signed by a compromised CI identity may be no safer than A. Never simply "roll back to an older signed build" if trust roots/release pipelines lost integrity; determine which artifacts were built safely inside valid trust windows and verify independently.

### 36.2. Coordinated actions required

- Pause promotions/deployments from the compromised pipeline.
- Revoke short-lived credentials/keys and register a fresh trusted signing identity.
- Inventory affected images, signer subjects, provenance, and registry audits.
- Quarantine suspect artifacts and block new Pods from using suspect digests.
- Rebuild from trusted source/builders; verify dependencies and SBOMs.
- Roll out approved C/B' once ready; monitor actual Pod digests.
- If host integrity is suspect, isolate/reimage nodes as required.
- Never delete chain-of-custody artifacts prior to forensics.

### 36.3. Prior signatures do not settle everything

A signature proves digest/identity under policy at a past point in time; it does not prove the image lacks malware or CVEs, nor does it rule out a compromised build process. At rollback time, evaluate both vulnerabilities **and** supply-chain trust.

## 37. Policy-as-code: preventing silent reversion to CVE-laden digests

### 37.1. Illustrative policy intent

```yaml
# PSEUDOCODE: not a Kubernetes manifest or Kyverno/Gatekeeper/CEL schema.
rollback_security_policy:
  baseline:
    require_digest: true
    require_trusted_signature: true
    require_source_provenance: true
    require_current_scan: true
    block_known_exploited_affected_artifacts: true
    block_privileged_application_pods: true
  risk_exception:
    required_fields:
      - cve
      - exact_digest
      - namespace
      - workload
      - security_owner
      - incident_id
      - expires_at
      - compensating_controls
    allow_only_approved_scope: true
  continuous:
    alert_on_affected_digest_runtime: true
    alert_on_exception_expiry: true
    validate_all_platform_children: true
    monitor_deployment_gitsync_drift: true
```

This states policy requirements; do not apply directly. Enforce across CI, admission, registries, and runtime inventory tools suited to each layer's permissions and coverage.

### 37.2. Admission does not police already-running Pods

If image A is denylisted at 10:00, admission blocks new Pods yet does not terminate Pods on A started at 09:00. Combine runtime inventories, policy reports, and controlled rollout/scale-down under incident approval.

### 37.3. Never allowlist entire repositories

`repository=trusted` lets every tag/digest in that repo pass. Scope exceptions by exact digest/subject + CVE + namespace + expiry—never grant wildcards.

### 37.4. Test policy engine failure modes

When admission webhooks go down or `failurePolicy` is misconfigured, requests may either halt globally or slip through unvetted. Test high availability and degraded behavior; never disable policies during incidents.

## 38. Incident response if an unauthorized vulnerable rollback occurred

### 38.1. Signals

- New Pods/DaemonSets running denylisted digest A.
- API audit entries for `patch deployments` outside change windows.
- Registry tag mutations or GitOps reverts lacking approved PRs.
- Sudden surge of ingress connections to backend A.
- Expanded ServiceAccount/deployer permissions.
- Runtime alerts for unusual `exec`/egress around rollback time.
- New exceptions carrying wildcard scopes or unlimited expiries.

### 38.2. Investigation runbook

1. Open a security/change incident ID and assign lead ownership.
2. Verify source-of-truth commits, Kubernetes API audits, and release/promotion records.
3. Identify affected digests and Pods/Namespaces/Nodes/cohorts.
4. Preserve evidence; do not purge Registry/ReplicaSet logs hastily.
5. Block further unauthorized rollouts/reverts via GitOps/admission controls.
6. Assess threat/exposure/data access; revoke/rotate credentials if needed.
7. Remove vulnerable A from traffic or isolate services per business continuity plan.
8. Deploy approved C/B' and verify actual `imageID`/health.
9. Audit policy bypasses, CI permissions, approval history, and telemetry gaps.
10. Document postmortem, root cause, residual risk, and regression controls.

### 38.3. Distinguish accidental regression from malicious action

A GitOps controller reverting due to config drift is not proof of an attacker—yet it remains a security incident if vulnerable image A becomes active. Document observed facts separately from hypotheses without jumping to conclusions.

## 39. Optimizing recovery speed without sacrificing correctness

### 39.1. Recovery latency consists of multiple segments

`T_detect` B's failure → `T_decide` path → `T_build` B'/fetch C → `T_approve` → `T_pull` → `T_rollout` → `T_verify`. Measure each segment to find real bottlenecks.

### 39.2. True cost of a "fast rollback to A"

Reverting to A may cut immediate service downtime yet inflate incident/security exposure, triage toil, and re-release overhead. TCO includes availability impact, CVE exploitation risk, heightened monitoring, credential rotations, audit reviews, and time to ship B'.

### 39.3. Legitimate ways to reduce MTTR

- Pre-stage patched, tested fallback C.
- Pin digests and pre-stage approved artifacts.
- Pre-provision canary/blue-green capacity and health gates.
- Test rollback/database compatibility regularly.
- Automate read-only evidence collection.
- Pre-build audited JIT exception/fast-approval workflows.
- Isolate dependencies so B' builds quickly while retaining CVE fixes.
- Run joint SRE/security/platform tabletops.

### 39.4. Never drop controls due to time pressure

Never disable scanners, skip signing checks, turn off PSS, or grant permanent `cluster-admin` to shave minutes off recovery. Where emergency exceptions apply, keep scope and expiry measurable with reviewers and automatic follow-up.

## 40. Metrics and SLOs for security-aware rollbacks

| Metric | Meaning | Source |
|---|---|---|
| `time_to_detect_regression` | How fast B's failure is caught | SLO monitors/deploy markers |
| `time_to_safe_version` | Time until healthy patched C/B' runs | Release + runtime evidence |
| `affected_digest_active_pods` | Active Pods still running A | Pod UID/`imageID` inventory |
| `vulnerable_backend_requests` | Traffic hitting A while exposed | Gateway/service metrics |
| `rollback_exception_age` | Usage/age of time-bound exceptions | Approval records |
| `new_pod_image_policy_denials` | Attempts to revert to blocked images | Admission/audit |
| `unknown_container_image_ids` | Verification coverage gaps | Pod status/CRI mapping |
| `postrollback_5xx_p95` | Functional impact | App telemetry |
| `security_regression_count` | Functional fixes reopening CVEs | Ticket/advisory mapping |
| `forward_fix_lead_time` | Ability to fix regressions while keeping patches | CI/release records |

### 40.1. Illustrative guardrails (not universal standards)

An organization might target zero unauthorized A in sensitive workloads, 100% critical runtime digest mappings verified, rollback exceptions ≤ 4 hours, rollout p95 within service SLO, and mandatory pre-expiry rechecks. Thresholds are **internal examples**; owners must tailor them to threats, services, and real policies.

### 40.2. Never report "0 affected Pods" when inventory sensors are down

If Pod `imageID`s cannot be read, classify them **UNKNOWN**, not patched. Dashboards must distinguish `ACTIVE_A`, `ACTIVE_PATCHED`, `NOT_READY`, `UNVERIFIED`, and `OUT_OF_SCOPE`, maintaining independent data sources where possible.

### 40.3. Avoid oversimplified green metrics

Never ignore red security because availability is green, nor ignore data corruption because CVE gates are green. Report availability, integrity, security, and artifact trust together on one release timeline.
## 41. Case study 1 — TLS patch triggers 5xx; on-call wants to revert to the CVE

**Context:** A uses a TLS library carrying `CVE-20XX-DEMO` and serves public requests. B upgrades to the patched dependency, yet upstream connections fail against a legacy client configuration; canary B hits 18% 5xx while A was stable. SRE's old runbook lists an `undo` command.

### 41.1. Analysis of the mistake

Reverting `B → A` without security review restores an exploitable public endpoint. `rollout status` turns green because A runs fine, yet scanners/tickets stay red. If A is signed, signer-only admission may wave A right through.

### 41.2. Decision sequence

1. Pause canary B; preserve redacted request/TLS error samples.
2. Confirm affected library in A and fixed library in B via vendor advisories.
3. Check whether a patched, compatible fallback C exists.
4. Reproduce TLS negotiation against the upstream staging endpoint.
5. If config/client handshake fixes work atop patched B, build B'.
6. Otherwise, opt for graceful degradation/traffic isolation on the failing path.
7. If B breaks all transactions and A is the sole recourse, require emergency approval with risk acceptance, ingress restrictions, and a timebox.
8. If policy forbids A, HOLD—never disable admission arbitrarily.
9. If A rolls back, monitor active A Pods/`imageID`s, traffic/exploit alerts, and exception deadlines.
10. Once B' deploys, verify the last A backend leaves traffic before closing the risk exception.

### 41.3. Post-incident tests required

Canary TLS contract tests covering old and new endpoints; negative admission test blocking A; scanner/version checks; traffic + runtime digest mapping; and rollback decision log.

### 41.4. Lesson

Availability must recover, yet the better path is often adapting compatibility with newer TLS rather than restoring a CVE-ridden library.

## 42. Case study 2 — GitOps auto-reverts the patch back to image A

**Context:** The team builds B' and SRE runs `kubectl set image` directly in production to rescue the service. Pods on B' run cleanly, yet the environment's Git repo still specifies image A. Five minutes later, GitOps auto-sync reconciles the Deployment back to A.

### 42.1. Signals

- API audit shows one patch by SRE followed by one patch from the GitOps controller.
- Git commit never changed; live/desired diff bypassed review.
- New Pods spawn running A with `imageID` matching the known vulnerable digest.
- App success rate stays high, so operational dashboards miss the security regression.
- Scanners showing "current release B'" track CI rather than runtime.

### 42.2. Root cause

Divergence between source-of-truth and live emergency edits, lack of release/admission gates banning A, and lack of alerts when runtime `imageID`s revert to denylisted digests.

### 42.3. Resolution

1. Preserve audit/GitOps/controller history.
2. Update protected Git source to approved digest B'.
3. Use an authorized emergency sync/pause workflow during coordination; never disable GitOps permanently.
4. Enforce image digest policies at admission and release CI.
5. Verify all Pods/sidecars—not just Deployment templates.
6. Add alerts whenever known-bad digests deploy or serve.
7. Rehearse the scenario in staging: manual drift → reconciliation preserves approved state.

### 42.4. Lesson

Emergency edits bypassing source-of-truth can be **rolled backward** by automation itself. Remediation must hold across both Git and runtime.

## 43. Case study 3 — Reverted CronJob spawns the old CVE every night

**Context:** Deployment `billing-api` runs patched B'. A Helm rollback restoring ingress configuration accidentally reverted `CronJob/billing-reconcile` back to image A. During the day zero Pods on A exist, so "zero vulnerable pods" reports show green. At midnight, the CronJob launches a Job running A.

### 43.1. Why is this easily missed?

- Inventories inspected only active Pods at check time.
- Image checks looked only at the main Deployment rather than rendering chart subtemplates.
- CronJob `jobTemplate` carries its own image, creating Jobs post-rollback.
- Helm reverts affect whole manifests, not just ingress.
- A may hold stale tokens or a CVE triggered by batch inputs.

### 43.2. Resolution

1. Render Helm revisions and diff every `image:` field.
2. Inventory CronJob templates and active/historic Jobs/Pod UIDs.
3. Verify affected packages in batch image A's specific digest (never assume every A shares identical CVEs).
4. Update chart source to B' or approved C for the CronJob.
5. Assess Job idempotency/retry behavior if mid-transaction.
6. Test scheduled/future runs in sandbox and scan exact digests.
7. Alert whenever any CronJob template references a denied digest even with zero live Pods.
8. Reopen findings for actual exposure windows and audit data impact.

### 43.3. Lesson

**Zero running vulnerable Pods at check time** does not prove all workload templates are patched. Account for future-scheduled workloads.

## 44. Case study 4 — Arm64 rollback differs from amd64; wrong artifact scanned

**Context:** Release A is a multi-arch OCI index. `A-amd64` was hotpatched earlier, while `A-arm64` kept an older library. The release team scanned only amd64 and saw zero findings. Rolling back index A deploys across both node pools; arm64 Pods pull `A-arm64` and run the CVE.

### 44.1. Breakdown

Index digests reference platform collections; runtimes pull child digests matching node architecture. Scanning one child does not prove index-wide security coverage. `imageID` formatting may also differ from the literal index digest, creating comparison confusion.

### 44.2. Investigation

1. Resolve OCI index → child platform digests using an approved registry tool.
2. Capture Node OS/architecture for rolled-back Pods.
3. Map `imageID` to the exact child manifest.
4. Scan/SBOM every affected child per distro/advisory.
5. Check whether the `linux/arm64` build/source pipeline was skipped or hit stale cache.
6. Hold rollout to arm64 pools if security evidence is missing.
7. Build/scan/test B' or C for arm64 nodes while preserving image signatures.
8. Run platform-specific runtime canaries and verify Pod `imageID`s.

### 44.3. Lesson

A safe rollback on one architecture can restore a CVE on another. Evidence must demonstrate **platform completeness**.

## 45. Case study 5 — Image A is signed, yet the signer was compromised

**Context:** A CI signer token leaked. During a 3-hour window, attackers could sign arbitrary images under that signer identity and push to the release registry. When image B suffers a functional outage, SRE considers rolling back to A because A has a valid signature.

### 45.1. Why isn't the signature enough?

Once a signer identity/builder trust is compromised, signatures issued by that identity inside the affected window no longer prove approved releases. Audit source code, builders, artifact digests, timestamps, and transparency/provenance logs per trust policy.

### 45.2. Resolution

- Halt use of the compromised signer/credential and rotate/revoke via issuer.
- Scope affected digests, CI workflows/runners, timestamps, and registry publishers.
- Preserve signing/provenance/audit evidence for investigation.
- Refuse rolling back to A if A fell inside the suspect window without independent verification.
- Deploy C from an untainted build chain or rebuild B' on trusted runners.
- Audit Pods that ran suspect images for secret/data impact.
- Update admission trust policies, release restrictions, and alerts.
- Revalidate full runtime identity post-remediation.

### 45.3. Lesson

Reverting to a "signed" image is unsafe if trust in the signing process broke. Security rollbacks must weigh **both CVEs and artifact provenance**.
## 46. Lab A — Choosing ROLLBACK, FORWARD_FIX, MITIGATE, or HOLD

> **Type:** offline decision analysis. No containers run and no cluster access.

### 46.1. Scenario

Versions of `payments-api`:

| Version | Security | Functionality | Database compatibility |
|---|---|---|---|
| A | Carries `CVE-20XX-DEMO`, unpatched | Meets SLO | Schema v1/v2 compatible |
| B | CVE remediated; scanner/attestation PASS | 18% 5xx on upstream TLS | Schema v2 compatible |
| C | Signed, passed earlier scan; needs re-scan against fresh DB | Passed staging SLO last week | v2 compatible |
| B' | Not yet built; planned to keep patch and fix TLS regression | Untested | Untested |

### 46.2. Tasks

1. List missing evidence before choosing C.
2. State prerequisites for allowing A back during a severe outage.
3. Determine when running B with the failing endpoint disabled is reasonable.
4. Propose tests proving B' does not reintroduce the fixed CVE.
5. Assign who approves security risk vs. who owns service SLOs.
6. Specify expected monitoring during the first 4 hours post-decision.
7. How does the decision change if A has an active public exploit?
8. State exact ticket statuses (`OPEN`, `MITIGATED`, `REMEDIATED`, `EXCEPTION_ACCEPTED`).

### 46.3. Suggested answer

Prioritize evaluating **C by re-scanning the exact digest against current advisories and verifying staging compatibility**. If C passes, canary C and verify runtime. If C fails, build B' or isolate B's failing path. If A has an active unmitigated public exploit, **BLOCK** rolling back to A. Any emergency approval for A must record CVE `OPEN`/`EXCEPTION_ACCEPTED`, never patched.

### 46.4. PASS criteria

Decision backed by evidence, owners, timebox, and alternatives—never merely "B failed so undo."

## 47. Lab B — Reading Deployment revision history without running undo

> **Type:** read-only metadata inspection via granted permissions or reviewing synthetic transcripts/manifests. Never run `kubectl rollout undo`.

### 47.1. Read-only commands

```bash
kubectl config current-context
kubectl auth can-i get deployments -n rollback-lab
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab describe deployment payments-api
kubectl -n rollback-lab get replicasets -l app=payments-api -o wide
```

If namespace/workload is absent or access denied, use the transcript below rather than switching to production.

### 47.2. Synthetic transcript

```text
Revision 8: image=A, app=healthy, scan=CVE-20XX-DEMO affected
Revision 9: image=B, app=5xx regression, scan=patched
Current Deployment: revision 9, replicas desired=4
Image C: pre-approved record exists, current scan not yet run
GitOps desired revision: 9
```

### 47.3. Tasks

- Is Revision 8 a safe fallback?
- Which image will `rollout undo` likely revert to by default?
- Check differences in Pod templates beyond images (SA, env, `securityContext`, volumes).
- If `revisionHistoryLimit` pruned revision 8, where can history be recovered from?
- If undo completes while GitOps desired remains 9, what happens?
- Why inspect actual Pod `imageID`s after changes?

### 47.4. Answers

Revision 8 points to affected A and cannot be considered safe. Undoing from 9 typically targets the previous revision if retained; if GitOps desired=9, reconciliation may revert back to B. ReplicaSet history never replaces signed registry/CI records. Reading history grants no permission to roll back.

### 47.5. PASS criteria

Includes diffs, CVE states, GitOps drift risk, and HOLD or C/B' selection pending verification.

## 48. Lab C — Reviewing rollback Pod templates to prevent privilege resurrection

> **Type:** offline manifest review. Never apply privileged Pods or mount host devices.

### 48.1. Problematic old revision

```yaml
# FIXTURE DO NOT APPLY: illustrates risky old template.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: rollback-lab
spec:
  replicas: 2
  selector:
    matchLabels: {app: payments-api}
  template:
    metadata:
      labels: {app: payments-api}
    spec:
      containers:
        - name: app
          image: registry.example.invalid/payments/api@sha256:<vulnerable-A>
          securityContext:
            privileged: true
            allowPrivilegeEscalation: true
          volumeMounts:
            - name: host-dev
              mountPath: /host-dev
      volumes:
        - name: host-dev
          hostPath: {path: /dev}
```

### 48.2. Tasks

1. Identify fields blocked by PSS Baseline/Restricted or requiring review.
2. Why can rolling back a full template create privilege regressions **beyond** the CVE?
3. Design a corrected least-privilege PodSpec using image C/B'.
4. Define a negative policy test asserting "privileged app" is DENIED.
5. Inspect ServiceAccount/RBAC/token automount, seccomp, and filesystem permissions.
6. If a system DaemonSet legitimately requires `privileged`, how to isolate namespaces and approvals?
7. Distinguish policy denials from scanner findings.

### 48.3. Answers

Application `privileged: true` and `hostPath` must be blocked by appropriate Baseline/Restricted policies. Set `allowPrivilegeEscalation: false`, drop `ALL` capabilities, `RuntimeDefault` seccomp, and `runAsNonRoot` where Linux/app supports it. Never revert to A with elevated privileges for a "quick rollback." System agents hold separate scoped exceptions and owners—never leaking to app Pods.

### 48.4. PASS

Identifies image CVEs separately from privilege regressions, providing corrected manifests and policy tests without spawning dangerous Pods.
## 49. Lab D — Negative policy test: blocking digest A from returning

> **Type:** offline policy-as-code test or server-side dry-run if the cluster enforces compatible policies. Never create real vulnerable images.

### 49.1. Fixture

```yaml
# TEST DATA, not a Kyverno/Gatekeeper resource.
policy_version: rollback-policy-v3
protected_namespace: rollback-lab
deny_subjects:
  - digest: sha256:<known-vulnerable-A>
    finding: CVE-20XX-DEMO
    reason: fixed_version_available
allow_subjects:
  - digest: sha256:<verified-C>
    signer: trusted-release-ci
test_cases:
  - actor: lab-deployer
    request: deploy_digest_A
    expected: DENY
  - actor: lab-deployer
    request: deploy_digest_C
    expected: ALLOW
  - actor: lab-deployer
    request: deploy_unsigned_Bprime
    expected: DENY
  - actor: breakglass
    request: deploy_digest_A_without_exception
    expected: DENY
```

### 49.2. Tasks

- Explain why A can be validly signed yet still DENIED.
- Select policy fields to check: namespace, digest, signer, advisory, exception expiry.
- Add test case: A in a namespace outside exception scope → DENY.
- Add test case: expired exception → DENY.
- Distinguish "scanner report missing" from "zero findings."
- If the admission engine fails open when offline, how to test availability/decision sources?
- Identify which policies enforce in CI, admission, and continuous runtime.

### 49.3. Answers

A has a known affected finding and is blocked by current digest/policy rules despite a valid signature. C is allowed **only if** signer/provenance/scans and platform coverage pass. Missing reports or signer verification → HOLD/DENY per protected gate, never default PASS.

### 49.4. PASS

Records test inputs, expected/observed decisions, policy revision, reviewer, expiry semantics, and audit events without running vulnerable artifacts.

## 50. Lab E — Server-side dry-run of fallback C manifest

> **Type:** admission validation in authorized `rollback-lab`. This command **deploys no Pods**, pulls no images, and shifts no traffic. Replace placeholders with real approved digests when running against a cluster.

### 50.1. Least-privilege Pod manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollback-canary
  namespace: rollback-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: rollback-canary
  template:
    metadata:
      labels:
        app: rollback-canary
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/approved/canary@sha256:<approved-C-digest>
          imagePullPolicy: IfNotPresent
          command: ["/app/canary"]
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests: {cpu: 20m, memory: 32Mi}
            limits: {cpu: 100m, memory: 128Mi}
```

`<approved-C-digest>` and `/app/canary` are placeholders; without real artifacts, never apply verbatim.

### 50.2. Verification commands

```bash
kubectl config current-context
kubectl auth can-i create deployments -n rollback-lab

# Only after saving a manifest with a real approved digest to rollback-canary.yaml.
kubectl apply --dry-run=server -f rollback-canary.yaml
```

### 50.3. Tasks

1. Verify image digest and `securityContext` match namespace policy.
2. Verify Pod admission requires no `privileged`/`hostPath`.
3. Distinguish server-side dry-run PASS from actual rollout/scan PASS.
4. If image signature policy denies, fix the signer/artifact rather than disabling policy?
5. When running live in staging, what image-pull/startup/readiness checks are required?
6. If the cluster lacks namespace `rollback-lab`, how do you keep the lab safe?
7. If image C supports amd64 only while the cluster has arm64, what should be done?

### 50.4. Answers

Dry-run PASS confirms only schema and dry-run-enforced admission gates. It starts no Pods and proves neither pullability of C nor app health. Missing artifacts/namespaces/permissions indicate `SETUP_FAIL`—never resolve via unauthorized admin privileges.

### 50.5. PASS

Least-privilege manifest, accurate digest, passing policy dry-run where an environment exists, and clear articulation of separate runtime canary checks.

## 51. Lab F — Reconciling manifest digests vs. `imageID` post-rollback

> **Type:** JSON fixture analysis or read-only commands in an authorized sandbox.

### 51.1. Synthetic data

```json
{
  "release": {
    "desired": "sha256:B-index",
    "approved_amd64": "sha256:B-amd64",
    "approved_arm64": "sha256:B-arm64",
    "known_vulnerable": "sha256:A-old"
  },
  "pods": [
    {"uid": "p-01", "node_arch": "amd64", "actual_imageID": "sha256:B-amd64", "ready": true, "traffic": 0.50},
    {"uid": "p-02", "node_arch": "arm64", "actual_imageID": "sha256:B-arm64", "ready": true, "traffic": 0.40},
    {"uid": "p-03", "node_arch": "amd64", "actual_imageID": "sha256:A-old", "ready": true, "traffic": 0.10},
    {"uid": "p-04", "node_arch": "amd64", "actual_imageID": null, "ready": false, "traffic": 0}
  ]
}
```

These are **illustrative tokens**, not valid SHA-256 OCI digests. Real systems also include prefixes/CRI-specific `imageID` formats.

### 51.2. Tasks

- Classify each Pod: `PATCHED`, `VULNERABLE`, `UNKNOWN`.
- Compute the share of Pods and traffic still on A.
- Explain why `p-01`/`p-02` report child digests differing from the desired index yet remain valid.
- Can the CVE be closed while `p-03` still serves traffic?
- Can `p-04` be counted as `PATCHED`?
- Which controllers/namespaces outside the fixture also need inspection?
- Propose an alert if Pod A reappears the next day.

### 51.3. Answers

`p-01`/`p-02` run approved platform child digests; `p-03` is vulnerable and serving 10% of traffic; `p-04` is `UNKNOWN`/`NOT READY`. Do not close remediation. Map OCI index→child via registry and verify Pod UIDs/controllers/traffic. Never assume A is gone solely because desired templates show B.

### 51.4. Corresponding read-only commands

```bash
kubectl -n rollback-lab get pods -l app=payments-api -o wide
kubectl -n rollback-lab get pods -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

This table omits per-container distinction; real evidence collection must join by container name (including init/sidecars) and Node architecture.

### 51.5. PASS

Accurate classifications, identifies 10% traffic exposure on A, and refuses to mark `p-04` safe while lacking runtime `imageID`.
## 52. Lab G — CronJobs and unintended GitOps reverts

> **Type:** offline manifest diff analysis; never patch production CronJobs.

### 52.1. Simulated data

```yaml
# TEST FIXTURE: simulated syntax, not a Kubernetes resource.
gitops_release:
  revision_14:
    deployment_image: sha256:<patched-Bprime>
    cronjob_image: sha256:<patched-Bprime>
    network_policy: restricted
  revision_12:
    deployment_image: sha256:<vulnerable-A>
    cronjob_image: sha256:<vulnerable-A>
    network_policy: permissive
operation:
  intent: restore_old_ingress_config
  action: revert_entire_release_to_revision_12
cronjob_schedule:
  interval: nightly
  next_run: 02:00-UTC
```

### 52.2. Tasks

1. Identify every security regression caused by reverting to release 12—not just images.
2. Why might checking active Pods at 01:00 falsely report zero CVEs?
3. Design a PR restoring only the needed ingress config while retaining image B'.
4. Define a negative policy test catching CronJob template A.
5. If a Job already spawned with A at 02:00, does updating the CronJob template update that running Job?
6. If the reconciliation controller reverts live state back to A, how is that detected?
7. List evidence to retain post-sync.

### 52.3. Answers

Full revert resurrects A in both Deployment and CronJob while dropping the restricted NetworkPolicy. Requires targeted config fixes/manifest diffs, security policy tests, GitOps source approvals, and runtime verification. Changing future CronJob templates does not alter already-created Jobs/Pods; active Jobs need their own lifecycle plans.

### 52.4. PASS

Identifies all 3 regression classes (artifact, future scheduled workload, network policy), provides a corrected source change, and traces GitOps + runtime evidence.

## 53. Lab H — Multi-arch fallback and policy completeness

> **Type:** OCI index fixture; do not build images or exploit real vulnerabilities.

### 53.1. Matrix

| Fallback | Platform | Fixed package? | Scan | Functional test | Signer |
|---|---|---|---|---|---|
| C-index | linux/amd64 | YES | PASS | PASS | Trusted |
| C-index | linux/arm64 | UNKNOWN | NOT RUN | NOT RUN | Trusted |
| A-index | linux/amd64 | NO | Finding affected | Old healthy | Trusted |
| A-index | linux/arm64 | NO | Finding affected | Old healthy | Trusted |

### 53.2. Tasks

- Can C be called a "cluster-wide safe fallback"?
- Why does a Trusted signer not compensate for a missing arm64 scan?
- If arm64 Pods handle sensitive workloads, should they be shifted to a general amd64 node pool?
- Define hardware/ABI/OCI child digest testing requirements.
- Distinguish `imageID` carrying a child digest from the desired index.
- If Kubernetes runs amd64 only in a specific scope, how might C rollout be bounded?
- Determine options when no safe arm64 artifact exists.

### 53.3. Answers

**HOLD cluster-wide** until arm64 child fixes/scans/tests complete. C may be restricted to an **approved amd64 pool** only if scheduling/admission and business policies permit while arm64 workloads stay on patched B' or isolated/reduced service. Never violate data residency or trust tiers just to run temporarily.

### 53.4. PASS

Evaluates based on production platform coverage, approved node pools, and exact manifests—not index tags/signatures alone.

## 54. Lab I — Database migrations: image rollback does not revert data

> **Type:** tabletop/contract test with synthetic data. Never alter production databases.

### 54.1. Scenario

App A writes records like `{"status":"paid","amount":100}`. B introduces security patches plus schema v2 adding `currency` and `payment_processor_ref`, while dropping a column A still reads. Post-rollout of B, a downstream TLS regression hits. Rolling back to image A could leave A unable to read v2 records.

### 54.2. Tasks

1. Assess backward/forward compatibility of A against schema v2.
2. Why doesn't `kubectl rollout undo` restore the DB?
3. Inspect RPO/RTO, backup integrity, and business continuity requirements.
4. Propose expand–contract enabling multiple versions to coexist during canary.
5. If migration lost data, which transactions could a backup restore erase?
6. Can B' forward-fix TLS while retaining schema v2?
7. If writes must pause, what coordination is needed with the payment gateway?
8. Define post-choice data-integrity acceptance tests.
9. Who holds authority to roll back schemas or restore data?
10. Record evidence and recovery timestamps.

### 54.3. Answers

Never roll back to A solely because an old image revision exists when A is incompatible with v2. Prefer B' keeping the patch or v2-compatible C. Real DB restores require approved data runbooks, verified backups, consistency/reconciliation plans, and RPO/RTO checks—service HTTP 200 is insufficient.

### 54.4. PASS

Explicitly separates image rollback from data rollback, verifying data correctness alongside availability and security.

## 55. Lab J — End-to-end drill: emergency rollback and forward-fix

> **Type:** tabletop with decision log. Never execute real rollback commands in Kubernetes production.

### 55.1. Context

14:00 UTC: Vendor confirms CVE in image A. 15:10: Patched image B is scanned/signed, yet at 15:25 canary B hits 14% 5xx. SRE proposes `undo`. The service spans 5 Deployments across two clusters, one nightly CronJob, one sidecar, and Pods on amd64/arm64. Fallback C has a validly signed digest, yet its scan report is 45 days old. Business SLA demands rapid error reduction; security policy forbids known exploited digest A outside time-bound exceptions.

### 55.2. Role assignments

- SRE on-call: availability, rollout state, current endpoints.
- App engineer: TLS/API regression root cause, B' implementation.
- Security reviewer: affected versions, exploit status, policy/exceptions.
- Platform engineer: registry/OCI manifests, GitOps, CRI `imageID`s.
- Incident commander: decisions and recovery deadlines.
- Data owner: database/API message compatibility.

### 55.3. Drill checklist

1. Create incident/change ID and notify owners.
2. Collect A/B/C digests, signers, SBOM/scan timestamps, and exploit intelligence.
3. Verify whether B's failure stems from the release or an external dependency.
4. Pause rollout as needed per pre-approved process; preserve evidence.
5. Re-scan C's exact digest and verify per-platform variants.
6. Verify C compatibility with current DB/schema and downstream contracts.
7. If C is safe, stage canary C and traffic plan.
8. If C is unusable, build B' or degrade failing B features.
9. Consider A only under emergency risk approval/timebox/mitigations.
10. Render GitOps/Helm/Kustomize desired templates across all workloads.
11. Run negative admission test blocking A outside exception scope.
12. Canary/rolling deploy planned digests; monitor SLOs and crashes/readiness.
13. Reconcile Pod UID/Node/architecture/`imageID` and OCI child mappings.
14. Check CronJob future templates, sidecars, and old ReplicaSets/backends.
15. Record when the last vulnerable A stopped being active/serving.
16. Rotate/revoke credentials if required by the incident.
17. Verify admission/registry/CI trust and healthy runtime monitoring.
18. Finalize `OPEN`/`EXCEPTION_ACCEPTED`/`REMEDIATED` matching evidence.
19. Record deadlines if A remains active and owners for B'/C.
20. Hold postmortem: missing tests, fallbacks, policies, or docs?

### 55.4. Expected evidence

```text
Incident and change IDs
Affected CVE and vendor/distro advisory
A/B/C/Bprime exact image digests + OCI platform children
Current SBOM/scan/signer/provenance for selected release
Service error-rate, p95, readiness before/after
Kubernetes API audit + GitOps revision history
Affected namespace/workload/container/Pod UIDs
Actual runtime imageIDs and active traffic backends
Database and message schema compatibility evidence
Decision maker, approval, exception expiry and controls
Patch-first recovery or safe fallback acceptance
Timestamp last vulnerable Pod no longer active/serving
Closure state, residual risk and next review
```

### 55.5. Scoring

- **PASS:** Multi-dimensional evidence-backed decision favoring C/B' where appropriate, zero admission bypasses, all scoped workloads/platforms checked, exceptions have owners/expiries, and accurate closure status.
- **HOLD:** Missing scan, unknown `imageID`, unverified arm64, unchecked DB migration, or broken alert routing.
- **BLOCK:** Known exploited A exposed unmitigated/unapproved, compromised signer, or requests for out-of-policy host privileges.
- **FOLLOW-UP:** If A is temporarily approved, security ticket stays open/exception tracked with firm B'/C deadlines.

### 55.6. Lesson

In real incidents, controlled functional degradation may be preferable to protect data and avoid restoring a CVE. The goal is **provable safe recovery**, not quickly returning 200 OK while leaving risk behind.
## 56. Operational runbook for security-aware rollback decisions

This runbook targets incident commanders, SREs, security reviewers, and service owners. It is a **decision workflow**, not authorization to run mutating commands on production.

### 56.1. Phase 0 — Freeze assumptions

1. Confirm service/namespace/cluster, current context, and incident/change ID.
2. Record symptoms, deploy timestamps, and functional impact; separate correlation from causation.
3. Identify exact running digest B and whether any A backends remain.
4. Identify which advisory/fixed version triggered B's release.
5. Never assume "A is safe because it ran fine before"; check current scanners/advisories.
6. Designate incident commander, decision scribe, SRE rollout owner, data owner, and security approver.

### 56.2. Phase 1 — Stop blast-radius expansion

- Pause canary/rollout per policy if B causes SLO regressions.
- Never auto-scale A if known vulnerable.
- Preserve API/registry/GitOps logs and app metrics.
- If malicious image/signing compromise is suspected, trigger the supply-chain incident path.
- If data corruption is suspected, pause writes per approved business flow; do not immediately delete Pods/DBs.
- Notify customer-impact channels if severity thresholds trip.

### 56.3. Phase 2 — Compare four options

| Option | Mandatory evidence |
|---|---|
| Patched C | Fresh scan/signer, OCI platforms, DB compatibility, cold pull, health |
| Forward-fix B' | Protected source, fixed package retained, tests, signed artifact |
| Degraded B | Feature isolation test, acceptable availability, scoped exposure |
| Vulnerable A exception | Exact CVE/digest, exploit status, mitigations, approvals, expiry, exit plan |

### 56.4. Phase 3 — Pre-execution acceptance

- CI policy/scan/signature/provenance PASS for chosen digest.
- Helm/Kustomize/GitOps render diff shows exact digest and non-regressing `securityContext`.
- Admission test/simulator validates allow/deny scenarios.
- API/DB/message schema compatibility and fallback capacity verified.
- Traffic plan, abort conditions, and monitoring readiness confirmed.
- Approved action log and explicit timebox if A is permitted.

### 56.5. Phase 4 — Execution by authorized owners

SRE/platform executes deploy/traffic switches through tools aligned with GitOps source-of-truth; monitors rollout status, Pod `imageID`s, app SLOs, endpoint memberships, and policy deny events. Never shell into Pods to "hot-patch," and never disable RBAC/admission/telemetry upon hitting errors.

### 56.6. Phase 5 — Systematic verification

- Runtime `imageID` ↔ approved digest/index/child manifest.
- Ready replicas, Service endpoints, and real traffic hitting chosen version.
- Zero unauthorized Pods on A outside exceptions.
- CronJobs, Jobs, StatefulSet ordinals, sidecars, and cross-cluster routes checked.
- Current CVE status of deployed digest and exception expiry tracked.
- Functional correctness: transaction/API/datastore health and queue lag.
- API audit/monitoring and private evidence records stored.

### 56.7. Phase 6 — Close under the right ticket type

- **RECOVERY_ONLY:** service recovered while CVE A remains active; security ticket stays OPEN or `EXCEPTION_ACCEPTED`.
- **RUNTIME_REMEDIATED:** all affected active instances switched to approved patched C/B', future templates hold zero A, health passes.
- **HOLD:** missing runtime identity/arch coverage, missing scan/provenance, or uncertain schema compatibility.
- **INCIDENT:** suspected signer/CI compromise, unauthorized image mutation, data exposure, or admission bypass.

### 56.8. Postmortem follow-up

Fix the regression's root cause, add contract tests, refresh safe fallback inventories, update denylist rules, harden GitOps protections, refine rollback procedures, and schedule tabletop drills. Measure both service outage duration and A's exposure window to prioritize improvements.

## 57. Pre-release checklist: "where would a rollback go?"

### 57.1. Artifacts, vulnerabilities, and supply chain

- [ ] Release source code, app dependencies, and OS distro/fixed versions recorded.
- [ ] SBOM exists for exact image digest and linked components.
- [ ] Scanner report records version/DB time, platform, and vulnerability scope.
- [ ] CVE exceptions specify justification, subject digest, owner, and expiry.
- [ ] Signatures and provenance verified against approved trust policies.
- [ ] Mutable tags never serve as sole rollback identifiers.
- [ ] OCI index and all needed child manifests carry evidence.
- [ ] Fallback image C is patched and re-scanned periodically.
- [ ] Build C pullable from registries/mirrors/cold nodes.
- [ ] Registry retention preserves artifacts needed for recovery/forensics.
- [ ] CI signing keys/identities and builders hold least privilege.
- [ ] Procedure exists to revoke compromised signers/credentials.

### 57.2. Kubernetes and GitOps

- [ ] GitOps source-of-truth clearly records image digests and release revisions.
- [ ] Prior Deployment revision diffed against current across the entire Pod template.
- [ ] Rollback does not reintroduce disallowed `privileged`/`hostPath`/broad SA permissions.
- [ ] Namespace PSS/PSA and admission gates backed by negative tests.
- [ ] CI/rendering inspects images in `initContainers` and sidecars.
- [ ] CronJob/Job/StatefulSet/DaemonSet each have owners and patch/rollback procedures.
- [ ] Taints/node affinity/trust tiers not relaxed for fallbacks.
- [ ] Production images built for exact amd64/arm64 platforms, not amd64 alone.
- [ ] Cross-cluster/region rollback scopes inventoried.
- [ ] Admission blocks known-bad digests and audits denials.
- [ ] JIT break-glass access enforces MFA/tickets/time limits and reviews.
- [ ] Automation never reverts security controls alongside broken configs.

### 57.3. Data, capacity, and observability

- [ ] Fallback DB/schema/API compatibility verified.
- [ ] Backup/restore tests and RPO/RTO have owners if data rollback is ever needed.
- [ ] Event consumer/message schemas compatible across A/B/C.
- [ ] Session/token/identity formats do not force restoring old credentials.
- [ ] Canary and stop/rollback SLO thresholds defined upfront.
- [ ] Node capacity/headroom, PDBs, readiness, and cold pulls tested.
- [ ] Monitoring tracks actual `imageID`s, traffic backend revisions, and unhealthy Pods.
- [ ] Runtime detectors/audits run across target node pools and platforms.
- [ ] Alerts fire if a denylisted digest reappears.
- [ ] Alerts fire when exceptions near expiry or exceed scope.
- [ ] Evidence store enforces role permissions and retention policies.
- [ ] Separate runbook exists for supply-chain incidents vs. ordinary CVEs.

### 57.4. Why prepare before an incident?

During an outage, engineers lack time to audit OCI child manifests, schema migrations, RBAC, and CVE exceptions from scratch. Pre-flight release checks build **decision-ready evidence** enabling fast recovery within safe boundaries.

## 58. Checklist during and after a rollback

### 58.1. Before shifting traffic/Pod revisions

- [ ] Incident/change ID, severity, and commander assigned.
- [ ] Confirmed B regression occurred with evidence of root-cause hypothesis.
- [ ] Recorded current desired GitOps image and actual Pod `imageID`s.
- [ ] Checked rollback candidate A/C digest against fresh scanner/provenance.
- [ ] Compared CVE affected/fixed versions per distro/architecture.
- [ ] Checked privileged/system agent risk if in scope.
- [ ] Checked feature flags/DB/schema/session/message compatibility.
- [ ] Selected GO/HOLD/ISOLATE/FORWARD_FIX/ROLLBACK with documented rationale.
- [ ] If vulnerable A chosen, exception specifies exact scope, owner, and expiry.
- [ ] Mitigations tested rather than declared on paper only.
- [ ] Plan exists to verify last Pod A and HTTP traffic.
- [ ] Security/service/SRE approvers signed off on the decision.

### 58.2. During rollout/traffic switch

- [ ] Never deploy via ambiguous mutable tags.
- [ ] Never disable admission/signatures/Pod Security to clear gates.
- [ ] Monitored readiness, crash loops, app 5xx, and latency.
- [ ] Pod UID → Node → container `imageID` map updated continuously.
- [ ] Traffic backend revisions never confused with desired templates.
- [ ] Monitored admission audits, GitOps drift, and new Node scheduling.
- [ ] Prevented uncontrolled scale-out to A outside exception scope.
- [ ] Emergency edits reflected back into protected source-of-truth.
- [ ] Secret/data integrity protected; zero raw credentials logged.
- [ ] Stop/rollback criteria and accountable operator assigned.

### 58.3. Post-functional recovery

- [ ] Verified actual `imageID`s of all affected active containers.
- [ ] Reconciled OCI platform child digests against registry/SBOM scans.
- [ ] Audited future CronJob templates and running Jobs.
- [ ] Audited StatefulSet ordinals/partitions/quorum and PVC states.
- [ ] Checked sidecar/init images and system DaemonSets where relevant.
- [ ] App SLOs, data correctness, queue lag, and transactions PASS.
- [ ] Blocked/reduced A's exposure and verified controls actively enforce.
- [ ] Reopened security findings if any affected digest A returned.
- [ ] Remaining exceptions have deadlines and alerts; never labeled "fully patched."
- [ ] Prepared B'/C deployment and negative policy regression tests.
- [ ] Once A is eliminated, logged last serving/active timestamp.
- [ ] Never ignored unknown `imageID`s or unsupported architectures.
- [ ] Recorded postmortem and root causes for both security and availability.
- [ ] Stored evidence under access control with zero Secrets.
- [ ] Closed under exact `RUNTIME_REMEDIATED` or `EXCEPTION_ACCEPTED` status.
## 59. Security-aware rollback record template for approval and auditing

```text
SECURITY-AWARE-ROLLBACK-REVIEW-ID:
Incident / change / advisory IDs:
Service / business owner / environment:
Cluster / namespace / region / trust tier:
Incident commander / SRE / security approver:
Current image release and actual imageIDs:
Old vulnerable digest A:
Patched but regressing digest B:
Approved patched fallback digest C (if any):
Forward-fix candidate B' (if any):
OCI index and per-platform child digests:
Source Git commit / CI run / builder identity:
SBOM subject / package/fixed version:
Scanner name / version / DB timestamp:
VEX, exceptions and current affected findings:
Signer / provenance / trust root:
Registry artifact location / cold pull test:
Kubernetes Deployment revision history:
GitOps/Helm/Kustomize source-of-truth revision:
Manifest diff: env, SA, securityContext, volumes:
Other controllers: StatefulSet/CronJob/Job/DaemonSet:
Init/sidecar/ephemeral image scope:
Node OS / kernel / CRI patch status:
Database/schema/queue contract compatibility:
RPO/RTO and backup recovery evidence:
Current application 5xx / p95 / readiness:
Current traffic distribution by backend version:
Threat model / exploitability / active exploit exposure:
Data sensitivity / network reachability:
Available mitigations and verified enforcement:
Proposed action (C / B' / isolation / A exception):
Reason and rejected alternatives:
Policy/admission positive and negative tests:
Approval identities and decision timestamps UTC:
Time-boxed exception ID / scope / expiry:
Post-action GitOps desired image:
Pod UID / node / container / actual imageID matrix:
OCI child digest verification:
New/old active Pod and serving backend inventory:
Service SLO and data integrity after action:
Runtime telemetry/audit availability:
Denied digest runtime alerts:
Last active/serving vulnerable A timestamp:
Residual risk and customer impact:
Follow-up owner / target B' or C deadline:
Risk exception closure date:
Security finding: OPEN / EXCEPTION / REMEDIATED:
Evidence store references/checksums:
Reviewers and next scheduled regression test:
```

### 59.1. Permitted stored data

Store only required metadata, artifact references, sanitized logs, approvals, and test results. Never store Kubernetes Secret values, live tokens, signing keys, customer payloads, raw environment dumps, or unredacted memory dumps in ordinary tickets.

### 59.2. Examples of valid vs. invalid status records

| Situation | Valid record entry | Invalid record entry |
|---|---|---|
| Rolled back B → A; A has CVE | `SERVICE_RECOVERED / SECURITY_EXCEPTION_OPEN` | `PATCHED=TRUE` |
| B' scanned/signed, yet Pods not fully swapped | `ARTIFACT_VERIFIED / ROLLOUT_IN_PROGRESS` | `RUNTIME_REMEDIATED` |
| All affected active Pods run patched C | `RUNTIME_REMEDIATED` when future templates/SLOs pass | `VERIFIED` based on Helm release tag alone |
| Scanner DB lacks data | `SCAN_UNKNOWN / HOLD` | `ZERO_VULNERABILITIES` |
| `imageID` missing because Pod Pending | `NOT_VERIFIED` | `APPROVED_IMAGE_RUNNING` |
| Admission blocks A while A Pods still live | `PREVENT_NEW_A / ACTIVE_A_EXISTS` | `NO_VULNERABLE_WORKLOADS` |

### 59.3. Ticket closure conditions

Close **security remediation** only when an advisory/policy-compliant fix exists, the artifact is verified, all in-scope active workloads and future templates hold zero affected A, and actual `imageID`s/traffic/health are verified. Track exceptions separately as active risk—**never mark patched**.

## 60. Dangerous misconceptions about rollbacks and CVE-affected images

| Misconception | What must be verified |
|---|---|
| "Rollback means safe recovery." | May restore availability while restoring a CVE |
| "An old revision worked before, so it's fine today." | Advisories, DB schemas, and policies evolve |
| "`rollout undo` reverts registry bytes." | Undo alters Pod templates, not independent registries or data |
| "Image rollback reverts database migrations." | PVCs/DBs are separate data layers |
| "`rollout status` succeeding means CVEs are gone." | Controllers do not check scanners/affected packages |
| "Signed image means CVE-free." | Signatures verify integrity/issuer per trust policy |
| "A passing scan from 6 months ago suffices for rollback." | CVE DBs/advisories update continuously |
| "VEX means ignore CVEs indefinitely." | Requires subject, justification, evidence, and reviews |
| "Rolling back to `stable` identifies the exact artifact." | Tags are mutable; pin digests |
| "One OCI index means all architectures are patched." | Child images and scans vary per platform |
| "`imageID` must equal the literal index digest." | CRI may return child manifest digests |
| "Pod Ready proves the image is secure." | Readiness measures service health |
| "Zero A Pods at 01:00 means CronJobs won't spawn A." | Future `jobTemplate` may spawn A |
| "Fixing the Deployment fixes sidecars/init containers." | Each container has its own image and lifecycle |
| "GitOps merge means the live cluster rolled out." | Verify sync, health, and runtime `imageID`s |
| "SRE setting live image is permanent." | GitOps may reconcile back to A |
| "`imagePullPolicy: Always` updates running containers." | Applies at startup/pull only, not live processes |
| "Deleting an image from registry stops running A." | Existing containers can keep running cached bytes |
| "Admission banning A stops already-running A Pods." | Admission never terminates existing Pods automatically |
| "Disable logging on A rollback to cut noise." | Vulnerable A requires heightened runtime detection |
| "NetworkPolicy makes the CVE disappear." | Only narrows certain attack paths when enforced |
| "Non-root makes vulnerable A patched." | Privilege limits do not patch code |
| "WAF blocking one payload makes exploits impossible." | Variants or internal paths may still exist |
| "Rollback requires restoring old static credentials." | Exposed credentials must be revoked/rotated |
| "App rollback fixes kernel/node CVEs." | Host OS/kernel/CRI require separate patching |
| "Old GPU system agents are always safe." | Driver/runtime trust and host privileges need review |
| "During outages, disable admission cluster-wide." | Emergency exceptions must be scoped, timeboxed, audited |
| "Helm rollback only changes images." | May revert RBAC, networking, hooks, and secret refs |
| "HTTP 200 proves data integrity is intact." | Requires DB/message correctness tests |
| "A running for a few minutes isn't worth logging a CVE." | Active exposure timelines require evidence |
| "Unknown `imageID`—just mark patched." | Unknown is a verification gap |
| "A receives zero gateway traffic, so it's unreachable." | Internal/direct paths may exist |
| "C was approved previously, so it's safe now." | Re-scan against current advisories and check compatibility |
| "Signer compromised, yet valid signature means safe." | Trust windows and provenance require investigation |
| "Having backups guarantees schema rollback works." | Requires restore tests, RPO/RTO, and consistency checks |
| "One green dashboard suffices." | Cross-check GitOps, registry, Pod status, traffic, audit |
| "Approved exception means remediation is complete." | Risk persists; never mark patched |
| "Dry-run PASS proves image pull/startup." | Dry-run never starts containers |
| "Canary amd64 PASS means arm64 passes too." | Requires per-platform scans, tests, and ABIs |
| "Rollback is solely SRE's concern." | Demands security/data/business/platform coordination |
| "You can calculate exposure without timelines." | Requires first/last active/serving A timestamps |
| "Deployment closed, so ignore dormant CronJobs." | Check future templates |
| "Without C, rolling back to A is the only option." | Forward-fix B', isolate, degrade, or HOLD |

### 60.1. Three questions before pressing Undo

**Which exact digest are we reverting to?** Which CVEs affect that image **per current intelligence**? Is there a recovery path that avoids restoring that CVE—and if A is forced, who accepts the risk, under what scope/timebox, and how will A's replacement be proven?

### 60.2. No single "safe button" replaces full lifecycle governance

Even when CI/CD tools offer a rollback button, outcomes still span source-of-truth, controller revisions, actual Pod `imageID`s, traffic, DBs, and IAM/networks. Declare remediation successful only when every mandatory layer is verified.
## 61. Self-assessment questions with answers

**Q1.** How does rolling back to vulnerable image A differ from a security patch?  
**A:** Rollback reverts workloads to an older version to restore functionality, potentially reopening exploit paths; it never eliminates the CVE.

**Q2.** B patched the CVE yet broke TLS—what options should be checked first?  
**A:** Identify root cause; evaluate patched fallback C, forward-fix B', or isolating the failing feature before requesting vulnerable A.

**Q3.** Does Deployment `kubectl rollout undo` revert database schemas?  
**A:** No; it changes controller Pod templates/revisions without rolling back data or external dependencies.

**Q4.** Why isn't a prior revision in `rollout history` guaranteed to be a safe fallback?  
**A:** It may carry newly disclosed CVEs, privileged configs, missing registry artifacts, or broken data compatibility.

**Q5.** How do you verify the exact reverted image?  
**A:** Compare approved immutable digests against desired Pod templates and actual container `imageID`/OCI child digests tied to Pod UID/Node/architecture.

**Q6.** Why can a `signed` image still be blocked by admission?  
**A:** Signatures prove origin/integrity per trust policy, not that the image is vulnerability-free or its signer unrevoked.

**Q7.** Does VEX mean ignoring all CVEs?  
**A:** No; it states impact with specific subjects/justifications/evidence requiring issuers, expiries, and reviews.

**Q8.** If A has an actively exploited CVE on a public endpoint, can we roll back to A solely because SLOs look good?  
**A:** Not by default; requires strict risk review. Without acceptable mitigations, BLOCK A and use B'/C/isolation/degraded service.

**Q9.** C was signed six months ago and passed scanning then; is that enough to pick C?  
**A:** No; re-scan the exact digest against current intelligence and verify signer/provenance, architecture, compatibility, and registry availability.

**Q10.** What are the pros and cons of rolling back via tag `stable`?  
**A:** Human-readable yet mutable; lacks stable identity. Pin OCI digests and keep tags as metadata only.

**Q11.** Does an OCI index digest equal the runtime `imageID` digest?  
**A:** Not necessarily; runtimes may report platform child manifests or different formats. Resolve index→child.

**Q12.** Why doesn't staging amd64 PASS guarantee arm64?  
**A:** Child images, package versions, ABIs, toolchains, and workload behavior can vary by platform.

**Q13.** Zero Pods on A exist at 01:00, yet a CronJob spawns A at 02:00. Is the ticket patched?  
**A:** No; future `jobTemplate` keeps the affected reference and must be fixed and verified for future runs.

**Q14.** GitOps source specifies A while SRE patched live Pods to B'. What is the risk?  
**A:** Reconciliation can revert live workloads back to A; update protected source-of-truth/approvals.

**Q15.** Does `imagePullPolicy: Always` automatically update running Pods from A to B'?  
**A:** No; pull policy runs at container startup, requiring an approved image reference update and rollout.

**Q16.** If admission denies image A, do running Pods on A terminate automatically?  
**A:** No; admission governs new requests/creations; existing Pods need runtime inventory and controlled remediation.

**Q17.** Rollback succeeds with Pod A Ready yet still carrying a CVE—what is the ticket status?  
**A:** Service may be `RECOVERED`, yet security ticket stays `OPEN` or `EXCEPTION_ACCEPTED` per approval/timebox—never `RUNTIME_REMEDIATED`.

**Q18.** Why can a Helm rollback introduce risks beyond the image itself?  
**A:** Old charts/releases can restore old RBAC, NetworkPolicies, ServiceAccounts, hooks, `hostPath`/`privileged`, or configs.

**Q19.** Do non-root and NetworkPolicy turn vulnerable A into patched?  
**A:** No; they are compensating controls reducing exploit-path risk that must be tested and timeboxed.

**Q20.** One Pod on A still serves 1% of traffic—can exposure be marked zero?  
**A:** No; if the Pod is in affected scope and reachable, exposure exists and requires traffic/backend evidence.

**Q21.** Why doesn't image rollback guarantee data rollback?  
**A:** PVCs/databases/message states live independently, and migrations can be irreversible; require compatibility and recovery tests.

**Q22.** When a signer/CI is suspected compromised, is rolling back to an old signed image automatically safe?  
**A:** No; scope the compromised trust window/source/builders, revoke compromised identities, and use independently verified builds.

**Q23.** `rollout status` PASS—what else must be checked before closing the CVE?  
**A:** Actual `imageID`s, multi-arch, all containers/controllers/regions, scanner/advisory states, traffic, data integrity, and exceptions.

**Q24.** What mandatory fields belong in an emergency rollback exception?  
**A:** Exact digest, CVE, namespace/workload/cluster, justification, threat/mitigations, owner/approvers, start/end, audit, and replacement target.

**Q25.** If `imageID` is unreadable due to Pending status, can it be marked patched?  
**A:** No; `NOT VERIFIED`. Inspect image pull/admission/scheduler and container state rather than guessing PASS.

**Q26.** Why can deleting A from the registry right after rollback cause harm?  
**A:** It can break cold pulls/recovery/forensics while old Pods remain; use managed retention and controlled deny policies.

**Q27.** What distinguishes traffic rollback from image rollback?  
**A:** Traffic rollback shifts requests to an older backend, potentially exposing vulnerable A without changing any Pod image.

**Q28.** Once B' is built and signed, does that prove runtime remediation?  
**A:** No; deploy and verify all affected active Pods/traffic/future templates run the exact output digest with healthy metrics.

**Q29.** What evidence calculates exposure windows after rolling back to A?  
**A:** UTC timelines, Pod UIDs/`imageID`s, endpoints/routes/requests, and timestamps for first A serving / last A gone—including batch and other clusters where relevant.

**Q30.** Can a GO decision rest solely on availability?  
**A:** No; it must evaluate security, data correctness, and artifact trust with rollback/forward-fix plans and policy/owner approvals.

## 62. Key terminology

- **Rollback:** reverting to an earlier release/config state; not inherently security-safe.
- **Image rollback:** replacing a new Pod template image with an older one.
- **Traffic rollback:** shifting requests back to an older backend without changing Pod images.
- **Revision:** history of Pod template/Helm release changes tracked by a specific controller/tool.
- **Rollback candidate A:** older build under consideration, potentially CVE-affected.
- **Patched image B:** artifact fixing the target finding yet potentially introducing regressions.
- **Safe fallback C:** patched, compatible artifact verified close to decision time.
- **Forward-fix B':** new release fixing functional bugs while preserving security patches.
- **CVE/vendor advisory:** vulnerability identifier and affected/fixed details from authoritative sources.
- **Affected version:** package/binary version falling within vulnerable scope.
- **Fixed version:** package/binary build containing the fix per real advisories.
- **Exploitability/reachability:** likelihood and reachable path of exploitation in context.
- **Compensating control:** risk-reducing safeguard applied while unpatched; does not prove CVE fixed.
- **Risk acceptance/exception:** time-bound, scoped approval with owner and compensating controls.
- **VEX:** structured assertion of a vulnerability's impact on an artifact/product.
- **Immutable digest:** content-addressed OCI identity of an image/manifest/index.
- **Mutable tag:** label whose target digest can change.
- **OCI index / manifest:** index pointing to platform-specific child manifests.
- **Platform child digest:** image manifest selected for a node's OS/architecture.
- **ImageID:** runtime-reported image identity in Kubernetes Pod status.
- **Source-of-truth:** declarative state reconciled by GitOps/controllers.
- **GitOps drift:** live state diverging from desired source, risking auto-reversion.
- **Deployment/ReplicaSet:** controllers managing Pod lifecycles and template revisions.
- **StatefulSet partition:** limits which Pod ordinals update under a strategy.
- **CronJob jobTemplate:** Pod template applied to future scheduled Jobs.
- **DaemonSet:** controller running Pods per node, often for platform agents.
- **Pod Security Admission:** validates Pod configs against PSS per namespace.
- **RBAC:** Kubernetes API authorization; does not verify artifact trust.
- **Image signature:** issuer/integrity proof bound to a digest.
- **Build provenance:** metadata documenting source, builder, and inputs/outputs.
- **SBOM:** component inventory of a software artifact.
- **Vulnerability scan:** matching packages/artifacts against advisory data at scan time.
- **Admission policy:** rules allowing or denying API requests.
- **Fail-open/fail-closed:** behavior when security policy backends are unavailable.
- **Break-glass/JIT:** scoped, timeboxed, audited emergency privilege elevation.
- **SLO:** measurable service quality objective.
- **Canary:** partial deployment verifying safety before wide rollout.
- **Blue-green:** parallel environments/revisions with controlled traffic switching.
- **RPO/RTO:** maximum acceptable data loss / recovery time objective during incidents.
- **Expand–contract migration:** staged schema changes preserving multi-version compatibility.
- **Exposure window:** interval during which affected workloads stay exposed per scope/timeline.
- **Residual risk:** remaining risk after controls/mitigations.
- **Runtime verification:** confirming actual Pod/container image identities and service state.
- **Chain of custody:** governing evidence integrity, provenance, timestamps, and access.
- **Security regression:** change restoring functionality while reintroducing security risk.
- **TOCTOU:** divergence between checked and executed artifacts when using mutable references.
- **Defense in depth:** layered, mutually reinforcing prevention/detection/response controls.
## 63. Technical references for checking against real versions

The official resources below help learners verify **Kubernetes, release tooling, OCI artifacts, and supply-chain assurance behavior**. APIs/flags, policy behaviors, webhook coverage, and cloud-specific features evolve; consult exact version documentation for your clusters/tools before operating.

### 63.1. Kubernetes: controllers, rollouts, and security

- **Deployments:** https://kubernetes.io/docs/concepts/workloads/controllers/deployment/ — Deployment revisions, ReplicaSets, rolling updates, strategies, `revisionHistoryLimit`, and controller behavior.
- **Perform Rolling Update of a Deployment:** https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/ — Rollout and undo basics; does not replace security approval.
- **Images:** https://kubernetes.io/docs/concepts/containers/images/ — Image references, pull policies, and registry authentication.
- **Pod Lifecycle:** https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/ — Pod statuses, container statuses, restarts.
- **StatefulSets:** https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/ — Ordered updates, partitions, PVC considerations.
- **CronJobs:** https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/ — Job templates and Job creation schedules.
- **Jobs:** https://kubernetes.io/docs/concepts/workloads/controllers/job/ — Job lifetimes and completion behavior.
- **DaemonSets:** https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/ — Node-wide agent updates.
- **Probes:** https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/ — Differences among readiness, liveness, and startup.
- **Pod Security Standards:** https://kubernetes.io/docs/concepts/security/pod-security-standards/ — Baseline/restricted Pod constraints.
- **RBAC:** https://kubernetes.io/docs/reference/access-authn-authz/rbac/ — API permissions by verbs/resources.
- **Admission Controllers:** https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/ — Validation/mutation pathways and controller conditions.
- **Dynamic Admission Control:** https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/ — Webhook admission, failure behavior, and safety concerns.
- **Kubernetes Auditing:** https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/ — Auditing API requests/actors and backends.
- **Network Policies:** https://kubernetes.io/docs/concepts/services-networking/network-policies/ — Policy isolation when CNI enforces it.

### 63.2. Helm, GitOps, and OCI

- **Helm rollback:** https://helm.sh/docs/helm/helm_rollback/ — Command scope and release revision semantics; inspect restored manifests.
- **Argo CD — Automated Sync:** https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/ — Desired/live reconciliation and automated sync.
- **Flux documentation:** https://fluxcd.io/flux/ — Sources, reconciliations, and release automation.
- **OCI Image Specification:** https://github.com/opencontainers/image-spec — Manifests, indexes, configs, digests.
- **OCI Distribution Specification:** https://github.com/opencontainers/distribution-spec — Registry distribution and artifact retrieval.

### 63.3. Vulnerability management, SBOM, provenance, and image signing

- **CISA KEV Catalog:** https://www.cisa.gov/known-exploited-vulnerabilities-catalog — Known exploited vulnerabilities; reconcile against specific CVE status.
- **NIST NVD:** https://nvd.nist.gov/ — CVE records and references; does not replace vendor distro advisories.
- **NIST SP 800-40 Rev. 4 — Enterprise Patch Management Planning:** https://csrc.nist.gov/pubs/sp/800/40/r4/final — Patch/risk management processes.
- **SLSA:** https://slsa.dev/spec/ — Supply-chain provenance principles.
- **in-toto:** https://in-toto.io/ — Attestation/supply-chain integrity.
- **Sigstore Cosign:** https://docs.sigstore.dev/cosign/ — Signing/verifying artifacts by identity/policy.
- **SPDX:** https://spdx.dev/ — SBOM format.
- **CycloneDX:** https://cyclonedx.org/ — SBOM format.
- **OpenVEX:** https://openvex.dev/ — VEX statuses and reasoning.
- **Trivy:** https://trivy.dev/ — Image vulnerability scanning.
- **Grype:** https://github.com/anchore/grype — Image/package vulnerability analysis.

### 63.4. Limitations and verification principles

This lesson asserts no real CVE or current vendor patch; `CVE-20XX-DEMO`, `registry.example.invalid`, digest placeholders, scanner outputs, and SLO thresholds are instructional aids. Before production actions, verify live advisories, package/fixed versions, registry manifests, scanner DBs, current vendor support, and organizational policies.

**Important note:** A command in documentation may be syntactically valid yet unsafe in a specific threat model; "can undo" does not permit deploying a vulnerable image.

## 64. Summary: responsible rollback restores service **without hiding risk**

When an image patch triggers a regression, **availability** and **security** frequently pull operators in opposite directions. Rolling back to A can restore traffic while restoring a vulnerable package, old Pod privileges, credential paths, or untrusted artifacts. Treat rollback as **an evidence-backed risk decision**, never a standalone fix.

Ten principles to remember:

1. **Identify precisely:** A, B, C, and B' are specific image digests/OCI platforms, never mere tags or labels.
2. **Compare options before undo:** prefer patched fallback C, forward-fix B', or controlled feature degradation before accepting vulnerable A.
3. **Separate rollback types:** image, traffic, GitOps config, database, and node image affect distinct layers.
4. **Never trust old history blindly:** a formerly healthy revision can harbor new CVEs, expired signature trust, or incompatible schemas.
5. **Never bypass policy quietly:** image admission, PSS, RBAC, and artifact signatures/provenance are guardrails; emergency exceptions demand exact scope, owner, expiry, and audit.
6. **Measure real risk:** combine affected packages/exploit paths, ingress reachability, workload privileges, data sensitivity, Pod `imageID`s, and backend traffic.
7. **Inspect the full ecosystem:** Deployments, CronJobs/Jobs, StatefulSets, sidecars, DaemonSets, multi-arch node pools, GitOps overlays, and other clusters.
8. **Preserve data correctness:** image rollbacks never revert PVCs/DBs/message schemas; require compatibility tests, recovery evidence, and data owners.
9. **Monitor until A exits runtime:** log first/last vulnerable Pod/traffic timestamps, alert on unauthorized A, exception deadlines, and functional/security regressions.
10. **Close tickets truthfully:** `SERVICE_RECOVERED` ≠ `RUNTIME_REMEDIATED`; keep findings/exceptions open until C/B' is verified across all runtime targets.

### 64.1. One-sentence decision rule

If **image A carries an impacting CVE** and rolling back will cause A to run or serve traffic again, treat it as a **security regression requiring explicit acceptance or blocking**—never as a harmless operational step.

### 64.2. Closing evidence chain

```mermaid
flowchart LR
    Decision["Security-aware release decision"]
    Artifact["Approved digest + SBOM/scan/provenance"]
    GitOps["Protected desired manifests"]
    Runtime["All affected Pod imageIDs + platforms"]
    Health["SLO + data integrity + route checks"]
    Risk["No active unapproved A / scoped exception"]
    Close["Evidence-based closure"]
    Decision --> Artifact --> GitOps --> Runtime --> Health --> Risk --> Close
```

**Core message:** A trustworthy rollback is not defined by "systems turned green again," but by proving **which artifact ran, what vulnerabilities remain, who accepted the risk, whether a safer recovery path exists, whether the app and data are genuinely healthy, and how all related Pods and traffic paths moved off the dangerous build**. Only when those answers hold evidence can recovery and security remediation be considered complete.
