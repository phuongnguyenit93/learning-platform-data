# Robot Account – Governing Robot Accounts in the IAM Identity Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain **robot accounts** within the **Non-human account** group, distinguishing accounts running **Robotic Process Automation (RPA)** from real human users, service accounts, workload identities, API clients, and privileged accounts.
- Distinguish **attended robots** (human-assisted) and **unattended robots** (running without a human present), understanding who executes, who is accountable, and which permissions must be checked.
- Design **robot identity** registration with owner, sponsor, purpose, process ID, environment, target systems, permissions, credential reference, expiration, and evidence.
- State principles for using **IdP/SSO, MFA, credential vaults, PAM, SCIM, RBAC/ABAC/PBAC** for UI/API-interacting robots without bypassing authentication or violating system terms.
- Design controlled workflows for creating, approving, activating, operating, modifying, rotating, suspending, revoking, and deleting robot accounts.
- Connect **Joiner–Mover–Leaver** changes of owners/operators with the independent lifecycle of robot accounts and residual access risks.
- Organize **auditing, session recording, job/run correlation, per-task permissions, reconciliation, incident response**, and testing to detect orphaned or abused robot accounts.
- Design Java/Spring integration examples and safety principles for background automation systems.

## 1. What Is a Robot Account?

A **robot account** is an **identity or account provisioned for automated software (a robot/bot) to perform defined tasks**, rather than a user operating directly via a personal account.

In enterprises, the term commonly appears in **Robotic Process Automation (RPA)**: a robot opens an application, logs in, reads data, fills forms, checks invoices, exports reports, or executes multi-step workflows. Beyond RPA, bots running automated tasks may use similar accounts, though **not every service principal is a "robot account"**; exact terminology and identity types depend on the platform.

Examples:

- A robot collecting invoices from a supplier portal and entering them into the accounting system.
- A robot checking order status in the ERP system and updating CRM.
- A robot running overnight to aggregate internal reports under approved permissions.
- A robot supporting onboarding tasks: validating requests and calling IAM connectors to provision accounts per workflow.
- A robot reconciling inventory between two legacy systems lacking unified APIs.
- A robot handling tickets by interacting with a UI-based application.

**A robot account is not a "virtual employee that can be granted every human permission."** It is a non-human identity with **its own purpose, owner, permissions, evidence, and lifecycle**.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, robot accounts tie into **Joiner–Mover–Leaver** identity management: humans are verified and held accountable for bots, while bot permissions are governed through **IdP/SSO, SCIM/API, RBAC/ABAC, PAM, auditing, reconciliation**, and mechanisms limiting residual access.

### 1.1. Four Foundational Questions

A robot deployment must answer:

1. **Which robot?** Which stable program identity or account is used for access?
2. **Who is accountable?** Who are the technical owner, business owner, and resource approver?
3. **What may it do?** Exactly which tasks, resources, data scopes, and time windows?
4. **When must it stop?** How is it revoked when the process is canceled, the project ends, the owner leaves, or credentials leak?

Knowing only the account name `rpa-finance-01` without answering these four questions is insufficient governance.

## 2. How Do Robot Accounts Differ from Other Identity Types?

| Identity Type | Subject | Usage Pattern | Key Controls |
| --- | --- | --- | --- |
| **Human account** | Employee/contractor | Human logs in and operates | Identity proofing, SSO/MFA, HRIS JML |
| **RPA robot account** | Bot/process automation | Scripted UI or API | Owner, bot/process ID, credential vault, run audit |
| **Traditional service account** | Service/job/daemon | Background, non-interactive | Scoped permissions, secret/key rotation |
| **OAuth client / workload identity** | Issuer-attested workload | API-to-API | Issuer, audience, scopes, short-lived tokens |
| **Privileged/PAM account** | High privilege on target | Session-based administration | JIT/JEA, approval, recording, revocation |
| **Break-glass account** | Emergency recovery mechanism | Authorized incidents only | Independent custody, alerts, post-review |
| **Shared human account** | Multiple people sharing one username | Interactive, weak attribution | Avoid; do not treat as a governed robot |
| **Device identity** | Managed machine/device | Device authentication | Certificate, posture, inventory, renewal |

An RPA robot may **use a service account to log in**, an API-calling bot may **use a workload identity**, and a robot rarely needing **elevated privileges** may need to go through PAM/JIT. Thus account types can overlap in **execution mechanism**, while remaining distinct in business intent.

### 2.1. "Non-human" Does Not Mean "Needs No Owner"

A robot has no personal HRIS profile like an employee; nevertheless, it must have a **sponsor or accountable team**, someone to approve permissions and someone to act when the bot stops running.

### 2.2. "Bot" Does Not Mean Every AI Agent

Rule-based RPA tasks can be highly deterministic. An agent capable of dynamically choosing actions needs **special guardrails on execution authority, approvals, tool scope, and monitoring**. Despite differing technologies, identity and permissions should never be granted more broadly simply because something "runs automatically."

## 3. Attended Robots vs. Unattended Robots

### 3.1. Attended Robot

**Attended RPA** is triggered or assisted by an active employee—for example, clicking a button in a desktop assistant to auto-fill CRM fields.

Design considerations:

- The robot may execute **within the user session** or receive valid user delegation per platform capabilities.
- Access permissions are generally bounded by the **user's actual permissions** and application policy.
- Audits must distinguish **who launched it** from **the software executing actions automatically**.
- Never let the robot hold higher permissions than the user simply for "running on their behalf."
- Never store employee passwords/refresh tokens in scripts to rerun after hours without an authorized delegation model.
- If the user becomes a Leaver, the bot must not continue using the old user session/cookie/credential.

### 3.2. Unattended Robot

**Unattended RPA** runs on a machine/VM/container or orchestration service on a schedule, queue, or event without a human directly present.

Characteristics:

- Has a **dedicated robot principal** or governed account.
- Has a **bot orchestrator, run ID, queue item, environment**, and permission configuration.
- Accesses targets using credentials/tokens issued via supported mechanisms.
- Requires policy when MFA, SSO, or CAPTCHA demands human interaction.
- Audits must link run ID to robot principal, target transaction, and owner.
- Account must be managed when the bot stops, changes environments, or the process changes owners.

### 3.3. Never Swap Identity Models

An attended robot handling a transaction for a user **must not silently turn into an unattended job** by extracting that person's cookie and running overnight. That is out-of-context session reuse, creating security risk and violating application policy.

### 3.4. Comparison Table

| Criterion | Attended | Unattended |
| --- | --- | --- |
| Initiator | Usually a human | Scheduler, event, queue, or orchestrator |
| Target-calling identity | User context or delegated identity per policy | Dedicated robot/service/workload principal |
| Sign-in mechanism | Uses valid human session when permitted | Non-interactive/bot-capable authentication |
| Run timing | Within a human workflow | Potentially continuous or after hours |
| Attribution | User + robot/process | Robot + run + initiator/owner |
| JML risk | User Mover/Leaver | Owner/custodian Mover/Leaver and robot retirement |
| Recovery | User can inspect directly | Requires alerts, retries, dead-letter, and runbooks |

## 4. Why Not Use Personal Accounts for Background Robots?

A shortcut is building a bot with an employee's account, storing the password in a script, and scheduling it nightly. That design creates multiple problems:

- **Lost accountability:** logs show the employee acting when the robot actually ran.
- **Leaver risk:** employee leaves, account locks, and automation breaks unexpectedly—or old secrets persist.
- **MFA/SSO policy:** scripts may fail human-targeted authentication methods.
- **SoD conflict:** bot performs actions outside the employee's duties.
- **Secret duplication:** passwords/cookies copied into schedulers, logs, and config files.
- **Overbroad permissions:** employee accounts carry many roles unneeded by a single process.
- **Hard rotation:** changing a personal password breaks the robot and incentivizes disabling controls.
- **Unclear ownership:** when the maintainer changes teams, no one knows to hand over the bot.

**The preferred choice** is a dedicated workload or robot identity via a mechanism the target supports. If a legacy application supports only human-style login, the organization must assess it, provision a separately classified bot account where vendor terms allow, apply compensating controls, and plan migration to a safer integration.

## 5. Reference Architecture for Robot Accounts

~~~mermaid
flowchart LR
    BIZ["Business process owner"] --> GOV["IAM/IGA: registration, approval, lifecycle"]
    TECH["Technical owner"] --> GOV
    GOV --> CATALOG["Robot identity inventory"]
    GOV --> IDP["IdP / Target account / OAuth client"]
    GOV --> VAULT["Vault / Secret manager / PAM"]
    CATALOG --> ORCH["RPA orchestrator"]
    VAULT --> ORCH
    ORCH -->|"Job/run context"| EXEC["Robot runtime"]
    IDP -->|"Approved identity / token"| EXEC
    EXEC -->|"UI / API / DB connector"| PEP["Target application / PEP"]
    PEP --> DATA["Business resource"]
    ORCH --> AUD["Audit / Run logs"]
    PEP --> AUD
    AUD --> REC["Reconciliation"]
    CATALOG --> REC
    GOV --> REC
~~~

This diagram is a **logical architecture**, not a requirement that every organization own every product listed. For UI-only targets, robots may use valid browser/desktop sessions; API-enabled targets should prefer **machine-to-machine** mechanisms when business and security requirements are met.

### 5.1. Trust Boundaries

