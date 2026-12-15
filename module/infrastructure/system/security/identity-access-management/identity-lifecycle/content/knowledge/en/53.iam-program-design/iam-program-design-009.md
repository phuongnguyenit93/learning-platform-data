# Defining Metrics in IAM Program Design

In an **Identity and Access Management (IAM)** program, asking "does the system automatically create and lock accounts?" is not enough to measure success. The organization needs to know **how timely accounts are created, how long revoking access takes, how much residual access lingers after role changes, which targets remain ungoverned, and whether evidence suffices to confirm outcomes**. These questions must be turned into **metrics** with consistent definitions, trustworthy data sources, and unambiguous interpretations.

For example, the IAM team reports "99% of Leaver requests are processed within 5 minutes" because account-lock commands were sent to the IdP. Yet some SaaS apps and local accounts only have permissions revoked after 30 minutes. If you measure only **command dispatch** time without measuring **actual permissions in target systems**, dashboards can create a false sense of security.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Its focus is designing a measurement system for the **Joiner–Mover–Leaver (JML)** lifecycle from identity proofing, account and role provisioning, to reviews and revocation upon role transfer or relationship end. Metrics must connect IdP, SSO, SCIM, RBAC/ABAC, privileged access, service accounts, auditing, and the goal of reducing **residual access**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **metric, KPI, KRI, SLI, SLO, SLA**, as well as activity vs. outcome measures.
2. Design metrics around governance questions: *what is being measured, in what unit, within what scope, with what denominator, at what timestamp?*
3. Define Joiner, Mover, and Leaver indicators based on **effectiveAt, eventReceivedAt, commandSentAt, and targetVerifiedAt**.
4. Measure identity/account/entitlement coverage, identity source quality, provisioning drift, SoD, privileges, approvals, access reviews, and non-human identities.
5. Build a **metric catalog** with formulas, datasets, owners, sources of truth, missing-data handling, update cadences, segmentation, and targets.
6. Design dashboards, alerts, data-quality tests, and example measurement queries.
7. Identify common KPI pitfalls: shifting denominators, omitting unintegrated systems, using averages that hide distribution tails, and equating command dispatch with successful revocation.

## 2. How Do Metric, KPI, KRI, SLI, SLO, and SLA Differ?

A **metric** is a quantity with a defined measurement method; a **KPI** is a metric chosen to track progress toward goals; a **KRI** signals existing or rising risk; an **SLI** describes observed service quality; an **SLO** is the desired internal target for an SLI; an **SLA** is a formal service commitment with agreed conditions and accountability.

| Term | Meaning | Example in IAM |
|---|---|---|
| **Metric** | Measurement with unit, formula, and scope | Number of entitlements revoked this week. |
| **KPI — Key Performance Indicator** | Measures critical program outcomes | Percentage of Leavers verified to have all mandatory rights revoked on time. |
| **KRI — Key Risk Indicator** | Signals existing or rising risk | Number of privileged accounts lacking a valid owner. |
| **SLI — Service Level Indicator** | Observed service quality measurement | Percentage of provisioning commands verified at target within defined threshold. |
| **SLO — Service Level Objective** | Internal target level for an SLI | Pilot target: 99% of in-scope revocation actions confirmed within corresponding risk threshold. |
| **SLA — Service Level Agreement** | Formal commitment with service consumers | IAM request turnaround deadlines and terms agreed upon by parties. |
| **Leading indicator** | Early signal predicting risk | Rate of schema-error events or unprocessed backlog. |
| **Lagging indicator** | Outcome after conditions occurred | Leaver permissions lingering past the control deadline. |

Example thresholds in this lesson illustrate how to construct SLOs; they are **not mandatory standards for every organization**. For production admin privileges or emergency terminations, requirements can differ significantly from low-sensitivity applications. Thresholds must be approved by control, security, and business owners based on risk.

### Choosing Actionable Metrics

A good metric helps someone make a decision. For instance:

- "Total active users" only shows scale; it **does not prove identities are valid**.
- "Successful SCIM commands" measures connector activity; it **does not prove all target permissions are accurate**.
- "Leavers retaining entitlements past effective milestone" highlights actionable risk, provided it is measured on sufficiently comprehensive inventory.
- "Review decision click rate" measures reviewer progress, yet must pair with **verified remediation rate** to measure actual outcomes.

Never pick metrics merely because data is easy to pull. Start from **control objectives**, then identify which data and systems must be added.

## 3. Building a Measurement Objective Tree for an IAM Program

One way to categorize is across five dimensions:

| Measurement Dimension | Governance Question | Representative Metric Group |
|---|---|---|
| **Coverage** | How many of the identities, accounts, apps, and entitlements requiring governance do we actually govern? | Account correlation coverage, target integration coverage, direct grant discovery. |
| **Correctness** | Do existing permissions match roles, policies, approvals, scopes, and expirations? | Entitlement drift, orphan accounts, SoD violations, unauthorized direct grants. |
| **Timeliness** | After a JML event or expiry, how long does the system take to change actual access? | Joiner readiness, Mover revoke latency, Leaver verified deprovision latency. |
| **Assurance** | Can we prove decisions and target-system permissions? | Target readback coverage, audit correlation completeness, review remediation confirmation. |
| **Reliability** | If sources, queues, or connectors fail, does the system detect and recover? | Event lag, retry age, dead-letter backlog, reconciliation freshness. |

~~~mermaid
flowchart TD
    GOAL["IAM Objective<br/>Right person - right access - right time"] --> C["Coverage<br/>Governance boundary"]
    GOAL --> R["Correctness<br/>Valid permissions"]
    GOAL --> T["Timeliness<br/>Timely JML"]
    GOAL --> A["Assurance<br/>Evidence"]
    GOAL --> O["Reliability<br/>Operations"]
    C --> CA["Identity / Account / Entitlement"]
    R --> RA["RBAC-ABAC / SoD / Drift"]
    T --> TA["Joiner / Mover / Leaver"]
    A --> AA["Readback / Review / Audit"]
    O --> OA["Event pipeline / Connector / Reconciliation"]
~~~

Dimensions do not substitute for one another. **Low coverage** can make all correctness percentages look great because unintegrated systems never enter the denominator. **Low reliability** also renders assurance data incomplete. Therefore, present indicators as a balanced scorecard rather than forcing everything into one unexplainable "IAM health score."

## 4. Before Computing: Define Unit, Denominator, and Scope

### 4.1. Measurement Units Matter More Than Metric Names

