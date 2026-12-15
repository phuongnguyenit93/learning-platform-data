# Baseline and Enhanced Requirements

## 1. Lesson Objectives

In the **Risks and Assurance Levels** chapter, a key decision is determining which security requirements a system must meet and what level of evidence is needed to prove they are met. Not every system needs the exact same control configuration, yet the selection must have a solid basis and remain auditable.

This lesson helps learners:

- Distinguish baseline (minimum) requirements from enhanced requirements.
- Determine applicability scope from assets, data, features, and threat models.
- Translate risk conditions into concrete requirements for authentication, authorization, data, logging, and recovery.
- Distinguish control enhancement from assurance evidence enhancement.
- Write acceptance criteria, handle exceptions, and update requirements across the development lifecycle.

Labels, thresholds, and deadlines in this lesson are **illustrative conventions for a hypothetical organization**. They do not constitute a universal standard or certification level.

## 2. How Do the Two Requirement Groups Differ?

### 2.1. Baseline (Minimum) Requirements

**Baseline requirements** are the mandatory set of requirements applied to a defined scope, forming the security baseline of that scope.

Examples:

- All APIs modifying order data must authenticate the subject and verify permissions server-side.
- All copies containing protected data must have appropriate access permissions.
- Designated administrative actions must generate an audit trail.
- Services in recovery scope must have a recovery plan and restoration evidence.

"Minimum" denotes a boundary that cannot be skipped within the applicable scope. It does not mean weak controls, sloppy implementation, or "only do if time remains."

A baseline must tie to a system or feature category. Requiring login for a data-modifying API does not automatically force approved public content pages to require user login.

### 2.2. Enhanced Requirements

**Enhanced requirements** are additional requirements or requirements with higher protection levels beyond the baseline, selected when consequences, threats, exposure, or uncertainty demand them.

Examples:

- Beyond permission to edit beneficiary bank details, an independent approver is required.
- Beyond a valid login session, a sensitive action requires fresh step-up authentication.
- Beyond logging, a high-risk operation requires durable audit evidence before confirming completion.
- Beyond ordinary recovery, a data group designated zero-loss after a specific incident scenario requires suitable write-confirmation mechanisms.

Once applicability conditions are confirmed and an enhanced requirement is approved, it becomes **mandatory within that scope**. Stop treating it as an optional "upgrade if budget allows."

### 2.3. Comparing the Two Groups

| Aspect | Baseline Requirements | Enhanced Requirements |
| --- | --- | --- |
| Primary basis | Confirmed baseline policies and mandatory obligations | Risk assessments, threat scenarios, and additional applicability conditions |
| Scope | Defined group of systems or features | Portions carrying corresponding risk factors |
| Mandatory nature | Mandatory once inside scope | Mandatory once triggered and approved for application |
| Form | Foundational controls and required behaviors | Added controls, reduced privileges, tighter limits, or stronger recoverability |
| Evidence | Proves baseline requirements are met | Proves both baseline and enhanced portions |
| Review | When policy or scope changes | When risk conditions or control effectiveness change |

Do not sum requirement counts to conclude a system is safer. One control targeting a critical attack path can be worth far more than many requirements unrelated to the scenario under treatment.

### 2.4. Three Confusions to Avoid

**Fixing to meet the baseline is not enhancement.** If an API does not yet check object-level authorization, adding that check completes an already applicable baseline requirement.

**Implementation priority does not determine mandatory status.** Work scheduled for a later sprint can still be a prerequisite gate before opening the feature.

**Adding more tools does not automatically add protection.** A tool only matters when it supports a requirement, has defined scope, and yields verifiable outcomes.

## 3. Where Does the Baseline Come From?

### 3.1. Clarifying Requirement Sources and Authority

Sources may include:

- Approved internal security policies.
- Obligations and commitments verified by responsible functions.
- Business objectives, outage tolerance, and data-loss consequences.
- Asset, data, and identity classification.
- Threat models, architecture, and trust boundaries.
- Lessons learned from incidents or assessment findings.

Every requirement should carry a source reference and a confirming role. Do not pick an arbitrary technical value and treat it as a mandatory deadline or threshold across every system.

