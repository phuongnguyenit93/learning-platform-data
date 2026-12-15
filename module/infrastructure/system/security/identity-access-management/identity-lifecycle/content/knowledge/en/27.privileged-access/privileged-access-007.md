# Command Control in Privileged Access: Governing Privileged Commands From Request to Execution

**Command control** in **Privileged Access** management is the set of mechanisms that **define, restrict, approve, monitor, and enforce the operations a principal may execute on privileged systems**. Controlled targets may include OS commands, database admin operations, Kubernetes actions, infrastructure APIs, or operational tool functions. The goal is not merely knowing what an administrator typed, but **preventing actions outside approved duties and permissions before they take effect**.

For example, an operations engineer tasked with restarting `order-api` in staging is not implicitly permitted to create admin accounts, alter production security configs, or read secrets of other apps. An authorized SSH or terminal session only proves the person can **connect**; each sensitive command/action must stay within **job scope**, on the **right resource**, at the **right time**, and under the **right policy**.

This lesson belongs to the **Privileged access** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The module examines IAM identity lifecycles across **Joiner–Mover–Leaver (JML)**—from verification, account creation, and provisioning to reviews and revocation on role changes—while connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. Within that picture, command control is the protective layer **at privileged-action execution time**, complementing account provisioning and session opening.

After this lesson, you will be able to distinguish command control from session logging; design allow/deny policies by identity–command–arguments–target–time; understand PEP/PDP placement and shell limitations; and apply JIT/PAM principles, SoD, command-output protection, and privileged-activity reconciliation across JML.

## 1. Why Successful Privileged Login Is Still Insufficient

An administrative account can perform many kinds of operations: read logs, restart services, edit firewalls, manage users, retrieve secrets, alter policies, or delete data. Yet each **actual task** needs only a tiny slice of those capabilities.

Granting an engineer machine-wide `root` merely to inspect service status gives both human mistakes and account compromises a huge blast radius. Command control aims to:

- **Limit permission surface:** staff only invoke operations fitting their assigned duty.
- **Reduce standing privileges:** enforce approvals and **Just-in-Time (JIT)** for special actions.
- **Prevent wrong targets:** a command valid on staging may be forbidden on production.
- **Preserve Separation of Duties (SoD):** whoever modifies configs cannot implicitly self-approve and deploy them.
- **Establish accountability:** know who requested, who approved, which session ran it, and what executed.
- **Revoke timely:** when tasks end, staff undergo Mover/Leaver, or rights cancel, old actions are disallowed.

**Command control cannot be just a list of banned keywords.** In shells, the same system effect can be achieved through multiple programs, libraries, or APIs. Blocking one specific command name does not equal bounding the principal's **execution capabilities**.

## 2. Distinguishing Access Control, Session Control, and Command Control

| Protection Layer | Core Question | Example | Does Not Guarantee |
| --- | --- | --- | --- |
| **Identity & authentication** | Who is accessing? Authenticated to required assurance? | IdP, MFA, FIDO2, workload identity | Person can run every command |
| **Entitlement / account access** | Which systems may they enter, under which role? | Role `operations-reader`, SSH principal | Every in-session command is valid |
| **Session control** | When are sessions opened, via which channel, stoppable/recordable? | PAM broker, bastion, session termination | Recording means dangerous actions were blocked |
| **Command control** | Is the specific action allowed, with which args and resources? | Only `service.status.read` in staging | Uncontrolled APIs are blocked |
| **Target enforcement** | Does OS/API/DB actually block unauthorized operations? | Restricted sudo, Kubernetes RBAC, DB permissions | Central policy is properly applied by all targets |
| **Audit & reconciliation** | What happened and what actual permissions remain? | Events, audits, reconciliation | Logs alone stop a command |

**Session recording is visibility, not command enforcement.** Video or transcripts help investigate, yet if users execute destructive commands before supervisors watch logs, risk went unprevented.

Conversely, blocking commands without adequate auditing hinders post-incident explanation. Mature control needs **decision, enforcement, observation, and revocation**.

## 3. What Is a “Command” in PAM Really?

Not every system represents a “command” identically.

| Privilege Surface | Objects Potentially Needing Control | Illustrative Example |
| --- | --- | --- |
| **Linux/Unix** | Executables, parameters, execution user, files, capabilities, and target OS | Read service status; operate via `sudo` |
| **Windows** | Admin tasks, PowerShell/cmd, WinRM, admin services/APIs | View service status; change config |
| **SSH/bastion** | Who opens sessions, which target, which command/exec requests | Enter staging host to inspect |
| **Databases** | SQL statement types, schemas/tables, objects, and data permissions | `SELECT` on approved views |
| **Kubernetes** | Kubernetes API verbs, resources, namespaces, RBAC context, exec/attach | `get pods` in staging namespace |
| **Cloud** | API operations, accounts/subscriptions, resources, and IAM conditions | View specific instance status |
| **CI/CD** | Pipelines/actions, artifacts, environments, and approvers | Deploy approved build to staging |
| **Secrets manager** | View/read/rotate secret actions, paths, and versions | Read secrets serving only permitted workloads |

