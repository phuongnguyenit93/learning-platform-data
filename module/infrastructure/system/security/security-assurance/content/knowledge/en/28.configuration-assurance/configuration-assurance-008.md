# Drift Detection: Detecting Configuration Drift and Assuring Continuous Security Posture

## 1. Learning objectives

After this lesson, learners can:

- Explain **configuration drift** and **drift detection**, distinguishing configuration drift from approved changes, inventory errors, transient differences, and baseline updates.
- Design comparisons across **approved security baselines**, **desired state in code**, and **effective state of running assets**.
- Combine periodic, event-driven, and policy-as-code checks to detect drift across cloud infrastructure, IAM, operating systems, containers, and Kubernetes.
- Triage alerts by security impact, manage controlled exceptions, investigate root causes, and verify remediation results.
- Build **assurance evidence** with clear scope, timestamps, baseline versions, and traceability; measure coverage and detection latency.

This content sits within the **Configuration assurance** chapter of the `SECURITY_SECURITY_ASSURANCE` service. The program's goal is **evidence-based** evaluation proving systems meet security objectives—from risks and security controls to testing, auditing, finding remediation, and continuous monitoring across both development and operations.

## 2. What is drift detection and why does it matter?

**Configuration drift** is the discrepancy between an asset's actual configuration state and a defined reference state. In security assurance, the reference should be the **approved security baseline applicable to that exact asset, environment, version, and timestamp**.

**Drift detection** is the process of collecting configuration data, normalizing it, comparing against the reference, evaluating discrepancies, and flagging cases capable of altering the system's security posture.

Example: a team deployed a security group for API servers allowing HTTPS from the Internet and SSH only from the management VPN. While troubleshooting an incident, an operator opened SSH from `0.0.0.0/0` and forgot to close it. The Terraform file in Git still holds the old configuration, yet the effective cloud network rule differs. Inspecting only the repository could falsely lead the team to conclude the asset is secure.

Drift detection clarifies three questions:

1. **What changed or diverged?** Identify the asset, configuration field, expected value, and observed value.
2. **Does this discrepancy have a security impact?** Link it to requirements, threat models, exposure levels, and exception policies.
3. **Can detection and handling be proven?** Retain observation source, timestamp, rule version, handler, and re-verification results.

### 2.1. Four states to distinguish

| State | Question to answer | Example |
|---|---|---|
| **Approved baseline** | Which value did security and system owners approve? | Do not open admin ports to the Internet |
| **Declared desired state** | What do IaC/manifests/policies declare? | Terraform restricts SSH to VPN CIDR |
| **Observed state** | What value do APIs, agents, or checkers see? | Security group has an SSH rule from all IPv4 |
| **Effective state** | When policies combine, what does the system actually allow? | SSH flow is permitted from the Internet by routes and other firewalls |

The last two concepts do not always match. For instance, a security group may have an open rule while a firewall at another layer still blocks it; IAM permissions shown in a standalone policy may still be shaped by inherited policies, permission boundaries, or explicit denies. For critical controls, assess **effective permissions and behavior**, not merely text comparisons on one file.

### 2.2. Distinguishing drift from similar situations

- **Unauthorized drift:** production values change out of band or violate the baseline; e.g., disabling audit logs, escalating IAM rights, or opening public access.
- **Approved change:** baseline and desired state are approved, deployed with a change ID, and verified; this is managed change.
- **Temporary deviation:** time-bound, approved divergence to handle an incident; still must be recorded, monitored, and closed.
- **Environmental difference:** production and development use different baselines; never use one environment's baseline to misclassify another.
- **Generated/runtime values:** pod IPs, update timestamps, and platform-generated IDs change normally; not every discrepancy is a violation.
- **Baseline evolution:** security requirements are tightened; existing configs may remain unchanged yet become *non-compliant with the new baseline*. This is a compliance finding, not necessarily an unauthorized asset modification.
- **Assessment gap:** lost collection permissions, broken data sources, or assets absent from inventory; the accurate status is `UNKNOWN` or `NOT_ASSESSED`, never `PASS`.

Thus, saying "drift exists" is only the starting point of investigation; it is not enough to conclude root cause, severity, or compromise.

## 3. Sources of drift in modern systems

Drift can appear at many levels, even when teams adopt Infrastructure as Code (IaC).

