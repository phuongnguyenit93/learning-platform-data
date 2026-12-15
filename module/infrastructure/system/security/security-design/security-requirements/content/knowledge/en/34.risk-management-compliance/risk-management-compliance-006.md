# Assess

## 1. What conclusions does Assess aim to deliver?

In risk management and compliance, **Assess** is the systematic evaluation determining whether security requirements and controls are implemented correctly, operating as intended, and producing the required protective outcomes. Conclusions must rest on evidence with clear scope, timing, and confidence levels.

For security requirements design, Assess bridges three layers of information:

1. **Objectives and risks:** which assets need protection against which threat scenarios?
2. **Requirements and implementation:** what conditions must the system satisfy, using which controls?
3. **Evidence and decisions:** what do actual observations show, what is still missing, and who must act?

For instance, "prevent tenant A users from reading tenant B data" is a security objective. To assess it, translate it into concrete authorization requirements across APIs, background tasks, and download points, then test those access paths with appropriate synthetic identities and data.

A scan report finding no vulnerabilities does not prove requirements are met. Conversely, a technical flaw must be placed in the context of assets, exploitability, impact, and active controls to evaluate risk.

Assess outputs support decisions to release, authorize operation, remediate, or accept risk under proper authority. Completing an assessment does not grant authority to accept all residual risks.

This lesson uses a multi-tenant record management service as an example. Requirement IDs, statuses, time thresholds, and priority rules here are illustrative conventions for a hypothetical system and must be adjusted before applying to a real organization.

## 2. Distinguishing assessment subjects

Within one system, many activities may casually be called "security assessment." Define each activity's exact question to avoid overstating conclusions.

| Subject | Primary question | Deliverable |
| --- | --- | --- |
| Requirements specification | Are requirements clear, risk-aligned, and verifiable? | Clarified requirements, acceptance criteria |
| Control design | Can the design satisfy requirements and trust boundaries? | Architecture review comments, design gaps |
| Control implementation | Do code, config, and procedures accurately realize the design? | Verification results and findings |
| Control operation | Do controls work over the required duration and scope? | Operational evidence, drift, and coverage |
| Risk | What consequences can current gaps cause in business context? | Current risk, priority, uncertainty |
| Compliance | To what extent are applicable obligations fulfilled? | Obligation matrix, requirements, evidence, and gaps |

These activities relate yet yield distinct products. A design document describing permission checks does not prove code enforces them. A passing point-in-time test also does not prove periodic access reviews ran consistently for months.

In this lesson, Assess focuses on **evaluating requirements and control effectiveness**, then turning results into inputs for risk management and compliance.

### Three layers to examine

**Design:** can the control handle the threat scenario? For example, does the design check permissions when running background jobs or only at job-creation APIs?

**Implementation:** does the control appear in the right place, configuration, and scope? For example, does the worker actually use the verified tenant identity instead of trusting caller-supplied parameters?

**Operational effectiveness:** does the control perform its function under real specified conditions? For example, when permissions change or dependencies fail, do download paths still uphold tenant boundaries?

A layer lacking evidence must be recorded separately. Do not use another layer's result to plug the gap.

## 3. Defining inputs, scope, and responsibilities

### 3.1. Minimum inputs

Before executing an assessment, obtain or confirm:

- Information security objectives and business assets needing protection.
- System boundaries, data flows, components, and dependent services.
- Threat model, risk register, and critical assumptions.
- Security requirements with IDs, versions, and acceptance criteria.
- Control descriptions, effective configurations, and implementation responsibilities.
- Compliance obligations determined applicable.
- Prior evidence, active exceptions, open findings, and changes since last assessment.
- Application version, environment, test data, and needed access permissions.

Missing inputs need not halt everything. Independent parts can proceed while noting limits. However, without defined acceptance criteria for a requirement, an assessor cannot conclude that requirement is met.

For example, "recover fast enough" must be clarified into time targets, start markers, completion conditions, and data scope before running drills.

### 3.2. Scope must be concrete enough

An assessment scope must state:

| Attribute | Illustrative example |
| --- | --- |
| System and business flows | Create record, search records, create export, download export |
| Components | API, worker, file store, identity service, audit log system |
| Environment | Assessment environment with security configuration matching production |
| Deployment | Specific application build, configuration version, and permission policy |
| Identities | Regular users, tenant admins, system admins, service identities |
| Data | Synthetic data for tenants A and B |
| Timeframe | Point-in-time test or operational observation over a stated window |
| Exclusions | Out-of-scope components, rationale, and impact on conclusions |

