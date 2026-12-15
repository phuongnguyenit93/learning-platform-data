# Monitoring Segregation of Duties Violations in IAM: Detecting, Remediating, and Verifying Duty Conflicts

**Monitoring Segregation of Duties (SoD) violations** is the continuous process of **collecting signals, evaluating segregation-of-duties rules, identifying conflicts or policy-violating behavior, investigating root causes, applying remediation, and verifying that risk is eliminated or accepted under control**. SoD prevents a single principal from holding or executing an entire sensitive operational chain that requires independent parties.

For example, an employee may be permitted to **create vendors** in an ERP system or **execute payments** in online banking, yet letting one person do both creates an SoD conflict. Another case: An held role `payment-maker` before moving to `payment-checker`, yet kept the old role in a second application; or An created a transaction in an old session and tried approving it after changing roles. SoD monitoring must observe both **granted permissions** and **actual actions**, rather than merely comparing role names in one IdP.

This lesson belongs to the **Segregation of duties** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, covering **Joiner–Mover–Leaver (JML)** identity lifecycle management: verification, account creation, access provisioning, review, and revocation on role shifts. Content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

The goal is not merely listing SoD rules, but designing a **closed-loop monitoring cycle**: knowing what violates policy, which data detects it, how confident findings are, who owns remediation, how to remediate without breaking valid work, and verifying dangerous access/behavior no longer occurs.

After this lesson, you will be able to:
- Distinguish assignment conflicts (*Static SoD*), activation conflicts (*Dynamic SoD*), and transaction-level conflicts.
- Build a catalog of rules and monitoring signals with owners, versions, scopes, priorities, and expiries.
- Detect conflicts across roles, groups, applications, sessions, resources, and machine accounts.
- Organize the *detect → triage → contain → remediate → verify → close* workflow.
- Connect SoD with Joiner–Mover–Leaver, IdP/SSO/SCIM, PAM/JIT, RBAC/ABAC, and audits.
- Design KPIs, test matrices, and controlled exception management.

## 1. What Is an SoD Violation and What Is It Not?

**SoD** (*Segregation of Duties*, also called *Separation of Duties*) divides risky duties so no single person can execute all steps requiring independent checks. However, the phrase **"SoD violation"** is used at several distinct levels:

| Level | What Is Detected | Example | Meaning |
| --- | --- | --- | --- |
| **Potential permission conflict** | A principal holds **capability** to execute two forbidden combined duties | Holds both payment creation and approval | Design/provisioning risk; does not prove abuse occurred |
| **Activation conflict** | Two roles/permissions barred from same session/context are active | Maker and Checker active in the same session | Breaches Dynamic SoD constraint |
| **Blocked attempt** | Principal attempted an SoD-violating operation yet PEP denied it | An tried to approve her own invoice; API returned Deny | Important signal; distinguish testing, user error, and abuse |
| **Actual violation** | Transaction executed against policy | An created and approved the same invoice and it committed | Control incident needing remediation/investigation |
| **Approval procedure breach** | Technically valid access/action skipped mandatory oversight | Production change was self-approved | Compliance/workflow and control risk |
| **Ambiguous discrepancy** | Missing data, unclear mappings, or incomplete logs | Real actor unknown behind shared account | Insufficient basis to conclude; investigate |

**Do not label every potential conflict as fraud.** Granting two risky permissions simultaneously may stem from provisioning bugs, role hierarchies, or sync lag. Conversely, **zero role conflicts in IAM lists does not prove zero action violations**, because access may come directly in SaaS, via API keys, machine accounts, or execution paths bypassing IAM.

### 1.1. Prevention and Detection Are Distinct Layers

- **Preventive control:** stops assignments, activations, or operations when conflicts appear. E.g., IAM denies assigning `payment-checker` while the subject holds `payment-maker` and policy forbids the pair.
- **Detective control:** monitors access, sessions, and events to uncover existing conflicts or unblocked actions.
- **Corrective control:** revokes access, fixes configurations, handles transactions, and addresses root causes post-detection.
- **Compensating control:** mitigates approved exceptions via independent oversight, dual approval, or action/duration bounds.

A **red dashboard** cannot block an out-of-policy payment. Monitoring must connect to **PEPs/APIs, target permissions, operations teams, and remediation workflows** to lower risk.

## 2. Three SoD Layers Requiring Monitoring

### 2.1. Static Separation of Duties (SSD)

**SSD** enforces constraints at **role/permission assignment time**. If policy forbids a user from holding both `payment-maker` and `payment-checker`, IAM must check pre-grant and monitor post-grant across targets.

```text
User: iam-user-1042
Role 1: payment-maker
Role 2: payment-checker

Rule: NOT (assigned(payment-maker) AND assigned(payment-checker))

Finding: STATIC_SOD_CONFLICT
```

In practice, distinguish **direct role assignments**, **nested groups**, and **permissions inherited via role hierarchies**. Someone may not show `payment-checker` by name in IAM yet still receive equivalent permissions inside the application.

### 2.2. Dynamic Separation of Duties (DSD)

**DSD** restricts **activating conflicting roles in the same session/context**, even when policy lets one person hold both roles for duties at different times.

```text
Assigned roles: {support-operator, emergency-approver}
Session activated roles: {support-operator, emergency-approver}

Policy: must not concurrently activate these two roles
Finding: DYNAMIC_SOD_ACTIVATION_CONFLICT
```

**"Same session" depends on system design.** An app relying solely on JWT role claims may lack the concept of activated roles found in session-based RBAC. Design matching controls in PDP/PEP or JIT rather than assuming a DSD label enforces itself.

### 2.3. Object-Level / Transaction-Level SoD

Someone who created an invoice must not approve **that same invoice**, even after switching roles or sessions.

```text
payment.id         = payment-782
payment.createdBy  = iam-user-1042
approval.actor     = iam-user-1042

Rule: approval.actor != payment.createdBy

If API allows approval to succeed:
Finding: TRANSACTION_SOD_VIOLATION
```

This check requires **transaction source-of-truth data**, not IAM roles alone. Account for delegations, on-behalf-of, app-only APIs, batch jobs, and cases where creator/approver store different account IDs belonging to one identity.

### 2.4. Comparison Table

| Criterion | SSD | DSD | Transaction SoD |
| --- | --- | --- | --- |
| Target | User–role/permission assignment | Role activation or in-session capabilities | Action sequence on business objects |
| Timing | Pre-grant and post-grant reconciliation | Session creation/activation/use | Action execution and business log inspection |
| Mandatory data | UA/PA, groups, hierarchy, direct grants | Session/activation/JIT grants | Creator, approver, object ID, history |
| Blocking point | IAM/IGA provisioning and target policies | PAM/PEP/session policy | Backend API/PDP/transaction service |
| Limitation | Misses same-transaction behaviors across roles | Misses cross-session self-approval if session-only | Can miss unused conflicting privileges |
| What to monitor | Access drift and role stacking | Out-of-policy concurrent active access | Actual workflow-violating actions |

**A complete SoD program usually requires all three perspectives**, as each catches different problems.

## 3. Risk Models and the SoD Rule Catalog

Do not rely on an informal list of "two risky-looking roles." Organizations need an **SoD risk catalog** linking business goals, concrete actions, data sources, owners, and policies.