An IAM program commonly has these entities:

| Unit | Recommended Identifier | Warning |
|---|---|---|
| **Identity** | `identityId` and source reference | One person holds multiple accounts and potentially multiple relationships. |
| **Relationship** | `sourceSystem + sourceRecordId` or contract ID | One identity can hold multiple independent relationships. |
| **Account** | `targetSystemId + tenantId + nativeAccountId` | Email/username is insufficient to distinguish accounts across tenants. |
| **Role assignment** | `assignmentId` and scope/expiry | One role can be assigned multiple times across different resources. |
| **Entitlement grant** | `grantId` or native permission + provenance tuple | One effective permission can stem from multiple grants. |
| **Lifecycle event** | `sourceSystem + eventId`, version, and `effectiveAt` | Duplicate events are not two separate business changes. |
| **Provisioning action** | `actionId`, target, and attempt | Retries do not increase the count of business tasks. |
| **Review item** | `campaignId + reviewItemId` | One identity can have dozens of review items. |
| **Evidence** | `evidenceId`, observation timestamp, and source | Command success differs from actual permission readback. |

**Counting by user is not the same as counting by account or entitlement.** One employee has one IdP account, two SaaS accounts, one cloud identity, and three special privileges. If Leaver revoked three accounts yet left the cloud role, clearly distinguish **per-account** rates from **identity-wide full-access revocation**.

### 4.2. Denominators Must Include Unsuccessful Items

Example metric "Leaver verified revocation completion rate":

\[
\text{Leaver verified completion rate}
= \frac{\text{Number of Leavers in cohort with all mandatory revocation actions verified}}{\text{Total number of Leavers in cohort requiring revocation}}\times100\%.
\]

If you include only Leavers where connectors succeeded in the denominator, lost events, undiscovered local accounts, or uncreated commands **vanish from the report**. The denominator must come from authoritative lifecycle sources and published inventory scope—not from "records the pipeline happened to process."

### 4.3. Choosing Measurement Windows and Cohorts

- **Event cohort:** events with `effectiveAt` within the period; suitable for measuring JML outcomes.
- **Receipt cohort:** events received by IAM in the period; suitable for ingestion health, insufficient for detecting lost events.
- **Action cohort:** commands created in the period; suitable for connector throughput, not representative of all JML incidents.
- **Snapshot cohort:** all accounts/permissions at snapshot time; suitable for orphan, drift, or review coverage.
- **Rolling window:** 7/30-day window; shows trends yet requires explaining how immature cohorts still lacking completion time are handled.

When publishing KPIs, explicitly state the cohort and **as-of** timestamp. If a Leaver takes effect at end of day and revocation confirms the next morning, the prior day's report may show **pending**; do not delete the Leaver from the denominator simply because it is incomplete.

## 5. Measurement Data Contract (Metric Contract)

Each critical metric should be governed as an object with version, owner, and stable semantics:

| Field | Must Answer |
|---|---|
| `metricId`, `version` | Does this metric have a stable definition; how are formula edits handled? |
| `controlObjective` | Which risk or objective is measured? |
| `businessDefinition` | How does a dashboard reader interpret the result? |
| `unit` | Identity, account, entitlement, event, or action? |
| `numerator` / `denominator` | Exact counting sets and filter conditions? |
| `startTimestamp` / `endTimestamp` | Which milestones compute latency? |
| `scope` / `exclusions` | Which systems/tenants/identity types are included or excluded, and why? |
| `authoritativeSources` | Authoritative sources for both business facts and target state? |
| `freshness` / `qualityChecks` | Freshness and rules detecting data discrepancies? |
| `dimensions` | Can it slice by system, risk tier, identity type, team, tenant? |
| `aggregation` | Count, ratio, percentile, or trend; how is no-data handled? |
| `owner`, `reviewer` | Who owns the metric and who approves changes? |
| `target` / `alertCondition` | Approved desired thresholds and alert conditions? |
| `actionOnBreach` | When breached, who investigates and remediates? |

### Example Catalog Entry

~~~yaml
# Illustrative example for metric design; not a standard IAM product schema.
metric:
  id: iam.leaver.verified_revocation_within_target
  version: 1
  controlObjective: Confirm timely Leaver access revocation
  ownerTeam: IdentityGovernance
  unit: LEAVER_RELATIONSHIP
  cohort:
    timestamp: effectiveAt
    identityTypes: [EMPLOYEE, CONTRACTOR]
    scopePolicy: IAM_ACCOUNT_SCOPE_V3
  numerator:
    condition: ALL_REQUIRED_REVOCATIONS_CONFIRMED_WITHIN_TARGET
  denominator:
    condition: ALL_IN_SCOPE_EFFECTIVE_LEAVERS
  timestamps:
    start: relationship.effectiveAt
    end: latestRequiredRevocation.verifiedAt
  segmentation:
    - riskTier
    - sourceSystem
    - targetSystem
    - identityType
  missingData:
    targetReadback: NOT_CONFIRMED
    missingSourceRecord: DATA_QUALITY_EXCEPTION
  validation:
    - rejectNegativeLatencyForReview
    - requireStableIdentityAndTargetKeys
    - monitorTargetInventoryCoverage
  alerting:
    method: APPROVED_RISK_TIER_THRESHOLDS
  evidence:
    - sourceEventId
    - actionIds
    - targetEvidenceIds
~~~

`latestRequiredRevocation.verifiedAt` is meaningful only once every mandatory action has evidence and the required target set is defined. If any target remains unconfirmed, **never assign end timestamp to command dispatch time**.

## 6. Time and Evidence Model for JML Metrics

A lifecycle event can traverse multiple milestones:

~~~mermaid
flowchart LR
    E["effectiveAt<br/>Business condition takes effect"] --> R["receivedAt<br/>IAM receives event"]
    R --> D["decisionAt<br/>Compute desired state"]
    D --> S["sentAt<br/>Send command to target"]
    S --> K["ackAt<br/>Target acknowledges"]
    K --> V["verifiedAt<br/>Read back actual permissions"]
~~~

Note: the sequence above is an **illustrative path** when an event arrives after its effective time. For pre-scheduled Joiner/Leaver events, `receivedAt` can be **earlier than** `effectiveAt`; do not treat the diagram order as a mandatory sorting constraint. Timestamps should use ISO 8601 with offset or UTC with proper clock synchronization.

### Latency Formulas