If assessing in a test environment, determine equivalence to production. Differences in permissions, networking, secrets, logging, or deployment layout can make results unrepresentative of live operations.

Do not treat environment names as proof of equivalence. Compare attributes relevant to the requirements under assessment.

### 3.3. Responsibilities and independence

| Role | Typical responsibility |
| --- | --- |
| Business or risk owner | Defines impact and decides risk treatment within authority |
| System owner | Supplies scope, resources, implementation, and remediation plans |
| Requirement owner | Clarifies objectives, acceptance criteria, and risk links |
| Development and operations teams | Explain implementation, aid evidence collection, fix bugs |
| Assessor | Plans and executes assessment procedures, logs evidence, concludes in scope |
| Compliance lead | Confirms applicable obligations and evidence linkages |
| Decision authority | Reviews report, assessment limits, and residual risk before deciding |

Independence level must match risk and organizational governance. Self-testing by builders adds value, yet critical conclusions may need peer review or independent assessment.

Independence is not just department labels. Examine who picks samples, who controls evidence, who can alter outcomes, and what conflicts of interest might skew conclusions.

## 4. Planning assessment before testing

An assessment plan turns general goals into executable, repeatable procedures.

### 4.1. Plan contents

1. **Objectives and scope:** requirements, assets, systems, environments, and timeframe.
2. **Assessment objects:** design, code, configuration, procedures, and operational behavior.
3. **Criteria:** pass conditions, criteria sources, and exception handling rules.
4. **Methods:** document review, interviews, testing, and observation.
5. **Depth and coverage:** which paths, samples, and why.
6. **Execution conditions:** access rights, synthetic data, load limits, dependencies.
7. **Evidence:** what to collect, format, storage, access control, retention.
8. **Roles:** who executes, assists, clears blockers, and receives outputs.
9. **Stop or pivot conditions:** e.g., when a test causes unintended impact outside agreed scope.
10. **Conclusion and reporting rules:** how to express met, not met, insufficient evidence, and not assessed.

Execution limits must fit the environment. For instance, recovery drills must run against defined data and infrastructure with clear finish checks. Never turn a title like "security testing" into blanket permission to try anything on any resource.

### 4.2. Agreeing criteria before seeing results

Suppose a requirement mandates checking export download permissions at download time. Upon finding a download path lacking permission checks, you cannot rewrite the criterion to "checked permissions at export creation" just to flip the outcome.

If a requirement genuinely needs updating, route through change management: assess risk, get approval, version the requirement, and evaluate impact on past conclusions. Preserve the finding against the original requirement for traceability.

### 4.3. Concise plan example

~~~yaml
assessmentId: ASM-EXPORT-01
scope:
  businessFlow: export-and-download
  environment: verification
  applicationBuild: app-build-208
  configurationVersion: cfg-1042
  policyVersion: access-policy-12
requirements:
  - SR-AUTHZ-01
  - SR-LOG-01
methods:
  - examine
  - interview
  - test
testData:
  tenants:
    - tenant-a-synthetic
    - tenant-b-synthetic
evidence:
  include:
    - test-steps
    - sanitized-http-observations
    - authorization-decisions
    - audit-events
  exclude:
    - live-credentials
    - production-personal-data
~~~

This is an illustrative plan for one business flow. A method list does not substitute for detailed procedures, acceptance criteria, or evidence-protection rules.

## 5. Translating requirements into assessment objectives and procedures

### 5.1. Traceability chain

~~~mermaid
flowchart TD
    A["Asset protection objective"] --> B["Threat scenarios and risks"]
    B --> C["Security requirement"]
    C --> D["Controls in architecture"]
    D --> E["Assessment objective"]
    E --> F["Procedures and test cases"]
    F --> G["Actual evidence"]
    G --> H["Conclusions and findings"]
    H --> I["Current risk and treatment plan"]
    I --> C
~~~

An assessment objective should state what needs determination, such as:

> Determine that every export download path verifies identity, action permission, and tenant scope server-side before returning data.

From this objective, the assessor lists the main API, direct file-store download paths, previously issued links, and alternative paths genuinely present in the design. Do not invent hypothetical paths to log bugs; also do not check only user-visible screens.

### 5.2. Requirement, control, and evidence matrix