1. **Owner → Governance:** does the requester have authority to create the bot?
2. **Governance → Orchestrator:** which jobs may receive which identities?
3. **Orchestrator → Vault/Issuer:** is the runtime truly the registered robot?
4. **Robot → Target:** does the target authenticate the account/token/cert properly?
5. **Target PEP → Resource:** does the bot match action, data scope, tenant, and time?
6. **Robot/Target → Audit:** are robot principal and run ID linked for traceability?
7. **IAM → Reconciliation:** do desired permissions match observed/effective access?

### 5.2. Relying on IP/Hostname Is Not Enough

A bot running on a network-permitted VM does not mean every process on that VM is authorized to modify ERP data. **Network location is a signal**, not a substitute for principal authentication and target authorization.

## 6. Operational Components of a Robot

| Component | Responsibility | What Must Be Protected |
| --- | --- | --- |
| **Orchestrator** | Scheduling, job dispatch, queues, credential references | Who edits jobs and assigns accounts |
| **Runtime/runner** | Executes scripts/workflows | Host isolation, process privilege, artifact integrity |
| **Robot account** | Principal logging into target | Credentials, scope, expiry |
| **Workload identity issuer** | Attests runtime, issues tokens/certs | Trust policy, audience, keys |
| **Credential vault** | Manages secrets, rotation, and custody | Read/use rights, audit, egress |
| **Target application** | Checks login, business permissions | Roles, SoD, object/tenant policy |
| **Approval/IGA** | Defines purpose, owner, policy | Deny-by-default, reviews |
| **Log/SIEM** | Observes activity, failures, anomalies | Do not store raw secrets or excessive PII |
| **Reconciliation engine** | Compares desired vs. observed rights | Freshness, UNKNOWN states |
| **Incident/on-call** | Handles failures and abuse | Runbooks, escalation, privilege cleanup |

One bot may access multiple applications, yet **it must not share one global credential across all targets**. Scope per application/tenant/environment while maintaining links for aggregate permission analysis.

## 7. Threat Model of Robot Accounts

### 7.1. Specific Risks

| Risk | Scenario | Primary Controls |
| --- | --- | --- |
| **Credential theft** | Password/token embedded in script | Vault, rotation, short-lived credentials |
| **Bot impersonation** | Rogue runtime masquerades as registered robot | Attestation, issuer trust, execution policy |
| **Overprivileged bot** | Bot granted admin for integration convenience | Least privilege, approval, and review |
| **Privilege creep** | New targets added without removing old rights | Change controls, recertification, reconciliation |
| **Orphaned account** | Bot deleted while account remains | Retirement workflow, inventory |
| **Owner Leaver** | Former staff knows secrets/can edit bot | JML, ownership transfer, rekey when needed |
| **Cross-tenant leakage** | Bot reuses credentials across two customers | Tenant-bound identity and authorization |
| **Automation misuse** | Job altered to exfiltrate data | CI/CD integrity, review, and egress controls |
| **Session reuse** | Employee cookie used to run after hours | Dedicated identity, supported auth flow |
| **Replay/duplicate jobs** | Retries create duplicate transactions or double roles | Idempotency, transaction guards |
| **Weak observability** | Logs show only bot account, not job | Run ID, action logs, ticket correlation |
| **Remote desktop capture** | Screenshots contain sensitive data | Data minimization, protected evidence |
| **Runtime compromise** | Attacker abuses bot's existing rights | Isolation, detection, time-bound grants |

### 7.2. Strong Bots Can Still Be Compromised

If an attacker controls **a process holding a valid token**, they can perform actions allowed by that token and policy. Short-lived tokens shrink post-theft abuse windows, yet **do not by themselves block actions inside a compromised runtime**.

### 7.3. UI Automation Risks State Confusion

A UI-reading robot can misidentify button locations, screen contents, or changed pages. If the account holds bulk delete rights, a misclick can cause a data incident. Constrain permissions, validate pre/post conditions, use dry-runs, and require approvals for high-impact actions.

## 8. Inventory – Minimum Robot Account Profile

A robot requires a **stable identifier and governance profile**.

| Attribute | Example | Meaning |
| --- | --- | --- |
| **robotId** | `robot-invoice-import-prod` | Logical automation ID |
| **accountId** | `rpa-invoice-prod` | Principal or target account |
| **principalType** | `ROBOT_RPA` | Distinguishes human/service |
| **executionMode** | `UNATTENDED` | Operating mode |
| **businessProcessId** | `invoice-reconciliation` | Business purpose |
| **businessOwner** | `finance-operations` | Process accountability |
| **technicalOwner** | `platform-automation` | Runtime accountability |
| **resourceOwner** | `erp-finance-team` | Approves target permissions |
| **targetSystems** | `ERP`, `Invoice Portal` | Target systems |
| **environment/tenant** | `production/tenant-a` | Scope boundaries |
| **approvedPermissions** | `invoice.read`, `invoice.create` | Minimal entitlements |
| **credentialRef** | `vault://robots/invoice-prod` | Reference, not the secret |
| **issuer/clientRef** | `workload-invoice-prod` | Identity source |
| **approvalRefs** | `access-approval-781` | Evidence of grant |
| **schedule/trigger** | `daily-batch` | Execution conditions |
| **createdAt / reviewDueAt** | Timezone-aware timestamps | Lifecycle, recertification |
| **retirementTrigger** | `project-end` | When revocation must be evaluated |
| **lastRun / lastUsed** | Timestamp and source | Detects unused bots |
| **riskTier / dataClass** | `HIGH`, `CONFIDENTIAL` | Risk-based controls |
| **status** | `ACTIVE` | Current state |
| **policyVersion** | `robot-access/v3` | Applicable rules |

### 8.1. Illustrative JSON Manifest

~~~json
{
  "robotId": "robot-invoice-import-prod",
  "principalType": "ROBOT_RPA",
  "executionMode": "UNATTENDED",
  "businessProcessId": "invoice-reconciliation",
  "businessOwnerTeam": "finance-operations",
  "technicalOwnerTeam": "platform-automation",
  "resourceOwnerTeam": "erp-finance-team",
  "tenantId": "tenant-a",
  "environment": "production",
  "targetSystems": ["erp-finance", "supplier-portal"],
  "approvedEntitlements": [
    {
      "resourceId": "erp-finance",
      "action": "invoice.create",
      "scope": "tenant-a",
      "expiresAt": "2027-03-31T23:59:59Z"
    }
  ],
  "credentialRef": "vault://robots/invoice-prod",
  "approvalRef": "access-approval-781",
  "lifecycleStatus": "ACTIVE",
  "reviewDueAt": "2027-01-15T00:00:00Z"
}
~~~

This is **illustrative data**. No single schema is mandatory across all platforms. **Never store real passwords or tokens** in manifests.

### 8.2. Owner Differs from Login Account

The robot account is a technical principal. The **business owner** confirms need, the **technical owner** manages execution, and the **resource owner** approves target permissions. One person may wear multiple hats in small organizations, yet fields must remain explicit to support handovers and SoD.

## 9. Robot Request and Approval Process

A new robot should go through an **access request and risk review**, not just account creation from a script.

### 9.1. Approval Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor BO as Business owner
    participant IGA as IAM / IGA
    participant SEC as Policy / Security
    participant RO as Resource owner
    participant RPA as Robot orchestrator
    participant IDP as IdP / Target account
    participant AUD as Audit / Reconciliation

    BO->>IGA: Register robot + process + target scope
    IGA->>SEC: Evaluate risk, SoD and lifecycle
    SEC-->>IGA: Eligible / denied / need review
    IGA->>RO: Request exact resource/action/expiry
    RO-->>IGA: Approve or reject
    alt Approved and policy satisfied
        IGA->>IDP: Provision robot account / client trust
        IGA->>RPA: Register scoped identity/credentialRef
        RPA->>AUD: Robot + run configuration evidence
        IDP->>AUD: Observed account / role
        AUD-->>IGA: Match / exception
    else Not approved
        IGA-->>BO: DENY or clarification
    end
~~~

### 9.2. Information Owners Must Approve

- **What** task does the bot perform and **why is automation needed**?
- Which principal will hold permissions, on which systems?
- Read, write, approve, assign roles, export, or delete rights?
- Data scope, tenant, environment, schedule, and duration?
- Does it touch personal data, financial data, or production systems?
- Which actions require **human approval** at execution time?
- Is there **separation of duties** between creating and approving transactions?
- Who is accountable if the robot corrupts data or runs off-schedule?
- Are credentials/runners shared with any other robot?
- When the process ends, who is responsible for deactivating/deprovisioning?

### 9.3. Approval Does Not Auto-Provision Permissions

`APPROVED` is a governance decision; `PROVISIONED` is the connector execution state; `VERIFIED` is reading back target permissions. Never conclude a robot has proper access merely because a ticket reads Done.

## 10. Authenticating Robots Across UI, API, and Legacy Apps

### 10.1. Prefer Supported Integrations

If a target offers a machine-to-machine API meeting business needs, it is usually easier to scope narrowly and monitor than UI simulation. Options include **OAuth 2.0 client credentials, workload identity federation, mTLS, or service principals** depending on the system.

If the target is UI-only:

- Check whether the vendor provides an official **bot/RPA account type** and authentication flow.
- Create a bot identity with dedicated owner, roles, and purpose.
- Protect passwords/secrets in an approved vault or broker.
- Never alter applications, CAPTCHAs, MFA, or SSO to secretly bypass protections.
- Review terms of service, data policies, and automation support.
- Plan to halt the robot if challenges/authentication change.

