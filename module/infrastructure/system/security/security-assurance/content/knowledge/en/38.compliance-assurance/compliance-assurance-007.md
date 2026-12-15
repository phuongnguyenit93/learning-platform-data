# Compliance gap in Security Assurance: Detecting, assessing, and remediating compliance gaps

## 1. What is a compliance gap?

An organization may publish a policy stating "all production administrative accounts must enable multi-factor authentication (MFA)" yet still have privileged accounts left unblocked when signing in via a legacy protocol. In that case, **having a policy** does not mean the organization **meets the requirement**. Conversely, an assessment team might be unable to retrieve sign-in logs due to lacking read permissions; from that situation alone, there is insufficient basis to assert the MFA control was violated.

A **compliance gap** is an identifiable discrepancy requiring treatment between **the state an organization must achieve under an applicable requirement** and **the verified state of design, implementation, or operation**. Gaps may manifest as missing controls, misconfigurations, ineffective control execution, incomplete coverage, process deviations, or failure to meet compliance-proof requirements.

In the **Compliance assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely listing "not met" cells on a checklist. The goal is building an **evidence-based assessment** capability demonstrating that systems meet security requirements: connecting risk analysis, applicable obligations, security controls, testing, audits, finding remediation, and continuous re-verification across development and operations.

The core question is always:

> **Which specific requirement applies to which target, what is the expected state, what does current evidence prove, and what discrepancy requires treatment?**

A good compliance gap report must help accountable owners **make decisions**: what to fix, how to prioritize, who handles it, what evidence closes the finding, and what risk remains.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **compliance requirement, control, gap, finding, evidence gap, exception, residual risk**, and nonconformity.
2. Build a **requirement–control–evidence mapping** from applicable obligations for a concrete system.
3. Classify **design gap, implementation gap, operating gap, coverage gap**, and **insufficient evidence** cases.
4. Assess gap impact by risk level, scope, mandatory requirements, and deadlines.
5. Plan remediation, compensating measures, authorized exception decisions, and re-verification.
6. Produce traceable gap assessment records suitable for independent audits and continuous assurance.

## 2. Compliance, security, and assurance: related yet not identical

**Compliance** is meeting applicable obligations or requirements: originating from laws/regulations, contracts, standards committed by the organization, internal policies, and approved control conditions. Distinguish **legally mandatory**, **contractual obligation**, **certification condition**, and **internal objective**; deviation handling and acceptance authorities differ.

**Security** concerns protecting confidentiality, integrity, availability, and other security goals against real-world risks. A system can satisfy a specific checklist yet harbor vulnerabilities outside checklist scope. A system with strong technical controls may still fail requirements for policies, evidence, notifications, retention, or audit rights.

**Security assurance** is the process of using sufficiently reliable reasoning and evidence to conclude whether established objectives/controls are met, and maintaining that conclusion as systems change.

| Situation | Compliance Perspective | Security Assurance Perspective |
|---|---|---|
| MFA policy exists yet one admin login path bypasses MFA | May fail to meet clause requiring MFA enforcement | Must prove scope, bypass path, root cause, and impact level. |
| All current configs comply yet no evidence exists for 6-month period | May fail evidence retention/proof obligations if applicable | Insufficient basis to conclude operating effectiveness for full period. |
| Vendor holds certificate yet service in use sits outside scope | Certificate does not adequately support requirement for the service | Requires suitable evidence or identifying gap/uncertainty. |
| Internal policy requires quarterly access reviews; one team skipped | Violates applicable internal control policy | Check population, tickets, and period prior to concluding and rating risk. |
| Service meets selected control set yet unmodeled attack path remains | May still satisfy checked clauses | Must report out-of-coverage risk; never equate "compliant" with "secure." |

**Do not improvise:** a "compliance gap" under specific law cannot be resolved solely by internal risk acceptance if the legal obligation remains binding. Legal and contractual requirements must be confirmed by qualified legal/professional authority prior to assessment and treatment.

## 3. Defining the units to manage

| Term | Meaning | Example |
|---|---|---|
| **Obligation/requirement** | Mandatory or committed condition, with source and version. | "Admin rights are reviewed on an approved cadence." |
| **Applicability** | Rules defining who/what/when a requirement applies to. | Applies to privileged accounts in production tenants. |
| **Control** | Process, mechanism, or measure used to satisfy a requirement. | IAM access review + revocation workflow. |
| **Expected state** | Predefined passing state or criterion. | Review has owner, approval, deadline, and evidence. |
| **Observed state** | State verified via valid data. | 3/40 accounts lack in-period review records. |
| **Compliance gap** | Verified discrepancy between requirement and state. | Missing reviews on 3 in-scope accounts. |
| **Finding/nonconformity** | Outcome recorded per audit/assessment rules when unmet. | `GAP-IAM-014` with scope, evidence, and remediation. |
| **Evidence gap** | Insufficient data to confirm pass/fail. | Collector could not read 5 accounts in tenant B. |
| **Exception/deviation** | Case reviewed to permit variance from baseline per process. | Exception with owner, expiry, compensating measure, conditions. |
| **Residual risk** | Risk remaining after considering truly effective controls. | Overly broad rights still abusable prior to fix. |
| **Remediation** | Action removing deviation or reducing risk. | Fix RBAC and re-review privileges. |
| **Retest/closure** | Assessment using fresh evidence to verify fix completion. | Negative test + inventory + decision record. |

**A gap does not equate to a CVE vulnerability.** A compliance gap may stem from documentation, accountability, retention, missed reviews, monitoring, or response, yet still creates risk requiring treatment.

Separate **verified gaps** from **insufficient data**. Failing to find a record does not necessarily prove a control failed to run; however, if the mandatory requirement itself is "must retain complete audit records" and records are confirmed absent from the authoritative store, then **the record-retention control** may `FAIL`. Conclusions always bind to the exact claim tested.

## 4. Sources of requirements: avoid checklists with unclear authority

Organizations often carry multiple layers of obligations. Do not drop everything into one table and treat them as equivalent.

