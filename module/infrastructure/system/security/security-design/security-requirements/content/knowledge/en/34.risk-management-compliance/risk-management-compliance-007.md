# Authorize — Risk-Based Operational Approval

## 1. What problem does Authorize solve?

A system may pass functional testing yet still lack sufficient basis to enter operation: vulnerabilities remain, recoverability is unproven, or it processes data outside the assessed scope. The project team needs an accountable decision on those remaining risks.

In the **Risk management and compliance** chapter, **Authorize** is the activity of deciding whether to allow a system to operate or be used based on analyzed risk. In the NIST Risk Management Framework (RMF), this step ties security and privacy risk acceptance to an authorized official's accountability. See definition and scope in [NIST SP 800-37 Rev. 2, Section 3.6](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=88).

For security requirements design, Authorize checks whether this argument chain holds together convincingly:

**Protection objective → threat scenario → measurable requirement → implemented measures → assessment evidence → residual risk → operational decision.**

For example, "the system must be secure" does not help an approver decide. "Every record-read API must verify the caller's tenant; cross-tenant access tests must be denied without returning record data" creates a verifiable subject.

After this lesson, learners should be able to:

- Distinguish operational authorization from authentication and request-time access authorization.
- Prepare a package sufficient for an authorized official to understand and decide on risk.
- Connect authentication, authorization, data protection, logging, and recovery requirements to concrete evidence.
- State scope, conditions, responsibilities, and decision review triggers clearly.
- Turn approval conditions into operational controls enforced in production.

## 2. Distinguishing similar meanings of "authorization"

| Concept | Question to answer | Example |
| --- | --- | --- |
| Authentication | Who is the interacting principal? | An admin logs in via IdP and completes MFA |
| Access authorization | Which actions may the principal perform on which resources? | HR staff in tenant A may only read records belonging to tenant A |
| Security authorization | Do we accept the risk of operating the system in the stated scope? | Allowing the assessed release to operate with bulk data export disabled |
| Release approval | Does the release satisfy organizational deployment readiness? | Passed tests, deployment plan, on-call coverage, rollback plan |
| Compliance review | Have applicable obligations been met, evidenced, or handled via proper mechanisms? | Evidence exists for retention, deletion, and data-access limits |

A release workflow may require both risk-based operational authorization and change approval. Both decisions may live in the same tool, provided the authority for each is clear.

This lesson focuses on **security authorization**. API access-control mechanisms remain crucial because they are part of the controls assessed prior to approval.

## 3. Where does Authorize sit in the life cycle?

