# Landing Zone Design and Resource Provisioning Workflow on Alibaba Cloud

## 1. Context and Objectives

When starting out on Alibaba Cloud, a technical team might sign in to a single account and create VPCs, ECS instances, databases, and OSS buckets to run an application. As the number of systems grows, that approach causes problems: who owns each resource, which permissions can delete production data, who controls Internet exposure, where logs are retained, which department is billed, and when test resources are decommissioned?

A **landing zone** is the governance and technical foundation designed before deploying workloads at scale. It combines account structure, identity and permissions, networking, data security, auditing, monitoring, cost controls, and provisioning automation. On Alibaba Cloud, the relevant components include **Resource Directory, Resource Management, Resource Access Management (RAM), CloudSSO, Control Policy, Cloud Config, ActionTrail, CloudMonitor**, along with blueprints and Account Factory in **Agentic Cloud Governance Center**.

This lesson belongs to the **Accounts and Resource Governance** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It forms the foundation for subsequently building and operating applications using VPC, ECS, OSS, RDS, containers, serverless, and event services on Alibaba Cloud in a secure, scalable, observable, and cost-controlled manner.

By the end of this lesson, learners can:

1. Explain what a landing zone is and distinguish it from a VPC or a server-creation script.
2. Design an account structure covering production, nonproduction, security, logging, and shared network connectivity.
3. Distinguish Resource Directory, folders, member accounts, Resource Groups, tags, RAM, CloudSSO, and Control Policies.
4. Define an account baseline and guardrails for newly created accounts.
5. Design an end-to-end workflow from request through approval, IaC plan, provisioning, verification, handover, and decommissioning.
6. Attach ownership, cost allocation, data classification, and retention period to every request.
7. Detect and resolve out-of-process changes and provisioning failures.

## 2. Landing Zone Reference Architecture

A landing zone **is not a single standalone resource**. It is a repeatable combination of policies, configurations, and workflows.

| Layer | Design question | Alibaba Cloud tools |
|---|---|---|
| Organization | Which account belongs to which group, and who owns it? | Resource Directory, folders, member accounts, Resource Groups |
| Identity | Who may sign in and execute operations? | CloudSSO, RAM users/roles, STS |
| Permission boundaries | Which operations are blocked at the organization level? | Control Policy, tag policy where supported |
| Networking | Which VPCs connect, and how are CIDRs and Internet paths designed? | VPC, vSwitch, Security Group, CEN, Transit Router, NAT Gateway |
| Data security | Which region stores data, and how are encryption and backups handled? | KMS, OSS access control, backups, appropriate security services |
| Observability & audit | Who performed an action, and are configs non-compliant? | ActionTrail, Cloud Config, CloudMonitor, Simple Log Service (SLS) |
| Cost & provisioning | How are resources approved, created, and decommissioned? | Cost Analysis, budgets, cost allocation tags, IaC, Account Factory |

~~~mermaid
flowchart TB
    GOV["Resource Directory and Control Policy"]
    IAM["CloudSSO, RAM, and access permissions"]
    LOG["ActionTrail, Cloud Config, SLS"]
    NET["Network design and shared connectivity"]
    COST["Billing, budgets, cost allocation"]
    FACTORY["Account Factory and IaC pipelines"]
    W["Workload accounts: prod, staging, dev"]
    RES["VPC, ECS, RDS, OSS, ACK, Function Compute"]

    GOV --> FACTORY
    IAM --> FACTORY
    NET --> W
    COST --> FACTORY
    LOG --> FACTORY
    FACTORY --> W
    W --> RES
    RES -. "events and config" .-> LOG
    RES -. "usage costs" .-> COST
~~~

The goal of this architecture is enabling application teams to **self-serve within governed boundaries**: they do not have to rebuild foundational controls from scratch, yet every resource retains an owner, permission limits, networking, monitoring, and an audit trail.

## 3. Gathering Input Requirements

Before deciding how many accounts to create, clarify operational risks and requirements:

| Requirement group | Questions to answer | Output |
|---|---|---|
| Business | How many products, teams, and cost centers? | Organization structure and ownership rules |
| Environments | How strictly must production be isolated? | Rules for separating prod/nonprod accounts |
| Data | Is there personal or sensitive data; where must it reside? | Regions, encryption, retention, backups |
| Availability | What are acceptable RPO/RTO and downtime? | Multi-zone layout, DR plan |
| Networking | Are there connections to on-premises, partners, or other VPCs? | CIDRs, CEN/Transit Router, VPN/Express Connect |
| Identity | Is there a corporate IdP and MFA requirement? | CloudSSO, RAM roles, permission groupings |
| Cost | How are budgets and bill allocations structured? | Tags, cost allocation, budgets, alerts |
| Compliance | Are there audit rules, no-public-exposure rules, key protection? | Control Policy, Cloud Config, baselines |
| Operations | Who handles incidents, changes, and decommissioning? | RACI, runbooks, TTL, workflows |

