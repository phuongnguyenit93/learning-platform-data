# CloudSSO and Centralized Access Management on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud—from accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, and event integration—while ensuring security, scalability, monitoring, and cost control. When an organization has multiple Alibaba Cloud accounts for project teams and `dev`, `staging`, and `production` environments, creating separate identities and assigning permissions inside each account becomes hard to manage. **CloudSSO** solves the problem of managing user identities and **centralized permission assignment across multiple accounts** within a **Resource Directory**.

This lesson focuses on **human access to cloud accounts and resources**: who may sign in, to which account, with what permissions, for how long, and how to revoke access when personnel change. For workload permissions such as ECS instances, containers, or functions calling APIs, continue using machine identities and RAM roles appropriate to each service.

## 1. Learning Objectives

After this lesson, you can:

- Explain the roles of **Resource Directory (RD)**, **CloudSSO**, and **Resource Access Management (RAM)** in a multi-account environment.
- Distinguish **authentication**, **authorization**, **SAML 2.0 SSO**, and **SCIM 2.0 identity synchronization**.
- Model an access assignment using the triad **user/group – RD account – access configuration**.
- Design groups and access configurations by environment, job role, and the principle of **least privilege**.
- Execute procedures to configure, verify, modify, and revoke access; understand when an access configuration must be **re-provisioned**.
- Distinguish CloudSSO/RAM permissions from additional controls such as resource policies, VPCs, security groups, monitoring, and activity logs.

## 2. Why Is Centralized Access Management Needed?

Consider an enterprise with three RD accounts:

| Example account | Purpose | Who needs access |
| --- | --- | --- |
| `dev-account` | Develop ECS, OSS, and integration testing | Developers, operations |
| `prod-account` | Run APIs, customer data, production infrastructure | Authorized operators; developers primarily read-only |
| `audit-account` | Centralize inspection and monitoring per organizational policy | Security and audit teams |

If each account maintains separate RAM users, an employee transferring departments or leaving the company may need access revoked in many places. Overly broad permissions in one account can easily go unnoticed. Users also struggle to know which accounts they are allowed to enter.

CloudSSO provides one **identity directory** and a central place to manage permission assignments across Resource Directory accounts. Users visit the **user portal**, see the list of accounts and roles they are authorized to use, and access resources according to granted permissions.

**Separation of responsibilities:**

- **Resource Directory** organizes accounts into a governance structure consisting of a **management account** and **member accounts**.
- **CloudSSO** manages users/groups and assigns access permissions across multiple RD accounts.
- **RAM** defines and enforces action permissions on services/resources within an account; CloudSSO reuses RAM policies and can create RAM roles for SSO.
- **Security groups, network ACLs, OSS bucket policies, and network configurations** continue to control traffic paths or resource access according to their functions. Console login access does not guarantee that every network connection will succeed.

## 3. CloudSSO Components and Operational Flow

### 3.1. Key Concepts to Know

| Concept | Meaning | Points to remember |
| --- | --- | --- |
| **CloudSSO directory** | Container holding CloudSSO configurations and objects such as users, groups, and access configurations | Must be created before use; during creation, choose the Region storing directory data. This Region does not dictate the Region of ECS/OSS resources users are authorized to access. |
| **CloudSSO user** | Individual identity accessing Alibaba Cloud via CloudSSO | Can be managed manually or synchronized from an enterprise identity system. |
| **CloudSSO group** | Collection of users by role or responsibility | Prefer assigning permissions to groups for easier onboarding, team transfers, and revocation. |
| **Identity provider (IdP)** | Enterprise authentication system, such as Microsoft Entra ID or Okta | Can federate with CloudSSO using SAML 2.0 so employees use corporate credentials. |
| **SAML 2.0 SSO** | Federated login protocol between the IdP and CloudSSO | Authenticates users; does not grant access to individual RD accounts on its own. |
| **SCIM 2.0** | Standard for synchronizing user/group lifecycles from an IdP into CloudSSO | Syncs identities; does not replace SAML SSO and does not automatically create all required access assignments. |
| **Access configuration** | Access permission template and session configuration | Consists of system policies, optional inline policies, session duration, and relay state. |
| **Access assignment** | Associates a CloudSSO user/group with an RD account and an access configuration | This binding determines which identity gets which permission set in which account. |
| **Provisioning** | Deploys an access configuration into target accounts | CloudSSO creates/configures required RAM components; the process involves asynchronous tasks. |
| **User portal** | Portal where CloudSSO users sign in and select an account/role | The displayed list is based on granted assignments. |

