# Service account interactive login

A service account was created to run an invoice processing task. After several incident responses, operations began using that same account to log into servers, open terminals, and edit data. The workload account gradually became a shared team account.

The service still runs, yet a query bearing the service account's name could come from the program, an engineer, or someone who obtained the credential. The ability to distinguish action sources degrades, and application permissions turn into arbitrary manual permissions for anyone holding the credential.

In Privileged Access Management (PAM), **service account interactive login** is the problem of controlling humans or interactive sessions using an identity meant for a service. The design must protect that boundary without accidentally blocking login types the workload genuinely needs.

This lesson focuses on identifying login surfaces, crafting policies, implementing platform-specific restrictions, testing, and retaining operational evidence. An account name starting with `svc_` or lacking a terminal window is insufficient proof that the boundary is enforced.

## 1. Learning objectives

After this lesson, you can:

- Distinguish interactive logins, service authentication, and human operations under a service identity.
- Build an allowed and denied access-path matrix for a service account.
- Explain why locking passwords, blocking one protocol, or disabling terminals is insufficient.
- Design diagnostic paths using personal identities, least privilege, and traceable evidence.
- Establish a time-bound exception workflow when runtime identity usage is genuinely unavoidable.
- Verify both that unauthorized access is denied and that legitimate workloads continue running.

## 2. What does interactive login mean?

Interactive login is typically a session in which a human authenticates and drives the environment step by step: console login, remote desktop, or opening a shell.

However, protection goals should not stop at whether a screen or terminal exists. The broader control question is:

> Who can directly execute arbitrary actions under the service account identity, through which paths, and with what evidence?

Someone running remote commands without requesting a terminal can still exercise service account privileges. Someone opening a database session with application credentials is also using the application identity, even without logging into the OS.

Conversely, a service process authenticating automatically to a database is not a human session merely because the target system creates a connection session.

Distinguish two layers:

| Inspection layer | Question | Example |
| --- | --- | --- |
| Platform-classified login type | Is this console, remote interactive, service, batch, or network? | A service started by the service manager |
| Purpose and control capability | Who makes decisions and what can they do under that principal? | An engineer using runtime credentials to edit records |

Login type is important technical data. It does not by itself explain the full intent or privilege level of the party using the access path.

## 3. Four identities to separate clearly

Suppose the `invoice-worker` application runs in production:

1. **The operator** has a personal account for authentication and accountability.
2. **An elevated administrative identity** lets that person perform approved tasks within a time window.
3. **The service's OS identity** determines the process's local permissions.
4. **The target resource access identity** determines permissions on databases, APIs, or storage.

These layers may relate, yet should not be treated as a single account.

Someone allowed to view logs does not implicitly gain runtime credentials. An account running a service does not implicitly need RDP or SSH rights. A service does not need server admin rights merely because operators occasionally need those rights to resolve incidents.

If a workload accesses multiple systems with multiple principals, interactive login policy must inspect every principal. Blocking an OS user's shell does not block using a copied API key.

## 4. Why restrict service account interactive login?

### 4.1. Preserve accountability

If three people log in using `svc_invoice_prod`, target system logs may only record `svc_invoice_prod`.

A PAM gateway can add evidence of who opened the session, approvals, and session actions. However, that does not mean all direct access paths are controlled. If credentials can be used outside the gateway, the accountability chain still has gaps.

Prefer operators using personal identities and appropriate permissions rather than borrowing the workload's identity.

### 4.2. Reduce abuse paths for exposed credentials

An exposed runtime credential is already an incident to handle. If the account is also permitted to open shells or desktops, attackers gain extra ways to use that credential to control the environment.

Blocking unnecessary paths shrinks the usable surface. It does not render exposed credentials harmless: API, database, or other resource permissions must still be evaluated.

### 4.3. Avoid expanding privileges for manual tasks

A service only needs to read a queue and write results. When humans use that account to edit configs, they may request file write rights, database edit rights, or process management rights.

Over time, runtime scope grows to serve human work. Separating operational paths keeps service permissions aligned with automated tasks.

### 4.4. Keep credentials within intended delivery paths

Every time a password is sent over chat, a key is copied to a laptop, or a token is saved in a personal tool, another location requiring control is created.

Managing credentials via a vault or identity platform works only when read permissions and credential usage are also restricted. Do not treat a “checkout password” button as the default operational path simply because a PAM product offers it.

