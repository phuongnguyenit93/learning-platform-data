# Orphan accounts in the IAM lifecycle

## Lesson objectives

In identity and access management (IAM), provisioning accounts on time solves only the entry side. Organizations must also know who an account belongs to, who is accountable for it, why it is allowed to exist, and when access must end.

After this lesson, you will be able to:

- Recognize orphan accounts and distinguish them from inactive accounts, uncorrelated accounts, and accounts with excess privileges.
- Reconcile application accounts against identity sources and ownership metadata.
- Handle suspected orphan accounts according to risk level, with evidence and appropriate recoverability.
- Prevent recurrence through joiner–mover–leaver workflows, provisioning checks, and workload identity governance.

These principles apply to employee, contractor, administrator, partner, and system accounts. How a valid principal is determined differs by type.

## 1. What is an orphan account?

An **orphan account** is an account still existing in a system that no longer has a valid link to a principal or the management accountability required to maintain it under identity lifecycle policy.

Two common scenarios are:

1. A person's account still exists after their employment relationship or system usage rights have ended.
2. An account used for a service, automation, or special purpose no longer has a valid accountable individual or team.

For example, a contractor's contract ended, yet their local account in the customer support application can still sign in. Another example is a deployment account created by a former engineer that a pipeline still uses, while no team manages its credentials and permissions.

You cannot conclude an account is orphaned solely from a missing data field. A missing `owner_id` may be a sync bug; having no HR record may be normal for partner or workload accounts. Determine the account type, authoritative data source, and basis allowing the account to continue existing.

> An orphan account is not necessarily enabled, and an active account does not necessarily have a valid owner. Login state and lifecycle validity are two attributes that must be checked separately.

### Identity, account, and access permissions

| Concept | Meaning | Example |
|---|---|---|
| Identity | Principal recognized and managed by the organization | An employee or a workload |
| Account | Record representing a principal inside a system | IdP account, CRM account, database user |
| Access permission | Actions the principal is permitted to perform | View records, export data, deploy apps |
| Accountable owner | Person or team managing validity, purpose, and account reviews | People manager, service operations team |
| Authoritative source | Designated source deciding a lifecycle attribute | HR system for employees; service catalog for workloads |

One person may have multiple accounts. Locking the primary account at the IdP does not prove every application account for that person has been handled.

For personal accounts, the user and approver are typically different roles. For service accounts, separate the running technical principal from the team accountable for its lifecycle.

## 2. Distinguishing easily confused states

| State | Primary signal | Definitely an orphan account? | Check direction |
|---|---|---|---|
| Inactive account | No activity within a specified period | No; may be a valid standby account | Check need, history, and inactivity policy |
| Stale account | Usage or management signals have not updated in a long time | No; this is a signal requiring review | Check authentication, API activity, owner, and last review |
| Uncorrelated account | Not yet mapped to an identity in the governance system | Insufficient evidence | Check mapping bugs, non-HR sources, or valid local accounts |
| Orphan account | Link to principal or required management accountability is no longer valid | Yes once verified per policy | Revoke or restore valid governance |
| Excessive privilege | Principal remains valid yet holds more rights than needed | Not necessarily | Review roles, attributes, and effective permissions |
| Disabled account | Blocked from some or all usage via a system mechanism | Cannot deduce solely from this state | Verify sessions, tokens, keys, and related resources |

An account with no UI logins for 90 days can still call APIs every hour. Conversely, an account active yesterday may still belong to someone who left last week.

MFA increases authentication confidence, yet does not prove the person is still permitted to use the account. Similarly, RBAC and ABAC are only effective when lifecycle inputs, group memberships, and principal attributes are properly updated.

## 3. Why do accounts become orphaned?

### 3.1. Offboarding flows fail to reach every system

The leaver process locks the IdP account but misses legacy apps, databases, servers, or department-purchased SaaS services.

