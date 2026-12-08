# Building a Minimal Landing Zone with Accounts, RAM, and Budgets

## 1. Capstone Objectives and Deliverables

In the **CLOUD_PROVIDERS_ALIBABA** module, learners have explored how to build and operate applications on Alibaba Cloud, covering accounts, permissions, VPC, ECS, OSS, databases, containers, serverless, event integration, monitoring, and cost optimization. A **landing zone** is the governance foundation that enables those workloads to be deployed in an organized manner: defining **who owns resources, who is authorized to do what, which account resources reside in, who costs are billed to, and where activity evidence is stored**.

This lesson belongs to the **Capstone Projects** chapter. The specific topic is: **"Building a Minimal Landing Zone with Accounts, RAM, and Budgets"**. Learners take on the role of the platform team at an enterprise preparing to migrate a Spring Boot application to Alibaba Cloud. Before creating production ECS, RDS, OSS, or ACK resources, the team needs an account and access control structure that is secure enough for development, testing, monitoring, and cost control.

**The final deliverable** is not an account where someone simply clicked the "Create" button, but rather a design package and evidence demonstrating that:

- The management account is not used as a day-to-day workload operations account.
- Engineering teams, auditors, and finance managers have permissions matching their duties and are not granted administrator access by default.
- The sandbox/test environment can create **approved resources** without modifying organization-wide permissions.
- There is a **monthly cost budget**, alert recipients, monitoring thresholds, and a response procedure when forecasted spend exceeds the budget.
- Resource tags, resource groups, and accounts help identify cost owners.
- Critical administrative actions have an audit trail via ActionTrail, with designated personnel responsible for reviewing logs.
- There are **allow** and **deny** tests, approval records, a permission recovery runbook, and a resource cleanup plan.

At the end of this lesson, learners must present **an organization diagram, a permission matrix, a budget template, a test report, remaining limitations, and a decision on scaling up to production**.

> **Safety boundary:** this is a capstone that can create accounts, grant permissions, and incur real costs if practiced on Alibaba Cloud. Only execute it when you have an authorized enterprise/lab account, an approved spending limit, and a rollback procedure. The names, IDs, and numbers below are **examples**, not commands to deploy into a specific environment.

## 2. What Is a Landing Zone, and What Does "Minimal" Mean?

### 2.1. Foundational Components

A full-featured landing zone may include account vending, hub-and-spoke networking, VPC, DNS, KMS, guardrails, CloudSSO, Cloud Config, centralized logging, backup, IaC, FinOps, and incident response workflows. However, the **minimal landing zone** in this lesson prioritizes **three mandatory pillars**:

1. **Accounts / organization:** isolate resources and responsibilities at the Alibaba Cloud account boundary; govern using Resource Directory when eligible.
2. **Identity / authorization:** RAM users/roles, MFA, trust policies, least privilege, and, when using multiple accounts, CloudSSO or an appropriate assume-role mechanism.
3. **Budget / financial governance:** scoped budgets, cost alerts, cost allocation tags, owners, and a review process.

Components such as **auditing, tagging, network baseline, and runbooks** are minimal controls that must be attached to all three pillars: without them, it is impossible to prove that the system is governed.

### 2.2. Completion Criteria and Scope Boundaries

| In Capstone Scope | Outside Mandatory Deployment Scope | Why? |
| --- | --- | --- |
| Account / Resource Directory diagram | Full production infrastructure | Focus on governance before workloads |
| RAM roles/users, permissions, MFA | Fully customized enterprise IAM/IdP integration | Can be expanded once the baseline is stable |
| Cost budget and alert recipients | Financial settlement, complex multi-country billing | Financial relationships are a separate process |
| Cost allocation tags, Resource Center | 100% automated chargeback for every service | Some billing items do not support tags |
| ActionTrail trail or evidence-backed plan | Full production SIEM and SOC | Retain logs first, integrate advanced tooling later |
| VPC/SG "blueprint" if needed | NAT/EIP/ECS/RDS running 24/7 just for demo | Avoid unnecessary costs |
| Allow/deny testing and review | Production penetration testing | Practice in an authorized environment |

If the organization does not yet have permission to create a Resource Directory, learners can complete a **limit-verified simulation** inside a single lab account using RAM/resource groups/budgets. However, **resource groups do not provide an isolation boundary equivalent to multiple Alibaba Cloud accounts**, and the result must be marked **"simulation / account isolation not achieved"** rather than being presented as a completed multi-account landing zone.

## 3. Reference Architecture: Accounts and Roles

### 3.1. Recommended Minimal Design for an Enterprise

~~~mermaid
flowchart TB
    ORG["Resource Directory<br/>Management Account<br/>runs no business workloads"]
    ROOT["Root folder"]
    PLATFORM["Folder: Platform / Governance"]
    APP["Folder: Workloads"]
    AUDIT["Member: audit-logs<br/>ActionTrail / log storage"]
    DEV["Member: sandbox-dev<br/>learning + dev/test"]
    PROD["Member: prod<br/>expand after acceptance"]
    SSO["CloudSSO / RAM federated roles<br/>short-lived access"]
    FIN["Expenses and Costs<br/>Budget + Tags + Cost Analysis"]
    TRAIL["Multi-account ActionTrail<br/>management events"]
    ORG --> ROOT
    ROOT --> PLATFORM
    ROOT --> APP
    PLATFORM --> AUDIT
    APP --> DEV
    APP -.->|"optional later"| PROD
    SSO -.-> DEV
    SSO -.-> AUDIT
    FIN -.->|"account/product budgets"| DEV
    FIN -.-> AUDIT
    TRAIL -.->|"delivery logs"| AUDIT
~~~

**The bare minimum to start** can be a management account plus one sandbox member. **The recommended setup in the capstone** adds a dedicated audit/logging member to separate log access paths and log lifecycle from workloads. The **prod member** is a future design target; **there is no need to create a production account during the lab** if the enterprise has not approved it.

In practice, **Resource Directory** manages accounts in a folder hierarchy. **RAM** determines permissions inside each account. **CloudSSO** (if enabled and authorized by the organization) lets you assign access configurations to users/groups per member account. **Budget Management** is a spend-tracking mechanism; it does not configure resources or automatically lock all APIs when a budget is exceeded.

### 3.2. Distinguishing Four Commonly Confused Concepts

