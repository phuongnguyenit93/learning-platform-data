# Privileged Account

## 1. When Is an Account Considered Privileged?

A **privileged account** is an account capable of performing sensitive actions or actions with a broad impact on systems, data, or the access permissions of other principals. Such an account may be used by a human, by software, or reserved for emergency situations.

One administrative account may be able to create users, change security configurations, or stop services. Another account may only read a backup repository, yet that repository holds all of an organization's critical data. Both must be evaluated by the actual impact of their held permissions rather than looking solely at role names.

For example, user `lan` uses an ordinary work account to read email and handle daily work. When needing to change a production configuration, Lan uses an administrative context granted the appropriate permissions. Separating the two contexts helps reduce the likelihood that an incident during ordinary activity immediately escalates into administrative privileges.

Privilege is not necessarily a permanent lifetime property of an account. An account may be eligible to receive sensitive permissions yet only actually hold those permissions during an activated session. Conversely, an account with an ordinary name can still become privileged by being added to a group or permitted to act on behalf of a stronger account.

## 2. Distinguishing Account, Role, Credential, and Session

These concepts are related to one another but are not interchangeable:

| Concept | Role | Example |
| --- | --- | --- |
| Account | Identity existing in a management system | Lan's database administration account |
| Role or permission | Granted actions and scope | Changing configuration of a database cluster |
| Credential | Authentication proof | Key, token, or appropriate authentication credential |
| Session | Access context after authentication and permission establishment | Time-limited production maintenance session |

A securely stored key does not eliminate the impact of an overly broad role. A rapidly expiring token does not guarantee the account cannot request a new token. Removing a role also does not necessarily terminate all open sessions, as that depends on how the system enforces permissions and manages sessions.

It is also necessary to distinguish **permission to manage an account** from **permissions the account holds on resources**. Someone who cannot read data directly but can reset an administrator's authentication methods can create an indirect privileged access path. Therefore, administrative accounts and account recovery paths are both within the scope that must be protected.

## 3. Common Types of Privileged Accounts

| Account type | Typical sensitive capabilities | Management focus |
| --- | --- | --- |
| Local OS administration | Installing software, modifying configuration, or affecting processes on a host | Limiting target hosts, users, and elevation methods |
| Identity or directory administration | Managing accounts, groups, authentication methods, and parts of access policy | Protecting identity boundaries and recovery paths |
| Platform or infrastructure administration | Creating, modifying, or deleting operational resources | Limiting environments, administrative scope, and delegation permissions |
| Database administration | Altering schemas, assigning permissions, or performing broad data operations | Separating operational permissions from data access permissions |
| Application administration | Changing settings, granting permissions, or managing users in an application | Determining business impact and tenant scope |
| Privileged service account | Running backups, deployments, migrations, or managing resources | Protecting the workload and all parties able to represent the account |
| Partner access account | Supporting or maintaining part of a system | Internal owner, expiration, and permitted scope |
| Emergency account | Restoring control when normal administrative flows are unusable | Availability, usage controls, and post-event investigation |

The types above do not form a fixed hierarchy across every organization. An administrator of a test application is not automatically more powerful than someone with read-only access to sensitive production data. The degree of privilege must be assessed by the specific system, resource, and action.

Similarly, a local administrative account does not automatically hold organization-wide administrative permissions. However, if someone with permissions on that host can obtain credentials of a stronger account currently used on the host, the scope of impact can extend beyond the initial local permissions.

## 4. Identification by Actual Capabilities

An account should be considered a privileged account if it has one or more of the following capabilities:

1. Changing who can access systems or data.
2. Creating, modifying, or revoking another identity's credentials.
3. Changing authentication configurations, trust policies, or recovery mechanisms.
4. Executing code, deploying software, or modifying artifacts used by privileged components.
5. Reading or modifying large volumes of sensitive data, secrets, or backups.
6. Stopping critical services, changing operational configurations, or affecting protective controls.
7. Modifying or destroying critical audit evidence.

An account does not need all of the capabilities above to be classified as privileged. Permission to reset MFA for a group of administrators may already be sensitive enough, even if the account does not hold a role named `Administrator`.

### Direct and Indirect Permissions

Direct permission occurs when an account is permitted to perform a sensitive action on a resource. Indirect permission occurs when an account can control another component that holds that permission.

For example, an account with permission to modify a deployment pipeline where the pipeline is allowed to run code under a production administrative service account can create a privileged path. This path depends on controls over the pipeline, approvals, artifacts, and runtime identity; you cannot inspect only the first account's direct role to conclude it is safe.

Relationships to check include groups, inherited roles, resource policies, impersonation capabilities, permission to attach accounts to workloads, and permission to modify credential-issuance paths. How they combine depends on the platform's IAM model; there is no single permission-summing formula valid for every system.

### Commonly Underestimated Cases