SSO centralizes part of the login path. Applications may still retain local passwords, separate sessions, or previously issued tokens. Actual revocation depends on each system.

### 3.2. Provisioning connectors fail

A disable request is dispatched, yet the connector's credentials expired, the target service errored, or messages sit in a dead-letter queue. The source system records dispatch completion while the target account stays unchanged.

Therefore, distinguish **revocation requested** from **target revocation state observed and verified**.

### 3.3. Accounts created outside standard workflows

Admins create accounts directly, project teams open shared accounts, or vendors create temporary support access. Because these accounts bypass provisioning workflows, the lifecycle system does not track them completely.

### 3.4. Unstable correlation identifiers

Matching by email fails when users change names, change email domains, or old addresses are recycled. A rehired person may also enter a new employment relationship requiring fresh permission approvals.

Store immutable identifiers within source scope, alongside source identifier and provisioning correlation. Never automatically attach an account to a new person solely because two records share an email address.

### 3.5. Non-human identities lose accountable owners

Service accounts can keep serving business operations after their creator leaves the organization. If that individual was the sole owner, permission reviews, key rotation, and incident response are easily neglected.

In such cases, do not rely solely on HR status to cut off a production-serving account. Identify the workload, dependencies, replacement accountable team, and how to reduce risk during handoff.

### 3.6. Organizational changes sever governance links

Mergers, team splits, app transfers, project closures, and vendor changes can leave accounts without a receiving owner. Mover flows must therefore review management accountability too, not merely update titles or permission groups.

## 4. Risks of orphan accounts

Risk depends on permissions, reachability, owned resources, and how long an account exists outside valid governance.

- **Prolonged unauthorized access:** departed individuals or credential holders can keep using the account.
- **Forgotten admin rights:** old accounts remain in admin groups, retain special privileges, or can assume other roles.
- **Loss of accountability:** hard to determine who must explain a change, approve permissions, or handle alerts.
- **Data exposure via side channels:** API keys, SSH keys, personal access tokens, or app sessions continue working after the primary login path is blocked.
- **Cleanup disruptions:** deleting unverified accounts can break jobs, alter document ownership, or lose evidence traceability.

A locked account that still owns source repositories or critical documents still needs resource lifecycle handling. However, do not equate that risk with an active admin account that can still sign in.

## 5. Preparing data for detection

### 5.1. Identify authoritative sources per principal type

No single source fits every account.

| Account type | Primary source or evidence | Details to track |
|---|---|---|
| Employee | Organization-designated HR source | Employee ID, employment relationship, effective dates |
| Contractor, partner | Partner or contract catalog and sponsor | Expiration, purpose, active sponsor validity |
| Personal admin account | Personal identity combined with privilege approval | User, admin roles, approved duration |
| Service account | Service or workload catalog | Technical purpose, owning team, dependencies, review schedule |
| Emergency account | Emergency access governance records | Accountable person/team, control mechanisms, test history |
| Vendor support account | Support approvals and vendor records | Scope, allowed window, sponsor |

Emergency accounts may intentionally stay independent of parts of SSO infrastructure. They still need owners, usage controls, and reviews; special purpose is no exemption from lifecycle management.

### 5.2. Build a target-system account inventory

At minimum, collect:

- System identifier and target account identifier.
- Account type, status, and permitted access methods.
- Source identifier, principal ID, and engagement/employment ID if applicable.
- Owner or sponsor; purpose and approval expiration.
- Groups, roles, and key effective permissions.
- Collection timestamp, completeness status, and data source.
- Most recent observable activity, along with measurement limitations.

Metadata on keys, tokens, and authorized apps should be inventoried as needed. Never place secret values of passwords, keys, or tokens into reconciliation reports.

Illustrative record model:

```json
{
  "system_id": "crm-prod",
  "account_id": "u-1842",
  "account_type": "contractor",
  "identity_source": "partner-registry",
  "subject_id": "p-731",
  "engagement_id": "eng-204",
  "sponsor_group_id": "customer-operations",
  "account_state": "enabled",
  "approval_state": "expired",
  "privilege_level": "customer-data-export",
  "snapshot_id": "crm-snapshot-042",
  "collection_state": "complete"
}
```

These values are synthetic. Account keys should include at least `system_id` and `account_id`; do not assume usernames are unique across all systems.

### 5.3. Check data quality before concluding

An empty HR export caused by a pagination bug does not mean every employee left the organization. Likewise, a missing owner record in one sync run may simply reflect delayed data.

Before reconciling, check:

- Did queries read all pages, right scope, and with sufficient permissions?
- Did the source report sync completion?
- How fresh is the data relative to organizationally accepted thresholds?
- Are there abnormal drops in record counts or widespread mapping errors?
- Do timestamps follow consistent timezone and effective-time conventions?
- Is the source sending a full snapshot or incremental deltas?

An account missing from an incremental delta batch does not prove it was deleted. When data fails quality checks, halt automated absence-based conclusions and alert on source failures.

## 6. Reconciling to find suspected orphan accounts

### 6.1. Candidate-generation rules

Use the following signals to generate an investigation list:

| Signal | Why check | What else to verify |
|---|---|---|
| No matching principal found | May be an out-of-band account or broken link | Snapshot quality, other identity sources, provisioning history |
| Employment/engagement ended | Usage rights may have expired | Effective times, other active relationships, separate approvals |
| Sponsor no longer valid | Partner account may lack an accountable party | New sponsor and still-approved access need |
| Workload owner no longer exists | Lost governance accountability on service account | Whether the service still runs and which team takes over |
| Overdue revocation request | Target revocation may have failed | Target status, queues, connector errors, and retry history |
| Account absent from provisioning ledger | May have been created directly | Manual approvals, built-in system accounts |

Explicitly represent states such as `CANDIDATE`, `CONFIRMED_ORPHAN`, `LEGITIMATE_EXCEPTION`, and `DATA_QUALITY_ISSUE`. These are illustrative case-management states, not universal standard names across every IAM platform.

### 6.2. Example reconciliation query

Suppose data is normalized into:

- `account_inventory`: snapshot account inventory at target systems.
- `identity_relationships`: normalized employment/engagement relationships with effective windows.
- `validated_accounts`: accounts confirmed to hold valid, properly scoped separate approvals.
- `reconciliation_inputs`: dataset markers for the reconciliation run that passed completeness and freshness checks.

The SQL query below generates only **candidates** for enabled employee and contractor accounts. Parameters are supplied by the reconciliation run; never concatenate raw inputs directly into SQL strings.

```sql
SELECT
    a.system_id,
    a.account_id,
    a.account_type,
    a.identity_source,
    a.subject_id,
    a.privilege_level
FROM account_inventory AS a
WHERE a.snapshot_id = :target_snapshot_id
  AND a.account_state = 'enabled'
  AND a.account_type IN ('employee', 'contractor')
  AND EXISTS (
      SELECT 1
      FROM reconciliation_inputs AS i
      WHERE i.run_id = :run_id
        AND i.identity_source = a.identity_source
        AND i.target_snapshot_id = a.snapshot_id
        AND i.input_state = 'ready'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM identity_relationships AS r
      WHERE r.source_snapshot_id = :identity_snapshot_id
        AND r.identity_source = a.identity_source
        AND r.subject_id = a.subject_id
        AND r.lifecycle_state = 'active'
        AND r.valid_from <= :as_of
        AND (r.valid_until IS NULL OR :as_of < r.valid_until)
  )
  AND NOT EXISTS (
      SELECT 1
      FROM validated_accounts AS v
      WHERE v.run_id = :run_id
        AND v.system_id = a.system_id
        AND v.account_id = a.account_id
        AND v.approval_state = 'approved'
        AND v.valid_from <= :as_of
        AND :as_of < v.valid_until
  );
```