### 3.2. Sign-In and Authorization Flow

~~~mermaid
flowchart LR
    I["Enterprise IdP"] -->|"SAML 2.0: authentication"| D["CloudSSO directory"]
    I -.->|"SCIM 2.0: sync users/groups (optional)"| D
    A["CloudSSO Administrator"] -->|"Create access configurations and assignments"| D
    D --> P["CloudSSO user portal"]
    P -->|"Select account and access configuration"| R["RAM role provisioned by CloudSSO in RD account"]
    R --> X["APIs and resources: ECS / OSS / RDS / ..."]
    RD["Resource Directory"] -.->|"List of management/member accounts"| D
~~~

Step-by-step walkthrough:

1. The administrator prepares Resource Directory, CloudSSO directory, groups, and permission templates.
2. The employee authenticates at the IdP (if using SAML SSO) or via the configured CloudSSO sign-in method.
3. CloudSSO evaluates the **access assignments** of the user or the groups the user belongs to.
4. At the user portal, the employee selects an authorized RD account and access configuration.
5. In the **RAM role** access flow, CloudSSO issues the user an access session assuming the role provisioned by CloudSSO in the target account.
6. RAM policies and related access control conditions determine which actions are permitted on services/resources in that account.

Another flow is **RAM user provisioning**: CloudSSO can synchronize users into RD accounts as RAM users, which is useful for products that do not yet support RAM role access. This approach has its own operational characteristics and usage scope; prefer role-based SSO whenever services support it.

### 3.3. SAML and SCIM Perform Two Different Tasks

| Scenario | SAML SSO | SCIM synchronization |
| --- | --- | --- |
| Employee signs in with corporate identity | Yes | No |
| Import and sync users/groups from IdP to CloudSSO | No | Yes |
| Employee is removed from corporate group and CloudSSO needs group updated | Not directly | Yes, if sync is configured properly and succeeds |
| Grant `OpsReadOnly` permission set on `prod-account` | No | No; requires an **access assignment** in CloudSSO |
| Multi-factor authentication | Determined by login method/IdP | Not an authentication mechanism |

**Example:** SCIM creates user `minh.nguyen` and group `PlatformOps` in CloudSSO. SAML lets Minh sign in via the corporate IdP. However, Minh sees `prod-account` only after the `PlatformOps` group (or Minh directly) has been assigned an access configuration on that account. Having a user and signing in successfully **does not automatically grant permission to use ECS or OSS**.

## 4. Permission Assignment Model: Identity × Account × Access Configuration

A permission assignment consists of three elements:

~~~text
CloudSSO user or group
          +
Account in Resource Directory
          +
Access configuration (permission set)
          =
A specific access assignment
~~~

Example plan for a learning platform on Alibaba Cloud:

| CloudSSO group | RD account | Access configuration | Purpose |
| --- | --- | --- | --- |
| `Developers` | `dev-account` | `DevOperator` | Develop and operate test resources within limits |
| `Developers` | `prod-account` | `ProdReadOnly` | View service health during debugging without modifying config |
| `PlatformOps` | `prod-account` | `ProdOperator` | Execute approved operational tasks |
| `SecurityAudit` | `dev-account` and `prod-account` | `SecurityReadOnly` | Read configurations and activity trails for auditing |
| `FinanceViewers` | Accounts/units with relevant cost reports | `BillingViewer` | View cost data within authorized scope |

The names above are **naming examples only**, not built-in roles or default policies guaranteed to exist on Alibaba Cloud.

One access configuration can be used across multiple accounts, but **it must be assigned and provisioned to each target account**. In practice, the same `ProdReadOnly` template may create corresponding RAM roles in multiple member accounts. This does not mean permissions in account A directly allow reading resources in account B.

### 4.1. What Does an Access Configuration Contain?

- **System policy:** Built-in RAM policies, such as a read-only policy matching the purpose.
- **Inline policy:** JSON written in RAM policy syntax to specify exact actions, resource ARNs, and conditions; suitable for granular permissions.
- **Session duration:** How long a user's session remains authorized to access the account after signing in with the access configuration.
- **Relay state:** Target console page upon entering the account, helping direct users to the right workspace.

