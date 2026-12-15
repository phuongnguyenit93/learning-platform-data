# Account ownership: Identifying and maintaining account owners

In IAM, **account ownership** is the clear identification of who is accountable for the continued need, intended purpose, and lifecycle of an account. An account can sign in successfully, have MFA enabled, and hold only limited permissions, yet still become a risk if the organization does not know who must act when its intended purpose changes.

This lesson belongs to the **Account lifecycle** chapter, focusing on how to bind accountability to an account from creation request, through usage and handoff, up to revocation. The content applies to employee, partner, administrative, application, and workload identity accounts.

After this lesson, you will be able to:

- Distinguish the account user, accountable owner, and technical custodian.
- Design ownership metadata sufficient for operations and auditing.
- Handle personnel changes, application handoffs, and ownerless accounts.
- Connect ownership with permission approvals, periodic reviews, and the principle of least privilege.

## 1. What questions does ownership answer?

A useful ownership record must enable the organization to answer:

1. **Whom or which system does this account serve?**
2. **Who is responsible for confirming it is still needed?**
3. **Who can explain and request adjustments to its access scope?**
4. **Who must respond to alerts, organizational changes, or revocation requests?**
5. **If the person in charge leaves, to whom does responsibility transfer?**

For personal accounts, the named individual is usually the account user. However, whether that person should continue to have an account and which permissions remain necessary must be confirmed by authorized roles such as a direct manager, sponsor, or resource owner.

For accounts running automated tasks, the account creator may simply be the engineer fulfilling a request. The owner must be tied to the service or business team requiring that task, along with a currently active accountable person.

> Ownership is traceable accountability. Knowing a password, holding an API key, or creating an account does not automatically make someone a valid owner.

### 1.1. Concepts to separate

| Concept | Question addressed | Example |
|---|---|---|
| Identity principal | Who or what component is being represented? | Employee A, invoice-export service |
| Account user | Who directly operates using the account? | Employee A using a work account |
| Accountable owner | Who confirms need, purpose, and oversees the lifecycle? | Department manager, service owner |
| Technical custodian | Who implements authorized changes? | IAM team or application administrator |
| Resource owner | Who decides access rights to a resource? | Customer database owner |
| Credential holder | Who or what mechanism manages passwords, keys, certificates? | Secret vault and team operational process |
| Reviewer | Who re-evaluates appropriateness as assigned? | Manager, resource owner, or independent reviewer |

One person may wear multiple hats in small systems. For privileged accounts or sensitive resources, consider separating requester, approver, and implementer to curb self-provisioning of privileges.

### 1.2. Ownership is not access permission

An `owner` field in an identity governance system is governance metadata. It should not automatically grant administrative privileges, data read rights, or secret access to the named person.

For example, a payment service owner is accountable for a workload identity. This person can confirm that the workload needs to write transaction states, but database access permissions must still be approved by the resource owner and enforced by IAM.

Similarly, an administrative account assigned to an employee does not mean that employee may self-approve retaining their own privileges.

## 2. Establishing ownership by account type

### 2.1. Employee personal accounts

The account must link to an identifiable HR identity via a stable organizational identifier. Display emails can change or be reassigned and are therefore unsuitable as the sole linking basis.

Accountability information typically includes:

- The employee is the user principal and accountable for their actions.
- The manager or an assigned role confirms business need.
- Resource owners approve permissions within their scope of control.
- The IAM team executes or coordinates provisioning and revocation.

When an employee transfers departments, the identity may remain the same, while the manager, cost center, and required permissions may change. Ownership updates must accompany a re-evaluation of associated permissions.

### 2.2. Partner, contractor, and external user accounts

In addition to the user's identity, an **internal sponsor** is required to be accountable for confirming the external party's access need.

A good record specifies the partner organization, access purpose, sponsor, scope of work, and end or review milestone. If the sponsor leaves, the system must route linked accounts into a responsibility reassignment workflow.

Contract end dates should not reside solely in free-form notes. When used to drive lifecycle actions, they must be structured data to detect accounts whose need has expired yet remain active.

### 2.3. Service accounts and workload identities