| Situation | Why should privilege be assessed? |
| --- | --- |
| Account can only read administrative secrets | Secrets may allow acting with the permissions of another account |
| Support account can reset authentication methods | Can affect the login or recovery path of sensitive principals |
| Backup account can read all data | Can cause broad data exposure even without modifying source data |
| Account can modify the image that a privileged service runs | Can control code running in a stronger context if remaining steps permit |
| Account can modify logging policies | Can degrade detection and investigation of privileged actions |

## 5. Separating Regular Activities from Administrative Activities

For humans, a common model is using a regular account for daily work and a separate account or context for administration. The goal is not to carry sensitive permissions into every action of opening documents, reading email, or using ordinary applications.

Separation can be achieved via separate accounts, roles activated when needed, or controlled elevation mechanisms. Implementation details depend on the system, but should achieve these properties:

- The actor is clearly identified.
- Administrative permissions do not automatically appear in every work session.
- Scope and duration of permissions fit the task.
- Administrative activity is recorded and reconcilable to the actor.

Example:

| Context | Permitted activities |
| --- | --- |
| Lan's regular work account | Email, collaboration tools, business applications within granted scope |
| Lan's database operations context | Selected maintenance operations on assigned clusters |
| Identity management context | Granted only to people and tasks that genuinely need to change accounts or policies |

One all-powerful administrative account should not be treated as sufficient permission separation. Administrative contexts still need the principle of least privilege. A database operator does not necessarily need permission to change login settings for the entire organization.

The environment where a privileged account is used also needs control. An administrative session on a compromised host or browser can expose tokens and sensitive operations. Having MFA does not eliminate all post-login risks.

## 6. Personal Accounts vs. Shared Accounts

Administrative accounts tied to individuals help link events to a specific person, manage lifecycles when that person changes roles or leaves the organization, and apply appropriate access conditions.

If an entire team shares a single account and shares credentials, logs on the target system usually show only the shared account. When a change occurs, it is very difficult to determine who performed it without reliable supplementary evidence.

Some systems only have a shared technical account on the target. In that case, an access-brokering mechanism can be used: each person authenticates with a personal identity, the system checks permissions, and then opens a controlled session to the technical account.

```text
Personal identity
    -> check permissions and access request
    -> access session with correlation ID
    -> technical account on target system
    -> action on resource
```

This design must preserve the relationship between the original user, the brokered session, and events at the target. Placing an access portal in front does not guarantee accountability if shared credentials remain widely distributed and direct logins bypassing the portal are permitted.

Session recording or command logging can aid investigation, but does not by itself prove every action was legitimate. Evidence integrity must be protected, viewers controlled, and unnecessary capture of secrets or sensitive data avoided.

## 7. Software Privileged Accounts

A service account running backups, deployments, or infrastructure changes can hold very broad permissions without ever opening a login screen. Therefore, the inventory of privileged accounts must not be limited to human administrative accounts.

For software accounts, you need to know:

1. Which workload uses that identity?
2. Which team is responsible and decides the permission lifecycle?
3. How are credentials issued and refreshed?
4. Which parties can create credentials, request tokens, or run code under that account?
5. Which resources can be affected if the workload is compromised?

Do not use the same privileged account for a deployment pipeline and a business-serving process if their needs differ. A deployment account may be able to modify configurations; a runtime account usually only needs to call a set of APIs supporting application functionality.

Interactive MFA authentication is not suitable for every automated workload. Instead, control source identities, trust policies, credential issuance paths, runtime environments, and permissions to impersonate the account. Administrative actions on software accounts themselves must still undergo controls appropriate for the human actors performing them.

Short-lived credentials or platform-managed identities can reduce the distribution of long-lived secrets. They do not automatically narrow granted roles, nor do they stop an attacker controlling the workload from continuing to request credentials if the issuance path still allows it.

## 8. Lifecycle of a Privileged Account

### 8.1. Creating Accounts for Identified Needs

Before creation, document the purpose, owner, target resources, required permissions, and duration or review conditions. Accounts without clear ownership easily persist long after the original need ends.

Decisions to create accounts and grant sensitive permissions need independent review commensurate with the impact. Requesters should not be able to self-create accounts, self-grant broad permissions, and self-delete evidence without other controls.

### 8.2. Granting Permissions Within Necessary Scope

Permissions should be scoped by action and resource rather than assigning global roles merely for operational convenience. Limit by environment, host group, data cluster, tenant, or specific task where enforcement mechanisms support it.

For on-demand activated permissions, distinguish the **eligible** state from the **active** state. Someone eligible for administration is not necessarily allowed to perform every action immediately; they may need activation, additional authentication, or other conditions satisfied.

### 8.3. Using Within an Auditable Context

A privileged session should identify the principal, target, start time, active permissions, and outcomes of significant operations. If delegation or impersonation occurs, preserve the link to the original actor according to system capabilities.

An access reason or change request ID helps match actions to intent. However, a user-entered reason does not by itself make an action permitted; policies still must be enforced at the access point and resource.

### 8.4. Ending Permissions and Handling Sessions

When work finishes or the time limit ends, verify permissions are no longer effective as designed. It may be necessary to remove temporary roles, close sessions, prevent new token issuance, or revoke credentials.

