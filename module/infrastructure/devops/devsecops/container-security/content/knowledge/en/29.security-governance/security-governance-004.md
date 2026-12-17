# Exception Workflows with Justification, Expiration, and Compensating Controls

## 1. Why Is Exception Governance Part of Container Security?

In a mature DevSecOps system, security policies must be strict enough to protect the supply chain and runtime, yet certain technical situations can prevent a team from fully satisfying a requirement at release time: the vendor has not released a patch yet, a library shows a false positive requiring verification, a system agent needs special privileges, or migrating a legacy workload to Pod Security Restricted is incomplete.

A **security exception** is a controlled decision permitting a specifically scoped case to **temporarily not satisfy a policy clause**, with justification, approval authority, an expiration time, compensating controls, monitoring signals, and a termination plan. An exception is **not** a license to bypass every scanner, admission gate, RBAC rule, or container runtime restriction. Exceptions must be **traceable, re-verifiable, and automatically expiring**.

Scenarios connected to the **DEVSECOPS_CONTAINER_SECURITY** module:

- An image contains a confirmed-affected CVE, but upstream has not released a fix for the running distro.
- An SCA tool flags an older upstream package version while the distro release includes a vendor-confirmed **security backport fix**.
- A legacy container cannot yet switch to non-root; the team proposes an exception in the test environment with a UID/permission migration roadmap.
- A platform-managed DaemonSet requires host privileges or kernel instrumentation that regular application Pods are not granted.
- Admission requires image signatures/provenance/SBOMs, yet an older migration job has not finished integrating signing into its pipeline.
- A workload requires network egress to a narrow endpoint during migration, even though baseline `NetworkPolicy` denies it.

The topic **"Exception Workflows with Justification, Expiration, and Compensating Controls"** belongs to the **Security Governance** chapter. The objective is forming **evidence-backed risk decisions**, not merely writing an allowlist line. Learners connect outcomes across image builds, CVE scanning, SBOM/provenance, registries, secrets, Linux privileges, Pod/Kubernetes controls, runtime monitoring, and incident response.

### Learning Objectives

1. Distinguish **policy exception**, **false positive**, **VEX not affected**, **risk acceptance**, **break-glass**, and **permanent policy change**.
2. Design the lifecycle from request, threat model, impact analysis, approval, policy implementation, and monitoring through expiry and closure.
3. Scope exceptions by image digest, workload identity, namespace, environment, policy ID, and resource/behavior, avoiding dangerous wildcards.
4. Substantiate **business/technical justification**, exposure level, bounded duration, and accountable owner.
5. Select **independent, verifiable** compensating controls rather than listing existing controls or vague phrasing.
6. Author exception metadata with a clear schema and perform validation labs **without installing bypass policies onto a cluster**.
7. Test Kubernetes admission via positive/negative server-side dry-runs in a test namespace; never grant real `privileged` or `hostPath`.
8. Design CI/policy-as-code with positive/negative tests, deny-by-default, automatic invalidation on expiry, audit trails, and alerts.
9. Establish criteria for **`APPROVE` / `REJECT` / `NEED_MORE_EVIDENCE` / `REVOKE` / `CLOSE`**, and practice handling incidents caused by overly broad exceptions.
10. Maintain periodic review records, owner/RACI mappings, and residual risk reporting for security governance.

**Safety boundaries:** use only synthetic data and authorized Kubernetes test namespaces. Never create `privileged` workloads, mount Docker/containerd sockets or node `hostPath`, include credentials in exception records, or modify real cluster-wide admission policies or exemptions. This document contains **workflow specification** YAML examples: anything not using native Kubernetes/Kyverno/Gatekeeper schemas is clearly marked and must not be applied directly with `kubectl`.

## 2. Distinguishing Decision Types: Not Every Finding Needs an Exception

| Type | Example | Proper Handling | Warning |
| --- | --- | --- | --- |
| **Standard fix** | Base image has a patched version | Update image and roll out the exact digest | Never open an exception merely because a release missed review |
| **False positive** | Scanner misidentified package/distro | Correct triage data and attach vendor evidence | Never mark "fixed" if the artifact has not changed |
| **Vendor backport** | Older upstream version, patched by distro release | Check advisory for the exact OS package revision | Do not compare upstream versions via naive string matching |
| **VEX not affected** | Component present, yet exploitation prerequisites absent and proven | Publish VEX bound to subject and status | VEX is not "ignore all CVEs" |
| **Temporary exception** | CVE is active, fix unavailable, exposure reduced within a window | Request + risk owner + compensating controls + expiry | Never turn into a permanent waiver |
| **Risk acceptance** | Authorized owner accepts residual risk | Scoped decision record, review, documentation | Does not permit breaking hard safety guardrails |
| **Policy change** | Current rule causes widespread false positives; policy needs adjustment | Policy review, versioning, regression tests | Never paper over with 1,000 identical exceptions |
| **Break-glass** | Emergency incident requiring temporary privilege per playbook | Post-audit approval/monitoring, short TTL, traceability | Separate from routine exception workflows |
| **Emergency remediation** | Active compromise or exfiltration | Contain/revoke/rebuild first; open IR record | Never use an exception to delay containment |

**Principle:** if a finding is verified as **not affected** or a patch is already available, logging an exception saying "CVE still present" distorts inventory. Classify status accurately; **VEX** (Vulnerability Exploitability eXchange) documents must bind **subject/component/vulnerability** and evidence, not a self-entered `"not_affected"` string.

### 2.1. Four Separate Decisions

1. **Is there a real policy deviation?** Check rule version, artifact, and behavior.
2. **Is there actual security risk?** Assess reachability, credentials/permissions, network exposure, and tenant/node boundaries.
3. **Should an exception be granted?** Only after evaluating compensating controls and approval authority.
4. **Should the workload be released?** Even with a valid exception, other availability/functional/security gates may still block.

Approving an exception for **one specific CVE** never permits skipping image signing, Pod Security, or remaining egress controls.

## 3. When Must Standard Exceptions Strictly Never Be Used?

Certain scenarios carry excessive risk or loss of scope control:

- Application workloads wanting to mount `/var/run/docker.sock` or containerd/CRI sockets merely because builds feel "easier."
- Tenant-operated Pods requesting `privileged: true`, `hostPID`, `hostNetwork`, or sensitive `hostPath` without privilege/trust-zone architecture.
- Policies requiring image digest/signature verification while a request allows **all unsigned images in production** indefinitely.
- Teams proposing to turn off logging/runtime detectors, empty audits, or open unscoped `0.0.0.0/0` egress.
- Putting credentials/root kubeconfigs in an app container when least-privilege workload identity/RBAC is feasible.
- A vulnerability actively exploited in the organization's environment while an exception is used to avoid incident response.
- Requests lacking an owner, evidence, expiration, or clarity on which exact service/namespace/image is affected.

Handling path: **REJECT** vague/overbroad requests, require redesign, or escalate to an authorized governance board for special risks. This does not assert that all host privileges are banned: a **platform-owned security agent** may need special privileges, yet requires a threat model, isolated node pool, least feasible privilege, controlled image/provenance, logging, and independent approval. Do not practice with `privileged` Pods in this lesson.

### 3.1. Replacing Dangerous Requests with Safer Designs

| Initial Request | Risk | Safer Alternative Before Exception |
| --- | --- | --- |
| Mount Docker socket in CI runner | Daemon API can control the host | Rootless isolated builder, authenticated remote BuildKit, dedicated runners |
| Run as root just to write files | Incorrect container UID and permissions | Fix file ownership, `fsGroup`/volume permissions, non-root `USER` |
| Enable `privileged` to read metrics | Opens broad host access | Platform-managed agent, scoped eBPF/CRI permissions |
| Allow full Internet egress | Data exfiltration / command-and-control | FQDN/IP/port allowlist via CNI/egress proxy, TTL, and logging |
| Disable TLS verification due to cert errors | MITM and loss of peer authentication | Fix CA chain, certificates/issuers, and mTLS |
| Disable admission for entire namespace | Bypasses unrelated controls | Exception targeting specific policy/workload and TTL; otherwise redesign |
| Ignore all Critical CVEs | Hides newly disclosed vulnerabilities | Triage per CVE/component/digest, risk owner, and re-scans |
| Use SA with `cluster-admin` | Lateral movement / control-plane risk | Least-privilege RBAC role, token audience/expiry, `automount: false` if unused |

**Compensating controls cannot offset unnecessary host privileges merely by saying "monitoring will detect it."** Prioritize eliminating exposure; detection/response is an added layer, not something that automatically renders risk acceptable.

## 4. Risk Assessment: Evaluating What Remains Before Accepting It

### 4.1. Minimum Inputs

| Factor | What to Record | Verification Source |
| --- | --- | --- |
| **Asset criticality** | Service, owner, sensitive data, SLO, tenants | Service catalog and app owner |
| **Affected artifact** | OCI digest, distro, package version, architecture | SBOM, registry, scanner |
| **Exposure** | Public/internal endpoints, reachable paths, network controls | Ingress/CNI/Firewall/App logs |
| **Identity/privilege** | SA/RBAC, Linux capabilities, host mounts, node pool | PodSpec, admission, effective runtime |
| **Exploitability** | Advisory, exploit prerequisites, active exploitation signals | Vendor sources, threat intel, and IR |
| **Likelihood** | Exploitation surface, external inputs, attacker prerequisites | Threat model, attack path |
| **Impact** | Confidentiality/integrity/availability, host/tenant blast radius | Data classification, platform analysis |
| **Control efficacy** | Measurable compensating measures, who operates them | Test evidence, policy/telemetry |
| **Duration** | Active exception window | Fix deadline, TTL policy |
| **Residual risk** | Remaining risk and accepting owner | Risk register, approval record |

### 4.2. Quantitative Risk Thinking

An organization's **likelihood × impact** matrix can rank triage priority, yet scores never replace engineering judgment. For instance, an RCE CVE in a public-facing service with broad ServiceAccount rights generally outweighs an unloaded package inside a sandboxed batch job, even with identical CVSS scores. Distinguish **CVSS** (a vulnerability property) from **workload risk** (specific controls, reachability, and consequences).

**Residual risk after compensating controls** must be accepted by the risk owner within delegated authority. Never label risk "Low" just by picking arbitrary weights. If telemetry is missing or reachability is unverified, mark **`UNKNOWN`**, never assume "not affected."

### 4.3. Illustrative Decision Rules

| Condition | Default Direction |
| --- | --- |
| Supported fix exists and is testable within a reasonable window | **REMEDIATE**, no long-term exception |
| False finding or verified vendor backport | **CORRECT_TRIAGE**, store evidence |
| Fix unavailable, low exposure, and controls verified | **REVIEW_FOR_TIME_BOXED_EXCEPTION** |
| Fix unavailable, controls unverified, or residual risk unclear | **NEED_MORE_EVIDENCE / HOLD** |
| Active compromise, exposed credentials, or runtime socket abuse | **INCIDENT_RESPONSE / REJECT ordinary exception** |
| Exception lacks owner, expiry, or independent approval | **REJECT** |
| Cluster-wide wildcard scope or unclear policy ID | **REJECT** |
| Past expiry or workload/image changed outside scope | **DENY/REVOKE/REASSESS** |

