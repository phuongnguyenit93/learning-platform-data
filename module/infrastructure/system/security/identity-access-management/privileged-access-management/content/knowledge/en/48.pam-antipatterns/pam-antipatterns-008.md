# Granting vendors unlimited access

## 1. What is this anti-pattern?

A vendor is an external organization or individual hired to deploy, maintain, support, or operate part of a system. Vendors may need special permissions to diagnose errors, change configurations, or perform work standard accounts cannot do. The problem arises when an organization turns the need for a specific task into broad, long-lived, unverified administrative access.

**Granting vendors unlimited access** is an anti-pattern in Privileged Access Management (PAM): the vendor's effective permission scope exceeds approved assignments, or lacks enforceable boundaries across resources, actions, time, data, and access paths.

"Unlimited" does not necessarily mean the vendor receives enterprise-wide global admin accounts. An account administering a single application can still be virtually unlimited if allowed to export all data, create new accounts, self-elevate, change policies, or retain access after the contract ends.

Examples:

- A vendor maintaining one service is granted admin rights across an entire server cluster.
- Support engineers share one account across everyone at the vendor company.
- Privileges are granted for one incident response without an expiration timestamp.
- Vendors access through PAM yet still know the password to log directly into target hosts.
- The organization locks the account on the access portal while SSH keys and open sessions on target systems remain valid.

The goal is not to forbid vendors from working. The goal is providing **enough capability to complete the task, within a controllable boundary, and proving the privilege has ended**.

## 2. Why does this anti-pattern form easily?

### 2.1. Starting from a seemingly reasonable exception

During an urgent incident, operations may grant high privileges so the vendor can resolve it quickly. Once the system recovers, attention shifts elsewhere. Temporary rights become standing rights because there is no automatic expiration, accountable owner, or evidence required at incident closure.

A common cycle is:

```text
Urgent incident
    → grant broad admin rights
    → vendor resolves successfully
    → keep rights for faster support next time
    → multiple engineers share the access
    → lose ability to determine who did what and revoke all rights
```

If broad privileges help complete work faster, they easily get treated as a mandatory technical prerequisite. Yet a successful fix only proves the vendor got the job done; it does not prove every granted permission was necessary.

### 2.2. Lack of clarity on what permissions the task actually requires

Requests saying "need admin to support" often bundle distinct needs:

- Reading health status and logs for diagnosis.
- Restarting a component.
- Modifying a limited configuration set.
- Installing patches or updating software.
- Accessing data to reproduce errors.
- Managing identities and policies of the system itself.

These needs carry different risk levels. Failing to decompose them leads organizations to grant a blanket privilege for the whole process, including read-only steps.

### 2.3. Confusing contractual controls with technical controls

Security clauses and vendor liability terms establish obligations, yet do not physically stop an account from touching the wrong resource or continuing to function past deadlines. Likewise, a reputable vendor does not eliminate the possibility of one of their accounts, devices, or internal processes being misused.

Decisions to trust partners must accompany technically enforced limits inside systems. Organizational commitments and technical mechanisms complement each other; one cannot substitute for the other.

## 3. Placing vendor access in the PAM model

To govern a single access session, answer at least six questions:

| Question | Information to define | Signs of missing control |
|---|---|---|
| Who is accessing? | Specific individual, vendor org, internal sponsor | A shared account; cannot trace to individuals |
| Doing what? | Permitted maintenance actions or procedures | "Full rights to handle any issue" |
| On which resources? | Specific systems, environments, tenants, or host groups | Entire network, all environments, all accounts |
| For how long? | Approved window, expiration time, idle timeout | No expiration or relying solely on manual reminders |
| Via what path? | Controlled channel, identity, and access conditions | Able to bypass PAM using shared credentials |
| Leaving what evidence? | Request, authorization decision, session, and changes | Only a "support completed" line in a ticket |

Beyond these six questions, understand the data those rights can reach. Even a "read-only" action carries major risk if it permits copying sensitive data externally.

### Effective permissions are what must be evaluated

Effective permissions are what a vendor can actually do after combining all related roles, groups, accounts, credentials, and access paths. They can be broader than the role listed in the request.

