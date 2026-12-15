# Access Review Completed

## 1. Purpose of the Pre-Production Check

In a Privileged Access Management (PAM) system, an access review is the systematic confirmation that **the right identity holds the right permissions, on the right resources, for the right purpose, and for the right duration**. Outcomes must drive accountable decisions: retain access, reduce access, revoke access, or approve a time-bound exception per policy.

The "Access review completed" checklist item is marked only when decisions have corresponding execution and verification evidence. An exported account list, an "approved" email, or holding a meeting is not enough to prove completion.

For example, an operator is permitted to open SSH sessions to a payment server via PAM. Control remains incomplete if that person also holds a personal SSH key allowing direct login and unrestricted `sudo`. A review looking only at PAM portal user groups misses this real access path.

This lesson places access review at the PAM production go-live gate. Learners need to be able to:

- Define complete scope across human, service, and vendor privileges.
- Reconcile requested permissions against effective permissions in PAM and targets.
- Record clear decisions, assign remediation, and verify post-change permissions.
- Distinguish a fully executed review from one approved merely on paper.
- Assemble an evidence package usable by production approvers, auditors, and incident responders.

Timestamps, system names, counts, and thresholds in examples below are illustrative data. Organizations must set timelines, risk levels, and exception authorities per their own policy.

## 2. Review Effective Permissions, Not Just Accounts

### 2.1. The Review Unit Is an Access Relationship

One account can hold many permissions across many resources. Thus, the decision unit should represent at least:

```text
Identity -> Permission or role -> Resource -> Grant path -> Conditions
```

Conditions may include environment, duration, approval requirements, MFA, command limits, or requiring session recording via PAM.

Example:

```text
Identity: operator-017
Permission: execute service restart runbook
Resource: payment-prod server group
Grant path: ops group -> JIT-eligible role -> PAM session
Conditions: ticket approval; max 45-minute activation; session recorded
```

This differs from standing `root` rights on the same server group. Reviewers must decide at sufficient granularity to tell those two cases apart.

A sheet saying "keep account operator-017" does not say whether to keep secret-read rights, vault policy edits, approving others' requests, or direct logins.

### 2.2. Effective Permissions Can Come from Many Paths

Sources commonly requiring reconciliation include:

- Direct grants to user or machine accounts.
- Group memberships, including nested groups and synced directory groups.
- Target-side roles, policies, inheritance, and conditions.
- Secret or credential access rights in the vault.
- Active SSH keys, certificates, tokens, and identity federation mechanisms.
- JIT-eligible permissions and currently active permissions.
- Permissions on connectors, runners, or automation systems usable for privileged tasks.

Effective permissions cannot be deduced merely by summing role names. Policies can contain conditions, boundaries, or deny rules changing outcomes. Reviews must rely on how target systems evaluate access, combining config data and appropriate checks.

If the same permission arrives via two paths, revoking one path does not prove access is gone. Document all discovered grant paths and verify final effective state.

### 2.3. JIT/JEA Still Require Access Review

Just-in-Time (JIT) bounds activation duration. Just Enough Administration (JEA) bounds allowed admin tasks. Both support least privilege yet do not replace reviews.

Someone eligible to activate an admin role still holds an access capability requiring recertification. Anyone managing JEA definitions can widen command or task scopes. JIT approvers hold power affecting others' access paths.

Therefore, concluding "no privileges exist because no one has JIT active right now" is incomplete in scope. Review eligible rights, active rights, approvers, and anyone able to alter control policies.

## 3. Minimum Scope of a Review Cycle

Scope must be locked before sending approval requests. For PAM entering production, map identities, resources, and control layers to avoid checking only the PAM UI.

