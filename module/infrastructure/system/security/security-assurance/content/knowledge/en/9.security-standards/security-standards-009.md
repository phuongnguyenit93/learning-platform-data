# Evidence Standards

In the **Security standard** chapter, an **evidence standard** is a set of criteria and rules an organization uses to determine **what evidence is acceptable, how evidence must be generated and preserved, and how far that evidence supports a security conclusion**. A sound standard ensures test results, configurations, logs, approval records, and audit reports do not merely "exist," but are **on-target, properly scoped, trustworthy, timely, traceable, and reproducible**.

Suppose an online learning platform claims: "All production admin accounts are protected by MFA." A screenshot of an MFA settings page is helpful evidence, yet does not prove every account, application, login path, and emergency access mechanism was covered during the assessment period. An **evidence standard** must further specify how to define the account population, trusted configuration sources, login-path tests, data collection periods, exception recording, and conditions for concluding "pass."

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module, which aims to build an evidence-based methodology proving systems satisfy security objectives—from risks, requirements, and security controls to testing, auditing, finding remediation, and continuous assurance in development and operations. Thus, the evidence standard serves as the **bridge between actual technical activities and an explainable, verifiable assurance conclusion**.

## 1. Learning outcomes

After this lesson, you can:

1. Explain an evidence standard and distinguish it from security policies, security standards, procedures, controls, test results, and assurance reports.
2. Identify **claims**, **verification criteria**, **controls**, **evidence sources**, **scope**, **assessment periods**, and **owners**.
3. Evaluate evidence for relevance, completeness, reliability, integrity, freshness, accuracy, independence, and repeatability.
4. Design metadata requirements and workflows for collecting, versioning, preserving, restricting access, retaining, and disposing of evidence.
5. Choose manual, automated, and sampling verification methods aligned with risk without extrapolating beyond the data's scope.
6. Build mapping tables linking requirement → control → test → evidence → assessment → finding/retest.
7. Issue **pass**, **fail**, **insufficient evidence**, or **not applicable** conclusions with clear rationale and limitations.
8. Operationalize evidence standards across CI/CD, cloud systems, IAM, logging, incident response, and vendor assessments.

## 2. What does "evidence standard" mean in security assurance?

### 2.1. More than a document repository

A folder holding PDF policies, logs, scanner outputs, and screenshots **does not automatically produce assurance**. Without knowing which system the data belongs to, whether it reflects production, who created it, when, using which tool, which requirement it supports, and whether exceptions were recorded, assessors cannot draw reliable conclusions.

An evidence standard should define at minimum:

- **Subject to prove:** security objectives, requirements, controls, and claims.
- **Acceptance criteria:** what constitutes control pass, fail, unverifiable, or not applicable.
- **Permitted evidence types:** live configs, logs, records, tests, reviews, independent reports, verified attestations.
- **Sources and collection methods:** source systems, tools, collector identity, queries/scripts, cadence.
- **Scope and period:** environments, assets, users, tenants, products, versions, timestamps, or operational windows.
- **Quality requirements:** completeness, integrity, reliability, freshness, relevance, representativeness.
- **Preservation and access:** data classification, edit/delete restrictions, retention, audit trails, viewing rights.
- **Accountability:** control owner, evidence producer, evidence owner, reviewer, and decision authority.
- **Deviation handling:** evidence gaps, findings, remediation, retests, exceptions, and reassessment.

An organization may name this document **Evidence Collection Standard**, **Assurance Evidence Requirements**, **Control Testing Standard**, or part of a GRC workflow. There is no single universal **"evidence standard"** mandating identical structures and frequencies across all systems.

### 2.2. Relationship with policy, standard, and procedure

| Concept | Question it answers | Example |
|---|---|---|
| **Security policy** | What security principles does the organization require or commit to? | Production admin privileges must be controlled |
| **Security standard** | What criteria and minimum bar must be met? | Admin privileges must have owners, strong authentication, and logs |
| **Evidence standard** | What evidence, of what quality, checked how, proves the requirement? | Export privileges from live sources, test admin paths, reconcile grant/revoke history |
| **Procedure/runbook** | Who executes each step, where, and when? | Sequence to extract IAM exports, sample records, and store assessment records |
| **Security control** | What concrete measure reduces risk? | SSO/MFA, least privilege, approval workflows |
| **Evidence artifact** | Which observed data or record was collected? | Timestamped IAM export, test report, change log |
| **Assurance claim/result** | Based on evidence, what can be concluded within what scope? | Tested admin paths meet criteria during period, excluding documented exceptions |

**Evidence is an input to conclusions**, not the conclusion itself. A configured control existing does not mean it operates effectively; an audit report does not automatically prove out-of-scope systems comply.

### 2.3. Operational, audit, and forensic evidence

Distinguish intended purposes:

1. **Operational evidence:** supports observing, testing, and evaluating running controls: CI/CD results, IAM exports, logs, restore tests.
2. **Audit/compliance evidence:** helps assessors verify requirements within audit scope and period: policies, approvals, sampled change records, control outputs.
3. **Incident/forensic evidence:** reconstructs events, investigates, and may support legal proceedings: raw logs, disk/memory images, timelines, handler logs, chain of custody.

These groups **overlap yet are not fully interchangeable**. A dashboard screenshot may serve an operational report yet fail preservation and handler-tracking requirements of a forensic investigation. When evidence may enter legal or incident investigations, follow applicable forensic and legal workflows rather than assuming one generic checklist suffices for every scenario.

## 3. From security objectives to claims needing proof

An evidence standard only matters when you know **what it is meant to prove**.

A well-formed claim contains:

- **Subject:** system, tenant, account group, release, vendor, or process.
- **Requirement:** security property or behavior the control must uphold.
- **Scope:** assets, environments, access paths, and data types examined.
- **Timeframe:** state at a point in time or effectiveness across a period.
- **Criteria:** pass conditions and exception handling.
- **Assumptions and limitations:** what went unobserved, untested, or validly excluded.

**Overly broad claim:** "The system has strong security and all accounts are safe."

**Verifiable claim:** "Within the defined internal assessment period, all human accounts holding production admin privileges in the approved inventory were reconciled against the MFA policy, verified to have owners, and critical login paths were tested against approved criteria; exceptions are documented separately."

### 3.1. Claim–Argument–Evidence (CAE) chain

**Claim:** Production IAM policy changes are governed and monitored per internal criteria.

**Argument:** All in-scope changes carry identified owners and approval sources, flowing through controlled deployment paths; monitoring detects out-of-process changes; checks reconcile production state against change history.

**Evidence:** IAM policy inventory, pull requests/change records, approvals, pipeline outputs, cloud audit events, drift detection results, live configuration exports, deviation remediation tickets.

**Limitation:** If a break-glass account permits direct edits outside logging or monitoring coverage, one cannot claim all production changes are covered.

### 3.2. Traceability is a core requirement

