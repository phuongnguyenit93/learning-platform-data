# Separating Admin and User Accounts

## 1. Why Does One Person Need Two Accounts?

An engineer may reply to email, read documents, and attend meetings while also administering servers or modifying access policies. These activities belong to the same person, yet should not always carry the same level of privilege.

If a daily-use account simultaneously holds administrative permissions, an ordinary action—opening an attachment, signing into a phishing site, or installing a browser extension—can become the starting point for privilege abuse. The issue is not only password strength: malware can leverage signed-in sessions, existing tokens, or pre-assigned account permissions.

**Separating admin and user accounts** means using distinct accounts for regular activities and administrative activities. Both accounts tie to the same individual for accountability tracing, yet hold different permission sets, access conditions, and work sessions.

For example, engineer Lan has:

- `lan`: reads email, uses collaboration tools, and accesses business applications.
- `lan-admin`: performs authorized administrative tasks within necessary scope.

The goal is making privilege usage an intentional, controlled, and evidenced action rather than the default state throughout the workday.

## 2. Separating Accounts Differs from Renaming Display Names

Two usernames alone are not enough to create meaningful separation. Identities, permissions, authentication credentials, and usage contexts must all be examined.

| Component | User account | Admin account |
|---|---|---|
| Purpose | Regular work | Predefined administrative tasks |
| Permissions | Business permissions per job | Administrative permissions per resource and task |
| Privilege state | No standing administrative permissions | Prefer time-limited permission activation when needed |
| Daily activities | Email, documents, collaboration | Not used for these activities |
| Sign-in conditions | Per general organizational policy | Stricter policies matching resource sensitivity |
| Sessions and tokens | For ordinary applications | Separate sessions, appropriate lifetimes, token-storage controls |
| Auditing | Records regular usage activity | Tied to tasks, permission activations, and actual changes |

If both accounts share passwords, retain standing administrative roles, and log in indiscriminately within the same untrusted environment, protective value drops sharply.

Separation must run across the entire IAM flow: identity provisioning, authentication, authorization, session management, permission revocation, and auditing. A `-admin` suffix aids identification; it does not enforce a security policy by itself.

## 3. Reducing Blast Radius When an Account Is Compromised

### 3.1. With Only One Account

Suppose account `lan` holds permissions to read email and administer production. When an attacker hijacks a suitable session, they can attempt to use existing permissions to alter configurations, create new identities, or grant more permissions.

In this model, low-sensitivity work and highly sensitive permissions sit on one identity. Mistakes during ordinary tasks can lead to consequences far beyond the scope of those tasks.

### 3.2. With a Separate Administrative Account

If `lan` holds no administrative permissions, compromising this account does not automatically yield `lan-admin`'s permissions. Attackers must cross additional boundaries such as separate credentials, device conditions, step-up authentication, or permission-activation workflows.

However, separating accounts does not guarantee an incident on the user account can never affect the admin account. Boundaries can break if:

- Admin sessions are opened on an already-compromised device.
- The user account is allowed to self-reset credentials for the admin account.
- Admin passwords, recovery codes, or keys reside somewhere the user account can read.
- Account-linking or account-switching mechanisms grant privileges without re-evaluating access conditions.
- Administrative tokens are copied into daily-use tools.

Therefore, protect login paths, account recovery paths, and the environment where administration is performed.

## 4. Designing Accounts Around People, Tasks, and Scope

### 4.1. Every Admin Account Must Have an Accountable Subject

Personal administrative accounts must link to an owner. A governance record might show:

```text
Owner: employee-1042
Regular account: lan
Admin account: lan-admin
Eligible scope: application system A
Eligible roles: application-operator
Approver: owner of system A
Next review date: per organization's permission governance cycle
```

This is an example of governance data, not a mandatory format for an IAM product.

Do not replace personal administrative accounts with a shared account whose password everyone knows. Shared accounts make it hard to tell who made changes, who leaked credentials, and whose access to revoke when someone leaves the team.

If a legacy system forces a shared target account, use appropriate intermediary mechanisms to tie each session to the actor, control credential issuance, and preserve evidence. Limitations of the target account still must be documented.

### 4.2. Do Not Assume Admin Accounts Hold Full Permissions

Account separation is only part of least privilege. Someone operating an application does not automatically need to administer identities, edit security policies, or administer every other system.

Permissions can be partitioned along these dimensions:

- **Resources:** only application A or an assigned server group.
- **Environments:** development, staging, and production.
- **Actions:** viewing configs, restarting services, updating configs, or managing permissions.
- **Time:** only during the window for performing the task.
- **Conditions:** policy-compliant admin device, suitable authenticated session, valid change request.

RBAC helps group permissions into job roles. Attribute-based or conditional policies can further constrain usage context. Do not use one overly broad `admin` role as a substitute for identifying actual needs.

