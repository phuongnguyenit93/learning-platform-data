# Mapping compliance: Linking compliance requirements, security controls, and verification evidence

## 1. Learning Objectives

After this lesson, learners can:

- Explain **mapping compliance** in a **compliance assurance** program, distinguishing requirement mapping from compliance claims, certifications, audits, and security control effectiveness assessments.
- Identify **applicable obligations/criteria** by organization, system, data, location, contract, and document version; distinguish mandatory legal requirements from criteria of chosen standards or frameworks.
- Normalize requirements into **verifiable conditions**, linked across the chain **requirement → control objective → control implementation → test → evidence → assessment → finding**.
- Design **many-to-many** mapping tables, reusing one security control across multiple requirement sources without equating similar wording with fully equivalent obligations.
- Evaluate coverage, ownership, vendor responsibilities, evidence freshness, control effectiveness, and inconclusive cases.
- Manage control gaps, exceptions, compensating controls, remediation, and changes in standard versions or infrastructure structure.
- Build a **continuous compliance assurance** workflow with structured data, periodic testing, appropriate automation, and clearly scoped conclusions.

This lesson belongs to the **Compliance assurance** chapter under the `SECURITY_SECURITY_ASSURANCE` service. The goal of the service is to establish an **evidence-based** evaluation proving systems meet security objectives—from risk analysis, requirements, and security controls to testing, audits, and remediation of findings; assurance activities are sustained throughout development and operations. Mapping compliance is the way to organize requirements from multiple sources into a **traceable and verifiable** control system, not an exercise in coloring checklist cells.

## 2. What is mapping compliance?

**Mapping compliance** is the process of establishing and maintaining relationships between **obligation sources or criteria sets** and **controls, evidence, evaluation tests, and execution responsibilities** in order to answer: which requirement applies to which asset/process, which controls address it, how those controls operate, and what evidence supports the conclusion?

Hypothetical example:

> The organization has a requirement to control privileged access to production systems. This requirement is linked to controls for identity, approval, least privilege, periodic review, and audit logging. Each control has an owner, scope, test method, and current evidence.

Putting `"Access control = YES"` in a spreadsheet cell is insufficient. One must prove the **right production systems**, **right identity groups**, **right requirement criteria**, **right assessment timeframe**, and **actual implementation outcomes**.

### 2.1. How does mapping differ from compliance?

| Concept | Answers the Question | Example | Limitation |
|---|---|---|---|
| **Requirement inventory** | Which obligations/criteria is the organization considering? | Catalog of access protection requirements. | Does not yet conclude applicability scope or effectiveness. |
| **Applicability assessment** | Where and why does this requirement apply? | Service processes an in-scope data type. | Needs legal, contractual, and system justification. |
| **Compliance mapping** | Which controls, tests, and evidence are linked to the requirement? | Privileged access requirement → IAM-PRIV-01/02. | Mapping does not prove the control is running. |
| **Control design assessment** | Is the control designed well enough to meet the objective? | Approval workflow and RBAC with valid rationale. | Good design does not prove operation. |
| **Operating effectiveness assessment** | Did the control operate within the reviewed period and scope? | Check actual privilege grants and audits. | Depends on evidence quality and test sample. |
| **Compliance conclusion** | Is there sufficient basis to conclude on a specific requirement and scope? | Met / Not met / Unknown / Not applicable. | Cannot extrapolate beyond tested scope. |
| **Certification / audit report** | On what criteria and period did an assessor issue an opinion? | Independent audit report. | Does not mean zero security risk. |

An organization can have a complete mapping yet still **fail to meet** certain requirements. An organization with effective controls that **lacks sufficient evidence to issue a compliance conclusion** must also record this clearly.

### 2.2. Practical benefits

Good mapping helps:

- Avoid building duplicate controls for criteria sharing similar objectives.
- Know which system changes could impact which obligations.
- Assign owners and allocate remediation budgets.
- Prepare consistent evidence packages for assessments.
- Spot requirements lacking controls or controls lacking tests.
- Distinguish **map coverage** from **proven compliance**.
- Run continuous monitoring instead of scrambling for documents right before an audit.

## 3. Layers in the compliance traceability chain

A practical model should cleanly separate at least seven layers.

```mermaid
flowchart TD
    A["Requirement source: law / contract / standard"] --> B["Applicability + atomic requirement"]
    B --> C["Control objective"]
    C --> D["Scoped control implementation"]
    D --> E["Test procedure / assertion"]
    E --> F["Observed evidence"]
    F --> G["Assessment + scoped conclusion"]
    G --> H{"Met?"}
    H -->|"Yes"| I["Assurance report + monitoring"]
    H -->|"No"| J["Finding + remediation"]
    H -->|"Missing evidence"| K["UNKNOWN + evidence gap"]
    J --> L["Re-test / independent review"]
    L --> G
```

### 3.1. Meaning of each layer

1. **Source requirement:** original clause or criterion with version, effective date, and governed source.
2. **Normalized requirement:** requirement broken into specific conditions without losing legal/scholarly meaning.
3. **Control objective:** security state the organization needs to achieve, independent of specific tools.
4. **Implementation:** actual configuration, process, or behavior per service, account, asset, or workflow.
5. **Test/assertion:** how compliance with the condition is proven, including expected state, procedure, frequency, and population.
6. **Evidence:** observed outcome with timestamp, source, scope, integrity, owner, and access permissions.
7. **Assessment:** justified decision with limitations, outcome, assessor, findings, and re-verification.

Example: a policy stating "privileges must be reviewed periodically" is not enough to prove `iam.role_binding.reviewed` exists. Review records, complete population, owner sign-off, and evidence of handling unnecessary access are required.

### 3.2. Separating three types of statements

- **Designed:** the control is documented and has an intended configuration.
- **Deployed:** the configuration/process has been placed into operational scope.
- **Effective:** the control meets criteria across the sample/population and assessment period with evidence.

A document describing an MFA mechanism is only **design evidence**. An IdP configuration enforcing MFA can be **implementation evidence**. Testing relevant principal types and login paths enables evaluating effectiveness within scope.

## 4. Requirement sources: Laws, contracts, standards, and policies

Mapping sources have differing natures and should not be merged into "one security checklist."

| Source | Common Nature | How to Determine Scope |
|---|---|---|
| **Laws/regulations** | Obligations potentially mandatory per legal authority and applicability conditions. | Territory, role, activity, data type, active regulations. |
| **Contracts/DPA** | Inter-party obligations per agreement. | Service, data type, clauses, SLA, partners, deadlines. |
| **Certifiable standards** | Evaluation criteria within a specific certification scope and version. | Scope statement, assets, ISMS, assessment method. |
| **Practice frameworks** | Structured control/recommendation sets selectable by an organization. | Profile, control baseline, and risk assessment. |
| **Assurance reporting criteria** | Criteria set for a specific audit/report. | Reporting period, system description, and applicable criteria. |
| **Internal policies** | Rules issued by the organization. | Enterprise-wide or specific systems/teams. |
| **Customer/industry requirements** | Commitments or sector/partner-specific rules. | Contracts, products, transaction types, and jurisdiction. |