Service accounts often outlive the tenure of their creators. Therefore, they must be linked to:

- The service or application using that identity.
- The team responsible for operations.
- An active primary accountable person.
- A backup person or escalation path if the primary does not respond.
- Target environment and access purpose.

Using a team name prevents accountability from depending solely on one individual, but a team is only useful if it has active members and a clear intake process. An unmonitored group does not solve the ownerless-account problem.

If a workload identity is shared across multiple applications, consider splitting identities by application or trust boundary. Attaching multiple owners to a shared account typically complicates isolated revocation, least privilege, and accountability.

### 2.4. Privileged accounts and emergency accounts

Personal administrative accounts must link to the right employee and separate their usage purpose from day-to-day work accounts. The approver of privileged need may differ from the user.

For emergency accounts, define the accountable unit, who may activate them, how credentials are stored, and who reviews post-usage. When an account not bound to a single individual at creation time must be used, the access-granting process and logs must still allow tracing who used it in each instance.

Permission to use an emergency account should not implicitly belong to every member of the group listed as owner.

### 2.5. Shared accounts

Accounts shared by multiple people reduce the ability to determine who performed an action. Where supported by the system, prefer individual accounts and grant permissions via groups or roles.

If technical constraints force maintaining a shared account, require a business owner, a list of authorized users, a checkout or usage-logging mechanism, and a plan to rotate credentials when members leave the group. The owner of a shared account does not replace evidence of who actually acted.

## 3. Ownership metadata to manage

There is no single mandatory field set for every organization. What matters is data clear enough to make decisions and execute workflows.

| Information group | Suggested content | Purpose |
|---|---|---|
| Identifier | Account ID, target system, account type | Correctly distinguish the object |
| User principal | Employee ID, partner ID, or service ID | Link the account to an identity |
| Accountability | Primary accountable person, team, and escalation path | Assign tasks and handle changes |
| Need | Intended purpose, environment, owning unit | Confirm why the account exists |
| Permission link | Roles or access profiles, approval references | Support appropriateness evaluation |
| Lifecycle | Status, end date if applicable, ownership confirmation date | Detect stale data |
| Evidence | Creation request, handoff acceptance, review instances | Explain decisions during audits |

Ownership metadata is not the place to store passwords, secret keys, MFA codes, or tokens. Store only references to the credential management system if needed.

### 3.1. Example record for a service account

The example below illustrates a governance data model, not configuration for a specific IAM product:

```json
{
  "accountId": "svc-invoice-export-prod",
  "targetSystem": "billing-platform",
  "accountType": "workload",
  "subjectRef": "service:invoice-export",
  "purpose": "Export approved invoice reports",
  "environment": "production",
  "ownership": {
    "accountableOwnerRef": "person:EMP-204",
    "responsibleTeamRef": "team:billing-operations",
    "backupOwnerRef": "person:EMP-219",
    "state": "confirmed",
    "confirmedAt": "2026-10-01T03:00:00Z",
    "nextReviewAt": "2027-01-01T03:00:00Z"
  },
  "credentialStoreRef": "vault-item:billing/invoice-export",
  "approvalRef": "request:IAM-8421",
  "accountState": "active"
}
```

The identifiers and timestamps in the example are synthetic. Review cadence must be chosen by the organization based on risk level; do not infer that every account must be reviewed at this exact interval.

The record intentionally separates `ownership.state` from `accountState`. Confirmed ownership does not prove the account is operating securely; an active account likewise does not prove ownership remains valid.

### 3.2. Data sources and decision points

Ownership may involve data from HR management, partner management, service catalogs, and access request systems. Determine which source is authoritative for each attribute:

- HR source confirms employment status and management hierarchy for employees.
- Partner management source confirms contract end dates or sponsors.
- Service catalog confirms the team responsible for an application.
- IAM governance system stores ownership decisions and workflow approval evidence.

A person still appearing in a directory is insufficient to conclude they remain eligible to serve as owner. Data must be cross-checked against appropriate sources and effective dates.

If inconsistencies arise, route them to a processing queue rather than letting the final target system randomly overwrite data.

## 4. Ownership across the account lifecycle