| Concept | Subject | What It Is Used For | What It Does Not Replace |
| --- | --- | --- | --- |
| **Management account** | Account managing the Resource Directory | Structuring folders/members, trusted services, and governance | Should not run daily production applications |
| **Member account / Resource account** | Account isolating workloads or functions | VPC/ECS/OSS, RAM roles, auditing, scoped budgets | Not a RAM user |
| **Resource group** | Logical grouping of resources **within one account** | Management, RAM scoping where supported, inventory | Does not provide account isolation |
| **RAM user / role** | Principal used to log in or call APIs | Authorization, sessions via STS, audit actor | Does not own resources like an Alibaba Cloud account |

Alibaba Cloud documentation distinguishes between a **resource account** created inside Resource Directory and an existing **cloud account** invited to join. A resource account created by the directory has **root user login disabled**, which reduces risk; an existing cloud account has different ownership characteristics and rules. Do not attempt to log in as root to a resource account like a typical standalone account.

### 3.3. Choosing a Safe Management Account

According to Resource Directory documentation updated in 2026:

- Only an eligible **Alibaba Cloud enterprise account** can enable Resource Directory; personal accounts are not supported. Beyond account type, a security contact and a status of not belonging to another directory are required.
- If an existing account is **already running workloads**, consider **creating a dedicated management account** following the official procedure instead of directly using a production account for organization governance.
- There is only **one management account** per Resource Directory. Because it holds organization-level administrative authority, it requires MFA, clear ownership, and a break-glass plan.
- **Do not** disable Resource Directory just to "clean up a lab"; this is a high-impact operation with strict preconditions and is not easily reversible.

## 4. Organization Design and Governance Boundaries

### 4.1. Account/Folder Naming Conventions

| Tier | Example Name | Owner | Constraints |
| --- | --- | --- | --- |
| Management | `org-management` | Cloud platform lead | Does not run application workloads |
| Folder | `platform-governance` | Platform + security | Contains the audit/log member |
| Member | `audit-logs` | Security / auditor | Log write permissions and log read permissions are separated |
| Folder | `workloads` | Platform | Contains sandbox/dev and later prod |
| Member | `sandbox-dev` | Dev lead + FinOps | Permissions and budget aligned with learning goals |
| Optional member | `prod-commerce` | App owner | Created only when production controls are in place |

An account name is only an administrative label, not a security identifier. The **Account ID** retrieved from the API/console is the identifier that must be recorded in tickets, permissions, and budgets. Use placeholder IDs only in sample documentation.

### 4.2. Isolate by Account, Not by Tag

In `sandbox-dev`, an engineer may be authorized to create experimental resources within scope. The `audit-logs` account has no reason to receive ECS administration permissions for the sandbox. If developers need to view logs, grant a **read-only role scoped to an approved audit system or Logstore**, not permissions capable of deleting audit logs.

A **tag** is metadata for cost/governance classification. Simply attaching `environment=prod` while an ECS instance still sits in the sandbox with a broad RAM policy does not create an account-level protection boundary. A **resource group** can help narrow permissions where supported by a service, but it likewise does not turn one account into multiple independent accounts.

### 4.3. Separation of Operational Duties

| Activity | Requester | Approver | Executor |
| --- | --- | --- | --- |
| Create member account | Platform | Cloud governance/finance | Org administrator |
| Create privileged role/policy | Team owner | Security/IAM owner | IAM administrator |
| Modify production resource | Dev / SRE | Change approver | Workload deploy role |
| Modify budget/alerts | Team + Finance | FinOps lead | Billing/Budget admin |
| Read investigative logs | Incident lead | Security per data classification | Auditor/read-only |
| Change retention / delete logs | Security/governance | Compliance + authorized person | Separate audited operator |

In a small team, one person may wear multiple hats, but tickets must still record **which role was used** and who approved the change. Do not use the management account or Alibaba Cloud account owner for every task simply for "convenience."

## 5. RAM: Designing Permissions Before Creating Identities

### 5.1. RAM User, RAM Group, RAM Role

**Resource Access Management (RAM)** manages identities and permissions in Alibaba Cloud:

- **RAM user:** represents a person or use case needing a long-lived identity; has no permissions by default. Console access requires MFA per policy.
- **RAM group:** groups RAM users with the same role to manage permissions; not a new cloud account.
- **RAM role:** an identity without long-lived AccessKeys or passwords, assumed by a trusted principal to obtain **STS temporary credentials**. It has a **trust policy** (who can assume it) and a **permission policy** (what it can do after assuming).
- **Service-linked role:** a role used by an Alibaba Cloud service for a specific integration; should not be confused with custom roles built for user privilege escalation.

**Prefer** CloudSSO/federation or assume-role for humans and workloads, avoiding embedding long-lived AccessKeys in source code, CI logs, Git, or container images. For ECS, use an **instance RAM role**; for ACK, evaluate RRSA/Workload Identity by edition; for external CI pipelines, consider STS/OIDC where supported. Do not issue an AccessKey just to run a single check command.

### 5.2. Least-Privilege Access Matrix

| Principal / Group | Management Account | Audit Account | Sandbox Account | Privileges |
| --- | --- | --- | --- | --- |
| `Org-Admin` | Org administration with MFA/approval | No plaintext log read by default | Does not operate apps daily | Create members/folders, configure trust |
| `IAM-Security` | Configure baseline when needed | View posture, policies, and audit metadata | Review RAM/control policies | Does not modify business resources by default |
| `Audit-Reader` | View permitted audit records | Read trails/logs within scope | No write/delete | Read-only |
| `Sandbox-Developer` | **Denied** | **Denied** | Read + deploy approved lab resources | Cannot modify RAM/billing/organization |
| `Sandbox-ReadOnly` | **Denied** | **Denied** | `Describe/List/Get` within scope only | No create/modify/delete |
| `Budget-Owner` | View relevant reports | View approved audit charges | Set/view budget per permissions | No ECS/OSS permissions solely from owning the budget |
| `Break-Glass` | Incident use only | Time-bound emergency access | Emergency recovery permissions | MFA, time-boxed, audited, reviewed |

**Test point:** a Dev principal being able to view resources in the sandbox must not imply that Dev is allowed to access the management account or reset billing. Permission reviews must be performed per account and per region.

### 5.3. Sample Read-Only Custom RAM Policy

The JSON example below permits **two list operations**; it grants no permission to create ECS instances, modify policies, delete OSS objects, or adjust budgets. This is an **illustrative policy** for the sandbox, not a full console read-only permission set:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "vpc:DescribeVpcs"
      ],
      "Resource": "*"
    }
  ]
}
~~~

`Describe/List` APIs may only support `Resource:"*"` or require specific action/resource granularity; verify in the **RAM authorization reference** before expanding. This policy **does not** grant default access to information in other accounts, because each account maintains its own authorization and trust configuration.

