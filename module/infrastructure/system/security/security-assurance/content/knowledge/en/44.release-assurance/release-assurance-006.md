# Approval Record in Release Assurance: Verifiable Release Authorization Records

A product team prepares to deploy a new version of a payment service. The CI/CD pipeline shows green; a manager messages in chat, “OK, release it.” Later, an authorization flaw surfaces in production. Auditors ask: **Who approved the exact build that was deployed? Which security test results did the approver inspect? Which exceptions were accepted? Did the decision remain valid when configurations and artifacts changed?** An “OK” message cannot answer these questions.

An **approval record** in release assurance is a **traceable record of a decision to authorize, reject, or require additional conditions before a software or configuration version is released to a defined scope**. It binds the decision-maker's identity and authority to the **exact release candidate, target environment, control conditions, reviewed evidence, residual risks, validity period, and decision change trail**.

In the **Release assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, an approval record is not a certificate that “the product is completely secure”. It is a link in **evidence-based security assurance**, connecting risks and security requirements to security controls, testing, audits, remediation, release gates, and post-release monitoring. A strong approval record enables anyone to reconstruct **what was decided, on what basis, and where the decision's boundaries lie**.

After this lesson, learners can construct properly scoped approval records, assign approver authorities, bind decisions to immutable artifacts and test results, evaluate GO/NO-GO, handle conditional releases, manage re-approvals upon changes, protect audit trails, and use records in investigations, audits, and release-process improvements.

## 1. What Does an Approval Record Actually Prove?

An approval record has value when it clarifies a **governance decision** grounded in verified technical state. It does not replace testing, deployment logs, or post-release retesting.

| Question | What an Approval Record Answers | What It Does Not Prove on Its Own |
|---|---|---|
| Who decided? | Approver identity, role, and delegated authority at decision time. | That that person personally tested every feature. |
| What was permitted? | Releasing a specific artifact/revision to a defined environment, user group, and window. | That future versions or other environments are also permitted. |
| Why was it decided? | Risk assessment, gate results, test references, exceptions, and conditions. | That underlying evidence was necessarily complete if left unverified. |
| When is it valid? | Approval timestamp, expiration time, and re-evaluation triggers. | That the environment did not drift after approval. |
| What happened next? | Linkage from approval to deployment run, post-release verification, and closure. | That deployment succeeded merely because it was approved. |
| Is it auditable? | Version history, actor, timestamp, event trail, and viewed evidence snapshot. | That zero exploitation risk or new bugs remain. |

**Valid approval** means an authorized actor made a decision within their authority based on required conditions and information. **Successful release assurance** also requires the right artifact, effective control gates, matching deployment target, and satisfactory post-release verification.

### 1.1. Distinguishing Three Tiers of “Approved”

- **Design approval:** the architecture/change approach is evaluated as design-appropriate.
- **Release approval:** a specific release candidate and release scope are authorized for execution.
- **Operational acceptance / post-release sign-off:** post-deployment state meets finalized technical/business criteria.

These three tiers may share one workflow or live in linked records, yet **one must never extrapolate from design approval to production release approval**, or from release approval to post-deployment PASS.

## 2. How Does an Approval Record Differ from Release Tickets, Change Records, and Risk Acceptances?

GRC, DevOps, and ITSM systems often hold several similarly named records.

| Record | Focus | Relationship to Approval Record |
|---|---|---|
| **Release manifest** | Packages, images, configs, and docs forming a release. | Input identifying what is being approved. |
| **Build provenance / artifact attestation** | Origin, creation process, digest, and signer/tool when present. | Helps verify the artifact is the tested build. |
| **Security test report** | Test results, tools, scope, findings, and limitations. | Evidence evaluated; not itself a release decision. |
| **Change request/record** | Change rationale, affected systems, schedule, rollout, and rollback. | Approval may reside inside or link to the change record. |
| **Release approval record** | Who decided what, on which release, why, and under what conditions. | Record of decision authority and rationale. |
| **Security exception** | Permits deviation from an internal requirement by scope, authority, and expiry. | Must be linked when a release has a deviation; does not replace release approval. |
| **Risk acceptance** | Authorized actor accepts residual risk within explicit bounds. | Separate input/decision; does not prove a control passed. |
| **Deployment record** | Which artifact actually deployed, where, when, and outcome. | Must reconcile against approval to confirm authorized execution. |
| **Post-release verification** | Security/functional/monitoring and rollback checks post-deployment. | Supplies post-check evidence; may trigger revocation/findings. |
| **Audit log** | History of creating, editing, approving, revoking, and viewing records. | Protects accountability and traceability. |

A release may require multiple approvals: security, business, change authority, data/privacy, or operators per risk policy. Systems should store **each decision separately** and derive the combined result via approved rules, rather than compressing everything into one lossy “Approved” checkbox.

## 3. Binding Decisions to the Exact Subject Being Released

A common risk is approving mutable labels like “latest”, “main”, or “current release candidate”, then deploying an artifact altered after review.

### 3.1. Minimum Release Identity

| Component | Illustrative Example | Why Needed |
|---|---|---|
| **release_id** | REL-PAY-2026-014 | Unique business identifier for the release wave. |
| **service/application** | payment-api | Identifies the application permitted to change. |
| **source_revision** | Fixed Git commit ID | Locks the reviewed source code. |
| **build_run_id** | CI build 8351 | Traces build workflow and outputs. |
| **artifact_digest** | SHA-256 OCI image digest or package checksum | Distinguishes different binaries sharing a version tag. |
| **deployment_manifest/plan version** | Helm chart digest, IaC plan ID, config revision | Binds configuration and infrastructure to the decision. |
| **target environment** | Specific production account/cluster/region | Staging approval does not automatically cover production. |
| **deployment scope** | Canary 5% → 25% → 100% under conditions | Authorizes staged rollout progression. |
| **approved window** | Decided UTC window | Prevents out-of-window release where policy restricts it. |
| **recovery reference** | Known-good artifact, backup/rollback plan | Supports assessing impact mitigation readiness. |

A service deploying an image tagged `v2.4` risks tag overwrites. Proving the right version deployed requires checking the **immutable digest** or equivalent identifier alongside runtime attestation/observed state. Artifact digital signatures verify signer origin and integrity under a trust model, yet **do not prove code is secure**.

### 3.2. Approving a Multi-Artifact Bundle

A release can span multiple microservices, schema migrations, feature flags, and API gateway rules. The record must state the full approved artifact set or a **hashed/versioned release manifest**, not just the primary service name. If a database migration changes after other components were approved, evaluate whether prior approvals remain valid or require re-review.

### 3.3. Preventing “Tested A, Deployed B”

