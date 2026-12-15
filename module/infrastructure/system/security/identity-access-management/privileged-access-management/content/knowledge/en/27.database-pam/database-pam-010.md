# Database break-glass

## Lesson objectives

After this lesson, you can:

- Determine when emergency database access needs to be activated.
- Design fallback access paths usable when a normal component fails.
- Bound identity, privileges, targets, and duration during a break-glass event.
- Protect credentials and evidence under degraded operational conditions.
- Close privileges, handle residual sessions, and verify data state post-incident.

## 1. What is database break-glass?

**Database break-glass** is a prepared emergency privileged access mechanism used to resolve a situation that cannot be addressed in time through normal operational paths.

For example, the enterprise identity system fails while a production database has a session causing severe blocking. The on-call team needs an authorized path to diagnose and execute a specific recovery task.

Break-glass does not mean an account permanently holding all privileges, a password shared across the team, or bypassing all controls. It is an exception workflow with:

- Activation conditions.
- Authorizing party and executor.
- Target, actions, and boundaries.
- Method to issue or retrieve credentials.
- Minimum evidence.
- Closure point and verification.
- Post-incident review.

### 1.1. Desired outcomes

A successful usage is not merely "got into the database." Three outcomes must be achieved:

1. Resolve or reduce the incident impact.
2. Preserve the ability to know who did what and why.
3. Close temporary privileged capabilities and address remaining consequences.

If service recovers yet the emergency account remains open outside plan, the PAM task is incomplete.

### 1.2. This lesson is not a recovery runbook for every engine

Technical examples use PostgreSQL 18 to clarify certain differences regarding roles and sessions. Restoring authentication, terminating sessions, or repairing data must follow the specific engine, version, hosting model, and organization-accepted procedures.

There is no single safe universal break-glass command for all databases.

## 2. When should it be activated?

An appropriate situation typically involves both emergency urgency and proof that normal paths cannot suffice.

| Situation | Question before activating |
|---|---|
| SSO or IdP outage | Is the database still up and is a prepared independent auth path available? |
| Primary gateway or PAM outage | Is the fallback path within approved scope? |
| Normal administrator locked out | Is it truly missing admin privilege, or a network, certificate, or service issue? |
| Need to handle disruptive session | Have the exact session and consequences of stopping it been identified? |
| Suspected compromise of admin credential | Is the emergency path still trustworthy? |
| Need emergency repair of data state | Is there a plan, conditions, and verification or recovery method? |
| Control plane or database unavailable | Can SQL access fix it, or must infrastructure layer be addressed first? |

### 2.1. Emergencies need criteria, not just feelings

Organizations should predefine impact levels, response times, and who can declare an emergency.

Internal criteria might be critical function outage, risk of data loss, or an active attack. Those criteria must fit real systems; there is no fixed time threshold universal to every organization.

### 2.2. Needs that do not qualify as break-glass

- A routine task whose permissions were not requested in advance.
- Wanting to skip change control.
- Not wanting to wait for an owner when no emergency impact exists.
- Needing to read extra data for routine investigation.
- A convenient tool failed while another valid operational path remains available.

If break-glass becomes daily practice, fix the normal privilege design or workflow.

## 3. Distinguishing privilege layers

Databases can depend on multiple administrative layers:

| Layer | Typical capability | What not to infer |
|---|---|---|
| Enterprise identity | Authenticates humans and grants groups | Automatically holds SQL privileges in every database |
| PAM or gateway | Issues sessions, safeguards credentials, logs requests | Automatically controls all direct connection paths |
| Database identity | Connects and exercises granted SQL privileges | Automatically has privileges to alter OS or cloud services |
| OS or container platform | Manages processes, files, or runtime per permissions | Automatically recovers all data or keys |
| Cloud control plane | Manages database service per provider features | Equivalent to full superuser inside engine |
| Key and backup systems | Protects or recovers data per design | Can bypass all key or consistency requirements |

A provider-managed database may restrict operations an administrative account can perform. Do not take a self-managed database runbook and apply it verbatim to a managed service.

### 3.1. Pick the right layer to remediate

If the database ran out of disk or the control plane is failing, having an SQL administrative password may not solve it. If the cause is a query holding locks, changing network configuration may not be the needed task.

