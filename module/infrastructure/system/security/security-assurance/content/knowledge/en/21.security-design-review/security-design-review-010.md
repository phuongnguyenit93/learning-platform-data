# Design Review Conclusion

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **security design review conclusion** is and why valuable conclusions must include **scope, baselines, arguments, evidence, limitations, conditions, and accountable owners**.
- Distinguish **design review decisions**, **design approval**, **implementation verification**, **security requirement acceptance**, **risk acceptance**, and **release approval**.
- Select appropriate statuses: `DESIGN_APPROVED`, `CONDITIONALLY_APPROVED`, `CHANGES_REQUIRED`, `BLOCKED`, `INSUFFICIENT_EVIDENCE`, or bounded conclusions following established governance structures.
- Evaluate review input quality, coverage of threats/assets/data flows, security controls, and evidence; recognize when there is **insufficient basis** for an affirmative conclusion.
- Draft testable **findings, mandatory conditions, exception decisions, action plans, and closure criteria**; apply independent challenge and risk-proportional approval authority.
- Apply the **Claim – Argument – Evidence (CAE)** model to author review conclusions that never exceed what evidence actually supports.
- Construct conclusion record templates for **Java/Spring Boot** designs encompassing APIs, queues, workers, databases, object storage, IAM, KMS, logging, and third parties.
- Establish **re-review** triggers when architectures, permissions, data types, environments, threats, or invalidated assumptions/evidence change.

## 1. What Is a Design Review Conclusion?

A **security design review conclusion** is a formal, bounded assessment of how well a **clearly identified design** addresses security objectives, security requirements, trust boundaries, threat scenarios, and control decisions within the **review scope**. It states:

1. **What was examined?** Design, revision, target environment, services, data flows, and exclusions.
2. **Based on what criteria?** Requirements, risks, threat models, policies, architecture standards, and review criteria.
3. **What evidence was inspected?** DFDs, ADRs, API contracts, IAM models, design alternatives, review comments, and any existing test results.
4. **What was found?** Adequate/inadequate controls, unverified assumptions, findings, trade-offs, and residual risks.
5. **What is the decision?** Approved, conditionally approved, changes required, blocked, or insufficient evidence.
6. **Who is accountable?** Design owners, security reviewers, data/risk owners, approvers, and implementers.
7. **What happens next?** Actions, deadlines, release gates, verification plans, exception expirations, and re-review triggers.

A single phrase like "**Reviewed, OK**" is not an adequate conclusion. It fails to tell anyone what was covered, which conditions were checked, who held decision authority, or what future implementers must preserve to avoid breaking approved assumptions.

### 1.1. Opening Example

A learning platform plans to provide a grade-sheet export feature via a Spring Boot API. Proposed flow:

```text
Teacher → Grade Export API → Job Queue → Export Worker
                                    ├→ Grades Database
                                    └→ Private Object Storage → Download API → Teacher
                                               └→ Audit / Monitoring
```

Post-review, the team claims "the design is secure because JWT, HTTPS, and storage encryption are enabled." Yet the facts show:

- The controller checks only role `TEACHER`, without checking teacher–class assignments or tenant.
- Queue messages carry client-sent `tenantId`; the worker uses a DB account reading all grade tables.
- The download path checks file existence without verifying file ownership.
- Object storage is private, yet presigned URLs can be shared out of scope.
- No design covers revoking access if class assignments change while jobs sit queued.

In this situation, **a `DESIGN_APPROVED` conclusion is unfounded**. The right conclusion must document these flaws, impact levels, violated requirements, un-evidenced scope, design remediation actions, and decision status per policy. When flaws open unauthorized data access paths lacking valid mitigations, the review may conclude **`CHANGES_REQUIRED` or `BLOCKED`**; controls like TLS must never compensate for missing authorization.

### 1.2. Conclusions Are Not Absolute Guarantees

A thorough design review proves **the design was reasonably analyzed given available knowledge, scope, and evidence at assessment time**. It **does not prove**:

- Final code has zero implementation bugs.
- Runtime network/IAM/KMS configurations definitely match diagrams.
- No unidentified threats or bypasses exist.
- All vendors/third parties comply with every requirement.
- All future edits fall within the approved scope.

For the **SECURITY_SECURITY_ASSURANCE** service, a design review conclusion is an **evidence-backed decision inside a continuous assurance chain**, never a certificate of "absolute system security."

## 2. Distinguishing Five Commonly Confused Decisions

| Decision | Question to Answer | Core Evidence | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Design review conclusion** | Does the proposed design reasonably address security concerns and what conditions remain? | Baselines/DFDs/threat models, requirements, decisions, review artifacts. | Code or runtime controls already pass. |
| **Design approval** | May work proceed into design/implementation on this baseline under conditions? | Review conclusion, authority, and control plan. | Production release is permitted immediately. |
| **Security requirement acceptance** | Is the requirement satisfied with tests/evidence in the exact scope? | Design + implementation + tests + runtime evidence per requirement. | Other requirements or out-of-scope parts also pass. |
| **Risk acceptance / exception** | Are residual risks or deviations accepted by proper authority within permitted bounds? | Risk assessment, compensating controls, owner, expiry, and decision. | Technical findings turned into PASS. |
| **Release / go-live approval** | Do combined gates and conditions permit deployment/release? | Builds, tests, runtime readiness, operations, risk/exception statuses. | Design no longer needs re-review. |

### 2.1. Three Tiers of Assurance

**Design effectiveness:** If controls are implemented strictly as designed, will they address the threats and requirements?

**Implementation effectiveness:** Do code, IaC, configurations, policies, and dependencies faithfully implement the design decisions?

**Operating effectiveness:** Do controls operate consistently in the live runtime environment, including failures, drift, credential changes, and incidents?

A conclusion grounded solely in DFDs, ADRs, and workshops **speaks primarily to design effectiveness**. If tests and runtime artifacts were also inspected, note them while **classifying evidence tiers**, never turning a design review accidentally into an operating effectiveness certification.

### 2.2. The Trouble with the Word "Approved"

In many organizations, "approved" may mean only:

- Approved **to begin implementation**.
- Approved **after modifying certain decisions**.
- Approved **subject to unverified assumptions**.
- Approved **for one specific environment and revision**.
- Approved **for testing purposes**, not yet cleared for production deployment.

Therefore, always state **approved for what**, **under which conditions**, **on which design version**, **by whom**, and **until which trigger**.

## 3. Input Conditions Before Issuing a Conclusion

A reviewer must never sign off on diagrams missing high-risk components and flows. To determine whether the review has adequate grounding, check at least these categories:

### 3.1. Baselines and Traceability

| Artifact | Required Content | Impact If Missing |
| --- | --- | --- |
| **Architecture/design revision** | Version, change ID, target services/environments/regions. | Implementers do not know which design version applies. |
| **Data Flow Diagram (DFD)** | Actors, entry points, trust boundaries, data, queues, storage, external recipients. | Risk of missing bypass paths or data exfiltration. |
| **Asset/data inventory** | Data classifications, owners, purposes, retention, key/secret dependencies. | Impact gets underestimated. |
| **APIs/events/schemas** | Routes, inputs/outputs, claims, IDs, message topics, error paths. | Misses BOLA, tampering, mass assignment, and leaks. |
| **Identity/permission model** | Human/workload identities, roles, resource relationships, privileged actions. | Unclear who can do what on which object. |
| **Threat model/risk assessment** | Attack scenarios, prioritization, assumptions, and mitigations. | Review falls back to generic checklists, missing real risks. |
| **Security requirements** | IDs, scope, acceptance criteria, control/test mappings. | No clear benchmark to conclude adequacy. |
| **ADRs/design options** | Choices, trade-offs, alternatives, and rationale. | Unclear why a given residual risk was accepted. |
| **Deployment/operations design** | Networking, IAM, KMS, logging, backup/DR, failure behavior, and monitoring. | Design stays secure only on paper with no enforcement plan. |
| **Previous findings/changes** | Open findings, exceptions, incidents, and recent edits. | Re-approving a known unresolved issue. |

