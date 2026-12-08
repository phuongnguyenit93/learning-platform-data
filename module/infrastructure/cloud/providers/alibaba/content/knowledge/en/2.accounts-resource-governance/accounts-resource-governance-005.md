# Resource Groups, Tags, and Resource Classification Conventions on Alibaba Cloud

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **Resource Directory**, **Resource Group**, and **tag** in Alibaba Cloud resource governance.
2. Design resource groups, naming conventions, and tag sets for multi-environment applications, including shared resources.
3. Describe workflows for creating groups, tagging, searching, transferring groups, and checking RAM permissions.
4. Use resource classification for monitoring, cost allocation, compliance checks, and lifecycle management.
5. Detect and remediate missing tags, improper grouping, unclear ownership, or unallocated cost data.

## 1. Why Are Resource Governance and Classification Needed?

An Alibaba Cloud application may use VPC, ECS, OSS, ApsaraDB RDS, ACK, Function Compute, and monitoring services. When a system spans multiple projects or environments, the resource list quickly outgrows manual tracking. Operators must be able to answer:

- Which project does this ECS belong to, and is it in development or production?
- Who receives alerts and handles incidents for a bucket, database, or function?
- Is the development team allowed to modify production resources?
- How are the costs of the shop application, analytics, and shared infrastructure calculated?
- Which resources are temporary experiments and need to be reviewed for decommissioning?
- When sensitive data is detected, which team is responsible for protecting and recovering it?

**Resource governance** is the set of practices for organizing, authorizing, recording ownership, and auditing resources across their lifecycle. Alibaba Cloud provides tools that turn these requirements into operational workflows, but each enterprise still needs to define its own **classification conventions**.

### 1.1. Three Complementary Mechanisms

| Mechanism | What does it manage? | Scope and meaning | Use cases |
| --- | --- | --- | --- |
| **Resource Directory** | Alibaba Cloud accounts | Organizes multiple accounts into an enterprise hierarchy | Separating production, test, or business unit accounts |
| **Resource Group** | Resources within **a single account** | Each resource **that supports Resource Groups** belongs to exactly **one group** at a time | Managing ownership, granting group-level RAM permissions, tracking costs by group |
| **Tag** | **key:value** metadata attached to resources | A resource can hold multiple tags across multiple dimensions | Filtering by project, environment, owner, costcenter, expiration |

For example, an enterprise has production and sandbox accounts. Within each account, it creates Resource Groups for projects. Individual ECS instances, OSS buckets, and RDS instances carry tags for project, environment, operations team, and cost center.

~~~mermaid
flowchart TD
    RD["Resource Directory: organizes multiple accounts"]
    RD --> A["Production account"]
    RD --> B["Sandbox account"]
    A --> G1["Resource Group: rg-shop-prod"]
    A --> G2["Resource Group: rg-platform-shared"]
    B --> G3["Resource Group: rg-shop-dev"]
    G1 --> ECS["ECS: API application"]
    G1 --> RDS["RDS: orders"]
    G2 --> VPC["VPC: shared network"]
    G3 --> TEST["ECS: test environment"]
    ECS -. "project=shop, environment=prod" .-> META["Tag metadata"]
    RDS -. "owner=team-commerce" .-> META
    VPC -. "owner=team-platform" .-> META
~~~

This is a **classification diagram**, not a network routing diagram. Resource Groups do not automatically establish VPC security or connect ECS to RDS; those layers still require dedicated configuration.

## 2. Resource Group: Primary Governance Grouping for Resources

A Resource Group brings together supported resource types within the same account, even across multiple Regions. Groups can assist with locating resources, assigning RAM permissions, and analyzing costs. According to Alibaba Cloud documentation, resources that support grouping have key properties to note:

1. **One resource belongs to one group.** You cannot place the same ECS instance in both the shop group and the analytics group simultaneously. Additional classification dimensions must be expressed via tags.
2. **Contains resources within one account only.** A Resource Group in account A cannot contain resources from account B. Resource Directory supports governance across multiple accounts.
3. **There is a default resource group.** Resources that support grouping but are not assigned to a group may fall into the default group. This group should not become a dumping ground for unclassified resources.
4. **Not all services or resource types support grouping identically.** Check the supported product list and capabilities for creating, transferring, or searching by group.
5. **Groups do not create network boundaries.** VPCs, security groups, OSS policies, and authentication mechanisms still require separate configuration.

