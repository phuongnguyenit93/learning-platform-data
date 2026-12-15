# Executing the Vulnerability Cycle: Hands-on Project Managing Vulnerabilities from Discovery to Verified Closure

## Learning Objectives and Deliverables

Upon completing this project, learners can:

1. Establish a **vulnerability management cycle** aligned with the **SECURITY_SECURITY_ASSURANCE** module: discovering weaknesses, assessing risk, making treatment decisions, and building **evidence** that security controls are maintained across development and operations.
2. Define scope, asset/identity/service inventories, owners, data sources, and discovery methods; identify assets **invisible to scanning tools**.
3. Normalize scan outputs, reconcile sources, **deduplicate**, classify **confirmed, potential, false positive, duplicate, not applicable**, and document uncertainty.
4. Prioritize remediation by **business impact, exposure, exploitability, attack paths, exploitation evidence, and compensating controls**, rather than ranking by CVSS alone.
5. Distinguish **remediation, mitigation, risk acceptance, exception, avoidance**, and escalation; build plans with owners, deadlines, and acceptance criteria.
6. Execute controlled changes, verify **effective state**, functional safety, rollback/forward-fix, monitoring, and investigability.
7. Retest via appropriate methods, verify evidence, handle **reopened findings**, and close only when criteria pass within exact scope.
8. Measure coverage, age, overdue counts, time-to-remediate, retest pass rate, and risk exposure alongside denominators and data limitations.
9. Complete a **register, risk decisions, remediation tickets, evidence index, and assurance report** inspectable by an independent reviewer.
10. Design rescan/reassessment schedules triggered by releases, vulnerability intelligence, asset onboarding, incidents, and exceptions—turning the lab into **continuous vulnerability assurance**.

**Required project output** is a hands-on vulnerability cycle dossier, not an attack on real systems. The lesson supplies **simulated data** and safe operations; all commands, APIs, and verification techniques apply strictly in environments you own or have **explicit authorization** to test.

> **Content scope:** This lesson belongs to the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** service. The goal is evidence-based assessment that systems meet security requirements from risks/controls through testing, auditing, and remediation. Asset names, findings, requirement codes, scores, and SLAs below are **fictional** and must never be treated as conclusions about real CVEs, software, organizations, or live systems.

## 1. Business Problem: Why Do We Need a Vulnerability Cycle?

A scanner report may list hundreds of findings. Scanners reflect what a tool observed at scan time, yet **do not automatically answer**:

- Which assets **should be in scope** yet are invisible to the scanner?
- Does the finding actually apply to the deployed version/build/usage path?
- Through which **real access path** can the weakness be exploited?
- Which findings affect sensitive data or Critical business capabilities?
- Could patching cause outages, drop logs, break encryption keys, or impair recovery?
- Are compensating controls genuinely effective or merely listed on paper?
- Who is accountable for fixing, prioritizing, and accepting residual risk?
- Does a Done ticket prove the vulnerability was **retested** and eliminated?
- How long has the vulnerability existed, and were there blind observation windows?
- When a vulnerability recurs after a release, does the system properly reopen the finding?

The **vulnerability cycle** is an iterative loop:

**Define scope → Discover → Normalize/validate → Triage/prioritize → Decide treatment → Remediate/mitigate → Verify/retest → Close/report → Monitor/reassess.**

Never view the vulnerability cycle as "scan → export CSV → patch a few lines → mark green". A mature program requires **closed-loop assurance**: every decision links back to source, timestamp, asset, and acceptance criteria.

### 1.1. Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Vulnerability** | Weakness that can impact security if exploited under suitable conditions. | API authorization lacks ownership checks. |
| **Weakness** | Class of design/configuration/coding flaw, describable via taxonomy where appropriate. | Enforcing permissions in the UI rather than on the server. |
| **Exposure** | Actual reachability of an attack path or target. | Public internet gateway vs DB inside restricted private network. |
| **Finding** | Observation requiring verification, including asset, condition, evidence, and source. | Scanner flags a dependency version worth inspecting. |
| **Confirmed finding** | Weakness verified by suitable, properly scoped evidence. | Effective route lets user A view tenant B orders in an authorized test. |
| **False positive** | Evidence refutes the finding within evaluated scope. | Vendor backported the patch while the scanner checked only version strings. |
| **Duplicate** | Two records describing the same weakness on the same affected unit/condition. | Two scanners detect the same vulnerable package. |
| **Risk** | Uncertain consequence of a weakness given business context, threats, and controls. | Credential compromise could expose order data. |
| **Remediation** | Fixing the root cause/condition so the weakness no longer meets finding criteria. | Upgrading dependency and verifying runtime version. |
| **Mitigation** | Reducing likelihood/impact while the weakness remains. | Network restrictions, disabling features, adding monitoring. |
| **Risk acceptance/exception** | Authorized, conditional decision on residual risk; does not turn FAIL into PASS. | Temporary approval for legacy system with compensating controls. |
| **Retest** | Post-change verification across exact asset, version, behavior, and acceptance criteria. | Negative access test and config check confirming no bypass remains. |

### 1.2. Vulnerability Cycle and Security Assurance

Vulnerability management produces decisions and actions. Security assurance asks **"why can we trust those decisions and actions are sufficient?"**

A finding marked "resolved" on a dashboard **is insufficient** if the asset disappeared from scanners due to a broken agent. An "applied" patch is insufficient if the app still runs an old binary after rollout. A service showing zero vulnerabilities may simply reflect lost scanner permissions or an incomplete inventory.

**You must prove both vulnerability status and the quality of the measurement behind that status.**

## 2. Safety Rules and Lab Scope

The project uses fictional assets/findings to practice **workflows, data models, risk decisions, and verification**. Creating exploit payloads or scanning external servers is unnecessary.

### 2.1. Practice Rules

- Operate strictly on **labs, sandboxes, or systems authorized in writing/via internal policy**.
- Do not run scanners that overload production without an approved change window.
- Never perform credential spraying, unauthorized access, real CVE exploitation, or customer data exfiltration to "confirm" a finding.
- Use **synthetic identities, synthetic records, test accounts**, and package/config verification wherever possible.
- Never put access tokens, credentials, PII, or sensitive exploit details into ordinary tickets/evidence.
- If a test could impact service, define owner, stop conditions, monitoring, and rollback beforehand.
- Upon signs of **active compromise**, prioritize incident response, evidence preservation, and escalation—never keep probing to score lab points.

### 2.2. Minimum Tooling

You can complete the project using just **spreadsheets or a Markdown file** with the sample data below. In real systems, data sources typically include:

- CMDB/cloud/Kubernetes/identity inventories.
- Vulnerability scanners with scope and run history.
- SCA/SBOM, image/container scanners, IaC/cloud config checks.
- Advisories/vendor fix statuses, threat intelligence, and verified exploitation signals.
- Ticketing/change/release systems and risk/exception registers.
- CI/CD, artifact digests, effective configs, deployment runtimes.
- SIEM/source health, EDR/agent statuses, and security test results.
- GRC/evidence index and reviewer sign-off.

**Available tools do not dictate risk boundaries.** Select sources that answer assurance questions before deciding how to export reports.

## 3. Simulated Project Context: OrderBridge

Fictional enterprise **OrderBridge** provides an order management SaaS platform. The system comprises APIs, a database, workers, CI/CD, logging, a vault, and a legacy reporting app.

Security objectives:

- **O-C:** Prevent unauthorized access to customer data.
- **O-I:** Protect integrity of orders, permissions, and system records.
- **O-A:** Maintain Critical services and recoverability.
- **O-D:** Audit/detect critical events and route them to responders.
- **O-G:** Keep changes, findings, exceptions, and remediation traceable for governance.

### 3.1. Scoped Architecture

~~~mermaid
flowchart LR
    CLIENT["Customer/admin test clients"] --> GW["A01 Public Gateway"]
    GW --> API["A02 Order API"]
    API --> DB["A03 Customer DB"]
    API --> WORK["A04 Worker"]
    WORK --> VENDOR["Analytics SaaS"]
    BUILD["A05 CI Runner"] --> API
    PORTAL["A06 Legacy Reporting"] --> DB
    API --> LOG["A07 Log Collector"]
    GW --> LOG
    ADMIN["A08 Ops endpoint"] --> BUILD
    DB --> VAULT["A09 Backup Vault"]
    DEV["A10 Dev Web"] -. separate environment .-> GW
~~~

The diagram helps identify **risk paths and dependencies**, not deployable network configs. Dotted lines denote development relationships, **not** implying dev has access to production.

### 3.2. Authoritative Asset Inventory

| Asset ID | Asset/service | Environment | Criticality | Owner | Exposure/data |
|---|---|---|---|---|---|
| **A01** | edge-gateway | Production | Critical | Edge team | Public internet, auth gateway. |
| **A02** | order-api | Production | Critical | Application team | Internal behind gateway, confidential order data. |
| **A03** | customer-db | Production | Critical | Data platform | Private network, confidential data. |
| **A04** | event-worker | Production | High | Application team | Internal queue, SaaS egress. |
| **A05** | ci-runner | Production-support | High | DevSecOps | Build/deploy permissions and tokens. |
| **A06** | legacy-report | Production | High | Business apps | VPN-restricted, report access. |
| **A07** | audit-collector | Production | Critical | Logging/SOC | Security events and detection dependencies. |
| **A08** | ops-laptop-07 | Managed endpoint | Medium | Endpoint team | Administrator workstation. |
| **A09** | backup-vault | Production recovery | Critical | DR/data team | Backups, KMS keys, and recovery data. |
| **A10** | dev-web | Development | Low | Web team | Non-production sample data. |

**Example inventory total: 10 assets.** Differing environments do not exclude dev entirely from the vulnerability program: A10 still requires policy-aligned controls/triage, albeit at lower priority.

### 3.3. Required Outputs

| Artifact | Objective | Minimum criteria |
|---|---|---|
| **Scope & inventory register** | Prove population and owners. | 10 assets, environment, criticality, source, unknowns. |
| **Raw findings register** | Preserve exact initial observations. | 12 records, source/run/time, affected asset, fingerprint. |
| **Normalized/triaged register** | Validate, dedup, rule out FPs with evidence. | Every finding has status and rationale. |
| **Risk priority register** | Decide remediation order. | Business impact, exposure, exploit evidence, reachability, controls. |
| **Treatment & approval records** | Prove risks handled under proper authority. | Owner, treatment, SLA, exceptions, monitoring. |
| **Change/remediation plans** | Execute with control. | Change IDs, implementation, rollback, acceptance. |
| **Retest evidence** | Prove gaps resolved. | Before/after, effective state, tests, source quality, reviewer. |
| **Metrics & assurance report** | Deliver transparent conclusions. | Numerators/denominators, unknowns, open high risks, limitations. |