Small reviews do not always need massive dossiers. Low-risk features can use concise diagrams/ADRs or approved templates. Yet if **key data flows or trust boundaries are unknown**, never assume completeness merely to hit deadlines.

### 3.2. Verifying Input Freshness

Reviewers should reconcile document versions against:

- Source/architecture repositories and release scope.
- Service catalogs, API routes, topic/queue registries, and dependency inventories.
- Cloud accounts/projects, VPCs/subnets/SGs, Kubernetes workloads, namespaces, ingress/egress.
- Role/tenant relationships, workload service accounts, KMS/secret consumers.
- Partners, analytics/log sinks, backups/replicas, regions, and data retention.
- Findings from audits, penetration tests, incidents, and operations.

**An old architecture diagram omitting a new service does not prove that service does not exist.** Where inventories are incomplete, state the coverage gap and issue `INSUFFICIENT_EVIDENCE` when conclusions depend on those facts.

### 3.3. Mandatory Scope Questions

Prior to review, agree on:

1. What are the **system/feature name** and business objective?
2. Which **revision/baseline** is examined, and what changed since the prior version?
3. Which **production, staging, tenants, regions, or deployments** are covered?
4. Which flows sit in scope: APIs, jobs, databases, files, logs, backups, vendors?
5. Which items are **out-of-scope**, why, and who owns separate reviews?
6. Which threats, security objectives, requirements, or obligations form the primary criteria?
7. Do reviewers possess sufficient expertise and independence for the risk level?
8. Which evidence **cannot exist prior to implementation**, and what follow-up verification conditions apply?

A strong conclusion might say "approved for implementation, not yet for production release"—explicitly preventing scope overreach.

## 4. Conclusion Status Set and Meaning

No single taxonomy binds every organization. Below is a **proposed model** separating review outcomes from delivery schedules and residual risk.

| Status | When to Use | Effect |
| --- | --- | --- |
| **`DESIGN_APPROVED`** | Mandatory design criteria met with zero blocking design issues in scope; clear verification plan and owners. | Can proceed through approved lifecycle/gates; **not an automatic go-live PASS**. |
| **`CONDITIONALLY_APPROVED`** | Sufficient basis to proceed **within explicit limits**, with finite conditions carrying owners, deadlines, blocking stages, and check criteria. | Advances only to stated stages; never auto-opens production before conditions pass. |
| **`CHANGES_REQUIRED`** | Design flaws/gaps need fixing before approval, or review proves current approach fails requirements. | Revise baseline and re-review changes and impacted areas. |
| **`BLOCKED`** | Severe blocker or unmet mandatory policy prohibits advancing to the next stage. | Halts blocked stage; requires escalation or alternative design. |
| **`INSUFFICIENT_EVIDENCE`** | Missing scope, DFD, security model, threat/control rationale, or proof needed to judge. | Gather/revise docs; never treat unknowns as PASS/FAIL. |
| **`OUT_OF_SCOPE` / `DEFERRED`** | Item excluded with documented rationale and separate owner, or assessment deferred under valid plans. | Provides zero assurance for unexamined items; records dependencies and limits. |

### 4.1. Design Approved Still Requires Release Controls

For instance, a design specifies server-side authorization by course/tenant, trusted-scope job records, private storage, and a download gateway. Reviewers can approve the **design model** if requirements, threat models, and failure modes are well-handled, yet implementation must still prove:

- Policies enforce accurately across controllers/services/workers/downloads.
- Positive/negative tests execute using same-role/cross-course/cross-tenant fixtures.
- IAM/NetworkPolicies and bucket access hold on deployment.
- Logs, data minimization, TTLs, key lifecycles, and recovery match scope.
- Findings/conditions are remediated and retested.

Never write "security complete" merely upon approving blueprints.

### 4.2. Conditional, Not "Fuzzy PASS"

`CONDITIONALLY_APPROVED` is valid only when conditions:

- Clearly state **what must be done** and why;
- Assign an **owner** and deadline/lifecycle milestone;
- Specify **evidence/acceptance criteria**;
- Name **permitted stages** and **blocked stages**;
- Carry reviewer/approver sign-off per policy;
- Have reliable automated or manual tracking;
- Define **expiration, revocation, or re-review** if conditions go unmet.

Example: "API and authorization design approved for implementation. **Do not deploy to production** until bucket policies are reviewed and worker-side re-authorization is proven by tests." That is a concrete condition—not "approved, security will check later."

### 4.3. Missing Evidence Differs from Confirmed Flaws

- If the review proves the download design lets any user knowing `exportId` download others' files, that is a **design flaw / `CHANGES_REQUIRED` or `BLOCKED`**, not merely "missing evidence."
- If diagrams fail to indicate whether the download endpoint enforces authz and no detailed design exists, that can be **`INSUFFICIENT_EVIDENCE`** requiring additions before concluding.
- If a sound control is designed yet part of implementation remains untested, **design** may be approved in scope while **implementation acceptance** remains pending or un-evidenced.

Never use missing-evidence statuses to dodge logging a proven flaw; nor claim a flaw exists purely because facts are absent.

## 5. Risk- and Criteria-Based Decision Matrix

Reviewers must not pick statuses based on a gut feeling of "looks okay." Define **decision factors** and thresholds per governance/risk appetite without inventing pseudo-precise scores.

| Criterion | Core Question | Conclusion When Substantial Gaps Remain |
| --- | --- | --- |
| **Security objectives and risk** | Does the design mitigate identified high-impact threats? | Require changes or block if material threats lack mitigations. |
| **Scope/data-flow completeness** | Are assets, actors, entry points, side paths, and external recipients named? | Insufficient evidence when key population is missing. |
| **Authorization model** | Can users/services execute only permitted actions on right objects/tenants? | Block/require changes when unauthorized access paths appear. |
| **Data protection/privacy** | Are classification, minimization, retention, encryption, auditing, and transfers suitable? | Fix/condition privacy review; never assume compliance. |
| **Controls at trust boundaries** | Does every boundary cover identity, validation, authz, failure modes, and owners? | Require clear control design if bypasses exist. |
| **Failure and abuse modes** | Are timeouts, retries, duplicates, replays, stale access, and compromises handled? | Conditional or rework depending on risk level. |
| **Architecture/deployment feasibility** | Can IAM, networking, KMS, monitoring, and backups enforce the plan? | Revise design if controls are unworkable. |
| **Evidence quality** | Do artifacts carry versions, owners, provenance, scope, and clear answers? | Insufficient evidence or narrow the claim. |
| **Findings/exceptions** | Do all issues have owners, priorities, conditions, and proper authority? | Refuse approval while blockers stay unaddressed. |
| **Verification plan** | Are implementation and runtime tests/evidence defined? | Never treat design approval as unconditional release. |

### 5.1. No Rigid PASS Formula Fits All Cases

Organizations may define severity tiers like Critical/High/Medium/Low, yet must establish **clear definitions, classification rules, and authority**. Never declare broadly "≤ 2 High findings still PASSES" without risk-acceptance policies and evaluating data sensitivity.

For example, cross-tenant grade leakage can be a blocker even if it is the sole finding. Conversely, an inconsistent diagram label preserving all security properties can be logged as a non-blocking action with clear owner and fix criteria.

### 5.2. Situations Commonly Requiring Escalation

- Design permits reading personal data/grades across roles or tenants.
- Signing/encryption keys, secrets, or management privileges hold overly broad scope relative to assets.
- Unverified data-processing/vendor/regional obligations where features depend on them.
- Controls assume "trusted internal service" while attackers can exploit/spoof workloads.
- No feasible way to enforce, test, or audit mandatory controls.
- Previously discovered critical findings remain unaddressed or lack valid risk decisions.

Legal/regulatory and contractual obligations **must be checked by authorized specialists against active texts**, never waived by internal convenience decisions.