This is **sample logic**, not legal regulation or a universal SLA. Maximum durations, Critical/High thresholds, signing authorities, and break-glass mechanisms must be approved by the organization, versioned, and applied consistently.

## 5. Controlled Exception Lifecycle

~~~mermaid
flowchart TD
    I["Finding or request"] --> T{"Actual triage?"}
    T -- "False positive/not affected" --> FIX["Fix classification/VEX, store evidence"]
    T -- "Confirmed noncompliance" --> R["Request with owner, scope, rationale, deadline"]
    R --> A["Threat model, exposure, residual risk"]
    A --> C["Compensating controls and test evidence"]
    C --> P{"Approvals complete and independent?"}
    P -- "No" --> HOLD["HOLD / REJECT"]
    P -- "Yes" --> G["Record with TTL, policy/version, scope"]
    G --> TEST["Positive/negative policy tests"]
    TEST --> MON["Activate + logging + continuous monitoring"]
    MON --> D{"Expired, drift, or incident?"}
    D -- "Yes" --> REV["Revoke/deny and handle risk"]
    D -- "No" --> W["Periodic review, fix milestones"]
    W --> D
    REV --> CL["Remediate + close + verify"]
~~~

### 5.1. Intake and Source Verification

Requests must state **rule ID**, reason, service/environment, image digest or immutable workload identity, affected configuration, and remediation proposal. The security reviewer checks whether a real violation exists, whether safer alternatives exist, and whether a fix schedule is committed. **Do not accept a "red scan" screenshot as sole evidence**; require artifact identity, scanner/advisory version, and affected path.

### 5.2. Designing Compensating Controls Before Approval

Each control needs a name, owner, covered scenario, **tested evidence**, operational liveness, and fallback if the control fails. For example, a `NetworkPolicy` object in the API **does not prove** the CNI actually blocks egress; require tests and/or CNI flow verdicts. "Review logs daily" is insufficient without defined alert rules/SLIs/on-call and revocation triggers.

### 5.3. Independent Approval and Segregation of Duties

Requesters never self-approve their own risk. Policy operators never modify policies and self-certify results without audit. Depending on severity, approvers may include:

- **Application owner:** confirms business need and remediation plan.
- **Security reviewer:** reviews threat model, control efficacy, policy scope, and logging.
- **Platform/SRE owner:** confirms Kubernetes, node/CRI/CNI, admission, rollback capability, and tenant impact.
- **Authorized risk owner:** accepts residual risk and deadline; critical cross-tenant/host risks may require higher-level sign-off.
- **Audit/compliance:** checks evidence and exception progress, without necessarily approving every request.

### 5.4. Short Expiration and No Silent Renewals

- Record **`notBefore`** and **`expiresAt`** in UTC RFC3339—never "until done," "Q1," or "permanent."
- Policy evaluators must **deny when `expiresAt <= now`**, unless a newly signed clause/approval exists.
- Renewal is **a new decision** based on current risk, re-verified control evidence, fix progress, and owner. No auto-renew.
- Send pre-expiry alerts per procedure (e.g., 7/3/1 days for longer windows), with escalation and tickets; never silently extend while an owner is away.
- Once expired, **new deployments/admission requests** must be blocked if enforced at admission. **Existing Pods are usually not auto-deleted** simply because an admission exception expired; controller/remediation/ongoing audits are required to bring runtime back into compliance.
- If the admission/policy engine loses telemetry, fail-closed/fail-open behavior must be explicitly approved at the system level. Never let a single faulty exception trigger a global bypass.

### 5.5. Verifiable Closure Is Mandatory

Close an exception only when:

1. The artifact/policy violation is genuinely fixed, or the exception is canceled because the workload is retired.
2. CI/registry/cluster admission enforces the policy normally and negative tests are blocked.
3. Running Pods have transitioned to compliant image digests/configs; editing Git/manifests alone is insufficient.
4. Related alerts, network exposure, and credentials have been reviewed.
5. The risk register, audit trail, owner, and exception policy are updated.
6. No legacy policy bypasses/allowlists remain in other systems.

## 6. Exceptions Must Be Scoped as Narrowly as Verifiable

### 6.1. Subject Identity

| Scope Attribute | Benefit | What to Avoid |
| --- | --- | --- |
| **environment** | Staging differs from production | Unjustified "all environments" |
| **cluster / namespace** | Pinpoints Kubernetes workload | Namespace wildcards, tenant self-labeling as trusted |
| **service / owner** | Accountability | Arbitrary owner string with no identity mapping |
| **workload UID/selector** | Binds exact controller/ServiceAccount | Pod UID changes on rollouts; self-declared labels can be spoofed |
| **OCI image digest** | Covers only the evaluated immutable artifact | Mutable tags or all digests in a repository |
| **policy / rule ID** | Targets exact violated rule | Skipping entire engine/scanner or all criticals |
| **finding ID + package PURL** | Targets specific component/CVE | CVE ID alone across multiple packages/images |
| **resource action/path/endpoint** | Granular network/file/API scope | Overly broad path globs, unnecessary `0.0.0.0/0` |
| **time window** | Automatic expiration | Vague TTL or relying on client clocks |
| **approval identity** | Clear accountability | Unaudited "approved in chat" |

A **Pod UID** aids forensic correlation yet is unsuitable as a fixed scope for rolling Deployments (new Pods receive new UIDs). For rollout exceptions, bind to platform-verified controller identity, immutable digest, ServiceAccount, and namespace, then evaluate each observed Pod UID. Never trust a tenant-applied label as proof of an approved owner.

### 6.2. Prevent Scope Creep When Images Change

A CVE exception bound to **digest A** must never carry over to **digest B** simply because they share a tag. Build B has a different SBOM/package inventory—it may fix the old CVE or introduce new ones. When the image changes, CI re-evaluates; if an exception is still needed, submit a new request or amendment with full evidence. Likewise, expanding from staging to production, another cluster, or a broader ServiceAccount is a **material scope change** requiring fresh approval.

## 7. Compensating Controls Must Target the Actual Attack Path

| Unremediated Risk | Prevention / Exposure Reduction | Detection | Response / Verification |
| --- | --- | --- | --- |
| Parser CVE exposed to untrusted input | Cap size/complexity, disable buggy feature, isolate endpoint | App error/abuse metrics, IDS/runtime alerts | Negative tests, release fix, thresholds, and revoke |
| Container temporarily runs root in staging | Non-privileged, cap drop, seccomp `RuntimeDefault`, RO rootfs, no host mounts | Exec/file access/privilege attempt logs | UID/FS tests and non-root migration deadline |
| App requires API server token | Minimal RBAC, projected short-lived token/audience, limited egress | Kubernetes API audit, token usage patterns | Verify SA permissions and rotate/revoke on suspected leak |
| Egress exception to partner | Allow exact destination/port, proxy auth, TLS validation | CNI/egress gateway flows, anomaly alerts | Positive allowed / negative denied flows |
| Unsigned image on a test job | Staging only, digest pinned, trusted registry, restricted SA, no external egress | CI artifact audit, digest/`imageID` checks | Pipeline signing milestone, deny prod |
| System agent needs host telemetry | Platform-owned dedicated node pool, reviewed capabilities/host mounts | Node audit, agent health, runtime socket ops | Canary, periodic permission review, revoke on drift |

**Good controls block/reduce the actual attack path.** For instance, "Pod runs non-root" is insufficient to compensate for a mounted rootful Docker socket if socket permissions/daemon API still allow connection. App Pod Docker socket usage should be **redesigned** rather than rubber-stamped with an exception. A `NetworkPolicy` on a non-enforcing CNI also does not count as an active control.

### 7.1. Three-Layer Model

- **Preventive:** reduces privileges and target reachability (RBAC, network segmentation, no host mounts, input bounding).
- **Detective:** detects failures, drift, or abuse (Falco/Tetragon, audit/CNI flows, image verification events).
- **Corrective:** enables containment/revocation (stop Job, roll back digest, rotate creds, isolate node per runbook).

A Critical exception relying **solely** on detection without practical prevention/response carries high residual risk. When a compensating control fails, an **alert/automatic HOLD/revocation path** must trigger per approved policy.

## 8. Standard Exception Form — Illustrative Metadata, Do Not Apply Directly

This is a **synthetic business schema**, **not a Kubernetes CRD, Kyverno `PolicyException`, or Gatekeeper object**. Do not run `kubectl apply` on this template.

~~~yaml
apiVersion: governance.demo.invalid/v1
kind: SecurityExceptionRequest
metadata:
  id: EXC-DEMO-004
  title: Temporary waiver for synthetic image finding
spec:
  requester: team-payments
  businessOwner: payments-product-owner
  technicalOwner: payments-service-owner
  securityReviewer: security-reviewer-A
  riskApprover: risk-authority-B
  createdAt: "2027-02-01T09:00:00Z"
  notBefore: "2027-02-01T10:00:00Z"
  expiresAt: "2027-02-07T10:00:00Z"
  state: approved
  scope:
    environment: staging
    cluster: lab-cluster
    namespace: payments-staging
    workload: payments-api
    serviceAccount: payments-runtime
    imageDigest: "sha256:DEMO_DIGEST_NOT_REAL"
    policyId: image-vulnerability-gate
    vulnerabilityId: DEMO-CVE-ONLY
    component: pkg:deb/demo-library@demo-1
  rationale:
    businessNeed: "Synthetic integration demo depends on vendor fix pending"
    alternativesConsidered:
      - "Disable affected feature"
      - "Rebuild with supported patch when available"
    remediationTicket: SEC-DEMO-404
    remediationMilestone: "2027-02-06T12:00:00Z"
  compensatingControls:
    - id: CTL-RESTRICT-EGRESS
      type: preventive
      owner: platform
      evidence: "CNI staging allow/deny policy test ID"
    - id: CTL-RUNTIME-DETECT
      type: detective
      owner: security-operations
      evidence: "Runtime alert + node coverage test ID"
    - id: CTL-ROLLBACK
      type: corrective
      owner: sre
      evidence: "Staging rollback drill ID"
  risk:
    residualLevel: medium
    evidence: "Threat-model review ID"
    acceptedBy: risk-authority-B
  approvals:
    - actor: security-reviewer-A
      decision: approve
      at: "2027-02-01T09:30:00Z"
    - actor: risk-authority-B
      decision: accept-residual-risk
      at: "2027-02-01T09:45:00Z"
  monitoring:
    reviewEveryDays: 1
    onCall: secops-staging
    revokeOn:
      - "scope drift"
      - "active exploitation"
      - "control failure"
      - "expiry reached"
~~~

All IDs/digests here **are not real data**. A production exception should use a **machine-readable schema** with references to tickets, digests, advisories, policies, control evidence, approvals, timezones, and logs; never store raw Secrets or access tokens in records.

### 8.1. Mandatory Policy Fields

