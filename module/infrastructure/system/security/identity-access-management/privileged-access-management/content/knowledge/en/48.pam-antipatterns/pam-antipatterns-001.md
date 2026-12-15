# Sharing admin accounts

## 1. What is this anti-pattern?

Sharing admin accounts is the practice of multiple people using the same high-privilege identity to administer systems while the system cannot maintain a sufficiently reliable link between each action and the individual who performed it. A familiar example is an entire operations team logging in with `admin-prod`, sharing a server's `root` password, or sharing a single SSH key to access an administrative account.

The issue is not merely whether the password is strong enough. A well-protected credential can still represent too many people, be used across too many tasks, and carry privileges beyond actual need. In that case, the question "which account did it?" may have an answer, but "who did it, what were they allowed to do, in which session, and why?" remains unanswered.

In Privileged Access Management, or PAM, the goal is to control the full access lifecycle: identifying the subject, granting the right privileges, limiting duration, protecting credentials, observing sessions, revoking access, and retaining evidence. Unmanaged shared admin accounts weaken multiple links at the same time.

Two situations need to be distinguished:

- **Sharing login identities:** multiple people know the same password or hold the same key, log in directly, and appear under one name on the target system. This is the anti-pattern under consideration.
- **Using a target technical account through PAM:** each person logs into PAM with an individual identity; PAM authenticates, checks permissions, and creates an identity-bound session before connecting to a shared technical account on the target. This approach can serve as a compensating control for legacy systems, but direct access paths must still be controlled and the traceability limitations of the target system must be recognized.

These two situations should not be treated as equivalent just because the target logs show the name `administrator`.

## 2. Why do operations teams easily fall into this practice?

A shared account often starts from a reasonable need: rapid deployment, after-hours incident response, avoiding provisioning accounts across many machines, or working with devices that only support a single administrative account. The anti-pattern forms when a temporary workaround becomes the long-term default with no owner and no end condition.

Some common symptoms include:

- Administrative passwords sent via chat, email, or written in shared documents.
- A single private SSH key copied across the whole team, including vendors.
- New hires receive the credential as soon as they join the team; departing members are only removed from chat groups.
- The shared account has privileges across both test and production environments.
- Deployment pipelines use the same account as interactive administrators.
- After an incident, an emergency credential continues to be used for day-to-day work.
- When asked who is responsible for a given usage, the team can only identify an on-call shift or responsible group.

This practice reduces upfront provisioning effort, but shifts the cost to incident investigation, access revocation, auditing, and handling disruptions later on.

## 3. A typical scenario

The operations team of an online learning platform has six members. All of them use the `admin-prod` account to modify service configurations, view logs, and maintain servers. The password sits in a secrets vault, but every member can retrieve it in plaintext. The same credential is also configured in a legacy deployment tool.

At 14:07, a configuration change takes down the login service. Logs on the server show:

```text
14:02:10 login_success account=admin-prod source=10.20.0.15
14:07:43 config_updated account=admin-prod resource=auth-service
14:08:12 service_restarted account=admin-prod resource=auth-service
```

The address `10.20.0.15` is a shared jump host. Three engineers have sessions open, and the deployment tool also ran during the same timeframe. The team cannot conclude which person made the change solely from the account name and source address.

The secrets vault has a record: "Lan retrieved the password at 13:55". That evidence only proves a credential retrieval event. It does not by itself prove Lan performed the action at 14:07, because the credential could have been copied, used beforehand, or reused by an automated system.

The scenario exposes three distinct gaps:

1. Human identities are not separated from automation identities.
2. Authentication events, authorization grants, access sessions, and target actions are not reliably linked.
3. The account is not scoped by task or time, leaving multiple subjects holding broad impact capability simultaneously.

During an investigation, the goal is to reconstruct events using evidence, not to speculate or assign blame simply because someone had access.

## 4. Core risks

### 4.1. Loss of action attribution

Systems typically record the authenticated account identity. If multiple people use the same account, that information is insufficient to distinguish who performed an action.

A useful audit trail needs to answer:

- Who authenticated initially using an individual identity?
- Who or what mechanism approved the access?
- Which resources and tasks does the privilege apply to?
- Which session was opened, and at what time?
- Which actions occurred within that session or corresponding API calls?
- Are there any access paths bypassing the control mechanism?