When an access configuration is provisioned to an account for the first time, CloudSSO creates dedicated RAM components for CloudSSO, including a RAM role named like `AliyunReservedSSO-<AccessConfigurationName>` and the necessary policies/IdP entries per the configuration. These **reserved** objects are managed by CloudSSO; do not manually edit or delete them from the RAM console.

**Critical operational warning:** If you modify the **system policy or inline policy** of an access configuration that has **already been provisioned**, you must **re-provision** that access configuration across the relevant accounts for the new permissions to take effect. Merely editing the JSON in CloudSSO and assuming all roles update immediately can leave stale permissions in target accounts. Changing session duration or relay state behaves differently and does not require re-provisioning according to current CloudSSO documentation.

### 4.2. Assigning Permissions by Role and Environment

Design access configurations starting from the question **"Which actions does this person need on which resources, and in which account?"**, rather than starting with full admin permissions:

- For **development**, you may allow creating/deleting team ECS instances while bounding resources, conditions, and budgets per organizational policy.
- For **production**, technical support staff should start with read-only access to configurations/status; actions that modify, delete, or alter networking require tightly controlled roles.
- For **auditing**, prioritize read-only access to necessary data and logs; avoid rights that modify configurations or erase audit trails.
- For **automated services**, issue workload-oriented roles or credentials rather than using an employee's CloudSSO login as credentials in CI/CD.

Beyond choosing policies, check active **Deny** rules, resource-level policies, the actual identity used, and other service conditions. Effective permissions cannot be inferred from the access configuration name alone.

## 5. Step-by-Step CloudSSO Setup Workflow

### Step 1 — Prepare Resource Directory and Administrators

Before using CloudSSO, the organization needs Resource Directory enabled with accounts organized under the governance structure. Initial setup rights belong to the **management account** or an appropriately delegated RAM identity in the management account. For a RAM user administering CloudSSO, official documentation prescribes `AliyunCloudSSOFullAccess` when full administrative capabilities are required.

Check prerequisites: list of account IDs and environment purposes, account owners, separation-of-duties policy, authentication method, and resources requiring access. Avoid using the root account identity for daily tasks.

### Step 2 — Enable CloudSSO and Create a Directory

Open the CloudSSO console from the appropriate management account, enable the service, and create a CloudSSO directory. When creating the directory, **select the Region storing CloudSSO identity data** in accordance with organizational data policy. Do not confuse this choice with the Region where member accounts deploy ECS or OSS. Record the directory ID, Region, user portal URL, and operational owner.

If the organization uses CloudSSO's **delegated administrator** feature, the management account must configure the appropriate delegation. A delegated administrator can handle many identity administration tasks, though it does not hold all CloudSSO lifecycle rights reserved for the management account.

### Step 3 — Determine the Identity Source

Two common approaches exist:

- **Create users and groups directly in CloudSSO:** Suitable for learning environments or small organizations. Requires processes for creating/locking accounts, password management, MFA, and manual group updates.
- **Federate with an enterprise IdP:** Configure **SAML 2.0** sign-in; if supported by the IdP, use **SCIM 2.0** to sync users/groups and personnel lifecycle changes.

When enabling SAML SSO, exchange metadata between CloudSSO and the IdP, configure signing certificates, relevant URLs/identifiers, and identity mappings per both systems' guides. Test with a small pilot group before rolling out broadly. Plan for IdP certificate rotation to avoid login failures when certificates expire.

When using SCIM, configure the CloudSSO endpoint and secret in the IdP. **SCIM credentials must be treated as sensitive secrets**, stored in a secret vault, rotated when needed, and never placed in source code or public documents. While SCIM sync is active, manual edits in CloudSSO to synced users/groups are restricted; make updates at the source IdP.

### Step 4 — Create Groups by Function and Responsibility

Examples: `Developers`, `PlatformOps`, `SecurityAudit`, and `FinanceViewers`. Each group should clearly document its owning unit, purpose, and membership approval process. Avoid vague group names like `AllStaffAdmin`, which make future access reviews difficult.

With SCIM, verify group names and member counts sync accurately; with manual management, verify onboarding, group transfers, and offboarding.

### Step 5 — Create Least-Privilege Access Configurations

