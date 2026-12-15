# PAM in Zero Trust

## 1. What Role Does PAM Play in Zero Trust?

**Zero Trust** is an approach to protecting resources where an access request is not implicitly trusted merely because it comes from an internal network, passed through a VPN, or uses a familiar account. Access decisions must rely on identity, target resource, requested action, and relevant conditions; permissions are constrained to the task and re-evaluated when meaningful changes occur.

**Privileged Access Management — PAM** manages access capable of major impact: system administration, policy changes, using sensitive credentials, software deployment, or operating on critical data. Within Zero Trust, PAM brings conditional access and least privilege principles into these privileged activities.

For example, an engineer already signed into a VPN still lacks sufficient grounds to open a production database admin session. It is necessary to establish who that person is, which device they are using, whether they have a valid task, which database they may touch, for how long, and what happens if risk is detected on the device or session.

Buying a PAM product does not automatically transform an entire infrastructure into a Zero Trust architecture. PAM is one component that must coordinate with identity management, device management, resource policies, access segmentation, and monitoring systems.

After this lesson in the PAM Concepts chapter, learners will be able to:

- Explain how PAM supports Zero Trust principles for administrators and service accounts.
- Distinguish identity authentication, authorization decisions, and permission enforcement at resources.
- Design the lifecycle of requesting, granting, monitoring, and revoking privileged access.
- Identify out-of-band access paths bypassing PAM and limitations of vaults, MFA, VPNs, and session recording.
- Identify evidence to retain for investigations and policy effectiveness verification.

## 2. Zero Trust Principles Directly Related to PAM

### 2.1. Do Not Treat Network Location as Sufficient Proof

Internal networks can contain compromised devices, misconfigured workloads, or stolen accounts. A connection arriving from an internal address is only one request attribute; it does not prove the caller is authorized to administer resources.

PAM can require users to pass through a controlled administrative flow before reaching target systems. However, if admin accounts can still log in directly via another path, connecting via PAM is merely one of several options. Design must identify and control alternative access paths.

### 2.2. Explicitly Verify Identity and Access Conditions

A privileged request must tie to an accountable identity. For humans, that is typically a personal administrative account; for automation, it is a workload identity or owned service account.

Access conditions may include authentication method, device posture, target environment, task, time, and risk signals. Not every system collects all these signals; explicitly document data sources and how missing signals are handled.

Strong authentication increases confidence that the user controls valid authentication factors. It does not prove the user needs rights to delete databases or modify security policies.

### 2.3. Grant Permissions by Task, Resource, and Duration

Least privilege bounds action capability. Just-in-Time access (JIT) shrinks how long permissions remain available. Just Enough Administration (JEA) aims to limit administrative actions to what is sufficient.

Three questions must be answered together:

1. What work is permitted?
2. Which resources may be affected?
3. Under what conditions and duration may it occur?

A system-wide admin session lasting ten minutes still holds massive impact potential during those ten minutes. A narrow role persisting as standing access still needs periodic review of need and usage conditions.

### 2.4. Design Assuming Breach Can Occur

Assuming breach does not mean treating every user as malicious. It requires systems to still contain impact if a credential, device, or session is compromised.

In PAM, this approach appears through reducing standing privileges, limiting lateral movement to other resources, protecting secrets, controlling actions, and maintaining independent evidence. Design must also consider attacks targeting PAM infrastructure itself.

### 2.5. Re-Evaluate When Conditions Change

An access decision at session start does not guarantee conditions remain static. A device may raise alerts, a user may go off-shift, or a ticket may be cancelled.

Re-evaluation may occur on events, periodically, or at sensitive task checkpoints depending on system capability. Do not interpret "continuous verification" as prompting for MFA before every single command, nor assume every product reacts instantaneously to every change.

## 3. Identifying the Right Assets to Protect

Privilege does not reside solely in accounts named `root` or `Administrator`. In modern systems, the following permissions can generate equivalent impact:

| Target | Typical Privileged Capabilities | What to Bring into PAM Scope |
| --- | --- | --- |
| Servers and OS | Modify services, users, configs, system files | Admin accounts, login paths, in-session privilege elevation |
| Databases | Read sensitive data, alter schemas, grant rights | DBA accounts, data- and task-scoped permissions |
| Cloud platforms | Alter policies, create identities, control resources | Admin roles, tokens, and role-switching capabilities |
| Orchestration platforms | Modify workloads, fetch secrets, run admin ops | Admin identities and workload identities |
| Deployment pipelines | Push code and configs into production | Pipeline edit rights, deployment rights, and used credentials |
| Vaults and PAM systems | Issue secrets, change policies, or create sessions | Platform admin accounts, policies, and evidence |
| Log stores and backups | Read centralized data, delete or alter evidence | View, export, delete, and storage administration rights |

An account permitted to read an administrator's secret can inherit that administrator's power. Anyone able to edit code run by a privileged workload can affect resources through the workload. Therefore, Zero Trust assessment for PAM must trace paths to privilege rather than looking only at role names.

## 4. How Does PAM Coordinate with Other Components?

| Component | Primary Responsibility in Access Flow | Intersection with PAM |
| --- | --- | --- |
| Identity and auth management | Manages identity lifecycle, authentication, groups, and roles | Supplies identities and attributes to evaluate privileged requests |
| Device management and security signals | Provides managed status, compliance, or device alerts | Supports deciding whether to permit administration from that device |
| Resource access gateway or ZTNA | Controls connectivity to supported apps, services, or resources | Restricts reachability of admin paths before and during sessions |
| PAM | Manages privileged permissions, credentials, or sessions | Activates permissions, brokers sessions, records, and supports revocation |
| Target system authorization | Enforces permissions for specific operations and data | Ensures granted roles cannot do more than intended |
| Monitoring and response orchestration | Aggregates events, detects anomalies, triggers handling workflows | Supplies signals to review, restrict, or terminate access |

These boundaries represent a design division of duties; one product may fulfill multiple roles. What matters is knowing which component decides, which enforces, and who is accountable when actual behavior diverges from policy.

For example, an access gateway may permit connecting to a server without knowing which database tables a user is allowed to edit. Conversely, database authorization may restrict tables without knowing the user's laptop just raised a security alert. Coordinate these layers according to real capabilities.

## 5. From Policy to Enforcement Capability

An access flow can be split into three functions:

- **Decision:** aggregate requests and attributes to decide allow, deny, or require additional conditions.
- **Execution orchestration:** activate roles, issue credentials, create sessions, or send revocation commands per decision.
- **Enforcement:** allow or block actions at the access gateway, proxy, agent, OS, application, or target system.

In architecture documents, the decision point is often called the policy decision point, while the enforcement point applies the decision. Orchestration connecting them may reside inside PAM or another component.

A decision to "only view service status" has no effect if the enforcement system only knows how to grant a full-machine admin shell. Mechanisms must translate policy intent into permissions or actions the target system genuinely restricts.

```mermaid
flowchart LR
    A[Administrator or workload] --> B[Access enforcement point]
    B --> C[Policy decision]
    I[Identity and authentication] --> C
    D[Device and risk signals] --> C
    T[Task and resource] --> C
    C --> O[PAM orchestration]
    O --> B
    B --> R[Protected resource]
    O --> R
    B --> L[Logs and evidence]
    R --> L
    L --> M[Monitoring and response]
    M --> C
```

The diagram describes functional relationships, not a mandate that every packet traverse a single PAM server. Some deployments use session brokers; others activate roles on targets or use agents. Each approach must pinpoint enforcement locations and access paths that could bypass them.

### 5.1. Trustworthiness of Input Data

If policy requires a "managed device", that information must come from a trusted source and bind to the exact request. Do not trust self-declared fields supplied by callers.

Determine:

- Which system provides the attribute, and how is it protected in transit and at rest?
- How fresh is the data, and can it change mid-session?
- By what mechanism are device identity, user identity, and session linked?
- What happens when signals are missing, failing, or contradictory?

Context-based decisions hold value only when context has clear provenance and meaning.

### 5.2. Distinguishing Control Plane from Data/Access Path