When deployment permissions are needed, **do not** replace the policy above with `"*": "*"` or attach unrestricted `AdministratorAccess`. Instead, list the actual workflows and APIs, resource ARNs, tag/resource group conditions where supported by the product, quotas, and require approval for `ram:*`/`bss:*`/resource deletion. Run positive and negative tests before handing over permissions.

### 5.4. Deny-by-Default and Privilege Escalation Paths

RAM enforces **deny-by-default** and **explicit Deny overrides Allow**. For a role that only has ECS describe permissions and no Allow to create ECS instances, an `ecs:RunInstances` request will be denied. However, if that role has **AttachPolicy**, **CreateRole**, or permission to assume a higher-privileged role via an overly broad trust policy, it can still escalate privileges; therefore, you must review **paths that create or modify permissions and trust**, not only direct ECS actions.

A role has two distinct layers:

1. **Trust policy** determines **who is allowed to assume** the role (account/role/service/federation, optionally with conditions).
2. **Permission policy** determines **which APIs can be called after assuming**.

Never write a "very tight" permission policy while leaving the trust policy open for **any principal** to assume; conversely, do not treat a strong trust policy as a substitute for a tight permission policy.

## 6. CloudSSO and Multi-Account Access Mechanisms

### 6.1. When to Use CloudSSO?

When **Resource Directory** is enabled, **CloudSSO** centralizes identities and assigns **Access Configurations** to each member account. An access configuration defines **session duration, policies, and permissions upon entering an account**. During provisioning, CloudSSO creates/configures the corresponding IAM resources inside the member account so users/groups access it via a role.

Flow:

~~~mermaid
sequenceDiagram
    participant User as User
    participant SSO as CloudSSO
    participant RD as Resource Directory
    participant RAM as RAM Role in Member
    participant ECS as ECS/VPC API
    User->>SSO: Sign in + MFA/IdP per config
    SSO->>RD: Check assigned accounts
    RD-->>SSO: sandbox-dev in scope
    SSO->>RAM: Access assignment / role session
    RAM-->>User: Session and temporary credentials
    User->>ECS: DescribeInstances via role
    ECS-->>User: Result or AccessDenied
~~~

This diagram is a **logical model**; exact provisioning details, protocols, and identity source settings depend on the CloudSSO version. Users in the directory do not automatically gain access to every account; explicit **access assignments** and provisioned permissions are required.

### 6.2. Hands-On Role Assignment via Access Assignment

1. Confirm whether the organization uses CloudSSO or existing IAM federation; avoid creating duplicate identity stores.
2. Create/use groups `lab-developers` and `audit-reviewers` per the IdP workflow.
3. Create access configurations `SandboxReadOnly` and `SandboxDeployer` with properly scoped policies.
4. Assign `lab-developers → SandboxReadOnly/SandboxDeployer → sandbox-dev`.
5. Assign `audit-reviewers → AuditReader → audit-logs`; do **not** assign this to sandbox deployers.
6. Log in through the user portal, inspect accounts, and run positive/negative checks.
7. Revoke one assignment and verify new access is removed; review active sessions against the configured session timeout.

In environments not yet using CloudSSO, you can use **cross-account RAM roles + STS** with strict trust policies, MFA for human identities, and equivalent permissions. Do not assume that having a RAM user in the management account grants automatic access to resources across all member accounts.

### 6.3. MFA and Break-Glass

- Enable/enforce MFA for the management account and RAM users with console access. Rules and supported MFA methods may differ among root users, RAM users, and CloudSSO/IdP.
- The **break-glass** account must have a designated owner, emergency access procedure, usage monitoring, securely stored passwords/credentials, and periodic MFA recovery drills.
- Restrict permissions to create long-lived AccessKeys, separate approvers from emergency-role users, and review the RAM Security Report to detect account owner AccessKeys or unused keys.
- Never write secrets, recovery codes, STS tokens, or real account numbers into artifacts meant for public sharing.

## 7. Resource Directory Control Policy Is a Guardrail, Not Access Permission

### 7.1. Purpose of Control Policies

A **Control Policy** sets an **upper boundary** on the APIs that RAM principals in **member accounts** are allowed to execute. It **does not grant permissions by itself**. After a request passes the Resource Directory policy, it still requires a RAM **Allow** and must not be blocked by an explicit Deny.

According to Control Policy documentation in 2026:

- When the feature is enabled, the system automatically attaches the **`FullAliyunAccess`** policy to folders and members; this policy **does not introduce any additional deny guardrail**.
- Custom policies apply across the folder/member tree via inheritance; test on a limited sandbox/member before rolling out broadly.
- Control Policies **do not apply to member account owners or management account principals**, and have exemptions for service-linked roles. Therefore, they are **not the sole control** for protecting the organization root.
- A mis-scoped custom Deny can block running services, agents, or automation needing administrative calls. Policy testing, an exception process, and a rollback plan are required.

### 7.2. Choosing a Verifiable Guardrail

Suppose governance wants to **prevent developers from deleting audit trails in the sandbox**. Instead of immediately attaching a broad policy at Root:

1. Identify the specific ActionTrail APIs and verify whether Control Policy supports that service.
2. Read the policy element/action/condition documentation; identify any service roles requiring exemption.
3. Draft a candidate policy in a review document; do not attach it to production.
4. Attach the test policy in **sandbox** (if approved) and test with accounts that both have and lack the corresponding RAM Allow.
5. Prove that the prohibited action is **denied** while essential workflows continue working.
6. Record the request ID, policy version, timestamp, and rollout or rollback decision.

**The capstone does not require enforcing a live Deny guardrail** if no completely isolated test environment exists. Writing the candidate policy, impact matrix, and **test plan** remains a valid deliverable when only a lab account is available.

## 8. Budgets: Proactive Alerts, Not a Billing Kill Switch

### 8.1. Separating Billing Owner, Budget Scope, and Workload Owner

**Expenses and Costs → Budget Management** lets you create a **Cost Budget** over a period (monthly/quarterly/yearly) and scope such as account, product, or supported dimensions. The person with billing/budget permissions may differ from the person operating cloud resources.

Before creating a budget, clarify:

- Which account actually **incurs charges** and who is the **paying entity**?
- Who has permission to view bills/costs for each member and who can create budgets? **Resource Directory membership does not automatically guarantee that all accounts share the same payer or financial relationship**.
- Does the forecast include ECS, disks/snapshots, OSS, bandwidth, NAT/EIP, SLS, ActionTrail delivery, KMS, and cross-region data transfer?
- Should comparisons use **actual, amortized, or payable amount**; scoped cost tables may differ from the final invoice.
- Who receives alerts via Message Center/email, and who has authority to act to reduce spend?