Create individual access configurations as needed: `DevOperator`, `ProdReadOnly`, `ProdOperator`, `SecurityReadOnly`. Attach system policies and/or add inline policies. Set session duration and relay state appropriate to the role's risk; sensitive administrative sessions should be time-bounded and controlled per organizational security policy.

Before assigning, self-check: Does the policy contain overly broad `*` actions? Do resource ARNs point to the wrong bucket/account? Does console access require auxiliary read APIs? Are there any write/delete permissions that are actually unnecessary?

### Step 6 — Create Access Assignments per Target Account

In CloudSSO's multi-account access management section, select the RD account(s), CloudSSO user/group, and appropriate access configuration. Assignments can be configured on one or multiple accounts depending on available features. Review the **identity – account – access configuration** triad before confirming.

CloudSSO executes provisioning/assignment through **asynchronous tasks**. Check task outcomes and provisioned status, especially when assigning in bulk across accounts; submitting an operation does not mean all accounts updated instantaneously.

### Step 7 — Verify User Experience and Effective Permissions

Employees visit the **CloudSSO user portal** via the configured method, sign in, and pick an account/role. Verify at minimum:

1. Authorized users see the exact expected accounts and access configurations.
2. Users **without** an assignment cannot see or assume those permissions.
3. One permitted action succeeds and one out-of-scope action is denied.
4. Any failed provisioning tasks are detected and remediated.
5. Sign-in sessions, MFA, and access logs meet organizational requirements.

After testing on non-critical accounts, apply the same workflow to production with proper approvals.

### Step 8 — Modify and Revoke Permissions

When an employee changes teams, update group membership in the IdP (if using SCIM sync) or CloudSSO. When permission requirements change, update the access assignment or policy with approval. If a **policy inside an already-provisioned access configuration** changes, **re-provision** every applicable account and verify status.

When an employee leaves, execute the offboarding workflow: lock/disable the identity at the source IdP, run/verify sync, remove unneeded assignments, and check independent RAM permissions and credentials outside CloudSSO. **Revoking permissions or disabling a user should not be treated as proof that all previously issued sessions and tokens are invalidated immediately**; evaluate credential lifetimes and incident response actions per corporate policy.

## 6. Inline RAM Policy Example: Read-Only Access to One OSS Bucket

Suppose the operations team needs to use the OSS API or CLI to list and download objects from an illustrative bucket named `training-access-logs-demo`, **without uploading, deleting, or altering bucket permissions**. You can create an inline policy on the access configuration as follows:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:training-access-logs-demo"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:training-access-logs-demo/*"
    }
  ]
}
~~~

Explanation:

- `Version: "1"` is the RAM policy syntax version.
- `oss:ListObjects` requires a **bucket** ARN; `oss:GetObject` requires an **object** ARN, so the two statements use two different Resource formats.
- There is no `oss:PutObject` or `oss:DeleteObject`, so this policy does not grant write/delete rights.
- The illustrative ARN uses `*` in the Region/account positions per OSS syntax; replace the bucket name with your actual bucket and review ARN scope against security requirements.
- This example covers **OSS API/SDK/CLI**. Browsing resources via the **OSS console** may require auxiliary read permissions such as listing buckets or viewing metadata; any additions must be evaluated for least privilege.
- If the access configuration is provisioned to multiple accounts, verify that the target bucket actually belongs to the intended account and that resource policies do not deny access.
- After adding or modifying an inline policy on a provisioned access configuration, remember to **re-provision** the relevant accounts and test with an appropriate identity.

**Do not use the example policy as a guarantee of reading every object in every situation:** actual access is also affected by bucket policies, associated permissions, encryption settings, and other access conditions.

## 7. Lifecycle Governance, Security, and Auditing

### 7.1. Organizing the Joiner – Mover – Leaver Workflow

| Event | Identity action | Permission action | Verification |
| --- | --- | --- | --- |
| **Joiner**: new employee | Create user in IdP or CloudSSO; sync if using SCIM | Add to approved group; assign required accounts + access configurations | SSO/MFA login succeeds; no leftover accounts |
| **Mover**: team transfer | Move member to new job group | Remove old assignments; grant new role-based permissions | No unnecessary production access remains |
| **Leaver**: departure | Lock identity; handle active sessions and auth factors | Revoke group memberships and assignments; review standalone RAM users/keys | Verify no remaining access paths or credentials |
| **Access review**: periodic | Reconcile staff roster and actual groups | Review high-privilege or long-unused assignments | Documented approval/revocation evidence |

