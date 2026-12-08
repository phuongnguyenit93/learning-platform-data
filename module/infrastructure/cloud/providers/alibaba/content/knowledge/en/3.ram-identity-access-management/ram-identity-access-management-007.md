# Cross-account resource access authorization on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration. When an organization divides systems into multiple accounts to isolate environments, responsibilities, and costs, controlled access **from one account to resources in another account** becomes necessary. This lesson in the **RAM Identity and Access Management** chapter explains that authorization mechanism, from principles to a verifiable example.

Central scenario: the operations team in **Account A** needs to read logs in an OSS bucket of **Account B**. Instead of sharing Account B's long-term AccessKey, B's administrator creates a **RAM role** with bucket-read permissions; an authorized identity in A **assumes the role** and receives **temporary STS** credentials to access it.

> Two layers to distinguish: **permission to assume the role** (who is allowed to take on the role) and **the role's permissions** (once assumed, which resources can be operated on). Both must be configured properly; network connectivity, bucket policies, and service conditions can also influence the final outcome.

## 1. Learning objectives

After completing this lesson, you can:

- Describe the **source account / target account** model, source identity, target RAM role, **trust policy**, **identity policy**, and **STS token**.
- Explain the two steps authorizing `sts:AssumeRole`, while distinguishing trust policies from policies granting access to OSS/ECS/RDS.
- Create an illustrative configuration granting **read-only access to one OSS bucket** across accounts, restricting ARN scope by the principle of least privilege.
- Understand how to access via **Switch Identity** in the console and via Alibaba Cloud CLI/SDK using temporary credentials.
- Distinguish **cross-account RAM roles**, **OSS bucket policies**, **CloudSSO**, and **inter-VPC network connectivity**.
- Verify the executing identity, test success/failure cases, and design revocation, monitoring, and permission review procedures.

## 2. Multi-account governance problem

An enterprise might divide its accounts as follows:

| Account | Purpose | Example resources |
| --- | --- | --- |
| `platform-shared` (A) | Houses operators and centralized management tools | RAM identities, CI/CD systems, monitoring |
| `application-prod` (B) | Runs production workloads | ECS, RDS, log OSS buckets, VPC |
| `application-dev` (C) | Development and testing | Test ECS, OSS, and databases without real customer data |

If someone in A needs to read B's OSS logs, **account A does not naturally own or have access to B's resources**. The bucket owner remains B, and A must have a way to be authorized by B. Practical requirements typically include:

1. The authorized user must have an identifiable identity; never share Account B owner's password or AccessKey.
2. Only the selected log bucket may be read; no deleting objects, modifying bucket policies, or reading other buckets.
3. Access can be revoked without rotating credentials across the entire company.
4. Logs must enable tracing **who** used the role, **when**, and **what action** they performed.
5. For automated applications, a credential refresh mechanism is needed so sessions are not interrupted when STS expires.

A **RAM role** is a virtual identity with policies but **no password and no long-term AccessKey**. A trusted principal can assume the role to receive a temporary permission session. Roles can be assumed by RAM users, other RAM roles, or principals appropriate to each role type.

### Key terminology

| Term | Explanation |
| --- | --- |
| **Source account** | The account housing the original identity making the access request; A in the example. |
| **Target/resource account** | The account owning the role and target resources; B in the example. |
| **Principal** | The identity calling the API, e.g., a RAM user in A or a RAM role in A. |
| **RAM role** | An assumable temporary identity with its own ARN and policies in the target account. |
| **Trust policy** | A policy **attached to the RAM role**, specifying which principals may assume the role and optional conditions. |
| **Caller identity policy** | A policy **attached to the source RAM user/role**, allowing `sts:AssumeRole` on the target role ARN. |
| **Role permission policy** | A policy **attached to the target RAM role**, specifying actual operations like `oss:GetObject` or `ecs:DescribeInstances`. |
| **STS (Security Token Service)** | The service issuing temporary credentials when an assume-role request is valid. |
| **Role session** | A session with a `RoleSessionName` and expiration; actions using temporary credentials execute under the role's identity. |
| **Resource-based policy** | A policy attached directly to a resource, such as an OSS bucket policy, which can allow/deny principals from other accounts. |