## 6. Authoring Conclusions with All Essential Elements

A quality review conclusion should follow this structure:

```text
DECISION:
  State:
  Allowed next stage:
  Blocked stage / release restriction:
SCOPE:
  System, feature, design revision:
  Environments/regions, assets and flows:
  Explicit exclusions:
BASES:
  Security objectives, requirements and threat/risk sources:
  Reviewed artifacts, versions and dates:
FINDINGS:
  Blocking, non-blocking, unknown and accepted risks:
RATIONALE:
  Why selected decision follows from criteria/evidence:
CONDITIONS AND FOLLOW-UP:
  Action, owner, due date, re-test/approval and closure gate:
AUTHORITY:
  Reviewer(s), decision maker, role and decision timestamp:
REVIEW AGAIN WHEN:
  Material changes, conditions expire, new findings or incidents:
```

### 6.1. Example of an Inadequate Conclusion

> Review completed. Design is secure enough. Security team agreed. Team can release.

Problems: lacks scope, revision, requirements, rationale, evidence, owners, reviewers, findings, and release authority. This is **not** an auditable conclusion.

### 6.2. Example of a Grounded Conclusion (Illustrative)

> **Conclusion: CHANGES_REQUIRED.** Reviewed `grade-export` design revision `D-4`, targeting production cluster `learning-prod`, covering job-creation API, queue, worker, grades database, object storage, download, and auditing. Current design checks only role TEACHER at the API without course/tenant policies for worker and downloads. This fails `SR-GRADE-AUTHZ-01` and creates cross-class export exposure. Team must update trust-source policies, job/permission models, and download gateway; submit revised DFD/ADR and test plan for re-review. **Production release not approved.** Analytics vendor and backup key dependencies are assigned separate owner reviews and excluded from any PASS conclusion.

This sample conclusion **does not assert a breach occurred**; it records potential requirement violations in the described design. Reviewers must attach exact evidence IDs and authorized signers in live records.

### 6.3. Concise Without Dropping Critical Details

In executive briefings, conclusions can fit one paragraph while linking to a **complete decision record**. A line like "Approved with conditions; see ADR-12, F-03/F-05, gate G-PROD-4" works only if references exist, remain accessible, and cannot be altered casually post-sign-off.

## 7. Managing Findings, Conditions, Recommendations, and Unknowns

Do not dump all review comments into an uncategorized list. Different items serve distinct purposes:

| Category | Meaning | Example | Closure Method |
| --- | --- | --- | --- |
| **Blocking finding** | Design flaw or missing control halting stage advancement. | Missing object-level authorization for grade sheets. | Design revision + re-review; followed by implementation check. |
| **Non-blocking finding** | Real issue that policy permits resolving under bounded action. | Suboptimal log schema for a low-risk event. | Owner, deadline, evidence, and review closure. |
| **Condition** | Requirement that must be satisfied before a specific stage/release. | Worker revoked-access tests required before production. | Evidence, reviewer/authority sign-off at gate. |
| **Recommendation** | Helpful improvement that is not necessarily a mandatory requirement. | Adopt shared policy library in other services. | Backlog owner/decision by priority. |
| **Unknown/assumption** | Unverified premise capable of altering conclusions. | Unclear if external support accesses object storage. | Discovery/validation; reassess impact. |
| **Accepted risk/exception** | Scoped deviation validly approved by authority if policy permits. | Extend credential overlap due to dependency with compensating controls. | Risk register + expiry; never mark control PASS. |

### 7.1. Findings Must Be Verifiable

A finding should contain:

- ID, title, factual description, and type/priority.
- Linked requirement/security objective/threat.
- Affected assets/data category, actors, trust boundaries, environment, and design revision.
- Abuse path and impact conditions; distinguish **vulnerable design** from **exploited data**.
- Evidence IDs, sources, and limitations.
- Remediation options, chosen decision, and rationale.
- Owner, due date, reviewer, acceptance criteria, and impacted gates.
- State, residual risk, exceptions if any, and retest/re-review triggers.

Example:

```yaml
finding_id: "SDR-F-017"
type: "BLOCKING_DESIGN_FINDING"
requirement_id: "SR-GRADE-AUTHZ-01"
asset: "course-grades"
scenario: "Same-role teacher requests another tenant's export"
trust_boundary: "request-to-api-and-worker-to-data"
design_revision: "D-4"
evidence_ref: "<versioned-API-and-worker-flow>"
impact: "Unauthorized disclosure of grade data"
remediation: "Server-defined scope, worker re-check, authorized download"
owner_role: "grade-export-service-owner"
due_date: "<approved-date>"
closure_criteria:
  - "Reviewed DFD and authorization decision flow"
  - "Positive and negative test plan for cross-course/tenant"
  - "Independent review of revised control design"
status: "OPEN"
```

This is a **finding template**, not a real incident. Never insert real usernames, live student records, or tokens solely for illustration.

### 7.2. Conditions Must Carry Lifecycle Constraints

A condition should specify:

```text
CONDITION-ID: COND-04
Applies to: D-5 / production release
Required outcome: Export worker must not process revoked/expired jobs
Proof: Negative tests for permission revocation + reviewed runtime IAM
Owner: Grade export engineering lead
Due: Before production deployment gate
Verifier: Security reviewer
Failure response: Block production; create finding and re-plan
```

"Security will check later" lacks outcome, owner, and deadline. "Fix post-launch" can violate release policy if it is a mandatory control. **Approved conditions never mean silently dropping findings.**

## 8. Claim – Argument – Evidence Reasoning for Conclusions

The **Claim – Argument – Evidence (CAE)** model compels reviewers to state what they hold true, why the reasoning holds, and what evidence backs it.

### 8.1. Design Review Claim

**Claim D-1:** "The `grade-export` design revision D-5 has been evaluated across the `API–queue–worker–data store–download` scope, and critical security requirements for object/tenant authorization, data minimization, workload permissions, and auditing are addressed by defined controls, with items awaiting verification explicitly stated."

### 8.2. Argument

1. **Population:** System/flow inventory and DFD identify actors, data categories, entry points, and trust boundaries.
2. **Threat coverage:** Abuse cases for BOLA, cross-tenant access, queue tampering, stale permissions, leaked URLs, log leaks, and worker compromise were examined.
3. **Control appropriateness:** Every material threat has a feasible policy/enforcement point or risk-reduction plan.
4. **Requirements traceability:** Every control maps to a requirement ID, owner, and acceptance criteria.
5. **Design decisions:** Alternatives/trade-offs, failure modes, known limitations, and residual risks have authorized decisions.
6. **Verification plan:** Required post-implementation tests and runtime evidence are assigned to owners and gates.

### 8.3. Evidence

| Argument Point | Required Evidence | What Evidence Does Not Prove Alone |
| --- | --- | --- |
| Complete flows | Versioned DFDs, asset/API/service inventories, scope decisions. | That systems outside the inventory do not exist. |
| Threats examined | Threat scenarios, review comments, attack-path analysis. | That no new threats or zero vulnerabilities exist. |
| Authorization design | Policy model, course–teacher/tenant relationships, decisions, planned tests. | That code enforces it accurately at runtime. |
| Workload/data controls | IAM design, object storage/queue policies, DLP/log handling design. | That effective permissions are applied. |
| Decision rationale | ADRs, trade-offs, approved requirements, reviewer challenges. | That risk is accepted without proper authority. |
| Conditions and follow-up | Findings register, action owners, verification gates. | That work is complete merely because actions exist. |

### 8.4. Claims Never Permitted from Design Artifacts Alone

Never write "**production blocks every cross-tenant request**" with only designs in hand. That claim requires **positive/negative integration tests, runtime policies, deployed builds, and path coverage**. Record it as a **future implementation/operating assurance claim** to gather evidence at later gates.

**Credible conclusions separate:**