~~~mermaid
flowchart LR
    SRC["Source revision A"] --> BUILD["Build run + artifact digest H"]
    BUILD --> TEST["Security/functional tests on H"]
    TEST --> REVIEW["Approval record bound to H + manifest + scope"]
    REVIEW --> GATE{"Pre-deploy verification"}
    GATE -->|Matches H, gates, and authority| DEP["Deploy exact artifact"]
    GATE -->|Mismatch in digest/revision/scope| STOP["NO-GO / require re-evaluation"]
    DEP --> OBS["Runtime evidence + post-check"]
~~~

Also inspect **deploy-time config changes**, secret references, and target manifests. Even with a matching binary digest, a deployment opening an extra public port outside the approved scope violates approval conditions.

## 4. Security Requirements and Risk Context Must Be Visible in the Record

Release decisions must connect to **security objectives** and acceptance criteria approved by the organization. A “security reviewed” checkbox lacking criteria is insufficient.

### 4.1. Sources to Map

- **Business/security objectives:** protecting customer data, ensuring payment accuracy, maintaining auditability.
- **Threat model and risk register:** privilege abuse, unauthorized access, data loss, supply-chain compromise scenarios.
- **Requirements and controls:** IAM, encryption, secrets, input validation, logging, monitoring, backups, hardening, release gates.
- **Findings and remediation:** open vulnerabilities, fix tickets, retest outcomes, and risk exceptions.
- **Data/privacy/legal context:** data types, retention, cross-region transfers, vendors, and notification obligations if any.
- **Operational readiness:** SLOs, rollback, on-call, incident runbooks, monitoring.
- **Change impact:** new scope, dependencies, and deltas from the prior release.

### 4.2. An Approval Record Needs a “Warrant”

A warrant (reasoning basis) for a GO decision might state:

> Given that the release candidate is immutably identified, deployment scope and dependencies are locked, all mandatory gates hold sufficiently trustworthy evidence, remaining residual risk falls within delegated authority, and suitable verification/recovery plans exist, the board has grounds to approve release **within the defined scope and conditions**.

This argument can be **defeated** if the release artifact changes, a new critical finding emerges, rollback capability is lost, region scope expands, or SOC monitoring goes blind. Therefore the record must state clear **reapproval/stop triggers**.

## 5. Mandatory Elements of an Auditable Approval Record

A high-quality record should include these field groups.

| Group | Proposed Fields | Audit Questions Answered |
|---|---|---|
| **Identity** | approval_id, release_id, decision_version, created_at, source system | Which decision is under review, and are there prior versions? |
| **Subject** | artifact digest, source revision, build ID, deployment manifest, service | Which exact code, binary, and configuration were approved? |
| **Scope** | environment, account, region, cluster, users, rollout stage, time window | Where and for whom is the decision permitted? |
| **Purpose** | change reason, security objective, change/risk/finding IDs | Why release, and which objectives are affected? |
| **Gate snapshot** | required gates, test outcomes, evidence IDs, exceptions | Which conditions were verified at approval time? |
| **Residual risk** | risk rating, source obligations, risk owner decision, limitations | Which risks remain permitted and by whose authority? |
| **Approvers** | principal ID, role, authority basis, signature/ack, timestamp | Who approved, with proper authority and independence? |
| **Decision** | GO/NO-GO/CONDITIONAL_GO/PENDING, rationale, exact conditions | What is permitted and what is prohibited? |
| **Validity** | effective_from, expires_at, superseded_by, revoke triggers | When does the decision cease to be usable? |
| **Execution linkage** | deployment run IDs, observed digest, target IDs | Did actual deployment match the decision? |
| **Post-release gates** | smoke/security tests, monitoring criteria, rollback thresholds | How are results verified and deviations handled? |
| **Governance** | audit trail, change history, retention, classification | Is the trail reconstructible and protected? |

Each major group can hold direct fields or references into GRC/ITSM tools; what must be preserved is **stability of IDs, versions, and evidence**. Avoid stuffing sensitive logs into broad-access tickets.

### 5.1. Writing Decision Rationale Like an Argument

**Weak:** “Security team approved.”

**Better:** “Reconciled image digest H against approved SAST/SCA/DAST and policy-gate runs; findings exceeding mandatory thresholds were remediated and retested; backup/rollback prerequisites passed; canary rollout for designated account/region is permitted from T1 to T2. Exception EX-17 for the secondary logging feature remains active and monitored; if synthetic audit checks fail or runtime digest shifts, pause rollout and seek a new decision.”

This illustration shows **conditions, scope, and defeaters**, not merely the approver's role.

## 6. Workflow for Creating and Completing an Approval Record

~~~mermaid
flowchart TD
    A["Release candidate + manifest locked"] --> B["Collect evidence from CI/CD, security, change, risk"]
    B --> C["Validate scope, origin, freshness, digest, and test coverage"]
    C --> D{"Mandatory release gates passed?"}
    D -->|No| E["NO-GO / PENDING: findings, gaps, replan"]
    D -->|Yes| F["Review residual risk + exceptions + obligations"]
    F --> G{"Proper authority and conditions?"}
    G -->|No| E
    G -->|Yes| H["Record approvals + decision rationale + validity"]
    H --> I["Pre-deploy revalidation: artifact/scope/freshness"]
    I --> J{"Decision still valid?"}
    J -->|No| E
    J -->|Yes| K["Deploy + store execution evidence"]
    K --> L["Post-release verification + monitoring"]
    L --> M{"Criteria met?"}
    M -->|No| N["Containment/rollback, incident, finding, revoke"]
    M -->|Yes| O["Operational acceptance + closure"]
~~~

### Step 1 — Lock the Release Candidate

Have a single candidate, source commit, build run, artifact digest, manifests, and dependencies. While code changes remain planned, keep the record in **DRAFT**; never approve an undefined subject.

### Step 2 — Collect Risk-Proportionate Evidence

Teams supply test results, threat/risk reviews, inventories, open findings, exceptions, rollback data, and readiness checks. Evidence must state **which version, scope, and timestamp** it reflects.

### Step 3 — Check Quality and Completeness

Match test runs to artifact, environment, and scope; check SKIPPED, failed-to-run, or permission-error jobs. “0 critical findings” from a scanner lacking credentials does not prove a clean artifact. When evidence is missing, mark **INCONCLUSIVE** instead of PASS.

### Step 4 — Issue an Authorized Decision

Separate technical reviewers, residual risk acceptors, and release approvers per RACI. Store identity/timestamp, reviewed content revisions, and conditions. Approvals apply strictly under policy.

### Step 5 — Re-Verify Right Before Execution

Verify artifact digest, environment, gate freshness, exception status, change window, and new risk changes. If any condition fails, halt or request re-approval.

### Step 6 — Bind Deployment and Verification

Log the deployment run, actual deployed version, rollout stages, and post-release tests. A GO record may be valid at decision time yet **FAIL** during deployment; never rewrite the historical decision to hide failures—append the execution outcome and finding instead.

## 7. Defining Release Gates and Evidence per Gate

An approval record is only as trustworthy as the mandatory gates defined prior to the decision.