## 3. Two authorization layers and the AssumeRole flow

### 3.1. Conditions that must be satisfied

For a standard **AssumeRole** operation from a RAM user/role in A to a role in B, RAM simultaneously evaluates:

1. **The source identity in A** has a policy allowing the `sts:AssumeRole` action on **B's role ARN**.
2. **The trust policy of the role in B** has a `Principal` matching the identity in A and allows `sts:AssumeRole`, while satisfying any accompanying conditions.

If either condition fails, the AssumeRole call is denied. Once STS is issued, **B's role policy** and resource-related policies and conditions determine actual read/write permissions. An optional session policy in `AssumeRole` can **further restrict**, never expand beyond the role's permissions.

~~~mermaid
sequenceDiagram
    participant U as "RAM user/role in A"
    participant STS as "Alibaba Cloud STS"
    participant R as "RAM role in B"
    participant OSS as "OSS bucket in B"
    U->>STS: AssumeRole(RoleArn B, RoleSessionName)
    STS->>U: Check identity policy in A
    STS->>R: Check trust policy of role B
    alt Both allow
        STS-->>U: Temporary AccessKey ID + Secret + SecurityToken + Expiration
        U->>OSS: Call API using STS credentials of role B
        OSS->>OSS: Check role policy, bucket policy, and other conditions
        OSS-->>U: Allow or AccessDenied result
    else Denied
        STS-->>U: AccessDenied / AssumeRole error
    end
~~~

Key takeaways:

- **Being able to assume a role does not equal having OSS read permissions.** A newly created role **has no resource permissions** until an access policy is attached.
- **Being allowed to read OSS does not equal being able to assume the role.** Role B may have `oss:GetObject`, yet the principal in A is not trusted.
- When making requests with role B's STS credentials, the permissions used are **role B's permissions** (plus session/resource limits), not an automatic union of RAM user A's and role B's permissions.
- **The root account** does not directly call `AssumeRole` via API under this mechanism; an appropriate RAM user or RAM role must be used. The `...:root` ARN in a trust policy denotes the **account's trust scope**, not an instruction to log in as root and assume a role.

### 3.2. Three policies with different structures

| Component | Where does it live? | What does it contain? | When is it used? |
| --- | --- | --- | --- |
| **Trust policy** | B's RAM role | `Principal`, `Action: sts:AssumeRole`, and optional `Condition` | STS decides **who can assume the role**. |
| **Caller permission policy** | Source RAM user/role in A | `Action: sts:AssumeRole`, `Resource` as B's role ARN | STS decides **whether the caller may request that role**. |
| **Role permission policy** | B's RAM role | Service `Action`, target `Resource`, `Condition` | After assuming the role, the service determines **what the role can do**. |

These are three **functionally distinct** policies. A common mistake is putting `oss:GetObject` into a trust policy, or putting `Principal` into a RAM user's identity-based policy; both stem from confusing trust policies with permission policies.

## 4. Complete example: Account A reads one OSS bucket of Account B

The values below are **illustrative data**, not real account details:

| Attribute | Example value |
| --- | --- |
| Source account A ID | `1111111111111111` |
| Source principal A | RAM user `audit-reader` |
| Target account B ID | `2222222222222222` |
| Target RAM role | `cross-account-oss-reader` |
| Target role ARN | `acs:ram::2222222222222222:role/cross-account-oss-reader` |
| OSS bucket in B | `demo-b-audit-logs` (example only; real bucket names must be valid and unique) |
| Required permissions | List objects and download object contents in the bucket; no modify/delete |

### 4.1. Step 1 — In B, create a RAM role trusted by A

The RAM administrator in Account B opens **RAM Console → Identities → Roles → Create Role**, selects principal type **Cloud Account**, and specifies **Other Account** with Account A's ID. Name the role `cross-account-oss-reader`.

To restrict to a **specific** principal in A, edit the role's **trust policy** in B following this example:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "RAM": [
          "acs:ram::1111111111111111:user/audit-reader"
        ]
      }
    }
  ]
}
~~~

Meaning:

- `Principal.RAM` points to RAM user `audit-reader` in A. **Only this identity** (provided other conditions are met) is permitted to assume the role.
- `Action: sts:AssumeRole` is the trust operation; this policy grants no OSS permissions.
- The trust policy is configured **in B**, not placed on RAM user A.
- `Version: "1"` and the `Statement` structure follow RAM policy syntax.