### 4.3. Multiple Administrative Boundaries May Be Needed

A single admin account across all systems can still create an overly wide blast radius. Identity platform administration, server administration, and application administration may need separate accounts or session boundaries depending on trust and impact levels.

For instance, an account permitted to alter the central authentication system should not be used to sign into a low-trust test host. If high-privilege credentials are exposed there, separation across tiers loses effectiveness.

Avoid creating many accounts mechanically. Every boundary needs a clear reason, owner, usage workflow, and lifecycle management capability.

## 5. How Should an Administrative Session Proceed?

A sample workflow for a production configuration-change task:

1. Lan uses the user account to receive the request and define the task.
2. The change request specifies system, action, duration, and rollback plan if results fall short.
3. Lan opens an organization-approved administrative environment and signs in with the admin account.
4. The system verifies account status, authentication factor, device conditions, and authorization conditions.
5. The needed role is activated for the defined duration, with approval if policy requires.
6. Lan performs only the task, checks results, and records evidence.
7. When work ends, temporary permissions are revoked and the admin session terminates per system capability.

High-level flow:

```text
User account receives work
                |
                v
Request task and define scope
                |
                v
Admin account signs in within admin environment
                |
                v
Evaluate conditions + activate time-limited permissions
                |
                v
Execute task + record logs
                |
                v
Revoke permissions + end session + close request
```

Account separation does not mean a valid request executes automatically. The user still must authenticate and be authorized for the right action on the right resource at execution time.

SSO can reduce repeated credential prompts, yet switching into an administrative context must satisfy policies dedicated to admin accounts. Never assume an existing user session satisfies all conditions of an admin session.

## 6. Separating Sessions and Authentication Credentials

### 6.1. Protect Authentication Factors and Recovery

Never share passwords between regular and administrative accounts. Admin accounts need strong authentication commensurate with risk; prefer phishing-resistant methods where infrastructure supports them.

Evaluate the entire recovery chain. For example, if reading the user account's mailbox allows resetting the admin password without extra controls, that mailbox becomes an indirect path to hijack privileges.

Not every organization must issue two distinct physical hardware authenticators to one person. What must be determined is which factors a single incident can compromise, which accounts would be affected, and how recovery workflows are controlled.

### 6.2. Separate Usage Environments by Risk Level

Admin accounts should not be used to read email, browse the regular web, download arbitrary software, or join collaboration tools unrelated to administrative tasks.

Measures can include dedicated administrative environments, controlled administrative workstations, jump hosts, or privileged session-management tools. Specific designs depend on resources and operational models.

A separate browser profile reduces cookie and account mix-ups, yet does not provide isolation equivalent to a dedicated protected device or administrative environment. Malware on the host can affect multiple profiles or sessions.

### 6.3. Manage Tokens, Keys, and Command Sessions

Accounts separated while administrative tokens linger long-term in terminals or developer tools still leave privileges exposed to unintended use.

Examine:

- Which account and role the token represents.
- On which environments the token holds permissions, and for how long it remains valid.
- Whether tools cache credentials or auto-refresh sessions.
- Whether task-completion workflows clear temporary credentials or end sessions as designed.
- Which sessions or tokens can be invalidated during an incident.

Removing a role or locking an account does not always invalidate all issued tokens immediately. Understand each system's mechanisms and combine token lifetimes, session revocation, permission checks at resources, and available controls.

## 7. Permission Separation Example for Application Operations Team

The operations team handles monitoring and restarting application A in production. They have no duties creating new accounts or editing IAM policies.

An illustrative design:

| Account/context | Granted permissions | Conditions and limits |
|---|---|---|
| `lan` | Read docs, create operational requests | No production modification rights |
| `lan-admin` before activation | Sign into admin portal, submit role activation requests | Does not yet hold production operations permissions |
| `lan-admin` with `application-operator` active | View status and restart application A | Time-limited, exact resource, and valid request |
| `lan-admin` after completion | Returns to state without temporary permissions | Verify revocation and handling of remaining sessions |

The pseudocode below illustrates authorization evaluation ideas, not deployment configuration:

```text
allow(request):
    require request.account.type == "ADMIN"
    require request.account.enabled
    require request.session.satisfies_admin_policy
    require active_grant.matches(request.account, "application-operator")
    require active_grant.is_within_validity_period
    require request.resource == "production/application-A"
    require request.action in {"read-status", "restart"}
    require request.change_reference.is_valid
    return true

otherwise:
    return false
```

The username suffix does not appear in the authorization decision. The system must rely on trustworthy identity data and policies. The `account.type` field in the example must also be system-managed rather than taken from a caller-declared value.

If Lan needs to modify IAM policies, the application-operator role does not satisfy that requirement. A separate workflow and permission are needed rather than expanding the existing role for convenience.

## 8. Account Separation Does Not Replace Separation of Duties