All artifacts can live as **tables and records inside the learner's own practice document**; setting up a real ticketing system is not required.

## 4. Input Data: 12 Raw Findings

The table below is **fictional data** and does not describe real CVEs. Priority labels here are for triage practice, **not official CVSS scores**.

| Raw ID | Asset | Fictional source | Initial observation | Scanner priority | Status needing verification |
|---|---|---|---|---|---|
| **F01** | A01 | image-scan-01 | Request-handling library needs update on public gateway. | Critical | Candidate. |
| **F02** | A02 | app-test-02 | Order-read route shows signs of missing object-level authorization. | Critical | Candidate. |
| **F03** | A03 | cloud-config-01 | Database ingress permits a wider subnet than designed. | High | Candidate. |
| **F04** | A04 | sca-01 | Transitive dependency present in SBOM, execution unconfirmed. | High | Candidate. |
| **F05** | A05 | iam-review-01 | CI runner token holds overly broad deploy/admin permissions. | Critical | Candidate. |
| **F06** | A06 | tls-check-01 | Legacy portal allows deprecated TLS protocol violating baseline. | Medium | Candidate. |
| **F07** | A07 | package-scan-01 | Audit collector uses a build needing security updates. | High | Candidate. |
| **F08** | A08 | package-scan-02 | Package version looks outdated yet vendor may have backported fix. | Medium | Candidate. |
| **F09** | A09 | key-policy-01 | Backup vault role can use keys more broadly than intended. | High | Candidate. |
| **F10** | A10 | dev-dep-scan | Outdated dev-web library used in non-production. | Low | Candidate. |
| **F11** | A01 | image-scan-02 | Same component/path and condition as F01. | Critical | Suspected duplicate. |
| **F12** | A07 | config-scan-01 | Admin service in collector may have weak auth path. | High | Candidate. |

Sources are illustrative pipeline names. A real raw report needs **scan run ID, timestamp, target, scanner version, plugin/rule ID, proof, error/coverage status, and evidence links**, not just this table.

### 4.1. Copyable CSV Format for the Exercise

~~~csv
finding_id,asset_id,source,kind,status
F01,A01,image-scan-01,dependency,CANDIDATE
F02,A02,app-test-02,authorization,CANDIDATE
F03,A03,cloud-config-01,network-config,CANDIDATE
F04,A04,sca-01,transitive-dependency,CANDIDATE
F05,A05,iam-review-01,iam-overprivilege,CANDIDATE
F06,A06,tls-check-01,crypto-config,CANDIDATE
F07,A07,package-scan-01,package,CANDIDATE
F08,A08,package-scan-02,package,CANDIDATE
F09,A09,key-policy-01,key-permission,CANDIDATE
F10,A10,dev-dep-scan,development-dependency,CANDIDATE
F11,A01,image-scan-02,dependency,CANDIDATE
F12,A07,config-scan-01,admin-auth,CANDIDATE
~~~

**Never modify or delete raw records after triage.** Preserve originals and link normalized/assessment records so auditors know why an item was excluded.

### 4.2. Normalizing Identifier Keys

A fingerprint needs elements suited to the finding type:

- Canonical asset ID or stable workload/image identity.
- Package/component or control/rule identifier.
- Vulnerability/condition identifier when available and reliable.
- Package version/build, artifact digest, or configuration version.
- Affected service/path/port/resource.
- Exposure context and time window.

For example, two scanners reporting the same library on the same A01 image digest, usage path, and condition → **can deduplicate**. Yet the same package on **two distinct assets** remains two separate affected units needing action, even if fixed in one shared codebase.

## 5. Execution Cycle Diagram

~~~mermaid
flowchart TD
    S0["0. Define scope, policy, owner & inventory"] --> S1["1. Discover + evidence source health"]
    S1 --> S2["2. Normalize, correlate, deduplicate"]
    S2 --> S3["3. Validate: confirmed, potential, FP, N/A"]
    S3 --> S4["4. Contextual risk & priority"]
    S4 --> S5["5. Treatment decision & SLA/approval"]
    S5 --> S6["6. Remediate/mitigate via controlled change"]
    S6 --> S7["7. Verify effective state + retest"]
    S7 --> D{"Criterion met?"}
    D -->|Yes| S8["8. Verified closure + report"]
    D -->|No / incomplete evidence| F["Finding remains open / reopen / escalate"]
    F --> S4
    S8 --> S9["9. Monitor drift, intelligence & new assets"]
    S9 --> S1
~~~

The process is **not a one-shot linear run**. Every new asset, patch release, advisory, incident, policy change, or exception expiry can send a finding back to triage or spawn a new finding.

## 6. Phase 0 — Governance, Scope, and Exit Criteria

### 6.1. Defining Objectives and Policy

For this project, assume:

- Every asset in the 10-item inventory is tracked. A finding may apply differently by environment.
- Weaknesses with **confirmed unauthorized access**, critical exposure, or potential loss of security monitoring can trigger **hard escalation**, independent of scanner score.
- All findings carry an ID, owner, observed timestamp, and assessment status.
- Never alter SLAs or downgrade severity after overdue merely to make reports look good.
- Exceptions are **risk decisions** with scope, authority, finite expiry, and compensating controls.
- Findings become **VERIFIED_CLOSED** only after appropriate retesting, never just on ticket Done.
- Areas lacking inventory/telemetry/evidence remain **UNKNOWN or INCONCLUSIVE**, never PASS.
- The example assessment period freezes at **2026-11-28T00:00:00Z**; changes after that point require separate versions/timestamps.

### 6.2. Roles and Responsibilities

| Role | Responsibility | Output |
|---|---|---|
| **Asset/service owner** | Confirms assets, dependencies, business impact. | Inventory, exposure facts, remediation sponsorship. |
| **Vulnerability analyst** | Intake, dedup, validation, contextual triage. | Normalized findings, risk rationale, uncertainty. |
| **Security architect/AppSec** | Threat/risk analysis, compensating controls, and test design. | Attack-path assessments, security acceptance. |
| **Platform/engineering** | Fixes source/config/packages, controls deployment/rollback. | Change records, effective state, functional tests. |
| **SOC/incident response** | Correlates exploitation signals, monitoring, and incident triggers. | Event evidence, triage/cases, containment if needed. |
| **Risk owner** | Approves risk acceptance within delegated authority. | Signed risk decisions, expiry, conditions. |
| **Compliance/legal** | Clarifies external obligations/waiver limits where relevant. | Applicability/obligation reviews. |
| **Assurance reviewer** | Checks evidence, statuses, retests, and closure criteria. | Verdicts, limitations, findings. |
| **Program owner/GRC** | Processes, metrics, SLA governance, and evidence index. | Dashboards, exception registers, reports. |

Roles may overlap on small teams, yet critical decisions require **separation of duties**, keeping fixers independent from verifiers per policy.

### 6.3. Scope Freeze Does Not Mean Static Inventory

At T0, 10 assets are recorded. If discovery detects A11 in production:

1. Record A11 as a **newly discovered asset** with observed/first-seen timestamps.
2. Confirm owner, criticality, and applicability.
3. Add A11 to the **proper population** in the next cycle or issue an audited snapshot revision if previously missed.
4. Never silently keep the old denominator to avoid lowering coverage.
5. Open a finding if A11 operated unmonitored in violation of policy.

## 7. Phase 1 — Discovery and Verifying Source Coverage

### 7.1. Recommended Source Layers

| Source | Can detect | Blind spots to check |
|---|---|---|
| **Host/endpoint scanner** | Packages/configs on reachable hosts. | Agentless, offline, or under-privileged assets. |
| **Network-based scan** | Open services/configs on permitted networks. | Network-dependent reachability, auth/ACLs, firewalls. |
| **Image/container scan** | Vulnerable packages in images. | Undeployed images, backports, runtime context. |
| **SCA/SBOM** | Direct/transitive build dependencies. | Packages in SBOM whose code paths never execute, build deltas. |
| **SAST/app testing** | Potential code/behavioral weaknesses. | False positives, missing environment/identity scopes. |
| **Cloud/IaC posture** | Network/IAM/storage policy/config drift. | Effective state vs declared state, missing accounts/regions. |
| **Threat/advisory intake** | New affected products/conditions and patch guidance. | Version mapping, vendor fixes, inaccurate advisories. |
| **Manual design review** | Architecture, trust boundary, and business-logic risks. | Incomplete without domain knowledge. |

A source reporting zero findings **does not prove zero weaknesses** if the source could not see the population or the scan failed.

### 7.2. Proving Scan Coverage

Let:

- **A** = assets in authoritative inventory within scope.
- **S** = assets with valid, fresh, adequately privileged/scoped scans or assessments per contract.
- **Q** = assets inconclusive due to failed scans or missing coverage.

\[
\text{Verified assessment coverage}=\frac{|S|}{|A|}\times100\%
\]

\[
\text{Unknown assessment coverage}=\frac{|Q|}{|A|}\times100\%
\]

If only 8 of 10 assets have valid assessments and 2 lack reliable reports, coverage is **8/10 = 80%** and unknown is **2/10 = 20%**; never report "0 vulnerabilities on 2 assets" or drop them from the denominator.

If the denominator equals 0 after applicability checks, the metric is **N/A**, never 100%.

### 7.3. Source Health and Data Rejection Criteria

An assessment run must record:

- Scan run ID, scanner/plugin/ruleset version, and executing account.
- Target list, target reachability, credential privileges, and errors encountered.
- Start/end/event timestamps, timezone, complete/incomplete status.
- Tool outputs and evidence storage/provenance.
- Before/after discovered asset counts, pagination, and asset ID mappings.
- Unscannable spaces (regions, accounts, namespaces, private networks).
- Acceptance/rejection of data sources per monitoring policy.

**A 100% successful scan against 8/10 assets cannot pass for 100% asset coverage.**

## 8. Phase 2 — Normalization, Correlation, and Deduplication

### 8.1. Why Do Raw Findings Double-Count Easily?

Two scanners may:

- Flag the same package condition under different plugin IDs.
- Use differing hostnames, container names, and instance IDs for the same asset.
- Scan the same image digest across multiple deployed instances.
- Log the same issue on every recurring scan as a brand-new finding.
- Conflate an SBOM package warning with a patched runtime condition.

