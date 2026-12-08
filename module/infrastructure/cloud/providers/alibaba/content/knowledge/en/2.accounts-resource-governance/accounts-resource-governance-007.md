# Control Policies in Resource Directory

## 1. Objectives and Context

When an organization operates multiple accounts on **Alibaba Cloud**, individual development teams may independently manage VPC, ECS, OSS, ApsaraDB RDS, ACK, Function Compute, and other services. Relying solely on permission policies inside each account risks a project administrator accidentally receiving permissions to delete logging configurations, alter sensitive permissions, or create resources outside corporate standards.

**Resource Directory** provides an account organization tree (management account, Root folder, folders, and member accounts). Within that tree, **Control Policy** is the mechanism for applying centralized permission boundaries to RAM users/roles belonging to member accounts. This is a core part of resource governance in the **CLOUD_PROVIDERS_ALIBABA** module: building and operating Alibaba Cloud applications with infrastructure that is secure, scalable, observable, and cost-controlled.

After this lesson, you will be able to:

- Distinguish **Control Policy** from **RAM** permission policies and configuration compliance checks.
- Understand how policies inherit from Root/folders down to members and how a request is evaluated.
- Read and write policy JSON using **Allow**, **Deny**, **Action**, **Resource**, and **Condition**.
- Design guardrails for production, development, and business units without accidentally breaking workloads.
- Practice creating, attaching, verifying, and rolling back a Control Policy in a test scope.
- Recognize protection limits and the differences between standard principals, member owners/root accounts, and service-linked roles.

**Lesson scope:** Focuses on Control Policies in Resource Directory. Organization governance, RAM permissions, auditing, and cost management are explained to the extent necessary to use Control Policies properly. JSON examples are for learning purposes and must be verified against current documentation/console before production use.

## 2. Why Does an Enterprise Need Control Policies?

Suppose an enterprise has three deployment teams: e-commerce applications, data analytics, and shared platform. Each team has its own member account, and project teams need broad permissions to create servers, buckets, and databases. Meanwhile, the security team wants to preserve ActionTrail, restrict RAM privilege changes, and block certain services in test environments.

Enforcing this solely with standalone RAM policies requires each account's administrator to maintain duplicate copies; when new accounts or RAM roles appear, policies may be missed. If a user is granted an overly broad RAM policy, centralized control is also hard to guarantee. Control Policies let administrators set **maximum boundaries** at the folder or member level: regardless of what permissions a project's RAM policy grants, calls falling under a Control Policy's **Deny** scope are still rejected.

Example account tree:

~~~mermaid
flowchart TD
    M["Management account: governs Resource Directory"]
    M --> ROOT["Root folder"]
    ROOT --> SEC["Folder: Security"]
    ROOT --> PROD["Folder: Production"]
    ROOT --> DEV["Folder: Sandbox"]
    SEC --> LOG["Member: audit-account"]
    PROD --> SHOP["Member: shop-prod"]
    PROD --> DATA["Member: analytics-prod"]
    DEV --> TEST["Member: shop-dev"]
    ROOT -. "Shared guardrail inherited" .-> SHOP
    DEV -. "Additional Sandbox guardrail" .-> TEST
~~~

The diagram illustrates the organizational concept: the management account governs the tree but **is not a member under the Root folder**. For instance, you can attach a policy preventing ActionTrail logging from being stopped at the Root folder, and a policy restricting certain public Internet connectivity APIs at the Sandbox folder. Account **shop-dev** is subject to both layers; account **shop-prod** is subject only to the shared layer and any other applicable policies.

Control Policies are useful for:

| Governance need | Guardrail to consider | Complementary mechanisms |
| --- | --- | --- |
| Preserve incident investigation capability | Restrict updating, deleting, or stopping ActionTrail | ActionTrail, centralized log storage, protecting log destinations |
| Environment isolation | Restrict certain APIs that create public resources in Sandbox | VPC design, network policies, RAM |
| Protect identity governance | Block changes to sensitive RAM roles or policies | Least-privilege RAM, permission approvals, CloudSSO |
| Restrict product usage | Design an appropriate service allowlist | Architecture review, service catalog, budgets |
| Control resource sharing | Restrict creating external shares where supported by APIs | Resource Sharing, share auditing |
| Monitoring and cost | Block certain actions that disable monitoring or purchase disallowed resource types | CloudMonitor, budgets, cost alerts |

