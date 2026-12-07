# SSO, Service Accounts, and Access Lifecycle

## 1. Lesson Goal

Datadog access changes when an engineer joins a team, changes duties, participates in incident response, or leaves the organization. Automation also has its own lifecycle: created, granted permissions, rotated credentials, transferred ownership, and retired. A good design handles those transitions while teams continue observing metrics, logs, traces, dashboards, and alerts needed for operations.

This lesson belongs to the **Data Security** chapter and guides connecting three parts:

- **SSO**: users authenticate through an identity system.
- **Provisioning and authorization**: how accounts, roles, and memberships are created or updated.
- **Service accounts and credentials**: which identity automation uses, who is accountable, and how revocation works.

After this lesson, you should be able to describe onboarding, role-change, and offboarding workflows; choose an appropriate identity for an automation; plan credential rotation; and verify effective permissions. A single successful login or a single successful job run is only one piece of evidence in that workflow.

Names of people, teams, automations, and timestamps in this lesson are **simulated examples**. Features were checked against Datadog documentation as of 2026-11-29; verify actual site, plan, and UI before deploying.

## 2. Separate Authentication, Account Lifecycle, and Effective Permissions

The following three questions require separate answers:

| Layer | Question | Example |
| --- | --- | --- |
| Authentication | Can this identity sign in via an approved method? | SAML via IdP, managed fallback method |
| Account lifecycle | Who creates, updates, or disables Datadog accounts? | SCIM, selected administrative workflow |
| Authorization | After authenticating, what actions and data can the identity access? | Roles, resource permissions, telemetry restrictions |

An IdP is an **Identity Provider**, where the organization manages identities. In a SAML flow, Datadog acts as the Service Provider receiving authentication assertions. Datadog supports SAML so users sign in using identities managed by the organization's IdP. [Single Sign On With SAML](https://docs.datadoghq.com/account_management/saml/)

A model should clearly capture:

```mermaid
flowchart LR
    A["HR and duty information source"] --> B["IdP: accounts and groups"]
    B --> C["SAML: login authentication"]
    B --> D["SCIM or selected provisioning workflow"]
    C --> E["Users in Datadog"]
    D --> E
    E --> F["Roles, memberships, resources, and data"]
    G["Automation service account"] --> H["Credentials and scopes"]
    H --> F
```

This diagram is a management model for the lesson, not an exhaustive depiction of every event or Datadog's internal processing order.

A request to "disable employee A's access" is not specific enough. You must know whether to block new logins, disable the Datadog account, revoke personal credentials, transfer automation ownership, or all of these. Implementers need verification criteria for each piece.

## 3. Configure SAML for the Exact Organization and IdP

Datadog documentation requires an IdP and appropriate administrative permissions. The setup flow uses Datadog's Service Provider metadata in the IdP, then goes to **Organization Settings > Login Methods**, configures SAML, and uploads IdP metadata. If SAML is not yet available, consult the feature enablement guidance for your site. [Configuring Single Sign-On With SAML](https://docs.datadoghq.com/account_management/saml/configuration/)

Before making changes, prepare a configuration table:

| Information | What to Confirm |
| --- | --- |
| Datadog organization and site | Exact target users need to access |
| IdP application | Exact app representing this organization |
| Metadata on both sides | Exact source and version in use |
| User identity | Which attribute matches the Datadog account |
| Role and team mapping | Who manages it and whether other sync sources exist |
| Testers | Representative accounts for groups requiring support |
| Recovery path | Who resolves login or mapping failures |

