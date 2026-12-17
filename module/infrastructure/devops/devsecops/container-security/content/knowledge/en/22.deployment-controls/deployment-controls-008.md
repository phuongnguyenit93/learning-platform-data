# Warning Modes Before Policy Enforcement

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Securing containers across image design, build, vulnerability scanning, SBOMs, registry distribution, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Deployment Controls.  
> **Direct Objective:** Design a **warning and observation phase prior to blocking** (warn/audit → enforce) for Kubernetes deployment security policies, especially **Pod Security Admission (PSA)**, tied to CI/CD checks and production operations.  
> **Practice Scope:** Only authorized lab namespaces/clusters; never alter production namespace labels, disable admission controllers, or use real Secrets. All service names, namespaces, images, and URLs are illustrative.

## 1. Opening Scenario: Flipping Restricted On Breaks Scores of Pods

An organization wants to cut risks from `privileged`, `hostPath`, root containers, and weak seccomp settings. The platform team plans to switch every Kubernetes namespace to **Pod Security Restricted** in a single change.

Issues erupt immediately on rollout:

- One Deployment still uses an init container running as UID 0 to fix PVC permissions.
- A newer Helm chart injects a sidecar lacking `capabilities.drop: ["ALL"]`.
- Legacy workloads omit `seccompProfile` and `runAsNonRoot`.
- A node-telemetry DaemonSet genuinely requires host namespaces/host mounts.
- Old Pods keep running normally; when a node is replaced, the controller fails to recreate new Pods.
- `kubectl apply` reports success on the Deployment, while the ReplicaSet hits `FailedCreate` as admission rejects Pods.

The mistake is not the security goal. It lies in jumping straight from **zero violation visibility** to **hard blocking enforcement**. A warning phase buys time and supplies evidence to fix issues before security becomes an outage source.

### 1.1. Introductory Questions

1. How does warning differ from rejecting a request?
2. Who sees warnings; who receives audit events?
3. Can you keep `enforce=baseline` while warning against `restricted`?
4. Does a clean warning check on a Deployment template guarantee Pods pass `enforce`?
5. Are already-running Pods deleted when a namespace changes `enforce`?
6. What evidence justifies promoting to enforcement?
7. If a policy engine or audit pipeline disconnects, how should the system behave?
8. Can new rollouts be gated without breaking legacy production?

**Core Point:** Warnings offer weak security if left permanent; enforcement is poor control if enabled blindly without understanding blast radius. A mature strategy follows **observe → classify → fix → verify → enforce → monitor**.

## 2. Learning Outcomes

After this lesson, learners can:

- Clearly distinguish **warn**, **audit**, **enforce**, admission denials, and CI advisories.
- Understand PSS/PSA, the three levels Privileged/Baseline/Restricted, and namespace labels.
- Configure a transitional `enforce=baseline`, `warn=restricted`, `audit=restricted` phase in a lab.
- Explain version pinning, `latest`, and drift risks across Kubernetes releases.
- Inventory Pod templates, init/sidecar/ephemeral containers, and exemptions.
- Collect audit/warning signals without exposing Secrets or terminal contents.
- Pinpoint root causes from violated fields; fix images and `securityContext` rather than lowering policies.
- Measure readiness via coverage, severity, owners, remediation, and clean observation windows.
- Structure a rollout path across dry-run, canary, staging, rollout, and enforcement promotion.
- Describe differences when applying PSA to direct Pods vs. workload controllers.
- Design temporary exceptions, break-glass, namespace-label edit permissions, and rollbacks.
- Build negative tests for manifests that ought to be rejected.
- Combine CI/CD policy-as-code with cluster admission policies.
- Execute labs and produce evidence-backed GO/HOLD/ROLLBACK decision reports.

## 3. Concept: Observed Policy vs. Enforced Policy

A policy can run in multiple modes.

| Mode | When a Violation Is Detected | Effect | Target Audience |
|---|---|---|---|
| **Warn** | Returns a warning to the client if the request is evaluated | Does not block solely via warning | Developers, CI operators |
| **Audit** | Records corresponding annotations/telemetry in API audits | Does not block solely via audit | SRE, security, compliance |
| **Enforce/Deny** | Rejects non-compliant requests at the enforcement point | Prevents creating/modifying violating resources | Platform admission gate |
| **CI advisory** | Job flags findings, allows continuation conditionally | Does not ensure cluster blocks it | Migration phase |
| **CI blocking** | Pipeline fails/blocks promotion | Blocks in pipeline; does not replace cluster enforcement | Release gates |
| **Runtime alert** | Detects live behavior after Pod startup | Does not block API admission | Detection/incident response |

### 3.1. Warn Does Not Mean "Unconditional Allow"

A request may emit a Restricted warning while still being rejected by **Baseline enforce** if it also violates Baseline. Warnings simply do not block by themselves; other admission plugins can still deny.

### 3.2. Audit Does Not Mean Recording Full Request Bodies

PSA `audit` adds annotations to audit events. To capture them, the cluster must enable and configure a proper audit pipeline; setting a namespace label does not conjure SIEM dashboards or infinite log retention. Never assume audit logs capture secrets or terminal streams, and never collect raw Secrets to "complete evidence".

### 3.3. Enforce Does Not Auto-Fix Manifests

PSA does not rewrite `runAsNonRoot`, `seccompProfile`, or `capabilities` to make Pods Restricted-compliant. When requests violate, enforce rejects per policy; developers/platform must fix source configs and resubmit.

### 3.4. Do Not Confuse PSS with Every Policy Layer

PSS targets Pod security configuration. Image allowlists, SBOMs/CVEs, signatures, service account RBAC, NetworkPolicy, storage access, resource quotas, and cloud API permissions live at separate layers. They can also progress through warn/audit→enforce, yet are **not automatically part of PSS**.

## 4. PSS and PSA: Foundation of Kubernetes Warning Modes

**Pod Security Standards (PSS)** define Pod configuration levels:

- **Privileged:** applies no PSS restrictions; does not imply containers automatically run privileged.
- **Baseline:** blocks obvious privilege escalation risks such as privileged containers, host namespaces, and `hostPath`.
- **Restricted:** inherits Baseline and adds non-root, no privilege escalation, Linux capability drops, valid seccomp, and volume/type limits per PSS version.

**Pod Security Admission (PSA)** is the built-in admission controller evaluating PSS per namespace via `enforce`, `warn`, and `audit`. PodSecurityPolicy (PSP) was deprecated and removed in Kubernetes 1.25; never rely on PSP as a new gate.

### 4.1. Stricter Levels Do Not Make Apps Absolutely Safe

A Pod passing Restricted can still contain CVEs, malicious images, improper secret mounts, or overly broad network egress. Restricted is a vital baseline for **deployment-time privileges**.

### 4.2. Levels Apply to the Entire Pod, Not Just the Main Container

When evaluating PSS, inspect Pod-level fields, `containers`, `initContainers`, and `ephemeralContainers` per applicable conditions. A Restricted main container paired with a root init container or privileged ephemeral debugger makes the whole Pod violate policy.

### 4.3. Match Levels to Workload Classes

Application Pods generally target Restricted. System agents like CNI/CSI or node diagnostics may require special host access; isolate them in separate workload/system namespaces with governed exceptions rather than disabling policies for all apps.

## 5. Namespace Labels for the Three PSA Modes

Typical namespace labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: training-policy
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

This is a **transitional** setup: Baseline is enforced while Restricted remains the observation target. Namespaces must be created/updated via authorized workflows; never apply this example to production.

### 5.1. Purpose of Each Label

| Label | Sample Value | Role |
|---|---|---|
| `pod-security.kubernetes.io/enforce` | `baseline` | Rejects new Pods violating Baseline at enforcement point |
| `pod-security.kubernetes.io/warn` | `restricted` | Emits warnings when requests violate Restricted |
| `pod-security.kubernetes.io/audit` | `restricted` | Marks Restricted violations in audit events |
| `pod-security.kubernetes.io/enforce-version` | `v1.34` | Rule version used for enforce |
| `pod-security.kubernetes.io/warn-version` | `v1.34` | Rule version used for warn |
| `pod-security.kubernetes.io/audit-version` | `v1.34` | Rule version used for audit |

Values like `v1.34` are illustrative; use a PSS version supported by your live API server. Without explicit version pins, defaults or `latest` behavior depend on cluster release/config; document active settings rather than assuming clusters match.

### 5.2. Pod Labels Do Not Change Namespace Policy

PSA selects levels via **Namespace labels** or cluster-wide admission defaults/configuration. Putting `pod-security.kubernetes.io/warn` in a Pod's metadata does not alter policy for the namespace.

### 5.3. Label Command Strictly for Lab Use