| Requirement Source | Scope Example | What Must Be Verified |
|---|---|---|
| **Applicable laws and regulations** | Data protection, sector security, retention, notification. | Jurisdiction, obligated entities, effective dates, approved interpretation. |
| **Contracts/customer commitments** | Information security, SLAs, audit rights, notifications. | Contract, addenda, services, deadlines, and liable parties. |
| **Committed standards/certifications** | ISO/IEC 27001, PCI DSS, or program-specific standards. | Version, scope, audited clauses, applicability conditions. |
| **Internal policies/baselines** | IAM, encryption, change management, logging, backups. | Policy ID/version, owner, approved exceptions. |
| **Internal risks and control objectives** | Requirements to detect admin changes or critical service RPO. | Threat model, BIA, risk register, and acceptance criteria. |
| **Third-party requirements** | Vendors processing data or operating under contracts. | Shared responsibility, service scope, subprocessors, vendor evidence. |

**Framework examples are not legal assertions.** When mapping ISO/IEC 27001, SOC 2, PCI DSS, or local rules, use the **actual requirement version and authoritative source** adopted by the organization; exact clause numbers, deadlines, evidence formats, and scopes can change. This lesson focuses on methodology, not replacing legal reviews or specialist assessor guidance.

### What should a requirement register contain?

Each requirement should hold: `requirement_id`, source, version, effective date, jurisdiction/contract scope where applicable, business service, data class, asset scope, owner, applicability check method, control mappings, expected result, evidence timeframe, and change-review triggers. If applicability is unknown, do not default to `NOT_APPLICABLE`.

## 5. Determining applicability before hunting for compliance gaps

A major error is assessing a control on out-of-scope systems, or conversely omitting systems absent from an inventory table.

To determine applicability, ask:

1. **Who:** legal entities, units, owners, vendors, processors/controllers, and related roles.
2. **What:** assets, accounts, data, applications, business processes, transaction types.
3. **Where:** production/staging, cloud accounts, regions, tenants, vendor environments.
4. **When:** audit period, effective dates, and approved exceptions.
5. **Specific conditions:** data classes, transaction volume, admin rights, functions, sector, architecture.
6. **Whose obligation:** organization, SaaS vendor, partner, or shared responsibility.
7. **Who decides:** business/compliance/legal/security owners confirming final scope.

For example, a baseline requires MFA for **interactive privileged user accounts**. A workload identity using certificates with strictly machine-to-machine API paths need not follow the same human MFA mechanism; it must be assessed against **workload identity assurance controls**. Do not drop all service accounts from the program, nor mark interactive MFA `FAIL` when the target is non-interactive by definition.

### Example applicability table

| Target | Requirement | Applicable? | Basis |
|---|---|---|---|
| Production human admin | Interactive MFA | Yes | Role privilege + policy scope. |
| Standard user without admin rights | Admin-only MFA | No under this claim | May fall under separate general MFA baseline. |
| Workload identity | Human admin MFA | No under this claim | Requires workload authentication control. |
| Break-glass admin | Interactive MFA | Per baseline and approved exception | Needs separate review, monitoring, and emergency conditions. |
| New SaaS tenant | Audit export for admin changes | Yes if in production scope | Depends on customer-side config/integration. |

**NOT_APPLICABLE** is valid only with documented explanation and scope confirmation; never use it to hide hard-to-verify targets.

## 6. Diagram of the chain from obligation to decision

```mermaid
flowchart TD
  A["Source requirement<br/>version + applicability"] --> B["Control objective + owner"]
  B --> C["Expected state<br/>test criteria"]
  C --> D["System scope + population"]
  D --> E["Evidence collection<br/>effective config + operation"]
  E --> F["Evidence quality<br/>scope / time / provenance"]
  F --> G{"Sufficient evidence?"}
  G -->|"No"| H["INCONCLUSIVE / evidence gap"]
  G -->|"Yes"| I{"Observed meets expected?"}
  I -->|"Yes"| J["PASS within scope"]
  I -->|"No"| K["FAIL / gap finding"]
  K --> L["Risk + root cause + remediation"]
  L --> M["Retest / fresh evidence"]
  M --> E
  H --> E
```

**Many-to-many** relationships can exist: one requirement needs multiple controls, and one control supports multiple requirements. Therefore, do not try calculating "passing controls / total requirements" without defined mappings, coverage, and evaluation rules.

A similar control across two environments may yield different conclusions because configurations, logs, owners, and risks differ. Records must identify concrete instances rather than just policy names.

## 7. Types of compliance gaps

| Type | Indicator | Example | Initial Handling |
|---|---|---|---|
| **Requirement/interpretation gap** | Unclear applicable conditions or version. | Using an old standard version for new scope. | Confirm requirement source and interpretation with owner. |
| **Design gap** | Intended control is insufficient to meet requirement. | Reviewing only human admins, skipping equivalent-privilege service accounts. | Fix design/control coverage. |
| **Implementation gap** | Designed control is not properly deployed. | MFA policy exists yet tenant B is unattached. | Deploy and verify effective config. |
| **Operating effectiveness gap** | Control exists yet failed execution during period. | 4 of 30 privileged changes lacked approval. | Analyze root cause and fix workflow. |
| **Coverage/scope gap** | Part of population lacks control coverage. | 8/100 hosts do not emit mandatory audit logs. | Onboard sources and measure coverage. |
| **Process/governance gap** | Missing owner, review, or escalation. | Exception expired without review. | Assign roles and add workflows. |
| **Documentation/record gap** | Mandatory record missing or improperly stored. | Access evidence not retained per obligation. | Fix recordkeeping; assess what remains unproven. |
| **Third-party gap** | Third party or shared responsibility unmet. | Vendor lacks committed incident notice mechanism. | Check contracts, controls, and decision gates. |
| **Evidence gap** | No reliable data to conclude status. | Scanner lacks read rights on a cloud account. | `INCONCLUSIVE` for claim; fix collector/access. |
| **Remediation gap** | Prior finding unaddressed or closure lacked retest. | Ticket closed when only policy text updated. | Re-evaluate closure evidence. |
| **Continuous compliance drift** | Previously passing config drifted from baseline. | New deployment introduced wildcard permissions. | Detect drift, fix, and prevent recurrence. |

One finding may stem from **multiple causes**: broad policy, missing permissions, unclear role owner, and inadequate testing. Separate **symptom**, **root cause**, **impact**, and **remediation** to avoid patching only symptoms.

## 8. Key principle: weak evidence does not automatically equal noncompliance

To assess fairly and accurately, separate two questions:

- **Evidence quality:** are there reliable sources, full scope, valid timing, and sufficient methods to evaluate?
- **Control compliance:** across the verified portion, does deployed/operating state meet the requirement?

