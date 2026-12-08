# Least-privilege design by job role with Alibaba Cloud RAM

## 1. Problem statement and objectives

In a system running on Alibaba Cloud, developers need to view logs and deploy in the Dev environment; operators need to troubleshoot Production incidents; applications must read files from OSS; the security team needs to inspect account activity. If everyone is granted `AdministratorAccess`, any compromised identity or accidental operation can impact ECS, OSS, RDS, networking, and data across the entire system.

**Least privilege (principle of least privilege)** is the principle of granting only the actions, on the resources, under the conditions, and for the duration necessary to complete a defined task. This is a foundational principle in the **RAM Identity and Access Management** chapter of the **CLOUD_PROVIDERS_ALIBABA** module: when deploying VPC, ECS, OSS, databases, containers, serverless, or event integrations, every person and every workload needs a clear identity and permission scope.

After this lesson, learners can:

- Translate job requirements into a verifiable **role – action – resource – condition** matrix.
- Distinguish RAM User, RAM User Group, RAM Role, system policy, custom policy, trust policy, and STS.
- Write, read, and review a narrowly scoped RAM Policy JSON.
- Design temporary access and cross-account permissions for operators, applications, and CI/CD.
- Test both permitted actions and actions that must be denied, find the cause of `AccessDenied`, and revoke unused permissions.

Running example: a company has the **Orders** application running on ECS or ACK, stores reports in OSS, uses RDS, and separates `Dev` and `Production` environments. There are Developer, Production Operator, Security Auditor teams, and a CI/CD pipeline.

## 2. From job role to actual permissions

A job title such as *Developer* or *DevOps* is not enough to grant permissions. Specific tasks and their boundaries must be defined.

| Design question | Example for the Orders application |
| --- | --- |
| **Who** needs to act? | Developers on the Orders team or the `orders-api` workload |
| **Doing what?** | Read logs, view ECS info, download report objects from OSS |
| **Using which API/action?** | For example `ecs:DescribeInstances`, `oss:GetObject`; look up actual actions by service |
| **On which resources?** | Only Dev servers or `reports/*` objects in a designated bucket |
| **Where?** | Dev account; Region/VPC per service-supported policies |
| **Under what conditions?** | Authenticated identity, valid access session, optionally MFA/IP or Tag conditions if supported |
| **For how long?** | Enough time to perform the task; prefer temporary permissions via roles |
| **Who approves and reviews?** | Application owner and security team according to sensitivity level |

A well-formed permission request:

> The Developer team needs to read the list of ECS instances in the Dev environment and download test reports from `oss://orders-dev-reports/reports/` to investigate bugs. They do not need to modify security groups, delete OSS objects, read Production customer data, or administer RAM.

This request can be translated into RAM policies, tested, and evaluated after issuance.

**Reasoning equation:**

```text
Required permissions =
  minimal set of actions
  + specific resource scope
  + valid conditions
  + controlled identity / session
  + duration and accountable owner
```

Not every service allows restricting each API to individual resource ARNs or conditions in the same way. When an action requires `Resource: "*"`, scope can still be narrowed by allowing only required read actions, using separate accounts, supported conditions, and other control layers.

## 3. RAM components to distinguish

| Component | Purpose | Least-privilege design notes |
| --- | --- | --- |
| **Alibaba Cloud Account** | Cloud resource owner and account governance boundary | Restrict using the root account identity for daily tasks |
| **RAM User** | Identity belonging to an account; can use console and/or programmatic access per configuration | Do not grant broad permissions; limit long-term AccessKeys |
| **RAM User Group** | Groups users with the same permission needs to manage policy attachments | Suitable for teams with identical responsibilities |
| **RAM Role** | Identity assumed by a trusted principal, receiving temporary credentials | Suitable for CI/CD, workloads, cross-account access, and controlled elevated access |
| **Trust Policy** | Defines *who can assume* the RAM Role, under what conditions | Cannot replace the policy defining what operations the role may perform |
| **Permission Policy** | Defines *which actions* on *which resources*, under *what conditions* | Attached to RAM User, User Group, or RAM Role depending on scenario |
| **System Policy** | Predefined policy by Alibaba Cloud | Convenient to start, but may be broader than actual needs |
| **Custom Policy** | Self-defined policy via JSON or visual editor | Used to tighten actions, resources, and conditions to fit the task |
| **Security Token Service (STS)** | Issues temporary credentials when assuming a role | Avoid keeping high-privilege AccessKeys in source code or pipelines |
| **CloudSSO** | Manages and federates identities for accessing multiple accounts | Helps manage user access lifecycle across an organization |
| **Resource Directory / Control Policy** | Account governance and organization-level guardrails | Control Policy caps available permissions; does not grant permissions by itself |