**Deduplication does not delete records**; it establishes a **raw finding → canonical finding** link.

### 8.2. Practice Rules

1. Preserve raw IDs and original timestamps.
2. Map to canonical asset IDs via authoritative inventory.
3. Compare **type, package/build, config path, affected component, runtime environment, and condition**.
4. If same root cause and same affected unit, link via **DUPLICATE_OF**.
5. If distinct assets, keep separate **affected-instance records** even if remediated by one shared change.
6. If unsure, mark **POTENTIAL_DUPLICATE** for reviewer decision.
7. Link distinct detection sources to increase provenance without counting them as independent findings.

For example, **F11 → duplicate_of: F01** because both share the same image/build, condition, and asset A01. If scanner B actually uncovered a **different runtime path** untested by F01, revisit the merge.

### 8.3. Suggested Data Structure

~~~json
{
  "canonical_finding_id": "VF-001",
  "asset_id": "A01",
  "condition_key": "gateway-request-library-outdated",
  "raw_refs": ["F01", "F11"],
  "dedup_reason": "same asset and artifact digest, same affected component",
  "validation_state": "PENDING_VALIDATION",
  "reviewer": "vulnerability-analyst",
  "evidence_refs": ["EV-F01-IMAGE", "EV-F11-IMAGE"]
}
~~~

This JSON is a sample only. In real records, never cite a dedup reason without matching image digests/proof.

## 9. Phase 3 — Validating Findings and Challenging Scan Results

### 9.1. Finding Statuses

| Status | Condition | Handling |
|---|---|---|
| **CONFIRMED** | Condition holds with sufficient evidence on affected asset/build/path. | Risk triage and treatment. |
| **PENDING_VALIDATION** | Signal exists yet lacks version/reachability/condition/evidence. | Request data, keep in queue, never auto-close. |
| **FALSE_POSITIVE** | Credible evidence refutes finding within evaluated scope. | Record rationale, reviewer, and source; monitor if conditions change. |
| **DUPLICATE** | Duplicates an established canonical finding. | Link parent, preserve provenance and affected instances. |
| **NOT_APPLICABLE** | Substantiated exclusion due to specific technical/requirement conditions. | Document scope/rationale and review triggers. |
| **CONFIRMED_NOT_REACHABLE** | Weakness may exist yet no attack path found in threat model. | Do not flip to FP; evaluate residual risk and changes. |
| **NEEDS_SECURITY_REVIEW** | Involves business logic, legal/privacy, or attack-path ambiguity. | Escalate to appropriate SME. |

**"No attack path observed" does not mean the package is patched.** If a package is vulnerable yet the code path is unreachable within scope, you may lower priority with evidence, but should not blindly mark FALSE_POSITIVE.

### 9.2. Safe Verification Methods

- Inspect **effective package versions, build releases, and vendor advisories**.
- Match manifests/SBOMs/image digests against deployed runtimes.
- Check whether affected features/routes are enabled and actually exposed.
- Inspect cloud/IAM **effective permissions**, not just manifests.
- Verify configs, network policies, and authorized reachability within scope.
- Use test accounts and synthetic data to test business-logic authorization.
- Verify vendor backports or patch provenance for seemingly outdated versions.
- Correlate independent scanners and control-plane evidence.

Live exploitation is not mandatory to confirm every finding. In Critical environments, **proof of affected build/config and threat applicability** suffices to open remediation; behavioral tests require authorization and safety plans.

### 9.3. Two Important Cases in the Dataset

**F08 (A08):** Scanner flags an upstream version string as outdated, yet the vendor may backport security fixes into downstream builds. Check vendor fix records/changelogs, package build IDs, and effective deployed packages. Only when these align can it be classified FALSE_POSITIVE for that specific criterion.

**F04 (A04):** SBOM lists a transitive dependency without proving the code path executes. Check version/build, usage path, reachability, and vendor fixes. Lack of runtime proof does not make the finding vanish; keep **PENDING_VALIDATION** and review by risk.

### 9.4. Project Exercise Baseline

After reviewing the fictional data and provided evidence, use these sample validation conclusions:

| Raw finding | Validation verdict | Fictional basis |
|---|---|---|
| F01, F02, F03, F05, F06, F07, F09, F10 | **CONFIRMED** | Artifact/config/behavioral evidence substantiates these eight findings. |
| F04, F12 | **PENDING_VALIDATION** | Insufficient reachability/auth/config evidence. |
| F08 | **FALSE_POSITIVE** | Vendor backport and installed build verified. |
| F11 | **DUPLICATE_OF F01** | Same affected artifact and condition. |

Thus, **12 raw records** break down into: **8 confirmed + 2 pending + 1 false positive + 1 duplicate**.

Never turn 12 raw findings into "12 confirmed vulnerabilities". Conversely, **never treat F04/F12 as safe** just because they are unconfirmed.

## 10. Phase 4 — Contextual Risk Assessment

### 10.1. Why Can't We Rank Solely by Scanner Severity?

Technical metrics like CVSS describe a **weakness's severity under standardized assumptions**, whereas remediation priority also depends on:

- Asset criticality and business processes.
- Sensitive data, integrity, and availability impact.
- Public/internal exposure and trust boundaries.
- Exploitability/reachability in the specific deployment.
- Exploitation evidence from credible sources; urgency of the threat landscape.
- Effective compensating controls and test confidence.
- Required privileges and lateral movement potential.
- Shared dependencies and blast radius.
- Active incidents, customer impact, and regulatory/contractual triggers.
- Patch/rollback feasibility, release timing, and downtime risk.

An issue on a **CI runner with production deploy rights** may rank high even without public internet exposure. A vulnerability in a dev dependency needs triage yet should not equal a public Critical API flaw.

### 10.2. Triage Matrix

| Factor | Question | Sample evidence |
|---|---|---|
| **Impact** | What is the specific C/I/A/contract loss? | BIA, data classification, transaction integrity. |
| **Exposure** | Who can reach the flaw, via which network/identity? | Route maps, effective firewall configs, ingress logs. |
| **Exploit conditions** | Do versions, features, and preconditions hold? | Vendor advisories, SBOM/runtime, test methods. |
| **Threat activity** | Are there active exploitation signals/time-sensitive alerts? | Timestamped, sourced threat intelligence. |
| **Control effectiveness** | Are segmentation, deny policies, detection/response tested? | Effective state and positive/negative tests. |
| **Uncertainty** | What is unknown that could raise priority? | Missing asset data, scan limits, event/source gaps. |
| **Remediation feasibility** | How do fixes/mitigations affect operations and rollback? | Change plans, integration tests, backup/DR. |

### 10.3. Fictional Priority Rules

The lab uses four tiers **that are not a universal standard**:

| Priority | Illustrative criteria | Illustrative treatment horizon |
|---|---|---|
| **P0 – Urgent** | Confirmed critical risk, active exploit signal, or unauthorized access path. | Contain/escalate immediately; example 24h triage/containment target, urgent remediation decisions. |
| **P1 – High** | High-impact asset/exposure or privilege path carrying significant risk. | Remediation plan, fictional policy target 7 days. |
| **P2 – Medium** | Bounded exposure/impact with suitable controls and evidence. | Fictional policy target 30 days. |
| **P3 – Low** | Verified non-production/low-impact condition. | Fictional policy target 90 days. |

Where **mandatory obligations, incidents, or active exploits** exist, decisions follow actual governance—not mechanical table deadlines.

### 10.4. Sample Triage Results for the Eight Confirmed Findings

| Finding | Impact and exposure | Example priority | Immediate action |
|---|---|---|---|
| **F01** A01 | Internet gateway, vulnerable request-path dependency; Critical impact. | **P0** | Reduce exposure, evaluate containment, patch/change. |
| **F02** A02 | API has confirmed cross-tenant access in synthetic test. | **P0** | Block route/restrict feature, investigate impact, and fix authz. |
| **F03** A03 | Private database yet ingress wider than approved network. | **P1** | Narrow effective network rules and check dependencies. |
| **F05** A05 | CI credentials hold excessive production rights. | **P0** | Restrict/revoke credentials per runbook, audit access. |
| **F06** A06 | Legacy TLS inside VPN-restricted reporting portal. | **P2** | Plan upgrade, check compatibility, verify compensating controls. |
| **F07** A07 | Security logging dependency needs update; patching could disrupt detection. | **P1** | Patch with canary/source-health and detection regression checks. |
| **F09** A09 | Backup key permissions too broad; Critical recovery data. | **P1** | Least privilege with restore/decrypt verification. |
| **F10** A10 | Old dev dependency, sample data, no production path seen. | **P3** | Upgrade within dev lifecycle; monitor scope changes. |

**P0 does not mean a real breach occurred.** F02 exhibited improper allow/deny behavior in an authorized test; investigate whether real data was touched. Any suspected incident routes through separate IR, rather than presuming compromise.

### 10.5. Never "Score Just to Rubber-Stamp"

A composite scoring formula helps sort backlogs only when:

1. Scales, weights, and thresholds are published and pre-approved.
2. Factors rest on evidence and explicitly handle unknowns.
3. Scores are never misrepresented as **breach probability**.
4. Hard escalations exist for data exposure, active exploits/incidents, and mandatory obligations.
5. Reviewers can override priority with proper rationale/authority.
6. Metrics are revisited when scope, threats, or controls change.

In the lab, the **qualitative priority matrix** above suffices; avoid inventing pseudo-precise scores.

## 11. Phase 5 — Treatment Decisions and Remediation Planning

### 11.1. Treatment Options

| Treatment | Objective | Example | Required evidence |
|---|---|---|---|
| **Remediate** | Eliminate/fix the weakness per criteria. | Upgrade package, fix authorization, narrow IAM. | Version/effective state + behavioral retest. |
| **Mitigate** | Reduce exposure/impact while weakness persists. | Disable route, network isolation, appropriate WAF/IPS. | Effective policy, positive/negative tests, monitoring. |
| **Avoid** | Discontinue a risky activity. | Shut down unneeded legacy service. | Shutdown/decommission evidence and dependency checks. |
| **Accept residual risk** | Accept remaining risk within authority. | Time-bound exception for legacy TLS with conditions. | Risk assessment, DoA, expiry, compensating tests. |
| **Transfer/share** | Allocate impact responsibility via proper mechanisms. | Service contracts/insurance. | Contract, owner, scope; never replaces remediation or retained obligations. |