### 2.1. Choosing the Grouping Criterion

When choosing a grouping dimension, answer: **"Who holds primary responsibility and who needs operational permissions?"** You can group by project, environment, department, or owning unit; what matters is avoiding overlapping definitions.

Example for an organization with two projects, shop and analytics:

| Resource Group | Ownership scope | Primary administrator | Rules |
| --- | --- | --- | --- |
| **rg-shop-dev** | Shop workloads in development | team-commerce | Grant development permissions only in dev |
| **rg-shop-prod** | Shop production workloads | team-commerce-ops | Production modification permissions are controlled |
| **rg-analytics-prod** | Analytics production workloads | team-data | Authorization independent of shop |
| **rg-platform-shared** | Networking, monitoring, security, or shared components | team-platform | Do not grant full permissions to a single app team |
| **rg-sandbox** | Time-bound experimental resources | team-platform or lab team | Must have an owner and review date |

Avoid creating **rg-shop**, **rg-shop-prod**, and **rg-prod** simultaneously to classify the same set of resources along competing dimensions. Choose one consistent logic, such as **project + environment**, and express other dimensions with tags.

### 2.2. Shared Resources

A VPC, NAT Gateway, or logging system may serve both shop and analytics. Because a resource belongs to only one Resource Group:

- Place it in a shared group with the platform team as the operational owner.
- Use owner and costcenter tags to identify accountability contacts.
- Document consuming applications in a dependency table or governance system.
- If costs must be split, establish separate financial rules; do not assign the resource to the group of whichever project uses it most just to simplify reporting.

**Operational ownership** and **cost allocation target** can differ. The fact that a platform team owns the network infrastructure does not mean all network costs must be billed to that team's budget.

### 2.3. Impact of Transferring Groups

Alibaba Cloud supports transferring resources between Resource Groups within the same account for supported resource types and Regions. Official documentation notes that transferring groups does not automatically restart resources or change network configurations, but **RAM permissions granted by Resource Group may change**.

For example:

1. A dev team's RAM user is granted permission to operate ECS instances in **rg-shop-dev**.
2. An administrator transfers an ECS instance to **rg-shop-prod**.
3. Permissions scoped to the dev group may no longer apply to this ECS; permissions scoped to the prod group may begin to apply.

Before transferring groups, verify supported resource types, associated resources (disks, network interfaces, IPs, snapshots), RAM policies, automation roles, and cost reports. **Transferring a Resource Group does not transfer the account, Region, VPC, or account ownership.**

## 3. Tags: Multi-Dimensional Classification

A tag is a **key:value** pair attached to a resource. Example:

~~~text
project=shop
environment=prod
owner=team-commerce
costcenter=cc-042
service=checkout-api
managed-by=terraform
data-classification=confidential
~~~

- **project** is the key; **shop** is the value.
- A resource can have multiple keys, each with one clear meaning.
- Standardize lowercase spelling and allowed values; avoid mixing **prod**, **Prod**, and **production**.
- Tags support search, grouping, and input for certain policies/automation; **tags do not block network connections or establish security boundaries**.
- Never store tokens, AccessKeys, passwords, personal data, or business secrets in tags.

Alibaba Cloud provides **predefined tags** to standardize value dictionaries. Predefining tags does not automatically attach them to every resource. Tagging support, tag limits, and key/value constraints vary by product; consult the list of tag-supported services during implementation.

### 3.1. Sample Organizational Tag Set

The table below is a **recommended convention**, not mandatory Alibaba Cloud keys.

| Key | Sample values | Purpose | When required? |
| --- | --- | --- | --- |
| **project** | shop, analytics, platform | Project or system receiving benefit | All supported resources |
| **environment** | dev, stg, prod, sandbox, shared | Distinguish environments | All supported resources |
| **owner** | team-commerce, team-data, team-platform | Team receiving alerts and holding accountability | All supported resources |
| **costcenter** | cc-010, cc-042, cc-099 | Budget allocation | Resources requiring cost tracking |
| **service** | checkout-api, catalog, event-processor | Classify application component | Application workloads |
| **managed-by** | terraform, ros, console | Configuration management method | Recommended |
| **data-classification** | public, internal, confidential | Data classification level | Resources storing business data |
| **criticality** | tier1, tier2, tier3 | Priority level for recovery | Production |
| **lifecycle** | permanent, temporary | Long-lived or experimental resource | Recommended |
| **expires-on** | 2026-12-15 | Date to review/decommission | When lifecycle=temporary |