Control Policies **do not automatically configure** security settings on resources, **do not detect** existing misconfigurations, and **do not enforce monetary caps** like a billing system. Combine them with RAM, ActionTrail, Cloud Config or configuration-checking tools, monitoring, and operational processes.

## 3. Resource Directory and Policy Enforcement Scope

Components to distinguish:

| Component | Meaning | Relationship to Control Policy |
| --- | --- | --- |
| **Management account** | Account managing Resource Directory, folders, and members | Orchestrates policies; principals in this account are not constrained by directory Control Policies |
| **Root folder** | Root point of the organizational directory tree | Policies attached here affect members across child folders |
| **Folder** | Organizational unit by environment, project, or department | Policies attached to a folder are inherited by descendant folders/members |
| **Member account** | Account hosting resources and principals executing workloads | Policies attached directly to the member and inherited from ancestors both apply |
| **RAM user / RAM role** | Principal invoking APIs inside a member account | Evaluated by Control Policy first, then relevant RAM permissions |
| **Member owner / root user** | Root owner identity of a member account | Outside Control Policy scope; requires separate account governance controls |
| **Service-linked role** | Managed role for Alibaba Cloud service integration | Exempt from Control Policy; distinct from regular service roles that may be affected |

Alibaba Cloud distinguishes between a **resource account** (a member created inside Resource Directory whose root user is disabled) and a **cloud account** (an existing account invited to join). Choosing the right member type helps reduce the risk of bypassing guardrails via root users, though permission design and account recovery controls remain necessary.

**Common misconception:** Control Policies do not constrain every identity across all of Alibaba Cloud. Given the exemptions in the table above, never claim that a Control Policy alone prevents all risky actions.

## 4. How Does Control Policy Differ from RAM Policy?

A **RAM policy** grants or denies permissions to a principal inside an account, optionally with resource conditions. A **Control Policy** defines the maximum permissions that RAM principals within member accounts can exercise by organizational unit.

| Criterion | Control Policy (Resource Directory) | RAM permission policy |
| --- | --- | --- |
| Where managed | Centrally across the organization tree | Within identity, resource, and account governance |
| Target | Folders/members and RAM principals inside members | RAM users/roles/groups or related permission mechanisms |
| Purpose | Set guardrails, cap maximum permissions | Grant permissions needed for tasks; can also deny |
| Can policy grant API access by itself? | **No** | **Yes**, when a valid Allow exists and other checks pass |
| Inheritance | From parent folders down to child folders/members | Per RAM bindings; does not inherit down the Resource Directory tree |
| Operator | Central Resource Directory administration | RAM and application permission administration |
| Example | Prevent RAM roles from stopping ActionTrail in the Production folder | Allow an ops role to view instances and restart a specific group of ECS instances |

Effective permissions can be conceptualized simply as:

~~~text
Request allowed
  = passes all applicable Control Policy checks
  AND passes relevant RAM / session / resource policies
  AND satisfies additional service conditions and controls
~~~

Do not treat this formula as a complete specification for every service; use it as a mental checklist when troubleshooting a denied API request.

Example: A **Developer** role's RAM policy allows allocating EIPs. The **Sandbox** folder has a Control Policy denying **vpc:AllocateEipAddress**. The role still **cannot** perform that action. Conversely, if the Control Policy allows it but the RAM policy does not grant it, the role still cannot allocate an EIP.

## 5. Policy Types and Inheritance Rules

Resource Directory has two types of Control Policies:

1. **System Control Policy:** Built-in policy **FullAliyunAccess**. When the feature is enabled, the system automatically attaches it to folders and members to preserve existing access behavior before the enterprise introduces custom guardrails. This policy is not a RAM permission grant for every principal.
2. **Custom Control Policy:** Created by administrators via visual editor or JSON; takes effect only after being **attached** to a folder/member.

Suppose:

- The Root folder has **Guard-ActionTrail** attached, denying **actiontrail:StopLogging**.
- The Sandbox folder has **Guard-Internet** attached, denying **vpc:AllocateEipAddress**.
- Account shop-dev is in Sandbox; account shop-prod is in Production.

