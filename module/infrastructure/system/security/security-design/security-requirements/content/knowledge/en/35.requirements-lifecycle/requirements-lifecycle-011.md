# Retiring Requirements: Controlled Decommissioning of Security Requirements

## 1. What Is Retiring a Requirement?

In the requirements lifecycle, **retiring a requirement** is the decision to end a requirement's status as an active obligation within a **defined scope and timeframe**, after its applicability rationale ceases to exist or its protection responsibility has transferred to other active requirements.

A retired requirement still requires an appropriate historical record: formerly active content, origin, revisions, scope, change rationale, decision-maker, and supporting evidence. Record retention depends on policies and applicable obligations; do not assume every artifact must stay forever.

For example, an app once provided local password-reset functionality itself. After migrating completely to an identity provider (IdP), the app may retire its standalone requirement for local password-reset tokens. Yet it must prove the old flow is removed from operational scope and related authentication obligations are properly allocated.

Hiding the "forgot password" button is not enough. Old APIs, email-sending jobs, emergency accounts, or still-supported versions may keep that requirement necessary.

In the security requirements design module, retirement is a change that can impact risk, architecture, authentication, authorization, data, logging, and recovery. Decisions must be evaluated against the same protection goals that gave rise to the requirement.

[NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/) emphasizes baseline change management, maintaining traceability, and change impact assessment. Here, retirement is treated as a requirement change needing clear rationale and decisions.

After this lesson, learners should be able to:

- Distinguish retirement from completion, exemptions, and solution changes.
- Identify scopes where a requirement is truly no longer needed.
- Analyze impact on other requirements, controls, data, and evidence.
- Write verifiable conditions for decommissioning.
- Update the active baseline while preserving history and protection accountability.

## 2. Distinguishing Commonly Confused Decisions

Labels below are phrasing for this lesson. Organizations may use different names provided definitions and effects are agreed upon.

| Situation | Meaning | What to Keep Clear |
| --- | --- | --- |
| Requirement fulfilled | System holds suitable evidence matching the requirement | Requirement usually remains active in operations |
| Requirement under revision | Content or parameters change | Requires versioning and impact analysis |
| Requirement superseded | One or more new requirements assume related obligations | Requires scope mapping and handover timing |
| Deprecated / transitioning | Migration plan exists with incomplete conditions | Old requirement still applies to active legacy scope |
| Exception or waiver granted | Unmet portion handled via permitted mechanism | Original obligation and risk have not disappeared |
| Not applicable for a scope | Applicability conditions do not exist in a specific scope | Do not overgeneralize across all systems or versions |
| Requirement retired | Decommissioned per recorded scope, time, and decision | Keeps history, rationale, evidence, and remaining obligations |
| Record deleted | Removes content from storage | Can destroy ability to explain prior baselines |

### 2.1. "Implemented" Does Not Mean Retired

A tenant-isolation requirement that passed tests must stay active when new APIs, data changes, or permission changes arrive. Retiring merely because implementation tasks closed may halt checks right as the system keeps evolving.

Work status, fulfillment status, and active status must remain separate. Closing a ticket does not change a requirement's effective status.

### 2.2. Changing Technology Rarely Removes the Requirement

Migrating from a self-managed database to a cloud service does not make stored-data protection requirements stop applying. Responsibility allocation or assessment evidence may shift while goals and obligations stay intact.

Likewise, adopting an IdP does not replace all application resource authorization requirements. Verifying identity and deciding which data that user may read are two distinct responsibilities.

### 2.3. Inability to Build Is Insufficient Grounds to Retire

An expensive or failing requirement may require design changes, scope narrowing, fixing unreasonable specs, or processing an exception. Evaluate actual substance; never flip a status to retired just to scrub findings from reports.

## 3. When Can Retirement Be Proposed?

### 3.1. Potentially Valid Reasons

