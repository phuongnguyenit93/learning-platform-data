# Control requirement: Translating compliance obligations into verifiable control requirements

## 1. What is a control requirement?

A **control requirement** is a statement specifying **what a control must achieve, which targets it applies to, under what conditions and timeframes, and with what acceptance criteria and verification evidence**. It serves as the bridge between compliance obligations, risk governance objectives, and the design/operation of security measures.

Within the **Compliance assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely ticking a "control exists" checkbox. The module aims for **evidence-based evaluation demonstrating that systems meet security objectives**, spanning risk analysis, requirements, and security controls through testing, audit, and remediation of findings—while organizing continuous security assurance across development and operations. A control requirement must enable an independent reviewer to trace from **source requirement → applicable content → deployed control → test → evidence → conclusion and action**.

For example, the statement "the company must protect high-privilege accounts" is too vague for engineers to implement or auditors to evaluate. A more concrete requirement might be:

> "Every user account granted administrative privileges on in-scope production tenants must be subject to an approved multi-factor authentication policy per the approved design; cases where this cannot be applied must have an alternate authentication mechanism, an approval decision, a review deadline, and operational evidence."

The requirement above still needs clarification on **account scope**, how administrative privilege is defined, handling of technical accounts, test outcomes, and valid exceptions. That is precisely the work of designing a control requirement.

After this lesson, learners can:

- Distinguish source obligations, control objectives, control requirements, control implementations, control tests, and evidence.
- Translate a clause or policy into **clear, measurable, and traceable** requirements without inventing unfounded obligations.
- Build a many-to-many mapping model linking clauses, requirements, controls, assets, accountable owners, and test results.
- Evaluate the adequacy of scope, population, timeframe, exceptions, shared controls, and evidence.
- Manage changes, deviations, internal waivers, remediation, and continuous monitoring.

## 2. Placing control requirements at the right conceptual layer

Related concepts are distinct and non-interchangeable:

| Component | Answers the Question | Example |
|---|---|---|
| **Source obligation / source requirement** | What does the original text or commitment require? | A contractual clause requires managed access control. |
| **Applicability decision** | To which organization, service, data, and period does it apply? | Applies to the SaaS service processing customer data under Contract A. |
| **Control objective** | What security or compliance goal must be achieved? | Only authorized identities access production systems. |
| **Control requirement** | What specific control outcome/condition must be met? | Admin privileges approved prior to grant, logged, and periodically reviewed. |
| **Control design** | By what mechanism is the control intended to operate? | Approval workflow and IAM role assignment. |
| **Control implementation** | What actual configuration, process, or code enforces it? | IdP policy, ticket workflow, audit events, automation. |
| **Control test** | How to verify that design and operation meet requirements? | Reconcile grant logs against pre-grant approvals. |
| **Evidence** | What facts support or refute the conclusion? | IAM change log, tickets, timestamps, population export. |
| **Finding / gap** | What is wrong, lacking evidence, or not applied? | 3 admin privileges lacked approval prior to grant. |

**A compliance obligation does not automatically equal a single technical configuration.** One clause may require multiple controls; one control may satisfy multiple clauses. Mapping must preserve **substance and applicability conditions**, rather than simply slapping on a "mapped" label.

**Having a control does not mean meeting the requirement.** For instance, an access-approval ticketing system may exist while admins can still grant privileges directly outside the workflow. Verification must cover "off-process" paths as well.

## 3. Sources of control requirements

Requirements can originate from multiple sources with varying levels of authority:

1. **Laws or regulations** actually applicable to the organization, activity, data types, and locations.
2. **Contracts and customer commitments**, including security addenda, SLAs, and data processor obligations.
3. **Standards/certifications** that the organization chooses or must meet within an assessment scope; e.g., information security management or service management standards.
4. **Internal policies** approved by competent authority and applied to units, environments, and technologies.
5. **Outputs from risk assessment, threat modeling, BIA**, risk control objectives, and management decisions.
6. **Internal architecture and technical standards** such as baseline configurations, secure development requirements, encryption, or logging.

Do not lump all source types into an undifferentiated list. For instance, a **recommended control** in a guideline does not automatically become a **legal obligation**; a contractual requirement may be stricter than company policy; a vendor guide is not automatically a compliance acceptance criterion.

Each source needs management of:

| Attribute | Meaning |
|---|---|
| `source_id` and `source_type` | Document identifier, source type (law/contract/policy/risk). |
| `issuer` / owner | Who issued or is responsible for interpretation? |
| `document_title` / `clause_ref` | Exact clause or section, avoiding vague citations to an entire document. |
| `version`, `effective_at` | Version and effective timestamp. |
| `jurisdiction` / `contract_scope` | Geographic, legal entity, service, or subject scope. |
| `applicability_basis` | Reason the organization falls inside or outside scope. |
| `interpretation_owner` | Who approves interpretation, especially for legal matters? |
| `review_trigger` | What must happen when the source or applicability conditions change? |

**Do not infer mandatory status from a framework's name.** Specific decisions about legal, contractual, or certification obligations must rely on the effective source version and review by authorized personnel. Examples of deadlines and thresholds in this lesson are educational assumptions, not universal obligations.

## 4. From obligation to evidence: the traceability chain

```mermaid
flowchart LR
    A["Obligation source and version"] --> B["Applicability decision"]
    B --> C["Control objective"]
    C --> D["Control requirement"]
    D --> E["Control design and owner"]
    E --> F["Implementation: policy, code, process"]
    F --> G["Test: design + operation"]
    G --> H["Evidence and results"]
    H --> I{"Met?"}
    I -->|Met| J["Conclusion with scope and period"]
    I -->|No / insufficient| K["Gap, finding, plan, and retest"]
    K --> G
```

The chain must support **bidirectional queries**:

- From a source obligation, find all requirements, controls, and supporting evidence.
- From a running control, find why it exists, applicable requirements, accountable owner, and when it needs testing.
- From a finding, identify related objectives, assets, obligations, and which conclusions are impacted.

A spreadsheet row like `Clause-01 → CTRL-07 → Compliant` is insufficient without explaining **which part of Clause-01 CTRL-07 actually addresses** and whether there is sufficient evidence for population, period, and exceptions.

### 4.1. Many-to-many relationships

A "controlled access" requirement may need provisioning, strong authentication, logging, access reviews, and revocation on role change. Conversely, an IAM service enforcing privileged access policies can support multiple distinct requirements.

Thus, distinguish:

- **Requirement ID**: normalized requirement preserving source intent.
- **Control ID**: measure designed by the organization to fulfill one or more requirements.
- **Implementation ID**: concrete implementation per system/environment.
- **Test ID**: test check, procedure version, and dataset.
- **Evidence ID**: specific record, file, or artifact.
- **Finding ID**: issue requiring treatment.

Do not use a `covered=true` label to hide branches lacking implementation or missing tests.

## 5. Structure of a clear control requirement

A well-formed requirement typically includes the following components:

| Component | Question | Illustrative Example |
|---|---|---|
| **Accountable subject** | Who must ensure execution? | Identity platform owner. |
| **Target/population** | Which identities/assets/events are in scope? | All privileged human accounts in production. |
| **Required action or state** | What must be done or guaranteed? | Enforce approved MFA policy. |
| **Trigger condition** | When does the requirement begin applying? | Prior to granting privileged access. |
| **Frequency/deadline** | Continuous, event-driven, periodic, or point-in-time? | Upon each grant; reviewed on approved schedule. |
| **Exclusions/exceptions** | Are there special cases, and who approves them? | Emergency access with compensating controls. |
| **Acceptance criteria** | How to determine pass? | No in-scope target lacks enforcement without authorization. |
| **Evidence and test** | What data shows the control operates? | Role export, policy, assignment history, test. |
| **Effective time/version** | When and which version takes effect? | Effective from the approved policy version. |
| **Security/privacy constraints** | Does evidence contain sensitive data? | Use IDs and timestamps only; do not export tokens. |

A helpful sentence template:

> **[Subject] must [control action or state] for [population/scope] when [condition], within [timeframe/frequency], except [permitted and approved cases]; outcomes must be verified via [test/evidence] against [acceptance criteria].**

There is no need to cram all metadata into one overly long sentence. One can write **a concise requirement sentence** and hold scope, frequency, exceptions, acceptance, and evidence in structured fields.

### 5.1. Atomicity: a requirement must be testable

The sentence "all systems must be encrypted, backed up, monitored, and regularly security-tested" bundles multiple distinct outcomes. If backup passes but logging fails, what is the requirement's status? Split into atomic requirements:

- Protect data at rest using approved encryption methods within scope.
- Back up data per approved RPO and retention.
- Collect security events per defined data contracts and scope.
- Test recovery capability against RTO/RPO and business integrity criteria.

**Splitting requirements does not mean repeating the same clause verbatim multiple times.** Each requirement should describe an independently assessable outcome and maintain links to the source parts it supports.

## 6. Process for normalizing requirements from sources

A source analysis workflow should include:

1. **Authenticate source:** active document and version, clause, effective date, applicable subjects.
2. **Read full context:** definitions, exceptions, conditions, scope, cross-referenced texts, and accompanying obligations; never lift a sentence out of context.
3. **Identify modality:** mandatory requirement, recommendation, condition, option, or guidance example?
4. **Determine applicability:** legal entity, country, product, data, account types, systems, and time periods.
5. **Interpret into objectives:** what risk or outcome must the organization prevent/verify?
6. **Decompose into atomic requirements:** subject, target, condition, timing, and boundaries.
7. **Define acceptance criteria:** what must be checked to prove conformance?
8. **Select controls and owners:** reuse existing controls or identify design/implementation gaps.
9. **Review interpretation:** Security, Legal/Compliance, risk owner, system owner depending on source nature.
10. **Approve, version, and track:** freeze baseline for the assessment period and log all changes.

For example, a **hypothetical internal policy** states "administrative access must be approved prior to grant, except in emergencies per procedure." This can be translated into:

| ID | Atomic Requirement | Verification Condition |
|---|---|---|
| `REQ-IAM-01` | Every normal administrative privilege grant must have valid approval prior to grant timestamp. | Reconcile IAM events and approval timestamps. |
| `REQ-IAM-02` | Every emergency privilege grant must be tagged with an incident ID, time-bound, and post-reviewed per approved procedure. | Reconcile emergency population, expiry, and post-review. |
| `REQ-IAM-03` | Operators must monitor privilege changes occurring outside the request workflow for investigation. | Reconcile full IAM change population against workflow. |
| `REQ-IAM-04` | Grant and approval evidence must be retained per approved schedule. | Check retention and sample-period retrievability. |

These four requirements are **illustrative interpretations/designs**, not verbatim quotes of any clause. If the original source does not mandate logging or monitoring, the organization may introduce those as **internal supporting requirements** to prove the obligation; origin and rationale must be clearly documented.

## 7. Scope and applicability: "to whom does it apply?" matters as much as "what to do?"

A common error is having a general control without defining **what falls in scope**.

Dimensions to evaluate:

- **Legal entity/unit:** parent company, subsidiaries, business units, or partners.
- **Systems/environments:** production, staging, development, cloud accounts, tenants, on-premises, SaaS.
- **Targets:** human users, service accounts, admins, external identities, devices, servers, applications, datasets.
- **Data classification:** public, internal, confidential, sensitive, customer data, or data carrying specific obligations.
- **Time:** effective start date, assessment period, maintenance windows, or architectural transitions.
- **Special cases:** break-glass accounts, legacy systems, technical infeasibility, justified excluded units.