| Illustrative Gate | Acceptance Criteria | Evidence to Link |
|---|---|---|
| **G1 — Artifact identity** | Artifact/manifest and reviewed source revision match what deploys. | Build provenance, digest, artifact registry, PR/source review. |
| **G2 — Security findings** | Findings resolved per policy or covered by valid exceptions if allowed. | SAST/SCA/container/DAST reports, triage, remediation/retest, exceptions. |
| **G3 — Functional integrity** | Business-critical flows and regression tests pass. | Integration/e2e tests, contract tests, smoke tests. |
| **G4 — IAM/data protection** | No out-of-scope privilege growth; secrets and data protected. | Effective IAM diffs, secret scans, encryption/permissions checks. |
| **G5 — Deployment safety** | Staged rollout, rollback/forward-fix readiness, and clear runbook. | Change plan, recovery rehearsal, target readiness, on-call. |
| **G6 — Observability/IR** | Audit logging, detection, and alerting suffice to monitor release. | Synthetic logs, SIEM ingest, alert routing, and response tests. |
| **G7 — Risk & obligations** | Residual risk evaluated; mandatory obligations addressed properly. | Risk record, legal/compliance review if needed, accepted exceptions. |
| **G8 — Approver authority** | Required approvers hold active authority with no prohibited conflicts. | Authority matrix, role snapshot, identity/audit record. |
| **G9 — Post-release verification** | Success/stop/rollback criteria and on-call owners defined. | Validation scripts, thresholds, maintenance window, escalation route. |

There is no single “standard gate list for all releases”. A simple doc update differs from migrating sensitive customer data. Yet **once a gate is designated mandatory, it cannot be considered satisfied merely by the absence of observed errors**.

### 7.1. Gate Status and Decision Status Are Two Separate Axes

- **Gate PASS:** sufficiently trustworthy evidence for the right scope/version proves the condition is met.
- **Gate FAIL:** tests/evidence show the requirement is unmet.
- **Gate INCONCLUSIVE:** insufficient evidence or environment prevents drawing a conclusion.
- **Gate NOT_APPLICABLE:** substantiated basis that the condition does not apply; confirmed with proper authority.
- **Decision GO/NO-GO:** conclusion authorizing or denying release, based on gates and authority.

A security control gate FAIL may drive NO-GO. If requirement sources allow a strictly conditioned exception, the record may record **conditional release** after proper exception governance. Never use approval to flip FAIL to PASS.

## 8. Approval Authority and Segregation of Duties

Releases face deadline, revenue, or incident-response pressure. Processes must assign decision authority without treating every management signature as a substitute for technical evaluation.

| Role | What Are They Accountable For? | What Must They Not Do Unilaterally? |
|---|---|---|
| **Release Owner/Manager** | Assembling candidate, docs, and plan; coordinating review/rollout. | Self-certifying all security gates without authority. |
| **Engineering/QA** | Executing/evaluating functional, integration, and regression tests. | Modifying test results or dropping failing tests without history. |
| **Security Assessor** | Verifying security tests, vulnerabilities, control impact, and evidence quality. | Accepting business risk beyond delegated authority on behalf of risk owner. |
| **Control Owner** | Interpreting control requirements and acceptance criteria. | Waiving legal/contractual obligations outside their authority. |
| **Business/Data Risk Owner** | Accepting risk within delegated bounds; assessing impact. | Marking an unmet control as PASS for release convenience. |
| **Change Authority/CAB** | Authorizing deployment timing, method, and scope per policy. | Bypassing mandatory security/legal gates without valid mechanism. |
| **Legal/Compliance/Privacy** | Checking external obligations and authority to alter terms. | Declaring runtime safe without technical evidence. |
| **Operations/SRE** | Verifying observability, on-call, rollback/DR, and runtime readiness. | Deploying an artifact different from approved without re-approval review. |
| **Independent Reviewer/Audit** | Assessing completeness, integrity, and traceability. | Acting as release approver if it creates a role conflict. |

### 8.1. Authority Matrices Should Be Risk-Based

Organizations can tier approvals by impact: standard/low-risk releases may use repeatable pre-approved models; normal changes require security/change review; high-risk changes require business risk owners alongside security assurance; privacy-sensitive changes require specialist consultation; emergencies invoke an incident commander. **Exact titles and thresholds must be established by the organization.**

### 8.2. Avoiding Dangerous Self-Approval

When an engineer can merge code, alter scanner results, self-approve release, and delete audit trails, the record lacks assurance value. Enforce segregation of duties, at least on critical controls; where small organizations cannot achieve full separation, institute cross-reviewers, immutable trails, scoped permissions, and post-deployment reviews.

### 8.3. Verifying Authority at Approval Time

Someone who used to hold the Security Lead role before transferring departments does not automatically retain production approval authority. Approval records should reference **effective authority at the timestamp**, role group, or applied authority matrix—not merely a display name that may collide or change.

## 9. GO, NO-GO, and Conditional GO Decisions

### 9.1. GO

A **GO** decision is valid only when all mandatory gates pass under policy, information is sufficiently fresh, approvers hold valid authority, and operational conditions are ready. GO may be scoped to a specific **stage**, account, region, or cohort without authorizing full rollout.

### 9.2. NO-GO

**NO-GO** is a valuable assurance outcome when evidence reveals untreated risk, absent rollback capability, missing approvals, or insufficient data. NO-GO requires reason codes and exit criteria before reconsideration—avoid vague notes like “Security disagrees”.

### 9.3. Conditional GO

**Conditional GO** authorizes release **when defined conditions are met and governance permits**. For example, a 5% canary with on-call staffing, full logging, and rollback triggers—never auto-expanding to 100%. If policy mandates completing a security gate before production without waiver, never invent Conditional GO to bypass it.

Lifecycle statuses can be separated:

| Status | Meaning | Permitted to Deploy? |
|---|---|---|
| **DRAFT** | Record incomplete. | No. |
| **UNDER_REVIEW** | Reviewing evidence and authority. | Not by default. |
| **NEEDS_EVIDENCE** | Missing tests/scope/authorization. | No. |
| **APPROVED_GO** | Meets release conditions for scope and window. | Yes, upon pre-deploy revalidation PASS. |
| **APPROVED_CONDITIONAL** | Permitted only under authorized conditions and scope. | Yes, within satisfied conditions and exact scope. |
| **REJECTED_NO_GO** | Fails criteria or unauthorized. | No. |
| **EXPIRED** | Permitted window or validity conditions lapsed. | No authorization from this decision. |
| **REVOKED** | Decision withdrawn due to failure/risk/drift. | No. |
| **SUPERSEDED** | Replaced by a newer approval. | Only the active newer approval applies. |
| **EXECUTED** | Linked to actual deployment. | Does not imply post-release PASS. |

### 9.4. Risk Acceptance Is a Separate Record

