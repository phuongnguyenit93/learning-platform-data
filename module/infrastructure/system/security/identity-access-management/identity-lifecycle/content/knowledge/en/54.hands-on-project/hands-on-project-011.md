# Hands-on Project: Writing an IAM Runbook

## 1. Context and Deliverables

An **IAM runbook** is a repeatable operational procedure enabling identity teams to handle **Joiner–Mover–Leaver (JML)** events, grant/revocation failures, emergency requests, and state reconciliation. A strong runbook answers: **when to trigger, who is authorized, what preconditions to check, what steps to run, what evidence verifies success, how to handle failures, and when a request may close**.

This is a hands-on project in module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The simulated environment integrates HRIS, an IAM orchestrator, Identity Provider (IdP), SSO, SCIM, RBAC/ABAC policies, target applications, service accounts, and an auditing system. The goal is not writing button-click guides for one vendor product, but designing **safe, testable, accountable runbooks**—especially to eliminate residual access when staff change roles or depart.

**Minimum deliverables to submit**:

1. A master operations runbook containing version, owner, scope, triggers, execution steps, stop points, escalation paths, and rollback/compensation.
2. Three JML procedures: provisioning Joiner access, updating Mover access, and revoking Leaver access.
3. One SCIM/IdP failure-handling procedure and one emergency disable procedure.
4. A verification table checking outcomes at the IdP and target apps, not merely workflow state.
5. A RACI matrix, test case matrix, audit evidence template, and drill report.

This exercise uses dummy data; any permission changes in real production systems must follow real approval and authorization processes.

## 2. Simulated Scenario

Hypothetical organization **Northwind Labs** has around 500 staff, an authoritative HRIS, an IdP for SSO/MFA, a CRM app via SCIM, a Finance app via proprietary API, and a CI/CD deployment bot.

Simulated policies:

| Subject | Condition | Permitted Access |
|---|---|---|
| Sales VN | Active, Sales dept, VN region | Read VN CRM; no full data export |
| Finance | Active, Finance dept, approved | View Finance reports; do not retain unneeded Sales rights |
| Temporary Admin | Separate approval, time-bound | Strictly scoped rights; must revoke upon expiry |
| Contractor | Active contract | Approved project access only |
| Leaver | Termination effective time reached | Zero interactive access; sessions/tokens per SLA |
| CI/CD Bot | Explicit owner and purpose | Least-privilege machine access, separate credential management |

Roles, effective dates, and SLAs in this exercise are **lab assumptions for practice**, not standard policy for other enterprises.

Sample events:

~~~yaml
events:
  - eventId: join-101-v1
    version: 1
    personId: test-person-101
    type: JOINER
    department: SALES
    region: VN
    verified: true
    effectiveAt: "2026-12-01T09:00:00+07:00"
  - eventId: move-102-v8
    version: 8
    personId: test-person-102
    type: MOVER
    fromDepartment: SALES
    toDepartment: FINANCE
    effectiveAt: "2026-12-03T09:00:00+07:00"
  - eventId: leave-103-v12
    version: 12
    personId: test-person-103
    type: LEAVER
    effectiveAt: "2026-12-04T18:00:00+07:00"
~~~

Do not use email or display name as the sole join key; use `personId` or a stable source ID. Timestamps must carry timezones and be evaluated against a consistent clock.

## 3. Standard Structure of a Runbook

Every runbook must contain metadata and the following sections:

| Field | Required Content |
|---|---|
| `runbookId`, `version` | Document identifier and revision |
| `owner`, `reviewer` | Accountable team and content reviewer |
| `scope` | In-scope applications, identities, and environments |
| `trigger` | Valid HRIS event, alert, ticket, or emergency order |
| `prerequisites` | Identity verification, authority, policy, approvals, connectivity |
| `safetyChecks` | Checkpoints preventing acting on wrong person, rights, or system |
| `procedure` | Concrete execution steps, inputs, and per-step outputs |
| `verification` | Readback, ALLOW/DENY access checks, SLAs |
| `failureHandling` | Retries, alerts, escalation, compensation |
| `evidence` | Correlation ID, event ID, audit trail, timestamps, outcomes |
| `closureCriteria` | PASS criteria and sign-off owner |
| `reviewCycle` | Next review date or triggers after system changes |

### Runbook Header Template

~~~yaml
runbookId: IAM-JML-OPERATIONS
version: "1.0-draft"
owner: IAM Operations
reviewer: Security Engineering
environment: sandbox
scope:
  - HRIS
  - IdP
  - CRM-SCIM
  - Finance-API
trigger: Approved lifecycle event or authorized incident
requiredEvidence:
  - eventId
  - personId
  - policyVersion
  - approver
  - correlationId
  - observedAccess