**Control at an enforceable semantic layer.** For example, Kubernetes actions must be bounded via **RBAC/API admission and execution identity**; filtering the string `kubectl` in a terminal does not stop another client calling the same API.

Similarly, if a user can edit configuration files directly, blocking an “edit config” command inside a PAM menu is insufficient. Inspect **OS, filesystem, and API permissions** to see what changes are genuinely possible.

## 4. Model of a Command Control Request

A control request must include **principal, task, action, target, arguments, context, and approval**.

| Field | Purpose | Example |
| --- | --- | --- |
| `principalId` | Stable human or workload identity | `iam-user-1042` |
| `sessionId` | Links an authenticated PAM session | `pam-session-802` |
| `taskId` | Job or ticket justifying access | `INC-482` |
| `action` | Explicitly named action | `service.status.read` |
| `target` | Host, database, namespace, or real resource | `order-api` in `staging` |
| `arguments` | Schema-normalized parameters | `service=order-api` |
| `environment` | Time, auth level, device state, risk | Strong MFA, managed device |
| `approvalRef` | Scope-appropriate approval decision | `APR-22` |
| `policyVersion` | Enforced rule version | `pam-cmd-v7` |

Example **normalized request**, not a shell command string for direct execution:

```json
{
  "principalId": "iam-user-1042",
  "sessionId": "pam-session-802",
  "taskId": "INC-482",
  "action": "service.status.read",
  "target": {
    "environment": "staging",
    "service": "order-api",
    "cluster": "cluster-02"
  },
  "arguments": {
    "includeRecentEvents": false
  },
  "requestedAt": "2026-12-01T03:10:00Z"
}
```

In practice, `principalId` must come from an authenticated session, `taskId` and approvals must be verified at authoritative sources, and `requestedAt` must use a trusted clock. Never trust UI-submitted fields claiming “already approved.”

### Action, Arguments, and Target Boundaries

Check all three **together**:

- **Action:** which class of action may be invoked? E.g., read status only.
- **Arguments:** which variants are permitted? E.g., only a service in an approved list.
- **Target:** on which environment/resource? E.g., staging, not production.

**A valid executable does not justify allowing all its arguments.** Many admin tools include flags to write files, spawn shells, or target out-of-scope resources. Policies must examine **actual tool capabilities and parameter forms**, not just filenames.

## 5. Evaluation and Enforcement Architecture: PAP – PIP – PDP – PEP

In **Policy-Based Access Control (PBAC)**, roles typically split into:

- **Policy Administration Point (PAP):** manages rules/approvals, versions, and owners.
- **Policy Information Point (PIP):** provides roles, HR JML status, tasks, target classification, risk.
- **Policy Decision Point (PDP):** evaluates requests and returns Permit/Deny or equivalent.
- **Policy Enforcement Point (PEP):** genuinely permits/blocks commands at execution boundaries.

```mermaid
flowchart TD
    U[Admin or workload] --> B[PAM Broker / Bastion]
    B --> AUTH[IdP / MFA / Session context]
    B --> PEP[PEP - Check action]
    PAP[PAP - Command policy] --> PDP[PDP - Evaluate]
    PIP[PIP - Role, JML, task, approval, target] --> PDP
    PEP --> PDP
    PDP -->|Permit / Deny / obligations| PEP
    PEP --> D{Valid Permit in scope?}
    D -- No --> BLOCK[Block and audit]
    D -- Yes --> EXEC[Trusted execution path]
    EXEC --> OS[OS / DB / Cloud / Kubernetes API]
    OS --> AUD[Audit + state verification]
    BLOCK --> AUD
```

**The PEP must sit on the mandatory path of the action.** If direct SSH connections remain possible under equally privileged accounts, or APIs expose alternate routes bypassing policy, bastion blocking protects only **one** path.

### Command Policies at Gateway vs. Target

A PAM gateway can govern sessions, verify requests, and forward commands. Yet for sensitive operations, enforce **target-side controls**: OS/DB/API permissions restricting the execution account to only needed capabilities.

For example, if a gateway allows only status reads, the target account/role should also lack permissions to modify every service rather than hoping the gateway filters 100% accurately. If the gateway is bypassed, **target least privilege** still limits impact.

### Decision Must Not Be Equated With Enforcement

The PDP returning `DENY` while the command still runs is an **enforcement** bug. Did the PEP receive and block it? Are direct paths open? Are target permissions too broad? Record **evidence of whether the action executed or not**, not merely “policy matched.”