- **Reason:** why immediate remediation is unfeasible, trade-offs, and alternatives evaluated.
- **Owner:** remediation owner, independent reviewer, and risk authority.
- **Scope:** exact artifact/workload/environment/rule, no wildcards.
- **Expiry:** hard deadline, auto-closure conditions, and review reminders.
- **Compensating controls:** each control with ID, operator, test/evidence, and status.
- **Residual risk:** level remaining after controls, evidence, and authority acceptance.
- **Plan:** ticket and measurable fix milestones, with rollback or fallback.
- **Continuous checks:** drift, vulnerability refresh, new exploit intel, runtime incidents.
- **Audit:** who requested/edited/approved/revoked, when, why, and which policy version.

## 9. Approvals, RACI, and Segregation of Duties

| Activity | App Owner | Security | SRE/Platform | Risk Authority | Audit |
| --- | --- | --- | --- | --- | --- |
| Open request + business justification | R/A | C | C | I | I |
| Verify actual CVE/config | R | A/R | C | I | I |
| Design/test compensating controls | R | A | R | C | I |
| Confirm rollout/rollback and blast radius | C | C | A/R | I | I |
| Decide residual risk acceptance | C | R/C | C | A | I |
| Apply exception to policy engine | I | A/C | R | I | I |
| Monitor, alert on expiry/drift | R | A | R | I | C |
| Revoke on control failure/incident | R | A | R | C | I |
| Close after fix and verification | R | A | R | I | C |

**Legend:** R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is a **reference template**; organizations must define signing authorities per risk tier. Key principle: **the requester is never the sole approver**, policy maintainers do not silently disable monitoring, and **risk acceptance authority** is never inferred from code-merge rights.


## 10. Policy Enforcement Across Supply-Chain Checkpoints

### 10.1. From CI to Kubernetes Runtime

~~~mermaid
flowchart TD
    CODE["Source, SBOM, vuln scan, and CI tests"] --> G1{"Build/CI gate"}
    G1 -- "Policy pass" --> REG["Signed immutable image digest in registry"]
    G1 -- "Scoped valid exception" --> REG
    G1 -- "No evidence/expired" --> DENY["BLOCK + owner ticket"]
    REG --> G2{"Registry/admission verification"}
    G2 -- "Exact digest/policy pass" --> POD["Create/update Kubernetes workload"]
    G2 -- "Mismatch/unsigned" --> DENY
    POD --> MON["Runtime, audit, drift, and policy conformance"]
    MON --> EX{"Expiry or scope/control drift?"}
    EX -- "Yes" --> REVOKE["Revoke exception + remediate runtime"]
    EX -- "No" --> REVIEW["Periodic review and remediation progress"]
~~~

**Non-interchangeable enforcement points:**

- **CI/SCA:** at image build time, check OS/language findings, lockfiles, SBOMs, policy IDs, and exceptions bound to the exact source/digest.
- **Registry/artifact:** store immutable image digests, signatures, SBOMs, provenance, approvals, and vulnerability triage. Never overwrite mutable tags to reuse an exception.
- **Kubernetes admission:** validate admitted PodSpecs: image verification, Pod Security, `hostPath`/`privileged`, RBAC, namespace policy, and exceptions if genuinely supported by the engine.
- **Runtime:** track actual container `imageID`s, permissions/mounts, exec/egress, and token access, alerting if controls fail.
- **Periodic reconciliation:** detect expired exceptions or policy configuration drift; never rely solely on Pod-create-time admission.

### 10.2. Kubernetes Has No Single Unified Exception Object for Every Policy

- **Pod Security Admission (PSA)** configures `enforce`/`audit`/`warn` per namespace and provides cluster-admin-configured **exemptions** at the admission plugin level for specific objects/identities. A namespace labeled `enforce=restricted` cannot self-exempt one Pod via an arbitrary annotation. Exemptions or label downgrades can affect multiple workloads and must be governed carefully.
- **Kyverno** offers `PolicyException` mechanisms with setup-dependent conditions/versions/scopes; it does not include a built-in TTL or auto-terminate running Pods by default. Verify schema, feature gates, and policy-specific matching per version.
- **OPA Gatekeeper** uses `ConstraintTemplate`s/`Constraint`s/`Config`/exemption patterns per version and deployment; overly broad scope exclusions can bypass multiple policies. Use reviewed templates and tests rather than copying schemas from other tools.
- **Kubernetes `ValidatingAdmissionPolicy`** and webhooks have their own rules/parameters; the request metadata in this lesson is **not** a `ValidatingAdmissionPolicy` object.

**General pattern:** governance records must be **translated into native exceptions of equivalent scope** via a platform-managed controller/CI, with auditing and lifecycle/expiry monitoring. If an engine cannot express a narrow exception, **never drop the whole cluster to allow** to simulate it; choose suitable tooling or architecture.

### 10.3. Protecting the Exception Store Itself

Treat the exception store as **security configuration**:

- Code review and policy-as-code, protected branches, signed commits/attestations where applicable.
- RBAC: requesters can only propose; reviewers/risk authorities sign off; deployers apply only approved records.
- Immutable/audited change history, ticket IDs, UTC timestamps, and linkage to CI/app releases.
- Alert on adding/editing/deleting allowlists, downgrading admission policies, extending expirations, or spanning multiple namespaces.
- Never store bearer tokens, private keys, Secret payloads, or build/registry credentials in records.
- Periodically reconcile the **exception inventory** against cluster/registry runtime to catch lingering exemptions after tickets close.

## 11. Lab A — Testing Exception Policy with Offline Python, No Cluster Needed

### 11.1. Objective

This lab uses **Python 3 standard library and Bash** inside **one temporary directory**. No Internet calls, no edits to lesson YAML, and no Docker or Kubernetes required. All identifiers and timestamps are **synthetic**, letting learners reproducibly verify that:

1. A valid exception permits only the exact **policy/finding + workload/image digest + environment + window**.
2. Expired, wildcard scope, missing approval, self-approval, missing controls, or missing ticket → **DENY**.
3. If the image digest changes → the old exception **does not** apply.
4. Once expired, the evaluator **fails closed** instead of auto-renewing.
5. Other policies outside the exception scope must still be checked independently.

**Note:** the lab verifies the logic of a **synthetic** filter. It **does not** verify real human risk authorities, live evidence links, cryptographic image signatures, or real admission controller enforcement. Production requires an identity provider, signed approvals, real policy engines, advisory/source checks, and integration tests.

### 11.2. Create the Test Directory and Synthetic Exception Record

~~~bash
set -eu
LAB_A="$(mktemp -d)"
chmod 700 "$LAB_A"
cd "$LAB_A"

cat > exception.json <<'JSON'
{
  "id": "EXC-DEMO-004",
  "requester": "team-payments",
  "businessOwner": "payments-product-owner",
  "technicalOwner": "payments-service-owner",
  "securityReviewer": "security-reviewer-A",
  "riskApprover": "risk-authority-B",
  "state": "approved",
  "createdAt": "2027-02-01T09:00:00Z",
  "notBefore": "2027-02-01T10:00:00Z",
  "expiresAt": "2027-02-07T10:00:00Z",
  "ticket": "SEC-DEMO-404",
  "rationale": "Synthetic vendor fix pending, staging only",
  "residualRiskAcceptedBy": "risk-authority-B",
  "scope": {
    "environment": "staging",
    "cluster": "lab-cluster",
    "namespace": "payments-staging",
    "workload": "payments-api",
    "serviceAccount": "payments-runtime",
    "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
    "policyId": "image-vulnerability-gate",
    "findingId": "DEMO-CVE-ONLY"
  },
  "controls": [
    {
      "id": "CTL-EGRESS",
      "type": "preventive",
      "owner": "platform",
      "evidence": "EV-POLICY-TEST-1"
    },
    {
      "id": "CTL-MONITOR",
      "type": "detective",
      "owner": "secops",
      "evidence": "EV-ALERT-TEST-2"
    },
    {
      "id": "CTL-ROLLBACK",
      "type": "corrective",
      "owner": "sre",
      "evidence": "EV-RECOVERY-TEST-3"
    }
  ],
  "approvals": [
    {"actor": "security-reviewer-A", "decision": "approve"},
    {"actor": "risk-authority-B", "decision": "accept-residual-risk"}
  ]
}
JSON

cat > observed.json <<'JSON'
{
  "environment": "staging",
  "cluster": "lab-cluster",
  "namespace": "payments-staging",
  "workload": "payments-api",
  "serviceAccount": "payments-runtime",
  "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
  "policyId": "image-vulnerability-gate",
  "findingId": "DEMO-CVE-ONLY"
}
JSON

python3 -m json.tool exception.json > /dev/null
python3 -m json.tool observed.json > /dev/null
~~~

**Expected:** both JSON files are valid and hold no tokens or credentials; `sha256:DEMO_DIGEST_NOT_REAL` is intentionally **not a real OCI digest**, only a string for exact matching. Production must verify 64-hex-character digests and subject signatures/provenance.

### 11.3. Write the Demo Policy Evaluator with TTL and Separation of Duties

~~~bash
cat > evaluate.py <<'PY'
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

FIELDS = (
    "environment", "cluster", "namespace", "workload",
    "serviceAccount", "imageDigest", "policyId", "findingId"
)
REQUIRED_CONTROL_TYPES = {"preventive", "detective", "corrective"}
MAX_TTL = timedelta(days=7)  # Lab policy only; not a universal SLA.

def utc_date(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("UTC RFC3339 Z timestamp required")
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.utcoffset() != timedelta(0):
        raise ValueError("UTC required")
    return date.astimezone(timezone.utc)

def evaluate(record, observed, now_text):
    failures = []
    try:
        now = utc_date(now_text)
        created = utc_date(record["createdAt"])
        begin = utc_date(record["notBefore"])
        end = utc_date(record["expiresAt"])
    except (ValueError, KeyError, TypeError) as exc:
        return ["time format invalid: " + str(exc)]

    if not (created <= begin < end):
        failures.append("invalid lifecycle timestamp ordering")
    if end - begin > MAX_TTL:
        failures.append("TTL exceeds demo policy")
    if not (begin <= now < end):
        failures.append("not active at evaluation time")
    if record.get("state") != "approved":
        failures.append("state not approved")
    if not record.get("ticket") or not record.get("rationale"):
        failures.append("missing ticket or rationale")

    requester = record.get("requester")
    security = record.get("securityReviewer")
    risk = record.get("riskApprover")
    if not all((requester, security, risk)):
        failures.append("missing identity/approver")
    if len({requester, security, risk}) != 3:
        failures.append("separation of duties violated")
    if record.get("residualRiskAcceptedBy") != risk:
        failures.append("residual risk authority mismatch")

    approvals = record.get("approvals", [])
    granted = {
        (a.get("actor"), a.get("decision"))
        for a in approvals if isinstance(a, dict)
    }
    required_approvals = {
        (security, "approve"),
        (risk, "accept-residual-risk")
    }
    if not required_approvals.issubset(granted):
        failures.append("independent approvals missing")

    scope = record.get("scope", {})
    for name in FIELDS:
        expected = scope.get(name)
        actual = observed.get(name)
        if not isinstance(expected, str) or not expected.strip():
            failures.append("scope missing: " + name)
        elif "*" in expected or expected != actual:
            failures.append("scope mismatch/wildcard: " + name)

    controls = record.get("controls", [])
    actual_types = set()
    for control in controls:
        if not isinstance(control, dict):
            failures.append("invalid control record")
            continue
        if not all(control.get(k) for k in ("id", "type", "owner", "evidence")):
            failures.append("control lacks owner or evidence")
        actual_types.add(control.get("type"))
    if not REQUIRED_CONTROL_TYPES.issubset(actual_types):
        failures.append("missing preventive/detective/corrective control")

    return failures

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: python3 evaluate.py exception.json observed.json UTC-Z"
        )
    exception = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    observed = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    problems = evaluate(exception, observed, sys.argv[3])
    if problems:
        print("VERDICT=DENY")
        for p in problems:
            print("REASON", p)
        raise SystemExit(2)
    print("VERDICT=ALLOW_THIS_FINDING_ONLY")