| Scope Group | Permissions to Inspect | Decision Question |
|---|---|---|
| Admins and operators | Target rights, session launch, credential read, JIT eligibility | Does current duty need this access, and to what level? |
| Service accounts, workloads, pipelines | Machine rights, secrets, tokens, deploy/config rights | Which workload uses it, who owns it, and can access be abused out of flow? |
| Vendors | Support access, permitted assets, schedules, expiration controls | Are contract and support needs still valid? |
| Emergency accounts | Break-glass, unlock or fallback credential retrieval | Who may use it, under what conditions, and who reviews post-use? |
| PAM platform admins | Policy edits, admin creation, vault/connector/audit configs | Can they self-grant rights, drop controls, or tamper with evidence? |
| Approvers and reviewers | Approving requests, exceptions, certifying others' rights | Are conflicts of interest or self-approvals possible? |
| Non-PAM paths | Direct logins, local accounts, old keys/tokens, other admin paths | Do any paths bypass PAM policy? |

The matrix must bind to specific production resources: servers, databases, network gear, cloud environments, container platforms, or sensitive apps in rollout scope.

Never limit review to accounts already onboarded to the vault. If rollout goals cover governing all admin access to a resource group, un-onboarded accounts must also be inventoried and decided upon.

### Cases Requiring Clarification

- **Shared accounts:** identify permitted users or groups, per-use accountability mechanisms, and access bounds. Having an owner does not automatically justify shared usage.
- **Unowned accounts:** lack an accountable party to recertify need; place in remediation backlog rather than auto-marking retain.
- **Departed staff or expired vendor contracts:** reconcile access state, credentials, and sessions; disabling the source account may leave granted downstream access active.
- **Quiet service accounts:** check batch schedules, monthly jobs, DR, or app dependencies. Low interactive logins do not prove an account is unneeded.
- **Multi-identity accounts:** link organizational identity to target accounts, aliases, and machine principals to prevent duplicate or skipped reviews.

## 4. Who May Make and Confirm Decisions?

A trustworthy review separates accountability for business need, technical scope, execution, and risk acceptance.

| Role | Primary Responsibility | Boundary to Maintain |
|---|---|---|
| App/resource owner | Confirm business need and access scope for their resources | Never approve on behalf of another resource's owner |
| HR or business unit manager | Confirm job role, employment status, or support need | Do not assume sufficient technical context to certify all low-level rights |
| Service account owner | Confirm workloads, dependencies, and minimal needed rights | Never just confirm "app runs" to keep all permissions |
| PAM/IAM or target ops team | Supply data and execute approved decisions | Never self-certify need for admin rights they hold |
| Verifier | Reconcile post-change state against decisions | Must meet policy-required independence |
| Risk acceptor | Decide exceptions within delegated authority | Never substitute via technical team ticket |
| Production gate lead | Evaluate evidence package and checklist disposition | Never turn missing evidence into PASS to meet dates |

Every role does not require a separate person in every organization. However, conflicts of interest and separation of duties must be handled. Users able to self-grant or edit PAM logs need appropriate independent review controls.

If a reviewer is also the beneficiary of the permission, route the decision to an authorized delegate. If an approver is unresponsive, escalate per process; never interpret silence as approval.

## 5. Preparing Input Data and Evidence

### 5.1. Capture Timestamped, Sourced Snapshots

Each review cycle needs an ID, scope, snapshot time, decision time, and final verification milestone before production.

Example:

```text
Review ID: AR-PAM-PROD-027
Scope: payment-prod and PAM admin rights serving payment-prod
Input snapshot: S0, timestamp T0
Dataset version: inventory-r17
Accountable lead: payment-prod scope owner
Final verification milestone: T1 prior to production gate
```

Data sources may include asset inventories, identity systems, target entitlements, PAM/vault configs, key/token lists, HR and contract data, usage logs, and change tickets.

Secret values are unnecessary for reviewing permissions. Usually credential IDs, credential types, owners, usage rights, expirations, and management/rotation states suffice.

### 5.2. Reconcile Coverage Before Computing Completion Rates

Be able to answer:

1. Does the resource list in review match approved production scope?
2. Which sources supplied identities and effective rights on those resources?
3. Were any sources unreachable, paginated/truncated, export-errored, or stale?
4. To what extent were inherited rights and non-PAM paths reconciled?
5. Are any records missing owners, resources, or clear permission meanings?

A 100% approval rate on an export missing half the targets does not prove a complete review. Where policy permits sampling for certain activities, state sample scope and conclusion limits explicitly; never use samples to claim every relationship was recertified.

### 5.3. Usage Data Informs Decisions, Not Replaces Them