## 6. Allowlist vs. Denylist: Govern by Approved Capabilities

**Allowlists** specify permitted actions under clear conditions; **denylists** block known-dangerous actions. For narrowly scoped privileged tasks, **structured action allowlists** usually form a sounder foundation.

| Approach | Benefits | Limits |
| --- | --- | --- |
| **Action allowlist** | Supports only required operations | Requires modeling actions and use cases accurately |
| **Command denylist** | Quickly blocks known dangerous commands | Cannot cover every way to achieve the same effect |
| **Denylist + allowlist** | Adds guardrails for sensitive commands/resources | Still requires understanding rule semantics and ordering |
| **OS/DB/API privileges** | Blocks at targets and across access paths | Requires per-platform configuration and testing |
| **JIT approval** | Bounds duration of special capability | Does not automatically inspect every command and argument |
| **Recording / alerting** | Aids investigations and anomaly detection | Does not replace pre-execution blocking |

**Default principle:** if a command does not map to an explicitly permitted action, there is no valid basis to execute it. Missing rules, missing attributes, or PDP failures must trigger **fail closed** or pre-designed emergency handling.

### Structured Allowlist Policy Example

```yaml
policyId: cmd-staging-order-status
ownerTeam: platform-operations
policyVersion: 7
effect: PERMIT
subjects:
  requiredRole: operations-observer
tasks:
  approvedTypes:
    - incident-triage
actions:
  - service.status.read
targets:
  environment: staging
  services:
    - order-api
arguments:
  includeRecentEvents: false
conditions:
  accountStatus: ACTIVE
  ticketMustBeOpen: true
  minAuthentication: strong
  managedDeviceRequired: true
  grantMaxMinutes: 60
audit:
  decisionRequired: true
  executionOutcomeRequired: true
```

**This is illustrative business-policy YAML**, not a specific PAM format. Having `managedDeviceRequired` provides no device protection unless PEP/PDP fetch and verify real device signals.

### Denies for Baseline Risks

Alongside allowlists, organizations can set guardrails denying unsuitable command classes for sessions:

- Disabling/removing audit and security monitoring mechanisms.
- Changing privileges or privileged credentials without approval.
- Bulk destructive operations outside change windows.
- Accessing data, tenants, or environments outside the task.
- Modifying one's own command-control policies without administrative separation.

Enforce guardrails across **multiple layers** with clear change governance, never simple string filters alone.

## 7. The Shell Problem: Command Text Is Not Execution Semantics

A shell does not merely launch a program name. It performs variable expansion, wildcards, pipelines, I/O redirection, command substitution, and spawns interpreters or helper binaries. Consequently, filters inspecting **typed strings** fail to determine **what operations actually happen**.

Remember these design principles:

1. **Never treat keyword regexes as sandboxes.** Different program names can achieve identical system capabilities.
2. **Disallow privileged commands from spawning arbitrary shells** if strict restriction is desired; evaluate editors, pagers, scripting runtimes, and subprocess-capable tools separately.
3. **Normalize arguments before checking**, and validate paths/resource references using platform semantics.
4. **Separate shell commands from structured exec requests**; where possible, use API wrappers with fixed commands and strongly typed parameters rather than passing free-form input to shells.
5. **Restrict execution process credentials and privileges.** If the process holds full kernel/OS rights, input-UI filtering is not a reliable lone barrier.
6. **Never inspect only the first command.** Understand child processes, invoked scripts, secondary actions, and system privilege effects.
7. **Never treat console transcripts as a complete list of actions**: programs can act via APIs/other systems without printing corresponding command lines.

### Structured Data Types Are Safer Than Free-Form Command Strings

Instead of letting users pass arbitrary text:

```text
command = <free-form-shell-text-supplied-by-user>
```

Systems can define approved operations:

```json
{
  "action": "service.restart",
  "target": {
    "environment": "staging",
    "service": "order-api"
  },
  "approvalRef": "APR-22"
}
```

The backend verifies action, target, approval, and context, then **invokes a locked-configuration API/utility**. Never concatenate user-supplied fields into shell strings relying on quoting for security.

**Important caveat:** if workflows genuinely require full interactive admin shells, “allowing only a few commands” cannot be guaranteed completely. Combine OS controls, host/container boundaries, credentials, networks, PAM sessions, JIT, and monitoring.

## 8. Command Control in Linux, Sudo, and SSH

### 8.1. OS-Level Execution Rights

On Linux/Unix, file permissions, users/groups, capabilities, supported MAC frameworks (like SELinux/AppArmor), and proper `sudo` configs can limit operations. Yet **each mechanism has specific purposes and limits**:

- File permissions restrict object access, not full command semantics.
- `sudo` can restrict **permitted executables and arguments under another identity**, yet misconfigurations grant broad rights.
- SELinux/AppArmor or profile-based execution can confine process capabilities, requiring real-system configuration and testing.
- Granting interactive `root` and merely logging commands is not least privilege.

**Never write production `sudoers` rules from conceptual examples.** Inspect software versions, command/argument matching mechanics, invoked helpers, and sub-shell escapes inside allowed apps. Before changing rules, maintain safe emergency admin access to prevent locking out valid admins.

### 8.2. SSH Commands, Shells, and Forwarding

For SSH, distinguish:

- **Interactive shell:** broad interactive environment.
- **Remote command execution:** executes a specific command over SSH.
- **File transfer/forwarding/tunneling:** alternate capabilities opening paths outside observed commands.

If policy permits only reading logs via a command wrapper while the same credential still opens shells, tunnels, or direct connections, command control is leaky. Restrict **SSH key options, forwarding, TTYs, direct logins, target accounts, and network reachability** per supported system features.

### 8.3. Session Recording Does Not Replace Change Control

A recorded SSH session helps investigate who ran what. To prevent out-of-duty actions, **enforce before actions run or at target resources**. Recordings arriving **after** execution cannot prevent damage.

## 9. Command Control for Databases and Kubernetes

### 9.1. Databases: Object-Level SQL Control

A DBA assigned to “check query performance” does not necessarily need production data-modification rights.

| Need | Appropriate Privilege | Unneeded by Default |
| --- | --- | --- |
| View DB status | Necessary metadata/monitoring | Modify schemas/admin accounts |
| Analyze slow queries | Read-only on approved performance views | Access all PII tables |
| Back up data | Backup permission on exact database | Drop database |
| Run migrations | Approved change rights within window | Indefinite cluster-wide DDL |
| Incident recovery | JIT privileged grant and layered controls | Unmonitored shared admin credentials |

**SQL string filtering at proxies does not replace database permissions.** Stored procedures, views, roles, dynamic SQL, triggers, or alternate API paths can alter a request's real effect. Use **DB roles, object permissions, transactions, and change checks** at the engine layer where feasible.

### 9.2. Kubernetes: RBAC by API Verb and Resource

An engineer permitted to view pods in staging may only need `get`, `list`, and `watch` on relevant resources—not `create`, `delete`, `patch`, or privileged subresources.

Command control can augment PAM policies, while enforcement boundaries should verify:

- Kubernetes RBAC on **verbs, resources/subresources, namespaces**.
- Admission policies to restrict sensitive workload types and actions.
- Proper binding of Kubernetes identities to humans or workloads.
- Cluster reachability outside bastions and valid tokens/kubeconfigs.
- API server audits and effective-permission reconciliation.

**Blocking the string `kubectl delete` in a terminal does not prove the `delete` API is blocked.** Other tools can invoke the same Kubernetes API; **RBAC and API guardrails** are the necessary controls.

## 10. JIT/PAM Flow for a Sensitive Command

Suppose engineer An needs to restart `order-api` in staging for incident `INC-482`.

```mermaid
sequenceDiagram
    participant U as Engineer
    participant PAM as PAM Broker
    participant I as IdP / MFA
    participant A as Approval / Task Store
    participant P as Policy Engine
    participant T as Trusted Target API
    participant L as Audit
    U->>PAM: Request restart order-api staging
    PAM->>I: Authenticate identity and assurance
    I-->>PAM: Principal and auth context
    PAM->>A: Check task, owner, approval, duration
    A-->>PAM: Approved scope if valid
    PAM->>P: Evaluate action + target + arguments
    P-->>PAM: Scoped Permit or Deny
    alt Valid Permit
        PAM->>T: Execute normalized action with JIT credential
        T-->>PAM: Actual result
        PAM->>L: Decision, outcome, timestamps, correlation
        PAM-->>U: Scoped result
    else Deny
        PAM->>L: Denial decision
        PAM-->>U: Reject and guide workflow
    end
```

### Necessary Control Steps

1. **Real task:** incident/change/ticket must be valid and assigned to the right person.
2. **Right identity:** bind human identity to PAM session; never trust display username alone.
3. **Appropriate MFA/methods:** for production admin, consider phishing-resistant auth.
4. **Scoped approval:** approver is authorized for that action on that target.
5. **Consistent policy:** action, parameters, host/namespace, timing, and SoD all valid.
6. **Short-lived credentials:** use scoped JIT rights/credentials when platform supports.
7. **Trusted execution path:** never concatenate input into free-form shells; block equivalent bypasses.
8. **Revocation and verification:** close grants/sessions, handle tokens, confirm permissions no longer work.

**Never store permanent admin tokens inside a PAM broker and assume UI Approve buttons keep everything safe.** Brokers must protect secrets, scope target tokens, and fail closed when mandatory checks cannot run.

## 11. SoD, Dual Control, and Sensitive Changes