~~~

Never put tokens, passwords, or private keys directly in runbooks or tickets; record only secret manager references and non-secret evidence.

## 4. Building the RACI Responsibility Matrix

A procedure is safe only when it defines who may request, approve, execute, and verify.

| Task | HR | Manager | IAM Ops | App Owner | Security |
|---|---|---|---|---|---|
| Confirm Joiner/Leaver | A/R | C | I | I | I |
| Approve business permissions | C | A/R | C | C | C |
| Execute provisioning | I | I | A/R | C | C |
| Verify app permissions | I | C | R | A/R | C |
| Privileged access / SoD exception | I | C | R | C | A |
| Emergency disable | C | I | R | C | A |
| Reconcile residual access | I | C | R | A/R | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is a suggested lab matrix to adapt to your organization. Operators never have default authority to self-approve their own exceptions.

## 5. Joiner Runbook: Creating Identity and Granting Access

**Trigger:** valid source event for a new hire, verified, effective date reached, with mandatory approvals.

### Before Execution

1. Verify event ID, person ID, contract, HR status, `effectiveAt`, and event version.
2. Query existing accounts by stable key to prevent duplicates if email changed.
3. Compute entitlements via RBAC/ABAC; enforce least privilege and SoD checks.
4. Check sensitive role approvals and expirations if applicable.
5. Record correlation ID, policy version, and target list.

### Execution

1. Create or link identity at the IdP without granting out-of-scope rights.
2. Apply groups, attributes, and MFA/SSO conditions.
3. Send provisioning to CRM via SCIM and Finance via connector if eligible.
4. Read back user, group, and role state at every target.
5. Using a test account, verify one ALLOW action and at least two DENY actions.
6. Record per-target outcomes; close only once mandatory targets succeed.

**Stop points:** missing verification source, unresolvable duplicate identity, missing approval, or SoD violation. On connector failure, never blindly create a second account; look up by `externalId` then retry/reconcile.

**PASS:** stable identity, right account state, exact allowed access, zero out-of-scope rights, traceable audit trail.

## 6. Mover Runbook: Updating Rights Without Accumulating Entitlements

**Trigger:** HRIS updates department, role, region, or contract type.

### Pre-Grant/Revoke Diff Analysis

~~~text
before = effectivePermissions(personId)
desiredAfter = policy(verifiedCurrentAttributes, approvals)
toAdd = desiredAfter - before
toRemove = before - desiredAfter
~~~

1. Confirm the event is newer than processed state; never overwrite current data with stale events.
2. Verify identity is not in effective Leaver/suspended state.
3. Identify rights to keep, add, remove, and active valid exceptions.
4. For SoD-conflicting roles, revoke or approve exceptions before opening new privileges.
5. Execute at IdP and applications, inspecting nested groups and direct grants.
6. Test old and new sessions; ensure removed permissions cease working within SLA.

**Never assume "removed role at IdP" equals revoked permissions**: apps may cache local roles, cookies, or tokens with old claims. Runbooks must test effective API permissions.

**PASS:** final permissions match `desiredAfter`, invalid rights return DENY, zero stale accumulation across repeated Movers.

## 7. Leaver Runbook: Revoking Access and Managing Handover

**Trigger:** verified termination, contract end, or authorized emergency lock request.

### Priority-Ordered Steps

1. Verify person ID, command source, effective timestamp, and Leaver type; prevent locking the wrong user.
2. When Leaver takes effect, block new IdP logins within SLA.
3. Handle refresh tokens, access tokens, SSO sessions, and app sessions per revocation/expiry architecture.
4. Send SCIM deactivation and remove groups, roles, ACLs, and direct grants.
5. Check local accounts, VPN, PATs, SSH keys, API keys, and certificates within scope.
6. Transfer ownership of data, repositories, bots/service accounts, and assets per policy.
7. Verify new logins and old session/credential actions are denied within the approved deadline.
8. Reconcile every target, raise alerts and remediation for any residual access.

**Distinguishing disable from delete:** retaining data or inactive accounts to preserve evidence can be a valid requirement; do not rush to delete machine accounts or work records. A self-contained JWT may stay valid until `exp` if resource servers lack early revocation; the runbook must explicitly note limits and mitigations.

**PASS:** zero unauthorized access past SLA; every partial failure has an owner, deadline, and tracked evidence.

## 8. Emergency Disable Runbook

Emergency disable applies during incidents such as suspected account compromise, urgent termination, or unauthorized access detection. The primary goal is **containment**, not finishing asset handover.