**Mitigation is not Remediation.** A firewall rule shielding A01 while the vulnerable image stays deployed does not flip the finding to VERIFIED_CLOSED.

### 11.2. Minimum Ticket Fields

- Finding ID, affected asset, environment, criticality, owner.
- Required condition, actual finding, risk scenario, and evidence.
- Date first observed, date confirmed, risk tier, and policy/SLA clock.
- Fix target/mitigation path, dependencies, and impact analysis.
- Change/release ID, implementer, approver, and risk owner.
- Testable acceptance criteria, reviewer, and due date.
- Compensating controls, monitoring, incident triggers.
- Rollback/forward-fix plan and data/secret/key considerations.
- Residual risk, exception ID if any, review/expiry.
- Retest result, actual date, source/version, and evidence index.

### 11.3. Illustrative YAML Ticket

~~~yaml
remediation:
  work_item: "REM-2026-005"
  finding_id: "F05"
  asset_id: "A05"
  owner: "devsecops"
  security_reviewer: "identity-assurance"
  priority: "P0"
  condition: "CI runner token grants excessive production privileges"
  threat_scenario: "Compromise of pipeline credential can modify production resources"
  business_impact: "High blast radius across production deployments"
  observed_at_utc: "2026-11-28T00:00:00Z"
  treatment:
    type: "remediate"
    actions:
      - "Scope service identity to approved deployment actions/resources"
      - "Rotate/revoke old token safely after validating replacement"
      - "Review historical privileged actions and unusual usage"
  preconditions:
    - "Identify all pipeline jobs and consumers of credential"
    - "Prepare safe rollback/alternate deploy method"
  acceptance:
    - "Required deployment operation succeeds with new scoped identity"
    - "Unauthorized production administration is denied"
    - "Old credential no longer grants access"
    - "Audit/detection still records privileged changes"
  change_id: "CHG-2026-005"
  evidence_required:
    - "Effective IAM policy before/after"
    - "Authorized positive/negative test"
    - "Credential revocation audit"
    - "Security telemetry and service health"
  status: "PLANNED"
  retest:
    status: "NOT_RUN"
~~~

This sample **contains no tokens** and executes no changes. Real deployments must confirm an approved plan and proper system access authority.

## 12. Exception Approval Does Not Close a Vulnerability

### 12.1. Handling F06 (Legacy TLS)

Suppose portal A06 can upgrade TLS only after an application server upgrade. A requester asks for **14 days** to prepare the upgrade.

The risk owner must verify:

1. Which baseline source mandates the protocol?
2. Is the portal VPN-only? Are there direct/alternate bypass paths?
3. Are Confidential data or external third-party users involved?
4. Have compensating controls (network, allowlist, monitoring) **been tested**?
5. Are there non-waivable contractual/legal obligations?
6. Does residual risk sit within delegated authority and appetite?
7. Is there a remediation plan, owner, expiry, and revocation triggers?
8. How will operation past expiry be handled?

**If approved under fictional governance**, F06 remains **CONFIRMED_OPEN_WITH_APPROVED_EXCEPTION**, not VERIFIED_CLOSED. Maintain separate fields:

- **Finding/control status:** OPEN / condition unmet.
- **Risk decision status:** APPROVED_CONDITIONAL or ACTIVE_APPROVED with validity bounds.
- **Expiry:** timestamp with timezone.
- **Monitoring:** host/network/crypto configs, threat signals, review cadence.
- **Exit criteria:** TLS updated and tests/compatibility pass.

### 12.2. Decision Template

~~~yaml
exception:
  id: "EXC-F06-2026-01"
  finding_id: "F06"
  asset_id: "A06"
  deviation: "Legacy TLS condition remains pending server upgrade"
  scope: "legacy-report production portal behind approved access boundary"
  risk_assessment: "RISK-F06-01"
  requested_duration_days: 14
  compensating_controls:
    - "Effective VPN/network allowlist tested"
    - "Auth and source-health monitoring enabled"
  authority:
    risk_owner: "legacy-service-risk-owner"
    approval_policy: "local-delegation-of-authority"
  decision:
    status: "PENDING_APPROVAL"
    rationale: null
    approved_at_utc: null
    expires_at_utc: null
  remediation: "Upgrade server and enforce approved TLS profile"
  revocation_triggers:
    - "Exposure changes or bypass detected"
    - "Control failure, incident or expiry"
~~~

**PENDING_APPROVAL means unapproved.** Never mark this template ACTIVE on your own. In project results, you may simulate approval by an authorized risk owner once conditions are verified, yet it must be recorded as **a new decision version**, never by overwriting the template and erasing review steps.

## 13. Phase 6 — Executing Remediation via Change/Release Assurance

### 13.1. Why Can Fixing a Vulnerability Create New Risks?

- Upgrading a library can break parsing or backward compatibility.
- Narrowing IAM can break CI/CD deployments.
- Changing DB ingress can block monitoring or backups.
- Patching a logging collector can alter schemas and break detection.
- Rotating/revoking keys can make old backups unreadable.
- Fixing authz can block legitimate workflows if rules are too strict.
- Upgrading TLS can disconnect older legitimate clients.

Therefore remediation requires **pre-change impact analysis, approval, rollout plan, monitoring, rollback or forward-fix, and post-change verification**.

### 13.2. Pre-Change Checklist

1. Confirm **effective vulnerable state** and scope of affected instances.
2. Document expected state and fix advisory/digest/version source.
3. Capture baselines: logs, service SLIs, auth tests, backups, and dependencies.
4. Prepare immutable artifacts or reviewed commits.
5. Review changes to IAM, data flows, privacy, contracts, and recovery.
6. Define positive/negative/failure tests matching the finding.
7. Choose canary/batching and stop/rollback conditions.
8. Assign on-call, owners, and incident escalation paths.
9. Lock provenance/evidence contracts and verify source log readability.
10. Never auto-close remediation tickets merely when CI jobs return SUCCESS.

### 13.3. Case F07: Patching the Logging Collector

A patch on A07 might resolve the vulnerability while dropping critical audit events. Mandatory tests:

- Package version and running process actually loaded the new build.
- Agent/collector stays healthy with least-privilege permissions.
- Log sources from A01/A02 and other Critical assets match inventory.
- Raw event → normalized fields → detection rule → alert/case.
- No unacceptable backlog, drops, or duplicates.
- Source-health alerts trigger if collector or parser errors.
- Fallback/rollback plan preserves historical data.

**Finding F07 closes only after verifying both vulnerability remediation and intact critical detection/assurance capabilities.**

## 14. Phase 7 — Retesting and Verifying Effective State

### 14.1. Retesting Is Not Just Running One Rescan

A scanner returning "not found" can happen because:

- Credentials were revoked or the target became unreachable.
- Package updated yet the running process never restarted.
- New container image pushed to registry yet pods still run the old digest.
- Network route changed blocking the scanner while the flaw persists.
- Rule plugins were disabled or scanner criteria changed.
- Asset hostname/ID changed so records stopped matching.
- Test data bypassed the actual authz/data path.
- Monitoring broke, hiding the control gap.

Distinguish **"condition fixed"** from **"not observed due to insufficient assessment coverage"**.

### 14.2. Retest Contract

A retest record must contain:

| Field | Content |
|---|---|
| **Finding ID / version** | Canonical finding, asset, path, and rule/criterion. |
| **Before state** | Verified condition, source/timestamp. |
| **Expected state** | Post-fix version/config/behavior. |
| **Scope** | All affected assets, pods, accounts, regions, and trust boundaries. |
| **Methods** | Effective package/config checks, authorized positive/negative tests, scans. |
| **Evidence quality** | Tool/run/version, permissions, source health, sampling, timestamps. |
| **Function/regression checks** | Legitimate flows and critical dependencies still work. |
| **Result** | PASS/FAIL/INCONCLUSIVE/PARTIAL and limitations. |
| **Reviewer** | Authorized person and review timestamp. |
| **Finding transition** | VERIFIED_CLOSED, OPEN, PENDING_RETEST, REOPENED per outcome. |

### 14.3. Sample Retest for F05

~~~yaml
retest:
  id: "RET-F05-01"
  finding_id: "F05"
  asset_id: "A05"
  deployed_change_id: "CHG-2026-005"
  assessment_at_utc: "2026-11-29T07:00:00Z"
  expected:
    - "Deployment-only identity permission"
    - "Unauthorized admin operation denied"
    - "Revoked token cannot authenticate"
    - "Audit event contains actor, target and outcome"
  observed:
    required_deploy_operation: "PASS"
    admin_denied_negative_test: "PASS"
    old_token_revocation: "PASS"
    audit_delivery_test: "PASS"
  source_health: "VERIFIED"
  population: "All CI runner identities affected by finding F05"
  evidence_refs: ["EV-IAM-501", "EV-NEG-502", "EV-REV-503", "EV-LOG-504"]
  verdict: "SUPPORTED_IN_SCOPE"
  reviewer: "security-assurance"
  finding_transition: "VERIFIED_CLOSED"
~~~

This sample uses **fictional status values**. In real systems, evidence refs must point to active, valid, properly scoped records; otherwise verdict is INCONCLUSIVE.

### 14.4. Closure, Reopen, and Exception Rules

- **VERIFIED_CLOSED:** root condition absent in scope, appropriate tests pass, sufficient evidence, reviewer confirms.
- **OPEN:** confirmed finding persists, even with mitigations or exceptions.
- **PENDING_RETEST:** fix deployed yet verification evidence is missing/insufficient.
- **REOPENED:** control/vulnerability reappears or retest fails post-closure; preserve clear history.
- **FALSE_POSITIVE_CLOSED:** only with refuting proof within scope, never due to deadlines.
- **DUPLICATE_LINKED:** never counted as a fixed finding; parent/affected instances remain tracked.

An initial finding classification may be revised; reclassification requires **rationale and immutable history**, never deleting prior evidence trails.

## 15. Phase 8 — Confirming Outcomes and Reporting Over Time

### 15.1. Example End-of-Cycle-1 State

Suppose after one remediation cycle, the team has:

- Retested and passed **F02**, **F05**, and **F07**.
- Reduced exposure on **F01** via network constraints while the package remains unpatched.
- **F03** and **F09** still in remediation planning.
- **F06** holds a valid time-bound risk acceptance after review; the condition remains.
- **F10** awaits dev dependency upgrade.
- **F04** and **F12** still lack validation evidence.
- **F08** has false-positive proof and **F11** is linked `duplicate_of F01`.