### 4.1. When requesting account creation

Requests must identify the user principal, purpose, appropriate owner, and authorized approver. For service accounts, include the receiving service and how to contact the operations team.

Before provisioning, the workflow should check:

1. Does the owner exist and remain eligible to assume accountability?
2. Has the owner accepted responsibility, or was their name merely filled in by the requester?
3. Is the purpose clear and tied to active work or an existing service?
4. Have requested permissions passed through the right approver?
5. Is there an appropriate expiration milestone or termination condition?

For routine requests lacking a valid owner, place the request in pending status for completion. Emergency cases must follow a defined exception mechanism with an interim accountable person, time limit, and evidence; never create accounts with no management accountability from day one.

### 4.2. During active usage

Owners must be able to receive notifications and fulfill assigned responsibilities, such as:

- Confirming the account still serves its intended purpose.
- Requesting privilege reduction when needs change.
- Responding to review requests or relevant alerts.
- Notifying when an application is decommissioned or a user ends work.
- Initiating handoff before accountability changes.

Do not expect owners to memorize every technical permission by heart. The system must present clear information about accounts, current permissions, related resources, and major changes so they can make informed decisions.

### 4.3. When personnel or structures change

The following events can render ownership invalid:

- An employee leaves, takes extended leave, or transfers departments.
- A partner sponsor no longer oversees the contract.
- An operations team is dissolved or merged.
- An application transfers to another unit.
- A service is replaced or decommissioned.

Look up both accounts used by that person and accounts they are accountable for managing. Revoking a manager's personal account does not automatically transfer service accounts for which that manager is the owner.

Likewise, do not automatically revoke all service accounts simply because the owner left. Technical decisions must consider risk level, operational dependencies, and ownerless-account handling workflows; the former person's accountability must cease as of the effective date.

### 4.4. When need ends

The owner or successor confirms the account is no longer needed. The revocation workflow must identify and process related components:

- Assigned permissions, groups, and roles.
- Passwords, keys, certificates, or authenticators of the account.
- Active login sessions and tokens, according to system capabilities.
- Jobs, integrations, and data depending on the account.
- Evidence to retain per organizational policy.

Locking sign-in in one place does not guarantee all sessions or access rights are disabled across every target system. Execution results must be verified, sync errors handled, and pending items recorded.

Deleting the account record and retaining ownership history are two separate decisions. Traceability evidence may need to be kept for a period aligned with retention policy, with restricted read access.

## 5. Proper ownership handoff

Handoff is not merely changing an email address in a form. The recipient needs to understand which account they are taking responsibility for, for what purpose, and with what dependencies.

A reference workflow:

1. **Scope definition:** list exact accounts, environments, and services to transfer.
2. **Designate recipient:** verify the new person or team has authority and capability to manage.
3. **Review need and permissions:** confirm the account is still needed; handoff does not implicitly validate all existing permissions.
4. **Accept accountability:** record recipient acceptance and workflow approval.
5. **Execute changes:** update owner, accountable team, backup path, and notification targets.
6. **Handle related permissions and secrets:** revoke the former person's operational permissions; evaluate credential rotation if they knew or could retrieve secrets.
7. **Verify and store evidence:** confirm dependent systems received the change and record results.

If the former owner leaves abruptly, the process must not depend on them logging in to hand off. An authorized party must take over or assign an interim accountable owner, with evidence and a resolution deadline.

### 5.1. Distinguish responsibility transfer from permission transfer

For example, the invoice-export service moves from Team A to Team B:

| Item | Change to evaluate |
|---|---|
| Ownership | Team B and the new accountable person accept account management |
| Personnel permissions | Revoke unnecessary admin rights from Team A; grant necessary rights to Team B via approval |
| Workload permissions | Re-evaluate based on the workload's actual tasks |
| Credentials | Check who could previously read secrets; rotate or revoke as needed |
| Operational channels | Route alerts and review requests to the appropriate recipients |
| Dependencies | Check schedules, secret vaults, and target systems after the change |

A workload identity may stay unchanged if its function and trust boundaries remain valid. Where systems must be split or the trust model changes, a new identity and separate migration plan may be required.