When sources conflict, clarify with the proper authority. Never drop a requirement unilaterally just because another source is easier to satisfy.

### 3.2. Defining Scope at Sufficient Granularity

One system can have multiple parts with differing requirements:

| System Part | Baseline Requirements That May Differ |
| --- | --- |
| Public info pages | Protecting content integrity and admin paths |
| User accounts | Authentication, sessions, account recovery, and personal data |
| Business APIs | Authorization by action, object, and organization scope |
| Background jobs | Service identity, scope checks, and secret management |
| Admin functions | Special privileges, authentication, and change trails |
| Backup stores | Read access, decryption, retention limits, and restoration |
| Release pipelines | Permissions to ship code and release artifact verification |

One high-risk function does not necessarily force unrelated parts into the same user flow. However, supporting components capable of neutralizing controls must also be examined.

For example, adding approval on the API for changing beneficiary accounts fails if a background job can still write directly to the same data while bypassing that rule.

### 3.3. "Not Applicable" Requires Rationale

A requirement may be not applicable if its applicability condition genuinely does not exist in the scope examined.

For instance, a requirement checking user-uploaded files might not apply to a component that accepts no files, has no indirect file ingestion paths, and processes no files from less trusted parties.

Records must document:

- Applicability condition of the requirement.
- Basis for concluding not applicable.
- Scope and version examined.
- Confirmer.
- Events requiring re-evaluation.

Do not use "not implemented yet," "no tool yet," or "few users" as grounds to automatically mark something not applicable.

## 4. Selecting Enhanced Requirements by Risk

### 4.1. Conditions Commonly Needing Review

| Condition | Assessment Question | Potentially Suitable Enhancement Direction |
| --- | --- | --- |
| Major financial or business impact | How severe could a single erroneous operation be? | Independent approval, scope limits, integrity checks |
| Broad data disclosure scope | Can one record be read or an entire dataset exported? | Dedicated export rights, step-up auth, copy restrictions |
| Special privileges | Can the subject alter permissions, keys, or releases? | Separation of duties, time-bound grants, stricter auditing |
| Exposure to less-trusted parties | Which boundaries do inputs or requests cross? | Identity verification, input validation, impact limits |
| Shared dependencies | Would one bug affect multiple products? | Change controls, provenance verification, broader evaluation |
| High uncertainty | Are critical assumptions unproven? | Additional analysis and evidence prior to decision |
| Strict recovery needs | Which data loss or outage is unacceptable? | Independent recovery copies and stronger write confirmation |

The table only suggests directions. Link every chosen requirement to a concrete scenario rather than applying every control to every condition.

### 4.2. Trigger Conditions Must Be Explicit

Compare:

> "Apply high security to critical functions."

versus:

> "All changes to an organization's payout beneficiary account details must use a request-and-approval workflow by two distinct individuals before taking effect."

The second statement specifies the function, scope, and testable behavior. If limits by monetary amount or data volume are needed, state values, units, aggregation rules, and exact boundary behavior.

Set thresholds only after evaluating purpose and consequences. A single quantity cap may fail to reflect risk if just a few records suffice to cause major damage.

### 4.3. Threat Models Determine Whether Controls Fit

For the threat of users reading another organization's data, object-level authorization is the direct requirement. Encryption at rest cannot replace that check.

For the threat of an authorized user unilaterally changing payout details, adding role checks alone may be insufficient. Approval by another person, binding approval to content, and change trails address that added part of the scenario.

The risk owner must understand which portion of risk is reduced, which remains, and what assumptions the controls rely on.

## 5. Distinguishing Control Enhancement from Assurance Enhancement

**Controls** alter likelihood, impact, detection, or response for a scenario. **Assurance evidence** gives substantiated confidence that controls meet requirements within the examined scope.

| Change | Primary Change Type |
| --- | --- |
| Adding an independent approver for an action | Control enhancement |
| Restricting service identity privileges | Control enhancement |
| Shortening detection and response time for unauthorized changes | Control enhancement |
| Adding negative path and failure condition tests | Evidence enhancement |
| Having someone independent of implementation review design and results | Evidence enhancement |
| Reconciling deployed config against tested config | Evidence enhancement |

