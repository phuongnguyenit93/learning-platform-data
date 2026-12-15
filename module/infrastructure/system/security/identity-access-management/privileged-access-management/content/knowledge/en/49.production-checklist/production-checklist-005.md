# JIT or JEA Implemented

## 1. What Does This Production Checklist Item Verify?

In Privileged Access Management (PAM), buying a tool or turning on a feature does not prove administrative permissions are controlled. The **"JIT or JEA implemented"** item must verify an effective control on production resources, tested with real identities and backed by evidence of permission scope.

Two common control approaches are:

- **JIT — Just-in-Time access:** activates permissions only upon valid need, for a bounded timeframe. Upon expiration or a revocation event, permissions must terminate per verified policy.
- **JEA — Just Enough Administration:** permits executing only the set of admin operations needed for the job, on defined objects. Operators do not receive the full capabilities of an underlying admin account.

JIT primarily answers **"when may permissions be used?"** JEA primarily answers **"what actions may be performed?"** The two complement each other; one mechanism does not automatically solve the other question.

For instance, an on-call engineer needs to restart the order-processing service. You can let them activate a maintenance role for 20 minutes, provide an endpoint exposing only restart for that service, or combine both. The 20-minute duration in this lesson is a scenario assumption, not a universal safety threshold for all systems.

A checklist row should only be marked passed when it can answer:

> Who may perform which action, on which resource, via which access path, under what conditions; and when conditions no longer hold, what stops the permission from continuing to be used?

This lesson guides building acceptance evidence for that question. Verification tables and quantitative criteria below are design templates for deployment teams to tailor to their risk profile.

## 2. Distinguishing Easily Confused Mechanisms

| Mechanism | What Is Bounded | What Still Requires Verification |
|---|---|---|
| JIT role activation | Duration the role is active | Is the role too broad; how do old tokens and sessions terminate |
| JIT temporary group membership | Duration of group membership | Nested memberships, caches, login sessions, and other permissions |
| JEA endpoint for a task | Functions exposed to the user | Parameters, underlying code, Run-As rights, and bypass paths |
| Temporary admin port opening | Time window the network port is reachable | Identity and rights post-connect; open connections when port closes |
| Time-bound password checkout from vault | Window to retrieve secret from vault | Is secret still valid at target; was secret rotated and session handled |
| Recording sessions of standing admins | Activity observability | Permissions remain standing unless other controls exist |

Closing a port or ending a secret checkout window is not equivalent to revoking all admin capability on target systems. For example, a revealed password may stay valid after the checkout window closes if rotation and target updates have not finished.

Similarly, an endpoint with "JEA" in its name is not guaranteed to restrict permissions adequately. You must inspect effective allowed commands and the user's rights outside that endpoint.