Determine the root-cause hypothesis and corresponding action before opening high privileges.

## 4. Preparing fallback paths by failure scenario

### 4.1. Map dependencies

An example analysis:

~~~text
On-call responder
  │
  ├── Admin workstation
  ├── Approval and communication channels
  ├── Credential store / session issuance mechanism
  ├── Additional authentication factor
  ├── Network, DNS, and certificates
  └── Target database or control plane
             │
             └── Audit sources and evidence storage
~~~

For each branch, ask what happens if that component fails or is compromised.

### 4.2. Avoid dependency loops

For example, the emergency password resides in a vault accessible only via the very IdP currently down. The fallback path exists on paper yet fails in the needed scenario.

Another example is backup decryption keys reachable only from the same cloud account currently locked out. Design plans around concrete failure risks rather than merely stashing an extra copy of a password.

### 4.3. Sufficiently independent yet still controlled

Every component need not have a completely separate duplicate. Define which failures the fallback plan must survive and test them.

An independent path that nobody monitors, uses stale credentials, or opens to the whole network can create greater risk than the original recovery goal.

### 4.4. Distinguish outage from compromise

When an IdP has only a technical outage, prepared alternate devices and identities can be used.

If an IdP, vault, or admin machine is suspected compromised, re-evaluate trustworthiness of credentials and any sessions issued from them. Do not automatically switch to another path sharing the suspected-compromised source.

## 5. Emergency access models

### 5.1. Pre-staged emergency identity

A dedicated principal exists prior to the incident, with defined privileges and credential protection mechanisms.

The advantage is reducing dependence on creating principals during an outage. The risk is long-lived credentials or privileges if unmanaged.

Determine which login paths stay always available, which are opened by decision, and who can alter that state.

### 5.2. Temporary identity or privilege issuance

An independent system can create or activate privileges upon a valid emergency request.

This model reduces standing privileges yet depends on availability of the issuing party. If the permissions needed to activate sit behind the failing component, the design fails the scenario.

### 5.3. Recovery through platform or vendor

Some scenarios require platform-layer administrative paths or formal vendor support procedures.

That is a separate privileged path needing an owner, verification channel, bounds, and evidence. Do not merely write "contact support" without preparing who may contact them and how ownership is proven.

### 5.4. Do not pick a model by slogan

"Zero standing accounts" or "always keep a backup account" alone is insufficient to decide. Compare recoverability, privilege scope, and abuse paths.

A system may combine multiple models for different scenarios.

## 6. Bounding privileges before incidents

### 6.1. Do not grant superuser by default

Viewing status, handling a session, or restoring a specific privilege can require different privilege sets.

Create clearly scoped capabilities where the engine permits:

- Observation and diagnostics.
- Handling verified sessions.
- Adjusting a configuration group.
- Restoring access privileges.
- Repairing data per dedicated plan.
- High-level administration only for tasks truly requiring it.

A principal holding both role management and full data read privileges requires stronger controls than a narrow diagnostic principal.

### 6.2. Narrow privileges must be verified for effectiveness

Do not inspect only direct grants. Review memberships, role-switching capability, ownership, privileged routines, and privileges granted via other paths.

A role named emergency-readonly does not guarantee read-only if still permitted to invoke routines that alter data.

### 6.3. LOGIN state and password expiration are not the same thing