For example, a support role permitting only config reads might read a secret holding administrative privileges. In that case, actual capability does not stop at reading configs. Similarly, the ability to edit a program run by a privileged account can indirectly yield execution under that privilege.

Therefore, evaluate both **directly granted rights** and **privilege expansion capabilities through modifiable resources**. Naming a role `VendorReadOnly` does not prove it is low-privilege.

## 4. Which gaps introduce risk?

### 4.1. Blast radius larger than contractual scope

A vendor hired to maintain application A uses the same admin path as applications B and C. One mistaken action, misconfiguration, or identity incident can impact unrelated systems outside the assignment.

Impact scope—often called blast radius—depends on reachable resources, action types, and lateral movement possibilities from the initial resource. Network address limits do not automatically restrict permissions inside an accessed server or application.

### 4.2. Inability to attribute actions to individuals

If multiple engineers know the same password, target account logs reveal only a technical identity. When investigating, the organization struggles to determine who acted, who approved, and whether the credential was used outside valid sessions.

PAM can map personal users onto brokered target accounts. That only has value if direct channels are controlled and each usage ties to an authenticated identity. A shared password usable from anywhere still breaks the accountability chain.

### 4.3. Access persisting after the need ends

Forms of persistence may include:

- Unremoved privileged group memberships.
- SSH public keys remaining on servers.
- Long-lived tokens, API keys, or service credentials.
- Open sessions, persistent connections, or scheduled jobs.
- Secondary accounts, integrations, or delegations created by the vendor during maintenance.

Locking an account at one layer does not prove these capabilities vanished. Understand provisioning and revocation mechanics for every privilege type used.

### 4.4. Admin rights enabling undermining of the controls themselves

A vendor who both operates a system and holds permissions to delete logs, edit access policies, and manage accounts can tamper with evidence and guardrails. Even without malice, maintenance operations can wipe logs or disable alerts.

Segregating application admin rights, PAM platform admin rights, and evidence management reduces reliance on a single person or account.

## 5. An illustrative scenario

Suppose enterprise An Phu hires a vendor to maintain the `order-worker` order processor in production. The work comprises reading logs stripped of sensitive data, checking service health, and restarting the service after updating an approved parameter.

The initial design gives the vendor a shared server admin account, VPN access into the production network, and a non-expiring password. Vendor engineers can log in anytime, read other applications' directories, and alter OS configurations.

Actual permissions exceed the job along multiple dimensions:

| Control dimension | Initial design | Task-based design |
|---|---|---|
| Identity | One account for entire vendor | Individual engineers with internal sponsor |
| Resources | All hosts inside open VPN zone | Selected `order-worker` instances |
| Actions | General admin shell | Reading approved logs, health checks, controlled restarts |
| Timing | Anytime | Approved maintenance window, auto-expiring |
| Credentials | Shared password | Brokered access or short-lived credentials per platform capability |
| Evidence | Fragmented login logs | Correlatable tickets, identities, sessions, operations, outcomes |

If OS modifications arise later, the organization submits a separate elevation request with fitting scope and duration. Never implicitly turn daily support roles into long-term platform admin privileges.

Resource names, roles, and durations here are illustrative examples. Real implementations must rest on actual system authorization capabilities, session behaviors, and revocation mechanics.

## 6. Redesigning with least privilege, JIT, and JEA

### 6.1. Least privilege: define minimum permissions per task

Least privilege means granting only rights needed to complete the task. Start from a list of operations rather than a pre-existing admin role.

For the `order-worker` example, decompose into:

1. View status of that specific service.
2. Read a designated log set with sensitive content controlled.
3. Apply approved configuration changes via the deployment process.
4. Restart that specific service within the maintenance window.
5. Check health and hand over results.

Then map each operation against authorization capabilities. If one operation is only possible using higher privileges, document the reason, time limit, and compensating controls for that specific step.

Do not claim least privilege merely because you picked the smallest role in a catalog. If the smallest role remains too broad, consider splitting tasks, building brokered workflows, or having internal staff perform the privileged step.

### 6.2. JIT: activate only when a valid need exists

Just-in-Time access—JIT—restricts how long privileges exist. An engineer holding a valid identity does not mean always holding production access. Privileges activate upon a policy-compliant request, approved if required, and expire via defined mechanisms.