| Proposed Reason | Example | Evidence to Seek |
| --- | --- | --- |
| Feature no longer in scope | Discontinuing local password resets | Old APIs, accounts, jobs, and configs no longer serve that flow |
| Data or asset no longer exists in scope | No longer processing a specific file type | Inventory and verify related copies, caches, exports, and backups |
| Fully replaced by other requirements | Two duplicate requirements merged | Map protected conditions and properties |
| Constraint source changed | Contract clause replaced by agreement | New source, applicability scope, and confirmer |
| Component or version reached end of life | Legacy service decommissioned | Migration records, access removal, and leftover data handling |
| Original requirement was flawed or unfounded | Rule derived from disproven assumption | Source/risk analysis and authorized change decision |

Valid grounds to **propose** are not sufficient proof to **complete**. A deprecation plan does not prove a feature stopped operating everywhere necessary.

### 3.2. Reasons That Must Be Challenged

The following claims are insufficient to retire a requirement:

- "Nobody called the API last week."
- "We hid the feature in the UI."
- "Most customers moved to the new version."
- "The supplier says their service is secure."
- "The requirement isn't on the new version's checklist."
- "Not enough time to fix before release."
- "Source code was deleted from the main branch."
- "This test has been passing forever."

Zero observed traffic does not prove zero reachability. Main branch also omits running versions, maintenance branches, or packages that could be restored.

## 4. Defining Decommissioning Scope

A decision must answer **where, for whom, from when, and under what conditions**.

| Scope Dimension | Examples of Info to Record |
| --- | --- |
| Product or service | Which application owns the requirement |
| Environment | Production, staging, disaster recovery |
| Version | Which releases receive baseline updates |
| Tenant or customer group | Which migrated vs. which still use legacy flow |
| Interface | Web, API, mobile, background jobs, external integrations |
| Data | Primary stores, copies, temp files, logs, and backups |
| Configuration | Feature flags, identity realms, fallback configs |
| Time | Planned date, effective date, effective conditions |
| Support state | Supported versions, transitioning versions, and decommissioned versions |

### Example of Scoped Retirement

Record as:

> Starting from baseline B-2027-03, requirement SR-LOCAL-RESET-01 retires for environments and versions confirmed to use the IdP exclusively and no longer expose local password-reset flows.

If one customer group still runs a version supporting local login, the requirement stays active in that scope. Never flip a global status making readers think all customers migrated.

Teams can split records per scope or keep a separate applicability table. Any data structure must preserve links back to original requirement IDs and versions.

### Plan Approval Differs from Effective Date

Authorized individuals may approve a plan ahead of execution. Retirement takes effect only after prerequisite conditions are met and confirmed per the decision.

A target date does not replace completion evidence. If conditions fail, the requirement continues applying in relevant scope.

## 5. Impact Analysis Before Deciding

### 5.1. Walking from Sources to Dependent Artifacts

A useful traceability chain:

**Source or goal → risk → requirement → design/control → implementation components → evaluation → operations and evidence.**

When proposing retirement, walk both directions:

- Upstream: which goal, obligation, or risk originally required it?
- Downstream: which docs, controls, data, tests, and procedures rely on it?

If an old requirement is superseded, verify where each piece of the obligation moved. If no successor exists, explain why applicability conditions vanished.

### 5.2. Impact Areas to Consider

| Area | What Can Be Affected |
| --- | --- |
| Authentication | Legacy flows, emergency accounts, resets, fallback logins, active sessions |
| Authorization | Resources still reachable via APIs or other integrations |
| Data | Lingering data, copies, archives, and admin permissions |
| Logging | Post-migration event changes, identity correlation, and evidence retention needs |
| Recovery | Old backups potentially restoring disabled features or configs |
| Shared controls | Other systems inheriting the removed control |
| Assessment | Active criteria, tests needing updates, unresolved findings |
| Compliance & contracts | Obligations still applying despite component or solution changes |
| Operations | Runbooks, on-call response, alert configs, and owners |
| Customers & suppliers | Unmigrated integrations, support windows, and service commitments |

This table guides risk-based analysis rather than forcing identical paperwork on every change. Retiring a duplicate requirement can be simpler than removing an auth mechanism across releases.

### 5.3. Re-Examining the Threat Model

Transitions can close one attack path while opening another. Moving to an IdP:

- The app stops issuing local reset tokens.
- Trust configuration with the IdP becomes critical.
- Identity and tenant mapping must still hold.
- App session revocation may need new coordination.
- IdP outages alter fallback and recovery behavior.

Never jump from "legacy component gone" to "all identity risks solved."

## 6. Transferring Obligations When Successors Exist

### 6.1. Mapping by Meaning Rather Than Swapping IDs

One requirement may split, merge, or shift layers. Replacement is rarely one-to-one.

For example, an old local password-reset requirement may relate to:

- New identity-recovery requirements at the IdP.
- App requirements for account-state handling and session revocation.
- Requirements preventing the app from continuing to serve local flows.
- Requirements protecting retained legacy credential data.

Parent goal "prevent unauthorized account takeover" still needs protection. Do not retire that goal just because one implementation flow changed.

| Protection Content | Pre-Migration | Post-Migration Clarification |
| --- | --- | --- |
| Who may recover identity | App reset flow | IdP policy and procedure |
| Recovery proof validity | App-issued tokens | Evaluated properties of new recovery mechanism |
| App sessions after security event | Handled solely by app | Coordination between IdP and app |
| Recovery event traceability | App logs | IdP logs and required correlation info |
| No reopening old paths | Restricted in active flow | Configs, deployments, and recovery keep old path inactive |
| Legacy auth data | Active store and backups | Protect, retain, or dispose per applied policy |

If the new mechanism carries different parameters, like lifetimes or recovery checks, treat that as a requirement change. Never label it "equivalent" without assessing real protection properties.

### 6.2. Having Successor Requirements Alone Is Insufficient

Before transferring effect, confirm:

1. Successor requirements have clear scope and process approval.
2. Implementing components deployed across required scope.
3. Evaluation evidence matches protection properties.
4. App and supplier responsibilities leave no gaps.
5. Overlap or transition windows are managed.
6. Operators know which controls must remain maintained.

Do not let old requirements expire before the new mechanism qualifies, unless the risk-bearing scope genuinely halted with proper approval.

### 6.3. Decision Authority Does Not Move with Data Location

Suppliers may operate a control without holding authority to erase the consumer's obligations. Client systems must still verify usage conditions, integration configs, evidence, and their own share of responsibility.

Likewise, moving data to archives does not release security requirements on that data.

## 7. Completion Conditions Must Be Verifiable

Retirement needs observable criteria too. "Migration finished" does not say what was verified.

Example for local reset flows:

| Condition | Suitable Evidence |
| --- | --- |
| No in-scope users rely on local resets | Account, customer group, and auth config inventory |
| Old entry points perform no reset actions | Direct API and access-path tests across in-scope environments |
| No new tokens issued | Configs, issuer component analysis, and job checks |
| Old tokens unusable | Checks on pre-migration issued tokens and auth states |
| No legacy jobs can revive flow | Queue, schedule, worker, and email template inventories |
| Successor mechanism works properly | IdP recovery evidence and app integration tests |
| Leftover data has an owner | Data catalog, access rights, and retention/disposal schedule |
| Recovery does not reopen old mechanism | Recovery drill or procedure and target-config review |
| Records updated | Baseline, traceability, control catalog, and effective decisions |

Direct endpoint testing catches cases where UI buttons hide while APIs keep answering. Deployment inventories catch old releases still running elsewhere.

### Failure Conditions

Explicitly define when retirement cannot proceed, such as:

- Tenants still using local login or resets.
- Emergency support accounts relying on that mechanism.
- Unknown ownership for credential data inside backups.
- Unproven that recovery does not re-enable legacy paths.
- Successor requirements exist on paper without deployment evidence.
- Another system still depends on the control being retired.

Insufficient evidence must be logged accurately. Never swap it for "not applicable" just to finish a plan.

### Role of Post-Migration Observation

Watching traffic, errors, and user behavior spots lingering dependencies. Observation periods should fit business cycles and risk, not a generic fixed day count for every system.

Observation does not replace reachability and config checks. An API receiving zero calls might still sit wide open.

## 8. Process for Handling a Retirement Proposal

The workflow below is a lesson practice model, not mandatory statuses prescribed by NIST or OWASP.