For example, a **logging control** may support internal assessment criteria and several frameworks, yet this similarity **does not automatically satisfy every legal requirement**. Some sources have dedicated conditions on deadlines, storage locations, data subject rights, certifications, audits, or incident notification.

### 4.1. Commonly referenced criteria sets

Depending on the program, an organization may consider **ISO/IEC 27001 and Annex A controls**, **NIST SP 800-53**, **SOC 2 Trust Services Criteria**, **PCI DSS**, **CIS Controls**, alongside relevant laws and contractual clauses.

When mapping:

- Record the **exact name, edition/version, issuing body, effective period/conditions**—do not lump versions under a self-invented ID.
- Distinguish **ISO/IEC 27001 management system requirements** from controls selected in the Statement of Applicability and specific assessment activities.
- Distinguish the **NIST SP 800-53 control catalog** from baseline selection decisions and the organization's actual legal obligations.
- Distinguish **SOC 2 criteria** from the concrete controls and system description during the reporting period.
- Distinguish **PCI DSS** from cardholder data environment scope and inter-party responsibilities under applicable card programs.
- Do not assert that a control label or "mapped to framework" equals **certification**, **audit opinion**, or **legal conclusion**.

Examples in this lesson are **educational models**, not substitutes for checking authoritative document versions and consulting legal/compliance owners.

## 5. Applicability: Determining which requirements actually apply

The first step is not attaching controls to requirements, but deciding **whether a requirement applies**, **where**, **when**, and **in what role**.

### 5.1. Scope dimensions to examine

- **Legal entity and jurisdiction:** which legal entity, which region/location, operating in what role.
- **Products/services and business processes:** payment services, IAM, HR, analytics, or internal platforms.
- **Data types and flows:** customer data, employee data, payments, secrets, sensitive data, copies/backups.
- **Asset/technology scope:** accounts, projects, clusters, databases, SaaS tenants, endpoints, and external services.
- **Ownership:** self-operated assets, managed services, vendors, or shared responsibility.
- **Time:** effective start date, audit period, policy or contract changes.
- **Specific conditions:** revenue thresholds, activity types, subject counts, justified exemptions if provided by source.
- **Trust boundaries:** which governance zones data crosses, who can access and modify data.

Do not make legal determinations based solely on a framework's name. For legal/regulatory requirements, applicability conclusions must be confirmed by legal/compliance owners with saved rationale; for standards, the **officially approved assessment scope** must be defined.

### 5.2. Sample applicability register

| Requirement | Scope | Status | Required Basis |
|---|---|---|---|
| `REQ-IDM-01` – privileged access control | Production IAM and admin cloud accounts | APPLICABLE | Asset inventory, risk profile, scope decision. |
| `REQ-LOG-02` – log admin actions | Services with production admin privileges | APPLICABLE | Audit scope and control objective. |
| `REQ-PRIV-03` – protect regulated data class | Services processing qualifying datasets | PENDING_APPLICABILITY | Data inventory, legal/privacy review. |
| `REQ-SUP-04` – contractual vendor requirements | Vendor A processing in-scope data | APPLICABLE | Contract, data flow, vendor registry. |
| `REQ-X-05` – criteria for out-of-scope system | Asset B outside assessment period scope | NOT_APPLICABLE | Approved scope statement and rationale. |

**NOT_APPLICABLE does not mean "do not want to implement."** It must have verifiable justification, owner acceptance, and re-review when assets, data, or requirements change.

### 5.3. Preserving source semantics

When normalizing, retain **the source and exact text authorized for use**, avoiding excessive verbatim quoting in general documents where copyright/contractual limits apply. Use internal requirement IDs and links/references to governed texts instead of rewriting wording and using it as legal authority.

If a clause contains multiple obligations, split into **atomic assertions** for separate verification while keeping links to the original clause and context. Never split so aggressively as to strip qualifiers like "unless," "within scope," "risk-based," or "per agreement."

## 6. Normalizing requirements into verifiable conditions

A description like "manage access securely" is too broad for a single test. It can be split into:

1. All in-scope admin identities are identified and have an owner.
2. Newly granted privileges must be approved per policy.
3. Privileges are scoped to need and time-bound where appropriate.
4. Privilege changes emit semantically sufficient audit events.
5. Existing privileges are reviewed periodically and invalid rights remediated.
6. Exceptions have approval, expiration, and compensating controls.

However, this split is an **internal control design**, not inherently the sole interpretation of a legal or standard clause.

### 6.1. What fields does a normalized requirement need?

| Field | Content |
|---|---|
| `requirement_id` | Stable internal ID. |
| `source_ref` | Criteria set, version, clause, or contract. |
| `original_intent` | Concise summary faithful to source. |
| `atomic_assertion` | Condition answerable by test/evidence. |
| `applicability_rule` | Applicability conditions and scope. |
| `responsible_owner` | Accountable interpreter/decision maker. |
| `effective_from` / `review_due` | Effective and review milestones. |
| `risk_context` | Consequences if unmet. |
| `testability` | How it can be tested or proven via which sources. |
| `notes_and_interpretation` | Reviewed decisions/limitations, never fabricated. |
| `mapping_version` | Link version and approver. |

Example `REQ-IAM-PRIV-01`:

> Within the scope of production admin principals listed per the approved asset/IAM inventory, privileged access grants must be approved by an authorized party, have audit records, and be reconciled against effective permissions.

This is concrete enough to test; however, if a standard has different criteria, the compliance owner must confirm alignment rather than marking "satisfies all access-control obligations."

## 7. Control taxonomy: From objective to specific implementation

A **control objective** should remain stable as tools change; a **control implementation** describes how the organization executes it per scope.

| Level | Example | Meaning |
|---|---|---|
| Control objective | "All privileged access is accountable and controlled" | What is desired. |
| Canonical control | `IAM-PRIV-01` – grant approval; `IAM-PRIV-02` – access review | Measure applied by the organization. |
| Implementation | Privilege-grant workflow via IAM/ITSM on production accounts | Concrete design. |
| Asset-bound instance | `IAM-PRIV-01@cloud-account-prod-A` | A control on a clear asset/scope. |
| Test | `TST-IAM-PRIV-01` – reconcile grants and approvals | Verification check. |
| Evidence | IAM audit, approval record, effective role snapshot | Observed data. |
| Assessment | `ASMT-2026-041`: PASS/FAIL/UNKNOWN in period | Scoped conclusion. |

One generic control can serve multiple systems, but beware of **implementation differences**. For example, an IAM policy for cloud A does not prove SaaS B enforces least privilege, even if both map to `IAM-PRIV-02`.

### 7.1. Role of the control owner

The control owner should be responsible for:

- Control design and execution scope.
- Data sources proving operation.
- Thresholds, test schedules, and exception handling procedures.
- Approving logic/configuration changes.
- Collaborating with compliance on mapping and residual risk.
- Remediating failed results; supplying re-verification evidence.

The compliance owner is not necessarily the operator of IAM, backups, or logging. Distinguish **accountability for the requirement** from **responsibility for the control**.

## 8. Many-to-many mapping and crosswalk limitations

In practice:

- One requirement may need **multiple controls** to suffice.
- One control may support **multiple requirements** across frameworks/contracts.
- One control must have **multiple implementations** to cover different systems.
- One implementation may have **multiple tests**, yielding different outcomes per asset/period.
- One evidence record may support multiple tests yet **be insufficient** for individual assertions.

### 8.1. Sample mapping table

| Requirement | Canonical Control | Implementation / Scope | Test | Evidence |
|---|---|---|---|---|
| `REQ-AC-01` – access matches function | `IAM-LP-01` – least privilege | Production Cloud IAM | `TST-IAM-LP-01` | Effective permissions snapshot. |
| `REQ-AC-01` | `IAM-REV-02` – access review | IdP/SaaS admin groups | `TST-IAM-REV-02` | Review sign-off and remediation. |
| `REQ-AUD-03` – trace admin actions | `LOG-AUD-01` – audit events | IAM/cloud/Kubernetes API audit | `TST-LOG-AUD-01` | Event samples, source coverage. |
| `REQ-AUD-03` | `LOG-INT-02` – log protection | Central audit sink | `TST-LOG-INT-02` | Retention, ACL, integrity tests. |
| `REQ-BCM-04` – data recovery | `BKP-RST-01` – restore testing | Data platform | `TST-BKP-RST-01` | Restore job, data integrity, RPO. |
| `REQ-BCM-04` | `IAM-DR-02` – emergency access | DR account/region | `TST-IAM-DR-02` | Break-glass drill, audit evidence. |

In the example above, `REQ-AUD-03` needs both **log generation** and **log protection and retrievability**. Having 10,000 audit events without proving tamper/deletion resistance, missing cluster coverage, or failing retention policy prevents concluding the overall requirement is met.

### 8.2. Crosswalks do not equal legal equivalence

A crosswalk between frameworks usually indicates only that two criteria have **related objectives**. It does not prove:

- Identical obligation language.
- Identical asset/data scope.
- Identical control frequency and evidence.
- Identical assessment period and confirming authority.
- Satisfaction of all exception conditions.

Therefore, each `requirement → control` edge should specify a relationship level:

- `FULL_COVERAGE_CANDIDATE`: by design analysis, the control or control set is expected to cover the entire assertion.
- `PARTIAL`: satisfies only part; other controls needed.
- `SUPPORTING`: provides supporting evidence or measures, does not directly prove the requirement.
- `NOT_EQUIVALENT`: similar terminology, not interchangeable.
- `REQUIRES_INTERPRETATION`: requires compliance/legal reviewer to determine semantics.

Even `FULL_COVERAGE_CANDIDATE` remains only a **design-mapping conclusion**. Actual compliance requires passing implementation and testing within scope.

## 9. Traceability graph and mapping rules

```mermaid
flowchart LR
    S1["Framework / contract A"] --> R1["REQ-A"]
    S2["Framework / contract B"] --> R2["REQ-B"]
    R1 --> C1["IAM-PRIV-01"]
    R1 --> C2["LOG-AUD-01"]
    R2 --> C2
    R2 --> C3["LOG-INT-02"]
    C1 --> I1["IAM production instance"]
    C2 --> I2["Cloud/K8s audit instance"]
    C3 --> I3["Protected log sink"]
    I1 --> T1["Approval & privilege test"]
    I2 --> T2["Audit coverage test"]
    I3 --> T3["Integrity/retention test"]
    T1 --> E1["Evidence with scope/time"]
    T2 --> E2["Evidence with scope/time"]
    T3 --> E3["Evidence with scope/time"]
    E1 --> A["Assessment"]
    E2 --> A
    E3 --> A
```

A mapping system should ensure:

1. **No dangling links:** every source/target ID exists or is marked as a governed external reference.
2. **Correct direction:** controls support requirements, never replace requirements.
3. **Intersecting scope:** control instances must fall within the requirement's scope.
4. **Clear versioning:** changing a source version may invalidate old mappings.
5. **Defined coverage levels:** FULL/PARTIAL/SUPPORTING never automatically generate PASS.
6. **Current tests:** evidence must match timeframe, case, and test sample.
7. **Reviewer governance:** mapping designer and conclusion approver have clear roles.
8. **Reverse traceability:** from a security finding, identify which requirements/controls are impacted.
9. **Change impact:** when modifying/replacing a control, know which requirements need revalidation.
10. **No inference from a single control instance:** one passing account does not make all accounts pass.

## 10. Structured data template for compliance mapping

The YAML example below is a **simulated schema** for learning data design, not a mandatory GRC tool format or a statement on a specific standard.

```yaml
mapping_id: CMP-MAP-2026-003
mapping_version: "1.0.0"
program: "SECURITY_SECURITY_ASSURANCE"
scope:
  environment: production
  assets:
    - cloud-account-prod-a
    - cluster-prod-a
  assessment_period:
    start: "2026-10-01"
    end: "2026-11-30"

sources:
  - source_id: "internal-policy-access-v3"
    source_type: "internal_policy"
    version: "3.0"
    effective_from: "2026-09-01"
    owner: compliance-team

requirements:
  - id: REQ-IAM-PRIV-01
    source_ref: "internal-policy-access-v3/privileged-access"
    assertion: "Privileged access grants are approved and audited"
    applicability: APPLICABLE
    asset_scope: [cloud-account-prod-a, cluster-prod-a]
    interpretation_owner: compliance-team

controls:
  - id: IAM-PRIV-01
    objective: "Privileged access grants must have approval"
    owner: iam-platform
  - id: LOG-AUD-01
    objective: "Every successful privilege grant leaves an audit trail"
    owner: security-logging

mappings:
  - requirement_id: REQ-IAM-PRIV-01
    control_id: IAM-PRIV-01
    relationship: PARTIAL
    rationale: "Covers approval but does not yet prove audit"
    reviewer: compliance-team
  - requirement_id: REQ-IAM-PRIV-01
    control_id: LOG-AUD-01
    relationship: PARTIAL
    rationale: "Covers audit trail but does not yet prove approval"
    reviewer: compliance-team

control_instances:
  - id: IAM-PRIV-01@cloud-account-prod-a
    control_id: IAM-PRIV-01
    asset_id: cloud-account-prod-a
    implementation_owner: iam-platform
    implementation_status: DEPLOYED
  - id: LOG-AUD-01@cluster-prod-a
    control_id: LOG-AUD-01
    asset_id: cluster-prod-a
    implementation_owner: security-logging
    implementation_status: DEPLOYED

tests:
  - id: TST-IAM-PRIV-01
    control_instance: IAM-PRIV-01@cloud-account-prod-a
    expected: "All privileged grants in population have valid approval"
    evidence_ref: "evidence://cmp/iam-grant-review"
    result: PENDING_VALIDATION
  - id: TST-LOG-AUD-01
    control_instance: LOG-AUD-01@cluster-prod-a
    expected: "Grant event contains actor, target, outcome, and reaches sink"
    evidence_ref: "evidence://cmp/cluster-audit-check"
    result: PENDING_VALIDATION

overall_assessment:
  requirement_id: REQ-IAM-PRIV-01
  status: UNKNOWN
  reason: "Not all control instances and in-scope assets have been tested"
  reviewer: compliance-team
```