Both may be needed. Changing beneficiary details might require both independent approval and verification by someone who did not build the change.

Do not conclude controls are stronger solely because an assessment report is longer. Nor conclude assurance is high solely because a design has many layers without operational evidence.

## 6. Process for Building the Applicable Requirement Set

```mermaid
flowchart TD
    A["Identify assets, data, and functions"] --> B["Select baseline requirements by scope"]
    B --> C["Threat model and risk assessment"]
    C --> D["Select enhanced requirements and evidence levels"]
    D --> E["Specify acceptance criteria and accountable owners"]
    E --> F["Implement and verify"]
    F --> G["Assess residual risk and decide"]
    G --> H["Operate and monitor changes"]
    H --> C
```

The applicable requirement set can be understood as:

> **Applicable baseline requirements + confirmed enhanced requirements + specific requirements from mandatory sources.**

If multiple sources address the same behavior, unify the specification while preserving traceability to sources. Never duplicate entries into multiple items and use item count as a metric.

Every requirement needs at minimum:

- Clear identifier and statement.
- Source, scope, and applicability conditions.
- Risk or objective addressed.
- Control owner and confirmer.
- Acceptance criteria and verification method.
- Version, status, and review conditions.

## 7. Example: Changing Partner Beneficiary Accounts

A partner management platform lets users update payout bank account details. Each partner organization has verified individuals performing duties. Platform admin accounts are managed separately.

Example scope covers APIs, UI, background jobs, data stores, audit trails, and recovery procedures. Internal data import paths, if any, must obey the same business rules.

### 7.1. From Objectives and Threats to Requirements

The goal is applying changes only with the right requester, right approver, exact content, and within the right organization.

| Risk ID | Scenario | Requirement Direction |
| --- | --- | --- |
| R-BEN-01 | User edits another organization's details | Organization- and object-level authz across all write paths |
| R-BEN-02 | User with valid session unilaterally changes payout details | Step-up auth and approval by a second person |
| R-BEN-03 | Content modified after approval | Bind decision to specific content version |
| R-BEN-04 | Request or approval replayed, applied multiple times | State control, idempotency, and concurrency handling |
| R-BEN-05 | Primary store loss loses confirmed changes | Recovery with suitable durability and data-loss targets |
| R-BEN-06 | Actor hides actions via logs | Durable evidence and separated edit/delete rights |

The hypothetical organization designates modifying beneficiary accounts as an enhanced-requirement trigger because it alters money destinations. It does not wait for transactions exceeding a specific monetary threshold to apply.

### 7.2. Example Baseline Requirement Set

Recovery targets below are solely for hypothetical design and must be approved by business owners in real application.

| ID | Baseline Requirement | Acceptance Criteria |
| --- | --- | --- |
| BASE-01 | Every request creating or editing partner data must tie to an authenticated identity; service identities must be managed separately | Unauthenticated, invalid, or expired identities are denied; services do not share operator accounts |
| BASE-02 | Every write path must check permissions by action, object, and organization server-side | Swapping org ID, partner ID, or calling internal paths cannot write outside granted scope |
| BASE-03 | Beneficiary account info must be protected in transit and at rest; rights to read data, backups, and use keys must have defined scopes | Inspect configs; out-of-scope identities cannot read contents; no access secrets stored in source code |
| BASE-04 | Creating, editing, and changing related permissions must emit audit events with subject, time, action, object, outcome, and correlation ID | Test success and denial paths; events exclude credentials or unnecessary full account details |
| BASE-05 | Under defined primary store loss scenarios, service must restore within 4 hours, with baseline data loss at most 15 minutes | Drill measuring timestamps, reconciling restored data points, and checking permissions before reopening service |
| BASE-06 | Input data and state transitions must be validated server-side; when permissions cannot be determined, make no changes | Test missing data, invalid states, and authz dependency failures; no rule-violating edits occur |

BASE-05 is the baseline of the hypothetical system profile. For confirmed completed beneficiary changes, the enhanced requirement below tightens data loss limits strictly for that record group. The tighter target must not be assumed to apply automatically to all system data.

### 7.3. Selected Enhanced Requirement Set