~~~mermaid
flowchart TD
    A["Assets and security objectives"] --> B["Risk scenarios / requirements"]
    B --> C["Security controls and pass criteria"]
    C --> D["Evidence standard and test methods"]
    D --> E["Source data, tests, logs, records"]
    E --> F["Quality assessment and conclusion"]
    F --> G{"Sufficient evidence and control passes?"}
    G -->|"Yes"| H["Scoped and period-bound assurance claim"]
    G -->|"No or unclear"| I["Finding / evidence gap / remediation"]
    I --> D
    H --> J["Residual risk and decision"]
    J --> K["Change monitoring and next review"]
    K --> B
~~~

One evidence artifact may support multiple requirements, yet **each relationship must be substantiated**. Conversely, a critical requirement often requires complementary evidence: policy shows intent, configs show applied state, tests show execution behavior, and history shows effectiveness across the period.

## 4. Eight evidence quality criteria

### 4.1. Relevance – matches what must be proven

Evidence must connect directly to the **objective and control** in question.

For example, a dependency scan report supports assessing library vulnerabilities, yet does not prove an API enforces class-level authorization. A policy stating "permissions must be checked" does not prove the system actually denies cross-class access.

**Question:** Which exact claim does this evidence directly support? If we remove this evidence, which part of the argument loses support?

### 4.2. Scope/completeness – full scope and sufficiency

Know the **entire population** needing inspection versus what was collected:

- Which environments: production, staging, multi-region?
- Which accounts: human, workload, emergency, third-party?
- Which paths: web, mobile, API, background jobs, batch, admin?
- Which period: point-in-time snapshot or across three months?
- Which exclusions exist and why? Are any assets missing from inventory?

For example, exporting 100 admin accounts from one IAM system is incomplete if admin rights also exist in another cloud account or via local accounts absent from the export source.

### 4.3. Provenance – traceable origin

Evidence must reveal who or what mechanism generated it, from where, via what operation, and when.

A test report should record **test suite/version, build or commit, environment, execution time, dataset, actor, and outcome**. A config export needs system name, account/project, export timestamp, and API/query scope. A ticket needs ID, modifier, status, and approval history.

A file named `final_security_report.pdf` lacking origin, timestamp, and version provides weak assurance.

### 4.4. Integrity – intact and protected against unauthorized modification

Prevent evidence from being edited, swapped, deleted, or mixed inaccurately:

- Segregate creators, assessors, and evidence-repository admins where feasible.
- Retain audit trails of create/modify/read/delete actions on sensitive evidence.
- Use versioned storage and risk-aligned retention/immutability.
- Record digests, signatures, and timestamps from trusted sources where needed.
- Cross-check against authoritative source systems during assessment.

**Note:** A hash verifies whether a copy changed relative to a **previously recorded trusted hash**. It **does not by itself prove** the original content was accurate or generated by the claimed source. Digital signatures and trusted timestamps strengthen origin verification, yet still require key and source governance.

### 4.5. Freshness/timeliness – still valid at conclusion time

Evidence must match the **timeline, assessment period, and rate of change** of the control.

Examples:

- Policies may undergo periodic review cycles.
- Cloud configs can shift on every deployment, requiring current state or matching history.
- IAM rights fluctuate as staff change roles, requiring period-based grant/revoke checks.
- Restore tests hold validity for the tested system, data type, version, and recovery conditions.
- Pentest or vendor assessment reports may no longer cover new features.

Never apply one rigid rule like "all evidence expires in 30 days" across all controls. **Acceptable validity windows must be designed around risk, volatility, and verification goals.**

### 4.6. Accuracy/reliability – trustworthy and accurate

Data sources can be incomplete, wrong, misconfigured, or produce false results. Check:

- Are logging agents still running without dropping events?
- Are system clocks synchronized adequately?
- Does the scanner cover all assets with proper scan permissions?
- Does the dashboard use the same definitions and population as the risk register?
- Did export scripts apply filters that silently omit accounts or policies?
- Were tool versions and test configs recorded?

A dashboard showing "0 alerts" might be good news, or it might mean the rule was disabled. **No observations** does not equal **no events**.

### 4.7. Sufficiency/representativeness – strong enough to conclude

"Sufficient" depends on the claim and risk. Evidence convincing for **control design** may be insufficient for **full-quarter operation**. Sampling 5 clean tickets does not prove every production change was approved.

Standards must specify:

- Whether the claim requires inspecting the **entire population** or permits **sampling**.
- Sampling rationale: risk, scenarios, timeframe, asset groups, change types.
- How to handle sample exceptions, missing data, failures, and emergencies.
- How far conclusions can generalize from sample results.
- When deeper inspection or an "insufficient data" conclusion is required.

### 4.8. Independence/repeatability – independently verifiable and repeatable

Evidence carries higher value when another assessor can inspect the source, re-run tests (safely), or verify logic without trusting a single party's word.

That does not mean external auditors must produce every artifact. **Self-assessment** remains useful with proper metadata and controls. Yet a control developer independently certifying their own control presents a conflict-of-interest risk. Independence must match purpose and be transparently disclosed.

## 5. Levels of proof: design, implementation, operation

One major mistake is using evidence from one tier to infer conclusions at another tier.

| Assessment tier | Question | Example evidence | What cannot be inferred |
|---|---|---|---|
| **Design effectiveness** | Is the control designed to address the exact risks and failure scenarios? | Threat models, architectures, security requirements, design reviews | Does not prove the control is implemented |
| **Implementation effectiveness** | Does the control exist and apply properly in the target state/environment? | Config exports, runtime policies, deployed code/builds, behavioral tests | Does not prove consistent operation across the whole period |
| **Operating effectiveness** | Did the control actually operate per criteria over time and events? | Change history, transaction samples, logs, periodic tests, alerts/tickets, incidents/retests | Does not prove out-of-scope assets/paths |

**Change control example:** having a policy "every change requires approval" is design evidence. An enabled pipeline approval gate is implementation evidence. Production changes during the period having valid approvals, managed emergencies, and detected/remediated bypasses is operating evidence.

**Backup example:** having backup docs and successful jobs does not prove data recovers accurately within RPO/RTO. You need restore test evidence with suitable data, timings, integrity checks, and test condition limits.

## 6. Evidence categories and use cases