This tag set is sufficient to answer "whose is it, what does it do, which environment is it in, which budget pays for it, and how long is it kept?" Avoid turning every service attribute into a tag. **Region ID**, **resource ID**, and **resource type** already exist in platform metadata; duplicate them only if governance tools require it.

To keep tags from going stale quickly, use **stable team codes** for the owner instead of individual names or personal emails. Define how ownership is handed over when teams reorganize.

### 3.2. Key and Value Conventions

| Case | Inconsistent | Chosen standard convention |
| --- | --- | --- |
| Environment | PROD, production, Live | **environment=prod** |
| Project | Eshop, ShopApp, online-shop | **project=shop** |
| Operations team | DevTeam, A-Team, individual name | **owner=team-commerce** |
| Cost code | Finance, HCM-marketing, CC42 | **costcenter=cc-042** |
| Lab expiration | Free-text note in instance name | **lifecycle=temporary**, **expires-on=YYYY-MM-DD** |
| Sensitive data | Some say private, others say secret | Use standard list like **data-classification=confidential** |

Prefer lowercase keys, hyphens (kebab-case), short slug values, and controlled vocabularies. These are **internal conventions**; check character restrictions, reserved words, and per-service limits in Alibaba Cloud before applying them.

### 3.3. Cost Allocation Tags Differ from Regular Tags

A **cost allocation tag** is a key enabled for use in the cost allocation screens and data of **Expenses and Costs**. A tag attached to an ECS instance helps locate that ECS immediately, but is not used to split bills until that key is enabled for financial allocation.

Distinguish among:

1. **Tag attached to a resource:** Metadata for search/governance.
2. **Cost allocation tag enabled:** Key recognized for filtering/allocating costs in supported reports.
3. **Timing of financial data appearance:** Tags and billing data may take time to sync; applies to bills generated **after enabling**, and does not retroactively split previously issued bills.

If the finance team needs reports by project and costcenter, agree on and enable both keys **before** the desired reporting period.

## 4. Naming Resource Groups and Resources

Tags enable structured queries; display names help humans recognize resources in consoles, logs, and tickets. Do not rely on names as unique identifiers because some services allow duplicate names; in automation, always use the **resource ID**.

### 4.1. Group Naming Convention

An easy-to-adopt pattern:

~~~text
rg-{project}-{environment}

Examples:
rg-shop-prod
rg-shop-dev
rg-analytics-prod
rg-platform-shared
rg-sandbox
~~~

If an account hosts multiple applications and needs permission isolation by both project and environment, this is a sensible choice. If an enterprise authorizes primarily by business unit, another dimension may be chosen; maintain one consistent principle and designate an approver for changes.

### 4.2. Display Name Convention for Resources

Reference pattern:

~~~text
{app}-{env}-{role}-{region-short}-{ordinal}

shop-prod-api-sg-01
shop-prod-worker-sg-02
shop-dev-db-sg-01
platform-prod-logs-sg-01
~~~

Here, **sg** is an organization-defined shorthand, not a replacement for the official Region ID in Alibaba Cloud API calls. Different service types have **different naming rules**; for example, OSS bucket names cannot always use the same character set or length as ECS or Resource Group names.

A good convention produces readable names, uses an abbreviation dictionary, respects product character limits, avoids sensitive data, and avoids constant renaming when teams shift. Names are merely an identification aid; access control is still governed by RAM and service settings.

### 4.3. Tag Dictionary as a Deployment Contract

The YAML below is an **internal convention specification**, not syntax automatically enforced by Alibaba Cloud Resource Management:

~~~yaml
resource-governance:
  resource-group-pattern: "rg-{project}-{environment}"
  required-tags:
    project: ["shop", "analytics", "platform"]
    environment: ["dev", "stg", "prod", "sandbox", "shared"]
    owner: ["team-commerce", "team-data", "team-platform"]
    costcenter: ["cc-010", "cc-042", "cc-099"]
  conditional-rules:
    - when: "lifecycle=temporary"
      require: "expires-on"
    - when: "stores-business-data"
      require: "data-classification"
  shared-resources:
    group: "rg-platform-shared"
    owner: "team-platform"
~~~

Administrators can use this catalog during resource reviews or feed it into internal validation checks. Update the lists of projects, owners, and cost centers according to organizational workflows.

## 5. Classification Example for an E-Commerce Architecture

Suppose the **shop** project has APIs, RDS storing orders, OSS storing images, Function Compute handling events, plus a VPC network and logging platform shared with the analytics project.

| Resource | Recommended Resource Group | Key tags | Explanation |
| --- | --- | --- | --- |
| ECS running shop API | **rg-shop-prod** | project=shop, environment=prod, owner=team-commerce | Service belongs to shop |
| ApsaraDB RDS shop | **rg-shop-prod** | project=shop, data-classification=confidential | Order data requires classification |
| OSS bucket for shop images | **rg-shop-prod** | project=shop, service=product-catalog | Image storage costs tied to project |
| ACK workloads for shop | **rg-shop-prod**, depending on supported resource types | project=shop, owner=team-commerce | Verify Resource Group/tag support scope per ACK resource type |
| Function Compute image processing | **rg-shop-prod** if resource type is supported | project=shop, service=image-resizer | Function directly serves shop |
| Shared VPC/NAT Gateway | **rg-platform-shared** if supported | project=platform, environment=shared, owner=team-platform | Permissions and accountability belong to platform |
| Shared logging system | **rg-platform-shared** if supported | project=platform, costcenter=cc-010 | Track platform costs |
| Load-test ECS | **rg-sandbox** | project=shop, lifecycle=temporary, expires-on=2026-12-15 | Scheduled for decommissioning review |

**Important:** This table shows intended governance decisions. Do not assume all resources inside ECS/OSS/ACK/Function Compute support identical grouping and tagging operations. Check **Services that work with Resource Group** and **Cloud services that support tags** for your product/Region before implementing.

### 5.1. Rules for Shared Resources

For a shared VPC or logging system, grant modify/delete rights to the platform team; consuming projects receive only the permissions they truly need. Shared costs can be:

- Assigned to the platform costcenter if approved by finance.
- Split according to fixed rules, traffic volume, or another metric.
- Aggregated using **Financial Units/Cost Centers** and rules matching platform capabilities.

Do not try to place a resource into two Resource Groups; likewise, do not attach an inaccurate project tag just to make reports look "tidy." If resource consumers are multi-dimensional, maintain a dependency map or allocation data at the financial layer.

## 6. Implementation and Operations Workflow

### Step 1 – Build a Resource Inventory

Create an inventory containing: account, Region, product, resource ID, display name, Resource Group, project, environment, owner, costcenter, and lifecycle status. Filter for resources still in the default Resource Group or missing an owner. Identify resource types that do not support grouping/tagging so alternative metadata tracking can be arranged.

### Step 2 – Create Resource Groups

In the **Resource Management console**, open Resource Groups, create groups per the convention, and state their purpose. When creating new ECS or other resources, select the Resource Group in the form if supported by the service; in APIs or Infrastructure as Code, pass the product's corresponding resource group parameter (such as **ResourceGroupId** when supported by the API).

### Step 3 – Create and Attach Tags

1. Confirm keys, allowed value lists, and owners for each project.
2. Create predefined tags if a consistent selection list is needed.
3. Attach tags via the product console, Tag console, API, or deployment tools for supported resource types.
4. Read back tags to verify exact keys, values, and spelling.
5. Embed tagging in deployment templates so new resources start with complete metadata.

Do not bulk-assign owners without verifying actual accountability; wrong tags can send alerts or costs to the wrong team.

### Step 4 – Handle Existing Resources

For unclassified resources:

1. Confirm resource ID, account, owner, and dependencies.
2. Propose the new Resource Group and tags.
3. Check RAM policies, especially permissions granted by source/target group.
4. Transfer groups in small batches using Resource Group / Resource Search or appropriate APIs.
5. Re-read group status, tags, access permissions, related resources, and cost figures.