If a high-severity vulnerability remains open and an authorized owner grants temporary acceptance, the record must cite the **valid risk decision and active exception** matching conditions. Release approval never waives contractual/statutory requirements or bypasses certification schemes with independent rules.

## 10. Source Evidence and Review Completeness

An approval record is only as strong as the evidence behind it. An “All checks green” summary is misleading if a scanner skipped a microservice or a failing pipeline reported success.

### 10.1. Collecting Artifacts Along the Evidence Chain

~~~text
Control / Requirement ID
   -> Release gate criterion
   -> Test method / tool version / scope
   -> Raw result and normalized report
   -> Evidence ID / digest / storage version
   -> Reviewer interpretation + limitations
   -> Approval decision + conditions
   -> Deployment + post-change verification
~~~

Artifacts must capture **event time, collected time, collector identity, source locator, target revision, tool version, scope/population, filters, errors, integrity metadata, and storage**.

### 10.2. Evidence Quality Questions

- **Relevance:** did the scan inspect the release's actual technologies and attack paths?
- **Completeness:** were any accounts, regions, containers, dependencies, or test jobs omitted?
- **Authenticity:** is the origin verifiable, and did the artifact come from an authorized pipeline?
- **Integrity:** was the file or report modified after collection?
- **Timeliness:** does it still reflect the current commit, artifact, config, and threats?
- **Reproducibility:** can tests be rerun with identical inputs/versions/scope?
- **Independence:** can reviewers verify without relying wholly on the code author?
- **Confidentiality:** is evidence containing PII/secrets protected and restricted to need-to-know?

Hashes detect changes after a trusted snapshot; **hashes do not prove the scanner checked enough or that source data was accurate prior to hashing**. Valid digital signatures verify origin under a trust model, not that decision content is valid.

## 11. Approval Trail: Identity, Timestamps, Signatures, and Audit Trails

Approval records may reside in ITSM, GRC, GitOps policy repos, or release management systems. Wherever stored, prevent silent tampering with decision data.

### 11.1. Minimum Record per Approver

| Field | Purpose |
|---|---|
| approver_principal_id | Stable identifier, not merely display name. |
| role_at_decision | Role/authority at the exact decision timestamp. |
| decision | APPROVE/REJECT/REQUEST_CHANGES/ABSTAIN. |
| decision_at_utc | Accurate UTC timestamp/offset. |
| approved_subject_digest | Manifest/revision being decided upon. |
| reviewed_evidence_snapshot | Evidence/test IDs and versions inspected. |
| conditions_and_rationale | Conditions, risks, limitations, and reasoning. |
| authentication/attestation | Authentication mechanism for signing/approving. |
| audit_event_id | Trace link to the action log. |

### 11.2. When Is a Signature Meaningful?

Clicking “Approve” inside an authenticated app may suffice under internal policy; for high risk or legal needs, recognized electronic/digital signatures with key controls may be required. Never claim “digital signature guarantees non-repudiation” universally; legal force, identity proofing, key management, and integrity depend on regulations and the trust model.

### 11.3. Protecting Decision History

Prevent actors who can modify artifacts from erasing approval logs. Enforce RBAC, separation of privileges, versioning, append-only audits, or suitable immutability. When a decision changes, **keep the old record and append a new version** rather than overwriting `approved_by`.

## 12. Approval Validity, Expiration, Re-Approval, and Revocation

A major failure mode in rapid delivery: an approval valid at 10:00 lacks sufficient basis by 18:00.

### 12.1. Events Triggering Reassessment

- **Artifact changes:** source commit, image digest, package list, or database migration differs from approved.
- **Config/manifest changes:** firewall, IAM, feature flags, secret references, or chart values affecting scope.
- **Scope increases:** canary to full rollout, adding customer cohorts, regions, accounts, or data.
- **Tests invalidated:** scanner/policy/test results no longer representative after changes.
- **New critical finding:** newly disclosed vulnerability, active exploit, or related incident.
- **Control lost:** audit logging, backups, on-call, rollback path, or compensating control stops working.
- **Risk/exception changes:** exception expires, residual risk exceeds authority, or source obligations change.
- **Window expires:** deployment occurs outside approved window or approver/owner no longer qualifies.
- **Supply-chain integrity fails:** registry mismatch, revoked signer, or unverifiable build provenance.

### 12.2. Pre-Deployment Verification Logic

~~~text
release.approval.manifest_digest == deployment.target_manifest_digest
AND environment IN approval.allowed_environments
AND rollout_scope WITHIN approval.allowed_scope
AND current_time WITHIN approval.validity_window
AND required_gates STILL_VALID
AND approval.authority_valid
AND no_blocking_findings_or_revocation
=> MAY_EXECUTE_UNDER_APPROVED_RUNBOOK
ELSE
=> STOP_OR_REASSESS_PER_POLICY
~~~

This snippet expresses governance logic, not directly executable code. Real systems must handle **atomicity/race conditions**: artifacts or targets can shift between gate check and deploy; use version locks, signed manifests, and runtime checks to curb TOCTOU (*time-of-check to time-of-use*).

### 12.3. Re-Approvals Must Record Deltas

If release candidate B only edits a minor description relative to A, policy may permit a streamlined review. Still, the record must store the **diff, who waived full retesting, the rationale, and evidence that the change does not affect relevant controls**. Never assume small edits are harmless; a one-line config change can expose a service to the Internet.

### 12.4. Revocation Never Erases Historical Fact

If an approved and deployed release turns out flawed, record **revoked_at, actor, reason, and action/incident ID**, keeping the original approval to analyze how the flaw bypassed checks. Rollback and containment require dedicated runbooks, not merely toggling an approval field.

## 13. Multiple Approvals and Aggregation Rules

A release may have four decision streams: Engineering, Security, Business, and Change Authority. **Two of four approvals** does not automatically authorize release; gates carry distinct mandatory statuses.

### 13.1. Illustrative Aggregation Model

~~~text
Required:
  Engineering QA sign-off = PASS
  Security gates = PASS (or valid exception if policy permits)
  Change Authority = APPROVE
  Business Owner = APPROVE for high-impact releases
Optional/conditional:
  Privacy/Legal = required if data processing changes
  DR/SRE = required if recovery critical path changes

Overall decision:
  GO when all required conditions are satisfied
  NO-GO when a blocking failure exists
  NEEDS_EVIDENCE when a required status is undetermined
~~~

Do not apply “majority vote” when policy mandates a veto right or a specific sign-off. Conversely, avoid unnecessary bureaucratic gates that delay urgent hotfixes; tailor flows to risk.

### 13.2. Reviewers Can Record Dissent

A security reviewer can log an explicit objection/limitation even if a business owner authorizes release within delegated limits. The record must preserve that dissent and risk rationale; never delete objections to project false consensus. For non-waivable external obligations, an internal risk owner **has no authority to turn a violation into an allowed act**.