Policies and revocation commands belong to the control plane; admin commands and returned data traverse the actual access path. These two planes can pass through different components.

If the control plane reports expiration while a direct server session stays active, the system only ended permissions in the control UI. Reconcile against state where the session or token is actively used.

## 6. Human Privileged Access Lifecycle

### Step 1: Bind Request to an Identity and Task

User authenticates with a personal admin account and states purpose, resource, action, and duration. A ticket or approved change gives business context, though having a ticket ID does not prove request content is appropriate.

### Step 2: Evaluate Conditions

System checks request eligibility, identity status, authentication method, device posture, and relevant attributes. For sensitive tasks, step-up authentication or an independent approver may be required.

Risk-based evaluation must map to explicit behavior. A "high risk" label must trigger a defined reaction—such as denying new sessions or routing to review—rather than merely showing a warning banner.

### Step 3: Grant Scoped Access Capability

PAM may activate temporary roles, broker sessions, or issue conditional credentials. Granted scope must stay tightly aligned to approved resources and tasks.

If a shared target account is required, PAM must still link activity to the requester. Also control credential exposure and direct login paths using that credential.

### Step 4: Execute and Observe

Target systems enforce action limits. Appropriate checkpoints log identity, request, decision, action, and outcome. When signals change, policy may require re-evaluation.

Session recording aids certain protocols and tasks, yet does not replace structured logs or authorization. API sessions, background jobs, and service actions often need different evidence types.

### Step 5: End Permissions and Confirm Effectiveness

Upon expiration, task completion, or revocation decision, handle generated access capabilities:

- Temporary permission assignments and group memberships.
- Active sessions.
- Issued tokens, certificates, or credentials.
- Credentials viewed or downloaded by the user.
- Background jobs running under privileged identities.

Not every mechanism supports instant revocation. If tokens lose validity only upon expiration, document that limit and address it in design via suitable lifetimes or compensating controls.

## 7. Example: Administrative Access During Incident Handling

### 7.1. Context and Request

On-call payment engineer Linh needs to restart `payment-api` on `prod-app-03`. Linh is already connected to VPN, yet that solves only part of connectivity. Privileged access decisions must still be evaluated for the specific task.

Ticket `INC-7302` records the resolution scope. Illustrative policy requirements:

| Attribute | Condition or Limit |
| --- | --- |
| Identity | Linh's active dedicated admin account |
| Task | Currently on-call and authorized for app incident handling |
| Device | Managed admin device with acceptable health signals |
| Authentication | Meets strong auth level mandated by org for the operation |
| Resource | Service `payment-api` on `prod-app-03` |
| Actions | View status, read permitted log slice, restart service |
| Time | Activated for at most 20 minutes in example |
| Termination | Revoke temporary role, terminate session per policy, save outcomes |

The 20-minute duration serves only as an example. Actual duration must suit tasks and operations while accounting for lifetimes of related sessions or tokens.

### 7.2. When the Request Is Approved

PAM checks conditions and orchestrates a session capable of executing strictly the granted operations. If underlying technology supports only full-privilege shells, that design has not achieved the action bounds shown above; add mechanisms or explicitly adjust the access and control model.

Linh is not granted rights to edit every service or read all machine secrets. If diagnostics reveal a need for config edits, request scope matching the new task.

### 7.3. When Conditions Change Mid-Session

Suppose device monitoring detects a signal requiring isolation of the laptop in use. Response flow may include:

1. Monitoring system sends event containing device identity and timestamp.
2. Decision component identifies affected privileged sessions.
3. Policy mandates blocking new sessions, revoking temporary grants, and terminating open sessions if enforcement points support it.
4. Issued tokens or credentials are processed per each type's revocation ability.
5. Operations team receives evidence and resumes work from another compliant admin device.

Sending a session termination command and confirming the session closed are two separate events. If an enforcement point does not respond, record an unconfirmed result and trigger appropriate handling; never report revocation success solely from sending a request.

### 7.4. What This Example Demonstrates

Zero Trust's value lies in connecting decisions to real permissions and changing conditions. A login screen with MFA that then grants full admin rights until end-of-day lacks the boundaries and lifecycle described here.