A claim of "100% of machines have EDR enabled" can only be verified by knowing the **correct machine set**: does the inventory include active machines, ephemeral workloads, contractor assets, DR environments, or test machines? If the denominator is unclear, the percentage is meaningless.

### 7.1. Applicability must be justified and updatable

A `not_applicable` decision also requires:

- Source clause, actual scope, reason for non-applicability.
- Confirming authority.
- Supporting evidence, e.g., not processing data types covered by the condition.
- Review triggers when products, customers, contracts, or regulations change.

Do not use `N/A` to "erase" difficult requirements. That a technology does not yet support a control is usually a **gap or exception**, not inherently *not applicable*.

## 8. Designing acceptance criteria and measurement

A control requirement must enable determining **pass, fail, or insufficient data**, rather than just marking "implemented."

Example objective "all production changes are approved prior to deployment":

- **Population:** all production deployment events in the period.
- **Join keys:** `deployment_id`, `change_id`, actor/system ID, and timestamps.
- **Pass condition for normal cases:** a valid approval exists covering the change scope, `approved_at < deployed_at` (or `<=` if time-ordering rules permit), and the approver holds proper authority.
- **Emergency path:** emergency classification, activation authority, and post-review per rule.
- **Deviations:** no approval, out-of-scope approval, post-deployment approval outside emergency path, untrustworthy timestamps.
- **Limitations:** do not use ticket counts as population if out-of-workflow deploys remain possible.

One can measure the rate of compliant cases across the **fully verified population**:

\[
\mathrm{Rate}_{\mathrm{observed}} =
\frac{\mathrm{Cases\ meeting\ criteria}}{\mathrm{Cases\ in\ verified\ scope}}\times100\%.
\]

For example, **196/200 = 98%** only describes the 200 reconciled changes. If 15 events sit outside the population due to lost logs, one cannot report 98% coverage across all of production.

Be cautious when using thresholds. If the source requires **every** case to pass, setting an internal 95% KPI does not alter the obligation. Internal thresholds may replace strict criteria only when **permitted by the source and authority**, or when clearly defined as an operational metric separate from compliance status.

### 8.1. Three-state outcomes

| Result | Meaning |
|---|---|
| **Pass / met** | Checked within defined scope/period with reliable evidence supporting criteria. |
| **Fail / not met** | Verified evidence of deviation from the requirement. |
| **Inconclusive / insufficient evidence** | Insufficient basis to conclude; may lack population, logs, authenticity, or timing. |

An **inconclusive status must not be turned into pass**. Nor should missing logs automatically be called a "control fail" if it is an **evidence gap** needing distinction—though inability to record evidence may itself violate an independent governance or logging requirement.

## 9. Timing: point-in-time, continuous, periodic, and event-driven

Requirements must specify **when a control must operate**. Four main types:

| Type | Illustrative Example | How to Collect Evidence |
|---|---|---|
| **Point-in-time** | By milestone T, all in-scope buckets have encryption at rest. | Inventory and configuration at milestone T; confirm completeness. |
| **Continuous** | All production APIs must use approved TLS configurations. | Change monitoring/scanning with coverage and period, drift detection evidence. |
| **Periodic** | Admin privileges are reviewed on a defined cycle. | Population of privileged holders per period; review records, decisions, and follow-up. |
| **Event-driven** | Each privilege grant must be approved before granting. | Event population, approvals, timestamps, and exception handling. |

A screenshot at 17:00 only proves an observed state at that instant; it does not prove zero drift over 90 days. For continuous requirements, **change history**, monitoring records, automated compliance snapshots, or compensating evidence are needed to evaluate the timeframe.

Also define intervals such as `[start_inclusive, end_exclusive)` in UTC when querying data to avoid dropping or duplicating boundary events.

### 9.1. What does "quarterly review" mean?

If a policy states "quarterly," clarify:

- Calendar quarter or every 3 months from a specific milestone?
- Must the review be **completed** or only initiated within the quarter?
- If an account is created late in the quarter, can it be reviewed in the next period?
- Who is the approver, and can they self-approve their own privileges?
- When review results require revoking access, how is the remediation deadline calculated?

Without clarifying these conditions, auditors and operations teams may reach different conclusions looking at the same logs.

## 10. Linking requirements to control design and implementation

A requirement need not mandate a specific vendor product. Design should separate **what** from **how**:

- **What (requirement):** privileged accounts must be appropriately authenticated and controlled.
- **How (design):** apply IdP policy and appropriate MFA methods; non-human accounts use distinct authentication mechanisms with secret/key and privilege governance.
- **Implementation:** IdP policy ID, role scope, application mapping, CI config, log sources, exception workflow.
- **Verification:** query exports to confirm accurate population, policy scope, effective permissions, and exceptions.

Control patterns can be combined:

| Pattern | How It Works | Example |
|---|---|---|
| **Preventive** | Stops violating behavior upfront. | Block deploy without valid approval. |
| **Detective** | Detects deviations that occurred or are occurring. | Alert when admin privileges are granted outside workflow. |
| **Corrective** | Fixes and restores state to compliant level. | Revoke unauthorized access, adjust policy. |
| **Compensating** | Reduces risk when primary control is not yet feasible. | Network restrictions, enhanced logging, risk-based extra approval. |
| **Directive / governance** | Defines responsibilities and execution methods. | Policies, procedures, approval authorities. |

A detective control does not automatically replace a preventive requirement; one must prove the **compensating mechanism actually meets the objective or is permitted** by the obligation source, backed by risk assessment and authorized approval.

## 11. Mapping multiple frameworks without equating equivalence

Compliance teams often use a single internal control set to map multiple sources, such as security management standards, customer requirements, and company policies. This reduces duplication, but only works if the mapping is accurate.