For tasks like creating admin accounts, rotating encryption keys, updating firewalls, or changing security policies, letting **one person request, approve, and execute** may be inappropriate.

| Phase | Person/Function | Control |
| --- | --- | --- |
| Propose | Operator or business owner | Clear purpose, impact, and target |
| Evaluate | System owner/security per risk | SoD, change window, sensitivity tier |
| Approve | Independent authority when required | Block self-approval per policy |
| Grant | PAM/JIT | Scoped, time-bound credentials |
| Execute | Assigned principal | Command/action per approval |
| Verify | Independent human or system | Check effectiveness, state, and audit |

**Static SoD (SSD)** can forbid assigning conflicting roles simultaneously; **Dynamic SoD (DSD)** restricts activating both within a session. Yet to stop someone from **self-approving a change they created in an earlier session**, check **task/change history** when running the command.

### Break-Glass

During emergencies when standard approval paths fail, organizations may use **break-glass** with protected identities/credentials, limited scope/duration where feasible, supervisor notifications, and mandatory post-incident reviews.

**Break-glass does not mean disabling all controls or using untraceable shared root accounts.** Exceptions must be pre-defined, tested, monitored, and audited proportional to risk.

## 12. Command States: Request, Permit, Execute, and Verify

Sound command control needs more than `ALLOWED` or `BLOCKED`. Distinguish **pre-execution decision** from **actual impact outcome**:

| State | Meaning | Evidence |
| --- | --- | --- |
| **REQUESTED** | Principal requests action | Identity, task, target, arguments |
| **APPROVED** | Valid approval within scope | Approver, time, approval ref |
| **PERMIT / DENY** | PDP issues decision | Policy version, rule, reason code |
| **DISPATCHED** | PEP sends execution request | Request/correlation ID, target |
| **SUCCEEDED / FAILED** | Target returns execution status | Verified exit status or API result |
| **VERIFIED** | Post-action resource state check | Observed state, verification checks |
| **REVOKED** | Grant/session revoked with evidence | Revocation and verification timestamps |

**An exit code of 0 does not always prove the right target goal succeeded.** Commands can return success while updating the wrong instance, failing on parts of a cluster, or queuing unfinished async jobs. For sensitive changes, verify **actual resource state**.

### Avoiding Time-of-Check to Time-of-Use (TOCTOU)

If policy checks that `INC-482` is open at 10:00 yet the operator executes at 11:30 after the ticket closed, old decisions must not stay valid forever. Enforce:

- Binding decisions to **target, args, session, and time window**.
- Defining authorization decision lifetimes.
- Re-checking critical conditions before executing sensitive operations.
- Defining policies for long-running commands if grants expire mid-flight.
- Preventing **using one action's approval/credential for another action**.

## 13. Command Outputs Are Also Sensitive Data

Command control often focuses on **commands run**, yet **stdout/stderr, generated files, and API responses** can also expose confidential data.

For example, reading a config can accidentally print secrets, tokens, connection strings, or customer data. Full session recording would save those secrets inside the audit system.

Controls to evaluate:

- Restrict **which data commands may read**, not just binary execution rights.
- Validate paths, namespaces, tenants, and resource sensitivity.
- Restrict command flags that dump unnecessary data.
- Redact or protect output where needed; avoid blindly logging full payloads containing secrets.
- Enforce RBAC on session recordings, transcripts, and audits.
- Set retention limits, encryption, and investigative retrieval workflows.
- Control data export paths, downloads, or forwarding per system capability.

**More complete recording is not automatically safer.** Operational evidence needs enough detail to investigate while honoring **data minimization** and credential protection.

## 14. Command Control in Joiner–Mover–Leaver

### 14.1. Joiner: Prepare Accounts Without Overbroad Standing Privileges

New operations staff may need to view staging logs. **Never auto-grant root or cloud-admin simply for joining Platform.**

1. HRIS confirms identity ID, status, and start date.
2. IAM provisions accounts via IdP/directory, assigning duty-appropriate baseline roles.
3. PAM policies define permitted **targets and actions**.
4. Enroll appropriate MFA/authenticators, configure device/trust rules.
5. Users needing sensitive commands request JIT/approval per task.
6. Enforce validity from `effectiveAt`, never opening access early.
7. Test **forbidden** commands as well as permitted ones.

Accounts may be created and MFA enrolled before start dates; that **does not authorize production use before the permitted timestamp**.

### 14.2. Mover: Duties Change, Command Scope Changes

When an engineer moves from Platform Operations to Security Audit, they may still read logs yet **no longer need service restarts or deployments**.