Last-used dates, JIT activation frequency, or executed commands help spot excess privilege. However:

- Observed usage does not prove usage is legitimate.
- Absence of logs does not prove rights aren't used; log sources may be missing.
- Zero usage in an observation window may not warrant revoking DR or rare-job accounts.
- Old tickets do not prove someone still holds that duty today.

Accountable parties must combine usage evidence with current business need and least privilege scope.

## 6. Four Decisions That Must Be Explicitly Recorded

### 6.1. Retain — RETAIN

Retain when the owner confirms current need, privilege level fits, and controls satisfy policy.

Rationale should be specific, e.g.: "Ops on-call must run service recovery runbooks on payment-prod; keep JEA access to approved task set with ticket-based JIT activation." "Still needed" or "always had it" does not let approvers verify least privilege.

Retained rights still need a next review date or re-review trigger event. Retain never means an indefinite grant.

### 6.2. Reduce — REDUCE

Reduce when need persists yet current access exceeds requirement. Approaches include:

- Shifting standing admin rights to JIT eligibility.
- Narrowing resources, environments, or task sets.
- Replacing general `root` with an appropriate role or JEA mechanism.
- Allowing controlled session launch without direct credential reading.
- Stripping policy-edit or request-approval rights outside duties.

Decisions must state both what gets removed and what stays. Writing only "reduce access" leads executors and verifiers to interpret differently.

### 6.3. Revoke — REVOKE

Revoke when need ends, identity is invalid, or policy forbids keeping the permission.

Specify target objects to revoke: entitlements, group memberships, JIT eligibility, credentials, tokens, keys, or alternate grant paths. Also assess active sessions and remaining access post-change.

Removing a PAM role assignment might not drop local server permissions. Changing a password might not kill an issued token. Revocation effectiveness depends on specific mechanics, so conclusions must rely on actual target-path state and evidence.

### 6.4. Time-Bound Exception — EXCEPTION

Exceptions are valid only when policy permits and an authorized party accepts risk. Records need:

- Specific identity, permission, and resource exempted.
- Why standard controls cannot be met yet and residual risk.
- Accountable owner and properly authorized approver.
- Compensating controls, proof they operate, and their limits.
- Expiration date, remediation plan, and due-date tracking.
- Conditions triggering early revocation or incident handling.

Example: a service account temporarily keeps broad rights because the app has not split roles yet. The exception may require restricting source networks, vaulting credentials, and dedicated monitoring—yet those controls do not make broad rights into least privilege. Residual risk must be stated honestly.

"Will add MFA later," "waiting on vendor," or "ticket opened" merely describe unfinished work. They do not automatically constitute an approved exception.

## 7. Process to Complete Review Before Production Gate

```mermaid
flowchart TD
    A[Lock scope and snapshot] --> B[Reconcile effective permissions and owners]
    B --> C[Review and record decisions]
    C --> D[Execute changes or handle exceptions]
    D --> E[Verify state and remaining access]
    E --> F[Reconcile changes from snapshot to production gate]
    F --> G{Sufficient evidence and policy met?}
    G -->|Yes| H[Approve access review outcome]
    G -->|No| I[Hold status and assign remediation]
    I --> D
```

### Step 1 — Lock Scope and Exit Criteria

Define resource sets, identities, permission types, data sources, owners, and approvers. Lock PASS conditions, exception eligibility, verifier independence, and handling for post-snapshot changes.

If a resource group is out of rollout scope, record the exclusion rationale. If a permission type truly does not apply, record N/A with evidence and confirmation. Never use N/A to mask uncollected data.

### Step 2 — Normalize and Reconcile Data

Map source identities to target accounts, identify owners, aggregate grant paths, and determine effective access. Deduplicate records while keeping full traceability.

Clarify items missing owners, role meanings, or grant origins before concluding. If missing data impacts scope, log the gap and assess impact on the production gate.

### Step 3 — Route Review to the Right People

Reviewers must see identity, resource, current permissions, grant path, controls, relevant usage evidence, and decision choices.

Never send a list of usernames asking to "approve all." For sensitive rights, state real capabilities clearly—like reading secrets, editing policies, administering assets, or touching logs—instead of cryptic role codes.