```mermaid
flowchart TD
    A["Source A: obligation 1"] --> R1["REQ-ACCESS-01"]
    B["Source B: obligation 2"] --> R1
    C["Source C: obligation 3"] --> R2["REQ-ACCESS-02"]
    R1 --> D["CTRL-IAM-APPROVAL"]
    R2 --> D
    R2 --> E["CTRL-IAM-MONITOR"]
    D --> F["Test approval + IAM population"]
    E --> G["Test detection and incident handling"]
    F --> H["Evidence by period and scope"]
    G --> H
```

A mapping table should include:

| Attribute | Purpose |
|---|---|
| `source_clause_ref` | Specific clause and version. |
| `requirement_id` | Clearly defined internal requirement. |
| `mapping_type` | Full, partial, supporting, or not equivalent. |
| `mapping_rationale` | Explanation of logical relationship. |
| `scope_overlap` | Intersection of systems/data/periods. |
| `residual_gap` | Conditions required by the source not yet addressed by the control. |
| `reviewer`, `approved_at` | Person and timestamp confirming mapping. |
| `source_version` | Triggers re-review when source document changes. |

Do not assert that two requirements are **equivalent** merely because both mention "access control." One source may require quarterly reviews; another may require pre-grant review, or different evidence/targets. One deployed control may support both, but **specific conditions must be verified separately**.

### 11.1. Distinguishing mapping from compliance conclusions

- `mapped`: control is linked by design.
- `implemented`: control is deployed on appropriate systems.
- `tested`: checks have been run for period, scope, and criteria.
- `met`: evaluated evidence is sufficient to conclude the requirement is met within scope.
- `not_met` / `inconclusive`: deviations exist or insufficient evidence.

A table with only a `mapped = true` column is not a compliance assurance report.

## 12. Detailed example 1: requirements for privileged accounts

**Hypothetical source:** internal policy requires production administrative access to have appropriate authentication, an accountable owner, and activity logging.

### 12.1. Splitting into requirements

| Code | Control Requirement | Scope | Primary Evidence |
|---|---|---|---|
| `REQ-PAM-01` | Human identities with admin rights are subject to approved strong authentication policy. | Production human privileged identities. | Role inventory, IdP policy, policy evaluation logs. |
| `REQ-PAM-02` | High-privilege non-human identities have managed credentials, scopes, and separate lifecycles. | In-scope service accounts / workload identities. | Inventory, IAM policy, secret/key rotation/change records. |
| `REQ-PAM-03` | Admin rights are granted per approval and scoped to need. | All privileged grants. | IAM events, approval tickets, role scope. |
| `REQ-PAM-04` | Admin activities and privilege changes are logged and investigable. | Privileged access events and policy changes. | Audit logs, retention, detection/triage results. |
| `REQ-PAM-05` | Emergency access cases have conditions, approvers, and post-review. | Break-glass / emergency cases. | Activation logs, expiry, post-review, approvals. |

Do not force machine accounts to **enter interactive MFA codes like human users** when underlying authentication mechanisms differ entirely. Proper requirements preserve the protective objective while implementing and verifying **by identity type**.

### 12.2. Population testing

Suppose during the quarter **64 principals held privileged access**, comprising 57 human accounts, 6 workload identities, and 1 emergency account. If the assessor checks only the 57 human accounts, they cannot conclude all 64 meet the **overall privileged governance** objective. Non-human and emergency branches must be assessed against their respective criteria.

Questions to ask:

- Are accounts that held a role briefly and were revoked included in the period population?
- Are dynamic permission groups, temporary roles, and inherited privileges counted?
- Does the MFA policy apply to the right tenants, resources, and login paths?
- Do admin rights granted via console, API, or automation share the same workflow?
- Do exceptions have pre-approval, time bounds, compensating controls, and post-review logs?

Conclusions must be phrased per specific requirement: **`REQ-PAM-01` met** does not imply **`REQ-PAM-02` is met** without evidence for non-human identities.

## 13. Detailed example 2: production change control

**Objective:** all production changes with security impact are managed and traceable.

**Illustrative control requirement:**

> "Production changes in the approval-required category must have valid approval prior to deployment; emergency changes follow the emergency procedure and complete post-review within the timeframe set by internal policy."

Verification design:

1. **Independent population source:** deployment audit logs from pipelines and cloud APIs, not merely change ticket lists.
2. **Metadata:** deployment ID, actor, resource, environment, `event_time`, change ID, and change type.
3. **Approval source:** change ID, approver, authority, `approved_at`, scope, and version.
4. **Emergency path:** incident ID, reason, activator, timing, post-review, and resolution outcome.
5. **Join/test:** reconcile every in-scope deployment against corresponding approval/post-review.
6. **Evidence quality:** logs do not miss events due to pipeline bypass, include timezone, and track post-export modifications.

For example, a test set contains **200 verified in-scope deployments**. 191 normal deployments have valid approval, 5 emergency deployments followed procedure, 2 deployments lack approval, and 2 lack linking data. Conclusions must separate:

- 196 cases **with evidence satisfying the applicable path**.
- 2 cases **not met** per current data.
- 2 cases **insufficient evidence** to conclude.

Do not write "196/200 met so 98% compliant" if the source requirement demands every case. The ratio is a test metric; the compliance conclusion must consider **materiality of deviations**, scope, obligations, and appropriate approvals.

## 14. Detailed example 3: logging and retention

A hypothetical internal policy requires **production administrative action logs to be collected and retained sufficiently for investigation over a defined period**.

Atomic requirements may include:

- **Coverage:** all systems in the production inventory must generate administrative event types per the data contract.
- **Collection:** events are forwarded to a protected store with access control.
- **Integrity:** ordinary production operators cannot delete/modify evidence in the central store.
- **Retention:** data must be retrievable per the approved retention schedule, with hold management where appropriate.
- **Detection/response:** log source failures or prolonged event loss must be detected and handled.
- **Retrievability:** authorized teams can query historical logs to meet investigation objectives.