- **Design claim:** controls are suitably designed within scope.
- **Implementation claim:** controls are implemented and tested on the exact version.
- **Operating claim:** controls operate in live environments without out-of-bounds drift.

## 9. Approval Authority and Independent Challenge

### 9.1. Roles

| Role | Responsibility in Conclusion |
| --- | --- |
| **Design owner/architect** | Prepare baseline, explain decisions/trade-offs, own remediation actions. |
| **Service/product owner** | Confirm business objectives, scope, and deployment impact. |
| **Data owner/Privacy reviewer** | Data quality, purposes, classification, retention, transfers, and applicable obligations. |
| **Security reviewer** | Verify security objectives, threat models, trust boundaries, requirement/control mappings, and conditions. |
| **Platform/Operations** | Quality of IAM, networking, KMS, runtime monitoring, backup/DR, and operations plans. |
| **QA/Verification lead** | Design test methods, fixtures, positive/negative tests, and evidence plans. |
| **Risk owner** | Decide risk acceptances/exceptions within authority where allowed. |
| **Decision authority / architecture board** | Approve design/release gate conclusions per governance after reviewing evidence and findings. |
| **Independent assurance/auditor** | Assess reasoning and evidence quality; verify closures when required. |

Roles may overlap by organizational size, yet **design authors should never be the sole approvers of high-risk exceptions to their own designs**, and authority to accept residual risk must be defined by governance rather than technical job titles alone.

### 9.2. What Sign-Off Must Explicitly State

Decisions/sign-offs need at minimum:

1. Review ID, version, and examined baseline/revision.
2. Decision state and permitted next lifecycle stage.
3. Criteria, sources, evidence references, and claim limitations.
4. Blocking findings, non-blocking items, conditions, and unresolved assumptions.
5. Separate risk/exception decisions and authority if applicable.
6. Reviewers/approvers, roles, timestamps, integrity protections, and edit history.
7. Re-review triggers and tracking owners.

Never treat an email saying "OK" without baseline/scope as blanket approval for future changes.

### 9.3. Disagreements Between Reviewers and Engineering

If engineering rates a risk low while the security reviewer rates it high:

- Record both assumptions and bases (threat path, data sensitivity, blast radius, mitigations).
- Request additional data/tests or analyze alternative designs.
- Escalate to the appropriate **decision/risk authority** when consensus fails.
- Record conditions, accountable owners, deadlines, and reopening triggers.
- Never delete dissenting comments just because a release date is locked.

Independent challenge is a **mechanism improving decision reliability**, not extra ceremonial signatures.

## 10. Scoped Conclusions: Avoiding PASS Beyond Coverage

### 10.1. Narrow Scope vs. Broad Scope

The same feature can yield vastly different conclusions by scope:

| Scope | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **API authorization design** | Course/tenant policy model is sound with a test plan. | Whether workers, storage, downloads, or IAM are safe. |
| **Full export design** | API, queue, worker, storage, download, logs, and data minimization reviewed. | Whether production runtime implements accurately. |
| **Implementation verification** | Tested behaviors work on Build R in staging. | Whether production permissions/networking match staging. |
| **Operating assurance** | Runtime controls checked in a production snapshot/event window. | Permanent efficacy or uninventoried paths. |

If reviewers checked only the API, never write "grade-export system is secure" without credible assessments of the other components.

### 10.2. Threat and Data-Flow Coverage

A conclusion must inspect at least:

- Actors: legitimate/malicious users, admins/support, workers/service accounts, vendors.
- Assets: grades, learner identities, certificates, tokens, secrets, keys, audit trails.
- Entry points: routes, jobs/events, object downloads, admin/debug paths, callbacks.
- Trust boundaries: `browser→API`, `API→queue`, `worker→data`, `app→storage/KMS`, `app→vendor/log`.
- Failure paths: missing roles, stale permissions, retries, timeouts, replays, error handling, rollbacks, compromised credentials.
- Environments/regions: target deployments, backups/DR, external recipients where applicable.

Not every domain needs identical depth in every review; however, **exclusions must state rationale and separate review owners** rather than being forgotten.

### 10.3. Comparing Strong Evidence vs. Weak Evidence

| Evidence | Stronger When | Weaker When |
| --- | --- | --- |
| DFD | Versioned with actors, data categories, trust boundaries, external flows, and reviewer notes. | Merely boxes-and-arrows missing sensitive data or scope. |
| ADR | Lists alternatives, threat/risk rationale, reviewers, and decision dates. | Says "picked X because easy," omitting trade-offs. |
| Policy specification | States identity, action, resource, tenant, data source, and deny behavior. | Says only "authenticated user required." |
| Test plan | Includes positive/negative fixtures, failure modes, inventory, and expected outcomes. | "QA will test security" with no concrete cases. |
| Prototype/test result | Records build/config, tools/fixtures, results, and limits. | Screenshots missing timestamps/regions. |
| Runtime config | Captures effective permissions, environment, and reviewer. | Undeployed IaC file or staging-only screenshot. |

### 10.4. Do Not Measure Quality by Comment Counts

"Zero issues found" can mean a great design—or an overly narrow review, unqualified reviewers, or missing documentation. "20 comments" means little if they only fix typos. Measure **coverage, threat-to-control mapping, evidence quality, decision clarity, and follow-up**.

## 11. Case Study: Java/Spring Boot Grade-Sheet Export Design Conclusion

### 11.1. Context and Requirements

A learning platform serves multiple schools/tenants. Teachers assigned to one or more classes can request grade-sheet CSV exports. The system runs asynchronously to avoid blocking HTTP requests:

- Teachers log in via IdP using access tokens.
- Spring Boot API creates export jobs and stores job metadata in the database.
- Queue triggers workers to read grades and build files.
- Workers write files into encrypted object storage.
- Download endpoints verify permissions and serve data or redirect via controlled download mechanisms.
- Audit pipelines capture request, processing, download, and denial events.

Key requirements (IDs illustrative only):

| ID | Security Property | Implementation Acceptance Criteria Needed Later |
| --- | --- | --- |
| `SR-EXP-01` | Only principals assigned and authorized to export the course in its tenant may create jobs. | Positive/negative tests for same role/different course or tenant; no jobs on deny. |
| `SR-EXP-02` | Jobs store server-determined scope; never trust client-supplied `tenantId`, object keys, or URLs. | Message tampering/replay and job-scope inspection. |
| `SR-EXP-03` | Workers execute jobs matching approved identity, state, owner, and policy, including revoked rights. | Revoked/stale/replayed jobs, policy-unavailable tests, effective permissions. |
| `SR-EXP-04` | CSVs are classified, contain only approved fields, stay private, and honor retention/cleanup. | Schema minimization, bucket access, expired/orphaned file tests. |
| `SR-EXP-05` | File downloads require valid permissions at access time, never relying solely on shareable URLs. | Cross-user, cross-tenant, expired/revoked link tests. |
| `SR-EXP-06` | Workload IAM/KMS/network restrict privileges and paths; control failures never allow. | Effective IAM, negative network/storage tests, KMS outages. |
| `SR-EXP-07` | Audits trace actor/action/resource/outcome without leaking grades, tokens, or secrets out of policy. | Event schemas and log-to-sink/error-path reviews. |
| `SR-EXP-08` | Retries, duplicate deliveries, and partial failures leave no out-of-scope/retention data. | Idempotency, concurrency, reconciliation, and cleanup tests. |

These criteria demonstrate reviews cannot stop at "API has authentication"; they must define **security properties across the entire file lifecycle**.

### 11.2. Reviewed DFD and Control Checkpoints

