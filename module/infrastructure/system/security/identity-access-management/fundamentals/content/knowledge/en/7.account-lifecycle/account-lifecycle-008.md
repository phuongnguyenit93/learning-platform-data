# Dormant account: managing inactive accounts

## Lesson objectives

After this lesson, you will be able to:

- Distinguish inactive accounts from locked accounts, orphaned accounts, and accounts no longer needed.
- Select appropriate activity signals and detection conditions for user accounts, privileged accounts, and workload identities.
- Design workflows for detection, verification, alerting, disabling, access revocation, and account recovery.
- Explain why disabling in the identity system is insufficient to terminate sessions, tokens, and access across every application.

This lesson belongs to the **Account lifecycle** chapter of the IAM platform. Dormancy is part of account and permission lifecycle management: the identity still exists in the system, yet the organization must determine whether that identity's access permissions remain necessary.

## 1. What is a dormant account?

A **dormant account** is an account with no policy-recognized activity within a defined timeframe. Upon detecting a dormant account, the organization must review the need to retain the account, existing permissions, and appropriate handling measures.

For example, an enterprise specifies that employee accounts without valid activity for 60 days enter a review list. An employee's account remains enabled and still belongs to a source-repository access group, yet has no valid activity for 75 days. That account is a dormancy candidate under that policy.

The 60-day figure here is an illustrative assumption. Actual thresholds depend on account type, work cycles, risk level, data quality, and organizational policy.

Dormancy alone does not answer the following questions:

- Is the account owner still employed or under contract?
- Are they on extended leave or only using the system seasonally?
- Is the account being used by a program via an API key?
- Are there live application sessions unseen by the central sign-in system?
- Are the account's admin privileges still needed, even if the account has activity?

Therefore, distinguish **inactivity signals**, **conclusions about business need**, and **access-handling decisions**.

### Easily confused concepts

| Concept | Meaning | Relationship to dormant accounts |
|---|---|---|
| Dormant account | No valid activity within the policy window | An activity evaluation result, not yet a conclusion to delete |
| Disabled account | Account blocked by a system's mechanism | An enforcement state; a disabled account may still have records and permissions elsewhere |
| Locked account | Account locked, typically by a protective condition like repeated auth failures | May be only a temporary lock; does not prove dormancy |
| Orphaned account | No longer tied to a valid principal or accountable unit | May still generate activity, e.g., a job reusing a departed employee's credentials |
| Never-used account | Provisioned but with no evidence of use | Requires dedicated policy for activation wait time and data quality |
| Expired account | Reached an assigned expiration date | Must be processed per expiration, even if activity is occurring |

An account may belong to multiple categories simultaneously. A contractor account whose contract ended, lacking a sponsor, and with no logins for months can be expired, orphaned, and dormant at once.

**Confirmed offboarding or contract-end events must follow corresponding revocation workflows, not wait for dormancy thresholds.** Dormancy adds a control layer for overlooked accounts or accounts lacking clear ongoing need.

## 2. Why do inactive accounts still pose risks?

An unused account can still hold passwords, recovery methods, API keys, access groups, roles, and application sessions. If the account can still authenticate or holds valid credentials, it remains an access path.

For example, a long-unused collaborator account still belongs to a customer-data reader group. If credentials leak, attackers can use those permissions. The owner not signing in for months does not make access rights disappear.

Common risks include:

- **Lingering permissions:** rights from old projects or roles persist after the need has ended.
- **Lightly monitored credentials:** owners rarely check alerts or notice anomalous activity.
- **Forgotten access paths:** SSO accounts were blocked, yet local accounts, SaaS sessions, or personal access tokens remain usable.
- **Unclear accountability:** accounts lacking clear owners slow verification and incident response.
- **Excess privileges:** accounts used occasionally to read documents still keep unnecessary admin roles.

MFA reduces certain account-takeover risks, yet does not answer whether an account should keep its permissions. A dormant account with MFA still requires review.