For instance, if internal policy sets a **180-day** retention schedule, do not infer "180 days is a universal mandatory requirement for every company." Verification also cannot stop at viewing `retention_days: 180`: inspect the actual data store, records at the 180-day boundary, deletion context, archive tiering, hold status, and source-loss events.

**Match the test to the assertion**: if the objective is "historical logs are retrievable," test retrieval; checking only "retention config enabled" cannot substantiate retrievability.

## 15. Shared controls and shared responsibility

In cloud, SaaS, or outsourced operations, a control may be executed by **multiple parties**, not a single internal team. One must divide obligations, implementations, and evidence.

SaaS usage example:

| Control Part | Parties Typically Involved | Evidence to Identify |
|---|---|---|
| Service infrastructure protection | Provider within their scope of responsibility. | Report/attestation with appropriate scope, contract, monitoring. |
| Customer tenant SSO/MFA configuration | Consuming organization and sometimes vendor coordination. | IdP/tenant policy, account inventory, tests. |
| User role assignment inside SaaS | Organization and vendor platform mechanisms. | Role export, approvals, review records. |
| Logging and audit export capability | Provider offers capability; organization configures and consumes. | API/export, log events, retention, and testing. |
| Incident handling and notification | Depends on clauses and each party's responsibilities. | Contacts, notification tests, case history. |
| Data deletion / exit | May require action from both parties. | Clauses, deletion requests, confirmations, access checks. |

**Do not treat a vendor's certification as full evidence for all customer obligations.** Evidence must be reconciled to the exact service, legal entity, period, and deployment scope. If part of a control sits with the customer, that part needs its own owner and tests.

### 15.1. Contractual controls are not technical controls

A contract may stipulate the vendor must notify incidents within a certain timeframe. This is a **governance and operational obligation**. Writing a SIEM rule alone cannot prove the vendor satisfies this clause. Evidence may require contact procedures, actual notifications, drills, or vendor confirmation artifacts; depth depends on risk and agreements.

## 16. Evidence and test procedures must be designed alongside requirements

When writing a requirement, immediately ask: **"How do we know for sure whether it passes or fails?"** If unanswerable, the requirement is still too vague or lacks a corresponding data contract.

| Testing Layer | Content | Example |
|---|---|---|
| **Design effectiveness** | Can the design fulfill the objective in principle? | Grant workflow enforces approval prior to grant. |
| **Implementation validation** | Is the policy, code, or process present in the right scope? | Export IAM policies and production roles. |
| **Operating effectiveness** | During the period, did the control actually run as required? | Reconcile each IAM grant against approval. |
| **Coverage validation** | Is the asset/event population complete? | Compare CMDB, cloud inventory, IAM logs. |
| **Exception validation** | Do exceptions have justification, authority, expiry, and measures? | Exception register + audit record. |
| **Recovery/regression test** | After changes, is the requirement still met? | Test after modifying IAM config or pipeline. |
| **Independent assurance** | Can someone not operating it verify it? | Review sources, samples, test logic, evidence, and findings. |

An **evidence contract** should specify:

- Source system, owner, retrieval rights, and provenance check method.
- Mandatory fields, schema, IDs, timestamps, and statuses.
- `[start, end)` window, timezone, and late-arriving data handling.
- Population and independent source for completeness reconciliation.
- Format, query/filter, export time, version, and secure transfer method.
- Reconciliation mechanism across events, tickets, approvals, policies, and exceptions.
- Pass/fail/inconclusive criteria, handling of nulls, duplicates, and false results.

Hashing a file after export detects post-hash tampering; **it does not prove the original file was accurate or the query was complete**. Evidence quality depends on source, collection method, and reproducibility.

## 17. When to use sampling, when to test the full population?

For operational controls, sampling can evaluate a large transaction set; however, sampling requires a **verified population** and a clear methodology.

- **Full-population testing** fits when automated rules can evaluate every record accurately at reasonable cost.
- **Risk-based sampling** prioritizes privileged events, off-hours actions, exceptions, failures, and sensitive changes.
- **Random/statistical sampling** can support inference when sampling methods and statistical assumptions fit.
- **Hybrid** can run automated full-population checks for simple conditions and deep manual reviews on samples of complex cases.

Do not call 10 "clean" cases hand-picked by the control owner a representative sample. If the population is incomplete due to missing logs, testing 100% of remaining records still does not prove the control covers all activities.

For example, a population has **10,000 IAM changes** exported from audit logs, but the tool analyzes only **9,850 events** because 150 records lack `principal_id`. A pass on 9,850 does not prove compliance across all 10,000. There must be a **missing-data metric and handling for the 150 records**, even if verified out of scope.

## 18. Distinguishing compliance results, control effectiveness, and risk level

The following three conclusions are not synonymous:

1. **Requirement compliance status:** is there sufficient evidence the source requirement is met within scope and period?
2. **Control effectiveness:** do the measure's design and operation prevent/detect/reduce risky behavior as expected?
3. **Residual risk:** after controls and deviations, what risk level does the organization still accept?

For example, a quarterly access review control may execute on schedule—**meeting the scheduled review requirement**—yet exclude new service accounts from scope. If the source requirement states "all identities with privileged rights," overall status cannot pass. Simultaneously, actual risk may be higher because service identities retain broad rights.

Conversely, a compensating control may lower residual risk yet **be insufficient to conclude compliant** with a specifically worded obligation if the source does not allow alternatives. Conclusions must explicitly state **what passed**, **what failed**, **evidence limitations**, and **residual risk**.

## 19. Exceptions, waivers, risk acceptance, and non-applicability

These concepts are easily misused:

| Concept | Proper Meaning | What to Check |
|---|---|---|
| **Approved exception** | Exception within a policy or requirement when the governing mechanism allows it. | Approver, basis, scope, expiry, compensating controls. |
| **Temporary waiver** | Temporary suspension of an internal requirement by authority for a set duration. | Waiver authority, conditions, expiration date, retest schedule. |
| **Risk acceptance** | Decision to accept residual risk rather than remediate immediately. | Risk, authority, deadline/review, and rationale. |
| **Not applicable** | Requirement genuinely does not apply per the source's scope conditions. | Basis, source, confirming party, reassessment triggers. |
| **Compensating control** | Alternate measure/mitigation reducing the impact of a deficiency. | Objective, effectiveness test, limitations, and approval. |
| **Noncompliance / finding** | Verified evidence of deviation from an applicable obligation/requirement. | Severity, scope, cause, remediation, and notification if needed. |

**Internal approvals cannot unilaterally alter or eliminate legal obligations or contractual clauses.** If a control fails to meet an external obligation, a risk acceptance decision only records a governance choice—**it does not turn the status into compliant**. Such cases require involvement of the obligation owner, legal/compliance, and authorized decision makers per procedure.

An exception must have an **expiration date and review conditions**; "permanent exceptions due to legacy systems" easily mask structural problems. If a requirement no longer applies because a service stopped processing data, document the applicability change rather than just deleting the requirement.

## 20. Designing the workflow from finding to retest

When a test reveals a deviation or insufficient data, do not stop at a red dashboard. A good finding requires:

- **Criterion:** which requirement, which version, and why it applies.
- **Condition:** actual deviating facts or gaps, with evidence IDs.
- **Scope:** systems, assets, period, case counts, and test limitations.
- **Impact/risk:** security or compliance consequences, urgency, and priority.
- **Cause (if determined):** missing configuration, workflow bypass, telemetry error, unclear owner, unreflected change...
- **Owner:** person accountable for fixing and person tracking the decision.
- **Action:** changes to controls, data, processes, or technology.
- **Due/retest:** deadline and criteria proving successful remediation.
- **Residual status:** exceptions, compensating measures, or remaining risk decisions.

```mermaid
flowchart TD
    A["Control test"] --> B{"Result"}
    B -->|Pass| C["Record evidence, review schedule"]
    B -->|Fail| D["Finding: criterion, condition, impact"]
    B -->|Inconclusive| E["Evidence gap + additional request"]
    D --> F["Root cause, owner, plan"]
    E --> F
    F --> G["Remediation or compensating measure"]
    G --> H["Retest on appropriate scope and data"]
    H --> I{"Meets requirement?"}
    I -->|Met| J["Verified finding closure"]
    I -->|Not yet| F
```

**Closing a ticket does not mean closing a finding.** For example, fixing an IAM policy may address a design deficiency, but existing accounts must still be brought into scope, the workflow verified running, and wrong privileges remediated.

An **evidence gap** finding may require fixing log retention, exports, data contracts, or read permissions; sometimes it is insufficient to assert the underlying control failed, yet it remains a real assurance issue.

## 21. Control requirements over time and change management

Requirement sources, systems, and risk levels all change. A requirement record needs a lifecycle:

- `proposed`: extracted from a source or risk assessment, not yet approved.
- `under_review`: confirming applicability, interpretation, and criteria.
- `approved`: approved with a start milestone.
- `active`: actively applied within defined scope.
- `superseded`: replaced by a new version with historical link.
- `retired`: no longer applicable per justified decision.

One should **separate the requirement lifecycle status** from **the implementation's compliance status**. A requirement stays active even while an implementation is noncompliant; changing a requirement to retired to avoid findings is bad governance.

Events triggering review:

1. Regulations, standards, contracts, or policies issue new versions.
2. Adding operating countries, products, customers, or data classes alters applicability.
3. Changes to cloud architecture, IAM, CI/CD, logging, vendors, or shared responsibility models.
4. BIA, threat models, or risk assessments alter impact and scope.
5. Audits uncover misinterpretation, control gaps, or omitted populations.
6. A control implementation is disabled, changes owner, or loses evidence export capability.

### 21.1. Versioning and change impact assessment

Each change should record:

| Field | Purpose |
|---|---|
| `requirement_id` and `version` | Preserve specific identifier and version. |
| `change_reason` | Which source or finding led to the change. |
| `effective_at` and `retired_at` | Effective timeframe. |
| `changed_fields` | Whether content, scope, frequency, or criteria changed. |
| `impacted_controls` | Which implementations, runbooks, policies, and tests need updates. |
| `approvers` | Approvers of interpretation and scope. |
| `migration_or_grace` | Transition period if permitted by source and authority. |
| `retest_plan` | When to re-assess and what evidence to collect. |

Do not retroactively apply a new requirement to judge past periods **without explaining basis and effective milestones**. Nor use the current version as evidence that controls operated in past periods.

## 22. Data model and illustrative YAML

Below is an **internal description template**, not a live configuration for GRC, IAM, SIEM, or a statement about any specific standard. It illustrates how a requirement links to source, implementation, test, and evidence.

