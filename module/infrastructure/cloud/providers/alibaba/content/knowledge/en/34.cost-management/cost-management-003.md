# Cost Allocation by Account, Resource Group, and Tag on Alibaba Cloud

## 1. Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud from accounts, permissions, VPC, ECS, OSS, and databases to containers, serverless, event integration, security, monitoring, and cost control. This lesson belongs to the **Cost Management** chapter and answers the question: **which cloud charges belong to which team, product, project, and environment?**

By the end of this lesson, learners can:

1. Distinguish the three cloud organization dimensions: **Alibaba Cloud account / Resource Directory**, **Resource Group**, and **tag**.
2. Design a classification scheme for Java/Spring Boot applications on ECS, ACK, RDS, OSS, ALB, and shared services.
3. Configure tag keys used in **Cost Allocation Tags** and verify them in **Expenses and Costs**, **Split Bills**, and **Cost Analysis**.
4. Combine resource data with **Financial Units / Cost Centers** to build reports for departments, projects, and environments.
5. Allocate shared costs using justified ratios while preserving the original total and managing the **Unallocated** bucket.
6. Distinguish bill, payable amount, amortized cost, subscription, resource plans, and discounts when reporting.
7. Organize budgets, alerts, tagging policies, reconciliation, and a monthly allocation calculation lab.

### Real-World Scenario

A company runs two Java applications: **Shop API** and **Learning Platform**. Shop runs on ECS with RDS MySQL; Learning runs on ACK using RDS and OSS. Both share a NAT Gateway, a single SLS monitoring cluster, WAF, and network infrastructure. The Alibaba Cloud bill contains line items for ECS, RDS, OSS, NAT, SLS, and other resources, but does not directly state how much the Shop or Learning team owes.

We need to determine:

- Which resources belong to which team, and do they have an owner?
- How should production and test account charges be viewed separately?
- Which tag values represent project, environment, and accounting cost center?
- How are costs of a shared ACK cluster split across multiple namespaces?
- How is a NAT Gateway or SLS project shared by two teams allocated?
- Is the monthly cost being viewed finalized yet, and are the figures on the same cost basis?

**Cost allocation** creates a management view; it **does not change the amount Alibaba Cloud charges** and does not automatically transfer payment liability between accounts.

### Showback vs. Chargeback

| Practice | Meaning | Scenario |
| --- | --- | --- |
| **Cost visibility** | Viewing costs by user, resource, and product | Engineering dashboard |
| **Showback** | Sharing internal cost reports with teams without formal billing transfers | Platform reports to Shop and Learning |
| **Chargeback** | Formally allocating costs into budgets or cost centers | Internal accounting books charges to CC100/CC200 |
| **Cost optimization** | Using allocation data to optimize | Identifying idle ECS, rising egress, and SLS spend |

## 2. How Do Account, Resource Group, and Tag Differ?

### 2.1. Comparison Table

| Dimension | Boundary | Purpose | Limitations |
| --- | --- | --- | --- |
| **Alibaba Cloud account** | Account level; uses Resource Directory to organize multiple accounts | Isolate environments/business units, access control, account-level reporting | One account can hold multiple projects; account hierarchy does not automatically merge finances |
| **Resource Group** | Resources within **a single account** | Group resources for RAM permissions and cost aggregation | A resource belongs to one Resource Group at a time; cannot span across accounts |
| **Tag** | `key=value` pairs attached to supported resources | Multi-dimensional: project, environment, owner, cost-center | Must check product support, enable Cost Allocation Tag keys, and verify bill granularity |

Per Alibaba Cloud documentation, **Resource Directory** suits multi-account management, while **Resource Groups** and **tags** organize resources within each account. Do not treat these three concepts as mutually interchangeable substitutes.

For example, a Shop ECS instance has:

~~~text
Account:        shop-prod
Resource Group: rg-shop-compute
Tag project:    shop
Tag environment:prod
Tag owner:      team-shop-platform
Tag cost-center:CC100
Tag allocation: direct
~~~

The account shows Shop's production environment; the Resource Group shows the compute management unit; tags show project, environment, and cost center. Costs can be filtered across all dimensions where the charge type and billing features support them.

### 2.2. Multi-Account Logical Diagram

~~~mermaid
flowchart TB
    RD["Resource Directory<br/>Enterprise organization"] --> A["shop-prod account"]
    RD --> B["learning-prod account"]
    RD --> C["shared-services account"]
    RD --> D["sandbox-dev account"]
    A --> AR["Resource Group: rg-shop-compute / rg-shop-data"]
    B --> BR["Resource Group: rg-learning-app / rg-learning-data"]
    C --> CR["Resource Group: rg-network-shared / rg-observability"]
    AR --> AT["project=shop<br/>environment=prod<br/>cost-center=CC100"]
    BR --> BT["project=learning<br/>environment=prod<br/>cost-center=CC200"]
    CR --> CT["allocation=shared<br/>owner=platform"]
    AT --> BILL["Expenses and Costs<br/>Bills + Split Bills"]
    BT --> BILL
    CT --> BILL
    BILL --> FU["Financial Units<br/>Direct + Shared rules"]
    FU --> SB["Showback / Chargeback<br/>Budgets & review"]
~~~

**Note:** Resource Groups and tag objects belong to resources inside each individual account; a group created in `shop-prod` does not automatically exist in `learning-prod`. Cross-account reporting requires valid financial permissions on the management/billing account and member accounts.

## 3. Designing the Account Structure

### 3.1. Three Common Models