### 13.3. Never Assume Indefinite Auto-Delegation

When an approver is absent, use formal time-bound delegation specifying scope, expiry, and delegate; never share tokens or have bots sign outside authority. Standard automation may issue decisions based on **approved policy**, with clear definitions and automation-identity auditing.

## 14. Conditional Releases, Exceptions, and Residual Risk

A release may fail a security gate while the organization has a business need for constrained operation. This can be considered only when **requirement sources and authorities permit**, and the record remains transparent.

| Content | Requirement |
|---|---|
| **Deviated control** | Requirement/control ID, source, unmet criterion. |
| **Finding** | Evidence of what failed, affected asset, and time window. |
| **Risk scenario** | Attack path, data, impact, exposure, residual risk. |
| **Compensating control** | Deployed and tested measures, limitations, monitoring. |
| **Exception authority** | Actor authorized to grant deviation, separate from release approver. |
| **Conditions** | Canary fraction, feature flag, data class, network isolation, on-call, rollback triggers. |
| **Expiry/reassessment** | Expiration date, fix milestone, stop/reassessment triggers. |
| **Communication** | Who must be notified, especially under customer/third-party obligations. |

**Example:** a low-risk internal feature lacking completed performance testing gets a limited canary release with tight monitoring and a follow-up test deadline if policy allows. **Counter-example:** an authorization bug permitting unauthorized reads of customer data cannot be marked “security PASS” via a risk-acceptance signature. If laws/contracts forbid it, remediate or issue NO-GO.

### 14.1. When Must NO-GO Be Issued Despite Risk Acceptance?

If a mandatory security requirement is non-waivable, the signer lacks authority, data assessment is incomplete, or compensating controls fail, the record cannot produce a valid GO. Options include redesigning, narrowing scope, halting the feature, or resolving external agreements before reconsideration.

## 15. Approval Records for Standard, Normal, and Emergency Releases

### 15.1. Standard Releases

Repeatable low-risk releases may use a **pre-approved release model** with defined process, versioned gates, constrained rollout, and automation identity. Each execution record must still identify the artifact, scope, test runs, applied approval model, and check outcomes—never use “standard” to eliminate traceability.

### 15.2. Normal Releases

Reviewed per risk tier, with approvals from required roles, deployment window, tests, and rollback plan. Records tie to the change ticket and the exact candidate's evidence package.

### 15.3. Emergency Releases / Hotfixes

When patching an actively exploited vulnerability or live incident, time is a safety factor. An emergency workflow may **streamline pre-deploy evidence**, yet must record **trigger, emergency authority, minimal scope, risk rationale, essential tests, monitoring, execution record, and retrospective review**. Never backdate approvals to pretend full gates ran beforehand.

~~~mermaid
flowchart TD
    INC["Incident/emergency trigger"] --> AUTH["Emergency authority confirms scope + urgency"]
    AUTH --> MIN["Minimum viable security evidence and deployment safety"]
    MIN --> DEC{"Authorize hotfix?"}
    DEC -->|No| ALT["Alternative containment, address blocker"]
    DEC -->|Yes| DEP["Constrained deploy + audit events + stop triggers"]
    DEP --> VERIFY["Verify fix effectiveness and impact"]
    VERIFY --> REVIEW["Retrospective approval review + complete evidence"]
    REVIEW --> RCA["Finding, root cause, and release model improvement"]
~~~

A security hotfix is not automatically safe if it breaks production IAM, encryption, logging, or recoverability. Emergency procedures balance the **risk of delay** against the **risk of deployment**, rather than demanding “all paperwork before containing an attack”.

## 16. Approval Records in CI/CD and GitOps Pipelines

CI/CD tooling can automate pre-deployment checks. However, automation must clarify **who authors policy and which privileges the bot uses**.

### 16.1. Control Layers

1. **Source control:** branch protection, peer review, signed changes when required, change ownership.
2. **Build:** protected workflows, build provenance, artifact digests, and registry access.
3. **Security/QA tests:** proportionate SAST, SCA, container, IaC, functional, and negative tests; never hide SKIP/ERROR.
4. **Policy gate:** verifies requirement mappings, active exceptions, and required security reviews.
5. **Approval gate:** properly authorized human decision or policy-automation decision.
6. **Pre-deploy attestation:** matches digest, environment, rollout stage, and validity window.
7. **Deployment control:** service account authorized to deploy only approved artifacts to target.
8. **Post-release monitoring:** smoke/security checks, drift, SLOs, rollback, and incident response.

### 16.2. Records Must Store Policy Version

If a gate evaluates `security-release-policy-v5`, store the policy version and hash/commit so auditors know **which rules applied at approval time**. A policy change the next day does not retroactively invalidate historical validity, though it may trigger re-evaluation of active releases.

### 16.3. Do Not Equate a Bot “APPROVED” with a Human Signature

An automated decision must state service identity, evaluation inputs, policy ID/version, rule outcomes, timestamps, and who has authority to modify policy. Never log `approved_by: Security Team` if a bot actually made the call; that obscures accountability. Conversely, a human clicking approve on policy outputs still needs clear review of the underlying basis.

## 17. Multi-Stage Rollout: Scoped and Phased Approvals

Canary, blue/green, ring deployment, and progressive delivery shrink blast radius, yet **canary approval does not authorize full rollout**.

| Stage | Decision and Evidence Needed | Stop Trigger |
|---|---|---|
| **Staging readiness** | Tests and artifact identity valid; do not extrapolate directly to prod. | Security/functional test fail; different artifact. |
| **Canary 1–5%** | Approved small scope, on-call, baseline, and comparison metrics. | Auth/permission regression, data corruption, alert pipeline loss. |
| **Partial rollout** | Canary accepted, business/error/security metrics met; expansion authority verified. | Drift, critical finding, signal exceeding threshold. |
| **Full rollout** | Expansion gate per policy, data consistency, and capacity proven. | Any new blocking condition under risk policy. |
| **Operational acceptance** | Live runtime matches digest/scope; audit/monitoring and rollback state clear. | Unreproducible evidence or remaining critical flaws. |

### 17.1. Expansion Gates Driven by Fresh Evidence

Pattern: Approval A permits a 5% canary for 30 minutes. Once observations pass with sufficient evidence, Approval B or a policy-sanctioned automated gate permits 25%; Approval C authorizes full rollout. The full path may sit in one initial decision if **stage-transition conditions are pre-approved and automatically verified**, avoiding unnecessary manual clicks at each increment.

### 17.2. Tenant and Data Scope

Multi-tenant SaaS may roll out by tenant, tier, or region. If a release alters data processing locations, subprocessor types, or access privileges, check non-technical obligations; one tenant agreeing to beta testing does not imply all tenants consented to new data processing terms.

## 18. Sample Approval Record in YAML

The sample below is **purely educational** and depicts a release that is **not approved** due to missing evidence. It is not a standard schema for any release tool, GRC system, or electronic signature. IDs, data, timestamps, and outcomes are hypothetical.