When a role in **shop-dev** calls **vpc:AllocateEipAddress**, the Sandbox policy blocks the request even if RAM grants permission. When a role in **shop-prod** calls that action, the guardrail placed only on Sandbox does not directly affect it. Both accounts are blocked by the Root policy if a role tries to call **actiontrail:StopLogging**.

A matching **Deny** at a member or any ancestor folder takes precedence over other **Allows**. A child folder cannot "re-open" a permission denied by a parent folder by attaching another Allow.

**Moving a member from folder A to folder B changes its inherited policies.** Before moving an account running active applications, re-evaluate API permissions for deployment pipelines, networking, databases, backups, and integrated services.

## 6. Request Evaluation Flow

For an API call made by a RAM user or role inside a member account:

1. The system evaluates Control Policies on the member owning the target resource, and then successively up through parent folders to Root.
2. At any level, if a matching **Deny** is found, the request is denied immediately.
3. If there is no Deny, yet no matching Allow exists at a given level, the request is also denied by default.
4. After passing all levels up to Root, the system proceeds to check RAM permissions and related policies.
5. Only when all required checks allow it can the API execute; the API itself may still fail due to quotas, configuration, resource state, or service conditions.

~~~mermaid
flowchart TD
    A["RAM principal in member calls API"] --> B["Control Policy at member"]
    B --> C{"Matching Deny?"}
    C -->|Yes| X["AccessDenied"]
    C -->|No| D{"Matching Allow at this level?"}
    D -->|No| X
    D -->|Yes| E{"Parent folder up to Root?"}
    E -->|Yes| F["Evaluate parent-level policy"]
    F --> C
    E -->|No| G["Evaluate RAM / session / resource policies"]
    G --> H{"Sufficient permissions and conditions?"}
    H -->|No| X
    H -->|Yes| OK["Passes authorization; service processes request"]
~~~

Example reasoning matrix:

| Effective Control Policy | RAM permission | Authorization result |
| --- | --- | --- |
| FullAliyunAccess retained, no relevant Deny | Allow exists for API | May be allowed if other checks pass |
| Matching Deny at parent folder | Allow exists for API | **Denied** |
| Matching Allow at every level | No RAM Allow | **Denied** |
| One level lacks a matching Allow | RAM Allow exists | **Denied** |
| No Deny, all levels allow | RAM Allow exists, but session policy condition missing | **Denied** |

**Allowlists and default policy:** Adding a custom policy containing only **Allow** usually does not restrict permissions if **FullAliyunAccess** (which allows all actions) remains attached at the same level. Alibaba Cloud's allowlist design guide requires adjusting the default policy on the corresponding folder. Because changing this can cause widespread loss of access, verify detachment rules, system prerequisites, and foundational permissions in the current console/documentation, and test on a non-critical branch before rollout. Keep management/recovery actions and APIs required for login and automation in your verified list.

**Denylists** are generally easier to roll out when only a few sensitive operations need blocking: keep the default allow and add clearly scoped Denys. **Allowlists** suit organizations needing strict service whitelisting, though dependent APIs and cross-account logins must be accounted for.

## 7. Control Policy JSON Language

Official documentation describes the core elements:

| Element | Function | Notes |
| --- | --- | --- |
| **Version** | Policy language version | Official examples use string **"1"** |
| **Statement** | List of rules | Can contain multiple independent statements |
| **Effect** | **Allow** or **Deny** | Explicit Deny has highest priority |
| **Action** | API operations to match | Usually in service-code:API format, e.g., **ecs:DescribeInstances** |
| **NotAction** | Operations outside the specified group | Used instead of Action; requires clear understanding of boundaries |
| **Resource** | ARN or **"*"** | Some APIs do not support per-resource constraints |
| **Condition** | Conditions by principal/request/resource | Depends on API support; note case sensitivity in condition keys |

Consult each service's RAM authorization documentation to select exact **Action**, **Resource ARN**, and **Condition** names; a similarly named API is not guaranteed to be a valid action name.

### Example 1 — Prevent Stopping or Deleting ActionTrail

The learning policy below blocks two actions commonly associated with disabling or deleting audit trails:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "actiontrail:StopLogging",
        "actiontrail:DeleteTrail"
      ],
      "Resource": "*"
    }
  ]
}
~~~

