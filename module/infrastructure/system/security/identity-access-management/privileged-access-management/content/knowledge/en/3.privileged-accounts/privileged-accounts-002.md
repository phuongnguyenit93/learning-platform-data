# Named admin account

## Lesson objectives

In the **Privileged Accounts** chapter, a named admin account is **an administrative account assigned individually to a specific person**, rather than having multiple people use a shared administrative account.

Within **Privileged Access Management (PAM)**, binding accounts to individuals is the starting point for permission inventory, privilege restriction, credential control, session monitoring, and retaining evidence for audits and incident response. Merely having a username inside the account name is not enough to achieve those goals.

After this lesson, you can:

- Distinguish personal administrative accounts from regular accounts, shared accounts, and service accounts.
- Explain the benefits and limitations of binding an account to a single person.
- Design account, permission, and credential lifecycles according to least privilege and JIT/JEA.
- Identify the evidence needed to link an administrative request to a user and actions on target systems.
- Handle role transfers, offboarding, or suspected account compromise without relying solely on password changes.

## 1. What makes an account a named admin account?

A named admin account needs at least three characteristics:

1. **A clearly assigned user:** at any given time, the account is assigned to a specific individual.
2. **Administrative capability:** the account holds permissions or a path to receive permissions to perform administrative operations within the assigned scope.
3. **Managed identity linkage:** the organization can correlate the account with a personnel record, sponsor, and access lifecycle.

For example, an engineer may be issued two accounts:

| Illustrative account | Purpose | Expected permissions |
| --- | --- | --- |
| `engineer-a` | Daily work | Email, documents, and regular tools |
| `engineer-a-admin` | Assigned administrative tasks | Only appropriate administrative capabilities, potentially granted for a limited duration |

The `-admin` suffix only helps identify purpose. An account bearing an individual's name whose password is known by the entire team is still being used as a shared account. Conversely, a display name does not necessarily have to contain a full real name if the system maintains a stable identifier and reliable individual mapping.

A personal administrative account also does not necessarily carry standing high privileges. It can exist long-term while receiving administrative roles only when a task exists and granting conditions are met.

## 2. Distinguishing from other account types

| Account type | Subject or usage pattern | Key distinction |
| --- | --- | --- |
| Individual regular account | One person performing daily work | Does not require administrative permissions by default |
| Named admin account | One individual performing administrative tasks | Has clear individual linkage and administrative purpose |
| Shared admin account | Multiple people using one technical principal | Requires additional mechanisms to link each usage to the actual person |
| Built-in account | System-created account for initial administration or special functions | Management depends on platform; not inherently an individual account |
| Service or workload account | Software executing automated jobs | Requires an owner, but must not be equated with a human logging in |
| Emergency account | Used under defined recovery or incident conditions | Has separate access procedures, alerts, and review; may be personal or technical depending on design |

These categories may overlap by purpose, but they should not be conflated. A personal administrative account should not become the credential running a service simply because that person currently oversees the application.

If an automated job uses a DBA's or engineer's account, revoking it when that person transfers roles will easily disrupt the job. At the same time, logs bearing a person's name can no longer distinguish human actions from automated actions.

## 3. Main benefits: per-person permission governance and accountability

### 3.1. Can be granted and revoked independently

When each person has their own account, one person's permissions can be changed without reissuing the same credential to the whole team.

Example:

- Person A administers only application A.
- Person B administers only the test environment.
- Person C is granted production permissions for a defined task.

Each person has a separate scope and duration. When one person's need ends, there is no need to prolong their access just to avoid impacting others.

### 3.2. Supports linking actions to identities

Logs on target systems can record the individual principal of the actor. When correlated with authentication, access requests, and sessions, this evidence aids investigation more clearly than an unmapped shared account.

However:

> Logs bearing a person's name prove the system recorded that account; by themselves they do not prove that person directly performed every action.

Stolen credentials, hijacked sessions, compromised administrative workstations, or account sharing can all distort inferences about the actual actor.

### 3.3. Supports periodic permission reviews

Managers or resource owners can be asked to confirm:

- Does this person still perform administrative duties?
- Are permissions in each environment still necessary?
- Are there tasks that only require temporary permissions?
- Are there inherited permissions or self-elevation paths that have not been reviewed?

The fact that an account has existed for a long time is not evidence that its current permissions remain appropriate.

## 4. Limitations to understand from the outset

### 4.1. Having an individual name does not make permissions minimal

An individual account holding organization-wide administrative permissions still has a huge blast radius. If compromised, an attacker can exercise that full set of capabilities within whatever limits the system permits.

Effective permissions must be checked, not just checking that "everyone has their own account".

### 4.2. Having separate accounts does not prevent sharing