The principle of least privilege applies to both **permission scope** and **permission duration**. Never retain a permission indefinitely merely because it was once validly granted.

## 3. Define activity before setting thresholds

A common mistake is grabbing a column named `last_login` and treating it as the whole truth. First understand what that column records, in which system, and with what lag.

### 3.1. Which activity is meaningful?

| Signal | May indicate | What cannot be concluded yet |
|---|---|---|
| Successful interactive login | One successful user authentication occurred | That the person still has business need, or all current rights are required |
| Failed login | Someone or a client tried authenticating | That the owner is legitimately using it |
| Successful business request in app | Resource usage occurred under that identity | That activity was definitely by the owner rather than automation or an attacker |
| Automated token refresh | A client maintains access capability | That the user is actively working with the app |
| API key or workload credential use | Credential was used for a request | That the owner is still employed or all other credentials of that identity are needed |
| Admin profile edit or password reset | Administrative operation occurred on the account object | That the owner resumed using it |
| HR or contract record | Organizational relationship status and relevant dates | Actual access activity in individual apps |

**Failed logins must never auto-reset the valid-activity counter.** Doing so lets external password-guessing traffic keep a dormant account marked "active."

Successful logins also do not mean legitimate activity. When compromise signals appear, shift to incident response; never auto-restore an account to normal simply because new events arrived.