PY

python3 evaluate.py exception.json observed.json 2027-02-03T00:00:00Z
~~~

**Expected:** `VERDICT=ALLOW_THIS_FINDING_ONLY` for the exact fake record and fake observed scope at `2027-02-03T00:00:00Z`. The test injects time (**injected now**) for deterministic reproducibility rather than depending on laptop clocks, timezones, or today's date.

**Limitations:** a text evidence ID **does not prove the control ran**. This evaluation is strictly a **structural/scope/time gate**; it implements no permission bypass. The allow verdict is **synthetic for one finding** and excludes all other system policies.

### 11.4. Identifying Missing Production Checks

| Checked by Lab Evaluator | Still Required in Production |
| --- | --- |
| Scope fields match strings | Spoof-resistant identity, owner mapping, real image digest & signature |
| `created`/`notBefore`/`expiry` ordered | Trusted server clock, replay protection, expiry reconciliation |
| Reviewer differs from requester | SSO roles, workflow approvals, signed audit, and delegation |
| Has preventive/detective/corrective controls | Real CNI/PSA/RBAC enforcement, agent coverage, and tested on-call |
| Non-empty ticket and rationale | Link to real ticket, owner/urgency, fix milestone, evidence attachments |
| Exact `policyId`/`findingId` match | Vendor advisory + PURL/CVE/arch/build identity and scanner freshness |
| `state=approved` | Independent risk approval per risk type/level |
| Max TTL of 7 days | Org-defined SLA per risk, anti-auto-renew, expiry alerts |

Never promote the **lab evaluator** to a production admission plugin simply because the script passes. Schema validation, negative tests, authenticated sources, log monitoring, and security review are required.

## 12. Lab B — Negative/Regression Tests for Scope, Expiry, and Approvers

This lab continues in **`LAB_A`** from Section 11 using **`evaluate.py`**. All edits apply solely to synthetic JSON files in the test directory; no live policy is affected.

### 12.1. Script Generating Each Violation Case

~~~bash
cat > negative_tests.py <<'PY'
import copy
import json
from pathlib import Path
from evaluate import evaluate

record = json.loads(Path("exception.json").read_text(encoding="utf-8"))
observed = json.loads(Path("observed.json").read_text(encoding="utf-8"))
NOW = "2027-02-03T00:00:00Z"

assert evaluate(record, observed, NOW) == [], "fixture should start valid"

def verify_denied(name, mutation):
    test_record = copy.deepcopy(record)
    test_observed = copy.deepcopy(observed)
    mutation(test_record, test_observed)
    reasons = evaluate(test_record, test_observed, NOW)
    if not reasons:
        raise AssertionError(name + " was incorrectly allowed")
    print("PASS_DENIED", name, "reasons=" + "; ".join(reasons))

verify_denied(
    "expired",
    lambda r, o: r.update(expiresAt="2027-02-02T00:00:00Z")
)
verify_denied(
    "wildcard_namespace",
    lambda r, o: r["scope"].update(namespace="*")
)
verify_denied(
    "image_digest_drift",
    lambda r, o: o.update(imageDigest="sha256:ANOTHER_DEMO_DIGEST")
)
verify_denied(
    "wrong_policy",
    lambda r, o: o.update(policyId="pod-security-gate")
)
verify_denied(
    "missing_approvals",
    lambda r, o: r.update(approvals=[])
)
verify_denied(
    "self_approval",
    lambda r, o: r.update(securityReviewer="team-payments")
)
verify_denied(
    "no_remediation_ticket",
    lambda r, o: r.update(ticket="")
)
verify_denied(
    "missing_prevention",
    lambda r, o: r.update(
        controls=[c for c in r["controls"] if c["type"] != "preventive"]
    )
)
verify_denied(
    "expired_or_overlong_ttl",
    lambda r, o: r.update(expiresAt="2027-02-20T00:00:00Z")
)
verify_denied(
    "invalid_time_zone",
    lambda r, o: r.update(expiresAt="2027-02-07T10:00:00+07:00")
)
print("PASS: 10 synthetic negative cases were denied")
PY

python3 negative_tests.py
~~~

**Expected:** ten **`PASS_DENIED`** lines and summary **`PASS: 10 synthetic negative cases were denied`**. `expired_or_overlong_ttl` fails because TTL exceeds 7 days, not necessarily because it is already past `NOW`. `invalid_time_zone` is rejected because the lab enforces ISO UTC `Z`, not because `UTC+07` is inherently wrong — production can normalize offset-aware timestamps before canonical storage.

### 12.2. Testing the Expiration Boundary

~~~bash
# One second before expiry remains active.
python3 evaluate.py exception.json observed.json 2027-02-07T09:59:59Z

# Exactly at expiresAt must DENY.
if python3 evaluate.py exception.json observed.json 2027-02-07T10:00:00Z; then
  echo "FAIL: exception remained active at expiry"
  exit 1
else
  echo "PASS: expired exception rejected at exact boundary"
fi
~~~

**Expected:** first command allows, second returns **`VERDICT=DENY`**. The evaluator only returns a decision; it does not delete running Pods or remove native policy engine rules. Production needs a **reconciliation controller/sweeper** to handle expired exceptions with drift detection and auditing.

### 12.3. Conditions to Record When a Test Fails

- Wrong schema or missing JSON field: **`INVALID_REQUEST`**, never auto-allow.
- Invalid time format or clock mismatch: **`INCONCLUSIVE_TIME_SOURCE`** or DENY per fail-closed policy.
- Missing control evidence or non-running CNI/agent: **`CONTROL_FAILURE → REVOKE/HOLD`**.
- Scope mismatch on image/namespace/workload: **`DENY`**, never auto-widen to wildcards.
- Missing proper approval: **`NEED_APPROVAL`**, never fall back to the requester's role.
- Test marks DENY yet production allows deploy: **`ENFORCEMENT_GAP`**, escalated security review.

### 12.4. Cleanup

~~~bash
printf 'Review synthetic exception lab folder: %s\n' "$LAB_A"
~~~

Delete only your **own temporary directory** after verifying owner/path; never run recursive delete on unverified variables or real exception/incident evidence stores.


## 13. Lab C — CI Control: Waiving One CVE Does Not Bypass Signatures or Pod Security

### 13.1. Objective and Premise

A common governance bug in CI is writing:

~~~text
if exception_approved:
    allow_release()
~~~

That turns an exception for **one specific finding** into a bypass for **all security checks**. This lab builds a sounder gate: run **independent policies** first, then apply exceptions strictly to the exact approved **`policyId`/`findingId`**. Any scope mismatch or expiration still blocks.

The lab continues in **`LAB_A`** from Sections 11–12, reusing **`evaluate.py`**. No registry, `cosign`, Kubernetes API, or host privilege calls are made. Signature/Pod Security booleans in JSON are **synthetic data only**, not real signatures.

### 13.2. Create the Release Fixture

~~~bash
cat > release.json <<'JSON'
{
  "environment": "staging",
  "cluster": "lab-cluster",
  "namespace": "payments-staging",
  "workload": "payments-api",
  "serviceAccount": "payments-runtime",
  "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
  "checks": {
    "signatureVerified": true,
    "provenanceVerified": true,
    "restrictedPodSecurity": true,
    "noHostPath": true,
    "noPrivileged": true
  },
  "violations": [
    {
      "policyId": "image-vulnerability-gate",
      "findingId": "DEMO-CVE-ONLY"
    }
  ]
}
JSON
~~~

**Expected:** synthetic release fixture has independent checks = `true` and one vulnerability finding matching the exception scope.

### 13.3. Write the Release Gate Without Global Bypass

~~~bash
cat > release_gate.py <<'PY'
import json
import sys
from pathlib import Path
from evaluate import evaluate

if len(sys.argv) != 4:
    raise SystemExit(
        "usage: python3 release_gate.py exception.json release.json UTC-Z"
    )

exception = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
release = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
now = sys.argv[3]
required_checks = (
    "signatureVerified",
    "provenanceVerified",
    "restrictedPodSecurity",
    "noHostPath",
    "noPrivileged"
)

problems = [
    "independent check failed: " + name
    for name in required_checks
    if release.get("checks", {}).get(name) is not True
]

identity_fields = (
    "environment", "cluster", "namespace", "workload",
    "serviceAccount", "imageDigest"
)
for violation in release.get("violations", []):
    observed = {name: release.get(name) for name in identity_fields}
    observed["policyId"] = violation.get("policyId")
    observed["findingId"] = violation.get("findingId")
    issues = evaluate(exception, observed, now)
    if issues:
        problems.append(
            "uncovered violation " + str(observed["policyId"]) +
            "/" + str(observed["findingId"]) + ": " +
            "; ".join(issues)
        )
    else:
        print(
            "DEMO_SCOPE_ONLY_ALLOW:",
            observed["policyId"], observed["findingId"]
        )

if problems:
    print("RELEASE=BLOCK")
    for problem in problems:
        print("REASON", problem)
    raise SystemExit(2)

print("RELEASE=DEMO_GATE_PASS")
PY

python3 release_gate.py exception.json release.json 2027-02-03T00:00:00Z
~~~

**Expected:** **`RELEASE=DEMO_GATE_PASS`**. The script enforces mandatory independent checks and applies the exception strictly to the matched finding. **Never treat this as production approval**: signatures/provenance here are fixture-declared booleans; real CI must verify cryptographic attestations and authoritative scanner/admission data rather than trusting self-managed repo inputs.

### 13.4. Negative Tests: Signature Failure, `privileged`, and Other CVEs

~~~bash
python3 - <<'PY'
import copy
import json
from pathlib import Path

source = json.loads(Path("release.json").read_text(encoding="utf-8"))

cases = {}

unsigned = copy.deepcopy(source)
unsigned["checks"]["signatureVerified"] = False
cases["unsigned"] = unsigned

privileged = copy.deepcopy(source)
privileged["checks"]["noPrivileged"] = False
cases["privileged"] = privileged