| Rule ID | Conflicting Action Group | Scope | Sample Severity | Control |
| --- | --- | --- | --- | --- |
| `SOD-PAY-01` | Create and approve same payment | Same transaction | High | Object-level Deny |
| `SOD-VEND-02` | Create vendor and execute payouts to that vendor | Per vendor/payment | Critical | Cross-app and business process |
| `SOD-IAM-03` | Request/grant access and self-approve own request | Same access request | High | Independent approval |
| `SOD-AUD-04` | Make security changes and edit/delete related audits | Audit system | Critical | Role separation and immutable audit |
| `SOD-DEP-05` | Approve production change and self-deploy when barred | Change/deployment | High | Dual control/PAM |
| `SOD-HR-06` | Create/edit HR records and self-approve that change | Person/change | High | HR workflow SoD |

**Names, severities, and policies are examples only.** Organizations must set them by environment, control obligations, and loss/tampering potential.

### 3.1. What Information Should Each Rule Carry?

- **Rule ID, name, version, owner**, and control objective.
- **Action/permission semantics** per system, avoiding role-name-only checks.
- **Conflict scope:** same user, session, transaction, vendor, tenant, or enterprise-wide.
- **Triggers:** access requests, activations, transactions, periodic syncs, or HR events.
- **Data sources:** identities, accounts, roles, grant provenance, transaction events.
- **Acceptable data freshness** and missing-data handling.
- **Outcome:** Deny, alert, investigation case, or policy exception.
- **Triage/remediation owner**, SLA, and priority.
- **Exception policy:** permitted or not; if permitted, who approves and under what conditions.
- **Audit evidence** and test cases.
- **EffectiveFrom/EffectiveUntil** of the policy to analyze historical violations accurately.

**Illustrative** configuration example, not specific OPA/Cedar/XACML syntax:

```yaml
ruleId: SOD-PAY-01
name: Prevent self approval of payment
version: 6
ownerTeam: finance-controls
appliesTo:
  action: payment.approve
  resourceType: payment
  environment: production
conflict:
  type: TRANSACTION_SOD
  expression: approver.identityId == payment.createdByIdentityId
decisionIfMatched: DENY
monitoring:
  onAuthorizationDecision: true
  onPaymentApprovedEvent: true
  lookbackDays: 30
dataRequirements:
  - trustedIdentityMapping
  - paymentCreator
  - approvalActor
  - actionOutcome
severity: HIGH
exceptions:
  allowed: false
```

The `expression` merely conveys intent. **Never trust client-populated creator or approver fields.** Transaction systems must record trusted actors and query authoritative data sources. `exceptions.allowed: false` holds value only when workflows/PEPs enforce it.

## 4. Input Data for SoD Monitoring

IAM SoD monitoring correlates multiple data layers:

| Source | Relevant Signals | Watch Out For |
| --- | --- | --- |
| **HRIS/contractor registry** | `identityId`, status, department, manager, `effectiveAt` | Authoritative JML source; late-arriving events |
| **IAM/IGA** | Business roles, entitlement catalog, access requests, approvals, reviews | Desired state may differ from target reality |
| **IdP/directory** | Users, groups, nested memberships, account disable, SSO context | Groups do not always equal application roles |
| **SCIM/API connectors** | Target users/groups/roles, direct grants | Full-read capability and sync lag |
| **PAM/PIM** | Privileged eligibility, JIT activations, sessions, command logs | Eligible ≠ active; sessions outlive revokes |
| **Business applications** | Creator, modifier, checker, approver, transaction outcomes | Must link to the same business object |
| **Databases/APIs/cloud** | Permissions, actions, resources, account IDs | Alternate-path bypasses |
| **Policy engines/PEPs** | Permits, Denies, policy versions, obligations | Denies do not prove violations succeeded |
| **Audit/SIEM** | Auth events, action outcomes, traces/correlations | Logs can drop, lag, duplicate, or lack fields |
| **Task/change systems** | Tickets, change owners, approvals, validity | Tickets alone do not create valid access |

### 4.1. Trusted Identity Mapping

**One person can hold multiple accounts:** regular account, admin account, SaaS account, database login, SSH principal, or acting workload. Comparing usernames instead of identity IDs misses cases where someone creates with Account A and approves with Account B.

Maintain:
- **Stable** identity keys from authoritative sources.
- Sourced, versioned, time-bounded account–identity mappings.
- Verified delegation relationships.
- Workload principals plus **human initiators** when user requests trigger machine actions.
- **UNKNOWN/MAPPING_AMBIGUOUS** flags when evidence is insufficient.

**Never merge two identities solely by email or name collisions**; equally, never assume two distinct logins guarantee two independent individuals.

### 4.2. Data Can Be Stale or Incomplete

Reading one SCIM page may miss remaining users/groups; an app may not export direct permissions; old JWTs retain removed roles. Record per source:
- `collectedAt`, `sourceEventAt`, `ingestedAt`.
- Pages/tenants read and completeness status.
- Account-mapping confidence.
- Policy and permission-mapping versions.
- Target permission status: `PRESENT`, `ABSENT`, or `UNKNOWN`.

**UNKNOWN must never be interpreted as "no conflict."** Conversely, missing data alone cannot prove intentional wrongdoing.

## 5. Multi-Layer SoD Monitoring Architecture

```mermaid
flowchart TD
    HR[HRIS / JML events] --> COL[Identity & entitlement collection]
    IAM[IAM / access requests / approvals] --> COL
    IDP[IdP / groups / SSO] --> COL
    APP[SCIM / SaaS / direct grants] --> COL
    PAM[PAM / JIT / sessions] --> COL
    TX[Business transaction events] --> EVT[Event ingestion]
    PEP[API / PDP-PEP decisions] --> EVT
    COL --> NORM[Normalize IDs, roles, permissions, scope]
    EVT --> NORM
    RULES[SoD rule catalog, version, owners] --> DET[SoD detection engine]
    NORM --> DET
    DET --> CL{Conflict or violation?}
    CL -- No --> BASE[Metrics / baseline]
    CL -- Yes --> CASE[Case / alert / evidence]
    CASE --> TRI[Triaging + severity + root cause]
    TRI --> RESP[Contain, revoke, fix, exception]
    RESP --> IAM
    RESP --> PEP
    RESP --> VER[Readback & effective access verification]
    VER --> CLOSE[Close or reopen finding]
    CASE --> AUD[Immutable audit references]
    VER --> AUD
```

Monitoring can run **near real-time** via events and **periodically** via snapshots. The two complement each other:

- Events quickly spot emerging conflicts.
- Snapshots catch pre-existing rights, dropped events, role hierarchy changes, and out-of-band grants.
- Transaction logs expose executed SoD-violating action chains.
- PDP/PEPs block requests in real time; monitoring tracks coverage and unblocked paths.

**No central detector guarantees safety if applications retain APIs or accounts bypassing PEPs.** Enforce resource controls and coverage tests.

## 6. Monitoring SSD Violations at Grant Time

A standard provisioning flow can include:

1. User or HR event proposes a new assignment.
2. IAM resolves **all existing rights**, including direct, inherited, and target grants.
3. The detector evaluates SoD pairs/sets under the active rule version.
4. If barred, the workflow **denies or routes a policy-compliant exception**.
5. If granted, the connector syncs and **reads back** from the target.
6. Monitoring reconciles post-grant snapshots to catch drift or manual grants.

Example:

```text
Assigned/derived permissions of An:
  payment.create     <- role payment-maker
  payment.approve    <- direct application grant

SoD rule:
  forbid coexistence(payment.create, payment.approve)

Detection:
  STATIC_SOD_CONFLICT
  Sources: IAM role + target direct grant
```

Checking only `payment-maker` and `payment-checker` inside IAM **misses the direct application grant**. Rules should map business roles to each app's **effective capabilities**.

### 6.1. SSD Check Pseudocode