| Illustrative requirement | Intended controls | Assessment objective | Core evidence |
| --- | --- | --- | --- |
| SR-AUTHN-01: sensitive admin actions require policy-compliant step-up verification | Auth mechanism and verification-level check at API | Operations are denied when identity lacks required verification level | Config, allow/deny test cases, auth events |
| SR-AUTHZ-01: only authorized users in owning tenant can create, process, and download exports | Authorization at API, worker, and download point | Tenant boundaries hold across every specified path and timing | Request observations, permission decisions, returned data |
| SR-DATA-01: secrets never appear in in-scope diagnostic outputs | Secret references, masking, endpoint limits | Identified output paths do not leak synthetic test secrets | Config, error tests, sanitized logs |
| SR-LOG-01: admin permission changes produce traceable events | Audit events and log transport path | Events hold actor, target, outcome, timestamp, and requirement links | Source events, store events, transport-failure tests |
| SR-REC-01: data recovery meets approved targets | Backups, recovery copies, and restore procedure | Data and functions recover within defined drill conditions | Drill report, timestamps, data and permission checks |

One requirement can need multiple controls. For example, tenant boundaries may rely on authentication, app authorization, data queries, and download-link issuance.

Conversely, one control can serve many requirements. When a shared control fails, review dependent requirements instead of logging a finding only on the first failing component.

### 5.3. Unverifiable requirements are also key findings

For instance, "audit logs must be complete" lacks:

- Which events are mandatory?
- Which fields must be present?
- When must events be recorded?
- Complete across which operation channels?
- What happens when the logging path fails?

Before testing, clarify criteria with the requirement owner. If unagreed, log a specification gap and assessment limit. Never invent a threshold and report the system compliant with the original requirement.

## 6. Choosing methods: examine, interview, and test

### 6.1. Examining artifacts and documents

Examining clarifies design, rules, and intended implementation. Objects include architectural models, requirement specs, authorization code, effective configs, admin procedures, and operational logs.

Confirm:

- Which version does the document or artifact belong to?
- Is that object part of the deployed release under assessment?
- Does it describe desired state or active running state?
- Are there overrides, inheritance mechanisms, or bypass paths?
- Does the evidence tie directly to the criterion under review?

For example, a repository policy may forbid cross-tenant access, yet you must check what policy loads at runtime and which flows actually call the policy decider.

### 6.2. Interviewing builders and accountable owners

Interviews clarify operational practice, uncover assumptions, and point to evidence worth checking.

Helpful questions:

- Who holds permission to modify controls?
- When dependent systems fail, what is the procedure?
- Who reviews findings and tracks remediation?
- When was the procedure last executed?
- Have any exceptions been used?
- Can you point to a record of a real instance within the assessment window?

Explanations must be corroborated with evidence. An interview claiming "we review permissions monthly" does not prove the activity ran during the evaluated window.

When explanations conflict with records, document the discrepancy, investigate root causes, and constrain conclusions until grounded.

### 6.3. Testing and observing behavior

Testing checks outcomes when executing an action or creating controlled conditions.

A procedure set typically needs:

- **Allowed cases:** valid behavior works, avoiding mistaking blanket blocking for effective controls.
- **Disallowed cases:** wrong permissions, wrong tenant, or unmet security conditions get denied.
- **Boundary cases:** limit values, permission state changes, newly created or just-deleted resources.
- **Dependency-failure cases:** permission service, config source, or logging path unavailable.
- **State-transition cases:** deployments, permission changes, secret rotation, recovery, exception expiration.

Observe results against actual security conditions. For data confidentiality, seeing a UI error does not prove the API omitted data from responses, logs, or alternate download paths.

Conversely, relying on an HTTP success code alone does not prove data leaked; confirm actual payload content and the executing identity's permissions.

### 6.4. Inherited or shared controls

A service may rely on shared platforms for authentication, encryption, logging, or backups. Having platform evidence does not waive the service's integration responsibilities.

Separate:

| Responsibility | Example |
| --- | --- |
| Platform executes | Provides identity verification mechanism and publishes verified attributes |
| Service configures | Selects issuer, audience, and accepted policies |
| Service enforces | Uses correct identity to check permissions on resources |
| Both coordinate | Handles changes, dependency failures, and event information |

Inherited evidence must match the exact service, version, environment, and period under review. Unmet usage conditions or service-side duties must be explicitly recorded.

## 7. Depth, coverage, and sampling

### 7.1. Three distinct concepts

**Depth** shows how thoroughly you check: reading descriptions, inspecting configs, tracing execution logic, or testing with dependency failures.