Incident handling should also not depend on one single admin path without recovery options. Emergency paths need pre-design, accountability, and dedicated evidence.

## 8. Expressing Policy for Implementability

The JSON below describes policy intent for the example. It is **illustrative data**, not configuration compatible with a specific product. Action names, conditions, and responses must map to actual enforcement mechanisms.

```json
{
  "policy": "payment-incident-access",
  "subject": {
    "identityType": "humanAdmin",
    "requiredDuty": "paymentOnCall"
  },
  "resource": {
    "environment": "production",
    "host": "prod-app-03",
    "service": "payment-api"
  },
  "allowedActions": [
    "service.status",
    "service.readApprovedLogs",
    "service.restart"
  ],
  "conditions": {
    "requireActiveIncident": true,
    "requireStrongAuthentication": true,
    "requireManagedAdminDevice": true,
    "requireAcceptableDeviceSignal": true
  },
  "activation": {
    "maxDurationMinutes": 20
  },
  "reevaluation": {
    "events": [
      "deviceRiskChanged",
      "identityDisabled",
      "incidentCancelled"
    ],
    "response": [
      "denyNewAccess",
      "revokeTemporaryGrant",
      "requestActiveSessionTermination"
    ]
  },
  "evidence": [
    "request",
    "decision",
    "grant",
    "activity",
    "revocationOutcome"
  ]
}
```

To turn this description into effective controls, designers must also answer:

- Which role or endpoint enforces each action?
- Who supplies device signals, and how soon do they become stale?
- What mechanism turns change events into re-evaluation triggers?
- Do inherited rights or other accounts let Linh bypass these limits?
- Within what limits can sessions and tokens be revoked?
- When data is missing or enforcement points are unreachable, how does the system behave?

The allowed actions list in JSON does not automatically erase other rights the user holds. Applying policy must accompany cleaning up standing privileges, legacy access paths, and target resource authorization.

## 9. Service Accounts and Workloads in Zero Trust

Workloads cannot be controlled by asking operators to type MFA codes on every API call. Use mechanisms suited to machine identities and automation lifecycles.

### 9.1. Verify the Right Workload

Service identities must bind to the intended workload, environment, and owner. Depending on platform, systems may use workload identities, certificates, or identity federation to issue credentials.

Control conditions under which workloads receive that identity. If any pipeline can obtain production credentials, switching from static passwords to short-lived tokens still leaves recipient bounds unsolved.

### 9.2. Limit Permissions and Duration

A backup job may need to read source data and write to a designated backup zone. It does not inherently need schema edits, user creation, or deletion of all backups.

Short-lived credentials reduce how long exposed credentials remain useful, without narrowing permissions inside the credential. Combine resource scope, action limits, environment, and issuance conditions.

### 9.3. Control Deployment Chains

A pipeline allowed to push code to production can indirectly act using the permissions of the app running that code. Therefore, evaluation scope includes:

- People or systems permitted to edit pipeline definitions.
- Source code, configurations, and deployed components.
- Approval conditions or pre-release checks.
- Deployment identity and application runtime identity.
- Secret access rights used by the workload after startup.

Separating deployment identity from runtime identity clarifies responsibilities, yet still requires evaluating the ability of deployed code to exercise runtime privileges. Merely separating account names does not eliminate this impact path.

### 9.4. Tie Evidence to Run Instances

For automation, evidence should correlate workload identity, run instance, trigger source, deployed version, target resource, and outcome. When humans approve or trigger runs, preserve links to those identities.

Do not try replacing all machine evidence with screen recordings. Structured logs, credential issuance events, and target system action logs are usually required to understand automated tasks.

## 10. Roles and Limits of Vaults, MFA, VPNs, and Monitoring