Users can share passwords, keys, tokens, or an open session. Copies of credentials can appear in admin tools, connection files, or notes.

Authentication mechanisms, secret management, device protection, and anomalous usage detection must enforce the non-sharing principle. Written policy alone is not enough.

### 4.3. Separating two accounts does not necessarily isolate all compromise paths

If a regular account can self-reset administrative credentials, manage all authentication factors of the administrative account, or control the device holding an administrative session, account separation may fail to achieve the desired isolation.

Dependencies must be examined:

- Identity provider and recovery mechanisms.
- Devices, browsers, and where sessions are stored.
- People or groups authorized to assist with account resets.
- Permissions to modify administrative authorization policies.
- Where credentials and keys are synchronized or backed up.

The degree of separation must be designed based on risk, not inferred merely from having two login names.

## 5. Identity design and naming conventions

### 5.1. Use stable identifiers for mapping

Usernames and display names can change. Therefore, there should be a stable personal identifier in the identity management system linked to corresponding administrative accounts.

A management record may include:

| Information field | Purpose |
| --- | --- |
| Stable personal identifier | Correlate to the right person across renames or department transfers |
| Administrative account identifier | Identify the specific principal in the management or target system |
| Purpose | State the assigned administrative work |
| Manager or sponsor | Confirm employment relationship and conditions to retain access |
| Permission or resource owner | Confirm appropriate permission scope |
| Status and review date | Track lifecycle, expiration, and exceptions |
| Evidence sources | Point to where requests, authentication, sessions, and audits are linked |

Do not record passwords, tokens, or private keys in the inventory.

### 5.2. Do not reuse a departed person's account for a new person

Renaming an old account and handing it to someone else causes one principal to be used by multiple people over time and creates difficulty when reading history.

Issue an appropriate account for the new person, process the old account through its lifecycle, and preserve necessary historical mappings. If system limitations force an exception, explicitly record the assignment timestamp and assignee, while protecting prior evidence.

### 5.3. Naming is only a supporting tool

Naming conventions can help identify administrative accounts, environments, or areas of responsibility. However:

- Do not treat a naming suffix as an authorization mechanism.
- Do not use account names instead of stable identifiers in every reconciliation check.
- Do not put unnecessary personal information into the name.
- Do not assume identical names across two systems represent the same identity.

## 6. Granting permissions under least privilege, JIT, and JEA

### 6.1. Start from the task

Replace the request "grant production admin" with a concrete request:

> The operator needs to restart application A's service on production to resolve an identified incident, within an acceptable time window.

From there, evaluate:

- Which resources need access?
- Which actions need to be performed?
- Is reading sensitive data required?
- Is granting permissions to others required?
- Can the job be completed using a narrower role or interface?

Least privilege must consider direct permissions, inherited permissions, and the ability to modify components running with higher privileges.

### 6.2. JIT limits how long permissions are held

Just-in-Time can allow a personal administrative account to receive a role when a task exists, then revoke it after a duration or when the work finishes.

Distinguish between:

- How long the account exists.
- How long eligibility to request permissions exists.
- How long granted permissions remain effective.
- How long credentials and sessions derived from that grant remain usable.

An account that exists long-term but holds no strong permissions outside tasks differs from an account holding standing strong permissions.

If a user can always self-activate a broad administrative role without adequate conditions, a short duration per grant may not meaningfully reduce permission usability.

### 6.3. JEA limits the action set

Just Enough Administration is the principle of restricting administrative capability to exact need. Mechanisms may include narrow roles, API policies, restricted admin tools, or system-constrained tasks.

Allowing a single service restart differs from granting full-host administrative permissions. However, a tool labeled "maintenance only" can still create a broad execution path if it accepts arbitrary commands or allows editing code that runs with high privileges.

The practical capabilities of the allowed action set must be tested. Do not assume all platforms provide a feature with the same JEA name or the same enforcement behavior.

### 6.4. Controlling delegation and persistent permissions after the task

While holding permissions, an account might create additional accounts, keys, tokens, trust relationships, or tasks if the role allows it.

Revoking the initial role does not automatically remove those changes. For tasks involving permissions to grant further access, limit, monitor, and review resulting changes appropriately.

## 7. Protecting credentials and access paths

### 7.1. Authentication appropriate for administrative activity

Human administrative flows should use strong authentication commensurate with risk. Where the platform supports it, choose methods that reduce the risk of credential exposure or theft via phishing/spoofing.

Examine the entire authentication path:

- Signing into the identity provider.
- Activating or requesting the administrative role.
- Opening the connection to the target system.
- Recovering the account and replacing authentication factors.
- Using emergency paths or legacy tools.