| Observation | Appropriate Conclusion |
|---|---|
| Direct readback proves control disabled on in-scope asset | `FAIL` control against corresponding requirement. |
| Check API returns permission denied; actual control state unknown | `INCONCLUSIVE` with evidence gap. |
| Correct policy exists yet no operational data for assessment period | Design/implementation may `PASS`; operating effectiveness `INCONCLUSIVE`. |
| Verified test confirms admin bypass path | `FAIL` enforcement control; investigate remaining scope. |
| Evidence not found where requirement **mandates retaining evidence** and records confirmed absent | Record-retention/documentation control may `FAIL`. |
| System excluded per approved rule | `NOT_APPLICABLE` with rationale; not counted as `PASS`. |

**Asymmetry principle:** a single verified violation can disprove the claim "every target in scope complies"; whereas a small passing sample rarely proves the whole population complies. Never drop failing samples to make numbers look good.

## 9. Designing a repeatable gap assessment method

A gap assessment should follow clear steps with explicit ownership:

1. **Lock baseline:** identify requirement set, version, effective date, and applicable clauses.
2. **Lock scope:** business services, assets, regions, tenants, data, owners, audit period.
3. **Build control mapping:** which requirements are addressed by which designs, processes, configs, and monitoring.
4. **Define acceptance criteria:** expected state, thresholds, units, population, test methods, and mandatory evidence.
5. **Plan evidence:** which sources, who holds read permissions, timing, and required freshness.
6. **Collect and verify evidence:** extract raw data, check completeness, timestamps, queries/filters, and access rights.
7. **Compare expected–observed:** record `PASS/FAIL/INCONCLUSIVE` per target/control.
8. **Log gaps:** classify cause, blast radius, owner, risk tier, and priority.
9. **Decide:** fix pre-go-live, compensate, seek valid exception, block change, or escalate.
10. **Retest and monitor:** verify post-fix control, update evidence register and drift triggers.

**Do not try clicking "PASS all" to finish an audit.** Every step aims to supply evidence and actionable information, not guarantee a high pass rate.

### Choosing the assessment period

For **configuration controls**, effective state can be assessed point-in-time. For **approval processes**, review changes occurring across the entire period. For **continuous monitoring**, use coverage and pipeline health over time; one end-of-period screenshot does not prove continuous operation.

## 10. Building a requirement–control–evidence matrix

Hypothetical internal example for a learning platform and cloud operations:

| Requirement ID | Expected State | Control ID | Required Evidence | How to Conclude |
|---|---|---|---|---|
| `REQ-IAM-01` | Production interactive admins require MFA | `IAM-01` | Inventory, policy bindings, sign-in/negative tests | Sufficient scope and enforcement. |
| `REQ-LOG-02` | Admin privilege changes emit audit events and are ingested | `LOG-02` | Source events, SIEM ingest, retention/health | Test source-to-destination. |
| `REQ-CHG-03` | Production changes have review/approval per policy | `CHG-03` | Change inventory, ticket history, exceptions | Sample or full population per plan. |
| `REQ-DATA-04` | Sensitive data is encrypted with appropriate key permissions | `DATA-04` | Effective storage config, key policy, access tests | Verify config and access paths. |
| `REQ-DR-05` | Critical datasets meet BIA-approved RPO | `DR-05` | BIA, restore test, transaction watermarks | Measured RPO meets target. |
| `REQ-VEND-06` | Vendors accessing data undergo due diligence | `TP-06` | Vendor inventory, scope, reviews, findings/approvals | Complete per vendor/service tier. |
| `REQ-EVID-07` | Evidence is stored securely and traceably per policy | `EVID-07` | Manifest, retention, access logs, retrieval tests | Complete, secure, retrievable records. |

This is an **illustrative baseline**, not verbatim quotes from specific laws or frameworks. Use actual clauses approved by the organization before applying.

A requirement lacking a control mapping is not automatically an instant `FAIL` before clarifying real-world implementation; first verify candidate controls and scope. Once confirmed a mandatory obligation lacks any fulfilling measure, that is a **design/implementation gap** needing a finding.

## 11. Machine-readable template for a requirement and assessment

Structured records enable automated mapping and prevent losing scope context.

```yaml
requirement_id: REQ-IAM-01
requirement_version: "1.3"
source:
  type: internal_security_policy
  document_id: IAM-BASELINE
  clause_id: admin-mfa
  effective_from: "2026-10-01"
owner: identity-security
applicability:
  environments: [production]
  principal_types: [interactive-human-admin]
  tenants: [tenant-a, tenant-b]
expected:
  requirement: "Admin sessions must satisfy approved MFA"
  control_id: IAM-01
  no_unapproved_bypass: true
  observation_period: "2026-11-01/2026-11-28"
test:
  population_source: authoritative-iam-role-inventory
  methods:
    - compare_admin_population_with_policy_assignments
    - inspect_sign_in_audit_and_policy_outcome
    - run_approved_negative_authentication_test
evidence_requirements:
  - inventory_snapshot_with_time_and_scope
  - effective_policy_export
  - authentication_test_result
  - evidence_integrity_manifest
```

This structure defines **verification conditions**, not yet results. Tenant names, dates, and control IDs are illustrative assumptions. In live systems, include applicable data, with service principals and break-glass evaluated within their respective scopes.

## 12. Determining population and measuring coverage

Before calculating compliance rates, establish a **reliable independent denominator**: all accounts, assets, changes, workloads, or vendors subject to the requirement.

Example: inventory confirms 100 production servers must send security audit logs. Monitoring dashboard receives logs from 87 servers. Never write "100% of hosts are monitored" just because the dashboard lists 87 hosts and all 87 are healthy.

\[
\text{Verified control coverage}
=\frac{\text{Targets verified meeting criteria}}{\text{Total in-scope targets}}\times100\%
\]

If only 87/100 hosts are verified emitting required event types, coverage is **87%**. The remaining 13 hosts must be classified: not yet onboarded, disconnected, lacking permissions, agent errors, validly excluded, or lacking evidence.

**Separate:**

- `population_total`: all in-scope targets, excluding verified N/A targets.
- `collected_count`: targets with collected data.
- `qualified_count`: data meeting quality criteria for assessment.
- `pass_count`: targets proven compliant.
- `fail_count`: targets with verified violations.
- `inconclusive_count`: in-scope targets lacking sufficient basis.
- `exception_count`: targets with active risk decisions, tracked separately.