```mermaid
flowchart TB
    Teacher["Authenticated teacher"]
    API["Spring Boot Export API"]
    POLICY["Trusted course / tenant authorization"]
    JOB[("Job state + immutable server scope")]
    QUEUE[("Queue: opaque job reference")]
    WORKER["Export worker"]
    DB[("Grades database")]
    STORE[("Private object storage")]
    DOWN["Authorized download endpoint"]
    KMS["KMS / managed keys"]
    LOG["Minimized audit events"]
    Teacher -->|"Request course export"| API
    API -->|"Policy check"| POLICY
    API -->|"Record scope"| JOB
    JOB -->|"Job ID only"| QUEUE
    QUEUE --> WORKER
    WORKER -->|"Load job and revalidate"| JOB
    WORKER -->|"Authorized data read"| DB
    WORKER -->|"Scoped object write"| STORE
    WORKER -.->|"Key operations"| KMS
    Teacher -->|"Request file"| DOWN
    DOWN -->|"Access decision"| POLICY
    DOWN -->|"Scoped object access"| STORE
    API -.-> LOG
    WORKER -.-> LOG
    DOWN -.-> LOG
```

**Trust boundaries to lock down in review:**

1. Browser/client → API: untrusted inputs; identity and claims verified against approved models.
2. API → job store/queue: messages confer no permanent authority; server creates scope.
3. Queue → worker: callers/service accounts authenticated and jobs verified current/authorized.
4. Worker → database/storage/KMS: least privilege enforced at target stores, not just app roles.
5. Teacher → download → storage: permissions checked at download time and direct object access blocked.
6. All components → audit/log sinks: investigation-ready without exposing grades/tokens; vendors/exporters included in data flows.

### 11.3. Design D-4: Findings and Conclusion

Suppose the engineering team's revision `D-4` exhibits:

- API uses `hasRole('TEACHER')`; tenant and course taken from request.
- Queue passes full payload with email and `courseId`; worker trusts payload.
- Worker holds `SELECT` on the entire database and write access across all object storage prefixes.
- File downloads use presigned URLs without re-verifying requester–file relationships.
- Exception logs can capture raw CSV data.

Reviewers classify:

| Finding | Analysis | Type | Action |
| --- | --- | --- | --- |
| `F-01` Missing object/tenant authorization | Any teacher can pick another `courseId` in the design. | Blocking design finding. | Trusted policy using assignments and tenants; deny behavior. |
| `F-02` Client-controlled job scope | Worker can process out-of-scope data if messages are forged/tampered. | Blocking design finding. | Opaque IDs, trusted immutable scope, replay/permission checks. |
| `F-03` Unauthenticated downloads | Files accessible via shared links to wrong subjects under proposed design. | Blocking or condition by risk and fix approach. | Authorized download gateway or equivalent design. |
| `F-04` Overprivileged worker IAM | Worker compromise creates broad blast radius. | High finding, potentially blocking per policy. | IAM scoped by dataset/prefix/purpose, platform review. |
| `F-05` Log exposure | Error design writes raw CSV to unassessed sinks. | Finding needing remediation. | Structured logging, field allowlists, error-path controls. |
| `U-01` Backup/retention undescribed | Missing file cleanup and DR details. | Unknown/insufficient evidence. | Add lifecycle, backup flows, and test plans. |

**Conclusion for D-4:** `CHANGES_REQUIRED`; if governance marks the authorization flaws above as gate blockers, deployment stages are `BLOCKED`. You do not need to prove an attacker already exploited anything; proving **the current design fails to prevent unauthorized access** suffices.

### 11.4. Revised Revision D-5 and Bounded Decision

The team proposes `D-5`:

1. API and download endpoints enforce server-side course/tenant authorization without trusting client `tenantId`.
2. Jobs store trusted course/tenant scope, requestor identity, state/version, expiry, and an opaque message reference.
3. Workers read jobs from trusted stores, enforce expiry/revocation policies per approved design, and prevent duplicates/replays.
4. Files reside in private buckets/prefixes with owners, classifications, TTLs, and orphan-cleanup reconciliation.
5. Workers use narrow workload identities; KMS, object storage, DB grants, and egress await deployment confirmation.
6. Audit events log only actor/resource references, outcomes, and correlation IDs per approved schema, omitting raw grades/tokens.

The revised design may be **adequate to proceed with implementation**, yet reviewers have not verified actual IAM, runtime bucket policies, worker negative tests, log-to-sink, or restore drills. Therefore, the conclusion can be **`CONDITIONALLY_APPROVED` for implementation, with production release blocked until conditions are proven**, provided zero blocking design flaws remain and policy allows. If major design choices remain unclear, do not use this status—issue `INSUFFICIENT_EVIDENCE` or `CHANGES_REQUIRED`.

### 11.5. Example Conclusion Statement for Baseline D-5

> **State:** CONDITIONALLY_APPROVED — implementation stage only.  
> **Baseline:** Grade-export design D-5, learning platform, production-target, services API/queue/worker/storage/download.  
> **Rationale:** Revised DFD and policy model resolve design findings F-01, F-02, and F-03 within reviewed scope; log/data/IAM controls carry clear design owners and requirements.  
> **Conditions blocking production:** verify IAM/NetworkPolicy/storage/KMS in target environment, complete negative tests for stale/replayed jobs and cross-tenant downloads, verify log-to-sink and backup/retention, close open findings post-retest.  
> **Exclusions:** third-party analytics belongs to a separate release; requires dedicated review if live connections appear.  
> **Authority:** decision owner per process, timestamp, and reference record.  
> **Re-review triggers:** changes to job contract, auth model, storage provider, data category, or new threats/findings.

This conclusion helps because it **guides next steps**. Importantly, it never marks `F-04`/`F-05` closed merely on a test plan.

## 12. Spring Boot: How Design Conclusions Connect to Code and Tests

### 12.1. Intended Application Authorization Design

This snippet illustrates only an **enforcement point** for object-level authorization requirements:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
public class GradeExportService {
    private final ExportJobRepository jobs;
    private final CourseCatalog courses;

    public GradeExportService(
            ExportJobRepository jobs,
            CourseCatalog courses
    ) {
        this.jobs = jobs;
        this.courses = courses;
    }