| Model | Example | When Appropriate | Risks |
| --- | --- | --- | --- |
| Single shared account | `main` holds dev, staging, prod | Labs or very small organizations | Requires strict RAM/RG/tag controls; harder isolation |
| Account per environment | `dev`, `staging`, `prod` | Isolate risk and budgets by environment | Multiple products sharing an account still need RG/tags |
| Account per product and environment | `shop-prod`, `learning-prod`, `shared-services` | Multi-owner production with high isolation needs | More roles, networking links, CI/CD, and billing configs |

Choose accounts based on risk, ownership, control requirements, and operations—**do not create dozens of accounts merely to replace tagging**.

### 3.2. Resource Directory Does Not Mean Bills Merge Automatically

**Resource Directory** manages the account organizational structure. Multi-account bill visibility and payment relationships are governed by **Expenses and Costs / Enterprise Financial Management or Enterprise Account Center** and the actual member relationship type.

A cost table must separate:

- **Resource owner account:** account that actually owns the resource.
- **Billing/payment account:** account issuing/paying the bill per the financial relationship.
- **Management account:** organizational governance or enterprise data visibility.
- **Cost owner:** internal unit receiving the allocation, e.g., CC100 Shop.

Under centralized payment, an ECS instance can still belong to `shop-prod` even when the bill is settled by the management account's finance team. Use the **account identifier** in the bill as the reconciliation key, not mutable aliases.

### 3.3. Account Inventory Convention

~~~text
Account alias: shop-prod
Environment: prod
Business unit: Retail
Cost center default: CC100
Technical owner: Team Shop Platform
Finance owner: Shop Finance
Default tag policy: mandatory on supported resources
Shared resource owner: Platform Shared (CC900)
~~~

For resources shared across multiple accounts, maintain a `shared-services` account or a clear owning group, then allocate costs by usage or approved ratios. Do not randomly assign shared costs to whichever account was created first.

## 4. Using Resource Groups Within an Account

### 4.1. What Do Resource Groups Help With?

Alibaba Cloud Resource Groups organize resources sharing similar lifecycles or owners and can be used to grant group-scoped RAM permissions, filter inventory, and view cost data. Each resource belongs to **one** Resource Group at a time; some services have limitations on grouping or moving groups.

Example for `shop-prod`:

| Resource Group | Owner | Sample Resources | Value |
| --- | --- | --- | --- |
| `rg-shop-compute` | Shop Platform | Supported ECS or compute resources | Track app runtime costs |
| `rg-shop-data` | Data Team | Supported RDS, OSS resources | Track data/backup costs |
| `rg-shop-edge` | Network Team | Supported ALB, EIP, or network resources | Separate network and egress |
| `rg-shop-observability` | SRE | Supported SLS projects or monitoring resources | Manage log retention and observability fees |

A small system may choose a single `rg-shop` group instead of too many groups; what matters is **clear grouping rationale and accountability**. Do not assume every bill line item carries Resource Group values at the same level of detail.

### 4.2. Setup Workflow

1. Switch to the target account and open **Resource Management → Resource Group**.
2. Create groups following published naming conventions and owners.
3. Assign supported resources to groups during provisioning or migrate legacy resources through an approved process.
4. Scope RAM policies to groups where the resource type/action supports it.
5. Verify in inventory, **Resource Center**, or product consoles that resources sit in the intended groups.
6. Check **Split Bills** or **Cost Analysis** to confirm cost visibility by Resource Group.
7. Track resources still sitting in the default group or lacking an identified owner.

**New billing UI:** 2026 Alibaba Cloud documentation notes that the Resource Group column is no longer in **Bill Details** in certain newer versions; view or filter **Resource Group** in **Cost Allocation → Split Bills**. Do not infer from a missing column that Resource Groups no longer exist.

### 4.3. Resource Groups Do Not Replace Tags

An ECS instance in `rg-shop-compute` can still carry:

~~~text
project=shop
environment=prod
service=checkout-api
owner=team-shop
cost-center=CC100
allocation=direct
managed-by=terraform
~~~

Groups serve organization and access control; tags enable multi-dimensional filtering and cross-group cost analysis, such as total production spend across all products.

## 5. Designing Standardized Tags

### 5.1. Recommended Governance Tag Set

| Tag Key | Example Values | Function |
| --- | --- | --- |
| `project` | `shop`, `learning` | Subject using the resource |
| `environment` | `dev`, `staging`, `prod` | Lifecycle classification |
| `cost-center` | `CC100`, `CC200`, `CC900` | Link to accounting |
| `owner` | `team-shop` | Accountable team/person |
| `service` | `checkout-api` | Microservice cost |
| `allocation` | `direct`, `shared`, `unallocated` | Allocation category |
| `managed-by` | `terraform`, `ack`, `manual` | Trace deployment source |
| `lifecycle` | `persistent`, `ephemeral` | Assist resource cleanup |

Values must standardize **casing, delimiters, and valid vocabularies**; do not simultaneously use `Shop`, `shop-api`, and `shop` when all three refer to the same project. Tag keys/values appear in inventories and reports, so never put passwords, tokens, customer data, or personal secrets in tags.

### 5.2. Having Tags Does Not Guarantee Allocation Data

Not every resource type or bill item supports tags at the required granularity. For example:

- ECS/RDS usually have instances that can be identified and tagged at the appropriate level.
- OSS may generate raw bills at the region level and be broken down by bucket via **Split Bills**.
- EIP, CDN, snapshots, or data charges may have split items whose IDs do not match the main product's resource ID.
- A shared ACK cluster hosting multiple namespaces consumes ECS nodes, EBS/disks, ALB, traffic, and logs; a tag on the cluster **does not automatically generate cost per namespace**.
- Support fees, adjustments, and certain commitment models do not always map directly to a single instance.