| Name | Calculation | Question Answered |
|---|---|---|
| **Delivery lag** | `receivedAt − publishedAt` | How fast did news reach IAM from the source? |
| **Decision lag** | `decisionAt − receivedAt` | How long did IAM take to compute a decision after receipt? |
| **Dispatch lag** | `sentAt − dueAt`, where `dueAt` is policy-required execution time | How late was the command dispatched vs. when action was needed? |
| **Connector acknowledgment lag** | `ackAt − sentAt` | How fast did the target reply technically? |
| **Verification lag** | `verifiedAt − dueAt` | When was actual state confirmed compliant? |
| **Residual access duration — observed** | `verifiedAt − effectiveAt` for Leaver under appropriate assumptions | Upper bound on when revocation completion was confirmed relative to end time. |

For **future-effective events**, a pre-scheduled or pre-staged provisioning command having negative dispatch lag is not automatically "excellent." Measure Joiner readiness against targets and effective-time access; for Leaver, distinguish before vs. after the mandatory milestone.

If a target is checked only at 18:05 (still active) and 18:12 (disabled), **actual access loss occurred somewhere between the two observations**, unless the app supplies finer authoritative events. `verifiedAt − effectiveAt` is **confirmation latency**; never assume it is the exact moment the user could still act.

### Handling Negative Latency and Missing Milestones

- Early-announced events making `receivedAt − effectiveAt` negative are normal scheduler behavior.
- `verifiedAt < effectiveAt` can be valid if early revocation was permitted and executed before end date; to measure business drift, check whether policy allowed early revocation.
- Impossible timestamps from clock skew must be flagged as low-quality data; never arbitrarily apply `abs()` to turn them positive.
- When `verifiedAt` is missing, the action lacks evidence; latency metrics must surface **pending/censored** counts and unconfirmed volume rather than silently dropping them from distributions.

## 7. Joiner Metrics: Ready on Time with Right Access

A successful Joiner is not merely "user created." The organization needs employees to have required tools **on time**, without granting sensitive privileges prematurely or outside duties.

| Metric | Suggested Definition | Key Caveats |
|---|---|---|
| **Joiner identity linkage coverage** | Joiners in cohort with valid internal identity and source key / total Joiners in cohort | Prevent mis-linking and duplicate accounts. |
| **Day-one baseline readiness** | Joiners with all required baseline accounts/roles verified ready at start time / total Joiners needing baseline | Access must not activate early if policy forbids. |
| **Joiner provisioning latency** | Latency distribution from allowed activation time until baseline is verified | Segment by target and user type. |
| **Over-provisioned Joiners** | Joiners with entitlements outside policy or approvals / total Joiners checked | Detect granting excessive privileges beyond needs. |
| **Joiner missing-critical-access rate** | Joiners missing required accounts/entitlements at start time / total Joiners requiring them | Use only the approved baseline catalog. |
| **New-account duplicate rate** | Duplicate accounts or mis-correlated identities / total new accounts created or checked | Rules defining duplicates must be explicit. |

### Readiness Calculation Example

In a month, **200 Joiners** start work. Under baseline policy, all need the internal portal and work app; 190 are verified with both **on time**, 7 lack one app, and 3 finish only after start time.

\[
\text{Day-one baseline readiness}=\frac{190}{200}\times100\%=95\%.
\]

Do not count the 3 late completions as "on time" simply because access finished before the monthly report ran. Still track **eventual completion** and **processing latency of the 10 cases** to diagnose root causes.

### Quality Over Speed Alone

A team could boost readiness by handing lots of permissions to every Joiner, creating risk. Therefore, readiness must pair with **over-provisioning rate** and alerts for unapproved sensitive roles. The goal is **right access at the right time**, not maximizing created accounts.

## 8. Mover Metrics: Revoking Old Access and Preventing Privilege Creep

Mover is typically harder to measure than Joiner: users keep working, may retain some valid legacy rights for transition projects, and multiple roles can grant the same entitlement.

| Metric | Suggested Definition | Governance Value |
|---|---|---|
| **Mover evaluation coverage** | Mover events in cohort re-evaluated by policy / all access-affecting Movers | Catch missed events or uncomputed roles. |
| **Mover obsolete-grant revocation rate** | Invalidated post-Mover grants verified revoked / total invalidated grants needing removal | Measures actual outcomes, not command dispatch. |
| **Mover revocation latency** | From when grant becomes invalid until target confirms grant removal | Measures residual access lag by risk tier. |
| **Privilege creep after Mover** | Out-of-desired-state permissions lingering after processing window / permission set requiring removal | Tracks residual exposure and aging. |
| **SoD conflict exposure** | Movers experiencing intervals holding conflicting rights violating policy | Prioritizes risk control; requires temporal data. |
| **Approved transition exceptions** | Unexpired, owned Mover exceptions with compensating controls / total Mover exceptions | Measures transition governance quality. |

### Do Not Equate Role Removal with Permission Removal

For example, `FINANCE_ANALYST` and `PROJECT_REPORT_READER` both grant `report:read`. Post-Mover, the Finance role is revoked yet the Project role stays valid. **`report:read` may validly persist** if scope and policy allow.

Metrics must separate:

1. **Role assignment revocation:** was the old role removed?
2. **Effective access compliance:** do post-change effective permissions comply with policy?
3. **Grant provenance:** which source keeps granting the remaining entitlement?

Counting any remaining permission with a name similar to the old role as "privilege creep" causes false alarms; conversely, counting only removed roles while ignoring direct grants misses real risk.

## 9. Leaver Metrics: Verified Revocation

For Leaver, the contract or relationship end time is the critical milestone; however, metrics must account for pre-announced events, account scope, direct grants, and per-target risk.

### 9.1. Core Indicators

| Metric | Definition & Short Formula | Interpretation Warning |
|---|---|---|
| **Leaver identity coverage** | Leavers from authoritative sources linked to all inventory accounts / total Leavers in cohort | Never assume uninventoried accounts do not exist. |
| **Confirmed deprovision completion** | Leavers verified complete across all mandatory actions / total Leavers in cohort | Denominator starts from HRIS/VMS, not processed queues. |
| **Target-level revoke success** | Revocation actions confirmed at target / total required revocation actions | Can look high while some Leavers keep access at one target. |
| **Leaver verified revocation latency** | From effective Leaver milestone until final mandatory action confirmation | Measure only fully complete cases; track pending separately. |
| **Overdue Leaver count** | Leavers with at least one unconfirmed account/entitlement past threshold | Prioritize by risk tier and residual duration. |
| **Orphan access after Leaver** | Accounts/credentials still active lacking identity basis post-Leaver | Must check local accounts and non-IdP permissions. |
| **Emergency termination latency** | Time to verify blocking required access paths in urgent terminations | Scope/blocking paths may differ from routine flows. |