    @PreAuthorize(
        "@gradeExportPolicy.canRequest(authentication, #courseId)"
    )
    public ExportJobId requestExport(long courseId) {
        CourseScope scope = courses.getTrustedScope(courseId);
        return jobs.createWithTrustedScope(
                scope.courseId(),
                scope.tenantId(),
                scope.datasetRevision()
        );
    }
}
```

`gradeExportPolicy` is a **hypothetical** business authorization bean; `ExportJobRepository`, `CourseCatalog`, and record types also require implementation. Policies must check principal, tenant, active course assignment, action, and state against trusted sources, never accepting client-supplied data as permission proof.

Questions reviewers must document in conclusions:

- Are service methods invoked through real Spring Security proxies or bypassed via self-invocation?
- Can other endpoints, message consumers, admin routes, or direct repository calls bypass policy?
- Do file-download/job-read endpoints verify equivalent resource and tenant relationships?
- If the authorization store is unavailable, does the system deny/hold per policy or fall back to role-only?
- Are there races if privileges are revoked between authorization and job creation/data reads?
- Are Method Security and HTTP filter chains genuinely active on the target build?

**A sample snippet in a design doc is not implementation evidence.** It lets reviewers endorse the **control strategy** if sound; realization is verified in later stages.

### 12.2. Worker-Side Decisions (Pseudo-Code)

```java
public void processJob(ExportJobId jobId) {
    ExportJob job = jobStore.loadTrustedJob(jobId);
    if (!policy.isStillAuthorized(job)) {
        jobStore.markDenied(jobId);
        return;
    }
    if (!jobStore.tryClaim(jobId, job.version())) {
        return; // Already claimed or stale version
    }
    exportEngine.generateScopedFile(job);
    jobStore.completeIfCurrent(jobId, job.version());
}
```

This is pseudo-code for **design discussion**, not a full implementation. It leaves out transaction boundaries, leases/locks, object cleanup, stale permissions post-check, rollbacks, and retries; those issues must be **documented as control decisions or conditions** instead of hidden behind an `isStillAuthorized` method name.

### 12.3. Test Plan Tied to Design Conclusions

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeExportAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanCreateJob() throws Exception {
        mockMvc.perform(post("/api/courses/42/grades/exports")
                .with(csrf()))
            .andExpect(status().isAccepted());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void unassignedTeacherCannotCreateJob() throws Exception {
        mockMvc.perform(post("/api/courses/42/grades/exports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void crossTenantExportIsDenied() throws Exception {
        mockMvc.perform(post("/api/courses/99/grades/exports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

Fixture assumptions: `teacher-a` is assigned to course 42 in Tenant A, `teacher-b` holds the same role without assignment, and course 99 belongs to Tenant B. This sample test still needs controllers, Spring Security, `spring-security-test`, imports, fixtures, and real policies. **A `403` status alone does not prove object authorization** if routes/CSRF/security configs are miswired; add positive controls and side-effect assertions confirming denied requests **create no jobs**.

### 12.4. Acceptance Mapping for Later Stages

| Defined Design | Implementation Tests/Evidence Needed Later | Never Write in Design Conclusions |
| --- | --- | --- |
| API must check resource/tenant. | MockMvc, policy unit tests, code reviews, fixtures. | "All unauthorized users are blocked in production." |
| Worker must not trust queue inputs. | Tampered/replayed/expired job tests, trusted store validation. | "Worker definitely has zero bypasses." |
| Storage must be private with authorized downloads. | Bucket/identity configs, direct-object negative tests, shared-link tests. | "All files are safe because object storage supports encryption." |
| IAM must be least privilege. | Effective permissions per workload, KMS, DB, egress, audits. | "A role named readonly means minimal access." |
| Logs must omit grades/tokens. | Structured event schemas and log-to-sink/error-path tests. | "Zero PII anywhere in the logging pipeline." |
| Retries must not create out-of-scope files. | Idempotency, concurrency, partial-failure, orphan cleanup tests. | "Having `tryClaim` solves all race conditions." |

**Distinguish three levels:** a test plan inside a DFD is **planned verification**; actual tests executed on a specific build are **implementation evidence**; reconciling live production permissions/flows/logs is **operating evidence**. Match evidence strictly to the stage being evaluated.

## 13. Gate Handoffs: How Review Conclusions Govern the SDLC

Review conclusions must reach those owning implementation, QA, platform, and release—not sit unread in meeting archives.

### 13.1. Lifecycle Gates

| Gate | What It Asks | Evidence / Conditions | Advancement Authority |
| --- | --- | --- | --- |
| **Design readiness** | Do design and controls address material threats with zero design blockers? | DFDs, threat models, ADRs, requirements, review findings/decisions. | Implement per baseline and conditions. |
| **Implementation readiness** | Do code/configs match design, and have required tests run? | PR/code reviews, SAST/SCA/IaC, integration/negative tests. | Prepare deployment per policy. |
| **Deployment/production readiness** | Are runtime permissions, storage, KMS, network, logs, and recovery verified? | Effective policies, runtime artifacts, DR/operational evidence. | Production decision per release authority. |
| **Post-release assurance** | Do controls stay effective, or do drift/incidents change risk? | Monitoring, audits, change triggers, periodic reviews, retests. | Maintain or reopen findings/decisions. |

### 13.2. Conditions Passed Across Gates

Each condition needs **the specific gate it blocks**, not merely a calendar due date. Example:

- `COND-API-01`: cross-tenant deny tests; **blocks implementation acceptance** on failure.
- `COND-WORK-02`: worker stale/revoked job tests; **blocks production release**.
- `COND-IAM-03`: effective KMS/storage/DB IAM under production identity; **blocks production release**.
- `COND-LOG-04`: log-to-sink omits grades/tokens on happy/error paths; **blocks production release** per data policy.
- `COND-DR-05`: backup/restore evidence prior to activating bulk exports if policy demands.

Conditions close only with **valid artifacts** and designated reviewers. Never let merged PRs or Done tickets bypass gates automatically.

### 13.3. Never Let CI Flags Replace Authorized Humans

CI/CD can:

- Verify a decision record exists for the releasing design revision.
- Confirm zero open blocking conditions remain.
- Flag missing artifacts/tests or test failures.
- Link builds to design baselines and approval IDs.
- Check version/config drift and policy-as-code rules.

Yet **never trust a developer flipping `review_status: APPROVED` in YAML** to bypass gates without workflows verifying decision origin. Approvals require provenance and authority, not editable text strings in repo files.

```mermaid
flowchart TD
    D["Security design review record"]
    S{"Design decision"}
    FIX["Revise design and re-review"]
    IMPLEMENT["Implementation allowed with baseline"]
    TEST["Code/config/tests + evidence"]
    G{"Conditions and release controls fulfilled?"}
    STOP["Block production / remediate / escalate"]
    PROD["Authorized production release decision"]
    MON["Runtime monitoring and change triggers"]
    D --> S
    S -->|"Changes required / blocked / unknown"| FIX --> D
    S -->|"Approved / bounded conditional"| IMPLEMENT --> TEST --> G
    G -->|No| STOP --> TEST
    G -->|Yes| PROD --> MON
    MON -->|"Material change or failed assumption"| D
```

## 14. Design Review Conclusion Record Template

### 14.1. Complete Conclusion YAML

The example below holds an **unapproved status**, illustrating record structure only. Angle-bracket references are placeholders with no real artifacts.

```yaml
review_id: "SDR-GRADE-EXPORT-010"
review_type: "SECURITY_DESIGN_REVIEW"
module_service: "SECURITY_SECURITY_ASSURANCE"
subject: "Grade export design conclusion"
baseline:
  design_id: "grade-export"
  revision: "D-5"
  architecture_ref: "<versioned-architecture>"
  dfd_ref: "<versioned-DFD>"
  adr_refs: ["<ADR-job-scope>", "<ADR-authorized-download>"]
scope:
  target_environment: "production"
  region_refs: ["<verified-target-region>"]
  components:
    - "grade-export-api"
    - "job-store-and-queue"
    - "export-worker"
    - "grades-database"
    - "private-object-storage"
    - "download-api"
    - "audit-events"
  data_categories: ["academic-grades", "learner-identifiers"]
  exclusions:
    - item: "third-party-analytics-in-other-release"
      owner_role: "privacy-and-data-owner"
      followup_ref: "<separate-assessment>"
basis:
  objectives: ["CONFIDENTIALITY", "INTEGRITY", "ACCOUNTABILITY"]
  requirement_refs:
    - "SR-EXP-01"
    - "SR-EXP-02"
    - "SR-EXP-03"
    - "SR-EXP-04"
    - "SR-EXP-05"
    - "SR-EXP-06"
    - "SR-EXP-07"
    - "SR-EXP-08"
  threat_model_ref: "<reviewed-threat-model>"
  risk_register_ref: "<current-risk-basis>"
  criteria_ref: "<approved-design-review-criteria>"
review_evidence:
  reviewed_artifacts:
    - "<versioned-policy-model>"
    - "<job-scope-state-machine>"
    - "<IAM-and-key-usage-design>"
    - "<download-authorization-design>"
    - "<audit-schema>"
  reviewer_comments_ref: "<review-comments-and-responses>"
  completeness:
    status: "UNDER_REVIEW"
    outstanding_assumptions:
      - "Exact worker retry and revocation race behavior"
findings:
  blocking:
    - id: "SDR-F-017"
      topic: "Worker revocation behavior not yet specified"
      state: "OPEN"
      owner_role: "export-service-owner"
      remediation_ref: "<revised-design>"
  non_blocking: []
  unknowns:
    - id: "SDR-U-004"
      topic: "Backup/retention mapping requires validation"
      owner_role: "data-platform-owner"
conditions:
  - id: "COND-WORK-02"
    must_prove: "Worker denies revoked and stale jobs"
    gate: "BEFORE_PRODUCTION"
    evidence_ref: "<future-negative-tests>"
    verification_owner_role: "security-qa"
  - id: "COND-IAM-03"
    must_prove: "Effective least-privilege DB/KMS/storage permissions"
    gate: "BEFORE_PRODUCTION"
    evidence_ref: "<future-production-config-review>"
    verification_owner_role: "platform-security"