Datadog supports both Datadog-initiated and IdP-portal-initiated login flows. Assertions must be signed; identity attributes must match both IdP and Datadog configurations. [Login flows and assertions](https://docs.datadoghq.com/account_management/saml/)

In practice, test at least the flow users will use daily. If the organization supports both flows, test each separately. Do not use an administrator's active session to prove a new user can log in.

Do not copy raw real assertions into public tickets or lessons. When troubleshooting, record attribute names and match outcomes sanitized per organizational policy; assertions can contain identity data or authentication-related material.

## 4. Login Methods, Exceptions, and Fallback Access

Login Methods lets you manage methods such as username/password, Google, and SAML. You can set organization defaults and per-user overrides; you cannot disable all default methods. MFA settings for email/password login are managed separately from default login method choices. [Configuring Login Methods](https://docs.datadoghq.com/account_management/login_methods/)

When SSO is required, check both default settings and exceptions. An account with an override may have a different login path than regular users.

Self-authored exception ledger template:

```text
Identity: emergency-observability-admin
Purpose: Recover access during an IdP outage.
Allowed method: Per organization-approved configuration.
Accountable party: Platform team.
Credential storage: Organization secret management system.
Usage procedure: Record reason, operator, and timestamp.
Last tested: Blank in example.
Review milestone: Per internal process.
```

This is a design template, not a requirement to create a shared account in a real environment. If the organization uses another fallback mechanism, document and test that mechanism.

Two goals must be balanced in change plans:

- Regular users go through centrally managed methods.
- Accountable teams still have a tested recovery path if identity configuration fails.

An exception lacking an owner or remaining purpose easily outlives its original need. During reviews, verify why the exception is still needed, who may use it, and when it was last tested.

## 5. SAML Mapping: Inspect Attributes Actually Sent

Datadog can map SAML attributes to roles and teams; key-value pairs are case-sensitive. Role mapping applies at login; losing an attribute removes the corresponding role unless another mapping still grants it. When role mapping is enabled and a user matches no mapping, they can lose roles and fail to log in via SAML into the organization. Team mapping does not govern login in that same way. [SAML Group Mapping](https://docs.datadoghq.com/account_management/saml/mapping/)

Simulated mapping example:

| Observed IdP Attribute | Value | Expected Outcome |
| --- | --- | --- |
| `dd_access` | `checkout-observer` | Checkout observation role |
| `dd_access` | `checkout-maintainer` | Assigned checkout operations role |
| `dd_team` | `checkout` | Checkout team |

Key names in the example are authored by this lesson. Do not assume a real IdP sends the same names or value types. One IdP might send object IDs, while another sends group labels; inspect actual authorized data.

Scenario requiring clarification:

```text
Group in IdP UI: Checkout-Maintainer
Actual value in assertion: group-object-8421
Expected mapping currently configured: Checkout-Maintainer

Question:
Is the mapping comparing against the display label instead of the value actually sent?
```

Before enabling mappings broadly, test:

1. An account with only the observer group.
2. An account with the maintainer group.
3. An account matching no granted group.
4. An account in multiple relevant groups.
5. An account recently removed from an old group.

For each account, record expected and actual roles, memberships, and allowed tasks. Do not only check for an "SSO success" message.

## 6. JIT and SCIM: Choose the Source of Lifecycle Management

JIT creates Datadog users on first login. When role mapping is enabled, mapping takes precedence over JIT-assigned roles; missing appropriate attributes can cause permission loss. [JIT provisioning](https://docs.datadoghq.com/account_management/saml/#just-in-time-jit-provisioning)

SCIM automatically creates, updates, and deprovisions users from the IdP, syncing teams and roles per supported capabilities. Datadog explicitly supports Microsoft Entra ID and Okta; plan support must be checked. When using SAML with SCIM, Datadog recommends disabling SAML JIT and using SCIM for provisioning. SCIM role provisioning takes precedence over SAML role mapping. [User Provisioning with SCIM](https://docs.datadoghq.com/account_management/scim/)

Document management source decisions:

| Object | Chosen Management Source | What to Avoid |
| --- | --- | --- |
| Create and disable users | SCIM or organization-selected workflow | Two workflows re-creating identical unintended permissions |
| Roles | Sync source and confirmed rules | Manual edits overwritten by sync unnoticed |
| Team membership | Configured provisioning source | Mistaking displayed membership for source state |
| Emergency exceptions | Owner-backed procedure | Forgotten exceptions |
| Service accounts | Automation governance workflow | Mixing with employee identities |

Not every organization needs the same model. What matters is knowing which source is authoritative for each field and how to verify after that source changes.

SCIM documentation also notes: if a sent role does not match a role in the organization, fallback behavior must be evaluated; when no role matches, it may default to Standard. Therefore, a misconfigured role mapping must not be assumed to always deny access. [SCIM role provisioning behavior](https://docs.datadoghq.com/account_management/scim/#role-provisioning-behavior)

Self-authored verification example:

```text
Test inputs:
- Role with exact name/ID per IdP guide.
- Non-existent role.
- User moves from group A to B.
- User removed from provisioning scope.

Must verify:
- User status in Datadog.
- Actual roles and why granted.
- Actual memberships.
- Sync events or errors.
- Outcome of actions under that identity.
```

## 7. Onboarding: Grant by Duty and Verify Output

An onboarding record should start from concrete duties. "Joining the observability team" might involve viewing dashboards, investigating traces, or managing configurations; these tasks do not automatically require the same permission level.

Simulated template:

```text
User: Linh
Team: Checkout
Duties:
- Investigate checkout errors and latency.
- View shared platform dashboards.
- Does not yet manage organization permissions.
- Not yet tasked with managing automation credentials.

Provisioning source: Per decision in section 6.
Expected roles and teams: Specified before execution.
Requirement approver: Checkout team lead.
```

Post-onboarding checklist:

| Check | Result to Record |
| --- | --- |
| Login via expected method | Success or specific error |
| Effective roles | Actual role list |
| Team membership | Matches management source |
| Assigned tasks | Opens permitted mock data and resources |
| Out-of-scope tasks | No permissions exceeding expectations |
| Support info | Contact when access is lost |

For instance, Linh opening a dashboard does not prove Linh can open checkout traces or cannot view payment logs. Required permissions and data restrictions must be tested in the actual products.

Close onboarding with a record sufficient for another responder to understand why permissions were granted. Do not store secrets or raw assertions in this record.

## 8. Role Transfer: Check Old Permissions Before Adding New Ones

When a user transfers teams, merely adding the new team's permissions can leave the old team's permissions behind. Datadog adds permissions across multiple roles, so all assignments must be reviewed. [Role based access control](https://docs.datadoghq.com/account_management/rbac/#role-based-access-control)

Example of Linh transferring from Checkout to Platform:

| Component | Before Transfer | Post-Transfer Decision Needed |
| --- | --- | --- |
| IdP group | Checkout | Platform or groups for new duties |
| Datadog roles | Checkout observation and ops | Permission set suited for Platform work |
| Team membership | Checkout | Platform; decide if temporary Checkout retention is needed |
| Resource permissions | Checkout dashboard editor | Still tasked with editing? |
| Data permissions | Checkout scope | Newly assigned data scope |
| Temporary permissions | Old incident support permissions | Revoke or confirm still needed |
| Personal automation | Scripts managed by Linh | Transfer ownership if duties change |

Build a timeline-based plan:

```text
Event: Linh transfers teams on 2026-12-01.
New permissions needed: To take on Platform duties.
Old permissions to remove: Parts no longer part of duties.
Handover exception: If needed, record purpose and deadline.
Change source: IdP/SCIM or selected mechanism.
Completion approvers: Old and new team leads.
```

After syncing, test one newly permitted task and one old task that should no longer be permitted. Also inspect resource policies, memberships, and related credentials; seeing roles change on one screen is not proof all old grant paths ended.

If a permission must stay for handover, record it as an owner-backed exception. Do not let handover delays turn into indefinite permissions.

## 9. Offboarding: Revoke User Identity and Find Dependencies

Datadog supports disabling users rather than permanent deletion to preserve author and action history. Disabling a user revokes their application keys and PATs; workflows or integrations using those credentials stop. [Disable existing members](https://docs.datadoghq.com/account_management/users/#disable-existing-members)

An important distinction: API keys created by that person are not automatically deleted and remain valid when the account is disabled. Application keys cannot be transferred from one person to another; shared automation should use an appropriate identity. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/#disabling-a-user-account)

For planned offboarding:

1. Identify relevant organizations and grant sources.
2. Inventory automations and resources that person manages.
3. Transfer valid dependencies to appropriate identities and owners.
4. Execute changes in IdP and Datadog via the chosen management source.
5. Check user status, roles, memberships, and login exceptions.
6. Confirm personal credentials no longer work.
7. Confirm valid automations continue running under new identities.
8. Save evidence and remaining follow-up items.

If handling urgent access termination, prioritize blocking access per the organization's incident response workflow. Waiting to finish automation migration should not become a reason to preserve access for an identity that must be revoked.

Simulated inventory table:

| Dependency | Current Identity | Action Needed |
| --- | --- | --- |
| Daily monitor report | Departing user's application key | Migrate to assigned automation identity |
| SCIM provisioning | Credential needing owner check | Confirm no dependency on departing user |
| Telemetry-sending Agents | Organization API key | Identify usage locations, owner, and rotation need |
| Dashboards created by user | Assets still needed in operations | Assign responsible team |
| Login exceptions | Personal account | Review and remove per revocation decision |

Do not assume "locked in IdP" means all API credentials have been revoked. Record each step and verify directly using authorized test identities or credentials. For active sessions, confirm behavior under current settings rather than assuming signing out in one place terminated every session elsewhere.

## 10. Service Accounts: Automation Identities with Owners

A Datadog service account is a non-interactive account for owning shared credentials and resources. You can create one at **Organization Settings > Service Accounts**, entering name, email, and assigning roles. Creating requires Service Account Write permission; disabling also requires corresponding access management permissions. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/)

A service account needs a record just like an operational component:

| Field | Simulated Example |
| --- | --- |
| Name | checkout-monitor-reporting |
| Purpose | Read checkout monitor statuses for reporting |
| Owning team | Checkout Platform |
| Contact | On-call team or monitored address |
| Permissions | Actions needed for reporting |
| Data and resource scope | Assigned portions |
| Active credentials | Management ID and storage location, no secret recorded |
| Deployment location | Identified job or workflow |
| Review milestone | Per internal process |
| Decommission condition | Report no longer used or replaced |

Do not use one broad service account for all automations merely for convenience. When one account serves unrelated tasks, it is hard to know what revoking a credential will break and hard to narrow permissions per job.

A sensible split in the example:

```text
checkout-monitor-reporting → read for checkout reporting
observability-deployer    → update managed resources
identity-scim-provisioner → sync identities per SCIM config
```

Names do not restrict permissions. Inspect actual roles, scopes, resources, and data of each identity.

Service accounts keep automation running when team members change. They still need an accountable person or team. The creator leaving the organization must trigger operational ownership handover, secret management permission review, and confirmation that notifications still reach monitored destinations.

## 11. PAT, SAT, Application Key, and API Key

Credential selection should be based on identity, task, and what the integration supports.

| Type | Identity or Function | Points to Recognize |
| --- | --- | --- |
| PAT | Individual user | Has mandatory scopes and expiration |
| SAT | Service account | Has scopes; configurable expiration |
| Application key | User or service account | Follows owner permissions and scopes if set |
| API key | Organization, serving telemetry ingestion and flows needing the key | Not a user-level role |

PATs work standalone without pairing an API key; expiration ranges from 24 hours to one year per current documentation. The secret appears only at creation; TTL cannot be edited afterward—changing expiration requires creating a new token. [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/)

SATs belong to service accounts, work standalone, and require scopes. Current documentation recommends SATs for service-account APIs; choose supported credentials depending on integration capabilities. [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/), [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/)

Application keys inherit their owner's permissions and can be narrowed via scopes; scopes do not grant permissions the owner lacks. API keys are used by Agents to send metrics and events. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/)

Self-authored decision template:

```text
Task: An engineer runs API queries for an individual task.
Consider: Personal identity, needed scopes, expiration, and tool capability.

Task: Long-running reporting job for a team.
Consider: Service account, supported credential, operational owner.

Task: IdP calling SCIM provisioning.
Consider: Credential per specific SCIM guide, do not swap
for another token type just because it works for other APIs.

Task: Agent sending telemetry.
Consider: Organization API key and tracking usage locations.
```

Do not copy secrets into records. Record type, ID, owner, scopes, expiration, and a reference to managed storage. Operators need to know how to replace or revoke without viewing raw secrets in a report.

## 12. SCIM Is a Privilege-Managing Automation That Needs Separate Protection

Current SCIM documentation requires an application key to connect the IdP to Datadog and recommends a dedicated service account so revoking an employee's credential does not break provisioning. The service account needs appropriate permissions, including at minimum `user_access_invite` and `user_access_manage` as noted; verify fully against the active SCIM guide. [Using a service account with SCIM](https://docs.datadoghq.com/account_management/scim/#using-a-service-account-with-scim)

This is automation capable of modifying users and permissions. Do not merge it with a monitor-reading job.

Simulated record:

```text
Identity: identity-scim-provisioner
Operational owner: Identity team
Purpose: Provision/deprovision users and update permissions from IdP
Config source: SCIM app in IdP
Credential: Service account application key per SCIM guide
Secret storage: Organization-managed system
Credential rotator: Identity team with delegated permissions
Health observation: Sync errors, user statuses, and actual assignments
```

If provisioning breaks, existing users may keep working via some access paths while new hires are not created or leavers are not updated as expected. Therefore, do not use "can still log in" as the sole health indicator for SCIM.

An appropriate synthetic check should include:

- Adding a mock user to the managed scope.
- Switching mock groups or roles.
- Removing the mock user from scope.
- Cross-checking Datadog outcomes alongside sync events.
- Verifying no unintended changes outside the assigned sample.

Only run these changes in authorized practice environments and identities. Sample outcomes in this lesson have not been executed on a real account.

## 13. Rotate Credentials Knowing Which Dependencies Are Affected

Credential rotation is an operational change. Know usage locations before revoking the old credential in planned rotations or ownership transfers.

Suggested procedure:

1. List consumers using the old credential.
2. Finalize identity, scopes, and expiration for the new credential.
3. Create and store the new secret in a managed location.
4. Update consumers in a small scope.
5. Confirm valid actions work and out-of-scope actions are restricted.
6. Expand to remaining consumers.
7. Revoke the old credential per plan.
8. Confirm no dependencies remain on the old credential.
9. Record results and the next review milestone.

For exposed tokens or urgent revocations, follow incident response; order may prioritize revoking first to terminate access.

Transition ledger template:

| Consumer | Old Credential | New Credential | Transition Outcome |
| --- | --- | --- | --- |
| monitor-report job | Mock ID OLD-01 | Mock ID NEW-01 | Not tested |
| deployment workflow | Mock ID OLD-02 | Mock ID NEW-02 | Not tested |
| SCIM connector | Mock ID OLD-03 | Mock ID NEW-03 | Per separate SCIM process |

Revoked SATs can no longer authenticate; changes may take a few seconds to take effect. Documentation also notes SAT expiration dates cannot be edited after creation. [Manage SATs](https://docs.datadoghq.com/account_management/service-access-tokens/#manage-service-access-tokens)

In verification criteria, separate authentication errors, permission errors, endpoint errors, and task errors. A new credential that authenticates yet lacks scopes has not completed cutover. A job returning HTTP success without generating the right report also fails operational goals.

## 14. SAML Certificates and IdP Changes Also Have Lifecycles

Datadog automatically renews SAML certificates, yet when Datadog's certificate changes, the certificate stored in the IdP may need updating. Documentation guides fetching new metadata, updating the appropriate certificate, and re-testing login. When managing multiple separate SAML apps, inspect each relevant configuration. [Renewing SAML Certificates](https://docs.datadoghq.com/account_management/saml/renewing/)

A renewal plan needs:

| Item | What to Record |
| --- | --- |
| Related configuration | IdP application, Datadog org, and site |
| Which certificate | IdP-side or Datadog-side, intended use |
| Updater | Team with permissions on the corresponding config |
| Change milestone | Sufficiently before expiration to test |
| Verification criteria | Login succeeds with representative accounts |
| Rollback | Configuration and handler if failure occurs |
| Evidence | Metadata version or managed change trail |

Do not use "certificate renewed" to conclude both sides match. Test the actual login flow users use.

When switching IdPs or adding an IdP, re-check attribute names and values so mappings stay accurate. Datadog supports multiple SAML providers for Enterprise within published limits; new provider mappings must match actual attributes. [Multiple SAML providers](https://docs.datadoghq.com/account_management/saml/configuration/#configuring-multiple-saml-providers)

Simulated scenario:

```text
Old IdP sends: dd_access=checkout-observer
New IdP sends: groups=object-9137
Old mapping still checks: dd_access=checkout-observer

Outcomes to check:
- Does authentication succeed?
- Are roles and teams still right?
- Are accounts without duties mistakenly granted access?
```

Switching IdPs changes both authentication paths and potentially authorization inputs. Testing both independently avoids situations where users can sign in yet receive unexpected permission sets.

## 15. Retire Automation and Disable Service Accounts

When a job is retired, its credentials should not remain active merely because they have not expired. Conversely, before disabling a shared service account, identify valid jobs still depending on it.

Suggested procedure:

1. Confirm automation was replaced or no longer has duties.
2. List related credentials, consumers, permissions, and resources.
3. Move remaining needed pieces to appropriate owners or identities.
4. Stop old schedules or workflows per plan.
5. Revoke unneeded credentials.
6. Disable the service account when no duties remain.
7. Verify no valid consumer was missed.
8. Save results so others do not accidentally restore old automation.

Record template:

```text
Service account: checkout-monitor-reporting
Retirement reason: Reporting migrated to new workflow.
Identified consumers:
- Daily reporting job.
- One legacy check script needing verification of whether still used.

Credentials:
- Token and key IDs must be listed.
- Record usage locations and secret storage, not secrets.

Results to confirm:
- New workflow runs under assigned identity.
- Old schedule stopped.
- Old credentials no longer authenticate.
- No valid tasks depend on the old account.
```

Do not use "no recent requests seen" as sole proof an automation has no duties. A job may run monthly, trigger only during incidents, or fail before sending requests.

After disabling, keep a record of purpose and revocation reason. If an old job ever needs restoring, re-evaluate permissions and credentials against current needs rather than restoring historical permissions out of habit.

## 16. Simulated Scenario: Employee Leaves While Automation Must Keep Running

Suppose Nam is preparing to leave the team. The organization wants to revoke personal access on schedule while maintaining checkout monitor reporting and identity provisioning.

Initial state:

| ID | Component | Simulated Current State |
| --- | --- | --- |
| H1 | User Nam | Logs in via SAML, receives permissions from sync source |
| A1 | Checkout monitor report | Uses Nam's personal application key |
| A2 | SCIM connector | Already uses a dedicated Identity service account |
| K1 | Telemetry API key | Created by Nam, used by many Agents |
| R1 | Checkout dashboard | Created by Nam, team still needs to operate it |
| E1 | Login exception | Needs checking for existence |

Target state:

```text
- Nam loses personal access at the assigned revocation time.
- A1 runs under an automation identity managed by the Checkout team.
- A2 continues syncing; no dependency on Nam's credentials.
- K1 has a clear owner and separate lifecycle decision.
- R1 has an accountable team.
- Old exceptions or temporary grants are explicitly resolved.
```

### Step A: Find and Migrate A1 Dependencies

List endpoints A1 calls, report data types, and credential storage. Prepare an appropriate service account, integration-supported credential, and scopes fitted to the job.

Define verification:

| Case | Expected |
| --- | --- |
| Read assigned checkout monitors | Succeeds |
| Actions outside reporting needs | Restricted per target config |
| Run report | Accurate content delivered to right destination |
| Remove old credential from A1 | Job still runs under new identity |
| Revoke old credential | No dependency path back to personal key |

In the exercise, these are desired outcomes, not live test results.

### Step B: Check A2 and K1 Separately

A2 has a dedicated service account, yet roles, credentials, and owners still need confirmation. Do not treat the name "Identity" as proof the connector is properly configured.

K1 is an organization API key; Nam leaving does not automatically dictate stopping every Agent using it. Record usage locations, managing owners, and rotation plan if needed. If secret exposure is suspected, follow incident response instead of routine handover.

### Step C: Revoke H1 and Related Access

Apply changes in the chosen provisioning source and verify outcomes in Datadog. Check login overrides, personal credentials, and relevant organizations. Cross-check state instead of just writing "request submitted."

### Step D: Confirm Target State

```text
H1: Personal access revoked per plan.
A1: Report runs under new service account.
A2: Test change syncs accurately within authorized scope.
K1: Owner and lifecycle decision recorded.
R1: Checkout team accountable.
E1: Confirmed present/absent and handled if present.
```

In real records, replace these lines with actuals, evidence, and timestamps. If any piece is incomplete, record the handler and impact; do not mark the whole checklist done merely because H1 was disabled.

## 17. Periodic Reviews and Evidence to Retain

An accurate grant can become inappropriate after duties change. Reviews need an organizational cadence for both users and service accounts.

| Object | Review Question |
| --- | --- |
| Users | Still have duties requiring current permissions? |
| IdP groups and mappings | Still reflect actual functions? |
| Roles | Were permissions added without re-evaluation? |
| Team membership | Sync source matches and membership still needed? |
| Login overrides | Still have reason and accountable owner? |
| PATs | Still serve personal tasks, still need those scopes? |
| Service accounts | Automation, owning team, and alert recipients still active? |
| SATs or application keys | Which consumers use them and which parts can be revoked? |
| SCIM | Sync healthy and errors handled properly? |
| SAML certificates | Who monitors and checks before expiration? |

When Audit Trail is enabled, token documentation describes creation, usage, and revocation events for PATs/SATs; SAT activity is attributed to the owning service account. [PAT Audit Trail](https://docs.datadoghq.com/account_management/personal-access-tokens/#audit-trail), [SAT Audit Trail](https://docs.datadoghq.com/account_management/service-access-tokens/#audit-trail)

Good evidence connects three points:

```text
Decision:
Because of duty X, identity Y needs permission Z within scope P.

Change:
Who changed what at which source, when, and with what configuration.

Verification:
Identity Y performs needed tasks and fails
out-of-scope cases defined.
```

There is no need to place full personal histories into permission records. Keep enough detail to explain assignments and confirm status. Secrets are not evidence to store in tickets.

A review report may use statuses: still needed, needs narrowing, needs ownership transfer, needs revocation, or insufficient information. These are lesson management conventions, not Datadog UI labels.

## 18. Diagnose Errors at the Right Layer

When access breaks or automation stops, pinpoint the failing layer before changing permissions.

| Symptom | What to Check |
| --- | --- |
| Cannot sign in via SSO | IdP assignment, organization, metadata, certificate, login method |
| Authenticates yet lacks right roles | Actual attributes, mappings, SCIM source, and sync outcome |
| New hire not created | Chosen JIT/SCIM, provisioning errors, connector credentials |
| Manually edited role reverts | Active sync source and precedence order |
| Job stops after employee disabled | Does job use a personal PAT or application key? |
| New token authenticates yet action fails | Scopes, owner permissions, resources, site, and endpoint |
| Report runs yet lacks data | Query scope, data permissions, and output content |
| Revoked in IdP yet Datadog status unclear | Check deprovisioning and target status |
| Service account lacks clear owner | Consumers, ops team, and change history |
| Still fails after certificate renewal | Metadata, relevant IdP app, and actual login flow |

Do not treat an HTTP status code alone as a full diagnosis. Record endpoint, identity, credential ID, timestamp, and shareable error message portions. Do not log headers containing secrets into tickets.

A practical sequence:

1. Confirm whether this is a user or automation.
2. Identify site, organization, and execution identity.
3. Check authentication method or credential type.
4. Confirm account is active and credential valid per configuration.
5. Check role source, memberships, and sync events.
6. Check permissions, scopes, resources, and data restrictions.
7. Run an authorized small action to verify the hypothesis.
8. Record minimal fix and re-test actual work.

Do not assign Admin permissions to bypass diagnostics. Doing so may make one action succeed while hiding the cause and over-privileging beyond duties.

If a connector uses credentials of someone who left, creating another person's credential only shifts the dependency to the next person. Resolve automation identity and ownership.

## 19. Practice Exercises and Completion Record Template

### Exercise A: Distinguish the Mechanisms

Fill in purpose and verification evidence for each row:

| Component | Question to Answer |
| --- | --- |
| SAML | Which identity signs in, via which flow? |
| Role mapping | Which attribute grants which role? |
| JIT | When is the account created, what is the role source? |
| SCIM | Who creates, updates, and deprovisions users? |
| Service account | Which automation uses it, which team owns it? |
| PAT/SAT/application key | Owner, scopes, expiration, and revocation method? |
| API key | Telemetry-sending consumers and manager? |

### Exercise B: Handle a Team Transfer

Linh had role CheckoutMaintainer, transferred to PlatformObserver, yet still can edit the checkout dashboard. List grant paths to check: other roles, mappings, memberships, resource policies, and handover exceptions. Write expected outcomes for old and new permissions before proposing fixes.

### Exercise C: Handover Before Offboarding Date

Use H1, A1, A2, K1, R1, E1 from section 16. Build a plan with owners for each component. Specify which tasks must finish before planned disabling and which must be verified afterward. Add a branch for urgent revocation.

### Exercise D: Rotate a Credential

Prepare a consumer ledger for a mock job; choose identity and credential matching integration capabilities, scopes, and appropriate expiration. Write success verification criteria and how to confirm the old credential is no longer used. Do not create or publish real secrets for the exercise.

### Record Template

```text
EVENT
Onboarding / role transfer / offboarding / credential rotation / automation retirement

SCOPE
Relevant organization, site, users, or service accounts

NEEDS
Tasks to perform and permissions to revoke

MANAGEMENT SOURCE
IdP, SAML mapping, SCIM, or selected workflow

TARGET STATE
Roles, memberships, login method, resource, and data access

DEPENDENCIES
Jobs, connectors, credential IDs, secret storage, owners

CHANGES
Who executed, where changed, timestamp, and scope

VERIFICATION
Expected and actual for permitted cases
Expected and actual for out-of-scope cases
Login or API outcomes
Operational task outcomes

REMAINING
Gaps, handlers, and update milestones
```

Someone completing this lesson must distinguish "revocation requested," "changed at source," "updated in Datadog," and "effective permissions verified." For automation, add "valid work still runs under target identity."

## 20. Reference Documentation

Official pages to verify current features and behavior:

- [Single Sign On With SAML](https://docs.datadoghq.com/account_management/saml/): login, assertions, and JIT.
- [Configuring SAML](https://docs.datadoghq.com/account_management/saml/configuration/): metadata and IdP setup.
- [SAML Group Mapping](https://docs.datadoghq.com/account_management/saml/mapping/): role and team mappings.
- [Configuring Login Methods](https://docs.datadoghq.com/account_management/login_methods/): default methods and overrides.
- [User Provisioning with SCIM](https://docs.datadoghq.com/account_management/scim/): provisioning source and connector credentials.
- [User Management](https://docs.datadoghq.com/account_management/users/): user management and effects of disabling.
- [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/): automation identities.
- [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/): personal tokens with scopes and expiration.
- [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/): service account tokens.
- [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/): keys, scopes, and user lifecycle impact.
- [Renewing SAML Certificates](https://docs.datadoghq.com/account_management/saml/renewing/): renewal and SSO verification.

Save access requirements, management sources, execution identities, related credentials, and target-state evidence. This record helps revoke personal permissions cleanly, keep valid automation running, and preserve system investigation capability throughout the operational lifecycle.