If attached to the Root folder, RAM users/roles in members beneath Root are prevented from calling these two actions, even if RAM grants them. This policy **does not cover every way** to disable monitoring: for example, **actiontrail:UpdateTrail** and log destination configurations must also be analyzed against protection goals. Official documentation provides broader templates for ActionTrail modification operations. Building a production policy must be based on the list of actions to block, service dependencies, and operational plans.

### Example 2 — Restrict Certain Internet-Creation APIs in Sandbox

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "vpc:AllocateEipAddress",
        "vpc:CreateNatGateway"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Attach this for testing only on a Sandbox member/folder. This example **blocks only the two listed Actions** and is not a complete mechanism to prohibit all forms of Internet access: EIP variants, ECS settings, load balancers, and other services have separate APIs. If the goal is full control over internet-facing resources, review all related actions and combine network topology, configuration checks, and service policies.

### Example 3 — Require MFA When Deleting ECS

Alibaba Cloud provides a sample using the condition key **acs:MFAPresent** to deny instance deletion when a request lacks MFA:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ecs:DeleteInstance",
      "Resource": "*",
      "Condition": {
        "Bool": {
          "acs:MFAPresent": "false"
        }
      }
    }
  ]
}
~~~

Verify how MFA is represented in **actual authentication contexts** (RAM user, AssumeRole, SSO, automation). If pipelines use roles without interactive user MFA context, this policy can block automated workflows; design operational roles and approval-gated deletion workflows rather than applying this sample directly to every account.

### Example 4 — Exception for a Verified RAM Role

When a service uses a standard RAM service role to perform an action prohibited by policy, a principal-based exception may be needed. Illustrative example:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ram:UpdateUser",
      "Resource": "*",
      "Condition": {
        "StringNotLike": {
          "acs:PrincipalARN": "acs:ram:*:*:role/approved-automation-role"
        }
      }
    }
  ]
}
~~~

For principals whose ARN matches the role pattern, this Deny statement does not trigger; **this is not an Allow grant**, and the role still needs appropriate RAM permissions. Never use generic role-name patterns in real environments without verifying the role ARN, trust policy, who may assume the role, and account scope. Policy language documentation states **acs:PrincipalARN** applies to RAM role ARNs and requires lowercase. Exceptions must not be used to justify bypassing owner/root account protections.

## 8. Designing Guardrail Structure by Environment

An enterprise operating multiple applications can organize along **the hierarchy where control actually differs**:

| Tree location | Goal | Control examples | Responsible party |
| --- | --- | --- | --- |
| Root folder | Protect organization-wide baselines | Prevent stopping ActionTrail, prevent deleting protected audit configs | Platform security team |
| Production | Reduce dangerous changes to live resources | Control RAM changes and deletion of critical resources | Security + SRE + app owners |
| Sandbox | Reduce cost and limit public network surface | Block APIs creating certain public resources, restrict purchases where suitable | Platform + FinOps |
| Accounts with sensitive data | Workload-specific restrictions | Allow only certain roles to call approved APIs | Data owner + Security |

Avoid creating separate Control Policies for every developer; place shared rules at folders, specific constraints on members, and day-to-day job permissions in RAM. Custom policies have quotas on count and document size; favor concise, purposeful policies with clear names.

### Administrative Privilege Separation

- **Management account:** Rarely used for workloads; protect sign-in, MFA, high-privilege operations, and audit trails. Use appropriately delegated RAM principals for routine tasks.
- **Platform/Security administrator:** Manages organizational policies, with change monitoring and incident/rollback procedures.
- **Member administrator:** Operates resources in member accounts with least-privilege RAM while remaining subject to guardrails.
- **Automation role:** Grants only Actions required for CI/CD or provisioning; test policy impact on the role and dependent roles.
- **Application runtime role:** Calls only APIs needed by the application, such as reading OSS objects or writing logs; never grant organizational or broad admin rights.

A guardrail does not replace separation of duties. If everyone can edit organizational policies, guardrails lose independence; if app teams lack an approved exception workflow, they may work around processes.

## 9. Console Deployment: From Testing to Production

Prerequisites: Resource Directory already exists; you operate from the **management account** or an authorized delegated principal for Control Policy administration; a test member/folder is selected; and you have a list of APIs to verify.

**Step 1 — Enable the Feature**