| Component | Before Mover | After Mover | Check |
| --- | --- | --- | --- |
| Baseline role | `platform-operator` | `security-auditor` | Old role removed if unjustified |
| `service.restart` command | JIT-eligible per task | No longer routinely justified | Denied at PEP/target |
| Audit log read | Per ops need | Read-only within audit scope | Limit to need-to-know |
| Open PAM sessions | May exist | Must evaluate termination/narrowing | No rights from old role |
| SSH keys / cloud credentials | May belong to old env | Revoke/rotate as needed | Check non-broker paths |
| Old tasks/certifications | Under Platform team | Hand over owner or close | Complete grant provenance |

**Mover is not just adding a new role.** Remove obsolete groups, entitlements, JIT grants, SSH keys, or local rights, handle old claims/tokens, and reconcile **actually usable** permissions.

### 14.3. Leaver: Block Old Sessions and Credentials From Running Commands

When HR or authoritative sources confirm Leaver, workflows must handle:

1. **Block new logins** at IdP/directory per `effectiveAt` or valid emergency order.
2. **Disable PAM accounts/roles and privileges**, including open JIT tickets.
3. **Terminate or block active sessions** per PAM/target capability.
4. **Revoke keys, tokens, certificates, and credentials** usable by the person; check local/SSH rights outside IdP.
5. **Deprovision at targets** via SCIM/APIs or admin procedures.
6. **Verify APIs/hosts/DBs no longer execute commands**, never trusting connector HTTP responses alone.
7. **Hand over ownership of scripts, pipelines, or service accounts**; handle potentially known secrets.

A PAM session may have opened **before** account disabling. If the PEP only checks status at login time, that session can run commands post-Leaver. Implement **session termination, entitlement re-evaluation, or target blocking** appropriately.

### 14.4. Rehire and Multiple Engagements

Returning staff must be verified via stable IDs and have roles/command policies recomputed for new duties. **Never auto-re-enable old command lists, access keys, JIT exceptions, or privileged sessions** due to matching usernames/emails.

For contractors with multiple contracts, ending one relationship must remove **rights originating from that contract**; independent rights stay only if still justified and re-evaluated per policy.

## 15. Command Control for Service Accounts and Workloads

Not only humans invoke privileged commands. **CI/CD runners, deployment workers, backup jobs, service principals, and automation** call admin APIs or commands with greater authority than standard operators.

| Workload | Duty | Appropriate Control |
| --- | --- | --- |
| `backup-job` | Back up designated DB | Only exact DB and storage, no cluster-delete rights |
| `deploy-staging` | Deploy approved image | Staging namespace only, valid artifact digest |
| `report-sync` | Generate reports | Exact tenant API scope, no policy edits |
| `incident-diagnostics` | Gather diagnostics | Required endpoints/metrics only, no secret export |
| `rotation-service` | Rotate secrets | Assigned secrets/paths only, owner and audit controls |

**Never create “one shared admin account for all jobs”** because bounding scope, tracing sources, and isolating revocation on compromise fail.

Essential elements:

- Stable workload identity and **accountable owner**.
- No secrets in source code/logs; prefer short-lived/federated credentials where suitable.
- Explicit **allowed actions, targets, environments** per pipeline/job.
- Separate dev/staging/prod; never reuse production credentials in test.
- Approvals or policy gates for sensitive changes.
- Audits linking commands/API actions to run IDs, artifacts, and changes.
- Decommissioning to revoke grants, secrets, sessions, and service principals on retirement.

OAuth **Client Credentials Grants** represent the **application/workload's** rights, not the initiating user's rights. Backends must never use broad app-only tokens to bypass user business authorization (*confused deputy*).

When a workload custodian leaves, avoid blindly deleting vital service accounts; transfer ownership, assess secrets they knew, and revoke/rotate per risk.

## 16. Command Monitoring: Auditing, Alerting, and Session Recording

Command control logs must link three events:

1. **Authorization decision:** why Permit/Deny?
2. **Execution outcome:** did the command/action run and affect which target?
3. **Privilege lifecycle:** when were permissions granted/expired/revoked?

Illustrative **audit schema example**, containing no secrets:

```yaml
eventId: pam-command-event-0108
principalId: iam-user-1042
actorType: human
sessionId: pam-session-802
taskId: INC-482
action: service.restart
target:
  environment: staging
  service: order-api
policyVersion: pam-command-v7
decision: PERMIT
approvedBy: platform-operations
decisionAt: "2026-12-01T03:10:00Z"
execution:
  dispatched: true
  outcome: SUCCEEDED
  verified: true
correlationId: request-99f3
```

**Never blindly log sensitive command arguments/outputs.** They may contain passwords, tokens, secrets, or personal data. When storing commands and transcripts for investigation, classify, encrypt, authorize, and set retention per security requirements.

### Meaningful Operational Metrics