Even an individual account does not provide an absolute guarantee that a human directly performed an action: a device or session can be hijacked. However, separate identities paired with authentication, session management, and correlated evidence provide a much stronger basis for investigation than unmanaged shared accounts.

### 4.2. Privileges granted to match the person needing the most

When an entire team uses the same account, the account's permissions must usually satisfy the broadest task of any single member. Someone who only needs to view logs also receives the ability to edit configurations, change permissions, or administer data.

This is why the principle of least privilege becomes difficult to enforce. Instead of granting access by task, the organization grants everyone capabilities equivalent to the person with the highest requirement.

Naming the account `support-admin` does not make its permissions narrower. Effective permissions must be checked on the target system, including permissions gained through groups, roles, delegation, and privilege escalation paths.

### 4.3. Revoking one person becomes a change for the whole team

If a person knows a shared password, locking their personal account in the identity system may not block direct login with the shared account.

Proper revocation may require changing passwords, replacing keys, removing copies, blocking network paths, and terminating related sessions. If the credential is also used by applications or pipelines, changing it hastily can cause outages.

Consequently, a single member's offboarding can turn into a disruptive change affecting the entire team and production services.

### 4.4. Blast radius of a compromised credential is too large

A credential with broad privileges used across multiple systems increases the blast radius when exposed. An attacker who obtains the credential can appear under the same identity as a legitimate operator, making anomalous behavior harder to distinguish.

Credential rotation helps limit the usable lifetime of an old credential when the target system genuinely invalidates it. However, changing a password does not automatically terminate all open sessions, revoke all issued tokens, or invalidate all independent keys.

Credentials, sessions, tokens, and related authentication mechanisms must be managed separately according to each system's behavior.

### 4.5. Growing hidden coupling between humans and machines

A shared account can be used simultaneously for manual operations, scheduled jobs, and integrations. When that happens, the team cannot be certain which parties still depend on the credential.

Consequences typically surface when:

- Changing the password breaks background tasks.
- Enabling interactive authentication requirements stops automation from running.
- Disabling the account during an incident cuts off legitimate operational paths as well.
- Relaxing policies for a pipeline inadvertently expands privileges for interactive users.

Workload identities need to be managed with their own lifecycle, rather than reusing human accounts or receiving exceptions just to keep a shared account working.

## 5. Distinguishing similar-looking models

| Model | Distinguishable identity | Main limitation | Remediation direction |
|---|---|---|---|
| Multiple people log in directly using the same admin and same password | Only the target account is visible | Hard to attribute, revoke, and scope per person | Move to individual identities and elevation controls |
| Personal accounts belonging to a shared admin group | Individual identity per person | Overly broad standing administrative privileges may still exist | Restrict roles, scope, and duration |
| Each person enters PAM with an individual identity; PAM opens a session to a shared target account | Identity chain exists at the PAM layer if configured and logged completely | Target logs may not distinguish individuals; bypass paths break the chain | Isolate access paths, protect evidence, and control sessions |
| One workload uses a dedicated service account | Workload is identifiable | Long-lived credentials, ownership, or permissions may lack control | Manage machine identity, grant appropriate privileges, and rotate |
| Multiple unrelated workloads share one service account | Only the workload group is identifiable | Hard to revoke per application and pinpoint change sources | Separate identities along application, environment, and responsibility boundaries |

A shared administrative group is not synonymous with a shared account. Groups can be a sound way to manage roles if each member still authenticates with an individual identity and privileges are properly scoped.

Conversely, creating multiple personally named accounts while allowing everyone to know each other's passwords retains the exact nature of identity sharing.

## 6. Target access model to aim for

Prioritize designing an access chain in which the requester's identity is preserved throughout authorization and task execution.

```mermaid
flowchart LR
    A["User with individual identity"] --> B["Authentication and condition checks"]
    B --> C["PAM: request, approval, scope, duration"]
    C --> D["Identity-bound administrative session"]
    D --> E["Target system"]
    C --> F["Authorization evidence"]
    D --> G["Session evidence"]
    E --> H["Action logs"]
```

The diagram illustrates control layers and does not require every system to share the exact same implementation. What must be preserved is the ability to correlate evidence across layers.

### 6.1. Individual identity at the entry point

Each person uses a separate identity and an authentication method commensurate with the privilege level. Do not share authentication factors or PAM login sessions.