**RAM User Group and RAM Role differ:** A User Group contains RAM Users to assign shared policies. A RAM Role has no fixed member list; a person or service must be trusted by the trust policy and execute the assume-role mechanism. STS then generates session credentials.

**RAM Policy and OSS Bucket Policy differ:** A RAM Policy is attached to an identity; some services like OSS also have resource-based policies. Access decisions can be affected by multiple policy layers, including organizational guardrails and resource policies.

## 4. How RAM evaluates permissions

A new RAM principal is not automatically granted full permissions. Under the RAM model, a request without a matching `Allow` is denied by default; a matching explicit `Deny` overrides `Allow`. Restrictions from session policies, trust policies, resource policies, or Control Policies may also apply depending on context.

```mermaid
flowchart TD
    A["Identity sends API request"] --> B["Authenticate identity and session"]
    B --> C{"Applicable policies and restrictions"}
    C -->|Effective Deny exists| D["Deny"]
    C -->|No effective Allow| D
    C -->|Allow exists, not blocked| E["Service checks remaining conditions"]
    E -->|Valid| F["Allow"]
    E -->|Invalid| D
```

The diagram is a simplified model for learning; details depend on policy types and services. **Never assume that multiple `Allow` policies can override an explicit `Deny`.**

When evaluating an access error, ask in order: who is the current identity, which API was called, which target ARN was accessed, is the session/role correct, what policies are attached directly or via groups, and are there any `Deny` statements or conditions affecting it.

## 5. Building a catalog of job roles

Design by **duty**, avoiding creating a single `DevOps-FullAdmin` group shared across all environments.

| Job role | Required permissions (examples) | Permissions to exclude | Suggested identity form |
| --- | --- | --- | --- |
| **Developer – Dev** | View Dev ECS, read Dev logs, read test OSS data; modify Dev when approved | Production access, modifying RAM, deleting audit logs | CloudSSO/RAM Group or Dev role |
| **QA/Test Engineer** | Call test APIs, view test logs, create controlled test data | Reading Production PII, modifying security settings | NonProduction-scoped QA group/role |
| **Production Deployer** | Update allowed artifacts, deployments, or app configs | Administering RAM, changing global network connectivity, deleting DBs | Time-bounded deployment RAM Role |
| **Production Operator/SRE** | Read metrics, logs, ECS/ACK/RDS status; defined remediation actions | Viewing out-of-scope secrets, arbitrarily deleting resources/data | Operations role, sensitive permissions per session |
| **Security Auditor** | Read configurations, audit logs, and compliance assessment results | Modifying apps or deleting logs | Audit-read role, separated from operators |
| **DBA/Backup Operator** | Operate backup/restore per procedure | Full account permissions or changing unrelated services | Dedicated role for DB duties |
| **CI/CD Pipeline** | Deliver approved builds to designated resources | Granting new RAM permissions, accessing unrelated buckets | RAM Role + STS, depending on identity source |
| **Finance/FinOps** | Read invoices and necessary cost reports | Reading application data contents or editing security groups | Billing role or permission group within supported scope |
| **Emergency Operator** | Emergency actions per predefined runbook | Standing, unmonitored permissions | Temporary privileged role requiring approval and audit |

Do not use one policy for all rows. An individual may wear multiple job hats, but each session should use only the exact role needed. For example, an on-call Developer can switch to a Production incident-response role via workflow instead of carrying Production permissions all day.

### 5.1. Sample permission matrix

Example notation: `R` = view/read within stated scope; `W` = modify within stated scope; `—` = not granted to the role.

| Operation scope | Dev | QA | Prod Deployer | Prod SRE | Security Auditor |
| --- | :---: | :---: | :---: | :---: | :---: |
| View ECS/metrics in Dev | R | R | — | — | R |
| Edit app config in Dev | W | — | — | — | — |
| View Production ECS/ACK config | — | — | R | R | R |
| Deploy Production application | — | — | W | — | — |
| Designated Production ops actions | — | — | — | W | — |
| Read objects `orders-dev-reports/reports/*` | R | R | — | — | — |
| View authorized audit logs | — | — | — | R | R |
| Modify RAM Users/Policies | — | — | — | — | — |

