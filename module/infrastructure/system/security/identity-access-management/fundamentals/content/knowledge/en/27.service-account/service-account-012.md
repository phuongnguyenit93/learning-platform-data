# Break-Glass Service Accounts

## 1. An Emergency Identity to Restore a Specific Capability

A **break-glass service account** is a service account prepared for emergency recovery operations when normal operational access paths can no longer respond. A recovery tool or task can use this identity to perform a pre-defined scope of actions under the control of the party accountable for incident response.

For example, the normal deployment system relies on an identity federation service that is currently down. The operations team needs to run a recovery tool to restore an access configuration to a verified version. If the target platform supports an appropriate independent emergency authentication path, the tool can use a service account prepared specifically for that task.

The goal is restoring service or legitimate administrative paths in an anticipated scenario. This account must never become a fallback credential embedded into every application to be used whenever authentication errors occur.

The name "break-glass" provides no inherent security properties. The account is only valuable when backed by clear design for permissions, credentials, activation conditions, accountable parties, auditing, and post-incident termination of access.

## 2. Distinguishing Three Access Types

| Access type | Acting entity | Purpose | Expected usage |
|---|---|---|---|
| Routine operational service account | Regular application, job, or pipeline | Daily business processing and operations | Issued credentials via standard path, permissions bounded by function |
| Human emergency account | Designated operator | Emergency login or administration | Follows human authentication, activation, and attribution workflow |
| Break-glass service account | Recovery tool or task | Execute machine operations in a defined emergency scenario | Activated under control, with owner and evidence of activator |

A human user account named `emergency-admin` does not become a service account. Conversely, a human running a tool with a service identity does not erase that person's accountability: the system must record both **who authorized or launched it** and **which principal executed the action**.

If a tool simply needs an emergency human user to log in and perform administrative actions directly, creating an additional service account is unnecessary. Select identity type based on the actual acting entity and access mechanism, rather than adding accounts just to have a backup path.

## 3. When Is Break-Glass Actually Needed?

Activation criteria must be described in terms of specific scenarios and impacts, not simply "an error occurred." Examples include:

- Normal identity federation or credential-issuance paths are down, yet the target resource still supports a prepared recovery path.
- A policy change locks out the primary operational tool; a recovery action limited to that exact policy or resource is required.
- An incident affects the secret management channel, preventing recovery tasks from fetching credentials normally.
- A critical component must be isolated or recovered while the primary automation path is suspected of compromise.

These scenarios are candidates only. A component failing does not prove break-glass will fix that failure or that activation is authorized.

| Scenario | Assessment |
|---|---|
| An application lacks a new permission | Typically needs standard permission-change process; not an emergency by default |
| Job credentials expired due to missed rotation | Prioritize recovery through standard credential-management path if still working |
| Primary token-issuance path is disrupted, impacting service recovery | Evaluate the prepared independent recovery path and activation criteria |
| A network error makes an API unreachable | Emergency credentials will not fix network connectivity; pinpoint the exact failure layer |
| A routine account is denied for exceeding data scope | Never use break-glass to bypass valid authorization decisions |

Break-glass must not be used to skip planned changes, avoid fixing misconfigurations, or keep applications running with overly broad permissions.

## 4. Designing from Failure Scenarios, Not from an Admin Role

A common design mistake is pre-creating a full-admin account and calling it the emergency plan. That fails to answer the most important questions: will the account still work when the normal path breaks, and what does it actually need to do?

Start with three questions:

1. Which component or trust path might become unavailable?
2. What minimal operation restores the normal path or reduces incident impact?
3. Which dependencies must remain operational to carry out that operation?

For example, if the anticipated scenario is federation outage, a service account that still relies on that same federation to obtain tokens provides no independent recovery path. Similarly, storing emergency credentials inside the exact secret store needing recovery can create a circular dependency.

| Dependency | Design question |
|---|---|
| Activator authentication | If the primary IdP fails, how do accountable operators prove authority? |
| Credential storage | Can credentials be retrieved when the primary secret store is down? |
| Decryption keys | If stored credentials are encrypted, do decryption keys depend on the failing system? |
| Service account authenticator | Does the target resource still accept that emergency mechanism? |
| Connectivity and tooling | Are trusted network paths, DNS, certificates, and tools available to reach it? |
| Logging and approval | If the primary ticketing or audit system is down, how is interim evidence preserved? |

Independence must tie to specific failure scenarios; it does not mean building an infrastructure completely isolated from every system. Nor can one recovery path solve every outage: if both the target resource and its emergency authentication mechanism are down, other recovery approaches are required.

Only use recovery mechanisms genuinely supported by the platform and controlled by the organization. Never treat disabling authentication, skipping TLS checks, or trusting a caller-supplied header as a valid break-glass mechanism.

## 5. Least Privilege in Emergencies

Least privilege still applies. The difference is that permissions are derived from the **recovery mission**, not from the application's daily business needs.

A tool that only needs to roll back one policy to a verified version may not need to read all customer data or create additional administrators. Where the platform permits, constrain the principal to required recovery resources and operations.