| Mechanism | Value Contributed | Limits to Remember |
| --- | --- | --- |
| MFA | Raises confidence in user authentication | Does not determine what permissions the user needs; valid sessions can still be abused |
| VPN | Protects or provides a connectivity path per design | Being inside the network does not mean administering all resources |
| Vault | Controls storage and issuance of secrets | A full-privilege credential still carries full privilege when used |
| Credential rotation | Reduces continued use of old secrets | Does not guarantee all existing sessions, tokens, or jobs invalidate |
| Session broker | Can curb credential exposure and centralize admin paths | Fully effective only when alternative access paths are controlled |
| Session video and logs | Aids observation, accountability, and investigation | Does not prevent out-of-need actions if systems still allow them |
| Access segmentation | Limits which resources can be reached | Does not replace application- or database-level permissions |

Mechanisms add value when coordinated around tasks. Never treat any isolated mechanism as proof that an architecture meets all Zero Trust objectives.

Specifically, the message "credentials are never exposed to users" must be understood by protocol and implementation. A session broker may withhold login secrets from users, yet the target account can still hold broad rights, and users can still run whatever actions the session allows.

## 11. Revocation Is a Distributed Problem

One access grant can create multiple states across systems: temporary IAM role, proxy session, server connection, application token, and background workload job. Ending one state does not always end the rest.

| State | Revocation Actions Potentially Needed | Evidence to Have |
| --- | --- | --- |
| Temporary role or group | Remove rights at identity management system | Change outcome and effective timestamp |
| Brokered session | Terminate or restrict session | Confirmation from session management component |
| Direct session at target | Terminate using target mechanism if supported | Session state and execution result |
| Issued tokens | Revoke, block at checkpoint, or wait for expiration per design | Expiration and remaining usability determined |
| Exposed credentials | Invalidate or rotate appropriately | Update outcomes and checks on dependent consumers |
| Background jobs | Stop, hand off, or continue per operational decision | Identity, status, and job handling decision |

There is no abstract "revoke" operation guaranteeing all state vanishes instantly. Platforms execute differently; designs must determine latency, failure modes, and accountable handlers.

For instance, blocking new role acquisitions may not invalidate issued tokens. Changing a login password may not close active database connections. If residual validity windows pose high risk, select different mechanisms or add enforcement points capable of proper re-checking.

## 12. Protecting PAM Infrastructure and Evidence Itself

PAM concentrates sensitive capabilities: credential access, policy changes, session brokering, and connectivity to many resources. It must also enter the Zero Trust protection model.

Responsibilities needing clear separation include:

- Who administers PAM infrastructure and who can modify authorization policies.
- Who can view or export secrets and who manages keys protecting them.
- Who approves sensitive requests, with rules preventing self-approval when separation of duties applies.
- Who accesses, exports, or deletes session recordings and logs.
- Who monitors config changes and admin actions on PAM itself.

Someone able to edit policies, grant themselves access, use that access, and delete all evidence can bypass multiple control layers. Inspect permission combinations, not just individual roles.

Session recordings can contain personal data, business info, or secrets appearing onscreen. Restrict viewers, usage purpose, export ability, and retention periods per defined needs. Collecting more data does not automatically make systems safer.

Evidence across sources must link via request IDs, session IDs, or equivalent attributes, with correlatable timestamps. Recording only a shared target account without linking back to the requester constrains accountability.

## 13. Scoped Rollout and Preparing for Component Failures

### 13.1. Pick One Flow Controllable Down to the Resource

A suitable starting point is one admin group, one task type, and one resource group with clear owners. For that scope:

1. Inventory accounts, effective permissions, credentials, and all admin paths.
2. Define allowed tasks and granting conditions.
3. Choose decision, orchestration, and enforcement points.
4. Connect required identity, device, and evidence sources.
5. Verify both permitted behavior and blocked behavior.
6. Transition standing privileges to time-bound flows once operational needs are met.
7. Control legacy access paths and review exceptions.

Forcing users to log into a PAM portal while leaving a standing admin group and direct connections open leaves the deployed scope inadequately controlled. Describe coverage accurately rather than counting every resource added to a PAM list as fully protected.

### 13.2. Specify Behavior When Signals Drop or Connections Fail

Do not let users or systems guess how to behave when identity services, device status feeds, PAM, or enforcement points fail.