decision:
  state: "INSUFFICIENT_EVIDENCE"
  approved_next_stage: null
  blocked_stage: "PRODUCTION_RELEASE"
  rationale: >
    Unresolved worker revocation design and backup dependency questions
    prevent an approval decision for this design revision.
  decision_record_ref: null
authorities:
  design_owner_role: "grade-export-tech-lead"
  security_reviewer_role: "security-architect"
  data_owner_role: "academic-data-owner"
  risk_authority_role: "authorized-risk-owner"
  final_approver_role: "design-decision-authority"
  approved_at: null
followup:
  next_review_on: "<after-revised-DFD-and-state-machine>"
  trigger_events:
    - "Authorization or tenant model changes"
    - "New worker, data store, vendor or recipient"
    - "Incident, new critical finding or policy change"
assurance:
  design_effectiveness: "NOT_CONCLUDED"
  implementation_effectiveness: "NOT_ASSESSED"
  operating_effectiveness: "NOT_ASSESSED"
```

**Align state with findings:** this example uses `INSUFFICIENT_EVIDENCE` due to unresolved policy execution questions and lack of a decision; for a proven design flaw violating requirements, state could be `CHANGES_REQUIRED`/`BLOCKED`. Never fill in `DESIGN_APPROVED` while open blocking findings remain merely because a template exists.

### 14.2. Concise Leadership Decision Record

A separate executive summary can include:

| Field | Example Content |
| --- | --- |
| **Decision** | `CHANGES_REQUIRED` for revision D-4. |
| **Reason** | Missing course/tenant permission checks in worker and download paths. |
| **Scope** | API/queue/worker/DB/storage/download; production target. |
| **Required actions** | Update policy model, job contract, download control, and DFD. |
| **Owner and next review** | Tech lead fixes, security reviewer re-reviews, explicit date/milestone. |
| **Evidence references** | DFD-D4, F-01..F-05, requirement matrix, and review comments. |
| **Restriction** | No production release on current baseline. |
| **Authority** | Decision role and workflow timestamp. |

Summaries can be shorter than technical dossiers yet must **trace back to reasoning and artifacts**—never replace provenance with "agreed verbally in chat."

### 14.3. Integrity and Access Controls

Review conclusions contain sensitive details about threats, vulnerabilities, security architectures, and sometimes vendor access. Require:

- Storage in systems with versioning/audit history and scoped read/write permissions.
- Protecting approver identity and preventing post-sign-off tampering.
- Linking to evidence under proper retention without copying raw secrets or PII.
- Recording timestamps and environments to track freshness.
- Superseding/revoking conclusions via new states rather than deleting decision history.
- Scoped visibility allowing authorized reviewers/auditors to trace records.

## 15. When Does a Conclusion Expire or Require Re-Review?

Design approvals carry **specific scopes and assumptions**. When those shift, old signatures must never legitimize new designs.

### 15.1. Critical Triggers

| Trigger | Why Prior Conclusions May Fail | Action |
| --- | --- | --- |
| Adding APIs, privileged actions, roles, or tenant relationships. | New authorization properties/attack surface. | Update policy model, DFD, and negative tests. |
| Adding workers, queue topics, retry modes, or job contracts. | New trust boundaries, replay/concurrency risks. | Review worker auth, message integrity, failure modes. |
| Changing storage providers, bucket visibility, or download strategies. | Link/ACL/recipient/key handling changes. | Re-review storage, downloads, IAM, and data lifecycle. |
| Adding analytics/log vendors or cross-border flows. | New data recipients and obligations. | Privacy/data owner/legal review as needed, schema/egress evidence. |
| Changing IdPs, token audiences/claims, or KMS/signing keys. | Trust assumptions and auth/key lifecycles shift. | Review identity, crypto, rotation, emergency recovery. |
| Changing regions/clouds/clusters/CNIs. | Networking, residency, IAM, and DR shift. | Review deployment boundaries and runtime verification. |
| Incidents, penetration findings, or new threats. | Old risk models and mitigations may fail. | Reopen threat/design reviews and findings. |
| Condition/exception expires. | Conditional approval authority ends. | Block related stage or escalate per governance. |
| DFD/asset inventory discovered missing critical flows. | Prior review's coverage claim breaks. | Narrow or suspend conclusion, expand scope, and re-review. |

### 15.2. Managing Superseded Statuses

A workflow can follow:

```text
DESIGN_APPROVED (D-5)
  → CHANGE IMPACT IDENTIFIED (D-6 proposed)
  → REVIEW_REQUIRED_FOR_D-6
  → D-5 remains valid only for unchanged original scope
  → D-6 receives independent review and decision