Routine applications should never hold permission to self-activate emergency identities or read their credentials. If an application vulnerability lets an attacker immediately fetch stronger credentials, the boundary between runtime permissions and recovery permissions effectively disappears.

Two models should be weighed according to system mechanics:

- **Principal with pre-granted recovery permissions:** reduces reliance on granting permissions during an incident, yet requires strict protection of credential retrieval and usage.
- **Principal granted permissions or credentials only upon activation:** reduces the window during which privileges can be used, yet the activation mechanism must remain functional during anticipated failures.

Do not assume a just-in-time solution suffices if it relies on the exact IAM service that is currently unavailable. Conversely, pre-staging an account does not justify unbounded permissions or easily accessible credentials.

If a system only offers a recovery path with very broad permissions, understand that blast radius and strengthen controls elsewhere: who can activate, where tools run, usage window, prepared actions, and monitoring. Never describe a principal as "least privilege" when the platform cannot actually enforce the desired limits.

## 6. Protecting Credentials and Activation Authority

Emergency credentials must be sufficiently available for the designed scenario while remaining hard to access outside procedure. Options may include an appropriate independent store, controlled encrypted copies, or hardware mechanisms. Selection depends on platform capabilities and dependencies to avoid.

An encrypted copy is only safe and usable with proper key management. Placing credentials and decryption keys in the same location may fail to provide intended protection; placing keys in a system unreachable during an incident breaks recoverability.

Minimum controls to clarify:

- Who can request, authorize, and execute activation.
- Who can retrieve or use the credentials, and via which tools.
- Whether credentials are exposed to operators or injected directly into the execution environment.
- Which conditions cause a request to be denied and how to proceed when the primary approval channel is down.
- Which events must trigger alerts and who receives them.
- When credentials expire, are revoked, or must be rotated after use.

Two-person control may be applied for sensitive actions if the workflow still meets the defined emergency scenario. Do not require an approval step where everyone or every system performing it is unreachable during the anticipated outage. All alternate mechanisms must be pre-defined with clear accountability and evidence.

Break-glass does not automatically mean dropping MFA for humans. If a standard authentication method depends on a failing component, design an appropriate emergency authentication method for activators. Machine recovery paths and human authority verification are related parts that do not replace each other.

## 7. From Standby State to End of Use

```mermaid
flowchart LR
    A[Prepared and tested] --> B[Confirm scenario and authority]
    B --> C[Grant bounded usage]
    C --> D[Run recovery operation]
    D --> E[Restore normal operational path]
    E --> F[Revoke access and reconcile audit]
    F --> G[Return to controlled ready state]
```

### 7.1. Pre-incident preparation

Document owner, principal ID, environment, authorized scenarios, permissions, dependencies, test method, and who holds activation authority. Prepare tools or runbooks to avoid inventing high-privilege operations under pressure.

Credentials must not be embedded in runbooks or tool repositories. Documentation specifies retrieval through controlled channels without recording secret values.

### 7.2. Confirming activation

Identify the incident, impact severity, why standard paths cannot respond, and the planned operation. Attach an incident ID or temporary identifier for later reconciliation. Identify the accountable party and authority per prepared procedures.

Set a usage deadline and resource boundaries. If the platform cannot enforce expiration automatically, a corresponding coordination and revocation mechanism is required; a line saying "expires after incident" in a ticket does not invalidate credentials on its own.

### 7.3. Executing in a trusted environment

Run verified tools from a controlled environment. Distribute credentials only to where needed and for the necessary duration. Never place them into routine pipelines suspected of compromise or personal machines outside process compliance.

Record actions, resources, and results without logging tokens, passwords, or private keys. If primary logging is down, use the prepared temporary evidence mechanism, protect integrity, and synchronize once restored.

### 7.4. Restoring normal paths and stopping emergency paths

Verify normal users, workloads, and operational tools regain proper access. Halt emergency execution and prevent temporary jobs or configs from continuing to use that identity.

Revoke temporary credentials, remove activation-time grants, or re-lock usability per design. For long-lived credentials brought into use, execute appropriate rotation or revocation before returning the account to standby.

Assess already-issued tokens and sessions too. Disabling a secret may only block subsequent token requests; it does not guarantee old tokens or open connections stop immediately. Verify how target resources enforce expiration, revocation, and current permissions.

### 7.5. Reconciling and re-establishing recoverability

Reconcile actual actions against authorized scope, confirming no unintended temporary grants or distributed credentials remain. If unplanned changes occurred, address and document them rather than merely closing the ticket once systems work.

After revoking old credentials, verify the emergency plan remains ready for next time: valid standby credentials, accurate owner, and updated tools and documentation. Never restore readiness by re-enabling credentials suspected of exposure.

## 8. Example: Restoring an Access Configuration for a Java System

Suppose an operations team manages the Java service `billing-api`. The normal pipeline acquires tokens via a federation path to deploy configs. A configuration change removes required permissions from the pipeline. The target management API remains operational and supports a prepared independent recovery path.