other_finding = copy.deepcopy(source)
other_finding["violations"].append({
    "policyId": "image-vulnerability-gate",
    "findingId": "DEMO-CVE-NEW"
})
cases["other-finding"] = other_finding

production = copy.deepcopy(source)
production["environment"] = "production"
cases["production"] = production

different_image = copy.deepcopy(source)
different_image["imageDigest"] = "sha256:NEW_DEMO_DIGEST"
cases["digest-drift"] = different_image

for name, data in cases.items():
    Path("release-" + name + ".json").write_text(
        json.dumps(data, indent=2) + "\n",
        encoding="utf-8"
    )
PY

for name in unsigned privileged other-finding production digest-drift; do
  if python3 release_gate.py exception.json "release-$name.json" \
       2027-02-03T00:00:00Z; then
    echo "FAIL: forbidden release passed: $name"
    exit 1
  else
    echo "PASS_BLOCKED: $name"
  fi
done
~~~

**Expected:** all five scenarios print **`PASS_BLOCKED`**. Changes to signature status, privileged posture, new CVE IDs, different environments, or digest drift are never masked by the original exception.

### 13.5. Exact Outcomes to State

| Test | Expected Result | Must Not Be Inferred |
| --- | --- | --- |
| Active exception matching CVE/digest/staging | Demo release pass | Kubernetes admitted a real Pod |
| Unsigned image | Block | Demo verified crypto signatures |
| Privileged posture violating baseline | Block | Cluster PSA enforcement was tested |
| New CVE with different `findingId` | Block | Old exception auto-expands to new dependencies |
| Production instead of staging | Block | Owner can open production by editing JSON |
| Digest changed | Block | New registry tag still represents old artifact |

**Takeaway:** an exception does not alter the state of other controls. Real policy engines need **tests allowing strictly one case and denying the rest**, immutable scope, verified source identities, authoritative approver claims, and CI auditing.

## 14. Lab D — Kubernetes Restricted: Valid Policy Allows, `hostPath` Is Denied

### 14.1. Prerequisites and Boundaries

This lab tests Pod Security Admission using a **test namespace** and two manifests: a safe Pod that can run, and a Pod with a **synthetic `hostPath`** sent solely via **server-side dry-run** to confirm admission rejection. No dangerous Pod is ever applied.

Requirements:

1. A **test/staging** Kubernetes cluster where the learner is authorized to create and delete their own namespace.
2. Kubernetes version and cluster setup with active **Pod Security Admission enforcement**.
3. Namespace **`gov-exception-lab-004`** does not already exist. If owned by someone else, stop or pick another name consistently across all manifests.
4. Permissions to create Pods and `get`/`describe`/`logs`/`exec` inside the learner-created namespace; no `cluster-admin` or host root needed.
5. Image **`busybox:1.36`** approved by the team for demo use; production requires pinned, verified digests.
6. Never run on production nodes, mount credentials, `hostPath`, or Docker/CRI sockets, or alter cluster-level PSA exemptions.

### 14.2. Lab-Only Namespace and Restricted Labels

~~~bash
kubectl config current-context
kubectl cluster-info

# If the namespace exists, DO NOT use or delete others' resources.
kubectl get namespace gov-exception-lab-004 --ignore-not-found

# Execute only on an authorized test cluster.
kubectl create namespace gov-exception-lab-004

kubectl label namespace gov-exception-lab-004 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace gov-exception-lab-004 --show-labels
~~~

**Expected:** the lab namespace carries `enforce=restricted`. This is a **new namespace policy configuration**, not an exception. If the cluster has special PSA exemptions or admission is inactive, the negative test may not be blocked; mark **`PSA_ENFORCEMENT_UNVERIFIED`** and stop before applying any questionable Pod.

### 14.3. Positive Test: Safe Pod Satisfying Restricted

Save as **`safe-pod-004.yaml`** outside the documentation repository:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: governance-safe-004
  namespace: gov-exception-lab-004
  labels:
    purpose: governance-policy-demo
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
      image: busybox:1.36
      command: ["sleep", "180"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

~~~bash
kubectl apply --dry-run=server -f safe-pod-004.yaml

kubectl apply -f safe-pod-004.yaml

kubectl -n gov-exception-lab-004 wait \
  --for=condition=Ready pod/governance-safe-004 --timeout=120s

kubectl -n gov-exception-lab-004 get pod governance-safe-004 -o wide
~~~

**Expected:** API accepts the manifest and the Pod reaches `Ready` if node/image are healthy. The Pod may show `Completed` if the 180-second sleep finishes before inspection; that reflects lab duration, not a policy denial. If the cluster fails to run the image or PSA adds extra controls, record the exact failure cause—never enable `privileged` to force a PASS.

### 14.4. Verify Effective Posture Inside the Safe Pod

~~~bash
kubectl -n gov-exception-lab-004 exec governance-safe-004 -c app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    if touch /etc/should-be-readonly-004 2>/dev/null; then
      echo "FAIL: rootfs unexpectedly writable"
      exit 1
    fi
    echo "PASS: non-root, no token/socket, read-only rootfs"
  '
~~~

**Expected:** PASS. `kubectl exec` spawns a new process in the Pod, acceptable in a test namespace; in a real incident it must be logged as a responder action rather than non-invasive evidence.

### 14.5. Negative Test: Proposed Synthetic `hostPath`, Dry-Run Only

Save as **`denied-hostpath-004.yaml`**. The `hostPath` points to a **non-sensitive dummy path** and is submitted solely to the API server to test admission; **DO NOT apply for real**.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: governance-denied-004
  namespace: gov-exception-lab-004
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: forbidden-host
          mountPath: /demo-host
          readOnly: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: forbidden-host
      hostPath:
        path: /tmp/GOV_DEMO_DO_NOT_CREATE_004
        type: Directory
~~~

~~~bash
# Dry-run only: creates no Pod or real hostPath mount.
if ERROR="$(kubectl apply --dry-run=server \
  -f denied-hostpath-004.yaml 2>&1)"; then
  echo "FAIL: Restricted policy unexpectedly accepted hostPath"
  exit 1
else
  printf '%s\n' "$ERROR"
  case "$ERROR" in
    *"violates PodSecurity"*|*"hostPath volumes"*|*"hostPath"*)
      echo "PASS: unsafe hostPath request denied by admission"
      ;;
    *)
      echo "INCONCLUSIVE: denied for a different reason"
      exit 2
      ;;
  esac
fi
~~~

**Expected:** admission rejects because Pod Security **Restricted** forbids `hostPath`. If the API request fails due to invalid YAML, auth, or network errors, the outcome is **`INCONCLUSIVE`**, not PASS. If the Pod is accepted in dry-run because PSA is disabled/exempted, **do not apply for real**; ask platform to review cluster policy.

### 14.6. Do Not Use Exceptions to Relax an Entire Namespace

**Important:** never lower namespace labels to `enforce=privileged` or disable PSA to make a test pass. Genuine host-access needs of a platform agent require a **separate environment and authority**, design review, audited admission policies, and node-pool constraints.

**PSA labels** control enforce/audit/warn modes on a namespace—not an engine automatically reading Lab A's `EXC-DEMO-004` record. These two labs intentionally **separate exception workflow logic** from **live Kubernetes enforcement** to avoid claiming a JSON file bypasses cluster admission.

### 14.7. Namespace-Scoped Cleanup

~~~bash
kubectl -n gov-exception-lab-004 get pods

# Only if the namespace belongs strictly to the lab and holds no one else's resources.
kubectl delete namespace gov-exception-lab-004
~~~

**Expected:** no `governance-denied-004` Pod exists from dry-run. Cleanup deletes only `gov-exception-lab-004` after preserving necessary evidence. Never delete cluster-wide admission configurations or alter other teams' policies.

### 14.8. Evidence to Retain

| Evidence | Expectation | Must Not Be Concluded |
| --- | --- | --- |
| Namespace PSA labels | Restricted was requested | Every Pod in the cluster is enforced |
| Safe Pod dry-run | API accepted valid manifest | Runtime has no vulnerabilities |
| Safe Pod effective UID/FS/socket checks | Matches tested configuration | All permissions/volumes in cluster are safe |
| Unsafe `hostPath` dry-run | Admission rejected for exact reason | Exception engine works; no exception was created |
| Pod events/status | Lab Pod has identity/node and lifecycle | Legacy Pods/host runtime are remediated |
| Cleanup | No lab Pods remain | Policy drift in other namespaces vanished |


## 15. Automating Expiry, Renewal, and Drift Reconciliation

### 15.1. Exceptions Need Technical "Expiration," Not Just a Ticket Date

Recording `expiresAt` in a ticket informs auditors of the commitment, yet **does not automatically make CI/admission reject** upon expiry. Mature systems require:

1. **Source of truth:** governance record with version/ID, scope, approved state, `notBefore`/`expiresAt`, and approval evidence.
2. **Policy translation:** convert records into native configs for CI/registry/admission genuinely supported by the engine.
3. **Time-aware evaluation:** server checks canonical UTC time and signed source identities; deny new requests once expired.
4. **Periodic reconciliation:** job/controller scans active policies, catching expired tickets, missing owners, or scope widening.
5. **Runtime verification:** inventory Pods/containers still running old digests/relaxed configs; admission denial on create does not delete old Pods.
6. **Notification/escalation:** alert owners prior to expiry; upon expiry, block new releases and open a remediation incident if the workload remains noncompliant.
7. **Revoke:** remove/deactivate the exact native exception, preserve the audit trail, and verify ordinary policies enforce again.
8. **Renew:** new request or version, independent approval, re-verified controls, and fresh expiry; never silently extend deadlines.

### 15.2. Permitted State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> UnderReview
    UnderReview --> Rejected
    UnderReview --> Approved
    Approved --> Active
    Active --> Revoked
    Active --> Expired
    Active --> RemediationVerified
    Expired --> UnderReview: new request/version
    Revoked --> UnderReview: new request/version
    RemediationVerified --> Closed
    Expired --> Closed: no residual exposure
    Rejected --> [*]
    Closed --> [*]
~~~

Transitions must emit **audit events with actor/time/reason**. For instance, an exception must never jump from `Expired` back to `Active` merely by editing a timestamp in a signed file. Each renewal needs an **independent request ID/version** referencing the prior decision.

### 15.3. Anti-Drift Design

| Drift | Detection Source | Action |
| --- | --- | --- |
| Workload changes image digest | GitOps/registry + Pod `containerStatuses.imageID` | Re-evaluate; old exception no longer matches |
| Namespace/workload moves to production | Admission and environment inventory | `DENY`/`NEED_NEW_APPROVAL` |
| ServiceAccount RBAC widens | RBAC audit, policy-as-code | Escalate residual risk |
| NetworkPolicy deleted | Kubernetes audit/CNI flow checks | `CONTROL_FAILURE → REVOKE/HOLD` |
| Runtime agent loses coverage | Collector readiness/dropped events | Escalate; do not treat monitoring as active |
| Policy rule ID/schema changes | Policy version diff/CI tests | Re-approve mapping, no wildcards |
| `expiresAt` passed | UTC source + reconciliation | Revoke, block new deploys, audit live Pods |
| New exploit intelligence emerges | Advisory/security operations | Reassessment/urgent remediation |
| Reviewer permissions revoked | Identity provider + approval audit | Review delegated authority; never auto-accept |
| Finding fixed in new digest | SBOM/advisory verification | Close exception after rollout verifies all replicas |