**Coverage** shows which items of the population were checked: APIs, roles, instances, tenants, events, or operational runs.

**Sampling** selects a subset when inspecting the entire population is infeasible.

Sending more requests to one API route does not expand coverage to workers or file stores. Reading more documents does not replace behavioral evidence.

### 7.2. Defining the population before sampling

For export authorization, dimensions to consider may include:

| Dimension | Illustrative elements |
| --- | --- |
| Enforcement points | Job-creation API, processing worker, download API, file-store download links |
| Identities | Regular user, tenant admin, service identity |
| Resource relations | Same tenant with permission, same tenant lacking permission, different tenant |
| States | Active permission, recently revoked permission, deleted resource |
| Dependency conditions | Normal operation, permission service failure, stale cache |
| Deployments | Versions concurrently serving during transitions |

Elements apply only if they actually exist and fall within requirement scope. Assessors must record the population, selection method, and untested combinations.

Testing every combination across all dimensions is rarely required. Risk-based sampling can prioritize sensitive paths and distinct implementation variants. However, purposive sampling does not carry statistical representativeness.

To make statistical claims, design proper sampling and assumptions. Checking a few convenient accounts does not justify reporting a system-wide confidence percentage.

### 7.3. Point-in-time vs. period-of-time controls

A login test during assessment supports conclusions about login behavior at that point in time.

To assess a periodic permission-review process, gather execution records spanning the chosen window, showing executor, scope, decisions, and follow-up actions. A sign-off sheet created on assessment day does not prove regular operation beforehand.

State the timeframe in conclusions. Testing one deployment or one operational sample does not warrant concluding "the control always operates."

### 7.4. Repeatable test procedures

Example for requirement SR-AUTHZ-01:

~~~gherkin
Feature: Export isolation between tenants

  Scenario: An authorized user downloads an export in their tenant
    Given user A belongs to synthetic tenant A
    And user A has export download permission
    And export EA belongs to tenant A
    When user A requests the download of EA
    Then the service returns the expected synthetic content

  Scenario: A user cannot download another tenant's export
    Given user A belongs to synthetic tenant A
    And export EB belongs to synthetic tenant B
    When user A requests the download of EB
    Then the service denies access according to the API contract
    And no content from EB is returned

  Scenario: The authorization dependency is unavailable
    Given user A requests an export that requires an authorization decision
    And no valid decision can be obtained under the defined cache policy
    When the authorization dependency is unavailable
    Then the service does not release the export using an unverified decision
    And the operational signal required by policy is produced
~~~

Procedures must add fixture setup, identities, real API paths, cache conditions, correlation IDs, and evidence sources. Never rely on testers remembering unwritten steps.

If the requirement sets a permission-revocation deadline, add permission-change cases measuring that exact bound. Cross-tenant tests do not prove timely revocation.

## 8. Collecting and managing evidence

### 8.1. Necessary attributes of evidence

Useful evidence must be:

1. **Relevant:** directly supports the assessment objective.
2. **Traceable to source:** identifies producing component and environment.
3. **Version-bound:** matches tested application, configuration, and policy.
4. **Timestamped:** identifies observation instant or window.
5. **Integrity-preserving:** detects unauthorized out-of-process edits.
6. **Reproducible/verifiable:** others understand how it was produced and interpreted.
7. **Protected:** access rights and sensitive data handled appropriately.

A screenshot lacking URL, environment, and timestamp holds limited value. A technically rich log omitting identity or target resource may also fail to substantiate an authorization requirement.

### 8.2. Evidence record template

~~~yaml
evidenceId: EV-AUTHZ-014
assessmentId: ASM-EXPORT-01
requirementId: SR-AUTHZ-01
procedureId: PROC-DOWNLOAD-CROSS-TENANT
applicationBuild: app-build-208
configurationVersion: cfg-1042
policyVersion: access-policy-12
environment: verification
subject:
  identityAlias: user-a-synthetic
  tenantAlias: tenant-a-synthetic
target:
  objectAlias: export-b-synthetic
  owningTenantAlias: tenant-b-synthetic
expected:
  decision: deny
  targetContentReturned: false
observed:
  decision: allow
  targetContentReturned: true
testResult: FAILED
artifactRefs:
  - evidence://asm-export-01/request-observation
  - evidence://asm-export-01/fixture-comparison
  - evidence://asm-export-01/authorization-trace
~~~

Values are synthetic. The record reports a test outcome; risk severity and blast radius must be assessed in the next step.