The team maintains a recovery tool with service account `billing-policy-recovery-prod`. The tool is solely intended to restore a verified access configuration within assigned resource scope. It is not the runtime identity of `billing-api` and is never attached to customer-serving containers.

Preparation info may be described as follows. This is an illustrative model, not a schema for a specific platform:

```yaml
principal: billing-policy-recovery-prod
owner: platform-recovery-team
environment: production
purpose: Restore the approved access configuration
activation:
  incident_reference: required
  accountable_operator: required
  authorized_scope: required
  usage_deadline: required
evidence:
  record_activation: true
  record_actions_and_results: true
  record_credentials: false
closure:
  normal_access_verified: required
  emergency_access_revoked: required
  temporary_changes_reconciled: required
```

The usage sequence is confirming the incident and scope, activating via the prepared channel, running the recovery tool, verifying the normal pipeline works, and revoking emergency access. If the actual platform cannot constrain the principal to the exact desired operation, records must document the effective permission scope and apply corresponding controls.

A flawed design is placing emergency secrets inside `billing-api` configuration and writing a fallback like:

```text
if normal request is denied:
    switch to emergency credential
    resend the same request
```

This fallback turns every authentication or authorization failure into an opportunity to exercise higher privileges. It also brings recovery credentials into the compromised blast radius whenever the application has a vulnerability.

The appropriate design lets the application fail clearly and preserves permission boundaries; incident response processes decide whether to launch a separate recovery task with a controlled identity, environment, and scope. Never turn break-glass into an automatic business-logic branch on every request.

## 9. Auditing Must Connect Machine Actions to Human Accountability

An audit entry saying only "recovery service account updated policy" is usually insufficient. The chain of events from activation to closure must be linked:

| Evidence data | Purpose |
|---|---|
| Incident ID, failure scenario, and scope | Explains why the emergency path was used |
| Activator and authorizer per process | Establishes accountability and authority |
| Principal ID, environment, credential ID if any | Identifies exact identity used without storing secrets |
| Execution ID, verified tool, or artifact | Traces execution run and executed contents |
| Operations, resources, timestamps, outcomes | Reconciles actual permissions against authorized scope |
| Revocation timestamp and verification | Proves emergency privileges are no longer used outside window |

Alerts should cover credential reads or issuance, derived credential minting, principal usage, and account permission edits. Alerting only when a data-write API is called can miss earlier credential extraction or privilege changes.

Do not rely on IP addresses or a self-declared request ID as sole proof of the activator. Cross-check authentication and audit sources with appropriate trust levels. When backfilling evidence after an outage, preserve both original event times and re-ingestion times to avoid giving the impression central systems recorded them in real time.

## 10. Testing Recoverability and Permission Boundaries

An untested account may fail right when needed: expired credentials, altered trust, owner lacking retrieval rights, tools missing dependencies, or network paths existing only on diagrams.

Controlled testing should cover:

- Simulating the exact broken dependency and verifying the emergency path does not need it.
- Verifying designated individuals can retrieve or use credentials per process.
- Testing that required operations succeed and out-of-scope actions are denied where the platform supports such bounds.
- Testing alerts, audits, and evidence paths when central components are unavailable.
- Testing execution termination, revocation of credentials or temporary rights, and handling active sessions.
- Verifying the plan returns to ready state upon test completion.

Prefer testing environments and appropriate non-destructive operations. Verifying a production admin path requires matching scope and planning; never make disruptive changes just to prove credentials hold high power.

Changes to IdPs, secret stores, network policies, owners, or deployment systems can all break emergency plans. Review upon these changes, not solely on fixed schedules.

## 11. Mistakes to Avoid

| Mistake | Problem created | Better handling |
|---|---|---|
| Using emergency principals for daily tasks | Elevated privilege becomes default operational state | Separate routine and recovery paths; review every usage |
| Keeping credentials inside the system needing recovery | Cannot fetch credentials during an outage | Check dependencies and prepare channels aligned with failure mode |
| Letting runtime read emergency credentials | App vulnerabilities escalate into recovery privileges | Separate credential retrieval and execution environments |
| Granting full admin because "it's an emergency" | Increases blast radius and hinders action reconciliation | Define minimal recovery actions and realistic permissions |
| Auto-falling back on denial errors | Bypasses authentication and authorization boundaries | Activate via separate authorized incident process |
| Not logging the activator | Cannot link machine actions to accountability | Record activation chain, execution, and actions |
| Leaving sessions or temp grants after incident | Elevated privileges persist | Set closure criteria based on revocation and verification |
| Revoking and forgetting to re-arm backup plan | Lose recovery capability for next time | Verify ready state with safe credentials |

Break-glass service accounts are part of IAM resilience design. They must address concrete failure scenarios, constrain permissions or enforce suitable compensating controls, enable tracing to accountable humans, and terminate access cleanly after use. An emergency account completes its role only once normal operational paths are restored and temporary privileges are verifiably revoked.
