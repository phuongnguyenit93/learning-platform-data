# Troubleshooting AccessDenied errors and evaluating effective permissions

## 1. Context and objectives

In an application running on **Alibaba Cloud**, a RAM user may be able to open the ECS list yet cannot start an instance; a pipeline may have OSS write permissions in a test account yet receive **AccessDenied** in production; or a RAM role granted broad permissions may still be denied after the organization enables a **Resource Directory Control Policy**. Identical UI symptoms can stem from very different authorization layers.

This lesson belongs to the **RAM Identity and Access Management** chapter in the **CLOUD_PROVIDERS_ALIBABA** module. Learners are building and operating systems with accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integrations; therefore accurately determining effective permissions is essential to fix errors while preserving **least privilege**, observability, and cost control.

After this lesson, you can:

- Distinguish **authentication** (identity verification) from **authorization** (access permission decision).
- Read **NoPermission**, **Forbidden.RAM**, **NotAuthorized**, and **AccessDenied** errors along with diagnostic fields if returned by the API.
- Distinguish **implicit deny** (no valid Allow) from **explicit deny** (matching Deny exists).
- Analyze effective permissions of a RAM user, RAM role, STS session, and resources with bucket/resource policies.
- Find root causes using **RequestId**, **AccessDeniedDetail**, **EncodedDiagnosticMessage**, and **RAM Permission Diagnosis**.
- Craft the smallest permission fix for the exact principal, Action, Resource, and Condition; verify both permitted and blocked cases.

**Investigation principle:** the error shown to the user is only the starting point. Root-cause conclusions must rely on the executing identity, actual API action, target resource, denying policy layer, and request evidence.

## 2. What does AccessDenied mean?

A request to Alibaba Cloud goes through at least two groups of checks:

1. **Authentication:** does the system recognize the sender? Are the AccessKey, STS token, signature, and token validity valid?
2. **Authorization:** does the authenticated identity have permission to perform **Action** on **Resource** at that request's timestamp and conditions?

~~~mermaid
flowchart TD
    A["App / console / CLI calls Alibaba Cloud API"] --> B{"Authentication succeeds?"}
    B -->|No| AUTH["Auth / signature / token error"]
    B -->|Yes| C{"Passes authorization checks?"}
    C -->|No| DENY["AccessDenied / NoPermission / Forbidden.RAM ..."]
    C -->|Yes| D{"Business rules & service state valid?"}
    D -->|No| OTHER["Quota, resource, parameter, state error ..."]
    D -->|Yes| OK["Execute operation"]
~~~

| Symptom | Common issue category | First verification step |
| --- | --- | --- |
| **InvalidAccessKeyId.NotFound**, invalid signature, expired token | Authentication | Active credential, STS expiry, clock skew, profile, and endpoint |
| HTTP 401 | Usually authentication-related, yet read product error code | Specific error code and response body |
| **NoPermission**, **Forbidden.RAM**, **NotAuthorized** | RAM authorization or API RAM-support limit | AuthAction, PolicyType, and deny type |
| **AccessDenied**, OSS HTTP 403 | OSS authorization or dedicated protection policy/layer | RAM, bucket policy, ACL, VPC endpoint, Referer, token |
| **QuotaExceeded**, **InvalidParameter**, resource not found | Possibly not an authorization error | Service error code and request parameters |

Do not treat **every HTTP 403 as a missing RAM Allow**. In OSS, for instance, a bucket policy, object ACL, VPC endpoint policy, or anti-hotlink policy can also block requests. Conversely, a 401 caused by an expired token cannot be fixed by granting more permissions.

## 3. What are effective permissions?

A RAM user or RAM role may have multiple policies attached: system policies, custom policies, user group policies, resource-group permissions, policies applied to an STS session, and Resource Directory guardrails. Some services like OSS also support **resource-based policies** attached to resources.

**Effective permissions** are not merely the union of all **Allow** statements. They are the result after the system evaluates a specific request:

~~~text
Request = Principal + Action + Resource + Context

Principal: RAM user, RAM role session, SSO identity ...
Action:    operation code used by the service for permission checks
Resource:  target resource ARN (or "*" when API does not support resource-level)
Context:   timestamp, source IP, MFA, tags, resource group, session ...