```text
detectStaticSoD(subjectIdentityId, asOf):
    lifecycle = readTrustedLifecycle(subjectIdentityId, asOf)
    grants = collectAllGrantsForIdentity(subjectIdentityId, asOf)

    if grants.incomplete or grants.mappingAmbiguous:
        createFinding("INSUFFICIENT_ACCESS_EVIDENCE")
        return UNKNOWN

    capabilities = expandRoleHierarchyAndGroupMemberships(grants)
    capabilities = mapTargetEntitlementsToActions(capabilities)

    for each rule in activeStaticSoDRules(asOf):
        matched = evaluateConflict(
            rule,
            subjectIdentityId,
            capabilities,
            resourceScopes = capabilities.scopes
        )
        if matched:
            upsertFindingWithStableKey(
                subjectIdentityId, rule.id, rule.version,
                matched.grants, matched.scopes, asOf
            )

    return findings
```

This is **pseudocode**, not a production algorithm. Permissions must normalize to exact scopes; e.g., `payment.create` in tenant A and `payment.approve` in tenant B may or may not conflict depending on business rules.

### 6.2. SoD Must Care About Scope

Two conflictingly named roles are not always a violation. Policy may forbid within **the same legal entity**, **same bank account**, **same project**, or **group-wide**. Unscoped detectors create massive false positives or miss conflicts in certain systems.

## 7. Monitoring DSD Violations in Sessions and PAM

DSD monitors **concurrently activated permissions**. Signals typically come from PAM/PIM, session management, STS, or policy engines.

For example, an employee may be eligible to manage changes while on call and approve changes on another shift. Policy forbids both roles from **being active concurrently in the same session**.

| Field | Example |
| --- | --- |
| Principal | `iam-user-1042` |
| Session | `session-992` |
| Role activated | `deployment-executor` |
| Other active role | `deployment-approver` |
| Target | `prod-cluster-02` |
| Detection | `DYNAMIC_SOD_CONFLICT` |

Check at:
- New session or token creation.
- JIT role activation.
- Policy/role edits while a session is active.
- Session extensions or token refreshes.
- Role revocation, Leaver/Mover, or session termination.

**Do not check solely at login.** Roles can activate mid-session and authorization can change after sign-in.

### 7.1. DSD Does Not Replace Object-Level SoD

If An creates a transaction in Session 1 and approves it in Session 2, the two roles were never active concurrently, yet the transaction still violates policy forbidding self-approval. Retain **object-bound actor history** for cross-session monitoring.

### 7.2. Eligible vs. Active

- **Eligible privileged role:** subject may request/activate the role after approval. This is **potential risk** for entitlement checks and recertification.
- **Active privileged role:** role actually activated for a specific period. Input for DSD/session monitoring.
- **Used privileged action:** action executed. Cross-check command/API logs and target outcomes.

Dashboards must not paint every eligible grant as an "executed violation"; clearly separate **potential**, **active**, and **executed**.

## 8. Monitoring SoD at the Transaction Level

**Business transactions** are where **actual violations** become visible. For payments, a record may capture:
- `paymentId`.
- `createdByIdentityId`.
- `reviewedByIdentityId`.
- `approvedByIdentityId`.
- `executedByPrincipalId`.
- Timestamps, tenant, amount, status, and authorization outcome.

Basic rule:

```text
DENY payment.approve when:
    subject.identityId == payment.createdByIdentityId

Monitoring:
    If paymentApprovedEvent.success == true
    AND resolvedActorIdentityId == createdByIdentityId
    → TRANSACTION_SOD_VIOLATION
```

**This pseudocode needs expansion to business reality**: can makers delegate legitimately? Are there ownership edits? Does a machine execute following human approval? Relying solely on one `createdBy` field rarely fits every workflow.

### 8.1. Know Which Actions **Succeeded**

An "approve attempt" log does not mean "approved." Correlate:
- Request received.
- PDP Permit/Deny decision.
- PEP enforcement.
- Transaction commit or final business state.
- Post-commit emitted events where supported.

Examples:

| Case | Correct Interpretation |
| --- | --- |
| An tries self-approval, API returns 403, no commit | Blocked attempt; not a successfully violated transaction |
| PDP returns Deny yet transaction changes state | Severe enforcement defect |
| API returns 200 "job queued," batch hasn't run | Approval not yet committed |
| Transaction approved by same identity | Actual violation if policy forbids |
| Technical actor is a service account | Trace human initiator/delegator where present; do not assume two distinct humans |

### 8.2. Prevent Bypass via Alternate APIs

Applications often expose multiple approval paths:
- Web UI.
- REST APIs.
- Batch imports.
- Mobile APIs.
- Admin consoles.
- Workload integrations.

**Monitoring one endpoint does not mean every path is protected.** Inventory all actions producing equivalent business effects and enforce PEPs/transaction guardrails across every path.

## 9. Cross-Application SoD: Combined Permissions Creating Risk

Risky behavior may require permissions from **two separate systems**.

Example:
1. User A holds permission to create **vendors** in VendorHub.
2. Same identity holds permission to create or execute **payments** in FinanceCore.
3. Each permission alone may be valid, yet combining them violates SoD if independent checks are required.

| System | Permission | Impact |
| --- | --- | --- |
| VendorHub | `vendor.create` | Creates payout recipient |
| FinanceCore | `payment.execute` | Disburses funds |
| IdP | Group `vendor-management` | May map to vendor-creation access |
| ERP | Direct role `payment-operator` | Grants payment execution outside IdP groups |

A cross-system detector must:
- Map multiple target accounts to one **identity ID**.
- Normalize action semantics.
- Check **tenant/legal entity/vendor relationships**.
- Inspect direct/inherited/exception paths.
- Separate **combinable capability** from **executed behavior**.

### 9.1. Do Not Jump to Conclusions Across Distinct Scopes

If someone creates vendors in Subsidiary A and pays only for Subsidiary B, rules may find **no conflict** when real risks never intersect. Yet if enterprise policy forbids group-wide, detectors must apply **exact scope policies** without relaxing them unilaterally.

### 9.2. Role Catalog Drift

A role named `finance-viewer` might quietly gain export or approve permissions inside an app. A detector trusting old role names evaluates inaccurately. Version **role-to-permission mappings** and monitor target drift.

## 10. Real-Time and Periodic Monitoring

Combine both cadences:

| Mechanism | Trigger | Detects Well | Limitation |
| --- | --- | --- | --- |
| **Pre-grant check** | Access requests, Joiner/Mover role grants | Pre-grant SSD conflicts | Blind to out-of-workflow manual grants |
| **Post-provisioning readback** | After SCIM/API ops | Newly changed actual permissions | Target replication may lag |
| **Event-driven detector** | Role/group changed, JIT activated, transaction committed | Near-real-time conflicts and actions | Events can drop/lag/duplicate |
| **Scheduled full reconciliation** | Risk-based periodic cadence | Residual access, direct grants, drift, missed events | Cycle latency |
| **Session/PEP telemetry** | Role activations, Permits/Denies, privileged ops | DSD and bypasses | Uneven PEP/session coverage |
| **Access review/recertification** | Campaigns or JML events | Business need and attestation | Reviewer choices do not auto-block actions |

**Request-time rule enforcement is the primary preventive control for sensitive actions.** Post-event monitoring can be rapid, yet remains **after** impact occurs.

### 10.1. Time Semantics

Store:
- `eventOccurredAt`: when the action occurred per source.
- `sourceEffectiveAt`: when the role/HR relationship took effect.
- `ingestedAt`: when the detector received the event.
- `evaluatedAt`: when the detector evaluated it.
- `policyVersion`: which rule applied at evaluation.
- `verifiedAt`: when remediation was verified.

**A late-arriving event does not mean the violation occurred at ingestion.** For historical forensics, apply the rule version and state active then, while applying current policy to decide present-day risk handling.