Status table:

| Finding | Validation | Treatment/closure | Evidence to display |
|---|---|---|---|
| F01 | CONFIRMED | OPEN, mitigation active. | Vulnerable build persists, effective network restriction, patch plan. |
| F02 | CONFIRMED | **VERIFIED_CLOSED**. | Authz negative tests, route coverage, release digest. |
| F03 | CONFIRMED | OPEN. | Effective network policy and planned change. |
| F04 | PENDING_VALIDATION | OPEN_TRIAGE. | SBOM/runtime reachability pending. |
| F05 | CONFIRMED | **VERIFIED_CLOSED**. | Least-privilege effective state, revocation, and tests. |
| F06 | CONFIRMED | OPEN_WITH_EXCEPTION. | DoA decision, expiry, VPN/monitoring tests, plan. |
| F07 | CONFIRMED | **VERIFIED_CLOSED**. | Patch/runtime, log canary/detection tests. |
| F08 | FALSE_POSITIVE | CLOSED_AS_FP. | Vendor patch provenance, package build. |
| F09 | CONFIRMED | OPEN. | KMS grants, restore dependency plan. |
| F10 | CONFIRMED | OPEN. | Dev dependency upgrade plan. |
| F11 | DUPLICATE | LINKED_TO_F01. | Parent ID, dedup rationale. |
| F12 | PENDING_VALIDATION | OPEN_TRIAGE. | Admin path and effective auth evidence missing. |

### 15.2. Computing First-Cycle Metrics

Out of **8 confirmed findings**, **3 are verified closed**:

\[
\text{Verified remediation closure rate}
=\frac{3}{8}\times100\% = 37.5\%
\]

**5/8 = 62.5% confirmed remain open**, comprising F01, F03, F06, F09, and F10. F06 holding an exception does not make it closed.

**12 raw records** is not the remediation closure denominator: 1 duplicate, 1 false positive, and 2 pending validation have different semantics.

The program must still report **2 pending validation** separately; reporting only "closed 3 of 8" without mentioning 2 unknowns misleads readers.

### 15.3. Remediation Status Does Not Replace Risk Trend

Fixing F02 outweighs leaving F10 unfixed and can slash critical risk even while closure rates look low. Conversely, a dashboard showing 90% closed tickets while F01 sits exposed on the internet gateway must flag **critical residual exposure**.

An effective report highlights:

- Critical/high open findings and attack-path impacts.
- Confirmed vs pending vs false positives/duplicates.
- How exposure was reduced, with evidence and expiry.
- Retested findings versus unknown areas.
- SLA/overdue status by days and by risk.
- Decisions needed from risk owners, accountable owners, and next actions.

## 16. SLAs, Finding Age, and Reporting Missed Milestones

### 16.1. Define Multiple Distinct Timestamps

A finding can track:

- **first_seen_at:** when a source first observed the condition, potentially later than actual introduction.
- **detected_at:** when the vulnerability program ingested the data.
- **validated_at:** when confirmed.
- **triaged_at:** when priority/risk was decided.
- **assigned_at:** when the owner accepted the task.
- **containment_at:** when exposure was reduced for urgent risks.
- **fix_deployed_at:** when the change hit the system.
- **retest_at:** when the reviewer verified effective state and criteria.
- **verified_closed_at:** when closed with supporting evidence.
- **exception_approved_at / expires_at:** residual-risk acceptance window.

**SLA clocks** need a defined policy source and start trigger: first_seen, validated, or risk-accepted time? Does the clock pause awaiting vendors or maintenance windows? Who may alter priority/deadlines?

No single timing rule fits every organization. In this lab, use **confirmed_at** as the fictional remediation SLA start, while keeping **first_seen_at** to track pre-triage exposure duration. For P0, containment targets run separately and faster than full remediation deadlines.

### 16.2. Deadline Calculation Example

Suppose a P1 is confirmed at **2026-11-28T00:00:00Z** under a fictional internal policy allowing **7 days** to remediate:

- P1 deadline: **2026-12-05T00:00:00Z**.
- P2 deadline if 30 days: **2026-12-28T00:00:00Z**.
- P3 deadline if 90 days: **2027-02-26T00:00:00Z**.
- For P0, a **24-hour** containment target from the same start gives **2026-11-29T00:00:00Z**, without implying full remediation must finish then if policy separates milestones.

Suppose F05 finishes retesting on **2026-11-29T07:00:00Z**. If the deadline was **24 hours for full remediation**, this retest is 7 hours late unless policy grants exceptions; if the deadline was **containment** only, check when temporary controls took effect—**never infer containment time from retest time**.

### 16.3. Overdue and Aging Metrics

| Metric | Semantic formula | Notes |
|---|---|---|
| **Finding age** | From published start timestamp to report/verified close. | Issues may predate initial observation. |
| **Time to triage** | validated_at - detected_at. | Never count findings lacking validated_at as 0. |
| **Time to containment** | containment_at - confirmed_at, per policy. | Containment does not mean fixed. |
| **Time to verified remediation** | verified_closed_at - policy start trigger. | Use retest/approval timestamps, not ticket Done. |
| **Overdue count** | Confirmed open findings past valid deadlines. | Exceptions do not delete findings; continue tracking risk aging. |
| **High-risk exposure duration** | Window risk remained active per observations/evidence. | Record uncertainty if true start time is unknown. |

### 16.4. Changing Priority Must Not Erase History

If F03 is re-evaluated from P1 to P2 after verifying effective network isolation:

1. Store **old priority, new priority, changed_at, reviewer, and rationale**.
2. Attach tests of the compensating controls.
3. Check whether policy permits resetting the SLA clock from the new timestamp.
4. Report how many days the issue spent at P1 prior to the change.
5. If compensating controls degrade, trigger immediate re-triage.

Never alter `first_seen/confirmed_time` or priority history to hide past overdue status.

## 17. Evidence-First: Proving Every Step of the Vulnerability Cycle

### 17.1. Evidence Is More Than a Scanner Screenshot

A strong dossier for finding F05 includes:

| Claim | Method | Suitable evidence |
|---|---|---|
| **Finding existed** | Inspect runner's effective IAM permissions. | Versioned IAM export, principal ID, timestamp, query. |
| **Risk warranted priority** | Assess deployment scope, criticality, credential paths. | CI/CD architecture, risk assessment, and inventory. |
| **Treatment authorized** | Verify change/request and approvers. | CR, approver/DoA record, risk decision. |
| **Fix deployed** | Inspect effective permissions of the active principal. | Runtime IAM policy/trust, deployment identity mapping. |
| **Control works** | Test authorized and unauthorized actions. | Positive/negative tests, audit trail, no side effects. |
| **Old credential revoked** | Check lifecycle/status via authorized mechanism. | Revocation event, credential metadata, denied auth test. |
| **Detection retained** | Emit controlled event and trace to case if required. | Raw audit, rule version, case delivery timestamps. |
| **Closure valid** | Independent reviewer concludes against criteria. | Retest result, reviewer decision, and evidence index. |

**A patch or new policy proves only part of treatment.** Valid closure requires actual state and behavior, source health, accurate scope, and documented assumptions/limitations.

### 17.2. Claim–Argument–Evidence Chain

~~~mermaid
flowchart TD
    G0["G0: Vulnerability cycle properly manages prioritized findings in scope"]
    S["Strategy: population + correctness + risk + treatment + verified closure"]
    G1["G1: Asset and finding population reconcilable"]
    G2["G2: Validation/priority reflect evidence and risk"]
    G3["G3: Treatment decisions have owners/approvals/deadlines"]
    G4["G4: Changes/controls meet criteria without major regression"]
    G5["G5: Closure/reopen have trustworthy retests & history"]
    E1["Inventory reconciliation + source/scan health"]
    E2["Raw scans, advisories, runtime proof, risk assessments"]
    E3["Tickets, exceptions, change approvals"]
    E4["Effective state, positive/negative/recovery tests"]
    E5["Retest evidence, reviewers, state transition audits"]
    G0 --> S
    S --> G1
    S --> G2
    S --> G3
    S --> G4
    S --> G5
    G1 --> E1
    G2 --> E2
    G3 --> E3
    G4 --> E4
    G5 --> E5
~~~

**Warrant:** When population and sources have suitable reliability, findings are accurately validated, risks drive authorized treatment decisions, fixes execute safely, and retests provide evidence, the organization can assert the vulnerability cycle **is operating under control within defined scope**.

That conclusion **does not prove zero undiscovered vulnerabilities** or absolute system security.

### 17.3. Defeaters: Conditions That Can Refute the Claim

- Scanner skipped an account/region or lacked package-read rights.
- Duplicate asset IDs caused dedup to merge two distinct assets.
- Vendor advisory did not apply to a patched/backported build.
- "Unreachable" held only from the scanner's network while another path stayed open.
- Fix sits in the image registry while runtime hasn't reloaded it.
- Negative authz test hit the UI instead of the direct API endpoint requiring protection.
- Security logging dropped events when the collector was patched.
- Approved exception expired while dashboards still showed risk accepted.
- Retest ran on staging differing from production while claiming production.
- Ticket auto-closed when a scanner timed out without response.
- A new incident changed exploitability without updating risk priority.

**Assurance grows stronger when actively hunting these defeaters**, rather than collecting only evidence supporting the desired conclusion.

## 18. Evidence Index and Preserving History

### 18.1. Evidence Metadata Contract

Every evidence record should include:

- **Evidence ID**, finding ID, asset/control/requirement ID.
- **Source type:** scanner, cloud API, SBOM, CI artifact, log, ticket, test.
- **Collection method, tool version, rule/query ID**, and permissions used.
- **Observed_at, collected_at, reviewed_at** with consistent timezone.
- **Population and scope:** region, cluster, workload, image digest, principal.
- **Expected vs actual** and test run ID for behavioral evidence.
- **Coverage/source health**, errors, sampling, pagination, and unknowns.
- **Provenance/integrity**, transformations, and traceability back to raw records.
- **Access classification/retention**, redaction, and authorized viewers.
- **Linked decisions, finding statuses, reviewers, exceptions/retests**.

### 18.2. Fictional Evidence Package Structure