| Situation | Decision Needed Upfront |
| --- | --- |
| Fresh device status unavailable | Deny new sessions, require alternate channels, or switch to emergency process? |
| Lost connection to decision point | How are live sessions handled; can new sessions open under fallback policy? |
| Unable to ship logs centrally | Is protected local buffering available; when must sensitive actions be blocked? |
| Enforcement point fails to confirm revocation | Who handles it, via what path, and within what scope? |
| PAM unavailable during major incident | Which emergency mechanism is prepared and who is accountable? |

Different policies may be needed for opening new sessions versus continuing active tasks. For instance, abruptly severing an in-progress recovery operation can create new incidents, whereas allowing unchecked new sessions expands risk. Decisions must tie to specific tasks and resources, approved in operational design.

Fallback policies stored at enforcement points need scope, expiration, and tamper protection. Losing reachability to central systems should never default into unlimited administrative privileges.

### 13.3. Break-Glass Design

Break-glass is an emergency access path for predefined scenarios, such as needing recovery when the primary identity system fails. It requires authorized users, credential storage methods, permission scope, available alerting mechanisms, and closure workflows.

Post-use, correlate actions, revoke or rotate credentials appropriately, restore normal controls, and review why the exception was needed. Emergency paths must be properly drilled; do not let them turn into daily admin paths or dependencies unusable when primary components fail.

## 14. Verifying Design and Tracking Effectiveness

This section describes verification when deploying PAM systems; it does not require running commands or deploying configs from this lesson.

### 14.1. Scenarios to Verify

| Scenario | Outcome to Observe |
| --- | --- |
| Correct identity, device, task, and resource | Granted exact scope, decision and activity stored |
| Valid identity requesting out-of-scope resource | Denied at appropriate enforcement point |
| On VPN yet lacking admin conditions | Cannot open privileged session based solely on network location |
| Request expires or ticket cancels | No further new grants; existing rights and sessions handled per policy |
| Try direct admin path outside PAM | Path is controlled or explicitly documented as a managed exception |
| Risk signal changes mid-session | Links event, new decision, and handling outcome |
| Another workload requests production credentials | Denied despite running on the internal network |
| Send revocation request yet enforcement point stays silent | Does not report false success; evidence and handling workflow exist |

Checking only successful logins does not prove authorization works. Checking only denied users does not prove valid operational flows work. Verify both task execution capability and prohibited boundaries.

### 14.2. Metrics and Meaning

| Metric | Question Supported |
| --- | --- |
| Identities still holding standing privileges per resource group | Where does continuous privilege remain concentrated? |
| Privileged tasks passing through controlled flows | What is PAM's actual coverage? |
| Alternate access paths and non-expiring exceptions | Where can enforcement points be bypassed? |
| Time from revocation signal to actual access loss | What level of responsiveness does the system achieve? |
| Valid requests blocked, wait time, and extension counts | Does the design meet operational needs? |
| Events unable to correlate identity, session, and resource | What evidence gaps remain? |
| Break-glass uses and review outcomes | Are exceptions becoming routine practice? |

Every metric must specify measurement scope and denominator when reporting percentages. The count of accounts "placed in vault" does not equal the percentage of privileged access controlled down to target resources.

## 15. Self-Apply to a Familiar System

Pick an administrative task you know well, such as restarting a service, restoring a backup, or deploying a release. Map the flow from requesting identity to resource and identify:

- Verification sources for identity, device, or workload.
- Policy decision and permission enforcement points.
- Action, resource, and duration scopes.
- Access paths that could bypass PAM.
- Reactions when conditions change and when central systems fail.
- How permission termination is confirmed.
- An evidence chain enabling others to audit again.

If an enforcement location for a boundary cannot be identified, record it as a design gap. If a token cannot be revoked early, state its remaining validity window and compensating controls rather than assuming role deletion handled everything.

## 16. Takeaways

In Zero Trust, PAM governs privileges as a chain of decisions and enforcement capabilities tied to identity, resources, tasks, and conditions. Internal network access, successful sign-in, or a single approval alone are all insufficient to infer unlimited administrative rights.

A valuable design grants the right permissions, controls access paths, responds to changes, defines revocation limits, and retains evidence. Those requirements apply equally to administrators, service accounts, and PAM infrastructure itself.