## 11. From Signals to Findings: Normalizing and Deduplicating

If the same conflict surfaces via IAM roles, IdP groups, and SaaS direct grants, three alerts might fire. Detectors should consolidate into a **stably identified finding** preserving all source evidence.

Example logical key:

```text
findingKey = (
  subjectIdentityId,
  sodRuleId,
  policyScope,
  conflictObjectOrEntitlementSet,
  relevantEffectiveWindow
)
```

Do not use `userId + ruleId` universally, since one user can violate a rule across **multiple distinct transactions**, each needing separate investigation.

### 11.1. Idempotency

- Duplicate events never spawn duplicate findings.
- Periodic scans seeing the same conflict **update lastObservedAt** rather than opening fresh alerts every cycle.
- A remediated conflict that reappears **reopens or creates a linked historical case**.
- Policy rule version edits evaluate impact on open findings without deleting old evidence.
- Stale `REVOKED` events arriving after newer `GRANTED` events must not trick the detector into thinking access vanished.

### 11.2. Evidence Confidence

| Evidence | Strength | What It Does Not Prove |
| --- | --- | --- |
| IAM desired role | Governed basis | Target applied it accurately |
| IdP observed group | Group exists at IdP | SaaS/PEP share identical semantics |
| SaaS role readback | Target entitlement state | Old sessions/tokens are invalidated |
| PEP Deny event | Attempt blocked on one API path | No alternate bypass path exists |
| Business commit event | Transaction changed state | Real human initiator if shared account used |
| Session recording | Activity observed | Pre-execution command blocking |
| Incomplete audit export | Partial data | Full historical coverage |

**Never inflate a finding's confidence using secondary data alone.** Verified role and session evidence differs from group-name inference.

## 12. Prioritizing Severity and Impact

Not all SoD conflicts need identical urgency. A prioritization model considers:

| Factor | Question |
| --- | --- |
| Conflict type | Potential capability only, or policy-violating transaction succeeded? |
| Resource | Production, financial, sensitive data, or test environment? |
| Actual privilege | System-wide power or one minor object? |
| Blast radius | One user or many users due to bad role catalog? |
| Persistence | New conflict or lingering across review cycles? |
| Compensating conditions | Are dual approvals, limits, and independent monitoring active? |
| Confidence | Complete data, accurate mapping, authenticated commits? |
| Identity state | ACTIVE, Mover, Leaver, locked account, workload? |
| Realized impact | Did transactions commit, funds move, or data change? |
| Blockability | Can PEPs Deny immediately or do target bypasses remain? |

### 12.1. Example Tiering

| Illustrative Severity | Scenario |
| --- | --- |
| **Critical** | Policy-violating transaction succeeded with major impact, or PEP bypassed on sensitive resources |
| **High** | Subject holds conflicting permissions executable in production; no compensating controls |
| **Medium** | Scope-limited role conflict, no actions recorded, some guardrails present |
| **Low/Informational** | Alerts needing mapping clarification or configurations lacking practical impact |
| **Unknown** | Insufficient data to conclude; gather missing evidence |

This is not a mandatory standard matrix. **Prioritization must be approved by enterprise policy**, shaped by regulations, financial controls, security risk, and governance mandates.

## 13. Lifecycle of an SoD Finding

A finding requires an **owner, state, tasks, and evidence**.

| State | Meaning |
| --- | --- |
| `DETECTED` | Detector logged a potential violation signal |
| `TRIAGING` | Verifying identity, scope, policy, data, and impact |
| `CONFIRMED` | Sufficient evidence confirms conflict/violation per rule |
| `FALSE_POSITIVE` | Verified no conflict under rule semantics |
| `CONTAINMENT_IN_PROGRESS` | Blocking high-risk actions immediately |
| `REMEDIATION_IN_PROGRESS` | Removing rights/fixing policy/fixing workflow/reconciling data |
| `AWAITING_VERIFICATION` | Waiting for readback and effective-access verification |
| `VERIFIED_RESOLVED` | Verified violation condition no longer exists |
| `EXCEPTION_APPROVED` | Conditional temporary risk acceptance, ongoing monitoring |
| `REOPENED` | Conflict recurred or remediation lost effectiveness |

**FALSE_POSITIVE requires verifiable rationale**, not merely the holder saying "I need it." **EXCEPTION_APPROVED does not erase risk**: monitor separately with an owner and expiry.

```mermaid
flowchart TD
    D[DETECTED] --> T[TRIAGING]
    T --> FP[FALSE_POSITIVE - evidenced]
    T --> C[CONFIRMED]
    T --> U[NEEDS_INFO - missing data]
    U --> T
    C --> K[CONTAINMENT_IN_PROGRESS]
    C --> R[REMEDIATION_IN_PROGRESS]
    C --> E[EXCEPTION_REQUESTED]
    E --> EA{Approvals/conditions valid?}
    EA -- Yes --> EX[EXCEPTION_APPROVED + expiry]
    EA -- No --> R
    K --> R
    R --> V[AWAITING_VERIFICATION]
    V --> VR{Conflict cleared?}
    VR -- Yes --> Z[VERIFIED_RESOLVED]
    VR -- No --> R
    EX --> MON[MONITOR exception & expiration]
    MON --> T
    Z --> RE[REOPENED if recurred]
    RE --> T
```

### 13.1. Who Is Accountable?

- **IAM/IGA:** provisioning, grant sources, and connectors.
- **Business owner:** duties, operational impact, and reassignment.
- **Application/target owner:** entitlement semantics, applying target changes.
- **Security/GRC:** rules, risks, exceptions, and control quality.
- **Incident response:** investigating evidence of abuse or severe impact.
- **HR/contractor owner:** verifying JML relationships when personnel status drives conflicts.
- **Workload owner:** verifying machine account actions and dependencies.

Entitlement holders **should not self-close high-risk findings** where they benefit from retaining conflicting access.

## 14. Triage Workflow: Do Not Blindly Wipe All Access on Alert

Standard handling flow:

1. **Identify:** map all target accounts to the real principal; confirm maker/checker independence.
2. **Lock scope:** does the rule apply by tenant, project, business object, or enterprise-wide?
3. **Read current data:** which grants are direct vs. inherited; which tokens/sessions are active?
4. **Verify policy version:** current rule and rule active at event time.
5. **Verify behavior:** capability only, Denied attempt, or committed transaction?
6. **Check valid exceptions:** are scope, owner, approvals, expiry, and compensating controls valid?
7. **Classify severity and confidence**; determine whether immediate containment is needed.
8. **Assign owner and SLA** to remove rights, reassign duties, or fix controls.
9. **Preserve evidence** and update the case with clear rationale.

### 14.1. Common False Positives

- Identical role names with differing permissions across apps.
- Permissions in disjoint tenants when the rule forbids only same-tenant.
- Machine principal performing purely technical steps rather than business approval decisions.
- Duplicate or out-of-order events.
- Access held previously yet revoked prior to evaluation time.
- Eligible roles mistaken by the detector for active roles.
- Stale role–permission snapshots after permissions were tightened.
- Account mappings mistakenly merging two different individuals' logins.

Reduce false positives via **accurate data models**, not by disabling rules or permanently whitelisting alerts.

### 14.2. False Negatives Are Far More Dangerous

- Direct grants outside IAM never ingested.
- Nested groups unexpanded.
- Batch APIs failing to emit sensitive-action events.
- Shared accounts missing human-initiator attribution.
- Two separate accounts of one user left unmapped.
- Stale tokens/sessions retaining removed permissions.
- Pipelines dropping data due to pagination or connector failures while reporting healthy.
- Checking SSD only while ignoring object-level self-approval.