Regular accounts and administrative accounts or roles should have clear boundaries. This boundary helps avoid carrying privileges into everyday activities and enables enforcing appropriate policies for sensitive access.

### 6.2. Task-scoped and time-bound privileges

Access rights should reflect the actual resource, environment, actions, and duration required.

Two complementary concepts:

- **JIT, Just-in-Time access:** privileged capabilities are activated only for the duration needed to perform the task.
- **JEA, Just Enough Administration:** restricts the permitted operations rather than exposing the full administrative environment.

A short JIT window can still be too risky if it grants full control across all machines. A narrow set of operations is also insufficient if the permissions persist indefinitely when no longer needed.

Not every task requires manual approval. Pre-approved policies can be used for clearly scoped tasks, while stricter workflows apply to sensitive operations. Decisions must be risk-based and backed by evidence.

### 6.3. Prefer not disclosing credentials to the user

Where supported by the system, PAM can broker sessions or issue short-lived credentials without letting the user view the target administrative password.

This reduces opportunities to copy and reuse credentials outside controlled flows. It does not eliminate the risk of an already authorized session: the user or an adversary hijacking the session can still perform whatever actions the session permits.

Therefore, credential protection must be paired with session limits and effective permission boundaries.

### 6.4. Constraining access paths

If the same credential allows direct login from a personal workstation, the PAM layer can be bypassed. Inventory and control SSH, RDP, web interfaces, administrative APIs, consoles, and relevant out-of-band access methods.

Network path restrictions must align with architecture and recovery requirements. Do not close legacy access paths before testing the new administrative path and approved emergency paths.

## 7. When a legacy system only supports a single admin account

Some systems do not support personal accounts, granular roles, or federated identities. Do not mask this limitation by claiming that putting the password in a vault completely solves the problem.

A compensating design should address the following points:

1. Each person authenticates to PAM with an individual identity.
2. Permission to open a session is bound to a specific resource, purpose, and duration.
3. The target credential is protected, disclosure is restricted, and it is rotated according to supported capabilities.
4. Normal administrative access paths are forced through the control layer.
5. Sessions carry an identifier linking them to the requester, authorization decision, and target resource.
6. Evidence is stored where target privileged users cannot easily modify or delete it.
7. Operations outside observed channels, such as dedicated consoles or alternative APIs, receive additional controls.
8. Exceptions have an accountable owner, an applicability boundary, and a review date.

If multiple concurrent sessions run under one target account, attributing individual changes may be limited. Evaluate whether the system records sufficient session, connection, or correlation identifiers. In some cases, limiting concurrent sessions helps reduce ambiguity, though it does not replace proper evidence design.

Recording a session does not automatically cover every action either. Work can continue via background processes, scheduled tasks, or tokens created during the session. The observability limits of the monitored channel must be understood.

Exceptions for legacy systems should come with a plan to reduce dependency or upgrade, rather than becoming an excuse to extend shared accounts to systems that already support stronger controls.

## 8. What evidence helps traceability?

A password retrieval event, a login record, and a video recording answer different questions. They need to be combined into a correlatable chain of events.

The example below is an illustrative log, not a mandatory schema for any specific product:

```text
event=access_requested request_id=REQ-1042 actor_id=usr-lan
target_id=prod-auth-02 purpose_ref=CHG-1842 requested_role=config-operator

event=access_granted request_id=REQ-1042 decision_id=DEC-205
policy_id=POL-17 valid_from=2026-01-15T07:00:00Z valid_until=2026-01-15T07:30:00Z

event=session_started request_id=REQ-1042 session_id=SES-883
actor_id=usr-lan target_id=prod-auth-02 target_account=admin-prod

event=target_action session_id=SES-883 target_event_id=EVT-9021
action=config-update resource=auth-service result=success

event=session_ended session_id=SES-883 reason=completed
```

The `session_id` field in a target event is only valuable if there is a reliable mechanism to generate and correlate it. Do not arbitrarily stamp a session ID into aggregated logs and treat it as proof that the target system confirmed the action's origin.

If the target does not support correlation IDs, it may be necessary to combine timestamps, connection IDs, proxy logs, and session evidence. When this data is insufficient to distinguish sessions, investigation conclusions must explicitly state the level of uncertainty.

The evidence chain should include:

- Stable identifiers for users and workloads, not just mutable display names.
- Authentication results, authorization decisions, and applied policies.
- Target resources, accounts, or roles, along with start and end times.
- Links to change requests or incidents when required by process.
- Significant actions, outcomes, and indicators of evidence collection gaps.
- Credential disclosure events, emergency path usage, and access revocation.