Permissions to modify RAM belong to a dedicated identity-administration team, accompanied by approvals and logging. The table above represents **business requirements**; during implementation, `R/W` must be translated into exact API codes and ARNs for each service. In practice, a console operation may invoke auxiliary read APIs; do not widen to `service:*` just because the UI lacks one permission.

## 6. Designing RAM Policies from concrete requirements

### 6.1. Standard policy structure

A RAM Permission Policy uses JSON with `Version: "1"` and a `Statement` array. Each statement typically has `Effect`, `Action` or `NotAction`, `Resource`, and optionally `Condition`.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["service:ActionName"],
      "Resource": ["resource-arn"]
    }
  ]
}
```

This is a **syntax template**, with `service:ActionName` and `resource-arn` as placeholders; replace them with actions/ARNs supported by the service's authorization documentation before use.

| Field | Meaning | Review questions |
| --- | --- | --- |
| `Version` | Policy language version; RAM uses `"1"` | Is it the valid supported value? |
| `Effect` | `Allow` or `Deny` | Does it inadvertently add overly broad permissions? |
| `Action` | Set of allowed or blocked APIs | Is `*` or `service:*` used unnecessarily? |
| `Resource` | Target resource or ARN | Does the action support resource-level? Does the ARN match bucket/instance/account? |
| `Condition` | Additional conditions if supported by action/service | Does the condition work properly on the APIs used? |

### 6.2. Concrete example: read-only OSS reports in a single directory

Task: the analytics team only needs to list and download reports under `reports/` of bucket `orders-dev-reports`, and must not download objects in `private/`, upload, delete files, or modify the bucket.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:orders-dev-reports",
      "Condition": {
        "StringLike": {
          "oss:Prefix": [
            "reports",
            "reports/*"
          ]
        }
      }
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:orders-dev-reports/reports/*"
    }
  ]
}
```

Key points:

- `oss:ListObjects` must use the **bucket** ARN, then use `oss:Prefix` to narrow the listing scope. Writing `Resource` as `.../reports/*` for `ListObjects` is the wrong resource level.
- `oss:GetObject` can be restricted to an **object prefix**; here `reports/*`.
- Do not grant `oss:PutObject`, `oss:DeleteObject`, `oss:PutBucketAcl`, or `oss:*`. If no other policy permits them, those actions are denied.
- The example favors calling via SDK/API with a known bucket and path. The Console may require auxiliary read permissions such as listing buckets or viewing metadata; add only the exact actions needed for UI operations if required by learning goals.
- Substitute the real bucket and test in a lab account. Another policy attached to the same identity or a resource-based policy can affect the final outcome; do not infer effective permissions solely by reading the JSON above in isolation.

**Verification cases:**

| Test request | Expectation for a role with only the policy above |
| --- | --- |
| `ListObjects` with prefix `reports/` | Allow |
| `GetObject` for `reports/summary.csv` | Allow |
| `GetObject` for `private/customer.csv` | Deny |
| `PutObject` into `reports/new.csv` | Deny |
| `DeleteObject` for `reports/summary.csv` | Deny |
| `ListObjects` without prefix or with prefix `private/` | Deny when no other Allow exists |

If bucket operations fail despite seemingly valid JSON policy, check the right account, bucket name, object key, trailing `/` distinction in prefix, permissions from RAM Groups/roles, bucket policy, and current credentials.

### 6.3. Example of identifying excessive permissions

The following policy is **unsuitable** for a read-only reporting task:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:*",
      "Resource": "*"
    }
  ]
}
```

It allows far more OSS operations over a much wider scope than needed. The fix is to replace it with the read actions `oss:ListObjects` and `oss:GetObject` on the specified bucket/prefix as in section 6.2. Similarly, do not attach `AliyunECSFullAccess` just so an operator can view an ECS list; consider a read policy or an appropriate custom policy and verify required auxiliary read actions.

## 7. Designing least privilege for applications and pipelines

### 7.1. Cloud-hosted workloads

The `orders-api` application running on ECS only needs to read configuration data from OSS and write to one report prefix. There is no reason to place administrative AccessKeys in environment variables or source code.

Proposed design:

1. Create a dedicated RAM Role for the workload, e.g., `orders-dev-app-role`.
2. Configure the proper trusted entity type according to how the workload's hosting service supports it.
3. Attach a custom policy allowing only the necessary OSS actions on the bucket/prefix and auxiliary service permissions actually used.
4. Configure the workload to receive temporary credentials via the appropriate service/SDK mechanism; prefer a role-supporting credential provider chain.
5. Test valid reads/writes, try accessing a prefix outside the app's scope, and verify denial.

With ACK, Function Compute, ECS, or event services, the role attachment mechanism for workloads may differ; use the exact identity model supported by the product. **One role for an entire cluster** can still be too broad if the cluster hosts multiple applications with different trust boundaries.

### 7.2. Cross-account deployment pipeline

Suppose a pipeline in the Shared Tooling account needs to deploy only the Orders application to the Production account.

```text
Developer / CI system
       |
       v