| Source | Real-world scenario | Potential risk |
|---|---|---|
| Manual edits | Modifying a firewall rule directly in the console | Exposed ports, broken network segmentation |
| Emergency changes | Temporarily disabling auth or logging to fix an error | Lost access control or investigative audit trail |
| Competing automation managing the same asset | Two controllers overwriting the same field | Oscillating changes, policy losing effect |
| Non-uniform rollouts | Some pods/nodes still run older configs | Part of the system retains attack surface |
| Provider/platform updates | Changes to default values or service versions | Baseline needs re-validation |
| Inherited privileges | A user group added to an overly broad role | Effective permissions exceed design |
| Unmanaged new assets | Creating databases or cloud accounts outside pipelines | Assets lack baselines and go unscanned |
| Incident recovery discrepancies | Restoring an old snapshot lacking newer security controls | Reintroducing previously weak configurations |

**Critical security drift** typically involves identities/privileges, network exposure, secrets, encryption, logging capability, runtime privileges, security enforcement mechanisms, and backup configurations. Some discrepancies affect only performance or operations; they may still need fixing, yet should not trigger security alerts at the same priority.

### 3.1. Drift by layer

- **Source drift:** Git/IaC contents diverge from the approved baseline, e.g., a developer disables TLS verification in a config file.
- **Deployment drift:** deployed release artifacts or resources no longer match the desired version.
- **Runtime drift:** running values change, e.g., roles or firewalls edited directly via API.
- **Effective-policy drift:** actual permission grants or network flows violate requirements due to multi-policy interactions.

Checks at each layer yield different evidence. A passing CI scan speaks only to inputs at scan time; it does not prove the state of all running assets afterward.

## 4. Designing baselines so drift detection is meaningful

### 4.1. Identifying sources of truth and applicability scope

In real systems, "source of truth" often spans multiple layers:

- **Security policy / baseline:** defines what *must* hold; links security objectives and risks.
- **IaC / GitOps:** describes a concrete desired state and change history.
- **Asset inventory:** identifies which assets actually exist, who owns them, and which baseline applies.
- **Runtime API/agents:** provide point-in-time observations at inspection.
- **Approval / exception registry:** provides the basis explaining time-bound deviations.

Never treat the entire current state of Git as "safe" if Git holds an unapproved change or an outdated baseline. Likewise, never adopt runtime as the new standard simply because a configuration has persisted for a long time.

Each rule should define minimum fields:

| Field | Example | Purpose |
|---|---|---|
| `rule_id` | `NET-ADMIN-001` | Stable identifier |
| `objective` | Restrict administrative access from the Internet | Links to security objective |
| `scope` | Production resources with administrative ports | Identifies assets requiring checks |
| `expected` | SSH only from approved management network | Pass criteria |
| `evaluation` | Evaluate effective ingress rules and network scope | Check logic |
| `severity` | High if admin exposed to Internet | Response prioritization |
| `baseline_version` | `NET-BASELINE-2026.1` | Reproducible conclusions |
| `owner` | Platform security / network operations | Finding remediation |

### 4.2. Avoiding false comparisons on dynamic configurations

Before comparing, the detector requires **canonicalization / normalization**:

1. Select **security-relevant fields**, e.g., `allowPrivilegeEscalation`, `publicAccess`, `adminCidr`.
2. Normalize types and equivalent representations: canonical CIDRs, case sensitivity where valid, order-independent rule arrays, time units.
3. Define "missing attribute" semantics: `null`/omitted is not automatically equal to `false`; it may depend on platform defaults.
4. Handle platform-generated values: pod IPs, update timestamps, resource versions, autoscaling state.
5. Evaluate **approved exceptions** by rule/asset ID and expiration; preserve exception trails rather than deleting findings.
6. Distinguish configurations **pending rollout** from genuinely wrong configs; evaluate against allowed deployment windows.

Example: Kubernetes auto-populates default fields on objects; differences between `kubectl get` output and YAML files do not always break a security control. Conversely, if the default violates requirements, omitting a field can still be a defect even when the declarative file leaves it blank.

### 4.3. Leave no assets outside monitoring

Coverage is a prerequisite for assurance. A system scanning 100% of known servers accurately yet missing all newly provisioned cloud resources still fails to assure security. Reconcile inventory against independent sources like cloud asset APIs, Kubernetes APIs, CMDBs, and provisioning data; define policies for unowned assets or assets lacking an assigned baseline.