Therefore, verify **Supported cloud services**, billing granularity, and whether each line carries a split item/instance/tag before promising "100% cost by tag."

### 5.3. Cost Allocation Tags Must Be Enabled

In **Expenses and Costs**, **Cost Allocation Tags** let you specify which tag keys are recorded/displayed in cost reports.

Workflow:

1. Attach tags to resources in service consoles, the Tag console, or automatically via IaC/API.
2. Open **Expenses and Costs → Cost Allocation → Cost Allocation Tags** or equivalent path depending on console version.
3. Activate the feature if the account has not enabled it yet.
4. Select and **Enable** keys such as `project`, `environment`, and `cost-center`.
5. Check after the sync interval; new tags can take time to appear in the list.
6. View charges incurred after the enablement timestamp in Cost Analysis and Split Bills.

**Historical and timing limits:**

- A key attached to a resource but **not yet enabled** does not automatically appear in cost allocation reports.
- Enabling a key today **does not retroactively relabel bills already issued** before the enablement date. Adding tags after consumption also does not alter historical bills.
- Per Alibaba Cloud docs, some values may appear starting at **T+1**, while split-type product data can take longer.
- When finance needs historical adjustments, maintain a separate approved adjustment table; never alter raw reports to pretend the metadata existed earlier.

Official source: [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label).

### 5.4. Tagging in IaC and Pipelines

A Terraform module can standardize tag data and pass it into the `tags` field of each **supported** resource type:

~~~hcl
locals {
  cost_tags = {
    project     = "shop"
    environment = "prod"
    cost-center = "CC100"
    owner       = "team-shop"
    allocation  = "direct"
    managed-by  = "terraform"
  }
}

# Pseudocode: assign local.cost_tags to tags of supported resources.
# If the resource supports resource_group_id, assign the group from input.
# Check the aliyun/alicloud provider schema for the exact resource type used.
~~~

A gate in CI/CD:

~~~text
IF resource supports tags AND lacks project/owner/environment:
    BLOCK provisioning or create a time-bound exception
IF environment=prod AND cost-center is invalid:
    REQUIRE finance approval
IF allocation=shared:
    REQUIRE shared-cost owner and allocation rule
AFTER deployment:
    VERIFY actual account, Resource Group, tags, and resource ID
~~~

Do not block the entire pipeline if a product **does not support tags**; instead, assign an alternative allocation method and log the exception in inventory.

## 6. Data Sources: Bills, Split Bills, and Cost Analysis

### 6.1. Do Not Confuse Report Types

| Report/Tool | Function | Key Reminders |
| --- | --- | --- |
| **Bill Details** | Line items by billing cycle, account, product, item | Granularity varies across products |
| **Split Bill Details** | Breakdown to bucket, EIP, domain, snapshot, Resource Group, or supported split item | For internal allocation; does not replace payment documents |
| **Cost Analysis** | Trend analysis by account, product, Resource Group, tag, financial unit, region... | Always match cost type and time period |
| **Cost Details / Amortized Cost** | Spreads subscription, plan, and savings charges over time or resources | Depends on billing version and support level |
| **Financial Units / Cost Center** | Groups costs into internal units with rules and shared allocation | Check rule priority order and latency |
| **Budget Management** | Budgets and actual/forecast alerts | Alerts are not hard spending caps |

Per Alibaba Cloud docs, **Split Bills** can split OSS by bucket, CDN by domain, snapshots by ECS instance, or other split items when supported by the product. For instance, an OSS line in Bill Details may aggregate by region, whereas Split Bills lines contain the bucket/split item. Always pull the right data source for the question.

### 6.2. Cost Data Pipeline

~~~mermaid
flowchart LR
    I["Resource inventory<br/>account / group / tag"] --> B["Bill Details<br/>cost source"]
    B --> S["Split Bills<br/>split to supported items"]
    I --> S
    S --> M["Mapping owner/project/cost-center"]
    M --> F["Financial Units<br/>direct/shared rules"]
    F --> O["Showback/Chargeback"]
    O --> Q["Budget + cost review"]
    B --> R["Finance reconciliation"]
    F -. "Verify total matches" .-> R
~~~

### 6.3. Keys for Reconciliation

A cost record should retain:

~~~text
billing_period / usage_start / usage_end
resource_owner_account_id
billing_account_id
product / billing_item
region / zone
instance_id / split_item_id
resource_group_id
resource_tag_snapshot
pricing_model
cost_type
amount / discount / payable_amount
currency
source_bill_line_id
allocation_rule_version
allocation_method
~~~

This is an illustrative governance schema, **not a verbatim list of Alibaba Cloud API fields**. Use a composite key including account ID, bill line, product, period, and instance/split item ID to avoid duplicates when consolidating multiple accounts. ECS or bucket display names can change; display names alone are insufficient as unique keys.

### 6.4. Latency and Settlement Cutoffs

- Cost allocation tag/bill data can take a day or more to sync.
- When editing **Financial Unit rules** or moving resources, cost views can lag by roughly **48 hours**; split-type products like OSS and snapshots can lag by **72 hours**.
- **Split Bills** and monthly bill details follow their own finalization schedules; intra-month numbers are provisional.
- Some **Cost Details (New)** capabilities roll out in phases and do not necessarily hold full history prior to version upgrade.

Never use today's numbers to claim a resource has zero cost, nor use provisional data as final accounting evidence. Check the cutoff schedule in applicable docs and the bill's time zone.

## 7. Financial Units / Cost Center

### 7.1. Turning Technical Metadata into Financial Structure