```yaml
requirement:
  id: REQ-IAM-APPROVAL-001
  version: "1.0"
  title: "Privileged access requires prior approval"
  lifecycle_status: active
  effective_at: "2026-11-01T00:00:00Z"
  requirement_type: event_driven
  statement: >
    Normal privileged grants for in-scope production identities
    must have an authorized approval before access is granted.
  business_rationale: >
    Reduce unauthorized privilege escalation and make access
    decisions auditable.

source:
  type: internal_policy
  document_id: POL-ACCESS-001
  clause_ref: "privileged_access.approvals"
  source_version: "3.0"
  applicability_decision_ref: APP-DEC-0051
  interpretation_owner: security-compliance

scope:
  environments: [production]
  identity_types: [human, service, external]
  privileged_roles_ref: privileged-role-catalog-v4
  systems_ref: production-system-inventory
  temporal_semantics: event_time_utc

responsibilities:
  requirement_owner: security-governance
  control_owner: identity-platform
  evidence_provider: iam-operations
  reviewer: independent-assurance

acceptance:
  population_source: iam-role-grant-audit
  normal_change_rule: "authorized_approval_at <= grant_at"
  exceptions:
    - ref: emergency-access-policy
      requires_approval_or_review: true
      requires_expiry: true
  missing_evidence_result: inconclusive

implementation:
  control_ids:
    - CTRL-IAM-APPROVAL
    - CTRL-IAM-DRIFT-DETECTION
  technical_refs:
    - iam-role-grant-workflow
    - iam-audit-event-stream

verification:
  test_id: TEST-IAM-GRANT-01
  period:
    start_inclusive: "2026-11-01T00:00:00Z"
    end_exclusive: "2026-12-01T00:00:00Z"
  required_evidence:
    - iam-grant-population
    - approval-workflow-history
    - emergency-exception-register
  test_result: not_tested
  evidence_refs: []

governance:
  approved_by: security-governance-owner
  next_review: "2027-02-01"
  change_request_ref: CHANGE-SEC-042
```

**All IDs, dates, and structures are examples.** The illustrative requirement uses `<=` to allow approval and grant sharing the same timestamp per system measurement; in practice, a reliable ordering rule must be defined. If timestamps have low resolution or clock skew across systems, use proper event ordering or audit sequences rather than naive timestamp comparisons.

The sample keeps `test_result: not_tested` to show that **a requirement defined and deployed in metadata does not mean compliance is met**. Status must be updated after testing and reviewing actual evidence.

## 23. Continuous compliance: automation with limits

**Continuous compliance monitoring** can verify many requirements more frequently than manual audit cycles. For example:

- Check encryption configuration, public permissions, logging, policies, or latest backups.
- Ingest IAM/CI/CD change events to reconcile approvals continuously.
- Track requirements with expired reviews, unretested findings, and expiring exceptions.
- Link system/asset inventory with requirement scope to detect new assets lacking controls.

A pipeline might include:

```mermaid
flowchart LR
    A["Requirements registry and scope"] --> B["Rule evaluator"]
    C["Asset inventory + logs + configurations"] --> B
    B --> D["Pass / fail / inconclusive + evidence refs"]
    D --> E["Review, ticket, escalation"]
    E --> F["Remediation + retest"]
    F --> B
```

Automation must not be treated as magic. One must test:

- **Coverage:** do not miss accounts, tenants, ephemeral workloads, or new services.
- **Data contract:** schema changes, nulls, duplicates, delayed logs, permission types, or wrong role mappings.
- **Engine/version:** rule parser, comparator, timezone, and exception logic.
- **Exception governance:** does a new policy invalidate results or hide deviations?
- **Failure mode:** when an API errors or logs are absent, status must be `unknown/inconclusive`, never default to pass.
- **Access and audit:** who can edit the rule evaluator, disable jobs, or override results, and are there independent logs?

Do not claim "100% real-time compliant" if collectors scan every 24 hours or some systems go unobserved. State **latency, denominator, and limitations**.

## 24. Metrics to govern requirement quality

| Metric | Interpretation | What to Avoid |
|---|---|---|
| **Requirement coverage** | Share of in-scope obligations with approved requirements and owners. | Counting unreviewed sources as sufficient. |
| **Mapping completeness** | Share of requirements with control mappings stating clear scope and rationale. | Treating every mapping as full coverage. |
| **Implementation coverage** | Share of in-scope assets/targets with present controls. | Lacking an authoritative population. |
| **Test coverage** | Share of active requirements with appropriate tests and results in period. | Counting written tests that are not executed. |
| **Evidence freshness** | Evidence still matching period, source, and version. | Fresh screenshot replacing historical proof. |
| **Inconclusive backlog** | Requirements lacking sufficient evidence needing resolution. | Forcing pass/fail without basis. |
| **Open gaps and aging** | Deviations by risk, owner, and deadline. | Chasing low finding counts by not testing. |
| **Exception expiry** | Expired exceptions or those lacking approval. | Treating exceptions as permanent. |
| **Requirement change latency** | Lag from source change to updating mappings, controls, and tests. | Changing text without reviewing implementation. |
| **Retest effectiveness** | Findings fixed and re-verified. | Relying solely on "closed" tickets. |

If calculating coverage rate:

\[
\mathrm{Coverage} =
\frac{\mathrm{Items\ verified\ in\ scope}}{\mathrm{All\ confirmed\ in\text{-}scope\ items}}\times100\%.
\]

**The denominator must have a clear source.** When unknown assets or unreconciled data remain, report the unknown portion too rather than extrapolating from available data.

## 25. Case study: data-sharing control requirements with a SaaS

**Hypothetical context:** an organization integrates a SaaS customer-support platform. The SaaS receives customer IDs and ticket contents; an API token synchronizes data from production systems. The contract requires protecting access and reporting incidents per agreed conditions. The organization also has an internal policy requiring owner approval before enabling integrations in production.

### 25.1. Identifying sources and applicability

- **Source A — contract:** clauses applicable to the SaaS service, data scope, and inter-party obligations.
- **Source B — internal policy:** approval prior to connecting production systems.
- **Source C — risk assessment:** risk of data exposure and overly broad token permissions.
- **Source D — BIA:** impact if the SaaS becomes unavailable during critical support hours.

Determine **when each source takes effect** and who holds authority to interpret it. Internal requirements and contracts must not be treated as the same legal obligation.

### 25.2. Planned requirements and controls