Distinguish:

- **Authorization window:** how long actions can be initiated or credentials fetched.
- **Session lifetime:** how long an active connection remains usable.
- **Credential/token lifetime:** how long access proof stays accepted by target systems.

These three lifetimes can differ. When an authorization window ends, existing sessions might continue working or issued tokens remain valid depending on enforcement mechanics. JIT designs must address and test all three.

### 6.3. JEA: restrict capabilities while privileges are active

Just Enough Administration—JEA—aims to expose only necessary administrative actions rather than a general-purpose admin environment. Depending on the system, this uses application roles, constrained admin endpoints, or brokered workflows.

For example, the vendor invokes "restart `order-worker`" through an authenticated admin channel rather than receiving a full shell. That channel must pin resources and operations, validate inputs, and expose no arbitrary command execution.

An allowlist of commands does not guarantee containment if those commands can spawn other programs, write privileged files, or accept overly broad arguments. Scope must be assessed across the actual capabilities of the whole workflow.

JIT and JEA address two different dimensions: JIT shrinks privilege duration, while JEA shrinks what can be done during that duration. Reducing only one dimension can leave substantial risk in the other.

## 7. Control layers that must work together

### 7.1. Personal identities and partner lifecycle

Each engineer needs an accountable identity tied to a vendor org, internal sponsor, and review or end date. Multi-factor authentication (MFA) increases login assurance but does not replace permission limits.

If integrating federated identities with a vendor, the internal org must still govern who enters which systems. Never auto-grant production rights to every member of a vendor-side group without explicit owners and acceptance criteria.

For subcontractors, know the actual individuals performing work and apply proper onboarding. Never reuse an initial engineer's account to pass access along to someone else.

### 7.2. Environment and resource segregation

Access to test environments must not imply production access. Maintaining one tenant or application must not imply access to others.

Network paths should restrict to required entry points. However, network segmentation and target-system authorization must coexist: a connection arriving over the right network can still perform over-privileged actions if the target account holds broad privileges.

### 7.3. Vaults and credentials

Vaults manage, distribute, and rotate credentials, yet do not make an account lower-privilege on their own. A global admin account inside a vault remains a global admin account when used.

Prefer avoiding disclosing credentials to users if infrastructure supports access brokering. When credentials must be issued, specify usage scope, lifetime, copyability, and post-task invalidation.

Rotation must account for service accounts and legitimate dependencies. Unplanned password changes can cause outages; skipping rotation out of fear leaves vendor credentials active forever. Separate human and service identities, inventory dependencies, and choose fitting revocation workflows.

### 7.4. Session management and evidence

Each session should link to an individual, approved request, resource, and valid timeframe. Depending on access type, evidence can include command logs, admin events, app logs, session recordings, or deployment outcomes.

Not every channel is fully captured in a screen recording. APIs, automated operations, file transfers, and background sessions must be covered by suitable event sources.

Capture needs notification policies, scope, retention, and viewing permissions aligned with organizational rules. Avoid logging unnecessary secrets or sensitive data; recording viewers should not automatically hold unrestricted export rights.

### 7.5. Data controls

If a vendor only needs error codes and service health, do not grant access to read all customer data. Filtered logs, sample data, or bounded diagnostic outputs can serve when they meet job goals.

Blocking file downloads in one portal feature does not prove data cannot be copied via another channel. Inspect actual read rights, transfer channels, tools, and network paths available inside the session.

## 8. A verifiable access contract

Before granting rights, express the request as concrete data. The template below is purely an **illustrative model**, not configuration directly loadable into a PAM product.

```yaml
requestId: MAINT-DEMO-104
vendorOrganization: ExampleSupport
namedEngineer: engineer-017
internalSponsor: owner-order-platform
purpose: "Diagnose and restart order-worker per approved change"
environment: production
targets:
  - order-worker-prod-a
  - order-worker-prod-b
allowedOperations:
  - view_service_health
  - read_approved_diagnostic_logs
  - restart_order_worker
accessWindow:
  maxDurationMinutes: 60
  expiresAutomatically: true
authentication:
  individualIdentity: true
  mfaRequired: true
approval:
  approverRole: production-service-owner
  selfApprovalAllowed: false
session:
  controlledEntryPointRequired: true
  evidenceRequired: true
  terminateAtExpiry: true
completion:
  revokeEntitlement: true
  verifyTargetAccessDenied: true
  reviewCredentialsIssuedDuringSession: true
```