~~~mermaid
flowchart TD
    A[Active requirement] --> B[Propose retirement and state scope]
    B --> C[Analyze sources, risks, and dependencies]
    C --> D{Change basis valid?}
    D -->|Not yet| A
    D -->|Valid| E[Decide plan and transition conditions]
    E --> F[Implement change, keep active obligations]
    F --> G[Evaluate completion conditions]
    G --> H{Evidence and conditions sufficient?}
    H -->|Not yet| F
    H -->|Sufficient| I[Confirm effective retirement per scope]
    I --> J[Update baseline, history, and operations]
    J --> K[Monitor conditions that could re-trigger applicability]
~~~

### Step 1 — Create Sourced Proposal

Record requirement ID and revision, current text, sources, reason, proposed scope, and target date. Link to feature, architecture, or constraint changes driving the proposal.

Never rewrite history to pretend the requirement never existed.

### Step 2 — Analyze Impact and Gaps

Identify remaining obligations, successor requirements, lingering data, dependencies, active versions, and recovery behavior. Weigh risks of retiring vs. keeping active.

If claiming duplicate requirements, compare conditions, exceptions, thresholds, and scopes; matching names do not mean matching content.

### Step 3 — Identify Decision-Makers and Conditions

Organizations need appropriately authorized persons to approve changes within scope. This may involve requirement owners, system owners, data owners, or constraint-source owners.

Not every change needs a dedicated board. Review depth matches impact and existing process, while accountability must be clear.

### Step 4 — Execute Transition

Deploy new requirements or shut down legacy scope, handle leftover accounts and integrations, update configs, and send notices.

During transition, keep old requirements covering any scope they still protect. If exceptions exist, log them separately with expiration and decision-makers; never equate them with retirement.

### Step 5 — Evaluate and Confirm Effect

Compare outcomes against completion criteria, noting evidence and limits. Once met, confirm effective timing per decided mechanism.

If outcomes diverge from plans, update the proposal or continue transitioning. Never backdate effective dates to legitimize gaps that already occurred.

### Step 6 — Update Related Artifacts

Update baselines, traceability matrices, control catalogs, design docs, assessments, runbooks, and relevant customer support materials.

New requirements like "prevent re-enabling legacy mechanisms outside process" may still require ongoing operational monitoring.

## 9. Assigning Responsibilities

| Role | Responsibility to Clarify |
| --- | --- |
| Requirement or business owner | Confirms objectives, rules, and change reasons |
| System owner | Defines deployment scope and organizes execution |
| Security team | Analyzes risks, dependencies, and protection gaps |
| Data owner | Confirms lingering data and handling needs |
| Applicable obligation owner | Confirms contract, policy, or obligation source truly changed |
| Engineering and architecture | Identifies affected components, code, and configs |
| QA or assessor | Collects evidence against completion criteria |
| Operations and recovery | Removes legacy dependencies, updates runbooks, checks recovery |
| Shared control owner or supplier | Confirms inherited scope and transferred duties |
| Authorized decision-maker | Approves change and conditions within authority |

One person can hold multiple roles. Avoid leaving data, configs, or evidence ownerless once the project team disbands.

For external obligations, verify permitted change or waiver mechanisms. Editing an internal backlog does not alter contracts or applicable obligations.

## 10. Data, Logging, and Recovery After Retirement

### 10.1. Legacy Data Can Continue Creating Protection Obligations

A stopped flow can still leave behind:

- Credential data or recovery info.
- Temp files, exports, caches, and search indexes.
- Logs, incident reports, and assessment evidence.
- Backups, snapshots, or supplier-held data.
- Copies in support or recovery environments.

For each type, record custodian, access rights, retention duration, expiry handling, and recovery conditions. Never retire data-protection requirements merely because the feature generating that data stopped.

Conversely, do not keep every copy indefinitely just to explain history. Requirement records and evidence should follow suitable retention policies, minimizing sensitive info where possible.

### 10.2. Adjusting Logging to New Behavior

After moving to an IdP, the app may stop emitting "local_password_reset_completed." You must:

- Keep historical logs readable and interpretable throughout retention.
- Identify which IdP events replace them for investigations.
- Clarify identity, tenant, timestamp, and correlation-ID links across sources.
- Drop or adjust alerts valid only for the legacy architecture.
- Maintain alerts if the legacy path unexpectedly activates, when risk warrants.

Do not delete all logging checks along with the old requirement. Detection and tracing goals may remain active while drawing evidence from new sources.

### 10.3. Backups and Rollbacks Must Not Uncontrolledly Revive Legacy Scope

A backup may hold configs enabling old flows; an old deployment package may still carry reset APIs. Recovery plans need target baselines, config-migration steps, and pre-open checks.

If rollback genuinely must bring the old mechanism back online:

1. Re-examine scope and risk.
2. Restore or revise needed requirements under controlled baseline.
3. Assess protection state of the rolled-back build.
4. Secure proper decision before opening scope per defined workflow.

Technical rollback rights do not substitute for decisions on requirement validity.

[NIST SP 800-37 Rev. 2, task M-7](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf) covers disposal strategies when systems or components leave operation, alongside updating inventories and protection plans. This references operational impact; retiring a requirement does not mean whole-system disposal is finished.

[OWASP SAMM — System Decommissioning / Legacy Management](https://owaspsamm.org/model/operations/operational-management/stream-b/) likewise emphasizes managing customer migrations, legacy versions, and related resources upon retirement. Applied to retiring requirements, teams must check actual environments rather than merely editing requirement docs.

## 11. Example: Retiring Local Password-Reset Requirements

### 11.1. Context

A partner portal once managed accounts and password resets in-app. Active requirement:

**SR-LOCAL-RESET-01:** Local password-reset tokens may be used successfully only once and must expire within at most 15 minutes after issuance.

The 15-minute limit is an example assumption. Parent objective **GOAL-ID-01** prevents unauthorized account takeover.

The organization decides to migrate to an IdP. In target architecture, the app stops creating or verifying local passwords; identity recovery runs at the IdP under evaluated requirements.

### 11.2. First Proposal Lacks Grounds

The team proposes retiring SR-LOCAL-RESET-01 because the new login screen shipped.

Analysis shows:

- Several tenants still use local login configs.
- Maintenance branch of an older version remains supported.
- Reset API remains directly callable despite hiding the UI button.
- A worker can still email from legacy queued requests.
- Standard recovery images do not yet apply the new IdP config.

The right conclusion is keeping the requirement active in applicable scope and finishing migration. Global retirement has no basis yet.

### 11.3. Obligations After Migration

The team defines these requirements. This structure is illustrative and does not replace a full spec for a real system.

| ID | Obligation | Post-Migration Status |
| --- | --- | --- |
| GOAL-ID-01 | Protect accounts from unauthorized takeover | Remains active |
| SR-LOCAL-RESET-01 | Limit validity and use of local reset tokens | Proposed for retirement when no applicable flows remain |
| SR-IDP-RECOVERY-01 | IdP recovery mechanism meets approved protection properties and parameters | Active in target architecture |
| SR-APP-SESSION-01 | App handles account state and session revocation per defined policy | Remains active, integration updated |
| SR-NO-LOCAL-01 | App under target baseline must not serve local password resets | Active, detects reopening legacy flow |
| SR-CRED-DATA-01 | Protect retained legacy credential data | Active while data stays in scope |
| SR-AUDIT-ID-01 | Investigative evidence exists for key identity events | Active, event sources adjusted |
| SR-RESTORE-ID-01 | Restore exact approved identity baseline | Active in recovery procedures |

IdP requirements must be specified and verified for real substance. If token mechanics change, prove the new mechanism protects the goal with suitable properties; never force two solutions to share identical internals just because one replaces the other.

### 11.4. Conditions to Confirm Retirement in Target Scope

The team agrees SR-LOCAL-RESET-01 retires only when:

1. All in-scope tenants and supported releases migrated.
2. Zero active local accounts rely on this reset flow.
3. Legacy token-issuing and consuming APIs perform no reset functions.
4. Issued tokens are invalidated or verified unusable.
5. Legacy workers, queues, and schedules are handled.
6. Successor requirements have suitable evidence.
7. Leftover data has separate protection and handling plans.
8. Recovery procedures maintain target identity architecture.
9. Change record is confirmed by authorized persons per scope.

Post-migration monitoring helps spot leftover integrations. It does not replace the listed technical conditions.

### 11.5. Progression Across Baselines

| Baseline | Current State | Status of SR-LOCAL-RESET-01 |
| --- | --- | --- |
| B1 | Local reset active | Active in legacy scope |
| B2 | Partial tenant migration to IdP | Still active for tenants and versions using legacy flow |
| B3 | Target architecture deployed, verifying completion conditions | Not yet retired solely because deployment finished |
| B4 | Completion conditions confirmed, decision effective | Retired in B4 scope; B1–B3 history preserved |

If an old release stays permitted to serve local resets, tables must reflect it remaining active there. Never mark retired product-wide just because a new baseline qualified.

## 12. Decision Records and Updating Traceability

### 12.1. Information to Include in Decisions

| Field | Meaning |
| --- | --- |
| Decision ID | Links change activities and evidence |
| Requirement ID, revision | Identifies exact decommissioned content |
| Statement or historical ref | Explains what the requirement used to protect |
| Rationale | Change source, stopped function, or replaced obligation |
| Scope | Systems, environments, tenants, versions, and data |
| Successor requirements | Replacement relations and continuing obligations |
| Impact analysis | Risks, dependencies, lingering data, and recovery conditions |
| Completion conditions | What must be verified before taking effect |
| Evidence | Results bound to exact versions and configs |
| Decision-makers | Roles, authority, and confirmation refs |
| Effective time | Actual timestamp per approved conditions |
| Post-retirement obligations | Remaining data protection, evidence, monitoring, or support |
| Re-evaluation triggers | Changes invalidating retirement grounds |

### 12.2. Illustrative Record

~~~text
Decision: RETIRE-LOCAL-RESET-01
Requirement: SR-LOCAL-RESET-01, version 1.2

Rationale:
Applications in target scope no longer provide local password resets.
Identity recovery moved to the IdP under accepted requirements.

Scope:
Baseline B4 of the partner portal and deployments listed in the
confirmed migration inventory.
Do not generalize to uninventoried builds or environments.

Effective conditions:
- Local reset entry points perform no functions.
- Zero active accounts rely on that mechanism.
- Lingering tokens and jobs handled.
- Evidence for successor mechanism accepted.
- Recovery does not automatically re-enable legacy flow.

Continuing obligations:
GOAL-ID-01, SR-IDP-RECOVERY-01, SR-APP-SESSION-01,
SR-NO-LOCAL-01, SR-CRED-DATA-01, SR-AUDIT-ID-01,
SR-RESTORE-ID-01.

Evidence:
Manifest of migration, test, and recovery results for baseline B4.

Confirmation:
Reference to authorized person's decision record.

Effective timestamp:
Record actual timestamp once conditions are confirmed.

Review when:
Proposals to restore local login, add fallback flows,
or discovering deployments still serving local resets.
~~~

The template illustrates documentation; it creates no real approval itself. In operational records, dates, scope, and evidence links must be filled concretely; never mark complete while critical info is missing.

### 12.3. Keeping Traceability and Historical Meaning

After retirement:

- Keep old IDs so past reports and assessments remain explainable.
- Never reuse that ID for an unrelated requirement.
- Log replacement relations and still-active parent goals.
- Separate decision date, effective date, and affected baselines.
- Clearly mark current documents vs. historical versions.
- Manage access permissions and artifact retention appropriately.

If content returns for consideration, create a new revision or new requirement per organizational governance. Keep trails of timeframes and scope shifts rather than silently flipping retired back to active and erasing history.

## 13. Handling Tests, Findings, and Metrics

### 13.1. Do Not Delete All Tests Linked to Old Requirements

Tests can be handled differently:

| Test Type | Potentially Suitable Handling |
| --- | --- |
| Testing local reset token behavior where flow is gone | Stop running in target scope's active suite; retain historical ref per policy |
| Testing legacy builds still supported | Keep running per active baseline and scope |
| Testing old APIs no longer perform resets | Convert to evidence or regression check for SR-NO-LOCAL-01 |
| Testing IdP account recovery | Link to successor requirements |
| Testing app session revocation | Continue per active requirements |
| Testing legacy data in backups | Continue if data and protection obligations persist |

Separate storing historical evidence from daily automated runs. Maintaining insecure infrastructure just to re-run every test of a stopped build is unnecessary; manage artifacts per policy and actual evaluation needs.

### 13.2. Old Findings Need Explicit Conclusions

If a finding ties to a stopped flow, it may be assessed as no longer applicable to target scope. Conclusions must cite evidence removing that harm capability.

Never mark "fixed" when the feature was actually cut from scope. If data leaked or an incident happened, retirement does not close investigative, remediation, or related duties.

Multi-cause findings can persist in new flows too. For example, tenant-mapping bugs are not solved merely by switching auth to an IdP.

### 13.3. Reporting Baseline Changes Instead of Inflating Pass Rates

Suppose an old baseline held 50 requirements: 45 passing and 5 failing. Dropping the 5 failing ones and reporting 45/45 passing obscures how risk changed.

Reports must show:

- Which requirements retired and why.
- Scope and effective dates.
- New requirements or transferred obligations.
- Before and after results per exact baseline.
- Which risks or findings remain open.

Properly grounded retirement can streamline baselines. Yet shrinking row counts is not a direct measure of risk reduction.

## 14. Common Mistakes and Fixes

| Mistake | Risk Created | Fix |
| --- | --- | --- |
| Retiring because implementation ticket closed | Stops maintaining still-needed protection | Separate work, fulfillment, and active statuses |
| Deleting requirements from current and historical docs | Loses ability to explain past decisions | Keep records and version relations per policy |
| Relying solely on zero traffic | Entry points might remain callable | Reconcile inventories, configs, and direct checks |
| Checking only main branch | Old versions or other environments stay live | Manage scope by deployment and support state |
| Expiring old requirement before new one is ready | Leaves a protection gap | Define handover conditions and execution order |
| Treating IdP as replacing all authorization | App resource permissions get dropped | Keep responsibility boundaries and review integrations |
| Forgetting data in backups and logs | Data loses custodianship | Keep data requirements and accountable owners |
| Disabling all alerts on legacy mechanisms | Fails to spot mechanisms turning back on | Maintain needed signals under new requirements |
| Rollback reactivates legacy flow | Actual baseline mismatches decision | Control recovery, configs, and scope changes |
| Calling an exception retired | Hides obligations and residual risk | Log exception decisions and limits separately |
| Assuming external obligations ended | Drops still-applicable requirements | Verify source and change authority |
| Deleting findings to raise pass rate | Reports misstate risk state | Keep history and explain conclusions per scope |

## 15. Completion Criteria for a Retirement Decision

This checks completeness of records and transitions. Evidence depth must match change impact.

- [ ] Exact requirement ID, revision, text, and source identified.
- [ ] Rationale explains why the requirement no longer applies or was replaced.
- [ ] Scope includes relevant environments, versions, and user groups.
- [ ] Parent objectives, obligations, and risks checked.
- [ ] Successor requirements or continuing obligations clearly named.
- [ ] Evidence shows new mechanisms meet transferred protection parts.
- [ ] Leftover entry points, accounts, jobs, and integrations checked.
- [ ] Remaining data, logs, backups, and artifacts have custodians.
- [ ] Recovery or rollback plans do not re-create uncontrolled scope.
- [ ] Completion conditions and effective timing confirmed.
- [ ] Authorized person decided within proper scope.
- [ ] Baseline, traceability, tests, runbooks, and reports updated.
- [ ] Prior fulfillment history and findings remain unrewritten.
- [ ] Conditions exist to re-examine if retirement grounds shift.

## 16. References

- [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/): baseline change management, traceability, and impact analysis.
- [OWASP SAMM — System Decommissioning / Legacy Management](https://owaspsamm.org/model/operations/operational-management/stream-b/): migrating legacy versions and handling related resources during decommissioning.
- [NIST SP 800-37 Rev. 2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf): task M-7 on system disposal and related risk management updates.
