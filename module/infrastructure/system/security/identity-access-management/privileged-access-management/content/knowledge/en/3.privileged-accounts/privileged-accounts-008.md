# Temporary privileged account

## 1. Objectives and context

In the **Privileged Accounts** chapter, a *temporary privileged account* is a privileged account with a bounded lifecycle serving a defined task or time window. The account can be created when needed and disabled, stripped of permissions, or deleted via a designed mechanism once the task ends.

This is one way to reduce long-lived administrative accounts on sensitive infrastructure. However, creating accounts quickly is only the first step. PAM must control the entire lifecycle: who requests, who owns the account, which permissions are granted, how credentials are distributed, what activities occurred, and whether termination genuinely blocked access.

After this lesson, you can:

- Distinguish temporary accounts, temporary permissions, short-lived credentials, and time-bound sessions.
- Design an account provisioning record bound to a task and an accountable person or workload.
- Apply least privilege, JIT/JEA, vaulting, and session controls into the account lifecycle.
- Identify provisioning failures, forgotten accounts, and leftover permissions after revocation.
- Retain evidence while still cleaning up identities no longer needed.

## 2. What is a temporary privileged account?

### 2.1. Two mandatory characteristics

An account in this category must be evaluated by two characteristics:

1. **Privileged:** it can perform one or more sensitive actions on assigned resources.
2. **Temporary lifecycle:** purpose, start conditions, and end conditions are defined with an enforcement mechanism.

For example, a support engineer is granted a dedicated account on a target system to diagnose and restart exactly one service during a maintenance window. Once the work completes or expires, access capability must end and the account be handled per policy.

An account does not become temporary merely because its name contains "temp", because an expiration date sits in a ticket, or because its creator intends to delete it later. An accountable owner, a termination mechanism, and a way to detect when that mechanism fails are required.

### 2.2. Four distinct duration layers

| Layer | What is restricted | What is not guaranteed by that limit alone |
| --- | --- | --- |
| Temporary account | Lifecycle or usability of the account | Old sessions and generated permissions may need separate handling |
| Temporary permissions | How long a role or permission remains effective | Account may still exist and hold permissions from other sources |
| Short-lived credential | How long authentication material is accepted | Account or permissions are not necessarily deleted |
| Time-bound session | Lifetime of a connection or session | Means may still exist to open a new session via other paths |

These layers often work together but are not identical. In particular, **password expiration** may only force a password change on some platforms rather than meaning the account is disabled or all access has ended.

When designing, name the exact mechanism in use and identify where it is enforced.

### 2.3. Relationship to JIT and JEA

JIT restricts when permissions are granted or activated. Temporary accounts are one way to realize JIT, yet JIT can also be applied by activating permissions on an already existing account.

JEA restricts administrative capability to just enough for the task. An account existing for only 30 minutes yet holding full privileges on all servers still fails the goal of limiting actions. Conversely, an account with narrow permissions still needs termination when the task finishes.

Duration figures in this lesson illustrate scenarios only. No single timeout suits every task and platform.

## 3. When is it appropriate and when to consider alternatives?

Suitable scenarios include time-bound technical support, scheduled maintenance windows, one-time system migrations, or an automated task needing a dedicated identity during execution.

However, not every short task requires creating a new account. If the system supports personal identities with task-activated permissions and clear accountability, granting temporary permissions on that identity can meet the need without adding target accounts.

| Need | Approach to evaluate |
| --- | --- |
| Internal engineer needing short-term access | Activate role on personal identity or issue temporary account if platform requires |
| External specialist providing one-time support | Dedicated attributable identity, clear scope, and controlled usage window |
| Single automated run | Suitable workload identity with permissions and credentials bound to the run if platform supports |
| Recurring service task | Service identity with owner and proper lifecycle; avoid repeatedly creating unmanaged temporary accounts |
| Recovery when PAM or identity system is down | Prepared emergency path not depending on creating accounts through the broken system itself |

Creating many short-lived accounts does not automatically make systems safer. If provisioning and revocation are unreliable, forgotten accounts can grow along with creation volume.

## 4. Binding the account to subject, task, and target system

### 4.1. Clear accountability

For humans, the target account should tie to an identified individual or a session explicitly bound to that individual. Using one shared temporary account for an entire team still weakens accountability.

For workloads, know which task uses it, who owns the task, which source is authorized to request provisioning, and who can modify execution code or configuration.

Account ownership goes beyond who created it. Someone must validate business need and be accountable when provisioning or revocation fails.

### 4.2. Do not identify solely by name

A name can be reused after an account is deleted. A new account with the same name may be a different subject in the system's identity model.