Alibaba Cloud provides **Automatic Resource Transfer** based on rules and mechanisms handling certain associated resources. Verify supported resource types, rule conditions, and RAM impact before enabling automation; do not assume every disk, network interface, IP, or snapshot moves automatically with ECS.

### Step 5 – Search Using Resource Center

**Resource Center** provides a unified view to search resources by account, Region, product, resource type, ID, name, or tag depending on permission scope. Useful checks include:

- Search all **project=shop** resources and compare against the expected inventory.
- Search group **rg-shop-prod** and verify member resources.
- Filter **environment=prod** to check ownership and sensitive data.
- Identify resources missing standard tags using inventory, detection tools, or exported spreadsheet comparisons.
- Check individual product consoles if a resource does not fully support Resource Center lookup.

Resource Center helps **locate and navigate** to resources; deleting or releasing billable resources usually must be performed in the respective service's console/API.

## 7. Resource Groups, Tags, and RAM Authorization

RAM allows granting permissions at the account or Resource Group scope in supported scenarios. A possible design:

| Identity/team | Permission scope | Need |
| --- | --- | --- |
| Shop developers | **rg-shop-dev** | Modify development resources |
| Shop operations team | **rg-shop-prod** | Operate production per workflow |
| Platform team | **rg-platform-shared** | Administer shared networking and infrastructure |
| Finance team | Appropriate cost report viewing rights | Analyze by Resource Group and cost allocation tags |
| CI/CD pipeline | Dedicated role/scope | Deploy applications without full account permissions |

Points to note when tying classification to permissions:

1. **Not all APIs/resource types support the same group-level scope.** Verify specific RAM actions per service.
2. **Service roles have specific limitations.** According to Alibaba Cloud documentation, a RAM role whose trusted entity is an Alibaba Cloud service cannot be granted group-level permissions the same way as standard RAM identities; design corresponding policies/conditions instead.
3. **Transferring Resource Groups can alter permissions.** Check both who loses access and who gains access after a transfer.
4. **Tag-editing permissions are also sensitive.** If using tag-based authorization, someone able to alter tags without oversight could affect authorization conditions. Restrict tag modification actions and monitor logs and policies.
5. **Tags and groups do not replace network/data protection.** ECS, VPC, RDS, and OSS still need security groups, private networking, bucket/RAM policies, encryption, and auditing.

**Scenario:** A RAM user with permissions on rg-shop-dev suddenly cannot modify an ECS instance. Check whether the ECS was moved to another group, what scope the policy uses, and whether the pipeline uses a special service role; do not open account-wide permissions just as a quick fix.

## 8. Cost Allocation and Control

### 8.1. Group-Based and Tag-Based Reporting

Resource Groups generally fit well when a group has clear ownership and financial accountability. Tags enable multi-dimensional analysis—for example, across both **project** and **costcenter** at once.

Cost governance workflow:

1. Attach complete **project**, **costcenter**, and **owner** tags to supported resources.
2. In **Expenses and Costs → Cost Allocation → Cost Allocation Tags**, enable the required tag keys; menu paths may differ by console version.
3. Wait for data synchronization and inspect the appropriate Bill details, Split bill details, or Cost Analysis views.
4. Address untagged items, unidentified owners, or shared costs.
5. Set budgets/alerts by project or financial unit; periodically check for resources no longer needed.

According to Alibaba Cloud, unenabled tag keys **are not used for allocation in corresponding cost reports**. Newly enabled tags **do not retroactively split past bills**, and reporting also has latency. This must be factored into financial closing schedules.

### 8.2. Shared Cost Allocation Example

Suppose a monthly report shows the following items (using **hypothetical** USD figures for practice only):

| Line item | Cost | Initial classification |
| --- | ---: | --- |
| Shop production | 460 USD | shop |
| Analytics production | 300 USD | analytics |
| Shared network/logging | 240 USD | platform-shared |
| **Total** | **1,000 USD** | Must be fully allocated without double-counting |

If the financial rule allocates shared costs **60%** to shop and **40%** to analytics, then:

- Shop receives an additional **144 USD**, totaling **604 USD**.
- Analytics receives an additional **96 USD**, totaling **396 USD**.
- The sum remains **1,000 USD**.

In practice, you can use **Financial Units/Cost Centers** and rules by account, group, tag, or product type within tool capabilities. Reconcile shared resources, recognition timing, and product charges that cannot be tagged directly.

### 8.3. Temporary Resources and Waste Prevention

Attach **lifecycle=temporary** and **expires-on=YYYY-MM-DD** to lab resources. Upon expiration, the custodian must:

- Confirm whether an extension is needed and who approves it.
- Check data, backups, and dependent resources.
- Decommission via the service console/API if no longer needed.
- Verify that disks, snapshots, IPs, traffic, log retention, and related charges do not continue incurring unexpected costs.

Tags help locate expired resources; **tags do not automatically delete or stop resources** unless explicit automation is deployed.

## 9. Tag Policy, Cloud Config, and Drift Detection

A tag catalog is only valuable when applied consistently. Alibaba Cloud supports **Tag Policy** to standardize tags and, across supported products, can detect violations, auto-remediate, or block certain invalid operations before completion. **Cloud Config** can help evaluate resource configurations and compliance.

### 9.1. Four Governance Levels

| Level | Implementation | Things to watch |
| --- | --- | --- |
| **Guidance** | Naming/tag standards, IaC templates, review checklists | Easy to roll out, still easy to forget tags |
| **Detection** | Resource Center/inventory, Tag Policy, or Cloud Config | Check exact supported resource types and scope |
| **Remediation** | Fix via tickets or supported automatic remediation | Avoid assigning the wrong owner and altering permissions |
| **Prevention** | Tag Policy pre-event interception where supported | Test pipelines first because resource creation commands may be rejected |

**Tag inheritance:** Alibaba Cloud supports certain scenarios where resources **inherit Resource Group tags through Tag Policy**. Do not assume tags on a group **automatically propagate by default** to all resources. Configure the policy, scope, and keys, and verify results per resource type.

### 9.2. Suggested Validation Rules

The following is **pseudocode describing internal rules**, not Alibaba Cloud CLI/API commands:

~~~text
For each resource in supported tagging scope:
    Require project, environment, owner, costcenter.
    Allow environment only in dev, stg, prod, sandbox, shared.
    Require expires-on if lifecycle = temporary.
    Require data-classification if resource stores business data.
    Warn if group = rg-shop-prod and environment != prod.
    Warn if owner is not in current team registry.
    Export violations with resource ID, account, region, owner.
~~~

### 9.3. Tracking Metrics

| Metric | Formula / observation method | Meaning |
| --- | --- | --- |
| **Tag coverage** | Compliant tagged resources / resources in mandatory & tag-supported scope | Taxonomy adoption |
| **Default group backlog** | Group-supported resources still in the default group | Resource creation workflows bypassing classification |
| **Valid owner** | Resources whose owner is in the active team directory | Quality of accountability metadata |
| **Group-tag consistency** | Resources whose project/environment aligns with group conventions | Detects conflicting classifications |
| **Unattributed cost** | Costs not assigned to a costcenter / total costs in scope | Financial governance issue |
| **Expired sandbox resources** | Temporary resources with past expiration dates not yet reviewed | Risk of abandoned resources |

Do not include resources **that do not support tagging** in the mandatory denominator of tag coverage if the rule cannot apply; log exceptions and track them in a separate inventory.

## 10. Lifecycle Resource Governance

~~~mermaid
flowchart LR
    A["Resource request"] --> B["Select owner, project, costcenter"]
    B --> C["Select Resource Group and tags"]
    C --> D["Create resource / IaC"]
    D --> E["Verify RAM, inventory, costs"]
    E --> F{"Resource still needed?"}
    F -- "Yes" --> G["Review owner, tags, and expiration"]
    G --> E
    F -- "No" --> H["Hand over / backup / decommission"]
    H --> I["Check ancillary resources and billing"]
~~~

The lifecycle applies to ECS, OSS, RDS, containers, and serverless resources, though decommissioning steps vary:

- **Initiation:** The requester provides project, environment, owner, costcenter, purpose, and duration.
- **Deployment:** Assign groups/tags at creation time, grant least privilege, confirm security and monitoring configurations.
- **Operations:** The owner handles alerts, backups, costs, permission changes, and compliance checks.
- **Change:** When transferring projects or owners, update tags, Resource Group if needed, RAM, and allocation rules.
- **Retirement:** Check data and dependencies before decommissioning; reconcile post-action charges.

## 11. Practice Lab: Standardizing Resources for Two Projects

**Scenario:** In a test account, there are a shop API ECS, a test RDS, an OSS bucket holding images, a shared VPC, and a load-test ECS running for over a month. Currently, RDS is in the default resource group, several resources lack owners, and environment tags mix **Prod** with **prod**.

### Part A – Convention Design

Design:

1. A list of Resource Groups for **shop-dev**, **shop-prod**, **analytics-prod**, and **shared**.
2. A standard tag table with project, environment, owner, costcenter, lifecycle, and expires-on.
3. Rules for handling shared resources, resources storing sensitive data, and resources that do not support grouping/tagging.
4. A RAM permission matrix: developers operate dev, the production team has dedicated rights, and platform operates the shared network.

**Expected deliverables:** Group diagram, key:value catalog, accountable owners, two drift-check rules, and one shared-cost allocation rule.

### Part B – Actions in an Authorized Lab Environment

1. Create Resource Groups **rg-shop-dev** and **rg-sandbox**, with descriptions.
2. Select a test ECS you manage; check grouping capabilities for the product/Region.
3. Place the ECS in **rg-shop-dev** with tags **project=shop**, **environment=dev**, **owner=team-commerce**, **costcenter=cc-042**.
4. Locate the ECS in Resource Center by resource ID, Resource Group, and tag; record results.
5. Evaluate RAM permissions before attempting to transfer the ECS to **rg-sandbox**. Transfer only if permissions and lab resources allow; verify post-transfer.
6. Open **Cost Allocation Tags** and identify the steps to enable **project** and **costcenter**. No actual charges need to be incurred to complete the description.
7. Release only the lab resources created for the exercise; check related resources that might incur charges.

### Part C – Governance Troubleshooting

| Situation | What to investigate | Expected outcome |
| --- | --- | --- |
| Group is rg-shop-prod but tag says environment=dev | Is the group or tag wrong? Who may edit it? | Verify owner, configuration source, and approved change |
| Developer cannot operate ECS after group transfer | Did group-level permissions change? | Check policy, scope, and role without loosely opening account-wide access |
| Costcenter tag exists but is missing in reports | Is the cost allocation tag enabled? | Check effective date, data latency, and bill type |
| Shared VPC is tagged project=shop | Who actually administers it, and who should pay? | Move to platform ownership and document allocation rules |
| ECS creation pipeline rejected when Tag Policy enabled | Which key or value is missing? | Update template per taxonomy and retry within supported scope |

### Passing Criteria

A lab submission passes if it includes classification documentation, verifies Resource Groups/tags on supported resources, explains RAM impact, shows how to enable cost allocation tags, and defines a workflow for shared/temporary resources.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating Resource Group as a bag of arbitrary labels | Cannot put one resource in multiple groups | Pick one primary ownership dimension and use tags for the rest |
| Dumping production into the default resource group | Lack of clear permission boundaries and ownership | Create groups per convention, audit, and transfer carefully |
| Using multiple names for the same environment | Incomplete filtering/reporting | Standardize values, create policies/checklists |
| Assuming tags provide network protection | Unintended access or connections | Use RAM, security groups, VPCs, policies, and encryption |
| Transferring groups without reviewing RAM | Loss of legitimate access or unintended privilege grants | Review permissions before and after transfer |
| Assuming group tags automatically inherit to all members | New resources still lack tags | Configure supported Tag Policies and verify |
| Assuming adding tags splits historical bills | Financial reports incomplete or inaccurate for past periods | Enable cost allocation tags early and record effective date |
| Not managing shared resources | Unclear owner, misallocated costs | Use a shared group and financial allocation rules |
| Using names instead of resource IDs in automation | Wrong resource targeted when names duplicate or change | Use IDs as reference keys |
| Storing secrets in tags | Metadata exposed in operational tools/reports | Use dedicated secret management mechanisms |
| Including tag-unsupported products in coverage KPIs | Skewed compliance conclusions | Scope KPIs by supported product types |