Identify and verify build authorized for deployment
       |
       v
Pipeline identity in Shared Tooling
       |
       | requests sts:AssumeRole
       v
RAM Role "orders-prod-deployer" in Production account
       |
       | STS: temporary session, narrowed role policy
       v
Deploy operations for exact application / exact resources
```

Both sets of configurations are required:

1. **Caller side:** the pipeline identity has `sts:AssumeRole` permission on **only the target role's ARN**, rather than being allowed to assume any role in any account.
2. **Called side:** the trust policy of `orders-prod-deployer` trusts the exact source principal; the permission policy attached to the role allows only the required deployment APIs. If a session policy is used to narrow scope for a single run, session permissions cannot exceed the role's permissions.

An example permission policy **on the identity calling STS**:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "acs:ram:*:1234567890123456:role/orders-prod-deployer"
    }
  ]
}
```

The account number in the example is fictional; replace it with the Production account ID and check the real role ARN. This policy only specifies which role can be requested for assumption, **not** ECS/ACK/OSS deployment permissions. If the target role's trust policy does not trust the source principal, the `AssumeRole` call still fails.

**Separation of duties:** CI tests and builds artifacts; approvers/rules decide releases; the deploy role can only update the designated Orders workload; RAM admin roles and database-deletion roles are kept separate. Session metadata is logged with meaningful session names to aid traceability.

### 7.3. Temporary elevated permissions for humans

Operators may need to restart Production ECS instances during an incident, but this permission does not need to exist all day. A two-tier design:

- **Normal session:** view ECS status, metrics, logs, and configurations needed for diagnosis.
- **Intervention session:** after a request and approval, the operator assumes a role for specific adjustment actions, with MFA and time limits where applicable.

After handling the shift, check events in ActionTrail and revoke the activation permission/condition if granted specifically for the incident. When *break-glass* access is needed, clear accountability, authentication protection, and post-incident review must still apply.

## 8. Policy conditions and scope

Permissions can be reduced along multiple dimensions, not solely by shortening the API list.

| Narrowing dimension | Example | Limitations to note |
| --- | --- | --- |
| **Action** | Grant `oss:GetObject` instead of `oss:*` | Must check the APIs actually invoked |
| **Resource** | Only `acs:oss:*:*:orders-dev-reports/reports/*` | Not every action supports individual resource ARNs |
| **Condition** | `oss:Prefix` for `ListObjects`; IP/MFA conditions if service and action support | Condition key/operator syntax must be exact; test against real APIs |
| **Environment** | Dev roles exist only in the Dev account | Separate accounts help limit blast radius |
| **Identity** | Pipeline only assumes one designated target role | Trust policy and caller permissions must both match |
| **Time** | Short-lived STS sessions; incident-based elevated access | Duration depends on session mechanism and supported settings |
| **Resource grouping** | Resource Group/Tag by `Project=Orders` | Tag/Resource Group authorization depends on individual service capabilities |

Do not treat Tags as a complete security boundary without confirming how the API evaluates Tag conditions and who has permission to edit Tags. Someone allowed to modify tags on resources themselves can defeat tag-based policies if the design does not restrict that operation.

## 9. Implementation workflow from requirement to policy

### Step 1: Gather task requirements

Each permission request needs: requester/application, owner, intended identity, actions to perform, target account and resources, rationale, duration, environment scope, and tests proving task completion.

**Example record:** `ORDERS-DEV-READ-REPORTS` — Developer views test reports in bucket `orders-dev-reports`, no write/delete permissions, owner is the Orders team.

### Step 2: Analyze actual APIs