**These drift triggers are illustrative.** Use appropriate authoritative sources; audit records must capture **since when** the control lapsed, not merely current state.

### 15.4. Practices to Avoid

- Never rely on a client local clock as the sole decision source.
- Never allow an `approved` exception to remain active past `expiresAt` because a workflow cron failed.
- Never auto-renew because the workflow owner is busy or the ticket is still open.
- Never assume running Pods are immediately terminated by an admission controller.
- Never disable the policy engine when a reconciler job fails; alert on **`EXCEPTION_ENFORCEMENT_DEGRADED`** with clear fail behavior.
- Never purge approval history when closing an exception; follow internal audit/retention rules.

## 16. Tracking Active Exceptions: Dashboards and Operational Evidence

### 16.1. Valuable Metrics

| Metric | How to Interpret | Note |
| --- | --- | --- |
| **Active exceptions by severity/environment** | Backlog by risk zone | Never merge staging and production |
| **Age and remaining TTL** | Long-lived or expiring exceptions | Define owner/escalation thresholds |
| **Renewal count per risk** | Unresolved technical debt | Repeated renewals signal policy redesign need |
| **Exceptions without verified controls** | Paper-only or broken controls | `BLOCK`/`ESCALATE` before exposure occurs |
| **Outstanding fix-available CVEs** | Waived items where patches exist | Prioritize reduction; do not hide findings |
| **Scope breadth** | Number of bypassed namespaces/digests/policies | Wildcards/cross-cluster must trigger alerts |
| **Approval completeness** | Verifiable reviewer/risk owner/SoD | Never accept chat comments as authorized signatures |
| **Post-expiry residual Pods** | Old Pods keeping deviated configs | Require remediated rollout/canary |
| **Compensating control drift** | Changes to NetworkPolicy/agents/RBAC/`securityContext` | Trigger corrective action |
| **Exception-linked security events** | Runtime alerts/IR tied to waivers | Trigger immediate re-evaluation |
| **Time to remediate** | Finding → verified compliant digest running | Never count ticket resolved before Pods update |

There is no single "ideal" exception rate across organizations; **the goal is reducing risk and closing exceptions on time**, not gaming counts by hiding evidence.

### 16.2. Minimum Audit Event

~~~json
{
  "eventType": "SECURITY_EXCEPTION_DECISION",
  "exceptionId": "EXC-DEMO-004",
  "recordVersion": "v3-demo",
  "occurredAt": "2027-02-01T09:45:00Z",
  "actor": "risk-authority-B",
  "decision": "ACCEPT_RESIDUAL_RISK",
  "environment": "staging",
  "policyId": "image-vulnerability-gate",
  "imageDigest": "sha256:DEMO_DIGEST_NOT_REAL",
  "effectiveFrom": "2027-02-01T10:00:00Z",
  "expiresAt": "2027-02-07T10:00:00Z",
  "controlEvidenceIds": [
    "EV-POLICY-TEST-1",
    "EV-ALERT-TEST-2",
    "EV-RECOVERY-TEST-3"
  ],
  "ticket": "SEC-DEMO-404",
  "source": "synthetic"
}
~~~

**JSON is synthetic example data only.** Production log events require authenticated identities, audit integrity, traceable change requests, protected storage, retention, and redaction. Never log raw JWTs, kubeconfigs, registry tokens, private keys, or Secret-bearing API responses.

### 16.3. Connecting with Vulnerability and Release Management

A CVE exception binds package PURL/distro, image digest, scanner DB/advisory version, and fix plan. When CI rebuilds an image:

- If the CVE is fixed: verify SBOM/vendor version, rollback risk, roll out actual `imageID`s, and close.
- If the artifact changed yet remains affected: **do not auto-inherit** the exception; re-triage.
- If the scanner DB flags a new vulnerability: open a new finding rather than auto-adding to the waiver.
- If the package is genuinely removed: verify full SBOM/runtime binaries rather than relying solely on a drop in finding count.
- If a new exploit emerges: shorten TTL, shrink exposure, and consider revocation/IR.

## 17. Integrating Exceptions with Incident Response and Break-Glass

### 17.1. Exceptions Do Not Guarantee Safety

An exception-approved workload can still be compromised or affect other tenants. Predefine:

- Indicators of **active exploitation**, credential exposure, Docker socket access, or host-level escalation.
- Signals routed to **SecOps/SRE on-call**; playbooks to halt workloads and isolate networking.
- Conditions for rollback/rotation/node reprovisioning based on blast radius.
- Evidence collection paths: Pod UID, container ID, immutable digest, active admission/policies, runtime process/network events, and API audits.
- Who holds authority to **revoke an exception immediately** without waiting for scheduled review cycles.

### 17.2. Break-Glass Differs from Routine Exceptions

Break-glass handles urgent incidents and may trigger temporary privilege escalation workflows; sound design requires:

1. **Predefined emergency roles** with minimal feasible scope.
2. **Strong authentication** and short timeboxing, with MFA/two-person review where possible.
3. **Action logging** and session auditing in a protected store.
4. **Pre-approved playbooks** defining triggers, on-call responders, and system command allowlists.
5. **Immediate revocation** and independent post-audit.
6. **Post-incident review** to improve processes so break-glass never becomes routine operations.

If a cluster defines PSA exemptions for usernames or namespaces, a break-glass action can carry wide blast radius: understand exact engine behavior/versions and never improvise on a shared production cluster. **Never** use break-glass as an excuse to disable all image verification/monitoring indefinitely.

### 17.3. Tracing an Incident While an Exception Is Active

Example: a staging Pod has a 6-day waiver strictly for `DEMO-CVE-ONLY`, yet a runtime alert flags an unexpected process reading the projected token and opening non-baseline egress.

Right decision:

- **Do not cite prior approval** to dismiss the runtime alert; risk conditions have shifted.
- Identify Pod UID/container ID/image digest, SA RBAC, network flows, process lineage, and time window.
- On suspected credential compromise, contain and revoke/rotate per IR policy; do not ask to view raw Secret values.
- Check whether `CTL-EGRESS` and `CTL-RUNTIME-DETECT` remain operational. If failed, revoke the exception.
- Log the event, changed risk decision, responders, timestamps, and any evidence lost to Pod restarts.
- Re-enable releases only after re-verifying controls, app fixes, signed artifacts, and negative tests.

A CVE exception never authorizes `privileged` Pods, leaked credentials, or skipped image signatures without separate approval.

## 18. Runbook: Exception Expired Yet Workload Still Running

**Scenario:** An exception's `expiresAt` is 10:00 UTC; the controller marks it **`Expired`**, yet Pods created earlier keep running the old image, and the security dashboard reports an unpatched fix-available CVE or policy-violating mount.

### 18.1. Separating Two Planes

- **Admission plane:** Kubernetes API/CI must reject **new requests** once no valid exception remains.
- **Runtime plane:** Already-admitted Pods are generally **not continuously re-evaluated by admission**; use inventory/drift policies/rollout remediation.
- **Governance plane:** Ticket/risk authority decides whether to isolate/roll out immediately or maintain safe operation inside an emergency window.

### 18.2. Handling Steps

1. Verify exception ID, policy version, `notBefore`/`expiresAt`, UTC clock, and source of truth.
2. Confirm the native policy exception is **deactivated/revoked**; never infer from ticket state alone.
3. Run **negative policy tests** in a test environment: new deployments in the same scope must be blocked once expired, while signed/compliant workloads are admitted.
4. Inventory running Pods by **Pod UID, `containerID`, actual `imageID`, owner/namespace/node**, and exposure—not merely image tags.
5. If a CVE fix exists: rebuild/publish a signed digest, canary roll out, and verify actual Pod `imageID`s.
6. If no fix exists and production is exposed: escalate to risk authority, verify compensating controls and containment scope; never auto-renew expired records.
7. If controls fail or active attack occurs: **contain/IR immediately**, prioritizing damage reduction per playbook.
8. Post-remediation, verify policy denies noncompliant submissions again, legacy bypasses are gone, and evidence is preserved.
9. Close the record with owners/signatures/timestamps, distribute the audit report, and document lessons learned.

### 18.3. What Not to Do Without Approval

- Never mass-delete an entire namespace or all Pods to "clean up an exception."
- Never change namespace labels from `Restricted` to `Privileged` to keep the workload running.
- Never edit `expiresAt` directly inside a native rule without workflow and auditing.
- Never bypass CI artifact signatures merely because a break-glass ticket exists.
- Never collect raw Secrets/credentials in reports.
- Never call an old image tag "fixed" without verifying the deployed digest.

### 18.4. Outcomes to Verify

| Outcome | Evidence |
| --- | --- |
| New noncompliant deployments blocked | Negative admission/CI test matching exact policy |
| Compliant workloads deployable | Positive test independent of exception |
| Legacy runtime drift resolved | Pod/Deployment `imageID`/SA/mount inventory |
| Controls remain effective | CNI/PSA/RBAC/runtime sensor health tests |
| No active exceptions past expiry | Reconciliation inventory and policy engine state |
| Complete audit trail | Identities, approvals, expiry/revoke timestamps, links |
| Clear residual risk | Risk register/IR case and owner |

## 19. Runbook: Overly Broad or Abused Exception

**Scenario:** A platform engineer discovers a policy engine exception carrying a **wildcard selector for namespaces or images**, whereas the approved record covered only one staging workload. Simultaneously, a new unsigned image was admitted.

### 19.1. Confirming the Error and Containment

1. Compare **source record vs. native policy object**, Git commits, who/when changed, and effective scope.
2. Inspect policy engine audits and actually admitted workloads; prioritize Pods with unsigned images, `privileged`/`hostPath`, broad tokens, or anomalous endpoints.
3. Halt new rollouts into the at-risk area per change/incident procedure; avoid blindly deleting all Pods immediately.
4. Revoke/correct the overbroad exception via protected GitOps/change control requiring an independent reviewer.
5. Run negative regression tests for wildcards, wrong digests/policies, environment crossing, and expiry.
6. Audit access/approval controls, merge protections, and role permissions of anyone able to edit exemptions.
7. For suspicious new workloads, run incident triage and assess node/registry/cloud blast radius; rotate credentials if exposure is evidenced.
8. Preserve evidence/audit logs and open a root-cause task: template bug, label spoofing, bad match, wrong default, policy cache, or deployment drift.

### 19.2. Four Root-Cause Categories