Expiration of an approval does not automatically mean all existing connections have been severed. Some systems evaluate permissions at session start, while others evaluate per request. You must understand the target resource's exact mechanism and propagation delays for changes.

### 8.5. Reviewing, Disabling, and Cleaning Up

When users change jobs, partners end contracts, or workloads are replaced, review related accounts and permissions. Removing a user from one group does not guarantee all other credentials, sessions, or delegation relationships have been handled.

Before deleting a technical account, check dependencies to avoid outages. Once no longer needed, clean up permissions, credentials, trusts, sessions, and configuration files referencing the account through an appropriate process.

## 9. Emergency Accounts

Emergency accounts, often called break-glass accounts, serve to regain control when normal administrative methods are no longer usable. For example, an identity federation failure prevents administrators from using their usual login path.

An emergency path must be designed to remain operational in the defined incident scenario. If it relies entirely on the same failing component, it will not resolve that scenario. However, independence does not mean waiving all protection requirements.

Essential principles include:

- Clear purpose and responsible owners.
- Controlled protection, storage, and access to credentials.
- Alerts when the account is used and sufficient evidence for investigation.
- Periodic testing of usability within authorized scope.
- Post-use review and replacing or handling credentials via an appropriate mechanism.

Do not use emergency accounts for routine maintenance because doing so turns an exception into a standing administrative path. Nor should there be a blanket rule that every emergency account must disable MFA; authentication methods should fit the failure scenario, availability requirements, and specific protection model.

## 10. Inventorying and Assessing Risk Levels

A privileged account inventory can record:

```text
Account: db-ops-prod-lan
Type: personal administrative account
Usage owner: Lan
Responsible team: database operations
Purpose: maintenance of assigned production data clusters
Sensitive permissions: modify selected settings and perform defined operational tasks
How permissions are obtained: role activation within granted time limit
Access path: permitted administrative environment
Dependencies: identity system, access mechanism, and target cluster
Status: active
Review triggers: role change, job scope change, or permission configuration change
```

This is a governance description, not configuration syntax for a specific product. Inventory entries must also link to the actual configuration source to avoid situations where documentation states one scope while the system grants another.

When assessing risk, evaluate at least four dimensions:

| Assessment dimension | Question |
| --- | --- |
| Impact scope | How many systems and what types of data can the account affect? |
| Persistence capability | Can the account create credentials, grant more permissions, or modify trusts? |
| Misuse potential | Who and which workloads can act as the account? |
| Detection and revocation capability | How quickly can usage be traced, blocked, and sessions handled? |

The raw count of roles or permissions does not fully reflect risk. One permission to create credentials for an administrative account may matter more than many low-sensitivity metadata read permissions.

Inventories also cannot be pulled solely from one centralized management console. Local accounts, application-integrated accounts, pipeline identities, and technical accounts on legacy systems may exist outside the tool currently used for privileged access management.

## 11. Identification and Remediation Example

An organization has the following three accounts:

| Account | Current permissions | Assessment |
| --- | --- | --- |
| `mai-support` | Reset authentication info for a group of users | Sensitive because it can affect access paths; must carefully check the supported user scope |
| `deploy-prod` | Deploy code to production services | Must assess both runtime identity and approval steps before code executes |
| `backup-reader` | Read all customer data backups | Sensitive for data confidentiality even without permission to modify source data |

If you only search for roles containing `Admin`, all three accounts could be missed. Appropriate remediation starts from actual capabilities: restricting which user groups support can affect; controlling code, artifacts, and identities used by the pipeline; and restricting backup data and readable workloads.

Then verify both valid cases and out-of-scope cases. For example, the support account cannot reset authentication for administrators outside its assigned scope; the staging pipeline cannot obtain production identities; the backup account cannot grant itself additional IAM permissions.

These verifications must use the exact target identity. A tool accidentally using a currently logged-in administrator's credentials can skew test results.

## 12. Misconceptions to Avoid

| Misconception | More accurate understanding |
| --- | --- |
| Only accounts named root or administrator are privileged | Must examine actions, data, and indirect permission paths |
| Having MFA makes the account safe in every session | Must protect devices, tokens, sessions, and post-login permissions |
| Separating regular and admin accounts is enough | Admin accounts still need limits on permissions, usage paths, and lifecycle |
| Service accounts are not human so they are outside privilege management | Software accounts can control very sensitive resources |
| Shared accounts only need passwords stored in a secrets vault | Must identify actual users and prevent uncontrolled access paths |
| Permission expiration immediately ends all sessions | Must verify tokens, sessions, caches, and enforcement at resources |
| Emergency accounts do not need monitoring because they are rarely used | Every use requires alerts, evidence, and review |
| Inactive accounts have no impact | Permissions, credentials, and trust relationships may still exist |

A privileged account must be identified through its effective permissions and who can represent it. Comprehensive management includes defining owners, limiting scope, controlling usage, maintaining audit trails, and revoking permissions when the purpose or trust conditions change.