Decision:
  1) Authenticate principal
  2) Check Control Policy if within Resource Directory scope
  3) Check STS session policy if present
  4) Evaluate relevant identity-based policies and resource-based policies
  5) Apply product-specific checks if any
  => ALLOW or DENY for this request
~~~

Two foundational principles of RAM:

- **Default deny:** a new RAM principal has no default access permissions. Without a matching Allow, the request suffers an **implicit deny**.
- **Explicit deny overrides allow:** a single matching Deny statement in an applicable policy layer denies the request, even if another policy has an Allow.

With **RAM policies**, the system evaluates statements with matching Action, Resource, and Condition; an Allow from an identity-based or resource-based policy can permit the request per the product's mechanism, provided no Deny exists and preceding mandatory layers pass. **AssumeRole** specifically has stricter rules: it requires **sts:AssumeRole** permission on the caller side **and** trust from the target role. Thus, no single simple add/subtract permission formula fits every scenario.

### 3.1. Basic outcome table

| Request conditions | Outcome | Reason |
| --- | --- | --- |
| RAM Allow exists, no Deny; all other layers pass | May **ALLOW** | Permission granted for Action/Resource/Context |
| No matching Allow at permission-granting layer | **DENY** | Implicit deny |
| Allow exists yet an applicable policy contains a matching Deny | **DENY** | Explicit deny takes precedence |
| RAM Allow exists yet Control Policy forbids Action | **DENY** | Organization guardrail blocks |
| Role Allow exists yet session policy forbids Action | **DENY** | STS session narrowed permissions |
| RAM Allow exists yet OSS bucket policy has matching Deny | **DENY** | Resource-side policy blocks |
| Permissions suffice yet API requires other quota/settings | API can still fail | Not necessarily an authorization issue |

**Example:** an operations role has **ecs:StartInstance** permission for a specific ECS instance, yet the request is sent from an endpoint/configuration targeting the wrong Region or specifying the wrong instance ID. Attaching **AliyunECSFullAccess** does not solve that configuration error; inspect the error code and request parameters.

## 4. Policy layers to inspect

| Layer | Where to inspect | Common symptoms |
| --- | --- | --- |
| **Resource Directory Control Policy** | Folder/member holding the account in Resource Directory | RAM Allow present yet API blocked by org guardrail |
| **STS session policy** | Policy passed when calling **AssumeRole** | Same role works in one session yet fails in another |
| **RAM identity-based policy** | RAM user/role, user group, account/resource group permissions | Missing Allow, matching Deny, ARN/Condition mismatch |
| **Role trust policy** | Target role's trust policy | Cannot assume role even though caller has sts:AssumeRole |
| **Resource-based policy** | OSS bucket policy or service-supported resource policy | Can read/write one resource yet another is blocked |
| **Service-specific controls** | OSS ACL, VPC endpoint, Referer policy, service requirements | Valid RAM policy yet another resource access layer denies |

**Control Policies** normally apply to RAM users and RAM roles of **member accounts**, not to principals in the **management account** or member account owners/root; **service-linked roles** are also an exception noted by Alibaba Cloud. Therefore, testing with special identities may not reflect an application RAM role's permissions. A Control Policy acts as a maximum permission ceiling and **does not grant RAM Allow by itself**.

**Identity-based policies** attach to principals; **resource-based policies** attach to resources. Some permissions are granted via **resource groups**, so check policies at the right granted scope. For products lacking RAM authorization on certain APIs, Permission Diagnosis may not give complete conclusions; do not assume adding policies enables calling them.

## 5. First step: identify the real identity calling the API

Errors often happen because an engineer inspects permissions of **a different identity** from the one actually executing. For example, the CLI uses a personal profile, the IDE uses an environment AccessKey, an ACK pod gets a role from a credential mechanism, while CI/CD assumed another role.

On a machine with Alibaba Cloud CLI configured for the **exact profile under test**, call the STS identity API:

~~~bash
# Read-only command; does not display AccessKey Secret or STS token.
aliyun sts GetCallerIdentity
~~~

Real output may include fields such as:

~~~json
{
  "IdentityType": "AssumedRoleUser",
  "AccountId": "1234567890123456",
  "PrincipalId": "role-id:ci-run-42",
  "RoleId": "role-id",
  "Arn": "acs:ram::1234567890123456:role/deploy-role"
}
~~~