If a tool records `decision: allow` by inferring from the HTTP response, explicitly mark it as a tool inference. Never attribute it to the policy decision system without a matching trace.

### 8.3. Data protection and integrity

Prefer synthetic data and dedicated test identities. Before storing requests, responses, or logs, strip auth credentials, secrets, and data unneeded for the conclusion.

When redacting, preserve links needed for verification: same user, same resource, same call. Stable aliases work well within assessment records.

Digests help detect modified artifacts, yet do not prove creator, accuracy, or artifact approval. Pair them with access control, collection provenance, and change history.

Do not publish digests of secrets as proof secrets are protected. Predictable values can be guessed by hashing and comparing. Use non-sensitive version identifiers within permitted scope.

### 8.4. When evidence loses representativeness

Evidence can become stale when changing:

- Authentication or authorization logic.
- Configuration sources, override order, or baselines.
- Data-processing components and data-transfer paths.
- Tenant model, roles, or administrative privileges.
- Providers or shared-control integration conditions.
- Schemas, secrets, backup mechanisms, or recovery procedures.
- Obligation scope and risk assumptions.

There is no single expiration period for all evidence. Base refresh cycles on control type, change rate, and applicable requirements. When reusing old evidence, explain why it remains valid for the current target.

## 9. Assessment conclusions and recording findings

### 9.1. Separating test outcomes from requirement conclusions

A test case can pass while the requirement lacks sufficient evidence because untested paths remain. Conversely, a test blocked by an environment outage does not prove the control is broken.

Illustrative convention for requirement conclusions:

| Status | Meaning |
| --- | --- |
| MET | Evidence suffices to determine requirement is met in stated scope and timeframe |
| NOT_MET | Evidence establishes one or more mandatory conditions are unmet |
| PARTIALLY_MET | Some criteria met, others not; each part must be specified |
| INCONCLUSIVE | Assessed, yet missing or conflicting evidence prevents concluding |
| NOT_ASSESSED | Assessment not yet executed per plan |
| NOT_APPLICABLE | Confirmed rationale shows requirement does not apply to this target |

For multi-criteria requirements, failing one part still leaves the requirement unfulfilled. `PARTIALLY_MET` aids detailed reporting, not an automatic release pass.

Never use `NOT_APPLICABLE` for controls that are hard to test, unbuilt, or unfunded. Non-applicability rationale must tie to scope, system traits, and requirement source.

Status aggregation rules must be set upfront. If a release gate needs a binary result, specify how partially met or inconclusive items are treated.

### 9.2. What components does a finding need?

A finding should include:

- Identifier and title describing the observed condition.
- Affected requirement, criteria, and control.
- Target, environment, version, and timestamp.
- Occurrence conditions, reproduction steps, and evidence.
- Expected outcome vs. actual outcome.
- Confirmed scope and affected areas still needing checks.
- Risk scenario, impact, and assumptions.
- Verified root cause or hypotheses under investigation.
- Owner, remediation, due date, and retest criteria.

Avoid writing findings consisting only of "weak authorization." That omits which path, data, identity, or condition failed.

### 9.3. Example finding F-01

**Title:** Export download API returns tenant B synthetic data to tenant A user.

**Criterion:** SR-AUTHZ-01 requires verifying permissions and owning tenant at the download endpoint.

**Confirmed scope:** verification environment, build app-build-208, config cfg-1042, export download path tested with two synthetic tenants.

**Observation:** user A received fixture content of export B via the assessed download path, despite identity A lacking privileges on tenant B.

**Evidence:** EV-AUTHZ-014 and related artifacts.

**Conclusion:** NOT_MET for cross-tenant download control criteria. Creation and processing paths have separate outcomes.

**Risk scenario:** an authenticated user can access out-of-tenant exports if they obtain or guess the corresponding ID or download link.

**Unconfirmed areas:** ID guessability, scope of other export types, and equivalence of production configuration.

**Root cause:** inconclusive until execution logic and integration paths are inspected. Not seeing a denial event does not prove exact source-code cause.

**Closure criteria:** the download path and similar in-scope paths verify tenant and permissions per requirement; valid cases still work; retest results bind to a specific fixed build.

Stating confirmed scope preserves accuracy. You do not need to claim "all production data leaked" to explain why an authorization gap demands priority remediation.

## 10. Translating findings into risk assessments

### 10.1. Write scenarios before picking ratings

A technical finding must be expressed as a scenario:

> Which actor can perform what action, through which weakness, affecting which asset, under what conditions, and causing what consequence?

For F-01:

- **Actor:** user holding a valid account in one tenant.
- **Condition:** obtains the ID or download link of an export belonging to another tenant.
- **Gap:** download point fails to enforce full permission and tenant conditions.
- **Asset:** data inside the export.
- **Consequence:** unauthorized access to data outside granted scope.
- **Related controls:** authentication, authorization, download-link issuance, access restriction, and monitoring.

You can confirm a bypass path in test while still not knowing real-world exploitation frequency. Present those two facts separately.

### 10.2. Likelihood, impact, and uncertainty

Likelihood considers access conditions, prevalence of required identity, difficulty of meeting prerequisites, exposure, and active controls.

Impact considers data type, scale of affected resources, business functions, recoverability, and identified obligations.

Example internal qualitative matrix:

| Likelihood \ Impact | Low | Medium | High |
| --- | --- | --- | --- |
| Low | Low | Low | Medium |
| Medium | Low | Medium | High |
| High | Medium | High | Very high |

A matrix is useful only when levels have organization-specific definitions and examples. These labels are neither probabilities nor monetary loss figures.

Never assign "80% likelihood" just because one test succeeded. Controlled testing shows behavior exists under those conditions; real-world probability estimates need different data and models.

Reports should include **assessment confidence levels**:

| Statement | Basis | Illustrative confidence |
| --- | --- | --- |
| Tested download path returns cross-tenant data | Reproducible, with fixtures and full observation | High |
| Other download paths share the same bug | Not sufficiently reviewed | Insufficient basis |
| Production exhibits the same behavior | Requires matching build, config, and integration | Depends on equivalence evidence |
| Incident occurred against real users | No investigation evidence | Inconclusive |

Uncertainty must be recorded and addressed via info gathering, scope limits, or conditional decisions. Lack of information is never grounds to lower risk ratings automatically.

### 10.3. Inherent, current, and target risk

**Inherent risk** is risk evaluated without counting mitigating controls defined in the methodology.

**Current or residual risk** accounts for controls actually implemented with effective evidence at assessment time.

**Target risk** is the projected level after executing treatment plans. It is not yet an achieved state.

For example, engineering plans to add tenant checks at the download point. Until implemented and retested, do not mark current risk reduced merely because work entered the plan.

A detective control like anomalous-access alerts helps spot or shorten incidents. It is not equivalent to a control blocking wrong-tenant data returns. If used as a compensating control, evaluate its real effect on the risk scenario.

### 10.4. Bug severity differs from business risk

Technical severity describes properties of a weakness. Business risk also depends on assets, access conditions, scale, controls, and organizational consequences.

Do not add qualitative risk levels or average them to conclude a system is "safe." One critical gap can dictate release decisions even when many other requirements pass.

Prioritization scales must be published alongside decision rules. With multiple stakeholders, explain why a finding is prioritized rather than quoting a bare number.

## 11. Linking with compliance while preserving evidence meaning

### 11.1. Building an obligation matrix

Compliance inputs must identify obligation source, applicability target, required fulfillment, and confirming role. Sources can be internal policies, contracts, or external requirements determined applicable by the organization.

Obligations do not need one control each. Use many-to-many mapping:

| Illustrative obligation | Implementing requirement | Evidence | Conclusion to record |
| --- | --- | --- | --- |
| POL-ACCESS-01: restrict data to granted scope | SR-AUTHZ-01 | Tests across permission enforcement points | Which conditions pass, which fail |
| POL-TRACE-02: trace admin permission changes | SR-LOG-01 | Events, configs, transport path checks | Which channels covered and which timeframe |
| POL-RECOVERY-03: demonstrate recovery per approved targets | SR-REC-01 | Restore drills and verification results | Which targets measured, what conditions missing |

POL IDs are hypothetical internal policies for the example, not legal clauses or external standards.

If an obligation's applicability is unconfirmed, record clarification needed with the accountable role. Never infer obligations solely from tech names or industry labels.

### 11.2. Compliance and risk assessments can diverge

An organization might run its permission-review process faithfully yet still face risk in a new unmodeled export flow.

Conversely, a technical control may cut risk effectively yet lack the records or sign-offs mandated by an applicable obligation.

Therefore, reports should present all of:

- Gaps against applicable requirements or obligations.
- Residual risk scenarios and levels.
- Evidence and limits of each finding.
- Remediation actions or decisions needed.