Outputs should be version-controlled: account diagrams, permission matrices, network/region plans, baseline checklists, guardrails, budgets, and provisioning workflows. Whenever requirements change, both design documents and configuration code must be updated through review.

## 4. Multi-Account Organizational Design

### 4.1. Resource Directory and Governance Levels

**Resource Directory (RD)** organizes multiple Alibaba Cloud accounts into a tree. An RD has one **management account**, folders, and member accounts. The management account is used to administer the organization; routine workloads should be avoided in this account.

A **Folder** is purely a governance structure for grouping members and inheriting policies, not a VPC or billing account. A **Member account** is the isolation boundary for resources and permissions between workloads.

Alibaba Cloud provides two member types:

- **Resource account:** Created inside RD to host resources. Its root user is disabled, aligning well with centralized account provisioning.
- **Cloud account:** An existing Alibaba Cloud account invited to join RD; retains a root user. Onboarding into the organization requires evaluating existing permissions, resources, configurations, and history.

**Resource Groups** organize and authorize resources **within a single account**. **Tags** are key-value labels attached to supported resource types for classification, search, and cost allocation. Neither tool replaces account-level isolation boundaries.

| Unit | Scope | Example |
|---|---|---|
| Resource Directory | Entire multi-account organization | E-commerce enterprise |
| Folder | Organizational branch inheriting Control Policies | Applications, Core, Sandbox |
| Member account | Resource isolation at the account level | shop-prod, shop-nonprod |
| Resource Group | Group of resources inside an account | rg-shop-api |
| Tag | Attribute on supported resources | application=shop, owner=commerce |

### 4.2. Recommended Account Structure

Suppose an enterprise operates **shop** and **analytics** products with production, staging, and sandbox environments.

~~~mermaid
flowchart TB
    M["Management Account"]
    RD["Resource Directory / Root"]
    CORE["Core"]
    APP["Applications"]
    SAN["Sandbox"]
    LOG["Log Archive account"]
    SEC["Security account"]
    NET["Network account"]
    FIN["Finance account"]
    PROD["shop-prod account"]
    NON["shop-nonprod account"]
    DATA["analytics-prod account"]
    LAB["training-sandbox account"]

    M --> RD
    RD --> CORE
    RD --> APP
    RD --> SAN
    CORE --> LOG
    CORE --> SEC
    CORE --> NET
    CORE --> FIN
    APP --> PROD
    APP --> NON
    APP --> DATA
    SAN --> LAB
~~~

This is a **reference pattern**, not a mandatory account count prescribed by Alibaba Cloud. Small teams may start with fewer accounts; enterprises with many systems may need folders by business unit and accounts per application.

Core principles:

1. **Management account** is dedicated to RD administration and organization-level integrations; this account falls outside the Control Policy scope applied to members.
2. **Log archive account** stores action histories and logs centrally, reducing the chance that workload operators modify/delete logs using their own permissions.
3. **Security account** hosts authorized monitoring/security tools without automatically receiving read permissions to all application data.
4. **Network account** manages shared connectivity and network infrastructure when centralized networking is required; workloads still require dedicated VPCs per architecture.
5. **Production** should be separated from nonproduction whenever permissions, data, and outage risks differ.
6. **Sandbox** has strict limits on cost, data, and duration; do not use it for long-term production development.

**When should you split out an account?** When there is an independent owner/budget, different data policy, production isolation requirement, blast-radius containment need, different network setup, or independent retirement lifecycle. Avoid uncontrolled account sprawl because every new account still requires identities, auditing, baselines, connectivity, and an accountable owner.

## 5. Identity, Authorization, and Organizational Limits

### 5.1. Three Components with Distinct Roles

- **CloudSSO:** Manages user/group identities and assigns multi-account access via **access configurations**; can federate with enterprise identity systems where supported.
- **RAM:** Defines access permissions (permission policies), users/roles, and delegation mechanisms inside an account.
- **Control Policy in Resource Directory:** Sets permission boundaries at the folder/member level; **does not grant permissions** to RAM users or roles on its own.

~~~mermaid
flowchart TD
    USER["Users / groups"] --> SSO["CloudSSO and IdP"]
    SSO --> ASSIGN["Access configuration assigned to account"]
    ASSIGN --> RAM["RAM permissions for principal"]
    RAM --> POLICY["Applicable Control Policy check"]
    POLICY --> DEC{"Allowed?"}
    DEC -->|Yes| API["Operate on resources"]
    DEC -->|No| DENY["Denied"]
~~~

The diagram illustrates the necessary conditions for access control, not the exact internal evaluation order of every API. A request succeeds only when it holds sufficient permissions and is not blocked by organizational policies or other control mechanisms.