## 5. Default policy and applicability scope

A sound policy can be stated as:

> Service accounts may only be used through execution paths defined for workloads. Interactive login and direct human usage are restricted per platform capabilities. Every exception must have an accountable owner, scope, time limit, and evidence.

Policies should clearly specify:

- Which accounts fall under service account scope.
- Which workloads, environments, and hosts may use the account.
- Permitted login types or authentication paths.
- Prohibited login types or authentication paths.
- Who manages configurations and credentials.
- Alternative diagnostic paths for operators.
- How exceptions are granted and revoked.
- Evidence to retain and who verifies outcomes.

Do not mechanically apply a single configuration across every system. Continuous services, scheduled jobs, and API-only integrations have different login requirements.

Nor should an account be allowed on every host merely because it is an organizational service account. Which hosts and workloads may use it is a separate boundary.

## 6. Building an access-path matrix

Before changing configs, build a matrix for each account or group of accounts with shared characteristics.

Illustrative example for `svc_invoice_prod`:

| Usage path | Actual need | Design decision | Required evidence |
| --- | --- | --- | --- |
| Service manager starts process | Yes | Allow on approved hosts and configs | Startup logs and process principal |
| Scheduler runs cleanup job | Unclear | Verify dependencies before deciding | Job record, permissions, and owner |
| Local console | No | Deny | Denial test result and effective policy |
| Remote desktop | No | Deny | Logs for corresponding login path |
| SSH shell | No | Deny | SSH tests and applied config |
| Non-TTY remote SSH command | No | Deny unless part of valid integration | Tests on exact remote-command path |
| Business API from runtime | Yes | Allow least privilege | Principal, resource, and target system outcomes |
| Personal tool connecting to database with runtime credentials | No | Restrict using available control layers | Credential read rights, network path, and DB audit |
| Operator reading logs via personal account | Yes | Allow per role | Human identity, permissions, and log scope |

“Unclear” is a finding needing investigation, not a reason to allow every path. Yet do not immediately block in production before knowing the impact on related jobs or services.

The matrix must reflect both primary and standby paths, including recovery hosts, failover nodes, and infrequent tasks.

## 7. Controls on Windows: distinguishing logon rights

On Windows, local logon, Remote Desktop logon, running as a service, running as a batch job, and network access are distinct rights. Policy must follow actual workload needs.

Common right names include:

| Right group | Purpose to distinguish |
|---|---|
| Log on locally / Deny log on locally | Interactive login at the machine |
| Log on through Remote Desktop Services / corresponding deny right | Interactive sessions via Remote Desktop |
| Log on as a service / corresponding deny right | Launching via the service mechanism |
| Log on as a batch job / corresponding deny right | Executing via batch mechanisms as appropriate tasks |
| Access this computer from the network / corresponding deny right | Accessing the machine via corresponding network mechanisms |

This table explains scope differences, not a configuration bundle to copy verbatim onto every host.

### 7.1. Do not equate “deny interactive” with disabling the account

Disabling an account or revoking all logon rights can stop the service from running.

The goal is denying unnecessary logon types while preserving legitimate logon types. For example, a service needs the log-on-as-a-service right without needing desktop login rights.

For scheduled jobs, identify the exact execution mechanism. Do not assume all automated tasks use the same logon type as continuously running services.

### 7.2. Account for effective rights and nested groups

An account may receive rights through multiple groups, local machine policies, and centralized policies. Deny rights can override corresponding allow rights.

Therefore, evaluate the resulting state on target machines rather than looking only at one newly added group. Changing a broad group can affect many services outside intended scope.

Do not target groups containing all users or all service accounts without verifying exact members and consequences.

### 7.3. Network rights are not copies of interactive rights

A service may need to access network resources. Denying interactive login does not automatically cover all network access; conversely, blocking network rights too broadly can break legitimate workload access.

Test exact protocols and target systems in the matrix. If a workload uses different identity representations locally vs. remotely, record the principal the remote side actually sees.

### 7.4. Re-verify after policy application

Verification workflows must check:

- Policy reached the intended hosts.
- Target accounts and groups received proper settings.
- New interactive logins are denied.
- Legitimate services and jobs start successfully.
- Existing sessions or old processes are handled per plan.

A policy change does not necessarily terminate all existing sessions. Plans must account for both new states and running states.

## 8. Controls on Linux/Unix: shell, SSH, and user switching