In this illustrative model, `ready` is set only after verifying source and target snapshots corresponding to the run. It does not merely mean the query executed without SQL errors.

The query checks for any active relationship to avoid false positives from ended past contracts. However, when an account is provisioned specifically for one engagement or assignment, also match `engagement_id` and permission scope. A new contract does not automatically validate permissions from an old contract.

Other boundaries to keep clear:

- Lacking a principal link generates an investigation signal, insufficient to auto-delete the account.
- Service accounts and emergency accounts must follow separate rules.
- The query does not surface all already-locked accounts that still retain resources, sessions, or credentials needing cleanup.
- Having a valid employment relationship confirms only part of the lifecycle; it does not prove every current permission is needed.

### 6.3. Combining events with periodic reconciliation

Offboarding events enable rapid revocation. Periodic reconciliation catches what slipped through, including apps without connectors, directly created accounts, and failed revocation jobs.

Handle duplicate and out-of-order events. For example, an older profile update event must not accidentally re-enable an account blocked by a newer departure decision. Designs should use event versions or effective times alongside current state checks.

## 7. Classifying risk and choosing actions

Do not apply a blanket "no owner found, delete" rule to every account.

| Scenario | Priority | Appropriate initial action |
|---|---|---|
| Departed person, admin account still usable | Very high | Block access immediately per leaver workflow; revoke privileges and verify at target |
| Account showing anomalous activity after access end time | Very high | Isolate access and coordinate with incident response |
| Expired contractor, data-access account still enabled | High | Verify effective date and approvals; block once expiration is confirmed |
| Service account lacking owning team, running prod jobs | High, alongside outage risk | Identify dependencies, assign interim owner, reduce privileges where feasible |
| Old locked account still owning documents | Based on resource sensitivity | Keep blocked, transfer resources, complete retention |
| Many accounts losing links simultaneously after sync failure | Prioritize source inspection | Halt bulk decisions based on incomplete data and fix collection root cause |

Priority also depends on reachable data, external login exposure, privilege-granting powers, and signs of compromised credentials.

For confirmed access-termination events, do not wait out a "grace period" just to see if the account shows activity. Investigation wait windows fit unclear identity cases or data errors, and require corresponding controls.

## 8. Verified handling workflow

```mermaid
flowchart TD
    A["Detect signal or receive lifecycle event"] --> B{"Source and evidence sufficiently reliable?"}
    B -- "Insufficient" --> C["Check source, mapping, and accountable party"]
    C --> B
    B -- "Sufficient" --> D{"Usage rights still valid?"}
    D -- "Yes" --> E["Fix link or record time-bound approval"]
    D -- "No" --> F["Block access per risk and workflow"]
    F --> G["Revoke related sessions, tokens, keys, and permissions"]
    G --> H["Handle resources, dependencies, and retention"]
    H --> I["Verify on target system and close case"]
    E --> I
```

When strong evidence of unauthorized access exists, incident-response containment can run in parallel with source investigation. Incomplete reconciliation is no excuse to delay justified containment actions.

### Step 1: Build an evidence dossier

Record account, system, principal type, data source, detection time, critical permissions, signal, and handler.

Do not write just "no owner." Record specifics: "Owning team dissolved; no successor team in service catalog; previous review overdue."

### Step 2: Verify validity

Check principal lifecycle and account usage eligibility:

- Does the principal still hold any valid relationship covering this account?
- Were there identifier changes, org transfers, or rehires?
- Is this a technical, emergency, or built-in system account?
- Is the source missing data, lagging updates, or mis-mapping?
- If an exception exists, who approved it, until when, and with what scope?

Someone claiming nominal responsibility is insufficient to keep all rights as-is. Confirm business need and minimum permissions to maintain.

### Step 3: Block access paths

Depending on the system, revocation may include:

- Disabling accounts at the IdP and in apps with local accounts.
- Removing active groups, roles, and direct permissions.
- Terminating application, administrative, and remote-access sessions.
- Revoking related refresh tokens, API keys, personal access tokens, and SSH keys.
- Handling delegated grants or other credentials controlled by the account.
- Revoking or rotating shared secrets if the former principal knew them, scoped by dependencies.

Do not assume one action covers the entire list. Access tokens can remain accepted until expiration if recipients validate tokens locally without checking revocation status. Conversely, some systems may invalidate sessions or re-check principal status sooner. Verify against actual access paths.

For SSO identity federation, logging out of the IdP also does not guarantee all app sessions ended. Likewise, sending a disable request via provisioning does not prove every key was revoked.

### Step 4: Transfer resources and handle dependencies

Accounts may own documents, repositories, dashboards, schedules, database objects, or integration configurations.

Determine which resources must be handed off, retained, or removed. For workloads, check scheduled jobs, month-end cycles, and rarely used connections; short observation windows are insufficient to conclude zero dependencies exist.

When migrating to a new technical identity, grant only needed permissions, verify operation, and then revoke the old identity. Avoid copying all old rights without evaluation.

### Step 5: Retain then delete per policy

Disabling is an access control; deletion is a record-lifecycle termination action. Their timing may differ.

Delete only after handling resources, dependencies, retention rules, and evidence-preservation needs. These requirements are dictated by applicable policy; no single waiting-day count fits every organization.

Do not immediately reassign usernames, email addresses, or external identifiers if reuse could misattach old permissions or resource links to a new person.

### Step 6: Verify at targets

Cases close only when corresponding verification criteria are met:

- Target accounts or paths needing blocking are blocked at the target system.
- Related permission groups, sessions, and credentials have been handled within defined scope.
- Resources and dependencies have a successor or disposition decision.
- Outcomes, verification limits, and accountable owners are recorded.

Use status APIs, fresh inventories, revocation logs, and authorized access tests where appropriate. If a token cannot be invalidated immediately, record its expiration time and interim mitigations; never mark revocation complete while unmitigated access paths remain.

## 9. End-to-end example

Suppose contractor Lan's contract ends at time T0. Lan holds three accounts:

| System | State at T0 | Issue |
|---|---|---|
| IdP | Disabled | Only confirms the source account was blocked |
| CRM | Local account still enabled with API token | App revocation flow failed |
| Source repository | Account blocked, still owns an integration | Resources and management accountability need handling |

Reconciliation detects the CRM account remains enabled while the contract ended. After confirming contract data and a complete CRM snapshot, the IAM team performs:

1. Disable the CRM account, handling tokens and sessions via the app's mechanisms.
2. Verify status in CRM; check activity after T0 to determine if incident response is needed.
3. Fix the connector error and rerun the revocation request idempotently.
4. Migrate the source-repo integration to a workload identity owned by the operations team.
5. Test the integration with minimal permissions, revoke old credentials, and save evidence.
6. Retain or delete account records per policy once handoff finishes.

Looking only at the IdP made the workflow look finished. Application-level reconciliation revealed an account not yet properly revoked per lifecycle.

If Lan returns under a new contract, permission grants must rely on the new relationship and current approvals. Never restore all historical permissions merely because the person's name stayed the same.

## 10. Preventing recurrence via lifecycle design

### Provisioning must create traceable links

Every account requires type, source, principal ID, and provisioning justification. Workloads additionally require service, accountable team, and usage scope.

Owning teams also have lifecycles. Require a successor or handoff workflow when teams dissolve; shifting ownership from an individual to an empty group name solves nothing.

### Joiner–mover–leaver must track to target outcomes

- **Joiner:** grant rights from approvals, store account links and necessary expirations.
- **Mover:** re-review old rights, update sponsors or management accountability.
- **Leaver:** emit events at effective time, revoke across systems, and verify completion.

Jobs need retries, error handling, idempotency, and overdue alerts. A dispatched message never replaces final-state evidence.