### 10.2. MFA and Unattended Robots

**MFA designed for interactive humans** may not suit unattended jobs. The solution is neither embedding OTP seeds in scripts nor disabling MFA organization-wide.

Instead:

1. Check if the vendor supports **non-interactive identities** or delegated machine credentials.
2. Design **bot-specific authentication** aligned with policy and commensurate protection.
3. If human-in-the-loop is required, capture and record a real human's decision in the workflow.
4. Enforce IP/device/runtime conditions, credential rotation, least privilege, and risk-based monitoring.
5. If no valid, secure mechanism exists, **do not build a bypass**; request an architectural change or select a supported integration.

### 10.3. Employee Cookies/Sessions Are Not Robot Credentials

Personal SSO cookies or refresh tokens should not be copied onto runners for long-term bot execution. If a task must act for a user, use **delegation/on-behalf-of** with subject auditing per platform capabilities.

### 10.4. Cloud/OIDC and Robots

When robots run on Kubernetes/cloud, use **managed/workload identities** to obtain API tokens rather than storing static credentials. Tokens must bind **issuer, subject, audience, scope, tenant, and trust policy**; a bot account permitted to call an ERP API does not automatically gain cloud admin rights.

## 11. SSO/IdP and Critical Limitations

Some SaaS platforms create a **user account** for bots and sign them in via IdP/SSO. This can cause confusion:

- A "user-shaped" account does not prove a real human owns it directly.
- Never create fake HR records in HRIS to "pass" policies.
- Tag `principalType=ROBOT` or equivalent classification in the registry.
- If a vendor forces bots to be users, ensure appropriate owner/sponsor, licensing, and approvals.
- Never silently relax SSO/MFA policies for all users.
- Bot accounts should not receive human self-service or recovery channels without threat modeling.
- Reconciliation must inspect actual application roles, not only IdP groups.
- Disabling in the IdP does not automatically end all valid SaaS sessions/tokens.

### 11.1. Linked Identifiers

Use stable IDs and link mappings:

~~~text
robotId
  -> IdP/service principal ID
  -> targetAccountId
  -> bot orchestrator identity
  -> credentialRef
  -> business/technical owner
  -> resource approval
  -> runId / audit event
~~~

Never link solely by email or username, as those can change, be reused, or collide across environments.

## 12. Managing Credentials in Vaults or PAM

Robots may require passwords, SSH keys, client certificates, API tokens, or delegated capabilities. Processes must fit the credential type.

### 12.1. Protection Principles

- Never hardcode passwords or API keys in code, config repos, container images, notebooks, schedulers, or logs.
- Use **credential references** to a vault/issuer; never store raw values in the bot registry.
- Only authorized runtimes/runners may **retrieve/use** that credential.
- Separate permissions for **read secret, invoke token issuance, rotate secret, and administer vault**.
- Scope credentials by target, purpose, environment, and tenant.
- Prefer short-lived tokens or certificates where apps support them.
- Configure **rotation/renewal** with proper overlap to prevent downtime.
- Control who can download/export credential copies out of the management system.
- Monitor unused credentials or ownerless bots.

### 12.2. Secret Rotation Does Not Equal Token Revocation

If a password/service secret changes, previously issued session cookies or tokens may stay alive per target mechanics. Inspect **access token lifetime, revocation/introspection, target session invalidation, and trust-policy state**.

### 12.3. One Bot Across Multiple Targets

Separate credentials:

~~~text
Robot Invoice Import
  - supplier-portal-bot-credential
  - erp-invoice-scoped-api-client
  - reporting-readonly-token

Avoid:
  - one-global-admin-password-for-all-targets
~~~

This shrinks blast radius and enables per-target rotation/revocation.

### 12.4. When Credentials Leak

Maintain incident response: block usage where feasible, rotate/rekey, inspect old tokens/sessions, review target audits, reconcile resulting grants, and check for abuse by other runners.

## 13. Authorizing Robots with RBAC/ABAC/PBAC

**RBAC** assigns standard bot roles; **ABAC** additionally checks owner, tenant, environment, time, and data classification; **PBAC** combines conditions into auditable policies.

### 13.1. Illustrative Decision Pattern

~~~text
PERMIT invoice.create WHEN
    caller.principalType == ROBOT
    AND caller.robotId == "robot-invoice-import-prod"
    AND caller.lifecycleStatus == ACTIVE
    AND caller.environment == "production"
    AND caller.hasScope("invoice.create")
    AND caller.tenantId == invoice.tenantId
    AND caller.approval.validFor("erp-finance", "invoice.create", now)
    AND invoice.sourceWasVerified
    AND NOT caller.securityBlocked
ELSE DENY
~~~

This pseudocode is not the syntax of any specific policy engine. Attributes must come from **trusted tokens, workload registries, PIPs, or server-side context**, never trusting bot-supplied bodies/headers.

### 13.2. Task-Specific Roles

| Robot | Needed Permissions | Should Not Have by Default |
| --- | --- | --- |
| Invoice import | Read inputs, create drafts | Approve disbursements or wire transfers |
| Order reconciliation | Read order status, write match results | Change prices, create admin roles |
| Report aggregation | Read-only within approved dataset | Export all PII out of scope |
| Onboarding connector | Create/disable accounts per valid ticket | Self-approve and grant itself superadmin |
| System monitoring | Read metrics and alerts | Edit production configuration |
| Deployment bot | Deploy within approved environment | Write to org-wide production secret store |

### 13.3. Least Privilege Must Guard Indirect Actions

A robot lacking `payment.approve` that can alter source data so the system auto-approves still causes a breach. Analyze **business impact chains** and enforce checks at business PEPs, not just permission names.

## 14. Segregation of Duties and Human-in-the-Loop

**Segregation of Duties (SoD)** is especially important when robots replace multi-step human workflows.

### 14.1. Invoice Example

Workflow steps:

1. Enter invoice.
2. Verify details and match purchase order.
3. Approve payment.
4. Execute payment.

If one robot holds both `invoice.create` and `payment.approve`, a logic bug or compromise can fabricate and self-approve invoices. Sound design:

- The robot can prepare and reconcile data.
- An **authorized human or independent control** approves high-risk decisions.
- The robot completes the action only with an **in-scope approval artifact**, unexpired and unrevoked.
- Execution APIs verify both the **robot actor's** identity and the approval's authority.
- Audits explicitly record **human approver distinct from robot executor**.
- No job may self-sign approvals on behalf of a human.

### 14.2. Sample Approval Artifact

~~~json
{
  "approvalId": "approval-601",
  "approvedByIdentityId": "person-601",
  "robotId": "robot-invoice-import-prod",
  "resourceId": "invoice-2042",
  "approvedAction": "invoice.submit",
  "tenantId": "tenant-a",
  "expiresAt": "2026-12-05T12:00:00Z",
  "status": "APPROVED"
}
~~~

This is illustrative JSON. Servers must verify **authentic approvals from a trusted source, not just JSON generated by the bot**.

### 14.3. When Auto-Approval Is Valid

Some low-risk transactions may auto-approve under owner-preapproved policy. That differs from a robot **fabricating and granting itself an unbounded exception**. SoD depends on risk models; not every automated step requires a human click.

## 15. Provisioning Robot Accounts via IdP, SCIM, and APIs

Robot accounts may be provisioned in IdPs, SaaS apps, ERPs, or custom apps. **SCIM** is an identity management protocol for supporting systems, typically exposing Users/Groups resources; it **does not by default cover every robot principal or workload certificate**.

### 15.1. General Flow

~~~text
Approved robot registration
  -> Create/enable principal in appropriate identity store
  -> Bind target account(s) to robotId
  -> Grant exact role/action/tenant
  -> Configure credential retrieval/trust
  -> Verify observed access
  -> Activate job schedule only after checks
~~~

### 15.2. Limits to Verify

- Does the SaaS support bot-specific accounts or only human users?
- Does the SCIM connector have permission to create/disable bot accounts?
- Could another provisioning engine overwrite status/owner?
- Do deactivated accounts retain refresh tokens/sessions?
- Do IdP-assigned groups truly map to intended ERP permissions?
- Does a target expose internal APIs beyond SCIM for managing service clients?
- Are legacy accounts created manually outside IGA?

**Never declare full provisioning/revocation solely because a connector returned HTTP success.** Read back and reconcile effective access.

## 16. State Machine of a Robot Account

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEWING: Owner + resource + risk review
    REVIEWING --> REJECTED: Policy DENY
    REVIEWING --> APPROVED: Approval valid
    APPROVED --> PROVISIONING: Create principal and target grants
    PROVISIONING --> READY: Readback + credential check PASS
    PROVISIONING --> EXCEPTION: Partial provisioning
    READY --> ACTIVE: Approved schedule/run enabled
    ACTIVE --> SUSPENDED: Security block / incident / maintenance
    SUSPENDED --> ACTIVE: Revalidation + approved resume
    ACTIVE --> CHANGING: New owner/target/scope
    CHANGING --> READY: Reapprove and verify
    ACTIVE --> RETIRING: Process ends / account no longer needed
    SUSPENDED --> RETIRING: Decommission ordered
    RETIRING --> REVOKING: Stop jobs + revoke trusts and roles
    REVOKING --> VERIFIED_REMOVED: Target evidence PASS
    REVOKING --> EXCEPTION: Residual access / unknown
    EXCEPTION --> REVOKING: Remediation
    VERIFIED_REMOVED --> [*]
    REJECTED --> [*]