### 9.2. Example of Two Metrics on the Same Cohort

In a week, there are **50 Leavers** with **150 mandatory revocation actions** across systems. 147 actions are confirmed; 3 actions on a legacy app remain pending across **2 Leavers**.

- **Target-level revoke success = 147/150 = 98%**.
- **Confirmed deprovision completion = 48/50 = 96%**.
- **Overdue Leaver count** depends on the processing threshold and cannot be inferred from pending counts alone.

Never report "98% of Leavers are safe," because 98% is the **action** rate, not the **completed identity** rate. Two Leavers with unfinished actions still require owners and risk tracking.

### 9.3. Multi-Target Leaver Flow

~~~mermaid
flowchart TD
    L["HRIS / VMS<br/>Leaver + effectiveAt"] --> I["IAM identifies all accounts and grants in scope"]
    I --> P["Compute mandatory actions<br/>IdP, SaaS, cloud, local, token"]
    P --> A["Emit actionId and controlled retries"]
    A --> V["Read back each target system"]
    V --> C{"All mandatory actions verified?"}
    C -- "No" --> O["Keep pending / drift<br/>Alert + owner + aging"]
    O --> V
    C -- "Yes" --> D["Leaver confirmed<br/>Close evidence"]
~~~

**A Leaver may have a locked account while issued tokens remain valid.** Session, refresh token, or credential revocation capabilities must be accounted for in control scope per design. Never declare all access gone by measuring only IdP status while ignoring independent access channels.

## 10. Account Inventory and Identity Source Metrics

Before measuring whether permissions are valid, IAM must know **which accounts exist and which identities they link to**.

| Metric | Suggested Formula | Goal |
|---|---|---|
| **Account correlation coverage** | Inventoried accounts linked to valid sourced identity/workload / total inventoried accounts | Catch orphans and identity-matching errors. |
| **Orphan account rate** | Accounts lacking valid identity/service owner / total inventoried accounts | Reduce unaccountable accounts. |
| **In-scope target discovery coverage** | Targets fully inventoried per criteria / total targets requiring governance | Surface unconnected applications. |
| **Account status mismatch** | Accounts whose actual state mismatches desired state / accounts having both states | Measure drift; disclose rate lacking observed state. |
| **Duplicate identity candidate rate** | Profiles suspected of duplicate keys or same subject / profiles evaluated | Require verification; never auto-merge by email. |
| **Unowned privileged accounts** | Privileged accounts without valid owner/relationship | High-priority KRI. |
| **Identity source freshness** | Age of records/update streams from authoritative sources | Establish decision reliability. |
| **Authority conflict count** | Attributes with conflicting values from two sources needing resolution | Evaluate data-contract quality. |

### Orphan Definitions Must Be Strict

An account having an email or `createdBy` field does **not automatically have a valid owner**. Employee accounts must link to a current identity and relationship; service accounts require a `serviceId` or workload ID, service owner, and registered purpose.

Classify orphans as:

- **Uncorrelated:** account not yet linked to an identity/service record;
- **Owner invalid:** linked, yet the owner is no longer valid;
- **Policy invalid:** link exists, yet relationship or grant justification expired;
- **Unknown due to missing inventory:** indeterminable because source data is insufficient.

Never rely solely on `correlated / discovered` to claim good coverage if a large portion of SaaS apps or cloud projects has never been scanned.

## 11. Permission, Role Model, RBAC/ABAC, and SoD Metrics

This group focuses on **effective access** and explainability: what permissions users hold, where they came from, and whether they still comply with policy.

| Metric | Definition | Notes |
|---|---|---|
| **Governed entitlement coverage** | Entitlements/grants with valid provenance, owner, and policy/approval / total inventoried entitlements/grants | Distinguish assigned vs. effective access. |
| **Direct grant exception rate** | Direct grants lacking justification or approved exception / total detected direct grants | Do not assume every direct grant is wrong, yet each must be explainable. |
| **Role owner coverage** | Active roles with valid business and technical owners / total active roles | Ownerless roles are hard to review and remap. |
| **Role mapping drift** | Target role → entitlement mapping diverging from approved catalog | One role edit can impact numerous accounts. |
| **Effective privilege drift** | Effective permissions exceeding or differing from desired policy state / evaluated permission set | Must account for nested groups, scope, inheritance, direct grants. |
| **SoD violation exposure** | Unresolved role/permission/transaction conflicts | Measure both duration and risk, not just counts. |
| **ABAC enforcement coverage** | Actions/resources needing ABAC with valid enforcement points / total needing protection | Do not rely solely on SSO claims; APIs must block wrong tenants. |
| **Expired access still active** | Grants past expiry whose target permissions persist | Privilege creep KRI. |

### Entitlement Coverage Example

An app has 1,000 **existing grants** in inventory: 920 have valid roles/policies or requests with owners, 50 are direct grants with unexpired exceptions, and 30 lack justification.

If policy treats approved exceptions as **governed**, then:

\[
\text{Governed grant coverage}=\frac{920+50}{1000}\times100\%=97\%.
\]

**Ungoverned grant count = 30**, yet still isolate the **50 exception grants** into a separate KRI to prevent "pushing everything into exceptions" from gaming the metric. If 100 grants could not be read from the API, the result must carry a **coverage incomplete** status rather than reporting 97% unqualified.

## 12. Approval and Request Fulfillment Metrics

Approvals support accountable access grants, yet both **valid decisions** and **post-approval fulfillment** must be measured:

| Metric | Suitable Measurement Pattern | What to Avoid |
|---|---|---|
| **Approval decision latency** | From eligible request until required approval steps or final decision complete | Exclude provisioning time if measuring approvers only. |
| **Approval authority coverage** | Requests approved by authorized approvers / approved requests | Never accept out-of-policy self-approvals. |
| **Overdue request ratio** | Requests past SLA awaiting decision / eligible requests needing decision | Never auto-mark `APPROVED` on timeout. |
| **Approved-to-confirmed latency** | From final approval until target readback matches permissions | Track SCIM/API errors separately. |
| **Fulfillment confirmation rate** | Approved, eligible requests with verified target access / requests needing execution | Never use HTTP ACK as final outcome. |
| **Post-approval invalidation count** | Requests cancelled because identity/scope/policy changed post-approval | May reflect natural data churn or process lag. |
| **Self-approval / SoD block count** | Blocks triggered by approver or entitlement conflicts | Do not assume "zero blocks" is safe if checks are missing. |