In Linux/Unix environments, multiple layers affect whether someone can act under a service's UID.

### 8.1. Non-login shells

A service account can be assigned a non-login shell if the workload does not need a login shell. Specific names and paths like `nologin` depend on the system.

That does not mean processes cannot run under that UID. The service manager can launch an executable directly without an interactive login session.

Nor should you infer backwards that a non-login shell blocks all execution mechanisms. Task runners, subsystems, or administrative tools may use different mechanisms.

### 8.2. Locking passwords does not revoke all credentials

Locking password authentication does not automatically prove SSH keys, certificates, tokens, trust relationships, or user-switching permissions are disabled.

Evaluate every path actually enabled on the host. Do not treat password status as a conclusion for the entire account.

### 8.3. SSH has multiple usage modes

Distinguish:

- Interactive shell.
- Remote command execution without a TTY.
- Connection forwarding.
- File transfer or subsystems.
- Custom configured automated integrations.

Blocking TTY allocation alone does not mean remote commands are blocked. Blocking passwords alone does not mean keys are blocked. Automated file transfers may be needed, yet should not justify arbitrary shells.

Reconcile effective SSH config, per-account or source-address conditions, and active authentication mechanisms. If exceptions exist for integrations, restrict exact actions and usage sources as supported by the platform.

### 8.4. Permissions to switch to the service UID

Someone with appropriate rights can use privilege elevation or administrative tools to run processes under the service UID without knowing the service's password.

Therefore, examine:

- Who can switch to the service account.
- Which commands can be run.
- Whether arbitrary arguments or dangerous environment variables can be passed.
- Whether allowed commands can spawn shells, edit scripts, or load plugins.
- Whether that person can edit executables or config files the service runs.

A permission to “run diagnostic script only” is no longer narrow if the grantee can also edit that script.

### 8.5. Host admin rights are a stronger boundary

System administrators may be able to control processes, read memory, or execute under the service identity. Do not claim a non-login shell stops all host administrators.

This risk must be controlled through host privileged access management: personal identities, properly scoped elevation, change control, audits, and appropriate protections.

Restricting service interactive login is one layer in the design, not a replacement for managing platform administrators.

## 9. Containers, cloud, and non-OS surfaces

In container or cloud environments, a service account may be a logical workload identity rather than a user with a password to log into a host.

Even so, a human can:

- Open an exec session inside a container.
- Modify the workload to run different code under the same identity.
- Attach the runtime identity to a workload they control.
- Read secrets provisioned to the application.
- Obtain tokens via permissions to use or impersonate the workload identity.
- Access databases using credentials extracted from runtime.

These operations do not always appear under the traditional “interactive login” label. They still allow humans to exercise service privileges.

Separately manage rights to access management consoles, exec into workloads, edit manifests or configs, read secrets, and use identities. Permission to view a workload's status should not implicitly include those rights.

If a principal can alter code the workload runs, it can affect how runtime permissions are used. Blocking direct token-fetch rights alone is insufficient while workload-modification paths remain wide open.

## 10. Operational paths replacing service account login

Policy is hard to sustain if every incident forces engineers to borrow runtime credentials. Provide tools suited to common tasks.

### 10.1. Observe before intervening

Provide visibility into:

- Process status and health checks.
- Application logs stripped of secrets.
- Queues, checkpoints, and error codes.
- Runtime identity metadata, not raw token values.
- Access denial events at target systems.

Log viewing rights must consider sensitive data inside logs, rather than granting every operator read access to all data by default.

### 10.2. Scoped operational actions

For example, tooling could allow:

```text
Operator authenticates with personal identity
    → requests restart of invoice-worker
    → checks permission for exact service and environment
    → records requester, rationale, and change ID
    → executes defined operation
    → records outcome
```

This is a conceptual flow, not a product configuration.

Restart rights must be evaluated alongside config-editing rights, executable paths, and content loaded by the service. If operators can replace files executed by the service, restart becomes an arbitrary code execution path.

### 10.3. Diagnose using separate identities

If data queries or API checks are needed, grant diagnosticians temporary permissions on needed resources using their personal identities.

Do not grant a copy of all runtime permissions by default. A question like “can the service read this record?” may need a test method under exact runtime context, yet does not necessarily require a full shell.

Controlled diagnostic endpoints or test tasks can be built. Such features need authentication, authorization, input limits, and auditing; do not turn them into arbitrary command-execution doors.