**Variant requiring caution:** replacing the user ARN with `acs:ram::1111111111111111:root` enables **RAM identities belonging to A** that satisfy `sts:AssumeRole` permissions to assume the role. This is account-level trust in the source account; it does not grant permission per individual and does not mean the root account itself calls AssumeRole. To limit scope, prefer **specific user/role ARNs** and suitable trust conditions.

**Note on A using a RAM role instead of a RAM user:** `Principal.RAM` can be set to the ARN of a source RAM role, e.g., `acs:ram::1111111111111111:role/platform-operator`. In that case `sts:AssumeRole` must be granted to the **source role**, and **role chaining** rules—including session duration limits—must be considered.

### 4.2. Step 2 — In B, attach least-privilege OSS permissions to the role

Create a **custom RAM policy** in B to list and read objects of one specific bucket:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:ListObjects"
      ],
      "Resource": [
        "acs:oss:*:*:demo-b-audit-logs"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:demo-b-audit-logs/*"
      ]
    }
  ]
}
~~~

Attach this policy to RAM role `cross-account-oss-reader` in B.

Explanation of each ARN:

- `acs:oss:*:*:demo-b-audit-logs` targets the **bucket**, used for `ListObjects`.
- `acs:oss:*:*:demo-b-audit-logs/*` targets **objects inside the bucket**, used for `GetObject`.
- The policy omits `oss:PutObject`, `oss:DeleteObject`, and bucket admin permissions, so it does not **grant** those operations.
- Using `oss:*` or `AliyunOSSFullAccess` to "test quickly" grants far too many permissions and violates the read-only requirement.
- With the **OSS Console** UI, auxiliary read APIs may be needed beyond the business permissions above. Identify denied APIs and add **only the minimal permissions**, rather than defaulting to full access.
- If the bucket has a **bucket policy** or security conditions (network, encryption, KMS key, etc.) affecting requests, those conditions must still be satisfied.

### 4.3. Step 3 — In A, allow the principal to AssumeRole the target

Create a **custom RAM policy** attached to `audit-reader` in Account A:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "acs:ram:*:2222222222222222:role/cross-account-oss-reader"
    }
  ]
}
~~~

The ARN in `Resource` specifies the role in B that A's user may assume. The syntax `acs:ram:*:<account-id>:role/<role-name>` uses a wildcard in the Region position per official RAM policy examples; when calling the API, the `RoleArn` parameter uses the exact role ARN `acs:ram::2222222222222222:role/cross-account-oss-reader`.

System policy `AliyunSTSAssumeRoleAccess` is **not necessary** in production because it allows calling `sts:AssumeRole` across **every RAM role** permitted by trust policies. The custom policy above restricts calling to **one target role**.

At this point, the complete authorization flow is in place:

~~~text
Account A (source)                         Account B (target)
RAM user audit-reader                      RAM role cross-account-oss-reader
  └─ Identity policy:                       ├─ Trust policy: trusts audit-reader in A
     sts:AssumeRole on role B               └─ Permission policy:
           |                                   oss:ListObjects / oss:GetObject
           +----------- STS ----------------->  on demo-b-audit-logs
                         |
                         v
               Temporary credentials of role B
                         |
                         v
                 OSS bucket belonging to B
~~~

### 4.4. Step 4 — Log in / use the role

**Option A — Console (interactive):** RAM user `audit-reader` logs into Account A, opens account info, and chooses **Switch Identity**. Enter **B's Account ID** and role name `cross-account-oss-reader`. After switching, the console UI and service commands execute under role B's permissions. Remember the user may need auxiliary read permissions to use the OSS Console, even if the SDK only needs business OSS APIs.

**Option B — Alibaba Cloud CLI (in a practice environment):**

~~~bash
# Compatible CLI supporting RamRoleArn profile.
aliyun configure --profile AuditToB --mode RamRoleArn

# Enter details at prompts; use A's credentials with AssumeRole permission.
# Ram Role Arn:
# acs:ram::2222222222222222:role/cross-account-oss-reader
# Role Session Name: audit-reader-lab
# Expired Seconds: 900

# Verify the ACTUALLY used identity.
aliyun sts GetCallerIdentity --profile AuditToB
~~~

The `GetCallerIdentity` call must show **role B** in use (typically displaying the assumed role/session ARN) before attempting to read the OSS bucket. The `RamRoleArn` configuration makes the CLI automatically assume the role and fetch temporary credentials for API calls. This example uses the source RAM user's AccessKey to demonstrate CLI setup; in real systems, prefer federated identities, workload roles, or credential management without embedding secrets in source code.

**Option C — SDK/API:** an identity in A calls **STS `AssumeRole`** with `RoleArn`, `RoleSessionName`, and desired duration; if successful, it receives:

~~~json
{
  "Credentials": {
    "AccessKeyId": "<temporary-access-key-id>",
    "AccessKeySecret": "<temporary-access-key-secret>",
    "SecurityToken": "<temporary-security-token>",
    "Expiration": "<expiration-in-utc>"
  }
}
~~~

This is an **illustrative condensed structure** of the STS result, not the full actual response. Applications must pass **all three** of `AccessKeyId`, `AccessKeySecret`, and `SecurityToken` into an appropriate SDK credential provider; using only the two AccessKey fields without the security token is invalid. Tokens must be refreshed before expiration and never logged.

**Do not run** example policies with fake account info. Replace IDs, buckets, and roles with valid values in an authorized practice environment.

### 4.5. Step 5 — Test permitted and denied cases

Testing permissions successfully requires **a positive test** and **a negative test**:

| Test | Expected result |
| --- | --- |
| `audit-reader` in A assumes B's role | STS issues temporary credentials if both `AssumeRole` conditions are met. |
| Use role B credentials to call `sts:GetCallerIdentity` | Returns the assumed role/session identity of B. |
| List objects in `demo-b-audit-logs` | Succeeds if bucket and related conditions allow. |
| Download existing object in `demo-b-audit-logs` | Succeeds if policy and resource conditions allow. |
| Upload or delete object in bucket | **AccessDenied** when no extra permissions exist. |
| Read object from another bucket of B | **AccessDenied** when no extra permissions exist. |
| Another untrusted RAM user in A tries assuming the role | `AssumeRole` is denied. |
| Remove `sts:AssumeRole` from `audit-reader` in A and request new token | `AssumeRole` is denied. |

You can test with the OSS SDK/`ossutil` using the corresponding STS credentials. Exact commands depend on tool version; before concluding permissions are missing, distinguish **the API used**, **resource ARN**, **bucket-owning account**, **OSS Region/endpoint**, and **executing credential type**.

## 5. Broad trust policies, ExternalId, and protecting service providers

### 5.1. Do not open Principal too broadly

Suppose B trusts all of A:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1111111111111111:root"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
~~~

This can be convenient when A is responsible for managing which users/roles may access B. However, from a governance standpoint, B has opened a **larger trust boundary**: principals in A with matching `sts:AssumeRole` can request a session of role B. If a new source policy accidentally grants overly broad `AssumeRole` permissions, the number of people able to access B grows accordingly.

With external partners, prefer **trusting specific role ARNs**, tightening conditions accurately, and establishing change approval procedures. Every `Principal` change on a sensitive role requires review and logging.

### 5.2. ExternalId and additional conditions

In scenarios delegating access to a **third party** using shared infrastructure to manage multiple customers, `sts:ExternalId` can be required in the trust policy and passed accurately in the AssumeRole call. This mechanism mitigates *confused deputy* risks, where a party is tricked into exercising its permissions on behalf of the wrong customer. ExternalId **is not a password replacing authentication**, and only takes effect when party B enforces the corresponding condition.

Besides ExternalId, RAM trust policies can support additional scenario-specific conditions such as caller origin, MFA, or SourceIdentity. Verify syntax, context key values, and API/CLI support before applying; avoid creating policies that cannot be assumed in production.

### 5.3. Managing session duration and contents

- **`RoleSessionName`** should carry a traceable identifier without secrets; ActionTrail can use session information to aid investigations.
- **`DurationSeconds`** must match task needs and role limits. STS tokens have an expiration; old credentials do not renew themselves.
- With **role chaining** (role A assumes role B), different duration limits apply compared to direct assumption. Do not assume every session lasts 12 hours.
- The **`Policy`** parameter (session policy) during assume role narrows a single session's permissions: effective permissions are the intersection of role policy and session policy, plus related conditions.
- If an STS token is leaked, apply incident response procedures and token revocation measures per RAM/STS-supported features; merely removing `AssumeRole` permission to block **new tokens** does not guarantee already-issued tokens expire immediately.

## 6. When to use RAM role, bucket policy, CloudSSO, or network sharing?

These mechanisms solve adjacent problems at different layers.

| Mechanism | Best suited for | Primary controls | Common misconception to avoid |
| --- | --- | --- | --- |
| **Cross-account RAM role + STS** | User, role, or app in A needing scoped permissions across multiple resource types in B | Trust policy, `sts:AssumeRole` permission in A, B's role policy | Creating a role in B does not mean A can assume it; temporary tokens must be used properly. |
| **OSS bucket policy** | Granting or restricting OSS permissions directly at the bucket level, including cross-account principals | Resource-based policy attached to bucket, evaluated with related policies | Does not grant ECS/RDS reads; requires principal syntax matching the identity type. |
| **CloudSSO + Resource Directory** | Enterprises centrally managing users/groups and login across multiple RD accounts | Access configuration, access assignment, account provisioning | Solves **human** access in an organizational governance model; does not replace all role-to-role or workload use cases. |
| **VPC Peering / CEN / PrivateLink / network access** | Services across VPCs/Regions needing private connectivity | Packet path, routes, security groups, DNS, ACLs | Network connectivity does not grant IAM permissions; IAM does not create network paths. |
| **Service/workload role** | ECS, containers, or functions needing to call APIs securely | Platform-supported workload identity and suitable RAM permissions | Never store root or operator AccessKeys in images/source code. |

**Combined example:** ECS in A uses a workload role to obtain short-term credentials, and that role is granted `sts:AssumeRole` on an OSS-reading role in B; role B trusts A's role. The OSS access path also depends on endpoints, routes, and bucket policies. If ECS instances in two different VPCs need to reach each other's **private IPs**, a **private network connectivity design** is required even if both RAM policies exist. Accessing OSS via API does not necessarily require VPC peering; it depends on the endpoint and connectivity method actually used.

**Alternative case:** B uses an OSS bucket policy to grant permissions directly to a principal in A without STS assume role. For an **assumed RAM role** in an OSS bucket policy, the `Principal` format can be `arn:sts::<uid>:assumed-role/<role-name>/<session-name>`, differing from RAM trust policy's `acs:ram::...:role/...` syntax. When applying this approach, consult OSS documentation on supported principal types and policy conditions; do not mechanically copy ARNs from trust policies into bucket policies.

## 7. Secure architecture and long-term operations

### 7.1. Designing permissions by responsibility

Production application management can be divided into three target roles:

| Role in resource account B | Trusted source principal | Target permissions |
| --- | --- | --- |
| `prod-observer` | Read-only ops team or monitoring role in A | View ECS/RDS metadata, status, and required logs |
| `prod-oss-reader` | Report-processing role in A | Read-only objects by bucket/prefix |
| `prod-maintenance` | Approval-gated ops role in A | Restricted configuration-change APIs, with logging |

Create **task-specific roles** with **exact ARNs**. Grant only genuinely needed IAM permissions, using conditions, bucket prefixes, and resource policies when supported by the service. Never copy `AdministratorAccess` or `*` wildcards across accounts because doing so defeats isolation.

For infrastructure managed with IaC, trust and policy changes must go through review, use consistent role naming, keep real IDs/secrets out of source code, and verify the target account before `apply` to avoid granting permissions in the wrong A → B direction.

### 7.2. Control matrix to maintain

| Check item | Monitoring question |
| --- | --- |
| **Source identity** | Who owns RAM user/role A? Does it have MFA/IdP or an appropriate workload identity mechanism? |
| **Trust policy** | Exactly which user/role does B trust? Does it trust account-wide `root`? |
| **Caller policy** | Does A have `sts:AssumeRole` only on needed roles or wildcarded across the account? |
| **Role permissions** | What can role B do with ECS, OSS, RDS? Are there unnecessary write/delete/admin permissions? |
| **STS session** | Is the session name traceable? Is duration appropriate? Are tokens kept secret and refreshed on time? |
| **Resources** | Do bucket policies and endpoint, encryption, KMS, or network conditions affect access? |
| **Audit** | Are STS `AssumeRole`, service operations, and requesters logged? Are alerts set for anomalous operations? |
| **Offboarding** | When personnel or partners end collaboration, who revokes trust, caller policies, sessions, and credentials? |

### 7.3. Logging and permission revocation

For every cross-account role:

1. Enable or confirm **ActionTrail** recording per governance requirements; distinguish **AssumeRole call** logs from **resource usage** logs.
2. Bind `RoleSessionName` to the user, workflow, or workload; avoid generic names like `test` or `admin` that obscure audits.
3. Monitor `AssumeRole` failures, trust policy changes, new role permission grants, and sensitive operations on OSS/RDS/ECS.
4. Periodically review unowned roles, overly broad trust, unneeded access policies, and long-term credentials of source users/applications.
5. When collaboration ends, remove `sts:AssumeRole` at the source or update trust at the target to block new tokens; handle already-issued tokens per revocation guidance and remaining validity; verify no other access paths remain via bucket policies, standalone RAM users, or other roles.

**Separation-of-duties principle:** Account B's administrator decides *who can access B's resources*; Account A's administrator decides *who in A may request the role*. Two-sided coordination establishes clear accountability boundaries, while also meaning misconfiguration on either side causes access to fail.

## 8. Common errors and diagnosis

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `AssumeRole` gets `AccessDenied` | Source RAM user/role A lacks `sts:AssumeRole` on role B ARN | Inspect caller's policy, `Action`, and exact `Resource` ARN. |
| Caller has `sts:AssumeRole` yet still denied | B's trust policy lacks principal A, wrong ARN, or `Condition` unmet | Verify `Principal.RAM` and trust conditions. |
| Role created yet cannot read OSS | OSS policy not attached to role or wrong credentials used | Check role B permission policy and `GetCallerIdentity` output. |
| `ListObjects` works yet `GetObject` fails | Missing object ARN, `GetObject` permission, or bucket condition | Distinguish bucket ARN from object ARN, verify object key/prefix. |
| CLI still uses Account A permissions | Wrong profile selected or has not switched to assumed role | Call `aliyun sts GetCallerIdentity --profile ...` before service APIs. |
| OSS SDK auth error despite STS AssumeRole success | Missing `SecurityToken`, expired credentials, or wrong endpoint/Region | Use a token-aware refreshing credential provider; check Expiration. |
| Others in A assume the role unexpectedly | Trust B uses `...:root` and caller policy in A is too broad | Restrict trust to specific user/role and exact caller `Resource`. |
| Has IAM permission yet API call to private endpoint fails | Network, DNS, VPC route, security group, or endpoint mismatch | Troubleshoot network layer separately from RAM. |
| OSS console requests extra permissions while SDK `GetObject` runs | Console invokes auxiliary read APIs | Identify denied APIs and grant minimal permissions when needed. |
| Permissions removed yet old token still works | STS issued session prior to change | Check session duration, STS token revocation procedures, and logs. |
| Caller role A assuming role B fails or expires early | Missing chaining/trust permissions, duration limits for role chaining | Check role A policy, role B trust, session type, and duration limits. |

**Diagnostic order:** confirm who is calling → check A's caller policy → check B's trust policy → check whether STS issued a token → check the identity used on the request → check B's role/session/resource policies → check endpoint and network. This sequence preserves least privilege and avoids opening full access over a single configuration error.

## 9. Applied practice exercises

### Scenario A: Monitoring vendor reading production logs

A company uses account `business-prod` to run APIs on ECS and store access logs in OSS. An operations partner uses account `vendor-ops`. The company allows the partner to read only the `logs/` prefix in one bucket, with no permission to delete/modify logs or view customer data under `private/`.

**Design requirements:**

1. Identify source account, target account, principal, and target role; draw the flow trust → assume role → STS → OSS.
2. Propose a trust policy trusting only **one specific role** from the partner account; explain why the entire account should not be trusted when the contract scope is narrow.
3. Write a caller policy allowing only `sts:AssumeRole` on the role ARN in the company's account.
4. Write a role permission policy allowing only downloading objects in `logs/*`; determine how to restrict `ListObjects` by prefix and verify OSS-compatible condition syntax.
5. Design tests proving reading `logs/example.json` succeeds while downloading `private/customer.csv` and deleting objects fail.
6. Describe how to handle an exposed STS credential or partner contract termination.

### Scenario B: A's CI/CD deploying ECS configuration changes in B

A pipeline running in A needs to operate on certain ECS instances belonging to B. The application uses a workload identity from a role in A and must assume a role in B.

Distinguish the **source role** from the **target role**, explain why role chaining is involved if the source is already an assumed role, pick `ecs:...` permission scopes fitting the specific task, and state how to avoid embedding long-term AccessKeys in the pipeline. Also point out that IAM does not automatically establish network paths or OS-level SSH/RDP access to ECS.

### Evaluation criteria

- Includes all **three policies** (B trust, A caller, and B permission) with accurate placement, `Action`, `Resource`, and `Principal`.
- Uses **clear ARNs and account IDs**; distinguishes RAM role ARNs from OSS bucket/object ARNs.
- Does not grant `AdministratorAccess` or `AliyunSTSAssumeRoleAccess` across all roles when only one specific role is needed.
- Explains temporary STS tokens, how to verify `GetCallerIdentity`, and why credentials must be refreshed/revoked.
- Includes positive and negative tests, distinguishing IAM errors from network/service errors.
- Identifies the role of auditing, permission reconciliation when personnel change, and terminating collaboration.

### Self-check questions

1. Role B already trusts RAM user A, yet user A lacks the `sts:AssumeRole` policy. What is the result and how to fix it?
2. User A has `sts:AssumeRole` permission into role B, yet role B has no OSS policy attached. Can the user read the bucket?
3. Why should trust principal `acs:ram::A:root` not be granted if only one application in A needs access?
4. When calling OSS APIs with STS, which credential fields are required? When must they be refreshed?
5. What is the difference between an OSS bucket policy and OSS read permissions attached to RAM role B?
6. Does an ECS instance in A with RAM permissions to call RDS in B automatically connect to the database's private IP?
7. If `RoleSessionName` is replaced with one generic name for all users, what happens to traceability?

**Answer guidelines:** (1) `AssumeRole` is denied; caller permission is needed; (2) no, the role lacks resource permissions; (3) widens the trust boundary and risks overly broad caller configuration; (4) AccessKey ID, AccessKey Secret, SecurityToken, and managing Expiration; (5) role policy governs identity permissions, bucket policy is a resource-based policy; (6) no, networking and database permissions must also be checked; (7) audits struggle to distinguish sessions and individual users.

## 10. Summary and reference documentation

To authorize **between two Alibaba Cloud accounts**, always identify **who is calling**, **which account's role is assumed**, whether the **trust policy** accepts the caller, whether the **caller policy** grants `sts:AssumeRole` on the exact role, and finally whether the **role permission policy** grants the exact operations on the resources. STS bounds permission duration; bucket policies, network rules, and additional resource policies must still be checked. Account separation makes operating ECS, OSS, RDS, and related services safer when permissions are granted per task, tested, and clearly logged.

### Official Alibaba Cloud documentation

- [RAM — Access resources across Alibaba Cloud accounts](https://www.alibabacloud.com/help/en/ram/use-cases/use-a-ram-role-to-grant-permissions-across-alibaba-cloud-accounts)
- [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role)
- [RAM — How RAM evaluates policies when a role is assumed](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role)
- [RAM — Create a RAM role for a trusted Alibaba Cloud account](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-alibaba-cloud-account)
- [RAM — Modify the trust policy of a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/edit-the-trust-policy-of-a-ram-role)
- [RAM — FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens)
- [Alibaba Cloud CLI — RAM role credentials](https://www.alibabacloud.com/help/en/cli/ram-role-credentials)
- [OSS — Cross-account access to OSS using a RAM role](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-access-by-ram-role)
- [OSS — Bucket Policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy)
- [RAM — Overview of RAM policies](https://www.alibabacloud.com/help/en/ram/policy-overview)