Each grant should be linked by request ID, grant ID, and actual account identifier at the target. During investigation, distinguish generations of identically named accounts to avoid misattributing actions from one grant to someone from another.

If accounts are created across multiple targets, track each grant on each system. Success on one host does not prove remaining hosts were properly created or fully revoked.

### 4.3. Minimum account provisioning record

| Field | Content to store |
| --- | --- |
| Request ID and grant ID | Link task to specific creation instance |
| Receiving subject | Individual or workload; corresponding authentication source |
| Owner and decision-maker | Who confirms need, who owns lifecycle |
| Resource, environment | Actual target, administrative boundary, and scope |
| Function | Privileged actions required |
| Target account | Actual identifier, display name, and status |
| Permission source | Assigned roles, groups, policies, or direct permissions |
| Timing | Start condition, duration, absolute end deadline |
| Authentication factor | Credential type and management reference, containing no secrets |
| Termination | Revocation method, session handling, related resources, and evidence |
| Remaining errors | Unfinished provisioning or revocation parts and assignee |

## 5. Lifecycle: from request to cleanup

### 5.1. Request and approval

Requests must specify work, resource, environment, actions, and duration. Approved permissions must match that content.

Depending on policy, decisions may be made by an authorized person or automated rules evaluating an already-allowed task. Manual approval is not strictly needed for every workload invocation, yet identity and grant conditions always require checking.

If the request changes significantly in target, permissions, or duration after approval, re-evaluate it. An old approval must not become a blank check to create arbitrary accounts.

### 5.2. Provisioning in a controlled state

The provisioner identifies the exact target, creates the account, and attaches permissions per an allowed template. Where the platform supports it, the account can be prepared in a disabled/unusable state until mandatory steps finish.

If account creation succeeds while role assignment or expiration setup fails, do not report provisioning as completed. Handle what was created, log the error state, and check whether the account can log in unexpectedly.

Retries must also reconcile actual state. If a response is lost after the target system already created the account, uncontrolled retries can create duplicate accounts or lose track of objects requiring revocation.

### 5.3. Activation and access factor distribution

Permit usage only after conditions are confirmed: receiving identity, scope, duration, and access paths. Never send passwords or tokens via tickets or unprotected job outputs.

Vaults or brokers can issue and use credentials per policy. If users must receive secrets directly, log retrieval and have post-use handling mechanisms appropriate to the credential type.

A "granted" state in the orchestrator is insufficient. Confirm appropriately that the account and permissions are genuinely in the intended state on the target system.

### 5.4. Usage and tracking

Activity must tie to the grant, task, and executing identity. For interactive sessions, use session data alongside target logs. For APIs or automation, log corresponding actions and runs.

During usage, prevent expansion beyond approved scope according to platform capabilities. If the account can self-assign additional permissions or create other accounts, its own expiration does not guarantee resulting permissions will also end.

### 5.5. Termination and revocation verification

Termination conditions may include timeout, early completion, request cancellation, task stop, or security events. The system must stop allowing new access and handle issued factors.

Items to verify include permissions, account status, credentials, tokens, sessions, and connections. Enforcement capability varies across platforms; state clearly which parts terminate immediately, which carry latency, and how failures are detected.

Do not treat sending a disable command as proof of successful revocation. If the target system does not respond or the outcome is unclear, the request must remain tracked.

### 5.6. Cleanup and closing records

After blocking access capability, the account may be deleted or left unusable for a period per policy and platform capabilities. Deletion must coordinate with evidence requirements and remaining references.

Close the record only when outcomes are verified and remaining errors have clear handling. Reporting "deleted" while an account still remains on another target is a false state, even if the business task finished.

## 6. Expiration must be defined precisely

### 6.1. Three timestamps easily confused

Distinguish account creation time, time the account is allowed to be used, and end time. If created early for preparation, the account should not accidentally allow login before the approved window.

An illustrative limit calculation:

```text
effective_end = earliest_of(
    activation_time + approved_duration,
    absolute_end_deadline,
    policy_limit
)
```

For example, the approved window ends at 14:45, and maximum duration is 30 minutes. If activated at 14:05, the end time is 14:35. If activated at 14:30, access lasts only until 14:45 rather than extending past the window to get a full 30 minutes.

If an approval is valid only to start within a timeframe, add an activation cutoff condition. An approval granted long ago should not be usable to spin up an account at any arbitrary future time.

### 6.2. Renewal is a new permission decision

Renewal requires confirming the task remains valid, whether scope changed, and whether the new duration complies with policy. Record the decision-maker or rule alongside rationale.