### 5.2. Handoff states

Governance states such as these may be used:

```mermaid
flowchart LR
    A["Pending owner confirmation"] --> B["Ownership confirmed"]
    B --> C["Pending new recipient takeover"]
    C --> B
    B --> D["Lost valid owner"]
    C --> D
    D --> E["Interim owner assigned"]
    E --> B
    D --> F["Process account revocation"]
    E --> F
```

These are states of the **ownership workflow**, not a login model. An account may be locked while awaiting owner confirmation, or remain active under controlled conditions during an approved handoff window.

## 6. Ownerless accounts and how to handle them

An **ownerless account** is an account lacking a valid accountable person or unit, or lacking sufficiently reliable evidence to confirm current responsibility.

Common signs:

- The owner field is blank or points to a departed employee.
- The accountable team has been dissolved.
- The listed owner denies taking over responsibility.
- Intended purpose can no longer be identified.
- The external account sponsor's role has ended.
- No one accepts or handles review requests within the workflow deadline.

An ownerless account may still be actively used. Conversely, an account without recent logins may have a valid owner, such as an identity used only for seasonal jobs or emergencies. Login activity and ownership are two distinct signals.

### 6.1. Handling sequence

**Step 1 — Verify the signal.** Check stable identifiers and effective dates from authoritative sources. Sync errors or email changes can cause false alerts.

**Step 2 — Assess risk and dependencies.** Check whether the account holds privileges, which data it accesses, which jobs still use it, and which services would be impacted by restricting access.

**Step 3 — Assign interim responsibility.** Route the case to a manager, application owner, or defined operational escalation path. The interim owner must have clear duties and a deadline.

**Step 4 — Apply appropriate measures.** Depending on risk, restrict permission changes, lock sign-in, narrow access, or allow operation under a time-bound, monitored exception. When abuse is suspected, prioritize incident response.

**Step 5 — Close with an evidence-backed decision.** Either a new owner accepts and permissions are reconfirmed, or the account is revoked and dependencies handled. Do not close the case merely because a reminder email was sent.

Response deadlines and restriction levels must be pre-defined by the organization based on account type, risk level, and operational impact. There is no single deadline suitable for all systems.

### 6.2. Example: service owner leaves

Suppose account `svc-invoice-export-prod` runs a nightly invoice export job. The primary owner leaves the company, yet the application still needs to operate.

A suitable handling approach:

1. The offboarding event triggers a search for accounts owned by that person.
2. The system opens a handoff case for the manager of the team overseeing the service.
3. The team assigns an interim owner and evaluates the account's access permissions.
4. The departed person's access to the secret vault is revoked under the offboarding process.
5. If that person could have retrieved active secrets, the team plans credential rotation aligned with risk level and dependencies.
6. The new owner accepts responsibility; the system updates notifications and the review schedule.
7. The team verifies the job runs successfully and stores resolution evidence.

If no valid business need is found, the workflow shifts to revoking the account and stopping the job in a controlled manner.

## 7. How ownership relates to other IAM mechanisms

### 7.1. Authentication, MFA, and sessions

MFA increases confidence when authenticating a user. It does not determine who is accountable for the account when the user leaves or the service shuts down.

When ownership changes, review the former operator's permissions, administrative sessions, and access to credentials. Do not treat updating the owner field as having revoked the former person's permissions.

### 7.2. RBAC and ABAC

With RBAC, permissions are assigned through roles. Owners help confirm the need to use a role, while approval authority still depends on governance assignments.

With ABAC, systems may use attributes such as department, contract status, or environment to make access decisions. Stale ownership data can corrupt approval workflows or accountability assessments. Do not use conditions like `requester == owner` to implicitly grant access to sensitive resources.

### 7.3. SSO, identity federation, and local accounts

A user may sign in via an identity provider yet still hold accounts in multiple applications. These accounts must be linked to the same principal, clarifying accountability at each layer.

The owner of an SSO integration differs from the user of a login account. Changing the application management team may require updating the integration owner, alert recipients, and provisioning error-handling procedures.

Do not assume locking an account at the identity provider immediately terminates all sessions across every application. Revocation workflows must account for session mechanisms and execution outcomes on target systems.