```bash
# Strictly on a lab namespace you are authorized to manage.
kubectl label namespace training-policy \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

This command **mutates Namespace configuration**. Before running, confirm the namespace exists, holds no one else's workloads, and has approval if shared.

## 6. Why Pairing `enforce=baseline` with `warn/audit=restricted` Works Well

When migrating from permissive setups to Restricted, many workloads are not ready. Auditing Restricted with zero enforcement lets overtly dangerous configurations keep deploying. Conversely, forcing Restricted immediately disrupts legacy apps.

Common transition pattern:

- **Enforce Baseline:** blocks host namespaces, `privileged`, and dangerous Baseline violations.
- **Warn Restricted:** surfaces missing non-root/`drop ALL`/seccomp/no-escalation to developers immediately during daily work.
- **Audit Restricted:** quantifies violation scope, team owners, and fleet cleanup trends.

### 6.1. Three Illustrative Cases

| Pod | Baseline Outcome | Restricted Outcome | In Transition Namespace |
|---|---|---|---|
| Sets `privileged: true` | Fail | Fail | Enforce rejects |
| No privileged/`hostPath`, yet app runs root | May Pass | Fail | May be created with warning/audit |
| Non-root, drop ALL, `RuntimeDefault`, no host access | May Pass | May Pass | No PSS findings if all fields comply |

This table is a model; exact outcomes depend on all Pod/container fields and policy version.

### 6.2. Warnings Must Have a Destination

Warnings lacking owners, issue tracking, deadlines, and test cases quickly become noise. Group findings by root cause, namespace/team, workload template, risk severity, and remediation instead of counting raw warning lines.

### 6.3. Not Ready Yet Does Not Mean Staying in Warning Mode Forever

The warn/audit phase needs clear exit criteria: complete workload inventory, zero unapproved violations, passing dry-run/rollout tests, stable monitoring, and a change plan. If warnings never graduate to enforcement, policies lose real teeth.

## 7. Flow from Detection to Enforcement

```mermaid
flowchart TD
    A["Inventory workloads and cluster configuration"]
    B["Define target policy level and version"]
    C["Observe warn + audit; keep safe baseline enforce"]
    D["Classify findings: risk, owner, source template"]
    E["Remediate images, securityContext, volumes"]
    F["CI checks, server dry-run and staging"]
    G{"Acceptance gate met?"}
    H["Exception / issue with owner and expiry"]
    I["Canary namespace then enforce"]
    J["Verify new Pod creations, rollouts, autoscaling"]
    K["Continuous audit and next policy version"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"No"| H --> E
    G -->|"Yes"| I --> J --> K
```

### 7.1. Why Sequence Matters

Warnings reveal errors while keeping services running during migration. Source remediation (Dockerfiles, Helm, Kustomize, GitOps) lasts longer than hand-patching running Pods. Pre-testing via server dry-run and staging cuts surprises; canaries and runtime checks verify live effects. Enforcement is the final step backed by evidence.

### 7.2. Never Substitute Arbitrary Waiting Times for Real Data

"Wait two weeks" proves nothing if no deployments happened or the cluster sat quiet. Actively generate coverage: exercise scale-outs, Pod recreations, all chart variants, init/sidecar/ephemeral debug flows, and target platforms/node pools in suitable environments.

## 8. Admission Checkpoints and Why Warnings Differ

A `kubectl create pod`, a `kubectl apply deployment`, and a `pods/ephemeralcontainers` update behave differently.

### 8.1. Direct Pod Creation

PSA evaluates PodSpec on Pod creation requests using effective namespace mode/version and exemptions. `enforce` can deny immediately at the API server; `warn` returns client-visible warning headers.

### 8.2. Controller Templates

Deployments, StatefulSets, DaemonSets, and Jobs/CronJobs embed Pod templates. PSA emits warnings/audits on controller requests per supported semantics, yet **`enforce` does not always reject the controller object upfront**. The controller stores cleanly, then ReplicaSet/Job controllers try creating Pods and hit `enforce` rejections.

Thus **`kubectl apply` exit code 0 never proves a safe rollout**.

### 8.3. Existing Pods

Setting `enforce=restricted` on a namespace does not evict existing non-compliant Pods. Breakage can surface later upon rollouts, node replacements, rescheduling, or autoscaling. Always test fresh Pod creation during migration rather than trusting current Running counts.

### 8.4. Ephemeral Debugging

Attaching ephemeral containers via `pods/ephemeralcontainers` triggers PSA checks with applicable constraints. A root/privileged debug image is not automatically exempt just because it is temporary. Use Restricted-compliant debug workflows or platform/security-governed exceptions.

## 9. PSS Policy Versions and Pre-Upgrade Warnings

A namespace may configure:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: v1.34
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.34
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.34
```

This sample illustrates **pinning v1.34**; do not use if your cluster API server does not support it.

### 9.1. Pros and Risks of `latest`

`latest` tracks the newest supported policy version automatically, convenient for staying current. However, after control-plane upgrades, rules can tighten and trigger unexpected warnings or denials. Always test changes affecting AppArmor, SELinux, sysctls, Windows/Linux controls, and runtimes.

### 9.2. Version Pinning Stabilizes Rollouts, Yet Needs Upgrade Deadlines

Pinning `v1.N` keeps behavior predictable during migrations. Pinning forever misses security improvements. Track owners, target versions, test matrices, and upgrade schedules.

### 9.3. Do Not Update One Mode and Forget Others

If `warn-version` is newer than `enforce-version`, warnings preview future rules not yet blocked by enforce. That is a solid preview strategy when documented and tested. Always know **which version every mode runs** before claiming "Restricted is enabled".

## 10. Practical Limits of Warn/Audit: Systems See Only What Gets Checked

A single namespace label does not guarantee complete visibility into all misconfigurations.

### 10.1. Warn Focuses on Active Requests

Warnings return on API responses for evaluated requests. Without fresh requests, an unsubmitted legacy Pod template emits zero warnings. Supplement with inventories and static CI scans.

### 10.2. Audit Depends on the Backend

PSA audit mode attaches annotations to applicable audit events; if audit logging is misconfigured, uncollected, unretained, or filtered by audit policy, dashboards miss signals. Verify ingestion and retention rather than just checking labels.

### 10.3. External Policy Controllers Behave Differently

Validating webhooks, `ValidatingAdmissionPolicy`, Kyverno, and Gatekeeper implement audit/background scans/dry-runs differently. Never assume PSA semantics apply everywhere. Read each engine's configuration: some inspect only admission requests, while others scan stored objects without seeing runtime state.

### 10.4. Defaults and Exemptions Alter Behavior

PSA supports operator-configured cluster-wide defaults and exemptions. An unlabeled Namespace may still enforce defaults. An exempted Namespace may bypass PSS controls completely. Document effective admission configuration rather than inferring from one Namespace label listing.

### 10.5. Warnings Do Not Stop Threats During Transition

With warn-only Restricted, Baseline-compliant Pods can still run as root. Set transition deadlines and compensating controls; never equate warnings with mitigated risk.

## 11. Inventory: Know Every Workload Before Assessing Readiness

A classic migration error is scanning only Running Pods and assuming zero impact. You must inventory **declarative templates used to spawn future Pods**.

### 11.1. Inventory Scope

| Group | What to Collect | Why |
|---|---|---|
| Namespaces | Owner, tier, PSA labels, versions, exemptions | Determines effective policy |
| Existing Pods | `securityContext`, OS, volumes, `imageID`s, `ownerReference` | Baseline live risk |
| Deployments/ReplicaSets | Pod template, revision, rollout strategy | Future Pod creation |
| StatefulSets | Template, PVC/ownership, restart constraints | Specialized rollouts/scale-outs |
| DaemonSets | Host mounts/namespaces, node pools | Often carry system exceptions |
| Jobs/CronJobs | Pod templates, schedules, bounded tasks | May not spawn Pods during observation window |
| Init/sidecars | Images, UIDs, capabilities, seccomp | Pod failures from auxiliary containers |
| Ephemeral debug | Debug procedures and image profiles | Can be blocked by enforce during incidents |
| GitOps/Helm/Kustomize | Values, overlays, chart versions | Real source of truth for remediation |
| Windows workloads | Node OS, HostProcess, policy version | Different PSS checks from Linux |
| CI images / registries | Approved digests, trust policies | Readiness risks outside PSS |

### 11.2. Do Not Count Pods to Measure Distinct Issues

A 50-replica Deployment emits 50 identical warnings from **one template**. Conversely, an unscheduled CronJob with a broken template emits zero warnings during observation. Track **unique configuration sources** (controller templates/charts/commits) separately from **request counts**.

### 11.3. Minimum Metadata

Each finding should track cluster, namespace, service owner, controller/Pod UID, Git path/commit, policy level/version, violated fields, test timestamp, severity, exception ID, and ticket. Never store raw Secrets or runtime tokens.

### 11.4. Inventory Does Not Mean Unrestricted Read Access

Use read-only collectors with least-privileged RBAC; avoid granting `secrets get/list` when only PodSpecs and controller metadata are needed. For cluster exemptions or audit backends, ask platform admins for redacted metadata.

## 12. Classifying Findings: Turning Warnings into Action

Warnings repeat across common categories:

| Violation Group | Examples | Priority Remediation |
|---|---|---|
| Host privileges | `privileged: true`, `hostPID`, `hostNetwork`, `hostPath` | Ban in app namespaces; isolate system workloads |
| UID/root | Missing `runAsNonRoot`, `runAsUser: 0` | Rebuild image/permissions, test non-root |
| Linux capabilities | Missing `drop: ["ALL"]`, adding `NET_ADMIN` | Drop ALL; add only minimal permitted caps |
| Privilege escalation | `allowPrivilegeEscalation` not `false` | Set `false`; check startup/setuid assumptions |
| Seccomp | Missing/`Unconfined` | `RuntimeDefault`; test syscalls |
| Volume types | Direct `hostPath` or unlisted volumes | Standard PVC/CSI/`emptyDir`/Secret; review backends |
| Init/sidecars | Auxiliary container lacking `securityContext` | Fix each container template |
| OS-specific | Linux fields misapplied to Windows, HostProcess | Align with PSS version/OS and node config |
| Policy drift | Namespace label downgraded, chart dependency shifted | RBAC/approvals, pin releases, reconcile |
| Unknown policy source | Violation from non-PSA webhook | Identify exact policy engine and ID |

### 12.1. Prioritize by Risk, Not Volume Alone

One Pod mounting `hostPath` to a runtime socket outranks 200 replicas missing `runAsNonRoot` because host compromise expands blast radius drastically. Rank severity by host exposure, credential/data sensitivity, exploitability, and service tier.

### 12.2. Prioritize by Fixability

- **Quick config fix:** add `RuntimeDefault` seccomp, no privilege escalation, and `drop ALL` if app-compatible.
- **Image rebuild:** fix `USER`, file ownership, startup scripts.
- **Architecture change:** daemon needs host networking or `hostPath`; separate namespace/node role.
- **Platform dependency:** CSI/CNI/monitoring chart needs a vendor-supported release.
- **Policy exception:** proven special requirement backed by compensating controls.
- **False attribution:** warning came from a different request or policy version; re-verify evidence.

### 12.3. Closing Findings Requires Evidence

Never close a ticket just for "adding YAML fields". Prove rendered manifests pass the target PSS version, admission tests PASS, new Pods launch cleanly, and application functionality holds.

## 13. Pinpointing Root Causes from Security Warnings

Simulated warning:

```text
Warning: would violate PodSecurity "restricted:latest":
  allowPrivilegeEscalation != false
  unrestricted capabilities
  runAsNonRoot != true
  seccompProfile
```

Exact warning text varies by Kubernetes version and request type; never hardcode example strings as a rigid protocol.

### 13.1. Missing `runAsNonRoot`

For Linux Restricted, configure non-root properly at Pod/container level and avoid `runAsUser: 0`. Images writing to `/root` or binding low ports may need adjusted Dockerfiles, users/groups, data directories, and probes.

### 13.2. Missing `drop ALL`

In Linux Restricted, containers must set `capabilities.drop: ["ALL"]` and only add PSS-allowed capabilities, typically `NET_BIND_SERVICE` if needed. Baseline lacks this mandatory `drop ALL`.

### 13.3. Missing `allowPrivilegeEscalation: false`

Set on each applicable container's `securityContext`. Never assume fixing the main container automatically fixes init/sidecar/ephemeral containers.

### 13.4. Missing Seccomp Profile

`RuntimeDefault` is normally the simplest choice for apps, yet must be tested on live nodes/runtimes. `Localhost` requires valid pre-provisioned profiles on nodes. Never switch to `Unconfined` to "silence warnings".

### 13.5. Never Ignore Auxiliary Container Notices

Warnings pinpoint violating fields, yet don't always name the originating Git source file. Trace the Pod back to its controller, rendered chart/overlay, and image artifact to fix the real source.

## 14. Fixing at Source: Image, Pod Template, Chart, and GitOps

### 14.1. Restricted Linux `securityContext` Sample

```yaml
# FRAGMENT SAMPLE: place inside the appropriate container block.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
```

**Important Note:** `seccompProfile` and `runAsNonRoot` can live at Pod level and inherit per rules; `allowPrivilegeEscalation` and `capabilities` belong at container level. This snippet places valid fields at container level; align with real PodSpec/container structure.

### 14.2. Why Not Auto-Remediate by Injecting Everything?

- Images may fail to run non-root.
- Networking may depend on current capabilities.
- `RuntimeDefault` seccomp may block a legacy app syscall.
- PVC permissions may need `fsGroup`/StorageClass coordination.
- Debug tools or init tasks may require architectural changes.
- Mutating webhooks may alter specs contrary to publisher intent.

Auto-suggesting patches helps; **blindly mutating production workloads without testing** breaks functionality and blurs accountability.

### 14.3. Fix Helm/Kustomize Before Touching Running Pods

Pods managed by Deployments/Helm revert to stale templates on recreation, reintroducing violations. Fix chart values, bases/overlays, and GitOps repos, then render and test.

### 14.4. Separate Additional Hardening from PSS Requirements

`readOnlyRootFilesystem: true`, `automountServiceAccountToken: false`, resource limits, NetworkPolicy, image digests/signatures, and Secrets RBAC are valuable controls, yet **not all are mandatory under PSS Restricted**. Never misattribute a PSS warning to them.

## 15. CI Advisory Phase Before CI Blocking

Warning phases span both the Kubernetes API server and CI/CD pipelines to catch issues early.

### 15.1. Gate Architecture

```mermaid
flowchart LR
    Git["Git / pull request"]
    Render["Render Helm/Kustomize"]
    Validate["Schema and PSS policy test"]
    Annotate["Advisory findings + owner"]
    Stage["Staging admission and rollout"]
    Signoff["Security/SRE release decision"]
    Enforce["Production enforced admission"]
    Observe["Audit and runtime verification"]
    Git --> Render --> Validate --> Annotate --> Stage --> Signoff --> Enforce --> Observe
```

### 15.2. CI Advisory

- Render every Pod template variant intended for deployment.
- Run policy-as-code targeting Restricted at a compatible pinned version.
- Report findings by file/template/field rather than vague single-line warnings.
- Create issues with owners, SLAs, and exception rationales.
- Surface unresolved violations **without failing** pipelines during the approved inventory phase.

### 15.3. CI Blocking

Once coverage and remediation meet thresholds, turn rules into hard gates on protected branches or promotion jobs. This stops bad manifests before production, yet **does not replace cluster admission**; users with direct API access can still bypass CI unless PSA/webhooks enforce.

### 15.4. Do Not Equate Static Linting with Runtime Readiness

YAML carrying a valid `securityContext` can pass admission and still crash due to filesystem permissions. CI needs integration tests; staging must check startup, probes, app behavior, storage, and image pulls.

### 15.5. Guardrails for Untrusted Pull Requests

Never expose production credentials, admin kubeconfigs, or registry push tokens to untrusted fork/PR jobs just to "test policy". Use static/offline policy checks or isolated test clusters with read-only/limited identities.

## 16. Server-Side Dry-Run: Helpful Tool with Limits

`kubectl apply --dry-run=server` sends requests to the API server to evaluate validation/admission without persisting objects where supported. It tests policies safely before creating real resources.

Example in a lab namespace:

```bash
# Use only credential-free lab manifests.
kubectl apply --dry-run=server -f pod-restricted.yaml
```

### 16.1. What It Checks

- Schema/API server validation.
- Certain admission decisions per cluster configuration.
- Applicable PSA warnings/denials for the submitted request.
- Validating webhooks/policies supporting dry-run.

### 16.2. What Dry-Run Does Not Prove

- That the image can actually be pulled.
- That the scheduler/nodes can place the Pod.
- That the runtime supports seccomp/LSM profiles.
- That app processes have proper filesystem permissions.
- That the Deployment controller will succeed later creating child Pods.
- That service readiness or SLOs stay intact.
- That dry-run-incompatible webhooks behave like production.

### 16.3. Do Not Mistake Deployment Dry-Run for Pod Creation Dry-Run

PSA may warn on controller templates while enforcing primarily on Pod admission. To test thoroughly, run **direct Pod tests** in staging/labs followed by live controller rollouts in authorized environments.

### 16.4. Pinpoint the Exact Error Source

A `Forbidden` dry-run can come from RBAC, PSA, an image policy webhook, or another control. Read error details, request resource, and policy ID rather than assuming PSS Restricted caused every failure.

## 17. Measuring Warning Effectiveness: Metrics More Meaningful Than Raw Counts

### 17.1. Metrics to Track

| Metric | Recommended Definition | Misinterpretation Risk |
|---|---|---|
| Coverage | % of workloads/templates tested against target policy | Counting only Running Pods misses CronJobs |
| Unique violations | Distinct non-compliant templates/commits | Do not confuse with per-replica event spam |
| Severity distribution | Host access/root/seccomp/volumes grouped by risk | Not all missing fields carry equal impact |
| Ownership | % of findings with owner and due date | Orphan tickets make warnings useless |
| Time to remediate | Finding age from detection to verified fix | Do not close merely on PR merge |
| Regression rate | Previously passing templates now failing | Chart/dependency upgrades can reintroduce issues |
| Admission deny rate | Requests rejected by enforce per level/reason | Spikes may reflect bots retrying bad specs |
| Staging rollout success | % of workloads newly created and Ready in staging | Do not infer from dry-run alone |
| Exception count/age | Active exceptions and lifetimes | Long-lived exceptions create blind spots |
| Audit ingest coverage | % of clusters/namespaces with healthy audit ingestion | Missing data does not mean zero violations |

### 17.2. Never Chase "Zero Warnings" by Silencing Alerts

Lowering `warn` from Restricted to Privileged drops warning counts to zero without lowering risk. KPIs must keep **target policy, version, and coverage** in the denominator, not raw event rates alone.

### 17.3. Cross-Check Across Two Independent Sources

Pair **static/CI rendered manifest checks** (full template coverage) with **admission audit/warnings** (live request behavior). Differences expose deployment paths bypassing CI or stale workloads that haven't recreated Pods.

## 18. Designing Warning Dashboards Without Leaking Sensitive Data

Good dashboards answer: who owns the violation, what needs fixing, which level can block safely, and when to promote modes.

### 18.1. Fields to Include

- Cluster, namespace, tier, owner, and contact.
- Target PSS level/version/mode.
- Workload kind/name/template revision, Git commit/chart version.
- Violation category/field and severity.
- Last seen, count, distinct template ID, and rollout status.
- Ticket, remediation PR, exception ID/expiry.
- Policy test result and date of last clean full test.
- Pending blockers: image rebuild, node/runtime profile, CSI/host agent.

### 18.2. Separate Operational Metrics from Sensitive Data

Exclude API tokens, raw Kubernetes Secret `data`, Docker registry passwords, private keys, environment dumps, full command args, or secret-bearing stdout from dashboards. Even though PSA warnings inspect Pod configs, annotations/image paths can still be sensitive; enforce RBAC and retention limits.

### 18.3. Monitor Namespace Label Changes

Audit data is trustworthy only if policies aren't quietly weakened. Alert on unusual edits to `pod-security.kubernetes.io/enforce`/`*-version`, capturing actor, approval ID, and before/after values.

## 19. Assessing Enforcement Risk on High-Availability Workloads

The warning phase must assess **when the next Pod will be created**, not merely current health.

### 19.1. Events Triggering Pod Creation

- Rolling Deployment updates.
- HPA/VPA autoscaling or manual replica changes.
- Node reboots, evictions, spot/preemptible node losses.
- StatefulSet recreations or PVC migrations.
- Scheduled Jobs/CronJobs.
- Manual restarts or Pod deletions.
- CI/CD hotfix deployments.
- Ephemeral debug container admissions.
- Disaster recovery restores or region failovers.

### 19.2. Why Green Legacy Pods Are Not Enough

Once a namespace enforces `restricted`, old Pods keep running. During a scale-out, the ReplicaSet tries creating new Pods and gets rejected. App throughput dashboards may look fine initially even as capacity margins collapse. Inspect rollout/scheduling events and test planned cold paths.

### 19.3. Stage by SLO Tier

- **Dev/test:** apply target policy and static checks early while allowing experimentation.
- **Staging:** enforce target early; run integration and recovery drills.
- **Canary production:** selected namespace/service/tier with tested rollback.
- **Expanded production:** promote once coverage passes, zero unowned violations remain, and incident runbooks are rehearsed.

### 19.4. Never Use Rollout SLOs to Excuse Critical Flaws

If `privileged`/`hostPath` appears without business justification, block it quickly under Baseline or complementary controls. Observation mode supports controlled migration—not endless tolerance of obvious vulnerabilities.

## 20. GO/HOLD Checklist Before Enforcing

### 20.1. Minimum Evidence

1. Full inventory of namespaced workloads, controllers, CronJobs, and critical sidecars.
2. Effective namespace and cluster PSA settings/exemptions documented.
3. Every violation assigned an owner, remediation/exception, and severity.
4. Target policy level/version pinned, or `latest` upgrade plan tested.
5. Rendered templates in Git/Helm/Kustomize pass policy checks.
6. Direct Pod admission positive/negative tests pass in staging.
7. Controller-created Pods and rollouts succeed live.
8. Node replacement/scale-out/DR tested with approved images and credentials.
9. Runtime non-root, filesystem, seccomp, probes, networking, and storage verified.
10. Platform agents needing host access isolated in dedicated namespaces/exceptions.
11. Audit ingestion/alerting and rollback plans ready.
12. Label-mutation RBAC restricted with change tracking.

### 20.2. Decision Matrix

| Status | Condition | Action |
|---|---|---|
| **GO** | Coverage/functional tests pass; zero unapproved critical blockers | Promote enforce via canary/phases |
| **HOLD** | Unclassified violations, missing evidence, or platform dependencies remain | Continue warn/audit and deadline-driven remediation |
| **REMEDIATE NOW** | Dangerous host privileges or high data exposure found | Block narrowly upfront and trigger incident/change response |
| **ROLLBACK** | High-impact rollout failures occur after enforcing | Execute **approved** manifest/policy rollback and preserve evidence |

Never fabricate "zero warnings" by downgrading the target policy. Exceptions must be audited, timeboxed, and paired with compensating controls.

## 21. Restricted Linux Pod Sample as Target Baseline

A transition needs a concrete reference manifest **satisfying core PSS Restricted controls**, rather than vague descriptions.

```yaml
# ILLUSTRATIVE/TRAINING ONLY — use approved images and digests in live deployments.
apiVersion: v1
kind: Pod
metadata:
  name: restricted-lab-good
  namespace: training-policy
  labels:
    app: restricted-lab-good
spec:
  os:
    name: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      imagePullPolicy: IfNotPresent
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

### 21.1. PSS Controls vs. Non-PSS Hardening

- `runAsNonRoot: true` with non-zero `runAsUser`: satisfies non-root rules where applicable.
- `allowPrivilegeEscalation: false`: blocks Linux privilege escalation paths.
- `capabilities.drop: ["ALL"]`: mandatory in Linux Restricted.
- `seccompProfile.type: RuntimeDefault`: valid and widely compatible option.
- No host namespaces, `hostPath`, `privileged`, or `hostPort`: complies with corresponding controls.
- `readOnlyRootFilesystem: true`: extra hardening, **not a mandatory PSS Restricted requirement**.
- `automountServiceAccountToken: false`: trims unnecessary API token exposure, **outside PSS**.
- CPU/memory requests/limits: resource governance, **outside PSS**.

### 21.2. Not Proof the Application Runs Healthy

`pause` is for lab validation; real app images may need specific UIDs, writable volumes, ServiceAccount API tokens, or ports. Test real application behavior. Production must pin approved digests and enforce separate image signer/SBOM/vulnerability policies.

### 21.3. When a Pod Passes PSS Yet Fails at Runtime

If filesystem permissions or seccomp profiles crash the process, fix it at the runtime layer rather than downgrading `warn=restricted` to `privileged`. Adjust image ownership, mount permissions, or approved profiles and re-test.

## 22. Example Pod Valid Under Baseline Yet Emitting Restricted Warnings

To illustrate **warning vs. blocking**, use a minimal Pod requesting no host privileges while omitting Linux hardening fields.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-lab
  namespace: training-policy
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: false
```

### 22.1. Prediction in a Transition Namespace

With `enforce=baseline`, `warn=restricted`, and `audit=restricted`, this Pod **may be admitted** if it satisfies all other Baseline rules, while emitting warnings for missing Linux Restricted non-root/no-escalation/capability-drop/seccomp settings.

### 22.2. Never Use This Pod as a Production Standard

This sample **deliberately omits controls** to generate lab signals. Never deploy it with real data, and never treat a Running Pod as Restricted compliance proof.

### 22.3. Switching to Enforce Restricted

Under `enforce=restricted`, this exact manifest is rejected on **new creations**, even if an identical Pod has been Running beforehand. Check error sources and policy versions.

## 23. Example Pod Rejected by Enforce Baseline

A Pod declaring `hostPath` and `hostPID` to verify denial behavior; use strictly with server-side dry-runs in labs.

```yaml
# DO NOT CREATE A LIVE POD.
apiVersion: v1
kind: Pod
metadata:
  name: rejected-hostaccess-lab
  namespace: training-policy
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
```

### 23.1. Expected Outcome

Under `enforce=baseline` or `restricted`, PSA rejects it citing `hostPID` and `hostPath`. Failure due to RBAC or a missing file is **not** proof PSA worked.

### 23.2. Never Test by Downgrading Policy to Privileged

Test PSS via dry-runs or dedicated lab namespaces with appropriate enforcement. Switching a real namespace to Privileged just to spawn a dangerous Pod is unacceptable testing practice.

## 24. Enforce vs. Warn on Deployments: Crucial CI Lesson

A `payments-api` Deployment has a Pod template missing `seccompProfile`. When applied:

1. API server may accept the Deployment object.
2. PSA warn/audit may emit findings on the template.
3. ReplicaSet controller attempts to create new Pods.
4. PSA `enforce=restricted` rejects Pod creation.
5. Deployment shows desired replicas > 0 with available replicas 0.
6. Anyone checking only `kubectl apply` success misses the outage.

### 24.1. Responsibility Chain

```mermaid
sequenceDiagram
    participant D as Developer/CI
    participant A as API server + admission
    participant C as Deployment/ReplicaSet controller
    participant E as Events/Audit
    D->>A: Apply Deployment with Pod template
    A-->>D: Saved; optional warning on template
    A->>E: Audit annotations if configured
    C->>A: Create Pod from template
    alt Pod violates enforced PSS
        A-->>C: Forbidden (PodSecurity violation)
        C->>E: FailedCreate event / controller status
    else Pod accepted
        A-->>C: Pod stored
        C->>E: Pod readiness / rollout status
    end
```

### 24.2. Checking the Right Outcomes

CI/CD must verify:

- Manifest/policy checks on rendered Pod templates.
- API admission responses/warnings on apply.
- ReplicaSet/Job controller events.
- New Pods actually created.
- Pod status and readiness probes.
- Runtime behavior and application SLOs post-rollout.

### 24.3. Recording Active Versions

If warnings come from `restricted:v1.34` while enforce runs `baseline:v1.34`, reports must state both clearly. Later label edits can change outcomes on future Pod creations.

## 25. Integrating Cleanly into GitOps Without Drift

GitOps manages namespaces, workloads, and policies under version control—an ideal place to turn warn/audit findings into reviewed fixes.

### 25.1. Recommended Workflow

- Link issues/tickets to namespace, controller, rendered manifest, and policy version.
- Open PRs fixing images/Pod `securityContext`/volume types in the source of truth.
- CI renders all overlays/environments and runs policy checks.
- Security reviewers check privilege diffs and unknown dependencies.
- Merge to protected branch; GitOps reconciles staging.
- Verify Pod creation, readiness, and auditing.
- Promote to production once gates pass.
- Monitor policy drift and exceptions.

### 25.2. Warnings Must Reach Those Who Can Fix Them

Ephemeral warnings printed in an operator's terminal that vanish in 24 hours achieve little. Pipelines should emit structured findings or report links assigned to owners—while deduplicating so per-replica events do not spam duplicate tickets.

### 25.3. Protect Namespace Labels Like Policy Code

Application PRs must never downgrade `enforce=restricted` to `privileged` or roll `*-version` backward to bypass checks. Namespace policy changes require CODEOWNERS/platform approvals, restricted direct-edit RBAC, and auditing of all live mutations.

## 26. Managing Exceptions Before Full Restricted Enforcement

Not every legacy workload transitions overnight. Yet exceptions must never become "one shared Privileged namespace for tricky apps".

### 26.1. Minimum Exception Record

| Field | Content |
|---|---|
| Exception ID | Unique auditable identifier |
| Owner/approver | Service owner + security/platform reviewer |
| Scope | Cluster/namespace/workload/image digest/node pool |
| Violation | Exact field and reason |
| Risk | Host access, secrets, network/data exposure |
| Compensating controls | RBAC, node isolation, signed images, monitoring |
| Planned removal | Deadline, remediation PR, and review cadence |
| Verification | Tested under target policy/exception path |
| Detection | Audit/alerts if another workload reuses the exception |

### 26.2. Exception Categories

- **Temporary legacy app:** deadline to rebuild image/chart, keeping Baseline enforce and Restricted warn/audit.
- **System agent needing host privileges:** isolated platform-managed namespace, dedicated Pod policy, and node trust boundaries.
- **Emergency/break-glass:** short-lived identity, incident ticket, review, and revocation.
- **Vendor tool lacking Restricted support:** compatibility roadmap or replacement plan; never open-ended without an owner.

### 26.3. Understanding PSA Exemptions

PSA supports admission-level exemptions by username, `runtimeClass`, or namespace. Exemptions skip all applicable PSA checks and are highly sensitive—never a simple Pod annotation. Evaluate cluster blast radius and apply compensating controls.

### 26.4. Do Not Abuse Indefinite "Audit-Only" as a Default Exception

An owned, timebound violation differs sharply from leaving a namespace at `enforce=privileged` forever. Migration reports must track remaining days and approvers rather than treating low warning counts as permission to ignore risk.

## 27. When Exceptions Are Mandatory: System Agents and Node-Level Operations

Network plugins, storage agents, node diagnostics, and host monitors may require settings beyond Baseline/Restricted.

### 27.1. Review Questions

1. Why does the Pod need `hostNetwork`, `hostPID`, or `hostPath`?
2. Can a read-only API/interface replace it?
3. Is `privileged: true` required, or do specific narrow permissions suffice?
4. Are runtime sockets, kubelet credentials, or host secrets exposed?
5. Can it run in an isolated node pool/namespace/RuntimeClass?
6. Does the image have pinned digests, signers, provenance, and approved repo?
7. Is the ServiceAccount least-privileged?
8. Are network egress and external endpoints restricted?
9. Who holds permission to patch the DaemonSet and namespace policy?
10. Is auditing/monitoring sufficient for the host-access impact?

### 27.2. Role of Warn/Audit on System Workloads

Restricted warnings in a system namespace may be expected rather than deleted blindly. However, document **exactly which fields are approved exceptions**, alert on any new violations, and withhold privileges beyond vendor/architectural requirements.

### 27.3. Never Turn Exceptions into "Open Once, Anyone Can Use"

Just because a namespace belongs to Platform does not mean all service teams may launch Pods inside it. Maintain strict RBAC and namespace tenant isolation.

## 28. Rolling Back When Newly Enabled Enforce Causes Impact

Safe rollbacks prioritize **rolling back manifests/images/charts** to compliant revisions. Lowering admission policy is riskier and demands strict approval and bounds.

### 28.1. Rollback Runbook on Rollout Denial

1. Halt further rollouts; never delete healthy Pods before assessing.
2. Identify namespace policy level/version and denied fields.
3. Identify caller/CI/controller, Git commit, and source chart.
4. Check Pod template and prior known-good revisions.
5. If feasible, fix/roll back the manifest to satisfy active enforcement.
6. Otherwise, if outage is severe, trigger emergency approval with minimal scope/time and tight monitoring.
7. Preserve audit events and rollout history; never erase evidence.
8. Re-test new Pod creation, readiness, scale-out, and node replacement.
9. Reconcile namespace labels/permissions and revoke emergency access.
10. Write postmortem and add negative regression tests.

### 28.2. Why Lowering Policy Is Risky

If `enforce=restricted` drops to `privileged`, another actor may create `privileged`/`hostPath` Pods during that gap. Restoring the label does not evict Pods spawned in the meantime, creating an **exposure window** requiring investigation.

### 28.3. Check Versions During Rollbacks Too

Pinning `v1.34` behaves differently from `latest`. When rolling back a single mode/version, verify metadata and decision logs align without creating unintended mismatches across enforce/warn/audit.

## 29. Bypass Paths Against Warnings and Enforcement to Guard

Even with well-deployed PSA, the threat model must include actors able to edit policies or bypass API flows.

| Vector | Risk | Control |
|---|---|---|
| `patch/update namespaces` | Downgrading enforce or changing versions | Platform RBAC, policy locks, auditing |
| `create/patch Pods` | Submitting risky PodSpecs | PSA/validating admission |
| `patch Deployments` | Changing templates post-CI | GitOps, admission, auditing |
| `pods/ephemeralcontainers` | Attaching high-privilege debuggers | RBAC, PSA, debug image policy |
| Cluster admission exemptions | Namespace/identity bypasses PSA | Admin-only review, auditing, tight scope |
| Node/SSH/SSM | Manipulating runtime outside API | PAM/JIT, node isolation |
| Docker/containerd sockets | Host/runtime takeover | Ban for apps, socket ACLs |
| RuntimeClass/OS features | Invalidating policy assumptions | Node policies and versioned tests |
| Missing audit backend | Blind spots hiding findings | Telemetry SLOs, gap alerts |
| Untrusted CI jobs | Altering manifests/tokens | Protected branches, scoped identities |

### 29.1. Never Assume "Warnings Alone Are Enough"

A user permitted to downgrade Namespace levels can launch dangerous Pods and flip labels back. Guard the warn/audit phase with RBAC and policy-change alerts alongside app remediation.

### 29.2. Admission Cannot See Off-API Actions

If a node admin uses a container runtime socket directly on the host, PSA cannot intercept it. Maintain node hardening, auditing, and runtime controls.

## 30. Operational Controls When Tightening Policies

### 30.1. Separate Label-Edit Rights from App Deploy Rights

App deployers should not hold `patch namespaces` or edit admission exemptions by default. Policy owners/security reviewers and deployment owners have separate duties.

### 30.2. Never Share Accounts for Emergency Changes

Use individual identities, MFA, JIT access, and ticketed justification; audit who changed modes/versions and when. Shared admin kubeconfigs erase accountability and leak credentials into CI artifacts.

### 30.3. Maintenance Ownership

- **Platform team:** admission config, namespace labels, cluster policy versions.
- **Application owner:** image/container `securityContext` and chart templates.
- **Security:** risk severity, exceptions, guardrails, and audit alerts.
- **SRE:** rollout readiness, SLOs, incident response, and rollbacks.
- **CI/GitOps team:** sources of truth, policy-as-code gates, and protected deployments.

### 30.4. Never Copy One Restricted Template Blindly Without Testing

Apps vary in PVC needs, writable caches, ephemeral debugging, and OS configs. Restricted sets mandatory controls, yet deployed manifests must fit live runtime/nodes and legitimate workloads; functional testing post-hardening is mandatory.

## 31. Combining Cluster Warnings and CI Warnings: Different Coverage

### 31.1. CI Sees Deployment Intent

Rendering charts/manifests from Git commits lets policy scanners inspect many variants pre-cluster—catching CronJobs idle for weeks or rarely used DR overlays.

Yet CI sees only **what traverses the pipeline**. Direct API operators, self-generating controllers/operators, or external charts can bypass current CI checks.

### 31.2. Cluster Audits See Live Activity

PSA warnings/audits capture requests traversing the API server under live admission configs and exemptions, exposing paths CI missed. However, untouched legacy workloads emit no new warnings unless recreated.

### 31.3. Cross-Verification Matrix

| Verification | CI / Static | API Admission | Runtime |
|---|---|---|---|
| YAML schema | Yes | Possibly | No |
| Target PSS level/version | Yes if configured accurately | Yes per effective namespace | Not directly |
| Unsubmitted templates | Yes if in source | Not necessarily | Running Pods observable |
| Direct API edits outside GitOps | No | Yes | Consequences observable |
| Image pull and startup | Uncertain | Does not check startup | Yes |
| File ownership/permissions | If image-tested | Does not verify fully | Yes |
| SLO and business logic | If integration-tested | No | Yes |
| Admission exceptions/bypasses | Requires platform config | Reflected on live requests | Does not explain alone |

### 31.4. Verification Goal

A policy is ready to enforce when **source manifests + API admission + runtime verification** align cleanly. Any missing source must read `UNKNOWN`/`NOT TESTED`, never PASS.

## 32. Additional Policy Engines: Warn, Audit, and Dry-Run Semantics Differ

Beyond PSA, organizations use `ValidatingAdmissionPolicy`, validating webhooks, or policy engines for image allowlists, signers, labels, host settings, capabilities, or Secret references.

### 32.1. Warnings in Other Mechanisms

- `ValidatingAdmissionPolicy` uses binding actions such as `Deny`/`Warn`/`Audit` per Kubernetes API version.
- Validating webhooks allow/deny and return warnings per implementation; `failurePolicy` governs connection/webhook errors, **never** turning a valid `Deny` into `Warn`.
- Kyverno and Gatekeeper expose version-specific audit/background/validation/reporting modes; never assume they behave identically to PSA.

### 32.2. Never Deploy Production Policies from Mock YAML

This snippet expresses **intent**, not an applyable schema:

```yaml
# POLICY-INTENT PSEUDOCODE — DO NOT apply directly.
policy_rollout:
  target: "pods with high privileges"
  observation:
    advisory: true
    audit: true
  enforcement:
    enabled_for:
      - canary-namespaces
  require:
    - owner
    - evidence_of_remediation
    - expiry_for_exceptions
  report:
    - namespace
    - workload_template
    - policy_version
    - violation_fields
```

Real implementations require the official versioned schema of your chosen engine; restrict webhook/binding edits strictly to platform/security owners.

### 32.3. Do Not Confuse `failurePolicy: Ignore` with "Warn Only"

Webhook `failurePolicy` handles situations where the webhook **is unreachable or errors out**, not normal policy findings. For audit-only phases, use the engine's dedicated audit/reporting actions.

### 32.4. Fail-Open or Fail-Closed?

For supply-chain or privileged-host policies, fail-open creates bypass windows during outages, whereas fail-closed can trigger outages when webhooks fail. Review availability, timeouts, replica counts, auditing, and game days before production enforcement. **Built-in PSA** has different availability/trust boundaries from external webhooks—never apply identical deployment assumptions to both.

### 32.5. Image Rules Warnings Differ from PSS Warnings

A Pod with valid `seccompProfile` and non-root may still use an unsigned image. PSS does not warn on image signing/registry ACLs by default. Tag findings with exact policy engine and policy ID so teams fix the right thing.

## 33. Distinguishing YAML Fixes from Architectural Changes

### 33.1. Issues Typically Fixed in Manifests

- Missing `seccompProfile.type: RuntimeDefault`.
- Missing `allowPrivilegeEscalation: false`.
- Missing `capabilities.drop: ["ALL"]`.
- `securityContext` placed on Deployment metadata instead of Pod template.
- Sidecar lacking valid `runAsNonRoot`.
- Namespace `warn-version` mismatched with target release.

Even YAML fixes require live process and manifest testing rather than blind auto-applies.

### 33.2. Issues Needing Image Rebuilds

- `USER root` because entrypoint touches root-owned files.
- Runtime setup scripts writing to `/etc` or `/usr`.
- Applications binding low ports on legacy security assumptions.
- Caches/logs lacking writable directories for the new UID.

Fix Dockerfiles, ownership, and execution models at build time; never raise runtime privileges to compensate.

### 33.3. Issues Needing Architectural Changes

- Daemons needing `hostNetwork`, `hostPID`, or `hostPath`.
- Workers needing runtime sockets to manage other containers.
- Agents reading filesystems across multiple Pods on a node.
- Apps wanting `privileged` for kernel modules or host devices.

These belong to platform/node administration and should be isolated outside business application namespaces. Warnings serve as prompts to review architecture and trust boundaries.

## 34. Real-World Scenario 1: Helm Chart Update Injects a New Sidecar

**Event:** Payments uses chart `v2`. In the new release, the vendor adds a telemetry sidecar; the main app passes Restricted yet the sidecar lacks seccomp and capability drops.

### 34.1. Observations

- PR only bumped the chart version.
- CI checked the main app Dockerfile without rendering full chart variants.
- Staging namespace `warn=restricted` emitted warnings.
- Production still runs `enforce=baseline`, letting the chart deploy.
- Switching to `enforce=restricted` immediately would deny new Deployment Pods.

### 34.2. Proper Fix

1. Render the Helm chart with production values.
2. Locate the sidecar container in `spec.template.spec`.
3. Configure vendor-supported `securityContext` on the sidecar.
4. Test UID, writable mounts, and profile compatibility.
5. Run static PSS checks, server dry-runs, and real staging rollouts.
6. Promote enforcement only after all template variants pass.
7. Pin chart versions in release lock processes.

### 34.3. Lesson

Warnings work best when linked straight to **rendered artifacts** and dependency owners rather than source Dockerfiles alone.

## 35. Real-World Scenario 2: Enforce Succeeded, Yet Outage Hits After Node Loss

**Event:** Namespace `payments` switched to `enforce=restricted`. All old Pods kept Running. After a node failure, the ReplicaSet attempts recreating Pods and fails due to a `runAsUser: 0` init container.

### 35.1. Root Cause

Pod Security Admission does not delete pre-existing Pods on policy changes. Only **new Pod creations** face active enforcement. The team checked "current Pods healthy" rather than "Pod templates can recreate".

### 35.2. Remediation

- Use `warn/audit=restricted` and inventory init containers beforehand.
- Test staging rollouts/rescheduling and recovery paths.
- Fix permission handling: `fsGroup` where supported, build images with proper ownership, or controlled migration jobs.
- Monitor ReplicaSet events and desired/available replicas.
- During production incidents: roll back manifests if possible, preserve audit evidence, and use approved emergency exceptions only when strictly required.

### 35.3. Lesson

"Zero warnings" readiness must prove **workloads can recreate after node failures/DR**, not just show low live warning counts.

## 36. Real-World Scenario 3: Team Edits Namespace Policy to Hide Warnings

**Event:** Seeing heavy Restricted warnings in CI, a team switches Namespace `warn=privileged` or lowers `enforce` to make dashboards "green".

### 36.1. Governance Failure

Changing the measurement target shrinks finding counts while Pods retain risky privileges. Users holding namespace-label edit rights can also launch privileged Pods while policy is weak and keep them running once raised back.

### 36.2. Safeguards

- Manage Namespace labels inside protected GitOps repos.
- Restrict `patch/update namespaces` via RBAC.
- Alert on any `pod-security.kubernetes.io/*` edits with actor/ticket.
- Detect policy drift against desired baselines.
- Maintain independent audit/CI baselines rather than relying on one dashboard.
- Review any Pods spawned during downgraded-policy windows.

### 36.3. Lesson

Never accept "fewer warnings" achieved by weakening check definitions. Aim for **verified risk reduction** under consistent target policies/versions.

## 37. Lab A — Reading Effective PSA Modes Without Altering the Cluster

> **Lab type:** read-only, suited for training clusters. Do not read Secrets or alter namespace labels.

### 37.1. Goal

Determine levels/versions of enforce, warn, and audit modes; distinguish namespace labels from cluster-wide defaults/exemptions.

### 37.2. Observation Commands

```bash
kubectl get namespace training-policy --show-labels

kubectl get namespaces \
  -L pod-security.kubernetes.io/enforce \
  -L pod-security.kubernetes.io/warn \
  -L pod-security.kubernetes.io/audit

kubectl auth can-i patch namespaces
kubectl auth can-i create pods -n training-policy
```

If `training-policy` does not exist, `NotFound` returns; do not create/edit namespaces in this read-only lab.

### 37.3. Results Table to Complete

| Attribute | Observed Value | Source |
|---|---|---|
| Cluster version | ... | Platform metadata |
| Namespace enforce | ... | Namespace labels/cluster default |
| Namespace warn | ... | Namespace labels/cluster default |
| Namespace audit | ... | Namespace labels/cluster default |
| PSS version per mode | ... | Labels/admission configuration |
| Relevant exemptions | ... | Platform owner |
| Permission to patch Namespace? | yes/no | `can-i` |
| Audit backend active? | verified/unknown | Platform telemetry |

### 37.4. Questions and Answers

**If a Namespace lacks a `warn` label, can we confirm the cluster emits zero warnings?** No; inspect admission defaults and effective configuration rather than inferring from one absent label.

**What risk arises if users hold `patch namespaces`?** They can alter policy levels/versions; review permissions, approvals, and auditing.

## 38. Lab B — Configuring a Transition Namespace in a Sandbox

> **Lab type:** namespace configuration change. Use only a fresh learner-owned namespace; never touch production or system namespaces.

### 38.1. Preparation

Confirm namespace creation rights, avoid colliding with other groups' namespaces, verify cluster PSA support, and check for disabling exemptions. If the lab cluster already created the namespace, skip creation instead of deleting existing resources.

```bash
# Strictly in an authorized lab cluster.
kubectl create namespace training-policy

kubectl label namespace training-policy \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

`kubectl create namespace` may return AlreadyExists; never delete and recreate namespaces to retry. Record the active cluster context per approved lab procedures beforehand.

### 38.2. Verification

```bash
kubectl get namespace training-policy --show-labels
kubectl -n training-policy get pods
```

Record active levels and policy versions. If the cluster uses custom admission configs, confirm effective settings with the platform owner.

### 38.3. Expected Outcome

- Enforce Baseline blocks dangerous host privileges per PSS.
- Warn/Audit Restricted catches Pods falling short of Restricted on applicable requests.
- Setting labels alone does **not** prove all workloads are ready for Restricted.
- Never run these commands against namespaces shared with other users.

## 39. Lab C — Negative Test: Baseline Rejects `hostPID` Pod

> **Lab type:** **server-side dry-run** only; never create a live `hostPID` Pod.

### 39.1. Test Manifest

Save `bad-hostpid.yaml` in your isolated lab workspace:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bad-hostpid
  namespace: training-policy
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

### 39.2. Test Request

```bash
kubectl apply --dry-run=server -f bad-hostpid.yaml
```

### 39.3. Observations to Make

- Which namespace received the request?
- Does the denial cite `PodSecurity` and `host namespaces`?
- Does the client also show warnings from `warn=restricted`?
- If rejected with RBAC `Forbidden`, does that prove PSA worked?
- If `NotFound` appears for namespace/file, what kind of error is that?

### 39.4. Answers

When `enforce=baseline` applies without exemptions, `hostPID: true` Pods are rejected. RBAC Forbidden, missing files, missing namespaces, or webhook errors **do not** constitute a passing PSS negative test. Record the exact response and effective policy/version.

## 40. Lab D — Baseline Permits While Restricted Warns

> **Lab type:** server-side dry-run; no live Pod creation required.

### 40.1. Purposely Incomplete Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-incomplete
  namespace: training-policy
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: false
```

### 40.2. Execution

```bash
kubectl apply --dry-run=server -f baseline-incomplete.yaml
```

### 40.3. Expected Outcome

Under Baseline enforce and Restricted warn/audit, this Pod can pass Baseline yet **lacks Linux Restricted requirements** such as non-root, no privilege escalation, `drop ALL`, and seccomp. The client may show warnings, while the request is **not rejected solely by Restricted warnings**.

### 40.4. Questions

- If dry-run exits 0 with warnings, is it ready for production?
- If target policy is Restricted, which elements need fixing?
- If no warning appears, what causes could explain it?
- How do you prove `audit` mode also works?

### 40.5. Answers

Never treat Baseline dry-run PASS as Restricted PASS. Verify effective modes/versions, client warning support, and the audit backend. Fix manifests/images at source and re-test. Never cite zero warnings while the audit backend is broken as proof of readiness.

## 41. Lab E — Fixing the Manifest to Meet Restricted and Re-Testing

> **Lab type:** YAML inspection and dry-run; create live Pods only in approved lab namespaces.

### 41.1. Reference Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-good
  namespace: training-policy
spec:
  os:
    name: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

### 41.2. Tasks

1. Run static PSS checks against the target Restricted PSS version.
2. Run `kubectl apply --dry-run=server` in the lab.
3. If authorized, set `enforce=restricted` in the test namespace and test live Pod creation.
4. Check `runAsUser`, `runAsNonRoot`, `capabilities`, and `seccompProfile`.
5. Test image pull and startup separately from admission.
6. Record events, responses, policy versions, and test outcomes.

### 41.3. Answers

Across core Linux PSS properties, this Pod satisfies Restricted for matching policy versions assuming no other violations exist. Still, image startup/registry availability or extra admission plugins could fail; never say "PSS PASS ⇒ healthy workload".

## 42. Lab F — Controller Accepted, Subsequent Pod Creation Fails

> **Lab type:** can be completed fully by analyzing mock events; never deploy to production.

### 42.1. Scenario

A Deployment whose Pod template lacks `capabilities.drop: ["ALL"]` runs in an `enforce=restricted` namespace. Operator runs `kubectl apply` and sees success, yet desired replicas = 2 and available replicas = 0.

### 42.2. Read-Only Investigation Commands

```bash
kubectl -n training-policy get deployments,replicasets,pods

kubectl -n training-policy get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n training-policy describe deployment payments-api
```

### 42.3. Tasks

- Confirm whether a ReplicaSet was created.
- Check for `FailedCreate`/PodSecurity errors.
- Check whether `spec.template.spec` includes full Restricted controls.
- Rule out registry auth or scheduling failures.
- Explain why `kubectl apply` success is not an acceptance criterion.

### 42.4. Answers

Because PSA enforce checks **Pod creation** without necessarily rejecting controller objects upfront, the ReplicaSet fails when spawning Pods. Fix the rendered Deployment template/GitOps source and test Pod creation plus live rollouts rather than trusting apply exit codes.

## 43. Lab G — Merging CI and API Audit Findings into One Backlog

> **Lab type:** mock data table analysis; no access to real logs required.

### 43.1. Mock Data

| ID | Source | Namespace | Workload | Violation | Sightings |
|---|---|---|---|---|---:|
| F01 | CI chart render | `prod-payments` | payments-api | Missing seccomp | 1 |
| F02 | PSA audit | `prod-payments` | payments-api | Missing seccomp | 80 |
| F03 | PSA audit | `prod-orders` | orders-worker | Root init container | 9 |
| F04 | CI only | `prod-orders` | monthly-cleanup CronJob | `hostPath` | 1 |
| F05 | PSA audit | `platform-tools` | node-agent DaemonSet | `hostNetwork` | 6 |

### 43.2. Tasks

1. Group F01+F02 into one template/release issue.
2. Prevent 80 events from turning F02 into "80 bugs".
3. Assign F04 `hostPath` severity by threat model even though the CronJob hasn't run yet.
4. Determine whether F05 is an owned/approved system-agent exception or an unexpected violation.
5. Assign owners, issue IDs, target PSS versions, and remediation deadlines.
6. Define closure criteria: PR merged + rendered policy test PASS + rollout verification.

### 43.3. Sample Outcome

The backlog should capture at least four unique workload issues (`payments`, `orders-worker`, `monthly-cleanup`, `node-agent`), deduplicating F01/F02 into one root issue. Severity depends on host exposure rather than raw event count.

## 44. Lab H — Comparing Version Pinning vs. `latest` Before an Upgrade

> **Lab type:** test matrix design only; never edit production clusters.

### 44.1. Scenario

An `enforce=baseline`, `warn=restricted` namespace uses `latest`; platform prepares a control-plane upgrade. Some Linux workloads use custom AppArmor profiles, and a few Windows workloads need HostProcess.

### 44.2. Tasks

- Record current/target Kubernetes server versions.
- Check PSS diffs between current and target releases in versioned official docs.
- Test rendered Linux and Windows Pods separately.
- Run target PSS static checks and staging `warn`/`audit`.
- Spot new violations caused by policy semantics rather than image changes.
- Assign owners/remediation for chart versions and runtime profiles.
- Consider pinning `warn-version` to the supported target for early observation while `enforce` stays stable.
- Bump `enforce-version` only after tests and SLO gates pass.

### 44.3. Answers

`latest` shifts on cluster upgrades; pinning minimizes surprises yet requires planned bumps. Running Pods do not guarantee new Pod creation will clear the target policy. Always test matching PSS level, version, and OS.

## 45. Lab I — Writing a GO/HOLD Decision from a Mock Dashboard

> **Lab type:** scenario evaluation; no cluster interaction.

### 45.1. Input Report

```text
Target: Restricted v1.N
Enforce now: Baseline v1.N
Warn/Audit: Restricted v1.N

Workload templates inventoried: 120/120
Templates static-tested: 114/120
Unowned findings: 3
Critical hostPath finding: 1
Staging rollout success: 110/114
CronJobs tested: 2/12
Audit backend ingestion: intermittent
Exception reviews overdue: 2
```

### 45.2. Make a Decision

Choose GO, HOLD, or ROLLBACK (if already enforcing); provide rationale and an action plan.

### 45.3. Sample Answer

**HOLD**: coverage is incomplete (6 untested templates), unowned findings remain, 1 critical `hostPath` finding persists, CronJobs are largely untested, audit ingestion is flaky, and exception reviews are overdue. Resolve these blockers and capture clean evidence before enforcing Restricted across the namespace.

### 45.4. Improvement Criteria

- Zero unreviewed critical violations.
- 100% of critical templates/rendered variants tested.
- Staging rollout/scale-out tests pass.
- Audit pipeline healthy or gaps mitigated by compensating controls.
- Exception owners/expiries clear.
- Rollout window, canary, and rollback runbook ready.

## 46. Lab J — Tabletop: Handling an Outage After Enabling Enforce Restricted

> **Lab type:** incident simulation; never alter production policies.

### 46.1. Scenario

After switching a Namespace to `enforce=restricted`, current Pods stay healthy. A node failure forces the controller to create new Pods; they are denied because an init container uses UID 0. Someone immediately proposes downgrading the policy to Privileged.

### 46.2. Group Tasks

1. Confirm PSA denial via ReplicaSet events.
2. Check namespace labels, versions, and exception configs.
3. Locate source manifest/commit and last known-good revision.
4. Find ways to fix init ownership/`fsGroup`/image without lowering policy.
5. If business outage is severe, identify approval paths for emergency changes.
6. Assess the risk of lowering Namespace level—who else could spawn Pods during that window?
7. Define audit evidence and post-restore inspection of newly created Pods.
8. Verify new Pod creation, readiness, service SLOs, and registry auth.
9. Set exception revocation deadlines and postmortem/automated regression tests.
10. Determine why earlier warn/audit missed the unrun init/job path.

### 46.3. Expected Outcome

Reject Privileged as a default fix. Prioritize rolling out a fixed/tested manifest or known-good compliant revision. Any emergency exception must be narrow, approved, timeboxed, audited, and followed up. Feed CronJob/init/DR paths into pre-enforcement test coverage.

## 47. Post-Transition Verification After Moving from Warning to Enforce

Flipping Namespace labels does not finish migration. **Enforcement succeeds only once every Pod creation path actually works.**

### 47.1. Post-Deployment Verification Groups

| Group | What to Observe | Passing Condition |
|---|---|---|
| Namespace metadata | Enforce/warn/audit levels and versions | Matches change record |
| API admission | Pod creation successes and expected denials | Approved level, accurate denial reasons |
| Controllers | ReplicaSet/StatefulSet/DaemonSet/Jobs | Zero unexpected `FailedCreate` |
| Runtime | New/canary Pods Ready | Image pulls, seccomp, UIDs, storage healthy |
| Scale-out | New replicas/node replacements | Pod creation/recovery succeeds |
| Security exceptions | Exempt actors/workloads | Properly scoped, owned, timebound, audited |
| Audit pipeline | PSA annotations and action events | Ingestion/retention healthy |
| CI/CD | Rendered templates, policy tests | Zero release-path bypasses |
| Business SLO | Latency, availability, error rates | No regression beyond thresholds |

### 47.2. Verification Checkpoints

- Immediately after changing labels: verify effective namespace config and one safe test Pod.
- After canary rollout: verify new Pod creation, readiness, logs, and service SLOs.
- During broader rollout: watch controllers/`FailedCreate` and denied requests.
- After scale-out/new nodes: test recovery paths.
- After Kubernetes/chart upgrades: re-validate target PSS semantics.

### 47.3. Do Not Confuse "No Denials Observed" with "No Errors"

An idle CronJob or un-recreated workload simply hasn't triggered denials yet. Document explicit test coverage; every untested Pod creation path remains an `UNKNOWN`, not a PASS.

## 48. Checklist from Observation to Enforcement

### Preparation and Effectiveness Check

- [ ] Identified target PSS level, version, cluster/server version, and Linux/Windows scope.
- [ ] Recorded effective Namespace `enforce`, `warn`, and `audit`.
- [ ] Cluster PSA defaults and exemptions reviewed by platform owner.
- [ ] Untrusted users barred from lowering Namespace labels or editing exemptions.
- [ ] CI/GitOps manifest sources and chart versions under control.
- [ ] Audit pipeline operational with appropriate retention/access controls.
- [ ] Alerts configured for unauthorized enforcement mode/version downgrades.

### Collecting Warnings and Triaging

- [ ] Inventory covers Pods, Deployments, StatefulSets, DaemonSets, Jobs/CronJobs.
- [ ] Rendered manifests cover init/sidecar/ephemeral workflows.
- [ ] Every finding tracks owner, source commit, policy level/version, and ticket.
- [ ] Deduplicated by template/source rather than treating each replica event as a separate bug.
- [ ] Severity ranked by host/credential/data exposure.
- [ ] Remediation deadlines or documented timeboxed exceptions assigned.
- [ ] Platform agents needing host privileges placed under separate governance.
- [ ] No critical/unreviewed privilege escalation paths skipped.

### Remediation

- [ ] Images and Dockerfiles support non-root/runtime permissions where needed.
- [ ] Linux Restricted sets no privilege escalation, drop ALL, and valid seccomp.
- [ ] Host namespaces, `hostPath`, `hostPort`, and extra capabilities reviewed per PSS.
- [ ] Volume types and storage/secret access checked independently.
- [ ] Helm/Kustomize/GitOps rendered templates fixed at source.
- [ ] Privileged namespaces never used to mask app errors.
- [ ] Every exception specifies approver, owner, scope, expiry, and compensating controls.

### Testing and Rollout

- [ ] Static policy checks run against target version across all production variants.
- [ ] Server-side dry-runs completed in appropriate staging/lab environments.
- [ ] Negative tests confirm violating Pods are denied by enforcement, not RBAC failures.
- [ ] Positive tests confirm compliant Pods are accepted.
- [ ] Controller-created Pods actually launch and reach Ready.
- [ ] Linux/Windows, init, sidecar, and debug paths tested per scope.
- [ ] Node replacement, scale-out, CronJob, and DR scenarios tested.
- [ ] Image pulls, storage, seccomp/runtime, probes, and SLOs pass.
- [ ] Canary, rollback owner, incident communication, and change window defined.
- [ ] Never declare PASS based on old Running Pods or warning count = 0.

### Post-Enforcement

- [ ] PSA modes/versions match expectations and are guarded against drift.
- [ ] Admission denial/event alerts monitored.
- [ ] Exceptions reviewed and revoked on schedule.
- [ ] CI blocking gates guard new deployment paths.
- [ ] Reviews scheduled after cluster upgrades or chart dependency updates.
- [ ] Post-incident improvements added after any unexpected rollout denial.

## 49. GO/HOLD/ROLLBACK Decision Report Template

```text
POLICY-ROLLOUT-ID:
Service / namespace / cluster:
Environment and owner:
Kubernetes API version:
Target PSS level / version:
Current enforce level / version:
Current warn level / version:
Current audit level / version:
Admission defaults / exemptions reviewed by:
Namespace label mutation RBAC reviewed by:

Total workload templates / unique source variants:
Templates policy-tested / coverage percent:
Linux templates / Windows templates:
Controller kinds covered:
Init / sidecar / ephemeral debug coverage:
High/critical violations:
Unowned violations:
Remediation PRs and image digests:
Approved exception IDs, owners, expiry dates:
Last clean observation window:
PSA audit ingestion status:
CI advisory/blocking gate status:
Server-side dry-run outcomes:
Positive and negative Pod admission tests:
Real staging Pod creation/rollout tests:
Scale-out / node replacement / DR test outcomes:
Service SLO baseline and canary results:

Decision: GO / HOLD / REMEDIATE NOW / ROLLBACK
Decision rationale:
Approvers (platform / app / security / SRE):
Change window:
Canary scope:
Rollback trigger and method:
Audit evidence IDs:
Post-enforcement verification:
Follow-up owners and due dates:
```

### 49.1. Completion Guidelines

- Exclude raw Secrets, kubeconfigs, API tokens, or terminal dumps.
- Mark `UNKNOWN` where evidence is lacking; never treat missing data as PASS.
- For exceptions, specify **who** accepted the risk and **when** it gets reviewed—never "verbally approved".
- Record policy versions for warn/audit/enforce alike; writing "Restricted enabled" alone is insufficient for investigations.

## 50. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Enabling warn means violating Pods are blocked." | Warn only warns; enforce blocks at the enforcement point. |
| "Audit mode automatically creates a dashboard." | Requires an API audit backend, ingestion, storage, and detectors. |
| "One warning equals one unique bug." | Multiple events can come from a single Pod template. |
| "Zero warnings means all Pods are compliant." | There may be no fresh requests, coverage gaps, or lost backend logs. |
| "Just wait a week and turn on enforce." | Requires tested coverage/owners/remediation and rollout evidence. |
| "Enforce Baseline equals Restricted." | Baseline does not mandate full non-root/seccomp/drop ALL. |
| "Restricted warn with Baseline enforce always rejects." | Baseline-compliant Pods can pass with Restricted warnings. |
| "Deployment apply succeeded so Pods are Running." | Controller-created Pods can still be denied at admission. |
| "Old Running Pods prove the new policy is safe." | New Pods on scale-out/rollout may be denied. |
| "Dry-run passing proves the app is healthy." | Dry-runs do not test startup, image pulls, storage, or real SLOs. |
| "Static linting replaces cluster admission." | Direct API deploys/other controllers can bypass pipelines. |
| "Cluster auditing replaces static policy scans." | Audits miss templates not recently submitted. |
| "Switching warn target to Privileged makes the environment safer." | Lowers findings solely by weakening the yardstick. |
| "Dropping namespace policy and restoring it carries no risk." | Pods created while policy was weak can persist afterward. |
| "Root init containers are fine if the main container is non-root." | Restricted evaluates init containers under applicable controls too. |
| "`readOnlyRootFilesystem` is mandatory in PSS Restricted." | It is useful extra hardening, not a PSS Restricted requirement. |
| "PSA Restricted guarantees images are signed and scanned." | PSS does not inspect image signers/SBOMs/CVEs. |
| "Protected Namespace labels need no RBAC." | Anyone allowed to edit labels can lower enforcement. |
| "PSA and all webhooks share identical `failurePolicy` semantics." | Built-in PSA and external webhooks differ. |
| "Webhook `failurePolicy: Ignore` means warn instead of block." | It handles webhook call errors, not a Warn mode. |
| "Pinning a PSS version is safe forever." | Periodic upgrades and policy diff checks remain necessary. |
| "Windows Pods must copy Linux `securityContext` verbatim." | PSS applies OS-dependent checks by version. |
| "CronJobs idle during the audit window can be ignored." | They can fail when scheduled after enforcement starts. |
| "One Privileged exception for all apps is easiest." | Huge blast radius violating least privilege. |
| "Zero denied requests proves strong security." | May simply reflect zero new Pod creations or disabled policies. |

## 51. Self-Assessment Questions and Answers

**Q1.** How does `warn` differ from `enforce`?  
**A:** `warn` does not reject requests on its own, returning warnings only; `enforce` denies non-compliant Pods at the enforcement point per policy.

**Q2.** What does PSA `audit` mode need to be useful?  
**A:** API audit logging, ingestion, retention, access controls, and correlation with workload owners.

**Q3.** Can `enforce=baseline` and `warn=restricted` be enabled simultaneously?  
**A:** Yes; that pattern observes Restricted readiness while blocking configurations violating Baseline.

**Q4.** Can a Baseline-compatible non-non-root Pod be created in a transition namespace?  
**A:** Yes, provided no other enforced policy blocks it; Restricted warn/audit will still flag it.

**Q5.** Does `kubectl apply` succeeding on a Deployment prove Pods will be created?  
**A:** No; the controller may be denied by enforce when spawning Pods—check ReplicaSet/Pod events.

**Q6.** Does switching a namespace to Restricted delete old Pods?  
**A:** No; new Pods on rollout/reschedule/scale-out can be denied, so test those paths.

**Q7.** Why pair static CI scans with API audits?  
**A:** Static scans inspect unsubmitted templates; API audits see live requests bypassing pipelines. Both complement each other.

**Q8.** Why not use warning count as the sole metric?  
**A:** Replica counts, request frequency, and dropped logs skew counts; deduplicate by template and track coverage.

**Q9.** How should a `seccompProfile` warning be fixed?  
**A:** Set `RuntimeDefault` or a valid `Localhost` profile and test runtime/nodes; never set `Unconfined` to dodge warnings.

**Q10.** Why can adding `runAsNonRoot` crash an app?  
**A:** Image/file ownership or startup scripts may rely on UID 0; rebuild and test compatibility.

**Q11.** Is `readOnlyRootFilesystem: true` mandatory under PSS Restricted?  
**A:** No; it is valuable supplementary hardening.

**Q12.** Why not downgrade policy to Privileged for debugging?  
**A:** Widens privileges across the namespace creating hard-to-track bypass gaps; use dedicated exception/JIT workflows.

**Q13.** Does PSA automatically check image signatures and SBOMs?  
**A:** No; separate supply-chain/image admission controls are required.

**Q14.** How does the `latest` label behave across Kubernetes upgrades?  
**A:** Target PSS semantics can change; run staging tests and consider version pinning with a migration plan.

**Q15.** Why is `patch namespaces` a sensitive permission?  
**A:** It lets actors change enforce levels/versions and create dangerous Pods while policy is weakened.

**Q16.** Does a negative test returning RBAC `Forbidden` prove PSA denied properly?  
**A:** No; errors must cite the violated policy/field using an identity authorized to hit admission.

**Q17.** Why can an idle CronJob become a blocker?  
**A:** Its Pod template may be incompatible, failing only when scheduled post-enforcement.

**Q18.** Is external webhook `failurePolicy: Ignore` equivalent to audit-only?  
**A:** No; it governs call errors on the webhook, distinct from audit-only reporting actions.

**Q19.** When is it safe to GO on switching to Restricted?  
**A:** Once inventory/test coverage is complete, critical findings are fixed or hold approved exceptions, staging/Pod rollouts and recovery pass, and audit/rollback/approvals are ready.

**Q20.** If enforcement triggers an immediate outage, what is the priority action?  
**A:** Identify the denial, roll back/fix to a compliant manifest if possible, and preserve evidence; grant scoped/timebound policy exceptions or downgrades only with formal approval.

## 52. Key Terminology

- **PSS:** Pod Security Standards, Pod configuration standards.
- **PSA:** Pod Security Admission, built-in admission controller enforcing PSS.
- **Privileged/Baseline/Restricted:** three PSS levels from least to most restrictive.
- **Warn:** mode returning warnings on violations without blocking by itself.
- **Audit:** mode annotating violations on Kubernetes audit events per configuration.
- **Enforce:** mode rejecting Pod violations at the enforcement point.
- **Advisory/Observation:** phase surfacing findings without yet blocking per target policy.
- **Admission controller:** component inspecting API requests before persistence.
- **Namespace label:** metadata selecting PSA mode/level/version.
- **Policy version pinning:** locking PSS rules to a fixed version.
- **Policy-as-code:** expressing and testing policies in source control/pipelines.
- **Server-side dry-run:** test API validation/admission without persisting resources.
- **Rendered manifest:** complete YAML after Helm/Kustomize/templating.
- **Violation/finding:** configuration item failing target policy.
- **False negative/coverage gap:** existing violation missed or uncollected.
- **Exception:** scoped, owned, justified, reviewed exemption.
- **Compensating control:** supplementary safeguard reducing residual risk.
- **Break-glass:** audited emergency privilege escalation workflow.
- **Canary enforcement:** enabling enforcement on a small workload/namespace subset first.
- **RBAC:** Kubernetes API authorization.
- **Pod template:** Pod definition inside Deployment/StatefulSet/DaemonSet/Job.
- **Init/sidecar/ephemeral containers:** containers serving distinct Pod lifecycle roles.
- **RuntimeDefault seccomp:** default CRI/runtime syscall filtering profile.
- **Capability drop ALL:** stripping all Linux capabilities, permitting only policy-approved additions.
- **Non-root:** running processes without UID 0 where mandated.
- **HostPath/hostPID/hostNetwork:** host-exposure privileges restricted by PSS Baseline/Restricted.
- **Policy drift:** live configuration diverging from desired policy/version.
- **GO/HOLD/ROLLBACK:** evidence-based rollout verdicts.
- **SLO:** service-level objective guiding release risk trade-offs.

## 53. Official Technical References

Verify documentation against your cluster's **Kubernetes/PSS version and policy engine**:

- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Enforce PSS with Namespace Labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Enforce PSS using Pod Security Admission: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/
- Kubernetes — Migrate from PodSecurityPolicy: https://kubernetes.io/docs/tasks/configure-pod-container/migrate-from-psp/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Validating Admission Policy: https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Seccomp: https://kubernetes.io/docs/tutorials/security/seccomp/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Debug Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kyverno documentation: https://kyverno.io/docs/
- OPA Gatekeeper documentation: https://open-policy-agent.github.io/gatekeeper/website/docs/

References to `v1.34` and `policy_rollout` YAML here are illustrative; check cluster versions and tool schemas before applying. Write commands alter lab namespaces and require authorization/approval; never downgrade production policies just to observe outcomes.

## 54. Summary: Warn to Build Evidence, Enforce to Hold Boundaries

**Warn/audit serves as a valuable transition step when used to measure the gap between current configs and desired policy.** It gives developers time to fix images and Pod templates before controllers fail creating Pods, while helping platform/security teams classify risks, exceptions, and dependencies.

However, warnings never replace policy enforcement. Mature designs connect every link:

1. **Know the exact target:** concrete level/version rather than vague "more secure" goals.
2. **Maintain a safe baseline:** enforce Baseline early in compatible app namespaces alongside Restricted warn/audit.
3. **Observe thoroughly:** inventory controllers/CronJobs/sidecars, CI rendered variants, and API audits.
4. **Fix at the source:** Dockerfiles/image permissions, chart/Deployment templates, and isolated privileged workloads.
5. **Govern exceptions:** owners, scopes, expiries, compensating controls; never downgrade an entire namespace for one tool.
6. **Measure readiness with evidence:** coverage, positive/negative tests, staging rollouts, node replacement/DR, and service SLOs.
7. **Enforce in phases:** canaries, change approvals, protected namespace labels, and rollback runbooks.
8. **Sustain continuously:** audit policy drift, CI blocking gates, incident reviews, and re-testing upon Kubernetes/chart/runtime upgrades.

**Core Message:** Warning mode exists **not to prolong non-blocking behavior**, but to generate sufficient data, ownership, and testing so transitioning to enforcement **genuinely reduces privileges** without breaking workload **deployment, scale-out, and recovery**. Solid deployment security is an evidence-driven loop from source to API admission and runtime—not a Kubernetes label flipped once and forgotten.