A **budget alert** only sends notifications based on billing data. It **does not automatically stop ECS/OSS** or lock payments when thresholds are crossed. Never label a 100% threshold a "hard cap" without an approved orchestration mechanism and separate technical guardrails.

### 8.2. Designing a Minimal Budget

| Field | Example Value | Rule |
| --- | --- | --- |
| Budget Name | `sandbox-monthly-cost` | Unique, clearly indicates account/env |
| Budget Type | **Cost Budget** | Do not pick Savings Plan coverage budget for a USD target |
| Period | Monthly | Matches the approved budget cycle |
| Currency | Per billing account | Verify display currency |
| Scope | `sandbox-dev` account, lab products | Verify filters and view permissions |
| Monthly Amount | **USD 60 (hypothetical)** | Includes buffer; not a price quote |
| Alert 1 | 50% = USD 30 | Informational; workload owner checks usage |
| Alert 2 | 80% = USD 48 | Warning; review forecast and anomalous resources |
| Alert 3 | 100% = USD 60 | Escalate to finance/platform; stop non-essential work |
| Forecast Alert | Forecast reaches 100% if available | Early warning; do not treat forecast as finalized invoice |
| Recipients | Team owner + FinOps/on-call | Verify email, contact, and rotation |

The 50/80/100% thresholds are **illustrative values**. For a very small sandbox, absolute dollar amounts may matter more than percentages; for production, alerts must trigger early enough for the owner to take action.

### 8.3. Alert Latency and Financial Data Delay

According to Budget Management documentation updated in August 2026:

- You may need to **activate Budget Management** and wait for consumption data before using it; actual and forecasted reports have latency.
- Actual/forecasted costs in Cost Budget may appear at **T+2**.
- Alerts based on actual budget can be sent at **T+1 after crossing the threshold**, and each threshold notification follows the product's notification rules; it is not a second-by-second cost monitoring system.
- Newly configured alerts take effect according to the service time zone (for example, the UTC+8 cutoff noted in documentation); check the date and time when scheduling acceptance testing.

**Implication:** Budget Management must be combined with **ECS quotas/Auto Scaling limits, job TTLs, resource cleanup, and technical alerts**. If a developer spins up 100 ECS instances in a few minutes, waiting for a budget email will **not** contain the financial damage. That is why least privilege and approval workflows come before budgets.

### 8.4. Sample Runbook for Exceeding 80%

1. Verify whether the alert is **actual, forecast, or cumulative**; record the budget ID, account scope, period, and timestamp.
2. Open **Cost Analysis/Bill Details** and break down spend by account, service, region, tags, and incurrence date.
3. Compare against the list of approved deployments/experiments; inspect **ECS instance-hours, EIPs, NAT, disks, snapshots, OSS, and log ingestion**.
4. Coordinate with the owner to stop/release **non-essential resources** via proper procedures; do not delete backups/audits or shut down production over an unverified forecast.
5. If spend is legitimate, submit a **budget exception/change request** recording the forecasted amount and approver.
6. Update the forecast, owner, next check time, and outcome; do not silently raise the budget just to make the alert disappear.

## 9. Hands-On Budget Estimation Example

### 9.1. Breaking Down Hypothetical Costs by Billing Item

Suppose the capstone runs only one small ECS instance billed hourly (not 24/7), one small data disk, OSS for lab artifacts, and low-volume logging. The table below uses **self-chosen unit rates to illustrate the calculation, not Alibaba Cloud pricing**.

| Component | Hypothetical Monthly Usage | Hypothetical Unit Rate | Estimate |
| --- | ---: | ---: | ---: |
| Pay-as-you-go ECS compute | 1 ECS × 8 hours/day × 22 days = **176 instance-hours** | USD 0.12/hour | **USD 21.12** |
| Cloud disk | 40 GiB for 1 month | USD 0.10/GiB-month | **USD 4.00** |
| OSS storage | 10 GiB for 1 month | USD 0.025/GiB-month | **USD 0.25** |
| OSS requests and lab traffic | Small volume | Total estimate | **USD 3.00** |
| SLS/ActionTrail delivery | Low log volume | Total estimate | **USD 5.00** |
| Snapshots / unforeseen costs | As needed | Reserve | **USD 6.00** |
| **Baseline total** | | | **USD 39.37** |

Add a **25% buffer** for unexpected usage:

~~~text
Estimated monthly baseline = 21.12 + 4 + 0.25 + 3 + 5 + 6
                           = 39.37 USD
Buffer                     = 39.37 × 25% = 9.8425 USD
Estimated with buffer      = 49.2125 USD ≈ 49.21 USD
Proposed monthly budget    = 60 USD  (approved by Finance)
~~~

**Do not treat USD 60 as a guaranteed maximum payable amount**; billing can rise due to other resources created, network egress, managed services, trial expiration, or invoice latency. This table helps learners explain **why a budget and thresholds were chosen**, not make real hardware procurement decisions.

### 9.2. Two Stress Scenarios

| Scenario | Estimated Increase | Signal / Action |
| --- | --- | --- |
| Forgetting to stop ECS 24/7 for 30 days | From 176 to 720 hours: extra **544 × 0.12 = USD 65.28** | Check lifetime/TTL; use an approved scheduled stop script |
| Enabling NAT/EIP and traffic or SLS log growth | Hourly and volume charges absent from baseline | Review estimates/cost reports; block out-of-scope changes |

If the ECS instance runs all month, compute alone increases from USD 21.12 to **USD 86.40**, exceeding the USD 60 budget before adding disk, logs, or traffic. **A budget does not stop ECS automatically**; you need identity controls, quotas, automation, and accountable owners.

## 10. Tags, Resource Groups, and Cost Allocation

### 10.1. Standardized Tag Set

Use the following tags across supported services:

| Key | Example Value | Purpose |
| --- | --- | --- |
| `environment` | `sandbox` / `production` | Distinguish environments |
| `service` | `java-shop` | Attribute costs by application |
| `owner` | `platform-training` | Identify point of contact |
| `cost-center` | `engineering-learning` | Financial allocation |
| `managed-by` | `terraform` / `manual-approved` | Identify configuration source |
| `expires-on` | `2026-12-15` | Reminder to clean up temporary resources |
| `data-class` | `test-synthetic` | Data classification |

Never put **passwords, sensitive personal emails, tokens, or customer data** into tags. Add the `data-class` tag solely for governance; tags themselves **do not encrypt data or restrict access**.

### 10.2. Enabling Cost Allocation Tags