| Evidence category | Examples | Supports claims about | Limitations |
|---|---|---|---|
| **Normative/policy** | Policies, standards, technical requirements | Organization defined rules and approved objectives | Does not prove execution |
| **Design** | Threat models, DFDs, architecture decisions, reviews | Controls address identified risks by design | Can go stale after changes |
| **Configuration** | IAM/network policy exports, SSO settings, storage ACLs | Controls were configured at collection time | May miss bypass paths or historical state |
| **Execution/test** | Unit/integration/negative tests, restore drills, CI outputs | Behavior under specific test conditions | Does not automatically represent production or all scenarios |
| **Transaction/process record** | Access tickets, approvals, change records | Process was followed for specific cases | Insufficient samples may miss exceptions |
| **Telemetry/log** | Cloud audits, app logs, SIEM events, alerts/tickets | Observed behavior, changes, detection, and response | Logs may drop or lack integrity verification |
| **Independent assessment** | Audits, pentests, scoped certifications | Independent opinion or results within tested scope | Does not automatically cover new services/periods |
| **Interview/attestation** | Owner confirmations, questionnaire answers | Process understanding, commitments, and check targets | Prone to memory/bias; weak proof of runtime effectiveness |
| **Remediation/retest** | Fix PRs, deploy records, post-fix tests | Proves deviation discovery and confirmed resolution | "Done" ticket does not prove retesting |
| **Incident/forensic** | Timelines, raw logs, chain-of-custody records | Investigating real events and impact | Needs specialized preservation; may contain restricted data |

Never rank evidence types rigidly. A misconfigured test result can be less reliable than a source-verified IAM export; a strong audit report excluding the active service can be less relevant than an appropriate production check.

## 7. Designing mandatory metadata standards

### 7.1. Why metadata determines auditability

When an assessor opens a file months later, they must know **what it is evidence of**, rather than guessing from filenames. A complete evidence record can include:

1. Unique **Evidence ID**, title, version, and status.
2. Supported **Claim/requirement/control/test IDs**.
3. **Data source**: system, account/project, API, query, tool, original storage location.
4. **Scope**: application, environment, region, tenant, asset group, user population.
5. **Time**: event occurrence, covered period, extraction time, timezone.
6. **Producer/owner/reviewer** and roles.
7. **Method**: script/query, version, parameters, test conditions, sampling method.
8. **Results**: data, expected/actual, pass/fail, exceptions, and limitations.
9. **Integrity**: versioning/digest/signature mechanisms if used, verification location.
10. **Data classification and access permissions**.
11. **Retention/disposal** per policy and applicable obligations.
12. **Links** to findings, risks, remediation, retests, or approved decisions.

Not every artifact requires dozens of manually typed fields. **Automate metadata collection from source systems** and tailor required fields by evidence type, risk, and purpose.

### 7.2. Example evidence record in YAML

This is an **illustrative organizational schema**, not a mandatory ISO, NIST, or SOC structure.

~~~yaml
evidence_id: EVD-IAM-ADMIN-2026Q4-01
title: "Production MFA and admin privilege check"
claim_id: CLAIM-IAM-01
requirement_ids: ["REQ-IAM-01", "REQ-IAM-02"]
control_ids: ["CTRL-IAM-MFA", "CTRL-IAM-REVIEW"]
evidence_type: "configuration-and-test"
scope:
  service: "Learning Platform"
  environments: ["production"]
  identity_sources: ["corporate-idp", "cloud-iam"]
  account_population: "Privileged human accounts in approved inventory"
  exclusions: ["Workload identities assessed separately"]
period:
  start: "2026-10-01T00:00:00+07:00"
  end: "2026-10-31T23:59:59+07:00"
collected_at: "2026-11-02T10:00:00+07:00"
source:
  system: "Identity provider and cloud IAM"
  extraction_method: "Approved read-only export and controlled auth tests"
  procedure_version: "EVD-IAM-PROCEDURE-v3"
  source_reference: "restricted-evidence-repository-reference"
producer_role: "IAM Operations"
reviewer_role: "Security Assurance"
expected:
  - "Privileged accounts are correctly identified and reviewed"
  - "Required authentication controls are enforced in scope"
  - "Exceptions are documented with decision authority"
observations:
  - "Actual results to be populated after inspection"
limitations:
  - "Does not by itself prove service accounts use MFA"
integrity:
  method: "Repository versioning and controlled access"
classification: "Internal-Restricted"
retention: "Per current policy and obligations"
assessment_status: "Pending review"
~~~

**Note:** This template uses a hypothetical period and publishes no test outcomes. If evidence records only configuration on Nov 2, one cannot infer MFA was enforced **throughout October**. Concluding across the whole period requires historical logs, transaction samples, or suitable supplementary checks.

### 7.3. Multiple timestamps in evidence data

A record should distinguish:

- **Event time:** when the event occurred.
- **Collection/extraction time:** when the system extracted the copy.
- **Assessment time:** when the reviewer evaluated it.
- **Validity/coverage period:** timeframe over which the evidence supports the claim.
- **Control/version time:** which config/build version is under verification.

For instance, a log export at 10:00 on Nov 2 may hold October events; extraction time does not mean all events occurred on Nov 2. Timezones and clock synchronization matter when reconciling incidents, CI/CD, and IAM changes.

## 8. Establishing an evidence catalog and traceability matrix

### 8.1. What is an evidence catalog?

An **evidence catalog** lists which evidence each control requires, who produces it, which source system provides it, how it is assessed, collection frequency, and storage location. It makes verification repeatable and avoids starting every audit with manual file requests.

| Control ID | Claim to prove | Illustrative required evidence | Owner | Frequency/trigger |
|---|---|---|---|---|
| IAM-01 | Admin rights granted and revoked per policy | Population export, approval/revoke records, access reviews, negative tests | IAM/Platform | Periodic and on major changes |
| SDLC-01 | Production releases pass mandatory checks | Build attestations, pipeline logs, approvals, deploy mappings | Engineering/DevOps | Every in-scope release |
| NET-01 | Admin endpoints non-public outside allowed scope | Runtime network policy, discovery, negative access tests | Platform | On policy changes and risk schedule |
| APP-01 | Users cannot access out-of-scope data | Authorization tests, API inventory, deploy proof, relevant logs | Backend/QA | Every security change or relevant release |
| LOG-01 | Critical events collected and detected | Log health, synthetic events, rule outputs, routing tickets | SecOps | Periodic and on telemetry changes |
| DR-01 | Critical data recovers per targets | Backup coverage, restore tests, integrity checks, RPO/RTO | Operations/DBA | By criticality and data changes |
| VND-01 | Critical vendors meet selected requirements | Scoped reports, shared responsibility, gap/action records | Vendor owner/GRC | Onboarding, reviews, and vendor changes |

**Frequencies above describe principles**, not a mandate for every organization to collect on the same cadence. Operational standards must set risk-based concrete cadences.

### 8.2. Distinguishing artifacts from evidence records

An artifact is the **raw data or copy**: IAM JSON file, JUnit report, ticket, audit log. An evidence record provides **context** linking the artifact to claims, sources, scope, time, methods, and assessments.

Multiple artifacts can form one record for a claim. One artifact can be referenced by multiple records, yet should never be arbitrarily copied and edited in ways that sever source provenance.

### 8.3. Every requirement needs a transparent assessment

Example mapping:

| Requirement | Control | Test | Evidence | How to conclude |
|---|---|---|---|---|
| Admins log in only via protected paths | MFA + SSO policy | Test valid methods and in-scope bypass paths | Configs, population, tests, logs | Pass if coverage suffices and no out-of-policy exceptions exist |
| No cross-class access | Object-level authorization | Negative integration tests across APIs and exports | Test reports, job traces, deploy mappings | Fail if data returns or files generate outside permissions |
| Sensitive changes hold approvals | Change management | Review all changes or planned samples | Change/deploy records and logs | Conclude within valid sample/period scope; log exceptions |
| Data recovers to targets | Backup + restore runbook | Restore drills, integrity checks, and timings | Restore reports, reconciled data | Pass for tested scenario and approved thresholds |

Never infer "control passed" solely because an **artifact exists**. You need **expected results**, **actual observations**, a method, and an accountable assessor.

## 9. Evidence collection and preservation workflow

### 9.1. End-to-end evidence workflow

~~~mermaid
flowchart LR
    A["Claim, control, and criteria"] --> B["Select population, source, and method"]
    B --> C["Collect / test"]
    C --> D["Attach metadata and protect evidence"]
    D --> E["Quality checks"]
    E --> F["Reviewer assessment"]
    F --> G{"Pass, fail, or missing?"}
    G -->|"Pass"| H["Record conclusion and report limitations"]
    G -->|"Fail"| I["Finding, remediation, retest"]
    G -->|"Missing"| J["Evidence request / narrow claim"]
    I --> C
    J --> B
    H --> K["Retention and reassessment on changes"]
~~~

**Step 1 — Plan:** define requirement, risk tier, claim, scope, period, evidence types, producer/assessor, and stopping criteria.

**Step 2 — Collect from trusted sources:** prefer official APIs/records and least-privilege read mechanisms; document tools, queries, and versions.

**Step 3 — Initial technical checks:** ensure files are non-empty where data is expected, valid format, matching scope/timestamps, free of unintended filters or mixed environments.

**Step 4 — Attach metadata and protect:** ID, owner, source, date, version, classification, proof links, access controls, and tamper resistance.

**Step 5 — Quality review:** reconcile with sources, completeness, exceptions, sampling method, repeatability, and unknowns.

**Step 6 — Evaluate claim:** judge against criteria, not merely an "OK" note in a ticket.

**Step 7 — Handle findings/gaps:** if failing or missing, assign owner, plan, retest, and review date. Separate real control failure from inconclusive evidence.

**Step 8 — Controlled storage and reassessment:** retain as needed and dispose per policy; reassess when controls, assets, or obligations change.

### 9.2. Naming conventions and data organization

A naming convention may encode control ID, environment, artifact type, and timestamp, e.g.:

~~~text
EVD-IAM-01_prod_privileged-population_2026-11-02.json
EVD-IAM-01_prod_mfa-negative-test_build-1428.txt
EVD-SDLC-01_prod_deploy-approval_release-1428.json
EVD-DR-01_prod_restore-drill_scenario-A_2026-11-03.pdf
~~~

Filenames only assist lookup; they **never replace metadata** on source and integrity. Avoid putting real emails, sensitive IDs, or tokens in filenames. Mature repositories may use internal IDs linked to objects/versions to minimize duplication.

### 9.3. Securing and restricting access to evidence itself

Evidence can contain tokens, PII, network diagrams, admin accounts, endpoints, investigation logs, and secret configs. Standards must:

- Classify evidence and restrict viewers by purpose.
- Never store full secrets/tokens when confirming management suffices.
- Mask or pseudonymize data in shared copies while preserving authorized source cross-checks.
- Isolate evidence repositories from public or overly broad shared spaces.
- Control edit/delete rights; log access history and review permissions.
- Define secure channels for sending to auditors/vendors and limit copy proliferation.
- Enforce retention, legal holds where applicable, and compliant disposal.

**Never trade away security to generate assurance.** A test dumping full real student records into an assessor's shared drive creates new risk; choose minimal evidence, synthetic data, aggregates, or protected samples.

## 10. Integrity, chain of custody, and verifiability

### 10.1. Verifying evidence has not been altered

Techniques chosen by risk:

- **Versioned repository/object storage:** preserves history, identifying who changed what and before/after states.
- **Access controls and audit trails:** restricts edits and records critical events.
- **Cryptographic digests:** compares stored/transmitted copies against previously captured and protected digests.
- **Digital signatures:** verifies signing keys and signed data under trusted key governance.
- **Trusted timestamps:** helps prove record timing under defined conditions.
- **Immutable/WORM retention where fitting:** prevents deletion/modification during mandatory periods, paired with legal-hold support if applicable.

Not every screenshot needs a digital signature, yet evidence tied to severe findings, privileged access, or incident investigations may require stronger preservation.

### 10.2. Example digest verification workflow

A record might state:

~~~yaml
artifact_id: EVD-LOG-INCIDENT-017
source_system: "Production audit logging"
collection_time: "2026-11-28T09:30:00+07:00"
original_reference: "restricted-log-export-reference"
digest_algorithm: "SHA-256"
digest_value: "Real value computed and stored by collection system"
digest_record_storage: "Protected metadata store"
access_classification: "Restricted"
custody_events:
  - role: "Incident responder"
    action: "Collected and registered artifact"
  - role: "Assurance reviewer"
    action: "Verified artifact and reviewed scope"
~~~

The digest value here is a **placeholder**, not a valid SHA-256 of any artifact. Real workflows must compute digests from actual bytes, protect digests via trusted paths, and verify upon retrieval. Never write arbitrary strings and claim integrity is verified.

### 10.3. Chain of custody vs. version history

**Chain of custody** documents collection, custody, transfer, access, and handling of evidence: who held control, when, what they did, and by what mechanism. Version history is helpful yet **not always enough** for forensic investigations or legal proceedings.

For incident evidence, follow dedicated procedures for preserving originals, logging investigative actions, avoiding unnecessary alterations, restricting access, and meeting legal requirements. Never assume recording one digest satisfies all forensic conditions.

## 11. Freshness: how long is evidence valid?

### 11.1. Classification by volatility and objective

| Control category | Typical volatility | Evidence points to watch |
|---|---|---|
| Policies/standards | Changes on governance cycles | Approved editions and review trails |
| IAM/privileged access | Changes with staff, services, rights, and sessions | Population/historical changes, reviews, negative tests |
| Cloud/network configs | Changes with deploys or operations | IaC diffs, runtime exports, drift/change records |
| Secure CI/CD | Changes every build/release and pipeline config | Build/test/approval outputs bound to exact artifacts |
| Application authorization | Changes with versions and business rules | Build-linked tests, code/config mappings, deploy evidence |
| Vulnerability management | Changes with new flaws or asset updates | Inventories, scan timestamps, triage, retests |
| Logging and alerts | Changes with agents, schemas, rules, and routing | Health monitoring, synthetic tests, handling history |
| Backup/recovery | Changes with data, architecture, keys, and targets | Restore tests, coverage, integrity, RPO/RTO |
| Vendor assurance | Changes with services, reports, subprocessors, and contracts | Scoped reports, delta reviews, incident/change notices |