**This is illustrative data**, not output from a live command. Actual response fields depend on identity type and API version. Check at minimum:

- **AccountId:** does the executing account match production, sandbox, or shared account?
- **IdentityType:** Account, RAMUser, or AssumedRoleUser?
- **RoleId/Role ARN, PrincipalId, session name:** do they match the right role/pipeline?
- **CLI profile and credential source:** did configuration pick the right profile, env vars, ECS instance role, ACK workload identity, or active credential provider?
- **STS expiration:** is the token still valid and refreshed properly?

Never paste **AccessKey Secret**, STS session tokens, login cookies, or full environment variables into tickets/logs. Those fields are secrets; record only ARNs/IDs and shareable metadata.

### Identity confusion example

An engineer grants **AliyunOSSReadOnlyAccess** to RAM user **alice**, yet the application on ECS uses **role app-runtime** via STS. Alice's permissions have no effect on requests signed by app-runtime. The fix is confirming the application's caller, then attaching least-privilege permissions to the right role or fixing the credential retrieval path.

## 6. Collecting evidence for an AccessDenied

For an authorization error, gather this minimal evidence bundle:

| Data point | How to use |
| --- | --- |
| **UTC timestamp**, Region, and endpoint | Pinpoint event, verify resource/path |
| **Product, API, HTTP status, Code, Message** | Distinguish RAM authorization from product errors |
| **RequestId** | Look up OpenAPI Troubleshoot, service logs, ActionTrail when available |
| **AccessDeniedDetail.AuthAction** | Exact action requiring permission |
| **AccessDeniedDetail.PolicyType** | Policy layer associated with the denial |
| **AccessDeniedDetail.NoPermissionType** | ImplicitDeny or ExplicitDeny |
| **AuthPrincipalType/OwnerId/DisplayName** | Executing identity |
| **EncodedDiagnosticMessage** | Decode via Permission Diagnosis when supported by the product |
| **Resource ARN and request context** | Compare Action, Resource, Condition, IP/MFA/resource group |
| **Currently effective policies** | Prove root cause and fix in the right place |

An **illustrative** response might look like:

~~~json
{
  "RequestId": "EXAMPLE-REQUEST-0001",
  "Code": "NoPermission",
  "Message": "You are not authorized to perform the requested action.",
  "AccessDeniedDetail": {
    "PolicyType": "ControlPolicy",
    "AuthPrincipalType": "AssumedRoleUser",
    "AuthPrincipalOwnerId": "1234567890123456",
    "AuthPrincipalDisplayName": "deploy-role:ci-run-42",
    "AuthAction": "ecs:DeleteInstance",
    "NoPermissionType": "ExplicitDeny",
    "EncodedDiagnosticMessage": "EXAMPLE-OPAQUE-MESSAGE"
  }
}
~~~

The example above illustrates only the **shape** of common fields, not a full live service response; fictional RequestId and diagnostic messages cannot be decoded. Not every API returns all fields. When details are missing, obtain them from SDK errors, OpenAPI Explorer, logs, or controlled support tickets.

**How to read it:** **PolicyType=ControlPolicy** points to Resource Directory administrators rather than editing RAM policies inside the member account. **AuthAction=ecs:DeleteInstance** shows the operation RAM checked; **NoPermissionType=ExplicitDeny** reports a restriction interpreted as denial. If an allowlist-style Control Policy is suspected, note that diagnostics may report **ExplicitDeny** even when no matching Allow exists at that layer.

### 6.1. Common PolicyType values

| PolicyType in diagnostic info | What to investigate | Who typically handles it |
| --- | --- | --- |
| **ControlPolicy** | Policy attached to member/ancestor folder in Resource Directory | Management account / org governance team |
| **SessionPolicy** | Session policy of **AssumeRole** | Token issuer or pipeline team |
| **AssumeRolePolicy** | Target role's trust policy | Role owner and security team |
| **AccountLevelIdentityBasedPolicy** | RAM user/role policy at account scope | RAM administrator |
| **ResourceGroupLevelIdentityBasedPolicy** | Policy granted by resource group | RAM/resource group administrator |

Exact field names and error categories are specific to diagnostic APIs; read from real responses rather than guessing policy names.

## 7. Using RAM Permission Diagnosis properly

Alibaba Cloud supports **Permission Diagnosis** for many RAM-integrated products:

1. Reproduce a **safe failing request** or capture **RequestId/EncodedDiagnosticMessage** from an actual error.
2. Open **RAM console → Permissions → Permission Diagnosis** (UI menu names may change).
3. Paste the **RequestId** or **EncodedDiagnosticMessage** as supported by the UI and run diagnosis.
4. Read the identity, Action, policy type, deny type, and suggested fix; compare against actual source policies.
5. Record the result and change approver. After fixing, re-test the **exact request/context** or a safe equivalent test.

For error APIs returning **EncodedDiagnosticMessage**, an administrator with **ram:DecodeDiagnosticMessage** permission can call the **DecodeDiagnosticMessage** API. Send this string through appropriate internal secure channels; never expose tokens or customer data publicly just to diagnose.

**Important limitation:** Permission Diagnosis is a **post-hoc diagnostic tool after a failure**, requiring data from a failed request. It is not a full effective-permission simulator for all resources, especially regarding resource groups. If a service is not integrated or lacks diagnostic info, analyze manually using the request and policies.

**For the console:** Permission denied errors often show a dialog listing **Auth subject**, **Action**, **Policy type**, and deny type. An operation that looks read-only in the UI might call APIs in **another product**; find the actual **AuthAction** instead of granting permissions based on button labels.

## 8. Decision-tree investigation workflow

~~~mermaid
flowchart TD
    A["Record request: caller, API, resource, RequestId"] --> B{"Authentication or authorization error?"}
    B -->|Authentication| C["Check profile, keys, signature, STS expiry"]
    B -->|Authorization| D["Read AuthAction, PolicyType, NoPermissionType"]
    D --> E{"PolicyType identified?"}
    E -->|ControlPolicy| F["Check folder/member and guardrails"]
    E -->|SessionPolicy| G["Check session policy in AssumeRole"]
    E -->|AssumeRolePolicy| H["Check trust and sts:AssumeRole permission"]
    E -->|IdentityBased| I["Check RAM policy / user group / resource group"]
    E -->|Other or missing| J["Check resource policy, ACL, and product API"]
    F --> K["Compare Action / Resource / Condition / Deny"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Apply minimal fix with review"]
    L --> M["Re-test valid request + request that must stay blocked"]
~~~

A concise workflow to coordinate during an on-call shift:

1. **Right caller?** Confirm profile/account/role with STS GetCallerIdentity or IAM metadata from the request.
2. **Right Action?** Use **AuthAction** or the API's authorization reference; do not guess from UI screen names.
3. **Right Resource?** Specific ARN, owner account, bucket/object, Region, resource group; does the Action support specific ARNs?
4. **Right context?** IP, MFA, SecureTransport, time, STS session, tags, and product conditions.
5. **Which layer blocks?** Diagnosis and all applicable policies. Look for Deny first, then missing Allow.
6. **Minimal fix:** modify only the needed policy, Action, Resource, and Condition with an accountable owner.
7. **Dual verification:** valid operation works, restricted operation remains blocked; record evidence and change timestamp.

## 9. Reading JSON policies and explaining Allow/Deny

RAM policies typically contain **Version**, **Statement**, **Effect**, **Action/NotAction**, **Resource**, and **Condition**. During analysis, check **alignment across all four dimensions**: Action, Resource, Condition, and the attached principal/scope.

### 9.1. Case: Allow exists yet Deny still wins

Suppose a role has two independent policies attached.

Policy A, allowing ECS reads:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "ecs:DescribeInstanceStatus"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Policy B, blocking all ECS actions:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ecs:*",
      "Resource": "*"
    }
  ]
}
~~~

Outcome: **ecs:DescribeInstances** is still denied due to the Deny in Policy B. Fix according to real requirements: identify why **ecs:\*** Deny exists, narrow that rule's scope if overly broad, or use a separate role for approved tasks; **do not** fix by adding another FullAccess policy.

### 9.2. Case: Allow has wrong Resource ARN