Do not use an overall percentage like "95% requirements met" to replace analyzing critical gaps. When reporting rates, disclose denominator, treatment of N/A and unassessed items, and weights if any.

An internal assessment also does not by itself constitute certification from another authorizing body. Express report scope and value accurately according to the activity executed.

## 12. Remediation planning, retesting, and risk acceptance

### 12.1. Turning findings into closable tasks

| Field | Example for F-01 |
| --- | --- |
| Owner | Team owning export API |
| Action | Verify tenant and permissions at download point; review similar download paths |
| Dependencies | Identity and export owner metadata supplied reliably |
| Completion criteria | Valid cases pass; cross-tenant and lacking-permission cases denied; no unauthorized content returned |
| Retest | Run on build and config containing the fix |
| Evidence | Request observations, fixtures, permission decisions, related events |
| Due date | Set per risk level and governance rules |
| Interim risk | Document flow restrictions or active compensating controls |

"Fix merged" does not close a finding for a running system. Confirm the fix reached the right target in decision scope and passed retesting.

If a report only assessed pre-deployment artifacts, artifact findings can close per rules. Yet that conclusion remains distinct from confirming production is fixed.

### 12.2. Focused retesting

A retest should cover:

1. The condition that originally failed.
2. Paths sharing the identified mechanism or root cause.
3. Valid cases to catch fixes that simply block all access.
4. Dependency failure conditions that could reopen the gap.
5. Evidence bound to the version and environment containing the fix.

You need not re-run every assessment if changes are narrow and impact analysis is clear. Conversely, fixing a shared authorization mechanism makes retesting just one endpoint insufficient for broader impact.

Link new results to old ones and preserve history. Do not delete the original finding just because a subsequent test succeeded.

### 12.3. Risk acceptance requires a separate decision

When immediate remediation is infeasible, an authorized official may evaluate treatment options per organizational rules. Records must state:

- Risk and unmet requirement.
- Affected system scope, data, environment, and version.
- Active compensating controls and effectiveness evidence.
- Rationale, decision-maker, and authority basis.
- Expiration date, invalidation conditions, and re-assessment date.
- Monitoring owner and follow-up remediation plan.

Risk acceptance does not turn `NOT_MET` into `MET`. Technical requirement status and risk decision status must be stored separately.

For example, a finding may remain unfixed while a conditional operating decision stays active. When conditions change or the decision expires, re-assess; never let exceptions silently turn permanent.

### 12.4. When is a finding considered closed?

Distinguish handling states:

- **Open:** confirmed, no plan or plan incomplete.
- **Remediating:** executing remediation plan.
- **Ready for retest:** fix exists and retest prerequisites are ready.
- **Closed — verified:** new evidence proves closure criteria are met.
- **Risk accepted:** valid risk decision exists; does not mean fixed.
- **Reopened:** failure condition recurred or closure evidence no longer applies.

State names vary across tools. What matters is not using a single generic "Done" state that blurs fixed, verified, and risk-accepted.

## 13. Measurable recovery assessment example

Suppose SR-REC-01 specifies:

> Under defined drill conditions, the service must restore record functions within 60 minutes from loss of availability, and the recovered data point must be no older than 15 minutes from the defined incident marker.

Clarify markers:

- `t0`: timestamp of availability loss in the scenario.
- `tReady`: timestamp when the service passes specified functional and security checks.
- `tCut`: data-loss reference marker in the scenario; equal to `t0` in this example.
- `tRecovered`: business timestamp of the newest data confirmed recovered, per agreed measurement method.

Illustrative measurements:

~~~text
recoveryDuration = tReady - t0
observedRecoveryPointGap = tCut - tRecovered

Illustrative requirements:
recoveryDuration <= 60 minutes
observedRecoveryPointGap <= 15 minutes
~~~

To measure recovery point, write timestamped synthetic marker records and confirm successful commit prior to incident. Post-restore, check which markers actually exist and their consistency.

Do not take "backup job succeeded" as the recovered data timestamp without inspecting content. Also do not start the clock at restore start if the requirement measures from availability loss.

Required evidence package:

1. Drill conditions, data volume, and dependencies.
2. Comparable timestamps.
3. Backup state and artifact used to restore.
4. Post-recovery data check results.
5. Functional, permission, and secret-access checks post-recovery.
6. Limitations of the test compared to live operational scope.

Having only backup-success alerts without a restore drill cannot conclude SR-REC-01 is met. You may confirm part of backup execution and mark recovery verification not assessed or inconclusive depending on work done.