~~~

This is an illustrative state machine. Platforms may name states differently, yet must separate **stopping jobs, disabling accounts, revoking credentials, removing entitlements, and verifying zero effective access**.

### 16.1. Key Invariants

- Never allow `REQUESTED → ACTIVE` without approval and verification.
- Bots lacking an owner or with a Leaver owner must not auto-renew production rights.
- A `SUSPENDED` robot account must not resume just because the scheduler retries.
- `REVOKE_REQUESTED` does not mean revoked at the target.
- Changing process scope/tenant requires **re-approving** the expansion; do not reuse old approvals.
- Retired bots must not re-provision accounts due to stale queue events.
- Every `EXCEPTION` item needs an owner, risk level, and remediation deadline.
- Never delete audit logs after principal decommissioning.

## 17. Scheduling, Execution Environments, and Operational Controls

A properly authorized bot can still cause incidents when **running in the wrong environment or at the wrong time**.

### 17.1. Constraints to Enforce

- **Environment:** staging, test, and production must not share production credentials.
- **Tenant:** a tenant-a bot must not access tenant-b targets.
- **Schedule:** trigger only per approved schedule/events, especially for sensitive actions.
- **Orchestrator roles:** who can edit job definitions, assign robot accounts, and replay queues?
- **Runner identity:** which runtimes may retrieve the bot's credentials?
- **Artifact version/digest:** which scripts are authorized to execute.
- **Change windows:** do production admin tasks require window approvals?
- **Max duration:** hung robots must not hold privileged sessions indefinitely.
- **Concurrent runs:** cap concurrency to avoid double payments or duplicate accounts.
- **Output paths:** data and report files written only to authorized destinations.

### 17.2. Do Not Rely Only on Scheduler Schedules

If an actor can launch a job manually via API outside hours, UI schedules fail to enforce policy. For high-risk rights, **target PEPs/PAM/authorization services** must enforce appropriate constraints, not just the orchestrator UI.

### 17.3. Shared Runners

Multiple bots sharing a VM/runner may share filesystems, process memory, or credential access if isolation is weak. Separate secret mounts, OS users/containers, egress, and runtime permissions so a low-privilege bot cannot read another bot's secrets.

## 18. Tracing Robot Identity Across Every Run

A robot may execute thousands of actions in one run. If audits record only `rpa_user` logging in at 01:00, tracing which operation belonged to which job becomes very hard.

### 18.1. Attribution Chain

~~~text
Business process / approved request
  -> robotId
  -> orchestrator jobId and runId
  -> artifact version/digest
  -> runtime instance ID
  -> authenticated target account/client ID
  -> action/resource/tenant
  -> target transaction ID/result
  -> human initiator/approver (if any)
  -> security/audit evidence
~~~

### 18.2. Run ID Is Not a Credential

`runId` aids correlation yet **does not prove identity**, because a bot could assert any arbitrary string. Targets must trust authenticated principals, then attach `runId` from protected channels or clearly sourced correlation events.

### 18.3. Tracing in UI Bots

When robots drive GUIs, capture **session events, policy-scoped screenshots, target application audits, and process logs**. Screenshots holding customer data are sensitive; apply data minimization, retention, encryption, and restricted viewing rights.

## 19. Joiner: New Staff Assigned Responsibility for Robots

A **Joiner** is someone new to the organization or project. HRIS/identity proofing verifies their work relationship; however, the bot may already exist.

### 19.1. Granting Robot Administration Rights to a Joiner

1. HRIS confirms identityId, relationshipId, workerType, manager, sponsor, and effective date.
2. IdP provisions personal account, auth method, and work groups per policy.
3. IGA checks **eligibility** for which robots the joiner may manage.
4. Business/technical owners approve scope: view logs, edit workflows, deploy, run jobs, or retrieve credentials.
5. Separate **operator** (run/monitor) from **administrator** (change identity, credentials, roles, approvals).
6. Apply SoD: someone editing a robot may not self-approve every financial change.
7. Grant high-risk roles via **JIT/time-bound** access; audit.
8. Verify the joiner completes required training and runbooks.
9. Reconciliation verifies no production permissions are active before `effectiveAt`.

### 19.2. Joiners Do Not Receive Robot Passwords via Chat

Bot handovers should go through the **orchestrator, vault, IAM, and process documentation**. New hires need not know raw passwords when credential injection/brokering or token issuance is available. Never send secrets over email/chat during onboarding.

### 19.3. Human Joiner Differs from Creating a New Robot

A new employee cannot unilaterally create `robot-admin-01` with production roles simply because they were hired to write automation. **Workload registration and target entitlement grants** remain a separate governance workflow.

## 20. Mover: Changing Robot Owners or Scope

**Mover** events for bot admins or process owners are common entry points for **residual access**.

### 20.1. Example

~~~text
Before Mover:
  Employee A = technical owner of robot-invoice-prod
  A can edit workflows and vault policies
  Robot holds invoice.read + invoice.create

After Mover:
  A transfers to Data Science team
  Technical ownership moves to Employee B
  Invoice business process continues running
~~~

Required updates:

- Revoke A's **robot admin/orchestrator/vault** roles if no longer needed.
- Transfer accountable owner and escalation contacts to B/appropriate team.
- Review credentials A could previously view, download, or mint.
- Evaluate rotation/rekeying if residual secret risk exists; avoid unplanned breaks to the bot.
- Update approval scopes and target permissions if the process also changed.
- Transfer code/deployment/repository edit rights per SoD.
- Confirm the bot account still has valid purpose and ownership.
- Reconcile both **human access** and **robot effective access**.

### 20.2. Do Not Turn Off Needed Bots Automatically

An admin changing roles **does not mean production bots must be disabled**. Bots have their own lifecycles. However, if the business process is no longer needed after Mover, transition the robot to changing/retiring per policy.

### 20.3. Robot Mover Between Systems

If a bot migrates from CRM operations to ERP integration, do not merely add new ERP permissions:

1. Verify business purpose and owner in ERP.
2. Provision identity/roles for the ERP target in the right scope.
3. Enforce separation across dev/prod, tenants, and data.
4. Test behavior, logging, and SoD.
5. Remove old CRM roles once no longer used.
6. Revoke old credentials/sessions and reconcile so two redundant access paths do not remain.

## 21. Leaver: Robot Owner Leaves the Organization

When a robot owner, developer, or operator becomes a **Leaver**, disabling their SSO alone does not complete offboarding.

### 21.1. Remaining Risks

- Former employee may have saved the robot's password/API key.
- Former employee remains custodian of the vault path.
- Git repos or orchestrator retain deploy/job-edit permissions.
- Federation trust still allows pipelines controlled by the former employee.
- Robot account uses the employee's email and points recovery methods to them.
- SIEM alerts or onboarding tickets still route to the Leaver's inbox.
- Robot continues running in production with no one accountable.

### 21.2. Leaver Workflow

~~~mermaid
flowchart TD
    HR["HRIS: Leaver event"] --> IGA["IGA: discover robot roles/custody"]
    IGA --> HUMAN["Revoke human orchestration/vault/admin grants"]
    IGA --> OWN["Transfer robot ownership and contacts"]
    IGA --> CRED["Assess known/copied credentials"]
    CRED --> ROT["Rotate/rekey/restrict when appropriate"]
    OWN --> CHECK["Validate process still needed"]
    CHECK --> KEEP{"Robot still authorized?"}
    KEEP -->|"Yes"| RUN["Continue under new owner + verify scope"]
    KEEP -->|"No"| RET["Stop scheduler; retire robot identity"]
    HUMAN --> REC["Reconciliation + audit"]
    ROT --> REC
    RUN --> REC
    RET --> REC
~~~

### 21.3. Owner Leaver Does Not Mean Robot Leaver

A service robot may continue operating to fulfill company obligations. **Transfer owner, revoke the departed person, protect credentials, and verify permissions.** Conversely, if the automated process has lost its purpose, retire the bot and clean up all target accounts.

### 21.4. Attended-Run Initiator Has Left

Attended automation relying on a user session must lose access when that user becomes a Leaver per policy. Never let a scheduler reuse old cookies or tokens to run indefinitely under a departed person's identity.

### 21.5. Multiple Work Relationships

If a person ends a contract with legal entity A while holding a valid role in entity B, revoke **precisely the robot permissions tied to A** by relationship ID, tenant, and scope. Never infer solely from matching emails.

## 22. Robot Lifecycle When Processes Change or Retire

Not only humans have JML. Robots need a **Register–Operate–Change–Retire** model.

### 22.1. Milestones

| Event | Action Required | Evidence |
| --- | --- | --- |
| **Robot requested** | Verify purpose, owner, targets, risk | Registration |
| **Robot approved** | Resource owner approves scope and SoD | Decision artifact |
| **Identity provisioned** | Create principal, vault ref, and target accounts | Connector event/readback |
| **Ready for execution** | Test credentials, target authz, and audit | Verification |
| **Job activated** | Enable schedule/queue for approved artifact | Change/run event |
| **Process scope changed** | Review actions, targets, tenants, approvals | Policy version |
| **Owner changed** | Transfer accountability, review secret custody | Owner transfer |
| **Secret rotated** | Swap credentials, verify tokens/sessions | Rotation record |
| **Robot suspended** | Halt jobs/issuance during incident | Suspension event |
| **Robot retired** | Stop orchestrator, disable/revoke accounts | Retirement request |
| **Removal verified** | Read back actual/effective access | Reconciliation |

