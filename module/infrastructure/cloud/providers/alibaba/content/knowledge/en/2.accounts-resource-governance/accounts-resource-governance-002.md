# Enabling MFA and Separating Administrative Accounts from Working Accounts

> **Chapter:** Accounts and Resource Governance\
> **Module:** `CLOUD_PROVIDERS_ALIBABA`\
> **Context:** Building and operating applications on Alibaba Cloud from accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, monitoring, security, and cost control.

An Alibaba Cloud account is both the owner of resources and the control point for services that can incur charges. If the entire team shares this account for daily logins, any leaked password, accidental click on a phishing link, or overly broad permission assignment can affect the entire environment. Two foundational measures that must be deployed together are **multi-factor authentication (MFA)** and **separating administrative identities from working identities**.

This lesson walks through protecting the Alibaba Cloud account (often called the *root account* or *owner account*), creating a RAM administrator for administrative tasks, creating a least-privilege RAM user for day-to-day work, and verifying that permission boundaries operate as intended. The hands-on exercise uses an illustrative OSS bucket; the same principles apply to ECS, VPC, RDS, and other services.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain that MFA verifies **who is signing in**, whereas RAM policies determine **what that identity is allowed to do**.
2. Distinguish between an Alibaba Cloud account, a RAM administrator, a working RAM user, and a RAM role for applications.
3. Configure MFA for the root account and require MFA for RAM users signing in to the console.
4. Create a dedicated administrative identity with `AdministratorAccess` and a working identity with only the necessary permissions.
5. Test *allowed* and *denied* permissions, and identify cases where console MFA does not apply to API access.
6. Establish procedures for lost MFA devices, revoking permissions, and tracking sensitive actions with ActionTrail.

## 2. Why Both MFA and Account Separation Are Needed

Suppose a team operates a Java/Spring Boot application on ECS. Uploaded data resides in OSS, and the database is on RDS. A developer needs to download files from a test bucket to debug an issue. If the developer uses the root account, that login session can also modify users, grant permissions, delete servers, manipulate other data, and impact billing across the entire account.

There are two distinct risks:

- **Identity takeover:** A leaked password allows outsiders to sign in. MFA mitigates this risk by requiring an additional verification method such as a TOTP authenticator app or a passkey.
- **Privilege abuse or accidental operation:** A legitimately signed-in user with excessive permissions can still accidentally delete a bucket or grant `AdministratorAccess` to someone else. MFA does not solve this problem; permissions must be constrained using RAM.

For example, an account with MFA enabled that still uses `AdministratorAccess` to read OSS files every day still faces the risk of accidental operations after signing in. Conversely, a RAM user with read-only OSS access but no MFA enabled can be compromised if their password leaks. The two control layers complement each other.

### 2.1. Recommended Identity Model

| Identity | Resource ownership / privilege | Appropriate usage | Protection rules |
|---|---|---|---|
| **Alibaba Cloud account** (owner account, root) | Resource owner; holds highest privileges and cannot be restricted by RAM policies | Initial setup, account-level operations, recovery when needed | Strong dedicated password, MFA, accurate recovery details; avoid daily use |
| **RAM administrator** | RAM user attached with `AdministratorAccess` policy, holding broad administrative rights over cloud resources | Permission administration, infrastructure configuration when assigned | Individual personal identity, mandatory MFA; used only when performing admin duties |
| **Working RAM user** | No default permissions; granted policies or permissions via groups/roles | Development, viewing logs, reading OSS, scoped operations | Individual personal identity, MFA, least privilege |
| **RAM role for tasks/applications** | Permissions defined by policy and trust relationship (trust policy); no long-term login password | ECS or Java services obtaining temporary credentials via STS | Restrict who may assume the role, scope permissions, and limit token lifetime |

**Key point:** `AdministratorAccess` is a very powerful permission and is appropriate only for people who genuinely need administrative access. Creating a RAM administrator does **not** make that account the resource owner or completely replace all account-level operations. An individual may need **two separate RAM identities**: a daily working identity and an administrative identity used only when necessary.

```mermaid
flowchart TD
    Owner["Alibaba Cloud account\nMFA + secure custody"] -->|Create identities and grant permissions| Admin["RAM administrator\nMFA + AdministratorAccess"]
    Admin -->|Grant least privilege| Work["Working RAM user\nMFA + task-based permissions"]
    Work -->|Allowed to assume role when needed| Role["RAM role\nTemporary STS credentials"]
    Work -->|Read authorized data| OSS["OSS / ECS / RDS"]
    Role -->|Call APIs within role scope| OSS
```