The application is permitted to download objects only in bucket **shop-assets-demo**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/*"
    }
  ]
}
~~~

| Request | Does policy above match? | Outcome if no other permissions exist |
| --- | --- | --- |
| GetObject on **shop-assets-demo/images/a.png** | Yes | May be permitted if other layers pass |
| GetObject on **shop-private-demo/orders.csv** | No | Implicit deny |
| ListObjects on **shop-assets-demo** | No | Missing **oss:ListObjects** Action, and this Action uses bucket resource |
| PutObject on **shop-assets-demo/images/a.png** | No | Missing **oss:PutObject** |

**Do not fix with Resource="*"** when only one bucket or prefix is needed; distinguish bucket ARNs from object ARNs and look up OSS docs for each API. Actions such as ListObjects and GetObject have different Resource requirements.

### 9.3. Case: Condition does not match

An illustrative rule requiring HTTPS:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/*",
      "Condition": {
        "Bool": {
          "acs:SecureTransport": "false"
        }
      }
    }
  ]
}
~~~

If a request does not use a secure connection and the service supplies the corresponding condition context, this Deny matches. Yet HTTPS **does not grant read permission by itself**: an HTTPS request still needs an appropriate Allow. With **acs:SourceIp**, check the actual IP evaluated by the product, especially behind NAT, proxies, private endpoints, or container networks; do not assume a laptop's IP is the workload's source IP.

## 10. STS and AssumeRole: two different permission-checking moments

With a RAM role, distinguish:

**A. Obtaining credentials via AssumeRole**

- Caller must have **sts:AssumeRole** permission toward the target role when using the standard AssumeRole API.
- The target role's **trust policy** must allow the calling identity.
- If either is unmet, the token request fails; it never reaches calling ECS/OSS/RDS with a role session.
- With **AssumeRoleWithSAML** or **AssumeRoleWithOIDC**, trust and permission mechanisms for federated identities differ; inspect the exact identity federation method.

**B. Using STS credentials to call services**

- Primary permissions are the assumed role's policies, not automatically all permissions of the original RAM user.
- A **session policy** passed via the **Policy** parameter during AssumeRole can **narrow**, never expand, the role's permissions.
- Expired tokens cause authentication failures. When changing role policies, distinguish policy propagation from credential caches and token re-issuance mechanisms.

~~~mermaid
sequenceDiagram
    participant C as CI/CD caller
    participant STS as Alibaba Cloud STS
    participant R as RAM role / trust
    participant OSS as OSS
    C->>STS: AssumeRole(RoleArn, RoleSessionName, Policy?)
    STS->>R: Check sts:AssumeRole + trust policy
    alt Unmet
        STS-->>C: AccessDenied / NoPermission
    else Met
        STS-->>C: Temporary credentials
        C->>OSS: PutObject with STS credentials
        OSS->>OSS: Role policy ∩ session policy + resource checks
        OSS-->>C: Allow or AccessDenied
    end
~~~

### 10.1. Example of a session policy restricting to OSS read-only

Role **artifact-role** has a RAM policy granting both **oss:GetObject** and **oss:PutObject** in a bucket. Yet the pipeline calls AssumeRole with the following session policy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:build-artifacts-demo/*"
    }
  ]
}
~~~

That STS session cannot call **PutObject** even though the role's RAM policy allows it. If another session omits the session policy, the outcome can differ. Fix by reviewing the job's real requirements and the **session policy where tokens are issued**, then adding needed Action/Resource within the role's scope; do not grant **AliyunOSSFullAccess** to the source RAM user.

### 10.2. Trust policy example

The following trust policy is **only a template with a fictional account ID** for a target role accepting a specific principal role:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1234567890123456:role/ci-caller"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
~~~

In this model, principal **ci-caller** must also hold **sts:AssumeRole** in its identity-based policy. Trusting a specific principal avoids trusting an entire account by default. For role chaining and SSO, also check Alibaba Cloud-supported assumption mechanisms, real account IDs, and flow-specific limits.

## 11. Multi-layer case: OSS AccessDenied even though RAM Allows

An application uploads images to OSS using STS. The RAM role already has **oss:PutObject** in the chosen bucket, yet the system gets HTTP 403 **AccessDenied**.

Check in practical order:

1. **Caller:** does the token belong to the expected role, is it unexpired, and in the right account?
2. **API/action:** is the request really PutObject? Multipart upload can invoke other Actions; look up the corresponding API authorization.
3. **ARN and bucket:** what is the bucket name, which object key, are Region/endpoint right?
4. **STS session policy:** is it restricted to **oss:GetObject** only or another prefix?
5. **Control Policy:** does the Resource Directory folder/member have a policy blocking OSS-related actions?
6. **Bucket policy:** is there an explicit Deny by principal, prefix, IP/VPC, or another condition?
7. **Bucket/object ACL and service controls:** do private ACL, VPC endpoint policy, Referer, encryption/KMS, or upload conditions take effect?
8. **Final capture:** save RequestId, Code, and conditions for safe reproduction.

| Finding | Likely conclusion | Appropriate fix |
| --- | --- | --- |
| Role Allows **GetObject**, lacks **PutObject** | Implicit deny in identity policy | Add PutObject on exact prefix/ARN |
| Role Allows PutObject, session policy allows only GetObject | Session policy blocks | Adjust session scope to job needs |
| Role Allows PutObject, bucket policy Denies principal | Resource-based explicit deny | Adjust bucket rule with review |
| Request over VPC endpoint rejected by endpoint policy | Endpoint layer | Fix endpoint policy, do not widen RAM |
| STS expired | Authentication | Issue fresh token per workflow |
| URL uses wrong bucket or object key | Wrong request/resource | Fix configuration; no policy change needed |

**Never change a bucket ACL to public-read or public-read-write just to eliminate a 403.** That can create a public data exposure vulnerability. In e-commerce systems, separate public product images from sensitive customer data and grant exact prefixes.

## 12. Case where a console operation calls another product's API

A user has **ReadOnlyAccess** in the ECS console yet clicking **Export Instance List** receives **User.NoPermission**. Per Alibaba Cloud documentation, an ECS list export flow can execute CloudOps Orchestration Service (OOS), requiring actions **oos:StartExecution** and **oos:ListExecutions**. A read-only role may lack these actions.

Investigation:

1. Grab **AuthAction** from the error message; if it is **oos:StartExecution**, the error involves OOS rather than only ECS.
2. Check whether that product is accepted under operational policy. **oos:StartExecution** is an execution action, so do not automatically classify it as read-only.
3. If business workflows need list export, create a custom policy granting only the required OOS Actions and supported resource scope; test safely and review dependent APIs.
4. If organizational policy forbids OOS in that environment, find an approved export alternative instead of bypassing the Control Policy.

This illustrates why the **actual AuthAction** matters: screen titles or button labels do not fully reflect requests sent on the backend.

## 13. Cross-account authorization and Resource Directory case

Suppose a company separates accounts:

- **shared-ci** hosts build/deploy pipelines.
- **shop-prod** hosts the application's ECS, ACK, RDS, and OSS.
- **shop-dev** hosts the testing environment.
- Both shop-prod and shop-dev are members of Resource Directory; production has a Control Policy prohibiting deletion of a critical group of resources.

~~~mermaid
flowchart LR
    CI["Account shared-ci: RAM role ci-caller"] --> STS["STS AssumeRole"]
    STS --> TRUST["Account shop-prod: role deploy-prod<br/>trust policy"]
    TRUST --> CP["Resource Directory Control Policy"]
    CP --> RP["RAM role permissions + session policy"]
    RP --> E["ECS/OSS/RDS API"]
~~~

If **AssumeRole fails**: check who the source is, sts:AssumeRole, target role ARN, trust policy, and SSO/role flow conditions. If **AssumeRole succeeds yet ECS/OSS fails**: inspect the role session identity in shop-prod, session policy, Control Policy, RAM permissions, and resource policies. Attaching FullAccess to **ci-caller** in shared-ci does not grant permissions to **deploy-prod** in shop-prod.

**Note:** Guardrails apply to RAM principals in member accounts within the scope described in Resource Directory documentation. Management accounts and certain special identities have exceptions; do not use the account owner to test application role permissions.

## 14. Operations team incident troubleshooting runbook

During an access-permission incident, the goal is restoring legitimate functionality while preserving security boundaries.

### Phase 1 — Collect

- Record **UTC timestamp**, environment, and user impact level.
- Capture **RequestId**, error code, AuthAction, deny type, principal, account, and Resource ARN.
- Determine whether the failing operation is **mutating** (create/modify/delete) and can be reproduced safely.
- Snapshot current configurations of relevant policies via internal audit channels; never put secrets into tickets.

### Phase 2 — Isolate

- Classify **authentication** vs. **authorization** via error code.
- Confirm caller via STS GetCallerIdentity or request logs.
- Look up Permission Diagnosis if available; with multiple policy layers, identify **PolicyType** and explicit/implicit deny.
- Cross-check Action, Resource, Condition, session policy, resource group, folder/member path, and resource policy.
- Compare against an **equivalent succeeding** request, keeping as many conditions identical as possible.

### Phase 3 — Fix the right source

| Source | Example fix | Accountable owner |
| --- | --- | --- |
| Missing RAM Allow | Add minimal Action to exact RAM user/role or group | RAM administrator |
| Overly broad RAM Deny | Narrow Deny Action/Resource/Condition with approval | Security/RAM owner |
| Control Policy | Edit guardrail at exact folder/member, assessing child branch impact | Resource Directory administrator |
| STS session policy | Edit JSON of pipeline-issued session | Pipeline owner / role owner |
| Role trust | Add exact trusted principal and restrict assumption | Role owner + security |
| OSS bucket policy / ACL | Edit bucket/object rule, keep private by default | Data owner / OSS admin |
| Expired credentials | Refresh token, fix credential provider | Workload owner |

### Phase 4 — Verify and document

1. Re-test the **exact business request** with the same permitted principal and context.
2. Verify an **out-of-scope** request remains Denied.
3. Monitor ActionTrail, application logs, 403 counts, and related functional metrics during the rollout window.
4. Record policy changes as diffs along with the approver; if regression occurs, roll back the **specific policy** changed.
5. Once restored, update permission documentation and IaC templates to prevent recurrence.

**Never quick-fix by granting Aliyun*FullAccess to all roles, using the root account in apps, disabling Control Policies, or making buckets public.** Such shortcuts widen access beyond the incident scope and complicate audits.

## 15. Common misconceptions

| Wrong statement | Why it is wrong | Correct action |
| --- | --- | --- |
| "An Allow exists so it is guaranteed permitted" | Deny, session policy, and guardrails can block | Inspect all applicable layers |
| "Implicit deny means look for a Deny statement" | Implicit deny means no matching Allow exists | Find unpermitted Action, Resource, or Condition |
| "CLI fails so grant permissions to the console-logged user" | CLI may use a different profile/role | Verify CLI caller via STS |
| "Role has permissions so STS token gets all of them" | Session policy can narrow permissions | Compare role policy with session policy |
| "Trusting a role automatically grants resource calls" | Trust relates only to AssumeRole | Check role permissions after assuming |
| "OSS 403 is only caused by RAM" | Bucket policy, ACL, endpoint, Referer can block | Read OSS error code and actual protection layer |
| "Turning on FullAccess fixes everything" | Control Policy or explicit Deny still wins | Fix the actual denying source |
| "Delete all Denies to debug" | Easily strips organizational protections | Test narrowly with review and rollback |
| "Permission Diagnosis is a simulator" | Post-hoc tool requiring a prior denied request | Capture RequestId/diagnostic message |
| "RequestId is safe to share publicly" | Logs/diagnostics can tie to internal metadata | Share only via approved support channels |
| "If it still errors, keep adding more actions" | Could be auth, quota, Region, or non-RAM API | Pinpoint cause via error code and policy |

## 16. Practice: analyzing three AccessDenied errors

A retail organization deploys **shop-dev** and **shop-prod**. Frontend uploads images to OSS; backend uses ECS/ACK connecting to RDS. CI/CD uses STS AssumeRole into production. All members are managed in Resource Directory.

### Exercise A — RAM Allows yet ECS still denies

Given hypothetical data:

~~~json
{
  "caller": "acs:ram::1234567890123456:role/app-operator",
  "action": "ecs:DeleteInstance",
  "resource": "acs:ecs:ap-southeast-1:1234567890123456:instance/i-example",
  "ram": "Allow ecs:*",
  "controlPolicy": "Deny ecs:DeleteInstance"
}
~~~

**Tasks:** (1) Identify the deny type; (2) explain why RAM Allow is insufficient; (3) propose an operational workflow when legitimate ECS deletion is needed; (4) state who has authority to edit the policy and how to test without losing real resources.

**Analysis direction:** explicit deny from Control Policy overrides RAM Allow. Follow the organization's guardrail change-approval workflow or an approved workflow rather than adding FullAccess to the role.

### Exercise B — STS has GetObject yet upload fails

Given hypothetical data: RAM role grants **oss:GetObject** and **oss:PutObject** in bucket **shop-assets-demo**. CI/CD's session policy grants only **oss:GetObject** on the same prefix. Request **oss:PutObject** returns AccessDenied.

**Tasks:** identify the blocking policy layer, write a session policy adding permission to upload into prefix **releases/** while still withholding object deletion permissions.

A minimal answer can be:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/*"
    },
    {
      "Effect": "Allow",
      "Action": "oss:PutObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/releases/*"
    }
  ]
}
~~~

This policy only **narrows or stays within the original role's permissions**; if the role lacks matching PutObject, adding it to the session grants no extra permission. Furthermore, bucket policies or OSS controls can continue restricting uploads.

### Exercise C — AssumeRole is denied

Given hypothetical data: pipeline calls **sts:AssumeRole** toward a role in shop-prod. Caller has RAM Allow **sts:AssumeRole**, yet the role's trust policy trusts only another principal.

**Tasks:** explain why the role's ECS/OSS permissions cannot even be tested yet; adjust trust to the needed principal and record caller evidence. After assumption succeeds, which layers must still be checked before calling ECS?

**Analysis direction:** both caller Allow and target trust policy are required. After obtaining STS, check shop-prod's Control Policy, RAM role permissions, session policy, and resource-level policies/conditions.

### Practice completion criteria

A passing report must completely document **Principal – Action – Resource – Context – PolicyType – Deny reason – Fix – Verification**. Fixes must have minimal scope, state the policy owner, and prove legitimate business workflows function while out-of-scope requests remain blocked.

## 17. Production quick-triage checklist

- [ ] Have RequestId, API/Code/Message, and error timestamp.
- [ ] Confirmed right account and caller via independent evidence.
- [ ] Classified authentication vs. authorization; token, profile, and endpoint are valid.
- [ ] Identified AuthAction and Resource ARN per actual API.
- [ ] Checked Conditions: IP, MFA, time, resource group, session, and product context.
- [ ] Read PolicyType/NoPermissionType or Permission Diagnosis output, if supported.
- [ ] Searched for explicit Deny first, then checked missing/mis-scoped Allow.
- [ ] Checked Role trust, session policy, Control Policy, RAM policy, and resource policy as applicable.
- [ ] Fixed in the exact right place with minimal scope, review, and rollback plan.
- [ ] Re-tested allowed actions and prohibited actions; recorded logs and updated docs.

## 18. Official reference documentation

The following sources describe permission evaluation mechanics and troubleshooting; when applying to a real account, verify API version, Region features, and authorization docs of the **exact product**:

1. [Resource Access Management – Troubleshoot access denied errors](https://www.alibabacloud.com/help/en/ram/support/how-to-troubleshoot-an-access-denied-error): error codes, **AccessDeniedDetail** fields, implicit/explicit deny, and Permission Diagnosis.
2. [Resource Access Management – How RAM evaluates policies](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process): evaluation order of Control Policy, session policy, identity/resource policies.
3. [RAM – Policy evaluation process of assuming a RAM role](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role): two-sided permission check during AssumeRole.
4. [RAM – Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role): roles, STS, session policies, caller permissions.
5. [RAM – FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens): troubleshooting AssumeRole and token validity.
6. [RAM – GetCallerIdentity](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-getcalleridentity): identifying current caller.
7. [RAM – DecodeDiagnosticMessage](https://www.alibabacloud.com/help/en/ram/developer-reference/api-ram-2015-05-01-decodediagnosticmessage): decoding diagnostic info when authorized.
8. [RAM – Policy structure and syntax](https://www.alibabacloud.com/help/en/ram/policy-structure-and-syntax): JSON version, Effect, Action, Resource, Condition.
9. [Resource Directory – Overview of Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview): member/folder scope and guardrails.
10. [OSS – HTTP 403 errors](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code): denial layers in OSS.
11. [OSS – RAM policy authorization](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/): ARN, RAM Deny, and Bucket Policy.
12. [OpenAPI – Get RequestId and troubleshoot errors](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid): using RequestId in diagnostic tools.

**Remember:** to resolve AccessDenied safely, start from the **specific request** and pinpoint **which layer is blocking**. Only after confirming the exact principal, action, resource, and context should operations modify a policy. A successful fix must be proven by both the restored permission and the boundaries that remain enforced.