Standards must define **acceptance windows** based on risk and claim period—e.g., configuration snapshots for a specific date versus record sets proving quarterly operation. "Recent" is contextual, not a rule that every control must be re-captured daily.

### 11.2. Events invalidating prior evidence

- Adding endpoints, IAM roles, admin groups, or production environments.
- Changing identity providers, network gateways, storage, pipelines, or policies.
- Incidents or findings showing a control failed to work as assumed.
- Vendors changing service scope, subprocessors, or audit reports.
- New tests uncovering an uncovered bypass path.
- Log pipelines dropping data or changing metric definitions.
- Expired exceptions, shifted risk appetite, or updated compliance obligations.

When a trigger fires, you do not always discard all old evidence: **identify affected claims and controls**, add assessments for the changed scope, and update conclusions.

## 12. Evidence sampling and conclusion limits

### 12.1. Why sampling needs methodology

With thousands of change tickets or accounts, inspecting every record manually is costly. Automation can scan large populations, or planned sampling can be used. However, **samples must fit the assurance objective**.

Example: an organization has 400 production changes in a period—25 emergency, 75 security-relevant, and 300 routine changes (assuming mutually exclusive groups in this example). Picking 10 routine changes chosen by the team does not represent emergency changes or bypass paths.

An illustrative sampling design:

1. Establish the **population** from authoritative sources, reconciling deployment logs to catch off-ticket changes.
2. Assess **risk tiers and strata**: emergency, privileged access, network, database, routine.
3. Define sampling strategy: 100% of high-risk groups where fitting, or justified stratified/random sampling.
4. Record criteria, timeframe, record counts, sources, and unreachable items.
5. Check expected/actual results, log deviations, and expand review when errors surface.
6. Conclude strictly within the scope and **generalization bounds supported by the method**.

### 12.2. Risk-based sampling vs. statistical sampling

| Type | Strengths | Limitations |
|---|---|---|
| **Judgmental/risk-based sampling** | Targets exceptions, critical assets, and failure-prone paths | Does not provide statistical basis to extrapolate error rates across the whole population |
| **Random/statistical sampling** | Can support certain population inferences if statistical design and assumptions hold | Requires defined population, method, confidence level, deviation rules; may miss rare critical events |
| **100% automated inspection** | Valuable for machine-checkable rules/configs and records | Checks only what scripts/rules detect; tools can err or lack coverage |
| **Hybrid** | Combines automated breadth with deep testing of critical scenarios | Requires governing multiple sources and ensuring consistency |

No "10%" or "25 records" rule automatically fits every program. External audits may apply their own sampling methods. Internal standards should state when sampling is allowed, who approves it, expansion rules on failures, and conclusion limits.

### 12.3. Handling sample exceptions

If 2 of 20 sampled tickets lack approval, do not conclude "90% effective" and mark pass when criteria mandate every sensitive change be approved. You must:

- Check whether missing tickets are genuine deviations, approvals recorded elsewhere, or valid exceptions.
- Assess severity, bypass paths, and root cause.
- Decide whether to expand the sample or inspect the full relevant population.
- Log findings/risks and require remediation/retesting.
- Report accurately against control criteria rather than hiding deviations behind averages.

## 13. Evidence for security testing and CI/CD

### 13.1. Evidence of a quality test

A test report supporting assurance should include:

- **Test ID** and verified requirement/control/abuse case.
- **Objective and preconditions**: users, permissions, objects, test data.
- **Environment and build**: commit, artifact version/digest, relevant configs.
- **Method**: tool, script/test version, parameters, and data cases.
- **Expected result** vs. **actual result**, not just pass/fail.
- **Side effects**: DB, queue, file, external API, logs, post-test state.
- **Timestamp and performer**, source data, and links to logs or reports.
- **Exceptions/limitations**: uncovered cases, infra errors, skipped tests.
- **Review** and criterion-based conclusion.

### 13.2. Example: cross-class access test

**Requirement:** an instructor for class 42 must not export class 43 data without corresponding permission.

**Test:** authenticate actor A with class 42 permission, invoke export path for class 43 in a controlled environment. Expected: denied, no export job/file containing class 43 data created, appropriate audit event emitted.

**Evidence:** integration test result with role/class fixtures, response and side-effect assertions, job trace, runtime permissions, build/deploy mapping, and execution time.

Note: an HTTP 403 **is insufficient** if an async worker still runs the job or writes a file to an uncontrolled download URL. For production claims, staging tests require proof of **relevant parity** and that production runs the exact tested build; otherwise, state the limitation.

### 13.3. Automatable CI/CD evidence

A pipeline might emit:

~~~yaml
evidence_id: EVD-RELEASE-1428
service: "learning-api"
release: "1428"
commit_reference: "commit-identifier-from-source-control"
artifact_reference: "approved-artifact-id"
environment: "production"
tests:
  - requirement: "Authorization regression"
    suite: "authz-negative-tests"
    result: "pass"
  - requirement: "Dependency policy"
    suite: "dependency-check"
    result: "pass-with-reviewed-exceptions"
change_approval: "approved-change-record-id"
deployment_record: "runtime-deployment-reference"
observed_at: "2026-11-28T08:45:00+07:00"
limitations:
  - "Excludes permissions in third-party reporting system"
assessment: "Requires reviewer verification of provenance and exceptions"
~~~

This template **is not a real deploy log**. In real systems, verify the pipeline cannot be bypassed, tests were not skipped, the artifact carries the exact version, and production genuinely runs that artifact. A script-written `"pass"` field lacking provenance holds low assurance value.

### 13.4. Catching broken evidence automation

Automation reduces manual work yet can fabricate "clean evidence" when:

- Expired collection API tokens produce empty exports while jobs exit 0.
- Query filters fetch only tagged resources, missing untagged assets.
- Tools run against staging instead of production.
- Dashboards compute ratios over incomplete asset inventories.
- Skipped pipeline tests still report green.
- Wrong timestamps or timezones pull out-of-period records.
- Multi-tenant aggregation conceals failures in a critical tenant.

Test the **evidence collection pipeline itself** via schema checks, record counts, empty-data checks, cross-source population reconciliation, tool health, and periodic reviews.

## 14. Evidence for IAM, cloud, and operations

### 14.1. Identity and privileged access

Proving MFA and admin controls requires at least three layers:

1. **Define population:** all in-scope identities and admin access mechanisms, including special accounts where applicable.
2. **Verify runtime controls:** IdP/MFA/conditional access, actual roles and authorization policies, bypass or emergency access paths.
3. **Inspect activity in period:** grant/permission/revocation history, access reviews, auth tests, event logs, and exceptions.

