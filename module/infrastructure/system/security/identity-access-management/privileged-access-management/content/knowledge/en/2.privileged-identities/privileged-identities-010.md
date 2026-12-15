# Separating standard and privileged identities

## Lesson objectives

In the **Privileged Identities** chapter, this lesson presents how to separate routine work activity from high-impact administrative activity. Content belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_PRIVILEGED_ACCESS_MANAGEMENT` module, applying to administrative accounts, service accounts, and sensitive infrastructure.

After this lesson, you will be able to:

- Distinguish humans, identities, accounts, credentials, and access sessions.
- Determine when separate administrative identities are needed and how to combine them with JIT/JEA.
- Identify linkage paths that still allow a standard account to take over or control a privileged identity.
- Design access flows, credential protection, lifecycle management, and evidence retention.
- Outline how to transition an account currently used for mixed purposes into a governed model.

## 1. Separating identities means separating purpose and impact capability

An engineer may read email, attend meetings, write documents, and administer production servers. These activities carry different exposure levels and impacts. An account used to open files from many external sources should not simultaneously carry every capability to alter critical infrastructure.

**Separating standard and privileged identities** means organizing those activities into separately controlled identities or access contexts, with permissions, authentication material, access paths, and evidence matched to each purpose.

In a separate-account model, the same person may be associated with:

| Illustrative identity | Purpose | Required permissions |
|---|---|---|
| `an` | Email, documents, collaboration tools | Day-to-day work permissions |
| `an-ops-prod` | Operate a group of production services | Task-based admin permissions, activated when needed |
| `an-admin-identity` | Administer part of the identity system, if required by role | Dedicated permissions for the identity management layer |

Account names only aid recognition. Renaming or adding an `admin` suffix does not build a security boundary if accounts share passwords, recover via the same weak path, or hold identical administrative privileges.

The number of identities should match real risk boundaries and tasks. Creating numerous accounts is unnecessary if they do not yield meaningful separation or cannot be lifecycle-managed.

## 2. Distinguishing humans, identities, and access sessions

| Concept | Meaning | What to manage |
|---|---|---|
| Human | Individual accountable for performing work | HR relationship, job role, manager |
| Identity | Representation of a subject in a trust domain | Identifier, attributes, owner, and link to individual |
| Account | Technical object used to log in or receive permissions | Status, groups, roles, and applied policies |
| Credential | Means of authenticating or proving access rights | Password, key, token, certificate, and corresponding lifecycle |
| Session | Access context after authentication/authorization | Duration, action capabilities, tokens, connections, and evidence |

In some systems, "identity" and "account" are used nearly interchangeably. Regardless of terminology, distinguish **who is accountable**, **which object holds permissions**, and **within which session activity occurs**.

Separating accounts does not mean creating two independent humans. Lifecycle management systems must still know both accounts belong to the same person to provision, review, and revoke accurately when that person switches duties or leaves. However, governance linkage must not itself create a self-recovery or escalation path from the standard account to the admin account.

## 3. Why does using one account for everything increase risk?

Standard accounts encounter email, attachments, collaboration apps, and content from many sources. If that same account carries standing admin rights, an incident in daily work can open a direct path to impact sensitive systems.

Example risk chain:

```text
Email-using account is compromised
    -> attacker obtains that account's session or credentials
    -> account holds standing production admin privileges
    -> alter configurations, access data, or grant more permissions
```

A controlled separation model aims to break this chain:

```text
Daily-work account is compromised
    -> direct privileges bounded to daily work scope
    -> admin access still requires separate identity/context
    -> must satisfy appropriate auth, device, approval, and duration