The diagram illustrates a typical flow of responsibility and delegation; it does not imply that the RAM administrator must manually grant every permission for every single action. In large organizations, permission management may be delegated to a specialized team with narrower permissions than `AdministratorAccess`.

## 3. Understanding MFA Properly on Alibaba Cloud

**MFA (Multi-Factor Authentication)** requires an additional verification method beyond a password. With a virtual MFA device using TOTP, an authenticator app generates a six-digit code that typically changes every 30 seconds. **Passkeys** use device-bound authentication and may incorporate device biometrics or a PIN. Permitted methods also depend on identity type and security policies.

The console login flow using password and MFA can be understood as follows:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Alibaba Cloud Console
    participant M as MFA Device
    participant R as RAM / Permission Policies
    U->>C: Enter identity and password
    C-->>U: Request additional verification step
    U->>M: Open authenticator app or passkey
    M-->>U: Verify / provide valid code
    U->>C: Complete MFA
    C->>R: Determine identity permissions
    R-->>C: Permitted operation scope
    C-->>U: Grant access according to assigned permissions
```

Two configuration locations must be distinguished:

| Target | Configuration location | Points to remember |
|---|---|---|
| **Alibaba Cloud account** | **Account Center → Security Settings → Account Protection** | Protects the root account itself; not replaced by RAM MFA policies |
| **RAM user** | **RAM console → Settings → MFA** and each user's **Identities → Users** page | A global policy can require all RAM users to use MFA; each user needs an appropriate method bound |
| **RAM user signing in via SSO** | SSO / identity provider (IdP) configuration and related policies | Password and MFA settings on the RAM console login profile may not apply to SSO sessions |
| **Application calling OpenAPI via AccessKey** | IAM/RAM policies, credentials, roles, and STS | Console sign-in MFA does **not** automatically protect a leaked AccessKey |

According to Alibaba Cloud documentation, starting **March 17, 2025**, the provider has been gradually rolling out MFA requirements for RAM user sign-ins; the **Force all users** policy is the default option described in current RAM security documentation. RAM users attached with `AdministratorAccess` must use MFA when signing in, even under configurations that allow reduced MFA frequency for other users. Because policies and interfaces can change, inspect the actual state of your account rather than assuming full protection is already active.

### 3.1. Choosing an MFA Method

- **Passkey:** Suitable for human identities needing high protection with compatible devices and browsers; uses device-bound authentication and supports passwordless sign-in in flows permitted by Alibaba Cloud.
- **Virtual MFA device (TOTP):** Suitable for broad deployment; uses compatible apps such as the Alibaba Cloud app, Google Authenticator, or other TOTP tools. The device clock must be synchronized for codes to be valid.
- **Supported backup/recovery methods:** Set up an additional method according to policy and account type. Some security email methods have different scopes between sign-in verification and sensitive operations; check the specific configuration screen.

Do not screenshot, send via chat, commit to Git, or publicly store the **TOTP initialization QR code/secret**: anyone holding this secret can generate the exact same codes as the real device. Do not share a single personal MFA device among multiple people solely for administrative convenience.

## 4. Preparing the Lab Environment

Practice in an account or cloud project you are authorized to manage. Prepare:

1. Root account sign-in access and permissions to make RAM changes; valid email address, phone number, or recovery channels.
2. A TOTP authenticator app or passkey device. Have an organizationally managed backup access option to avoid locking yourself out.
3. At least two independent browser windows/sessions (for example, one root account session and one RAM user session) to test without mixing up identities.
4. A test OSS bucket, such as `demo-alibaba-lab`, containing a harmless file `readme.txt`. Replace the sample name with a bucket belonging to your account.
5. Desired permission table: who needs read, write, or management access, on which resources, and in which environment.

Before making changes, record **non-sensitive** details such as RAM user names, policy names, resource scopes, and test results. Do not record passwords, AccessKey secrets, TOTP codes, or session tokens in logs or reports.

## 5. Step 1 — Enable MFA for the Alibaba Cloud Account (Root Account)

Securing the root account should be completed before granting permissions to other accounts.

1. Sign in to **Account Center** with the Alibaba Cloud account.
2. Open **Security Settings**, locate **Other Settings** and **Account Protection**, then select **Set up** or the equivalent action. Button names may vary by interface version.
3. Choose the protection scope and verification method. If using **virtual MFA**, complete identity verification via the registered email or phone number as instructed on screen.
4. Open the authenticator app, scan the QR code on the MFA binding page, and enter the current TOTP code to finish binding the device. Do not save the QR code in screenshots or shared records.
5. Verify that Account Protection shows as enabled. Sign out, sign back in, and confirm that additional verification works according to the chosen method.
6. Confirm that the organization knows the account recovery procedure and keeps contact details up to date.

**Completion criteria:** The root account has a valid MFA method that works on sign-in or in the selected protection scenario, and the team no longer needs to share the root password for routine tasks.

MFA does not replace password and device protection. Users must remain vigilant against phishing sign-in pages, hijacked sessions, or unexpected MFA approval prompts.

## 6. Step 2 — Configure the RAM MFA Policy

In the **RAM console**, signed in with the root account or an identity with RAM management permissions:

1. Select **Settings** in the RAM navigation bar.
2. Under **MFA**, select **Modify**.
3. Check **Allowed MFA devices** and the **MFA for RAM user sign-in** option.
4. For this lab, select **Force all users** and save. If it is already the default, record the status rather than changing it.
5. Check the option to remember MFA for 7 days and options that require MFA only for unusual logons. For high-security environments, avoid inadvertently creating exceptions that weaken controls.
6. Ensure RAM users can register an accepted verification method, or that the administrator has a plan to assist with device binding.

**Scope of this step:** Settings in RAM apply to RAM users within the account and do not enable MFA on behalf of the root account. Each RAM user must bind an MFA method when required. In environments using **CloudSSO** or SSO federation with an IdP, authentication policies must be checked separately at the IdP and in the identity federation flow.

Comparison table of modes:

| RAM sign-in policy | Meaning | Notes for the lab |
|---|---|---|
| `Force all users` | Requires MFA when a RAM user signs in through flows governed by this policy | **Recommended** as baseline |
| `Depend on each user` | Relies on each individual RAM user's MFA setting | Suitable only when mechanisms ensure no user is missed |
| `Required Only for Unusual Logon` | Challenges MFA only in situations Alibaba Cloud deems unusual | Does not replace consistent MFA requirements for sensitive accounts |

Option names may be translated or slightly changed. The critical rule remains having a global policy and verifying its effect on the actual sign-in type.

## 7. Step 3 — Create a Dedicated RAM Administrator

A dedicated administrator can operate infrastructure without using the root account every day. This also ties actions to a specific identity in logs.

1. In **RAM console → Identities → Users**, select **Create User**.
2. Enter a logon name clearly identifying the owner, such as `ops-admin-anh`; enable **Console Access**. Do not create an AccessKey for the user if the role only needs console access.
3. Use a sufficiently strong initial password, enable **Password Reset on Next Logon**, and set **MFA is required**.
4. During **Add Permissions** or **Grant Permission**, attach the system policy **`AdministratorAccess`** at the account scope if this person genuinely holds full resource administration responsibilities.
5. Sign out of the root session. Sign in via **RAM user logon** using the appropriate username/account identifier; change the initial password and bind the MFA device as prompted.
6. Verify the administrator can open expected resource management pages (such as ECS, OSS, RAM). Then safeguard the root account credentials and stop using them for routine operations.

**High-privilege note:** `AdministratorAccess` can manage a vast number of resources and alter permissions. Attach this policy only to the exact number of administrators needed, never as a default permission for all staff. If organizational policy allows, use a RAM role with temporary elevated privileges for special tasks instead of retaining broad administrative rights at all times.

Do not share a single `administrator` username and password across the team. Everyone performing administrative actions needs an individual identity so access can be revoked and audited.

## 8. Step 4 — Create a Working RAM User with Least Privilege

Suppose employee Anh needs to read images in bucket `demo-alibaba-lab` to investigate an application bug, but must not modify or delete images and must not administer infrastructure.

1. Create RAM user `dev-anh` with **Console Access** if Anh needs the console, require password reset on first sign-in, and enable MFA.
2. Do not attach `AdministratorAccess` to `dev-anh`. A new RAM user has no resource access until explicitly granted.
3. Identify the exact required operations: listing objects in the bucket and reading object contents. Granting permissions by **action name and resource** is easier to verify than granting service-wide access.
4. Go to **RAM console → Permissions → Policies** (or the Policies section in the current UI), choose **Create Policy**, and enter the JSON policy below; a suggested name is `ReadDemoAlibabaLabObjects`.
5. Attach the policy to `dev-anh` on the user's permissions page (or through an appropriate RAM user group).
6. Sign in as `dev-anh` and verify the results against the matrix in Section 9.

### 8.1. Sample RAM Policy: List and Read Objects in One OSS Bucket Only

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:demo-alibaba-lab"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-alibaba-lab/*"
    }
  ]
}
```