The `evidence://` paths are illustrative notation only. `DEPLOYED` is not `PASS`; `PENDING_VALIDATION` does not prove tests ran. The `UNKNOWN` conclusion in the example reflects that some control instances and assets have not yet been evaluated.

### 10.1. What errors does schema design avoid?

- Do not merge `source_ref` with `control_id`, because sources and controls have separate lifecycles.
- Do not save `compliant: true` on a requirement if `scope`, `assessment_period`, and `evidence_refs` are missing.
- Do not derive a regulation's version from a custom filename; require a verified publishing source.
- Do not store raw logs or secrets directly inside mapping files; use authorized references.
- Do not let `NOT_APPLICABLE` and `EXCEPTION_APPROVED` count as passing by default.
- Do not delete old mappings upon version upgrades; retain change history to reconstruct past period conclusions.

## 11. Worked example: Mapping privileged management requirements

Suppose internal policy requires:

> "Production administrative privileges must be granted per authority, audited, and reviewed."

Start with three assertions:

| Assertion | Control | Verification Check | Expected Output |
|---|---|---|---|
| `A1`: new privileges have valid approval | `IAM-PRIV-01` | Reconcile grant history with tickets/approvals | No unapproved grants in scope. |
| `A2`: changes are audited | `LOG-AUD-01` | Perform controlled test grant, inspect event and pipeline | Actor/target/time/outcome accurate, event reaches sink. |
| `A3`: privileges are reviewed periodically | `IAM-REV-02` | Reconcile population and review records | Owner sign-off and remediation of invalid privileges. |

### 11.1. Evidence sources

- **IAM API:** effective roles, group membership, access keys, trust policies.
- **Change management:** approval, approver, timestamp, target, scope.
- **Audit events:** privilege grant/revoke actions, actor, outcome, event time.
- **Review records:** periodic confirmations, exceptions, findings, and treatment status.
- **Coverage inventory:** required set of principals, accounts, tenants, and environments.

Do not check only tickets; check **effective permissions**. A ticket approved for `read-only` does not legitimize an `admin` role. A `requested` event also does not prove a privilege was assigned; verify the source's exact `committed/created` semantics.

### 11.2. Selecting population and test sample

Suppose during the assessment period there are 120 privileged grants across 8 cloud accounts and 2 Kubernetes clusters.

- Confirm **120 grants is the complete population** for required sources; if a new account lacks logging, the true denominator is unknown.
- Automated checking of all grants can be used when data is reliable, supplemented by risk-based manual sampling.
- If sampling, record sampling method, population, period, sample size, exclusion criteria, and generalization limits.
- If 3 grants lack approval and remain under investigation, **do not mark PASS just because the other 117 grants are valid**.
- If 2 clusters lack auditing, `A2`'s assessment must reflect that blind spot rather than counting only present events.

Final ratings may differ per assertion: A1 FAIL, A2 UNKNOWN, A3 PASS within tested scope. Aggregating to the requirement requires explicit rules, never averaging three statuses like numeric scores.

## 12. Worked example: Logging, data, and retention

A logging requirement is rarely just "turn on logs." It may comprise **event generation**, **mandatory fields**, **protection**, **access restriction**, **retention**, **retrievability**, and **handling pipeline interruptions**.

### 12.1. Mapping by objective

| Objective | Canonical Control | Test/Evidence |
|---|---|---|
| Sensitive actions are audited | `LOG-EVT-01` | Event catalog, positive/negative test, data source coverage. |
| Events do not leak secrets | `LOG-PRIV-02` | Schema allowlist, event sampling, and redaction. |
| Logs protected from tampering/deletion | `LOG-INT-03` | Sink IAM, append-only/retention controls per platform. |
| Logs available for investigation | `LOG-AVL-04` | Ingestion lag, heartbeat, search/read test. |
| Retention aligns with obligations | `LOG-RET-05` | Live config and retention test per event group. |
| Audit queries are access-controlled | `LOG-ACC-06` | Effective read permissions and query access audit. |

If a criterion mandates retention for a specific duration, **do not borrow that duration from another framework or industry habit**. The requirement owner must identify the version, applicability conditions, and save the source. A control may need to support **multiple retention tiers**, varying by event and data type.

### 12.2. Privacy and data minimization

A logging mapping must consider both security and privacy. For instance, increasing log capture can conflict with the goal of **not collecting secrets and unnecessary personal data**. Thus, one implementation might support an audit requirement while creating a **new finding** on data minimization if it logs tokens, passwords, or full request bodies.

Accurate mapping must allow one control instance to hold **different evaluations** across different assertions; never hide a new risk because another goal passed.

## 13. Shared responsibility: Cloud, SaaS, and vendors

Compliance criteria may involve systems operated by multiple parties. **Do not assume a vendor fulfills all obligations merely because their product holds a certification.**

### 13.1. Separating responsibility

| Component | Provider Typically Controls | Customer Typically Controls | Customer-Side Evidence |
|---|---|---|---|
| IaaS compute | Certain physical/hypervisor layers per service model. | VM OS, accounts, apps, network configs depending on service. | Hardening state, patches, IAM, audits. |
| Managed database | Part of service operations and infrastructure. | Data, access, selectable backup/retention configs. | Access grants, data protection settings, restore tests. |
| SaaS | Platform and certain internal security controls. | Tenant configs, identities, data, integration scopes. | Tenant settings, audit exports, vendor assurance review. |
| Cloud KMS | Key management service infrastructure. | Key policies/permissions, rotation design per capability. | Effective IAM, key access and restore tests. |
| Managed Kubernetes | Part of control plane per contract. | Namespaces, workloads, RBAC, network policies, images. | Cluster audit, policy tests, running PodSpecs. |

This table is directional only; **actual division of responsibility must rely on service type, configuration, contracts, and provider documentation**.

### 13.2. Mapping third-party evidence

An independent assessment report from a provider can support conclusions for the **control portion they operate**, provided:

- Service scope, regions, and reporting period align.
- Tested criteria match the assertion being proven.
- Exceptions, limitations, subservice organizations, or user entity controls are addressed.
- Post-report-period changes are examined.
- Customer still fulfills **complementary user entity controls** or responsibilities specified in applicable documents.

Do not extrapolate a cloud provider certification into PASS for your own tenant IAM or application security. If a vendor fails to supply required evidence, record limited assurance, seek alternate proof methods, or govern the risk.

## 14. Control testing: From checklists to reproducible checks

A valuable test must explicitly document:

1. **Assertion:** what is claimed to be true?
2. **Scope/population:** assets, principals, transactions, data groups, assessment period.
3. **Procedure:** approved command/query or review procedure.
4. **Expected state:** passing criteria defined prior to observation.
5. **Observed state:** actual results and evidence.
6. **Tester/reviewer:** who executed and who approved the conclusion.
7. **Limitations:** test sample, missing data, stale timestamps, non-applicable conditions.
8. **Finding/remediation:** if unmet, actions and retest date.

### 14.1. Cloud IAM test example

Suppose the assertion is: "All production service principals with administrative rights must have an owner and business justification."

Check:

- Pull inventory of **all** service principals across production accounts.
- Compute **effective** permissions, not just directly attached roles.
- Join owner registry and approval records from authoritative sources.
- Flag rights lacking owners, departed owners, expired approvals, or excess scope.
- Verify special-purpose/break-glass cases against policy.
- Create findings for violations, log root causes, and recheck permissions after fixes.