### 22.2. Retirement Sequence

~~~text
Business confirms robot no longer needed
  -> Disable new job submissions/schedules
  -> Drain or stop in-flight runs safely
  -> Archive required audit/artifact metadata
  -> Revoke API clients/credentials/keys/trust
  -> Disable/delete target accounts/groups/roles
  -> Invalidate sessions/tokens when supported
  -> Remove runner/vault access and egress exceptions
  -> Read back target privilege state
  -> Close only when remaining exceptions tracked
~~~

**Stopping the robot process does not prove accounts were revoked.** A forgotten ERP account can still log in with old credentials even if the orchestrator is stopped.

### 22.3. Caution Before Immediate Deletion

A bot may have unfinished financial tasks, undrained queues, or evidence-retention obligations. Separate **stop execution, revoke security access, retain evidence, and delete artifacts** per policy; never purge logs just to finish account cleanup.

## 23. Privileged Robots and PAM/JIT

Some robots hold permissions to configure production, provision accounts, edit IAM groups, administer databases, or deploy applications. They may require **PAM, JIT/JEA, and privileged controls**.

### 23.1. Elevated Rights Must Have Justification

- An onboarding robot may create scoped user accounts; it should not grant itself global admin.
- A deploy robot may write to a specific namespace; it needs no org-wide cloud edit access.
- A DB maintenance robot may run specific stored procedures; it need not hold standing DBA rights.
- A vault-managing robot should use specific secrets; it need not read all secrets.

### 23.2. Privileged Activation

A policy might require:

~~~text
PERMIT robot.privilegedRun WHEN
    robot.lifecycleStatus == ACTIVE
    AND robot.ownerIsCurrent
    AND run.processId == approvedProcessId
    AND run.artifactDigest in approvedArtifactSet
    AND run.target in approvedTargets
    AND run.window isWithinApprovedWindow
    AND access.approvalValid
    AND privilege.ttl <= allowedMaximum
    AND runtime.attestationVerified
    AND NOT robot.securityBlocked
ELSE DENY
~~~

This is pseudocode. Conditions must be **server-enforced by PEP/PDP** using trusted data; never trust JSON populated by the runner itself.

### 23.3. Session Recording Is Not Authorization

PAM can record a robot's terminal or GUI, yet recording does not block commands on its own. For critical tasks, enforce **command/transaction policies**, least privilege, and outcome verification. If the recorder is unavailable, fail-safe behavior or exceptions must be predefined.

### 23.4. Never Grant Standing Privileges to Fix Bot Errors

When a task fails for a missing role, the fix is not adding `Administrator` to the robot account. Pinpoint the exact action, resource, tenant, environment, policy, and approval; open only the minimum required permission.

## 24. Business Transactions and Data Permissions of Robots

Robots frequently touch sensitive data across multiple steps, requiring governance of **operation content and impact**, not only login details.

### 24.1. Separate Actions

| Action | Example | Condition |
| --- | --- | --- |
| `invoice.read` | Read tenant invoices | Data scope and purpose |
| `invoice.draft.create` | Create draft | Input validation |
| `invoice.submit` | Submit invoice | Potential business approval |
| `payment.approve` | Approve disbursement | SoD/human review or independent policy |
| `customer.export` | Export customer records | Data owner, DLP/privacy controls |
| `user.account.create` | Provision users | Valid IAM workflow/ticket |
| `role.grant` | Assign entitlements | Check recipient, resource, expiry, SoD |
| `data.delete` | Delete objects | High-risk guard, audit, rollback/backup |
| `secret.read` | Retrieve secret | Vault scope and runtime attestation |

### 24.2. Do Not Trust UI Output as Sole Evidence

A robot may see "Success" on screen before a transaction commits or while the backend processes asynchronously. Require **target audits, transaction IDs, or API state readbacks**, especially when altering monetary data or granting roles.

### 24.3. Personal Data and Privacy

In logs/screenshots, avoid storing entire invoices or customer records when only proof of execution is needed. Enforce **minimization, masking, viewing permissions, encryption, retention, and deletion/holds** per policy.

### 24.4. Cross-Entity/Cross-Tenant Data Flows

A robot permitted to read tenant-a is not automatically permitted to write results to tenant-b. Every hop across apps/files/object storage needs its own **scope and approval**; prevent cross-tenant leakage at PEPs and target ACLs.

## 25. Login Sessions, Tokens, Cookies, and Lifetimes

Unattended bots may run long or repeatedly. **"Robot ACTIVE"** should not mean unlimited sessions/tokens.

### 25.1. Milestones to Distinguish

- **Robot registered:** present in inventory.
- **Identity enabled:** principal can authenticate.
- **Credential valid:** secret/cert/token currently accepted by issuer.
- **Session active:** target holds an open session.
- **Job active:** orchestrator is currently executing a specific run.
- **Entitlement effective:** target PEP still allows the action.
- **Owner approved:** business purpose and scope remain valid.

A finished job does not mean sessions/cookies were cleared, nor that bot credentials were revoked.

### 25.2. Token Lifetimes and Renewal

- Tokens should carry appropriate **audience/scope/expiry**.
- Runner caches must be controlled, never sharing tokens across tenants or services.
- Refresh/reissue relies on properly issued credentials, never unofficial user cookies.
- When a bot is SUSPENDED or RETIRED, block new token issuance and enforce policy on issued tokens.
- Monitor **concurrent sessions** and session idle timeouts according to risk.
- Upon owner Leaver or security incident, evaluate residual sessions/tokens/alternate keys.

### 25.3. Never Use Anti-Bot Bypass as an Operational Strategy

If a target requires CAPTCHAs, human verification, or MFA challenges with no supported automation flow, **work with the system owner/vendor or change the integration pattern**. Never rely on scripts disabling controls, unauthorized session reuse, or policy circumvention.

## 26. Reliability and Automated Task Failures

Even a well-governed robot account can cause errors if automated workflows **retry without control**.

### 26.1. Failure Categories

| Failure Class | Example | Response |
| --- | --- | --- |
| **Authentication failure** | Token expired, password rotated | Stop, fetch valid credential per policy |
| **Authorization denial** | Bot lacks `invoice.submit` permission | Never self-escalate; open request/review |
| **Target unavailable** | ERP timeout or 5xx | Bounded retries, backoff, monitor |
| **Unknown transaction outcome** | Timeout after sending create invoice | Readback/idempotency instead of blind retry |
| **Unexpected UI state** | Button moved, form changed | Fail-safe, alert, do not click blindly |
| **Data validation failure** | Invoice mismatches PO | Quarantine and human review |
| **Duplicate event** | Queue redelivers old item | Dedupe by business key/version |
| **Policy changed** | Owner revokes entitlement mid-run | Reauthorize at critical actions |
| **Credential compromise** | Secret appears in logs | Incident, containment, and rotation |
| **Runner compromised** | Runtime hijacked | Isolate, stop jobs, revoke permissions |

### 26.2. At-Least-Once Delivery Is Not Exactly-Once Effect

A queue may deliver the same item repeatedly; an HTTP call may succeed while the response drops. Protect with **business idempotency keys, target transaction state, optimistic locking, and pre/post checks**, per application capabilities.

### 26.3. Transaction Keys and Reconciliation

~~~text
jobId = invoice-batch-2026-12-01
runId = run-10042
businessItemId = supplier-81/invoice-2041
idempotencyKey = tenant-a:invoice-2041

Before create:
  Check whether invoice-2041 already exists.

After create:
  Read target transaction ID and status.

On timeout:
  Query by idempotency/business key before retry.
~~~

A new `runId` must never cause the system to **re-enter an already succeeded invoice** or grant two entitlements for one request.

## 27. Audit and Session Evidence for Robot Accounts

### 27.1. Separate Three Event Streams

| Source | Events | Meaning |
| --- | --- | --- |
| **IAM/IGA** | Robot approved, role changed, owner reassigned | Governance evidence |
| **Orchestrator/runtime** | Job scheduled, run started, artifact version, retries | Automation execution evidence |
| **Target system** | Login, action, resource, transaction committed | Actual operation evidence |

**Correlate** all three rather than reading only one orchestrator task log table.

### 27.2. Illustrative Audit Event

~~~json
{
  "eventType": "ROBOT_BUSINESS_ACTION",
  "robotId": "robot-invoice-import-prod",
  "principalId": "rpa-invoice-prod",
  "principalType": "ROBOT_RPA",
  "orchestratorJobId": "invoice-batch-2026-12-01",
  "runId": "run-10042",
  "artifactRevision": "workflow-v17",
  "targetSystemId": "erp-finance",
  "tenantId": "tenant-a",
  "action": "invoice.draft.create",
  "resourceId": "invoice-2041",
  "businessOwnerTeam": "finance-operations",
  "humanApproverRef": "approval-601",
  "credentialRef": "vault://robots/invoice-prod",
  "authorizationResult": "PERMIT",
  "executionResult": "COMMITTED",
  "targetTransactionRef": "txn-8842",
  "occurredAt": "2026-12-01T01:15:00Z",
  "traceId": "trace-10442"
}
~~~