**Limits to know:** Control Policies do not apply to root users of member cloud accounts, principals in the management account, or service-linked roles within documented boundaries. Therefore, protect privileged identities, govern root accounts separately, and maintain auditing and approval processes rather than assuming one policy controls all access paths.

### 5.2. Reference Role Matrix

| Role | Appropriate scope | Avoid granting by default |
|---|---|---|
| Landing zone admin | RD governance, baselines, org policies | Running routine workloads with high privileges |
| Security auditor | Read audit logs, compliance, reports | Deleting logs or altering application data |
| Network operator | VPC, routes, CEN within assigned scope | Administering application databases |
| Platform engineer | IaC and resources in assigned accounts | Administering unrelated accounts |
| Application deployer | Deploy applications in project accounts | Modifying organization-level policies |
| Billing viewer | View costs, allocations, budgets | Reading business application data |
| Emergency operator | Incident-based special privileges | Routine unaudited usage |

Humans should access accounts via SSO with appropriate authentication policies, preferring time-bounded sessions. Workloads can use RAM roles and temporary STS credentials where supported by services; never embed long-term AccessKeys in repositories, container images, logs, or tickets.

### 5.3. Preventive, Detective, and Corrective Guardrails

| Control layer | Examples | Desired outcome |
|---|---|---|
| Preventive | Least-privilege RAM, Control Policy, blocking tag policies, policy-as-code in CI | Block missteps prior to deployment |
| Detective | ActionTrail, Cloud Config, CloudMonitor, SLS, cost anomalies | Detect changes and violations |
| Corrective | Tickets, IaC updates, rollbacks, access revocation per runbook | Restore baseline with audit trail |

Illustrative example of a **Control Policy blocking ECS deletion**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": ["ecs:DeleteInstance"],
      "Resource": "*"
    }
  ]
}
~~~

This policy does not distinguish critical ECS instances from disposable ones and can hinder resource cleanup. Test only on controlled members/folders and prepare exception/rollback mechanisms. Before real rollout, review actions, resource scopes, admin permissions, and impact on automated services. A Control Policy change attached to a folder affects all members inside that branch.

## 6. Network Planning in a Landing Zone

A landing zone must plan networking alongside accounts: which VPC will each workload use, what are the CIDRs, where are Internet and on-premises paths, and how are shared services reached?

**Implementation principles:**

1. Map CIDRs by account, VPC, and region; avoid overlaps if connecting via Cloud Enterprise Network (CEN), Transit Router, or datacenters.
2. VPCs are regional; vSwitches are zonal. Choose zones that actually support the required ECS, RDS, load balancer, and service types.
3. Separate public ingress, private application, and private data tiers as needed. An ECS without a public IP can still have Internet egress through NAT/routing.
4. Control network flows via routes, Security Groups, ACLs/firewalls, and shared connectivity policies; open only the minimum required ports and sources.
5. Assign clear owners for CEN, DNS, NAT, on-premises connectivity, and cross-region data transfer fees.
6. Use IaC templates and an allocated CIDR registry to prevent ad-hoc VPC creation.

Reference network plan example:

| Account | Region | VPC CIDR | Function |
|---|---|---|---|
| network-shared | Singapore | 10.40.0.0/16 | Shared network connectivity and services |
| shop-prod | Singapore | 10.41.0.0/16 | Production applications |
| shop-nonprod | Singapore | 10.42.0.0/16 | Dev/staging |
| analytics-prod | Singapore | 10.43.0.0/16 | Production analytics |

These CIDRs are illustrative only. Before actual deployment, reconcile against all ranges used across the enterprise, partners, datacenters, and multi-region connectivity plans.

## 7. Account Baseline: Prerequisites for Deploying Workloads

An **account baseline** is the mandatory minimum set of configurations and evidence required before a new account is permitted to run applications. Alibaba Cloud provides **Account Factory** in Agentic Cloud Governance Center to define baselines and apply them when creating resource accounts. Appropriate baselines can also be applied to existing accounts depending on supported capabilities.

| Group | Suggested minimum baseline | Required evidence |
|---|---|---|
| Organization | Account in right folder with owner, purpose, environment | Member ID, RDPath, owner record |
| Identity | CloudSSO assignments, role-based RAM roles, MFA per policy | Permission list, actual access test |
| Auditing | ActionTrail and Cloud Config configured with proper log delivery | Records from that account verified in destination |
| Observability | Metrics/logs/alerts and alert recipients | Alert test and log query |
| Networking | VPC, vSwitch, routes, and Security Groups per template when needed | Diagrams, configs, connectivity checks |
| Data | Encryption, OSS/RDS permissions, backups, retention, and secrets | Backup/permission verification results |
| Guardrails | Folder/member Control Policies; tag/compliance policies if used | Policy attachments, evaluation results |
| Cost | Billing owner, cost center, budget, allocation tags | Budgets, tags, queryable costs |
| Operations | Support team, runbook, alert contact, decommissioning process | Account record and accountable contacts |