Key takeaways from the template:

- `namedEngineer` assigns accountability to an individual; the vendor organization cannot substitute for that identity.
- `targets` and `allowedOperations` make resource and action limits explicit.
- The 60-minute duration is an example assumption, not a mandatory standard for every task.
- `selfApprovalAllowed: false` represents separation between requester and approver in this workflow.
- `terminateAtExpiry` is a desired behavior that must be verified via actual mechanisms. A flag in a request does not make a session terminate by itself.
- Checking issued credentials surfaces remaining access paths outside the revoked grant.

Beyond the template, deployed systems must have deterministic start/end times, failure-handling rules, and accountable owners. If a condition cannot be met, resolve that discrepancy before considering the request fully protected.

## 9. Operational workflow for a vendor support engagement

### Step 1 — Intake requests by task

Record executor, purpose, resources, environment, planned actions, time window, and sponsor. "Open access like last time" is insufficient to scope the current engagement.

If the vendor needs changes outside the current task scope, log a traceable change or elevation request. Never silently expand scope just because a session is already open.

### Step 2 — Check required rights and dependencies

Determine minimal rights matching each operation. Check related resources such as secrets, config directories, privileged groups, or deployment mechanisms that might expand effective privileges.

If work can finish via diagnostic reports or having internal staff run the final step, consider that option. Choices should balance task completion with actual control strength.

### Step 3 — Approve with enough context to decide

Approvers need visibility into scope and impact, not just an "Approve" button. Service owners can approve maintenance needs; touching platform or out-of-service data may require corresponding owners.

Do not design a rubber-stamp approval chain where every request passes with the same broad rights. Counting approvers does not replace information quality and technical guardrails.

### Step 4 — Activate and verify access

Grant rights via managed mechanisms, verifying identity and access conditions. Test that the vendor reaches the right target, executes needed actions, and lacks out-of-scope permissions using chosen checks.

Clarify how sessions end if work overruns the maintenance window. Do not let expiration leave a half-deployed state with nobody to take over, yet never auto-extend indefinitely.

### Step 5 — Execute and monitor

Monitor events matching risk level: off-target logins, elevation attempts, new identity creation, reading out-of-scope secrets, disabling logging, or activity outside the time window.

Log enough to correlate operations with approved changes. If out-of-scope behavior appears, an authorized party must pause the session and verify the situation per organizational procedures.

### Step 6 — Revoke across granted layers

When work finishes, revoke active entitlements, terminate sessions as required, and handle issued credentials. Depending on the system, this may require invalidating tokens, removing keys, or rotating disclosed credentials.

Reconcile identity changes made during the session, such as new accounts or delegations. Do not handle only the initial account while missing newly created access capabilities.

### Step 7 — Verify from target systems

Run controlled checks confirming access is denied. Read revocation evidence from identity, PAM, and target layers; inspect active sessions and relevant credential types.

If sync delays or caching exist, know when privileges truly stop taking effect. During that interval, status must not read "fully revoked" without matching evidence.

### Step 8 — Close the task and retain evidence

Link request, approval decision, granted rights, session, changes, health checks, and revocation verification. The service owner confirms job outcomes; the access owner confirms the privilege lifecycle closed within scope.

Closing a support ticket and ending all valid vendor privileges are two separate actions. A vendor under an active contract can retain a partner identity while task-specific production privileges must expire.

## 10. Verifying boundaries with concrete tests

Verification should occur in authorized environments and windows. The aim is confirming guardrails, not expanding access to probe out of bounds.

| Test | Expected outcome | Evidence to retain |
|---|---|---|
| Approved engineer reads diagnostic logs of the right service | Allow | Identity, resource, decision, and access events |
| Same engineer accesses resource omitted from request | Deny | Denial event and matching policy |
| Requests an unapproved admin action | Deny or route to elevation workflow | Decision and supplementary request if any |
| Starts a new session past expiration | Deny | Expiry timestamp and login check |
| Holds session past expiration | Behavior matches chosen policy with clear limit | Termination event or session-timeout proof |
| Reuses issued credential post-revocation | Denied after defined revocation milestone | Verification result on target system |
| Un-onboarded engineer attempts to use vendor org rights | Deny | Approved personnel list and denial event |
| Takes direct path bypassing managed entry point | Blocked per design | Access path check and related events |

