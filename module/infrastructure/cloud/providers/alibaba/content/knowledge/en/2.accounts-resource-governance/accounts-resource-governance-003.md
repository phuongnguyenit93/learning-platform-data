# Resource Directory and Multi-Account Organization on Alibaba Cloud

## 1. Context and Objectives

When an application on Alibaba Cloud grows from a test environment into a system with multiple teams, multiple environments, and compliance requirements, placing all ECS, VPC, OSS, databases, access keys, and logs inside **a single account** increases the blast radius of any incident. One overly broad permission assignment or a misconfiguration can simultaneously affect both development and production environments.

**Resource Directory** belongs to Alibaba Cloud's resource governance service suite and enables organizing multiple Alibaba Cloud accounts into a unified governance structure. Each member account remains a resource management and access control boundary; folders and organization-level policies help enterprises apply consistent shared rules.

After this lesson, learners can:

- Distinguish between a management account, member account, folder, Resource Directory, Resource Group, and RAM.
- Design a multi-account structure by environment, system, and operational responsibility.
- Understand how RAM access permissions, CloudSSO, and organization-level control policies work together.
- Establish procedures for creating or inviting accounts, applying baseline governance, auditing, and allocating costs.
- Identify risks when moving accounts between folders, scaling the organization, or removing an account from the organization.

Within the **CLOUD_PROVIDERS_ALIBABA** module, Resource Directory is the organizational layer needed before designing secure and scalable infrastructure across VPC, ECS, OSS, databases, containers, serverless, and event-driven systems. Resource Directory does not directly replace those services; it defines **which account owns and operates** each group of resources.

## 2. Why Use a Multi-Account Model?

Consider a company with an ordering application, an analytics system, and a development team. If everything resides in one account, administrative permissions, quotas, bills, and logs across systems often get mixed together. Separating accounts along **trust and responsibility boundaries** yields the following benefits:

| Need | How multiple accounts help | What still must be configured separately |
| --- | --- | --- |
| Separate production and testing | Production has a dedicated account, reducing risk of accidental operations from Dev/Test | RAM, deployment policies, data protection, and networking |
| Team permission scoping | Assign access per account that each team is responsible for | CloudSSO/RAM and permission approval workflows |
| Risk control | Apply organizational policies to groups of accounts | Per-service security configuration, monitoring, and incident response |
| Cost tracking | Costs can be analyzed by account, environment, or system | Billing configuration, budgets, tags, and reporting |
| Centralized auditing | Logs and configuration states can be collected from multiple accounts | ActionTrail, Cloud Config, Log Service setup, and access controls |
| Scaling teams/systems | Create new accounts following consistent standards | Provisioning automation and compliance checks |

**Note:** Simply having more accounts does not automatically create security. Every new account needs an owner, access policies, logging, a budget, and an incident response procedure. Split out an additional account only when there is a clear reason regarding environment, data, permissions, resource limits, or operational responsibility.

## 3. Core Concepts

| Concept | Role and scope |
| --- | --- |
| **Resource Directory** | Organizes accounts into a directory tree for centralized governance. |
| **Management Account** | Account used to enable and manage Resource Directory, folder structure, membership, and supported governance capabilities. Should be restricted from routine workloads. |
| **Root Folder** | Root point of the directory tree in Resource Directory. This is an organizational object, not a root account or root user. |
| **Folder** | Logical grouping that can contain subfolders and member accounts; enables hierarchical governance by unit, environment, or system type. |
| **Member Account** | Account participating in Resource Directory that owns its own cloud resources. |
| **Resource Account** | Type of member account created through the Resource Directory mechanism; login, identity, and billing management depend on Alibaba Cloud's supported model and configuration. |
| **Invited Account** | Existing Alibaba Cloud account invited to and accepting membership in the organization. Ownership, configuration, and billing must be reviewed before bringing it under shared governance. |
| **Control Policy** | Restricts the scope of actions that can be granted to member accounts via organization-level policies. **Does not grant permissions** to users on its own. |
| **RAM** (Resource Access Management) | Manages identities, roles, policies, and resource operation permissions within an account context. |
| **CloudSSO** | Supports multi-account access management from a central point and can integrate with an enterprise identity provider. |
| **Resource Group** | Groups resources *within a single account* to organize permissions and operations; not a Resource Directory folder. |
| **Tag** | Metadata attached to resources for classification, search, automation, and cost analysis. |

Three levels must be distinguished:

1. **Resource Directory / Folder** answers: *Which governance unit does this account belong to?*
2. **Alibaba Cloud Account** answers: *Which account owns the resources and permission boundary?*
3. **Resource Group / Tag** answers: *How are resources inside the account grouped by application, team, or cost center?*