When a new account finishes creating, it is **not automatically Ready for Workload**. For example, having a log OSS bucket does not prove ActionTrail from the new account is delivering logs to it; attaching a policy does not prove CloudSSO sessions actually have exact working permissions.

### 7.1. Blueprints and Account Factory

Reference setup flow:

~~~mermaid
flowchart TD
    A["Check management account prerequisites"] --> B["Select landing zone blueprint"]
    B --> C["Configure RD, CloudSSO, logging, policies"]
    C --> D["Deploy landing zone"]
    D --> E["Define account baseline"]
    E --> F["Provision account via Account Factory"]
    F --> G["Verify identity, audit, network, billing"]
    G --> H["Ready for Workload"]
~~~

Alibaba Cloud offers suggested blueprints such as **Standard Blueprint** and variants integrating networking/cloud-native capabilities. A blueprint is a starting point; it does not replace understanding what the system creates, what integration permissions are granted, associated costs, and rollback plans. Enterprise-specific rules must be added to the baseline and verified post-deployment.

## 8. Distinguishing Account Provisioning from Resource Provisioning

**Account provisioning** is creating or onboarding a member account, placing it in a folder, and attaching permissions, baselines, logging, and financial configurations.

**Resource provisioning** is creating ECS, RDS, OSS buckets, VPCs, ACK clusters, Function Compute, or event sources inside an already-prepared account.

Two common paths:

- **Path A — New account needed:** evaluate isolation rationale → approve owner/budget → use Account Factory or governance IaC → apply baseline → verify Ready for Workload → provision resources.
- **Path B — Use existing account:** confirm account matches environment, active owner, and valid baseline → provision resources per template.

Do not create a new account for every ECS instance if isolation brings no benefit, yet never deploy sensitive production workloads into a sandbox account merely because networking and servers already exist there.

## 9. Resource Provisioning Workflow: From Request to Handover

~~~mermaid
flowchart TD
    REQ["1. Create request with ticket ID"] --> VAL["2. Check owner, account, policies"]
    VAL --> ENOUGH{"Valid details?"}
    ENOUGH -->|No| FIX["Request additions or corrections"]
    FIX --> REQ
    ENOUGH -->|Yes| RISK["3. Assess risk, data, cost"]
    RISK --> APPROVE{"4. Approvals complete?"}
    APPROVE -->|No| REJECT["Route for approval or reject"]
    APPROVE -->|Yes| PLAN["5. IaC plan and policy check"]
    PLAN --> CHECK{"Plan passes?"}
    CHECK -->|No| REWORK["Adjust config, generate new plan"]
    REWORK --> PLAN
    CHECK -->|Yes| APPLY["6. Deploy via pipeline"]
    APPLY --> VERIFY["7. Readback, health, tags, logs, security"]
    VERIFY --> READY{"Checks pass?"}
    READY -->|No| REMEDY["Remediate or roll back"]
    REMEDY --> VERIFY
    READY -->|Yes| HANDOFF["8. Hand over resource IDs, alerts, runbook"]
    HANDOFF --> LIFECYCLE["9. Operate, change, decommission"]
~~~

### 9.1. Request Intake

Every request needs: ticket ID, application name, account, environment, service/resource, deployment region, purpose and expected load, owner, data and security classification, network flows, usage duration, budget, and approver. If requesting a new account, include the account-separation rationale and intended folder.

Vague requests such as "give me a beefy machine" or "give full admin for convenience" must be translated into verifiable criteria: CPU/RAM/storage, expected load, ports/sources, operational permissions, and TTL. Secrets must never be pasted directly into tickets.

### 9.2. Automated Pre-Checks

Useful automated checks:

1. Account belongs to the organization, is in the right folder/environment, and meets baseline.
2. Required owner, cost center, application, data classification, and TTL (when applicable) are present.
3. Region and zone are allowed for the data type, service type, and DR strategy.
4. No CIDR overlaps; quota available; SKU supported and meets requirements.
5. No public endpoints or wildcard permissions violating policy.
6. RDS/OSS include appropriate backup, encryption, permissions, and log retention settings.
7. Cost estimate does not exceed limit or has supplemental approval.
8. Credentials managed via roles, STS, or appropriate secret managers.
9. Approved IaC templates and modules used; no ad-hoc unreviewed versions in production.

### 9.3. Risk-Based Review and Approval

Low-risk, standardized requests within budget can be **auto-approved**. Requests modifying shared networks, opening public endpoints, accessing sensitive data, altering critical roles, creating new production databases, or significantly raising quotas require participation from owners, security, finance, and platform per organizational policy.