Attaching tags to an ECS instance does not automatically make them appear in Cost Analysis. Per Alibaba Cloud documentation:

1. Create/attach tags on supported services and resources.
2. **Enable Cost Allocation Tags** in Expenses and Costs under an authorized account/billing role.
3. Wait for data synchronization and verify that tags appear in Cost Analysis/Bill Details.
4. Reconcile **untagged spend** and shared charges, and design allocation rules when tags are missing at the source.

Tag/cost data can **lag by up to about 24 hours** according to documentation, and tags are not supported for every resource or billing item. In the capstone, learners must state the coverage percentage and list of exceptions rather than claiming "all costs are tagged" without verification.

### 10.3. Resource Groups and Ownership

In the `sandbox-dev` account, create a resource group such as `rg-java-shop-lab` to organize lab resources and act as an authorization scope **where supported by APIs**. Record the **resource group ID** in the inventory. Some resources (or services) do not support resource groups or cannot scope every API by group; therefore, the requirement **"only operate within this group"** must be verified through RAM policies and negative testing.

## 11. Minimal Auditing and Observability

### 11.1. ActionTrail

**ActionTrail** records supported API management events across the console, SDK, and OpenAPI. Per 2026 documentation, management events can be queried by default for **90 days**; retaining them longer requires creating a **trail** that delivers events to **OSS or SLS** using the appropriate mode.

When using Resource Directory, you can create a **multi-account trail** from the management account or an authorized delegated administrator to deliver **member management events** to a centralized store. If multi-account trails are unavailable, each account needs a **single-account trail** or an equivalent auditing plan. **Data events** (for example, operations on specific objects) are **not collected completely by default**; they must be enabled/configured per service and requirement, weighing potentially large log costs.

| Event to Audit | Expected Evidence |
| --- | --- |
| Create/modify RAM policy/role | Actor/ARN, request ID, timestamp, action, target |
| Create ECS or modify Security Group | API event + resource ID, change ticket |
| Modify budget/billing settings | History/notification per supported feature and approval |
| Create/move member in Resource Directory | Supported Organization history / Audit event |
| Access sensitive data | Object/data logs if enabled and appropriate; not automatically present in management trail |
| Modify or stop trail | Alert event/notification and auditor permissions |

**Separation of privileges:** an operator who can create ECS instances must not be able to delete the audit log destination. Set appropriate retention, access policies, KMS encryption, and cost alerts; do not turn on unbounded verbose data logging simply on the assumption that "more logs are always better."

### 11.2. Small Controls That Matter

- **CloudMonitor:** CPU/ECS and resource alerts if a workload is actually deployed.
- **Security Center / Cloud Config (depending on edition):** posture checks and configuration violations by region and support scope.
- **MFA + IAM review:** inspect new principals, role trusts, and long-unused AccessKeys.
- **Contacts / on-call:** budget and security alert emails must be verified, with someone on call per schedule.
- **Cost / permission snapshot:** store decision records, policy versions, budget IDs, and test results in a protected repository.

For a capstone that configures governance **without running ECS**, auditing can be tested using a low-impact permitted read/administrative action rather than intentionally causing an outage or large bill.

## 12. Minimal Network Baseline: Build Only What Is Truly Needed

A landing zone with accounts, RAM, and budgets **does not require running virtual machines or a NAT Gateway**. If an instructor requires a small workload to demonstrate permissions:

1. Select **one approved region**; document the rationale regarding data residency, cost, and quotas.
2. Create one **VPC and vSwitch** in `sandbox-dev` with a non-overlapping IP plan; do not build hub-and-spoke networking in the baseline exercise.
3. Create a sample Security Group with **deny-by-default** inbound rules, opening only required ports to the **exact source CIDR**; never open SSH/RDP to `0.0.0.0/0` as a normal configuration.
4. Do not create EIPs, NAT Gateways, ALBs, RDS, or ECS instances without budget and time to clean them up. Depending on the billing item, these products can incur charges **even with zero traffic**.
5. Use an instance RAM role when running SDKs instead of embedding AccessKeys on the host; retain logs and tags per the baseline.
6. If real resources must be deployed, establish **TTLs, owners, release runbooks, snapshot/retention policies**, and cost monitoring.

A neat VPC diagram does not compensate for `AdministratorAccess` permissions or budget alerts sent to the wrong email. Conversely, strict IAM with an overly permissive Security Group still introduces risk. The capstone only requires **minimum acceptable controls**, not building a full production network.

## 13. Gate-by-Gate Capstone Implementation Runbook

### Gate 0 — Approval and Prerequisite Check

Before modifying cloud resources:

- [ ] Authorized lab account/organization and designated approver are confirmed.
- [ ] Resource Directory eligibility (enterprise account, contact, not in another directory) is verified.
- [ ] Billing/finance owner and maximum budget exist **per process**, without confusing budget alerts with a hard cap.
- [ ] Existing accounts, regions, resource IDs, and resources that **must not be touched** are listed.
- [ ] **Multi-account** or **single-account simulation** mode is selected, with limitations documented if simulating.
- [ ] Rollback plan, on-call coverage, and lab end date are defined.

If authorization to create members or billing permissions is missing, **halt live cloud execution** and complete the assignment with the design, candidate policies, and test plan. Never borrow root credentials or spin up a new billing account to bypass restrictions.

### Gate 1 — Account Structure and Resource Directory

For an approved enterprise setup:

1. Check whether the existing management account runs workloads; use the dedicated management account approach when appropriate.
2. Enable/use Resource Directory per official guidance; do not enable a second directory.
3. Create `platform-governance` and `workloads` folders as needed.
4. Create the `sandbox-dev` member, and `audit-logs` member if approved in scope.
5. Record AccountId, account name, folder, owner, contact, and purpose in the inventory.
6. Verify required platform admin roles are created through the proper mechanism; do not access resource accounts via root login.

**Evidence:** tree diagram, sanitized AccountIds for sharing, screenshots/excerpts of folder configuration, and owner table.

### Gate 2 — Identity and RAM Baseline

1. Secure the management account: MFA, owner, recovery/break-glass, no root AccessKeys.
2. Design groups `PlatformAdmin`, `SandboxDeveloper`, `SandboxReadOnly`, `AuditReader`, and `BudgetOwner`.
3. With CloudSSO, create access configs and assign groups to the **correct members**; without SSO, create tightly scoped RAM roles/trusts and use STS.
4. Apply least-privilege policies; do not attach broad `AdministratorAccess` to developers.
5. Run positive tests (list ECS/VPC in sandbox) and negative tests (cannot create resources if read-only; cannot access management/audit).
6. Save policy JSONs, role IDs, session duration, permission reviews, and request IDs; do not save tokens.