Placing an ECS instance into another Resource Group does **not** move the ECS to another account. Similarly, moving an account between two Folders in Resource Directory does **not** automatically move that account's ECS, OSS, RDS, or VPC resources.

## 4. Enterprise Reference Architecture

Suppose an enterprise operates an ordering application and needs to separate production, testing, and shared services:

```text
Management Account (Resource Directory administration)
    |
    +-- Resource Directory
          |
          +-- Root Folder
                |
                +-- Security
                |     +-- audit-logs-account
                |     +-- security-ops-account
                |
                +-- Shared-Services
                |     +-- shared-network-account
                |     +-- shared-tooling-account
                |
                +-- Production
                |     +-- prod-orders-account
                |     +-- prod-payments-account
                |
                +-- NonProduction
                |     +-- dev-test-account
                |
                +-- Sandbox
                      +-- lab-account
```

This is a **logical diagram**, not a network tree or routing topology. Accounts can run resources across multiple Regions as needed; placing accounts in the same Folder does not create network connectivity, does not grant cross-account read permissions, and does not automatically merge bills.

| Account | Responsible person/team | Purpose | Key controls |
| --- | --- | --- | --- |
| Management | Platform governance team | Manage organizational structure, membership, policies | MFA, least privilege, very few admin accounts |
| Audit Logs | Audit/security team | Store action trails and centralized logs | Log ingestion rights, delete restrictions, and retention period |
| Security Ops | Security team | Aggregate alerts, check configurations | Controlled cross-account read permissions |
| Shared Network | Network/platform team | Manage shared network resources or connectivity when needed | CIDRs, routes, intentional network sharing |
| Production | Application operations team | Live ECS, ACK, OSS, RDS, and application services | Controlled deployments, backups, restricted privileges |
| NonProduction | Development/QA team | Build and test systems | Separate budget, resource TTL, appropriate permissions |
| Sandbox | Learners/experimentation team | Test features, run labs | Quotas, budget, short lifecycle, no real customer data |

There is no single folder structure that fits every enterprise. A large organization may prioritize grouping by business unit before environment; a smaller organization may need only `Security`, `Production`, and `NonProduction`. The key criteria are **who owns the resources, what security requirements differ, and what the blast radius is if an error occurs**.

## 5. Account Design and Governance Principles

### 5.1. Choosing Account Boundaries

Separate into distinct accounts whenever at least one significant need arises: Production needs stricter protection than Dev; sensitive data has dedicated custodians; systems have independent on-call teams; budgets and bills require clear accountability; or workloads have quotas or operational risks that need isolation.

A pragmatic rule is: **create accounts for governance boundaries, and use Resource Groups and Tags to subdivide inside them**. There is no need to create a new account just for adding a small microservice if everything shares the same team, trust level, audit requirements, and lifecycle.

### 5.2. Naming Conventions and Metadata

Account and Folder names should help on-call engineers identify ownership during an incident. For example:

```text
<environment>-<workload>-<purpose>
prod-orders-app
prod-payments-db
nonprod-orders-test
shared-network-hub
sec-audit-logs
```

In an asset management system or internal registry, record attributes such as: account ID/name, Folder, technical owner, cost owner, environment, data sensitivity level, allowed deployment regions, logging status, budget status, and last review date.

For resources inside an account, use consistent tags such as `Environment=Production`, `Application=Orders`, `Owner=Platform`, `CostCenter=CC100`. Tag support varies by resource type; tag-based cost reporting must be configured and verified in practice.

### 5.3. Division of Responsibilities

- **Platform team:** Designs the Resource Directory structure, creates accounts, sets up baselines, and builds automation.
- **Security team:** Defines access limits, protects logs, audits configurations, and monitors anomalous events.
- **Application team:** Deploys workloads in assigned accounts and manages availability and costs.
- **Finance/FinOps:** Determines the billing model, tracks budgets, configures alerts, and allocates costs.

The management account should be used for organizational governance. Running daily application workloads there can increase risk to central governance functions.

## 6. Access Permissions and Control Policies

### 6.1. RAM, CloudSSO, and Control Policy Have Different Roles

**RAM** grants permissions to users, roles, or processes within a defined scope. **CloudSSO** helps grant and revoke access across multiple accounts through centralized identity management. **Control Policy** sets organization-level boundaries so member accounts cannot exceed enforced principles.

Effective permissions can be visualized through the following model:

```text
Authenticated identity
          |
          v
Assigned RAM / role: permitted to perform the action?
          |
          v
Control Policy applied to the account: is the action blocked?
          |
          v
Other service conditions and controls: satisfied?
          |
          v
Alibaba Cloud allows or denies the request
```

This is a **mental model**, not a complete specification of the policy evaluation engine. An `Allow` permission from RAM cannot override an active organization-level `Deny` restriction. Conversely, relaxing a Control Policy does not turn a user into an administrator; they still need valid permissions from RAM or the corresponding authorization mechanism.

**Example:** Developers have permission to create and update ECS in the Dev account, but have no permissions in Production. Production operators have a dedicated deployment role and must use a strongly authenticated identity. Organizational policies restrict dangerous administrative actions for the Production account group. The security team has read permissions for status and logs within audit scope, without default permissions to modify workloads.

### 6.2. Risk-Based Guardrail Plan

| Objective | Primary tool | What to verify |
| --- | --- | --- |
| Avoid long-term AccessKeys for automation when temporary options exist | RAM Role, STS, CloudSSO, and secret management | Pipeline obtains permissions just in time, and permissions expire properly |
| Restrict destructive actions in Production | RAM and Control Policy per supported features | Unauthorized personnel cannot delete/modify critical resources |
| Protect audit logs | Appropriate write/read/delete permissions, retention settings, org controls | Logs from target accounts are recorded and cannot be tampered with or deleted |
| Detect non-compliant OSS, VPC, ECS configurations | Cloud Config, compliance rules, and alerts | Rules actually evaluate resources in the required accounts |
| Control who can access Production | CloudSSO/RAM, MFA, access approvals | Permissions are granted and revoked when staff or teams change |
| Reduce unexpected cost risk | Budgets, alerts, and usage checks | Alerts reach the right owner before thresholds are exceeded |

When designing a Control Policy, first check **which actions, conditions, targets, and attachment levels are actually supported by the service** at deployment time. Do not assume that every operational requirement (such as restricting Regions, protecting a bucket, or enforcing logging) can be accomplished solely with a Control Policy.

A rule specification before converting into an actual policy can be written as follows:

```yaml
# Design document example - NOT deployable Control Policy syntax
scope: Production
rules:
  - objective: Only the deployment role may modify workloads
    enforcement: RAM roles + central access management
  - objective: Block specified destructive actions
    enforcement: Supported Control Policy + RAM permissions
  - objective: Detect disabling or altering logging
    enforcement: ActionTrail + monitoring alerts + access controls
validation:
  - allowed_operation_succeeds
  - forbidden_operation_is_denied
  - security_event_is_recorded
```

Writing objectives and validation checks upfront helps avoid confusing **preventive** policies with **detective** rules. Test policies on a test account before expanding scope; changing a policy on a parent Folder can affect underlying accounts according to the service's inheritance behavior.

### 6.3. Cross-Account Access

Sharing a Folder does not grant cross-account permissions. If a pipeline in the Tooling account needs to deploy to the Production account, use a **RAM Role in the target account** with an appropriate trust policy, assign exact deployment permissions, and obtain temporary credentials via **STS AssumeRole** when permitted.

Conceptual flow:

```text
CI/CD in shared-tooling-account
        |
        | authenticates identity and is allowed to assume role
        v
STS / RAM Role in prod-orders-account
        |
        | temporary permissions, limited scope
        v
Deploy application to ECS / ACK / OSS per granted permissions
```

This design requires **permission on the caller side**, a **trust relationship on the target role**, **action permissions on the role**, and compliance with active organizational limits. Do not pass a Production administrator's AccessKey into the pipeline merely for deployment convenience.

## 7. Resource Directory Implementation Workflow

### Step 1: Prepare Before Enabling

Identify which account will serve as the Management Account, backup administrators, existing account inventory, owners, compliance requirements, and billing model. Establish strong sign-in protection, limit administrative accounts, and ensure access recovery plans exist.

Align on the Folder diagram, naming conventions, rules for creating new accounts, and minimum baselines for logging, permissions, and budgets. Resource Directory features and activation prerequisites may depend on account verification status or service requirements; verify directly in the console and Alibaba Cloud documentation for your version.

### Step 2: Enable Resource Directory and Create Folders

From the management account, open Resource Management / Resource Directory, satisfy activation prerequisites, and verify the Root structure. Create appropriate Folders, such as `Security`, `Shared-Services`, `Production`, `NonProduction`, and `Sandbox`.

**Checkpoint:** Administrators see the folder tree, know which account is the Management Account, who has permission to change the structure, and what the approval process is for Folder changes.

### Step 3: Create or Invite Member Accounts

