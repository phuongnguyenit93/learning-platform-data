# Selecting Verification Level

## 1. Objective of Selecting a Verification Level

Selecting a verification level is the decision of which set of security requirements a system must satisfy, within what scope, and what evidence is required before a conclusion can be drawn. This decision must be grounded in assets, compromise impact, attack paths, and relevant product commitments.

In the **Verification framework** chapter of module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, the verification level helps translate information security objectives and threat models into concrete, measurable, and verifiable requirements. Results must link with architecture, authentication, authorization, data, logging, recovery, and acceptance criteria in the SDLC.

Three states must be separated clearly:

- **Target level:** the requirement set the project decides to achieve.
- **Verification plan:** how evidence will be gathered for that requirement set.
- **Verified result:** what actually has sufficient evidence on the assessed version and environment.

Writing "target L2" in a backlog does not prove the application has achieved L2. Running a scanner or completing a pentest also does not automatically establish a level if scope and evidence have not been reconciled against each applicable requirement.

This lesson uses **OWASP ASVS 5.0.0** as a versioned example to explain verification levels and profiles. Requirement IDs, scenarios, and decision flows below are illustrative project specifications, not ASVS clauses or mandatory regulations for all organizations.

## 2. Properly Understanding Levels of the Chosen Framework

[ASVS](https://asvs.owasp.org/) is a requirement set for web applications and web services. Profiles must record the version because requirement IDs and content can change; for example, a reference takes the form `v5.0.0-1.2.5`, rather than recording an unversioned ID.

According to [the level explanation in ASVS 5.0.0](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md):

| Level | General Meaning |
| --- | --- |
| L1 | Starting point with minimum requirements, prioritizing basic defense layers |
| L2 | Target for most applications, expanding requirements compared to L1 |
| L3 | Higher requirement set with deeper and harder-to-implement controls |

When selecting a higher level, relevant lower-level requirements and stricter conditions at the chosen level must be addressed. L1 does not default to black-box scanning only; some requirements demand documentation or internal information.

A level is not a percentage of security assurance. Level numbers across different frameworks are also not inherently equivalent. Thus, decisions must state the framework, version, and scope before using a label like L2.

## 3. Separating the Requirement Set from Evidence Collection Methods

Two systems selecting the same level may need different verification methods because their architectures, boundaries, and data differ. Methods must suffice to accurately evaluate requirements, not merely to produce a report.

| Aspect | Question to Answer | Example |
| --- | --- | --- |
| Requirement scope | Which controls and flows apply? | API, admin UI, worker, cache, and partner connections |
| Method | How do we know the control is effective? | Review design decisions, code/config, integration tests, runtime checks |
| Depth | How far and under what conditions do we observe? | Different roles, cross-tenant, error branches, concurrent states |
| Assessor | Who generates and who reviews evidence? | Dev team, dedicated verifier, or independent review per policy |
| Freshness | Is the evidence still valid? | Matches build/config; identity provider or major policy unchanged |
| Result statement | What can be claimed? | Meets specific requirements in scope; lacks evidence for other parts |

Tester independence may be an internal policy requirement driven by risk, not inferred automatically from a level name. Likewise, pentest duration or tool counts are not units convertible into a level.

[OWASP WSTG](https://owasp.org/projects/web-security-testing-guide) supports selecting web testing techniques. Requirements frameworks and methodology guides play complementary roles; projects must connect each technique/evidence piece to the control under evaluation.

## 4. Gathering Inputs for Risk-Based Level Selection

### 4.1. Required Information Groups

| Input Group | What to Determine | Impact on Selection |
| --- | --- | --- |
| Assets and data | Sensitivity, authorized user scope, lifecycle | Consequence severity upon unauthorized read/modify/delete |
| Privileges and actions | Admin, delegation, signing, critical data changes | Blast radius expansion and irreversibility |
| Accessibility | Internet, partner, internal, job/queue, call chains | Subjects and inputs able to touch controls |
| Architectural boundaries | Tenants, services, identity provider, proxy, storage | Controls needing proof across components |
| Adversaries and abuse paths | Goals, motivation, capability, and attack conditions | Scenario types to consider and needed depth |
| Availability / recovery | Disruption impact, data, recoverability | Additional requirements and fault/recovery checks |
| Applicable commitments | Internal policies, contracts, and defined obligations | Floor levels or non-waivable controls |
| Uncertainty | Unclear architecture/data, missing source/config | Conclusion limits and prerequisites before final decision |

[NIST SP 800-30 Rev. 1](https://csrc.nist.gov/pubs/sp/800/30/r1/final) provides risk assessment context to support disposition decisions. In this lesson, the table above is a project intake template; it does not replace the risk methodology chosen by the organization.

"Internal only" is insufficient to pick a low level: compromised accounts, external integrations, or another breached service can still send inputs to the system. "Stores no data" is also insufficient if the service holds privileges to call admin APIs or issue tokens.

### 4.2. Do Not Average Out Severe Risks

A product with many low-sensitivity pages but one production privilege-granting function cannot be treated lightly simply because most endpoints read public data. Impact of the strongest action and the boundaries it can cross must be considered.

If using risk scoring, formulas, weights, and thresholds must be defined and calibrated by the organization. Do not invent a score addition formula and declare it an official mapping table to ASVS. Escalation triggers or additional requirements may be needed whenever a high-consequence capability exists.

Lack of information does not automatically mean low risk. The profile must record assumptions, verification owners, and temporary decision scope. Do not use the absence of evidence for an attack path to claim that path does not exist.

## 5. Process for Selecting Verification Level and Profile

An illustrative process may use these steps:

1. **Lock the target:** services, data flows, environments, and architecture revision to assess.
2. **Identify assets/risks:** describe impact and attack paths, along with unclear conditions.
3. **Check floor levels:** apply requirements from established policies/commitments; resolve conflicts before reducing requirements.
4. **Select baseline:** choose framework, version, and target level with risk rationale.
5. **Build applicability matrix:** distinguish applicable, not applicable, insufficient info, and implementation gaps.
6. **Supplement by context:** add business-domain requirements or controls outside framework scope as needed.
7. **Plan methods/evidence:** specify what to check, where, by whom, on which version, and acceptance conditions.
8. **Record decision and re-evaluation triggers:** assign owners, handle exceptions, and list events invalidating the profile.

```mermaid
flowchart TD
    S[Scope and assets] --> R[Risks and floor level]
    R --> L[Framework, version, target level]
    L --> A[Applicability and supplementary requirements]
    A --> E[Evidence and method plan]
    E --> V[Execute verification]
    V --> D[Conclude by scope and gaps]
    D --> C[Monitor changes and re-evaluate]
    C --> R
```

If resources do not yet suffice for the target level, state the gaps and remediation plan. One can reduce deployment scope, remove high-risk privileges/features, add controls, or accept risk with authority. Do not change the level label merely to fit remaining testing hours without new risk justification.

## 6. Requirements for a Reviewable Decision

### VL-01 — Define Scope and Responsibility Boundaries

**Requirement:** The selection profile must state in-scope components, flows, environments, actors, and boundaries. Components relied upon to enforce controls must have corresponding ways to supply evidence or responsibility contracts.

For example, an API using an external identity provider still needs examination of how the API itself verifies/consumes identities, maps permissions, and handles errors. Do not mark all authentication out of scope just because another party runs the login screen.

**Acceptance Criteria:** Reviewers can identify the API, admin pages, workers, proxies/caches, and related integrations. Parts excluded from assessment are clearly documented along with their impact on whole-system conclusions; no critical path is omitted merely due to lacking an owner.

### VL-02 — Provide Risk Rationale, Floor Levels, and Assumptions

**Requirement:** Target level must be justified by impact, accessibility, privileges, and abuse paths. The profile records identified floor levels, their sources, and assumptions requiring verification. Cost/time are planning constraints that do not reduce incident consequences.

**Acceptance Criteria:** Two reviewers can understand why the same interface type with different privileges leads to different verification needs. An internal system with high privileges or sensitive data is not ranked low simply because it is not public.

### VL-03 — Lock Framework, Version, and Mapping Rules

**Requirement:** Decisions must identify the framework and release used as baseline. Requirement IDs must maintain links to content of that version. When upgrading frameworks, review changes in scope, IDs, and wording before reusing old results.

If the organization maintains a custom framework/profile, state its source and modifications. Do not keep the same standard ID while quietly weakening its meaning and reporting original compliance.

**Acceptance Criteria:** A result or ticket traces to the exact requirement of the exact version. Evidence from another version is inherited only after mapping and suitability assessment, not merely swapping version labels on a report.

### VL-04 — Baseline Does Not Drop Necessary Requirements to Polish Labels

**Requirement:** Mandatory requirements must be derived from the target level and applicability conditions. Do not pick only easy-to-test items and claim level completion. If selecting a subset for phased delivery, accurately describe it as the assessed scope/subset.

Higher-level requirements may be prioritized before completing the full baseline if risk demands. That creates a prioritized project profile, not proof that all requirements of the higher level are met.

**Acceptance Criteria:** Catalog does not omit requirements just because tools are missing or implementation is hard. Unbuilt items remain as gaps/unverified rather than turning into not applicable.

### VL-05 — Applicability Based on Architecture and Actual Behavior

**Requirement:** Every not-applicable decision needs architectural rationale and evidence. Distinguish **N/A**, **not implemented**, **not checked**, and **missing information**. Do not use N/A to mask lack of source, lack of test access, or absent controls.

An API not serving a frontend might not need UI-specific requirements in that scope, yet may still handle cookies, tokens, or be served via proxy to browsers on another path. Applicability must examine actual functions, not just service type names.

**Acceptance Criteria:** N/A rationales can be re-reviewed from current diagrams/configs and contracts. When related features are added, affected N/A decisions are re-evaluated.

### VL-06 — Supplement with Business-Domain and Out-of-Framework Requirements

**Requirement:** Profiles must add controls for specific risks not adequately described by the baseline. Examples such as cross-tenant permissions, sensitive-action approvals, business invariants, platform dependencies, or data recovery must be specified per product.

Operational requirements like backup/restore or pipeline controls may belong to a separate supplementary set. Do not invent fake ASVS IDs for them, nor drop them from the risk model just because they fall outside the chosen framework's scope.

**Acceptance Criteria:** A major risk lacking direct mapping still has an owner, requirement, and verification method. Supplementary sets have distinct names/IDs; conclusions separate the standard baseline from internal requirements.

## 7. Methods, Evidence, and Conclusion Boundaries

### VL-07 — Every Applicable Requirement Has an Appropriate Verification Method

**Requirement:** The plan must specify evidence to gather for each requirement or co-evaluatable group. Combine design/decision review, code/config review, dynamic testing, integration testing, and effective environment checks.

Docs stating "tenant authorization" do not prove requests are actually restricted; an HTTP test does not prove every worker or admin config uses the same control. Observation points must align with boundaries and have concrete acceptance conditions.

Internal evidence plan example:

| Topic | Decisions Needed | Implementation/Behavior Evidence |
| --- | --- | --- |
| Authentication | Subject, identity source, trust context | Verifier config and valid/invalid identity tests |
| Authorization | Actor, action, resource, tenant/delegation | Enforcement point review and authorized/unauthorized tests on relevant paths |
| Data | Sensitive fields, storage/export locations, access rights | Data mapping, config, and tests for zero leakage in responses/exports |
| Logging | Events to record, prohibited data, read/modify rights | Success/failure branch observation, redaction, and retention policy |
| Supplementary recovery | Failure invariants, rollback, and restore | Runbooks, scoped drills, and post-recovery state reconciliation |

**Acceptance Criteria:** A clean scanner does not substitute for missing permission evidence or architectural decisions. When needed source/config cannot be accessed, mark affected requirements not verified with remediation steps; do not assume black-box testing suffices.

### VL-08 — Resourcing, Authority, and Review Rigor Matched to Risk

**Requirement:** Target deciders, implementers, and assessors must have clear responsibilities. For high-risk parts, internal policy may require independent review or specialized skills, but must describe concrete mechanisms instead of only writing "L3 so be more thorough."

Business/service owners supply impact and risk acceptance authority; architecture/security owners review boundaries and baselines; verifier/test owners determine evidence feasibility. Duties may sit in different teams depending on the organization, but control authors must not unilaterally alter acceptance criteria without policy-compliant review.

**Acceptance Criteria:** The plan has owners, required access, environments, and capability for chosen methods. If insufficient, record incomplete status and remediation plan rather than reporting a pass because assessment time ran out.

### VL-09 — Gaps and Exceptions Are Not Converted into PASS

**Requirement:** Separate unmet requirements, unverified items, not-applicable items, and conditionally accepted risks. Exceptions must state requirement, scope, reason, impact, compensating controls, authoritative owner, expiration, and review conditions.

An exception may support an operational permission decision for a scope under organizational policy, but does not make an unmet control verified PASS. Reports and level statements must preserve facts about gaps; do not turn remediation deadlines into technical evidence.

For example, missing cross-tenant check evidence in export is a verification gap. Disabling export and proving that path is unavailable in release scope changes the architecture/scope needing re-evaluation; merely promising to write tests later leaves the gap intact.

**Acceptance Criteria:** Reports separate findings/gaps from risk acceptance decisions. Expired exceptions, expanded scope, or ineffective compensating controls do not keep granting indefinite permissions.

### VL-10 — Conclusions Carry Scope, Version, and Evidence Status

**Requirement:** Conclusions must state framework/version, assessed target, timestamp, environment/config, and results of applicable requirements. If only a subset or one component was assessed, do not assign that result to the whole product or a higher level.

A way to record statuses in a project profile:

| Requirement Status | Meaning |
| --- | --- |
| VERIFIED_PASS | Appropriate evidence confirms pass on recorded subject |
| VERIFIED_FAIL | Evidence confirms behavior/control fails |
| NOT_VERIFIED | Sufficient evidence not yet collected to conclude |
| NOT_APPLICABLE | Applicability condition absent, with rationale/evidence |
| NEEDS_CLARIFICATION | Requirement or architecture/assumptions insufficiently clear |

Exceptions and release decisions can be separate fields, never overwriting technical status. PASS percentage describes only the counted set; there is no formula where "most controls passed so level automatically passes." An unverified critical control must still appear in conclusions.

**Acceptance Criteria:** A report saying "target L2, gaps remain" is not presented as "achieved L2." Evidence for an admin page or one environment does not automatically cover APIs, workers, or different configurations.

### VL-11 — Re-evaluation Triggers and Evidence Inheritance Conditions

**Requirement:** The selection profile must be reviewed when assets, privileges, exposure surface, trust boundaries, or commitments change. Triggers can include adding tenants, adding admin features, changing identity providers, opening integrations, platform changes, incidents, or framework updates.

Re-evaluation does not always require repeating every test from scratch. Evidence can be inherited if shown that the requirement, implementation, environment, and relevant assumptions still hold. Affected parts need fresh checks; the profile must record rationale rather than reusing old reports just because few source lines changed.

**Acceptance Criteria:** A cloud/configuration permission change outside the repository still triggers review when affecting scope. Expired evidence or evidence from another framework version is identified rather than retaining PASS by changing report dates.

### VL-12 — Release and Recovery Decisions Based on Real State

**Requirement:** Release policies must define evidence sufficiency conditions, unacceptable gaps, and exception handling authority. If mandatory verifiers, environments, or data are unavailable, record missing evidence instead of defaulting to a verified level.

Rollback and restore must re-check against the current profile, not just the functional state of the old build. Old configurations might reopen permissions or drop required logging. Recovery plans must specify which controls require reconfirmation before reopening corresponding service scope.

**Acceptance Criteria:** Tests missing mandatory results, changed artifacts/configs, and expired exceptions do not produce false passing conclusions. Recovery drills supply evidence for affected requirements or clearly state risk decisions and residual limits.

## 8. Level Selection Profile Template

An illustrative record for a multi-tenant portal service:

```yaml
decisionId: VERIFICATION-PROFILE-042
revision: 1
subject:
  service: customer-portal
  environment: production-candidate
  architectureRevision: architecture-7
scope:
  - public-api
  - administration-api
  - export-worker
standard:
  name: OWASP ASVS
  version: 5.0.0
targetLevel: L2
assessmentState: PLANNED
riskAssessmentRef: risk-profile-042
applicabilityMatrixRef: applicability-042
supplementaryRequirements:
  - ORG-TENANT-ISOLATION-01
  - ORG-EXPORT-AUDIT-01
  - ORG-RECOVERY-01
verificationPlanRef: verification-plan-042
gapRegisterRef: gap-register-042
decisionOwnerRole: Service risk owner
reviewerRole: Security architecture owner
reevaluationTriggers:
  - privilege-boundary-change
  - new-data-category
  - identity-provider-change
  - security-incident
  - standard-version-change
```

`ORG-*` IDs are internal requirements, not ASVS requirements. `PLANNED` indicates no assessment results exist yet; it does not substitute for an achievement label. Real profiles need risk rationale, accountable people, and inspectable links, not just YAML fields.

A profile with an L2 baseline plus a few supplementary or higher-level requirements must be named accurately according to that scope. Do not label it "system-wide ASVS L3" without assessing the corresponding applicable set.

## 9. Contextual Selection Examples

The suggestions below illustrate reasoning, not an automatic mapping table from product names to levels.

| Scenario | Decision Analysis | Illustrative Profile Direction |
| --- | --- | --- |
| Low-function public site holding no user data | Must confirm genuinely no sensitive flows in scope; pipeline/hosting still carries its own risks | Can start evaluating L1 baseline if risk rationale and floor permit; add needed out-of-scope operational controls |
| Multi-tenant portal with private data and exports | Mis-authorization can leak data across channels; needs object/tenant and output evidence | L2 baseline as illustrative target, add tenant/export requirements per policy, consider higher controls if risk requires |
| Control plane able to grant production permissions across services | One erroneous action can expand blast radius; needs deep trust-boundary and admin-privilege assessment | Consider L3 target for relevant application scope plus supplementary platform set, with justification and evidence plan |
| Machine-to-machine API on internal network with sensitive privileges | Lacking UI does not reduce impact; must verify workload identity, delegation, and connections | Select L2/L3 by real risk, apply N/A properly to unused parts; do not downgrade to L1 due to private network |

### 9.1. When Multiple Risk Levels Coexist in One Product

Scopes can be split if architecture and accountability allow, assigning distinct requirements/evidence to each part. However, a low-sensitivity UI might call high-privilege admin functions; in that case, assess the entire chain and controls preventing boundary crossing.

Do not average levels or assign one blanket label based on the easiest-to-pass component. Reports must show which scope was assessed and which dependencies remain unverified. If making a product-wide claim, all boundaries relevant to that claim must be defended.

### 9.2. When Resources Do Not Yet Suffice for the Target

Suppose the portal chose target L2 but lacks an environment to test the worker/export. The path forward is keeping the target and gap, specifying needed additions, or altering release scope via an evaluated architecture/feature change. Do not lower the level just to make the report look good.

Resources must be planned early in the SDLC: docs, test accounts, synthetic data, config read access, and evidence storage. [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) provides context for integrating security practices into development workflows; level selection in this lesson is a project decision operated continuously, not only before release day.

## 10. Decision Traceability Matrix

| Requirement | Deviation to Prevent | Enforcement Point | Acceptance Evidence |
| --- | --- | --- | --- |
| VL-01 | Narrow scope hiding critical paths | Inventory and boundary diagram | Clear components/flows/owners and exclusions |
| VL-02 | Selecting level by product label or budget | Risk assessment and decision review | Rationale of impact, privileges, access, floor, and assumptions |
| VL-03 | Mixing requirements across versions | Catalog and mapping | Stable framework/version/ID references |
| VL-04 | Picking easy items then self-assigning level | Baseline selection | Full applicable set, gaps retained |
| VL-05 | N/A used in place of missing evidence | Applicability review | Architectural rationale/evidence per exclusion |
| VL-06 | Risks outside framework ignored | Domain supplement | Supplementary requirements with ID, owner, and method |
| VL-07 | One tool treated as proving all controls | Verification plan | Evidence and oracle matching each boundary |
| VL-08 | Lacking capability/access to gather evidence | Assignment and resource planning | Concrete owner, environment, permissions, and review level |
| VL-09 | Risk acceptance turned into fake PASS | Gap/exception register | Technical status and risk decision separated |
| VL-10 | Target or subset promoted as full achievement | Assessment report | Conclusion with scope, version, gaps, and limits |
| VL-11 | Stale evidence reused after changes | Change triggers and impact analysis | Justified inheritance; affected parts re-checked |
| VL-12 | Release/restore using invalid conclusions | Gate and recovery runbooks | Missing evidence blocks pass; post-recovery controls confirmed |

A real matrix needs organizational owners added. Level selection is a joint decision across risk owner, designer, and verifier; explaining business impact cannot be delegated to a scan tool.

## 11. Acceptance Cases for the Level Selection Process

The cases below review an illustrative decision/profile. They assess decision quality and executability rather than replacing application technical tests.

| ID | Setup | Pass Condition |
| --- | --- | --- |
| T-01 | Profile states only L2, lacking framework/version/scope | Missing info detected before accepting complete decision |
| T-02 | Internal service with admin privileges ranked low solely due to private network | Impact and boundary assessment replaces label-based inference |
| T-03 | High-privilege feature hidden inside product-wide average score | High-impact condition evaluated separately, not averaged out |
| T-04 | Floor/commitment exists but plan tries to lower it due to time shortage | Conflict resolved with proper authority, requirements not dropped silently |
| T-05 | Framework upgraded while keeping old IDs/report | Mapping and content review occur before inheritance |
| T-06 | Only scanner-supported requirements selected | Remaining applicable items appear as gaps/plans, do not vanish |
| T-07 | Marked N/A due to missing source or unprovisioned test accounts | Corrected to missing evidence/info, not treated as not applicable |
| T-08 | External identity provider used to N/A all authentication | Application's identity consumption and authorization duties still assessed |
| T-09 | Tenant/recovery risks lack adequate mapping in baseline | Supplementary requirements and methods added, not dropped from risk model |
| T-10 | Black-box/scanner report used to claim whole level | Reconciled requirement-by-requirement with evidence limits stated |
| T-11 | Reviewer lacks read access to needed config | Do not conclude pass for unverifiable requirements; remediation plan exists |
| T-12 | Control FAILS but has approved exception | Technical status and exception kept separate, not turned into PASS |
| T-13 | Only admin UI tested, pass reported for all APIs/workers | Claim scope narrowed or missing evidence added |
| T-14 | L2 baseline plus some advanced items called full L3 | Conclusion rewritten accurately for profile and applicable set |
| T-15 | New export, tenant, or cloud permissions added | Triggers review and updates affected applicability/risk/evidence |
| T-16 | Few source lines changed, but identity provider or proxy config changed | Stale conclusion not reused without impact analysis |
| T-17 | Evidence store/verifier temporarily down | Status marked insufficient evidence, not auto-reported as pass |
| T-18 | Exception expired or compensating control ineffective | Action taken per policy, decision not kept granting indefinite access |
| T-19 | Old config restored dropping required controls | Recovery checks detect or prevent reopening non-compliant scope |
| T-20 | Target still has gaps but dashboard says verified | Statuses separated and conclusion fixed before related decision |

Acceptance reports must record the reviewed decision, source docs/versions, scope, evidence, outcomes, and next actions. A complete profile on paper remains just a plan until technical verification runs.

## 12. End-to-End Scenario: Portal from Read-Only to Admin

Initially, a portal served only public data with a narrow scope. The team recorded a verification target for that phase and collected matching evidence. Later, the product added multi-tenant accounts, private data exports, and operator privilege-granting features, yet kept the old level label because "code only added a few endpoints."

These changes affect assets, identities, privileges, and data export paths. Per `VL-11`, risk profile and applicability must be re-evaluated; per `VL-01`, scope must cover worker/export and administration. The new target needs rationale and an evidence plan for new boundaries, never inferred from line counts.

If the team chooses an L2 baseline and adds tenant/export controls, the profile must record that exact profile. If export tests do not exist yet, retain the gap; add independent review for operator privileges if risk policy requires it. Do not claim level achievement just from target approval.

When forced to roll back during an operational incident, determine which controls the old build and its paired configuration still satisfy. If the old build lacks mandatory protection for a new feature, disable the feature scope or apply an evaluated measure; do not restore full privileges just because health checks turned green.

## 13. Self-Check Questions

1. A project records "ASVS L2" without version, scope, or assessment status. Rewrite the minimum info needed to distinguish target from results.
2. A non-public service holds permissions to change configurations across multiple systems. Which inputs are needed to pick a level without relying on the internal label?
3. Source access is unavailable to review a requirement. Why is N/A inappropriate, and how should evidence/limits be recorded?
4. The selected baseline inadequately captures product cross-tenant or recovery invariants. How do you add requirements while keeping traceability to the source framework?
5. An unmet control has an approved exception. Write how to present the result without turning a risk decision into a technical PASS.
6. Changing identity providers, adding exports, or restoring old configs should trigger re-evaluation of which profile parts?

Each answer should connect **assets and risks → framework/version/target level → applicability and supplementary requirements → evidence → scoped conclusion → re-evaluation and recovery**. This chain keeps verification level decisions justified and verifiable throughout the development lifecycle.