Do not call the pass rate over checked targets the compliance rate of the whole system. Nor add `NOT_APPLICABLE` into the `PASS` numerator just to raise compliance rates.

## 13. Evidence quality before concluding a compliance gap

Evidence backing a gap must be reliable enough to pinpoint the issue and avoid false findings.

| Property | Verification Question | Common Error |
|---|---|---|
| **Relevance** | Does evidence match exact clause/control and assertion? | Backup screenshot used instead of restore evidence. |
| **Scope/completeness** | Exact tenant, asset, population, and period? | Forgetting a cloud account/region. |
| **Freshness** | Are collection timestamp/period still valid? | Using a scan from before a migration. |
| **Accuracy** | Are parser, identifiers, fields, and timezone right? | Parsing a string field with wrong type. |
| **Provenance** | Are source, collector, permissions, query/filter, version clear? | CSV of unknown origin. |
| **Integrity** | Is the raw artifact protected from modification? | Original manually edited to look clean. |
| **Reproducibility** | Can others reproduce the method? | Sending only PASS/FAIL table without raw refs. |
| **Independence** | Any risk of biased sampling or evaluation? | Submitting only 5 favorable cases. |
| **Confidentiality** | Is evidence access-controlled with sensitive data minimized? | Logs containing tokens pasted into public tickets. |

**An evidence gap is also a vital governance outcome.** If a scanner lacks read access to an account, create a task to restore evidence collection and mark `INCONCLUSIVE` for the related control, rather than defaulting to `PASS` or blindly marking an unproven control `FAIL`.

Checksums detect artifact tampering when manifests are reliably protected, yet do not prove source data is accurate if the collector/query was flawed or the source was compromised.

## 14. Comparing design, implementation, and operating effectiveness

Gap conclusions fail when mixing three control layers.

| Testing Layer | Question | Evidence Examples | Typical Gaps |
|---|---|---|---|
| **Design** | Does control design satisfy the requirement? | Policies, architecture, workflows, control mappings. | Design ignores break-glass accounts. |
| **Implementation** | Is control properly deployed across full scope? | Effective configs, IAM assignments, IaC/live diffs. | Policy attached to tenant A only, skipping tenant B. |
| **Operation** | Did control execute properly across required events/periods? | Sign-in logs, approval records, recovery tests. | MFA bypassed via legacy client. |
| **Evidence/assessment** | Can the layers above be proven? | Provenance, samples, test reports, manifests. | Scanner lacks permissions; missing logs. |

**Example:** an SOP stipulating daily backups may prove backup control **design**; backup job success shows partial **operation**; successful data restoration with measured RPO supports the claim of meeting **recovery targets**. If RPO lacks test evidence, do not default to `FAIL` or `PASS`; clarify whether the obligation mandates **backups, restore testing, or actual recovery** prior to classifying.

## 15. Gap analysis across time

Compliance is not static. A control can `PASS` yesterday and `FAIL` tomorrow due to deployments, privilege changes, vendor changes, or scope shifts.

Distinguish milestones:

- `requirement_effective_at`: when requirement takes effect.
- `asset_added_at`: when target enters scope.
- `config_effective_at`: when config/control applies.
- `event_occurred_at`: when audited event happened.
- `collected_at`: when data was collected.
- `assessed_at`: when evaluated.
- `remediated_at`: when fix deployed.
- `retested_at`: when verified with fresh evidence.
- `exception_expires_at`: when exception requires review or expires.

An account lacking MFA in week one yet enabling MFA by month-end **does not make the whole month PASS**. Period reports must reflect **the non-compliant window**, affected sessions, and approved criteria.

When frameworks/commitments update, create a **requirement version transition**: added, changed, and removed clauses; mapping impacts; and compliance deadlines. Never retroactively apply a new requirement to an old period without valid applicability grounds.

## 16. Sampling methods and avoiding bias

Reading every record in a period is neither always necessary nor feasible. Yet flawed sampling easily creates false compliance gaps or hides real ones.

1. Establish an independent, consistent population per control.
2. Pick the unit: account, change ticket, event, deployment, or backup test.
3. Define sampling: random, stratified (production/region/role), targeted high-risk, or full population.
4. Document method, period, sample size, and sample list **before knowing outcomes** where appropriate.
5. Keep `FAIL` and inaccessible samples; never swap them out for passing ones.
6. If deviations appear, consider expanding population checks and investigating systemic causes.
7. Extrapolate to the full population only to the extent supported by the method.

For example, 10/10 sampled change tickets having valid approvals do not prove 1,000 changes comply; conversely, one verified in-scope change lacking approval can serve as `FAIL` evidence for a zero-exception control requirement.

Avoid **sampling unit mismatch**: 20 events do not equal 20 change sessions if one change emits multiple events. Never draw samples solely from "closed completed" tickets if requirement population covers emergency changes and rollbacks.

## 17. Rating gap severity by risk and obligation

A minor documentation gap and a privileged authentication bypass should not share priority. Yet technical risk scores must not be used to dismiss mandatory legal/contractual requirements.

### Assessment factors

| Dimension | Question |
|---|---|
| **Requirement criticality** | Is the obligation mandatory with strict deadlines/conditions? |
| **Security impact** | Risk of loss of confidentiality, integrity, availability, safety, or fraud? |
| **Exposure** | Internet-facing, privileged, sensitive data, or strictly internal test? |
| **Population & duration** | How many targets affected, and for how long? |
| **Likelihood/attackability** | Practical exploit path or historical precedent? |
| **Compensating control effectiveness** | Are mitigating measures tested and covering full scope? |
| **Detection/response readiness** | Is timely monitoring and response in place? |
| **Contract/regulatory consequences** | Risk of breaching commitments, notification duties, penalties, or losing certification? |
| **Business continuity** | Would disruption cause major, hard-to-replace impact? |
| **Evidence confidence** | How certain is the observation, and what unknowns remain? |

**Do not blindly use CVSS to score compliance gaps.** CVSS fits contextual technical vulnerabilities, whereas many gaps (missing reviews, absent logs, data residency, missing audit clauses) cannot be accurately quantified via CVSS. Use an internal risk matrix with approved criteria and owners.

### Illustrative priority tiers

