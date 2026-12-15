# Configuration baseline: Establishing configuration baselines to ensure system security

## 1. What is a configuration baseline?

A **configuration baseline** is a collection of configuration values, states, and rules that have been **scoped, tested, approved, and version-controlled** for a class of assets or a system at a point in time. A baseline serves as the reference benchmark for deploying consistent configurations, controlling changes, and detecting discrepancies (*configuration drift*).

In **configuration assurance**, the core question is not merely "is the server securely configured?" but rather:

1. Which configurations are approved by the organization, for which assets, and in which environments?
2. Why do those values satisfy the defined security requirements and risks?
3. Is there reliable evidence that the running configuration conforms to the approved baseline?
4. When changes or drift occur, who detects them, who handles them, and how are results recorded?

For example, a payment processing service running on Kubernetes is required not to auto-mount ServiceAccount tokens, to run as a non-root user, and to block privilege escalation. These requirements only become a useful baseline when translated into **testable rules**, bound to a specific workload group, versioned, and assigned an owner.

A baseline may also include operational requirements such as logging configuration, timeouts, replica counts, or resource limits. For *security assurance*, we focus on values that affect security, while still evaluating their impact on availability and operability.

### Distinguishing commonly confused concepts

| Concept | Role | Example |
| --- | --- | --- |
| **Security objective** | Protection goal to achieve | Workloads must not escalate privileges |
| **Hardening guideline/standard** | Recommendations or standardized rules to reduce attack surface | Vendor hardening guides, version-matched CIS Benchmark |
| **Configuration baseline** | Specific approved value set for a defined scope | For production workloads: `allowPrivilegeEscalation: false` |
| **Desired state** | Expected configuration from declarative code or management systems | Kubernetes manifests stored in Git |
| **Actual state** | Actual configuration observed from running systems | Values read from Deployments, Pods, and admission/audit logs |
| **Evidence** | Data with clear provenance, timestamp, and verification method | Check results with baseline version, asset ID, timestamp, and raw evidence |

**A baseline is not synonymous with a golden image, a hardening script, or a checked-off checklist.** Those items may be mechanisms for deploying or checking a baseline. A baseline must answer "which standard values are currently in effect?" and "who approved them?"

## 2. Scope and components of a baseline

A system typically has multiple configuration layers; each layer has different configuration sources and verification methods:

| Layer | Example baseline content | Appropriate observation sources |
| --- | --- | --- |
| Operating system, VMs | SSH, firewall, file permissions, time sync, allowed services | Actual config files, server management tools, read-only check commands |
| Container / Kubernetes | Security context, image digest, ServiceAccount permissions, network policy | Manifests, admission policies, API server, Pod state |
| Cloud and network | IAM, public exposure, encryption, network ACLs, audit logging | Cloud config APIs, IaC state/plan, change logs |
| Database / application | TLS, privileged accounts, audit logs, secret references | Admin APIs, authorized config queries, runtime diagnostics |
| Deployment tooling | Pipeline edit permissions, IaC checks, release approvals | Repositories, CI/CD logs, runner config and access rights |

No single baseline fits all environments. For instance, an open port for a public production service may be disallowed on an internal database. Therefore, **each baseline must explicitly identify its applicability target**: asset type, technology version, environment, network zone, criticality, and approved exclusions.

A minimal baseline record should include:

- **Identifier and version:** baseline ID, `draft/approved/retired` status, version, effective date.
- **Scope and ownership:** applicable asset group, environment, system owner, control owner, and approver.
- **Testable rules:** ID, setting/condition to meet, expected value, severity/priority, applicability conditions.
- **Security rationale:** requirement or risk addressed by the rule; references to hardening docs and source versions.
- **Verification method:** pre-deployment checks, admission checks, runtime checks, or a combination; how PASS/FAIL/UNKNOWN are determined.
- **Change management:** repository/revision, approval history, rollback procedure, time-bound exceptions.

Secret values such as passwords, private keys, and tokens **must not be placed directly into baselines or check evidence**. A baseline should only describe requirements for secret referencing, access permissions, encryption, and rotation.

## 3. From security objectives to provable configurations

A strong baseline establishes a traceability chain:

`Risk → Security requirement → Configuration rule → Verification method → Evidence → Decision`

Example for a Kubernetes service group:

| ID | Risk / requirement | Baseline rule | Verification method |
| --- | --- | --- | --- |
| K8S-01 | Workloads not needing Kubernetes API access should avoid receiving default tokens | `automountServiceAccountToken: false` | Inspect workload PodSpec and created Pods |
| K8S-02 | Restrict processes from running with root privileges | `runAsNonRoot: true`, including container-level overrides | Inspect effective config and test deployment |
| K8S-03 | Reduce ability to execute dangerous syscalls | `seccompProfile.type: RuntimeDefault` | Inspect PodSpec and enforced policies |
| K8S-04 | Prevent containers from escalating privileges | `allowPrivilegeEscalation: false` for all in-scope containers | Inspect all containers and exception cases |

**Note:** Specific values in the table are **conditional examples** for an appropriate workload group, not a default policy for every cluster. Workloads that need Kubernetes API access must have their permissions and token issuance assessed separately; applications requiring write access or special privileges must be redesigned or granted an approved exception prior to enforcement.

### Example baseline record in YAML

This is an **illustrative format for storing control rules**, not a Kubernetes manifest or resource that can be applied directly with `kubectl apply`.

```yaml
baseline:
  id: K8S-WORKLOAD-PROD
  version: "1.2.0"
  state: approved
  scope:
    environment: production
    kind: Deployment
    selector: "security-tier=critical"
  owner: Platform Security
  approvedBy: Security and Operations
  sourceRevision: "<git-commit-sha>"

checks:
  - id: K8S-01
    path: spec.template.spec.automountServiceAccountToken
    operator: equals
    expected: false
    severity: high

  - id: K8S-02
    path: spec.template.spec.securityContext.runAsNonRoot
    operator: equals
    expected: true
    severity: high

  - id: K8S-03
    path: spec.template.spec.securityContext.seccompProfile.type
    operator: equals
    expected: RuntimeDefault
    severity: medium

  - id: K8S-04
    path: spec.template.spec.containers[*].securityContext.allowPrivilegeEscalation
    operator: allEqual
    expected: false
    severity: high
```

In a real evaluation system, you must clearly define how to handle missing fields, additional containers such as init containers and ephemeral containers, inheritance/overrides, Kubernetes versions, and dependent conditions. For example, `runAsNonRoot: true` at the Pod level **can be overridden by a container-level value**. Checking a single JSON path while ignoring effective semantics can produce false PASS results.

For each rule, clearly specify:

1. **Applicability:** which targets must comply; conditional exceptions.
2. **Assertion:** machine-verifiable condition; for multi-container sets, evaluate all relevant elements.
3. **Evaluation:** PASS if satisfied, FAIL if violated, UNKNOWN if unobservable or lacking permissions/data.
4. **Remediation:** what change is appropriate and who is authorized to apply it.

## 4. Process for building and approving a configuration baseline

### Step 1. Inventory assets and define scope

Identify platform versions, owners, business roles, environments, data sensitivity, network connection points, and dependencies. You cannot conclude a system is "baseline-compliant" without first defining the **denominator**: how many assets ought to be checked.

### Step 2. Select reference standards and analyze risk

Consult vendor hardening guides, version-appropriate CIS Benchmarks, architectural requirements, and internal policies. Translate recommendations into system-appropriate requirements. Any tailoring of original recommendations must document rationale, impact, and decision maker.

For example, disabling unnecessary functionality reduces attack surface, but disabling a service used for backups or monitoring can break operations. Baselines must be tested on representative workloads before approval.

### Step 3. Codify into rules and checks

For each objective, specify expected values, how configuration is read, how results are determined, priority, and remediation guidance. Prioritize automatable rules, while also documenting controls requiring manual evidence. Design checks to distinguish **non-compliant** from **insufficient data**.

### Step 4. Test and approve version

Test in a representative environment, assessing security impact, stability, performance, and rollback capability. Record approval from both security control owners and operations owners per organizational process. Tag the approved version, protect the baseline branch, and record release metadata.

### Step 5. Publish and deploy under control

Apply via images, configuration management tools, Infrastructure as Code, policy-as-code, or pipelines. For broad changes, roll out to small/canary groups first; compare actual outcomes against the baseline and monitor errors and recoverability.

### Step 6. Monitor drift and update

Assess periodically, post-deployment, after configuration changes, and post-incident. When platform versions, control requirements, or risk context change, release a new baseline version through the review/approval workflow. Retain older versions long enough to trace historical deployments and past audit results.