### Step 4 — Record Decisions and Assign Execution

Every in-scope relationship needs a decision, rationale, decision-maker, and timestamp. REDUCE or REVOKE decisions need assignees, due dates, and change links.

An internal review record may follow an illustrative state model:

```text
IN_REVIEW -> DECIDED -> IMPLEMENTED -> VERIFIED -> CLOSED
```

This is a workflow design state model, not mandatory PAM product state names. For RETAIN, IMPLEMENTED may require no config change, yet still requires reconciling active rights against the retain decision. For exceptions, verify conditions and compensating controls before closing via the exception workflow.

### Step 5 — Execute Controlledly and Check Dependencies

Feed changes into proper operational change workflows. For machine accounts, map dependencies before revoking or narrowing to avoid unexpected outages.

If staging tests or phased rollout are needed, document plans and verification criteria. Availability needs can shape execution sequencing, yet never excuse skipping review decisions or keeping broad access indefinitely.

If a change breaks things and triggers rollback, document restored permissions and re-evaluate review state. Never keep a record marked VERIFIED after rolling back to old permissions.

### Step 6 — Verify Permissions Post-Execution

Verifiers reconcile post-change state against decisions. Depending on permission type, evidence may include:

- Target-side role assignments, group memberships, and permissions post-change.
- JIT eligibility, activation limits, and approval flows.
- State of related keys, tokens, credentials, and sessions.
- Effective access checks or permitted task tests in approved test conditions.
- Logs proving changes or checks ran on the right targets.

For REDUCE, verify both sides: needed tasks still work and out-of-scope capabilities are gone. For REVOKE, confirm none of the targeted grant paths remain.

Never run destructive commands in production just to prove revocation. Use config data, permission evaluators, non-disruptive checks, or suitable test environments. Document method limits if full behavior wasn't tested live.

### Step 7 — Reconcile Changes from Snapshot to Sign-Off

Reviews can span multiple days. Permissions, staff, and assets can change after T0. Before closing at T1, collect or reconcile interim changes and bring relevant updates into final decisions.

Organizational measures may include freezing permission changes during an approved window or routing all changes through controlled change review for deltas. Pick what fits operations; never assume live systems stand still during review.

If a new account enters an admin group after the group was approved, that new account's access must be handled. Approving an old roster does not automatically cover new members.

### Step 8 — Finalize Results, Evidence, and Next Cycle

Authorized leads inspect coverage, decisions, execution, verification, exceptions, and deltas through T1. Packages must trace from any permission to its decision and evidence.

Record closure date, effective scope, accepted exceptions, and next review date. Schedule or define re-review triggers for role transfers, offboarding, vendor contract ends, incidents, or major system changes.

## 8. Sample Records and Evidence Packages

### 8.1. Record for a Reduce Decision

The example below illustrates review record fields only; it is not config to apply directly to PAM.

```yaml
reviewId: AR-PAM-PROD-027
recordId: AR-027-042
snapshotId: inventory-r17
principalRef: operator-017
resourceRef: payment-prod
currentAccess:
  entitlementRef: unrestricted-admin
  grantPaths:
    - direct-local-group
    - pam-standing-role
decision: REDUCE
approvedAccess:
  entitlementRef: payment-approved-runbooks
  mode: JIT_JEA
  maxActivationMinutes: 45
  approvalRequired: true
  sessionRecordingRequired: true
reason: Only needs to run approved operational runbooks
decisionOwnerRef: payment-resource-owner
decisionEvidenceRef: evidence/AR-027-042/approval
implementation:
  changeRef: CHG-0842
  executorRef: pam-operator-006
  state: IMPLEMENTED
verification:
  verifierRef: independent-reviewer-003
  state: VERIFIED
  evidenceRefs:
    - evidence/AR-027-042/target-entitlements-after
    - evidence/AR-027-042/pam-policy-after
    - evidence/AR-027-042/effective-access-check
nextReviewRef: review-calendar/payment-prod
```

In real records, add timestamps for decision, execution, verification, policy version, and review deadline in a unified time format. Evidence references must point to managed objects with proper read rights and retention periods.