Use each service's **Authorization information** documentation to look up API actions, Resource ARNs, Condition support, and auxiliary permissions. The console UI sometimes calls more APIs than the SDK. If the system uses multiple services, split policies into reviewable capability areas such as `orders-oss-read`, `orders-ecs-observe`, and `orders-deploy`.

### Step 3: Choose identity and credential delivery

For humans, prefer centralized authentication, MFA, and functional groups/roles. For programs, prefer roles and STS; use long-term AccessKeys only when technical requirements truly offer no better alternative, and in that case store securely, restrict permissions, rotate, and monitor.

### Step 4: Write custom policy and review

Add only necessary `Allow` statements; use `Deny` only with a clear blocking target and understood impact. Split statements by resource type when actions differ. Substitute exact ARNs, use syntax/condition validators in the RAM Console, and have an independent reviewer check.

Do not treat `Action: "*"`, `NotAction`, `Resource: "*"`, or system full-access policies as default choices. `NotAction` combined with `Allow` can create very broad permissions.

### Step 5: Attach policy and test narrowly

Attach the policy to the appropriate RAM Group/User/Role; test in a Dev account or lab environment. Test with the exact identity and sign-in method real users/applications will use. Excess permissions inherited from another group can skew test results if you look at only one policy.

### Step 6: Roll out to Production under control

Verify owner, duration, approval trail, versioned policy record, and rollback plan. For cross-account or organizational policy changes, test blocked scenarios before broad rollout.

### Step 7: Monitor and revoke

Track relevant activity in ActionTrail, review unused policies, unassumed roles, and lingering credentials. Use overprivileged access analysis features when enabled in the account, but verify against actual needs before revoking to avoid disrupting production systems.

## 10. Verifying both permitted and blocked scenarios

A least-privilege test is **incomplete** if it only confirms that desired APIs succeed. Out-of-scope permissions must be proven denied.

| Test ID | Identity / operation | Expectation | Evidence |
| --- | --- | --- | --- |
| T01 | Dev Developer: view Dev ECS | Success | API response, identity/session, and target account |
| T02 | Dev Developer: modify Production security group | `AccessDenied` | Request ID or access log |
| T03 | Report role: download `reports/summary.csv` | Success | Object response matching path |
| T04 | Report role: download `private/customer.csv` | `AccessDenied` | Error/request ID |
| T05 | Report role: delete `reports/summary.csv` | `AccessDenied` | Request ID, confirming object still exists |
| T06 | Pipeline: assume designated deploy role | Success with temporary session | Role identity and token expiration |
| T07 | Pipeline: assume another RAM admin role | `AccessDenied` | STS error, verify trust/caller policy |
| T08 | Auditor: read granted logs | Success | Query result and identity |
| T09 | Auditor: modify workload | `AccessDenied` | API error |

Evaluate **authorization results** only after confirming request syntax and resource existence. For example, `NoSuchKey` when testing `GetObject` with a nonexistent path does not prove the system blocked permission; use an existing object in a disallowed area. Similarly, missing network connectivity is not proof that a RAM policy is correct.

When using a new policy, run tests with a fresh sign-in/STS session to avoid misjudgment caused by cached credentials or application caches.

## 11. Troubleshooting and common hazards

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Has `Allow` policy yet API is denied | Wrong role/session, wrong ARN, effective `Deny` policy, resource policy, or Control Policy | Capture request ID, inspect applicable policies and conditions |
| `sts:AssumeRole` is denied | Caller lacks permission to assume specific role or trust policy does not trust caller | Check both sides; do not open trust to the whole account as a quick fix |
| OSS `GetObject` works but console cannot open bucket | UI requires `ListBuckets`, `GetBucketInfo`, or other auxiliary read permissions | Add the exact required action after verification; avoid granting `oss:*` |
| `ListObjects` returns `AccessDenied` | Used object ARN instead of bucket ARN, wrong `oss:Prefix` | Use bucket ARN for list, condition for prefix |
| Operator can delete additional resources | Overly broad policy or extra Allow via another RAM Group/role | List total effective permissions, narrow actions and resources |
| Workload has expired or leaked AccessKey | Long-term credentials used in code/pipeline | Migrate to role/STS via service-supported mechanisms |
| Audit account cannot see logs | Log source, read/write permissions, or collection scope not configured | Check ActionTrail, integration settings, and retention |
| System stops working after revoking permissions | API dependencies and active sessions not reviewed | Analyze usage, test, roll back per workflow |