## 11. When diagnostics under the exact runtime identity are needed

Some failures only reproduce when the app runs with its exact identity, host, network, or credentials. Testing with an admin account may succeed and mask real authorization errors.

This need must be addressed via a specific workflow.

### 11.1. Start with lower-privilege checks

First determine what information is needed:

- What is the actual principal?
- Which resource is denied?
- Do credentials have the right source, scope, and validity?
- Are requests sent from the right host or workload?
- Which policy is effective at the target system?
- Is the failure authentication, authorization, or connectivity?

These questions can often be answered via metadata and audits without knowing passwords.

### 11.2. Prefer bounded diagnostic tasks

A controlled task can execute a single test under runtime context, such as reading metadata of a designated resource, then return filtered results.

Restrict resources and operations; log who triggered it and execution evidence; ensure inputs cannot turn into arbitrary commands or secret-reading paths.

Illustrative pseudocode:

```text
receive diagnostic_request from authenticated_operator

authorize(
    operator = diagnostic_request.operator,
    action = "check-invoice-read",
    environment = "production"
)

validate_target_against_approved_scope(diagnostic_request.target)

run_predefined_check_using_runtime_context()

record(
    operator_id,
    approval_reference,
    execution_id,
    runtime_principal_id,
    target_id,
    sanitized_result
)
```

Never return runtime tokens to the requester as part of test results.

### 11.3. When an exception session must still be opened

Grant only permissions needed for the stated purpose. Predefine expiration, entry point, approver, stop conditions, and policy restoration.

A session through a PAM gateway helps tie humans to activities and capture evidence per product capabilities. Simultaneously control direct access paths so exceptions do not create lasting side doors.

If credentials were disclosed to humans, closing the session does not invalidate the credential value. Assess replacing or revoking related credentials, sessions, and tokens.

## 12. Time-bound exception records

Exceptions should serve specific situations, not become daily login routines.

The example record below is a **documentation template**, not PAM system configuration syntax:

```yaml
interactive_access_exception:
  workload: invoice-worker
  environment: production
  runtime_principal: svc_invoice_prod
  requester_identity: operator-example
  reason: "Diagnose resource access error under exact runtime context"
  approval_reference: change-example-42
  allowed_entry_point: controlled-administration-path
  allowed_actions:
    - inspect-sanitized-runtime-metadata
    - execute-approved-diagnostic
  allowed_targets:
    - approved-invoice-resource
  start_time: approved-start-time
  expiry_time: approved-end-time
  credential_disclosure: prohibited-unless-explicitly-required
  evidence:
    - requester-and-approval-record
    - access-session-or-command-audit
    - target-system-events
    - restoration-result
  closure:
    - remove-temporary-access
    - verify-interactive-denial-restored
    - assess-credential-and-session-revocation
    - verify-service-health
```

Documented deadlines must be enforced via appropriate mechanisms. An expired ticket does not automatically remove added permission groups or terminate live sessions.

For break-glass, identified users, access scope, and post-review are still required. Emergencies may alter approval order per policy, yet do not remove requirements for temporary-access cleanup and evidence.

## 13. Safe restriction rollout workflow

### Step 1: Identify exact accounts and owners

Record stable account IDs, consuming workloads, environments, hosts, and accountable people.

Do not rely solely on display names. Same-named accounts in two domains or two environments may be two different principals.

### Step 2: Inventory current usage paths

Combine configs and audits to identify:

- Running services.
- Scheduled jobs.
- Console, desktop, or shell logins.
- Remote commands and file transfer flows.
- Helper tools, maintenance scripts, and infrequent tasks.
- User-switching or identity-usage rights.
- Where credentials are distributed.

Do not collect secret values into inventory sheets. Only record storage locations, credential types, and authorized principals.

Absence of logs over a short window does not prove an access path is no longer needed. Reconcile against business schedules and operational docs.

### Step 3: Finalize the allow and deny matrix

Have workload owners confirm functional needs; have resource owners and identity admins confirm permission scope.

Document unexplained dependencies clearly. If maintenance tasks use shells under the service account, build replacement paths or scoped exceptions before blocking.

### Step 4: Test on a representative scope

Apply configs on authorized test environments or host groups. Check:

- Fresh startups, not only already-running processes.
- Reconnections after session expiry or credential changes.
- Scheduled jobs.
- Failover or startup on alternate nodes.
- Interactive logins and non-TTY paths.
- Alternative operational paths via personal identities.

Testing only while old connection pools stay alive can miss failures that appear on the next restart.

### Step 5: Phased rollout and monitoring

Record policy versions, target accounts and hosts, effective times, executors, and rollback conditions.

Do not change multiple independent layers simultaneously if that makes pinpointing causes harder when a service stops. Choose rollout waves suited to observability and impact.

Rollbacks must be scoped and time-bound. If restoring an interactive right is needed to protect service availability, log it as an open exception rather than treating rollback as work completion.

### Step 6: Verify and close the change

Confirm unneeded paths are denied, legitimate workloads still run, and operators can use alternative tooling.

Review existing sessions, previously distributed credentials, and temporary rights. Update account records and incident runbooks.

## 14. Recommended test suite

Tests must occur within authorized scope and plan to avoid accidentally locking accounts or causing outages.

| Test | Expectation | Things to note |
| --- | --- | --- |
| Console login with service account | Denied if no need | Verify target host and effective policy |
| Remote desktop login | Denied if no need | May be a different right from console |
| Open SSH shell | Denied if no need | Test actual auth mechanisms, not only password |
| Run non-TTY SSH command | Denied outside approved flows | Blocking TTY alone is insufficient |
| Switch to service UID via elevation tool | Denied or restricted to defined tasks | Check scripts, arguments, and file edit rights |
| Restart legitimate service | Succeeds under right principal | Do not rely solely on old processes |
| Run scheduled job | Succeeds if approved need | Verify logon type and credential source |
| Fetch runtime credential with status-viewer role | Denied | Observability rights should not include secret read rights |
| Open exec session or edit workload with viewer role | Denied | Critical for containers and cloud |
| Exception expiration | New rights denied and old sessions handled per design | Ticket expiry does not equal session expiry |
| Trigger valid diagnostic task | Succeeds, logging human and runtime identity | Never return credentials in results |

A “denied” test must record access path, principal, method, and timestamp. Do not extrapolate an SSH password result to SSH keys or API tokens.

If a mechanism permits authentication yet denies session creation or operations, note the exact blocked stage. That clarifies which control actually took effect.

## 15. Monitoring and forensic evidence

At a minimum, link:

- Service principal.
- Involved host or workload.
- Logon type or access path.
- Connection source when logged by the system.
- Result and timestamp.
- Initiating human, if coming through an identified administrative path.
- Session ID, execution ID, or change ID for correlation.

Illustrative normalized event example:

```json
{
  "event_type": "service_identity_access_attempt",
  "principal_id": "svc_invoice_prod",
  "workload": "invoice-worker",
  "environment": "production",
  "entry_point": "remote-shell",
  "interaction_mode": "human-operated",
  "source_host": "administration-host-example",
  "target_host": "invoice-runtime-example",
  "operator_id": "operator-example",
  "approval_reference": null,
  "result": "denied",
  "correlation_id": "access-attempt-example"
}
```

Not every log source provides all these fields. In particular, `operator_id` is meaningful only when linked from a trusted authentication source; never assign it from a caller-supplied string.

Signals worth investigating include:

- Service account logging in interactively for the first time or outside approved exceptions.
- Logins from personal admin machines or unverified sources.
- Changes to shells, logon rights, permission groups, or auth keys.
- Users with status-view rights starting to read secrets or use runtime identities.
- Exception sessions remaining active past expiration.
- Services switching from expected principal to another principal.
- Multiple failed logins following policy deployment.

Do not assume every failure is an attack. Overlooked legitimate jobs may exist. Verify source and purpose; do not re-open broad rights just to make alerts vanish.

Session logs or screen recordings may contain sensitive data. Control viewing access, retention periods, and evidence exports. Passwords, tokens, and private keys should not appear in diagnostic records.

## 16. Handling detected anomalous logins

When a service account appears in an unapproved session, the goal is determining usage scope and stopping further abuse while controlling service impact.

Procedures must coordinate workload owners, operations, and incident responders:

1. Identify principal, entry point, host, timestamp, and related sessions.
2. Preserve necessary logs and evidence before overwrite.
3. Verify whether a valid exception exists or an automated task was misclassified.
4. Restrict or terminate unauthorized access paths per response plan.
5. Assess which credentials were exposed, which permissions were used, and which resources were impacted.
6. Handle passwords, keys, tokens, active sessions, and trust relationships per mechanism.
7. Verify workload health and recover via controlled paths.
8. Eliminate root causes that left access paths overly broad.