| Request type | Example | Reference mechanism |
|---|---|---|
| Standard, low scope | Catalog sandbox ECS, 7-day TTL | Auto-approve if all policy checks pass |
| Routine change | Scale staging, private bucket | App owner / platform reviewer |
| High risk | Production RDS, public ALB, partner connectivity | App owner + security/operations |
| Organization-level | New account, Control Policy edit, cross-account network | Landing zone owner and impacted parties |

This is an internal workflow pattern, not four built-in Alibaba Cloud approval types. Approvers must be explicitly identified **before** marking a request Approved.

### 9.4. Generating the Change Plan

An IaC plan must clearly show which resources will be created, modified, replaced, or destroyed. In particular, an apparently small config edit might force recreating a resource that holds live data.

Save the **commit, module/provider versions, plan, ticket ID, and policy check results**. For production, approvals should bind to a **specific plan**, because code changes afterward can produce a new plan with different impact.

### 9.5. Deployment, Verification, and Handover

Pipelines use least privilege and short-lived credentials where supported. An API returning success for creation is not enough to declare success; read back IDs, account/region, final state, tags, permissions, connectivity, logs, backups, alerts, and application-layer health.

If an apply is interrupted, inspect already-created resources before retrying to avoid duplicates. If a resource is created yet violates baseline, initiate remediation/rollback while preserving data according to criticality.

Handover includes **resource IDs**, owner, account/region, dashboards, alerts, cost estimates, backup/retention policies, IaC paths, runbooks, support contacts, and review/retirement dates. Close the ticket only after verification evidence is recorded.

## 10. Sample Resource Request Schema for a Self-Service Portal

This is an **illustrative schema for an internal system**, not an official Alibaba Cloud API request:

~~~yaml
apiVersion: platform.example/v1
kind: ResourceRequest
metadata:
  requestId: REQ-2026-042
  requestedBy: engineering-shop
  application: shop-api
  owner: team-commerce
spec:
  target:
    accountAlias: shop-nonprod
    environment: staging
    region: ap-southeast-1
    zone: validate-with-catalog
    resourceGroup: rg-shop
  resource:
    type: ecs
    instanceFamily: approved-general-purpose
    vcpu: 2
    memoryGiB: 4
    osImage: approved-hardened-image
    networkProfile: private-app
    publicIp: false
    diskGiB: 50
  data:
    classification: internal
    backupRequired: true
    retentionDays: 7
  governance:
    costCenter: CC-COMMERCE
    monthlyBudgetUsd: 90
    expiresAt: "2026-12-31"
    changeTicket: CHG-2026-042
  approval:
    applicationOwner: approved
    securityReview: policy-based
    financeReview: pending-budget-check
~~~

Values such as zone, instanceFamily, pricing, and quotas must be validated against the region's live catalog. The **monthlyBudgetUsd** field is a governance threshold per the request, **not a hard cap** that causes Alibaba Cloud to automatically stop all services. The **expiresAt** field must be interpreted by tracking and decommissioning workflows; simply attaching an expiration tag does not make a resource disappear.

Pseudocode for a validation set:

~~~text
if account not in approved_accounts:
    reject("Account is not governed")

if owner_missing or cost_center_missing:
    reject("Missing owner or cost center info")

if region not in allowed_regions_for_data:
    reject("Region violates data policy")

if environment == "prod" and approval_not_recorded:
    require_approval("Production requires application owner approval")

if public_access_requested and data_classification == "restricted":
    escalate_to_security_review()

if estimated_monthly_cost > approved_budget:
    require_finance_approval()

verify_quota_and_network()
create_infrastructure_plan()
verify_plan_and_policy()
deploy_with_scoped_role()
readback_and_register_resources()
~~~

In practice, evaluate overall risk rather than relying solely on a single publicIp field or budget figure.

## 11. Terraform Example: Provisioning Approved Networking

An authorized pipeline can provision a VPC and vSwitch with agreed region/zone, CIDRs, and tags:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" { type = string }
variable "zone" { type = string }
variable "vpc_cidr" { type = string }
variable "vswitch_cidr" { type = string }

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "app" {
  vpc_name   = "shop-staging-vpc"
  cidr_block = var.vpc_cidr

  tags = {
    application = "shop-api"
    environment = "staging"
    owner       = "team-commerce"
    cost-center = "CC-COMMERCE"
  }
}

resource "alicloud_vswitch" "app" {
  vswitch_name = "shop-staging-vsw"
  vpc_id       = alicloud_vpc.app.id
  zone_id      = var.zone
  cidr_block   = var.vswitch_cidr
}
~~~

Referencing **alicloud_vpc.app.id** establishes the dependency ordering VPC before vSwitch. This illustrates dependencies and metadata; it **does not yet** configure firewalls, routing, backups, monitoring, account baselines, or billing. Real implementations must parameterize names, tags, and options per organizational policy and verify tag support for each resource type.

Deployment pipeline flow:

~~~text
Receive ResourceRequest
    → verify account baseline, quota, network, cost
    → select versioned IaC module
    → check code/policy, generate plan
    → approve plan within exact scope
    → apply with authorized role
    → query status, permissions, tags, and health
    → register resource ID + owner + TTL + cost center
~~~

Protect Terraform state, pin tested provider versions, restrict pipeline permissions, control concurrency, and never store plaintext secrets in unprotected code/state. For services like ACK, RDS, or Function Compute, provisioning modules must include service-specific network, security, and operational conditions.

## 12. Cost Control and Resource Accountability

Every new resource must answer: **who pays, who operates it, how long may it exist, who receives alerts, and who verifies decommissioning?**

Reference tag convention:

| Tag | Example | Purpose |
|---|---|---|
| application | shop-api | Tie resource to application |
| environment | prod | Determine protection level |
| owner | team-commerce | Assign operational accountability |
| cost-center | CC-COMMERCE | Cost allocation |
| managed-by | terraform | Indicate management method |
| expires-at | 2026-12-31 | Track expiration |
| data-class | internal | Trigger data controls |

Tags aid search/inventory; not every resource type supports the same tag features. To **split bills by tag**, verify service support and **enable the tag as a cost allocation tag** in Alibaba Cloud billing features. Tags added or enabled later do not automatically reallocate all bills issued prior to activation.

Set budgets and alerts per account, project, or cost center where supported. Alerts detect threshold breaches but **do not guarantee stopping charges**. Track indirect costs as well:

- ECS instances, disks, and snapshots may continue incurring fees in certain stopped/released states or when standalone resources remain.
- EIPs, NAT Gateways, load balancers, and network traffic may bill separately.
- OSS objects, object versions, logs, backups, and long-term archival must be budgeted.
- Cross-region/Internet traffic, managed databases, and serverless workloads have different pricing models than ECS.
- Savings Plans, subscriptions, and commitment options must reflect real demand, cancellation/renewal rules, and commitment terms.

**Continuous control:** Periodically audit resources missing owners, missing cost centers, over-provisioned capacity, environments past TTL, over-budget changes, and lingering charges after projects end. Alerts must route to specific responders and actions.

## 13. Auditing, Compliance, and Drift Detection

A landing zone built correctly at launch can quickly drift if operators make direct Console or ad-hoc automation changes outside workflow.

- **ActionTrail** supports tracing administrative operations and API/Console actions. For centralized long-term storage and required event types, configure appropriate trails and destinations.
- **Cloud Config** provides configuration details, relationships, history, and compliance evaluation across **supported resource types**. Do not assume every attribute and service is observed.
- **CloudMonitor** tracks metrics, events, and alerts; **SLS** stores, queries, and analyzes logs once ingestion sources are configured.
- **IaC state/plan** compares declared configuration against live state; when configuration drift occurs, investigate before restoring desired state.

**Scenario:** An engineer temporarily opens an SSH port in a Security Group to fix an outage. If done directly in the Console, the team needs an exception ticket with rationale/expiration, audit event trace, impact check, IaC update or reversion, and proof the port was closed. One Cloud Config `Compliant` check does not guarantee a brief non-compliant window never occurred.

Classify monitoring signals into:

| Signal | What to detect | Response |
|---|---|---|
| Identity | Sensitive logins, overly broad new permissions | Review roles, sessions, and related events |
| Network | Unapproved public ports, unusual routes | Check owner/ticket, restrict traffic |
| Data | Publicly exposed buckets/DBs or missing backups | Restore permissions, backups, and inspect data |
| IaC | Resources diverging from source definitions | Investigate drift, reconcile via pipeline |
| Cost | Unexpected cost spikes, missing owner/TTL | Assign accountability, downsize or release |
| Logging | Account not emitting logs per baseline | Block new workloads in account until fixed |

## 14. Exceptions, Emergency Access, and Recovery Plans

An organization must accommodate justified exceptions: temporarily opening an endpoint for customer support, raising quotas for peak traffic, or adopting a service lacking a template yet. Exceptions must be tightly managed:

1. Record ticket ID, specific account/resource, and relaxed permission/policy scope.
2. Document rationale, affected data, approver, and expiration date.
3. Apply the exception strictly to the target resource and monitor logs and metrics.
4. At expiration, trigger reminders or automated removal of the exception.
5. Verify the baseline is restored, retain evidence, and close the ticket.

For emergency administrative privileges (**break-glass**), maintain dedicated identities and workflows, strong authentication where applicable, strict access controls, usage alerting, and post-incident auditing. Never distribute root passwords or AccessKeys in chat, public docs, or repositories.

**Landing zone recoverability** must also be engineered: version-controlled IaC configurations, controlled backup admin privileges, log copies isolated from workload accounts, data backups, and identity/network recovery documentation. Guardrails can break recovery if new policies block rescue automation and emergency roles; always test policies on a small scope with a rollback path.

## 15. Change, Renewal, and Decommissioning Workflows