**Beware of privilege-escalating permissions:** someone who does not directly have `AdministratorAccess`, yet is allowed to edit RAM policies, attach policies to themselves, create roles with overly broad trust, or control workloads with high-privilege roles can still escalate privileges. Therefore permissions on RAM, credential management, pass-role/assume-role, editing trust policies, and editing pipelines must be treated as sensitive permissions, not routine administrative ones.

In the RAM Console, permission diagnosis features can use the request ID or error diagnostic data to identify why `AccessDenied` occurred; permission analysis features can help find unused or over-granted permissions, depending on service scope and enabled features.

## 12. Hands-on exercise: designing permissions for the Orders system

**Context:** an organization has three Alibaba Cloud accounts: `orders-dev`, `orders-prod`, `shared-tools`. Devs need to view ECS and read reports; the pipeline only deploys to Production; Security only reads logs and configurations. The Production account holds an RDS database with customer data and an OSS bucket `orders-prod-private`.

**Deliverables:**

1. List at least four roles: Developer, Production Deployer, Production Operator, Security Auditor. For each role, state the owner, authentication method, permission duration, and account scope.
2. Build a matrix of key actions across ECS/ACK, OSS, RDS, RAM, and logging systems; identify permissions capable of exposing data or deleting resources.
3. Write a custom JSON policy for reading OSS reports in prefix `reports/`; forbid `PutObject` and `DeleteObject`. Demonstrate that `ListObjects` uses the bucket ARN while `GetObject` uses the object ARN.
4. Describe the trust policy and permission policy required so a pipeline from `shared-tools` can assume role `orders-prod-deployer`, specifying who the trusted principal is and which STS permission the source identity must have.
5. Write at least **three Allow tests and three Deny tests**, with real resources or equivalent mock resources, how to collect results, and pass criteria.
6. Propose a periodic permission review mechanism, how to revoke permissions when a member leaves the team, and an audited emergency access workflow.

**Completion criteria:** policies have valid syntax and service-appropriate ARNs; permissions are constrained by action/resource; roles and trust are accurate; no account-wide permissions used when the task does not require them; Deny test results have evidence; the matrix matches deployed policies.

In a lab environment with operational access, you can create RAM Roles/User Groups and a test bucket, then execute requests via SDK/CLI. Do not test creating or deleting real resources in a live Production account serving users; Deny tests should run on lab data using appropriate mock resources.

## 13. Pre-grant review checklist

- [ ] Roles and tasks are described by concrete actions, with an approver.
- [ ] Target environment/account/resources and permission duration are defined.
- [ ] Policies contain no action or resource wildcards beyond required scope.
- [ ] RAM Role/STS is used for workloads or temporary access when appropriate.
- [ ] Trust policy trusts only necessary principals; caller is allowed to assume the exact role.
- [ ] All applicable policies across users, groups, roles, resources, and organization have been reviewed.
- [ ] Allowed tests and denied tests have been run against actually existing resources.
- [ ] Test evidence, audit logs, accountable owner, and review schedule are in place.
- [ ] A revocation or rollback method exists without disrupting critical operations.

Least-privilege design is an iterative process: start from small tasks, grant narrow scope, verify with real operations, observe usage, and tighten when permissions are no longer needed. In Alibaba Cloud, **RAM provides permissions**, while Resource Directory account design, networking, data protection, monitoring, and budgets establish the additional operational boundaries required.

## 14. Official reference documentation

The following resources help look up the latest syntax, actions, and procedures when working on Alibaba Cloud:

- [RAM — Policy structure and syntax](https://www.alibabacloud.com/help/en/ram/policy-structure-and-syntax)
- [RAM — Overview of RAM policies](https://www.alibabacloud.com/help/en/ram/policy-overview)
- [RAM — Create a custom policy](https://www.alibabacloud.com/help/en/ram/create-a-custom-policy)
- [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview)
- [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role)
- [OSS — Control bucket and directory access with RAM policies](https://www.alibabacloud.com/help/en/oss/user-guide/access-control-base-on-ram-policy)
- [RAM — Identify overprivileged access](https://www.alibabacloud.com/help/en/ram/identify-over-authorization)

**Implementation note:** API permissions, ARNs, condition keys, resource-level restriction capabilities, and console UI may change. Check the specific service's authorization documentation and test in an appropriate account before applying to Production.