**Monitoring must measure data and execution coverage, not just alert counts.** "Zero alerts" proves nothing if detectors are blind to data.

## 15. Containment: Stop Impact Before Cleaning Up Permissions

For high-risk findings, **block risky action execution immediately** while investigating root causes.

Platform-appropriate options:
- **Deny action** at PEP/PDP for the risky subject–action–resource tuple.
- Temporarily disable a tightly scoped role or assignment.
- Terminate PAM/JIT sessions or revoke activation eligibility for conflicting roles.
- Cap transaction amounts or mandate dual approval.
- Pause sensitive business workflows per approval.
- Block risky tokens/sessions or credentials where supported.
- Reassign work to independent authorized personnel.

**Not every conflict warrants locking the entire account**, which disrupts operations without fixing root grant sources. Containment must be **proportionate to risk**, with an owner, expiry, and verification.

### 15.1. Fail-Closed Principle on Sensitive Actions

If an API needs the transaction creator while the data source is unavailable, the API **must never assume creator differs from approver**. For mandatory SoD actions, missing data means **insufficient basis to Permit**, absent a pre-approved emergency mechanism.

### 15.2. Logging and Evidence Preservation

When suspecting an SoD-violating transaction, preserve:
- Transaction ID and verified actor IDs.
- Event timestamps and commit outcomes.
- PDP decisions and PEP enforcement.
- Session/role activations.
- Approvals and rule versions.
- Cross-system correlation IDs.

Never delete logs or alter transactions merely to "clear dashboard violations." Correct business data through authorized processes preserving audit trails.

## 16. Remediation: Revoke the Right Access, Fix the Root Cause

Remediation paths:

| Root Cause | Sustainable Fix |
| --- | --- |
| IAM grants conflicting roles concurrently | Fix role assignments/eligibility; pre-grant SSD |
| Nested group or role hierarchy adds access | Fix mappings/inheritance and revalidate impact |
| Unmanaged direct SaaS grant | Remove grant; move access under catalog/owner/approval |
| SoD enforced in UI only, API unguarded | Add PEP in backend/transaction services |
| Mover retains old role | Reconcile JML; fix deprovisioning pipeline |
| Old token still uses access | Enforce TTL, invalidation, current-state session/authz checks |
| Shared admin account | Migrate to traceable identities, individual/PAM accounts |
| Overbroad workload credential | Narrow API scopes, split service principals, rotate credentials |
| Stale role catalog | Fix definitions and test impact on all holders |
| Approver self-approves | Fix approval routing, SoD, and workflow data checks |
| Missing action/log telemetry | Add commit-time events and test coverage |

### 16.1. Do Not Accidentally Revoke Legitimate Access

One permission can derive from **multiple grant sources**. If removing an old role leaves another valid justification intact, do not wipe entitlements needed for other duties. Conversely, if SoD forbids **effective capability** to perform an action, removing just one grant path fails while another persists.

**Recompute desired access** across all valid grounds, compare with observed/effective access, and remediate accurately.

### 16.2. Remediation Can Involve Adjusting Work Duties

You need not always strip entire roles. Options include:
- Shifting approval duties to an independent individual.
- Splitting an existing duty into two steps with separate owners.
- Narrowing global privileges to specific tenants or objects.
- Limiting to JIT with dual control when needed.
- Refactoring business roles to eliminate widespread conflicts.

Fixes must remove **real risk**, not merely make a conflicting role-pair name vanish from reports.

## 17. Verification: Desired, Observed, and Effective Access

Three verification layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Desired state** | Under JML and policy, what access should the user hold? | An should hold only `payment-checker` post-Mover |
| **Observed state** | What access do App/IdP/DB/PAM currently report? | Maker group removed yet direct role persists |
| **Effective access** | Can the user still execute the prohibited action? | API still accepts `payment.create` via old token |

An SoD case **should not become VERIFIED_RESOLVED** merely on HTTP 200 from a connector. Read back and, for high risks, probe meaningful paths: APIs Deny conflicting actions, privileged sessions end, or business transactions block self-approval.

### 17.1. Remediation and Verification Pseudocode

```text
processSoDFinding(finding):
    evidence = loadCurrentTrustedEvidence(finding)
    if evidence.incomplete:
        setStatus(finding, NEEDS_INFO)
        assignOwnerAndSLA()
        return

    policy = loadApplicableSoDRule(finding.ruleId, evidence.asOf)
    classification = classifyConflict(policy, evidence)

    if classification == FALSE_POSITIVE:
        closeWithEvidence(finding)
        return

    if classification.highRisk:
        enforceContainmentThroughTrustedPEP(finding)

    plan = buildRemediationPlanWithGrantProvenance(
        finding, policy, currentDesiredAccess()
    )
    requireIndependentApprovalsWhenNeeded(plan)
    dispatchChangesIdempotently(plan)

    observed = readBackAllRelevantTargets(plan)
    if observed.incompleteOrStale:
        setStatus(finding, AWAITING_VERIFICATION)
        escalateIfSLAExceeded()
        return

    effective = verifyCriticalActionsNoLongerAllowed(plan)
    if policyConflictResolved(observed, effective, plan):
        setStatus(finding, VERIFIED_RESOLVED)
    else:
        reopenOrContinueRemediation(finding)
```

This is **educational pseudocode**. Real systems must handle distributed failures, non-idempotent batches, late events, role mappings, cross-app ownership, tokens/sessions, business SoD, and data protections.

## 18. Exceptions and SoD Risk Acceptance

Small organizations with limited staff or urgent operational needs may require **SoD exceptions**, yet exceptions must be **grounded governance decisions**, never "muting alerts for a friend."

An exception should capture:

| Attribute | Purpose |
| --- | --- |
| `exceptionId`, rule ID | Identifies which rule the exception covers |
| Subject/group | Who is permitted the unusual combination |
| Scope/action/resource | Avoids opening whole systems when narrow access suffices |
| Reason/task/change | Concrete justification |
| Owner/independent approval | Who accepts the risk |
| `validFrom/validUntil` | Exceptions are never indefinite |
| Compensating controls | Value limits, dual review, independent oversight |
| Monitoring conditions | Signals still requiring alerts despite the exception |
| Review/expiry | When to reassess and revoke |
| Audit reference | Traceable evidence |

**An SSD exception may let someone hold both roles without permitting transaction self-approval** if object-level SoD remains mandatory. Document **exception scope** and unwaivable guardrails clearly.

### 18.1. Does `EXCEPTION_APPROVED` Remain a Finding?

Yes. Time-bound risk acceptance **does not eliminate the real conflict**. Dashboards can separate:
- Unhandled conflicts.
- Conflicts with valid exceptions.
- Expiring exceptions.
- Expired exceptions with lingering access.
- Behavior exceeding exception scope.

Expired exceptions must trigger **re-evaluation and remediation**, never auto-renewing merely because the subject remains employed.

### 18.2. Not Every Rule Permits Exceptions

Fraud controls, statutory conditions, or strict safety policies may **forbid exceptions**. Never build a "manager approves" bypass over a rule marked `exceptions.allowed=false` without organizational authority.

## 19. SoD in Joiner: Stopping Role Conflicts at Onboarding

Newcomers are provisioned from role catalogs, groups, and applications.

Monitoring flow:
1. HRIS verifies identity, `effectiveAt`, and job function.
2. IAM computes **desired roles** by job and approvals.
3. SSD checks compare **new access combinations against all existing access**, including direct/inherited.
4. Violating roles are denied or routed per exception policy.
5. After provisioning via IdP/SCIM/APIs, detectors **read back target entitlements**.
6. Verify effective access stays within scope; log and flag connector drift.
7. For sensitive privileges, verify MFA/PAM/JIT and avoid unlocking access early.