| Metric | What to Watch |
| --- | --- |
| Permit/Deny command ratio by action and target | Spot trends and anomalies |
| Out-of-task/scope execution attempts blocked | Measure active guardrails |
| JIT grants still active post-expiry | Detect unintended standing privilege |
| Movers/Leavers retaining privileged sessions | Revocation latency |
| Targets with PAM bypass paths | PEP/access-path coverage |
| Permitted commands lacking outcome verification | Evidence gaps |
| Share of commands requiring broad root rights | Opportunity for privilege reduction |
| Policy version drift between gateway and targets | Rule mismatches risking wrong outcomes |
| Gap between `revokedAt` and `verifiedAt` | Residual privilege window |
| Session recordings containing sensitive data | Secret exposure risk via audits |
| Break-glass invocations and overdue reviews | Exception governance |

Do not measure only blocked command counts. A system with **very few Denies** because everyone holds permanent root is less secure than one with legitimate Denies and genuinely bounded execution paths.

## 17. Error Handling, Availability, and Fail Closed

Command control is a security gate, yet can become an operational failure point. Define behavior when:

| Scenario | Risk | Safe Behavior |
| --- | --- | --- |
| PDP unresponsive | Unknown if command is permitted | Do not auto-Permit; deny or use approved emergency path |
| Task/approval store fails | Unable to verify permission basis | Handle unverified state, never trust stale approvals indefinitely |
| Session disconnects mid-command | Dispatched yet outcome unseen | Verify execution/target state before retrying non-idempotent ops |
| Command outlasts TTL | Grant expires mid-task | Clear continue/stop policy, never auto-extend |
| Log/recording service fails | Lost evidence for sensitive commands | Pause sensitive ops or use approved fallback audit path |
| Session revoked mid-flight | Action may continue on target | Platform terminate/cancel mechanism, verify outcome |
| PAM gateway bypassed | User enters target directly | Restrict network/credentials/rights at target, detect drift |
| Buggy new policy | Valid commands blocked or wrong rights granted | Approvals, testing, rollouts, and guardrailed rollbacks |

**Fail closed does not mean wiping data or abruptly killing every running process in all scenarios.** Processes must distinguish **rejecting new requests** from **handling in-flight tasks** based on business impact and platform safety.

For emergencies, design **break-glass** ahead of time with individual identification and full auditing; never auto-bypass policies when evaluation services fail.

## 18. End-to-End Walkthrough: Command Control for Operations Teams

An enterprise operates IdP, PAM broker, staging/production Kubernetes, OrderHub, and a ticketing system. Employee An is hired as an operations engineer and later moves to Audit.

| Milestone | Event | Expected Command Privileges | Required Evidence |
| --- | --- | --- | --- |
| Joiner | An starts work with observer role | View staging status, no prod admin | Accurate role/PEP/target mapping |
| Incident | An assigned `INC-482` | Read logs and restart exact service per approval | Ticket, approval, TTL |
| Mid-session | An tries editing production firewall | Denied as out-of-scope | Deny decision + zero execution |
| Task done | Incident closes at 11:00 | JIT grant and matching session end | Verified revoke and target state |
| Mover | An transfers to Audit team | Read-only actions needed for audit | Old restart rights/credentials removed |
| Leaver | An leaves organization | No sessions opened or commands run under old engagement | Account disabled, sessions ended, keys revoked |
| Rehire | An returns in another role | Recomputed from current policy | No auto-restoration of old rights |

### Failure Mode A — Recording Sessions Without Target Restrictions

The PAM broker saves complete video, yet An keeps a broadly privileged SSH account on production. Out-of-task commands cause damage before reviewers watch recordings. **Recording provides evidence only; it does not replace command enforcement or target least privilege.**

### Failure Mode B — Allowlisting Executable Names Without Checking Arguments

Policy allows an admin binary so users can check status, yet the binary can alter data under different flags. If PEP checks only binary name, effective rights exceed duties. Use structured policies bounding action/args/targets and **target execution privileges**.

### Failure Mode C — JIT Expires While Session Retains Privilege

IAM marks the grant expired, yet old sessions still hold privileged credentials. **Paper expiration timestamps are insufficient**; revoke grants, invalidate sessions/credentials as needed, and verify at targets.

### Failure Mode D — Mover Re-Granted Old Rights by Late Event

After An moves to Audit, an old Operations role-grant event replays. If IAM ignores source version and current state, restart rights return. Enforce **idempotency, event ordering, and reconciliation**, never re-granting from stale messages.