| ID | Enhanced Requirement | Acceptance Criteria |
| --- | --- | --- |
| ENH-01 | Requester and approver must complete step-up MFA within 5 minutes prior to their respective confirmation actions | Ordinary login session insufficient; auth older than 5 min, from another subject, or wrong purpose fails confirmation |
| ENH-02 | Changes must be created by one person and approved by a different authorized person within the same organization | Self-approval, using two accounts belonging to one person per identity records, or using someone from another org are blocked |
| ENH-03 | Approval must bind to the exact change content version; any subsequent content edit invalidates prior approval | Changing any approved field and resubmitting old decision does not take effect |
| ENH-04 | Each change request applies at most once in a valid state; replays or concurrent processing do not create duplicate applications | Repeated sends and concurrent runs yield one business outcome; canceled requests or stale approvals do not apply |
| ENH-05 | Before confirming completion, the system must have durable audit evidence linking exact request, content, both subjects, and outcome; actors cannot edit or delete evidence | Simulate evidence write failure; no completion confirmation without evidence; edit/delete via business identity denied |
| ENH-06 | Under primary store loss scenarios, confirmed completed beneficiary changes must not be lost; confirm only after needed recovery data is stored in an independent failure domain per design | Failing recovery-copy write prevents completion confirmation; after confirmation and primary loss, all test changes restore accurately with approval state |

In ENH-02, "two people" must be verified via reliably managed identity-to-person mappings, not merely two different usernames. If an organization lacks enough qualified people, use an approved alternate workflow; never let the system drop the control silently.

In ENH-03, the content shown to the approver must suffice to recognize what change is being approved. An "approved" status must never carry over to new content merely by sharing the same request ID.

In ENH-05, calling a log function before updating is not enough to prove consistency. Design must bind business state to durable evidence and reconcile when failures happen mid-step.

In ENH-06, the zero-loss target scopes specifically to confirmed changes in the stated scenario. It demands changing confirmation conditions and recovery architecture, not merely tweaking a timing config line.

### 7.4. Relationship Between Baseline and Enhanced Requirements

Examples:

- BASE-01 requires knowing who the subject is; ENH-01 requires fresh step-up authentication for the specific action.
- BASE-02 requires right permissions and organization; ENH-02 adds separating requester from approver.
- BASE-04 requires audit events; ENH-05 tightens durability, linking, and edit/delete protections before confirming completion.
- BASE-05 sets baseline recovery; ENH-06 tightens data-loss limits for confirmed sensitive changes.

Enhanced requirements do not replace baseline requirements. A two-person flow is still broken if both people can operate on another organization's data.

## 8. Writing Acceptance Criteria and Selecting Evidence

### 8.1. Specifying Requirements via Observable Behavior

A useful template:

> **When what condition occurs, which component must do what, within what bounds, and using what outcome to verify?**

Compare:

| Insufficient Phrasing | Verifiable Phrasing |
| --- | --- |
| Strengthen login | Require step-up auth matching subject, purpose, and within 5 minutes prior to confirmation |
| Control account changes | Disallow creator self-approval; verify account-to-person mappings |
| Full logging | Specify events, fields, durability, access rights, and failure-to-log behavior |
| Safe backups | Specify data, incident scenario, recovery time, data-loss limits, and reconciliation |
| Security testing done | State valid paths, forbidden paths, dependency failures, concurrency, and verified version |

Thresholds need units and calculation points. "Within 5 minutes" in ENH-01 is measured by server time from successful step-up authentication until valid confirmation receipt. Define boundary behavior; in the example, auth age ≤ 5 minutes passes the time condition.

Meeting time conditions does not bypass current permission, content, and request-state checks.

### 8.2. Example Test Matrix