If the IAM API returns a permission error in one account, do not treat that account as "no admins"; mark `UNKNOWN` for that account and resolve evidence collection.

### 14.2. Design testing differs from operating effectiveness

A control may be designed as "all privilege grants are approved via ITSM." Yet if administrators can assign roles directly via cloud APIs bypassing ITSM, the design may be inadequate or operation unmonitored. Tests must cover **execution paths outside the happy path** and special actor groups.

Never use a single ITSM configuration screenshot as sole proof that all real changes went through approval.

## 15. Evidence: Data quality determines conclusion quality

An evidence object should answer: who collected it, from where, when, what it covers, what it contains, how reliable it is, and whether the check can be reproduced?

### 15.1. Quality dimensions

| Dimension | Question |
|---|---|
| **Relevance** | Does the evidence directly support the assertion and control under review? |
| **Scope** | Are account, tenant, app, data, and timeframe exact? |
| **Completeness** | Did the source cover the full population, event types, regions, and change paths? |
| **Correctness** | Are schema, event outcome, query semantics, and source accurate? |
| **Timeliness** | Is evidence fresh enough given volatility and review schedules? |
| **Integrity** | Is evidence protected from unauthorized alteration/deletion, with hashes/chain of custody if needed? |
| **Reproducibility** | Are queries, versions, input scopes, and methods preserved to repeat the check? |
| **Independence** | Does the result rely solely on assertions by the control operator? |
| **Privacy** | Does it contain only necessary data with appropriate access controls? |
| **Lineage** | Can it trace back to source records, transformations, and reviewers? |

### 15.2. Design, operational, and outcome evidence

- **Policy/documentation:** shows commitment and guidance; does not prove execution.
- **Configuration snapshot:** shows configured state at one point; does not prove continuous operation.
- **Audit event:** proves an action was recorded per event semantics; does not automatically prove all actions were logged.
- **Test output:** proves behavior under test conditions; staging does not automatically prove production.
- **Review sign-off:** proves a review decision occurred; must inspect population, findings, and follow-up.
- **Independent assessment:** boosts confidence within report scope and period; does not replace examining subsequent changes.

A control that was `PASS` last week may lose effectiveness after an IAM policy edit. Mappings must include **freshness rules** and revalidation triggers.

### 15.3. Protecting the evidence repository

Store evidence in an access-controlled repository with retention, access auditing, integrity checks, and lookup by ID. Never place plaintext secrets, API keys, credentials, unnecessary personal data, or raw customer exports inside general mapping documents. Evidence references should point to suitably protected storage.

**Do not create an "evidence.md" file claiming checks were run if data has not actually been collected**; missing pieces belong in `PENDING` or `UNKNOWN`.

## 16. Automated checks, policy-as-code, and continuous compliance

Automation detects **configuration drift** and gathers structured evidence at scale. However, automation excels at API/telemetry-measurable conditions; it cannot fully evaluate legal validity, approval quality, or personnel decisions.

### 16.1. Checks suitable for automation

- Critical assets have logging enabled and forward events to protected sinks.
- Cloud storage blocks public exposure outside baseline.
- Identities enforce MFA per policy and appropriate principal types.
- Key/secret access policies have proper scopes, owners, and lifecycles.
- Deployments use approved artifacts and runtime security configurations.
- Backup/replication settings are enabled, with active restore-test schedules.
- Network rules do not open prohibited flows.
- Change workflows have matching records, approvals, and audits.
- Fresh evidence is collected within permitted windows and rules report healthy status.

### 16.2. Check pseudocode example

```text
INPUT:
  requirement, approved_scope, asset_inventory,
  control_instances, evidence_records

assert approved_scope is current
for each in-scope asset:
    required_controls = mapping(requirement, asset)
    for each control in required_controls:
        if implementation is missing:
            record FAIL_OR_GAP with reason
        elif evidence_source is unhealthy or evidence is stale:
            record UNKNOWN with data_quality_issue
        else:
            observed = evaluate_control_test(control, asset)
            record observed PASS/FAIL with evidence reference

aggregate only with approved rules:
  - unresolved required FAIL -> requirement cannot be PASS
  - unresolved required UNKNOWN -> conclusion is limited/UNKNOWN
  - approved exceptions remain separately visible
  - every result records scope, rule version and checked_at
```

This is **educational pseudocode**, not executable code. The `FAIL_OR_GAP` status in the first branch should be refined per policy: missing mandatory control may be `FAIL`; inability to check existence may be `UNKNOWN`.

### 16.3. Policy-as-code in CI/CD and runtime

Pre-deploy checks can verify:

1. Does IaC contain network rules and IAM policies matching baseline?
2. Does the deployment carry approved admission/security configs?
3. Are required audits and observability declared?
4. Are post-deploy drift or policy violations detected?
5. Are approved exceptions scoped and time-bound properly?
6. Do check results link commits, image digests, pipeline runs, and asset inventory?

A **CI check PASS** proves pipeline configurations satisfied configured rules; it does not prove the **runtime environment** was not altered manually. Post-deployment live checks and drift monitoring are needed.

### 16.4. Do not automate legal conclusions

Where laws/contracts contain clauses dependent on context, interpretation, and data subject rights, tools can **collect and attach evidence**, but concluding full organizational compliance must pass through review with proper expertise and authority. Never let a rule engine replace those responsible for legal judgment.

## 17. Example query linking requirements, controls, and evidence

Suppose an internal system maintains normalized tables:

- `requirements`: `requirement_id`, `applicability`, `source_version`.
- `requirement_control_links`: `requirement_id`, `control_id`, `relationship`.
- `control_instances`: `control_instance_id`, `control_id`, `asset_id`.
- `control_test_results`: `control_instance_id`, `status`, `checked_at`, `evidence_ref`.

The **illustrative** PostgreSQL query below merely lists control instances and their latest recorded tests, **without generating an aggregated compliance conclusion**:

```sql
WITH latest_tests AS (
    SELECT
        control_instance_id,
        status,
        checked_at,
        evidence_ref,
        ROW_NUMBER() OVER (
            PARTITION BY control_instance_id
            ORDER BY checked_at DESC
        ) AS rn
    FROM control_test_results
)
SELECT
    r.requirement_id,
    r.source_version,
    l.control_id,
    l.relationship,
    ci.asset_id,
    t.status AS latest_test_status,
    t.checked_at,
    t.evidence_ref
FROM requirements AS r
JOIN requirement_control_links AS l
  ON l.requirement_id = r.requirement_id
LEFT JOIN control_instances AS ci
  ON ci.control_id = l.control_id
LEFT JOIN latest_tests AS t
  ON t.control_instance_id = ci.control_instance_id
 AND t.rn = 1
WHERE r.applicability = 'APPLICABLE'
ORDER BY r.requirement_id, l.control_id, ci.asset_id;
```

**Important limitations:**