A well-protected normal flow can still be weakened by a recovery path or a direct login path using another credential.

### 7.2. Vault and secret distribution

If the target system requires a long-lived password or key, a vault can support storage, access control, rotation, and retaining usage evidence.

Clarify:

- Does the user see the credential, or does a tool use the credential on their behalf?
- Who has permission to retrieve, modify, or change secret management policies?
- Can the credential be used directly outside PAM?
- After retrieval, where do copies reside?
- When compromise is suspected, what gets revoked and how is the result verified?

A named admin account is not forced to use a single vault type or authentication method. The design must match the target system and actual access paths.

### 7.3. Rotation and revocation

Periodic password changes do not replace emergency handling when signs of credential exposure appear.

One account may simultaneously hold passwords, keys, tokens, certificates, or active sessions. Each type must be managed according to system capabilities. Changing one credential does not automatically revoke all other authentication means.

If a named admin account is being used by an automated job, identify and separate that dependency before treating rotation as something affecting only an individual. Automated tasks should have their own appropriate identity and permissions.

### 7.4. Protecting the administrative context

Administrative activity should be performed from devices and tools meeting appropriate control requirements. Activities like reading email, browsing untrusted content, or running unapproved code can increase risk to administrative sessions if sharing the same context.

Separation levels may include separate accounts, tool profiles, sessions, or dedicated devices depending on risk. Merely opening a separate login window does not guarantee isolation if the same underlying environment is already compromised.

## 8. Usage flow of a named admin account

The following example describes a hypothetical task: engineer A needs to restart application A's service.

```text
Personal identity authenticated
              |
              v
Request permissions for specific task and resource
              |
              v
Condition check and access grant decision
              |
              v
Personal admin account receives limited permission set
              |
              v
Open session and perform permitted action
              |
              v
Complete work, handle session, and revoke permissions
              |
              v
Correlate evidence and review exceptions
```

A request description might look like this. This is an **intent-level example, not a deployment configuration for a specific product**:

```yaml
access_request:
  person_id: person-example-104
  admin_principal: engineer-a-admin
  reason: incident-example-52

scope:
  environment: production
  resource: application-a
  capability: restart-application-service

lifecycle:
  grant: task-bound
  expiry: explicit
  session_end: governed-by-target-system-policy

evidence:
  correlate:
    - request-id
    - personal-subject-id
    - admin-principal-id
    - target-session-id
    - action-result
```

During implementation, verify that the system actually enforces that scope. Having a form state "restart service" does not restrict the user if the granted role still permits administering all resources.

## 9. Session monitoring and building accountability evidence

A useful evidence chain must link:

| Stage | Content to establish |
| --- | --- |
| Identification | Assigned user and stable personal identifier |
| Request | Task, justification, scope, duration, and decision |
| Authentication | Authenticated subject, method, and appropriate context |
| Authorization | Administrative account, role, resource, duration |
| Usage | Session, actions, targets, results, and changes |
| Termination | Permission revocation, session handling, exceptions, or incidents |

### When the target system has individual accounts

Audits should record the individual principal, yet still cross-check against access requests and sessions. This helps distinguish authorized operations from using permissions outside the task.

### When the target system only supports shared technical accounts

Personal identities can be used on the PAM or gateway side and each session mapped to the target account. In that case, accountability value depends on:

- Reliability of mapping the user to the session.
- Ability to prevent or detect direct out-of-band access paths.
- Audit quality at the target system.
- Protection of logs and correlation identifiers.

A shared target account should not be called a personal account simply because users log into PAM with individual accounts. Both identity layers must be described accurately.

### Limitations of session recording

Video/session recording can assist review of an interactive session, but does not necessarily capture APIs, background connections, or other tools completely. Choose audit sources appropriate to the protocol and system.

Recordings may contain sensitive data. Restrict viewing permissions, protect against unauthorized modification or deletion, and avoid capturing full credentials. User labels self-reported by clients should not be treated as independent authentication evidence if they can be spoofed.

## 10. Lifecycle: provisioning, role transfer, and offboarding

### 10.1. Provisioning

A workflow may include:

1. Verify the assignee and employment relationship.
2. Confirm administrative task, resources, and permission owner.
3. Create or link the account according to naming/identification rules.
4. Configure authentication, recovery, and access flows.
5. Grant minimal permissions or task-based eligibility conditions.
6. Record audit sources and revocation mechanisms.
7. Confirm the account functions properly within the assigned scope.

Creating an account and granting permissions are two decisions that must be distinguished. Having an account does not mean receiving all administrative permissions by default.

### 10.2. Role transfer

When a person changes teams or responsibilities, review old permissions before adding new ones.