| Priority | Example Scenario | Action |
|---|---|---|
| **Critical** | Production admin login path lacks MFA, exploit path verified in safe test | Immediate escalation, containment/compensation, urgent fix plan. |
| **High** | Sensitive data lacks required encryption in a production service | Owner and short deadline, risk review. |
| **Medium** | Group of access reviews overdue with evidence yet no misuse observed | Fix process, check coverage, and find root cause. |
| **Low** | Report metadata lacks secondary field while core evidence is complete and obligation permits | Fix evidence pipeline and track next cycle. |
| **Inconclusive** | Logs inaccessible to measure rule effectiveness | Collect supplemental data; separately assess observability risk. |

Tiers and responses above are illustrative. **Remediation deadlines and acceptance authorities must follow approved policy**, not be inferred from this lesson.

## 18. Root cause analysis: why does the gap exist?

A gap can recur if one merely "tweaks config to pass" without addressing systemic causes.

| Symptom | Possible Root Cause | Recurrence Prevention |
|---|---|---|
| Admin role granted manually out-of-process | Lacking policy-as-code/approval gate | JIT workflow, automated review, privilege tests. |
| One region lacks auditing | Provisioning template omits logging | IaC baseline, drift scanning, test on new region creation. |
| Change ticket lacks approver | Workflow permits bypass | Mandatory fields, approval gates, exception paths. |
| Backups run yet fail to restore | KMS/backup dependencies untested | Restore exercises per failure model, DR site permissions. |
| Exceptions persist past expiry | Missing owner/expiry alerts | Exception registry, alerts, and revocation. |
| Vendor fails to send incident notices | Contract lacks clear triggers/contacts | Contractual controls + escalation drills. |
| Findings repeatedly recur | Patching symptoms, lacking regression tests | CI policy checks, control owners, and postmortems. |

Distinguish **what was observed** from **hypothesized causes**. For instance, seeing missing audit logs does not immediately prove a broken agent; the source might not emit events, or network, ingestion filters, retention, read permissions, or queries could be wrong.

Use techniques like 5 Whys, fault trees, or causal timelines where suitable; outputs must rest on evidence or be flagged needing investigation.

## 19. Managing remediation across the finding lifecycle

A compliance gap must end in a **verified remediated state**, not merely a "resolved" ticket.

```mermaid
flowchart LR
  A["Detected / evidence registered"] --> B["Validated + scoped"]
  B --> C["Risk rated + owner assigned"]
  C --> D["Remediation plan + due date"]
  D --> E["Fix / compensating control"]
  E --> F["Independent retest"]
  F --> G{"Acceptance criteria met?"}
  G -->|"Yes"| H["Closed verified + evidence"]
  G -->|"Not yet"| I["Reopen / further remediation"]
  I --> D
```

A remediation record should state:

- `finding_id`, control/requirement, and gap type.
- Expected/observed description, asset/account counts, impacted period, raw sources.
- Severity, rationale, business impact, and owner.
- Verified root cause or hypothesis needing investigation.
- Fix plan, dependencies, tickets, change approvals, and deadline.
- Containment/compensating measures active prior to fix.
- Retest acceptance criteria and assessor.
- Change history, before/after test results, residual risk.
- Closure conditions and re-verification triggers.

**Separate "fix deployed" from "control passes retest."** For instance, an MFA policy was updated, yet testing a legacy protocol still bypasses it—the finding must stay open. Use current results only to judge the current period; gap history must be retained per obligations and audit trails.

## 20. Compensating controls and exception management

Some issues cannot be fixed immediately: legacy apps lacking modern auth support, vendors needing dev cycles, or critical systems unable to take downtime for patching.

A **compensating control** is one or more supplemental measures reducing the risk of not directly meeting a requirement. A measure holds value only when it **meets the protective goal, covers the right scope, passes effectiveness testing, and has authorized approval**.

Example of missing MFA on a legacy app: compensating solutions might include an MFA-enforcing access gateway, VPN restriction, managed devices, privileged session monitoring, and JIT access—**only when verified no corresponding bypass path remains**. A network allowlist alone may fail to substitute for MFA depending on requirements and risk.

### Exception records should capture

| Field | Role |
|---|---|
| Exception ID, requirement/control | Identify exact deviation. |
| Asset/data scope and reason | Prevent scope creep of exceptions. |
| Risk assessment/residual risk | Inform approver of untreated risk. |
| Compensating controls and tests | Avoid relying on promises. |
| Approving authority and approval date | Match delegation of authority and obligations. |
| Effective/expiry date | Time-bound exceptions. |
| Remediation plan and milestones | Prevent permanent exceptions. |
| Monitoring/review triggers | Detect when conditions shift. |
| Closure/revocation evidence | Prove baseline restoration. |

**Important:** an active exception **does not automatically turn a compliance finding into PASS**. Measured status should reflect actual deviation; the risk decision sits in its own column. Furthermore, some statutory/contractual/standard obligations forbid internal exceptions or require external approval; verify specific conditions.

## 21. Status matrix: PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE

| Control Conclusion | When Used | Action |
|---|---|---|
| `PASS` | Clear applicability, reliable fresh evidence, control meets criteria. | Save evidence and continue monitoring. |
| `FAIL` | Valid observation of unmet requirement. | Create finding, risk rating, owner, remediation, and retest. |
| `INCONCLUSIVE` | Missing or insufficient-quality evidence to confirm status. | Log evidence gap, collection issue, and follow-up. |
| `NOT_APPLICABLE` | Requirement does not apply per approved scope/conditions. | Save rationale and approval; do not count as `PASS`. |
| **Accepted exception** | Decision temporarily accepting risk within permitted bounds. | Retain actual measured status and manage exception separately. |

Illustrative pseudo-logic; each organization must specify per requirement:

```text
if requirement_version_unverified or applicability_unknown:
    return INCONCLUSIVE with applicability_review

if not applicable_in_approved_scope:
    return NOT_APPLICABLE with reason_and_approver

if evidence_source_untrusted or population_incomplete:
    return INCONCLUSIVE with evidence_quality_gap

if reliable_observation_shows_violation:
    return FAIL with finding_id_and_scope

if accepted_test_method_confirms_all_required_conditions:
    return PASS with scope_period_and_limitations

return INCONCLUSIVE with next_evidence_action
```

Rules must bind to a **claim**: a stopped collector may be `FAIL` for control `AUDIT-LOG-HEALTH`, while logging status of other activities remains `INCONCLUSIVE` until raw events are verified. One case can hold multiple conclusions across multiple controls.

## 22. Audit-ready compliance gap record

An assessment record must link **requirement → expected → observed → evidence → decision → remediation**. Below is a hypothetical YAML for privileged account MFA.