- `LEFT JOIN` surfaces controls lacking instances or instances lacking tests, yet **asset scope** must be checked; this illustrative query does not join inventory and thus cannot fully detect missing required assets.
- `ROW_NUMBER()` picks the most recent test, but "latest" does not guarantee "still valid" or reviewer-approved.
- One control can have multiple test types; taking a single result may miss assertions.
- `source_version` does not self-validate that the source remains effective; register and applicability assessment are needed.
- Differences in asset scope and mapping relationships require separate approved aggregation logic.
- Evidence references must be verified for access permissions and integrity; a value existing in a table does not prove the file exists.

## 18. Control gaps, exceptions, and compensating controls

A mapping program provides value when it **exposes gaps**, rather than merely turning reports green.

### 18.1. Different types of gaps

| Gap | Description | Action |
|---|---|---|
| **Applicability gap** | Unclear if requirement source applies. | Legal/compliance review. |
| **Mapping gap** | Requirement applies but lacks sufficient linked controls. | Threat/control analysis and add links. |
| **Design gap** | Control design does not cover the assertion. | Fix objective/process/architecture. |
| **Implementation gap** | Control is not deployed on a required asset. | Deploy and verify runtime. |
| **Operating failure** | Control exists but fails to operate as expected. | Open finding, remediate, and retest. |
| **Evidence gap** | Missing or insufficient reliable evidence. | Fix data source and test method. |
| **Scope gap** | Missing account/region/tenant/asset in assessment. | Update inventory and re-assess. |
| **Freshness gap** | Evidence is stale after changes. | Re-collect and retest. |
| **Ownership gap** | No accountable party assigned. | Assign owner and escalate. |
| **Third-party gap** | Vendor responsibility lacks sufficient evidence. | Request assurance, compensating tests, govern risk. |

### 18.2. Exception differs from NOT_APPLICABLE

- **NOT_APPLICABLE:** requirement does not apply per justification and scope.
- **EXCEPTION_APPROVED:** requirement applies, but a deviation is accepted by authorized personnel per policy, usually time-bound with mitigating measures.
- **COMPENSATING_CONTROL:** alternate measure helping reduce risk when the original control cannot be used; equivalence must be assessed **per requirement source**.
- **RISK_ACCEPTED:** risk governance decision within organizational bounds; **does not automatically erase legal or contractual obligations**.

Do not claim a substitute control is valid against a standard/contract requiring a formal approval procedure if that procedure has not been verified.

### 18.3. Exception record template

```yaml
exception_id: EXC-CMP-2026-012
requirement_id: REQ-LOG-RET-02
control_instance: LOG-RET-05@legacy-app
scope:
  application: legacy-app
  environment: production
reason: "Current storage repository does not support target policy design"
risk:
  confidentiality: medium
  integrity: medium
  availability: low
compensating_measures:
  - "Forward logs to protected central collector"
  - "Weekly independent retention check"
approval:
  status: PENDING
  authority: compliance-risk-owner
expires_at: "2027-01-31"
remediation_owner: logging-platform
target_fix: "2027-01-15"
verification:
  test_id: TST-LOG-RET-05
  status: PENDING_VALIDATION
```

This is simulated data. `approval.status: PENDING` means **not yet approved**, not a valid exception. An `expires_at` field is meaningful only when actual approval and expiration tracking exist.

## 19. Assessing coverage and metrics

Measurement must separate **mapping coverage**, **control deployment**, **test coverage**, and **operating effectiveness**.

### 19.1. Useful ratios

| KPI | Predefined Calculation | Note |
|---|---|---|
| **Applicability review coverage** | Requirements reviewed for applicability / total requirements in applicable sources. | Unreviewed is not `NOT_APPLICABLE`. |
| **Mapping coverage** | Applicable assertions with reviewed mapping / total applicable assertions. | Full mapping does not prove control passes. |
| **Control implementation coverage** | Required control instances deployed / total required instances. | Missing inventory/scope definition skews denominator. |
| **Evidence availability** | Assertions/tests with valid evidence / total applicable. | File presence does not mean sufficient evidence quality. |
| **Test execution coverage** | Required tests with outcomes in period / total required tests. | Distinguish `PASS`, `FAIL`, `UNKNOWN`. |
| **Effective control coverage** | Control instances passing appropriate checks / total verified instances. | Do not drop `UNKNOWN` from overall reporting. |
| **Requirement assessment coverage** | Applicable requirements with reviewer conclusions / total applicable. | Conclusion can be `FAIL`, not just `PASS`. |
| **Unknown/exception aging** | Number of overdue findings/`UNKNOWN`/exceptions. | Do not hide insufficient-evidence items. |
| **Evidence freshness** | Share of evidence within accepted cycle. | Cycles vary by risk. |
| **Change-to-revalidation lag** | Time from impactful change to updated test/mapping. | Do not measure only when tickets exist. |
| **Remediation verification time** | From finding to passing retest. | Closing a ticket is not verification. |

### 19.2. Interpretation example

Suppose within a scope there are 100 atomic assertions:

- 90 are assessed applicable, 10 determined `NOT_APPLICABLE` with justification.
- Of the 90 applicable, 80 have reviewed mappings.
- Of the 80 mapped, 65 had tests executed in the period; not every test collected full evidence.
- Of the 65, 53 passed, 7 failed, 5 remain inconclusive due to missing data.

Reporting can state:

- **Mapping coverage:** 80/90 = **88.9%**.
- **Test execution coverage within applicable scope:** 65/90 = **72.2%**, including tests yielding `UNKNOWN`; evidence sufficiency must be measured separately.
- **Pass rate among assertions with clear outcomes (PASS/FAIL):** 53/(53+7) = **88.3%**, yet this **is not the overall compliance rate**.
- **At least 10 applicable assertions still lack mappings** and 5 tests lack sufficient evidence; these groups must be surfaced explicitly.

Do not use 53/60 to declare "88.3% of the organization is compliant" while 30 applicable assertions lack evidence/conclusions. Final aggregation must follow approved obligations and evaluation methodologies; no single averaging formula fits all frameworks.

## 20. Freshness, version changes, and mapping drift

Compliance mappings must be **versioned** because both requirement sources and technical environments evolve.

### 20.1. Changes that must trigger review

- Laws, guidance, or contractual requirements are amended, take effect, or expire.
- The organization adds legal entities, markets, data classes, services, or processing methods.
- Frameworks update versions; controls are renumbered, split, or merged.
- New cloud accounts, tenants, Kubernetes clusters, or SaaS apps enter production.
- Changes to IAM/SSO, logging, backup, encryption, CI/CD, or vendor dependencies.
- A control implementation changes owner, alters design, or is disabled.
- Evidence pipelines stop sending or schemas change, causing false `PASS` tests.
- Audit findings, incidents, or DR exercises uncover an execution path missing from the mapping.
- An exception expires or a compensating control's effectiveness changes.

### 20.2. Change impact workflow

```text
Change detected (requirement / architecture / control)
               ↓
Identify affected source versions, assets, data and mappings
               ↓
Review applicability and interpretation
               ↓
Assess control design and implementation delta
               ↓
Update tests and evidence requirements
               ↓
Collect/replay evidence, run scoped validation
               ↓
Approve new mapping version and retain previous lineage
               ↓
Update dashboard, findings, owners and next review
```