```

Desired results depend on actual configuration. If the standard account can self-reset the admin password, pull credentials from a vault, or edit authorization policies, the risk chain persists despite creating a second account.

Separating identities also reduces operational mistakes. Operators clearly recognize whether they are working in a normal capacity or inside a high-impact session. UI indicators only assist awareness; real permissions must still be constrained at enforcement points.

## 4. Choosing a separation model based on system capability

### 4.1. Dedicated administrative identity

Each person has a standard account and a dedicated administrative account. The admin account is used through a controlled access path and not for browsing content or routine collaboration.

This model allows distinct policies on authentication, devices, permissions, and monitoring. It also brings operational duties: linking owners, handling multiple accounts upon revocation, and safeguarding credentials properly.

Dedicated accounts can still obtain rights via JIT. There is no default reason for every separate admin account to hold high privilege continuously.

### 4.2. One source identity, controlled activation of admin rights

Some platforms use one identity yet separate standard rights from an activated privileged role state. Activation can require extra authentication, approval, compliant devices, and a time limit.

This model separates privilege state and sessions, though the identity boundary differs from a two-account model. Evaluate whether compromising the base identity lets an attacker satisfy activation steps or abuse an already-elevated session.

### 4.3. Personal identity at gateway, brokered target account

Users sign into PAM with a personal identity. PAM establishes connections to resources using a target account and maintains linkage between requester, grant decision, and session.

If the target account is shared, target logs may show only that account's name. Attribution depends on correlation data from PAM and supplemental sources. Hiding credentials from users reduces secret exposure, yet does not automatically restrict in-session commands.

| Model | Primary boundary | What to verify |
|---|---|---|
| Dedicated admin account | Identity/account and usage path | Standard account cannot control or recover admin account outside policy |
| Role activation on same identity | Privilege state and access session | Activation conditions, session isolation, and handling if base identity is compromised |
| Brokering to target account | Source identity, access gateway, and target session | Attribution, target privilege scope, blocking gateway bypass paths |

Models can be combined. Decisions should rest on risk and platform enforcement capability, not account counts alone.

## 5. Building an inventory linking the right people and purposes

Before separating, know which permissions and credentials sit inside mixed-use accounts. An inventory should cover:

- Personal accounts, dedicated admin accounts, shared accounts, and service accounts.
- Groups, direct roles, inherited permissions, and role-switching/delegation mechanisms.
- Resources, environments, and admin layers each identity can affect.
- Credentials, auth factors, recovery methods, and custody locations.
- Login paths, device sources, and long-lived sessions or connections.
- Owners, tasks, duration, and permission review processes.

Example linkage record, containing no secrets:

```text
Accountable person: An's internal personnel ID
Standard identity: an
Admin identity: an-ops-prod
Purpose: operate order-api service in production
Privilege owner: service operations team
Eligible permissions: view status, read scoped logs, restart service
Activation method: via applicable PAM/JIT flow
Access source: approved administrative environment
Admin identity recovery: separate verification and approval procedure
Credential: reference to vault or auth mechanism, store no values
Revocation: upon task end, role change, or offboarding
```

Use stable identifiers to link accounts to owners whenever possible. Inferring only from names like `an` and `an-admin` breaks on renames, name collisions, or responsibility handovers.

## 6. First boundary: permissions and resource scope

Standard accounts must be stripped of unneeded administrative privileges after transition. Creating a new account while keeping old permissions intact merely adds another privileged account without reducing standard-account risk.

Permission design should follow tasks:

| Need | Suitable identity | Scope to examine |
|---|---|---|
| Read email, collaborate | Standard account | Routine business application permissions |
| Support viewing a service's status | Suitable admin identity/context | Only required service, hosts, and data |
| Production deployment | Admin identity or deployment workflow | Assigned application and environment |
| Administer identity platform | Specialized identity if needed per risk boundary | Delegated policies, roles, or objects |
| Run backup jobs | Dedicated workload identity | Permissions per backup tool and data source |

Separating by environment may be needed so development rights create no impact path into production. Separating by admin layer also matters: an identity managing the identity system can affect countless other identities, unlike operating a single application.

There is no single tiering model applicable to all infrastructure. Identify real control paths: who can edit policies, create credentials, manage workload hosts, or alter automation code running with high privilege.

### Combining least privilege, JIT, and JEA

- **Least privilege:** retain only rights needed for the task on assigned resources.
- **JIT:** permissions activate when needed for an appropriate duration.
- **JEA or constrained task interfaces:** restrict which administrative actions can be performed.

These three reinforce identity separation. A separate account granted standing full rights still requires scope and lifecycle review.

## 7. Second boundary: credentials and recovery paths

### 7.1. Never reuse the same secret

If two accounts share a password or copyable secret, exposing the standard account's secret can lead straight to the admin account. Credentials must be managed per purpose and risk level.

For systems requiring static credentials, a vault can protect storage, govern secret retrieval, and support rotation. Vault read permissions must be narrow; a standard account should not pull admin credentials merely because the same human owns both.

### 7.2. MFA and authentication material

MFA must match risk levels and platform-supported mechanisms. Authenticators should not be treated as isolated from identity lifecycles: enrolling new factors, swapping devices, and recovering lost factors can all create account-takeover paths.

Using one hardware authenticator for multiple identities does not automatically mean sharing the same secret. Still evaluate shared risks like lost devices, recovery flows, or re-enrollment permissions. Required independence must rest on threat models and operational needs.

### 7.3. Never let the standard account become the recovery key for the admin account

A common design flaw routes all admin credential reset notifications and links through the standard mailbox. If taking over that mailbox suffices to recover admin privileges, the boundary is weakened.

Inspect:

- Who can reset passwords or alter auth factors of admin identities?
- Are proper verification and approvals required?
- Can the standard account edit recovery info itself?
- Do support staff hold recovery rights exceeding need, and how is that logged?
- After recovery, are old sessions/tokens handled by design?

Notification channels serve monitoring, yet receiving a notification should not itself serve as proof sufficient to re-issue privileges.

## 8. Third boundary: administrative devices and sessions

A separate account can still be compromised if admin credentials or sessions run in an untrusted environment. If a user's machine is compromised, opening another browser does not keep the admin session safe.

Select separation tiers by risk:

| Measure | Value | Limitation to understand |
|---|---|---|
| Clear identity and environment display | Reduces operator mistakes | Does not stop malware from stealing session data |
| Separate browser profile | Partially isolates cookies and usage context | Does not form a strong trust boundary against full-host compromise |
| Hardened admin workstation or environment | Reduces exposure to non-admin content | Requires protecting configs, updates, and management plane of that host |
| Admin gateway or bastion | Centralizes entry control and logging | Must block direct bypass paths and secure the gateway itself |
| Session time and data-transfer limits | Reduces session lifetime and data exposure | Depends on enforcement capability; does not replace narrow target rights |

When using VMs or remote environments, assess both host/hypervisor and source device. One virtualization layer does not remove risk if the underlying layer or control channel is compromised.

Inside admin environments, restrict activities to defined tasks. Email, collaboration tools, and routine web browsing add unnecessary exposure surface. Clipboard, file, and device redirection into sessions also require review by need.

## 9. Fourth boundary: avoiding indirect escalation paths

Checking only the `admin` group list is insufficient. Standard accounts can impact privileged identities through capabilities that look non-administrative.

| Capability of standard account | Potential impact path | Control point to inspect |
|---|---|---|
| Edit membership of admin-eligible groups | Add self into privilege-receiving group | Protect group management and change control |
| Edit scripts or workflows running with high privilege | Alter actions of the executing identity | Separate code-edit rights, approvals, and execution identity |
| Read configs containing secrets | Grab credentials to log in as another identity | Scope data, remove secrets from improper configs |
| Manage recovery points or auth factors | Take over admin identity via recovery workflow | Verify, separate authority, and alert |
| Administer admin workstations | Impact admins' sessions and credentials | Control who administers that device tier |
| Self-edit labels or attributes used in policies | Expand resource scope or eligibility conditions | Protect attribute sources and policy evaluation mechanisms |

Someone wearing multiple hats may need some capabilities above, yet combined impact must be assessed. Separating accounts in name only while ignoring effective permissions and delegation relationships creates an illusion of control mismatched to real capability.

## 10. Sample workflow for an operations engineer

Suppose An needs to restart `order-api` on two assigned production hosts.

```mermaid
flowchart TD
    A[An uses standard identity for daily work] --> B[Operational task arises with request ID]
    B --> C[Switch to approved admin environment]
    C --> D[Authenticate admin identity or activate suitable context]
    D --> E[Evaluate conditions and approval per policy]
    E --> F[Grant time-bound just-enough privilege]
    F --> G[Perform operation on right resources]
    G --> H[Log activity and verify outcome]
    H --> I[Revoke privilege and handle session/token]
    I --> J[Return to daily work]