## 5. Drift detection architecture

A pipeline can be designed as follows:

```mermaid
flowchart TD
    A["Approved security baseline"] --> E["Rule evaluation"]
    B["Git / IaC / GitOps revision"] --> E
    C["Asset inventory and scope"] --> D["Runtime collection"]
    D --> F["Normalize / canonicalize"]
    F --> E
    G["Approved exceptions"] --> E
    E --> H{"Result?"}
    H -->|Compliant| I["PASS + evidence"]
    H -->|Insufficient data| J["UNKNOWN + coverage alert"]
    H -->|Discrepancy| K["Risk triage + finding"]
    K --> L["Investigate / remediate / exception"]
    L --> M["Recheck effective state"]
    M --> E
```

**Sample check flow:**

1. **Discover:** retrieve in-scope asset list, identifying owner, environment, asset type, version, and classification labels.
2. **Resolve:** select the exact versioned baseline/rules plus active exceptions.
3. **Collect:** read configurations from authoritative sources with least privilege; use multiple sources when verifying effectiveness.
4. **Normalize:** strip meaningless differences, standardize data, and retain fields needing evaluation.
5. **Evaluate:** emit `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE` with clear rationale and scope.
6. **Correlate:** cross-reference changelogs, audit logs, rollouts, and tickets to explain the discrepancy.
7. **Respond:** prioritize by risk; open findings, alert, safely remediate, or approve exceptions.
8. **Verify:** re-inspect actual state and store finding closure evidence.

When alerting, retain **expected value**, **observed value**, and **observation timestamp**. Missing any of the three weakens re-verifiability and root-cause proof.

### 5.1. Check triggering modes

| Approach | Advantages | Limitations and caveats |
|---|---|---|
| **Periodic snapshot / polling** | Re-evaluates all assets, catches changes with missed events | Time gaps between scans; consumes API quotas |
| **Event-driven detection** | Fast detection upon API changes, IaC applies, IAM updates | Events can be delayed, dropped, duplicated, or lack effective state |
| **Continuous reconciliation (GitOps)** | Controller drives state toward desired state and signals divergence | Covers only objects/fields managed by the controller; does not prove desired state is secure |
| **Policy-as-code at deployment/admission** | Blocks non-compliant configs before reaching runtime | Misses out-of-band changes or pre-existing assets without re-evaluation |
| **Behavior / reachability checks** | Tests real effects such as reachable ports or effective rights | Can be costly or impact load; requires safe test design |

An effective strategy typically combines **events for early detection**, **periodic snapshots for full reconciliation**, and **behavioral checks** for high-risk controls. Scan cadence must match rate of change and impact: admin IAM changes may require detection within minutes, whereas lower-risk settings can use longer intervals.

### 5.2. Consistency windows and noise reduction

Distributed systems rarely update simultaneously. During rolling updates, some pods run old images while others run new ones; cloud APIs may also exhibit brief eventual consistency.

Detectors should store release versions, rollout status, and apply **bounded grace periods** for expected transient discrepancies. For extreme hazards—such as opening public administrative access—do not apply long grace periods by default. Deduplicate alerts using keys like `asset_id + rule_id + baseline_version`, while still logging every observation so deduplication does not hide escalations.

## 6. Example 1: Detecting security group drift with Infrastructure as Code

**Context:** A team manages API server security groups via Terraform. The baseline permits HTTPS over TCP/443 from the Internet, and TCP/22 only from the VPN network `10.8.0.0/16`. A manual edit accidentally adds a TCP/22 rule from `0.0.0.0/0`.

| Element | Value |
|---|---|
| Approved baseline | SSH only from approved VPN CIDR |
| Declared Terraform | TCP/22 from `10.8.0.0/16` |
| Observed security group | TCP/22 from `10.8.0.0/16` **and** TCP/22 from `0.0.0.0/0` |
| Finding | Out-of-baseline ingress rule potentially widens admin port exposure |
| Action | Verify actual reachability; remove anomalous rule via workflow, check audit logs, rescan |

Simplified configuration for illustration:

```json
{
  "asset_id": "sg-api-prod-01",
  "baseline_version": "NET-BASELINE-2026.1",
  "expected": [
    {"protocol": "tcp", "port": 443, "cidr": "0.0.0.0/0"},
    {"protocol": "tcp", "port": 22, "cidr": "10.8.0.0/16"}
  ],
  "observed": [
    {"protocol": "tcp", "port": 443, "cidr": "0.0.0.0/0"},
    {"protocol": "tcp", "port": 22, "cidr": "10.8.0.0/16"},
    {"protocol": "tcp", "port": 22, "cidr": "0.0.0.0/0"}
  ]
}
```

The illustrative Python snippet below compares both rule sets from `sg-snapshot.json`. It **makes no cloud API calls** and **modifies no firewalls**, making it suitable for learning how to detect out-of-scope values:

```python
import ipaddress
import json
from pathlib import Path


def canonical_rule(rule):
    return (
        rule["protocol"].lower(),
        int(rule["port"]),
        str(ipaddress.ip_network(rule["cidr"], strict=False)),
    )


snapshot = json.loads(
    Path("sg-snapshot.json").read_text(encoding="utf-8")
)

expected = {canonical_rule(r) for r in snapshot["expected"]}
observed = {canonical_rule(r) for r in snapshot["observed"]}

extra = sorted(observed - expected)
missing = sorted(expected - observed)

print("Rules unexpected:", extra)
print("Rules missing:", missing)
print("Status:", "PASS" if not extra and not missing else "FAIL")
```

Expected output shows `('tcp', 22, '0.0.0.0/0')` under `Rules unexpected` and status `FAIL`.

**Intentional limitations of the example:** the code compares only inbound IPv4 CIDRs, single ports, and known protocols. Production checks also require IPv6, port ranges, source security groups, egress, inherited rules, other effective routes/firewalls, missing-data handling, and resource scope. Do not deploy this example snippet verbatim as a production control.

### 6.1. Integrating with Terraform

In Terraform environments, you can run:

```bash
terraform plan -refresh-only -detailed-exitcode
```

This command **only plans** updating Terraform state to reflect remote infrastructure changes without actively modifying resources. With `-detailed-exitcode`, exit codes are typically `0` (no changes), `2` (planned changes present), and `1` (error). Exit code 2 in refresh-only mode signals drift relative to saved state for review; **it does not mean every change violates security**.

To inspect changes Terraform proposes to bring resources back in line with current configs, run:

```bash
terraform plan -detailed-exitcode
```

Standard plans can show diffs from **both intentional config edits and external drift**, so never label every plan line as drift. Reconcile commits/approvals, state, and actual resources. Both plan types can expose sensitive data; store and share outputs under access control.

Depending on resource types, import/state mechanics, out-of-band changes, and ignored attributes like `lifecycle.ignore_changes`, some drift may not appear in plans as expected. Supplement with direct queries and policy checks for critical controls.

## 7. Example 2: Kubernetes Deployment drift

**Requirement:** workload `payments-api` in namespace `production` must run non-privileged containers with `allowPrivilegeEscalation: false` and not auto-mount service account tokens unless the app needs the Kubernetes API.