Using **group-based assignment** by default reduces per-individual edits; direct user assignment exceptions should require justification, an expiration date, and an approver.

### 7.2. Controls to Implement

1. **MFA and IdP:** Require MFA for sign-in per corporate policy. If using SAML, manage MFA and account protection at the IdP; if using built-in CloudSSO login, configure MFA and appropriate password policies.
2. **Least privilege:** Grant only required actions and Resources; separate read access from production modification rights. Limit wildcards and account-wide privileged roles.
3. **Separation of duties:** Separate permission approvers, implementers, and auditors. Limit how many identities can edit access configurations or assign admin rights.
4. **Session security:** Set appropriate session durations; manage devices and incident revocation procedures.
5. **Secret management:** Protect SCIM secrets, SAML signing certificates, and standalone credentials; maintain a rotation schedule.
6. **Monitoring and auditing:** Inspect logging and event capabilities in Alibaba Cloud ActionTrail, CloudSSO historical tasks, RAM, and the IdP; retain investigative evidence for the required duration.
7. **Periodic reviews:** Reconcile groups, access assignments, provisioned permission sets, manual RAM roles, and active accounts; clean up orphaned permissions.
8. **Emergency accounts:** Define an emergency access mechanism matching corporate policy, safeguard and strictly control it, and drill for scenarios when the IdP or SSO is unavailable.

CloudSSO helps manage **who** has access, but does not replace **account isolation**, network policies, encryption, data backups, cost monitoring, or per-service compliance checks.

### 7.3. Reminders for Multi-Account Operations

- Assigning the same group to multiple accounts is convenient, but every expansion to a new account must check whether that group genuinely needs that access.
- Editing an access configuration policy can affect many accounts; list all provisioned accounts before making changes.
- Monitor provisioning task statuses, especially after bulk assignments or revocations; asynchronous tasks may still be running or may fail.
- Do not edit CloudSSO-managed `AliyunReservedSSO-*` RAM roles/policies from the RAM console; reconfigure them in CloudSSO.
- CloudSSO supports integration with Alibaba Cloud CLI for interactive users. For long-running automated applications, design dedicated workload identities and scoped permissions.
- CloudSSO itself has no service fee according to its official overview; that does **not** eliminate costs for cloud resources, the IdP, operations, and other supporting services.

## 8. Common Errors and Diagnostics

| Symptom | Likely possibilities | Investigation steps |
| --- | --- | --- |
| SAML user sign-in fails | Incorrect IdP metadata/certificate, mismatched identity mapping, invalid user | Check SAML SP/IdP settings, certificates, validity periods, and auth logs |
| SAML login succeeds, but no accounts appear | Missing access assignment, user not in proper group, provisioning failure | Check user/group, assignment triad, tasks, and RD accounts |
| User has not appeared in CloudSSO | SCIM disabled, wrong endpoint/credentials, sync incomplete | Check sync status at IdP, SCIM errors, and user/group list |
| Edited permissions in access configuration, but effective RAM permissions remain old | Not re-provisioned to deployed accounts | Run re-provision and check status per account |
| OSS API works, but OSS console reports missing permissions | Policy grants business actions only, missing auxiliary read rights for console | Inspect actions triggered by console UI and add minimum necessary permissions |
| Assignment exists, yet `AccessDenied` occurs on action | Wrong role selected, wrong ARN/action, or another policy/restriction denies it | Verify target role/account, effective policies, ARN, and access conditions |
| Departed employee still has access path | Standalone RAM user/key or assignment outside SCIM, active tokens/sessions | Check identity sources, assignments, and standalone credentials; run response workflow |
| User in dev account can modify prod resources | Assignment grants overly broad permissions or was bound to wrong account | Review identity–account–access configuration matrix and prod policies |

**An ordered troubleshooting sequence:** check sign-in (IdP/CloudSSO) → check identity/group → check account and assignment → check provisioning → check RAM role/policy and resource conditions → inspect logs. Layering checks this way finds root causes faster than repeatedly adding admin rights.

## 9. Scenario Practice: Managing Permissions for a Learning Platform