Involved systems must synchronize time and record time zones clearly. Retention policies, read access permissions, and integrity protection must match operational and investigative needs.

Do not log passwords, private keys, tokens, or recovery secrets. Session recordings can also inadvertently capture secrets and sensitive data; restrict read permissions and handle them according to appropriate policies.

## 9. Roadmap to eliminate shared admin accounts

### Step 1: Inventory actual usage

For each account, determine:

- Accessible systems and environments.
- Effective permissions and accountable owner.
- People, applications, tools, and vendors currently using it.
- Where credentials are stored and what other authentication methods still exist.
- Normal, out-of-band, and emergency access paths.
- Support capabilities for individual accounts, privilege elevation, temporary credentials, and logging.
- Impact if credentials change or the account is locked.

The inventory must distinguish verified facts from assumptions. "Probably only the ops team uses it" is not enough to decide on rotating a production credential.

### Step 2: Separate human users from automation

Create appropriate identities for each workload and define necessary permissions before revoking the shared credential. Do not simply move a pipeline onto an engineer's personal account.

Prefer short-lived credential issuance or machine identities supported by the infrastructure. If long-lived secrets remain necessary, establish clear ownership, permission scope, secure storage, and a rotation process.

After cutover, verify both success paths and failure cases where the workload is no longer allowed access. A pipeline that still runs with the old credential indicates the dependency has not been completely removed.

### Step 3: Design human permissions by task

Separate needs such as viewing logs, restarting services, editing configurations, administering data, and managing identities.

Grant minimal task-based capabilities and verify on the target system. Avoid creating dozens of personal accounts only to grant all of them full standing admin privileges just to change the login name.

### Step 4: Pilot the new access flow

Select a well-scoped group of systems. Test:

- Authorized users can complete their assigned tasks.
- Unauthorized users cannot open sessions or elevate privileges.
- Upon expiration, permissions and sessions are handled according to policy.
- Logs can trace from the requester to sample actions.
- Disconnections or component failures are handled as designed.
- Emergency paths work and leave the required evidence.

Measure operation times and friction points to improve the operational workflow. If the new flow is too cumbersome, users have an incentive to keep bypass paths.

### Step 5: Cut over and revoke legacy paths

Schedule changes appropriately, migrate identified dependencies, and then disable old credentials and access paths as planned.

Revocation must cover passwords, SSH keys, tokens, open sessions, and other relevant authentication mechanisms. Simply deleting a record in a secrets vault does not prove the credential is invalidated on the target.

Rollback plans must have trigger conditions, a decision-maker, a time limit, and a logging method. If temporary access must be restored, manage it through an approved exception or emergency flow rather than broadly re-sharing the credential.

### Step 6: Post-cutover evaluation

Monitor legacy account usage, denials, and operational tasks encountering obstacles. Test offboarding, role changes, and incident revocation.

Only close the work item when evidence confirms the new access path works, old paths are revoked within the committed scope, and remaining exceptions have accountable owners.

## 10. Handling emergency access without reverting to old habits

Emergency access, or break-glass, serves scenarios where normal controlled flows cannot meet defined recovery needs. It should not become a faster login shortcut for daily work.

A practical design needs to clarify:

- Under what circumstances it may be used and who is responsible for activation.
- How the recovery credential or mechanism is protected.
- How scope, duration, and the number of eligible users are limited.
- How notifications are sent and how recipients and reasons for use are recorded.
- How evidence is preserved when part of the PAM or identity infrastructure is disrupted.
- How sessions are revoked, exposed credentials invalidated, and post-incident reviews conducted.

If a shared emergency credential is used, acknowledge target traceability limits and strengthen evidence at the issuance process. Do not automatically treat unsealing or checking out a credential as definitive proof for every subsequent action.

After drills or real use, check the state of credentials and related sessions. Emergency mechanisms must be tested periodically within safe boundaries, rather than discovering they do not work during an actual system outage.

## 11. Fixes that sound reasonable but fall short

### "A long enough password is fine"

Password strength helps resist certain credential-guessing attacks. It does not solve multiple people holding the credential, does not limit individual permissions, and does not clarify action attribution.

### "Putting it in a vault stops sharing"