Explanation:

- `Version: "1"` is the RAM policy syntax version.
- `Effect: "Allow"` permits only the listed actions; this policy adds no write, delete, or IAM administrative permissions.
- `oss:ListObjects` applies to the **bucket ARN** `acs:oss:*:*:demo-alibaba-lab`.
- `oss:GetObject` applies to the **object ARN** `acs:oss:*:*:demo-alibaba-lab/*`.
- The `*` character in the ARN is a wildcard per Alibaba Cloud rules; here, scope is narrowed primarily by **bucket name**. Replace the sample bucket name with your real bucket name.

**Intentional limitation of the example:** The policy above suffices for direct operations via **OSS SDK/CLI**; when browsing the **OSS console**, the UI also calls auxiliary APIs such as `oss:ListBuckets`, `oss:GetBucketInfo`, or `oss:GetBucketAcl`. Consequently, the UI may report missing permissions even though `GetObject` succeeds via API. Add only necessary auxiliary actions after checking the documentation and console usage requirements; do not open `oss:*` or `Resource: "*"` just to silence UI errors.

If staff need to work on test ECS instances, create a separate policy for the test environment's actions and instances. Do not automatically reuse that policy on production ECS. As the team grows, permissions can be managed by **RAM user groups** (e.g., a log-reader group or developer group) to reduce manual assignment errors.