~~~text
vulnerability-cycle/2026-11-orderbridge/
  scope/
    assets-and-criticality.csv
    source-coverage.md
    policy-and-sla-versions.md
  discovery/
    raw-findings.csv
    scan-run-metadata.md
    scanner-health-and-gaps.csv
  triage/
    canonical-findings.csv
    validation-evidence-index.csv
    contextual-risk-decisions.md
    false-positive-and-duplicate-records.md
  treatment/
    remediation-plan.csv
    change-approvals.md
    risk-exception-register.md
  validation/
    effective-state-before-after.md
    authorized-security-tests.json
    rollback-and-source-health.md
    retest-decisions.csv
  reporting/
    metrics-and-denominators.md
    critical-gaps-and-actions.md
    assurance-claim-and-limitations.md
    reviewer-signoff.md
~~~

This is a **reference structure**, not a requirement to create new files in this lesson. Evidence may live in GRC/ticket/SIEM tools connected via secure links. **Never copy credentials or raw PII into repositories as proof.**

### 18.3. When Does Old Evidence Become Invalid?

- Artifact, dependency, or runtime version changes.
- Asset changes network exposure, region, tenant, or business criticality.
- Scanner rules or vendor advisories alter applicability.
- IAM trusts/roles/service principals change.
- Monitoring sources/parsers change and lose historical queryability.
- Mitigations like firewalls/allowlists are disabled or drift.
- Exceptions expire.
- Risk scenarios gain new exploitation/incident signals.

**Validity duration must depend on the control and rate of change**, never applying one arbitrary expiry across all finding evidence.

## 19. Tough Findings: Handle Accurately Rather Than Forcing PASS/FAIL

### 19.1. Transitive Dependency in SBOM Not Yet Reachable (F04)

The exercise requires:

1. Identify artifact digest and dependency tree.
2. Check affected version range against credible advisories.
3. Reconcile against the deployed build/runtime, not just dev lockfiles.
4. Check whether the affected feature/function is enabled and invoked.
5. Inspect controls narrowing attack paths and evidence sources.
6. Decide confirmed/potential/not applicable per rules.
7. If high-impact uncertainty remains, keep **PENDING_VALIDATION** with deadline/owner.
8. If patching is safe and feasible, you may remediate proactively even before validation finishes; record rationale clearly.

**Never jump from "no visible reachable path" to "no vulnerability"** if inspection was shallow or lacks proper instrumentation.

### 19.2. Vendor Backport (F08)

An upstream version string may appear on a vulnerable list while the downstream vendor applied security fixes without bumping major/minor versions the way scanners expect.

To conclude false positive:

- Vendor documentation confirms the fix for the **exact package/build**.
- Actual installed package identity/build matches.
- Runtime uses that exact build.
- Affected code/feature context aligns with the fix.
- Reviewer archives both raw scan and rationale.
- Reassessment triggers exist when images/packages/base OS change.

If a key piece of evidence is missing, keep **PENDING_VALIDATION**, not FP merely because an operator says "already patched".

### 19.3. Network Mitigation Can Be Bypassed (F01/F03)

Reducing exposure with network rules demands:

- Effective policy, not just planned changes.
- Source/destination scope and rule precedence.
- Alternate paths like proxies, service meshes, peering, admin routes.
- Authorized allow/deny tests using proper fixtures.
- Drift monitoring and alert logic.
- Impact checks on service functionality/backups/logging.

**Network isolation does not mean the library is patched**, and "unreachable from scanner" does not prove every attack path is blocked.

### 19.4. Backup/KMS Permissions (F09)

When narrowing key permissions:

- Inspect principals holding decrypt/wrap/key administration rights.
- Separate production, recovery, and emergency roles.
- Review key usage history where investigative grounds exist.
- Build rollback/forward-fix plans accounting for old encrypted backups.
- Verify **effective permission denies** for out-of-scope principals.
- Run authorized restore/decrypt tests in a safe environment.
- Ensure audit/KMS logs and DR runbooks stay operational.
- Close the finding only once both least privilege and recovery objectives are proven.

**Fixing IAM while breaking restore capability** can create a worse risk than the original finding.

### 19.5. Application Authorization Bug (F02)

When a synthetic test proves a route returns another tenant's data:

1. Block or restrict the path under proper authority if real exposure is plausible.
2. Investigate the **scope of related routes and data classes**; do not stop at one test ID.
3. Consider IR if signs of real unauthorized access exist.
4. Fix server-side object-level authorization with proper deny behavior.
5. Run positive tests for authorized users and negative cross-tenant tests.
6. Check exports, batches, filters, caches, or related alternate endpoints.
7. Verify audits log actor, target, resource, and outcome.
8. Record limitations: test scope, identities, tenant fixtures, and periods.
9. Retest post-deploy across exact release/region/routes with a reviewer.
10. Close finding separately; retain incident/finding history if pre-fix impact existed.

Never run unauthorized tests on real customer data to generate proof.

## 20. Test Suite Detecting Bugs in the Vulnerability Cycle Workflow Itself

Process quality needs **negative tests**, just like technical controls.

| Test ID | Intentional flaw injected into lab data | Expected outcome |
|---|---|---|
| **WF-01** | Drop A09 from target list while keeping it in authoritative inventory. | Assessment coverage drops; never report "0 findings" for A09. |
| **WF-02** | Ingest F11 as an independent finding despite matching F01. | Dedup catches it or reviewer creates linkage. |
| **WF-03** | Mark F08 FP without vendor/build evidence. | Block verified FP closure. |
| **WF-04** | Mark F04 false positive solely because no reachable path was seen. | Require validation/risk review; preserve uncertainty. |
| **WF-05** | Flip F05 to CLOSED after change ticket Done without running tests. | Workflow blocks; stays PENDING_RETEST. |
| **WF-06** | F06 exception expired yet finding counts as closed. | Do not count closed; trigger alert/escalation. |
| **WF-07** | Scanner loses access to A01 and sees zero vulnerabilities. | Assessment status INCONCLUSIVE; never auto-close F01. |
| **WF-08** | F07 fixed yet log canary never reaches SIEM. | Deny acceptance; open/regress finding. |
| **WF-09** | F02 fixed in region A while region B keeps flawed route. | Do not close global finding; keep affected instance OPEN. |
| **WF-10** | Reopen F03 after policy drift yet overwrite old closure date. | Preserve transition history and reopen date. |
| **WF-11** | Risk analyst lacking P0 authority self-approves exception. | Block unauthorized approval; enforce DoA. |
| **WF-12** | Priority changes without preserving SLA history versions. | Data-quality finding requiring audit trail. |
| **WF-13** | Rescan hits only A01/A02 because other assets are offline. | Scope metrics show coverage gap; do not declare system clean. |
| **WF-14** | Scanner row has asset ID absent from inventory. | Route to UNKNOWN_ID queue; never silently drop. |
| **WF-15** | Asset marked decommissioned yet still receives traffic. | Verify decommission evidence; do not auto-mark N/A. |

These tests **mutate lab data/fixtures only**. Never intentionally disable monitoring, grant unauthorized privileges, or create vulnerabilities in production.

## 21. Python Mini-Lab for Data Processing and KPI Calculation

The snippet below is a **self-contained example analyzing fixed in-memory data only**—no network scans, service connections, or file writes. Learners may copy it into a suitable Python environment to verify calculations.

~~~python
from collections import Counter
from csv import DictReader
from io import StringIO

dataset = """
finding_id,asset_id,validation,treatment
F01,A01,CONFIRMED,OPEN
F02,A02,CONFIRMED,VERIFIED_CLOSED
F03,A03,CONFIRMED,OPEN
F04,A04,PENDING_VALIDATION,OPEN_TRIAGE
F05,A05,CONFIRMED,VERIFIED_CLOSED
F06,A06,CONFIRMED,OPEN_WITH_EXCEPTION
F07,A07,CONFIRMED,VERIFIED_CLOSED
F08,A08,FALSE_POSITIVE,CLOSED_AS_FP
F09,A09,CONFIRMED,OPEN
F10,A10,CONFIRMED,OPEN
F11,A01,DUPLICATE,LINKED_TO_F01
F12,A07,PENDING_VALIDATION,OPEN_TRIAGE
""".strip()

rows = list(DictReader(StringIO(dataset)))
validation = Counter(row["validation"] for row in rows)
confirmed = [row for row in rows if row["validation"] == "CONFIRMED"]
verified_closed = [
    row for row in confirmed
    if row["treatment"] == "VERIFIED_CLOSED"
]
confirmed_open = [
    row for row in confirmed
    if row["treatment"] != "VERIFIED_CLOSED"
]
pending = [
    row for row in rows
    if row["validation"] == "PENDING_VALIDATION"
]

assert len(rows) == 12
assert validation == {
    "CONFIRMED": 8,
    "PENDING_VALIDATION": 2,
    "FALSE_POSITIVE": 1,
    "DUPLICATE": 1,
}
assert len(verified_closed) == 3
assert len(confirmed_open) == 5

rate = 100 * len(verified_closed) / len(confirmed)
print(f"Raw records: {len(rows)}")
print(f"Confirmed: {len(confirmed)}")
print(f"Verified closed: {len(verified_closed)}")
print(f"Confirmed open: {len(confirmed_open)}")
print(f"Pending validation: {len(pending)}")
print(f"Verified closure rate: {rate:.1f}%")

# Expected:
# Raw records: 12
# Confirmed: 8
# Verified closed: 3
# Confirmed open: 5
# Pending validation: 2
# Verified closure rate: 37.5%
~~~

### 21.1. Limitations of the Code

The code **does not** verify whether declared statuses are accurate. It simply computes metrics from **fictional already-triaged data**.

A real system must verify:

- Every row has valid asset/canonical IDs without double-counting.
- FP, closure, and exception conclusions have evidence and reviewers.
- Timestamps align with deadlines.
- Affected instances are distinguished from canonical findings.
- Populations/scan coverage for assets reporting zero findings.
- Whether `VERIFIED_CLOSED` genuinely has a properly scoped retest result.
- Record mutations across snapshots and audit history.

**Correct division does not prove input data is trustworthy.**

### 21.2. Exercise Extensions

Add to the dataset:

- `priority`, `first_seen_at`, `confirmed_at`, `due_at`.
- `exception_id`, `exception_expires_at`, `retest_id`.
- `source_health`, `asset_criticality`, and `owner`.

Then compute:

1. Confirmed open P0/P1 counts.
2. Overdue open items per chosen SLA source.
3. Count of unowned findings.
4. Verified closed percentage within **Critical assets**.
5. Expired exception count.
6. Findings marked `VERIFIED_CLOSED` yet missing `retest_id` — a data-quality failure.

**Never substitute missing timestamps with today's date**: mark UNKNOWN to prevent age falsification.