**Account separation** focuses on one person using distinct privilege contexts. **Separation of duties** focuses on distributing responsibilities that should not be completed solely by the same person.

For example:

- Lan uses `lan` to create a request and `lan-admin` to apply the change: this is account separation.
- Minh reviews and approves Lan's request before Lan activates permissions: this is a form of separation of duties.

If Lan uses two of their own accounts to both request and self-approve, having two accounts creates no independent approval. Systems must link accounts to the same owner to evaluate such constraints.

The same applies to permission reviews: an admin account owner should not be considered an independent reviewer merely by using their user account to certify their own permissions.

## 9. Managing the Lifecycle of Both Accounts

### 9.1. Provisioning

Administrative accounts need business justification, owner, permission scope, and review mechanisms. Do not automatically provision admin accounts to every technical employee solely for belonging to a broad department.

Provisioning workflows must link user and admin accounts to the same stable HR identifier or managed subject. This link supports auditing, anti-self-approval, and comprehensive revocation upon personnel changes.

### 9.2. Role Transfer or Duty Changes

Old administrative permissions must be reviewed and revoked per new duties. Retaining accounts merely because they might be useful later easily causes privilege accumulation.

Check direct permissions, groups, eligible roles, permissions on target systems, and remaining credentials. Removing a group in the central identity system does not guarantee previously created local accounts are handled.

### 9.3. Offboarding or Incidents

Never lock only the user account and assume the admin account is also locked. Workflows must handle all linked accounts, eligible rights, sessions, authentication factors, personal keys, and recovery info within management scope.

If a user device is suspected compromised, assess whether admin sessions that ever ran on that device were impacted. Investigation findings dictate scope of session revocation, credential replacement, and checking privileged changes.

### 9.4. Emergency Accounts and Workloads

Emergency accounts serving situations where normal administrative mechanisms fail must be managed separately, tightly monitored, and periodically tested. Never use emergency accounts as daily admin accounts to skip workflows.

Applications, automated jobs, and pipelines should use workload identities or mechanisms suited to automation. Never embed personal admin account passwords or tokens into scheduled scripts. Doing so ties automated system permissions to one person's lifecycle and obscures who executes tasks.

## 10. Auditing: From Human to Actual Action

Useful logs should allow linking:

```text
Owner
    -> Admin account
    -> Authentication / session event
    -> Permission activation
    -> Work request
    -> Action on resource
    -> Outcome and end time
```

Logging only "admin signed in" cannot explain who changed policies or why a service restarted. Conversely, an approved change request alone does not prove actual changes stayed within scope.

Typically useful data fields include stable principal ID, executing account, target resource, action, timestamp, active role, outcome, and correlation ID. Never place passwords, verification codes, or tokens in logs.

Indicators to inspect can include admin accounts appearing in email apps, logins from non-admin devices, usage after tasks finish, unusual permission activations, or changes to account recovery paths. Meaning of each signal must be judged in concrete operational context.

## 11. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Creating `-admin` names while keeping same rights and passwords | Boundaries exist largely in name only | Separate credentials, roles, and usage conditions |
| Using admin accounts to read email | Exposes privileges to high external-content contact | Use user accounts for daily activities |
| Letting user accounts self-reset admin via weak recovery | Creates a bypass to capture privileges | Evaluate recovery paths as part of admin controls |
| Granting every admin system-wide administration | One abused account causes broad impact | Scope permissions by task, resource, and duration |
| Using untraceable shared admin accounts | Hard to attribute changes to actors | Prefer personal accounts; manage brokered sessions when legacy limits apply |
| Signing high privileges into low-trust environments | Can expose high-value credentials | Design admin boundaries per trust tier |
| Revoking roles while ignoring sessions and tokens | Permissions remain usable for a period | Inspect validity, revocation, and lifetime mechanics per system |
| Locking only regular accounts on offboarding | Linked admin accounts may remain active | Revoke by owner and all linked identities |

## 12. Deploying in a Verifiable Scope

Start with one administrative group and one resource group with clear owners. Inventory who currently holds administrative permissions, via which accounts, where permissions originate, and where credentials are used.

Then define the account model, baseline permissions, activatable permissions, and administrative environment. Prepare clear enough operational procedures so operators can complete legitimate work, including defined emergency scenarios.

Before expanding, verify with concrete scenarios:

- User accounts cannot perform administrative tasks within the separated scope.
- Admin accounts hold only permissions matching granted tasks, resources, and conditions.
- One person cannot use both of their own accounts to bypass independent approval requirements.
- Ending activation duration yields designed permission revocation and session handling.
- On role transfer or offboarding, all related accounts and permissions are handled.
- Logs trace from resource actions back to the exact person and work request.

Success in account separation shows in these boundaries, not in the count of newly created accounts. A good model lets users perform normal work with low privileges, apply privileges at the right moment, and leave clear trails for both operations and auditing.