**Evidence:** allow/deny matrix by principal and account, STS caller identity output, and reviewed policy JSONs.

### Gate 3 — Guardrails and Tagging

1. Create the standard tag set `environment/service/owner/cost-center/expires-on`.
2. Create the lab resource group and tag approved resources.
3. If Resource Directory has Control Policy enabled, review the baseline and inheritance; do not attach an org-wide Deny before testing.
4. Configure checks for untagged resources and region/scope creation restrictions as supported.
5. Record controls that **cannot yet be automatically enforced** in the risk register.

**Evidence:** candidate/tested policies, resource inventory/tags, and exception list.

### Gate 4 — Budgets and Alerts

1. Open Expenses and Costs using a principal with **valid permissions**.
2. Activate Budget Management if unused; confirm the account has data and supported scope.
3. Select **Cost Budget, Monthly**, scoped to `sandbox-dev` with the appropriate account and products.
4. Enter the approved amount; configure 50%/80%/100% alerts or an appropriate cost forecast alert.
5. Verify Message Center/email contacts for the owner and finance, and check alert effective times.
6. Record budget ID, currency, time period, dimensions, and actions for each threshold.
7. Add technical/operational limits such as quotas, TTLs, and Auto Scaling max size when actually running workloads.

**Evidence:** saved budget and notification configuration, owners/recipients, and cost report or explicitly documented T+1/T+2 data latency status.

### Gate 5 — Audit and Acceptance

1. Enable/configure ActionTrail per scope; if using a multi-account trail, verify the audit member and approved log destination.
2. Confirm a recent management event is searchable within the ingestion window.
3. Verify the auditor **can read** logs while the sandbox developer **cannot delete** logs.
4. Collect positive/negative permission test results and budget alert settings.
5. Perform a cost/permission check **without intentionally generating spend**; do not "spend 80% of the budget" just to see if an email arrives.
6. Summarize known gaps, costs, expansion requirements, and sign-off approvers.

**Evidence:** event ID/actor/resource/action/timestamp, test checklist, budget ID, and decision record.

## 14. Sample CLI and Policies for Verification, Not Provisioning Scripts

### 14.1. Verifying the Active Principal via STS

In an environment using CLI v3 and organization-managed credential profiles:

~~~bash
# Read-only: verify CLI version and active credential profile.
aliyun version
aliyun sts get-caller-identity --profile sandbox-readonly

# A resource list call, if allowed by the RAM policy.
# Check plugin/endpoint syntax with --help if CLI changes.
aliyun ecs DescribeInstances --RegionId ap-southeast-1 \
  --profile sandbox-readonly
~~~

**Never enter AccessKeys in commands or export `aliyun configure` containing secrets into submissions**. If the organization uses CloudSSO, follow 2026 CLI documentation for the appropriate CloudSSO credential type; if using a RAM role, use **RamRoleArn/EcsRamRole** credential types to obtain and automatically refresh STS tokens as needed. Running `sts get-caller-identity` verifies the `AccountId`, `Arn`, and `IdentityType` of the current session; it **does not prove** that all other APIs are permitted.

### 14.2. Expected Test Results

~~~json
{
  "profile": "sandbox-readonly",
  "expectedAccount": "SANDBOX_ACCOUNT_ID",
  "expectedIdentityType": "AssumedRoleUser",
  "tests": [
    {
      "operation": "ecs:DescribeInstances",
      "expected": "ALLOW",
      "actual": "TO_VERIFY"
    },
    {
      "operation": "ecs:RunInstances",
      "expected": "DENY",
      "actual": "TO_VERIFY"
    },
    {
      "operation": "ram:AttachPolicy",
      "expected": "DENY",
      "actual": "TO_VERIFY"
    },
    {
      "operation": "audit:DeleteTrailOrLog",
      "expected": "DENY",
      "actual": "TO_VERIFY"
    }
  ]
}
~~~

This is a **self-defined test result schema for the learning team**, not Alibaba Cloud CLI output. `audit:DeleteTrailOrLog` is only a scenario label for policy verification, **not a real API action name**. For **negative tests**, prefer the **RAM permission policy analyzer/authorization check, API DryRun where genuinely supported**, or a sandbox account without critical data. **Do not call APIs to delete logs, delete accounts, or create costly resources just to prove they are denied.**

### 14.3. Budget Configuration Record

~~~yaml
# GOVERNANCE TEMPLATE. Not a CreateBudget API YAML payload.
landingZone: java-shop-lab
environment: sandbox
accountScope:
  management: MANAGEMENT_ACCOUNT_ID
  workload: SANDBOX_ACCOUNT_ID
  audit: AUDIT_ACCOUNT_ID_OPTIONAL
region: ap-southeast-1
cost:
  budgetId: BUDGET_ID_FROM_CONSOLE
  budgetType: COST
  period: MONTHLY
  currency: USD
  amount: 60
  isHardCap: false
  thresholds:
    - percent: 50
      owner: sandbox-service-owner
      action: review-usage
    - percent: 80
      owner: platform-and-finops
      action: investigate-anomaly-and-unapproved-resources
    - percent: 100
      owner: finance-approver
      action: approve-exception-or-stop-noncritical-workloads
  notificationRecipientsVerified: false
  billingLatencyReviewed: false
governance:
  requiredTags: [environment, service, owner, cost-center, expires-on]
  owner: team-platform
  reviewCadence: weekly-during-lab
audit:
  managementEventsCollected: false
  retentionReviewed: false
evidence:
  positiveAccessTest: NOT_RUN
  negativeAccessTest: NOT_RUN
~~~

Values marked `false` and `NOT_RUN` have **not passed acceptance** and must not be changed to `true` simply because a template was created. In an actual report, every field needs an evidence link, timestamp, and accountable owner.

## 15. Acceptance Testing with Clear Thresholds

### 15.1. Mandatory Test Suite