Approved manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/payments-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
```

This is a **condensed sample** focusing on the rules under comparison. The digest is an illustrative placeholder; use an organization-built and verified image during practice.

To inspect declarative differences, an operator can run:

```bash
kubectl diff -f deployment.yaml
```

`kubectl diff` compares the desired state from applying the manifest against the live object on the API server and outputs a diff. It can return exit code `1` when differences exist and `2` on error; therefore, never treat every non-zero code as a command failure. Run against the right cluster/namespace with appropriate permissions.

To inspect the actual workload, collect further:

```bash
kubectl -n production get deployment payments-api -o json
kubectl -n production get pods -l app=payments-api -o json
```

Inspect both the Deployment and existing Pods: during a rollout, older Pods may retain weak settings even after the template is fixed. When controls require verifying actual behavior, pair with security admission checks, workload permissions, runtime environment, and related data.

**Never publish raw `kubectl get -o json` output to public tickets or dashboards.** Metadata and config variables can expose internal topology and sensitive values. Store only fields needed for proof, protected by access controls.

### 7.1. Comparing relevant fields

Example rule-level check logic:

| Rule | Expected | Observed | Conclusion |
|---|---|---|---|
| `K8S-PRIV-001` | `allowPrivilegeEscalation: false` | `true` | FAIL, container privilege escalation possible |
| `K8S-ID-002` | `automountServiceAccountToken: false` | `false` | PASS |
| `K8S-IMAGE-003` | Image matches approved digest | Tag `latest` | FAIL per baseline requiring pinned digests |
| `K8S-NET-004` | Ingress only via approved flows | NetworkPolicy not collected | UNKNOWN, needs additional inspection |

A pod with `allowPrivilegeEscalation: true` violates the rule even if cluster admission permitted its creation. Admission policies are preventive guardrails; drift detection provides post-deployment observation and evaluation. Both must pair with workload update authorization and audit logs.

In GitOps, controllers can auto-revert objects back to desired state. Even so, **drift events must still be logged and investigated**, especially if unauthorized edits recur repeatedly or the threat model indicates an attacker holds edit permissions. Successful controller reconciliation does not render the event harmless.

## 8. Event-driven and scheduled drift detection

A well-run system does not rely solely on daily scans.

### 8.1. Event-driven

Ingest events from cloud audit logs, Kubernetes audits, IAM audits, IaC applies, Git commits, and management system updates. For example, on a security group update event:

1. Identify `asset_id`, actor, timestamp, change channel, and event ID.
2. Query **current state** from the cloud API to verify; never treat event payload alone as proof of effective state.
3. Load the baseline and approved exceptions applicable to the asset.
4. Evaluate drift and risk severity.
5. Alert, link to change requests, store evidence, and track through remediation verification.

Events are triggers, not absolute guarantees. Events can arrive late, out of order, or drop due to collection failures. Periodic snapshot reconciliation remains necessary.

### 8.2. Scheduled

Run periodic jobs across all inventoried assets, while cross-checking inventory against cloud accounts/regions/clusters to find new assets. Each scan should record:

- Scope: account, region, cluster, namespace, asset class, and start/end timestamps.
- Baseline version, rule/policy commit SHA, and collector version.
- Known assets, successfully collected assets, unreachable assets, and excepted assets.
- Results by rule plus `UNKNOWN`/`NOT_APPLICABLE` cases.
- Evidence references and created or updated findings.

When a collector fails, never report "no drift." A system blind to configuration cannot produce a confident compliance conclusion.

### 8.3. Optimizing cost and scalability

At large scale, partition by account/region, run incremental scans on events, cache slowly changing metadata, and rate-limit API queries. Still run periodic full scans to catch missed discrepancies. As you scale, monitor **detection lag** and **collection freshness** per source to avoid a polished dashboard backed by stale data.

## 9. Risk-based drift triage and remediation

Not all discrepancies deserve equal treatment. A classification model grounded in **exploit impact**, **exposure**, **result confidence**, **coverage**, and **compensating capability** is more practical.

| Finding tier | Example | Response |
|---|---|---|
| **Critical / High** | Unexpected public access to sensitive data; unapproved admin IAM escalation | Verify and contain impact promptly per playbook; inspect logs, assess scope |
| **Medium** | New workload missing an impactful hardening control without clear public exposure | Assign owner, remediate within SLA, re-verify after fix |
| **Low / Informational** | Non-sensitive metadata field differs from template without altering controls | Tune comparison logic or update management source |
| **Unknown** | Lost config read permission, incomplete event collection, unclassified object | Restore telemetry/coverage; never conclude PASS |

### 9.1. Playbook for suspicious drift

1. **Confirm finding:** check collector, asset ID, timestamp, API source, and potential stale data.
2. **Assess impact:** understand effective values, affected data, attack surface, and linked assets; escalate to incident response if unauthorized access is suspected.
3. **Trace root cause:** correlate events, change tickets, actors, Git commits, IaC applies, maintenance schedules, and rollouts.
4. **Contain or remediate:** follow runbooks and authorized permissions; for dangerous drift, revoke privileges or close access paths immediately.
5. **Verify:** re-collect config from authoritative sources and test behavior/attack surface if needed.
6. **Prevent recurrence:** bring config back into Git/IaC, add guardrails/admission rules, tighten permissions, refine playbooks, and add alerts.

**Auto-remediation** should be applied only with explicit triggers, scope, impact analysis, and rollback mechanisms. For example, automatically deleting a public ingress rule in production could disrupt service if opened intentionally for an emergency; integrate approvals/exceptions and appropriate risk thresholds.

### 9.2. Managing time-bound exceptions

An exception record might contain:

```yaml
exception_id: EX-2026-044
asset_id: legacy-batch-prod
rule_id: K8S-PRIV-001
reason: "Legacy workload is not yet compatible with hardening requirement"
compensating_controls:
  - "Restrict network egress"
  - "Least-privilege service account"