This is an **illustrative schema**. `credentialRef` is solely a secret-free reference. Never log raw passwords, OTPs, session cookies, tokens, or raw customer data.

### 27.3. Decision Does Not Equal Execution

~~~text
Authentication = SUCCESS
Authorization  = PERMIT
UI button click = SENT
Target operation = FAILED
Business transaction = NOT_COMMITTED
~~~

Similarly, `role.revoked` in IGA does not prove old tokens or target accounts have lost permissions.

### 27.4. Tamper Resistance for Evidence

Use append-only/immutable audits, hashes/manifests, separated writer and reviewer permissions, export tracking, encryption, and policy-compliant retention. **Hashes do not prove the bot captured every operation**; completeness requires reconciliation against the target.

### 27.5. Viewing Bot Videos Is Also Sensitive

RPA session recordings may expose accounts, customer data, or admin interfaces. Replay/export permissions must be granted separately, audited, and redacted when shared.

## 28. Reconciliation – Detecting Residual Robot Accounts and Permissions

**Reconciliation** compares **desired state** from the robot registry/approvals with **observed state** in the IdP, orchestrator, vault, SaaS/ERP, cloud IAM, and ultimately **effective access**.

### 28.1. Three-Layer State

~~~text
DESIRED:
  robot-invoice-import-prod ACTIVE.
  Owner = finance-operations.
  Allowed on tenant-a: invoice.read, invoice.draft.create.
  No payment.approve.
  Credential scoped to ERP only.

OBSERVED:
  ERP account enabled.
  ERP roles: invoice.read, invoice.create, payment.approve.
  Old API client still active.
  Orchestrator has an unused legacy job.

EFFECTIVE:
  Can robot still approve payments?
  Can old token call ERP API?
  Can a former owner retrieve credential from vault?
~~~

### 28.2. Drift Categories to Resolve

| Classification | Example | Remediation Direction |
| --- | --- | --- |
| **ORPHAN_ROBOT** | Account exists, no owner/process | Triage and controlled revocation |
| **EXTRA_ENTITLEMENT** | Bot holds `payment.approve` outside approvals | Remove permission and audit |
| **MISSING_ENTITLEMENT** | Bot lacks approved read permission | Verify policy/target before granting |
| **STALE_CREDENTIAL** | Old secret still works after rotation | Revoke/rekey, check tokens |
| **RETIRED_ACCOUNT_ACTIVE** | Bot retired, ERP account still enabled | Disable/revoke and read back |
| **WRONG_ENVIRONMENT** | Dev bot uses prod credential | Block trust, separate environments |
| **CROSS_TENANT_GRANT** | Tenant-a bot holds tenant-b role | Narrow entitlements |
| **OWNER_LEAVER** | Owner/custodian left organization | Hand over, revoke human access |
| **ORCHESTRATOR_BYPASS** | Runner calls target directly outside job policy | Block bypass path, check network/identity |
| **SESSION_RESIDUAL** | Job ended yet target session persists | Terminate per policy |
| **UNKNOWN_ACCESS** | Target API fails to return real rights | Exception; never auto-mark PASS |
| **AUDIT_GAP** | Cannot correlate `runId` with target actions | Add events/correlation |

### 28.3. When Is Bot Retirement Considered VERIFIED?

When evidence proves:

1. No schedules, queued jobs, or new authorized runs remain.
2. Principal/certificate/token issuance is no longer valid for the removed scope.
3. Target accounts are disabled or deleted and roles revoked.
4. Secrets/keys/alternate authentication methods are handled.
5. Valid sessions/tokens are blocked or expired per verified strategy.
6. Local roles, API keys, cloud trusts, DB accounts, and network exceptions are reconciled.
7. Audit/evidence is retained per retention policy.
8. Any UNKNOWN/residual items have an owner and remediation deadline.

**Never delete the robot record from the registry before verification and evidence archival**, or you lose the data needed to track orphaned target accounts.

## 29. Illustrative SQL to Find Extra and Missing Robot Permissions

Assume the governance system maintains snapshot tables:

- `desired_robot_entitlement(robot_id, resource_id, entitlement_id)` holding currently valid approved rights.
- `observed_robot_entitlement(robot_id, resource_id, entitlement_id)` holding actual rights at the target.
- Tables have **harmonized identifiers**, snapshot timestamps, tenants, and states prior to comparison.

### 29.1. Finding EXTRA Permissions

~~~sql
SELECT
    o.robot_id,
    o.resource_id,
    o.entitlement_id
FROM observed_robot_entitlement AS o
LEFT JOIN desired_robot_entitlement AS d
    ON d.robot_id = o.robot_id
   AND d.resource_id = o.resource_id
   AND d.entitlement_id = o.entitlement_id
WHERE d.robot_id IS NULL;
~~~

### 29.2. Finding MISSING Permissions

~~~sql
SELECT
    d.robot_id,
    d.resource_id,
    d.entitlement_id
FROM desired_robot_entitlement AS d
LEFT JOIN observed_robot_entitlement AS o
    ON o.robot_id = d.robot_id
   AND o.resource_id = d.resource_id
   AND o.entitlement_id = d.entitlement_id
WHERE o.robot_id IS NULL;
~~~

**These are illustrative queries**, not a production reconciliation engine. Production requires keys for **tenant, environment, effectiveAt, snapshots, role expansion, group grants, deny rules, owner relationships, and eventual consistency**. Never conclude access is gone when targets are unreadable or active tokens/sessions persist.

## 30. Incident Response When a Robot Is Abused or Compromised

### 30.1. Indicators

- Bot logs in off-schedule or from an uninventoried runner.
- Tokens/passwords appear in logs, chat, or source repos.
- Runner executes an artifact differing from the approved version.
- Sudden spike in creations/deletions or exports.
- Bot calls out-of-purpose targets/tenants.
- One robot principal opens unexplained concurrent sessions.
- Retired bot continues making API calls.
- Bot owner or permission group changed without change approval.
- Screenshots/session recordings missing or deleted outside policy.

### 30.2. Procedure

1. Identify `robotId`, `principalId`, `runId`, targets, data, and timeframe.
2. Assess business impact; coordinate SOC and business owner.
3. **Suspend robot execution** at the orchestrator if needed.
4. **Contain credential/principal**: block token issuance, revoke roles/keys/certs, or block network paths as appropriate.
5. Prevent job retries from re-enabling unauthorized access.
6. Preserve run logs, target audits, artifact versions, session recordings, and custody evidence.
7. Inspect actual transactions, duplicate jobs, permissions granted to other principals, and exfiltration.
8. Rotate/reissue credentials once the runtime is clean.
9. Rebuild/redeploy artifacts from verified sources; review approvals and SoD.
10. Reconcile desired/observed/effective access, conduct post-incident review, and resume only upon approval.

### 30.3. Do Not Confuse Suspending the Scheduler with Security Revocation

An attacker holding stolen bot credentials can hit the target directly even with the scheduler stopped. **Check credentials/roles at the target system**, not just job state.

### 30.4. Preserving Evidence and Privacy

Never share raw screenshots/logs holding customer data over broad channels. Enforce view controls, retention, provenance-tracked redaction, and chain of custody per procedure.

## 31. Java/Spring Pattern: Pre-Run Policy Enforcement

A Java architecture can provide a **Robot Execution API** responsible for checking identity, policy, bot state, and scope before triggering a run. The example below uses hypothetical classes for illustration; **it is not a standalone buildable application**.

### 31.1. Decision Model

~~~text
requestRun(authenticatedActor, robotId, target, jobDefinition):
    robot = registry.readCurrent(robotId)

    require actor is authorized to invoke this robot
    require robot.lifecycle == ACTIVE
    require robot.ownerIsCurrent
    require robot.policyVersionIsAccepted
    require jobDefinition.digestIsApproved
    require target within approved target set
    require requested actions within entitlements
    require environment/tenant matches robot policy
    require schedule/change window satisfied
    require high-risk approvals and SoD satisfied
    require robot not security blocked

    run = createUniqueRunIdAndStateGuard()
    enqueue run with immutable identity/target/scope references
    return run reference
~~~

Policy conditions must come from an **authoritative backend**, never accepting `approved=true` from request JSON.

### 31.2. Java Service Skeleton

~~~java
// Guiding pattern: interfaces and classes are illustrative abstractions.
@Service
class RobotRunService {

    private final RobotRegistry registry;
    private final RobotPolicy policy;
    private final RobotRunRepository runs;
    private final RobotRunOutbox outbox;

    @Transactional
    public RunResult requestRun(
            AuthenticatedActor actor,
            String robotId,
            RunRequest request) {

        RobotIdentity robot = registry.getCurrent(robotId);

        if (!robot.isActive() || !robot.hasCurrentOwner()) {
            return RunResult.denied("ROBOT_NOT_ELIGIBLE");
        }

        if (!policy.mayInvoke(actor, robot, request)) {
            return RunResult.denied("RUN_NOT_AUTHORIZED");
        }

        RobotRun run = runs.createPending(
            robot.id(),
            robot.policyRevision(),
            request.targetId(),
            request.tenantId(),
            request.artifactDigest()
        );

        outbox.appendRunRequested(run.id(), run.stateVersion());
        return RunResult.accepted(run.id());
    }
}
~~~