In the Microsoft ecosystem, JEA is a PowerShell-based delegated administration technology restricting which cmdlets, functions, and external programs connected users can run. On other platforms, task-restriction principles can be implemented via suitable mechanisms, but the actual enforcement mechanism must be described rather than assuming every command allowlist behaves like PowerShell JEA. See [Microsoft's JEA overview](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/overview).

### 2.1. Eligible Is Not Active, Yet Still Requires Governance

Someone may be eligible to activate a role without holding an active assignment. That differs from holding a standing role. However, eligibility lists still govern who can request privilege, so they require owners, scope limits, and review processes.

Do not count only active assignments and conclude the system has no privilege risk. If all employees can self-activate a broad admin role without appropriate conditions, the abuse window remains large.

### 2.2. JIT Does Not Turn a Broad Role into a Narrow One

If an engineer gets full admin rights over a server for 20 minutes, they can still make many out-of-duty changes during those 20 minutes. Changes made during that window can outlive the activation period.

Therefore, JIT acceptance must evaluate both duration and role scope. If a task only requires restarting one service, a role that edits all services, creates users, and alters security configs must be explicitly justified or replaced with a narrower option.

### 2.3. JEA Does Not Automatically Enforce Time Bounds

A task-restricted endpoint might let a group connect anytime. That may suit low-impact, routine, risk-assessed tasks. Yet it does not prove that only on-call staff or users with valid tickets are using it.

If the organization also requires time bounds, additional access-condition controls must exist, such as temporary entitlements or PAM session brokering. Expiration must be tested for both new and existing sessions.

## 3. Choosing JIT, JEA, or Both Based on Task

The design unit should be the **administrative task**, not just the title "admin."

A task can be described with this information set:

```text
Subject: identified operational identity
Purpose: recover OrderWorker when ops checks require it
Resource: APP-PRD-02
Action: check status and restart OrderWorker
Access path: OrderWorkerMaintenance endpoint via PAM flow
Conditions: on-call, valid request, policy-compliant authentication
Duration: maximum 20 minutes per activation in this example
Evidence: request, authorization decision, session, outcome, and revocation
```

From this description, select the mechanism:

| Task Nature | Design Direction to Consider | Key Acceptance Question |
|---|---|---|
| Infrequent, needs varied admin actions | JIT with narrowest role meeting need | Do permissions end and are changes made in session controlled? |
| Repetitive, clear inputs, few actions | JEA or restricted task interface | Can actions run outside permitted targets and commands? |
| Narrow task allowed only in maintenance windows | JIT combined with JEA | Does expiration block actual endpoint usage? |
| Automated task by pipeline or service | Workload identity, least privilege, short-lived credentials where appropriate | Properly bound to job, environment, resources, and handles still-valid credentials? |
| Recovery when normal admin paths fail | Dedicated break-glass flow | Controls users, evidence, and post-use closure? |

"Or" in the checklist does not mean a single pilot server passes all of production. You must define the list of in-scope tasks, the mechanism applied to each, and remaining exceptions.

A task lacking enforcement must be marked failed or an approved exception per organizational process. Never fold exceptions into the JIT/JEA-covered group to inflate coverage numbers.

## 4. Execution Chain and Required Evidence Points

A reference flow for JIT combined with task restriction:

```mermaid
flowchart TD
    A["Operator requests specific task"] --> B["Verify identity, scope, and conditions"]
    B --> C{"Authorization decision"}
    C -->|Deny| D["Log rationale, create no grant"]
    C -->|Allow| E["Grant time-bound permission or session"]
    E --> F["Target system enforces action limits"]
    F --> G["Log actions and outcomes"]
    G --> H["Expired or revoked"]
    H --> I["End access; handle sessions and tokens per policy"]
    I --> J["Re-verify at target system"]
```

This flow distinguishes three layers:

1. **Decision:** should privilege be granted for this request?
2. **Enforcement:** does the target system allow only the decided permissions?
3. **Evidence:** can both the decision and actual enforcement effect be proven?

An approved ticket is only evidence for the decision layer. It does not prove groups updated properly, roles were scoped tightly, or endpoints blocked out-of-scope commands.

An "expired" record in the UI is likewise only partial evidence. Ability to execute actions on the target after expiration must be tested.

### 4.1. Minimum State Model of a Grant

```text
REQUESTED -> DENIED
REQUESTED -> APPROVED -> ACTIVATING -> ACTIVE
ACTIVE -> EXPIRED
ACTIVE -> REVOKED

If activation or revocation fails:
  record error state;
  reconcile actual permissions;
  remediate lingering permissions;
  close request only with valid termination evidence.
```

Do not treat a timeout event between PAM and target as proof the target did not grant access. The target may have executed the change while the response was lost. Reconciliation logic should search by request ID or permission object rather than blindly issuing another grant.

Extensions must be conditional decisions with new end times and logs. Never let a scheduled task auto-extend permissions indefinitely while still counting it as JIT.

## 5. JIT Acceptance: Permissions Must End at Enforcement Points

### 5.1. Prove No Equivalent Standing Permissions Exist

Before activation, use the operational identity to run a representative test action. The action requiring privilege must be denied.

In parallel, check related permission sources: direct groups, nested groups, broader-scope roles, secondary admin accounts, and non-PAM access paths. If the tester still has access through another source, results do not prove JIT effectiveness.

Choose low-impact tests that cleanly distinguish privilege levels. Do not use a read-only check everyone is permitted to run to conclude admin rights are blocked.

### 5.2. Verify Conditions of the Exact Request

Requests must tie to specific identity, task, resource, duration, and justification. If approvals apply, approvers must hold authority for that scope with appropriate separation of roles.

Test scenarios include requests missing fields, targeting out-of-scope resources, exceeding duration, from ineligible users, expired requests, and replayed requests after closure.

MFA is an authentication condition, not a substitute for permission checks. Strongly authenticated users still cannot request roles or resources outside their assigned scope.

### 5.3. Verify Active Grant and Scope

During the active window, users must succeed on granted tasks and be blocked on ungranted tasks. Test both the right resource and an out-of-scope resource.

If the system grants temporary membership, document which membership was created, where, and what roles inherit from it. If issuing short-lived tokens or credentials, document where authentication occurs, where authorization occurs, and termination conditions.

Do not default to the "Activate" button click timestamp for every measurement. Separately record request, approval, actual usability, and system-contracted end times.

### 5.4. Verify Expiration, Early Revocation, Tokens, and Sessions

Distinguish at least four objects:

- Assignment or membership in the permission management system.
- Issued tokens, tickets, or credentials.
- Authenticated interactive sessions.
- Tasks or processes started during the privileged window.

Revoking an assignment does not guarantee all remaining objects invalidate instantly. Microsoft Entra PIM documentation notes active assignments are dropped upon deactivation, yet apps may still allow access due to caching; behavior depends on app architecture. This is why testing at the actual permission usage layer is required. See [Activate and deactivate roles in PIM](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-how-to-activate-role).

Deployment teams must predefine:

| Object | What Must Be Determined |
|---|---|
| New sessions post-expiration | Denied on the exact target resource? |
| Existing sessions | Terminated, re-evaluated for permissions, or persist up to a defined limit? |
| Old tokens or credentials | Does revocation exist or has max remaining validity been assessed? |
| Running tasks | Do they continue; who monitors and safely stops them if needed? |
| Applied changes | Do they require rollback, review, or completion verification? |

Do not write a requirement that "all processes must be killed immediately" if that risks corrupting data or is unimplemented. Yet never hide a still-fully-privileged session after expiration under a "JIT ended" label. Behavior must be tested, documented, and aligned with accepted criteria.

Early revocation must be tested separately: shift handovers, account lockouts, canceled requests, or incident detection. A system that only revokes upon scheduled expiration has not proven emergency response readiness.

### 5.5. Measure Permission Termination Timing

Use these milestones for a test run:

```text
t_end       = policy-required permission end time
t_control   = time assignment/membership was removed
t_new_deny  = time target denied a new session or request
t_old_limit = time existing session/token reached committed restricted state

Control plane revocation lag = t_control - t_end
New access block lag         = t_new_deny - t_end
```

These are distinct metrics. If a target cannot invalidate tokens immediately, records must state maximum remaining validity and appropriate compensating controls, rather than reporting zero lag based on the PAM UI.

Timestamps must reconcile against trusted clock sources. Timezone or clock skew between systems can make a revocation test look right when it actually failed.

## 6. JEA Acceptance: Verify Effective Permissions of Connectors

### 6.1. Separate Connecting User from Execution Identity

In a JEA endpoint, connecting users map to role capabilities. Commands may execute under a higher-privileged Run-As identity. Connection permissions and execution identity permissions must be governed separately.

PowerShell uses `.pssc` session configuration files to specify who can use the endpoint, roles, and general settings. Using a virtual account does not automatically make underlying rights minimal: defaults can be very broad, especially on domain controllers. Select appropriate identities and rights groups instead of copying configs from other environments. See [JEA session configurations](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/session-configurations).

For restarting a service on an application server, the key question is whether the execution identity truly needs full local server admin rights or can be granted permission to control just that service via OS mechanisms.

### 6.2. Expose Specific Functions, Restrict Inputs Too

Checking command names is insufficient. An allowed command accepting arbitrary paths, objects, or script content can create an execution scope far exceeding original intent.

In PowerShell JEA, role capabilities live in `.psrc` files; you can restrict commands, parameters, and valid value sets. Roles mapped simultaneously to a user can merge into broader rights. Therefore, verify the final effective command set for each identity group, including multi-group members. See [JEA role capabilities](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/role-capabilities).

In the OrderWorker design, you should be able to answer:

- Can the user specify another service name?
- Can they pass arbitrary script, executable, or config paths?
- Can they edit modules or code the endpoint executes?
- Do they have permission to alter the executable path of the restarted service itself?
- Are there data-read or export functions exceeding operational need?

The point about modifying the executable is vital here: even a "restart only this service" function can cause unintended impact if callers can modify code executed under the service account.

### 6.3. Narrow Task Interface Example

Below is illustrative code for a trusted `OrderWorkerOps` module. The code hardcodes the service name and accepts no input for object names or command strings.

```powershell
function Get-OrderWorkerStatus {
    [CmdletBinding()]
    param()

    Microsoft.PowerShell.Management\Get-Service -Name 'OrderWorker' -ErrorAction Stop |
        Microsoft.PowerShell.Utility\Select-Object -Property Name, Status
}

function Restart-OrderWorker {
    [CmdletBinding()]
    param()

    Microsoft.PowerShell.Management\Restart-Service -Name 'OrderWorker' -ErrorAction Stop
    Get-OrderWorkerStatus
}

Export-ModuleMember -Function Get-OrderWorkerStatus, Restart-OrderWorker
```

The illustrative role capability exposes only these two functions:

```powershell
@{
    ModulesToImport         = 'OrderWorkerOps'
    VisibleFunctions        = @(
        'Get-OrderWorkerStatus'
        'Restart-OrderWorker'
    )
    VisibleCmdlets          = @()
    VisibleExternalCommands = @()
    VisibleProviders        = @()
}
```

These snippets illustrate a task interface, not a full JEA deployment. You still need restricted endpoint configs, group mappings, Run-As rights, file/module protection, logging, environment version checks, and behavioral testing. Underlying commands required by a JEA session also depend on session configuration type; two business functions do not mean only two total commands exist in every session.

Hardcoding the service name reduces arbitrary input yet does not replace risk checks on the task itself. Restarting a service can cause outages, trigger dependencies, or impact in-flight jobs. Operations needs precondition checks and app-appropriate recovery workflows.

If a task must accept parameters, restrict value sets, data types, object permissions, and omitted-parameter behavior. Restricting values only when supplied is inadequate if omitting the parameter applies the command to all objects.

### 6.4. Check Bypass Paths

Someone with standing Local Administrator can still use RDP, unrestricted PowerShell endpoints, or alter JEA configs. JEA does not protect against someone who is already a full administrator on that system. Microsoft also warns of wildcards or exposing commands capable of running arbitrary programs. See [JEA security considerations](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/security-considerations).

Tests must therefore cover architecture-relevant alternate access paths:

| Path to Inspect | Expected Result for OrderWorker Maintainer |
|---|---|
| Assigned task endpoint | Can run only exposed tasks |
| General admin PowerShell endpoint | No admin rights outside scope |
| RDP or other admin tools | Does not attain equivalent rights via this account |
| Secondary accounts and nested groups | No overlooked standing admin path |
| Module files, endpoint configs, service binaries | Operator cannot modify them to expand functionality |

The goal is to prove the in-scope identity has no alternate path defeating designed limits.

### 6.5. Retest After Permission-Affecting Changes

New functions, new modules, or group changes can shift effective scope. Retest with real identities after changes, especially when users map to multiple roles.

`Get-PSSessionCapability` can help inspect commands exposed to a user on an endpoint. Output depends on the membership evaluated; Microsoft docs note considerations for temporary memberships in JIT flows. Check pre-activation, active, and post-expiration states combined with live connections. See [Audit and report on JEA](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/audit-and-report).

## 7. Production Acceptance Test Suite

Prepare a test account matching operations group rights, a representative task, and non-sensitive data. Test impactful scenarios in an equivalent environment or controlled change windows.

Never use a platform admin account to prove ordinary users are restricted.

| ID | Test | Evidence to Collect |
|---|---|---|
| T01 | Unactivated, attempt privileged task | Target deny outcome and identity used |
| T02 | Ineligible user requests access | Deny decision, no new rights created |
| T03 | Request out-of-scope resource or duration | Deny rationale and target reconciliation |
| T04 | Valid activation, run right task | Request, effective rights, and task result |
| T05 | Within valid window, try out-of-scope task or object | Enforcement-layer block result |
| T06 | Let expire naturally, try new request or session | Expiration time and target deny time |
| T07 | Keep session open prior to expiration, retry | Old session behavior vs. published policy |
| T08 | Early revocation while session active | Revocation decision, effective time, session handling |
| T09 | Test effective rights across multiple groups or roles | Final permission list and out-of-scope test |
| T10 | Test alternate access paths in audit scope | Evidence no equivalent admin path exists |
| T11 | Simulate activation or revocation failure in test env | Alerts, reconciliation, cleanup of lingering rights |
| T12 | Shift change or remove user from eligible group | No new grants; old rights/sessions handled per policy |
| T13 | Modify role or endpoint config, retest | Config version and permission regression results |
| T14 | Trace an action back to initial request | Evidence chain identifying user, grant, and resource |

For JEA-only deployments, JIT-duration tests may be non-applicable. Document rationale and verify access conditions the design actually commits to. For JIT-only deployments, role scope must still be checked; never mark all operation tests non-applicable by default.

A "not applicable" result must reflect approved architecture and scope, not the team lacking measurement methods.

## 8. Sample Scenario: Request Approval Works, Revocation Fails

An ops team deploys JIT combined with a maintenance endpoint for `APP-PRD-02`:

- On-call engineers have no standing admin rights.
- Upon valid request approval, engineers connect to `OrderWorkerMaintenance` endpoint for 20 minutes.
- Endpoint exposes only status checks and `OrderWorker` restarts.
- Upon expiration, design requires new sessions fail and existing maintenance sessions end within agreed bounds.

Initial test results:

```text
09:00:00  Request approved
09:00:12  Connected to endpoint successfully
09:03:10  Restarted OrderWorker successfully
09:04:00  Tried out-of-scope function: denied
09:20:00  Connection assignment expired
09:20:20  New session: denied
09:22:00  Session opened at 09:00 still calls Restart-OrderWorker
```

Results show function restrictions held for tested cases and new access blocked post-expiration. However, ending existing sessions failed. You cannot report all of JIT passed simply because the assignment dropped on schedule.

Remediation must follow platform capabilities: add time-bound session limits or termination, verify server-side enforcement, and retest. If design changes to allow longer-lived sessions, explicitly publish the new limit, assess risk, and obtain formal acceptance per organizational process.

Never assume removing membership instantly closes an authenticated session, nor use client-side disconnects as proof the server terminated the session.

After fixing, evidence must include fresh runs of T06, T07, and T08—not just a screenshot of a timeout setting.

## 9. Evidence Package for Checklist Sign-Off

An evidence package should let someone outside the implementation team verify the conclusion. At minimum, correlate:

```text
request_id
  -> requesting identity and approving identity if applicable
  -> decision, policy version, and permission scope
  -> resulting assignment/credential/session
  -> target resource and actual action
  -> action outcome
  -> expiration or revocation
  -> post-termination live permission test
```

Not every product supplies one cross-cutting correlation ID. When stitching evidence across systems, record correlation criteria and avoid relying solely on potentially colliding display names.

| Package Component | Recommended Content |
|---|---|
| Scope | List of resources, tasks, identities/groups, and exclusions |
| Permission design | Roles, endpoints, grant conditions, duration, Run-As rights if any |
| Actual configuration | Policy/module versions, deployment scope, and owners |
| Test results | Inputs, identities, timestamps, expected vs. observed outcomes |
| Access termination | Removed rights, session/token state, and target measurements |
| Operations | Alerts, on-call responders for grant/revocation failures, reconciliation workflow |
| Exceptions | Risks, compensating controls, accountable owner, review deadline |
| Decision | Pass, fail, or exception per applicable process |

Never include passwords, access tokens, private keys, or unnecessary sensitive data in acceptance packages. Evidence must identify events and outcomes; collecting secrets just creates another store requiring protection.

Sample result record for the scenario above:

```text
Check item: JIT or JEA implemented
Task: OrderWorker maintenance
Scope: APP-PRD-02
Mechanism: JIT connection rights + task-restricted JEA endpoint
Operation restriction result: Passed within recorded test set
Post-expiration new access result: Passed within agreed bounds
Existing open session result: Failed
Overall decision: Failed
Next action: Complete server-side session lifetime enforcement and retest
Owner: Platform operations team
```

This is a business record example, not lesson metadata schema or PAM product config.

## 10. Failure Handling and Sustaining Controls Post-Go-Live

### 10.1. Grant No New Rights When Conditions Cannot Be Verified

If approval, policy, or identity services fail, new requests need deterministic behavior. One design might deny new grants and route urgent needs to a controlled break-glass workflow.

Never use a broadly shared admin account as an indefinite fallback. When using emergency paths, still identify the user, log rationale, monitor actions, and remediate rights or credentials afterward.

For running sessions, do not assume a failed grant service causes targets to drop privileges automatically. Expiration, session closure, and reconciliation must be designed and tested independently against real dependencies.

### 10.2. Revocation Failures Must Generate Action Items

An operational flow should distinguish "revocation requested" from "revocation verified." If the latter fails, detect, alert, and assign accountability until resolved.

Cases to detect include unremoved assignments, unrotated target credentials, lingering sessions, or unreachable targets preventing verification. Unverified status must never be flipped to success just to close a ticket.

### 10.3. Detecting Drift and Returning Standing Privilege

Post-go-live, out-of-band changes can re-add users to admin groups or widen endpoint functions. One-time acceptance does not prevent drift.

Reconcile periodically and after major change events:

- Compare active entitlements against valid requests.
- Find standing privileged assignments outside the exception register.
- Inspect endpoint configs, trusted modules, and permissions to edit them.
- Inspect sessions exceeding committed duration limits.
- Retest representative scenarios after OS, module, or policy updates.
- Review eligible activators upon role transfers, offboarding, or contract ends.

Reconciliation frequency and alert thresholds must align with blast radius, lifetimes, and operational capacity. No single number fits all resources.

### 10.4. Tracking Metrics Reflecting Effectiveness

Useful metrics include:

```text
Control coverage =
  in-scope tasks with passing JIT/JEA evidence
  / total privileged tasks in scope

Verified termination rate =
  grants terminated and verified at target
  / total grants requiring termination in period

Lingering privilege =
  assignments, credentials, or sessions active
  in violation of committed policy
```

Every metric must publish its denominator, scope, and handling of unmeasurable cases. Counting "Activate" clicks or registered endpoints alone does not show whether permissions were properly bounded and revoked.

Approval wait time, task duration, and break-glass usage counts can supplement these to spot valid workflows that are too hard to use. If operators repeatedly resort to emergency paths, revisit permission design and workflows rather than merely telling them to comply better.

## 11. Signs Insufficient to Mark Passed

| Sign | What Evidence Is Missing? |
|---|---|
| "Purchased PAM/PIM licenses" | Unproven config and effectiveness on production resources |
| "Roles switched to eligible" | Unproven activation conditions, scope, and termination |
| "Admin port opens only 20 minutes" | Unproven permissions and connections after network window closes |
| "JEA endpoint exists" | Uninspected functions, parameters, Run-As, and bypass rights |
| "User removed from group" | Unchecked old sessions/tokens and remaining target rights |
| "Transcripts exist so it's safe" | Recording actions does not prove out-of-scope actions are blocked |
| "Happy path works" | Missing negative, expiration, early revocation, and failure tests |
| "Pilot passed on one server" | Unproven coverage across entire acceptance scope |
| "Endpoint unchanged since last month" | Unchecked membership, module, and target system permission changes |

These signs may show implementation progress. They are not conclusions about the effectiveness of the overall control.

## 12. Sign-Off Checklist

Before signing off "JIT or JEA implemented," reviewers must confirm:

- [ ] In-scope production tasks, identities, and resources are listed.
- [ ] Each task has an appropriate enforcement mechanism; exceptions are tracked separately.
- [ ] Pre-activation or ineligible no-privilege state has been tested.
- [ ] Verified user can run the exact authorized task on the exact target.
- [ ] Out-of-scope actions, objects, and access paths have been tested.
- [ ] For JIT, expiration and early revocation have been measured at target systems.
- [ ] Behavior of tokens, credentials, old sessions, and running tasks is documented.
- [ ] For JEA, effective rights, Run-As, trusted code/modules, and permissions to edit them are checked.
- [ ] Multi-group or multi-role memberships have been tested.
- [ ] Live actions trace back to requester, grant, and authorization decision.
- [ ] Owners exist for revocation failures, drift reconciliation, and emergency workflows.
- [ ] Open failed results are not recorded as complete.

The core of this checklist item is **evidence of actual permissions**. A passing deployment must prove privileges appear or work only within designed limits, while detecting and addressing cases where those limits fail to hold.