risk_owner: application-owner
approved_by: security-risk-owner
expires_at: "2026-12-31T23:59:59Z"
remediation_ticket: SEC-1842
```

The data above is an example only. During evaluation, excepted cases should be labeled `EXCEPTION_APPROVED` or equivalent—**never converted to PASS**. Monitor expiration dates and verify compensating controls remain effective. Expired exceptions must return to the triage queue.

## 10. Building assurance evidence for drift detection

A good alert answers: **who, what, against which standard, where is the discrepancy, when detected, how reliable, how handled, and was it re-verified?**

Illustrative example record:

```json
{
  "finding_id": "DRIFT-2026-00182",
  "asset_id": "sg-api-prod-01",
  "environment": "production",
  "rule_id": "NET-ADMIN-001",
  "baseline_version": "NET-BASELINE-2026.1",
  "expected": "SSH only from 10.8.0.0/16",
  "observed": "Added TCP/22 from 0.0.0.0/0",
  "status": "FAIL",
  "detected_at": "2026-11-28T03:20:00Z",
  "collector": "cloud-config-collector/2.1",
  "source": "cloud security group API",
  "change_event_id": "audit-event-731",
  "owner": "platform-team",
  "evidence_ref": "evidence://security/DRIFT-2026-00182",
  "remediation_status": "OPEN"
}
```

Never write secrets, access tokens, or full outputs exposing internal details into event logs or findings. Use minimal extracts, encryption, restricted read permissions, appropriate retention periods, and checksums/signatures if system integrity policies require them.

### 10.1. Evaluating evidence quality

| Attribute | Verification question |
|---|---|
| **Identity** | Exact asset, account, region, cluster, namespace, and instance identified? |
| **Scope** | Do checks cover all applicable asset types and variants? |
| **Freshness** | When was evidence collected, and does it reflect current runtime? |
| **Traceability** | Linked to baseline version, rule ID, commit, and change request? |
| **Integrity** | Protected against arbitrary tampering/deletion, with modifier audit trails? |
| **Repeatability** | Stores collector version, parameters, normalization, and evaluation logic? |
| **Resolution** | Do FAILs have accountable owners, deadlines, and retest evidence? |

When closing a finding, retain **two evidence sets**: initial detection evidence and post-remediation state evidence. Record remediation time separately from verification time, as resources may need time for rollouts or policy propagation.

### 10.2. Check outcomes need clear semantics

Never collapse every outcome into binary PASS/FAIL labels:

- `PASS`: control meets requirements at the evaluated time and scope.
- `FAIL`: evidence confirms rule-violating discrepancy.
- `UNKNOWN`: insufficient trustworthy data to conclude.
- `NOT_APPLICABLE`: rule does not apply, with explicit rationale.
- `EXCEPTION_APPROVED`: discrepancy exists yet risk is temporarily accepted under governance.
- `PENDING_ROLLOUT`: within an approved deployment window; must re-verify upon window expiry.

Exact labels vary by organization, yet semantics must remain consistent from collectors through dashboards, tickets, and audit reports.

## 11. Measuring drift detection effectiveness

These metrics support evaluating the assurance program:

| Metric | Formula or meaning | Pitfall to avoid |
|---|---|---|
| **Asset coverage** | In-scope assets with appropriate collectors and baselines / total in-scope assets | Omitting assets lacking owners |
| **Scan success rate** | Successful checks / required checks | Treating missing data as PASS |
| **Drift rate** | Assets or rules with FAIL / checked assets or rules, with denominator | Comparing rates across shifting scan scopes |
| **MTTD** | Mean time from drift occurrence to detection | Confusing ticket creation time with detection time |
| **MTTR** | Mean time from detection to verified fix | Closing findings prior to recheck |
| **Drift recurrence** | Discrepancies recurring on the same rule/asset after fixing | Counting only open tickets |
| **Exception aging** | Open, expiring-soon, and overdue exceptions | Folding approved exceptions into PASS |
| **Evidence freshness** | Data lag relative to report viewing time | Presenting stale dashboards as current state |

Example: 1,000 assets are in scope; 850 scanned successfully, and 50 exhibit at least one FAIL rule. Never report "95% of assets compliant" while omitting **150 unassessed assets**. Accurate reporting states **85% successful coverage** and **50/850 checked assets with FAIL** at measurement time, clarifying exceptions and scope.

Operational targets should specify concrete thresholds for high-risk assets—such as detecting drift affecting management paths faster than metadata drift, maximum data lag, and alert handling SLAs. Thresholds are organizational risk decisions; no single minute figure fits every system.

## 12. Common implementation mistakes

1. **Comparing Git against Git only:** omits runtime collection and misses direct edits in production.
2. **Literal YAML/JSON text diffing:** false alerts from field ordering, defaults, or auto-generated metadata.
3. **Ignoring effective outcomes:** e.g., declared minimal IAM policy while users gain extra rights via group membership.
4. **Unversioned baselines:** editing rules and labeling all older assets "newly drifted," distorting MTTD and history.
5. **Unreliable asset inventory:** unscanned assets quietly vanish from the denominator.
6. **Relying solely on events:** misses changes when log pipelines break or APIs delay events.
7. **Relying solely on periodic scans:** brief yet severe drift can expose data between scan cycles.
8. **Too many context-free alerts:** teams struggle to identify real risk and suffer alert fatigue.
9. **Equating exceptions with compliance:** hides residual risk and masks overdue exceptions.
10. **Fixing first, verifying inadequately afterward:** loses root-cause evidence, or updates manifests while forgetting to verify running workloads.
11. **Giving detection systems overly broad write rights:** amplifies damage if automation is compromised; separate read and remediation permissions per duty.
12. **Auto-finalizing status on collector errors:** generates severely misleading compliance reports.

## 13. Practice exercise: Designing a drift detection program

**Scenario:** An enterprise operates three asset groups:

- 40 Kubernetes workloads; 10 process personal data and require stricter privilege and network access controls.
- 25 cloud security groups; several protect production databases.
- 80 machine identities or service accounts whose permissions can shift via multiple role groups.

During one week, tooling records these events:

| Event | Observation |
|---|---|
| A | A database security group adds an inbound rule from `0.0.0.0/0` |
| B | A Deployment scales down replicas per an approved autoscaling configuration |
| C | A service account gains permissions to create sensitive resources without a change request |
| D | A workload undergoes a rolling update; several pods still run the old digest within the approved window |
| E | The collector loses IAM read permissions on a production account |

**Tasks:**

1. Classify each event as `FAIL`, `PASS`, `PENDING_ROLLOUT`, `UNKNOWN`, or another justified category; propose priorities.
2. For events A and C, specify the **runtime evidence sources** and audit logs needed to verify effective state and trace the change.
3. Design rule IDs, scopes, expected values, evaluation methods, owners, and check frequencies for at least three rules.
4. Propose how **event-driven detection** and **periodic scans** coordinate to catch both immediate changes and missed events.
5. Describe finding closure criteria: remediation steps, required evidence, and who approves if an exception is needed.

**Self-assessment guidance:**

- **A:** likely high-priority FAIL if public access violates baseline; confirm whether the database is truly reachable from the Internet and handle urgently.
- **B:** replica changes within approved autoscaling bounds normally do not violate security baselines; avoid alerting drift merely because instance counts differ from static files.
- **C:** potentially severe FAIL; compute effective permissions, identify actor and timestamp, and revoke anomalous rights via workflow.
- **D:** PENDING_ROLLOUT within approved window; re-evaluate if old pods persist past window expiration.
- **E:** UNKNOWN/coverage failure; prioritize restoring visibility, and never mark unscanned assets PASS.

A strong solution identifies **security objectives, meaningful discrepancies, observed evidence, owners, and handling processes**, while also proving that post-fix effective state returned within acceptable bounds.

## 14. Core takeaways

Drift detection bridges the gap between **"a system configured securely in docs or repositories"** and **"a system continuing to enforce security configurations while operating."** It goes beyond file diffs; it demands versioned baselines, properly scoped runtime data, semantic evaluation of discrepancies, full-coverage detection, and verified remediation workflows.

Within `SECURITY_SECURITY_ASSURANCE`, every drift conclusion is a link in continuous security assurance: from risk, security controls, and desired configuration to checks, verifiable evidence, actionable findings, and post-fix verification. A valuable conclusion states clearly **which asset, which rule/baseline, which timestamp, which data, which status, and what residual risk remains**.