1. Sign in to the **Resource Management console**.
2. Go to **Resource Directory > Control Policy**.
3. Select **Enable Control Policy**, confirm, and verify status.
4. Confirm **FullAliyunAccess** is present by default to avoid mistakenly assuming custom policies already restrict all permissions.

**Step 2 — Create a Custom Policy**

1. In **Resource Directory > Control Policy**, choose **Create Policy**.
2. Choose **Visual editor** or **JSON**. For lesson examples, use JSON to clearly see Actions and Effects.
3. Enter the policy from Section 7; give it a scope-descriptive name, e.g., **guard-sandbox-no-selected-public-network-actions**.
4. Verify Action names, resources, and conditions against documentation; select **OK**, and fill in name/description.
5. Record the owner, rationale, expected outcome, and approval document link.

**Step 3 — Attach the Policy to a Small Scope**

1. Go to **Resource Directory > Management**.
2. Select **Resource Organization View** and open the test folder/member.
3. Under the **Policy** tab, select **Attach Policy** and pick the custom policy just created.
4. Record the attachment timestamp and affected accounts; attaching a policy can take effect immediately on descendant members/folders.

**Step 4 — Verify Using a RAM Principal in a Member**

1. Use a RAM role in the test member that holds appropriate RAM permissions for the test API.
2. Call the API matching the Denied Action **on a non-critical test resource** or use a supported permission-testing tool; confirm the denial result.
3. Call an API **not blocked by the guardrail** to ensure normal operations are unaffected.
4. Check at least one other child member if the policy was attached to a folder.
5. Inspect ActionTrail records and error messages / API request IDs for troubleshooting readiness.

**Step 5 — Roll Out in Layers**

Once evidence is confirmed, expand from the test member to the target folder, monitoring access errors and affected workflows. For an attached policy, **editing its content takes effect immediately across all attached targets**; changes at Root require stricter review. Store policies in version control or an approved ADR repository to track changes.

Do not toggle the entire Control Policy feature on/off as a routine rollback mechanism: disabling the feature detaches active policies across folders/members and alters permission boundaries organization-wide. Prepare a plan to detach the **specific custom policy** or restore the prior JSON revision within the approved scope.

## 10. Pre-Release Test Matrix

A minimal test table should verify both what **must be blocked** and what **must keep working**:

| Scenario | Account / principal | Expected result | Evidence to retain |
| --- | --- | --- | --- |
| Call Denied Action | RAM role with matching RAM Allow in Sandbox | AccessDenied due to Control Policy | Action, principal, timestamp, request ID |
| Call valid read API | Same role, not Denied | Succeeds normally if RAM Allow exists | API result and RAM permissions used |
| Call Action Denied at parent folder | Member under child folder | Denied by inheritance | Folder/member path and effective policies |
| Call API not restricted by Control Policy but lacking RAM Allow | Restricted RAM user | AccessDenied | Inspected RAM policy |
| CI/CD deployment and autoscaling | Automation role | Not unexpectedly blocked | Pipeline logs, test resource creation/updates |
| Backups, monitoring, event integration | Active service roles | Essential flows continue running | Job status, metrics, events |
| Move account to another test folder | Controlled member | Inherited policies change per new path | Before/after table and verification results |

**Testing safety note:** Do not attempt real destructive deletes or disable live logging just to verify whether a policy blocks them. Use dummy/test resources, platform permission evaluation tools where available, or approved reversible tests.

## 11. Troubleshooting: Why Is It Still Allowed or Denied?

### Scenario A — Custom Policy Attached, Yet API Still Runs

Check in order:

1. Does the policy contain a **matching Deny** for the exact Action, Resource, and Condition, or only an Allow?
2. Is the policy **attached** to the right member or ancestor folder?
3. Is the member still on the expected branch, or was it recently **moved** to another folder?
4. Did the request truly come from a **RAM user/role inside the member**, or from the management account, member owner/root, or a service-linked role?
5. Does that Action or service engine/version support Control Policy? Some services have product- or version-specific support limits.
6. Is a different action with a similar name being called? Check the actual API in logs/traces.

Never conclude a policy is ineffective from a single test performed with a privileged exempt account.

### Scenario B — RAM Role Has Allow, Yet Still Gets AccessDenied

Inspect policies at the **member, parent folders, and Root**. A single Deny at any level suffices to block. In an allowlist model, an Allow for the Action or a dependent permission may be missing at one level. Check RAM permissions, session policies, and resource policies next.