```

If D-5 is no longer deployed or base assumptions fail, mark **`SUPERSEDED` or `REASSESS_REQUIRED`** per workflow. Never let old records apply automatically to every new release.

### 15.3. Re-Reviewing Impacted Deltas

Not every UI tweak requires repeating a full threat workshop. Small changes can review impacted deltas; changes to tenancy, encryption keys, public APIs, or cross-border flows expand scope. **Impact assessments must specify what is reused, what must be retested/re-reviewed, and which evidence expired.**

## 16. Auditing and Measuring Conclusion Quality

### 16.1. Audit Questions

Auditors/assurance reviewers may ask:

1. Which design changes **must** be reviewed per policy? Is the population complete?
2. Who determines risk tiers and reviewers, and are reviewers independent from authors?
3. Which exact revision did the review conclude on, and does it match the deployed release?
4. How were findings from threat models, pentests, incidents, and past reviews resolved?
5. Were any production conditions bypassed or closed without evidence?
6. Do risk acceptances/exceptions carry proper authority, scope, and expiration?
7. Do re-review triggers actually fire on IAM, data-flow, or vendor changes?
8. Do stored decisions carry full provenance, audit history, and links?

### 16.2. KPIs/KRIs

| Metric | Meaning | Misinterpretation Risk |
| --- | --- | --- |
| **Coverage of review-required design changes** | Share of material changes with decision records. | Denominator misses cloud/vendor edits or bypassed gates. |
| **% of conclusions with full baseline/scope/criteria** | Structural quality of records. | Filled fields do not prove sound reasoning. |
| **% of findings with owners/acceptance criteria** | Ability to turn reviews into actions. | Having actions does not prove completion. |
| **Open blocking findings by age** | Unresolved pre-release risk. | Distinguish blocked stage from risk tier. |
| **% of conditional approvals meeting conditions on time** | Efficacy of condition governance. | Closing tickets is insufficient without evidence. |
| **Superseded conclusions still cited** | Risk of applying stale approvals to new designs. | Check revision/release linkage. |
| **Overdue exceptions or missing risk authority** | Ungoverned residual risks. | Exceptions do not equal passing designs. |
| **% of findings caught pre-code/release** | Early risk detection capability. | Depends on change volume and test coverage. |
| **% of triggered re-reviews executed properly** | Governance keeps pace with architecture. | Inspect scope, not just meeting counts. |
| **% of conclusions with clear verification handoffs** | Design decisions flow into tests/operating evidence. | Verification plans are not verification results. |

**Never game KPIs by suppressing findings or inflating `DESIGN_APPROVED`.** The aim is early discovery, reduced exposure, sharper decisions, and tracking real controls.

### 16.3. Population and Sampling

When auditing a design review program, do not sample solely from completed decision records. Reconcile:

- Release/change inventories and PRs impacting data/identity/crypto/network/vendors.
- ADR/DFD revisions, API/workload catalogs, cloud configuration edits.
- Risk registers, incidents, penetration findings, and exception lists.
- Releases marked `CONDITIONALLY_APPROVED` or previously `BLOCKED`.
- Systems/teams lacking review records despite changing trust boundaries.

Sampling only "approved" records inflates quality metrics while missing changes that **should have been reviewed yet were skipped**.

## 17. Common Mistakes When Issuing Conclusions

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| Saying "Security review done, OK" suffices. | Lacks scope, criteria, findings, or owners. | Decision record with baseline, rationale, evidence, and actions. |
| Design approval read as production secure. | Skips code/runtime verification. | Separate design, implementation, operating claims, and gates. |
| Using `CONDITIONALLY_APPROVED` to defer everything past go-live. | Blockers escape control. | Tie conditions to stages, owners, deadlines, proof, and authority. |
| Calling unknowns FAIL without evidence. | Unfounded conclusions. | Use `INSUFFICIENT_EVIDENCE` and assign discovery. |
| Calling proven flaws "missing evidence." | Downplays severity and delays fixes. | Log design findings, risks, and proper decisions. |
| Using TLS/KMS to compensate for missing object authz. | Data still accessible to wrong subjects. | Each threat needs controls at the right boundary. |
| Happy-path-only DFDs. | Misses queue replays, log leaks, backups/vendors, revocation. | End-to-end data review including failure/bypass paths. |
| Author self-reviews and self-accepts risk. | Lacks independent challenge and valid authority. | Segregate roles proportionate to risk. |
| Ticket Done equated with condition met. | Implementation lacks retests or remains undeployed. | Verified closure grounded in build/env artifacts. |
| Editing YAML to `APPROVED` outside workflows. | Bypasses sign-off and breaks auditability. | Approvals carry provenance, roles, and integrity controls. |
| Reviewing API only yet concluding for whole feature. | Workers/storage/downloads/monitoring missed. | Narrow the claim or expand scope and evidence. |
| Omitting out-of-scope disclosures. | Readers assume everything was checked. | List exclusions, rationale, and alternate review owners. |
| Accepted risk treated as design PASS. | Hides control deficiencies and residual risks. | Separate risk decisions; keep technical findings accurate. |
| Failing to update on vendor, tenant, key, or worker swaps. | Conclusions rest on stale assumptions. | Change impact, superseding, and re-review triggers. |
| KPI demanding 100% approved. | Pressures hiding findings and rubber-stamping. | Measure coverage, quality, closure, and risk-based effectiveness. |

## 18. Scenario Exercise: Signing Off on a Certificate and Grade-Sheet Export Feature

**Context:** a learning platform is about to release a feature exporting grade sheets and issuing PDF certificates. The team held a security design review, yet the current conclusion reads only "approved because JWT, HTTPS and KMS are enabled."

Additional facts:

1. Spring Boot backend accepts `courseId`, `tenantId`, and `certificateTemplateId` from clients.
2. Method security checks only role `TEACHER`, without checking assignments or specific course access.
3. Worker processes queues using a service account with read rights across all grade tables and shares a signing key with another service.
4. CSV/PDF files sit in a private bucket; presigned URLs remain downloadable after user permissions are revoked.
5. An analytics vendor receives events with email, courseId, and grades; recipient/region are absent from the DFD.
6. An error handler logs tokens and several CSV rows to an external log sink.
7. The team has not described the race condition when a job is pre-approved yet permissions revoke before worker execution.
8. No post-key-rotation restore plan exists; backup key dependencies are unknown.
9. A ticket shows `CONDITIONALLY_APPROVED`, yet lacks owners, deadlines, decision authority, or release restrictions.
10. QA has happy-path MockMvc tests on staging only; production IAM has not been assessed.
11. The risk owner signed an exception for download URLs with zero scope or expiration limits.
12. Release team plans to deploy because "all review comments were moved to backlog tasks."

### 18.1. Tasks

1. Define **review baseline, scope, exclusions, and trust boundaries** required before making a grounded conclusion.
2. Classify each fact above as a **blocking design finding**, non-blocking issue, unknown, acceptance condition, or runtime evidence gap; explain the distinctions.
3. Select the **appropriate decision state for the current revision** and explain why; is there basis for `DESIGN_APPROVED` or `CONDITIONALLY_APPROVED`?
4. Write at least **six controls/requirements** covering object-level authz, trusted job scope, worker identity, signing keys, private storage, logging, analytics, and recovery.
5. Design a **threat → control → reviewer → test/evidence matrix**, including positive/negative tests for cross-tenant access and permission revocation.
6. Distinguish what can be resolved in design review now, what must be proven in **implementation**, and what is confirmable only at **runtime**.
7. Draft a **200–300 word decision summary** specifying status, rationale, findings, owners, conditions, and blocked stages.
8. Design **pre-production release conditions**, each with owner, deadline/gate, evidence, and verifying reviewer.
9. Can the risk owner turn the download flaw into PASS via an exception? If a valid exception is possible, what facts/authority/expiry and compensating controls are required?
10. Write **Claim – Argument – Evidence** for the reviewed design scope and explicitly state exclusions/unknowns. Never claim implementation passed without tests/runtime evidence.
11. Propose a policy protecting review records against developers self-editing `approved` statuses in YAML.
12. Identify **re-review triggers** for switching IdP, multi-tenancy models, signing keys, vendor regions, worker contracts, or download strategies.
13. If the security reviewer and engineering lead disagree on risk level, propose proper challenge/escalation channels rather than dropping comments.

### 18.2. Self-Check Guidance

- Role `TEACHER` does not prove permission on a specific class/tenant; lacking object-level authorization is a **substantive finding**.
- Queue/worker is a distinct trust boundary. When workers trust client-influenced payloads or hold overly broad identities, clear policies and controls are mandatory.
- Presigned URLs and private buckets do not stop revoked users from downloading files; proper revocation/expiry models are required.
- KMS enabled does not replace key-purpose restrictions, service identities, signing key rotation, or auditing.
- Analytics vendors and external log sinks are data recipients requiring inventory/DFD coverage; missing details may be **insufficient evidence**, while logging bearer tokens is a **control issue** violating policy.
- Staging happy-path tests prove neither authorization negative cases nor production IAM.
- `CONDITIONALLY_APPROVED` is invalid governance without knowing which condition blocks which stage, who verifies, and when it expires.
- "Put in backlog" does not mean design flaws are fixed or verified. While critical paths remain unmet, **withhold production release under the current conclusion**.
- Risk acceptance is a separate, bounded, properly authorized decision; it never flips technical FAIL to PASS.
- Reviewers can record `CHANGES_REQUIRED` or `BLOCKED` per policy on clear design flaws; unassessed items require `INSUFFICIENT_EVIDENCE` rather than guessing.

### 18.3. Self-Check Checklist for Written Conclusions

Before submitting, verify:

- Matches the exact **design revision** without mixing artifacts from stale revisions?
- Distinguishes **design-proven threats**, **unknowns**, and **untested runtime areas**?
- Explicitly states **decision state, allowed next stage, and blocked stage**?
- Every blocking issue has **owner, evidence, what to fix, and re-review criteria**?
- Explains **who holds sign-off authority**, who owns risk, and who retests?
- Includes **a limitation statement** preventing misinterpretation as a go-live license?
- Defines **triggers** forcing re-evaluation of the old decision?

## Summary

**Design review conclusion** is the culminating artifact of security design review: an **auditable, bounded, and actionable decision**, never a standalone `APPROVED` badge. Sound conclusions connect **design baseline and scope → security objectives/risks/requirements → trust boundaries and threats → control decisions → evidence and residual gaps → decision state/authority → conditions, findings, and re-review triggers**.

In **security assurance**, preserve clear boundaries between **sound design**, **faithful implementation**, and **live operating controls**. If the design has proven flaws, record `CHANGES_REQUIRED`/`BLOCKED` per policy; if evidence is lacking, record `INSUFFICIENT_EVIDENCE`; if conditionally approved, bind every condition with owners, deadlines, evidence, and gates. **Only when arguments match evidence, accountability is clear, and conclusions remain inside scope** does design review meaningfully guide secure development and operations.