Do not automatically carry over all links from an old framework version to a new version merely because **IDs or names look similar**. There may be new criteria, split requirements, altered conditions, or different assessment scopes. Run a **version gap analysis** and obtain reviewer approval.

### 20.3. Checking conflicts across sources

Sources may impose differing requirements on log retention, data deletion, access control, or reporting. Investigate scope, legal/contractual precedence, and technical designs satisfying both concurrently where possible, rather than arbitrarily picking the lightest criterion.

For example, minimum audit retention and personal data minimization principles may apply concurrently to different scopes. Design requires data classification, minimal collection, access limits, event-type retention, and exception handling. When legal conflicts arise or applicability is unclear, escalate to **legal/privacy/compliance owners**; never solve with a simplistic mapping rule.

## 21. Audit preparation and continuous assurance

### 21.1. Evidence package for a requirement

An evidence package should include:

1. `requirement_id` and source/version, applicability decision.
2. Approved scope and assessment period.
3. Mapping links and rationale, owner/reviewer.
4. Control objective and implementation IDs/versions.
5. Test plan: assertion, population, sampling, expected state, procedure.
6. Evidence references: source, timestamps, integrity, access permissions, freshness.
7. Individual test results, data quality, and deviations.
8. Findings/exceptions, remediation, approvals, and retests.
9. Reviewer-signed conclusion, limitations, and next review.

The goal is reducing end-of-period screenshot scrambles and increasing the ability to **reproduce conclusions accurately from system records**.

### 21.2. Controls can change after an audit snapshot

If an audit report closes at a point in time, passing during that period does not mean today's state still passes. Continuous assurance needs to track:

- **Current state:** configs, permissions, health, audit coverage, latest tests.
- **Historical state:** results from reporting periods needing preservation.
- **Change events:** who changed what, when, impacting which mappings/tests.
- **Evidence freshness:** whether revalidation thresholds have been exceeded.
- **Finding lifecycle:** new, remediating, awaiting check, closed post-recheck.

Do not overwrite old conclusions when a new rule spots a flaw; retain the timeline and explain when the control drifted to aid investigation.

### 21.3. Risk-based periodic reviews

Rapidly changing controls like IAM grants, logging, and public network exposure generally need tighter telemetry/check cadences than stable manual policies. Cadence results from **risk, obligation, data sources, and system volatility**; no single cycle suits all controls.

## 22. Case study: Mapping compliance for a cloud SaaS service

**Hypothetical context:** an enterprise provides a reporting platform, running APIs on cloud managed Kubernetes and using a SaaS identity provider. Customer data resides in a managed database, encrypted; the system exports reports via object storage. The enterprise undergoes an assessment against **internal policies and contractual criteria** on access, auditing, backups, and incident response.

### 22.1. Objectives and scope

Hypothetical objectives:

- `REQ-01`: production admin accounts have least privilege and approval.
- `REQ-02`: privilege changes and sensitive accesses are audited.
- `REQ-03`: data is protected at rest and in transit per policy.
- `REQ-04`: backups and recovery meet BIA targets.
- `REQ-05`: critical vendor security incidents have notification channels and response procedures.

Scope covers production cloud accounts, clusters, managed DB, SaaS IdP, storage, logging sink, and vendor integrations. Staging systems or other products are not assumed in scope without an explicit decision.

### 22.2. Initial mapping table

| Requirement | Control Instances | Target Evidence |
|---|---|---|
| `REQ-01` | IAM-PRIV-01@cloud, IAM-REV-02@IdP | Effective roles, approvals, review records. |
| `REQ-02` | LOG-EVT-01@cluster, LOG-EVT-01@cloud, LOG-INT-03@sink | Audit canary, source coverage, sink protections. |
| `REQ-03` | DATA-ENC-01@DB, NET-TLS-02@API, KEY-ACC-03@KMS | Encryption config, TLS tests, key IAM. |
| `REQ-04` | BKP-RST-01@DB, DR-IAM-02@recovery-region | Restore drill, data integrity, RTO/RPO. |
| `REQ-05` | TPA-INC-01@IdP, IR-COORD-02@organization | Contract contacts, tabletop, response log. |

### 22.3. Hypothetical test results

- Cloud account A has 1 privileged service principal lacking a current owner: **REQ-01 FAIL in this asset**.
- Kubernetes auditing is enabled, yet a new cluster fails to forward events to the sink: **REQ-02 FAIL/UNKNOWN across verified vs. unobserved parts**.
- Database encrypts at rest, yet the key policy grants broader access than baseline: **REQ-03 cannot fully PASS**.
- Backup jobs report success, yet end-of-period restore drill fails to decrypt in recovery region due to missing KMS permissions: **REQ-04 FAIL**.
- IdP vendor has last period's assurance report, yet backup security contact left the company and tabletop remains untested: **REQ-05 PENDING/FAIL per test criteria**.

### 22.4. Why does a "100%" mapping still fail compliance?

Even if all 5 requirements have at least one control ID in the table—dashboard **mapping completeness = 100%**—nevertheless:

1. Real cloud privilege violations exist.
2. Auditing lacks coverage on the new cluster.
3. Encryption isn't just toggling a feature; key permissions matter.
4. Backup does not prove restore capability.
5. Old vendor assurance artifacts do not replace testing live incident routes.

The conclusion must be **mapping has been built**, yet **operating effectiveness and evidence have gaps**; unmet requirements need findings, owners, and rechecks. This prevents turning compliance into a "connect-the-lines exercise."

### 22.5. Sample remediation plan

| Finding | Owner | Action | Recheck |
|---|---|---|---|
| Privileged principal lacks owner | IAM team | Verify need, reduce/revoke privilege, fix owner registry. | Effective IAM, approval, and audit. |
| Cluster audit not reaching sink | Platform + logging | Fix collector/config, check events from new cluster. | End-to-end canary, coverage. |
| Overly broad KMS policy | Security platform | Tighten key policy and review usage paths. | IAM effective access, encryption test. |
| Restore failure | Data/DR team | Grant proper permissions in recovery region, retry. | Restore, integrity, RTO/RPO. |
| Outdated vendor contact | Vendor management | Update point of contact and test notification route. | Tabletop, acknowledgment record. |

Do not close a finding simply because a PR merged or a vendor replied "fixed." **Observed state** and corresponding checks are required.

## 23. Process for implementing compliance mapping in an organization

A program can execute iteratively:

### Phase A — Standardize sources and scope

1. Assemble requirement source catalog governed by compliance owner.
2. Lock versions, applicability scope, and owners; request legal review where needed.
3. Inventory assets, data, vendors, and business processes.
4. Split requirements into testable assertions without losing semantics.
5. Attach risk/criticality and assessment period.

### Phase B — Design mappings and controls

6. Define canonical controls, IDs, objectives, and execution owners.
7. Create requirement–control links as `FULL/PARTIAL/SUPPORTING` with rationale.
8. Bind control instances to each in-scope asset/tenant/region.
9. Identify shared-control responsibilities with providers.
10. Spot requirements lacking controls, ownerless controls, or mismatched scopes.

### Phase C — Design and execute checks