A statement like "100% accounts have MFA" must specify the **denominator**, inventory source, excluded groups, MFA enforcement methods, and tested login paths.

### 14.2. Cloud/network configuration

A network policy snapshot supports a point-in-time state claim. Proving "all production network changes were reviewed during the period" requires **change history, approvals, drift detection, and out-of-IaC edit checks**.

For instance, do not read only the IaC repository while ignoring manual console edits. Evidence standards should require reconciling **desired state** with **observed runtime state**.

### 14.3. Logging and detection

To assess detection, combine:

- Log source inventory and ingestion status.
- Retention policies and read/edit/delete permissions.
- Safe synthetic events confirming end-to-end pipeline delivery.
- Alert rules, routing, tickets, and response times.
- Checks for expected events that are suspiciously absent.
- Change history when agents or log schemas change.

Counting alerts alone is insufficient: zero alerts could mean quiet operations or broken sensors. Evidence standards must assess **the health of the evidence system itself**.

### 14.4. Backup and recovery

A complete claim defines **which data**, **recovery point**, **target time**, **scenario**, and **integrity level**. Evidence:

- Backup scope and copy protection configs.
- Job logs and failure alerts.
- Restore test results on representative data.
- Measured recovery time, recoverable data, and reconciliation checks.
- Accessibility of decryption keys, permissions, and required dependencies.
- Untested scenarios such as multi-region outages or identity-provider loss.

**RPO** is the maximum tolerable data-loss interval; **RTO** is the target time to restore the service/function. Record organization-approved targets rather than substituting vendor marketing claims for system-specific goals.

## 15. Audit, standard, and vendor evidence

### 15.1. Reading report scope accurately

Third-party audit reports, certifications, or assessments save verification effort, yet you must check:

- Which organization, product, service, and locations are covered.
- Which controls or criteria were evaluated and whether **your integration paths** are included.
- Assessment dates or period, opinion type, exceptions, and excluded systems.
- Remaining buyer-side responsibilities.
- Which subprocessors/subservices sit outside scope.
- Whether open remediation/findings affect your claim.

For example, ISO/IEC 27001 certification supports statements about an information security management system **within certification scope**; it does not automatically prove every app endpoint satisfies all security requirements. SOC 2 reports must be read by criteria, report type, scope, period, and complementary user entity controls. Never treat any "compliant" badge as absolute proof a product is vulnerability-free.

### 15.2. Customer-side responsibilities

A SaaS vendor may provide robust infrastructure and controls, while the customer organization remains accountable for:

- Tenant configuration and enabling appropriate authentication mechanisms.
- Provisioning users, roles, privileges, and service accounts.
- OAuth scopes, API keys, and data flows sent into the service.
- Data classification, purpose limits, and obligation-aligned retention.
- Monitoring account and integration activity.
- Offboarding, access revocation, and data deletion plans.

Evidence standards need **shared responsibility mapping** so strong vendor records never mask failing customer-side controls.

## 16. Assessment conclusions: pass, fail, insufficient, or N/A?

### 16.1. Conclusion rules must be written beforehand

An internal status model may use:

| Status | Condition | Action |
|---|---|---|
| **Pass / Supported** | Sufficient-quality evidence shows control meets criteria within scope/period | Record claim, method, limitations; maintain monitoring |
| **Fail / Unsupported** | Verified deviation from criteria | Open finding, assess impact, remediate, and retest |
| **Insufficient evidence** | No reliable basis to confirm full pass or fail | Request more data, expand tests, or narrow claim |
| **Not applicable** | Requirement irrelevant to scope with valid rationale and appropriate approval | Record basis; revisit when scope changes |
| **Valid exception** | Variance from internal policy conditionally permitted by proper authority | Track separately; never flip fail to pass |

These statuses are **illustrative conventions**, not automatically identical to rules of every external audit or certification program.

### 16.2. Distinguishing evidence gaps from control failures

If an IAM export fails because an API token expired, one cannot infer the **IAM control failed**, nor conclude the **control passed**. It is an evidence gap to resolve.

If a negative test shows an unauthorized user downloads data, that is a **control failure** within test scope, requiring a finding and impact review.

If staging tests pass yet production deployment parity is unknown, report **"passed in test environment; insufficient evidence for production,"** rather than saying "production is secure."

### 16.3. Conclusions must state confidence and bounds

An assessor might present:

> **Claim:** Inventoried production student-data export paths enforce object-level authorization.
>
> **Result:** Negative tests on the evaluated release denied unauthorized access; insufficient evidence exists for a legacy batch export excluded from the test suite.
>
> **Limitations:** No conclusion is made regarding that batch export or the period prior to logging activation.
>
> **Action:** Assign owner to verify batch flow, add tests, and update assessment before accepting the full-scope claim.

Transparency about limitations signals trustworthy assurance, not assessor weakness.

## 17. Common mistakes

**"Having files in a folder means passing evidence exists."** No. Artifacts must support a claim and meet criteria on scope, source, period, integrity, and content.

**"Having a policy means the control operates."** Policies state intent; implementation and operating-effectiveness checks are still required.

**"One screenshot suffices for every audit period."** Screenshots capture a single instant and rarely prove history or exceptions.

**"A report saying PASS must be accurate."** Check whether tests were skipped, tools matched scope, sources were trustworthy, and pass criteria fit.

**"No alerts proves no attacks occurred."** Logging may be missing or detection rules broken; check coverage and health.

**"Hashes prove source data is accurate."** Hashes check integrity against a trusted baseline value, not source accuracy or claims.

**"Independent audit means no need to check scope."** Independent opinions have defined scope, period, criteria, and exclusions—never automatically covering every service.

**"Sample passed means 100% of population passed."** Sampling needs methodology and generalization limits; high-risk groups may require full inspection.

**"Missing evidence means the system failed."** Missing evidence and control failure differ; neither may be marked passed.

**"Don't list limitations—it makes reports look bad."** Omitting limits leads to flawed risk decisions.

**"Collect once, reuse forever."** After changes to permissions, code, cloud, data, or vendors, evidence may lose validity for prior claims.

**"Collecting more evidence is always safer."** Over-collection risks exposing secrets/PII and increases protection overhead. Collect **sufficient, fit-for-purpose** data governed by classification and retention.

## 18. End-to-end scenario: proving MFA for production admins

### 18.1. Context

An online learning platform runs Java apps in the cloud. The CISO requests a report: "All human accounts with production admin rights were MFA-protected with valid owners last quarter." Platform submits an IdP UI screenshot showing **MFA enabled**.

Why is the screenshot insufficient?

- It may reflect only one identity provider, missing cloud IAM and local accounts.
- It does not reveal which accounts hold actual admin rights, including temporary role assumptions.
- Non-IdP login paths or emergency access were not checked.
- It does not prove MFA applied across the **entire quarter**—it could have been turned on yesterday.
- Approvals or timely revocations of rights are unconfirmed.
- Telemetry/logs during privileged usage may be unverified.