```

A concrete flow may proceed as follows:

1. An uses the standard account to log the request and track job status.
2. An enters the approved admin environment and authenticates with `an-ops-prod` per policy.
3. The system verifies An's role eligibility, conditions, and approval if needed.
4. An receives rights to view status, read scoped logs, and restart that service during the granted window.
5. The system correlates request ID, An's identity, role, resources, and session.
6. After checking service health, An closes the session; PAM handles permissions and sessions/tokens per design.

The standard account may be allowed to create requests, yet permission to create requests does not imply permission to self-grant or self-approve. When using pre-approved policy automation, clearly define allowed conditions and protect that enforcement mechanism.

If using a shared target account via PAM, retain correlation from `an-ops-prod` to the target account and in-session actions. A credential checkout record proves only credential issuance; supplemental data is needed to explain target operations.

## 11. Separating human identities from service accounts

Never use a personal admin account as the long-running identity for backup jobs, pipelines, or applications. Lifecycles of humans and workloads differ: a person can switch roles, lose an authenticator, or leave while services must keep running.

A workload identity should have:

- Clear owner and purpose.
- Task-, resource-, and environment-specific permissions.
- Suitable credential acquisition, preferring short-lived issuance where supported.
- Vault and coordinated rotation if static secrets remain necessary.
- Logs tied to run IDs or deployment versions, not just a shared account name.

Managers of workload identities must also be assessed. A standard account permitted to edit pipelines or retrieve deployment secrets can exert workload-level impact without holding a direct admin role.

For static credentials, rotation must update dependencies and verify jobs continue running properly. Do not leave a personal password inside configs just to avoid designing a dedicated identity.

## 12. Lifecycle management: synchronized grant, change, and revocation

### 12.1. Granting an admin identity

Privilege owners confirm task, resources, data scope, and duration. Records must link accurately to the individual while maintaining separate policies and access material.

Do not issue full-privilege admin accounts to every engineer simply because all belong to engineering. Differentiate roles by actual work and impact capability.

### 12.2. Changing duties

Team transfers must not merely add new privileges. Review old permissions, JIT-eligible roles, group memberships, vault access, and related workload management rights.

An unused account may represent leftover excess privilege, or serve a rare recovery task. Decisions require owner confirmation rather than relying solely on login statistics.

### 12.3. Offboarding or losing access

Processes must locate all associated identities: standard accounts, admin accounts, keys, tokens, delegated roles, and credential-store permissions. Disabling only an email account can leave admin identities active.

Distinguish:

- Blocking new authentication or privilege requests.
- Revoking assigned permissions or eligibility state.
- Handling issued sessions and tokens.
- Rotating shared or disclosed credentials when needed.
- Handing over ownership of service accounts and managed resources.

A new password does not automatically invalidate existing tokens and connections. Behavior depends on target systems and must be handled via real mechanisms.

## 13. Monitoring and audit evidence

A well-separated design must explain **which person used which identity, for which task, and performed which actions**.

| Question | Evidence to correlate |
|---|---|
| Who owns both accounts? | Personnel ID and identity ownership record |
| Why were admin rights granted? | Task, privilege owner, and grant decision |
| When were rights used? | Activation, duration, identity, and access conditions |
| What activities occurred? | Session ID, connection source, resources, and target events |
| Did activity exceed purpose? | Allowed scope, actual actions, and related alerts |
| Have privileges ended? | Revocation event plus session/token status per target mechanics |

Signals worth inspecting include admin accounts used for daily apps, logins from unapproved sources, standard accounts receiving elevated roles, recovery-path changes, and out-of-task credential access.

Not every signal means an incident occurred. Reconcile against policies, work tickets, and approved changes. Conversely, properly named accounts do not prove activity is legitimate.

Logs, session recordings, and approval records may contain sensitive data. Protect read, edit, export, and retention rights while keeping real secrets out of evidence. Consistent timestamps and correlation IDs help reconstruct chains across systems.

## 14. Responding when one of the identities is compromised

### Standard account compromised

Contain that account's sessions and permissions per procedure, and verify whether it has recovery, credential-retrieval, or control paths to admin identities. If device compromise is possible, inspect admin sessions ever launched from that device.

Do not declare the admin account safe merely because its name differs. Inspect recovery flows, SSO sessions, auth factors, vault permissions, and related delegation paths.

### Admin account compromised

Beyond disabling or revoking rights, investigate accessed resources and changes that could create persistence: new identities, new keys, assigned roles, altered pipelines, or modified security configs.

If shared credentials were retrieved, handle them on target resources and update dependents per policy. Locking only the source account in PAM does not prove target credentials stopped working directly.

### When normal administrative paths fail

A break-glass identity may be required under a prepared procedure. Emergency identities must have recovery purposes, custody mechanisms, usage criteria, alerts, and post-event handling. Never use them as daily admin accounts to dodge identity separation or approvals.

## 15. Roadmap to migrate away from mixed-use accounts

A practical roadmap can start with a small team and clearly owned systems:

1. **Inventory:** identify tasks, effective permissions, credentials, recovery methods, and connectivity paths of existing accounts.
2. **Design:** select identity boundaries, task-based roles, activation conditions, and admin environments.
3. **Prepare:** provision new admin identities or flows, configure authentication, vault, and required evidence.
4. **Migrate work:** verify valid admin tasks run via the new flow; decouple workloads from personal accounts.
5. **Strip legacy rights:** remove unnecessary admin privileges, secrets, and delegation paths from standard accounts.
6. **Verify:** confirm standard accounts retain no unauthorized direct or indirect admin paths; test privilege and session termination.
7. **Operate:** review permissions, monitor, handle exceptions, and update HR lifecycle workflows.

Plan disruption mitigation before stripping rights, yet never retain legacy admin rights indefinitely as an ownerless fallback. Exceptions require purpose, expiration, and an accountable owner.

Illustrative verification matrix:

| Case | Expected result |
|---|---|
| Standard account opens assigned work apps | Works normally |
| Standard account accesses out-of-scope admin resources | Denied |
| Admin identity executes approved task | Allowed within granted conditions and duration |
| Admin identity touches unrelated resources | Denied per designed scope |
| Standard account attempts out-of-band reset of admin credentials | Blocked or requires authorized verification |
| Admin session attempts actions after access expires | Handled per design requirements with real evidence |
| Person leaves the organization | All related identities and access material handled thoroughly |

Testing must stay within authorized scope, preferring safe operations or appropriate environments. Evaluation must verify both that valid work succeeds and out-of-scope actions are denied.

## 16. Common mistakes

| Mistake | Why it misses the goal |
|---|---|
| Creating an admin account while leaving privileges on the standard account | Fails to remove attack paths from daily activities |
| Both accounts share the same password | An exposed secret compromises both identities |
| Admin recovery needs only control of the standard mailbox | Standard account becomes a takeover path for the admin account |
| Admin account still used for daily email and browsing | Fails to reduce exposure to routine risk sources |
| Using a separate browser profile and treating it as an isolated admin host | Fails to address full-device compromise risk |
| Separating humans while sharing one admin account across all pipelines | Workloads retain concentrated privilege and weak attribution |
| Checking only direct group memberships | Misses inherited rights, other roles, and delegation paths |
| Disabling only email accounts upon offboarding | Admin identities, tokens, or other keys may stay active |
| Treating a vault as a replacement for limiting permissions | Storing secrets safely does not shrink target account privileges |
| Recording only successful logins | Insufficient to explain task, actions, and revocation outcomes |

## 17. Case study exercise

### Prompt

Binh has account `binh` for email and account `binh-admin` for production administration. Both accounts share the same password. When forgetting the admin password, a reset link goes to `binh`'s mailbox. Binh routinely opens both accounts on the same machine used to download external files. A backup job also runs under `binh-admin`.

Analyze:

1. Which boundaries already exist and which boundaries remain weak?
2. What must change across credentials, recovery, devices, and permissions?
3. What model should the backup job migrate to?
4. When Binh changes roles, which objects must be reviewed?
5. What evidence proves the transition reduced privileges on the standard account?

### Analysis hints

Two accounts establish naming separation and allow distinct policies, yet shared passwords and recovery via the standard mailbox undermine that boundary. Sharing a high-exposure device also threatens admin sessions. Tying a backup job to a personal identity complicates lifecycles and rotation.

Separately managed credentials, risk-matched authentication and recovery, a protected admin environment, and task-based roles are needed. Unneeded admin rights must also be removed from `binh`, checking groups, vaults, delegation paths, and rights to alter privileged jobs.

The backup job requires a dedicated workload identity with an owner, tool- and data-scoped permissions, managed credentials, and rotation checking dependents. When Binh switches roles, review standard accounts, admin accounts, JIT-eligible roles, keys, sessions/tokens, and workload management rights.

Transition evidence includes before/after permissions, owner approvals, valid tasks succeeding via the new flow, out-of-scope denials on the standard account, and revocation confirmation data. Screenshots showing two accounts exist are insufficient to prove effective separation.

## 18. Key takeaways

Separating standard and privileged identities helps limit the chance of a daily-work incident directly impacting sensitive infrastructure. Value comes from real boundaries around permissions, credentials, recovery, devices, and access sessions.

Every identity must have a clear purpose and owner; identities belonging to the same person must be lifecycle-managed in sync. Least privilege, JIT/JEA, vaults, credential rotation, and session monitoring coordinate to protect privilege usage, while evidence must connect human, identity, task, actions, and revocation outcomes.