| Category | Example | Remediation |
| --- | --- | --- |
| **Policy schema/mapping** | Selector field missing `namespace` or `imageDigest` | Schema validation + deny unknown fields |
| **Human governance** | Requester self-approved, unreviewed merge | Segregation of duties + protected policy repo |
| **Operational lifecycle** | Sweeper stopped, expired exception stayed active | Controller health/TTL alerts, reconciliation tests |
| **Observability** | Admission logs missing Pod UID/rule ID | Central auditing, metrics, and change tracking |

**Audits must preserve the faulty state**, not solely the post-fix state. An exception contract with narrow scope that an exporter turns into a wildcard inside the engine is a **policy enforcement incident**, not a minor typo.

## 20. Lab E — Chain of Custody and Detecting Exception Record Tampering

### 20.1. Objective

Offline lab reusing the synthetic JSON files from **Lab A**. Verify SHA-256 checksums to detect post-manifest tampering of a copy. This illustrates **post-capture** integrity, does not prove a real approver signed it, and does not replace cryptographic signatures or immutable audit storage.

Requires Bash and `sha256sum` on Linux/WSL. Never use real credentials or company policy stores.

### 20.2. Create a Protected Working Copy of Synthetic Data

~~~bash
set -eu

# Only inside the temporary LAB_A directory from earlier labs.
LAB_E="$(mktemp -d)"
chmod 700 "$LAB_E"

cp exception.json "$LAB_E/"
cp observed.json "$LAB_E/"
cp release.json "$LAB_E/"

(
  cd "$LAB_E"
  sha256sum exception.json observed.json release.json \
    > evidence.sha256
  sha256sum -c evidence.sha256
)
~~~

**Expected:** all three files return `OK`. Evidence records must include **capture time, source, case ID, collector, tool version, and access policy**, not just a hash. In production, store files and checksums in write-restricted/immutable-retention storage with audited transfers.

### 20.3. Negative Test: Mutate a Copy, Never the Original

~~~bash
TEST_COPY="$(mktemp -d)"
chmod 700 "$TEST_COPY"

cp "$LAB_E/exception.json" "$TEST_COPY/"
cp "$LAB_E/observed.json" "$TEST_COPY/"
cp "$LAB_E/release.json" "$TEST_COPY/"
cp "$LAB_E/evidence.sha256" "$TEST_COPY/"

printf '\n' >> "$TEST_COPY/exception.json"

(
  cd "$TEST_COPY"
  if sha256sum -c evidence.sha256 > /dev/null 2>&1; then
    echo "FAIL: tampered record unexpectedly passed integrity test"
    exit 1
  else
    echo "PASS: modified copy detected"
  fi
)

(
  cd "$LAB_E"
  sha256sum -c evidence.sha256
)
~~~

**Expected:** the modified copy fails the old hash check, while files inside `LAB_E` remain intact and pass **`OK`**.

**Limitations:** an attacker able to edit **`evidence.sha256`** too can forge a matching manifest; therefore access controls, signed evidence, append-only/immutable logs, server-side timestamps, and custody history are required. Never call a self-generated checksum manifest a "digital signature."

### 20.4. Evidence Checklist for an Exception Decision

~~~text
Exception ID + record version
Source of truth (policy repo/object ID) + hash/signature if available
Requester/business owner/technical owner
Security reviewer/risk authority + authentic approval audit
Policy ID, finding/component, workload/service account, namespace, digest
Created/approved/activated/expired/revoked timestamps in UTC
Risk assessment + residual risk/owner and rationale
Compensating controls with proof of enforcement and on-call owners
Remediation ticket, fix milestone, extension/review history
Negative/positive CI and admission tests
Observed runtime imageIDs/Pod UIDs/agent coverage
Renew/revoke/close decision and who performed each action
Retention, access control, redacted derivatives and custody records
~~~

### 20.5. Cleanup

~~~bash
printf 'Review synthetic exception evidence folder: %s\n' "$LAB_E"
printf 'Review mutated-copy folder: %s\n' "$TEST_COPY"
~~~

After confirming both paths are your own lab folders, remove them safely. **Never use `rm -rf`** on unchecked variables or any real audit/configuration store.


## 21. Decision Table: When to APPROVE, HOLD, REJECT, REVOKE, or CLOSE?

### 21.1. Independent Gates

| Gate | PASS Condition | If Missing/Invalid |
| --- | --- | --- |
| **Identity/scope** | Exact workload, environment, `policyId`, component/finding, image digest | **`REJECT`/`NEED_SCOPE_FIX`** |
| **Business justification** | Clear necessity, alternatives evaluated, and current fix cost | **`NEED_MORE_EVIDENCE`** |
| **Security triage** | Vendor/advisory/reachability and vulnerability state verified | **`HOLD`** |
| **Residual risk** | Risk owner accepts within delegated authority | **`REJECT`/`HOLD`** |
| **Independent approval** | Security reviewer and risk approver distinct from requester, audited | **`REJECT`** |
| **Time limit** | UTC `notBefore`/`expiresAt`, TTL within policy, not expired | **`DENY`/`REVOKE`** |
| **Compensating controls** | Preventive/detective/corrective with owners, test evidence, health | **`HOLD`/`REVOKE`** |
| **Remediation plan** | Ticket, milestone, release/rollback path, and deadline | **`HOLD`** |
| **Policy integration** | Native exception accurately expresses scope; allow/deny tested | **`BLOCK_DEPLOY`** |
| **Independent hard gates** | Signature/provenance, Pod Security, and other hard policies PASS | **`BLOCK_DEPLOY`** |
| **Runtime validation** | Correct `imageID`/config, active telemetry, drift/expiry monitoring | **`HOLD`/`CLOSE_NOT_READY`** |
| **Incident state** | No active exploitation/control failure | **`IR`/`REVOKE`** |

**Operational rule:** **`APPROVE`** only when all gates relevant to the exception type have evidence. **`GO`/`DEPLOY`** is a separate release decision requiring all unwaived gates as well. **`CLOSE`** only when the bypass is no longer needed and runtime is remediated/retired.

### 21.2. Real-World Decision Scenarios

| Request | Assessment | Decision |
| --- | --- | --- |
| Fixed package exists for CVE and app has ready tests/pipeline | Fix is deployable | **`REMEDIATE`**, do not default to exception |
| No fix yet, staging-only specific digest, CNI/runtime controls tested, independent approvals, 4-day TTL | Residual risk can be evaluated | **`REVIEW_FOR_APPROVAL`** within scope |
| Scanner flagged OS package wrongly despite verified vendor backport | Classification issue, no real CVE waiver needed | **`CORRECT_TRIAGE`** and store advisory |
| Not-affected finding proven against subject digest | Valid VEX basis | **`PUBLISH_VEX`** and verify; do not open vague exception |
| Ignore all Critical CVEs across the whole registry | Unbounded scope | **`REJECT`** |
| App requests `docker.sock` mount for faster build jobs | Host-level blast radius | **`REDESIGN`/`REJECT`** standard path |
| Platform-owned monitoring agent needs host access | Privilege may be necessary yet high risk | **`PLATFORM_DESIGN_REVIEW`** and appropriate-tier signoff |
| Staging exception reused in production | Environment drift | **`DENY`/`REASSESS`** |
| Image digest changed while exception ticket did not | Subject drift | **`DENY`/`RETRIAGE`** |
| `NetworkPolicy` cited as control yet CNI does not enforce | Unproven control | **`HOLD`/`REVOKE`** |
| Owner left, expiry passed, native policy still allows | Governance/process incident | **`REVOKE`**, never auto-renew |
| Signs of credential exfiltration inside a waived Pod | Risk context shifted urgently | **`INCIDENT_RESPONSE`** |
| Pod rolled out fixed digest, standard policies PASS, alerts clean | Waiver no longer needed | **`CLOSE_AFTER_VERIFICATION`** |

### 21.3. Cases Requiring Escalation Rather Than Self-Decision

If exposure impacts the **control plane, node trust, other tenants, broad cloud IAM, registry signing keys, or highly sensitive data**, standard app-team approval paths may lack authority. Escalate to designated platform/security/risk authorities. Never equate `cluster-admin` permissions with organizational risk-acceptance authority.

**Short decision template:**

~~~text
Decision ID: EXC-DEMO-004 / version 3
Decision: APPROVE_STAGE_ONLY | HOLD | REJECT | REVOKE | CLOSE
Why: Evidence of impact, alternatives considered, threat model
Scope: env/cluster/namespace/workload/SA/image digest/policy/finding
Residual risk: level + evidence + authorized owner
Controls: prevention/detection/response test IDs + operational owners
Effective window: notBefore and expiresAt UTC
Remediation: ticket + build/release milestones
Independent approvals: actor, role, timestamp and source
Negative tests: wrong digest, expired, wildcard, unsigned, privileged
Monitoring: alert, control-failure trigger, expiry notification
Rollback/revoke authority: owner, playbook, runtime remediation plan
Decision integrity: signed record/change hash + audit reference
~~~

## 22. Checklists Before, During, and After an Exception

### Before Submitting a Request

- [ ] Verified exact policy ID, rule version, affected service, and environment.
- [ ] Obtained immutable image digest and SBOM/package PURL/CVE/advisory source for image findings.
- [ ] Classified as fix available, false positive, vendor backport, VEX not affected, or unknown.
- [ ] Evaluated alternatives: patch, rebuild, remove package, redesign workload, restrict feature/network.
- [ ] Identified requester, business/technical owners, and remediation owner.
- [ ] Stated clear technical/business justification—never merely "upcoming release."
- [ ] Set a concrete deadline and remediation milestone—never "until fixed."
- [ ] Did not request `privileged`/`hostPath`/Docker socket or cluster-wide waivers for convenience.
- [ ] Built threat model covering data, ServiceAccount/RBAC, node/tenant, and network exposure.

### Risk Review and Approval

- [ ] Security reviewer and risk authority are at the right tier and independent of the requester.
- [ ] Residual risk after compensating controls is justified; severity is never arbitrarily downgraded.
- [ ] Compensating controls span prevention/detection/response where appropriate.
- [ ] Every control has an owner, test evidence, monitoring, and failure action.
- [ ] `NetworkPolicy`/CNI, PSA/admission, and image signature/registry verification are genuinely verified.
- [ ] Scope matches exact workload/env/cluster/policy/digest/finding; no wildcards.
- [ ] `notBefore`/`expiresAt` use canonical UTC, with TTL within organizational maximum.
- [ ] Extensions require a new workflow and approval—no silent expiry bumps.
- [ ] Exception is logged in the risk register with ticket/version/audit references.

### Policy Implementation and CI

- [ ] Selected native engine supports the exact exception type or an alternative is documented.
- [ ] Never downgraded shared namespace PSA enforce or granted cluster-wide exemptions.
- [ ] Positive test for the exact active scope PASSES.
- [ ] Negative tests for expired, wrong namespace, wrong digest, and wrong policy/finding all DENY.
- [ ] Self-approval, missing ticket, control failure, and wildcard selectors all DENY.
- [ ] Independent signature/provenance/Pod Security checks are not bypassed without separate approval.
- [ ] Policy-as-code enforces branch protection, independent reviewers, and deployment auditing.
- [ ] All release Pods actually run the approved digest, not just an updated mutable tag.
- [ ] Logs capture exception applications, denials, edits, and actors.
- [ ] Failure behavior and immediate alerts exist if the policy engine errors.