### 8.2. Separating Permissions by Actual Task

| Task | Identity used | Example permissions |
|---|---|---|
| Read lab bucket objects for debugging | `dev-anh` | `oss:ListObjects` and `oss:GetObject` on the exact bucket |
| Update RAM configuration, create users, and assign policies within delegated scope | `ops-admin-anh` or scoped admin role | Relevant RAM management permissions; `AdministratorAccess` only when the task truly requires it |
| Deploy services to the test environment | CI/CD identity or separate deployment role | Deployment permissions for test resources, revocable |
| Spring Boot program on ECS reading OSS | Workload RAM role | Bucket-scoped OSS read permissions; temporary STS credentials |

**Do not take an AccessKey from the root account** to embed in applications. Console sign-in MFA does not require an OTP code for every API call. For Java programs on ECS, ACK, or serverless services, prefer supported **RAM role** attachment mechanisms and **STS temporary credentials**. Reading/writing long-term AccessKeys in `application.yml`, Git, or logs creates credential exposure risks independent of MFA.

## 9. Step 5 — Verify Using a Permission Matrix

Sign in with each identity in a separate session. Only test operations on permitted lab resources; for write/delete test cases, you may use a permission simulation/check mode, or attempt to create a harmless object in a test bucket and expect the operation to be blocked before execution.

| Test case | Identity | Action | Expected result |
|---|---|---|---|
| T1 | Alibaba Cloud account | Sign in via configured protection scenario | Additional verification required per Account Protection |
| T2 | `ops-admin-anh` | Console sign-in | MFA prompted; authorized to open expected admin pages |
| T3 | `dev-anh` | Console sign-in | MFA prompted per RAM policy |
| T4 | `dev-anh` | Call `ListObjects` and `GetObject` on `demo-alibaba-lab` | **Allowed**, for the intended bucket/objects |
| T5 | `dev-anh` | Call `PutObject` or `DeleteObject` on the lab bucket | **Denied** if no other policy grants permission |
| T6 | `dev-anh` | Read objects in an out-of-scope bucket or manage RAM users | **Denied** if no additional permissions exist |
| T7 | `dev-anh` | Open OSS console to view the bucket list | May lack auxiliary API permissions; check cause before relaxing policy |