A passing test proves only the tested condition at that time. Choose tests representative of real privilege types, protocols, systems, and paths. After major role or integration changes, re-verify relevant assumptions.

For revocation, pay close attention to differences between access tokens, refresh/token-request rights, and application sessions. Disabling one mechanism does not necessarily disable the rest immediately.

## 11. Monitoring and investigative evidence

### 11.1. Correlating events across an access engagement

A useful evidence chain may comprise:

```text
Maintenance request
    → authenticated engineer identity
    → approval decision
    → activated entitlement
    → session on exact resource
    → related operations and changes
    → session closure / privilege revocation
    → target system verification denying access
```

Each log source may use a different format. Retain sufficient identifiers to correlate alongside consistently managed timestamps. Without mapping target accounts to personal users, lengthy logs still fail to answer with certainty who acted.

### 11.2. Consolidated event example

The example below illustrates dummy data, not a specific tool's schema:

```json
{
  "eventType": "vendor_access_closed",
  "requestId": "MAINT-DEMO-104",
  "engineerId": "engineer-017",
  "vendorOrganization": "ExampleSupport",
  "sessionId": "session-demo-830",
  "target": "order-worker-prod-a",
  "entitlementRevoked": true,
  "sessionTerminationConfirmed": true,
  "targetReentryTest": "DENIED",
  "evidenceReference": "evidence-demo-104"
}
```

Confirmation fields must stem from actual checks and events. A system logging `entitlementRevoked: true` does not replace verifying at the target resource. Never put passwords, tokens, or customer data into illustrative events or operational logs.

### 11.3. Signals worth investigating

- A vendor identity logs into resources unrelated to the request.
- Operations occur after privileges or sessions should have ended.
- Vendor creates unapproved accounts, keys, or delegations.
- Privileges renew repeatedly until effectively permanent.
- No PAM session exists while target systems log logins from vendor accounts.
- Admin logging disconnects during privileged activity.

Every signal needs an assigned recipient and follow-up action. Alerts stored without someone acting on them do not deliver complete control.

## 12. Responding when a vendor is found holding overly broad access

Do not merely delete a group and consider the job finished. First determine which rights exist, who uses them, and whether revoking affects running systems.

A practical sequence:

1. Identify internal owners and affected system scope.
2. Inventory identities, groups, target accounts, keys, tokens, delegations, and sessions used by the vendor.
3. Distinguish human support privileges from service identities used by applications.
4. Compare current needs against effective rights; identify excess privileges and bypass paths.
5. Choose actionable steps to trim rights, transition operations, and replace credentials.
6. Revoke or narrow, then re-test legitimate operations and access attempts that must be blocked.
7. Retain outcome evidence, assign owners for unresolved items, and set clear deadlines.

If signs of unauthorized usage appear, invoke the organization's incident response process. Coordinate blocking access, preserving evidence, and maintaining service continuity based on risk; do not wait for a periodic review cycle.

For legacy systems lacking granular authorization, compensating controls like target limits, short windows, supervised sessions, or having internal staff execute privileged steps may be needed. Document residual broad rights and improvement plans. Never claim compensating controls equal native target-level authorization boundaries.

## 13. Exceptions and emergency support

Some tasks require very high privileges, such as recovering a broken component or updating platforms lacking narrow roles. High privilege does not mean it must become unlimited privilege.

A sound exception should specify:

- Why standard roles cannot satisfy the task.
- Resources and action types requiring expansion.
- Decision-maker, accountable owner, and monitoring responder.
- Duration and conditions for termination or renewal.
- How sessions, credentials, and evidence are controlled.
- Plan if work finishes late when access expires.
- How access closure is verified and reviewed post-task.

Break-glass is an emergency mechanism prepared for exceptional outages. It must not become a vendor's everyday support account. If normal authentication or approval fails, emergency paths still require owners, evidence, and post-use control restoration.