| ID | Illustrative Requirement | Controls and Evidence |
|---|---|---|
| `REQ-SaaS-01` | Every production integration must have an owner and pre-activation approval. | Change/approval ticket, integration inventory, activation log. |
| `REQ-SaaS-02` | API credentials have permissions strictly scoped to task need and are securely managed. | OAuth scopes/token policy, secret manager, access review. |
| `REQ-SaaS-03` | Data shared with vendor aligns with approved purpose. | Data flow map, field mapping, DLP/connector config. |
| `REQ-SaaS-04` | Vendor-related incidents route to accountable contacts per clauses. | Contract reference, incident runbook, notification test/case. |
| `REQ-SaaS-05` | Upon offboarding, access and data are handled per confirmed obligations. | Exit checklist, token revocation, data return/deletion evidence. |

### 25.3. Testing and conclusion

Suppose testing finds:

- Pre-activation integration approval ticket exists.
- Token holds `read:customer` scope but also `write:customer` without business justification.
- No clear evidence of which configuration restricts synchronized data fields.
- Incident notification contacts exist, but emergency communication paths remain untested.

Conclusions should be separated:

- `REQ-SaaS-01`: may pass within tested scope and time.
- `REQ-SaaS-02`: has a deviation or needs evaluation against approved least-privilege criteria, since scope exceeds need.
- `REQ-SaaS-03`: **inconclusive** without a reliable data flow or configuration export.
- `REQ-SaaS-04`: design includes contacts, but operational evidence is insufficient; outcome depends on exact requirement criteria.
- `REQ-SaaS-05`: not yet at offboarding stage; verify active exit-plan design requirements and execution requirements upon termination rather than marking control operation tested.

Lesson: **a signed contract and a completed assessment do not prove all requirements are operating**. Each requirement has its own scope, evidence, and conclusion; pinpoint exact gaps to remediate.

## 26. Common errors and how to fix them

| Mistake | Consequence | Improvement |
|---|---|---|
| Quoting clause titles verbatim as requirements | Lacks technical criteria or test outcomes | Interpret obligation, split atomically, and approve |
| Treating recommendations as legal obligations | Wrong authority and assessment level | Record source type and applicability basis |
| Writing `must be secure` | Cannot determine pass/fail | Define subject, action, scope, and acceptance |
| Packing multiple measures into one requirement | Hard to tell which part failed | Separate test outcomes while keeping source mapping |
| Scope without population | Fake compliance rates, missed systems | Link authoritative asset/identity/data inventories |
| Using `mapped` instead of `compliant` | Claiming pass before deployment/testing | Separate mapping, implementation, and testing states |
| Using current screenshot to prove full period | Misses drift or deviation intervals | Collect event history and time-bounded evidence |
| Not checking evidence provenance | Wrong summary file still yields pass | Save provenance, query/filter, source reconciliation |
| Exceptions without expiry | Deviations hidden for years | Authority, conditions, review cycle, compensating tests |
| Letting risk acceptance become compliance | Wrong conclusions on external obligations | Separate residual risk from compliance status |
| Testing only humans, omitting service identities | Coverage blind spot | Separate identity types, test each branch |
| Using vendor certificates to cover the tenant | Skips customer configuration duties | Map shared responsibility and internal evidence |
| Concluding pass on empty data | "No deviations seen" due to zero visibility | Inconclusive status, open data gap |
| Editing requirements to hide failed tests | Period assessment no longer matches baseline | Versioning, independent review, preserve history |
| Closing findings when tickets finish | Underlying flaw may persist | Retest acceptance and owner confirmation |
| Increasing control count without checking outcomes | Checkbox assurance theater | Measure effectiveness via tests, findings, coverage, and risk |

## 27. Practical exercise: writing control requirements for an online learning platform

**Hypothetical context:** an online learning platform runs on cloud, with learner, instructor, and admin accounts, a payment API, and an email partner. The platform is managed by multiple teams. Internal policy requires production security configuration changes to be approved and audited; BIA requires login and payment recording systems to recover within approved milestones.

Build a **small control requirement set** per these tasks:

1. Identify at least **three sources** (policy, BIA/risk assessment, partner contract if any), recording ID, version, applicable scope, and authorized interpreter.
2. Write **control objectives** for three areas: admin privileges, production changes, and transaction data recoverability.
3. Decompose into at least **six atomic requirements**: each with ID, statement, scope, frequency/trigger, owner, exception, and acceptance.
4. Define the **population** for one admin privilege requirement and one deployment requirement. State authoritative sources and how to detect bypassed cases.
5. Draw the mapping source → requirement → control implementation → test → evidence; explicitly mark a case where one control serves multiple requirements yet **is insufficient**.
6. Design **two positive tests, two deviation tests, and one missing-evidence test**; document expected outcomes for each.
7. For an email SaaS, divide security responsibilities between vendor and customer, listing evidence for each part.
8. Suppose there are **125 production deployments**, but the tracker shows only 121 approved changes, 2 of which are emergency. Determine what is proven and what still needs checking; do not jump to concluding the 4 missing cases are violations before reconciliation.
9. Design exception handling for a legacy system unable to adopt the primary authentication method: owner, compensating controls, risk level, review expiry, and authorized decision.
10. Describe how to update requirements when a new contract introduces stricter demands: impact, review, approval, migration plan, and retest.

**Completion criteria:** an independent reviewer can trace each requirement's source, identify in-scope systems and targets, execute tests with provenance-backed evidence, distinguish **pass / fail / inconclusive**, and see accountability, timelines, and remediation procedures.

## 28. Key takeaways

**A control requirement is a control commitment specified so that it can be verified**, not merely a checklist line or a framework objective name. A strong requirement follows:

**Effective source → applicability decision → objective → atomic requirement (scope + trigger + criteria) → owner and implementation → test → evidence → scoped conclusion → remediation and version review.**

In the **SECURITY_SECURITY_ASSURANCE** program, compliance assurance quality depends on proving every link in the chain—especially **correct scope, correct period, complete population, transparent exception handling, and real operational testing**. When evidence is insufficient, state limitations rather than labeling compliant; when deviations occur, assign owners, actions, and retest results.