```mermaid
flowchart LR
    A["Inventory and risks"] --> B["Baseline rules"]
    B --> C["Testing and approval"]
    C --> D["Controlled deployment"]
    D --> E["Compare actual state"]
    E --> F{"Any drift?"}
    F -->|No| G["Store evidence, monitor"]
    F -->|Yes| H["Triage, remediate/exception"]
    H --> E
    G --> A
```

## 5. Evaluating baseline compliance and collecting evidence

Evaluating at **multiple points in time** detects different classes of discrepancies:

| Stage | What is checked? | Known limitations |
| --- | --- | --- |
| In pull request / CI | Manifests, IaC, image builds, policy-as-code before merge | Valid source code does not guarantee runtime is deployed accurately |
| Before or at deployment | Admission policies, deploy config sent to platform | Can miss direct post-deploy changes or dynamic settings |
| While system is running | Effective config via API/runtime, change logs, inventory | Valid only for assets actually collected and within the observed timeframe |
| Periodic / ad hoc | Detect drift, out-of-process changes, expired exceptions | Point-in-time snapshots cannot prove continuous compliance between scans |

**Configuration drift** is the discrepancy between actual state and the applicable reference benchmark. Drift can stem from manual edits, updates, automation mechanisms, default settings changing across versions, or systems not yet receiving a new baseline version. A discrepancy alone does not confirm an attack; cause and impact must be triaged.

Each check result should record:

- Unique identifier of the asset and environment; relevant software/platform versions.
- Rule ID, **effective baseline version**, expected value, and observed value.
- Collection timestamp (with time zone), data source, evaluation tool/rule version.
- Result `PASS`, `FAIL`, `UNKNOWN`, or approved `EXCEPTION`; rationale and finding ID.
- Link or hash to raw evidence, remediation history, and retest timestamp.

Illustrative example record when drift is detected:

```json
{
  "assetId": "cluster-prod-a/payments/payment-api",
  "baselineId": "K8S-WORKLOAD-PROD",
  "baselineVersion": "1.2.0",
  "ruleId": "K8S-02",
  "observedAt": "2026-11-28T03:00:00Z",
  "expected": true,
  "actual": false,
  "result": "FAIL",
  "evidenceRef": "audit://findings/CFG-1042"
}
```

This is **hypothetical scenario data**, not a real scan result. In practice, evidence must be protected against unauthorized tampering, access-restricted, and retained per organizational policy. Never collect plaintext secrets solely to prove a secret exists.

A tool may report `PASS` for assets it sees while missing untagged assets, uninventoried assets, or assets failing due to access errors. Therefore, assurance reports must present both **coverage** and **results for checked assets**.

### Example acceptance criteria for an assessment cycle

- 100% of in-scope production assets are identified and classified as **checked** or **unable to check**; never automatically treat skipped assets as PASS.
- Mandatory rules have no unresolved FAILs. Exceptions are tracked separately with risk approval and expiration dates.
- Evidence is sufficiently fresh per the cadence agreed for the system's risk level. For instance, an organization may require checks immediately after deploy and daily re-checks for critical assets; this is an **example internal policy**, not a universal mandatory threshold.
- Fixed findings must be **retested** against actual state and linked to remediation records.

## 6. Managing changes, exceptions, and drift

A baseline requires change management discipline, because a "standard configuration" is meaningless if anyone can arbitrarily alter the benchmark to legitimize a misconfigured system.

### Approved changes

When a baseline needs updates, create a change request with business rationale, risk, impact scope, impact analysis, test plan, and rollback plan. After approval, release the new baseline version, update check mechanisms, and track transitions for assets still on older versions. When evaluating drift, always compare against the **version applicable to that asset at the time of inspection**.

### Controlled exceptions

Some systems cannot immediately satisfy a rule due to compatibility or technical constraints. An exception must include at least: exempted rule, asset/scope, justification, residual risk assessment, compensating controls (if any), approver, expiration date, and remediation plan. **An exception does not turn a rule into PASS**; reports must keep a separate status so reviewers see remaining risk.

### Handling drift

1. **Detect:** confirm discrepancy between actual state and effective baseline.
2. **Triage:** identify change source, severity, affected assets, and whether the change was approved.
3. **Respond:** block rollout on gate violations, revert to the compliant configuration, fix via pipeline, or apply an approved exception based on risk.
4. **Verify:** re-inspect runtime, confirm effective configuration, and monitor operational impact.
5. **Trace:** link alerts, change requests, handlers, before/after evidence, and root cause.

Never "approve" drift simply by editing desired state to match actual configuration. That constitutes a baseline change request and must go through security review.

## 7. Practical scenario: drift in production