Do not assume changing a password revokes all tokens or ends all connections. Do not assume locking an account has zero impact on services. Isolation decisions must rest on urgency and approved response plans.

If someone authorized to use credentials acted out of scope, issues also include authorization design, access outside control gateways, and action evidence. Merely telling that person “don't do it again” creates no technical boundary.

## 17. Common design mistakes

### “Service account has no password, so it cannot be used interactively”

Accounts may use keys, tokens, certificates, or be used by another principal via platform admin rights. Check all authentication and execution paths.

### “TTY is disabled, so commands cannot be run”

Many execution mechanisms require no terminal. Check command execution, file transfer, subsystems, or workload modification in the target environment.

### “Shell is locked, so sudo or admin tools need no control”

Someone allowed to launch processes under the service UID may bypass the login shell. Elevation rights and executable-content modification rights need separate evaluation.

### “Allow account logins for easy maintenance, relying on team discipline”

Discipline cannot distinguish sessions in logs and does not stop out-of-process credential use. Provide personal-identity operational paths and enforced exceptions.

### “Denying every login type is safest”

That can block legitimate services or jobs. Proper design distinguishes unneeded paths from mandatory execution paths.

### “With PAM screen recording, sharing long-lived credentials is fine”

Recordings aid investigations along recorded paths. If credentials leave the gateway or direct access paths exist, recordings do not cover those activities.

### “One passing test proves policy applies system-wide”

Policies can differ across hosts, machine groups, or recovery nodes. Define verification scope and reconcile discrepancies.

## 18. Case study exercise

A `svc_reconciliation` account runs a reconciliation service and a weekend aggregation job. On errors, engineers use that account to log in remotely, open database tools, and fix transaction states.

The account currently has rights to run services, run jobs, open desktop sessions, and edit many tables. Credentials are vaulted, yet many people can view the password. The runbook says: “When the service fails, log in as the service account to check”.

### Requirements

- Identify which flows are workload functions and which are human operations.
- Propose a login matrix for the service, job, and operators.
- Design ways to view logs, restart, and diagnose without giving runtime passwords by default.
- Determine change order so the weekend job does not break.
- Build an exception for bugs reproducible only under the exact runtime identity.
- List evidence required before closing the change.

### Analysis guide

First, separate service and job execution rights from desktop operation rights. Fixing transaction states is a separate business or data-admin action requiring personal-identity approval and traceability. It should not become a default right of the reconciliation account merely for convenience.

Next, determine whether the service and job genuinely need the same principal. If permission scopes or lifecycles differ significantly, consider splitting identities. If shared by design, verify both flows before changing login rights.

New operational paths must allow viewing appropriate logs, viewing status, and executing bounded operations like restarts. Data-repair tasks must use separate workflows with clear permissions and evidence.

Revoke desktop rights only after replacement paths are tested and a plan covers the weekend job. Do not use a service running fine on weekdays to conclude infrequent weekend jobs are unaffected.

If diagnostics under runtime identity are needed, prefer bounded test tasks. When opening a session is unavoidable, grant a time-bound exception tied to the executor, control entry points, and handle credentials or sessions post-use.

Change-closure evidence must include effective config, deny tests on unneeded paths, rerun results for service and job, revocation of unneeded credential read rights, and updated runbooks.

## 19. Completion criteria

Service account interactive login restriction meets requirements when:

- Every login path or identity usage has a documented purpose.
- Console, desktop, shell, and unneeded arbitrary execution paths are restricted with appropriate controls.
- Legitimate services, jobs, and resource accesses keep working after restarts or fresh connections.
- Operators have work paths using personal identities and properly scoped permissions.
- Credential reading, user switching, identity usage, and workload modification rights have been evaluated together.
- Time-bound exceptions are enforced, closed, and verified.
- Logs suffice to distinguish human actions from workload activity to the extent supported by systems.
- Records and tests state remaining limitations explicitly rather than claiming total blocking from a single isolated config.

Service accounts need permissions to execute assigned tasks. Humans need administrative paths with separate identities, scopes, and evidence. Controlling interactive login keeps both needs clear while laying the groundwork for least privilege, credential management, and incident response in PAM.