An example of field semantics: Microsoft Graph documents `lastSignInDateTime` as the most recent interactive sign-in attempt, whether successful or failed; `lastSuccessfulSignInDateTime` records successful sign-ins, including interactive and non-interactive. Never infer activity types from field names alone. See [Microsoft Graph signInActivity documentation](https://learn.microsoft.com/en-us/graph/api/resources/signinactivity?view=graph-rest-1.0).

### 3.2. Separate user activity from background activity

Suppose an email app auto-refreshes tokens daily, yet the employee has not opened the app in three months. If policy treats every token refresh as proof the user is active, the account may never enter review.

Conversely, a user holds a long SSO session and still works legitimately inside the app. Looking only at the last password entry might misidentify them as dormant.

A good data model should distinguish:

- `last_interactive_success_at`: most recent successful interactive authentication.
- `last_noninteractive_success_at`: most recent successful non-interactive authentication activity.
- `last_business_activity_at`: policy-accepted business actions.
- `last_failed_auth_at`: failed authentication, for investigation and attack detection.
- `last_credential_use_at`: activity of a specific credential, if data sources support it.

Policy selects appropriate signals per account group. Never collapse them into one timestamp that erases event provenance.

### 3.3. Missing data differs from no activity

A `null` value can mean many things: the account was never used, the system did not collect that event type, historical data was not backfilled, or the collection connector is failing.

Before concluding 60 days of inactivity, verify whether data covers those full 60 days. If an app was connected 10 days ago without reliable history, you cannot deduce the user was absent for 60 days.

Evidence quality can be categorized as:

| Quality | Example | Handling direction |
|---|---|---|
| Sufficient to evaluate | Data from required sources, full observation window, lag within limits | Apply detection rules |
| Insufficient history | Account imported from legacy system, ambiguous timestamp | Verify or supplement history |
| Source interrupted | Connector stopped receiving events | Pause automated dormancy conclusions and alert operations |
| No owner | Unable to locate accountable person | Route into orphan-account verification, do not auto-exempt |

Do not substitute `created_at` for last activity on every account with a blank timestamp. Creation time is only useful for "never-activated" policies when sufficient evidence shows the system observed the account since provisioning.

## 4. Building policies by identity group

An enforceable policy must answer at least:

1. Which account types and system scopes does it apply to?
2. Which signals count as valid activity?
3. How long without activity before review begins?
4. What level of evidence and data freshness is required?
5. Who verifies need, receives notices, and owns remediation?
6. When are permissions restricted, accounts disabled, credentials revoked, or records deleted?
7. Until when are exceptions valid, and how are they reviewed?
8. What are recovery conditions?

### Illustrative internal policy example

Suppose an organization selects this policy for **standard employee accounts**:

- After 60 days without valid activity, create a review case.
- Auto-detect only when mandatory sources have sufficient history and are healthy.
- Send notices to the user and manager via verified channels.
- Allow 14 days to verify need; re-check data before acting.
- If no basis to retain permissions and no valid exception exists, disable and execute the access-revocation plan.
- Account or data deletion happens only after a separate retention and disposition decision.

Thus, in this example, the detection milestone and disable milestone are distinct. Never interpret "60 days" as "delete the account on day 60."

The numbers 60 and 14 only illustrate design, not mandatory or universally fitting thresholds.

### Groups needing different rules

| Identity group | Factors to consider |
|---|---|
| Standard employees | Job need, app activity, extended leave |
| Contractors or guest accounts | Sponsor, contract end date, project access duration |
| Admin accounts | Need to retain privilege, on-call rotation, admin activity, temporary elevation models |
| Workload identities | Credential usage, job schedule, system dependencies, service owner |
| Emergency accounts | Backup design, controlled testing, usage monitoring, exception workflows |
| Unactivated new accounts | Provisioning date, start date, activation window, onboarding status |

An account for a quarter-end batch job may show zero activity for weeks and still be required. Emergency accounts are expected to see rare use. Both require dedicated governance with accountable owners and review evidence—not indefinite exemptions based solely on account name.

An exception should record justification, approver, expiration date, compensating controls, and next review. Extended employee leave may justify retaining the account object, yet does not automatically justify keeping all privileges.

## 5. Processing workflow from detection to access termination

Treat dormant-account handling as a stateful workflow with evidence and owners.

```mermaid
flowchart TD
    A["Account in policy scope"] --> B{"Evidence sufficient and reliable?"}
    B -->|No| C["Supplement data or verify manually"]
    B -->|Yes| D{"Inactivity threshold met?"}
    D -->|No| E["Continue monitoring"]
    D -->|Yes| F["Create suspected dormancy case"]
    F --> G["Verify need, owner, and exceptions"]
    G --> H{"Valid need remains?"}
    H -->|Yes| I["Record decision and next review due"]
    H -->|Unclear| J["Notify and wait per policy"]
    H -->|No| K["Re-check then disable"]
    J --> L{"Due and sufficient basis to act?"}
    L -->|Not yet| G
    L -->|Yes| K
    K --> M["Revoke related sessions, tokens, credentials, and permissions"]
    M --> N["Verify outcomes per system"]
    N --> O["Store evidence; apply retention decision"]
```

### Step 1: Detect and create case

Generate a candidate list with rationale: which policy applied, last valid activity, observation window, source freshness, and related systems and permissions.

Detection creates only a **candidate for processing**. Do not immediately delete an account object simply upon crossing a threshold.

### Step 2: Cross-check owner and need

Check against HR, contract records, app owners, or appropriate sponsors. For workloads, know which services depend on that identity and who owns operations.

If the owner has departed, route to offboarding per policy. If compromise signs appear, route to incident response. Neither scenario should wait for dormancy reminder periods to expire.

### Step 3: Notify and record exceptions

Notifications must state the affected account, review reason, response deadline, planned action, and how to verify need via a valid channel.

Never send passwords, tokens, or one-click auto-reopen links. Replies from an unverified mailbox are also insufficient to re-grant privileges.

If need remains, store evidence and adjust permissions to current duties. A reply saying "still needed" does not replace verification for high-risk accounts.

### Step 4: Re-check before executing

Review lists can go stale. During the wait window, the user may return, a manager may approve an exception, or a log-collection outage may be discovered.

Before disabling, re-check:

- Current state and immutable account identifier.
- Newly ingested activity, accounting for data source lag.
- Notice deadlines and active exceptions.
- Organizational relationship status.
- Policy stop conditions and authorized impact scope.

If unresolved conflicts exist, record them and route to verification. For confirmed risk events like departure or compromise, apply the corresponding workflow.

### Step 5: Disable and revoke access

Block new sign-in capability, then take required actions on sessions, credentials, and dependent apps. Each action must have its own outcome.

A target returning errors must not make the record look complete. An account may be blocked at the IdP yet still accessible in a SaaS app; that is a partial revocation state.

### Step 6: Verify and decide retention

Verify actual state in relevant systems rather than merely recording command dispatch. Store evidence explaining why the account was processed and how far access was revoked.

Deletion decisions must weigh data owners, resources held by the account, handoff flows, and organizational retention requirements. Never deduce "data may be deleted" solely from dormancy status.

## 6. Disabling the account is not enough to end all access

Distributed IAM spans multiple layers: identity sources, IdPs, applications, authorization systems, and standalone credentials. Actions at one layer do not automatically carry the same effect across all remaining layers.

| Access layer | What to check or handle | Easy-to-miss points |
|---|---|---|
| IdP authentication | Block new sign-ins per policy | Apps may retain separate sessions |
| App sessions | End or invalidate sessions where app supports | App cookies may not re-check the IdP on every request |
| OAuth refresh tokens | Revoke or stop further token issuance per system capability | Revocation does not necessarily invalidate all issued access tokens immediately |
| Access tokens | Status checks, revocation, or suitable lifetime limits | Offline-checked self-contained tokens may stay accepted until expiration |
| API keys, PATs, SSH keys, other credentials | Inventory, revoke, and verify at enforcement points | They may be independent of passwords and SSO sessions |
| Target app accounts | Disable or remove permissions per plan | Provisioning may lag, fail, or miss some apps |
| RBAC/ABAC | Remove unneeded rights and ensure account status is enforced | Retained roles or cached attributes may keep permitting access |

**SSO** centralizes login experience yet does not mean every app session terminates immediately when the IdP account is turned off.

**OIDC ID tokens** carry identity authentication info to the client; they should not be treated as tools for revoking all API access. In OAuth systems, handle credentials and tokens via authorization server and resource server mechanisms.

With **self-contained JWTs**, resource servers may only check signature, audience, and expiration. Without a way to detect disabled accounts, unexpired tokens may still be accepted. Understand exact enforcement mechanisms and remaining access windows instead of claiming instant revocation.

**SCIM or provisioning connectors** can push status changes to apps, yet a successful request does not prove all sessions and tokens were revoked. Verify what features each app genuinely supports.

In **ABAC** systems, account status can be an attribute evaluated during authorization decisions. This works only if enforcement points actually check it and update state fast enough.

### Account active yet a specific permission is unused

A user signs in daily to read documents, yet performs no administrative work for months. Account-level dormancy policies will miss this issue.

Distinguish three scopes:

- **Inactive account:** review the identity's entire access capability.
- **Rarely or never used permission:** review a specific role, group, or entitlement.
- **Unused credential:** review a specific key or token while the identity uses other credentials.

An active account is no reason to retain all privileges. Access reviews and time-bound privilege elevation cover risks missed by dormant-account controls.

## 7. Minimal data for controlled automation

A processing record should connect identity, policy, evidence, and execution results.

| Data group | Examples |
|---|---|
| Identity | Immutable ID, tenant or domain, identity kind, corresponding app IDs |
| Owner | Employee, manager, sponsor, or service owner |
| State | Organizational relationship, account enabled/disabled, expiration date |
| Activity | Event type, occurred timestamp, source, outcome, trust level |
| Data quality | Covered history window, last data receipt, estimated lag |
| Policy | Policy ID and version, applied thresholds, app scope |
| Verification | Decision maker, reason, exceptions, and deadlines |
| Execution | Action ID, target system, per-step state, errors, and retries |
| Audit | Timestamp, acting principal, before and after evidence |

Use immutable IDs to correlate accounts across systems. Emails and usernames can change or be recycled; using them as sole keys can cause workflows to hit the wrong person.

Event occurrence time and system ingestion time are two distinct values. Normalize timestamps to a single reference like UTC for threshold math, while keeping source and lag metadata.

Never store passwords, secret keys, or tokens in review records. Logs must trace decisions without becoming a new credential store.

### Do not merge account state with revocation state

A record may represent:

```text
account_id: user-742
account_access: DISABLED
review_decision: CONFIRMED_NO_CURRENT_NEED

revocation:
  idp_new_sign_in: VERIFIED_BLOCKED
  idp_refresh_tokens: COMPLETED
  payroll_app_sessions: VERIFIED_TERMINATED
  source_code_pat: RETRY_REQUIRED

workflow_result: PARTIAL_REVOCATION
```

Here, the account is already disabled, yet the workflow is unfinished because the source-repo PAT has not been revoked. Do not flip the result to "completed" simply because the first step succeeded.

## 8. Pseudocode for detection and execution phases

Below is design-level pseudocode, not runnable API code. Functions represent checks and actions to implement in a concrete IAM system.

### Detection phase

```text
function evaluateDormancy(accountId, evaluationTime):
    account = loadAccountByImmutableId(accountId)
    policy = policyFor(account.kind, account.scope)

    if account.hasConfirmedTermination:
        routeToOffboarding(account)
        return

    if account.hasCompromiseSignal:
        routeToIncidentResponse(account)
        return

    if not policy.appliesTo(account):
        return OUT_OF_SCOPE

    evidence = collectActivityAndOwnershipEvidence(account)

    if not evidence.hasRequiredCoverage(policy):
        return NEEDS_INVESTIGATION("insufficient evidence")

    if not evidence.sourcesAreFreshEnough(policy):
        return NEEDS_INVESTIGATION("stale evidence")

    if evidence.hasUnresolvedSuspiciousActivity:
        routeToSecurityReview(account)
        return

    if account.hasValidException(evaluationTime):
        scheduleExceptionReview(account)
        return EXEMPT_UNTIL_REVIEW

    activity = selectQualifyingActivity(evidence, policy)

    if activity.isUnknown:
        routeToNeverUsedOrUnknownHistoryReview(account)
        return

    if evaluationTime - activity.occurredAt < policy.inactivityWindow:
        return BELOW_THRESHOLD

    upsertReviewCase(
        accountId = account.id,
        policyVersion = policy.version,
        evidence = evidence,
        observedAccountVersion = account.version
    )

    return CANDIDATE_FOR_REVIEW
```

Never-used accounts follow a separate branch. Never replace `activity.isUnknown` with a distant past date to force every missing-data case into dormancy.

### Execution phase

```text
function executeApprovedDormancyAction(caseId, executionTime):
    review = loadReviewCase(caseId)

    if not review.isEligibleForExecution(executionTime):
        return WAIT_OR_REVIEW

    snapshot = reloadAccountEvidenceAndExceptions(review.accountId)

    if not stillMatchesApprovedDecision(review, snapshot):
        reopenReview(review)
        return REEVALUATE

    if not snapshot.evidenceIsSufficientAndFresh:
        return HOLD_FOR_INVESTIGATION

    if snapshot.hasNewCompromiseOrTerminationSignal:
        routeToRequiredSecurityOrOffboardingFlow(snapshot)
        return

    actionId = getOrCreateIdempotentActionId(review)

    result = conditionallyDisableAtAuthority(
        accountId = snapshot.accountId,
        expectedAccountVersion = snapshot.accountVersion,
        expectedReviewVersion = review.version,
        actionId = actionId
    )

    if result.isConflict:
        reopenReview(review)
        return REEVALUATE

    if not result.disabled:
        recordFailure(actionId, result)
        return DISABLE_FAILED

    for target in review.requiredRevocationTargets:
        applyOrRetryRevocation(target, actionId)
        recordTargetVerification(target, actionId)

    if allRequiredTargetsVerified(actionId):
        return REVOCATION_VERIFIED
    else:
        alertUnfinishedRevocation(actionId)
        return PARTIAL_REVOCATION
```

This design needs additional operational principles:

- **Dry run:** generate candidate lists and planned actions to verify scope before enabling execution.
- **Idempotency:** rerunning the same action creates no new decisions or accidental account recovery.
- **Conflict control:** re-read and use version conditions where supported to avoid acting on stale state.
- **Lag handling:** local data versions do not guarantee all external events have arrived; still verify source freshness and limits.
- **Blast-radius caps:** cap the number of accounts per run and halt if counts deviate abnormally from expectations.
- **Least privilege for automation:** grant read/write capabilities only within required scope, separating data deletion from disabling if design allows.
- **Tracked retries:** target app errors must be recorded, alerted, and followed up; never reopen accounts just for state uniformity.
- **Protect observed data:** evaluated accounts must not self-modify timestamps or exceptions to evade policy.

Conflict control aims to reduce wrong decisions during concurrency. It does not turn cross-system workflows into atomic transactions or remove the need for post-execution verification.

## 9. Three application examples

### Example 1: Employee on extended leave

Lan has had no activity for 75 days. The account remains enabled with access to multiple apps. HR confirms Lan is on extended leave, and the manager confirms expected return.

The "inactive" finding may be accurate, yet insufficient to delete the identity. The organization must decide which rights to pause, which to retain per policy, and the next review date. Any exception must record approver and expiration.

When Lan returns, restoration must follow current role. Do not auto-regrant an old project's admin role simply because it used to exist.

### Example 2: Workload running only at quarter-end

An identity running quarter-end aggregation produces no interactive logins and has made no API calls for 80 days. Applying the 60-day employee policy could break the next cycle.

Check job schedules, service owner, dependencies, and per-credential usage. If the workload remains needed, it belongs under a dedicated policy with an appropriate review schedule. If it lacks an owner or the job was replaced, "used to run at quarter-end" is insufficient to keep credentials forever.

If a job uses a departed employee's personal account, job activity does not make the personal account valid. Migrate to an owned workload identity and process the old account appropriately.

### Example 3: Standby administrative account

An engineer holds a daily work account and a separate admin account. The admin account goes unused for months.

Daily account activity does not prove the admin account's privileges remain needed. Confirm current duties, on-call schedule, and provisioning model. Standing roles may be revoked in favor of temporary elevation or disabling the account per policy.

If it is a dedicated emergency account, review under emergency procedures: clear owner, controlled testing, and monitoring of every use. Never require arbitrary logins merely to "refresh the activity date."

All three examples show that identical silence windows can lead to different decisions. The difference lies in identity type, evidence, and verified need.

## 10. Recovering a dormant account

**Reactivation** is the decision to restore access capability. This workflow must verify current identity and need, especially when the account has long gone unused by its owner.

A recovery flow may include:

1. **Verify requester:** use a risk-appropriate process, not solely easily known profile info or an unverified email.
2. **Confirm relationship and need:** check HR status, contracts, sponsors, or service owners.
3. **Review blocking causes:** distinguish dormancy, offboarding, security incidents, and policy violations. Never let dormancy flows clear blocks set by other flows.
4. **Review credentials and MFA:** verify authentication and recovery methods; rotate or revoke credentials when risk warrants and per policy.
5. **Re-grant needed permissions:** evaluate RBAC, ABAC attributes, access groups, and privileges for current work.
6. **Create controlled new sessions:** revoked sessions and tokens must never revive upon enabling the account.
7. **Record decision and monitor:** save approver, recovery scope, timestamp, and initial activity if policy requires.

Do not save a snapshot of old rights and auto-restore everything. While disabled, the user may have changed teams, projects may have ended, or authorization models may have changed.

If the account was deleted, creating a new object with the same email does not necessarily restore the same identity. Reconcile IDs, app mappings, resource ownership, and related data before reconnecting access.

For workloads, recovery also requires service owner confirmation, dependency review, and appropriate credential issuance. Avoid auto-enabling old keys just to restart a job.

## 11. Auditing and measuring effectiveness

A useful audit record must answer:

- Which account was handled and how was it identified?
- Which policy and version applied?
- Where did inactivity evidence come from, and what period did it cover?
- Who confirmed need or approved exceptions?
- Where were notices sent, and what was the deadline?
- Which actions ran, and what were per-system outcomes?
- When was actual access blocked to the policy-required level?
- If recovered, who approved and which permissions were re-granted?

Do not copy entire user activity logs into cases. Store references to evidence in protected systems along with traceability details, applying appropriate retention limits.

### Useful metrics

| Metric | What to observe |
|---|---|
| Suspected dormant accounts by group | Backlog size and prioritization areas |
| Share of accounts with sufficient evaluation data | Observability coverage, avoiding inflated reports from missing sources |
| Time from confirmation to disable | Processing speed once sufficient basis exists |
| Incomplete revocation cases | Lingering access in apps, sessions, or credentials |
| Overdue exceptions | Whether exceptions have become policy bypasses |
| Confirmed false positives | Rule quality and business impact |
| Dormant accounts still holding privileges | High-impact lingering risk |
| Automation run failure or halt rate | Operational reliability of the control itself |

When reporting rates, state denominator and timestamp clearly. For instance, "24 of 600 active employee accounts in evaluation scope at cutoff" means something different from "24 of all identities," as the latter may include workloads and already-disabled accounts.

Reopened cases do not automatically equal false positives. People genuinely stop using systems and later develop new needs. Investigate causes before using that figure to judge detection quality.

Never treat deleted account counts as the sole metric. High deletion counts alongside active PATs, missing data, or broken workloads do not show effective control.

## 12. Common design mistakes

| Mistake | Consequence | Appropriate handling |
|---|---|---|
| Using the same threshold for all identities | Mistakenly locks workloads or keeps privileges too long | Segment by purpose, usage schedule, and risk |
| Counting any login attempt as activity | Failed attacks keep accounts out of dormancy | Separate successes, failures, and activity types |
| Treating null timestamps as never-used | Mishandles accounts lacking history | Check data coverage and never-used policies |
| Looking only at the IdP | Misses local app activity or access | Cross-check needed sources and inventory access paths |
| Treating auto-refreshes as proof of work | Abandoned accounts always look active | Separate background activity from business need proof |
| Sending disable command and closing case | Sessions, tokens, or credentials remain usable | Verify outcomes per system |
| Allowing non-expiring exceptions | Permissions persist indefinitely uncontrolled | Attach owner, expiration, and review schedule |
| Acting on stale lists without re-checking | Disables recently active or approved users | Re-read state, evidence, and enforce conflict checks |
| Auto-restoring all old permissions | Brings back rights beyond current needs | Evaluate grants by current roles and needs |
| Waiting for dormancy threshold after departure | Extends invalid access | Execute corresponding offboarding workflows |
| Sending "sign in to keep account" reminders without need checks | Triggers gaming logins instead of removing excess rights | Require need verification and permission reviews |
| Deleting immediately upon detection | May break mappings or needed resources | Separate detection, access blocking, and deletion decisions |

## 13. Key takeaways

Dormant accounts are a lifecycle signal requiring management in IAM. Handling them properly requires knowing **what kind of account it is, which activity counts, whether data suffices, and how current need was verified**.

A complete workflow connects detection with business decisions, access enforcement, and audit evidence. Disabling in one place is only part of the work; sessions, tokens, credentials, and accounts in other systems must also be handled per actual mechanisms.

Account recovery is the moment to re-evaluate permissions under least privilege. An identity returning to use does not mean every previously granted permission should return with it.
