# Trust policies and RAM role assumption permissions on Alibaba Cloud

> **Chapter:** RAM Identity and Access Management
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — Building and operating applications on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, security, and cost control.

A Spring Boot application needs to read files on Object Storage Service (OSS), an engineer needs to inspect logs in another operations account, or a CI/CD pipeline needs to deploy to a testing environment. All three scenarios can use a **RAM role** to grant permissions for a limited time without copying long-term AccessKeys across different systems.

Two questions must be answered before an identity can use a role: **Who is allowed to assume the role?** and **Once assumed, what can the role do?** In Alibaba Cloud, the first question relates directly to the **trust policy** and the **`sts:AssumeRole`** permission; the second question relates to the **permission policy** attached to the role. Understanding this boundary helps avoid `AccessDenied` errors as well as over-privileged grants.

## 1. Learning outcomes

Upon completing this lesson, learners can:

1. Distinguish **RAM user**, **RAM role**, **principal**, **trust policy**, **identity-based policy**, and **role session**.
2. Explain the conditions required for a RAM user/role to call `AssumeRole` successfully and the effective permissions after receiving an STS token.
3. Read, write, and review JSON trust policies with `Principal.RAM`, `Principal.Service`, and related restrictions.
4. Implement and test role switching within the same account or between two Alibaba Cloud accounts, with least-privilege controls.
5. Identify the differences between `sts:AssumeRole`, `ram:PassRole`, console **Switch Identity**, and SSO federation.
6. Diagnose errors on the caller side, trust policy, session policy, and target resource permissions; capture audit trails.

## 2. A RAM role is neither a RAM user nor a RAM user group

A **RAM role** is a virtual IAM/RAM identity attached with permission policies, yet **has no fixed password or AccessKey**. A principal trusted by the role can assume the role; Alibaba Cloud Security Token Service (**STS**) issues temporary credentials for that session.

| Concept | Responsibility | Example |
|---|---|---|
| **RAM user** | Identity typically tied to a person; can use the console or issued credentials | `alice-readonly`, `dev-binh` |
| **RAM role** | Temporary identity carrying a set of permissions when assumed; has its own name and ARN | `oss-audit-reader` |
| **Principal** | The party requesting to assume the role: RAM user, RAM role, cloud service, or federated identity (IdP) | `acs:ram::1000000000000001:user/alice-readonly` |
| **Trust policy** | JSON attached **to the target role** specifying which principals are trusted to assume the role and under what conditions | Allow only `alice-readonly` |
| **Caller's permission policy** | Specifies which role ARNs the caller may invoke `sts:AssumeRole` on | Only `AssumeRole` role `oss-audit-reader` |
| **Role's permission policy** | Specifies which APIs/resources a session can call after assuming the role | `oss:GetObject` on a test bucket |
| **Role session / STS token** | Access rights via temporary credentials after `AssumeRole` succeeds | `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, `Expiration` |

**There is no "role membership list" like a RAM user group.** With a RAM role, "who can enter the role" is determined by the trust policy and `AssumeRole` permission; whereas a RAM user group aggregates users to grant policies to members.

The ARN of a role in Alibaba Cloud has the form:

```text
acs:ram::<ACCOUNT_ID>:role/<ROLE_NAME>
```

For example, `acs:ram::2000000000000002:role/oss-audit-reader` identifies role `oss-audit-reader` belonging to account `2000000000000002`. In a **trust policy**, a RAM user ARN has the form `acs:ram::<ACCOUNT_ID>:user/<USER_NAME>`. In a **permission policy** granting `sts:AssumeRole`, the resource format is typically `acs:ram:*:<ACCOUNT_ID>:role/<ROLE_NAME>` with `*` in the region position per RAM action ARN rules. Both representations must be used in their proper places.

## 3. Two control gates to assume a role

For the `AssumeRole` API called by a RAM user or another RAM role, Alibaba Cloud checks **simultaneously** two decision sources:

1. **Caller's permissions:** the caller's identity-based policy allows `sts:AssumeRole` on the target role ARN.
2. **Target role's trust policy:** `Principal` matches the caller accurately and the statement allows `sts:AssumeRole`, along with any `Condition` present.

If either side lacks `Allow`, the request is denied. An explicit `Deny` or an applicable organization-level guardrail can also block the request.

| Caller allows `sts:AssumeRole`? | Trust policy trusts caller? | Outcome |
|---|---|---|
| Yes | Yes | Can succeed if other policies/conditions do not block |
| Yes | No | `AccessDenied` / cannot assume |
| No | Yes | `AccessDenied` / cannot assume |
| No | No | `AccessDenied` / cannot assume |
| Yes on both sides, but an applicable `Deny` exists | Yes | Denied |

**Do not confuse a trust policy with the role's permission policy.** A role can trust Alice yet have zero OSS permissions granted. In that case Alice can obtain an STS token and still be denied when reading an OSS object. Conversely, if a role has `oss:*` permissions but its trust policy does not trust Alice, Alice cannot obtain an STS token for the role.

```mermaid
flowchart TD
    A["RAM user/role in source account"] -->|"Calls STS AssumeRole"| B{"Caller Allowed sts:AssumeRole\non target role ARN?"}
    B -->|"No"| D["DENY"]
    B -->|"Yes"| C{"Target role trust policy\nAllows Principal and conditions?"}
    C -->|"No"| D
    C -->|"Yes"| G{"Do Control/session policies\nand related Denies block?"}
    G -->|"Yes"| D
    G -->|"No"| E["STS issues temporary credentials"]
    E --> F["Call OSS/ECS/RDS using STS token"]
    F --> H["Evaluate role's permission policy\nand resource controls"]