| Scenario | Expected Outcome | Primary Requirements |
| --- | --- | --- |
| Authorized user creates request for own org | Request created in pending state, not self-applied | BASE-01, BASE-02, ENH-02 |
| Swaps org ID in request | Does not create or edit data out of scope | BASE-02 |
| Valid session missing step-up auth | Sensitive action not confirmed | ENH-01 |
| Step-up auth past time limit | Requires performing valid re-authentication | ENH-01 |
| Creator uses another account of same person to approve | Denied per verified identity mapping | ENH-02 |
| Approver from another organization | Denied | BASE-02, ENH-02 |
| Content edited after approval | Old approval unusable for applying change | ENH-03 |
| Two processes concurrently apply one request | Only one application takes effect | ENH-04 |
| Mandatory evidence store fails to write | Does not report completed; enters error or pending state per design | ENH-05 |
| Independent recovery copy fails to write | Does not confirm change completion | ENH-06 |
| Primary store lost after receiving success confirmation | Change and approval state restore accurately | BASE-05, ENH-06 |
| Data import job hits another write path | Still enforces mandatory change conditions | BASE-02, BASE-06, ENH-02 |

If a case is absent from tests, evaluate its impact on conclusions instead of assuming coverage.

### 8.3. Evidence Must Tie to Version and Environment

An evidence package should state:

- Verified requirement and risk identifiers.
- Software, config, and policy versions.
- Environment, synthetic data, and test identities used.
- Input conditions, test steps, and expected outcomes.
- Actual outcomes, failures, and untested scope.
- Performer, reviewer, and independence requirements if applicable.
- Basis reconciling against real deployment targets.

For the example, the hypothetical organization mandates design review and independent verification of enhanced requirements before opening the feature. That is an assurance requirement for that scope.

Evidence remains valid only under stated conditions. When changing organization resolution, identity linking, or recovery mechanisms, evaluate impacted evidence.

## 9. Release Conditions and Handling Exceptions

### 9.1. Three Statuses to Distinguish

| Status | Meaning for Decisions |
| --- | --- |
| Applicable and met | Sufficient evidence per requirement; still monitor changes |
| Applicable but unmet or insufficient evidence | Gaps must be remediated or routed to proper authority |
| Not applicable with rationale | Confirmed rationale, scope, and review conditions exist |

"Untested" does not mean "met." "No incidents yet" also cannot substitute for requirement verification evidence.

In the example, while any enhanced requirement designated as a feature-opening gate remains unmet, do not open beneficiary-change functionality at the planned scope. Continue building, narrow scope, or use an approved alternate workflow.

### 9.2. Exceptions Must Match Authority and Scope

An exception must state:

- Exact unmet requirement.
- System, feature, data, and duration scope.
- Resulting risk scenario.
- Compensating measures and effectiveness evidence.
- Accountable owner and properly authorized approver.
- Plan to achieve compliance, expiration conditions, and behavior upon expiry.

Not every requirement allows exceptions. If the requirement source does not permit the current decision-maker to waive it, their risk-acceptance signature does not replace compliance.

Compensating controls must address the same objective and threat path. Adding an alert after funds moved is not equivalent to blocking an unauthorized change before it takes effect.

### 9.3. Do Not Lower the Baseline to Hide Gaps

Lack of budget, tools, or time informs scope and schedule decisions. They do not alter requirement applicability conditions on their own.

If the baseline truly needs revision, assess impact on active systems, risk rationale, mandatory sources, and approval authority. Policy revisions need history and must never covertly turn an unmet requirement into met.

## 10. Example Requirement Selection Profile

The YAML snippet below illustrates **requirement selection outcomes prior to implementation verification**. It is design data in the lesson, not mandatory config or evidence of system compliance:

```yaml
profileId: PARTNER-BENEFICIARY-SECURITY
profileVersion: 1
selectionStatus: approved-for-implementation
implementationStatus: not-yet-verified

scope:
  service: partner-management
  operation: change-beneficiary-account
  coveredPaths:
    - interactive-api
    - background-worker
    - internal-import
    - administrative-operation

responsibility:
  riskOwnerRole: partner-business-owner
  systemOwnerRole: partner-platform-owner
  requirementApprovalRole: authorized-security-governance-role

baseline:
  sourceReference: BASE-PARTNER-DEMO-V1
  applicableRequirements:
    - BASE-01
    - BASE-02
    - BASE-03
    - BASE-04
    - BASE-05
    - BASE-06

enhancement:
  trigger:
    condition: "Operation altering the organization's payout receiving account."
    appliesToAllCoveredPaths: true
  riskReferences:
    - R-BEN-02
    - R-BEN-03
    - R-BEN-04
    - R-BEN-05
    - R-BEN-06
  applicableRequirements:
    - ENH-01
    - ENH-02
    - ENH-03
    - ENH-04
    - ENH-05
    - ENH-06

assurance:
  designReviewRequired: true
  negativeAuthorizationTestsRequired: true
  concurrencyTestsRequired: true
  recoveryExerciseRequired: true
  independentVerificationRequired: true

releaseCondition:
  allApplicableMandatoryRequirementsVerified: true
  unresolvedApplicabilityDecisions: 0
  approvalRequiredBeforeOpeningFunction: true

reassessmentTriggers:
  - new-write-path
  - identity-person-mapping-change
  - approval-content-model-change
  - recovery-architecture-change
  - material-control-failure
```