## 19. Pre-Deployment Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Valid principal, task, action, staging target, and duration | Permit; execution within scope |
| Permitted action on production target | Deny; target receives no action |
| Valid executable with out-of-scope arguments | Deny or validation error, no execution |
| Un-allowlisted command | Default deny |
| User no longer ACTIVE | Deny |
| Closed task or expired approval | Deny, even if session open |
| Missing mandatory HR/approval state | Never fail open |
| Role permits yet SoD forbids | Deny per guardrail |
| Direct target call bypassing PAM | Blocked by network/identity/target permissions |
| Using alternate API for same command effect | Still controlled at resource/API |
| Old tokens/SSH keys post-Mover/Leaver | Unauthorized actions blocked |
| Replay already-used JIT request | No duplicate grants or unintended repeats |
| Audit log missing execution outcome | Marked unverified, never reported succeeded |
| Command returns success yet target state unmet | Not marked VERIFIED |
| Session recording contains secret | Blocked/masked/protected per policy |
| PAM/PDP offline | Never auto-Permits; controlled exception path |
| Staging-only deployment workload | Cannot alter production with its credential |

### Test Paths Outside the UI

A thorough test suite does not merely submit commands via PAM UI. It verifies **actual rights on hosts, DBs, cloud, Kubernetes, and APIs** across permitted connection paths, including accounts, tokens, and credentials outside the broker.

If environments allow full interactive shells, document **what command filtering truly guarantees** versus what relies on OS permissions or platform controls. Never claim a sandbox is secure after testing a few sample strings.

## 20. Checklist for Designing Command Control in IAM

1. Are **actions, executables/APIs, arguments, targets, scopes, and durations** defined per privileged duty?
2. Are requests linked to **stable identity IDs, tasks/approvals, and sessions** instead of usernames alone?
3. Do IdP/MFA satisfy risk tiers, and are accounts checked against JML status?
4. Do command policies prioritize **structured allowlists** and default deny over keyword denylists?
5. Do PEPs cover all protected execution paths: direct SSH, APIs, DBs, Kubernetes, and automation?
6. Is **target least privilege** enforced to contain impact if bastions or filters are bypassed?
7. For shells, have command chaining, interpreters, subprocesses, and OS rights been assessed?
8. Are **command validation**, **authorization**, and **execution outcome** distinguished?
9. Do SoD, dual approvals, JIT/PAM, and break-glass carry owners, scopes, expirations, and audits?
10. Does Joiner grant only task-needed rights without premature unneeded privileges?
11. Does Mover remove old command scopes, handle sessions/tokens, and verify effective rights?
12. Does Leaver revoke PAM/IdP, sessions, SSH keys, service credentials, target accounts, and reconcile?
13. Do workloads have owners, separate identities/credentials, and dedicated API scopes?
14. Are command outputs, session recordings, and audits protected against leaking secrets/PII?
15. After commands end, can you prove **the target changed accurately** and temporary rights were revoked?

## 21. Self-Check Questions

**Question 1.** An SSH session is fully recorded by PAM. Can the system be considered to control all commands?

**Answer:** No. Recording is observation/audit. Command control requires **deciding and blocking before or at execution time**, paired with restricted target rights.

**Question 2.** Why is blocking a few dangerous keywords or executable names usually insufficient?

**Answer:** A system outcome can be achieved via many binaries, interpreters, or APIs. Govern **execution capability, arguments, resources, and target rights**, not just text strings.

**Question 3.** May a user with `service.restart` in staging restart production?

**Answer:** No. Privileges must bind **action + target + environment**; staging never implies production. PEPs and target rights must verify exact scope.

**Question 4.** A JIT grant expires while a privileged session remains open. Can revocation be confirmed?

**Answer:** Not yet. Verify whether actions can still execute, handle sessions/tokens/credentials, and verify at targets per policy.

**Question 5.** When an employee Movers to Audit, why not simply add the Audit role and keep old Operations roles?

**Answer:** That causes **privilege creep**. Revoke unjustified roles, tasks, and command rights—including access keys, target rights, and open sessions.

**Question 6.** A backup workload needs rights on one specific database. Should it be granted cloud administrator?

**Answer:** No, unless explicitly justified and evaluated. Grant **scoped backup rights on that exact database/storage**, dedicated credentials, and auditing to avoid environment-wide privilege.

**Question 7.** A command API returns HTTP 200 yet the target did not change. How should audits record it?

**Answer:** Distinguish request **receipt/dispatch** from **execution outcome and state verification**. Until target goals are observed, never mark VERIFIED based solely on HTTP 200.

## Conclusion

**Command control** governs **specific privileged actions**, not just accounts or login sessions. Trustworthy designs combine **semantic allowlists, argument and target checks, IdP/MFA, PAM/JIT, SoD, PEP/PDP, target least privilege, auditing, and outcome verification**. They must recognize shell limits, avoid conflating command recording with enforcement, and cover APIs, tokens, credentials, and non-broker paths. Across **Joiner–Mover–Leaver**, command control grants exact operations when starting duties, removes rights on role transfers, and blocks residual privilege on departure. Only when **decisions, enforcement, revocation, and actual target states** are reconciled can an organization claim appropriate control over administrative actions.