~~~yaml
release_approval:
  approval_id: "REL-APPROVAL-EXAMPLE-006"
  record_version: "1.0"
  service_name: "SECURITY_SECURITY_ASSURANCE"
  release_id: "REL-PAYMENT-EXAMPLE-014"
  lifecycle_state: "NEEDS_EVIDENCE"
  created_at_utc: "2026-11-28T04:00:00Z"
  owner: "Payment Release Owner"

subject:
  application: "payment-api"
  source_revision: "commit-example-5f7a10"
  build_run_id: "ci-build-8351"
  artifact:
    name: "payment-api-image"
    digest_algorithm: "SHA-256"
    digest_reference: "restricted/release-006/digests/image"
  manifest:
    version: "helm-manifest-rev-4"
    digest_reference: "restricted/release-006/digests/manifest"
  database_migration: "migration-example-023"
  environment: "production"
  allowed_accounts: ["prod-account-a"]
  allowed_regions: ["region-a"]
  requested_rollout: "canary-5-percent"
  requested_window_utc:
    start: "2026-11-28T07:00:00Z"
    end: "2026-11-28T08:00:00Z"

context:
  objective: "Release authorization fix without exposing other tenant data"
  control_ids:
    - "IAM-ACCESS-EXAMPLE-01"
    - "RELEASE-GATE-EXAMPLE-02"
  original_finding_id: "FINDING-AUTH-EXAMPLE-014"
  change_id: "CHANGE-EXAMPLE-1042"
  risk_assessment_id: "RISK-RELEASE-EXAMPLE-014"
  security_exception_ids: []

evidence_snapshot:
  collected_at_utc: "2026-11-28T05:00:00Z"
  inventory_reference: "restricted/release-006/asset-inventory"
  artifact_provenance: "restricted/release-006/build-provenance"
  security_test_runs:
    - "sast-run-813"
    - "sca-run-814"
    - "auth-negative-test-run-815"
  qa_test_runs:
    - "integration-run-816"
  rollback_plan: "restricted/release-006/rollback-plan-v2"
  release_manifest: "restricted/release-006/manifest-rev-4"

gates:
  - id: "G1-ARTIFACT-INTEGRITY"
    verdict: "PASS"
    evidence: "restricted/release-006/digest-match"
  - id: "G2-SECURITY-TESTS"
    verdict: "PASS"
    evidence: "restricted/release-006/security-tests-summary"
  - id: "G3-DATA-INTEGRITY"
    verdict: "INCONCLUSIVE"
    evidence: "restricted/release-006/migration-review"
    limitation: "Production-like migration rollback not verified"
  - id: "G4-OBSERVABILITY"
    verdict: "INCONCLUSIVE"
    evidence: null
    limitation: "New audit event not verified end-to-end"
  - id: "G5-ROLLBACK-READINESS"
    verdict: "FAIL"
    evidence: "restricted/release-006/recovery-permission-check"
    limitation: "On-call lacks permission to execute rollback"
  - id: "G6-RISK-AUTHORITY"
    verdict: "PENDING"
    evidence: null
    limitation: "Risk-owner decision not completed"

approval_steps:
  - role: "Engineering QA Reviewer"
    principal_id: "principal-example-engineering-reviewer"
    decision: "APPROVE_TESTED_SCOPE"
    decided_at_utc: "2026-11-28T05:10:00Z"
    reviewed_revision: "helm-manifest-rev-4"
  - role: "Security Assurance Reviewer"
    principal_id: "principal-example-security-reviewer"
    decision: "REQUEST_CHANGES"
    decided_at_utc: "2026-11-28T05:20:00Z"
    reviewed_revision: "helm-manifest-rev-4"
    reason: "Recovery and audit evidence missing"
  - role: "Business Risk Owner"
    principal_id: "principal-example-risk-owner"
    decision: "PENDING"
    decided_at_utc: null
    reviewed_revision: null

decision:
  release_authorized: false
  status: "NO_GO"
  rationale: >
    Some security tests pass, yet rollback readiness FAILS;
    migration and audit coverage remain INCONCLUSIVE;
    required risk approval is absent.
  effective_from_utc: null
  expires_at_utc: null
  permitted_scope: null
  pre_deploy_validation_required: true
  next_actions:
    - "Test recovery permissions and migration rollback"
    - "Verify new audit event from source to SIEM"
    - "Obtain authorized risk and change approval"

post_release_plan:
  must_verify:
    - "Observed image and manifest digests match approved subject"
    - "Cross-tenant authorization negative tests remain PASS"
    - "Payment events and audit logs reach expected destinations"
    - "Transaction and migration invariants remain valid"
  stop_conditions:
    - "Any cross-tenant access succeeds"
    - "Audit logging fails for critical operations"
    - "Data integrity mismatch"
  deployment_run_id: null

governance:
  artifact_classification: "CONFIDENTIAL"
  evidence_store: "restricted-release-assurance"
  immutable_or_versioned_history: true
  authority_matrix_ref: "policy-release-authority-v3"
  evaluation_policy_version: "security-release-gates-v5"
  supersedes_approval_id: null
  review_required_on:
    - "artifact-digest-change"
    - "deployment-scope-change"
    - "new-critical-finding"
    - "gate-invalidated"
~~~

### 18.1. Reading the Sample Correctly

- `G2-SECURITY-TESTS: PASS` states only that security tests within the **tested scope** passed; it does not imply release GO.
- `G5-ROLLBACK-READINESS: FAIL` is a blocking condition if policy mandates rollback capability prior to release.
- `G3` and `G4` as **INCONCLUSIVE** require gathering additional evidence; never flip them to PASS.
- Engineering QA can approve tested scope while the Security reviewer requests changes and the risk owner has not decided.
- `release_authorized: false` is the consistent conclusion; deployment run remains `null` because no execution authority exists.
- The record retains **source/artifact/manifest IDs** so re-review cannot accidentally approve a different candidate.

### 18.2. After Addressing Deficiencies

Generate **new gate evidence**, preserve the old record, update or issue a new decision version per workflow, have authorized approvers review the exact revision, lock window/scope, and run pre-deploy validation. Never simply flip `status` to GO while deleting prior FAIL/INCONCLUSIVE results.

## 19. A Compact Approval Table and Reading Rules

In smaller systems, instead of full YAML, a table may be used:

| Field | Illustrative Value |
|---|---|
| Release / subject | payment-api candidate R14, image digest H, manifest M |
| Scope | Production account A, region A, canary 5% |
| Purpose | Fix authorization bug, preserve payment stability |
| Mandatory gates | Security PASS, Data INCONCLUSIVE, Recovery FAIL |
| Residual risk | Lacks authorized decision |
| Approver(s) | QA approves tested scope, Security requests changes |
| Overall decision | **NO-GO** |
| Required actions | Test rollback, audit events, migration invariants, seek re-approval |
| Next review | Once new evidence exists and revision is unchanged |
| Record lineage | approval ID, change ID, run IDs, audit events |