## 22. Executive Reporting and Hands-On Dashboards

### 22.1. Tiered Information

**Leadership/risk owners** need:

- Confirmed open P0/P1 counts by business service/criticality.
- Decisions requiring approval: halting features, fix resources, risk acceptances.
- Exposure duration and active/tested mitigations.
- Scan/evidence coverage and unknowns.
- Remediation progress, deadlines, and related incidents.

**Engineering/SRE** need:

- Asset/version/image, finding, fix source, dependencies.
- Change owner, rollout plan, test IDs, rollback.
- Failed/stale items, priority, and source-health alerts.
- Work queues and closure acceptance criteria.

**Auditors/assurance reviewers** need:

- Policies, scope, scan sources, and inventory reconciliation.
- Raw findings, canonical/dedup records, validation rationale, and evidence.
- Risk treatment decisions, approval authority/exception history.
- Effective state, retests, reviewers, and status transitions.
- Known limitations, gaps, unresolved findings, and source quality.

### 22.2. Sample Dashboard

~~~text
ORDERBRIDGE — VULNERABILITY CYCLE — TRAINING DATA
Scope baseline T0: 2026-11-28T00:00:00Z
Treatment reporting T1 (fictional): 2026-11-30T00:00:00Z
Population: 10 inventoried assets (scope and freshness to verify)
Raw findings: 12

TRIAGE
  Confirmed:              8
  Pending validation:     2
  False positive:         1
  Duplicate:              1

TREATMENT OUTCOME (confirmed only)
  Verified closed:        3 / 8 = 37.5%
  Still open:             5 / 8 = 62.5%
  Open with exception:    1 / 8 (included among open)
  Open P0:                F01 (mitigated, not fixed)
  Other open:             F03, F06, F09, F10

ASSURANCE LIMITATIONS
  F04, F12 still pending validation
  Scan/source completeness needs independent inventory check
  Historical exposure/incident impact not yet fully evaluated
  Exceptions do not count as verified remediation

ACTION PRIORITIES
  F01: owner=edge-team; critical patch/containment, retest
  F03: owner=data-platform; narrow effective ingress rule
  F09: owner=dr-data; constrain key privileges, restore test
  F06: owner=business-apps; monitor exception expiry and TLS upgrade
  F10: owner=web-team; dev dependency update
~~~

**The states above are a fictional scenario after one treatment cycle.** T0 is the scope/triage baseline, while T1 illustrates results after retests. In real reporting, every VERIFIED_CLOSED record must have a retest verified **no later than T1**; if dates or evidence are missing, keep PENDING_RETEST/INCONCLUSIVE and do not count closed. Never use a T0 snapshot to claim a fix happened before T0.

### 22.3. Sample Executive Narrative

> In the simulated cycle, 12 raw findings normalized into 8 confirmed, 2 pending validation, 1 false positive, and 1 duplicate. Three of eight confirmed findings have retests with sufficient evidence to close; five remain open, including an urgent priority weakness on the public gateway currently under mitigation only. One legacy TLS exception is governed separately for risk and does not count as remediation. Two findings lacking validation evidence need owners and verification deadlines. There is no basis to conclude all 10 assets are "free of vulnerabilities" given remaining limits in population/scan quality and untested attack paths. Priorities are completing the gateway fix, narrowing network/key permissions, tracking the exception, and re-evaluating evidence post-change.

A good report **states accountability and next decisions**, not just closure percentages.

## 23. Connecting the Vulnerability Cycle to Security Controls

### 23.1. Project Control Map

| Illustrative control ID | Objective | Touchpoints | Evidence |
|---|---|---|---|
| **VM-INV-01** | In-scope assets and exposures discovered and assigned owners. | Phases 0–1; A01–A10. | Authoritative inventory, source reconciliation. |
| **VM-DISC-02** | Valid scanning/advisory intake with source health. | Phase 1; F01–F12. | Scan run metadata, scanner errors, coverage. |
| **VM-TRI-03** | Findings validated/deduped without baseless FP/unknown drops. | Phases 2–4. | Canonical records, vendor/build proof, reviews. |
| **VM-RISK-04** | Priorities weigh business impact, exposure, and controls. | F01–F10. | Contextual risk matrix, approvals. |
| **VM-TREAT-05** | Treatments have owners, deadlines, governance, and authorized exceptions. | F01/F03/F06/F09. | Tickets, DoA, effective mitigation tests. |
| **VM-RETEST-06** | Closure requires effective-state/behavioral retests. | F02/F05/F07. | Tests, deployment identities, sign-offs. |
| **VM-MON-07** | Recurring findings/drift detected timely. | All affected units. | Recurring checks, change-triggered assessments. |
| **VM-REPORT-08** | Reports preserve denominators/limits and critical open exposures. | Program-wide. | Dashboards, evidence index, management decisions. |

### 23.2. Distinguishing Control Effectiveness

- **VM-DISC-02 designed:** procedures and tools exist.
- **VM-DISC-02 implemented:** tool scans a set of assets.
- **VM-DISC-02 operating effectively:** tool achieves sufficient scan coverage, timely intake, detects/triages findings, emits missing-source alerts, and misses no critical weaknesses during the period.

Never call a vulnerability program "effective" just because scanners generate daily reports.

### 23.3. At Least One Assurance Finding Beyond Vulnerabilities

Alongside discovered vulnerabilities, **assurance process findings** may surface:

- Missing owner for A09.
- Scanner skips a new account.
- Audit pipeline drops extraction statuses.
- Exception approved without proper authority.
- Retest metadata points to the wrong release artifact.
- SLA dashboard counts un-deduped records.
- Source health fails yet the system auto-closes findings.

These gaps undermine the **trustworthiness of the entire vulnerability cycle**, even though they aren't individual CVEs.

## 24. Iterative Cycle: How to Prevent Findings from Recurring

### 24.1. Mandatory Reassessment Triggers

1. **New assets/accounts/regions:** onboarding and inventory reconciliation.
2. **New software versions/dependencies:** SBOM/image/artifact assessment.
3. **New vulnerability advisories or exploitation signals:** cross-check affected population.
4. **Critical patches/releases:** confirm fixes, check regressions.
5. **IAM/network/key/config changes:** assess risk and drift.
6. **Incidents/near misses:** hunt similar affected assets and attack paths.
7. **Exception expiry/revocation:** is the risk still validly accepted?
8. **Vendor/integration changes:** shifts attack surfaces, data flows, or responsibilities.
9. **Scanner/source health failures:** mark unknown, open data-quality finding.
10. **Service decommission/transfer:** confirm asset truly stopped operating; never drop from scope just because a tool stops seeing it.

### 24.2. Risk-Based Cadence

A program may combine:

- **Continuous/event-driven:** vulnerability intelligence, new images, code/IaC releases, new IAM grants.
- **Frequent automated:** inventory reconciliation, scanner health, critical exposure/asset changes.
- **Periodic manual/independent:** risk context reviews, exception audits, closure sampling, recovery tests.
- **Post-incident:** review related design/monitoring and requirements.

Cadence must follow **policy, criticality, rate of change, and source conditions**; there is no universal schedule fitting every system.

### 24.3. Avoid "Audit-Only Vulnerability Management"

Common anti-patterns:

- Cramming scans right before an audit and ignoring the rest of the year.
- Using the scanner console as the entire asset inventory.
- Closing findings when scanners stop seeing an asset.
- Counting exceptions as fixes.
- Counting duplicate findings to boast higher remediation numbers.
- Never retesting production effective state.
- Ignoring vulnerabilities in shared CI/CD or backup keys.
- Failing to escalate when exploitation/incident signals appear.
- Omitting historical age and source gaps from reports.

**The vulnerability cycle closes only when risk-appropriate reassessment follows remediation and ongoing environmental changes.**

## 25. Six-Milestone Hands-On Execution Plan

For teams or self-study, divide work into six milestones. Every milestone can be completed on fictional data inside your submission document without real production systems.

### Milestone A — Scope and Discovery

**Inputs:** OrderBridge architecture, 10 assets, fictional scan sources.

**Tasks:**

- Define business/security objectives.
- Assign criticality, owner, exposure/data class to A01–A10.
- Draft scanner/source coverage contract.
- Identify assets at risk of going unseen and reconciliation methods.
- Select minimum raw evidence fields.

**Deliverables:** scope register, inventory matrix, and source-health test plan.

**Acceptance:** no "unowned asset" counted as verified scope; clear denominator.

### Milestone B — Normalize and Validate

**Inputs:** F01–F12.

**Tasks:**

- Preserve raw records intact.
- Construct canonical keys/duplicates.
- Verify F08 vendor backport; F11 duplicate.
- Separate F04/F12 lacking evidence.
- Document rationale and validation evidence per finding.

**Deliverables:** normalized finding register and validation decisions.

**Acceptance:** exact **8 confirmed, 2 pending, 1 FP, 1 duplicate**, with rationale and no deleted records.

### Milestone C — Risk and Treatment

**Inputs:** eight confirmed + business context.

**Tasks:**

- Assess priorities P0–P3 with sources/rationale.
- Analyze impacts of F01/F02/F05/F09.
- Design remediation/mitigation per finding.
- Create an exception request for F06 without self-activating lacking approvals.
- Define owners, SLA clocks, and hard escalations.

**Deliverables:** risk-priority register, treatment plan, exception template.

**Acceptance:** critical/open exposures prioritized; exceptions never counted closed.

### Milestone D — Change and Retest

**Inputs:** planned fixes for F02/F05/F07.

**Tasks:**

- Write change plans and blast-radius/rollback analyses.
- Design positive/negative/security tests for all three fixes.
- Simulate effective-state evidence and source health.
- Classify results PASS/FAIL/INCONCLUSIVE.
- Inject one failure fixture—such as an F07 patch dropping detection—requiring rollback/fix.

**Deliverables:** change records, test matrix, retest evidence, and reviewer decisions.

**Acceptance:** only F02/F05/F07 reach VERIFIED_CLOSED once evidence is sufficient.

### Milestone E — Metrics and Audit

**Inputs:** post-treatment outcomes.

**Tasks:**

- Compute confirmed, duplicate, FP, pending, and closure rates.
- Separate scan coverage from vulnerability coverage.
- Evaluate time-to-triage and age/SLA under assumptions.
- Write a 1-page executive report and 1-page technical handoff.
- Identify at least three limitations/defeaters.

**Deliverables:** metrics, assurance argument, evidence index.