For example, consoles sometimes require read/list permissions to display resource lists before performing the main action. If an allowlist permits only create/modify APIs without Describe/List APIs, the console page may show errors even though the core business API is allowed.

### Scenario C — After Tightening Policy, Automated Workloads Fail

Some Alibaba Cloud services call APIs via a **service role** or an application-assumed RAM role. If that role is not an exempt service-linked role, a guardrail may block essential actions. Resolution:

1. Identify the exact API, role ARN, account, and request conditions.
2. Distinguish a **service-linked role** from a regular RAM service role.
3. Narrow the Deny rule or add an exception for the approved role via supported conditions, only when necessary and backed by evidence.
4. Re-test the entire dependency chain and update exception documentation.

**Never blindly remove the entire Deny** when a pipeline fails. A broad exception can leave automated systems with excessive permissions.

### Scenario D — Log Record Exists, Yet Unclear Which Policy Caused Deny

Record the **account ID, RAM principal ARN, Action, Resource ARN, timestamp, request ID**, the member's path in Resource Directory, policy contents at each level, and relevant RAM policies. Compare the deployed JSON with the approved version; ActionTrail and API responses help trace issues, though you should not assume every service logs full denial reasons.

## 12. Limits to Know When Designing Governance

1. **Does not grant permissions:** **FullAliyunAccess** in Control Policy does not mean RAM users have full permissions. Calling APIs still requires RAM permissions and other checks.
2. **Does not apply to management account, member owner/root, or service-linked roles:** Separate account, permission, and operational controls are required. Some **standard service roles** are still affected; distinguish them by ARN and service docs.
3. **Not all services integrate identically:** Resource Directory docs list per-service/version limits; do not treat a Deny as blanket protection unless the specific API is confirmed.
4. **Policies cannot detect or fix existing misconfigurations:** They intercept controlled API calls. Use resource auditing tools and continuous monitoring to catch existing drift.
5. **Guardrails do not equal quotas or budgets:** Separate budgets, cost alerts, quota management, and usage reviews are required.
6. **All inheritance changes carry blast radius:** Attaching, detaching, editing policy text, or moving members can change permissions across an entire branch.
7. **Limits exist on policy count, policy size, and attachment count:** Check active quotas instead of creating unlimited tiny policies.
8. **Wildcard Denys easily lock out unintended operations:** Prefer explicit API names; for conditions/ARNs, verify per product, resource type, and principal.

## 13. Case Study: Governing an E-Commerce Platform

**Context:** An e-commerce company runs its frontend on OSS/CDN, backend on ECS/ACK, database on RDS, event processing on Function Compute/EventBridge, and collects metrics/logs. Account **shop-prod** is in the Production folder; **shop-dev** is in Sandbox; **audit-account** is in Security.

**Business requirements:**

- Do not allow developers or routine automation to stop certain ActionTrail logging mechanisms.
- Restrict certain public network infrastructure APIs in Sandbox to reduce risk and cost.
- The production team still needs to create ECS instances, update images, connect to RDS, and use OSS per approved RAM permissions.
- Audit collection roles and mandatory integrations must continue working.

**Approach:**

1. Attach **Guard-ActionTrail** at the Root folder to block protected Actions; test affected service roles before organization-wide rollout.
2. Attach **Guard-Sandbox-PublicNetwork** at the Sandbox folder to block the listed and verified public-network creation APIs.
3. Keep each team's RAM policies following least privilege for ECS, RDS, OSS, VPC, ACK, and other services; do not use Control Policy to grant those permissions.
4. Use an approved change process for high-level exceptions, recording role, scope, and expiration.
5. Use ActionTrail/CloudMonitor and billing monitoring to detect unwanted activity outside guardrail coverage.

Expected result matrix:

| API request | shop-dev | shop-prod | Explanation |
| --- | --- | --- | --- |
| Stop ActionTrail using regular RAM role | Blocked | Blocked | Deny inherited from Root |
| Create EIP via Sandbox-blocked API | Blocked | Depends on RAM & other controls | Only Sandbox branch receives this Deny |
| Read ECS information | Depends on RAM | Depends on RAM | No Control Policy grants permissions |
| Call application RDS APIs | Depends on RAM, service conditions | Depends on RAM, service conditions | Must evaluate full workload permissions |
| Administration from management account | Outside member Control Policy scope | Outside member Control Policy scope | Protected by separate management account controls |