If test T5 or T6 is **allowed**, check the combined policies from user, group, role, and other delegations. A narrow allow policy is insufficient to restrict permissions if the identity simultaneously holds another broader allow policy.

Lab results should be recorded in the following structure:

```text
Test account: dev-anh
Sign-in type: RAM console, MFA required and completed
Expected policy: ReadDemoAlibabaLabObjects
T4 - OSS GetObject (lab bucket): ALLOW
T5 - OSS PutObject (lab bucket): DENY
T6 - Out-of-scope resource access: DENY
Anomalies and root cause: [leave blank if none]
```

Do not record passwords, MFA codes, STS tokens, or AccessKeys in the result file.

## 10. Operating Safely After Configuration

### 10.1. Daily Operational Rules

- Use a **working RAM user** for reading system documentation, viewing logs, development, and routine operations.
- When administrative changes are required, use a **dedicated administrative identity** or a controlled privileged RAM role; complete the work and return to the daily identity.
- Grant exact actions and resources; re-evaluate permissions after projects end, roles change, or personnel leave the team.
- If API access is not needed, do not create AccessKeys. If programmatic access is needed, prefer RAM roles and STS over long-term AccessKeys; do not place secrets in source code.
- Review global MFA policies and how they apply to SSO. Do not treat the fact that a user has bound an MFA device as certainty that policy enforces MFA on every login.
- Keep the root account and recovery methods under designated custodianship; document incident handling procedures without storing secrets in shared documents.

### 10.2. Monitoring and Auditing with ActionTrail

**ActionTrail** records many resource and RAM operational events across API/console, helping identify the calling identity, timestamp, and operation type. Pay particular attention to events involving:

- Identity creation such as `CreateUser`; access method changes such as `CreateLoginProfile` or `CreateAccessKey`.
- Permission changes such as `AttachPolicyToUser`, `AttachPolicyToGroup`, `AttachPolicyToRole`.
- MFA binding such as `BindMFADevice` and operations altering credentials.

During investigations, correlate **who did what, when, and on which resource**. Giving each individual their own RAM identity improves traceability. Organizations with long-term retention requirements should configure ActionTrail event delivery to Log Service or OSS per internal policy.

### 10.3. Permission Change and Handover Workflow

For example, when an employee transfers to a new team:

1. Confirm the permissions genuinely required by the new role.
2. Detach policies or groups granting permissions for the old team.
3. Grant a new narrowly scoped policy; re-verify using one allowed operation and one operation that must be blocked.
4. Review any remaining AccessKeys, assumable roles, login sessions, and MFA channels per policy.
5. Keep an audit trail of the change.

For departing personnel, revoke or disable related identities and credentials following the organization's deprovisioning workflow, and check operational dependencies before disabling the account.

## 11. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| TOTP code is always invalid | Device clock skewed; wrong account selected in app; code just expired | Enable automatic time sync, verify the correct account entry, and try a fresh code; avoid uncontrolled repeated attempts |
| RAM user lost MFA phone | Bound MFA device is no longer usable | Contact the Alibaba Cloud account owner or authorized RAM administrator to **unbind/rebind** the device per identity verification workflow |
| Root account lost MFA, cannot sign in | Device lost or insufficient recovery info | Use the official recovery workflow of Alibaba Cloud Account Center/support; proof of account ownership will be required |
| MFA enabled in RAM, but some sessions do not prompt for a code | SSO session, verification remembrance mechanism, or unusual-logon-only policy | Check session type, MFA policy, logon profile, and IdP configuration; do not conclude from a single logged-in session |
| AccessKey API calls still work even though user requires MFA at sign-in | Console MFA and API authentication are two separate mechanisms | Delete/disable unnecessary AccessKeys, migrate to roles/STS, inspect policies and secret storage |
| RAM user can read OSS via SDK, but console reports `AccessDenied` | OSS console requires additional bucket listing/info permissions | Identify which API is denied and grant minimum auxiliary permissions if console use is truly needed |
| User can still delete objects even though read policy only grants `GetObject` | User holds another group/role/policy granting write/delete rights | Inspect all permission sources and remove excess rights; retest in the proper identity session |
| An employee must use the root account to get work done | Missing task-based permission analysis, or an account-level operation is needed | Identify required actions and grant them to an appropriate identity where possible; reserve root strictly for what truly requires it |