The record above must prove both `direct-local-group` and `pam-standing-role` were addressed. Changing only the PAM role while unrestricted local group membership stays leaves REDUCE unverified.

### 8.2. Handover Package Components

A package can organize into six information groups:

1. **Scope and sources:** assets, permission sets, data sources, snapshot time, exclusion criteria, reconciliation results.
2. **Decisions:** per-relationship records, rationales, reviewers, approvers, timestamps.
3. **Execution:** applied changes, executors, tickets, final states including any rollbacks.
4. **Verification:** post-change states, check methods, verifiers, outcomes.
5. **Exceptions:** risk acceptance records, compensating controls, expirations, remediation owners.
6. **Conclusion:** T0-to-T1 deltas, remaining summary, sign-off owner, next review schedule.

Protect the evidence package as sensitive privilege-structure data. Restrict viewing or editing to authorized parties. Keep passwords, private keys, tokens, unnecessary session data, and excess PII out of summary reports.

Checksums or versioning can help spot altered data. Yet checksums alone do not prove who approved or that source data was complete; combine with provenance, access controls, and proper record history.

## 9. PASS, Conditional, and HOLD Criteria

Conclusion names below are illustrative terms for a review gate. Formal organizational process sets exact names and authorities while preserving clear meanings.

| Conclusion | Conditions | How to Record in Checklist |
|---|---|---|
| PASS | Complete scope; valid decisions for all rights; execution verified; no open exceptions affecting outcome | Mark complete with review ID, scope, and closure evidence |
| Conditionally complete | Only policy-allowed exceptions remain; accepted by right authority; compensating controls verified; bounded with owner | Mark explicitly conditional with exception refs; use only if production gate allows |
| HOLD | Incomplete scope, decisions, execution, verification, or invalid exceptions; mandatory condition unmet | Keep checklist item failing and assign specific remediation |

Never use "conditionally complete" when policy requires closing all exceptions pre-production. Nor use exceptions to waive a prohibition the approver lacks authority to exempt.

A review cycle can finish procedurally yet conclude unfit for production. Reports must separate two truths: how far review work progressed and whether current permission state passes the deployment gate.

### Pre-Closure Evidence Checklist

- [ ] Resource scope, identities, and permission relationships reconciled against authoritative sources.
- [ ] PAM, target-side, and non-PAM paths reviewed per deployment scope.
- [ ] Every record has an owner, right reviewer, clear decision, and current rationale.
- [ ] PAM admin rights, approvers, machine accounts, vendors, and break-glass covered.
- [ ] All REDUCE/REVOKE decisions executed and verified, or handled under gate-permitted exception processes.
- [ ] Retained rights reconciled against approved permission levels and conditions.
- [ ] Sessions, tokens, credentials, and multiple grant paths evaluated when confirming revocation.
- [ ] Active exceptions properly authorized, bounded, owned, with verified compensating controls.
- [ ] Deltas from snapshot to closure milestone reconciled and handled.
- [ ] Authorized owner signed off; evidence retrievable; next review schedule or triggers defined.

## 10. Measuring Progress Properly to Avoid False Completion

Track decision rate and verified-remediation rate separately. They answer two different questions.

```text
Decision rate
  = permission relationships with valid decisions
    / total reconciled in-scope permission relationships

Change verification rate
  = decisions requiring change that are executed and verified
    / total decisions requiring change
```

Define counting rules before reporting: one record per effective access vs. per grant path, deduplication rules, and handling post-snapshot additions. Never shift denominators mid-cycle without explanation.

If a denominator is 0, record N/A or explain appropriately instead of dividing or defaulting to 100%. For instance, zero change decisions makes the second metric N/A, yet scope completeness and retain decisions still need proof.

Other helpful metrics include records missing owners, unclear effective permissions, overdue decisions, soon-to-expire exceptions, and unreviewed new changes. Never average them into one score that hides a critical toxic permission.

Even at 100% rates, evaluate mandatory rules and risk levels. A single account able to edit audits and self-grant privileges can justify keeping the gate at HOLD if policy forbids it.

## 11. Practice Scenario: Fully Approved Yet Unready to Close