The `allApplicableMandatoryRequirementsVerified: true` field in releaseCondition describes a condition that must be met, not a claim that it is currently met. Implementation status remains unverified.

Real records also need evidence, verified versions, residual risk decisions, and approvals before opening the feature.

### 10.1. Per-Requirement Applicability Decision Table

Maintain an additional table to avoid attaching a single generic label to the whole system:

| Requirement | Applicable? | Rationale | Owner | Required Evidence |
| --- | --- | --- | --- | --- |
| BASE-02 | Yes | System serves multiple organizations and has write paths | API and write-path owners | Object-level authz tests across every path |
| ENH-02 | Yes | Beneficiary changes trigger the two-person rule | Approval workflow owner | Self-approval and identity-linking tests |
| ENH-06 | Yes | Confirmed changes must not be lost under primary store loss | Data and recovery owners | Primary store loss drill and change reconciliation |
| User file-upload handling requirement | Depends on actual import path | Must confirm whether files from less-trusted parties are ingested and processed | Import path owner | Flow description, applicability decision, and matching tests |

The last row shows missing info must become a decision task, never silently skipped. If internal import accepts files from operators or partners, assess trust boundaries and add matching requirements before opening that path.

## 11. Maintaining Requirements Across the Development Lifecycle

### 11.1. Changes That Can Trigger New Requirements

| Change | What Must Be Re-Evaluated |
| --- | --- |
| From single read to bulk export | Disclosure scope, export rights, step-up auth, and export lifecycle |
| From single-tenant to multi-tenant | Data isolation in APIs, jobs, caches, and file stores |
| Adding permission or payout edit actions | Special privileges, separation of duties, approvals, and auditing |
| Adding bulk data import | Input validation, scope, approval content, and partial failure handling |
| Adopting new shared library or platform | Blast radius, provenance, execution rights, and patchability |
| Changing write or backup mechanisms | Confirmation conditions, data-loss limits, and post-restore reconciliation |
| Changing identity sources | Relationships between accounts, individuals, organizations, and permission decisions |
| Discovering control failures | Sufficiency of baseline, enhancements, and prior evidence |

A feature initially read-only can become an indirect write path after adding background jobs. Examine actual behavior, not merely API names or UI labels.

### 11.2. Versioning and Impact Traceability

When the baseline changes, record:

- Which requirements were added, edited, or retired.
- Rationale and decision source.
- Affected systems, features, and versions.
- Effective start date.
- Migration plan and permitted temporary conditions.
- Evidence requiring creation or re-verification.

Old version test results are reusable only with basis that relevant parts stayed unchanged. If changes impact the tested assumptions, gather corresponding updated evidence.

Reducing enhanced requirements also requires rationale. Never use "no incidents seen" to conclude trigger conditions vanished.

### 11.3. Tracking Meaningful Coverage

You can use:

> Ratio of verified requirements = applicable requirements with passing evidence in scope / total applicable requirements in same scope and version.

Separate:

- Baseline vs. enhanced requirements.
- Unmet mandatory requirements.
- Requirements with undetermined applicability.
- Requirements under active exceptions.
- Evidence stale or affected by changes.

For instance, 10 of 12 requirements passing evidence is insufficient for release if the missing two are independent approval and recovery of confirmed changes. Ratios indicate coverage progress, not passed release gates.

The denominator must reflect all applicable requirements. Do not drop hard-to-verify items from the list to inflate the percentage.

### 11.4. Operational Monitoring