For instance, an Accounts Payable Joiner receives `payment-maker`. If faulty connector mappings also grant `payment-checker`, monitoring must catch it **post-grant**, even if the initial workflow looked clean on paper.

**Never grant admin "so the newcomer isn't blocked" as an implicit SoD exception.** Define accurate least-privilege roles/entitlements.

## 20. SoD in Mover: Role Stacking and Stale Entitlements

**Movers** are a primary source of SoD violations: users receive new-position rights without full removal of old rights.

Example: An moves from Maker to Checker:

| Component | Before Mover | Proper Post-Mover | Finding if Wrong |
| --- | --- | --- | --- |
| `payment-maker` role | Held | Revoked on time | STATIC_SOD_CONFLICT if kept while Checker granted |
| `payment-checker` role | None | Granted post-approval | Insufficient if Maker remains unrevoked |
| Direct role in old SaaS | Possibly present | Remediated | EXCESS_DIRECT_GRANT |
| Maker PAM session | Possibly active | Closed/narrowed per policy | STALE_PRIVILEGED_SESSION |
| Old JWT/SSO claims | May carry Maker rights | Refreshed/bounded validity | STALE_EFFECTIVE_ACCESS |
| Transactions created by An pre-Mover | Exist | Must not self-approve if rule forbids | TRANSACTION_SOD_VIOLATION |

### 20.1. Ordering Revoke and Grant

For severe conflicts, workflows should:
1. Revoke ungrounded Maker access.
2. Verify at targets and relevant access paths.
3. Only then activate Checker access if policy requires avoiding overlap.
4. Maintain object-level SoD over previously created Maker transactions.

Never mark a Mover complete merely because **the new role appeared**. Monitoring must verify **old rights ceased to be effective**.

### 20.2. Out-of-Order Events

An old Mover event may arrive after Leaver, or a provisioning retry may re-grant Maker post-revoke. Enforce:
- Trusted identity/source versioning.
- Current-state checks before every grant.
- Idempotency and readback.
- Blocking stale callbacks from re-opening access against JML.
- Alerts whenever desired-state-violating grants reappear.

## 21. SoD in Leaver: Residual Access Is Also a Control Signal

When a user leaves (Leaver), access grounded in the ended relationship loses validity. SoD monitoring should coordinate with offboarding:

- Block new logins at IdP/directory.
- Revoke business/application roles, groups, direct grants.
- Handle PAM/JIT eligibility, sessions, and credentials.
- Inspect local accounts and non-SSO API keys.
- Reconcile target permissions persisting past `effectiveAt`.
- Verify transactions/APIs reject sensitive actions by the subject.
- Inspect violation events **before and after** departure.

A Leaver retaining Maker and Checker roles poses **both an SoD and an offboarding risk**. Closing the SoD case by removing just one role **is insufficient** if the account can still access systems post-Leaver.

### 21.1. Rehire

Returning employees must verify under new relationships and recompute access. **Never auto-restore roles/SoD exceptions from prior terms**, even with matching usernames/emails.

### 21.2. Multiple Valid Relationships

A contractor with two independent contracts may hold distinct duties across them. Detectors must separate **access sources per relationship**, yet never treat two contracts as two independent people when SoD forbids the same individual from executing both steps.

## 22. SoD for Service Accounts, Workloads, and Automation

**Workload identities, service principals, CI/CD runners, and service accounts** also pose SoD risk—for instance, a pipeline able to **create production changes**, **self-approve**, and **self-deploy** lacking independent review.

| Scenario | Risk | Appropriate Control |
| --- | --- | --- |
| CI job creates and self-approves changes | No independent review | Separate approval identity, protected pipeline |
| Service principal holds admin across all tenants | Excessive blast radius | Least privilege, resource scopes |
| Workload executes payments on users' behalf | Backend uses app-only rights bypassing caller SoD | Propagate trusted initiator, enforce business approvals |
| Shared automation account | Unclear which person initiated actions | Run ID, initiator identity, approver, audit |
| Owner leaves while service key persists | Credentials stay usable | Transfer owner, rotate/revoke secrets per risk |
| Break-glass service account | Can skip normal approvals | Scope/time limits, alerts, post-use review |

### 22.1. Machine Actors and Human Initiators

If `payment-service-prod` calls an API to pay, the service principal may not be the final decision-maker. Track provenance:
- Who created the request?
- Who approved it?
- Do decisions bind to the same transaction?
- Is the workload executing an **approved task**?
- Can you prove users are not abusing the backend as a *confused deputy* to bypass personal restrictions?

**Do not compare machine accounts to human accounts** and conclude "two different principals means SoD holds." If a machine acts on one human's command without independent verification, SoD boundaries still fail.

### 22.2. Never Use Shared Accounts as Proof of Two Independent Steps

If maker and checker share a generic account, audits cannot prove two distinct individuals acted. Require individual identities, session attribution, and protected approval records instead of adding another "Check" button.

## 23. Connecting IdP, SSO, SCIM, RBAC/ABAC, and PBAC

| Component | Contribution to SoD | What It Does Not Guarantee Alone |
| --- | --- | --- |
| **HRIS/IAM** | Identities, JML, job/role eligibility | State propagated to every SaaS |
| **IdP/SSO** | Authentication, session context, groups/claims | All business permissions are accurate |
| **SCIM** | Syncs users/groups/attributes per target capability | Transaction-level SoD enforcement |
| **RBAC** | Role/permission assignments and SSD | Object- or context-level conflicts |
| **ABAC** | Subject/resource/environment conditions | Policies enforced on every API |
| **PBAC/PDP** | Combines rules and returns decisions | Actions blocked if PEPs are missing |
| **PEP/API** | Blocks operations at resources | Detector collected all direct/inherited grants |
| **PAM/JIT** | Time-bound privilege activation, session controls | Privileged rights gone on non-PAM paths |
| **Reconciliation** | Compares desired/observed/effective, catches drift | Business-accurate resolution of all conflicts |
| **Access review/recertification** | Owner confirms ongoing access need | KEEP replaces action-time SoD checks |

For example, the `payment.approve` API should verify simultaneously:
- Valid token/session with sufficient authentication assurance.
- Required approval role/permission.
- Current personnel and JML state.
- Tenant scope and monetary limits.
- Transaction creator/material editors.
- Business-object SoD rules.
- Valid approvals/exceptions, if policy permits.
- No mandatory Denies.

**SoD monitoring catches gaps, yet APIs must stop policy-violating actions at execution time.**

## 24. Tokens, Caches, and "Violations Resolved on Paper"

Suppose An moves from Maker to Checker at 09:00. IdP removes the Maker group immediately, yet a JWT issued at 08:50 carries the Maker claim until 10:00. If APIs trust stale claims without checking current rights, An can keep performing Maker actions.

Remediation and verification must therefore address:
- Token lifetimes matched to risk.
- Introspection or server-side authorization state where needed.
- Session invalidation/rotation.
- Policy/role version distribution.
- Cache keys spanning subject, action, resource, tenant, and policy version.
- Freshness of JML status and grants.
- Which APIs/targets still honor old tokens.

**No single "safe TTL" suits every organization.** Production payment approval may need tighter revocation than reading internal public docs. Revocation SLAs must reflect risk and real verification.

## 25. Audit Trails for SoD Findings