Provisioning is just the start of the lifecycle. Workloads may scale up, replace instances, expand regions, change networks, or retire. These changes must reapply ownership, review, planning, post-apply verification, and data-protection rules.

An internal governance state model:

| State | Meaning | Transition condition |
|---|---|---|
| Requested | Request exists with identifier | Owner and purpose details complete |
| Validated | Passed technical/policy checks | No account, data, or quota errors |
| Approved | Approved at required level | Approver identity/ID recorded |
| Planned | Concrete IaC plan generated | Plan reviewed and accepted |
| Provisioning | Provisioning pipeline running | Logs and resource IDs recorded |
| Ready | Resources active and baseline-compliant | Health, tags, permissions, audit pass |
| In Use | Workload operating | Owner, monitoring, and review cycle active |
| Retiring | Decommissioning underway, detaching links | Dependencies and retention confirmed |
| Released | Decommissioned per design | Inventory and cost reconciliation complete |

When decommissioning an application:

1. Confirm owner authorization to retire; verify required data retention and recovery needs.
2. Stop incoming traffic and halt jobs/triggers still writing data; migrate users if applicable.
3. Back up RDS, export data, or snapshot necessary ECS/disks; verify backups are usable.
4. Detach backends from load balancers and links to VPCs, EIPs, network interfaces, or event sources.
5. Destroy via IaC respecting real dependencies; check shared services before deleting.
6. Inventory remaining EIPs, disks, snapshots, OSS objects/versions, backups, logs, and trailing bills.
7. Update the resource registry status to Released while retaining audit records per policy.

When **closing a member account**, follow a dedicated procedure covering resources, billing, accounts/permissions, data, RD links, and member-type prerequisites. Moving folders or removing an account from Resource Directory does not automatically erase internal resources or billing obligations.

## 16. Team Responsibility Matrix

Using the RACI convention: **R** = Responsible (does the work), **A** = Accountable (final authority), **C** = Consulted, **I** = Informed.

| Activity | Platform | Security | App owner | Finance |
|---|---|---|---|---|
| Design account/network structure | A/R | C | C | I |
| Define permission baselines and guardrails | R | A | C | I |
| Approve workload requests | C | C if risky | A/R | C if over budget |
| Apply IaC and hand over resources | A/R | C | C | I |
| Review audit/compliance | R | A | C | I |
| Monitor application costs | R | I | A | C |
| Renew or propose decommissioning | R | C | A | C |
| Handle cross-account security incidents | R | A | C | I |

This is a reference matrix; adapt it to your organization. Changing Control Policies on production folders, stopping audit logs, or deleting accounts requires dedicated change procedures involving affected stakeholders.

## 17. Practice Exercise: Provisioning a Staging Environment for shop-api

**Context:** The enterprise has a Resource Directory, an Applications folder, and a **shop-nonprod** account. The team needs an ECS instance running an API, connecting to staging RDS, and reading private OSS data, with a target budget of **90 USD/month**. The ECS must not receive a public IP.

### Part A — Verify Account Readiness

Given a mock resource inventory and baseline, determine:

- Does the account have an owner, folder, CloudSSO login, and deployment role?
- Are audit logs from the account forwarded to centralized log storage?
- Are the VPC/vSwitch, Security Group policy, and CIDR range approved?
- Are cost limits, retention, and alert recipients defined?

If auditing or proper permissions are missing, record **Blocked: Baseline Missing**. Do not jump straight to creating the ECS.

### Part B — Standardize the Request

Draft a request similar to the YAML in Section 10. Specify service, load profile, region/zone, paths to RDS/OSS, backups, owner, data classification, budget, and TTL. Distinguish **deployer** permissions from **application runtime** permissions. Runtime should receive access only to the OSS/DB resources and actions needed for business logic.

### Part C — Build the Provisioning Plan

1. List expected costs covering ECS, disks, RDS, OSS, backups, logs, and networking. If exceeding 90 USD, propose downsizing or requesting supplemental approval.
2. Draw a dependency diagram from account/network down to ECS, RDS, and OSS.
3. Write Security Group rules: accept traffic only from permitted app components on the exact ports, with proper paths to RDS; ECS has no public IP.
4. Create a list of expected resource IDs post-plan and status verification steps.
5. List post-apply tests: application healthy, proper permissions, complete tags, ActionTrail/Cloud Config receiving data where supported, backups and alerts working.
6. Outline remediation or rollback steps if health checks fail while preserving needed data.

### Part D — Decommissioning

Assume the environment expires in 30 days. Describe how to confirm ownership, stop write streams, back up, detach dependent resources, release, reconcile costs, and preserve audits. Evaluate whether RDS or OSS buckets are shared with other workloads before destroying them.

**Completion criteria:** Valid request; explains why deployment does not target the management account; distinguishes RAM/Control Policy; presents at least three guardrails; establishes provisioning/decommissioning order, audit checks, and cost verification.