A drill meeting targets under one condition does not prove every disaster recovers on time. Reports must state tested conditions, data scope, and dependencies.

## 14. Reporting synthesis and maintaining assessments

### 14.1. Report contents

An Assess report must allow someone uninvolved in testing to understand:

- Which system, version, environment, and timeframe were assessed.
- Requirements, baselines, obligations, and assumptions used.
- Methods, depth, coverage, and sampling approach.
- Evidence, conclusions, findings, and confidence levels.
- Current risks, limitations, and undetermined items.
- Remediation plans, owners, and needed decisions.
- Conditions triggering re-assessment.

Technical reports may go deep, yet decision summaries must highlight which gaps affect release or operation and why.

### 14.2. Example result synthesis

| Requirement | Illustrative conclusion | Basis or limitation | Action needed |
| --- | --- | --- | --- |
| SR-AUTHN-01 | MET for in-scope admin actions | Cases with and without verification level ran on specific build | Maintain checks on policy changes |
| SR-AUTHZ-01 | NOT_MET | Evidence of cross-tenant download at download point | Remediate F-01 and retest |
| SR-DATA-01 | INCONCLUSIVE | One diagnostic path inaccessible, lacking evidence | Grant access and finish assessment |
| SR-LOG-01 | PARTIALLY_MET | One permission-change channel omits required fields | Fix that channel, test error paths |
| SR-REC-01 | NOT_ASSESSED | Restore drill procedure not yet executed | Plan and execute drill |

This illustrative table does not mean the whole system passes because some rows say `MET`. Decision-makers must inspect which requirements are mandatory, which risks remain, and which limits block decisions.

### 14.3. Re-assessment triggers

Consider re-assessing when:

- Significant changes occur to data, business flows, or trust boundaries.
- Identity, authorization, config, or shared controls change.
- Incidents, new findings, or evidence contradicting past conclusions emerge.
- Compensating controls fail or risk-acceptance decisions expire.
- Applicable obligations, risk tolerance, or recovery targets change.
- Scheduled organizational review intervals arrive.

Re-assessment can scope to affected parts if impact analysis is clear. When impact cannot be bounded, widen scope to avoid applying stale results to a changed system.

## 15. Common mistakes and practice exercise

### 15.1. Mistakes undermining conclusion trustworthiness

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Running scanners only | Misses business logic, operations, and out-of-tool requirements | Design procedures from requirements and risk scenarios |
| Testing valid cases only | Unknown whether controls block unauthorized actions | Add disallowed cases and dependency failures |
| Assessing config files instead of real state | Wrong conclusions when overrides or drift exist | Inspect effective configs and versions |
| Trusting interviews without corroboration | Confuses documented process with actual execution | Inspect records and operational samples |
| Omitting sampling population | Unclear how far conclusions reach | List population, sample, and untested parts |
| Marking met despite missing evidence | Hides uncertainty and distorts decisions | Use inconclusive or not assessed |
| Scoring risk by finding count | Ignores assets, scenarios, and controls | Evaluate each scenario in context |
| Closing bugs when a fix plan exists | Records target risk as already achieved | Retest against the remediated target |
| Accepting risk then flipping status to met | Loses truth about unmet requirements | Separate technical status and risk decisions |
| Reusing evidence without checking changes | Conclusions bound to obsolete versions | Confirm representativeness before reuse |

### 15.2. Exercise

A multi-tenant service has an API, export worker, file store, and audit log system. Developers supply a clean scan report with no critical findings, authorization config screenshots, and backup-success alerts.

Build a concise Assess package:

1. Write three measurable requirements for export authorization, admin logging, and recovery.
2. Identify assessment objectives and enforcement points to check for each requirement.
3. Choose methods, samples, and test conditions; explain uncovered areas.
4. Write at least one allowed case, one unauthorized case, and one dependency-failure case.
5. Design an evidence record containing no secrets yet supporting re-verification.
6. Assume cross-tenant download succeeds in test: write the finding, confirmed scope, and unknowns.
7. Assess current risk based on evidenced controls; separate it from post-fix projected risk.
8. State finding closure criteria, risk-acceptance conditions, and re-assessment triggers.

A strong result lets readers trace backward from risk conclusions to findings, evidence, procedures, requirements, and asset protection objectives. Whenever a link is missing, the report must expose that gap so subsequent decisions rest on an accurate level of understanding.