~~~mermaid
flowchart TD
    A[Incident request / alert] --> B[Verify source and authority]
    B --> C[Lock identity / restrict access immediately]
    C --> D[Revoke feasible sessions, tokens, credentials]
    D --> E[Block sensitive resources / alert apps]
    E --> F[Check APIs and access logs]
    F --> G{In-scope access blocked?}
    G -->|No| H[Escalate to incident commander]
    G -->|Yes| I[Hand off to offboarding / investigation workflow]
~~~

**Safety check:** if request authority cannot be verified, do not arbitrarily lock real production accounts; escalate verification through the designated incident channel. For verified emergencies, policy may allow on-call leads to lock first and formalize approval afterward; this authority must be explicitly documented.

After containment, gather secret-free evidence, notify owners, evaluate credential rotation, and control re-enablement. Re-enable an account only after verifying subject, reason, HR state, and valid approval.

## 9. SCIM/Connector Failure Runbook

A classic failure is connector timeout after the app already applied the mutation. Never automatically assume the request did not run.

~~~mermaid
sequenceDiagram
    participant I as IAM
    participant A as SCIM App
    participant R as Reconciler
    I->>A: Create/update/deactivate
    A--xI: Timeout
    I->>R: Mark PENDING, attach correlationId
    R->>A: GET/Search by stable externalId
    A-->>R: Actual user/groups/active
    R->>R: Diff actual vs approved desired state
    R->>A: Idempotent correction if needed
    A-->>R: Applied
    R->>A: Readback and access verification
    A-->>R: Expected state
~~~

### Troubleshooting Table

| Error | Runbook Action | Closure Criterion |
|---|---|---|
| Timeout | Look up actual state before retrying | Right final state, zero duplicates |
| `429` | Backoff honoring `Retry-After` if present, cap retries | Converges within SLA or escalates |
| `5xx` | Retry with backoff, monitor target | Readback and audit succeed |
| `409` | Inspect ID/mapping conflict; never auto-merge | Right person, right account |
| `404` | Verify mapping and actual permission state | No forbidden rights left or mapping fixed |
| Schema/mapping bug | Pause risky mutations, fix, and re-test | No wrong user or entitlement changed |
| Single target fails | Record partial failure, alert owner | Remediation and target verification done |

Retries require budgets, limits, and dead-letter/escalation on failure. Never loop infinitely or re-grant access when the source is already Leaver.

## 10. Reconciliation and Residual Access Detection Runbook

Reconciliation uses current policy and live inventory to detect orphan accounts, outdated groups, direct grants, or unowned service accounts.

~~~text
expected = policy.calculate(authoritativeIdentityState, approvedExceptions)
actual = inventory.effectiveGrants(idp, apps, localRoles, directACLs)

unexpected = actual - expected
missing = expected.required - actual
orphanAccounts = inventory.activeAccounts - expected.authorizedActiveAccounts
~~~

### Procedure

1. Collect timestamped snapshots from HRIS, IdP, apps, and service identity inventories.
2. Verify connectivity/pagination so missing data is never misread as "no permissions."
3. Compute `unexpected`, `missing`, SoD checks, and expired entitlements.
4. Prioritize: residual admin rights, active Leavers, sensitive data rights, standard business rights.
5. Open tickets with owners and evidence; dangerous access requires containment per policy.
6. Apply approved changes, read back, and test live APIs.
7. Close findings only after checking live access, not merely connector success.

An inactive account holding archived data is not automatically wrong; distinguish **accounts retained for compliance** from **active access paths still usable**.

## 11. Service Account and Machine Identity Runbook

Service accounts, CI/CD bots, and workload identities cannot be managed identically to employees. A dedicated runbook must cover owner, business purpose, approved rights, allowed environments, authentication method, expiry, rotation, and owner Mover/Leaver handling.

Illustrative procedure when a bot owner departs:

1. Look up all service principals, repos, deployment secrets, and integrations owned by that person.
2. Assign a qualified new owner; approve the handover and maintain the audit trail.
3. Revoke the departing user's access to vaults, CI/CD, and management consoles.
4. Rotate secrets/keys if required by policy or known exposure; update authorized consumers.
5. Test that the bot works cleanly with new credentials and verify old credentials fail.
6. Reconcile unowned service identities and establish periodic access review cycles.

Never automatically delete a service account running critical jobs simply because its owner left; base disposition on service dependencies.

## 12. Operational Checklist Template

Copy the checklist below into test tickets:

~~~markdown
### IAM Operation Checklist
- [ ] Event/request valid; ID and version accurate
- [ ] Exact `personId` and current authoritative state verified
- [ ] `effectiveAt` and timezone checked
- [ ] RBAC/ABAC, approvals, and SoD evaluated
- [ ] Target list and accountable owners identified
- [ ] Executed in IdP and SCIM/APIs within scope
- [ ] Read back accounts, groups, direct grants per target
- [ ] Tested ALLOW and DENY at API/PEP
- [ ] Old sessions/tokens/credentials handled per SLA
- [ ] Partial errors/retries have remediation tracked
- [ ] Service account/asset ownership handed over if needed
- [ ] Audit trail and `correlationId` complete, zero secrets logged
- [ ] Authorized reviewer confirms closure criteria
~~~

If a step does not apply, mark `N/A` with justification. Never mark items complete by default without verification evidence.

## 13. Drill Scenarios and Runbook Test Criteria

| ID | Drill Scenario | Expectation |
|---|---|---|
| RB01 | Valid Joiner | Exact Sales VN rights, zero admin rights |
| RB02 | Duplicate Joiner | One identity, no duplicate entitlements |
| RB03 | Mover Sales → Finance | Sufficient Finance rights, Sales rights revoked |
| RB04 | Scheduled Leaver | New logins and old rights blocked on time |
| RB05 | Emergency Leaver | Containment and escalation work properly |
| RB06 | SCIM timeout after success | Lookup, retry, and reconcile create no duplicates |
| RB07 | Stale Mover arrives after Leaver | Does not restore old permissions |
| RB08 | Old token/session still valid | Detected or blocked per SLA |
| RB09 | Bot owner departs | Valid new owner assigned, old user's access removed |
| RB10 | Target app unreachable | Reports partial failure, does not fake success |
| RB11 | Local role persists after group removal | Reconciliation flags residual access |
| RB12 | Missing audit log or leaked secret | Fails closure criteria; requires fix |

A runbook is **usable** when someone who did not author it can run a scenario with clear inputs, recognize stop/escalation points, verify target access, and record evidence. Do not grade only "completed all steps"—grade the security outcome.

## 14. Post-Drill Report Template

~~~markdown
# IAM Runbook Drill Report

Runbook ID / Version:
Date / Environment:
Executor / Approver:
Event IDs / Correlation IDs:
Policy version:

| Case ID | Trigger | Expected | Actual | ObservedAt | Evidence | Status |
|---|---|---|---|---|---|---|
| RB01 | JOINER | Sales VN ALLOW, Export DENY | ... | ... | ... | ... |
| RB03 | MOVER | Finance ALLOW, Sales DENY | ... | ... | ... | ... |
| RB04 | LEAVER | Sign-in DENY | ... | ... | ... | ... |

Findings:
- Severity / owner / action / due date / verification:

Lessons learned:
- Unclear steps:
- Automation opportunities:
- Monitoring gaps:

Review approval:
~~~

Never include secrets, OTPs, or real tokens in evidence. For unresolved bugs, record exact status and owner rather than marking PASS.

## 15. Project Acceptance Criteria

Self-evaluate submissions using these criteria:

| Criterion | Max Points | Passing Condition |
|---|---:|---|
| Runbook has complete metadata, owner, trigger, conditions, scope | 15 | Easy to locate and accountability is clear |
| JML has stop points, accurate grant/revocation | 25 | Joiner/Mover/Leaver follow least privilege and source state |
| Error handling and retry/replay safety | 15 | Zero duplicates, no stale grant resurrection |
| Effective access checks | 15 | Readback and live ALLOW/DENY testing |
| Service accounts and handover | 10 | Owners, secret rotation, and continuity checks |
| Audit, evidence, escalation | 10 | Full traceability and zero leaked secrets |
| Drill and findings report | 10 | PASS/FAIL results and remediation plans |
| **Total** | **100** | **Passing at 80 points with zero unresolved critical revocation errors** |

Point values are a study rubric; production thresholds are set by organizational policy. Flaws like letting a Leaver regain access, bypassing privileged approvals, or locking the wrong person must be fixed before considering a runbook safe, regardless of total score.

## 16. Self-Assessment Questions

1. Why does SCIM `active=false` not prove all access has been revoked?
2. When a stale Mover arrives after a Leaver, what data does the runbook use to block re-granting access?
3. Must a service account be deleted immediately when its owner departs? Why or why not?
4. If an application times out after creating a user, what is the safe next step?
5. What evidence permits closing a sensitive permission revocation request?
6. When an old JWT remains valid, what limitations and mitigations must the runbook describe?
7. Who is authorized to approve SoD exceptions, and why must the executor not self-approve?

**Conclusion:** A great IAM runbook does more than help ops teams walk through Joiner–Mover–Leaver steps. It must guide staff to **make sound decisions, apply exact access, catch integration failures, eliminate residual permissions, and prove outcomes via auditing/readback**. This is essential to keep the identity lifecycle consistent and auditable.