```

The diagram illustrates the basic flow for `AssumeRole` by a RAM user/role. Federation flows via `AssumeRoleWithSAML` or `AssumeRoleWithOIDC` have different external identity verification mechanisms, covered separately in section 9.

### 3.1. Permissions once assumed

When using the role's temporary credentials, API requests are evaluated under the **role session identity**. Permissions of the original RAM user are not automatically added to the role's permissions. If a `Policy` (session policy) is also passed in `AssumeRole`, that policy **only narrows** the scope granted to the role; it cannot grant permissions exceeding the role's permission policy.

For example, if the role allows reading objects across the whole bucket, while the session policy only allows reading `reports/2026/*`, the session can only read objects within the intersection. Resource-based policies, explicit denies, and Resource Directory control policies (if applicable) can still influence the final decision.

When using **Switch Identity** in the console, you operate with the permissions of the selected role. With the SDK/CLI, commands signed with the STS token use the role's permissions, while commands still signed with the source user's credentials continue using the source user's original permissions.

## 4. Structure of a RAM role trust policy

A trust policy is a JSON document attached to the **target role**. Fields to read:

| Field | Role | Notes |
|---|---|---|
| `Version` | Policy syntax version; e.g., `"1"` | Not the application version or session number |
| `Statement` | List of rules | A role can have multiple statements |
| `Effect` | `Allow` or `Deny` | Check any `Deny` statements if configured |
| `Action` | Permitted action | For basic RAM role examples: `"sts:AssumeRole"` |
| `Principal` | Identity type and ARN or name of the trusted party | Most critical field to limit who can assume |
| `Condition` | Additional conditions on the request | Use only condition keys and operators supported by Alibaba Cloud |

### 4.1. Trusting exactly one RAM user

Suppose target account `2000000000000002` owns role `oss-audit-reader`; only Alice from source account `1000000000000001` is allowed to assume it. Trust policy on the target role:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1000000000000001:user/alice-readonly"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

This **does not yet grant Alice permission** in the source account, and **does not yet grant OSS read permissions** to the role. The two corresponding permission policies must be configured as in section 5.

### 4.2. Trusting all RAM principals of an account

A trust policy can specify the source account as principal:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1000000000000001:root"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

In `Principal.RAM`, the `:root` suffix here **denotes the scope of RAM users/roles within the source account**; it does not mean the root account owner can directly call `AssumeRole`. An Alibaba Cloud account (root) cannot call the `AssumeRole` API or use console **Switch Identity** to assume a RAM role; an appropriate RAM user/role must be used.

Trusting an entire account widens the set of potential principals. Although `sts:AssumeRole` is still checked on the caller side, this approach can result in someone granted an additional policy in the source account suddenly gaining the ability to enter the target role. Whenever possible, **specify the exact user/role ARN** instead of `:root`.

### 4.3. Trusting a RAM role as source

When `build-role` in the source account must transition into `deploy-role` in the target account, change the `RAM` value to:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1000000000000001:role/build-role"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

This is **role chaining**. Role `build-role` must also have a permission policy allowing `sts:AssumeRole` on `deploy-role`. Role chaining increases flexibility for multi-account organizations, but requires tracking `RoleSessionName`/source identity in logs so the original caller is not lost; chained role assumptions have session duration limits per STS rules.

### 4.4. Principal as a cloud service or IdP

A trust policy for an **ECS instance RAM role** has the form:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": [
          "ecs.aliyuncs.com"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Here, the principal is the **ECS service**, not an operator's RAM user. When a supported role is attached to an ECS instance, applications on the machine can obtain temporary credentials via the instance identity mechanism and the Alibaba Cloud SDK. A RAM user directly calling `AssumeRole` on this service role will not succeed if the trust policy does not trust that user.

For enterprise sign-in via **SAML/OIDC**, `Principal.Federated` can hold the identity provider ARN; conditions such as audience/recipient must match the federation flow. The relevant APIs are `AssumeRoleWithSAML` and `AssumeRoleWithOIDC`. Do not copy a SAML application's trust policy to an OIDC application without checking provider type and condition keys.

A **service-linked role** is a special case: its trust policy is managed by the relevant Alibaba Cloud service and typically cannot be edited manually.

## 5. Distinguishing three policies in a single access flow

Running example:

- **Account A** (source) has illustrative ID `1000000000000001` and RAM user `alice-readonly`.
- **Account B** (target) has illustrative ID `2000000000000002`, RAM role `oss-audit-reader`, and bucket `demo-audit-oss-2026`.
- Alice needs to **list and read objects in B's bucket**, and must not upload objects, delete objects, or modify RAM.

Replace all illustrative IDs, role names, and bucket names with real values from your lab environment before applying. The bucket name must exist and be under your authorized control.

### 5.1. Policy A — Trust policy attached to the role in Account B

Use the JSON from section 4.1. `Principal.RAM` must be Alice's ARN in **Account A**, not the role ARN in Account B.

### 5.2. Policy B — AssumeRole permission attached to Alice in Account A

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "acs:ram:*:2000000000000002:role/oss-audit-reader"
    }
  ]
}
```

Analysis:

- `Action` is `sts:AssumeRole`, not `ram:AssumeRole`.
- `Resource` points to the **target role belonging to Account B**.
- This is the **source user's permission policy**; do not write `Principal` in this type of policy.
- Restricting to one specific role avoids opening paths to assume other roles in the same account or multiple accounts.

Alibaba Cloud has a system policy `AliyunSTSAssumeRoleAccess`. This policy usually allows assuming RAM roles across a broad scope; in labs or production, prefer a custom policy with `Resource` specifying the exact target role to uphold least privilege.

### 5.3. Policy C — OSS access permission attached to the role in Account B

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:demo-audit-oss-2026"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-audit-oss-2026/*"
    }
  ]
}
```

Policy C does **not** help the caller assume the role; it only defines the permissions of the **STS session after assumption succeeds**. This policy does not allow `oss:PutObject`, `oss:DeleteObject`, ECS permissions, or modifying RAM.

When accessing OSS via the **OSS console**, some screens require auxiliary permissions such as `oss:ListBuckets` or bucket metadata read APIs. If OSS SDK/CLI commands with the right action succeed while the console reports missing permissions, identify the auxiliary APIs before expanding the policy; do not grant `oss:*` as a quick fix.

### 5.4. Policy placement comparison table

| Policy | Attached where? | Has `Principal`? | Used for what? |
|---|---|---|---|
| **A: Trust** | B's RAM role `oss-audit-reader` | Yes, specifying Alice in A | Confirms **who** is trusted to assume |
| **B: Caller permission** | A's RAM user `alice-readonly` | No | Lets Alice call `sts:AssumeRole` on the exact ARN |
| **C: Role permission** | B's RAM role `oss-audit-reader` | No | Lets the session read OSS objects in B |

If A or B is missing, no STS token is issued. If C is missing, an STS token can be obtained, but OSS cannot be read. This is how to isolate errors by **stage** of the request.

## 6. Lab 1 — Assume role between two Alibaba Cloud accounts

**Objective:** deploy the three policies from section 5 across two lab accounts, test one permitted operation and denied operations. Both accounts must be within the scope you are authorized to manage; do not use production data or root account AccessKeys.

### 6.1. Lab architecture

```mermaid
sequenceDiagram
    actor Alice as Alice (RAM user, Account A)
    participant STS as Alibaba Cloud STS
    participant Role as oss-audit-reader (Account B)
    participant OSS as OSS bucket (Account B)
    Alice->>STS: AssumeRole(RoleArn B, RoleSessionName)
    STS->>STS: Check Alice's policy B
    STS->>Role: Check trust policy A on target role
    Role-->>STS: Allow Principal Alice
    STS-->>Alice: Temporary AccessKeyId, AccessKeySecret, SecurityToken, Expiration
    Alice->>OSS: GetObject signed with STS credentials
    OSS->>Role: Check permission policy C
    Role-->>OSS: Allow GetObject in lab bucket
    OSS-->>Alice: Return object or error per current permissions
```

### 6.2. Preparation

1. In Account A, have RAM user `alice-readonly` managed under secure login policies. Prepare an appropriate authentication method for the CLI if practicing via API.
2. In Account B, create lab bucket `demo-audit-oss-2026` (or another valid name), and add object `reports/example.txt` with non-sensitive content.
3. Verify RAM management permissions of the person configuring both accounts. The person setting up must be able to create roles, attach policies, and edit trust policies; **do not** use root credentials in code.
4. Note both Account IDs; Account A is **where the caller resides**, and Account B is **where the role and resources reside**.

### 6.3. Steps in Account B: create the role and OSS read permissions

1. Log in as Account B's RAM administrator.
2. Open **RAM console → Identities → Roles → Create Role**.
3. Select principal type **Cloud Account**, then **Other Account**, and enter Account A's ID. Create role named `oss-audit-reader`.
4. Open the role details, go to **Trust Policy → Edit Trust Policy**, and replace the broad `:root` principal with **Alice's exact ARN** as in Policy A. Save.
5. In the role's permissions section, create/attach custom permission policy C for reading the lab OSS bucket.
6. Confirm the role has ARN `acs:ram::2000000000000002:role/oss-audit-reader` and holds no permissions beyond the intended scope.

Menu labels may vary slightly by console version. Changing a trust policy requires caution because it can cut off access for applications currently using the role; in a newly created lab, no systems depend on it yet.

### 6.4. Steps in Account A: allow the exact caller to AssumeRole

1. Log in to Account A's RAM console as someone with user-management permissions.
2. Create custom policy B with `sts:AssumeRole` and `Resource` pointing to the role in Account B.
3. Attach policy B to `alice-readonly` (or a dedicated group for the exact personnel).
4. Verify the user is not simultaneously attached a policy allowing assumption of all roles or unnecessary broad admin permissions.
5. Ensure Alice can authenticate securely on the console or CLI, and has MFA configured appropriately for the sign-in method.

### 6.5. How to test via console

1. Log in to the Alibaba Cloud Management Console as **Account A's RAM user Alice**.
2. Open the account menu in the top-right corner and select **Switch Identity**.
3. Enter the target Account ID (B) or supported domain/alias, enter role name `oss-audit-reader`, and confirm.
4. Check the current identity indicator to see that you are operating with the role in **B**, no longer directly as the user in A.
5. Open the relevant OSS resource page. If the console lacks auxiliary APIs, prefer verifying permissions via OSS CLI/SDK with the STS token, or grant exact supplementary display permissions.
6. Finish operations and select **Back to Logon Identity** to return to Alice.

**Note:** after switching, the role session only has the target role's permissions. Someone may be logged into the console as Alice while actual operations carry the `oss-audit-reader` identity; check the account corner before every sensitive operation.

### 6.6. How to test via Alibaba Cloud CLI

In a lab environment with the CLI and valid credentials of the **RAM user**, you can call `AssumeRole` directly. Example syntax (do not run without replacing Account ID, role name, and your profile configuration):

```bash
aliyun sts AssumeRole \
  --RoleArn 'acs:ram::2000000000000002:role/oss-audit-reader' \
  --RoleSessionName 'alice-audit-lab' \
  --DurationSeconds 900 \
  --profile lab-alice
```

`lab-alice` is merely an illustrative preconfigured CLI profile name. Never embed AccessKey ID/secret directly into commands, documents, or logs. A successful command returns a `Credentials` object containing `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, and `Expiration`. **All three credential fields must be treated as secrets**; do not copy real output into submissions or shared screens.

To let the CLI automatically manage obtaining and refreshing temporary credentials, create a RAM role ARN profile and follow the interactive prompts:

```bash
aliyun configure --profile lab-observer --mode RamRoleArn
aliyun sts GetCallerIdentity --profile lab-observer
```

When configuring `lab-observer`, set Account B's role ARN, a traceable `RoleSessionName`, and the appropriate source authentication method. `GetCallerIdentity` confirms the current identity carries the assumed role ARN. Never commit sample output containing real tokens to Git, email, or issues.

For Java/Spring Boot applications, use the Alibaba Cloud SDK with a credential provider supporting RAM roles or temporary credentials; prefer credentials coming from workload identity/instance RAM role if the application runs on ECS instead of storing long-term AccessKeys in `application.yml`.

### 6.7. Scoped permission verification

| ID | Caller / session | Action | Expected |
|---|---|---|---|
| R1 | Alice in Account A | Call `AssumeRole` on role in B | **ALLOW** |
| R2 | Another RAM user without policy B | Call `AssumeRole` on role B | **DENY** |
| R3 | RAM user with policy B but not in trust A | Call `AssumeRole` on role B | **DENY** |
| R4 | STS session of `oss-audit-reader` | `GetObject` on `reports/example.txt` in lab bucket | **ALLOW** |
| R5 | Same STS session | `PutObject` or `DeleteObject` on lab bucket | **DENY** when no extra permissions exist |
| R6 | Same STS session | Read object in out-of-scope bucket | **DENY** when no other grant exists |
| R7 | Caller tries to assume another role not in policy B | `AssumeRole` another role | **DENY** when no other policy permits it |

For DENY cases, use test resources and non-destructive evaluation methods or commands as appropriate. R2/R3 can be configured on two temporary lab users; do not test with production accounts. If R5/R6/R7 succeed unexpectedly, check additional policies from users, groups, roles, and resource-level permissions.

**Minimal lab report:**

```text
Account A: [Mock ID or internally shareable ID]
Caller: alice-readonly
Account B: [Mock ID or internally shareable ID]
Target role: oss-audit-reader
Caller sts:AssumeRole policy: [policy name]
Trust Principal: [Alice ARN, mask ID if needed]
Role permission: [OSS read-only policy name]
R1/R2/R3: ALLOW / DENY / DENY
R4/R5/R6/R7: ALLOW / DENY / DENY / DENY
GetCallerIdentity: [ARN with sensitive info masked]
```

## 7. Lab 2 — Assume role within a single account

If you do not have two lab accounts yet, you can still practice the same principle within **one Alibaba Cloud account**:

1. Create RAM user `lab-reader` and RAM role `test-oss-reader` in the same account.
2. In the role's trust policy, set `Principal.RAM` to the exact ARN of user `lab-reader` in that account.
3. Attach to the user a permission policy for `sts:AssumeRole` only on the ARN of role `test-oss-reader`.
4. Attach `oss:GetObject`/`oss:ListObjects` on the lab bucket to the role; do not attach it directly to the user.
5. Try **Switch Identity** or CLI `AssumeRole`, then test ALLOW reads and DENY writes/deletes as in table R1–R7.

A second account is not needed to understand the trust boundary: the boundary still lies between the **source principal**, **target role**, and **resource**. If OSS reading succeeds before assuming, check whether the source user was directly granted read permissions; that case does not prove the role works.

## 8. Workload roles: ECS, ACK, and Spring Boot applications

When a Spring Boot service on ECS needs to call OSS, a more suitable design is typically:

1. Create a **RAM role with the ECS service as trusted entity**, trust policy containing `Principal.Service = ecs.aliyuncs.com`.
2. Attach a least-privilege permission policy allowing the application to read/write only the required bucket and prefix.
3. Associate the **instance RAM role** with ECS using Alibaba Cloud's role management mechanism.
4. Configure the application to use an SDK-supported credential provider chain/instance role credentials to receive **temporary STS credentials**.
5. Verify the workload's actual permissions; do not put long-term AccessKeys into configurations, container images, or widely shared environment variables.

For ACK, choose the exact workload identity mechanism according to the applicable ACK/Alibaba Cloud documentation (e.g., Pod roles via supported mechanisms), with a trust policy for the corresponding principal. Do not mechanically copy `ecs.aliyuncs.com` to OIDC/ACK or serverless when the principal type differs.

**Critical distinction:** granting `ram:PassRole` to a person or service to **assign/pass a role to another resource** is a separate permission from `sts:AssumeRole` to **directly assume a role and obtain an STS token**. A user allowed to create an ECS instance and attach a role must be evaluated for the action permission and relevant PassRole permission; from that, it does **not** follow that the user can assume the role themselves. Check service documentation to configure the exact action and resource.

## 9. Trust policies for SSO and security conditions

In addition to `Principal.RAM` and `Principal.Service`, trust policies can use `Principal.Federated` to trust an **identity provider** (IdP). Two common flows:

| Flow | Identity proven to STS | Operation | Notes |
|---|---|---|---|
| Regular RAM user / RAM role | RAM identity with `sts:AssumeRole` policy | `AssumeRole` | Must pass both caller policy and trust policy |
| SAML-based role SSO | SAML assertion from valid IdP | `AssumeRoleWithSAML` | Checks trust policy and SAML conditions |
| OIDC-based federation | OIDC token from trusted IdP | `AssumeRoleWithOIDC` | Checks OIDC provider, audience/subject, and relevant policies |
| Cloud workload with instance/service role | Service identity verified by platform | Service role-assumption mechanism | Use right service principal type, do not copy credentials |

With SAML/OIDC, initial authentication occurs at the IdP; do not mechanically apply the requirement of granting a RAM identity-based `sts:AssumeRole` policy to external users as with RAM users. The scope and accuracy of `Principal.Federated` and `Condition` become the decisive factors.

### 9.1. Additional trust conditions

A trust policy can include `Condition` to restrict assumption scenarios, such as conditions related to MFA, source IP, external ID, or federation attributes, **if the condition keys and operators are supported by Alibaba Cloud for the corresponding action**.

Principles when adding conditions:

- Choose conditions based on the threat model. With external account partners, `ExternalId` can help mitigate confused deputy risks if the integration supports it.
- Source IP conditions may be unsuitable for workloads behind NAT, proxies, or changing IPs; verify the actual network path before applying.
- Requiring MFA for humans fits interactive environments, whereas ECS workloads do not enter TOTP codes like staff.
- Do not guess condition key names or JSON structures; consult the official condition keys table before deploying to real environments.
- Change one condition at a time in a lab environment, testing both ALLOW and DENY paths to avoid accidentally locking out operational workflows.

## 10. Role sessions, duration, and session policies

After `AssumeRole` succeeds, STS issues time-limited credentials. Attributes to know:

| Component | Meaning | Practice |
|---|---|---|
| `RoleArn` | Role requested to be assumed | Use the exact ARN, do not pick a role name loosely |
| `RoleSessionName` | Session name to distinguish requests/investigate logs | Use short, consistent names by system and attach caller context |
| `DurationSeconds` | Requested lifetime of STS credentials | API default is typically 3,600 seconds; minimum 900 seconds and bounded by the role's max duration |
| `Policy` (optional) | Session policy narrowing permissions for the assumption | Only grant the minimum permissions needed for the session |
| `Credentials` | AccessKey ID, AccessKey secret, SecurityToken, and Expiration | Keep all three factors secret and refresh before expiration |

**Example of narrowing session permissions:** a role has permission to read all objects in bucket `demo-audit-oss-2026`, yet this session only needs to read path `reports/2026/*`. Pass session policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-audit-oss-2026/reports/2026/*"
    }
  ]
}
```

With this session policy, the session does not automatically retain object-listing permissions if the session policy does not allow the list action. Nor can `Policy` be used to grant `oss:DeleteObject` if the role lacks delete permissions in the first place.

Each returned STS token remains valid until expiration; issuing a new token **does not automatically invalidate** old tokens. When token exposure is suspected, trigger incident response procedures and revoke permissions per latest STS/RAM guidance rather than merely changing the session name.

## 11. Common misconfigurations

| Symptom | Common cause | How to verify and fix |
|---|---|---|
| `You are not authorized to do this action` immediately at `AssumeRole` | Caller lacks `sts:AssumeRole` or resource ARN is wrong | Open caller's permission policy and verify target role ARN |
| Has `sts:AssumeRole` policy yet still fails | `Principal` in trust policy does not match source user/role/account | Open target role's **Trust Policy**, verify Account ID, `user/` or `role/` type, name, and case |
| Alice can assume role A but cannot enter role B | Role chaining missing caller policy on role A or trust on role B | Check role A's `sts:AssumeRole`, then role B's `Principal` |
| Console **Switch Identity** cannot find role | Typo in target account ID, alias, or role name | Verify role ARN and name in RAM console of the owning account |
| `AssumeRole` succeeds yet `GetObject` gets `AccessDenied` | Role lacks OSS permissions, wrong bucket ARN, session policy blocks, or Deny exists | Inspect role's permission policy, session policy, bucket policy, and guardrails |
| User can read OSS without assuming the role | Source user has direct OSS policy | Re-check `GetCallerIdentity` and permissions of the identity signing the request |
| Calling `AssumeRole` with root AccessKey fails | Alibaba Cloud root account is not a valid principal to directly call this API | Use an authorized RAM user/role, do not use root |
| ECS service role cannot be assumed directly by a user | Trust policy contains only `Principal.Service` | Use instance role mechanism for workloads; do not loosen trust just for convenient testing |
| STS token works then expires | `Expiration` reached, application did not refresh credentials | Use an appropriate SDK credential provider, refresh before token expiry |
| Partner can assume more roles than expected | Caller has broad policy and target role trusts whole account | Narrow `sts:AssumeRole.Resource` and `Principal.RAM`; check denies/guardrails |

When debugging, start with the question: **"Failed to obtain the token, or already got the token yet the target API was denied?"** If it failed at `AssumeRole`, focus on caller permissions and trust policy. If the token was already obtained, focus on role permissions, session policy, and resource permissions.

## 12. Auditing, changing trust, and revoking permissions

Issuing/accessing via roles is a traceable activity. **ActionTrail** can provide information for API operations such as `AssumeRole`, RAM role management, and policy changes, depending on configuration and event retention capabilities. When investigating:

1. Record `RoleArn`, `RoleSessionName`, source/target Account IDs, UTC timestamp, API operation, and error code; do not store tokens/secrets.
2. Verify which user/role was the real caller; avoid concluding solely from UI display names.
3. Cross-check recent trust policy and permission policy changes around the time of the incident.
4. Inspect activity events on OSS/ECS/RDS performed by the role session after assumption.
5. If role chaining is used, maintain naming conventions for session names and supported source identity/tracing mechanisms to link the identity chain.

**When revoking permissions:** you can remove the caller's `sts:AssumeRole` or remove the principal from the target role's trust policy to block **new assumptions**. However, already issued STS tokens may remain alive until expiration; when responding to token leakage, follow Alibaba Cloud's token revocation procedures (e.g., modifying/revoking the role's permissions or supported emergency response measures). Do not assume deleting a trust principal immediately invalidates all existing sessions.

Changing a trust policy on a role currently used by ECS, pipelines, or staff can cause disruptions. In production, assess dependency scope and test before updating.

## 13. Principles for designing secure role assumption permissions

1. **Trust only necessary principals:** use specific user/role ARNs when possible; avoid `:root` for an entire account unless genuinely required.
2. **Restrict caller-side policies:** `sts:AssumeRole` with specific target role ARNs; avoid `Resource: "*"` and permission to assume arbitrary roles.
3. **Restrict role-side permissions:** only actions and resources serving one task; separate `test`/`staging`/`production` roles.
4. **Prefer temporary credentials:** workloads use appropriate roles; never put credentials into source code, images, logs, or document repositories.
5. **Use session policies when multiple access levels exist:** specific sessions are narrowed by customer, prefix, or task.
6. **Verify both paths:** test one **ALLOW** action and at least one **DENY** action using the exact assumed identity.
7. **Review and audit periodically:** check stale principals, unused roles, excess permissions, and role chaining trails.
8. **Maintain recovery measures:** account for caller account lifecycle, modified policies, expired tokens, and owners responsible for handling `AccessDenied`.

To control cost and operational risks, separate a billing/monitoring read-only role from an infrastructure operations role. A RAM role does not directly cap costs; it only restricts the ability to invoke APIs that can create/delete resources or incur charges.

## 14. Reinforcement exercise

**Scenario:** A company has `Dev` (A) and `Prod` (B) accounts. DevOps from A needs to observe application logs in B for 15 minutes to analyze a Spring Boot error. This person **must not** modify ECS, delete OSS, grant RAM permissions, or modify RDS.

**Tasks:**

1. Draw the diagram `source user/role → STS AssumeRole → target role → Log Service` and mark the placement of each policy.
2. Propose a trust policy trusting only a dedicated RAM user or role from A. Explain why `acs:ram::<ACCOUNT_A>:root` should not be trusted by default.
3. Write an identity-based policy in A allowing `sts:AssumeRole` only on the exact ARN of B's observation role `prod-log-observer`.
4. Describe the permission policy attached to the role in B, granting only necessary log-read APIs on an appropriate resource scope; look up exact SLS permissions against real resources upon deployment.
5. Use `DurationSeconds` equal to `900` for the API test session; verify the caller with `GetCallerIdentity`.
6. Build a test table with at least four cases: right user + right trust; user missing policy; user not in trust; session with sufficient read permissions blocked when modifying/deleting.
7. Describe how to revoke new assumptions and how to respond if a still-valid session token is leaked.

**Pass criteria:**

| Criterion | Expected evidence |
|---|---|
| Correctly explains two-sided `Allow` | Diagram and two policies attached on the right sides |
| Distinguishes trust/role permissions | Separate policy for the role's log-read permissions |
| Controls specific principals | Does not allow the entire source account to assume by default |
| Maintains duration and traceability | Includes `RoleSessionName`, `DurationSeconds`, `GetCallerIdentity` |
| Verifies least privilege | Includes ALLOW/DENY scenarios and explanations of results |
| Safe revocation | Distinguishes blocking new assumptions from handling already-issued tokens |

### Self-check questions

1. **A role has a trust policy trusting Alice; Alice lacks `sts:AssumeRole`. Can Alice enter?** No. The trust policy is one half; the caller still needs `sts:AssumeRole` permission for that role.
2. **Alice has `sts:AssumeRole` permission on role R, yet R's `Principal` trusts only Bob. What happens?** `AssumeRole` is denied.
3. **Alice has assumed R. Are OSS requests evaluated against Alice's permissions or R's?** Against the permissions of role session R (and related controls), not automatically merged with Alice's original permissions.
4. **Does `Principal.RAM = acs:ram::<ACCOUNT_ID>:root` allow the root account to call the `AssumeRole` API?** No. It represents RAM principals belonging to the trusted account, not turning root into a valid caller.
5. **Does `ram:PassRole` replace `sts:AssumeRole`?** No. PassRole pertains to assigning/passing a role to a service, whereas AssumeRole is the action of obtaining STS credentials to act as the role.
6. **Can a session policy be used to grant extra `oss:DeleteObject` even though the role only has `oss:GetObject`?** No. A session policy only further restricts the role's permissions.
7. **Does removing a principal from a trust policy automatically expire all old STS tokens immediately?** That cannot be assumed; handle already-issued sessions according to appropriate revocation/incident response mechanisms.

## 15. Official reference documentation

The links below belong to the Alibaba Cloud Documentation Center. Screen names, actions, ARN scopes, and conditions may change by version; before applying to production, consult the documentation for the actual service and account.

1. [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview): role concepts, trust policies, sessions, role chaining, and permission policies.
2. [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role): assumption prerequisites, console Switch Identity, CLI/SDK, and token duration.
3. [RAM — How RAM evaluates policies when a role is assumed](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role): why both identity-based policy and trust policy must allow.
4. [RAM — Modify the trust policy of a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/edit-the-trust-policy-of-a-ram-role): JSON principals for accounts, users, roles, ECS services, and federation.
5. [RAM — Create a RAM role for a trusted Alibaba Cloud account](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-alibaba-cloud-account): steps to create same-account or cross-account roles.
6. [RAM — FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens): `AssumeRole` errors, session policies, token lifetime, and handling leaked tokens.
7. [RAM — Resource authorization reference](https://www.alibabacloud.com/help/en/ram/api-ram): actions and ARN formats in permission policies.
8. [RAM — Cross-account access by using a RAM role](https://www.alibabacloud.com/help/en/ram/use-cases/use-a-ram-role-to-grant-permissions-across-alibaba-cloud-accounts): delegating and revoking permissions across accounts.

After this lesson, learners should recognize three independent scopes in access via a RAM role: **which caller is allowed to call `AssumeRole`**, **who the target role trusts**, and **what the role session may operate on**. Only when all three are configured accurately can the system issue controlled temporary permissions for humans, applications, and multi-account environments on Alibaba Cloud.