Auto-renewing simply because a window remains open or a job has not reported completion can turn a temporary account into a continuously active account. When tasks routinely exceed limits, review work design rather than extending indefinitely.

### 6.3. Enforcement must not rely solely on the UI

Enforcement systems require a trusted time source and mechanisms aligned with expiration. Clocks on user machines or timers on web pages are insufficient bases for target revocation.

If revocation depends on a central orchestrator, determine what happens when the orchestrator or network is disrupted. Combining target-side expiration mechanisms with subsequent reconciliation and handling may be needed, depending on platform support.

## 8. Least privilege and protecting the provisioner

### 8.1. Grant enough for the function, not by generic label

Needs like "support service A" must be made concrete. Support staff may only need to view allowed diagnostic data and restart that service, without reading all secrets, altering access policies, or administering other services.

Check both direct and inherited permissions. A new account can still receive broad permissions from being added to an inappropriate default group or from target policies applying to a large account set.

### 8.2. Temporary accounts do not automatically prevent creating lasting permissions

If the account holds permissions to create users, assign roles, or modify authentication mechanisms, it can create additional access outliving the account itself. Deleting the original account will not automatically revoke all those changes.

Therefore, restrict permission-management actions if the task does not need them. If work genuinely requires permission changes, record generated objects and inspect them during termination or post-event review.

### 8.3. The provisioner's identity is also privileged

A provisioner capable of creating accounts or assigning roles must itself be controlled by PAM. It should not arbitrarily accept any role name, target, or parameter from requesters.

Constrain allowed templates, request sources, target scopes, and execution identity permissions. Anyone permitted to modify provisioning workflows or permission templates can affect permissions of accounts created later.

Provisioner evidence should help correlate requests with target operations, without logging credential values.

## 9. Revocation is incomplete if dependent resources remain

### 9.1. Sessions, tokens, and connections

Disabling an account can block new authentications yet does not guarantee all old sessions end immediately. Some systems evaluate permissions per request, while others retain state inside tokens or sessions.

Identify concrete mechanisms and supported termination methods. If instantaneous revocation is impossible, identify remaining validity windows and bound them in design rather than merely labeling "expired".

### 9.2. Tasks, data, and ownership

An account may have created scheduled tasks, files, data objects, keys, or permission references. Deleting the account can leave unowned resources or break work that must persist.

Do not clean up by bulk-deleting everything tied to the account without classification. Identify which resources must be revoked, which are legitimate business outputs requiring ownership transfer, and which must be retained for investigation.

Handling references to deleted accounts varies across systems. If names are reused, also check permission-mapping mechanisms to avoid accidentally attaching old objects to a new subject.

### 9.3. Preserving evidence independent of account existence

Logs must store enough identifiers and relationships to remain intelligible after the account is deleted. Do not rely solely on looking up current names in a user directory.

Retain grant IDs, target account identifiers at usage time, recipients, targets, and timestamps. Keeping metadata for audits does not require keeping unneeded credentials in reports or tickets.

## 10. End-to-end example: supporting a production service

### 10.1. Context

A support specialist is authorized to inspect defined diagnostic data and restart service A on a production server. The work has a window ending at 14:45 and a maximum usage duration of 30 minutes. The target platform requires an individual account on the host to perform the assigned functions.

The account is bound to that exact specialist, an incident ID, and a specific target. The account needs neither full-host administrative permissions nor the ability to create other accounts.

### 10.2. Sample progression

| Time or stage | Desired state | Required evidence |
| --- | --- | --- |
| Approval | No access capability beyond preparation scope | Recipient, task, target, permissions, and duration |
| Pre-window creation | Account prepared but not yet usable | Target identifier, permissions, status, and creation outcome |
| 14:05, activation | Permissions active until 14:35 per approved limit | Activation confirmation, factor, and session or grant ID |
| During task | Performs only assigned functions | Actions, target, outcomes, and actor linkage |
| Early finish or 14:35 | Begins ending usage capability | Termination reason and revocation operations |
| Post-reconciliation | Account and factors no longer usable out of policy | Target result, session handling, resources, and closure record |

If the specialist starts late at 14:30, the absolute 14:45 cutoff shortens usage to 15 minutes. Exceeding the limit requires a valid renewal decision rather than silently recalculating the window.

### 10.3. Illustrative orchestration logic

The pseudocode below describes orchestrator responsibilities, not directly runnable code:

```text
provision_account(request):
    verify identity, approval, scope, and duration
    reconcile request_id to avoid duplicate_creation on retry
    create or verify account matching grant on target
    assign permissions per approved_template
    configure limits and access_factors
    verify_actual_state
    if error:
        block usability_of created_parts if_possible
        log failed_parts and track until resolved

terminate(grant):
    stop allowing new_access under grant
    handle related permissions, account, credentials, and sessions
    reconcile generated resources or permissions
    verify_outcome_at_target
    if unverified:
        keep pending_state and alert
    if complete:
        save evidence and close grant
```