Production requires **authorization before every critical action**, proper transactions/outbox, authentication, client-appropriate CSRF, validation, concurrency guards, idempotency, and auditing. Accepting an API request does not guarantee the job ran or succeeded at the target.

### 31.3. Workers Must Revalidate After Picking Up a Job

~~~java
// PSEUDOCODE: principle of revalidation at execution time.
void executePending(RobotRun run) {
    RobotIdentity robot = registry.getCurrent(run.robotId());

    if (!robot.isActive()
            || !policy.mayExecuteNow(robot, run)
            || run.isCanceled()
            || run.isStale()) {
        runs.markDenied(run.id(), "STATE_CHANGED");
        return;
    }

    CredentialHandle handle = credentialBroker.forRobot(
        robot.id(),
        run.targetId()
    );

    try {
        TargetOutcome outcome = targetConnector.execute(
            handle,
            run.approvedAction(),
            run.resourceScope(),
            run.idempotencyKey()
        );

        audit.recordRunOutcome(run.id(), outcome);
    } finally {
        handle.close();
    }
}
~~~

`CredentialHandle` need not hold passwords in app memory; it may represent a broker or short-lived token. Never log credentials or include them in exceptions. Verify the target action is genuinely **permitted at call time**.

### 31.4. When Identity Is an Application User

If a target forces a bot user with interactive password, the backend should request an **organization-approved credential broker**, never pushing `username/password` to JS clients or storing them in job payloads. Never build MFA/CAPTCHA bypass logic.

## 32. Delegated Robots: Running on Behalf of a User

A robot may be asked by a user to **execute business operations on their behalf**. At least two subjects are involved:

- **Human subject:** person holding permissions on the resource.
- **Robot actor:** workload performing the technical operation.

### 32.1. Concurrent Checks

~~~text
PERMIT delegated_report.export WHEN
    humanSubject.isAuthenticatedOrValidlyDelegated
    AND humanSubject.lifecycleStatus == ACTIVE
    AND humanSubject.mayExport(report)
    AND robotActor.isAuthenticated
    AND robotActor.isAllowedFor("report.export")
    AND delegation.validFor(
        humanSubject, robotActor, report, now
    )
    AND report.tenantId == humanSubject.tenantId
ELSE DENY
~~~

Never check only the bot's permissions and allow exporting any report on a human's behalf; that invites a **confused deputy**.

### 32.2. User Claims Must Not Be Self-Asserted

A header like `X-Acting-User=person-101` cannot serve as authorization proof if sent by a client. Use **delegated tokens, token exchange, or signed trusted context** per system capability and policy.

### 32.3. User Mover/Leaver Mid-Workflow

A batch opened while an employee was ACTIVE may still be running after they leave. Determine:

- Can the task continue under the **robot's business owner**?
- Does authority still rely on that specific user or has it moved to an official organizational job?
- Are action/expiry approvals valid?
- Should it be canceled, transferred to a new owner, or reauthorized?
- Is any personal data/token of the departed user in use?

**Do not assume every job must cancel or every job may proceed**; distinguish independent business workflows from user-delegated authority.

## 33. Case Study: Supplier Invoice Processing Robot

Suppose an organization operates an ERP, a SaaS supplier portal, IdP SSO, a vault, an RPA orchestrator, and IAM/IGA.

### 33.1. Joiner – Deploying a New Robot

Finance registers `robot-invoice-import-prod` to import draft invoices:

- Business owner defines purpose: reduce manual data entry.
- ERP owner approves `invoice.read` and `invoice.draft.create` for `tenant-a` only.
- Security checks personal data, SoD, and blocks payment approval.
- Technical owner builds bot workflow v1 and stores `credentialRef` in the vault.
- IdP/ERP provisions a bot account classified as non-human.
- Orchestrator allows only authorized production runners to retrieve the credential.
- Tests run on synthetic data, verifying target audits and idempotency.
- Reconciliation reads back ERP roles, finding no excess rights.

### 33.2. Task with Human Approver

The robot reads invoice data, verifies PO matches, and creates a draft. When submit/payment approval is needed:

- The robot creates an approval request for an authorized person.
- The approver authenticates via SSO/MFA per policy.
- The approval binds the exact invoice, action, and expiry.
- PEP checks SoD: the data creator cannot self-approve where policy forbids.
- The robot proceeds with the approved step strictly within scope.

### 33.3. Mover – Owner Transfers Departments

The original technical owner moves to a new team:

- Revoke the former person's workflow/vault/repo edit access.
- Transfer owner and alert contacts.
- Review previously viewed credentials; rotate if risky.
- Keep the bot running while Finance still needs it.
- Compare the robot's approved scope against actual ERP roles.

### 33.4. Leaver – Approver Leaves the Company

A human approver becomes a Leaver. The robot must not reuse stale approvals out of scope or past expiry; approval workflows route to current approvers. Departed staff tokens must not enter runners.

### 33.5. Bot Retirement

Finance migrates to a new ERP API integration, and RPA is no longer needed:

- Block new schedules and queues; complete or handle in-flight jobs.
- Remove bot credentials, client registrations, ERP roles, and orphan sessions.
- Verify no residual access in ERP and vault.
- Retain audits per retention policy.
- Update owner inventory and close the process.

### 33.6. Incident: Double Invoice

A connection timeout causes the orchestrator to retry. If the target created the invoice before timing out, retrying can create a duplicate. The proper response is **querying by business idempotency key**, reconciling transactions, and never blindly proceeding under uncertain state.

## 34. KPIs for Robot Account Governance

| KPI | Meaning | Mistake to Avoid |
| --- | --- | --- |
| **Robot identity ownership coverage** | Robots with valid business/technical owners | Counting ownerless accounts |
| **Approved entitlement coverage** | Rights with resource approval, scope, expiry | Checking only existing roles |
| **Orphaned robot account count** | Accounts lacking process/job/owner | Keeping roles forever when no one replies |
| **Credential age / rotation success** | Secrets/certs managed per policy | Measuring only whether rotation job ran |
| **Unattended bot account reuse** | Robots overly sharing one principal | Loss of attribution |
| **Production/staging identity separation** | Separate accounts and trust per environment | Copying prod credentials to test |
| **Privileged robot access duration** | How long elevated rights stay active | Standing admin rights |
| **Job-to-target attribution coverage** | Runs linked to target transactions | Logging only bot name |
| **Authorization denial anomalies** | Bots calling out-of-scope/tenant | Treating all DENYs as UX bugs |
| **Retirement-to-revocation latency** | Time from retirement to blocked effective access | Stopping only the scheduler |
| **Residual credential/role count** | Tokens, keys, local roles remaining post-revoke | Skipping readback |
| **Robot security incident response latency** | Detection and containment speed | Alerts with no responder |
| **Reconciliation completeness** | Target data retrieved; UNKNOWN categorized | Marking PASS when API errors |
| **Duplicate business transaction rate** | Job retries causing duplicate effects | Measuring only HTTP success |
| **Owner JML handover latency** | Timely handover on owner Mover/Leaver | Assuming disabling IdP suffices |
| **Review/SoD exception age** | Unresolved sensitive-access items | Infinite extensions |

A dashboard measuring only **completed job count** does not indicate security. Track **permissions, owners, credentials, revocation effectiveness, and evidence quality**.

## 35. Negative Testing Matrix

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Bot lacks owner | Request to create production account | DENY/OWNER_UNRESOLVED |
| Unapproved bot creator | Self-adds ERP admin role | DENY |
| Personal account used as unattended bot | Scheduler asks to store user password | Block or move to approved model |
| Attended bot runs after user Leaver | Reuses old session/cookie | DENY or invalidated |
| Unattended bot hits interactive MFA | No supported bot flow exists | Never bypass MFA/CAPTCHA |
| READ-scoped robot calls `payment.approve` | Insufficient role | DENY |
| Tenant-a bot accesses tenant-b | Wrong tenant | DENY |
| Dev robot calls prod ERP | Wrong environment | DENY |
| SUSPENDED bot | Scheduler retries job | Does not run |
| RETIRED bot | Stale queue message arrives | Does not re-provision |
| Owner Leaver | Bot account stays ACTIVE | Handover + credential assessment |
| Former owner retains vault read | Post-Mover | Revoke and verify |
| Unauthorized runner | Requests bot secret | DENY |
| Script artifact altered | Digest differs from approved | Do not execute, alert |
| Two runs create same invoice | Retry under uncertain state | Idempotency/readback prevents duplicates |
| ERP returns timeout | Uncertain transaction outcome | Never retry blindly |
| Target UI changes unexpectedly | Form/button mismatch | Fail-safe, human review |
| Bot SSO login denied by policy | Admin wants to turn off tenant-wide MFA | Reject broad bypass |
| Long-lived robot access key leaked in log | Incident | Contain, rotate, check tokens |
| Scheduler stopped while API key works | Retire | RESIDUAL_ACCESS |
| SCIM disables bot while cookie persists | Session cache | Revoke/invalidate/TTL strategy |
| Bot has zero jobs for 6 months | Account still holds admin role | Access review/retire |
| OAuth client valid issuer, wrong audience | Token for API-X sent to API-Y | Reject |
| Identity spoofed via HTTP header | Sends `X-Robot-Id=admin` | Never trust untrusted headers |
| Bot uses approval on wrong resource | Different invoice than approved | DENY |
| Invoice creator self-approves via bot | SoD conflict | DENY or independent approval |
| Bot exports data outside allowed location | Improper egress/file ACL | DENY and alert |
| Credential rotated yet old secret still works | Old key active | Revoke/reconcile |
| Orchestrator logs have `runId`, target lacks principal | Missing attribution | Audit gap exception |
| Target API fails to return observed roles | Cannot verify | UNKNOWN, never auto-PASS |
| Bot connects directly to target bypassing PAM | Direct privileged access | Block or alert exception |
| Overbroad legacy service account | Needs migration | Re-scope permissions and review |
| Unauthorized user replays bot video | Accesses session recording | DENY and audit |
| Bot creates IAM user without valid ticket | Process requests `user.create` | DENY |
| Target account deleted before log retention | Investigation needed | Evidence remains retrievable per policy |