```yaml
assessment_id: cmp-assurance-20261128-007
requirement:
  requirement_id: REQ-IAM-01
  source: IAM-BASELINE
  version: "1.3"
  applicability_approved_by: security-compliance-owner
control:
  control_id: IAM-01
  test_method_version: iam-mfa-assess-v2
scope:
  environment: production
  tenants: [tenant-a, tenant-b]
  population_source: authoritative-iam-role-inventory
  population_count: 50
  assessment_period: "2026-11-01/2026-11-28"
collection:
  collected_at_utc: "2026-11-28T04:00:00Z"
  identity: assurance-readonly
  source_permissions: partial
  collected_count: 45
  qualified_count: 43
observations:
  confirmed_violations: 2
  missing_or_unqualified: 7
  affected_principal_ids:
    - principal-test-017
    - principal-test-033
  verification:
    - "Approved negative tests show legacy sign-in bypass"
    - "Remaining seven principals require further evidence"
assessment:
  control_result: FAIL
  finding_id: CMP-FIND-031
  evidence_gap_id: CMP-EV-GAP-004
  reason: "Two verified scoped admin identities bypass MFA"
  limitations:
    - "Seven principals lack qualified evidence"
  severity: high
  evaluator_version: gap-rule-v2
evidence_refs:
  population: "secure-evidence/IAM-01/admin-population.json"
  policy: "secure-evidence/IAM-01/effective-policy.json"
  sign_in: "secure-evidence/IAM-01/authorized-test-events.json"
  manifest: "secure-evidence/IAM-01/hashes.sha256"
remediation:
  owner: identity-platform
  planned_action: "Disable legacy auth bypass and verify scope"
  due_on: "2026-12-10"
  retest_required: true
decision:
  risk_acceptance: none
  production_exception_allowed: false
```

In this example, **2 verified violating principals** suffice to conclude `FAIL` for the requirement "all production interactive admins enforce MFA." Simultaneously, **7 principals lacking sufficient evidence** must continue being collected rather than being dropped from the population merely because a `FAIL` already occurred.

The template uses simulated values; live systems must protect accounts, auth logs, and access data. `source_permissions: partial` does not automatically explain all 7 missing items—investigate by ID to avoid guessing causes.

### Minimum metadata for a gap register

| Field | Purpose |
|---|---|
| `gap_id`, `requirement_id`, `control_id` | Identification and traceability. |
| Source/version/effective date | Know which version the obligation was compared against. |
| Scope/environment/population/period | Avoid concluding beyond scope. |
| Expected/observed state | Basis of discrepancy. |
| Evidence refs and checksum/source | Prove observation and re-checkability. |
| Quality/limitations | What cannot yet be concluded. |
| Severity/impact/priority | Basis for resource allocation. |
| Root cause/owner | Assign accountability for fixing root causes. |
| Remediation/compensating controls | Measures implemented and planned. |
| Exception ID/approval/expiry | Separate risk decisions. |
| Retest/reviewer/closure status | Finding closure conditions and audit trail. |

**Do not place secrets or unnecessary personal data inside records.** Raw evidence can live in access-controlled storage, while assessments reference IDs and redacted summaries.

## 23. Calculating compliance coverage with accurate denominators

Suppose an enterprise has 120 workloads in scope for encryption-at-rest verification:

- 100 workloads had evidence collected.
- 90 workloads had evidence qualifying for evaluation.
- Of those 90, 84 passed verification and 6 violated.
- 10 workloads had collected data lacking sufficient quality.
- 20 workloads had no evidence collected yet.

Rates to distinguish:

\[
\text{Collection coverage}=\frac{100}{120}=83.33\%
\]

\[
\text{Qualified assessment coverage}=\frac{90}{120}=75\%
\]

\[
\text{Pass rate among assessed}=\frac{84}{90}=93.33\%
\]

\[
\text{Verified pass share of all in-scope}
=\frac{84}{120}=70\%
\]

**Never claim "93.33% of all production is compliant"** while 30 workloads lack qualifying evidence. Report **6 FAIL** and **30 lacking qualified evidence** separately; then group missing items by reason and risk level.

If a requirement has two mandatory controls, one `PASS` and one `FAIL`, one cannot declare the requirement "50% compliant" unless approved logic defines that meaning. Under mandatory **AND** conditions, a requirement passes only when all necessary conditions pass.

### Cases of N/A and exceptions

N/A targets must be removed from the **in-scope denominator** only after applicability evidence exists. Accepted exceptions must still be reported separately; never treat them as `PASS` or omit them from the denominator when assessing baseline conformance, unless the obligation's evaluation rules permit and disclose this clearly.

## 24. Automating gap detection and limits of policy-as-code

Policy-as-code, CI checks, CSPM, SIEM, asset inventories, and compliance scanners shorten drift detection times. Still, tools evaluate only **what they observe and the criteria they are configured to check**.

### Illustrative pipeline

```mermaid
flowchart LR
  A["Versioned requirements"] --> B["Control rules / tests"]
  C["Authoritative inventory"] --> D["Read-only collector"]
  B --> E["Evaluator"]
  D --> E
  E --> F["Quality gate + coverage"]
  F --> G["PASS/FAIL/INCONCLUSIVE"]
  G --> H["Findings + owner + remediation"]
  H --> I["Change + retest"]
  I --> D
```

**Controls required for automation:**

- Attach `requirement_version`, `rule_version`, and `collector_version` to each run.
- Read exact accounts, regions, tenants, namespaces, and population snapshots; verify scope.
- Distinguish empty queries due to genuinely having zero assets from permission/pagination/rate-limit errors.
- Flag stale evidence, missing fields, schema drift, tool outages, and unsynchronized clocks.
- Retain raw/normalized artifacts per policy so reviewers can recompute.
- Check negative cases, edge cases, and regression tests whenever modifying the evaluator.
- Never auto-close findings just because an IaC repository updated; verify effective runtime.
- Grant least-privilege read access to collectors and protect extracted data.
- Alert when scanners stop running or coverage drops abruptly.

For example, policy-as-code catches public object storage, overly broad security groups, or workloads missing security contexts; it struggles to prove staff understand incident response procedures without exercises and operational data.

## 25. Managing requirement drift and scope changes

New compliance gaps can arise when requirements or systems change, even if nobody "broke" an earlier control.

### Triggers needing reassessment