A finding should answer:
- Which rule and version matched?
- Who/which principal is involved? Which accounts mapped?
- Which permissions/actions conflict? From which sources?
- Which tenant/resource scope?
- Is it an assignment conflict, activation conflict, or transaction violation?
- Did an action succeed or was it only an attempt?
- Does a valid exception exist? Who approved it, and is it unexpired?
- Who triaged and decided remediation?
- On which targets were permissions/sessions revoked, and when?
- Where are readback and effective-access evidence?
- Why was the finding closed, and when?

**Illustrative** schema example:

```yaml
findingId: sod-find-2048
ruleId: SOD-PAY-01
ruleVersion: 6
type: TRANSACTION_SOD_VIOLATION
subjectIdentityId: iam-user-1042
actorMappingConfidence: VERIFIED
resource:
  type: payment
  id: payment-782
  tenantId: org-17
evidence:
  createdByIdentityId: iam-user-1042
  approvedByIdentityId: iam-user-1042
  approvalOutcome: COMMITTED
  sourceEventId: payment-event-929
  policyDecision: UNKNOWN
eventOccurredAt: "2026-12-01T03:00:00Z"
detectedAt: "2026-12-01T03:00:14Z"
severity: HIGH
status: CONFIRMED
ownerTeam: finance-controls
containment:
  state: REQUESTED
  target: finance-api
correlationId: sod-workflow-fb72
```

**Never log tokens, passwords, client secrets, session cookies, MFA secrets, full account numbers, or unnecessary sensitive data.** Use resource references, reason codes, and hashing/pseudonymization where appropriate; protect log access and retain per policy.

### 25.1. Immutable Evidence

If a case closes and reopens, never overwrite prior decisions. Maintain append-only audits or change tracking covering:
- Previous/new status.
- Actor and timestamp.
- Reason code.
- Policy version.
- Evidence references.
- Approvals, exception expiries, and verifiedAt.
- Executed/unexecuted actions at targets.

## 26. KPIs and Measuring Monitoring Effectiveness

| KPI | What It Must Reflect |
| --- | --- |
| **New SoD conflicts per period** | Trend of emerging conflicts by rule and system |
| **Confirmed transaction violations** | Executed transactions violating SoD |
| **Blocked self-approval attempts** | Operations properly blocked by policy |
| **High-risk open findings** | Remaining unaddressed exposure |
| **Time to detect (TTD)** | Time from event/violation to detection |
| **Time to contain** | Time from detection to blocking access/actions |
| **Time to verified remediation** | Time from detection until conflict resolution is verified |
| **Overdue findings** | Cases exceeding SLA by severity |
| **Repeat/reopened findings** | Recurring conflicts or brittle remediations |
| **False-positive rate** | Quality of rules/identity mappings |
| **Unknown/incomplete evidence rate** | Data coverage and reliability |
| **Direct grants outside IAM** | Ungoverned permission sources |
| **Post-Mover role conflicts** | Role stacking/privilege creep |
| **Post-Leaver effective access** | Offboarding gaps |
| **Exception expiry violations** | Expired exceptions retaining access |
| **PDP/PEP coverage** | Proportion of sensitive action paths enforcing policies |
| **Critical events without owner** | Operational readiness and accountability |
| **Policy/role mapping drift** | Divergence between catalogs and targets |

### 26.1. Do Not "Optimize" by Suppressing Alert Counts

A dashboard showing 0 alerts while missing transaction feeds is less safe than one showing well-triaged alerts. Measure jointly:
- **Coverage** across targets, accounts, roles, policies, and actions.
- **Data freshness**.
- **True detection rate**.
- **Verified blocking or remediation rate**.
- **Exposure duration**.
- **Controlled accepted conflicts**.

Reduce false positives by tuning rules and mappings—never by **mass-disabling rules**.

## 27. Integrated Scenario 1: Mover Triggers Maker–Checker Conflict

Suppose An works in Finance. Before Dec 1, An holds `payment-maker`; starting Dec 1, An shifts to Checker.

| Time | Event | Expected Outcome |
| --- | --- | --- |
| 08:55 | IAM receives Mover effective 09:00 | Plans revoking Maker then granting Checker |
| 09:00 | Maker removed in IdP yet direct app role persists | Detector sees effective access persists |
| 09:02 | Checker granted before direct Maker role removed | `STATIC_SOD_CONFLICT` if scopes overlap |
| 09:03 | PEP denies Maker actions outside current access | Containment succeeds on PEP-guarded APIs |
| 09:05 | Connector removes direct Maker role | Read back target state |
| 09:06 | Old token still claims Maker on secondary API | Finding not yet VERIFIED_RESOLVED |
| 09:10 | Secondary API handles token/session or checks current access | Verify Deny |
| 09:11 | Case closed with evidence | `VERIFIED_RESOLVED` |

**Lesson:** Removing an IdP group is insufficient. SoD monitoring must examine **direct roles, tokens, sessions, PEPs, and target state**; provisioning must prevent conflicting overlap windows during Movers.

## 28. Integrated Scenario 2: Cross-Session Transaction Self-Approval

An creates payment `payment-782` in a Maker session, then switches to Checker. The system revoked Maker properly under SSD. However, the approval API checks only the Checker role, ignoring `createdBy`.

Event sequence:

```text
10:00  An creates payment-782 while holding Maker role.
10:05  Maker revoked; An starts Checker session.
10:10  An sends payment.approve(payment-782).
10:10  PDP sees only Checker role and Permits.
10:10  Payment service commits APPROVED state.
10:11  Transaction monitor compares createdBy against approvedBy.
10:11  TRANSACTION_SOD_VIOLATION detected.
```

### 28.1. Triage and Containment

- Verify `createdByIdentityId` and `approvedByIdentityId` genuinely match the same person, not faulty account mapping.
- Verify the `APPROVED` event committed.
- Check other transactions for similar patterns.
- Block self-approval in the **API/transaction service** per active rules.
- Hand the transaction and business impacts to Finance Controls.
- Update regression tests across all endpoints/batch paths.
- Verify PEPs repeatedly deny the same action under matching conditions.

**Never solve this by stripping Checker from all employees** when the actual defect is missing object-level SoD in the API. Fix the control boundary at the root cause.

## 29. Integrated Scenario 3: Cross-Application and Workload SoD

Binh holds vendor-creation access in VendorHub. A payment backend uses a broad app-only token; Binh can trigger workflows causing the backend to pay new vendors automatically without independent approval.

| Layer | Observation |
| --- | --- |
| Identity mapping | Binh is the human initiator of both vendor creation and payment request |
| VendorHub | `vendor.create` succeeded |
| Workflow | No independent checker |
| Payment service | App-only token executes payout |
| IAM roles | Binh lacks `payment.execute` directly |
| SoD rule | Requires independent approval before paying vendors created by Binh |
| Finding | Transaction/business-process SoD violation despite IAM roles not directly conflicting |

**Lesson:** Checking only Binh's roles misses the risk. Link **initiators**, business owners, approval objects, and service execution. Client Credentials do not prove independent human approval.

### Remediation Approach

- Bind payments to valid approval records.
- Block payment execution when independent checkers are missing.
- Log trusted human initiators across the audit chain.
- Narrow the workload's API scope and split roles if needed.
- Test batch/mobile/alternate API paths.
- Review transactions processed during the exposure window and open findings.

## 30. SoD Monitoring System Test Matrix