### 18.2. Building an evidence plan

| Code | Claim component | Check/reconciliation | Evidence |
|---|---|---|---|
| E1 | Complete population | Reconcile IdP, cloud IAM, app admins, and relevant HR lists | Unified inventory, queries, and mappings |
| E2 | Every account has owner and justification | Reconcile approvals, roles, and current privileges | Access reviews, tickets, owner mappings |
| E3 | MFA protects in-scope login paths | Inspect configs and test controlled login methods | MFA policy exports, negative tests |
| E4 | No unmanaged bypass paths | Analyze break-glass, local admins, APIs, and service identities within scope | Exception register, tests, monitoring |
| E5 | Operated accurately during period | Check grant/revoke history, policy changes, and audit logs | IAM changes, policy history, samples |
| E6 | Deviations resolved | Trace findings, owners, fixes, and retests | Tickets, changes, new test results |

**Control owner:** IAM/Platform. **Evidence producers:** systems and teams owning IAM, logs, and changes. **Reviewer:** security assurance team or assigned assessor. **Risk owner:** person holding authority over admin access risk for the service.

### 18.3. Three possible outcomes

**Case A:** Entire population and in-scope paths checked, sufficient evidence, zero non-compliant cases. Conclude pass within scope/period, noting assumptions and review cadence.

**Case B:** Two admin accounts can log in bypassing required authentication conditions. This is an in-scope **control failure**, requiring risk assessment, restriction/revocation, and retesting. Never mask critical flaws with majority pass counts.

**Case C:** Local admin count in an old environment cannot be determined. Cannot conclude for full scope. Expand inventory/testing, record **insufficient evidence**, and prioritize checks given blind spots.

### 18.4. Sample conclusion report to CISO

~~~text
Claim ID: CLAIM-IAM-ADMIN-01
Scope: Human privileged access to production systems in approved inventory
Period: Internal assessment quarter
Evidence: Identity exports, access review, login tests, audit history
Method: Population reconciliation + targeted negative tests + change review
Result: [Pass / Fail / Insufficient evidence — assessed after review]
Known exclusions: Workload identities (separate assessment)
Limitations: Any legacy/local paths not yet verified must be listed
Findings: IDs, owner, impact, target date, retest result
Risk decision: Made by authorized risk owner, not inferred from test count
Next review: According to changes and risk-based evidence standard
~~~

The template leaves the result blank rather than pre-filling "Pass." Only after evidence is collected and reviewed is a concrete conclusion entered.

## 19. Extended scenario: evidence for finding remediation

A penetration test confirms the backend lets an instructor read another class's profile. Backend opens a fix PR for authorization logic and marks the ticket "Done."

To conclude the finding is remediated, the evidence standard should require:

1. **Original finding:** ID, endpoint, actor, data, failure condition, expected/actual, impact.
2. **Root cause and fix scope:** missing object-level authorization; similar routes checked.
3. **Change evidence:** code review, commit, build, artifact/deployment record.
4. **Negative retest:** class A actor requesting class B data is denied; check side effects in queues, storage, and caches.
5. **Positive test:** authorized actor still accesses valid data without breaking business flows.
6. **Runtime verification:** proof the fixed build runs in the concluded environment.
7. **Monitoring:** logs and alerts, where relevant, operate within scope.
8. **Reviewer and test date:** verifier, conditions, evidence links, and limitations.

If the fix passes only in test without production deployment, the finding sits in **awaiting production verification** per internal workflow. If a batch path remains untested, state it as an open question or separate finding.

~~~mermaid
flowchart LR
    A["Finding with failure evidence"] --> B["Fix / commit"]
    B --> C["Build + security regression tests"]
    C --> D["Deploy to target environment"]
    D --> E["Retest and check side effects"]
    E --> F{"Passes criteria?"}
    F -->|"Yes"| G["Reviewer concludes, updates risk"]
    F -->|"No / missing evidence"| H["Reopen or add checks"]
    H --> B
~~~

An approved risk acceptance can help govern risk while awaiting remediation, yet **does not turn a failing negative test into a passing result** or waive mandatory audit criteria.

## 20. Governing an evidence standard program

### 20.1. Illustrative RACI

| Activity | CISO/GRC | Control owner | Evidence producer | Assessor/reviewer | Risk owner |
|---|---|---|---|---|---|
| Establish evidence standard | A/R | C | C | C | I |
| Define criteria for specific control | A or C per delegation | R | C | C | I |
| Collect from sources and attach metadata | I | A | R | C | I |
| Review evidence quality | C | C | C | A/R | I |
| Handle control failure | C | A/R | R support | C/retest | I |
| Assess residual risk / propose treatment | R advise | C | C | C | A decides within authority |
| Independent audit | C/supply records | C | C | A/R per audit function | I |

R = executes, A = ultimately accountable, C = consulted, I = informed. This table is an **example**. An organization might place GRC in the second line, independent Internal Audit in the third line, and multiple control owners. Adjust to avoid an evidence creator also signing an independent conclusion without disclosing conflict.

### 20.2. Prioritizing evidence efforts

Do not spend identical effort on every control. Prioritize highly when:

- Systems store sensitive data or hold admin privileges.
- Internet-facing paths, third-party links, or tenant boundaries exist.
- Controls have histories of failure, frequent findings, or exceptions.
- Full observational sources are missing and assessments rely on attestations.
- Changes occur in code, IaC, IAM, keys, logs, or data flows.
- Audit/contract deadlines or governance reporting needs exist.
- One control impacts many services (identity provider, CI/CD, backups).

More mature evidence standards **automate repetitive collection**, freeing assessors to inspect hard scenarios, uncertainties, and major risks rather than taking bulk screenshots.

### 20.3. Program quality metrics

| Metric | What it measures | Interpretation caution |
|---|---|---|
| % controls with complete evidence metadata | Evidence governance completeness | Metadata alone does not prove content accuracy |
| % critical controls with valid in-period evidence | Assessment coverage of critical controls | Incomplete scope inflates numbers |
| % evidence rejected for wrong source/period | Collection pipeline quality | Few rejections may mean insufficient review |
| Time from event to review-ready evidence | Near-real-time verifiability | Speed does not guarantee accuracy |
| % remediations with verified retests | Finding closure quality | "Done" does not replace testing |
| % controls with health-checked automation | Automated assurance reliability | Health checks pass even if rule logic is wrong |
| Overdue critical evidence gaps | Unresolved uncertainty | Missing evidence must not hide behind low risk scores |
| % major changes triggering evidence review | Continuous assurance capability | Off-inventory changes may go uncounted |
| Unauthorized evidence-store access incidents | Risk from verification activities itself | Zero reported incidents may reflect blind spots |

Report metrics alongside **denominator definitions, sources, periods, scope, and limitations**, avoiding "100% compliance" claims based solely on stored file counts.