**Specifically:** **unbinding an MFA device** changes the verification method and does not inherently disable the MFA requirement in the sign-in policy. After recovery, bind a new device and confirm MFA works again.

## 12. Comprehensive Practice Lab

**Scenario:** You are responsible for Alibaba Cloud account security for a Spring Boot project. The team has one infrastructure operator, two developers, and one service running on ECS that needs to read OSS files. The objective is to reduce risk if a user's password leaks or a developer performs an accidental operation.

**Requirements:**

1. Enable and verify MFA for the root account. Record protection status without recording verification codes.
2. Confirm that the RAM global MFA policy requires MFA at sign-in; check that appropriate methods are bound for users.
3. Set up an individual RAM administrator with administrative permissions as needed, distinct from the root identity.
4. Create separate RAM users for each developer; use appropriately scoped policies or groups. One user may only read the lab bucket, while the other may perform only their specific tasks.
5. Design a RAM role for the ECS workload using STS to read the bucket; explain why the application does not need a root account AccessKey.
6. Execute test matrix T1–T7, recording which cases ALLOW/DENY and explaining any failures.
7. Show how to locate user creation, policy attachment, and MFA binding events in ActionTrail.

**Deliverables:** Identity and permission-flow diagram; identity–policy–resource table; screenshot of MFA *status* with sensitive details redacted (if needed); test matrix and remediated discrepancies.

**Passing criteria:** Root account is not shared; operators and working users have distinct identities; MFA applies to the proper flows; developers can read authorized data without write/delete or unauthorized privilege-granting rights; the application uses temporary credentials via a role.

### Self-Check Questions

1. **Why is enabling MFA on the root account insufficient to protect developers?** Because RAM users have their own sign-in mechanism and MFA policies; each user must be managed properly.
2. **Why is granting `AdministratorAccess` to `dev-anh` wrong even if that user uses a passkey?** A passkey reduces identity takeover risk, whereas `AdministratorAccess` still permits administrative actions unnecessary for reading OSS.
3. **Does console MFA prevent use of a leaked AccessKey?** No. You must address the AccessKey, RAM permissions, and migrate to temporary credentials where appropriate.
4. **Why might an OSS read policy for an SDK not work directly in the OSS console?** The console calls additional APIs to display buckets; you must analyze the exact missing permissions.
5. **If an MFA device is lost, should MFA be disabled completely for the RAM user?** No. Follow the verification workflow, unbind the lost device, and rebind a valid device while keeping the MFA requirement active.

## 13. Official Reference Documentation

The links below belong to the Alibaba Cloud Documentation Center; interfaces and options may change over time and across console versions.

1. [Account Center — Configure MFA for your account](https://www.alibabacloud.com/help/en/account/configure-account-mfa): configuring MFA and Account Protection for the root account.
2. [Account Center — Create a RAM user as an administrator](https://www.alibabacloud.com/help/en/account/create-ram-user-as-admin): creating a dedicated administrative account and attaching `AdministratorAccess`.
3. [RAM — Manage RAM user security settings](https://www.alibabacloud.com/help/en/ram/user-guide/manage-security-settings-of-ram-users): global MFA policy, sign-in, and RAM security settings.
4. [RAM — Manage RAM user logon settings](https://www.alibabacloud.com/help/en/ram/manage-console-logon-settings-for-a-ram-user-1): password, MFA, and console logon settings for a RAM user.
5. [RAM — Multi-factor authentication](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-multi-factor-authentication/): MFA methods for RAM users.
6. [RAM — List and read resources in an OSS bucket](https://www.alibabacloud.com/help/en/ram/list-and-read-resources-in-a-bucket): OSS policies for SDK/CLI and additional console permissions.
7. [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview): roles and temporary STS credentials.
8. [ActionTrail — Auditable events of RAM](https://www.alibabacloud.com/help/en/actiontrail/product-overview/auditable-events-of-ram): RAM events queryable during audits.
9. [Account Center — Recover access when virtual MFA is unavailable](https://www.alibabacloud.com/help/en/account/virtual-mfa-not-available-or-ip-mask-restricted-login): official recovery process for root account sign-in access.

**Key takeaway:** MFA is the barrier for identity verification; RAM policies are the barrier for action scope. Protecting the root account, administrators, and daily users with appropriate identities is the first prerequisite for building secure and auditable Alibaba Cloud infrastructure.