When a request is canceled concurrently with provisioning, verify state before allowing use and handle created artifacts. A "canceled" record at the portal is insufficient if the account finishes creating on the target side afterward.

## 11. Monitoring and handling lifecycle errors

### 11.1. States to distinguish

States such as requested, approved, provisioning, active, revoking, revocation-failed, and closed can be used. Exact names depend on the system, yet business intent must be separated from technical outcome.

Expired means no longer allowed for use under policy. Revoked means enforcement mechanisms reached a verified outcome. Time may separate these two events, and that interval must be tracked.

### 11.2. Cases requiring detection

| Situation | What needs checking |
| --- | --- |
| Account exists past deadline with no handling record | May have been forgotten or lost inventory sync |
| New access occurs after deadline | Revocation ineffective, alternate path exists, or wrong time config |
| Provisioning succeeds on some targets, fails on others | Handle per-target state; do not close based on aggregate outcome |
| Canceled account still activates | Possible coordination failure between decision and target operation |
| Multiple consecutive renewals | Actual need or limits are misunderstood |
| Account self-creates permissions, keys, or identities | Check change scope and persistence capability |
| Revocation job fails or does not run | Reconcile leftovers and use fallback handling mechanism |

Do not resolve revocation failures by auto-renewing so reports no longer show overdue items. Preserve the true expiration event, record unrevoked parts, and track until resolved.

When signs point to exposed credentials or account takeover, handle it as a privileged access incident. Beyond disabling the account, inspect sessions, permissions, and changes generated during the affected window.

## 12. Useful evidence and metrics

A complete evidence chain must connect:

> Need → receiving person or workload → approval → target account → granted permissions → activity → revocation and cleanup.

Do not record passwords, tokens, or keys in this chain. Credential identifiers and management references alongside grant or revocation outcomes can be used.

Useful metrics include active temporary accounts, overdue accounts lacking verified revocation, access-termination latency, partial provisioning failure rate, unowned accounts, and renewal counts. Fast provisioning time is an operational trait; it does not replace permission restriction and revocation quality.

Also reconcile actual existence at targets against orchestration records. Counting only closed requests can miss accounts created and orphaned due to mid-flight errors.

## 13. Common mistakes

| Misconception | Understanding to use |
| --- | --- |
| Having an expiration date in a ticket is enough | Expiration must be enforced with verified outcomes |
| Temporary accounts can be granted full privileges | Time limits still require action and resource limits |
| Password expiration means the account stops being usable | Mechanisms may only prompt for password change; verify platform |
| Deleting the account deletes all permissions and changes it created | Resulting permissions or resources may persist |
| Disabled account means old sessions certainly ended | Sessions, tokens, and connections may have separate mechanisms |
| Sharing one temporary account among multiple people gives enough traceability | Actor must be bound to each usage instance |
| Names can be reused without grant IDs | Names alone cannot distinguish account generations |
| Cleanup job ran means revocation succeeded | Reconcile actual outcomes and handle failed parts |
| Closing the business task means skipping cleanup | Access lifecycle must still end with evidence |

## 14. Practice exercise

A vendor is granted a temporary administrative account for 48 hours for maintenance. The end date sits only in a ticket. The password is sent over an unmanaged channel and shared by two engineers. After the work, operations deletes the account without checking active sessions, scheduled tasks, or created permissions.

Analyze:

1. Which duration layers were neither defined nor enforced?
2. Why is full accountability impossible solely from the target account name?
3. How must credential issuance and permission restrictions change?
4. What must be checked before and after deleting the account?
5. Which records must be kept for investigation after the account no longer exists?

**Answer guidance:** bind the account or session to each individual, define limits and enforcement mechanisms, manage authentication factors, and reduce permissions by task. Termination must handle sessions, credentials, generated permissions, and dependent resources. Evidence must retain target identifier, grant ID, permission recipient, actions, and revocation outcome rather than only a deleted account name.

## 15. Takeaways

A temporary privileged account is an object with a managed lifecycle, not merely an account created fast with intentions to delete soon. Temporariness is meaningful only when termination conditions are enforced and outcomes are verifiable.

Manage receiving subject, target account, permission scope, credentials, sessions, and generated resources together. Combining least privilege, JIT/JEA, vaulting, and end-to-end evidence reduces leftover accounts while preserving audit and incident-response capability after the account ends its lifecycle.