Segment by access type: routine read, sensitive data, cloud admin, workload credentials, and exceptions. Averaging a portal request with a production-admin request is meaningless.

## 13. Access Review and Recertification Metrics

**Review decision completion** and **remediation completion** are two distinct outcomes:

\[
\text{Decision completion rate}=
\frac{\text{Review items with valid decisions}}{\text{Total items requiring decisions}}\times100\%.
\]

\[
\text{Remediation confirmation rate}=
\frac{\text{Mandatory actions verified at target}}{\text{Total mandatory actions from review decisions}}\times100\%.
\]

Example: a campaign has **120 review items**, 114 have valid decisions; decisions produced 30 mandatory Revoke/Modify actions, of which 24 are verified.

- **Decision completion = 114/120 = 95%**.
- **Remediation confirmation = 24/30 = 80%**.
- 6 undecided items and 6 unconfirmed actions remain, needing owners, SLAs, and risk tiers.

Additional metrics:

| Metric | Meaning |
|---|---|
| **Reviewer authority coverage** | Items routed to the right person authorized to certify. |
| **Overdue review ratio** | Items lacking decisions before the due date. |
| **Remediation aging** | Time actions sit unresolved after reviewers select Revoke/Modify. |
| **Repeated Keep without evidence** | High-risk access certified Keep without justification or by under-authorized reviewers. |
| **Campaign scope coverage** | Percentage of planned entitlements included in the campaign. |
| **Expired exceptions reviewed** | Due exceptions reviewed/revoked properly rather than silently extended. |

A `KEEP` must bind to the **exact entitlement, tenant, role, and snapshot version**. If a role changes mid-campaign, reviews on the old snapshot must be revalidated before certifying access valid.

## 14. Service Account and Workload Identity Metrics

Non-human accounts do not follow a single HRIS employee status. Thus, measure not merely linked `employeeId`, but `serviceId`, `workloadId`, owners, and environments.

| Metric | Definition | Risk to Detect |
|---|---|---|
| **Workload identity owner coverage** | Workloads/service accounts with valid, active owners / total workload accounts | Unaccountable robots. |
| **Service identity purpose coverage** | Workloads with clear service records, purpose, and scope / total workload identities | Unexplainable privileges. |
| **Overprivileged workload rate** | Workloads holding access beyond approved policy/least privilege / evaluated workloads | Service principals given unnecessary admin rights. |
| **Long-lived credential exposure** | Long-lived credentials failing rotation/expiry policies / credentials in scope | Static keys lasting too long or lacking owners. |
| **Credential revocation verification** | Revoked credentials with proof of invalidation / credentials needing revocation | Deleting a record is insufficient if target keys still work. |
| **Retired workload access drift** | Retired workloads whose accounts/grants/credentials remain active | Service lifecycle ended yet permissions linger. |
| **Former-owner workload review completion** | Workloads tied to Leaver owners that received new owners and permission/credential reviews / workloads needing handling | Do not kill live services, yet do not ignore risk. |

Measure credentials by **identifier, status, and evidence**; never push raw secrets, private keys, API keys, or bearer tokens into metric/log pipelines.

## 15. IdP, SSO, SCIM, and Policy Enforcement Metrics

This group measures **health of enforcement mechanisms**, not overall IAM security automatically.

| Component | Useful Metrics | Meaning and Limitations |
|---|---|---|
| **IdP** | Account disable verification, security hold propagation latency | Locking the IdP does not prove local app accounts are locked. |
| **SSO** | Auth successes/failures, MFA coverage by risk tier, session invalidation evidence | Successful login does not mean resource authorization; app tokens may persist. |
| **SCIM** | Provisioning failure rate, retry age, target readback mismatch | Separate accepted, applied, and verified. |
| **IGA / provisioning orchestration** | Action backlog, stuck workflows, duplicate-event rate | Catch lost events or orchestration bugs. |
| **RBAC role service** | Assignment drift, role mapping change impact, owner coverage | Bad role mappings can expand access for many people. |
| **ABAC / PDP-PEP** | Policy decision error rate, enforcement coverage, unexpected Permit/Deny anomalies | PDP returning Deny is insufficient if the API PEP still permits actions. |
| **PAM / JIT** | Privileged elevation duration, active-after-expiry, session audit coverage | Track actual special privileges and lifetimes. |

`HTTP 2xx` or `SCIM success` rates help operations, yet critical control paths—especially Leaver and privilege revocation—require **end-to-end confirmation** metrics.

### Separating Availability from Security Outcomes

An SSO endpoint can have high uptime while policy authorizes the wrong tenant; conversely, a system may proactively deny grants when source attributes are missing, which is **not a security failure**. Separate SLI layers and explicitly define decision correctness.

## 16. Audit, Evidence, and Reconciliation Metrics

To trust dashboards, measure the **quality of the data powering dashboards**.

| Metric | Suggested Measurement | Meaning |
|---|---|---|
| **Audit source coverage** | In-scope sources/targets with tested audit pipelines / total required sources/targets | Prevent blind spots. |
| **Required event completeness** | Events with full types/fields/correlation / expected business events from independent sources | Needs independent references to catch events that never arrived. |
| **Target evidence coverage** | Readback-requiring actions with valid evidence / total readback-requiring actions | Measures ability to verify state, beyond connector outcomes. |
| **Audit correlation completeness** | JML flows having source event, decision, action, and target evidence / flows in cohort | End-to-end traceability. |
| **Audit delivery freshness** | Producer → central ledger lag, segmented by source | Detect choked collectors/queues. |
| **Inventory reconciliation freshness** | Time since last observation for each target | Avoid trusting stale snapshots. |
| **Unresolved drift aging** | Age of unresolved findings, stratified by risk tier | Prioritize actual residual access. |
| **Audit integrity exceptions** | Integrity breaches, lost collector heartbeats, unauthorized accesses | Measures trustworthiness of evidence. |

### You Cannot Use Missing Logs to Prove Logs Are Complete

If a collector stops, the audit store might ingest zero new records and still report **100% of stored records valid**. Detect missing data via heartbeats, sequence gaps, expected counts from independent business sources, snapshot reconciliation, or active target checks.