## 18. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using one account for management, prod, and testing | Mixed permissions, wide blast radius | Isolate by risk and environment |
| Treating Resource Group as an independent account | Misunderstanding resource boundaries | Distinguish RD, folders, members, and RGs |
| Treating Control Policy as a permission-granting policy | Missing RAM permissions or misjudged protection | Analyze both RAM and guardrails |
| Assuming Control Policy blocks all root/service-linked roles | Overlooked special privileges | Govern root, protect roles, audit |
| Running production immediately after creating an account | Missing logging, backups, identities | Enforce Ready for Workload checks |
| Attaching tags without enabling cost allocation | Bills cannot be split as expected | Enable and verify cost allocation tags |
| Treating a budget as a hard spending cap | Costs can continue climbing | Alerts, forecasts, response actions |
| Granting organization-wide admin to pipelines | Misconfiguration can impact many accounts | Scoped roles, plan reviews |
| Editing Console outside IaC without a ticket | Drift, irreproducible state | ActionTrail, Cloud Config, exception controls |
| Decommissioning workloads without checking data/dependencies | Data loss or lingering billable resources | Decommissioning runbooks and post-delete reconciliation |

## 19. Self-Check Questions

1. What problems does a landing zone solve beyond creating VPCs and ECS?
2. What are the differences among Resource Directory, folders, member accounts, Resource Groups, and tags?
3. Why do resource accounts fit centralized Account Factory workflows well?
4. How do CloudSSO, RAM, and Control Policy roles differ? Which identities fall outside Control Policies?
5. What criteria require a team to request a new account instead of adding resources to an existing account?
6. Why might a newly created account not yet be ready for workloads?
7. What minimum information must a resource request include regarding ownership, data, and cost?
8. Why doesn't a 90 USD budget in a request automatically prevent billing from exceeding 90 USD?
9. Which requests can be auto-approved, and which require security review?
10. If an engineer opens a port directly in the Console, where do you find the event and how do you resolve the drift?
11. How does decommissioning an ECS differ from closing an entire member account?
12. Name three metrics to measure provisioning workflow effectiveness.

**Hints:** (1) Organization, identity, security, networking, auditing, cost, and operations; (2) multi-account org, governance branch, account boundary, intra-account group, resource label; (3) disabled root and centralized governance baseline; (4) identity/permission assignment/permission boundary—note root and service-linked roles; (5) isolation level, owner, data, environment; (6) missing baseline evidence; (7) account, region, owner, data type, TTL, budget, approval; (8) budgets/alerts are not hard caps; (9) depends on templates and impact; (10) ActionTrail, Cloud Config, IaC plans, and tickets; (11) resources, data, billing, and membership have separate closing processes; (12) provisioning lead time, baseline pass rate, owner-attributed tag/cost rate, drift rate.

## 20. Official Reference Sources

Service names, APIs, pricing, quotas, blueprints, and prerequisites may vary by region and version; verify against Alibaba Cloud documentation before production use.

- [Agentic Cloud Governance Center — Landing zone setup](https://www.alibabacloud.com/help/en/cgc/user-guide/build-a-landing-zone-1): landing zone concepts, blueprints, and deployment flow.
- [Configure account baseline](https://www.alibabacloud.com/help/en/cgc/user-guide/configure-the-account-baseline): Account Factory baselines.
- [Create an account from the baseline](https://www.alibabacloud.com/help/en/cgc/user-guide/create-an-account): provisioning member accounts from a baseline.
- [What is Resource Directory?](https://www.alibabacloud.com/help/en/resource-management/resource-directory/product-overview/resource-directory-overview): organization-level account governance.
- [Account and user types in Resource Directory](https://www.alibabacloud.com/help/en/resource-management/resource-directory/support/what-are-the-differences-between-a-management-account-a-member-a-resource-account-an-alibaba-cloud-account-a-root-user-and-a-ram-user): resource accounts, cloud accounts, management accounts, and root users.
- [Control Policy overview](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview): scope, evaluation, and guardrail limits.
- [Get started with CloudSSO](https://www.alibabacloud.com/help/en/cloudsso/getting-started/getting-started-with-cloudsso) and [Access configuration overview](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-1): multi-account identity/permission provisioning.
- [Comparing Resource Directory, Resource Group and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services): governance scope differences.
- [Tag policies](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/overview): tag standardization and violation prevention where supported.
- [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label): enabling allocation tags and billing data limits.
- [Alibaba Cloud Terraform provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs): IaC resource definitions.
- [ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) and [Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/): action auditing, configuration history, and compliance.

A landing zone is a **continuous operational** foundation. As new applications emerge or data strategies evolve, the platform team must update baselines, permissions, networking, auditing, cost rules, and provisioning flows so every workload continues to deploy and decommission consistently.