11. Define test assertions, expected states, populations, methods, cadences, and reviewers.
12. Collect evidence from reliable sources, recording timestamps, versions, and data quality.
13. Run tests in right environments, distinguishing design/deployed/effective.
14. Independently evaluate `FAIL/UNKNOWN/NOT_APPLICABLE/EXCEPTION` per criteria.
15. Record findings, approvals, and actions with accountable owners.

### Phase D — Continuous operation

16. Monitor source version changes, asset scope, configuration drift, and pipeline health.
17. Revalidate impacted links and tests.
18. Check expiring exceptions, reopen findings when new evidence conflicts.
19. Prepare reproducible audit/review packages.
20. Analyze trends, improve coverage, and update threat/risk management programs.

**Final checkpoint:** every report must clearly state **how much is mapped**, **how much is tested**, and **how much is proven met**. Those are three different numbers.

## 24. Practical exercise: Mapping compliance for a payment platform

**Scenario:** an organization manages a transaction application running on cloud, Kubernetes, and managed databases, using a SaaS IdP and a payment gateway vendor. Internal policy states:

- **R1:** production admin privileges must be approved, audited, and reviewed.
- **R2:** transaction data is protected at rest and in transit; key access is controlled.
- **R3:** audit logs for sensitive changes must be complete, protected, and queryable.
- **R4:** backups can be restored and meet BIA-approved RTO/RPO targets.
- **R5:** security incidents from critical vendors must have notification procedures and impact assessments.
- **R6:** all new assets must be brought into scope of relevant controls.

Current information:

| Code | Observation |
|---|---|
| A | Cloud IAM has an admin role assigned via an ownerless group. |
| B | SaaS IdP sends audit logs, yet one login event type lacks actor ID. |
| C | A new Kubernetes cluster has not been onboarded to central logging. |
| D | Database enables encryption at rest, yet DR region lacks KMS key access. |
| E | Backup job reports success; latest restore test failed. |
| F | Payment vendor has last period's security assurance report, yet incident contact route is untested. |
| G | CI pipeline blocks public storage, yet one production bucket was created manually. |
| H | One team mapped all controls to a framework requirement and marked `"fully mapped = compliant"`. |

### 24.1. Tasks

1. Determine scope, requirement sources, and applicability for R1–R6; explain who holds approval authority.
2. Normalize R1 into at least three assertions and design canonical controls for each assertion.
3. Build a **many-to-many crosswalk** linking the 6 requirements to at least 8 controls, explaining `FULL/PARTIAL/SUPPORTING`.
4. Instantiate control instances across cloud accounts, Kubernetes clusters, DB, IdP, and payment vendor.
5. Build a **test matrix**: assertion, population, expected, source, method, cadence, owner, evidence.
6. For A–C, explain why IAM/audits must be assessed on **effective permissions and source coverage**, not merely received event counts.
7. For D–E, distinguish encryption configuration, key access, and restore effectiveness; state appropriate conclusions.
8. For F, define what scope the vendor report can support and what the customer must verify itself.
9. For G, explain why CI policy-as-code PASS does not prove runtime was unchanged.
10. For H, fix KPI aggregation to distinguish mapping, implementation, testing, and compliance assessment.
11. Create an **assessment record** containing requirement, `source_version`, assets, expected/observed, evidence, status, reviewer, finding, and recheck.
12. Write a 150–250 word assurance conclusion stating what was tested, where evidence is insufficient, residual risks, and owners.

### 24.2. Self-assessment hints

- **A:** group membership and effective privilege must be computed, not just direct role bindings.
- **B:** missing actor ID creates a data-quality gap; do not assert audit completeness.
- **C:** new cluster is a scope/telemetry gap; cannot be dropped from the denominator to make dashboards green.
- **D:** data encryption may be enabled yet decryption/restore in DR fails; security and continuity must be evaluated together.
- **E:** backup success differs from restore success; live test result failed.
- **F:** vendor report holds value only within its scope/period; notification route remains untested.
- **G:** runtime config checks, asset discovery, and drift monitoring are needed.
- **H:** `FULL_COVERAGE_CANDIDATE` or `MAPPED` does not mean the requirement holds status `MET`.

A strong solution links **requirement source → applicability → assertion → control → per-asset implementation → test → evidence → assessment → finding/recheck**, while stating legal and technical limitations clearly.

## 25. Common pitfalls

1. **Equating mapped with compliant:** mapping is a design relationship, not evidence of operating effectiveness.
2. **Not locking source/version:** applying old IDs to amended clauses.
3. **Skipping applicability checks:** assigning every requirement to every system or excluding them without justification.
4. **Splitting clauses while stripping conditions:** exceptions and legal contexts get dropped.
5. **Mechanical one-to-one mapping:** many requirements need multiple controls, and one control can serve multiple sources.
6. **Treating framework crosswalks as legal equivalence:** ignoring obligation, scope, and period differences.
7. **Binding controls to product names:** naming a vendor service instead of concrete implementation and scope.
8. **Ownerless controls/tests:** findings appear with nobody to remediate.
9. **Ignoring effective configuration:** IaC and docs diverge from live production.
10. **Not checking coverage denominators:** new accounts/clusters get omitted from scope.
11. **Using screenshots as absolute proof:** lacking tests, populations, timestamps, and source verification.
12. **Conflating design/deployed/effective:** good design does not guarantee good operation.
13. **Stale evidence:** reusing tests from before privilege changes or major releases.
14. **Treating vendor certification as customer PASS:** omitting complementary controls and tenant configurations.
15. **Ignoring data quality:** audit pipelines drop events while dashboards show "zero violations."
16. **Failing to protect evidence:** logs and mapping docs may expose secrets, PII, or topology.
17. **Automating legal assertions:** rule engines lack authority to interpret complex obligations.
18. **Using exceptions as NOT_APPLICABLE:** requirement still applies while risk is masked.
19. **Forgetting exception expiry:** compensating controls or approvals persist indefinitely without re-review.
20. **Calculating PASS rate on tested items only:** hiding untested or `UNKNOWN` items.
21. **Skipping recheck after remediation:** closing tickets instead of proving control effectiveness.
22. **Deleting old mappings when upgrading framework versions:** losing traceability of prior-period conclusions.
23. **Detaching mapping from change management:** environments evolve without updating control links.
24. **Using one aggregation rule for all frameworks:** dropping independent mandatory criteria.
25. **Omitting residual risk and conclusion limits:** readers misunderstand what the assurance report means.

## 26. Summary

**Mapping compliance** is the traceability foundation from **actually applicable requirements** to **owned security controls**, **per-asset implementations**, **tests**, **evidence**, **conclusions**, and **remediation actions**. It enables reusing controls across criteria sets while preserving **source semantics, versions, applicability conditions, and differences across frameworks/contracts/laws**.

Within the `SECURITY_SECURITY_ASSURANCE` program, value lies in the ability to **explain and prove**: why a requirement maps to a control, which assets deploy that control, in which period it was tested, whether evidence is sufficiently reliable, what gaps/exceptions remain, and who is accountable for rechecking. **Having a mapping does not mean compliant; having a control does not mean an effective control; having evidence does not mean sufficient evidence to conclude.** Maintaining that traceability chain continuously and transparently turns compliance assurance into practical risk governance rather than a pre-audit checklist exercise.