### 7.4. OAuth/OIDC and application identities

App registrations, OAuth clients, and workload identities also need clear management accountability. The application owner needs handling paths when the app is decommissioned, redirect URIs change, client secrets require rotation, or granted permissions need review.

Being the application owner does not mean being permitted to self-approve every permission the app requests. Permissions, consents, and credentials must be governed under the mechanisms of the relevant systems.

## 8. Auditing and tracking ownership quality

Ownership change logs should answer:

- Which account was changed?
- Who requested, who accepted, and who implemented it?
- Who were the old and new owners?
- When did the change take effect, and for what reason?
- Which request or evidence supports the decision?
- Which updates succeeded and which still failed?

Restrict permissions to edit ownership data and protect logs from arbitrary modification. If someone can list themselves as owner and then self-approve permissions, the workflow creates a privilege escalation bypass.

Useful metrics include:

| Metric | Interpretation |
|---|---|
| Percentage of accounts with valid ownership | Accounts with an active accountable person and confirmation evidence within inventoried scope |
| Open ownerless-account cases | Backlog to resolve, broken down by risk and account type |
| Handoff completion time | Time from need arising until the new person takes over and updates are verified |
| Overdue review rate | Cases not processed by the established deadline |
| Expired exceptions count | Accounts still active after the exception deadline has passed |

Clearly define the denominator and inventory scope. A perfect rate in a catalog missing service accounts or local accounts does not prove the entire system is fully governed.

## 9. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Always assigning the creator as owner | Deploying engineers stay permanently tied to services outside their scope | Record owner based on need and authority, with acceptance |
| Storing only the owner's email | Changing or reassigning emails causes mislinking | Use stable identifiers and check status |
| Assigning ownership to an unmaintained group | Alerts go somewhere, but nobody acts | Have an active group, accountable person, and backup path |
| Treating owner as having full rights | May lead to self-approval or unnecessary secret access | Separate ownership accountability from technical permissions |
| Changing only the owner field at handoff | Former owner keeps permissions, notifications still misroute | Transfer responsibility, operational rights, and related links |
| Equating no logins with ownerless | May mishandle batch-used accounts | Evaluate ownership and usage independently |
| Reviewing only on schedule | Misses personnel changes or service shutdowns between cycles | Combine lifecycle events with periodic reviews |
| Deleting history when deleting accounts | Hard to explain who used to be accountable | Retain evidence per retention policy |

## 10. Practice exercise

A company has three accounts:

| Account | Situation |
|---|---|
| `partner-an` | Contractor account still active; internal sponsor transferred departments |
| `svc-stock-sync` | Inventory sync; owner is the person who created the account two years ago, now departed |
| `admin-linh` | Personal admin account; the user is simultaneously self-approving privilege reviews |

Identify the missing information, who needs to participate in resolution, and what evidence must be collected before closing each case.

Reasoning hints:

- For `partner-an`, confirm whether work remains active, find an appropriate sponsor, and evaluate access scope alongside the end milestone. That the old sponsor transferred departments does not prove the contractor no longer has a need.
- For `svc-stock-sync`, identify the dependent service and operations team, assign interim accountability, assess permissions and credentials, then hand off or revoke. Do not simply rename the owner and call it done.
- For `admin-linh`, review approval assignments and enforce separation of duties for privileges. The user may justify the need, but final confirmation must follow defined authority.

In all three cases, outcomes must be reflected in data and execution evidence: who accepted responsibility, which permissions were retained or revoked, where updates completed, and what remains pending.

## 11. Key takeaways

- Every account within managed scope needs identifiable ownership accountability throughout its lifecycle.
- Creator, user, credential custodian, and permission approver are potentially distinct roles.
- Ownership must bind to authoritative data sources and active, responsive individuals or groups.
- Handoffs require acceptance of accountability, handling of related permissions, and result verification.
- Ownerless accounts must be risk-assessed, routed for resolution, and closed via valid handoff or revocation.
- Ownership helps the organization know who is accountable; authentication, authorization, session management, and auditing must still be thoroughly executed.