A deployment team reviews 240 reconciled permission relationships in `payment-prod`. Decisions:

| Decision | Count | Evidence Needed to Close |
|---|---:|---|
| RETAIN | 160 | Current need and effective rights match decision |
| REVOKE | 50 | Targeted rights and access capabilities handled and verified |
| REDUCE | 22 | New rights fit need and excess scope removed |
| EXCEPTION | 8 | Authorized approval, expiration, owner, compensating controls verified |
| Total | 240 | Complete reconciliation of records and conclusions |

All 240 records have decisions. Of the 72 decisions requiring changes, 71 are verified. One machine account had its role removed, yet an issued token retains access under active conditions; the team has not verified when that capability ends.

At this point:

```text
Decision rate = 240 / 240 = 100%
Change verification rate = 71 / 72 ≈ 98.6%
Access review gate conclusion = HOLD
```

The reason for HOLD is an unverified revocation. "Role removed" cannot substitute. The team must inspect the target system's token validity mechanics, execute approved remediation, and retain verification evidence. If choosing to wait out expiration, prevent new token issuance and prove real invalidation; until then, the record fails revocation criteria.

Once that record is verified, the team must still reconcile deltas through T1 and inspect the 8 exceptions. If policy allows them and all conditions pass, conditional completion can be proposed. If the gate requires zero exceptions, status stays HOLD until fully resolved.

Self-assessment questions for the scenario:

1. If counting only accounts instead of permission relationships, which decisions could be hidden?
2. If a token expired yet the principal still has a path to fetch a fresh token, can the REVOKE record close?
3. If a machine account's owner changed teams after the approval date, who must reconfirm accountability?
4. If an exception expires before production launch day, how must review records update?
5. If an admin key outside PAM turns up post-snapshot, why is the old 100% rate no longer sufficient?

Answers should center on effective access and evidence at closure: covering all access paths, confirming true owners, addressing residual access capabilities, and re-evaluating altered conditions.

## 12. Common Mistakes When Checking the Box

| Misstep | Consequence | Proper Practice |
|---|---|---|
| Sending "approve all" email on an account list | Unclear rights, assets, and retain rationale | Review by permission relationship with decision context |
| Letting beneficiaries sign off their own access | Missing conflict-of-interest control | Route to proper reviewers and approvers |
| Inspecting only PAM users | Misses target rights, machine accounts, bypass paths | Reconcile multiple sources across production scope |
| Closing record upon filing revocation ticket | Pending work treated as completed work | Close only with execution and verification evidence |
| Dropping one role assignment and claiming zero access | Access persists via groups, keys, tokens, or other paths | Verify effective access and related capabilities |
| Using low usage as sole reason to revoke machine accounts | Risks breaking batch jobs or DR | Confirm workloads, dependencies, and needs with owner |
| Leaving exceptions without expiration dates | Broad privileges become permanent | Set expirations, owners, compensating controls, expiry actions |
| Skipping review of post-snapshot changes | Approval package diverges from live state before go-live | Reconcile deltas up to closure milestone |
| Treating password change as revoking all access | Active sessions, tokens, or keys may stay valid | Check lifecycles of every access mechanism |
| Marking PASS based on high average rates | Severe risks can hide underneath | Enforce mandatory criteria and review every critical gap |

## 13. Result Statement Template for Production Handover

A good conclusion is specific enough for others to audit its scope and conditions. Example:

> Access review AR-PAM-PROD-027 covered permission relationships for payment-prod and related PAM admin rights per inventory-r17, with deltas reconciled through T1. Retain, reduce, and revoke decisions have been verified per records. Eight time-bound exceptions remain approved per policy with verified compensating controls. Recommend "Conditionally complete" for the access review item; exception register, evidence, and next review schedule are referenced in the handover package.

If failing, specify missing data, e.g.: "HOLD due to unverified revocation effectiveness for one machine account; owner and deadline tracked in record AR-027-118." Avoid vague phrasing like "mostly done."

Signing off access review closes only one checklist item. Deployment approvers must still weigh all related gates. Access review holds value when recipients can trace every decision to actual permission state, see remaining exceptions, and know who owns the next review cycle.