- A law/regulation/contract or standard is updated and determined applicable.
- New service, new cloud account/region, or more sensitive data class.
- Elevated privileges, changed identity governance processes, break-glass conditions.
- Changes in vendors, subprocessors, processing locations, or shared responsibilities.
- Changes to architecture, deploy pipelines, encryption keys, backups, or audit sources.
- Incident discovery, audit exceptions, pentest findings, or control failures.
- Expanding user/customer groups altering obligation scope.
- Review due dates, exception expiries, overdue remediation, or owner changes.

Good workflows build **change-to-requirement impact mappings**: each major change identifies affected requirements and controls, re-runs suitable checks, and updates evidence. Never re-scan dashboards only once a year while production changes daily.

### Versioned baselines

Save both requirement versions and control implementation versions. If a control `FAIL`s on an old version and later `PASS`es on a new version, records must preserve **the violation period** and historical evidence. Never rewrite past outcomes to `PASS` to fabricate clean history.

## 26. Compliance gaps with vendors and the shared responsibility model

In SaaS/Cloud, a requirement may span provider-owned and customer-owned portions.

| Requirement | Vendor/Provider | Customer | Evidence to Combine |
|---|---|---|---|
| Data encryption | Supplies encryption mechanisms and operates platform per scope. | Selects key mode, configures tenant, manages key permissions. | Independent scope report + customer config. |
| IAM and MFA | Supplies SSO integrations, support access controls. | Enforces IdP MFA, RBAC, and offboarding. | Vendor evidence + tenant/user tests. |
| Logging | Emits audit events and offers APIs/exports. | Enables exports, stores logs, SIEM/detection. | Event catalog + ingestion tests. |
| Incident notification | Detects/investigates and notifies per obligations. | Classifies impact, responds to customers/staff. | Contract + IR coordination exercises. |
| Business continuity | Recovers platform per commitments. | Defines MBCO, workarounds, data export, and exit. | DR exercises + business tests. |
| Data deletion/retention | Handles copies in vendor scope per clauses. | Sends valid requests, revokes tokens, checks data return. | DPA + deletion/export tests. |

A SOC 2 report can prove controls **within its tested scope and period**, not customer tenant configs or out-of-scope products. Where vendor evidence is restricted for security, use suitable summaries, independent reports, NDAs, customer-side tests, and risk decisions per requirements; never assume a third party meets every control.

**Vendor gaps** need owners on both sides where appropriate, contract clauses, deadlines, escalation paths, and contingency plans if the third party cannot fix.

## 27. Practical scenario: "98% Compliant" with critical gaps

**Context:** an online course platform has an internal baseline requiring: MFA for all production admins, admin privilege-change logs, and score-data restore tests meeting BIA-approved RPO.

The compliance dashboard displays **98%**. Yet review uncovers these findings:

| Requirement | Observation | Interpretation |
|---|---|---|
| Production admin MFA | One break-glass account has a login path without MFA and lacks a valid exception | Already a **FAIL** if in policy scope. |
| Admin change auditing | 90/100 accounts/sources verified emitting events; 10 sources lack evidence | Coverage gap; further classify `FAIL/INCONCLUSIVE` by cause. |
| Learning-results data RPO | Daily backup jobs succeed; no restore test with transaction watermarks exists | **INCONCLUSIVE** for actual RPO; check restore-testing requirements. |
| Change approvals | 18/20 sampled changes have approvals; 2 lack mandatory records | Verify scope and record obligations; potentially `FAIL`. |
| Audit scanner | Collector lacks read rights on new tenant | Evidence collection gap; do not assume new tenant's controls `PASS`. |
| Exception registry | One expired exception is still excluded from the score denominator | Wrong score reporting; fix evaluation rule. |

**Analysis:** 98% is a figure explaining neither denominators, weighting, N/A controls, nor exceptions. A single verified production break-glass admin without MFA can be a critical gap despite other configurations passing. Untested restores prove neither RPO failure nor pass; real data points must be verified.

**Action plan:**

1. Confirm requirement version and applicability of each target, especially break-glass and new tenants.
2. Open separate findings for the MFA bypass path and for coverage/log health where failure evidence exists.
3. Flip actual RPO to `INCONCLUSIVE`; schedule a safe restore exercise with transaction IDs.
4. Investigate the 2 change tickets lacking records and workflow causes; classify per approved criteria.
5. Fix dashboard rules so expired exceptions are not excluded; report collection/qualified/compliant metrics separately.
6. Propose priorities, owners, deadlines, interim mitigations, and retest.
7. Report **open material risks** instead of delivering only an aggregate percentage.

**Lesson:** compliance assurance isn't just hitting lots of checks. It must surface **unmet mandatory requirements, missing evidence, and the consequences of each gap**.

## 28. Case study: gap from mis-mapping, not an insecure system

A SaaS runs on cloud and holds a certification for Service A's scope. The assessment team wants to reuse that certificate for Service B, which has a different architecture, more sensitive data, and a new region. The automated report marks "compliant" due to sharing the same provider.

**Error:** a scoped certification never auto-extends to all products. The compliance gap here is primarily a **scope/evidence mapping gap**. Determine whether Service B has needed controls, matching reports, shared responsibilities, and supplemental vendor evidence.

If review reveals Service B truly lacks access reviews per applicable requirements, that is a verifiable **operating/design control gap**. Yet if evidence simply hasn't arrived yet, the control conclusion is **INCONCLUSIVE** until suitable data arrives. This distinction prevents unfair assessments while safeguarding procurement decisions.

**Retest:** update vendor/service inventories, report scopes, CUECs, tenant integration tests, risk decisions, and re-review whenever subprocessors/regions change. Never equate company name with audited object.

## 29. Common mistakes in compliance gap assessments