An operations team manages `payment-api` using GitOps. Baseline `K8S-WORKLOAD-PROD@1.2.0` requires `runAsNonRoot: true`. During an emergency incident fix, a change causes the container's effective configuration to become `runAsNonRoot: false`.

**Progression and assurance decisions:**

1. The runtime checker detects `K8S-02 = FAIL`, recording cluster, namespace, workload, timestamp, applied baseline, and observed value. A diff in Git is merely a supplementary signal; the runtime result is evidence of actual state at the time of inspection.
2. The owning team confirms this configuration falls outside approved scope, assesses the possibility of processes running with improper privileges, and identifies affected Pods.
3. Unless a valid emergency exception exists, the team remediates through managed configuration, performs a controlled redeployment, and verifies both the Deployment and new Pods. If the change is necessary, it requires risk approval, an expiration date, and compensating controls.
4. The evaluator re-runs the rule, updates the result with the new timestamp, and retains the prior FAIL record. A subsequent passing check does not erase the historical non-compliance window.

This is the difference between **isolated configuration checking** and **configuration assurance**: the organization not only detects an incorrect value, but can prove blast radius, remediation decisions, accountability, and verified outcomes.

## 8. Measuring assurance effectiveness

Several metrics help convey the true state, provided calculation methods are disclosed:

| Metric | Meaning | Note |
| --- | --- | --- |
| **Coverage** | In-scope assets with valid check evidence / total assets requiring checks | Unseen assets or scan errors remain in the denominator |
| **Compliance rate** | Applicable asset–rule pairs with PASS / total validly evaluated pairs | Report FAIL, UNKNOWN, and EXCEPTION separately; do not fold exceptions into PASS |
| **Drift rate** | Assets with at least one discrepancy / total observed assets | Metric depends on scan frequency and coverage |
| **Time to remediate** | Time from detection to verified remediation | Group by severity |
| **Exception aging** | Count and age of active or overdue exceptions | Control risk of indefinite exceptions |

For assets with unknown baseline versions, inaccessible runtime, or missing evidence, the accurate status is **UNKNOWN / unable to evaluate**, rather than assuming compliance. Prioritize improving inventory, collection permissions, and rule evaluator accuracy before using PASS rates as a measure of success.

## 9. Common pitfalls

- **Copying benchmarks verbatim:** applying every setting without evaluating version, functionality, and risk; causes outages or uncontrolled exceptions.
- **Having config files without an approved baseline:** unable to determine who authorized changes or which version is authoritative.
- **Checking only source code/IaC:** missing changes made via console, API, runtime, or overridden policies.
- **Reporting PASS when checks fail:** confusing missing data, insufficient permissions, or out-of-scope assets with compliance.
- **Scanning without tracking remediation:** lacking owners, SLAs, retesting, or closure history.
- **Indefinite exceptions:** turning a critical control into an unenforceable recommendation.
- **Storing excessive sensitive data in evidence:** configuration snapshots exposing tokens, certificates, keys, or customer data.

## 10. Self-check questions

1. An IaC repository passed policy checks, but actual cloud configuration was edited via the console. What additional evidence sources are needed for an assurance assessment?
2. An asset lacks permissions to read runtime configuration. Should the result be recorded as PASS, FAIL, or UNKNOWN? How does this affect coverage?
3. A team wants to temporarily disable a hardening rule due to an operational incident. What must the exception record contain, and when must it be re-evaluated?
4. Why must baseline version be stored alongside observation timestamp when detecting drift?

**Guidance:** A strong answer identifies asset scope, approved configuration benchmark, actual evidence, discrepancy classification, and remediation decision authority.

## 11. References for deeper reading

- **NIST SP 800-128** – *Guide for Security-Focused Configuration Management of Information Systems*: configuration management aligned with security objectives.
- **NIST SP 800-53**, **CM** control family – especially CM-2 (Baseline Configuration), CM-3 (Configuration Change Control), CM-6 (Configuration Settings): mapping between baselines, changes, and configuration settings.
- **CIS Benchmarks** and official vendor hardening guides: reference sources for settings; must select exact product versions and tailor to context.
- **Kubernetes Documentation**, topics *Security Context*, *Pod Security Standards*, and *Admission Controllers*: reference for configuration semantics and workload policy enforcement.

A configuration baseline establishes a **verifiable benchmark** for continuous security assurance. Its value lies in the complete linkage among security requirements, approved state, observed state, evidence, and accountability when the two states diverge.