In PostgreSQL, LOGIN/NOLOGIN controls whether a role can be used as an initial login identity. VALID UNTIL is password expiration, not an overall role expiration, and does not apply identically to non-password authentication. [PostgreSQL 18: CREATE ROLE](https://www.postgresql.org/docs/18/sql-createrole.html).

The design implication is never using a password attribute to claim all emergency access will terminate automatically on time.

Also, if choosing to lock login when unused, know who can unlock it and via which path when normal administrative paths are failing.

## 7. Safeguarding credentials and recovery factors

### 7.1. Fallback credentials still need a lifecycle

Inventory should include:

- Principal and targets the credential opens.
- Operational owner and security owner.
- Storage location.
- Who can request, approve, and retrieve the credential.
- How values are issued or rotated.
- Most recent usability check.
- Permitted copies or backup versions.
- Procedure if storage is unavailable.

Do not record secret values in inventory tables.

### 7.2. Real separation of duties

For high-consequence credentials, multiple people may be required to unlock access. Yet all recovery paths must be examined.

If one person administers the vault, recovery email, MFA devices, and approver list, splitting two buttons in a UI does not create independent control.

### 7.3. Do not create uncontrolled emergency copies

Passwords in private chat, personal docs, or screenshots can become long-lived unmonitored access paths.

Permitted fallback copies need defined location, access controls, testing method, and rotation after use or exposure risk.

### 7.4. Do not assume MFA sits directly at the database

MFA may be enforced at an access layer ahead of the database or via a system-supported authentication mechanism. Check whether direct connection paths undergo the same control.

An emergency path bypassing the gateway can have a different authentication model. That difference must be assessed and approved in design, not ignored during an incident.

## 8. Responsibilities during activation

A break-glass event requires clear responsibilities, even if an organization merges some roles based on risk.

| Responsibility | Content |
|---|---|
| Incident commander or coordinator | Determines priority, need, and emergency scope |
| Authority unlocking privileges | Verifies activation criteria and bounds |
| Executor | Uses privileges strictly for purpose and updates status |
| Observer or verifier | Reconciles actions and final state |
| Database owner | Evaluates data and operational impact |
| PAM/security owner | Tracks privilege issuance, credentials, and revocation |

### 8.1. Prepare when primary approvers are unavailable

Procedures should predefine alternates or emergency activation authority under specific conditions.

Post-incident review adds control, yet does not replace all pre- or mid-activation authority. Do not let an executor create an unbounded exception merely because the primary approver is absent.

### 8.2. Extension is a new decision

If unfinished within the window, re-evaluate scope, justification, and duration. Do not silently keep the principal active into the next on-call shift.

If handing off to another executor, update identity linkages and exposed credentials.

## 9. Activation runbook

### Step 1: Confirm incident and need

Record incident ID, impact, failing normal path, and needed task. Confirm the database can still serve the planned access.

### Step 2: Select a trustworthy path

Cross-check against prepared scenarios. Verify devices, credential sources, network, and authentication mechanisms.

If compromise indicators exist, re-evaluate trust before supplying strong credentials.

### Step 3: Lock in scope

Specify instance or cluster, database, environment, principal, and permitted actions.

Hostnames or environment labels alone can mislead. Use platform-appropriate stable identifiers and verification markers.

### Step 4: Record authority and duration

Record who unlocked privileges, executor, window, bounds, and stop conditions. Notify designated recipients per plan.

### Step 5: Prepare minimum evidence

Identify which logs still work, storage locations, and how progress is recorded when a source fails. Protect evidence from the active privileged path itself wherever possible.

### Step 6: Provision or retrieve access

Execute via the designed path. Bind the issuance to individual identity and incident ID.

Do not put credentials into tickets, easily collected command-line arguments, or screen recordings.

### Step 7: Verify target and privileges

Confirm exact database, effective role, and scope. Perform read-only/non-mutating checks before high-consequence actions.

### Step 8: Execute, verify, and update

Document step-by-step results, changed conditions, and next decisions. When outcomes are uncertain, reconcile before retrying.

### Step 9: Transition to closure workflow

As soon as emergency need ends, handle privileges, sessions, credentials, and data state. Do not wait for the entire post-incident report to begin closing access capabilities.

## 10. Single-use plan template

The following example is an internal document model, not a product configuration:

~~~yaml
request_id: INC-LAB-042
purpose: Diagnose and stop one verified blocking query
target:
  environment: training
  database_cluster: payments-lab-cluster
  database: payments_lab
access:
  identity_path: approved-emergency-path
  window_minutes: 30
  allowed_actions:
    - inspect_session_metadata
    - cancel_verified_query
  excluded_actions:
    - bulk_data_export
    - unrestricted_dml
    - schema_change
    - role_delegation
verification:
  - confirm_target_and_execution_identity
  - record_approved_session_identifiers
  - verify_service_health_after_action
closure:
  - stop_new_emergency_access
  - reconcile_existing_sessions
  - restore_credential_and_network_posture
  - review_changes_and_remaining_exceptions
~~~

Names and durations are illustrative. Listing allowed_actions in a document does not make the database reject other actions; corresponding enforcement and monitoring mechanisms are required.

## 11. PostgreSQL session observation examples

The SQL statements below illustrate authorized diagnostic queries only. This lesson does not connect to real databases or execute administrative commands.

### 11.1. Check connection context

~~~sql
SELECT
    session_user,
    current_user,
    current_database(),
    inet_server_addr(),
    inet_server_port(),
    pg_backend_pid();
~~~

Compare results against managed system identifiers. Addresses may be insufficient to identify cloud resources or environments behind proxies.

If context does not match plan, stop and verify rather than continuing simply because the connection succeeded.

### 11.2. Observe emergency identity metadata

~~~sql
SELECT
    pid,
    backend_start,
    usename,
    datname,
    application_name,
    client_addr,
    state,
    xact_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE usename = 'bg_example_operator'
ORDER BY backend_start;
~~~

Role name is illustrative. Privileges and observation completeness depend on the executing identity. pg_stat_activity is a source observing current activity, not a complete historical audit store. [PostgreSQL 18: pg_stat_activity](https://www.postgresql.org/docs/18/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW).

The example omits full query text because it can contain sensitive data or parameters.

### 11.3. Do not rely solely on an old PID as evidence

Before acting on a session, re-verify start time, login user, database, and relevant state. A process identifier may be insufficient to identify the same session over time.

application_name aids correlation but is not by itself trustworthy individual identity evidence.

### 11.4. Cancel differs from terminate

In PostgreSQL, pg_cancel_backend aims to cancel the current query; pg_terminate_backend aims to end the session. Functions have separate permission requirements. Without a positive timeout wait, the return value of terminate may only reflect sending the signal, so state must be verified afterward. [Server Signaling Functions](https://www.postgresql.org/docs/18/functions-admin.html#FUNCTIONS-ADMIN-SIGNAL).

Do not mechanically substitute terminate for cancel. Assess transactions, locks, application retries, and service impact.

This lesson does not provide bulk session-termination commands. Intervention must target verified subjects only.

## 12. Bounded execution during an incident

### 12.1. Prioritize actions solving the identified cause

If the goal is resolving one blocking query, do not use that privilege window to edit roles, run migrations, or export data "for convenient investigation."

Every out-of-plan change must be evaluated and recorded under defined emergency authority.

### 12.2. DML and DDL require separate plans

Modifying or deleting data may require confirming targets, state conditions, transactions, and outcome verification. Structural changes can acquire locks or disrupt applications.

Do not conclude an operation is safe merely because a DBA performs it. Technical permission and correctness of the change are two separate matters.

### 12.3. Do not treat disabling controls as the default reflex

Changing authentication or network barriers can open a far wider scope than the needed task.

In PostgreSQL, pg_hba.conf participates in selecting authentication methods per connection and matching rules. Rule ordering matters. [The pg_hba.conf File](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html).

If a runbook genuinely needs to alter a control, ensure narrow scope, before/after configuration evidence, a recovery plan, and testing of disallowed paths. Do not open authentication broadly as a default break-glass step.

### 12.4. Timeout is an unknown outcome until reconciled

An operation may have completed while the client received no response. Re-running can cause a second execution impact.

Reconcile database state, operation IDs, and relevant data before deciding to retry. For changes with external side effects, reconcile the receiving side too.

## 13. When audit or PAM systems are degraded

### 13.1. Prepare degraded operational modes

Runbooks must predefine:

- What may still be executed when the primary audit source fails.
- Which actions must halt for lack of verification capability.
- Where compensating evidence is collected.
- Who has authority to accept remaining observation depth.
- When escalation or halting is mandatory.

This is a risk-based design decision, not an ad-hoc choice by whoever holds the credential.

### 13.2. Compensating evidence must be protected

Signed operation logs, an independent observer, or surviving platform log sources may be needed. Protect read/write permissions and tie records to the event.

Do not put credentials or full customer data into temporary logs.

### 13.3. Statement logs can contain secrets

PostgreSQL has multiple options for log destinations and contents. Configure, test coverage, and protect logged data. [Error Reporting and Logging](https://www.postgresql.org/docs/18/runtime-config-logging.html).

Logging all statements does not create flawless evidence and can expose literals or parameters. Screen recordings also do not prove absence of activity over other connections.

### 13.4. Do not paper over gaps

If a period of activity lacks sufficient evidence, reports must explicitly state the timeframe, scope, and remaining sources. Do not reconstruct logs as if they were collected live at that moment.

Distinguish direct records, multi-source reconstruction, and post-event narratives.

## 14. Emergency privilege closure workflow

Closure must be coordinated per system capability, avoiding locking out recovery paths before termination plans are ready.

### Step 1: Confirm emergency need has ended

The incident owner and database owner identify which tasks completed, which continue running, and who keeps monitoring.

### Step 2: Block out-of-plan new issuance or usage

Close requests or new activation capabilities, handling temporary privileges and network paths per design.

Closing checkout in a vault does not erase knowledge of a password from someone who already saw it.

### Step 3: Inventory sessions and transactions

Identify relevant connections, effective privileges, and open or inconclusive transactions.

Do not blindly terminate all connections sharing a database. Select targets and actions by evaluated impact.

### Step 4: Handle existing privileges and sessions

Revoke grants, memberships, or special capabilities within exact scope. Close or hand over necessary sessions per runbook.

Do not assume NOLOGIN, password expiry, or credential rotation automatically closes all previously authenticated sessions.

### Step 5: Handle exposed credentials

If a long-lived secret was supplied to a user or risked exposure, rotate and verify per policy. Inspect copies in tools, profiles, and temporary stores.

Temporary credentials must be closed or tracked to provable invalidation. Do not merely delete values from the PAM UI.

### Step 6: Restore protective configuration

Reconcile network, authentication, logging, roles, and exceptions against intended state. Verify automation does not re-create closed access paths.

### Step 7: Reconcile data and consequences

Revocation does not undo committed DML, roles granted to others, or exported data. Every consequence needs an outcome or an assigned owner.

### Step 8: Independent verification and record closure

The verifier reconciles the plan against actual activity, records unknowns, and closes only when established criteria are met.

## 15. Verifiable closure criteria

| Criterion | Appropriate evidence |
|---|---|
| Emergency need ended | Confirmation and task status |
| No unauthorized re-issuance | Issuance system status and permitted checks |
| Temporary privileges handled | Grants, memberships, attributes, and check results |
| Remaining sessions have clear state | Session metadata and handling outcome |
| Credentials handled | Version IDs, rotation or invalidation results |
| Protective configuration restored | Configuration diff and access-path tests |
| No overlooked derived privileges | Reconciliation of created identities, grants, and tasks |
| Data state verified | Outcome checks or exception remediation plan |
| Evidence protected | Storage location, access permissions, and provenance |
| Exceptions managed | Owner, justification, and resolution deadline |

Credential values need not be placed into records to prove these conditions.

## 16. Scenario: SSO outage and blocked service

A payment application experiences surging latency. On-call identifies signs of lock waits in the database, but SSO is down so the normal administrative path cannot open.

### 16.1. Activation decision

The coordinator confirms impact and activates a rehearsed emergency path. Initial scope covers observing metadata and handling one verified blocking query, without editing data or managing roles.

Credentials are retrieved via a still-trustworthy fallback mechanism, linked to the individual, and notified to the observer.

### 16.2. Pre-impact verification

The executor checks exact cluster and database, confirms effective identity, reconciles the suspected blocking session, and evaluates expected impact.

If facts do not prove that query is the cause, continue diagnosing or escalate; do not kill a session merely because it has run for a long time.

### 16.3. Execution and post-check

Apply actions matching approved privileges. Check session state, transactions, locks, and application health post-change.

If retries or unclear outcomes occurred, record and reconcile. Do not treat a boolean response from an admin tool as sole proof that service recovered.

### 16.4. Privilege closure

When normal administrative paths recover and no emergency tasks remain, block new issuance, handle sessions, rotate credentials if exposed, and inspect temporary configs.

An appropriate report might read:

> Handled verified query and confirmed latency dropped. Emergency privileges were closed per plan; related connections have clear states. Long-lived credential was rotated and verified. Record remains open to review SSO root cause and supplement one interrupted evidence source.

Do not record "all access has been revoked" if one layer remains unverified.

## 17. Drills and periodic testing

### 17.1. Test by failure scenario

Do not check only that the password can log in. Rehearse:

- IdP unavailable.
- Primary PAM or vault outage.
- Primary approver unavailable.
- Management network or DNS incident.
- Fallback credential or MFA factor unusable.
- Suspected compromise of admin device.
- Primary audit source disrupted.
- Lost response while executing an operation.
- Unable to close a session in the expected way.
- Automation re-granting a revoked privilege.

### 17.2. Use appropriate environments and data

Test high-consequence tasks in simulated environments or under approved plans. Do not use production credentials in guides or public recordings.

Testing must also revoke and clean up secrets after use.

### 17.3. Measure both opening and closing capability

Useful metrics include:

- Time to reach the emergency path.
- Time to verify exact target and privileges.
- Percentage of drills with sufficient evidence.
- Time to block new issuance and handle sessions.
- Number of overdue credentials or exceptions.
- Number of unplanned derived privileges.
- Time to complete post-incident review.

A path that opens very quickly yet cannot be closed does not fully satisfy PAM goals.

## 18. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Keeping only one strong password | Misses network, IdP, and recovery paths | Map and test dependencies |
| Fallback vault still needs the failing IdP | Unusable when needed | Design around failure scenarios |
| Granting superuser for every task | Increases mistake blast radius | Prepare task-based capabilities |
| Sharing credentials across an entire shift | Hard to attribute and revoke | Individual linkage and disclosure control |
| Putting secrets into tickets | Creates long-term exposure source | Store only necessary metadata |
| Assuming gateway MFA covers direct paths | Misses authentication differences | Check all connection paths |
| Using password expiry as privilege duration | Roles or sessions may remain | Separate lifecycles |
| Broadly disabling auth for quick entry | Opens wider attack surface | Use prepared narrow paths |
| Stopping all long-running sessions | Causes unintended outages or rollbacks | Verify exact target and impact |
| Treating signal sent as work done | Misses real state | Check post-operation state |
| Closing PAM request while keeping sessions | Privileged capability remains | Reconcile sessions and privileges |
| Changing password and ignoring edited data | Misses consequence handling | Inspect commits and final state |
| Having no compensating audit source | Loses ability to explain actions | Prepare degraded operations |
| Reviewing only during real incidents | Runbooks and credentials go stale | Rehearse and update owners |

## 19. Practice

### Exercise 1: Checking dependency loops

Emergency credentials sit in a vault unlocked only by SSO. SSO depends on the very service whose database needs recovery.

Draw the dependency loop, identify failing scenarios, and propose a controlled fallback path. Describe how to test and protect that path.

### Exercise 2: Splitting privileges by task

On-call needs to inspect sessions and handle one blocking query. They do not need to read all data or manage roles.

Define the capability scope and required evidence. Explain why defaulting to a full-privilege admin account struggles to meet least privilege.

### Exercise 3: Expired password yet open session

A principal using password auth has passed expiration, yet an emergency connection opened earlier still needs assessment.

Distinguish new authentication, role privileges, sessions, and transactions. Design a closure workflow without relying on a single expiration attribute.

### Exercise 4: Primary audit fails

During a break-glass event, the central log source is down while platform logs and an observer remain.

Determine permitted actions under an assumed policy, compensating evidence, and how to report gaps. Do not put credentials or customer data into minutes.

### Exercise 5: Unclear operation outcome

A tool reports sending a session-termination request, yet the application has not recovered and transactions require reconciliation.

Write verification steps before proceeding. Distinguish request-sent success, actual session termination, and whether the service root cause was resolved.

## 20. Key takeaways

Database break-glass is a prepared and controlled recovery capability, not just a powerful account. It must work in needed scenarios, stay bounded to the task, and protect both identities and evidence.

A usage event concludes only when emergency needs are resolved, related privileges and sessions have clear states, credentials are re-managed, and data consequences are reconciled. The ability to close and prove termination matters as much as the ability to open access.