**Evaluating success** goes beyond counting denied API calls. Measure post-rollout pipeline success rates, number of exception requests, permission-incident resolution time, policy coverage across target members, unapproved changes, and operational overhead.

## 14. Practice Exercise

Design policies for the following scenario:

> An organization has a Root folder, a Production folder with two members, and a Sandbox folder with three members. All workloads require ActionTrail. Sandbox projects may only create public network components through a review process. A CI/CD role needs permission to create ECS/OSS and update applications; an authorized operations role is responsible for maintaining the monitoring system.

**Required outputs:**

1. Draw the Resource Directory tree and note which guardrails take effect at each folder/member.
2. Choose one audit-protection action and one Sandbox network-restriction action. Explain why **Deny** or **Allow** is chosen.
3. Write two standalone JSON policies specifying Action, Resource, and Condition if needed. Verify Action names against official documentation.
4. Build an outcome matrix for **RAM role with Allow**, **RAM role without Allow**, **CI/CD role**, and **member owner/root**.
5. Write a test procedure on one Sandbox member; list two non-blocked verification checks and a policy rollback path if errors occur.
6. Distinguish detecting existing non-compliant resources from blocking API calls that create/modify resources.

**Evaluation criteria:** A passing submission includes a clear inheritance table; valid JSON policies; accurate explanation that **Control Policy does not grant permissions**; coverage of scope exemptions, service roles, small-branch testing, and rollback controls.

## 15. Self-Check Questions

1. If a RAM role has a FullAccess policy, but its parent folder attaches a Deny for an Action, can the role call that Action? **No**, the parent folder's Deny takes precedence.
2. If a custom Control Policy has only an Allow for ECS, can a role not granted ECS permissions in RAM create an instance? **No**, Control Policies do not grant permissions.
3. Does a policy attached to Production automatically affect the sibling Sandbox branch? **No**, unless another policy exists at an ancestor level or on the member.
4. Why isn't a service-linked role evaluated the same way as a regular RAM role? Because Alibaba Cloud lists it as a **Control Policy scope exemption**; integrations and related permissions must still be governed via other mechanisms.
5. Why shouldn't you test guardrails by shutting down production ActionTrail? Because if the policy is misconfigured, the live action could break audit logging; use a test environment and safe verification methods.
6. When moving a member from Sandbox to Production, what must be checked? New inherited policies, RAM/automation, connectivity, and affected operational flows.

## 16. Official Documentation

Use the links below for verification during implementation; prioritize current documentation and actual service capabilities in your Region/account:

- [Resource Directory – Overview of Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview): purpose, evaluation, scope, and exemptions.
- [Enable Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/enable-the-control-policy-feature): enabling the feature, default FullAliyunAccess.
- [Create a custom Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/create-a-custom-access-control-policy): creating via Visual editor or JSON.
- [Access Control Policy language](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/languages-of-access-control-policies): Effect, Action/NotAction, Resource, Condition.
- [Examples of custom Control Policies](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/examples-of-custom-access-control-policies): samples for RAM, ActionTrail, ECS, VPC, and resource sharing.
- [Attach a custom Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/attach-a-custom-access-control-policy): attaching policies to folders/members.
- [Use an Allow-type Control Policy to define accessible cloud services](https://www.alibabacloud.com/help/en/resource-management/resource-directory/use-cases/use-access-control-policies-to-define-services-that-can-be-accessed-by-an-enterprise): service allowlists and default policy.
- [Move a member](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/move-a-member): impact of moving folders.
- [RAM policy evaluation process](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process): permission evaluation layers.
- [Best practices for management account](https://www.alibabacloud.com/help/en/resource-management/resource-directory/use-cases/resource-directory-management-account-best-practices): securing the high-privilege account.
- [Resource Management limits](https://www.alibabacloud.com/help/en/resource-management/product-overview/limits): quotas for folders, members, and custom policy count/size.

**Practical takeaway:** Derive guardrails from risks, place them at the right Resource Directory level, verify all principals and APIs, test on a small scope, monitor applications, and only then expand. Store policies along with rationale and test evidence so operations teams can assess impact whenever organization structure or services change.