~~~text
Company
├── Retail
│   └── CC100 Shop
│       ├── Production
│       └── Development
├── Education
│   └── CC200 Learning
│       ├── Production
│       └── Development
└── Platform
    ├── Shared Networking
    ├── Shared Observability
    └── Unallocated
~~~

**Financial Units** in Expenses and Costs aggregate costs via rules based on account, product, resource instance, Resource Group, tag, and region, mapping spend to cost centers. A financial unit **does not** change Resource Groups, RAM policies, VPCs, or where an ECS instance runs.

### 7.2. Rules and Precedence

| Case | Approach |
| --- | --- |
| Resource manually assigned per approved decision | Use **manual assignment** with an owner |
| Child resource has a system-supported follow-allocation relationship | Follow the source object's unit |
| Resource tagged `cost-center=CC100` | Map to CC100 Shop |
| Resource tagged `cost-center=CC200` | Map to CC200 Learning |
| Resource tagged `allocation=shared` | Route to Shared Pool then apply shared-cost rules |
| Resource lacks metadata/matches nothing | Route to Unallocated for remediation |

In Alibaba Cloud docs, general precedence is: **manual assignment > follow-allocation > automatic allocation**. If multiple automatic rules match, the order of financial units in the tree affects the outcome; once one rule applies, subsequent rules may not run.