For evidence-mandatory metrics, publish three states: **confirmed**, **not confirmed**, and **unknown/data unavailable**. Never merge unknown into success; if computing a success rate, state explicitly whether unknown sits in the denominator or in a separate data-quality breakdown—never hide it.

## 17. Designing Risk-Tiered SLIs, SLOs, and Alerts

Setting thresholds is not step one. First establish a **baseline**, understand timing distributions and risk levels, then align with owners on realistic targets.

A workflow:

1. Choose a control target, e.g., in-scope Leaver employees.
2. Define a specific **SLI**: percentage of Leavers with all mandatory access read back as revoked within policy window.
3. Stratify by risk tier, target, and relationship type; do not mix privileged access with routine access if thresholds differ.
4. Measure baseline from trustworthy data; disclose targets lacking inventory.
5. Define **SLOs** and alert thresholds approved by Security/Business owners.
6. Define **who handles alerts**, escalation paths, and post-remediation closure criteria.
7. Re-evaluate targets whenever account scope or data sources change.

### Why Use Percentiles?

A batch with 99 actions finishing in 1 minute and 1 action taking 3 hours has an **average near 2.8 minutes**. The average looks good, yet one privileged account may linger for hours. Therefore, track:

- **P50:** typical duration, tracking general trends;
- **P90/P95/P99:** distribution tail, evaluating slow cases;
- **Max / oldest pending:** extreme cases and open items;
- **Count overdue:** items exceeding approved thresholds;
- **Coverage / unknown:** items lacking enough data to compute.

Percentiles calculated only over **completed** actions look artificially rosy if many actions remain pending. Always display **completed count, pending count, and overdue count** alongside latency distributions.

### Alerts Must Not Rely Solely on Aggregate Rates

For example, 99.9% of actions completed, yet one Leaver's cloud admin privilege remains unrevoked. Depending on policy, **a single critical case** warrants immediate alerting. Use rules keyed to risk tiers and high-impact targets rather than waiting for aggregate percentages to breach thresholds.

## 18. Designing Dashboards for Each User Group

A useful dashboard supports **drilling down from overall posture to each evidenced account/grant/action**:

| User | Should See | Next Action |
|---|---|---|
| **Program owner** | Coverage, JML outcomes, drift trends, review remediation, exceptions | Prioritize investments and controls. |
| **IAM operations** | Pending/failed actions, connector backlogs, event lag, oldest unresolved | Retry, troubleshoot, contact target owners. |
| **Security / risk** | Unrevoked privileged access, SoD, orphans, expired credentials, blind spots | Prioritize risk reduction and investigation. |
| **Application / data owners** | Unjustified entitlements, review items, target reconciliation | Confirm access scope and decide remediation. |
| **Internal audit** | Coverage per scope, policy/version, evidence completeness, exceptions, JML timelines | Inspect evidence and conclusion limits. |

~~~mermaid
flowchart TD
    A["Program Dashboard<br/>Coverage - Correctness - Timeliness - Assurance"] --> B["By identity type / risk tier"]
    B --> C["By target system / tenant"]
    C --> D["By Joiner / Mover / Leaver cohort"]
    D --> E["List of identities / accounts / grants / actions"]
    E --> F["Evidence: sourceEventId - policy - actionId - targetReadback"]
    F --> G["Owner / ticket / SLA / remediation"]
~~~

### Never Hide Uncovered Data

Dashboards should feature a dedicated section: **systems in scope**, **systems discovered**, **systems integrated**, **systems with target readback**, and **systems unavailable**. If CRM is fully integrated while local ERP lacks an API, do not roll ERP into "zero errors"—mark it **unmeasured** or use accepted manual evidence.

Avoid exposing PII or secrets on broadly viewable charts. Only authorized users should access detailed identity/account lists and evidence contents.

## 19. Designing the Measurement Pipeline and Data Quality

~~~mermaid
flowchart LR
    HR["Lifecycle sources<br/>HRIS / VMS / Service catalog"] --> EV["Event ledger<br/>ID + version + effectiveAt"]
    EV --> MODEL["Normalized data<br/>Identity / account / entitlement"]
    TARGET["IdP / SCIM / SaaS / Cloud / PAM"] --> OBS["Target observations<br/>ObservedAt + evidence"]
    OBS --> MODEL
    POLICY["Role / policy / approval / review"] --> MODEL
    MODEL --> QA["Quality checks<br/>Coverage + timeliness + keys"]
    QA --> MART["Metric mart<br/>Versioned definitions"]
    MART --> DASH["Dashboard + SLO alerts"]
    MART --> AUDIT["Audit / trace<br/>Drill-down to action"]
~~~

**Correlation keys** must stay consistent:

- `sourceSystem + sourceRecordId` for business relationships;
- stable `identityId` or `workloadId` for identities;
- `targetSystemId + tenantId + nativeAccountId` for target accounts;
- `grantId` or provenance-backed entitlement reference for permissions;
- `sourceEventId`, `correlationId`, `actionId`, and `evidenceId` for execution paths.

### Mandatory Data Tests

1. **Uniqueness:** each event/action has a proper ID; retries are not counted as new business events.
2. **Referential integrity:** actions must reference defined identities/accounts and targets; missing fields route to error queues.
3. **Temporal consistency:** timestamps carry offsets; check clock skew and future-effective events.
4. **Authority validation:** employment status comes from authoritative sources; security holds are not overwritten by HRIS.
5. **Scope completeness:** verify required targets/tenants and inventory scan status.
6. **Freshness:** snapshot and event pipeline ages sit within thresholds or are flagged stale.
7. **State semantics:** `REQUESTED`, `ACKNOWLEDGED`, `CONFIRMED`, and `FAILED` are never conflated.
8. **Denominator reconciliation:** cross-check raw Leaver counts from HRIS/VMS against events received by the metric mart.
9. **Late-arriving updates:** events or readbacks arriving after reporting windows must support versioned backfills/restatements.
10. **Privacy / security:** metric pipelines never copy passwords, secrets, tokens, or unnecessary full PII.

## 20. Sample Data and Metric Queries

Suppose the metric warehouse has logical tables:

- `lifecycle_events`: `event_id, source_system, subject_relation_id, event_type, effective_at, published_at`;
- `required_revocation_actions`: `action_id, event_id, target_system_id, account_id, required_at`;
- `action_status`: `action_id, latest_state, target_verified_at`.

To compute the **confirmed Leaver revocation action rate** by effective-date cohort, an illustrative query is:

~~~sql
-- Illustrative SQL; table structure and dialect depend on platform.
WITH cohort AS (
    SELECT DISTINCT event_id
    FROM lifecycle_events
    WHERE event_type IN ('EMPLOYMENT_TERMINATED', 'CONTRACT_TERMINATED')
      AND effective_at >= TIMESTAMP '2026-11-01 00:00:00'
      AND effective_at <  TIMESTAMP '2026-12-01 00:00:00'
),
required AS (
    SELECT a.action_id, a.event_id
    FROM required_revocation_actions a
    JOIN cohort c ON c.event_id = a.event_id
)
SELECT
    COUNT(*) AS required_actions,
    SUM(CASE WHEN s.latest_state = 'CONFIRMED'
                   AND s.target_verified_at IS NOT NULL
             THEN 1 ELSE 0 END) AS confirmed_actions,
    100.0 * SUM(CASE WHEN s.latest_state = 'CONFIRMED'
                          AND s.target_verified_at IS NOT NULL
                     THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)
        AS confirmed_action_pct
FROM required r
LEFT JOIN action_status s ON s.action_id = r.action_id;
~~~

**Critical limitation:** this query counts only `required_revocation_actions` that were generated. If a Leaver failed to generate actions due to a pipeline bug, missing actions do not exist in the table and percentages become inflated. To evaluate **Leaver-level completion**, start from the **source cohort** and verify every required target/account/credential has an action planned. You cannot fix this blind spot merely by running `COUNT(*)` on the action table.

### Pseudocode for Counting True Leaver Completion

~~~text
for each effectiveLeaver in authoritativeSourceCohort:
    requiredTargets = resolveRequiredAccountsAndCredentials(
        effectiveLeaver,
        accountScopeVersion
    )

    if requiredTargets.isUnknownOrIncomplete:
        mark(effectiveLeaver, DATA_QUALITY_EXCEPTION)
        continue

    observations = loadTargetEvidence(requiredTargets)
    if allRequiredRevocationsConfirmed(observations):
        mark(effectiveLeaver, CONFIRMED)
        record(latency = latestVerifiedAt(observations)
                         - effectiveLeaver.effectiveAt)
    else:
        mark(effectiveLeaver, NOT_CONFIRMED)
        recordPendingOrOverdueTargets()
~~~

In practice, handle Leavers with **zero in-scope accounts**, pre-effective timestamps, other active relationships, and valid exceptions. Never assume a multi-relationship person loses all access just because one contract ends; metrics must follow **defined desired state and account scope**.

## 21. Governing Metric Definition Changes

A metric can rise or fall simply because **the formula changed**, not because IAM actually improved or degraded.

For example, before October only the IdP and two SaaS apps were measured; in November local ERP and three cloud projects were added. On-time deprovisioning dropped from 99% to 93%. That likely reflects **better coverage uncovering previously invisible risk**. Reports must disclose account scope versions, added systems, and denominator impact.

Metric governance mirrors policy governance:

1. Maintain `metricId` and version.
2. Owners approve changes to formulas/denominators and state definitions.
3. Log change history, impact scope, and effective start dates.
4. Mark breaks in time series; backfill data if feasible and sensible.
5. Never place two numbers with differing definitions side by side without annotations.
6. Restrict access to dashboards and underlying data by accountability role.

### Gaming Behaviors That Beautify KPIs While Raising Risk

- Measuring only well-integrated systems while excluding failing legacy apps from the denominator.
- Counting "success" when actions enter a queue rather than when targets confirm.
- Marking overdue exceptions "resolved" without controls.
- Counting Leavers by processed accounts while ignoring people with uninventoried accounts.
- Reporting latency only for successful actions while hiding stuck actions.
- Averaging privileged access with routine access to wash out high-risk signals.
- Stripping entitlements indiscriminately to hit KPIs while breaking valid access from other roles.

Therefore, pair each KPI with a **guardrail metric**. For instance, improving Joiner readiness must pair with reducing over-provisioning; improving revoke success must pair with checks against revoking still-valid permissions.

## 22. Synthesis Scenario: Building an Enterprise JML Dashboard

Suppose an organization has:

- HRIS managing employees, VMS managing contractors;
- IdP supporting SSO and managing baseline groups;
- two SCIM-enabled SaaS apps, one local ERP, and cloud IAM;
- a service catalog managing workloads and owners;
- a role catalog with RBAC/ABAC, approval service, and access review tool.

In a monthly cohort:

| Fact | Value |
|---|---:|
| Effective Joiners | 200 |
| Joiners with full baseline on time | 190 |
| Movers changing permissions | 80 |
| Invalidated old Mover grants requiring removal | 160 grants |
| Old grants confirmed revoked | 152 |
| Effective Leavers | 50 |
| Leavers confirmed complete across all mandatory actions | 48 |
| Mandatory Leaver revocation actions | 150 |
| Leaver actions confirmed | 147 |
| Review items requiring decision | 120 |
| Review items with valid decisions | 114 |
| Mandatory remediation actions from review | 30 |
| Remediations confirmed at target | 24 |

### Computing Key Ratios

| Metric | Formula | Result |
|---|---|---:|
| Joiner baseline readiness | `190 / 200` | **95%** |
| Mover grant revoke confirmation | `152 / 160` | **95%** |
| Leaver identity-level completion | `48 / 50` | **96%** |
| Leaver target-action confirmation | `147 / 150` | **98%** |
| Review decision completion | `114 / 120` | **95%** |
| Review remediation confirmation | `24 / 30` | **80%** |

Results must be read alongside **denominators and coverage**. If local ERP lacks reliable target readback, those percentages must disclose limitations or lower confidence levels. If the 8 remaining post-Mover grants sit in sensitive production systems, "95%" is insufficient for prioritization; drill down into the per-account/grant risk list.

### Three Follow-Up Questions Dashboards Must Answer

1. **Who is exposed?** Which two incomplete Leavers are affected, in which systems/tenants, holding what rights, for how long, and which owners handle remediation?
2. **Where did failures happen?** Were events received late, did policies fail to emit actions, did connectors fail, or did targets return ACK while keeping entitlements?
3. **How trustworthy are the numbers?** How many targets have full inventory, how many actions have readback, and how many timestamps are missing/stale?

A metric **that cannot drill down to actionable objects and evidence** is generally not useful enough for IAM operations.

## 23. Roadmap for Deploying a Metric Program