| Mistake | Risk | Remediation |
|---|---|---|
| Counting `FAIL` controls and calling it a risk profile | Misses unverified critical requirements. | Risk mapping and obligation-based gaps. |
| Using wrong version of standard/framework | Wrong conclusions or missed new clauses. | Requirement source/version control. |
| Self-marking N/A when hard to check | Masks assets and obligations. | Applicability rules + approvals. |
| Treating existing policy as operating control | False assurance. | Effective config evidence and behavior tests. |
| No independent population | Artificially small denominator. | Reconcile inventories and tool coverage. |
| Defaulting missing evidence to `PASS` | Masks unknown state. | `INCONCLUSIVE` + evidence gap. |
| Marking every missing evidence as control `FAIL` | Concludes beyond data. | Separate record-retention duty from operational claim. |
| Dropping exceptions from reports | Inflates compliance rates. | Track measured outcomes and risk decisions separately. |
| One passing sample treated as full-period `PASS` | Does not prove entire period. | Sampling rationale and limitations. |
| Inspecting IaC only, skipping runtime | Misses drift. | Effective configuration checks. |
| Ignoring cloud/SaaS shared responsibility | Skips customer or vendor controls. | RACI and two-sided evidence. |
| Rating gaps solely by ease of fix | Ignores impact/obligations. | Risk + regulatory/contractual priority. |
| Evidence screenshots lacking source/time | Unreproducible. | API exports, provenance, timestamps. |
| Closing findings when ticket says "Fixed" | No post-change evidence. | Retest against acceptance criteria. |
| Using risk acceptance to skip mandatory obligations | Unresolved legal/contractual exposure. | Legal/compliance approval and compliance plan. |
| Auditing only at year-end | Misses fresh drift. | Change-triggered/continuous checks. |
| Reporting "95% compliant" without denominator | Uninterpretable results. | Separate coverage, qualified/pass/fail/unknown. |

## 30. Exercise: building a compliance gap register

**Hypothetical context:** an enterprise deploys a learning management platform across two production cloud accounts, using an identity provider, a database storing exam scores, and an email SaaS. Approved baseline mandates:

- Admin interactions require suitable MFA.
- Privileged IAM changes must emit audit events retained during the period.
- Exam result data must recover within business-owner-approved RPO.
- Production deployments require approval per change process.
- Vendors handling personal data must undergo risk-based due diligence.

Assessment reveals 30 admin principals: 28 have valid MFA enforcement evidence, one has a verified bypass, and one has unreadable logs. Across 12 workloads required to emit IAM audits, 10 have verified events; one collector reports disconnected, and one cannot be checked due to missing permissions. Backup dashboard shows success, yet no restore test ran. One of three vendors holds a certificate for the wrong product scope. Out of 25 deployment tickets, 3 lack approval records.

### Tasks

1. Build a **requirement register** with ID, source, version, applicability, owner, control mappings, and acceptance criteria.
2. Select **population and test methods** separately for MFA, auditing, DR, change approvals, and vendor due diligence.
3. Distinguish `FAIL`, `INCONCLUSIVE`, `NOT_APPLICABLE` cases and missing conditions required to conclude.
4. Calculate **MFA coverage** per valid evidence and explain why overall conclusion may be `FAIL` even before complete coverage.
5. Propose a **gap register** with ID, description, risk/severity, owner, deadline, evidence references, root-cause hypothesis, next action.
6. Design an authorized negative test for the MFA bypass path and a restore test with synthetic transactions to measure RPO.
7. Identify **shared responsibility** issues when evaluating vendors and cloud services.
8. Plan auditable **remediation, compensating controls, decision approvals, and retests**.
9. Design an executive report separating compliance coverage, pass rate among qualified, known failures, inconclusive, and exceptions.
10. Describe how CI/IaC/policy-as-code and automated evidence collection will detect gap recurrence after a change.

### Analysis hints

- MFA: **28/30 accounts proven PASS (93.33% verified pass share)**; one has bypass evidence so **FAIL**, one remains `INCONCLUSIVE`. Thus **29/30 accounts have sufficient evidence to conclude (96.67% qualified coverage)**. If the control requires every admin to have MFA, the overall scope claim **FAILs** even before evaluating the last account.
- Audit sources: 10/12 sources have verified telemetry (**83.33% verified coverage**); the disconnected collector may **FAIL** pipeline health control, while the permission-blocked source stays `INCONCLUSIVE` until collected.
- RPO: backup success **cannot conclude actual RPO**; check restoration and transaction consistency.
- Vendor: wrong-scope certificate **does not prove the active service complies**; obtain other evidence and review contracts/data flows.
- Change approvals: three tickets missing records need requirement and history verification; if truly unapproved in scope, grounds exist for **FAIL**.

## 31. Self-assessment questions

1. How does a compliance gap differ from an evidence gap?
2. Why must applicability and requirement version be confirmed **before** auditing a control?
3. Once a control has one verified violation, must assessors check the entire population before logging a finding?
4. Is an issued encryption policy enough to prove all production datasets are encrypted?
5. Can internal risk acceptance legitimize skipping every legal obligation? Why?
6. Why might a "95% compliant" figure fail to reflect the real risk profile?
7. When do you use `PASS`, `FAIL`, `INCONCLUSIVE`, and `NOT_APPLICABLE`?
8. What is the difference between remediation deployed and finding closed verified?
9. Why record expected state, observed state, collection method, and evidence quality together?
10. How do you re-detect gaps when services/regions/vendors/requirements change?

## 32. Checklist for completing a compliance gap assurance cycle

A gap assessment cycle is ready for handover to audit or risk owners when:

- **Accurate requirements:** applicable source, version, effective date, owner, clauses, and applicability exist.
- **Complete scope:** business processes, systems, accounts, tenants, regions, data classes, vendors, and populations confirmed.
- **Clear control mapping:** each requirement has expected state, controls, assessment method, and required evidence.
- **Trustworthy evidence:** source, collector, read rights, raw refs, timestamps, integrity, sampling strategy, and limitations documented.
- **Separated statuses:** `PASS/FAIL/INCONCLUSIVE/NOT_APPLICABLE` strictly per claim; missing data never masked.
- **Transparent coverage:** population, collected, qualified, verified `PASS`, `FAIL`, and unknowns separated.
- **Actionable gaps:** finding ID, expected–observed, scope, impact, severity, root cause, owner, and deadline.
- **Valid risk decisions:** deviations never flipped to `PASS`; exceptions used only within permitted authority, duration, and obligations.
- **Evidenced remediation:** change approvals, effective configs, negative/positive tests, and before/after results.
- **Continuous review:** triggered by system, framework, vendor, incident, audit cycle, exception expiry, and drift changes.
- **Secure records:** no leaked credentials, PII, or sensitive audit docs; evidence stored with proper access and retention.

**A compliance gap is more than a red cell on a checklist.** It is a provable discrepancy between **an applicable obligation** and **what the organization actually deployed or operated**, interpreted within accurate scope, risk level, evidence quality, and remediation accountability. A trustworthy security assurance program distinguishes what is violated from what is unknown, tracks every finding through **retest**, and updates assessments whenever environments change.