| ID | Item | Safe Verification Method | PASS Criterion |
| --- | --- | --- | --- |
| T01 | Account boundary | Inspect Resource Directory tree, account IDs, and owners | Management + sandbox member correct; audit per scope |
| T02 | Identity MFA | Review IAM/SSO policies and login evidence | Admin and privileged human identities have MFA as designed |
| T03 | Read-only allow | Assume sandbox-readonly, call `DescribeInstances` | Targets sandbox, reads permitted metadata |
| T04 | Read-only deny | Policy evaluation or suitable dry-run for create | Cannot create ECS or modify RAM/billing |
| T05 | Cross-account deny | Check CloudSSO assignments and trust permissions | Developer cannot access management/audit |
| T06 | Short-lived credentials | Inspect assumed-role identity and session expiry | No long-lived AKs for lab workloads |
| T07 | Tags / resource group | List resources and required tags | 100% of **tag-supporting lab resources** tagged properly |
| T08 | Cost budget | Review scope/amount/period/recipients | Example USD 60/month, 50/80/100 thresholds, verified contacts |
| T09 | Budget behavior | Based on docs/actual alert history, **do not spend to test** | Owner understands alert latency and that it is not a hard cap |
| T10 | Audit trail | Locate valid management event with timestamp | Actor/action/resource/request ID appear in the right scope |
| T11 | Guardrail | Review policy inheritance and candidate/approved tests | No unexpected Denies, no overly broad grants |
| T12 | Cleanup | Approved inventory and teardown runbook | Every resource has an owner, expiry, and release method |

**Do not mark a test PASS** based solely on a screenshot of a Create button without status and permission verification. If the billing system lacks data yet, record **PENDING: DATA_LATENCY** with the expected check date rather than substituting "0 USD proves the budget works."

### 15.2. Residual Risk Assessment

| Risk | Priority | Mitigation / Evidence |
| --- | --- | --- |
| Root/management account has absolute authority | Very High | MFA, credential custody, break-glass, no root AccessKeys |
| Developer grants themselves permissions | Very High | Restrict `ram:*`, trust policies, review privilege escalation paths |
| Delayed budget alerts | High | Quotas, TTLs, max instances, cost reviews, on-call owner |
| Cross-account access with overly broad trust | High | STS CallerIdentity and CloudSSO assignment tests |
| Audit logs deleted or undelivered | High | Trail delivery, retention, access separation, and event checks |
| Missing resource tags | Medium | Tag policy/Cloud Config where supported, inventory diff |
| Workload uses real personal data in lab | High | Synthetic test data, classification, least privilege |
| Lab cleanup affects shared resources | High | Scope by AccountId/resource IDs; never delete RD or logs |

## 16. Safe Rollback and Lab Cleanup Plan

### 16.1. What Does Rollback Mean Here?

Not every organization-level action can be easily "undone." In particular, **deleting resource accounts or disabling Resource Directory** carries strict conditions and broad impact, and must never be used as a default teardown step. In this capstone, rollback should target **lab configurations and resources**:

- Revoke assignments/roles created specifically for the lab after acceptance, ensuring admin access paths are not severed.
- Remove/archive candidate Control Policies only after impact review; do not alter the Root folder haphazardly.
- Stop/release ECS, EIPs, or NAT created **specifically for the lab** after verifying owner, backups, snapshots, and charges.
- Retain audit logs, budget decision records, and evidence per approved retention; do not delete learning/audit evidence just to zero out the bill.
- Budgets and resource groups may be kept as a baseline for subsequent labs if approved; avoid unnecessary destructive operations.

### 16.2. Teardown Checklist

~~~text
1. Export inventory of resources created by the lab (AccountId, RegionId, ResourceId).
2. Check if any production/shared resources are in scope -> if yes, stop.
3. Verify snapshots/backups/retention and any data still needed.
4. Approve the list of resources to release, executor, and execution time.
5. Release in dependency order; do not delete shared audits/logs/roles.
6. Check remaining billable resources: ECS disks, snapshots, EIPs, NAT, logstores.
7. Review Cost Analysis/Bill Details accounting for data latency to confirm.
8. Revoke unused lab permissions; preserve break-glass and valid admin access.
9. Archive results, budget status, and acceptance sign-offs.
~~~

**Do not automatically delete member accounts** in this runbook. If an enterprise has a policy for deleting a member account, that is a separate governance change requiring approval and checks for existing resources, billing obligations, backups, and downstream services.

## 17. Team Scenario: From Design to Acceptance

### 17.1. Hypothetical Context

The company **My Shop Learning** has a 4-person team preparing to migrate the Spring Boot application "Java Shop" to Alibaba Cloud. Initially, there is no clear account structure: everyone shares the owner account, developers have overly broad permissions, and test ECS instances are frequently left running.

**Governance requirements:**

- A protected organization management account, a dev sandbox, and an audit member if authorized to create one.
- Developers cannot modify RAM, Control Policies, billing, or audit trails.
- A sandbox budget of **USD 60/month**, with an owner and alert thresholds.
- A tag set identifying which team created ECS/OSS resources and when they expire.
- Audit evidence for at least one valid operation.
- No production RDS/ACK deployment in the capstone, to limit spend and blast radius.

### 17.2. Role-Based Task Division

| Person / Team | Responsibility | Deliverables |
| --- | --- | --- |
| Platform Lead | Account hierarchy and runbook | Diagram, AccountIds, owners, isolation plan |
| IAM/Security | RAM roles/CloudSSO, MFA, guardrail candidate | Policy JSONs, allow/deny matrix, trust review |
| FinOps | Cost estimate and Budget Management | Budget config, threshold recipients, cost assumptions |
| SRE/Auditor | ActionTrail, testing, evidence, and cleanup | Event IDs, test results, teardown checklist |

When one person wears multiple hats, establish **distinct role/session usage** and an independent reviewer for sensitive actions.

### 17.3. Sample Timeline

| Phase | Activities | Gate to Next Phase |
| --- | --- | --- |
| Session 1 | Verify eligibility, design architecture, budget baseline | Owner and finance approve scope |
| Session 2 | Organization + IAM/CloudSSO | T01–T06 complete or gaps documented |
| Session 3 | Tags/budget/audit | T07–T11 have evidence; billing latency status noted if no data yet |
| Session 4 | Failure scenario review, cleanup, presentation | T12 and acceptance report signed |

If only a single-account simulation is possible, the presentation must **explicitly state that multi-account T01 was not met**; RAM/budget/tag/audit sections can be completed in the lab account alongside an upgrade plan for when enterprise eligibility is met.

## 18. Grading Rubric and Final Deliverables

### 18.1. Required Submission Artifacts

| Sample Artifact | Minimum Content |
| --- | --- |
| `landing-zone-architecture.md` | Management/member/folder diagram, boundaries, region, and owners |
| `account-inventory.yml` | Masked/placeholder AccountIds, account types, scope, owner, cost |
| `iam-rbac-matrix.md` | Principals/groups/roles, trust/permissions, allow/deny tests |
| `ram-readonly-policy.json` | Versioned custom policy and rationale for chosen actions |
| `budget-plan.yml` | Amount, period, scope, thresholds, recipients, data latency |
| `tagging-and-cost-report.md` | Tag schema, untagged exceptions, allocation |
| `audit-evidence.md` | ActionTrail events and query method, retention, owner |
| `landing-zone-test-results.md` | T01–T12 with PASS/FAIL/PENDING and timestamps |
| `cleanup-runbook.md` | Resource list, dependencies, approval, and post-teardown evidence |
| `risk-register.md` | Gaps, impact level, owner, and remediation milestones |