**Important:** when a single rule specifies both a Resource Group condition and a Tag condition, the combination behavior may be **OR**, not AND as many assume. Always verify rule logic/preview in the console rather than guessing. See [Financial units](https://www.alibabacloud.com/help/en/user-center/cost-center-1).

### 7.3. Console Configuration

1. Open **Expenses and Costs → Cost → Cost Allocation → Cost Center**.
2. Create financial units by project/unit and environment branches if needed.
3. Build rules from accounts, Resource Groups, tags, or products present in the bill.
4. Use **Preview** if supported by your console version; inspect resources matching multiple rules.
5. Review **manual assignment**, follow-allocation, and automatic priority.
6. Create shared cost pools and allocation ratios approved by owners/Finance.
7. Inspect **All Resources / Unallocated** views.
8. Wait for data refresh and cross-check Split Bills and the original bill source.
9. Archive the policy version, effective date, and approver in records.

### 7.4. Never Change Rules Silently Mid-Period

Suppose Shop splits into two business units starting December. Editing tags or cost-center mappings mid-month shifts prior/post-change ownership. Decide the **effective billing period**, version the rules, and state whether internal historical reports are restated. Never mix two periods' rules and claim usage rose or fell.

## 8. Classifying Direct, Shared, and Unallocated Costs

| Category | Example | Rule |
| --- | --- | --- |
| **Direct** | Dedicated ECS for Shop, dedicated RDS for Learning | Assign 100% to the exact owner/account/group/tag |
| **Shared Infrastructure** | NAT Gateway, WAF, Bastionhost, SLS platform | Allocate by metrics, capacity, or internal ratios |
| **Shared Compute** | Shared ACK cluster across namespaces | CPU/memory usage or requests/allocatable per policy |
| **Commitment/Discount** | Subscriptions, savings plans, resource plans | Define cost basis and who receives the benefit |
| **Unallocated** | Untagged resources, unsplit bills, unclear charges | Hold in Unallocated, find owner, never arbitrarily spread |
| **Corporate charge** | Support/adjustments without a product owner | Separate policy with approval |

### 8.1. Shared Cost Allocation Drivers

| Product | Potential Drivers | Caveats |
| --- | --- | --- |
| Shared ECS | CPU/memory or dedicated resource share per app | Do not split solely by process count |
| ACK cluster | CPU/memory requests/usage, node cost, overhead | One tiny pod is not equal to one large pod |
| Shared OSS | GB-month, API requests, data transfer by bucket/prefix | Split bills may be at bucket level, not per prefix |
| NAT/egress | Traffic bytes per app or approved ratio table | Do not split equally if usage is heavily skewed |
| ALB/WAF | Requests, traffic, domain, or supported usage units | Includes fixed fees and overhead |
| SLS | Ingestion GB, retention/GB-day, queries by project/logstore | Do not use server count in place of actual ingestion |
| Bastionhost | Asset count/using teams or keep in Platform | Do not dump entirely on the team that created the instance |
| Shared RDS | Database/tenant usage or policy ratio | Schema-level tags do not auto-generate per-schema RDS bills |

Which driver to pick depends on metric reliability and collection cost. When usage metrics are absent, Finance may approve an **equal split** or fixed share, but document it as a policy split rather than measured consumption.

### 8.2. Avoiding Double-Counting Costs

A USD 100 shared charge allocated USD 60 to Shop and USD 40 to Learning **must not also have USD 100 left inside Platform** in the final total. Distinguish:

- Shared Pool **before allocation**: where original charges accumulate.
- Allocated Shared Cost **after allocation**: child lines by owner.
- Shared residual: unallocated remainder, only when data is insufficient or policy retains it centrally.

Allocated child lines should store `source_bill_line_id` and share weight to verify that the sum of child lines **equals** the source line.

## 9. Sample Calculation Exercise

Assume USD figures are in the same period, on the same cost basis, and purely **illustrative**, not Alibaba Cloud market prices.

| Line | Account | Resource Group | project | Product | Cost USD | Type |
| --- | --- | --- | --- | --- | ---: | --- |
| 1 | shop-prod | rg-shop-compute | shop | ECS | 120 | Direct Shop |
| 2 | shop-prod | rg-shop-data | shop | RDS | 60 | Direct Shop |
| 3 | learning-prod | rg-learning-app | learning | ECS/compute | 90 | Direct Learning |
| 4 | learning-prod | rg-learning-data | learning | OSS | 30 | Direct Learning |
| 5 | shared-services | rg-network-shared | shared | NAT/egress | 50 | Shared |
| 6 | shared-services | rg-observability | shared | SLS | 30 | Shared |
| **Total** | | | | | **380** | |

Direct costs: Shop **USD 180**, Learning **USD 120**. Shared Pool: **USD 80**.

Suppose usage metrics yield a ratio of Shop 60%, Learning 40%. Formula:

~~~text
AllocatedShared(team) = SharedPool × Weight(team) / Sum(allWeights)

Shop shared     = 80 × 0.60 = 48 USD
Learning shared = 80 × 0.40 = 32 USD
~~~

Result:

| Financial Unit | Direct | Allocated Shared | Total |
| --- | ---: | ---: | ---: |
| CC100 Shop | 180 | 48 | **228** |
| CC200 Learning | 120 | 32 | **152** |
| Platform Shared residual | 0 | 0 | **0** |
| **Total After Allocation** | **300** | **80** | **380** |

**Key invariant:** the allocated total **USD 380** equals the source bill total **USD 380**. If USD 80 remained on Platform and were added alongside the two cost centers, the report would double-count.

If another **USD 20** charge appears without a clear owner, the new source total is **USD 400**. Then:

~~~text
Shop           = 228
Learning       = 152
Unallocated    = 20
Total          = 400 USD
Unallocated %  = 20/400 = 5%
~~~

Do not arbitrarily split that USD 20 at 60/40 before confirming it is genuinely a shared cost. It belongs in investigation with a clear remediation owner and deadline.

## 10. Cost Basis: Do Not Mix Billing Treatments

### 10.1. Pay-as-you-go, Subscription, and Amortized Cost

When publishing reports, explicitly state the *cost basis* rather than summing figures that share labels but have different definitions.

| Type | Nature | Allocation Caveat |
| --- | --- | --- |
| **Pay-as-you-go** | Usage-based charges per product billing cycle | Usage recorded hourly/daily/monthly by service; data may lag |
| **Subscription** | Prepaid for a usage term | Cash paid at order time differs from monthly usage cost |
| **Savings plan / resource plan** | Commitment or deduction quota for consumed charges | Allocate consumed portion, unused portion, and discount benefit per policy |
| **Discount / coupon** | Alters actual payable amount | Never mix list price and net cost in the same sum |
| **Refund / adjustment** | Adjustments that may be negative or appear in another period | Preserve signs and verify original invoice |
| **Tax and FX** | Taxes and currency conversion | Do not sum two currencies without published rates and metric definitions |

For example, for a USD 1,200 12-month subscription, if the organization spreads it evenly by month, the corresponding monthly cost is **USD 100** before adjustments. Do not report USD 1,200 in the purchase month, compare it to USD 100 the next month, and claim a 91.7% optimization when you meant to measure *amortized cost*.

**Cost Details** and **Amortized Cost** provide views allocating costs over time or resources for supported charge types and billing versions. Do not assume all resource plans, savings plans, and products are amortized identically by the system.

### 10.2. Handling Commitments and Discounts

A resource plan purchased by Platform but shared by Shop and Learning can follow one of three methods:

1. **Payer attribution:** the plan fee stays in the purchasing unit; usage is reported separately to consuming teams.
2. **Consumer attribution:** consumed portions are allocated to benefiting teams; unused portions remain with the commitment owner.
3. **Amortized allocation:** commitment cost is spread over time, then allocated to usage or capacity per rules.

Finance must choose one consistent method. Combining **the full plan purchase cost** with **full pre-deduction on-demand charges** risks recording the cost twice.

### 10.3. Locking Currency, Period, and Data Snapshot

Reports should carry metadata:

~~~text
Billing month: 2026-11 (example)
Currency: USD
Cost basis: net payable / amortized (pick one)
Accounts: approved list of account IDs
Source: bill + split bill
Allocation policy: COST-ALLOC-v1
Data snapshot: export date/time after finalization
Report owner: FinOps / Finance
~~~

Per Alibaba Cloud docs, billing timestamps may display in **UTC+8**. If log/application cost trackers use another time zone, standardize the billing month definition before joining datasets.

## 11. Reconciling Bills Without Double-Counting

### 11.1. Three Data Layers

1. **Raw bill:** total original charges from Alibaba Cloud by account, product, and billing period.
2. **Split bill:** breakdown by instance, bucket, domain, split item, or Resource Group per each product's capability.
3. **Internal allocation:** attributing direct costs to one owner or splitting one source charge line into child lines across multiple owners.

Each layer can have a different row count. Nevertheless, within the same scope, currency, and cost basis, reports must satisfy reconciliation invariants.

~~~text
RawBillTotal
    = DirectCost + SharedPool + Unallocated + CorporateCost

AfterAllocationTotal
    = Sum(FinancialUnitCost)
    + RemainingUnallocated
    + RemainingCentralCost

ASSERT AfterAllocationTotal == RawBillTotal
~~~

For shared cost lines, store `source_bill_line_id`. The sum of child lines must equal the **amount** of the source line. When joining against a tag table that has multiple rows per resource, never let a single bill line duplicate and get summed twice.

### 11.2. Synthetic SQL on an Internal Governance Table

~~~sql
-- Synthetic table; not SQL executed directly in the Alibaba Cloud console.
SELECT
    billing_month,
    financial_unit,
    currency,
    SUM(allocated_amount) AS total_cost
FROM allocated_bill_lines
GROUP BY billing_month, financial_unit, currency
ORDER BY billing_month, financial_unit;
~~~

Check per `source_bill_line_id`:

~~~text
SUM(child.allocated_amount) == source.amount

If source lacks a clear owner:
  keep source in Unallocated
  do not drop the line from total cost
~~~

If negative refunds/adjustments appear, preserve their signs. Never take absolute values just to make addition look cleaner.

### 11.3. Common Causes of Total Mismatches

| Cause | Check |
| --- | --- |
| Different billing month and cutoff timestamp | Compare periods and data timestamps |
| Different cost basis | Compare payable, list price, amortized, discounts, taxes |
| Missing member account | Check bill sources and financial permissions/relationships |
| Split Bills not yet updated | Check status, product granularity, delay |
| Duplicate shared allocation | Reconcile by source bill line ID |
| Resource missing owner | Check Unallocated instead of filtering out |
| Same resource matches multiple rules | Check Financial Unit priority and preview |
| Different currencies | Convert using published rates/units |
| Tag/group changed mid-period | Use tag snapshots and allocation rule versions |

Never use provisional Split Bills data in place of finalized accounting statements. **Split Bills serve internal allocation**; official payment/financial reconciliation must rely on the reports designated by Alibaba Cloud for that purpose.

## 12. Budgets, Alerts, and FinOps

### 12.1. Budget Alerts Are Not Hard Caps

**Expenses and Costs → Budget Management** lets you create budgets, track actual/forecast, and send alerts. Crossing 100% of a budget **does not automatically stop ECS, RDS, or network usage**. Never design an action that says "if over budget, delete production database," as it causes outages or data loss.

Example Shop budget of **USD 1,000/month**:

| Threshold | Action |
| --- | --- |
| 50% | Notify owner to review trend |
| 80% | Inspect scaling, egress, SLS retention, RDS |
| Forecast > 100% | Review optimizations and seek early decision |
| Actual reaches 100% | Open cost incident, find root cause, prioritize non-disruptive fixes |

Budget forecasts and alerts have latency; verify notification policies and recipients. Do not treat them as real-time alerts for every billing event.

### 12.2. Governance Metrics

- **Tag coverage by resource:** share of resources carrying required tags.
- **Tag coverage by cost:** share of spend coming from resources with valid metadata. Very useful when a few expensive resources lack owners.
- **Allocated coverage:** share of spend assigned to cost centers with owners.
- **Unallocated ratio:** unowned spend divided by total.
- **Shared cost ratio:** share of shared infrastructure prior to allocation.
- **Budget variance:** actual/forecast compared against limits.
- **Unit cost:** cost per order, request, active learner, or workload unit.

Example internal metric for the Java Shop app:

~~~text
cost_per_1000_orders =
    allocated_shop_cost_usd / successful_orders * 1000
~~~

If Shop's total cost rises 20% while serving 50% more successful orders, cost per order drops. Thus optimization should evaluate efficiency alongside reliability and customer experience, not just absolute bill reduction.

### 12.3. Governance Cadence

- **Daily/Weekly:** review anomaly alerts, unusual egress fees, ownerless resources, and mistagged services.
- **Monthly:** lock cost basis, split shared costs, reconcile with finance, publish showback, and explain budget variances.
- **Quarterly:** update account/Resource Group/tag structures, review commitments, audit bill-viewing permissions, and assess policy effectiveness.

## 13. Permissions and Changes to Financial Data

| Subject | Appropriate Permissions |
| --- | --- |
| FinOps/Finance | View permitted billing reports, manage financial units and rules, approve policies |
| Platform team | Manage Resource Groups, tag governance, collect inventory, view technical costs |
| Product owner | View project allocations and budgets; does not necessarily view all accounts |
| IaC/CI/CD role | Attach tags/Resource Groups during provisioning within scoped limits |
| Security/Audit | View audit trails of tag/rule/account changes and access permissions |
| Analyst | Read controlled reports or exports without resource modification permissions |

**A RAM policy scoped to an ECS Resource Group does not grant multi-account billing access.** Billing data and member accounts follow separate authorization mechanisms under Expenses and Costs/enterprise finance. Verify the viewer's actual role permissions.

Tags like `owner`, `project`, and `cost-center` are not mere technical labels: modifying them can shift chargeback liability. Record change IDs, approvers, effective dates, before/after values, and reasons. Do not let any developer arbitrarily edit `cost-center` on production resources.

Example governance policy:

~~~text
Policy: COST-ALLOC-v1
Allowed project: shop, learning, platform, sandbox
Allowed environment: dev, staging, prod
Allowed cost-center: CC100, CC200, CC900
Default shared center: CC900
Unallocated bucket: CC000 (tracking only, not a real owner)
Owner: FinOps
Effective date: 2026-12-01 (illustrative)
Exceptions: require ticket, owner, and expiration deadline
~~~

Verify tag-based authorization support for **each** Alibaba Cloud service/action. Tags do not replace least privilege, and not all APIs support tag conditions.

## 14. Diagnosing Cost Allocation Issues

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| Resource is tagged, yet Cost Analysis omits the tag | Cost Allocation Tag key not enabled, sync pending, or product unsupported | Check key enabled status, tag attachment date, and bill type |
| Last month's bill lacks a newly enabled tag | Enabling Cost Allocation Tags does not retroactively update issued bills | Create documented internal adjustment; never alter raw bills |
| Resource Group missing from new Bill Details | Field presentation moved in newer billing versions | Query **Split Bills** and filter by Resource Group |
| OSS bucket lacks its own cost line | Raw bill is region-level; split-type data lags | Check Split Item ID, Split Bills report, and update timing |
| Financial unit misses a resource | Wrong tag, priority/rule, account has no bill yet, or refresh lag | Preview, Resource List, Unallocated, 48–72 hour refresh window |
| Resource matches two rules but lands in one center | Precedence or rule condition differs from assumption | Check manual/follow/automatic and financial unit order |
| Cost Analysis lower than total bill | Missing shared/Unallocated, member accounts, or different cost type | Compare scope, account IDs, source bill lines, and cost basis |
| Showback total higher than bill | Row duplication when joining tags or adding both shared pool and allocated lines | Reconcile by `source_bill_line_id` |
| ACK project cost doesn't match ECS worker bill | Cloud bills by node/resource; K8s metrics measure pod/namespace | Use cluster cost-splitting rules and check overhead |
| Prod costs vanish after renaming account alias | Report keyed by mutable alias instead of stable ID | Key by account ID, product, and instance/split item IDs |
| Resource moved groups, yet old bills keep old owner | Historical data reflects state at charge time | Use effective dates/tag snapshots; do not assume past bills rewrite |
| Subscription creates spend spikes despite flat usage | Reported by purchase cash flow instead of amortized cost | Standardize cost basis and presentation |
| Unowned charges persist | Legacy resources, manual creation, or untaggable lines | Route to Unallocated, assign owners/create approved rules |
| Budget alerts arrive late | Bill recording latency and alert schedule | Supplement with usage/resource metrics for operational alerting |

### 14.1. Sequence for Investigating an Anomalous Charge

1. Identify exact **billing month, account, product, currency, and cost type**.
2. Compare Bill Details across equivalent periods or days; see if changes come from **usage, price, discount, orders, or adjustments**.
3. If the charge has an instance/split item, locate the actual resource and inspect its Resource Group/tag/owner.
4. Check corresponding deployments, scaling, data retention, backups, networking, and logs.
5. If the charge is shared, verify whether the allocation rule changed or the underlying usage driver increased.
6. Verify no member accounts are missing from scope.
7. File a cost incident with accountable owner, impact, cost-reduction steps, and metric evidence.

Never delete a production resource to "fix the bill" without assessing business impact, data safety, and recovery plans.

## 15. Lab Exercise: Allocating Shop, Learning, and Shared Pool

### 15.1. Objective

This lab can be completed **using synthetic data only**, without creating billable ECS/RDS instances. If using an Alibaba Cloud sandbox, operate strictly within authorized accounts/scopes and clean up resources afterward.

Input: the six bill lines from Section 9, totaling USD 380; Shop direct cost USD 180, Learning USD 120, shared cost USD 80.

Requirements:

- Draw the account → Resource Group → tags hierarchy.
- Propose a taxonomy covering both Shop and Learning.
- Walk through viewing/enabling Cost Allocation Tags.
- Design two Financial Units and one Shared Pool.
- Apply a 60/40 split to the USD 80 shared pool.
- Reconcile that the total remains unchanged.
- Add an unowned USD 20 charge and compute the unallocated ratio.

### 15.2. Step-by-Step

1. **Map accounts:** list `shop-prod`, `learning-prod`, and `shared-services`. If you only have one account, diagram one account with three Resource Groups without pretending three real accounts exist.
2. **Define tag table:** keys `project`, `environment`, `cost-center`, `owner`, `allocation`; allowed values and managing owners.
3. **Assign resources:** if using the console, create supported Resource Groups/test resources, attach tags, and verify inventory.
4. **Enable Cost Allocation Tags:** select required keys in Expenses and Costs; record the enablement date and note historical bills do not change.
5. **Inspect bills:** in Cost Analysis/Split Bills, select period, account scope, cost type, and currency; note differences between instances and split items.
6. **Create financial units:** CC100 Shop, CC200 Learning, Platform Shared; build rules using accounts, Resource Groups, and tags, checking preview/precedence.
7. **Calculate direct costs:** Shop 120 + 60 = 180; Learning 90 + 30 = 120; Shared 50 + 30 = 80.
8. **Allocate Shared:** Shop 80 × 0.60 = 48; Learning 80 × 0.40 = 32.
9. **Reconcile:** Shop 228 + Learning 152 = 380, matching the source bill total.
10. **Test exception:** add USD 20 Unallocated, bringing total to USD 400; unallocated ratio = 5%.
11. **Budget/alert:** configure test alert thresholds per Financial Unit, noting alerts do not automatically cap charges.
12. **Report:** archive inputs, rule version, post-allocation table, formulas, and approver.

### 15.3. Safe Fault-Injection Tests

Change tag `project=shop` to `project=Shop` on a sandbox resource. Re-run preview to observe discrepancies caused by case sensitivity or strict rule definitions. Restore the standard value and add guardrails.

Try assigning a resource both tag `cost-center=CC100` and another project's Resource Group; verify whether the Financial Unit rule uses **OR** or which priority logic applies instead of guessing. Do not test this on production resources subject to real chargeback.

Finally, intentionally add the original USD 80 Shared Pool back alongside the two allocated teams. Seeing the total become USD 460 instead of USD 380 confirms **double counting**, then fix it by retaining only the unallocated Shared Pool residual.

### 15.4. Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Clear account scope | Account mapping and owners |
| Accurate Resource Groups | Resource inventory by group |
| Consistent tag taxonomy | Approved keys/values |
| Cost allocation keys enabled | Enabled status and effective date |
| Explained financial unit rules | Preview, manual/follow/auto precedence, rule version |
| Justified shared costs | 60/40 weights and 48/32 calculations |
| Total reconciliation PASS | 228 + 152 = 380 USD |
| Separate Unallocated | 20/400 = 5% when test charge added |
| Report consistency | Billing month/currency/cost type/owner |
| Zero production impact | No unauthorized changes to real bills or resources |

## 16. Enterprise Implementation Checklist

- [ ] Chosen **showback** or **chargeback** with sign-off approvers.
- [ ] Maintained account inventory, owners, and Resource Directory / financial management relationships.
- [ ] Organized Resource Groups by accountability and lifecycle.
- [ ] Standardized tag keys/values with a controlled dictionary and effective dates.
- [ ] **Enabled** allocation tags in Expenses and Costs.
- [ ] Ensured no one assumes enabling tags rewrites historical bills.
- [ ] Verified tagging/split support per product and billing granularity.
- [ ] Clearly defined lists of direct/shared/unallocated/corporate costs.
- [ ] Configured Financial Units with precedence, preview, rule versions, and owners.
- [ ] Allocated shared costs using metrics/capacity or approved ratios.
- [ ] Prevented double-counting shared costs, discounts, resource plans, or refunds.
- [ ] Documented cost basis, period, currency, and data finalization status.
- [ ] Confirmed post-allocation totals match source totals and unowned lines are never dropped.
- [ ] Assigned recipients and runbooks to budget/anomaly alerts without treating them as hard caps.
- [ ] Scoped bill-reading and tag/cost-center editing permissions by role.
- [ ] Attached timestamps, rule versions, and audit trails to monthly reports.
- [ ] Established workflows for untagged resources, missing owners, and cost anomalies.

## 17. Self-Check Questions

1. At what governance levels and for what purposes do Accounts, Resource Groups, and tags differ?
2. Can a Resource Group created in `shop-prod` be used automatically in `learning-prod`? Why or why not?
3. Can a single ECS instance simultaneously carry tags `project=shop`, `environment=prod`, and `cost-center=CC100`?
4. Why might a tagged resource still not show its tag in Cost Analysis?
5. If a Cost Allocation Tag is enabled today, will last month's bills automatically be relabeled?
6. Why might Resource Group data appear in Split Bills instead of the new Bill Details?
7. When an ACK cluster is shared across multiple namespaces, why is a usage driver needed rather than relying on one cluster tag?
8. With USD 80 shared cost split 60% Shop and 40% Learning, how much is allocated to each?
9. Why must the original Shared Pool not be added into the total after all USD 80 has been allocated?
10. What is the priority order among manual assignment, follow-allocation, and automatic rules?
11. What is the risk of using the ECS display name as the primary key for bill lines?
12. Why should payable amount and amortized cost not be combined without explanation?
13. Adding USD 20 with no owner brings the total to USD 400: what is the unallocated ratio?
14. Does reaching 100% on a budget alert automatically shut off incurring charges?
15. When Financial Unit rules change mid-month, why must effective dates and rule versions be preserved?
16. If Shop costs increase 20% while successful orders increase 50%, has efficiency necessarily worsened?

**Hints:** (1) Accounts isolate at account level; groups organize resources within an account; tags enable multi-dimensional labeling. (2) No, groups belong to one account. (3) Yes. (4) Tag key not enabled yet, sync delay, or bill type unsupported. (5) No. (6) Differences between new/legacy billing consoles. (7) Cloud bills by cloud resources while namespaces are Kubernetes constructs; requires CPU/memory/traffic metrics or fixed rules. (8) USD 48 and USD 32. (9) It would double-count. (10) Manual typically takes priority over follow, then automatic per documentation. (11) Names can change or collide. (12) Different cost bases. (13) 5%. (14) No. (15) To ensure reproducibility and auditability of chargeback. (16) No; check unit cost.

## 18. References

The official sources below verify Alibaba Cloud capabilities and terminology. **Expenses and Costs** currently has both **new/legacy** interfaces undergoing phased upgrades in 2026; verify your actual console/edition before applying to a financial close.

1. [Resource Management — Comparing Resource Directory, Resource Group, and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services) — governance boundaries.
2. [Resource Management — Best practices for designing resource groups](https://www.alibabacloud.com/help/en/resource-management/resource-group/use-cases/best-practices-for-designing-resource-groups) — ownership and grouping resources.
3. [Resource Management — Use tags to manage cost allocation](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs) — tagging and Cost Analysis.
4. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — enablement and effective timing.
5. [Expenses and Costs — Financial units](https://www.alibabacloud.com/help/en/user-center/cost-center-1) — Cost Center, rule priority, shared allocation.
6. [Expenses and Costs — Split bill details](https://www.alibabacloud.com/help/en/user-center/splitting-bill) — buckets, domains, snapshots, and split items.
7. [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — filtering by account, group, tag.
8. [Expenses and Costs — View and analyze bills](https://www.alibabacloud.com/help/en/user-center/bill-view) — billing periods, bill types, and Resource Group column.
9. [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown) — cost types and amortization.
10. [Expenses and Costs — Amortized cost](https://www.alibabacloud.com/help/en/user-center/amortized-cost) — spreading costs over time.
11. [Expenses and Costs — Budget management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — budgets and actual/forecast alerts.
12. [Expenses and Costs — Cost alerts](https://www.alibabacloud.com/help/en/user-center/cost-alert) — high spending, anomaly, and other alerts.
13. [Expenses and Costs — Cost allocation use cases](https://www.alibabacloud.com/help/en/user-center/revenue-management/) — shared costs and plans.
14. [Expenses and Costs — Console upgrade](https://www.alibabacloud.com/help/en/user-center/product-overview/announcement-cost-and-cost-new-version-of-console-grayscale-upgrade) — differences between new and legacy consoles.