- **Create a new Resource Account:** Suitable for new workloads proactively managed by the organization. Verify account information, initial governance mechanisms, and billing responsibility.
- **Invite an existing account:** Suitable for running systems. The account owner must accept the invitation; beforehand, review admin permissions, existing data, contracts/billing, logs, and configurations that could be affected by joining the organization.

Place the account into the proper Folder and update the registry. Adding a member does not automatically migrate or reconfigure all existing resources inside that account.

**Checkpoint:** The account appears in the right position in the organization tree, membership status is valid, and internal owner and purpose are clear.

### Step 4: Establish Permission Boundaries and Policies

Design permission groups by responsibility: organization admin, audit, Production operations, application deployment, Developer, Finance. Configure centralized identity via CloudSSO when appropriate; use RAM Roles, RAM Policies, and temporary privileges for cross-account activities.

If using Control Policies, identify the exact attachment scope (Root, Folder, or member per service capabilities), check inheritance effects, and test on a narrow scope. A change at a high level can block legitimate operational actions.

**Checkpoint:** Dev users access only Dev; Production roles execute allowed actions; unauthorized requests are denied; emergency administrative access is controlled and logged.

### Step 5: Standardize Security and Auditing

Set up event recording with ActionTrail, appropriate log collection via Log Service (SLS), monitoring with CloudMonitor, and configuration evaluation via Cloud Config. When centralizing data from multiple accounts, verify each service's organization/cross-account support, write permissions to target storage, log retention periods, and query permissions.

Verify security settings inside member accounts, such as RAM, OSS public access, ECS security groups, data encryption, and RDS backups. Separating accounts **does not automatically enable** these protections.

**Checkpoint:** Generate a controlled test event in a member account and confirm the log/event is recorded and authorized auditors can view it.

### Step 6: Design Connectivity and Deploy Infrastructure

VPCs in different accounts do not interconnect automatically via Resource Directory. When communication is needed, design an Alibaba Cloud-supported solution such as Cloud Enterprise Network (CEN) or appropriate VPC connectivity; verify CIDRs, routes, security groups, DNS, and resource sharing permissions.

For ECS, ACK, OSS, RDS, or event systems, deploy workloads in the target account using IaC/pipelines with temporary permissions. Manage parameters and secrets separately per environment so Dev does not accidentally use Production data.

**Checkpoint:** Only designed traffic flows operate; every deployment action is tied to the proper identity, account, and audit log.

### Step 7: Establish Budgets and Lifecycle Management

Define billing relationships across accounts per supported capabilities and active contracts. Configure budgets/alerts by account or available cost dimensions, attach Tags to resources, and periodically review idle resources.

Do not assume that joining the same Resource Directory automatically consolidates payments, assigns a single invoice owner, or allocates costs accurately by Tag. Those items must be configured and reconciled separately with Billing/FinOps tools.

**Checkpoint:** Reports show expenditures for each application/environment, alerts reach the right owners, and Sandbox accounts have owners and review/cleanup schedules for test resources.

## 8. Real-World Scenario: Moving an Ordering Application to Multiple Accounts

Suppose the product team needs an always-on ordering system with Dev/Test and Production. A reasonable initial design:

| Component | Target account | Why |
| --- | --- | --- |
| Development and test environments | `dev-test-account` | Devs can test features without affecting Production |
| Ordering API on ECS/ACK | `prod-orders-account` | Clear Production ownership, deployment permissions, and budget |
| RDS/OSS storing customer data | Corresponding Production account per data design | Apply dedicated data protection, backups, and access controls |
| Build pipelines and shared tools | `shared-tooling-account` | Use temporary roles to deploy into target accounts |
| Centralized logs and auditing | `audit-logs-account` | Collect and protect logs within supported service scope |
| Risk analysis and configuration checks | `security-ops-account` | Separate security observation duties from application operators |

When developers push code, pipelines run tests in Dev; for approved releases, the pipeline assumes the Production deployment role and is permitted to update only specified components. ActionTrail records management events as configured; monitoring sends alerts on anomalous changes or budget threshold breaches.

If a Dev user's credentials leak, the blast radius can be contained thanks to separated accounts and access controls, provided cross-account roles, policies, and secrets are properly configured. **Using different Folders while reusing a shared administrative AccessKey** defeats most of the benefits of isolation.

## 9. Structural Changes and Account Lifecycle

As an organization grows, the enterprise may add Folders, create members, adjust responsibilities, or move a member account to another Folder. Every structural change should follow a workflow:

1. Identify the **affected accounts**, responsible owners, and deployment window.
2. Inspect policies applied at both the old and new Folders, especially inherited policies and deployment permissions.
3. Assess impact on SSO/RAM, automated access, auditing, and alerts.
4. Execute the change using an authorized account/role.
5. Verify allowed operations succeed and forbidden operations remain blocked; confirm logs, costs, and metadata remain trackable.

For example, moving `dev-test-account` into the `Production` Folder may subject it to Production constraints and break Dev pipelines. This is a predictable governance impact, even though no ECS or RDS instances were moved.

When retiring an account, distinguish between **removing from Resource Directory**, **transferring ownership**, **stopping workloads**, and **closing the account**. These are distinct actions with different prerequisites, data impacts, and billing consequences. Always verify backups, running resources, log retention, cross-account dependencies, outstanding bills, and data retention policies before proceeding.

## 10. Common Errors and Diagnostics

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| Account does not appear in expected Folder | Invitation not accepted, member creation incomplete, or account placed in wrong Folder | Check member status and Resource Directory administrator permissions |
| User has RAM Allow, yet API is still denied | Active Control Policy, RAM conditions, resource policy, role trust, or service constraints | Inspect the specific action, policies at account and parent levels, and denied request logs |
| Pipeline succeeds in Dev but fails in Production | AssumeRole/trust not configured or target role lacks permissions; Production has stricter limits | Check source identity, trust policy, role permissions, and organizational policies |
| VPCs in two accounts cannot communicate | Resource Directory does not automatically create network connectivity | Review CEN/VPC design, CIDRs, routes, DNS, security groups, and cross-account settings |
| Logs missing from a member account | Log source not enabled, incomplete Region/account scope, or incorrect delivery permissions | Generate a controlled test event and trace the collection pipeline to the destination |
| Cost report missing expenses or assigned to wrong team | Missing billing setup, inconsistent Tags, report scope, or data latency | Reconcile account-level numbers, budgets, and allocation rules |
| After moving Folder, administrator cannot perform operations | New Control Policy took effect | Review inherited policies and restore permissions via approved governance process |

When troubleshooting permission errors, avoid fixing them by granting full account admin rights. Identify **which identity**, **which account**, **which API**, **which resource**, and **which policy** determined the outcome.

## 11. Suggested Practice Exercise

**Problem:** Design an Alibaba Cloud organization for a team with a transactional application, a Dev/Test environment, a Security team, and a shared operations team.

**Conditions:** Use a lab account or an environment where structural changes are allowed. If you do not have permission to create a real Resource Directory, complete the design on paper/mock IaC and outline the verification steps. Never test broadly restrictive policies on a live customer-facing Production account.

**Tasks:**

1. Draw a folder tree with `Security`, `Shared-Services`, `Production`, `NonProduction`; list at least four member accounts and their owners.
2. Build a matrix for three roles: Developer, Production Operator, Security Auditor. Specify who may read, deploy, or alter configurations in each account.
3. Propose two preventive measures using IAM/organizational policies and two detective measures using logging/monitoring; identify intended tools and verification conditions.
4. Describe how a pipeline in Shared Services assumes a RAM Role in Production using temporary credentials.
5. Design `Environment`, `Application`, `CostCenter` tags, Dev and Production budgets, and alert owners.
6. Create a checklist for moving an account from NonProduction to Production.

**Expected deliverables:** An organizational diagram, account/owner table, permission matrix, logging and cost plan, and verification steps with pass/fail criteria. Example criteria: Developer can deploy to Dev but is denied in Production; Auditor can read designated logs without modifying workloads; usage costs reconcile by account; Folder changes do not drop logs or break valid pipelines.

## 12. Takeaways for Designing Real Systems

- **Resource Directory manages account structure**; resources and networks still live inside individual accounts, Regions, and services.
- **Folders are policy and organizational hierarchy units**, not mechanisms to automatically move resources or grant cross-account permissions.
- **RAM/CloudSSO manage who has permission to do what**; Control Policies can restrict the allowed permission scope but do not grant permissions in place of RAM.
- **Account separation must accompany an operational foundation**: identity protection, logging, security configurations, backups, budgets, and change processes.
- **Each organization-level change can impact multiple workloads**; verify on a narrow scope, monitor outcomes, and keep an appropriate rollback plan.

Screen names, feature limits, policy types, and account prerequisites may change across Alibaba Cloud service versions. In production implementations, verify against official documentation for **Resource Management / Resource Directory**, **Resource Access Management (RAM)**, **CloudSSO**, **ActionTrail**, **Cloud Config**, and **Billing Management** for your active region and account type.