## 13. Knowledge Self-Check

**1. A shop ECS is both in production and operated by team-commerce. Does it need three Resource Groups?**

No. Resource Group represents primary ownership; use tags to express project, environment, and owner. An ECS belongs to exactly one Resource Group at a time.

**2. What problem does Resource Directory solve that Resource Group does not?**

Organizing and governing **multiple accounts**; Resource Group holds resources within **a single account** only.

**3. Why might changing a Resource Group stop CI/CD or developers from modifying an ECS?**

RAM permissions can be scoped to a group. When the ECS transfers groups, the source group permissions no longer apply as before; inspect service roles and specific policies.

**4. Why might a costcenter tag appear on an ECS yet not show up in Cost Analysis?**

Check whether the key has been enabled as a cost allocation tag, invoice issuance timing, data latency, and cost-type scope.

**5. How should a NAT Gateway shared by two projects be classified?**

Place it in a platform-managed group if supported with a clear owner; apply cost allocation rules across the benefiting projects.

**6. Should passwords or tokens be put in tags for easier administration?**

No. Tags store only non-sensitive governance metadata; secrets must be handled by appropriate security mechanisms.

**7. Why can't you require 100% tag coverage KPI across all resources without filtering by product type?**

Because some resource types do not support tagging; measure within the supported scope and record exceptions.

## 14. Glossary

| Term | Meaning |
| --- | --- |
| **Resource Directory** | Organizes multiple Alibaba Cloud accounts into an enterprise hierarchy |
| **Resource Group** | Logical group aggregating resources inside a single account for governance |
| **Tag** | Key:value pair classifying resources across multiple dimensions |
| **Predefined tag** | Pre-configured tag definition for consistent usage |
| **Tag Policy** | Mechanism to standardize, audit, and enforce tags within supported scope |
| **Resource Center** | Tool to view/search resources by account, Region, product, ID, name, and tags |
| **RAM** | Resource Access Management, managing identities and permissions |
| **Cost allocation tag** | Key enabled for use in cost allocation |
| **Financial Unit / Cost Center** | Group or rule assigning costs to meet financial needs |
| **Taxonomy** | Unified rules for classification dimensions, names, keys, and values |
| **Drift** | Discrepancy between actual configuration and approved conventions |
| **Least privilege** | Granting only the minimum permissions necessary |

## Official Reference Documentation

The links below help verify service support, limits, and procedures as services evolve:

1. [What is Resource Group? – Alibaba Cloud](https://www.alibabacloud.com/help/en/resource-management/resource-group/product-overview/resource-group-overview).
2. [Best practices for designing resource groups](https://www.alibabacloud.com/help/en/resource-management/resource-group/use-cases/best-practices-for-designing-resource-groups).
3. [Resource grouping best practices](https://www.alibabacloud.com/help/en/resource-management/resource-group/use-cases/resource-grouping-best-practices).
4. [Comparing Resource Directory, Resource Group, and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services).
5. [Manually transfer resources between resource groups](https://www.alibabacloud.com/help/en/resource-management/resource-group/user-guide/resource-manual-transfer-group).
6. [Grant resource group-level permissions to a RAM identity](https://www.alibabacloud.com/help/en/resource-management/resource-group/user-guide/add-ram-authorization).
7. [Best practices for tag design](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/best-practices-for-tag-design).
8. [Categorize resources with tags](https://www.alibabacloud.com/help/en/resource-management/tag/getting-started/bind-custom-tags-to-resources).
9. [Overview of tag policies](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/overview).
10. [Resource Center overview](https://www.alibabacloud.com/help/en/resource-management/resource-center/product-overview/resource-center-overview).
11. [Cost allocation tags – Expenses and Costs](https://www.alibabacloud.com/help/en/user-center/cost-label).
12. [Cost allocation management – Expenses and Costs](https://www.alibabacloud.com/help/en/user-center/revenue-management/).

**Key takeaway:** Resource Groups answer **"which team holds governance responsibility for this resource?"**, while tags describe **"what classification attributes does this resource have?"** Only when combined with RAM, inventory, compliance checks, and cost reporting does classification become an auditable governance process.