**Context:** A team developing a learning platform uses ECS, OSS, RDS, containers, and serverless workloads on Alibaba Cloud. They have three accounts—`learning-dev`, `learning-prod`, and `learning-security`—in the same RD. Staff include 6 developers, 2 operators, 1 auditor, and 1 identity administrator; the company already has an IdP supporting SAML 2.0 and SCIM 2.0.

**Tasks:**

1. Draw a relationship diagram showing the IdP, CloudSSO directory, RD, users/groups, access configurations, and RAM roles inside member accounts.
2. Propose at least three CloudSSO groups; build an assignment matrix following these rules: developers can operate dev but are read-only in production; operators have operational permissions in production; auditors only read information needed for inspection.
3. Describe the setup sequence for SAML, SCIM, access configurations, and access assignments. Indicate which step handles authentication, which handles identity sync, and which handles authorization.
4. Write an inline RAM policy restricting OSS read access to a single specific bucket, distinguishing the Resource formats of `ListObjects` and `GetObject`.
5. Describe a scenario where a developer transfers to the operations team. Which memberships and assignments are added/removed? How do you ensure old permissions do not linger?
6. Suppose the security team just modified an inline policy applied to 4 accounts. Outline the process to determine impact scope, re-provision, and verify permissions across all 4 accounts.
7. Propose monitoring metrics and a review schedule for privileged accounts, failed tasks, and ownerless accounts.

**Completion criteria:** Diagram accurately shows both SAML/SCIM flows; matrix covers identities, accounts, and access configurations; permissions isolate at least dev/prod/security; no global admin rights used unnecessarily; grant and deny test cases verified; re-provisioning and offboarding procedures included.

### Self-Check Questions

1. Can a user created via SCIM without an access assignment automatically enter every RD account? Why or why not?
2. If an access configuration is used across 5 accounts, is editing the inline policy in CloudSSO enough for all RAM roles to receive the new permissions?
3. How do SAML SSO and SCIM synchronization differ?
4. Can CloudSSO replace an ECS instance's RAM role when an application needs to call the OSS API?
5. When a user hits an error in the OSS console even though `GetObject` API calls succeed, what should be checked before granting full OSS permissions?

**Answer guidance:** (1) No, an access assignment is required; (2) not yet—you must re-provision the affected accounts; (3) SAML authenticates, whereas SCIM synchronizes users/groups; (4) no, a workload permission mechanism is needed; (5) inspect auxiliary read APIs, ARNs, and policy conditions before expanding permissions.

## 10. Knowledge Summary

CloudSSO is the **centralized identity and access management** layer across accounts in Alibaba Cloud Resource Directory. Three axes must always be defined together: **who** (user/group), **in which account** (RD account), and **with what permissions** (access configuration). **SAML** handles federated login, **SCIM** handles identity synchronization, and **access assignments and provisioning** deliver permissions to target accounts. After changing policies, check **re-provisioning** and effective permissions; after personnel changes, check groups, assignments, active sessions, and standalone credentials.

Mastering this model ensures subsequent deployments of VPC, ECS, OSS, RDS, containers, and serverless follow account separation, least privilege, and auditability principles.

### Official Reference Documentation

- [Alibaba Cloud CloudSSO — What is CloudSSO?](https://www.alibabacloud.com/help/en/cloudsso/product-overview/what-is-cloudsso)
- [CloudSSO — Getting started](https://www.alibabacloud.com/help/en/cloudsso/getting-started/getting-started-with-cloudsso)
- [CloudSSO — Terms](https://www.alibabacloud.com/help/en/cloudsso/product-overview/terms)
- [CloudSSO — Access configuration overview](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-1)
- [CloudSSO — Multi-account access assignment](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-2)
- [CloudSSO — Configure SSO](https://www.alibabacloud.com/help/en/cloudsso/user-guide/configure-sso)
- [CloudSSO — SCIM synchronization](https://www.alibabacloud.com/help/en/cloudsso/user-guide/enable-or-disable-scim-synchronization)
- [CloudSSO — Re-provision an access configuration](https://www.alibabacloud.com/help/en/cloudsso/user-guide/re-provision-an-access-configuration)
- [RAM — List and read objects in an OSS bucket](https://www.alibabacloud.com/help/en/ram/list-and-read-resources-in-a-bucket)