### 35.1. End-to-End Testing

~~~text
Business owner request
  -> robot registry + resource approval
  -> principal provisioning + vault/issuer
  -> orchestrator trusted runner + artifact
  -> target authentication + authorization
  -> runId + business transaction evidence
  -> owner/process change or retirement
  -> deactivate/revoke at target
  -> reconcile observed/effective access
  -> audit and closure
~~~

**Testing login success is not enough.** Test wrong roles, wrong tenants, owner Leaver, old tokens, job replay, credential compromise, and retirement.

## 36. Robot Account Implementation Checklist

| Question | Required Evidence |
| --- | --- |
| Does the robot have a dedicated ID and non-human classification? | Registry/principal type |
| Are attended and unattended separated? | Execution mode and auth model |
| Are business owner, technical owner, and resource owner verified? | Owner registry |
| Are purpose, targets, schedule, environment, and tenant described? | Registration |
| Are permissions approved by action/scope/expiry? | Resource approval |
| Is SoD enforced between bot executor and approver? | Business policy and tests |
| Is personal account usage blocked for background bots? | Account policy and scans |
| Does authentication use a vendor-supported flow? | IdP/SSO/API design |
| Is MFA/CAPTCHA bypassing avoided? | Approved authentication pattern |
| Are credentials/secrets kept out of code/logs? | Vault/issuer configuration |
| Are runners attested before accessing secrets? | Runtime attestation/access logs |
| Are credentials separated per target and tenant? | Secret inventory |
| Are rotation and token/session follow-up in place? | Credential lifecycle |
| Do SCIM/API connectors know how to manage this account type? | Capability matrix |
| Were target groups/roles read back post-provisioning? | Reconciliation |
| Are runtime policies enforced per action/resource? | PEP/PDP tests |
| Do privileged bots have appropriate JIT/PAM/recording? | Privileged workflow |
| Are HRIS Mover/Leaver triggers wired? | HRIS-IGA event mapping |
| Does owner Leaver trigger handover and check known secrets? | Handover audit |
| Does robot retirement remove accounts, tokens, and vault grants? | Revocation readback |
| Are concurrent jobs capped and idempotency enforced? | Retry/duplicate tests |
| Are artifact/job changes approved and versioned? | Deployment attestation |
| Do target audits capture robot principal and `runId`? | Correlation trace |
| Are authorization PERMIT and transaction COMMITTED separated? | Event schema |
| Are screenshots/recordings protected and retained per policy? | Privacy/retention policy |
| Are off-hours/wrong-target/wrong-tenant runs alerted? | SOC detection rules |
| Are unavailable targets classified UNKNOWN? | Reconciliation exceptions |
| Are orphaned accounts/unused bots detected? | Inventory report |
| Are compromised-credential drills/playbooks ready? | Incident runbook |
| Are bypass endpoints outside orchestrator/PAM tested? | Bypass tests |
| Do all residual access items have an owner and SLA? | Remediation tracking |

## 37. Common Confusions

1. **"A robot account is a virtual employee."** It is a non-human identity with its own owner and scope.
2. **"Automated bots need no approval."** Automation still requires purpose-bound authorization.
3. **"Using the script author's account is fast and safe."** Breaks JML, attribution, and credential hygiene.
4. **"Attended and unattended robots share one auth model."** User-delegated context differs from background identity.
5. **"Bots can't do MFA, so turn off MFA tenant-wide."** Use a vendor- and policy-supported flow.
6. **"If a CAPTCHA appears, script around it."** Replace with an authorized integration.
7. **"One admin account for all bots is easier to manage."** Widens blast radius and destroys separation.
8. **"A READ-only robot cannot do harm."** Reads may cover sensitive data or bulk exports.
9. **"A robot can both create and approve invoices because it's not human."** SoD still applies.
10. **"Orchestrator reports SUCCESS, so the target transaction committed."** Require transaction readback.
11. **"Stopping the job revokes the account."** Accounts/credentials may still work.
12. **"Disabling the IdP account immediately kills SaaS tokens and sessions."** Depends on target mechanics.
13. **"SCIM manages every robot principal."** Some targets support only native APIs or OAuth clients.
14. **"Rotating a password invalidates old keys/tokens."** Check each credential type.
15. **"Owner Leaver means deleting the production robot."** Transfer ownership and preserve valid workloads.
16. **"Robots aren't people, so they skip access reviews."** They can hold extreme privileges and be forgotten.
17. **"Robot name in a header proves the caller."** Authenticate the principal.
18. **"A token from the right issuer works on any target."** Check audience, scope, and tenant.
19. **"Auditing only bot logins is enough."** Need `runId` and target actions/transactions.
20. **"A screenshot is complete proof of every action."** Cross-check target audits.
21. **"Rerunning a job is always safe."** May create duplicate transactions.
22. **"A bot can keep old permissions after switching processes."** Robot Mover requires re-review.
23. **"If the owner approved, policy DENY no longer applies."** Never override security constraints.
24. **"Using a vault means secrets can never leak."** Runners, memory, and logs still pose risks.
25. **"A bot idle for months needs no checking."** Easily creates orphaned accounts.
26. **"Deleting the account means deleting the audit trail too."** Retention and chain of custody have separate lifecycles.
27. **"Job completion rate is a security KPI."** Measure ownership, privilege, rotation, and residual rights.

## 38. Self-Assessment Questions

1. What is a robot account and why does it belong to non-human accounts?
2. How do attended and unattended RPA differ in identity and authentication?
3. Why should an employee's password never run an overnight bot?
4. Why does a robot need a business owner, technical owner, and resource owner?
5. Distinguish `robotId`, `accountId`, runtime instance, and orchestrator `runId`.
6. Why is `runId` not proof of identity authentication?
7. What data belongs in a robot registry and what secrets must be excluded?
8. If a target lacks machine-to-machine auth, how should you design it?
9. Why is bypassing CAPTCHA/MFA unsustainable for unattended robots?
10. A bot holds `invoice.create` but not `payment.approve`: what must SoD check?
11. Can approvals be skipped if the robot account is already provisioned?
12. During an employee Joiner, what prerequisites apply before they administer robots?
13. How does a technical owner Mover differ from changing a bot's access permissions?
14. When someone who held a robot password becomes a Leaver, what is required besides disabling IdP?
15. When a bot moves from CRM to ERP, why must old CRM roles be removed?
16. What is the retirement order for a bot to revoke access without losing evidence?
17. When a bot uses JIT admin for system changes, which fields must policy verify?
18. Why does session recording not replace API authorization?
19. Should a bot on a production runner be allowed to use staging credentials?
20. What risk arises from retrying an invoice-creation request after a timeout?
21. How does an idempotency key differ from `runId`?
22. Distinguish authentication success, authorization PERMIT, and business COMMITTED.
23. Can a bot still call an API using a pre-rotation token? Why?
24. Which three event streams should correlate when investigating robot activity?
25. What security/privacy risks do robot UI screenshots introduce?
26. List audit fields needed to identify who approved and which bot executed a transaction.
27. How does reconciliation distinguish DESIRED, OBSERVED, and EFFECTIVE robot permissions?
28. An ERP account stays enabled after its job is deleted—what drift type is this?
29. Upon detecting a compromised runner, why is suspending the scheduler alone insufficient?
30. Give three negative tests for owner Leaver, wrong tenant, and retired account.
31. Which subjects must be checked when an attended robot exports reports on a user's behalf?
32. Design KPIs measuring robot permission revocation quality, not just job success counts.

## 39. Key Takeaways

A **robot account** is an **account/identity dedicated to automated software performing defined tasks**—especially in RPA—within the **Non-human account** category. Robots may be **attended**, operating within valid user context, or **unattended**, running under dedicated identities; never reuse human passwords/sessions, never share one overprivileged account across many bots, and never bypass application-required MFA/SSO. Every robot requires a **business purpose, owner, resource approval, scope/action/tenant/environment, securely managed credentials, lifecycle states, and per-run-ID auditing**.

In IAM **Joiner–Mover–Leaver**, **HRIS/identity proofing** governs accountable humans; **IdP/SSO, SCIM/APIs** manage accounts and provisioning as supported by targets; **RBAC/ABAC/PBAC and PEPs** bound runtime permissions; **PAM/JIT** protect privileged tasks; and **reconciliation** verifies actual permissions and residual risk. **Owner Leaver does not make the robot a Leaver; stopping a job does not revoke the account; rotating a secret does not invalidate all tokens; and a REVOKE decision does not prove access is blocked at the target.** The goal is a robot with **the right identity, right task, right permissions, right timing, an accountable owner, and zero lingering access once the need ends**.