| Scenario | Required Outcome |
| --- | --- |
| User holds Maker and requests SSD-forbidden Checker | Pre-grant Deny or escalation per policy |
| Maker role granted via nested group | Detector still sees effective permissions |
| Checker permission granted directly in SaaS | Reconciliation catches conflict despite missing IAM role |
| Two roles intersect only in tenant A | Scope-accurate rule; do not infer tenant B conflict if inapplicable |
| User holds eligible yet inactive role | Classify potential/eligible properly, not active |
| Two conflicting roles active in same session | DSD violation or blocked activation |
| User creates in session 1, approves in session 2 | Object-level SoD blocks |
| Approval request Denied by PEP | Attempt blocked, zero transaction commits |
| PDP Denies yet API still commits | Critical enforcement-failure finding |
| Batch API approves bypassing PEP | Caught via commit events/coverage tests |
| One person uses two accounts | Mapped to same identity, never treated as two individuals |
| Shared account missing human actor | UNKNOWN + attribution finding, no guessing |
| Mover grants Checker before revoking Maker | Alert and handle overlap by risk |
| Leaver disabled in IdP yet local account stays active | Offboarding/SoD finding remains open |
| Old Maker token still calls API | Not yet verified revoked |
| Workload executes for initiator | Assess human initiator and business SoD |
| Late or duplicate events | Idempotent, true event time; no duplicate case flood |
| Target API times out | Never infer target state as ABSENT |
| Connector drops paginated data | UNKNOWN/INCOMPLETE; never report all clean |
| Direct grant removed yet IAM rule re-grants | Reopen and fix desired state/source |
| Exception expires | Re-evaluate, alert, revoke per policy |
| Rule version changes | Preserve historical audit; re-evaluate open cases |
| Subject under investigation self-closes finding | Block if lacking authority/independence |
| Review campaign selects KEEP on conflicting role | SoD guardrails prevail; never re-grant |
| Source A grant removed yet Source B remains | Handle conflict based on effective permissions |
| Emergency break-glass work | Time-bound exception, audit, and post-review |
| Role fixed yet API still allows action | Keep finding open until effective access is verified |

**Test both monitoring and enforcement paths**, including event ingestion, policy matching, alerts/cases, remediation, readbacks, sessions, and target APIs. A unit test for an SSD rule never proves transactions cannot be self-approved.

## 31. SoD Violation Monitoring Implementation Checklist

1. Are **SoD risks, actions, scopes, rule IDs, owners, and versions** clearly defined?
2. Are **assignment conflicts, activation conflicts, attempted violations, and committed violations** distinguished?
3. Do detectors collect **direct, group, nested, inherited, app-level, PAM, and workload rights**?
4. Do HR/IdP/SaaS/transaction feeds have **stable identity mappings** and trusted actor attribution?
5. Does every feed track **freshness/completeness**, handling missing data and pagination?
6. Are role hierarchies, business role mappings, and **actual target permissions** verified?
7. Does SSD run **pre-grant** and reconcile **post-provisioning**?
8. Does DSD monitor role/JIT activations and session updates?
9. Is object-level SoD enforced at **APIs/backends**, not merely UIs or sessions?
10. Are **cross-application, tenant, workflow, and human-initiated workload** conflicts covered?
11. Do near-real-time pipelines and periodic full reconciliations catch dropped events?
12. Are **potential, attempted, blocked, and committed** states classified to prevent misreading reports?
13. Do findings include owners, severities, evidence, states, SLAs, and false-positive workflows?
14. Is **safe containment** available for high-risk actions rather than ticket creation alone?
15. Does remediation recompute **desired entitlements** across all grant sources to avoid over-revoking?
16. Are **readbacks and effective-access checks** run post-revoke where needed?
17. Do Movers enforce **revoke-before-grant** ordering when required by SoD?
18. Do Leavers invalidate related roles, local accounts, JIT, sessions/tokens/credentials?
19. Do exceptions enforce **owners, scopes, compensating controls, and expiries**?
20. Do workloads/service accounts maintain dedicated owners, API scopes, and credential lifecycles?
21. Are event/decision/PEP/outcome logs stored with **policy versions, timestamps, and correlations** minus secrets?
22. Do KPIs measure **coverage, time-to-detect, time-to-contain, and time-to-verify**, not merely alert volume?
23. Are all API/batch paths for sensitive operations tested?
24. Are rehires and late events revalidated to avoid restoring old access?
25. Does the process define explicit criteria for marking a case **VERIFIED_RESOLVED**?

## 32. Self-Check Questions

**Q1.** A user holds both Maker and Checker roles without executing any payment. Is fraud proven?

**Answer:** No. This is a **potential permission conflict (SSD)** if policy forbids the pair. Prevent/remediate the access and investigate properly rather than assuming fraudulent transactions occurred.

**Q2.** DSD prevents two roles from being active in one session. Does that stop someone from creating and self-approving across two separate sessions?

**Answer:** No. Verify **creator and approver on the same business object** at approval time, including across sessions or after Movers.

**Q3.** PAM records entire admin sessions. Can we assume all SoD-violating actions are prevented?

**Answer:** No. Recording gives visibility/evidence; policy and **PEP/target enforcement** are required to block actions before or at execution.

**Q4.** IdP removed the Maker group on Mover. Why might the detector still flag a conflict?

**Answer:** Direct SaaS roles, nested groups, stale tokens/sessions, or unsynced target permissions may persist. Reconcile **desired, observed, and effective access**.

**Q5.** An event shows the PDP denied self-approval, with zero transaction commits. Did a transaction violation occur?

**Answer:** No. That is a **blocked attempt**; log the exact signal type and never report it as a committed violating transaction.

**Q6.** Two conflicting permissions exist in two separate applications. Must SoD evaluate them?

**Answer:** Yes, if combining them enables violating a workflow. Correlate identities, action semantics, and scopes across systems.

**Q7.** An app-only workload executes payments while an employee created the vendor. Does that automatically satisfy SoD as two independent actors?

**Answer:** Not by default. Inspect **human initiators, independent approvals, and backend execution intent**; app-only tokens do not replace business controls.

**Q8.** A valid SoD exception runs until 17:00. After 17:00, conflicting access persists. What must happen?

**Answer:** Re-evaluate rules, alert, and remediate per policy; never auto-renew exceptions. Ongoing needs require a fresh authorized decision.

**Q9.** A connector returns success after removing a conflicting role. Can the finding close immediately?

**Answer:** Not without verifying targets and sensitive access paths. Run **readbacks** and evaluate sessions/tokens/effective actions per risk.

**Q10.** The detector logged zero violations for a week, yet transaction API feeds dropped for three days. Can we report "SoD fully compliant"?

**Answer:** No. Source coverage and freshness failed; mark **UNKNOWN/INCOMPLETE**, restore telemetry, and inspect the blind window.

**Q11.** Two different login accounts created and approved an invoice. Does that prove two independent individuals?

**Answer:** No. Map both accounts to **trusted human identities**, checking delegations and shared accounts; two usernames do not mean two people.

**Q12.** Why must reviewing KEEP on a role never automatically close an SoD finding?

**Answer:** KEEP confirms the reviewer's view of business need, yet never overrides **mandatory SoD/deny policies**. Conflicting roles still need remediation, scope reduction, or bounded authorized exceptions.

## Conclusion

**Monitoring SoD violations is a continuous control loop, not a static list of conflicting roles.** Effective monitoring separates **SSD assignment conflicts**, **DSD activation conflicts**, and **real transaction violations**; collects trusted data across HR/IAM, IdP/SSO, SCIM/SaaS, PAM, APIs, and transaction logs; links accounts to stable identities; and evaluates exact actions, scopes, timing, and rule versions. Every finding must travel through **detection, triage, containment, remediation, and verified resolution**, keeping exceptions only with valid owners, scopes, expiries, and compensating controls. Across **Joiner–Mover–Leaver**, SoD monitoring prevents conflicts at onboarding, catches role stacking and stale tokens during transitions, and verifies residual access paths post-departure. The final bar for resolution is never "ticket closed" or "connector succeeded," but **desired, observed, and effective access** reconciled cleanly against policy.