The strength of a compact format is usability; its risk is **over-summarization**. Every cell must point to underlying evidence and conditions rather than a manual “PASS” typed by the author.

## 20. Practical Scenario: Right Approver, Wrong Artifact

An organization is releasing an account management service. The Security reviewer approves release candidate A at 16:00 after checking SAST, SCA, and authorization tests. QA accepts build A, and Change Authority approves production rollout at 22:00. The Release Manager schedules deployment.

Between 16:00 and 22:00:

- An engineer edits one configuration line to enable a debug endpoint; the new commit creates candidate B.
- Tag `release-latest` is pushed again to point to image B, while the approval recorded only the tag name without a digest.
- New SAST/SCA have not run; an integration test was SKIPPED due to an agent error.
- Rollout expands to a second region to leverage the change window, though CAB originally approved only the first region.
- A vendor announces a critical dependency vulnerability under evaluation.
- At 21:30, SOC discovers the second region's audit log pipeline fails to receive test events.
- The Release Manager says, “Security already approved, and missing the deadline will impact customers.”

### 20.1. Questions

1. Does the 16:00 approval still provide sufficient basis to deploy candidate B to two regions?
2. Which approval record attributes were missing, making reconciliation difficult?
3. Is simply pointing the tag back to image A and deploying enough?
4. How do the dependency finding and region B log loss affect the decision?
5. What conditions are required before a controlled release?

### 20.2. Guided Solution Along the Assurance Chain

**Step 1 — Identify immutable subject.** Build A differs from B in commit and image. The prior decision **does not cover B**, despite sharing a tag. Record A/B digests and manifests, and trace build provenance. Repointing the tag to A resolves binary differences, yet deployment manifest, scope, window, and gate validity must still be verified.

**Step 2 — Analyze scope drift.** CAB approved one region; two-region rollout increases blast radius and changes data and monitoring scope. Additional approval per policy is required, or scope must be narrowed back to what was approved.

**Step 3 — Check test validity.** SAST/SCA/tests on A do not prove B is secure. A SKIPPED integration test must be classified **INCONCLUSIVE** if required by the gate. Never convert SKIP to PASS verbally.

**Step 4 — Handle the new vulnerability.** A dependency vulnerability advisory triggers assessment. If it affects code used in the release and crosses blocking thresholds, remediate, apply compensating controls, or process a valid exception where permitted. Do not assume every advisory is exploitable, yet never ignore it simply because approval predated it.

**Step 5 — Check observability.** SIEM missing logs from region B weakens detection and investigation. If audit logging is a mandatory release gate, region B must be **NO-GO** until reliable test evidence or a permitted alternative exists. Never use region A's health as proof for region B.

**Step 6 — Decision and re-approval.** For B / two-region rollout: NO-GO right now. Build A in region A may be reconsidered if still compliant with obligations, new risks/threats, verified digests, scoped gates and approvals, plus pre-deploy revalidation. In every case, decisions require authorized decision-makers and fresh evidence for changed elements.

**Step 7 — Preserve history.** Keep the old approval for A, create a new evaluation record for B or the expanded scope, and save rationale, diffs, gate runs, approvers, and deployment outcomes. Never edit the 16:00 approval to read “approved B” just to keep dashboards continuously green.

### 20.3. Verdict at Inspection Time

| Claim / Gate | Evidence | Conclusion |
|---|---|---|
| Deployed artifact matches reviewed build | Tag points to B; approval lacks digest | **FAIL/INCONCLUSIVE** depending on A traceability; cannot GO for B. |
| Required tests for B pass | Scans not run; integration SKIPPED | **INCONCLUSIVE**, not PASS. |
| Approved scope | Approved region A; requested region B addition | **FAIL** for expanded scope. |
| Risk profile remains valid | New advisory unassessed | **INCONCLUSIVE**, requires reassessment. |
| Region B audit logging ready | Synthetic event did not reach SIEM | **FAIL** if rules mandate end-to-end event arrival. |
| Overall release authorization for B / two regions | Multiple gates/conditions unmet | **NO-GO**. |

What matters is not always blocking releases, but ensuring **decisions never exceed what was actually evaluated and authorized**.

## 21. Audit, Forensics, and Retention of Approval Records

When an incident or change dispute occurs, the first question is usually **who made the decision and why**. Approval records must survive long enough to answer within policy and applicable obligations, independent of whether current staff remain at the organization.

### 21.1. Audit Trail Structure

~~~text
2026-11-28T04:00Z  Approval draft created for candidate A
2026-11-28T04:20Z  Security test evidence attached (run IDs)
2026-11-28T04:35Z  QA approved tested scope
2026-11-28T04:45Z  Security requested missing rollback evidence
2026-11-28T05:10Z  New test run attached; version 2 created
2026-11-28T05:30Z  Release approver issued decision for exact revision
2026-11-28T07:00Z  Pre-deploy integrity/scope validation
2026-11-28T07:05Z  Deployment execution linked
2026-11-28T07:20Z  Post-deploy verification recorded
~~~

This is a hypothetical timeline. Records must preserve **event time and actor**, without fabricating post-hoc data or backdating entries to beautify approvals.

### 21.2. Retention and Privacy

Retain release approvals per record-retention policies, contracts, audits, and investigative needs. No single retention window fits all release types. Evidence may contain PII, network details, security findings, and secret metadata, requiring classification, RBAC, encryption, redaction, and copy controls.

### 21.3. Do Not Confuse Chain of Custody with Ordinary Audit Trails

Forensic/legal evidence may require formal chain-of-custody documentation: collector, original copy, hashes, each custody transfer, analysis copies, and legal requirements. Approval records/audit logs normally serve internal audits; apply strict forensic chain-of-custody procedures per investigation policy when context demands.

## 22. Metrics for Evaluating Release Approval Quality

The goal is not maximizing the fastest APPROVED count; a rubber-stamp workflow yields great paperwork metrics with poor real-world control.

| Metric | Governance Question | Notes |
|---|---|---|
| **Approval evidence completeness** | Share of approvals with complete subject, gates, scope, identity, risk, and test refs? | Populated fields do not equate to accurate evidence. |
| **Artifact-to-approval match rate** | Deployments whose digest/manifest matches approval? | Check configs, secret refs, and runtime too. |
| **Unauthorized deployment rate** | How many deployments lack a valid decision or exceed scope? | Never mask by backdating approvals post-deploy. |
| **Gate bypass frequency** | How many bypasses, reasons, authority, and expiry? | Distinguish authorized emergencies from policy-violating bypasses. |
| **Conditional releases outstanding** | How many releases have unfinished post-check conditions? | Do not mark CLOSED before verification. |
| **Post-release security regression** | How many releases introduced new control failures? | Separate legacy bugs from baseline-evidenced regressions. |
| **Approval rework/reapproval** | How often re-approval is needed due to artifact/scope changes? | More re-approvals are not inherently bad; may show working controls. |
| **Missing/invalid evidence age** | How long significant gaps stay unresolved? | Prioritize by risk tier rather than raw file counts. |
| **Revoked approvals** | How many approvals were revoked and why? | Track incidents, new threats, or automation failures. |
| **Reviewer independence** | Do high-risk decisions have proper role-separated review? | Assess SoD per policy, not merely names. |
| **Time-to-decision** | Time from candidate having sufficient evidence to decision? | Do not optimize speed by dropping gates. |