A vault improves secret storage and issuance. If everyone still retrieves the same plaintext password and logs in directly, the account remains a shared identity.

Both how access occurs after credential issuance and how remaining copies or sessions are handled must be evaluated.

### "MFA is enabled for the shared account"

Multi-factor authentication can strengthen login control, but if multiple people share the same factor or the same authenticated session, individual identity is still missing.

The goal is to authenticate each individual at the entry point and maintain the link to privileged access, not just add a confirmation step for a shared identity.

### "Full session recording tells us who did it"

Recording aids observation, but it is still necessary to know who owns the session, whether the recording is complete, and whether any channels bypass recording. Some background actions or API calls may not appear clearly in screen recordings.

Session evidence must be combined with target logs and authorization events.

### "Changing the password immediately when someone leaves"

This can be part of revocation, but is insufficient if that person still holds tokens, independent keys, or active sessions. Changing the password can also break uninventoried automated tasks.

Revocation must cover all actual access mechanisms while managing dependencies.

### "Ban all shared technical accounts immediately"

Some legacy systems or recovery mechanisms have practical constraints. Deleting accounts before testing alternatives can cause loss of administrative capability.

The approach is to prefer individual identities where possible, apply compensating controls for verified limitations, and manage time-bound exceptions.

## 12. Criteria for evaluating results

Do not measure only the number of accounts onboarded into PAM. Measure how much actual permissions and access paths have changed.

| Evaluation area | Useful evidence |
|---|---|
| Users have individual identities at entry | Provisioning lists and personal authentication events |
| Permissions fit the task | Effective roles and test results for allowed and denied actions |
| Access is time-bound | Grant, expiration, revocation events, and session states |
| Legacy paths are controlled | Direct access tests and inventory of administrative channels |
| Changes are traceable | Correlation of request, user, session, and target event |
| Automation is separated | Workload identities and confirmation human credentials are no longer used |
| Exceptions are managed | Owner, boundaries, compensating controls, and review date |

For example, "95% of admin accounts are in the vault" is a metric for credential storage coverage. It does not prove 95% of administrative sessions are tied to individual users or follow least privilege.

Similarly, seeing no direct login logs is not enough to conclude there are no bypass paths if log collection is incomplete. Conclusions must combine inventory, configuration, controlled testing, and observational data.

Operational goals should be defined by verifiable conditions rather than a generic "PAM deployed" label.

## 13. Thought exercise

A team has eight engineers and two vendor personnel. They all use `ops-admin` to manage three production servers. The credential is already in a vault, but users can view the password. A backup job also uses this account. The servers support personal accounts and role-based privilege elevation.

Build a remediation plan using these questions:

1. Which subjects must have their identities separated?
2. What needs to be inventoried before changing the credential?
3. How should permissions for viewing logs, restoring services, and administering backups differ?
4. How do you revoke a vendor engineer without disrupting the backup job?
5. What evidence proves a configuration change belongs to a specific session?
6. What conditions allow closing direct login paths using `ops-admin`?

A suitable approach:

- Assign separate identities to each engineer and vendor; move the backup job to a dedicated workload identity.
- Verify permissions, credentials, keys, tokens, schedules, and all dependencies of `ops-admin`.
- Grant task-based permissions; production change privileges and data recovery privileges are scoped to approved needs.
- Revoke the vendor at the identity and authorization layers, checking remaining sessions or tokens; the backup identity does not depend on that person's account.
- Link authorization decisions, sessions, and target events; acknowledge limitations if the system does not yet support reliable correlation.
- Close old paths only after dependencies have migrated, operational and emergency tests pass, and the old credential is invalidated as planned.

Not every architecture requires replacing every target technical account with personal names. What must be proved is that each subject is identified, permissions are constrained, access paths are controlled, and evidence accurately reflects attribution capability.

## 14. Key takeaways

Shared admin accounts cause multiple people or systems to appear under a single high-privilege identity. The primary consequences are difficulty attributing actions, difficulty enforcing least privilege, and difficulty revoking one subject without affecting others.

The solution needs to combine individual identities, task-based authorization, time limits, credential protection, session management, and correlatable evidence. For legacy systems forced to use a shared target account, PAM is effective only when access paths are constrained and traceability limitations are explicitly stated.

A sound design answers with evidence: who was granted what capability, on which resource, and for how long; through which session did access occur; and what confirms that capability has been revoked.