**Acceptance:** 3/8 = 37.5% calculation, 5 confirmed open and 2 pending explained.

### Milestone F — Cycling with New Changes

**Inputs:** add asset A11 to inventory, F02 recurs after a change despite prior verified closure, F06 exception nears expiry.

**Tasks:**

- Preserve T0 history, update population at T1.
- Create reassessment/reopen records for F02 without overwriting prior closure.
- Trigger exception renewal/risk review for F06.
- Define automated regression/security tests and follow-up manual reviews.

**Deliverables:** updated risk/register, change-triggered assessment, next-cycle plan.

**Acceptance:** versioned denominator, no perpetual approved exceptions, no erased finding history.

## 26. Grading Rubric (100 Points)

| Category | Max points | Criteria |
|---|---:|---|
| **Scope, inventory, and source health** | 15 | Clear scope, reconcilable owners/criticality and source coverage. |
| **Normalize, dedup, traceability** | 15 | Raw history preserved, sound IDs/fingerprints, F11 not double-counted. |
| **Validation and false-positive quality** | 15 | F08 has vendor/build evidence, F04/F12 kept pending with sound reasons. |
| **Contextual risk priority** | 15 | Beyond scanner severity; includes exposure/impact/unknowns. |
| **Treatment, exceptions, and change governance** | 15 | Actions, owners, SLAs, DoA, mitigation vs fix, rollback. |
| **Retest, closure, and evidence** | 15 | Effective state, authorized tests, source health, reviewers, no premature close. |
| **Metrics, reporting, and continuous cycle** | 10 | Accurate denominators, critical gaps/limitations, triggers, and handoff. |
| **Total** | **100** | Evaluates both analytical skill and evidence transparency. |

### 26.1. Failing Conditions Regardless of Volume

Submissions require revision before completion if they:

- Lack an authoritative inventory and denominator.
- Mark pending findings as false positives without evidence.
- Count duplicate F11 as a separate confirmed finding.
- Count F06's exception as verified closure.
- Close F02/F05/F07 without retest methods/sources.
- Report the system "100% secure" from 3/8 closure.
- Leave a confirmed Critical finding unowned.
- Run potentially harmful tests outside authorized labs.

**The rubric measures evidence-based assurance capability**, not rewarding coloring unproven conclusions green.

## 27. Reference Answers and Reasonable Variations

### 27.1. Quantitative Answers

- **10 assets** in the fictional authoritative inventory.
- **12 raw findings**, of which **F11 duplicates F01**.
- **8 confirmed:** F01, F02, F03, F05, F06, F07, F09, F10.
- **2 pending:** F04, F12.
- **1 FP:** F08, assuming vendor backport is fully verified.
- **1 duplicate:** F11.
- **3 verified closed:** F02, F05, F07.
- **5 confirmed open:** F01, F03, F06, F09, F10.
- **1 open with exception:** F06, assuming valid authority/time/conditions approval.
- **Verified remediation closure:** 3/8 = **37.5%**.
- **Confirmed still open:** 5/8 = **62.5%**.
- **Pending validation:** 2/12 raw records, reported separately rather than folded into fixed.

### 27.2. Priority Answers

- **P0:** F01, F02, F05.
- **P1:** F03, F07, F09.
- **P2:** F06.
- **P3:** F10.

Learners may propose another ordering if backed by **sound evidence** on attack-path reachability, incident signals, data obligations, or compensating controls. **Never arbitrarily downgrade confirmed unauthorized data access** merely because patching is hard.

### 27.3. Status Answers

- F01: mitigation may curb exposure; finding remains **OPEN** until fixed/retested.
- F02: verified closed requires route coverage, negative tests, and backend verification.
- F03: network patch requires effective-state connectivity tests without breaking dependencies.
- F04: pending until runtime/reachability evidence or substantiated decision exists.
- F05: verify scoped IAM, old credential revocation, positive/negative permissions, and audit.
- F06: exception has finite expiry and conditions; not control PASS.
- F07: verify both package fix and event-to-case security telemetry.
- F08: FP requires proof of exact backported build/version.
- F09: effective key permissions and restore/decrypt regression tests.
- F10: dev dependency still subject to normal remediation process.
- F11: duplicate linked to F01; raw record retained.
- F12: pending; do not assume admin auth is safe.

### 27.4. A Hard Decision Can Still Be Valid

Consider F09 on the production backup key policy. Restricting rights immediately could break decryption of old backups. A sound plan may be:

1. Block adding new broad rights and monitor unusual activity.
2. Build least-privilege policies across inventoried principals.
3. Safely test restore/decrypt on simulated data or authorized drills.
4. Apply policy with staged rollout/rollback.
5. Retest denied privileges and data recovery.
6. Close the finding only once both **least privilege** and **recovery** succeed.

The key is **deciding around overall security objectives**, not slashing finding counts at any cost.

## 28. Self-Check Submission Checklist

### 28.1. Scope and Discovery

- [ ] Security objectives, data, and systems in scope defined.
- [ ] 10 assets have canonical IDs, owners, criticality, and environments.
- [ ] Inventory source is independent of scanners.
- [ ] Scan run metadata, source health, and unscanned assets recorded.
- [ ] Source limitations stated; silence never treated as zero vulnerabilities.

### 28.2. Validation and Risk

- [ ] All 12 raw records retain source links.
- [ ] F11 marked `duplicate_of` F01 with rationale.
- [ ] F08 false positive backed by vendor build evidence.
- [ ] F04/F12 pending items not dropped from queue.
- [ ] Risk priorities weigh exposure, impact, attack paths, controls, and uncertainty.
- [ ] Critical findings have owners and hard escalations.
- [ ] CVSS/scanner severity never called breach probability.

### 28.3. Treatment and Governance

- [ ] Remediation/mitigation/risk acceptance clearly separated.
- [ ] Change IDs, effective scope, acceptance criteria, and rollback/forward-fix exist.
- [ ] F06 exception demands proper approval, expiry, owner, and compensating controls.
- [ ] Risk decisions never erase findings or report compliance PASS.
- [ ] Incident escalation exists when exploitation or data exposure signals appear.
- [ ] Logging, IAM, DR, and data integrity dependencies checked pre-patch.

### 28.4. Retest and Assurance

- [ ] F02/F05/F07 retested against exact versions, affected units, and criteria.
- [ ] Positive/negative tests planned under proper authority.
- [ ] Scanner "not seen" after losing access is never counted fixed.
- [ ] Evidence carries provenance, UTC timestamps, query/tool/test IDs.
- [ ] Reviewer sign-off and finding transition history exist.
- [ ] Findings close only when no security regression remains in scope.
- [ ] Limitations and untested paths explicitly disclosed.

### 28.5. Reporting and Cycling

- [ ] 8 confirmed, 2 pending, 1 FP, and 1 duplicate properly classified.
- [ ] Closure 3/8 = 37.5% and confirmed open 5/8 = 62.5%.
- [ ] Critical open exposures and accountable owners highlighted in executive report.
- [ ] Assessment coverage separated from remediation closure rate.
- [ ] SLAs/ages have consistent sources and clocks.
- [ ] KPIs never treat exceptions as fixed.
- [ ] Triggers defined for new assets, releases, advisories, incidents, and expiries.
- [ ] Next-cycle action list and required new evidence specified.

## 29. Self-Assessment Questions

1. How does a vulnerability cycle differ from running a monthly vulnerability scanner?
2. Why establish an authoritative asset inventory before consuming scanner reports?
3. What reasons could explain a scanner returning zero findings for A09?
4. Distinguish raw finding, canonical finding, and affected-instance record.
5. Why should F11 link to F01 rather than being deleted from raw history?
6. When can an outdated-looking downstream package version actually be unaffected?
7. What status fits F04 when present in SBOM without confirmed runtime reachability?
8. Why does "no exploit path observed" differ from "vulnerability patched"?
9. Where do CVSS/scanner scores help, and what contextual risk factors do they miss?
10. Why can a CI runner's credential carry extreme risk even without a public endpoint?
11. When must a finding transition to incident response?
12. How do remediation and mitigation differ in F01's case?
13. Can a risk owner turn a control FAIL into PASS by signing an exception?
14. Which fields and conditions make an exception auditable?
15. Why is a clear rollback plan vital when fixing F09?
16. Beyond package version, what capabilities must be retested after patching logging collector F07?
17. How does "Ticket Done" differ from "VERIFIED_CLOSED"?
18. Why is a scanner showing zero issues after losing permissions INCONCLUSIVE?
19. How do `first_seen_at`, `confirmed_at`, and actual vulnerability introduction time differ?
20. Given 8 confirmed, 3 verified closed, 2 pending, 1 FP, and 1 duplicate, how should metrics be reported?
21. Why can a program with a high closure rate still carry Critical residual risk?
22. What evidence is required to close a cross-tenant authorization finding?
23. How does detection/EDR source health affect assurance verdicts?
24. Draw a risk-to-control-to-evidence graph for F05 or F09.
25. Why run negative tests against the finding-management workflow itself?
26. When a new asset appears after T0, how do you preserve cross-period comparability?
27. When must a finding reopen, and what historical trails must remain?
28. Why is an expired exception a major trigger even if code hasn't changed?
29. Write a 6-sentence executive summary highlighting gaps, unknowns, owners, and actions.
30. Pick any finding and write its complete dossier from raw observation through retest and closure.

## 30. Summary: A Strong Vulnerability Cycle Yields Proven Decisions

This exercise walked through the complete loop:

1. **Define scope and everything that must be visible.**
2. **Collect findings from quality-controlled sources.**
3. **Preserve raw evidence, normalize, and challenge false positives/duplicates.**
4. **Assess risk from impact, exposure, attack paths, and control effectiveness.**
5. **Select authorized treatments with deadlines and monitoring.**
6. **Fix or reduce risk through change/release controls with rollback and business safety.**
7. **Retest effective state and behavior prior to closure.**
8. **Report critical gaps, unknowns, SLAs, and residual risk honestly.**
9. **Track new assets, vulnerability intelligence, incidents, and drift for the next cycle.**

**Core takeaway:** **Executing the vulnerability cycle does not mean "how many bugs were scanned and how many tickets were closed."** In **SECURITY_SECURITY_ASSURANCE**, the cycle's value lies in knowing **which assets need protection, which findings are real, which risks take priority, which fixes have proven effectiveness, and which evidence limitations remain**. Only when every step has an owner, criterion, source provenance, authority, remediation, and retest can security assurance conclusions be audited, continuously improved, and relied upon in real operations.