These filenames are **learner lab outputs**, not instructions to generate new files while authoring this lesson.

### 18.2. 100-Point Scale

| Category | Weight | Criteria |
| --- | ---: | --- |
| Account/isolation design | **20** | Proper account boundaries, clear eligibility, no daily root usage |
| RAM/CloudSSO/least privilege | **25** | Clear trust + permissions, MFA, positive/negative tests |
| Budget & FinOps | **20** | Calculations, scope, thresholds/recipients, latency awareness |
| Audit and tagging | **15** | Event tracing, log retention, cost allocation coverage |
| Runbook and change safety | **10** | Go/no-go, data handling, rollback, scoped cleanup |
| Report, evidence, and presentation | **10** | Self-contained docs, IDs/timestamps, gaps, and decisions |
| **Total** | **100** | |

**Mandatory conditions independent of score:** never leak real credentials, never deploy without approval, never test deleting production/shared resources, never claim a budget is a hard cap, and never disguise a simulation as multi-account creation. Violating these conditions requires re-evaluating safety readiness before acceptance.

## 19. Self-Check Questions and Common Mistakes

### 19.1. Questions

1. Why does even a minimal landing zone need to separate the management account from workload accounts?
2. Can a resource group replace a member account in Resource Directory?
3. What are the differences among a RAM user, RAM group, RAM role, and CloudSSO access configuration?
4. Why is a role with a tight permission policy still dangerous if its trust policy is overly broad?
5. Does a Control Policy directly grant `ecs:RunInstances` to a RAM user? When does an explicit deny block an action?
6. Why is the default `FullAliyunAccess` attached after enabling Control Policy not yet a guardrail?
7. Why does a USD 60 budget with a 100% alert **not** guarantee the end-of-month bill stays under USD 60?
8. A resource already has the `cost-center` tag; why might the bill still not show the tag immediately?
9. How long are ActionTrail management events retained by default, and when is a multi-account trail needed?
10. Why shouldn't you create a production ECS instance using root credentials just to test policies?
11. If only a personal account is available, how should the capstone status be recorded to avoid misunderstanding?
12. When rolling back a sandbox that has created real resources, why should you **not delete Resource Directory**?

### 19.2. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Running all ECS/RDS in the management account | Larger blast radius and harder permission separation | Dedicated workload member account |
| Sharing root AccessKeys across the team | Exposes highest privileges; hard to audit actor | Protected root + RAM/STS |
| Granting `AdministratorAccess` to all developers | Ability to create/delete anything, privilege escalation | Custom least privilege, scoped/time-bound roles |
| Creating a role without reviewing its trust policy | Unintended principals can assume the role | Review both trust and attached permission policies |
| Attaching a Deny Control Policy at Root immediately | Can break multiple members/services | Test in sandbox, assess inheritance |
| Assuming Control Policy acts as an Allow grant | Resources still return AccessDenied | Separate RAM Allow + boundary check |
| Enabling a budget without verifying recipients | Alerts go unhandled | Verified recipients, escalation, test configuration |
| Believing a budget alert is a hard stop | Spend accumulates before email arrives | Quotas/TTLs/operational runbooks |
| Failing to enable cost allocation tags | Cannot attribute spend to teams | Enable and verify data after sync |
| Viewing only the default 90-day ActionTrail history | Loss of long-term audit history | Trail to OSS/SLS with proper retention |
| Marking PASS before billing data arrives | Acceptance lacks evidence | PENDING + T+1/T+2 check milestone |
| Cleaning up the lab by deleting logs/members | Loss of evidence, compliance risk | Cleanup by resource ID with approval |

## 20. Official Alibaba Cloud Documentation

Before deploying outside a learning environment, verify **account eligibility, region, edition, UI, APIs, and billing rules** at execution time:

1. [Resource Directory — Enable a resource directory](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/enable-a-resource-directory) — enterprise eligibility, choosing a management account.
2. [Resource Directory — Create a member](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/create-a-member) — resource accounts and quotas.
3. [Resource Directory — Account and user types](https://www.alibabacloud.com/help/en/resource-management/resource-directory/support/what-are-the-differences-between-a-management-account-a-member-a-resource-account-an-alibaba-cloud-account-a-root-user-and-a-ram-user) — management/member/RAM.
4. [Resource Directory — Overview of Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview) — boundaries, inheritance, exceptions.
5. [Resource Directory — Enable Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/enable-the-control-policy-feature) — default `FullAliyunAccess`.
6. [RAM — What is RAM?](https://www.alibabacloud.com/help/en/ram/product-overview/what-is-ram) — users, groups, roles, authorization.
7. [RAM — Best practices for identity and access management](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control) — MFA, least privilege, credentials.
8. [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) — STS, trust policies, and permissions.
9. [RAM — Policy overview](https://www.alibabacloud.com/help/en/ram/policy-overview) — deny by default, explicit Deny.
10. [RAM — MFA methods and recommendations](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-multi-factor-authentication).
11. [CloudSSO — Multi-account access assignments](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-2).
12. [CloudSSO — Assign access to member account](https://www.alibabacloud.com/help/en/cloudsso/user-guide/assign-access-permissions-on-the-accounts-in-a-resource-directory).
13. [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — cost budgets, alerts, and data latency.
14. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label).
15. [Resource Management — Allocate costs with tags](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs).
16. [ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — events, trails, 90 days, and data events.
17. [ActionTrail — Multi-account trails](https://www.alibabacloud.com/help/en/actiontrail/user-guide/overview-2).
18. [Alibaba Cloud CLI — Configure identity credentials](https://www.alibabacloud.com/help/en/cli/configure-credentials/) — CallerIdentity and temporary credentials.
19. [Alibaba Cloud CLI — CloudSSO login](https://www.alibabacloud.com/help/en/cloudsso/user-guide/use-alibaba-cloud-cli-to-access-cloudsso-and-alibaba-cloud-resources).

**Expected outcome:** learners must demonstrate a landing zone with clear boundaries: **organization/account ownership → RAM/CloudSSO authorization → least-privilege positive/negative tests → cost budget and alert recipients → resource tagging/auditing → runbooks, cleanup, and owners**. The project succeeds when **technical evidence and operational controls are verified**, not simply because enough accounts were created or screenshots were taken.