### 22.1. Interpretation Example

Suppose 40 production releases occur in a month: 36 have digest-bound approvals matching deployment, 2 use mutable-tag approvals, 1 deploys without a record, and 1 deploys outside the approved region. Thus **36/40 = 90%** have verified matches under the stated rule—this does not mean 90% of releases are secure. The other three gap types require triage by severity and obligations, not lumping into “10% incomplete paperwork”.

If next month improves to 100% digest match yet production regressions rise, inspect test quality/coverage, monitoring, and risk decisions. **Quality evidence and sound decisions are necessary conditions, not proof that systems are defect-free.**

## 23. Common Mistakes and Prevention

| Mistake | Why Dangerous | Remedy |
|---|---|---|
| Approval is a bare “OK” lacking subject. | Unknown which version and scope were approved. | Release ID, digest, scope, validity, decision rationale. |
| Approving mutable tag names. | A different artifact than tested can deploy. | Immutable digest/manifest/version and runtime match checks. |
| Treating PR approval as release approval. | PR review misses environment/rollback/risk. | Separate source-review gates from production authorization. |
| Checking only green pipelines. | Gates may be SKIPPED, parsers broken, or coverage lacking. | Review per-gate statuses, raw evidence, missing/error paths. |
| Letting under-authorized people sign high-risk releases. | Exceeded authority, conflict of interest. | Authority matrix + effective role at decision time. |
| Using risk acceptance to mark FAIL as PASS. | Distorts assurance; obligations may still be breached. | Separate technical verdicts, exceptions, and risk decisions. |
| Approving release A then deploying B. | Evidence no longer supports the subject. | Pre-deploy digest/scope checks and re-approval triggers. |
| Ignoring configs, migrations, and data flows. | Binary matches while system shifts outside review. | Manifest, IaC plan, data/secret/network dependencies. |
| Approvals lacking expiry/conditions. | Old decisions applied to new scopes and threats. | Validity windows, recency, drift, revoke/re-approve. |
| Canary approved yet full rollout automates without gates. | Blast radius grows unverified. | Progressive approvals or pre-approved stage transitions. |
| Missing rollback authority or restore tests. | Unable to recover safely on failure. | Recovery readiness, owner, stop conditions. |
| Using screenshots instead of traceable test sources. | Cannot verify run, scope, or authenticity. | Test run IDs, raw artifacts, tool/version/filters. |
| Allowing approvers to alter history untraceably. | Original decision cannot be reconstructed. | Versioned records, audits, SoD, and integrity controls. |
| Backdating emergency approvals. | Falsely legitimizes bypassing process. | Record actual timestamps, incident context, and post-checks. |
| Treating deploy PASS as security acceptance PASS. | Misses runtime, regressions, and monitoring. | Post-release control tests and incident/finding linkage. |
| Measuring only approval speed. | Encourages rubber-stamping and skipping tests/risks. | Pair with quality metrics, unauthorized deploys, regressions. |

## 24. Checklist for Evaluating an Approval Record

Before declaring a release **validly approved**, reviewers should verify:

1. **Release identity:** Are release ID, service, source revision, build run, artifact digest, and manifest version present?
2. **Binding:** Does the approval bind to the exact artifacts/configs/migrations that deployment will use?
3. **Scope:** Are environment, accounts, regions, cohorts, rollout stages, validity window, and executor defined?
4. **Security objectives:** Are relevant controls, threats, risk IDs, and findings mapped to gates?
5. **Gate applicability:** Are mandatory/N/A determinations justified with clear policy/version sources?
6. **Test validity:** Did security/QA checks run on the right candidate, representative environment, and valid timeframe?
7. **Coverage:** Were SKIP/ERROR tests, missing sources, untriaged findings, and omitted assets/dependencies checked?
8. **Supply-chain provenance:** Were trusted workflows, digests/attestations, and registry access verified?
9. **Risk:** Were residual risk and contractual/legal obligations reviewed under proper authority?
10. **Exceptions:** Do all remaining deviations have valid exceptions, conditions, expiry, and compensating tests?
11. **Approvers:** Are identities and roles active, with segregation of duties and signing authority?
12. **Decision rationale:** Is GO/NO-GO/CONDITIONAL_GO accompanied by rationale, scope, and conditions?
13. **Validity:** Are effective/expiry times, stop triggers, re-approval rules, and revocation authority set?
14. **Readiness:** Are rollout, rollback/forward-fix, data integrity, on-call, incident paths, and communications ready?
15. **Auditability:** Does each approval retain protected timestamps, decisions, reviewed evidence snapshots, and history?
16. **Pre-deploy check:** Are artifact/manifest/scope/gates re-verified right before execution?
17. **Execution linkage:** Do the deployment run, observed digest, and environment match the approved record?
18. **Post-release verification:** Are security/functional checks, log/alert tests, and FAIL actions defined?
19. **Continuous assurance:** Are drift, new findings, control failures, and incidents monitored post-release?
20. **Closure:** Does the record preserve decision history, deployment outcomes, and final acceptance on the exact version?

### Self-Assessment Question

An engineer obtains QA and Security approval for image X in staging. Later that day, they want to deploy image X to production. The digest is unchanged and functional tests pass, yet production IAM permissions are broader than staging and the rollback plan is untested. The product manager says, “The binary is identical, so just reuse the staging approval.”

**Is there sufficient basis to deploy to production?**

**Hint:** **Not yet.** Artifact identity is only one condition; staging approval does not cover production scope, IAM privileges, data risks, and differing readiness. You need a production risk/impact review, effective IAM diff and allow/deny path tests, recovery readiness, monitoring, and authorization from production-scoped approvers per policy. If rollback is a required gate lacking evidence, NO-GO/NEEDS_EVIDENCE is appropriate. Once conditions are satisfied, bind digest X to the exact production manifest/scope and new decision, then perform post-deployment verification.

**An approval record holds value in release assurance when it creates an unbroken traceability trail from the release candidate and security requirements, through test/risk/exception evidence, to an appropriately authorized and scoped decision-maker, and onward to actual deployment and post-release verification. A signature does not replace testing; a green pipeline does not replace a decision; and a GO decision never ends accountability for monitoring risk post-release.**