When renewal is needed, fresh decisions must rest on remaining work. Automatic renewals lacking overall caps can recreate standing privileges labeled "temporary."

## 14. Fixes that change only appearances

| Practice | Remaining gap | Remediation direction |
|---|---|---|
| Enable MFA on broad admin account | Login is stronger yet rights remain too huge | Bound resources and actions, paired with time limits |
| Put admin password in vault | Target account still holds broad rights; direct paths may remain | Control brokering, target rights, and access paths |
| Video-record every session | Evidence exists yet wrong actions can still occur | Combine privilege limits with response controls |
| Open VPN only during business hours | VPN does not define allowed operations; other sessions may persist | Target authorization and enforce actual time limits |
| Create one dedicated account per vendor | Still cannot distinguish engineers if shared | Personal identities mapped to target accounts |
| Remove rights on partner portal | Tokens, keys, sessions, or secondary accounts may persist | Revoke across granted layers and verify on targets |
| Require multi-tier approvals | All tiers still approve the exact same overly broad role | Provide specific scopes and least-privilege options |
| Auto-regrant rights after every expiration | Privileges persist nearly continuously | Assess per-engagement need, govern renewals, track total duration |

Measures like MFA, vaults, and session recording remain useful. The mistake is treating one measure in isolation as sufficient proof for the entire access lifecycle.

## 15. Measuring effectiveness without deceiving yourself

Several metrics can track improvement:

- Percentage of vendor identities with valid sponsors and review or expiration dates.
- Percentage of production access engagements tied to requests and individual identities.
- Number of standing vendor rights, broken down by privilege tier and environment.
- Percentage of requests completed without general-purpose admin rights.
- Time from revocation request to effective access blockage on targets.
- Number of expirations leaving usable sessions or credentials behind.
- Number of overdue exceptions, repeatedly renewed rights, and uncontrolled access paths.

Each metric requires clear denominators, scope, and data sources. "100% of vendors go through PAM" may only hold true for one measured protocol while APIs or SSH keys remain outside inventory.

Request turnaround time should also be tracked to keep support workflows usable. If operators must work around controls to get work done, improve workflows, authorization granularity, or tooling. Do not make cutting turnaround time by granting permanent broad rights your sole success metric.

## 16. Self-check exercise

### Scenario

A vendor needs to investigate a queue error on two production servers for two hours. Currently, they share one account with admin privileges across all ten servers. This account is also used by a log-collection job. PAM records sessions, yet the vendor still knows the password for direct logins.

Answer:

1. Which dimensions exceed the assignment scope?
2. Why isn't merely changing the password enough to close the request?
3. How should identities and privileges be separated?
4. What evidence proves the work finished and access ended?
5. If the platform lacks narrow operational roles, how should the gap be documented and handled?

### Analysis hints

Resource scope is two hosts while current rights cover ten; general admin privileges likely exceed diagnostic needs; shared accounts destroy individual accountability; known passwords open PAM bypass paths. Without time limits and revocation checks, rights persist past two hours.

The log-collection job is a dependency needing inventory. Abruptly changing the password could break the job, yet that dependency is no excuse to keep sharing identities between humans and services. Separate the job onto a dedicated service identity with fitting rights, while engineers use individual identities and task-scoped rights.

Remediation should restrict to the exact two hosts, grant needed diagnostic rights inside the approved window, control direct paths, and plan for emergent actions. If high privileges are unavoidable, log concrete exceptions with compensating controls and deadlines.

Evidence must link actor, request, approval, session, diagnostic results, and changes. At closure, confirm activated rights were revoked, sessions handled per policy, related credentials invalidated or replaced where needed, and target access denied past the defined revocation point.

## 17. Key takeaways

Vendors need sufficient privileges to do their jobs, yet those privileges must translate into enforceable and verifiable limits. Evaluating across individuals, resources, actions, timing, access paths, and data reveals gaps hidden behind a "support account" label.

Least privilege limits rights, JIT limits duration, and JEA limits task-specific administration. Vaults, MFA, network segmentation, and session management support this design when paired with target-resource authorization.

The access lifecycle closes only when evidence proves granted capabilities genuinely terminated within the defined scope. A closed ticket, locked portal account, or stored session recording alone cannot prove that.