### While the Exception Is Active

- [ ] Owner receives pre-expiry reminders; security/on-call has an escalation path.
- [ ] Periodic reviews verify controls remain active and remediation is progressing.
- [ ] SBOM/advisory/vulnerability DB refreshes detect newly disclosed CVEs.
- [ ] Runtime logs/egress/Secret access/API audits are monitored per risk.
- [ ] Namespace, image digest, service account, node pool, and policy version do not drift.
- [ ] Authority exists to stop/revoke/contain immediately if a control fails.
- [ ] Legacy Pods still running upon exception expiry can be identified.
- [ ] No raw tokens/secrets/private keys appear in tickets or dashboards.
- [ ] If active exploitation emerges, switch to IR instead of citing the waiver.

### Revocation, Remediation, and Closure

- [ ] Native exception is removed/deactivated—not merely moving the ticket to Closed.
- [ ] New noncompliant admission/CI requests are DENIED while compliant requests PASS.
- [ ] Root cause vulnerability/config is fixed or workload is retired.
- [ ] Pod/`imageID`/SA/RBAC/mounts/effective runtime policies are verified within scope.
- [ ] Zero Pods retain abnormal exposure past the accepted milestone.
- [ ] Temporary compensating controls no longer needed are safely retired to avoid config clutter.
- [ ] Incident review and credential/node remediation occur if risk materialized.
- [ ] Closure record includes actor, UTC timestamp, evidence IDs, risk owner, and audit hash.
- [ ] Excessive renewals enter a technical-debt reduction or policy-redesign backlog.
- [ ] Audit history is never purged under routine cleanup requests.

## 23. Scenario Exercise: Vendor Fix Pending and Scope Creep

### 23.1. Context

A payment application running in **Kubernetes staging** has a parser-dependency CVE in image digest **A**. The security scanner rates it High, and the vendor has not released a patched package for the running distro. The team needs one week for partner integration testing before migrating the library.

An exception request states:

~~~text
Finding: DEMO-CVE-PARSER (synthetic)
Workload: payments-api, staging, namespace payments-staging
Image: sha256:DEMO_IMAGE_A (placeholder)
Reason: vendor fix unavailable; integration test window
Requested expiry: 2027-03-08T00:00:00Z
Approvals: product owner only
Controls: "network secure; team watches logs"
Request: ignore all critical findings for payments namespace
Remediation: no ticket yet
~~~

**New development:** CI later spots a developer using mutable tag **`payments:stable`** as the subject, and an exception-mapping PR changes the namespace selector from **`payments-staging`** to **`*`**. A ServiceAccount in the namespace can read more Secrets than needed; the CNI network egress monitor is dropping events. No exploitation evidence exists yet, but compensating controls are unverified. This is a **comprehensive governance exercise**, not a real incident.

### 23.2. Practical Tasks

1. Classify the finding as affected/unfixed/false positive/not affected/unknown based on which sources.
2. Identify missing data needed to assess exploitability and business impact.
3. Explain why "ignore all critical findings" is an overly broad exception.
4. Rewrite scope by environment, namespace, workload, ServiceAccount, **exact digest A**, `policyId`, and **`DEMO-CVE-PARSER`**.
5. Identify independent approvers and risk authority for this scope.
6. Propose fix milestones/alternatives: disable parser feature, bound input/egress, migrate package, rebuild signed image.
7. Write **preventive, detective, and corrective controls** with owners and test evidence for each.
8. Prove `NetworkPolicy` enforcement rather than mere manifest existence.
9. Assess the impact of the ServiceAccount holding broad RBAC permissions.
10. Address the runtime/CNI monitor dropping events: can approval proceed beforehand?
11. Design DENY tests when image digest changes, namespace becomes wildcard, `policyId` differs, and expiry passes.
12. Explain why the product owner cannot be the sole approver for residual security risk.
13. Write a UTC TTL plus pre-expiry alerting and timely revocation mechanisms.
14. Design an equivalently scoped native exception **only after** verifying policy engine/schema.
15. Explain PSA namespace exemptions and why a shared namespace must not be relaxed to `privileged`.
16. Define GO/HOLD/REJECT criteria and owners for each case.
17. When a PR changes the namespace selector to **`*`**, define escalation, auditing, and revocation steps.
18. Assuming image B is patched, design closure steps and runtime verification.
19. Assuming Pods were admitted prior to expiry, explain why admission expiry does not auto-stop running Pods.
20. Draft a brief executive risk memo covering scope, residual risk, approvers, controls, expiry, and milestones.

### 23.3. Suggested Conclusion

Given initial data, the right decision is **`HOLD` / `NEED_MORE_EVIDENCE`**: approvals lack independence; ignoring all Critical findings is overbroad; digest subject is mutable; controls are untested; no fix ticket exists; ServiceAccount permissions are broad; and CNI monitoring is impaired. If the risk authority determines residual risk cannot be reduced to an acceptable level, **`REJECT`**. Never wait for an active exploit to reject a poorly controlled request.

Remediation path: use verified digest A, check package/advisory, isolate exact CVE, restrict feature/network/RBAC, restore CNI monitoring, run positive/negative policy tests, and establish a remediation plan, TTL, and independent approvals. Only then **consider** a time-boxed staging-only exception; **`APPROVE`** never automatically authorizes promotion to production.

### 23.4. Acceptance Rubric

| Criterion | Required Evidence |
| --- | --- |
| Security triage | Distro/PURL/advisory, CVE status, and reachability |
| Scope | Exact digest, policy/finding, non-wildcard workload/namespace/env |
| Risk ownership | Business owner, security reviewer, and risk approver distinct from requester |
| Rationale | Business need, alternatives, residual risk, and justification |
| TTL | UTC `notBefore`/`expiresAt`, alerting/expiry/review cycle |
| Controls | Prevention/detection/response, owners, evidence, and failure actions |
| Policy correctness | Lab A/B/C negative tests DENY accurately; independent gates remain intact |
| K8s safety | Lab D PSA Restricted positive/negative tests; no `hostPath` applied |
| Monitoring | Runtime/CNI/API audit health and drift detection |
| Response | Revoke/rollback/runbook when controls fail or incidents occur |
| Closure | Signed fixed digest and actual running Pod IDs verified |
| Evidence | Approval/audit hashes, case ID, risk register, and retention |

## 24. Self-Check Questions

1. How does a policy exception differ from risk acceptance?
2. How should false positives and vendor backports be recorded instead of vaguely waived?
3. What subject/component/vulnerability must a VEX `not_affected` statement bind to?
4. Why must a CVE ID alone never serve as scope across all images?
5. How does an image tag differ from an OCI digest, and why do exceptions need an immutable subject?
6. Does a staging exception automatically apply to production?
7. Who must approve residual risk, and why does the requester lack sufficient authority?
8. Is "daily log review" a good compensating control?
9. Does an existing `NetworkPolicy` object prove the CNI is blocking traffic?
10. Why does a read-only Docker socket mount fail to ensure the Docker API is read-only?
11. How should you handle an app requesting `privileged` just to write files?
12. When a workload changes ServiceAccount/RBAC, does the old exception remain valid?
13. Why separate preventive, detective, and corrective controls?
14. If a refreshed scanner DB uncovers a different CVE, does the old exception cover it?
15. Which timestamp format should `notBefore`/`expiresAt` use to prevent timezone drift?
16. Once `expiresAt` is reached, what must the policy evaluator do?
17. Why might a running Pod remain noncompliant after an exception expires?
18. Does Kubernetes PSA provide a standard per-Pod "exception annotation"?
19. What is the difference between PSA namespace labels and cluster-admin exemptions?
20. Why not copy Kyverno's `PolicyException` schema verbatim into Gatekeeper?
21. Does a valid governance record prove the native policy engine is enforcing?
22. Why must a release gate independently check signatures/provenance after a CVE is waived?
23. When a runtime monitoring agent loses coverage, what must the reviewer re-evaluate?
24. Which behaviors require immediate exception `REVOKE` and IR escalation?
25. Why is a checksum neither a digital signature nor a complete chain of custody?
26. When to renew vs. close, and why must renewal never be automatic?
27. What evidence is needed to confirm a fixed digest is actually running?
28. Can a privileged platform agent require an exception, and who owns its design review?
29. Why should a ticket never be closed merely because a GitOps manifest changed?
30. When a native policy exception accidentally becomes a wildcard, which root causes must be addressed?

## 25. Reference Documentation and Summary

**Official documentation for verifying schemas and mechanisms by exact version; `governance.demo.invalid` and `DEMO-CVE` examples in this lesson are neither native APIs nor real findings:**

- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Validating Admission Policy: https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Images: https://kubernetes.io/docs/concepts/containers/images/
- Kyverno — Policy Exceptions: https://kyverno.io/docs/exceptions/
- OPA Gatekeeper — Project documentation: https://open-policy-agent.github.io/gatekeeper/
- Open Policy Agent — Policy tests: https://www.openpolicyagent.org/docs/policy-testing
- Falco — Runtime Security: https://falco.org/docs/
- Sigstore — Cosign and supply-chain signatures: https://docs.sigstore.dev/
- CycloneDX — SBOM and VEX: https://cyclonedx.org/
- CSAF — OASIS VEX advisory format: https://docs.oasis-open.org/csaf/csaf/v2.0/
- OpenSSF — Supply-chain Security Guidance: https://openssf.org/
- NIST — SP 800-53 Security and Privacy Controls: https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final

### 25.1. Ten Key Points to Remember

1. **A security exception is a controlled temporary decision**, not a global kill-switch for security gates.
2. **Triage first:** false positives, vendor backports, VEX not affected, affected CVEs, and unknowns must not be handled identically.
3. **Justification must be concrete:** business/technical need, alternatives, threat model, remediation ticket, and milestones.
4. **Scope as narrowly as possible:** environment, namespace, workload identity, `policyId`, finding/component, and immutable image digest.
5. **Approvals must be independent:** requester, security reviewer, and risk approver have clear accountability and authority.
6. **TTL must be technically enforced:** expired records deny new requests; reconciliation handles runtime drift and already-admitted Pods.
7. **Compensating controls must be verifiable:** prevention/detection/response with owners, evidence, and failure actions.
8. **Policy engines have distinct schemas:** illustrative governance records do not become Kyverno/Gatekeeper/PSA exemptions automatically.
9. **Waiving one finding does not bypass other controls:** signatures/provenance, Pod Security, RBAC, and runtime monitoring still apply.
10. **Close only when remediated and verified**, never when a ticket flips to Closed: revoke native bypasses, verify CI/admission, and inspect live Pods/`imageID`s.

**Closing statement:** An exception is valid only when the organization **knows precisely what risk is accepted, where, until when, who is accountable, how compensating controls are operating, and how to revoke when conditions change**. If any of these foundational elements is missing, the safe decision is **`HOLD` or `REJECT`**—never write an allowlist just to make a release deadline.