RMF consists of Prepare, Categorize, Select, Implement, Assess, Authorize, and Monitor. Authorize uses assessment outputs; Monitor supplies fresh information for ongoing risk-acceptance review. This structure appears in [NIST SP 800-37 Rev. 2](https://csrc.nist.gov/pubs/sp/800/37/r2/final).

~~~mermaid
flowchart LR
    P[Prepare] --> C[Categorize]
    C --> S[Select]
    S --> I[Implement]
    I --> A[Assess]
    A --> R[Authorize]
    R --> M[Monitor]
    M --> E{Changes or new risks?}
    E -->|Yes| S
    E -->|Continue monitoring| M
~~~

The diagram shows the main flow only. In practice, updating scope or evidence can return the team to various steps.

Per [Section 3.6 of NIST SP 800-37 Rev. 2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=88), Authorize has five tasks:

| RMF Task ID | Content | Required output |
| --- | --- | --- |
| R-1 | Authorization Package | Package assembled for approval review |
| R-2 | Risk Analysis and Determination | Risk determination in organizational context |
| R-3 | Risk Response | Risk responses identified |
| R-4 | Authorization Decision | Decision to authorize or deny |
| R-5 | Authorization Reporting | Decision and risk info reported to relevant parties |

IDs R-1 through R-5 are RMF task IDs. Identifiers like REQ-AUTH-01 or RISK-EXPORT in the examples below are illustrative IDs specific to this lesson.

Do not wait until release day to look for a signer. As early as requirements specification, the project team needs to know which criteria block operation, who holds risk-acceptance authority, and what evidence must be produced.

## 4. Who is accountable for the decision?

In RMF, the **Authorizing Official (AO)** holds authority to issue risk-acceptance decisions. Others may help prepare, coordinate, and analyze; explicit risk-acceptance accountability belongs to the AO and cannot be delegated per [NIST SP 800-37 Rev. 2, Task R-4](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=92).

The table below gives a practical team mapping; actual titles depend on the organization.

| Role | Responsibility in the process | Illustrative output |
| --- | --- | --- |
| Authorizing official | Weighs risk and decides within delegated authority | Confirmed decision, scope, and conditions |
| System owner | Assembles package, explains scope, organizes fulfillment of conditions | System profile and backlog remediation plan |
| Business or data owner | Explains business impact, sensitivity, and data processing needs | Impact evaluation and usage limits |
| Security and privacy teams | Analyze threats, review requirements, support risk assessment | Determinations on controls and residual risk |
| Control assessor | Verifies control effectiveness using suitable methods and evidence | Pass, fail, or insufficient-evidence findings |
| Common control provider | Supplies info on controls inherited by the system | Protection scope of IdP, KMS, or logging platform |
| Operations team | Maintains config, monitoring, response, and recovery | Runbooks, alerts, drill results |
| Legal or compliance lead | Clarifies obligations and permitted exception mechanisms | Obligation-to-evidence mapping and gaps |

Titles like CISO, CTO, or department head do not automatically confer approval authority for every system. Organizations must designate authority matching impact level, data type, and risk scope.

Assessors verify control status; authorizing officials decide risk acceptability. A "passing" test result does not substitute for accountable operational risk decisions.

## 5. Preparing the authorization package

### 5.1. Core package components

Per [NIST CSRC — Authorization package](https://csrc.nist.gov/glossary/term/authorization_package), the package provides information needed for the authorizing official to decide; core components include an executive summary, security and privacy plans, control assessment results, and related plans of action and milestones.

For development teams, the package can follow the table below. This is an illustrative layout that can live inside existing governance tools instead of creating fragmented standalone docs.

| Component | Content aiding decisions |
| --- | --- |
| Executive summary | Who the system serves, operational benefit, notable risks, proposed decision |
| Scope and baseline | Components, environments, versions, security configs, data, integrations under assessment |
| Protection plan | Requirements, implemented controls, inherited controls, shared duties |
| Assessment report | Methods, environment, timing, results, test limitations, and findings |
| Supporting evidence | Test results, configs, sanitized logs, drill minutes |
| Residual risk list | Harm scenarios, impact, likelihood, determination confidence |
| POA&M | Tasks, owners, resources, due dates, closure criteria |
| Monitoring plan | Signals to watch, frequency, response thresholds, responders |
| Authorization proposal | Allowed scope, binding conditions, review schedule, re-evaluation triggers |

**POA&M — Plan of Action and Milestones** tracks remediation actions and deadlines. A line saying "will fix next sprint" provides insufficient tracking detail.

Example POA&M item:

- Finding: async export job has an error branch failing to meet file deletion deadlines.
- Action: add reconciliation deletion, test error branches, inspect leftover files.
- Owner: data platform team; verifier: control assessor.
- Due date: date agreed in decision.
- Closure criteria: tests across success, failure, retry, and interruption branches all meet deletion requirements.
- Interim condition: feature disabled within authorized scope; configuration monitored.

### 5.2. Evidence must match the exact target under authorization

Every piece of evidence should answer:

1. Which requirement and scenario does it verify?
2. On which version, configuration, and environment was it generated?
3. When, how, and by whom was it generated and confirmed?
4. What limitations, assumptions, or unassessed areas exist?
5. What changes require re-evaluating this evidence?

Tests on a single-tenant environment do not prove multi-tenant isolation. Backup config screenshots do not prove data can be restored. Results from older releases require impact analysis before reuse.

Packages may hold vulnerability details, infrastructure configs, and privacy info. Restrict readers, protect integrity, and version records. Executive summaries can link out to detailed evidence stored in suitably protected repositories.

## 6. Tracing from risk to requirements and assessment results

Suppose an HR record management system serves multiple tenants, integrates a shared IdP, stores documents in object storage, offers report exports, and has backup mechanisms.

Thresholds in the table below are **hypothetical learning assumptions**, not defaults imposed by NIST or statute.

| Risk scenario | Verifiable security requirement | Required evidence | Decision point |
| --- | --- | --- | --- |
| Admin account takeover | REQ-AUTH-01: all admin sessions must use approved MFA; no local login paths bypass | Tests across login paths, emergency accounts, IdP config | MFA bypass paths must be fixed or governed by an approved dedicated mechanism |
| Cross-tenant record read | REQ-TENANT-02: list, detail, search, download APIs and background jobs must enforce tenant bounds | Negative tests across tenants, roles, direct object access | Any exploitable cross-tenant read violates the example's blocking criterion |
| Stored data disclosure | REQ-DATA-03: databases, files, and backups use approved encryption and key policies; key rights restricted | Effective config, key-permission tests, data-store inventory | Encryption does not replace application and key access controls |
| Untraceable privilege edits | REQ-LOG-04: log actor, tenant, action, resource, time, outcome, correlation ID; no tokens or record content | Tests for allow, deny, error; log-pipeline outage tests | Logging gaps and detection capability must be explicitly stated |
| Unrecoverable after incident | REQ-RECOVERY-05: RTO <= 4 hours, RPO <= 1 hour for defined data scope | Timed recovery drill, integrity and usability checks | "Backup succeeded" alone does not satisfy requirement |
| Exports linger too long | REQ-RETENTION-06: temp export files and in-scope copies deleted within 24 hours | Error branch, retry, cleanup job, and retention checks | Time limits need business grounding and obligation checks |

For REQ-RECOVERY-05:

- **RTO — Recovery Time Objective** is the target duration to restore operations within agreed scope.
- **RPO — Recovery Point Objective** is the target acceptable data-loss window expressed in time.

When recording drill results, note measurement start, finish conditions, and tested data. "Database restored in three hours" does not tell whether the full service, decryption keys, and dependencies resumed working.

One requirement can have many pieces of evidence; one piece of evidence can support many requirements. Yet links must specify what was proven. For instance, an API test returning 403 does not prove object storage blocks direct URL access.

Distinguish assessment states:

- **Met:** suitable evidence supports concluding the requirement is met within assessed scope.
- **Not met:** observations show the requirement is unmet.
- **Insufficient evidence:** cannot draw a reliable conclusion yet.
- **Not applicable:** clear rationale and scope confirmed by accountable roles.

Never turn "insufficient evidence" into "met" just to complete paperwork.

## 7. Analyzing residual risk and selecting responses

### 7.1. Reading findings in business context

**Residual risk** is risk remaining after accounting for truly effective protective measures. To analyze a finding, examine:

- Affected assets and user groups.
- Threat actor access paths and prerequisites to cause harm.
- Impacts to confidentiality, integrity, availability, and privacy.
- Exposure level: internal, Internet, tenant count, user count, data types.
- Actual effectiveness of primary and compensating controls.
- Evidence reliability and unverified assumptions.
- Dependencies on other systems or providers.

A vulnerability severity score is a helpful input yet does not dictate operational risk. The same bug causes different consequences between a test environment using synthetic data and a public environment holding sensitive data.

Also avoid adding or multiplying qualitative levels like "high," "medium," "low" and treating the result as statistical probability. If using internal scales, explain their meaning and limits.

### 7.2. Comparing against organizational acceptance criteria

Organizations must express risk tolerance and acceptance thresholds as usable criteria. Illustrative examples:

- Do not allow operation if an exploitable cross-tenant access path remains proven.
- Do not process real data without proven recovery for essential data scope.
- Consider limited operation only when exposure-reduction measures are deployed and verified.
- High-impact unknowns must be investigated further before concluding.

These are criteria of the hypothetical organization, decided upfront and applied consistently. "Critical" or "high" scanner labels are not universal approval rules for every system.

### 7.3. Selecting risk responses

| Response | Expression in requirements and decisions |
| --- | --- |
| Mitigate | Add or fix controls, retest, and update residual risk |
| Avoid | Do not deploy the feature or do not process the risk-creating data |
| Share or partially transfer | Define responsibilities with providers, contracts, or insurance; assess risk retained by the organization |
| Accept | Authorized official records specific risk within stated scope and conditions |

An untested WAF cannot automatically count as an effective compensating control for a blocked scenario. Buying an external service also does not prove all data obligations transferred to the provider.

In compliance governance, check exception rules of the governing requirement itself. Internal risk acceptance does not grant permission to skip a mandatory obligation. If obligation scope is unclear, clarify before treating a gap as acceptable.

## 8. Making decisions and recording clear conditions

### 8.1. Decision types in RMF

[NIST SP 800-37 Rev. 2, Appendix F](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=160) distinguishes:

- **Authorization to Operate — ATO:** permits a system to operate.
- **Authorization to Use:** permits an organization to use a system based on reviewing relevant authorization info.
- **Common Control Authorization:** authorizes shared control sets for system inheritance.
- **Denial of Authorization:** refuses authorization.

An ATO can include suitable limits, conditions, and timeframes. The internal phrase "conditional authorization" here merely describes a constrained decision; it does not invent a separate standard RMF decision type.

If a package is incomplete, reviewers may request extra evidence. A "pending information" workflow state must never be misread as permission to operate.

### 8.2. How specific must a decision be?

Readers of a decision must be able to determine:

1. Who decided, under what authority, and when?
2. Which system, version, environment, config, and data are in scope?
3. Which records and evidence versions form the basis?
4. Which risks are accepted, and why?
5. Which conditions must finish before starting operation?
6. Which conditions must be sustained during operation?
7. Who handles backlog items, by what deadline, and with what closure criteria?
8. When is the next review, when does it expire, and what triggers early re-review?

Decision details, conditions, timeframes or review frequency, and triggers are described in [NIST SP 800-37 Rev. 2, Appendix F — Authorization Decision Information](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=166).

"Approved for deployment, security will monitor" names neither risk, scope, nor concrete actions. Useful conditions are inspectable, e.g.: "asynchronous data export is disabled; any change enabling it requires re-assessment and re-approval prior to rollout."

## 9. Example: authorizing a limited operational scope

### 9.1. Context and assessment results

The HR system prepares a pilot run with 50 users across two tenants. Intended configuration allows async report exports.

Hypothetical assessment results:

- REQ-AUTH-01 passes across defined admin flows.
- REQ-TENANT-02 passes across assessed APIs, file downloads, and background jobs.
- REQ-DATA-03 and REQ-LOG-04 have evidence matching proposed baselines.
- REQ-RECOVERY-05 passes: drill measured 3h 20m recovery time and 35m data-loss window.
- REQ-RETENTION-06 fails for async export: an error branch leaves files for 36 hours instead of the example's 24-hour cap.

The team does not flip the final result to "pass" just to smooth release.

### 9.2. Narrowing scope before proposing authorization

The team proposes a pilot config without async export. Before submitting for decision, they must:

1. Disable both the API endpoint and corresponding background jobs.
2. Clean up lingering export files and verify results per requirement.
3. Test that direct call paths cannot generate export files.
4. Add detection for config changes re-enabling the feature.
5. Update scope, threat model, and evidence to match the narrowed configuration.

The REQ-RETENTION-06 finding stays open for the full feature. Disabling the feature cuts exposure during pilot operation; it does not prove the feature meets deletion requirements.

Residual risks to weigh include unauthorized config changes, test coverage limits, and impact if pilot limits expand.

### 9.3. Illustrative decision record

Names, timestamps, and IDs below are synthetic data for learning purposes.

~~~yaml
decision_id: AUTHZ-HR-PILOT-01
authorization_type: authorization_to_operate
scope:
  system: HR Portal
  environment: production-pilot
  release: 2.4.0
  configuration_baseline: hr-pilot-no-async-export-v1
  max_users: 50
  max_tenants: 2
  async_export_enabled: false
basis:
  assessment_report: ASSESS-HR-PILOT-v3
  evidence_manifest: EVIDENCE-HR-PILOT-v3
  risk_register: RISK-HR-PILOT-v2
risk_acceptance:
  risk_id: RISK-EXPORT-CONFIG-DRIFT
  rationale: >
    Accept residual risk for the narrowed pilot scope,
    based on evidence of export disablement and config monitoring.
preconditions:
  - Verify export API and workers are disabled
  - Verify cleanup of existing temporary export files
  - Verify configuration-change alert delivery
operating_conditions:
  - Do not enable asynchronous export
  - Do not add tenants or exceed the authorized user limit
  - Review configuration drift and security alerts daily
poam:
  item: POAM-HR-06
  owner: Data Platform Team
  due_at: "2027-02-10T18:00:00+07:00"
  closure: Retest all export cleanup scenarios and verify retention
effective_at: "2027-02-01T09:00:00+07:00"
review_at: "2027-02-08T09:00:00+07:00"
expires_at: "2027-02-15T18:00:00+07:00"
review_triggers:
  - Attempt to enable asynchronous export
  - Tenant-isolation control failure
  - Material change to identity, data scope, or storage
approver_role: Designated Authorizing Official
approval_record: Reference to authenticated approval record
~~~

This is an illustrative content structure. A role field or an "approved" string does not by itself prove authorization occurred. Real records must link to evidence verifying the right person, right authority, and exact decision version.

The effective start time matters only once pre-operation conditions are fulfilled. A POA&M due date does not automatically turn the feature back on. After fixing and testing, expanding scope must still follow change and authorization procedures.

If remediation misses the deadline, owners must report beforehand. Never silently extend dates or treat silence as continued risk acceptance.

## 10. Embedding authorization conditions into SDLC and operations

### 10.1. Generating records from development activities

To prevent paperwork piling up at project end:

- During analysis: record assets, obligations, threat actors, and impact levels.
- During specification: assign requirement IDs, verification criteria, and blocking conditions.
- During design: identify trust boundaries, inherited controls, and dependency assumptions.
- During implementation: store configs and control versions alongside the release.
- During assessment: generate evidence linked to requirements and baselines.
- During authorization: synthesize results into a clearly scoped decision.
- During operation: sustain conditions and respond to new risk signals.

Teams can use document repos, GRC tools, or change management systems. Tools help only when data links are inspectable and records stay fresh.

### 10.2. Automating measurable condition checks

Deployment pipelines can inspect authorization records to block out-of-scope deployments:

~~~text
1. Verify decision provenance and integrity.
2. Check approver holds authority for system scope.
3. Match release, environment, and configuration against authorized scope.
4. Check decision is active and not revoked.
5. Confirm pre-deployment conditions are completed.
6. Check no unhandled review-trigger events are active.
7. If satisfied, proceed with organization-permitted rollout workflow.
~~~

Pipelines help enforce decisions. They do not become risk-acceptors, and all automated tests passing green never substitutes for an authorized official's decision.

Even small patches need impact review. Evidence may be reused when relevant scope holds; changes to authentication, tenant isolation, or data storage typically demand deeper analysis.

### 10.3. Monitoring conditions and handling breaches

| Condition in the example | Monitoring signal | Predefined response |
| --- | --- | --- |
| Keep async export disabled | Config change or export job triggered | Block change if possible, notify system owner, require scope review |
| Maintain tenant isolation | Control misconfig or cross-tenant event detected | Trigger incident response, isolate affected part, notify authority |
| Stay within pilot scale | Provisioned users and tenants count | Block expansion or require change approval before adding |
| Preserve traceability | Log stream loss, missing events, internal latency breach | Investigate, restore logging, assess gap impact |
| Complete POA&M | Task state, retest evidence, due dates | Report overdue risk early; review operating conditions or end scope |
| Maintain recoverability | Backup failures, key changes, recovery test results | Fix dependencies and re-evaluate RTO/RPO fulfillment |

Actions to halt or restrict systems must be defined in decisions and runbooks. Consider business safety, continuity, and data protection when executing them.

## 11. Ongoing authorization and re-evaluation

[NIST SP 800-37 Rev. 2, Appendix F](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=158) describes **ongoing authorization** as subsequent decisions regarding risk and risk acceptance based on monitoring information and defined frequencies or events.

Distinguish:

- **Continuous monitoring:** produces and updates info on controls, configurations, threats, and system state.
- **Ongoing authorization:** authorizing official uses that info to continually determine and accept risk.
- **Reauthorization:** re-executing the authorization decision when circumstances, deadlines, or risk levels demand it.

Having monitoring dashboards does not mean a system is indefinitely authorized. Transitioning to ongoing authorization requires a sufficiently reliable monitoring program and clear decision rules, per [NIST SP 800-37 Rev. 2, ongoing authorization preconditions](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf#page=168).

For the example system, evaluate these changes under the chosen process:

- Exposing APIs to the Internet or integrating a new partner.
- Adding sensitive data types or new data-processing purposes.
- Changing IdP, tenant policies, or privileged access mechanisms.
- Enabling a feature excluded from authorized scope.
- Discovering a new exploit path altering risk determinations.
- Failing to sustain committed logging, backups, or monitoring programs.

Not every change requires redoing the entire package. Perform impact analysis, identify still-usable evidence, and route to the proper person per process. Changes exceeding scope or pushing risk past tolerance must be resolved before continuing to rely on the old decision.

## 12. Flaws that invalidate decisions

| Flaw | Consequence | Fix |
| --- | --- | --- |
| Relying solely on vulnerability scans | Misses business logic flaws, privacy, and recoverability | Combine evidence per requirement and harm scenario |
| Reusing another release's evidence without impact analysis | Unknown whether controls still hold | Bind evidence to baselines and record reuse rationale |
| Writing "accept all residual risks" | Cannot tell what was actually weighed | List specific risks, scope, rationale, and conditions |
| Calling planned measures effective controls | Understates current risk | Separate implemented, verified, and planned states |
| Using POA&M to bypass blocking criteria | System operates while mandatory conditions fail | Enforce blocking criteria and handle exceptions via proper authority |
| Assuming an approved IdP makes the app safe | Ignores integration configs and app-owned controls | Assess inherited parts, usage rules, and app-owned duties |
| Expanding scope after signing | Decision no longer matches live target | Enforce change control and review decisions before expansion |
| Equating ATO with compliance certification | Overstates decision scope | Map each obligation to corresponding assessment results |
| Running past expiration because nobody objected | No valid authorization basis under chosen governance | Track deadlines and review or terminate per conditions |

## 13. Pre-submission package self-review criteria

This is a package-readiness check, not a substitute for specialist assessment or an authorizing official's decision.

- [ ] Scope clearly states version, environment, data, tenants, integrations, and config.
- [ ] Key security requirements have measurable criteria linked to risks.
- [ ] Authentication, authorization, data, logging, and recovery results carry matching evidence.
- [ ] Failed and insufficient-evidence items retain their true meaning.
- [ ] Residual risks state impact, assumptions, real controls, and conclusion limits.
- [ ] Compliance obligations and related exception mechanisms are clarified.
- [ ] Authorizer and authority are clearly identified.
- [ ] Pre-operation conditions, ongoing conditions, and scope limits are inspectable.
- [ ] POA&M lists owners, due dates, resources, and verification criteria.
- [ ] Decision includes review schedule, validity rules, and early-review triggers.
- [ ] Operations knows what actions to take when conditions stop holding.
- [ ] Records and evidence are protected, versioned, and delivered to the right people.

## 14. References

- [NIST SP 800-37 Rev. 2 — official publication page](https://csrc.nist.gov/pubs/sp/800/37/r2/final): RMF context and system life-cycle relationship.
- [NIST SP 800-37 Rev. 2 — full text](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf): Section 3.6 on Authorize; Appendix F on packages, decision types, and maintaining authorization.
- [NIST CSRC Glossary — Authorization package](https://csrc.nist.gov/glossary/term/authorization_package): components and purpose of the authorization package.