| Phase | Activities | Deliverables |
|---|---|---|
| **1. Select objectives** | Align on 5–10 key control questions on JML, permissions, risk | Objective tree and prioritized metric list. |
| **2. Define scope** | List identities/accounts/targets/tenants, risk tiers, authoritative sources | Approved scope matrix. |
| **3. Specify metrics** | Write formulas, denominators, timestamps, owners, missing-data handling | Versioned metric catalog. |
| **4. Normalize data** | Event IDs, native account keys, grant provenance, target evidence, policy refs | Data contracts and mappings. |
| **5. Establish reconciliation** | Capture actual permission snapshots, detect drift, check source completeness | Reconciliation and quality checks. |
| **6. Build pilot dashboard** | Display metrics by risk tier, target, and cohort; drill down to actions | Baseline report; unlabeled as SLO until approved. |
| **7. Test failure cases** | Leaver connector timeouts, duplicate events, local accounts, unexpired tokens | Test results, gaps, and remediation plans. |
| **8. Approve SLOs / alerts** | Program owners and Security agree on thresholds, on-call, escalation | Breach handling runbooks. |
| **9. Operate / tune** | Monitor coverage, latency, KPI quality, and account scope changes | Periodic dashboards and version history. |

### Minimal Starter Metric Set

When resources are constrained, prioritize a **small, trustworthy set**:

1. **Account / target inventory coverage** — know which parts of the estate are visible.
2. **Joiner baseline readiness** — right person, right time.
3. **Mover obsolete-access confirmed revocation** — old rights removed and verified.
4. **Leaver identity-level verified completion + latency + overdue count** — actual revocation results.
5. **Privileged / orphan / unowned access count** — immediate actionable risk.
6. **Review remediation confirmation** — revocation decisions turned into reality at targets.
7. **Audit evidence and reconciliation coverage** — whether the numbers above can be trusted.

This list is a starting point; it does not replace organization-specific metrics for contracts, SoD, service accounts, and risk policies.

## 24. Common Metric Design Mistakes

1. **Failing to specify measurement units:** reporting identity-level rates as action or account rates.
2. **Using successful processing queues as denominators:** missed events and undiscovered accounts disappear.
3. **Equating `sentAt` with `verifiedAt`:** turning "command dispatched" into "access revoked."
4. **Measuring only succeeded cases:** long-stuck pending actions are dropped from latency.
5. **Measuring averages without checking distribution tails:** one production privilege lingering for hours gets masked.
6. **Aggregating all risk tiers:** reporting strong company-wide numbers while critical privileged access fails.
7. **Measuring speed without accuracy:** provisioning everything quickly while over-granting privileges.
8. **Assuming accounts with emails have owners:** overlooks orphan accounts and non-human identities.
9. **Not separating grants from effective permissions:** roles removed while direct grants remain, or vice versa.
10. **Using review completion instead of remediation:** reviewers clicked Revoke yet the application has not removed access.
11. **Not monitoring missing data:** stopped collectors still render "100% events valid."
12. **Changing definitions without versioning:** KPI trends shift due to denominator edits rather than system improvements.
13. **Not restricting metric data access:** dashboards leak sensitive identities or behaviors unnecessarily.
14. **Lacking owners and actions on threshold breaches:** red reports linger with no accountable party.
15. **Gaming KPIs by dropping hard systems:** measurements improve while ungoverned access expands.

## 25. Practical Exercise: Designing an IAM Metric Catalog and Dashboard

An enterprise has HRIS, VMS, IdP/SSO, three SaaS apps, local ERP, production cloud, and CI/CD service accounts. Some apps support SCIM; one supports manual actions only. Leadership wants to measure **JML automation quality and residual access reduction**, while Security needs clear visibility into privileged access and connector failures.

Perform the following:

1. **Write a metric catalog** of at least eight metrics covering Joiner, Mover, Leaver, inventory/orphans, privileged access, reviews, and auditing. For each metric, specify `metricId`, unit, denominator, numerator, sources, timestamps, owner, segmentation, and unknown handling.
2. **Distinguish identity-level vs. action-level Leaver completion.** Given 50 Leavers, 150 actions, 147 confirmed yet 2 Leavers still have pending actions, compute both rates and explain why they differ.
3. **Design JML latencies** using `effectiveAt`, `receivedAt`, `sentAt`, `verifiedAt`; explain events arriving before effective time or readbacks arriving late.
4. **Write a YAML metric contract** for `iam.mover.obsolete_access_revocation` covering permission scope, role/policy sources, and target readback.
5. **Propose a three-tier dashboard:** program-wide → by target/risk → by identity/action/evidence.
6. **Handle legacy systems without readback APIs:** specify what can be measured, accepted manual evidence, and which metrics must be flagged unverified.
7. **Design guardrails** for Joiner readiness to prevent over-provisioning, and for Leaver speed to prevent marking success on ACK alone.
8. **List eight data tests:** duplicate event, missing source ID, cross-tenant account, future effective date, connector retry, direct grant, target lacking readback, collector downtime.
9. **Select two proposed SLOs**, with risk rationale, baseline method, approval process, and on-call breach response; do not treat sample thresholds as universal standards.
10. **Describe metric versioning** when the enterprise adds a SaaS app and local ERP into account scope.

### Acceptance Criteria

A metric design is considered clear enough for deployment when:

- **Every metric answers a control question**, with consistent owner, denominator, unit, cohort, and scope.
- **Authoritative source data** is distinguished from desired state and actual target permissions.
- **Joiner–Mover–Leaver** uses appropriate timestamps, account scope, and confirmation evidence.
- **Accounts, grants, roles, entitlements, and identities** are never conflated in counts.
- **Missing events, duplicates, unintegrated systems, and pending actions** are never silently excluded from reports.
- **Speed metrics** pair with correctness, least-privilege, and SoD checks.
- **Privileges, workloads, reviews, credentials, and audit evidence** have corresponding risk indicators.
- **SLOs/alerts** are grounded in baselines and risk stratification, with owners and response runbooks.
- **Dashboards drill down** to events, policies/versions, actions, and target evidence while protecting sensitive data.
- **Definition and scope versions** are governed so trend comparisons remain meaningful.

**Defining metrics means designing how to prove the IAM program is doing the right thing, at the right time, within the right scope.** When source data, actual permissions, effective timestamps, revocation evidence, and denominators are tightly governed, numbers serve not merely for reporting—they surface residual access, fix JML gaps, and prioritize IAM improvements based on real risk.