### Reduce long-term exceptions

Partner and support accounts should have end dates. Administrative privileges should be need- and time-bounded where platforms support it.

Valid exceptions need justification, approver, accountable owner, scope, and review or expiration date. Permanent exemption lists quickly become orphan-account accumulation zones.

### Manage workloads as distinct principals

Where appropriate, use platform-managed workload identities and short-lived credentials to reduce reliance on personal accounts and long-lived secrets.

Even without long-lived passwords, workloads still need accountable owners, minimal permissions, and lifecycle termination mechanisms. Authentication technology does not replace governance accountability.

### Inventory systems outside SSO

An SSO application list is not a full inventory. Know systems with local accounts, cloud services, databases, and department-managed integrations.

Periodic access reviews should surface enough context for reviewers to confirm need. A list showing only usernames and a "Keep" button rarely uncovers lost management accountability.

## 11. Measuring effectiveness

Counting only deleted accounts creates incentives for hasty cleanup. Measure detection quality, coverage, and control outcomes as well.

| Metric | Interpretation |
|---|---|
| Inventory coverage | Systems in scope with acceptable inventories divided by total known systems in scope |
| Unverified candidates | Volume of signals still needing investigation, separate from confirmed orphans |
| Confirmed orphan accounts | Counted per system–account pair, with clear timestamp and scope |
| Time to block access after right ends | From effective access-end time until scoped paths are verified blocked |
| Overdue revocation rate | Revocation tasks unfinished on time divided by tasks due in the period |
| Candidate rate from data errors | Reflects collection, mapping, and rule quality issues |
| Recurrence rate | Previously resolved accounts or causes reappearing |

When computing orphan rate at a point in time:

```text
Confirmed orphan account rate
  = Remaining confirmed orphan accounts in scope
    / Total inventoried accounts in the same scope
```

Explicitly disclose whether locked accounts are included, which sources lack sufficient data, and the observation period. Incomplete inventories can make rates appear lower than reality.

Separate privileged accounts and accounts accessing sensitive data. One usable admin account may outweigh many already-locked accounts in priority.

## 12. Mistakes to avoid

- **Bulk deleting after one failed match:** can turn a sync bug into a widespread outage.
- **Using last login as the sole criterion:** misses API activity, background jobs, and active sessions.
- **Assuming IdP lock ends all access:** verify apps, sessions, and dependent credentials.
- **Handling only human user accounts:** service accounts and support accounts can also lose owners.
- **Assigning a new owner and closing immediately:** leaves excess rights, stale secrets, and unvalidated purpose unresolved.
- **Re-enabling accounts to test unclear dependencies:** can restore unauthorized access; prefer inspecting configs and controlled migration.
- **Equating deletion with completion:** resources, evidence, or external credentials may still require handling.
- **Cleaning only the current list:** without fixing root causes, orphan accounts keep reappearing.

## 13. Operational checklist

### Upon detecting a suspected orphan account

- [ ] Know the account type and its authoritative source.
- [ ] Confirm data is sufficiently fresh, scoped, and completely collected.
- [ ] Match via stable identifiers while checking effective timestamps.
- [ ] Check relationships, approvals, and exceptions applying to that specific account.
- [ ] Assess effective permissions, access paths, and related resources.
- [ ] Distinguish data errors, investigation candidates, and confirmed orphan accounts.

### Upon closing a case

- [ ] Action matches principal validity and risk level.
- [ ] Target revocation outcomes verified, including related access paths.
- [ ] Resources and workloads have handoff or termination plans.
- [ ] Remaining exceptions have clear owners, limits, and deadlines.
- [ ] Handling evidence and unresolved limits documented.
- [ ] Root cause assigned an owner and tracked to prevent recurrence.

Orphan account management is maintaining a verifiable link among accounts, principals, management accountability, and access permissions throughout the lifecycle. The goal is that every account has a valid reason to exist, and when that reason ends, access is genuinely revoked.