A common risk is privilege creep: a user accumulates permissions from multiple previous roles because each transfer only adds permissions. Check groups, inherited permissions, local accounts, and activation eligibility—not just one prominent role.

### 10.3. Contractors or fixed-term personnel

Require a sponsor, purpose, and end or review date. Renewals must tie to ongoing need, avoiding keeping accounts active indefinitely simply because a contract was once opened.

### 10.4. Offboarding or end of need

Revocation procedures must also check:

- Central accounts and unsynchronized target accounts.
- Groups, roles, and activation-eligible permissions.
- Related credentials, tokens, keys, and certificates.
- Open sessions and connections from administrative tools.
- Secret management permissions, policies, and trust relationships.
- Tasks or resources dependent on the account.
- Historical mappings needed for investigations.

Disabling a central account may not automatically handle every credential or session on other systems. Verification must follow each actual access path.

## 11. Permission expiration does not always mean session expiration

Someone granted permissions for a limited time window may have opened a session, obtained a token, or retrieved a credential before expiration.

When designing revocation, answer:

1. Can new permission requests be blocked?
2. Are already-issued credentials still valid?
3. Can sessions at the target continue executing operations?
4. When does the target system evaluate the revoked role?
5. Were new permissions, accounts, or credentials created during the task?

Behavior is platform-dependent. Do not assume deleting a request record in PAM, changing a password, or revoking a role will terminate all existing activity.

Session handling must also consider operational impact. Terminating a session can disrupt running transactions or tasks. Procedures need handling suited to risk and urgency, rather than only showing a "revoked" state on the management side.

## 12. When a personal administrative account is suspected compromised

Suppose audit logs record `engineer-a-admin` modifying a policy outside an approved task.

A handling direction:

1. **Correlate evidence.** Check access requests, authentication events, source context, sessions, and actions.
2. **Restrict further access.** Block or narrow authorization paths, connections, and related principals according to incident severity.
3. **Handle credentials and sessions.** Revoke each type appropriately; inspect existing sessions.
4. **Check resulting changes.** Look for permissions, accounts, tokens, keys, or configurations created or modified within the suspected window.
5. **Examine the compromised context.** Devices, identity providers, recovery mechanisms, or admin tools may be involved.
6. **Preserve evidence and recover.** Retain required data, fix root causes, and restore appropriate permissions from a trusted context.

Do not immediately conclude the assigned person intentionally performed the action. The account name is one investigative link that must be corroborated with other sources.

Changing the password and reopening permissions while the device or session remains compromised can allow the new credential to continue being abused.

## 13. Self-assessment scenario

A team replaced a shared administrative account with four individually named accounts. However:

- All four accounts hold standing full-production administrative permissions.
- Credentials are stored in a vault entry that the entire team can retrieve.
- A deployment job uses the team lead's account.
- Users can connect directly outside the gateway.
- Logs are kept only on the server that these same accounts also administer.
- The team believes they have completed PAM because each account bears a person's name.

### Analysis

**Individualization only at the naming level:** shared credentials via the vault undermine the assumption of one person using one account.

**Unbounded scope and duration:** everyone holds standing broad permissions even though tasks may differ.

**Mixing humans and automation:** job actions may be interpreted as the team lead's actions; revoking the personal account also disrupts deployments.

**Incomplete access paths:** the gateway does not ensure visibility into all activity if the same credentials can still be used directly.

**Evidence easily tampered with:** target system administrative permissions may affect local logs depending on protection configuration.

### Improvement direction

- Bind accounts and authentication factors to each individual per appropriate design.
- Separate an identity for the deployment job.
- Narrow permissions by task, application, and environment.
- Apply time-bound permissions where appropriate, accompanied by session handling.
- Control direct access paths and exceptions.
- Correlate requests, authentication, principals, sessions, and audits.
- Protect evidence within an appropriate administrative domain with controlled access.
- Review lifecycle and revocation procedures when users transfer roles or leave.

There is no need to create more account names if the new accounts still share credentials, permissions, and usage paths as before. The control boundaries themselves must be fixed.

## 14. Key takeaways

- A named admin account is an administrative account bound to a specific individual, with managed identity linkage and lifecycle.
- Individual accounts support per-person provisioning, revocation, and investigation; they do not automatically guarantee least privilege or prove who directly operated the keyboard.
- Regular work, administration, and automation purposes must be separated; also evaluate authentication, recovery, and device dependencies.
- JIT limits duration, JEA limits actions, and vaulting/rotation manage credentials; mechanisms must be verified inside target systems.
- Permissions, credentials, and sessions have different lifecycles. Revocation must handle each layer properly and check resulting permissions.
- Evidence must clearly answer: **which person, which admin account, what permissions, on which resources, for which task, what was done, and how permissions ended**.