Signals suited to the example:

- Confirmation actions missing step-up auth evidence.
- Approval requests from the same person as the creator.
- Content changing after approval.
- Duplicate or invalid-state applications.
- Evidence store or recovery copies failing write conditions.
- Drift between deployed config and verified config.
- Expired exceptions or decisions.

Each signal needs an assigned recipient and defined action. Generating alerts without defined handling leaves operational requirements incomplete.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating "minimum" as sloppy implementation | Foundational controls fail to work effectively | Specify outcomes and evidence for each requirement |
| Treating triggered enhancements as optional | Feature launches with known risks and missing controls | Tie applicability and release gates explicitly |
| Using identical requirements for every feature | Causes needless friction or misses high-risk parts | Select by scope, data, and threat paths |
| Calling fixes to missing authz "enhancements" | Baseline misunderstood and easily skipped | Separate completing baseline from adding protections |
| Adding tools and concluding safer | Unclear which scenario is actually addressed | Link tools to requirements and verification criteria |
| Increasing test runs without adding needed controls | Lots of evidence for a design still missing risk treatment | Distinguish control enhancement from assurance |
| Controlling UI only | APIs, jobs, or internal imports bypass rules | Cover every path performing the same action |
| Using two accounts as proof of two people | One person can still complete the whole flow | Check identity relationships from trusted sources |
| Editing content while keeping old approval | Approval no longer reflects actual action | Bind to exact content version |
| Setting zero-data-loss goal without changing writes | Changes may still be lost despite success messages | Bind confirmation to needed recovery durability |
| Treating exceptions as not applicable | Masks gaps and loses expiration tracking | Record exception basis, risk, and authority separately |
| Using high pass % as sole gate | Misses one critical incident-preventing requirement | Check every mandatory requirement and opening gate |

## 13. Applied Exercise

A partner management system previously only allowed staff to view records. The dev team adds bulk beneficiary account import from files.

Current design:

- Users with the "partner manager" role can import up to 20 records per day.
- The API checks the role but does not check which organization each record belongs to.
- One person can create and approve the same request via two accounts.
- File content can be modified after approval.
- Logs record "update succeeded" without linking content versions.
- Recovery was only tested on ordinary profile data.
- The team plans to label everything needing fixes as "enhancements" and build them later.

Tasks:

1. Identify gaps failing baseline requirements for the new scope.
2. State conditions requiring enhanced requirements to apply.
3. Explain why a 20-record daily cap does not replace permission and approval controls.
4. Write three requirements with acceptance criteria, including one on approval content.
5. Select evidence required before opening the feature.
6. Propose one handling option while unmet requirements remain and info needed to approve it.

### Self-Check Hints

- Per-organization and per-object authorization checks are baseline work to finish, not optional upgrades.
- The new feature ingests files and writes in bulk, requiring added checks on inputs, partial failures, and write paths beyond previously applied requirements.
- Modifying beneficiary accounts triggers the example's enhanced requirements because consequences do not depend solely on record counts.
- Two accounts do not prove two distinct people. Use verified identity mappings and forbid self-approval.
- Approvals must bind to exact content. When files or normalized data apply changes, old decisions must not carry over to new content.
- Tests must cover cross-organization records, self-approval, post-approval edits, replays, concurrency, and restoring confirmed changes.
- Keep the import feature paused or restrict via an approved alternate process. Decisions must state scope, risks, compensating control evidence, authority, and closure conditions.
- Labeling unfinished parts as enhancements does not alter mandatory status or release gates.

## 14. Lesson Deliverables

For a concrete system or feature, learners must be able to produce:

1. Scope and baseline requirement set with sources, versions, and applicability conditions.
2. List of risk scenarios alongside enhanced-requirement trigger conditions.
3. Traceability table from requirements to risks, control owners, tests, and evidence.
4. Observable acceptance criteria covering valid paths, forbidden paths, and error conditions.
5. Decisions on assurance levels, release gates, and exceptions if permitted.
6. Mechanisms to update requirements post-change and monitor operational effectiveness.

Results must answer: **which baseline applies, why enhancements are needed where, which requirements are currently mandatory, and what evidence proves those requirements are met within permitted operational bounds**.