## 21. Phased rollout of an evidence standard

### Phase 1 — Define scope and critical controls

Select high-risk controls: IAM privileges, data protection, secure deploy, network policies, logging, restores. Gather owners, risk scenarios, criteria, and existing evidence.

### Phase 2 — Define quality rules

For each evidence type, agree on mandatory metadata, permitted sources, completeness checks, sampling methods, integrity rules, validity windows, pass/fail/insufficient rules, and reviewers.

### Phase 3 — Pilot one or two claims

For instance, test "MFA for production admins" and "Authorization for export APIs." Collect real evidence, spot missed paths, measure effort, and refine procedures.

### Phase 4 — Integrate CI/CD, IAM, cloud, and ticketing

Automatically emit linked artifact IDs, versions, test results, configs, or logs; protect data per classification. Keep pipeline quality checks rather than blindly trusting tool status flags.

### Phase 5 — Link to findings and risk decisions

When tests fail, data is missing, or drift occurs, create records with owner, impact, deadline, and retest. Reviewers update conclusions when new evidence arrives; risk owners decide residual risk within authority.

### Phase 6 — Continuous operation and improvement

Periodically evaluate coverage, new data sources, scope shifts, incidents, exceptions, and collection cost. Purge unneeded artifacts per retention schedules rather than hoarding sensitive data forever.

**The end goal is not a massive document warehouse**, but a workflow delivering **accurate, useful, evidence-backed, and continuously updatable** security conclusions.

## 22. Practice exercises

### Exercise A — Evaluating four pieces of evidence

Platform claims: "All production changes are reviewed and approved." They supply:

1. Policy PDF stating all changes require approval.
2. Screenshot of pipeline showing an approval button.
3. List of 20 pull requests with reviewers.
4. Deployment log showing 150 deploys in the quarter.

Identify which evidence supports **design**, **implementation**, and **operating effectiveness**, plus remaining gaps. Propose how to reconcile the 150 deployments with PR/change records, handle emergency/manual deploys, and define population and sampling.

**Hint:** Policy and screenshots do not prove every quarterly deploy was approved. Reconcile real deployment populations against approvals under defined rules and log exceptions. 20 team-selected PRs may be unrepresentative.

### Exercise B — Writing an evidence contract for authorization

Requirement: "Instructors must not view or export data from classes they are not authorized for."

Define:

- Claim, scope, period, and security invariant.
- Control owner, evidence producer, reviewer.
- API, queue/worker, and storage paths requiring coverage.
- Positive, negative, permission-revocation, and side-effect tests.
- Mandatory evidence metadata: build, actor, class, test version, timestamp, environment.
- Conditions for pass, fail, insufficient evidence.
- Reassessment triggers when adding a batch export feature.

**Hint:** A 403 test response is insufficient if an export worker still builds the file; verify end-to-end and deployment mappings.

### Exercise C — Checking evidence integrity

A reviewer receives two incident log files with identical names yet differing contents. The first has a digest stored in a ticket; the second was sent via chat saying "this is the right one."

Explain:

1. How to verify the provenance of each copy?
2. Does a digest prove which copy is "true to reality"?
3. Which custody events and metadata should be added?
4. Should the original be edited before verification?
5. If logs contain student data, how should they be shared with an assessor?

**Guidance:** Compare against the previously recorded trusted digest to detect alteration, then reconcile with original log sources and retrieval history. Digests do not verify origin, completeness, or factual accuracy. Preserve originals and inspect controlled copies.

### Exercise D — Sampling and limitations

In a quarter there are 600 changes: 30 emergency, 70 IAM/network, and 500 routine changes (assuming three disjoint groups). Audit checks 12 routine changes and finds zero deviations.

Evaluate the claim "all production changes are approved." Propose:

- How to verify whether the population of 600 is complete.
- Sampling method combining high-risk and routine strata.
- How to handle an emergency change missing approval.
- Conditions required to generalize results and report uncertainty.
- Evidence to retain so another reviewer can re-verify.

**Hint:** 12 routine cases prove nothing about the other two groups. Never extrapolate 100% compliance without examining high-risk change paths.

### Exercise E — Reporting an evidence gap

A SaaS provider submits an information security certification scoped to hosting, yet a new learning-analytics feature is uncovered. Product wants to conclude the vendor "meets all criteria."

Draft a conclusion stating proven claims, out-of-scope parts, additional evidence needed for the new feature, customer-side shared responsibility, and risk-owner decisions required. Avoid automatically marking full fail or full pass from under-scoped evidence.

## 23. Evidence standard rollout checklist

An organization can use the checklist below to gauge program maturity; **checking every box does not automatically mean every security control passes**.

- [ ] Approved evidence standard exists with clear scope and version.
- [ ] Claims, control, requirement IDs, and traceability maps exist.
- [ ] Criteria exist for pass, fail, insufficient evidence, and not applicable.
- [ ] Evidence types match risk and design/implementation/operating tiers.
- [ ] Minimum metadata covers source, scope, period, owner, method, build, and results.
- [ ] Integrity/provenance verification rules and controlled storage exist.
- [ ] Data classification, read/edit/delete permissions, retention, and copy handling exist.
- [ ] Methods exist to verify populations and appropriate sampling.
- [ ] Validation exists for scripts, APIs, dashboards, and evidence pipelines.
- [ ] Freshness/validity limits are risk-based with change triggers.
- [ ] Independent reviewers are assigned appropriately, disclosing self-assessment limits.
- [ ] Workflows exist for evidence requests, gaps, findings, remediation, and retests.
- [ ] Reports clearly state results, exceptions, uncertainty, and residual risk.
- [ ] Applied across cloud, IAM, SDLC, logs, backups, incidents, and vendors per scope.
- [ ] Dedicated procedures handle forensic/investigative evidence where required.
- [ ] Metrics drive quality improvement rather than mere document counts.
- [ ] Standard is revisited when systems, obligations, or assurance programs change.

## 24. Key takeaways

- **Evidence standards define what gives data evidentiary value**, beyond file formats or screenshot folders.
- Good evidence must be **relevant to the claim, scoped, period-accurate, traceable in provenance, reliable, intact, sufficiently broad, and repeatable**.
- Separate **design**, **implementation**, and **operating effectiveness**: evidence at one tier does not automatically prove another.
- **Missing evidence**, **control failure**, and **not applicable** are distinct states; never default unknowns to pass.
- Hashes, signatures, audit logs, versioning, and chain of custody serve different preservation needs; no single technique proves source accuracy alone.
- Sampling requires **defined populations, methods, generalization bounds, and exception handling**; never infer 100% compliance from a few passing samples.
- Security assurance traces through **risk → requirement → control → test/evidence → assessment → finding/retest → residual risk**.
- Evidence must be **updated as development and operations evolve**, while protecting evidence data itself from leaks or unauthorized edits.
