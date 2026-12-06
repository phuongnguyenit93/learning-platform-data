# Reading Cost Estimates and Understanding Limits Compared to Actual Invoices

A Terraform plan shows intended infrastructure changes, but the number of resources created or updated does not fully convey the financial impact. A larger instance, a database with added storage, a load balancer receiving more requests, or a network change can drive up costs even when resource counts barely change. Cost estimation helps teams see financial impact before apply and compare deployment options.

HCP Terraform/Enterprise can integrate a cost estimation step into runs to estimate recurring costs of supported resources based on configuration and pricing information. External tools such as Infracost can also analyze Terraform plans or source configurations to generate a cost breakdown. Terraform CLI itself is not a billing system and does not know exact real-world usage for every service.

An estimate is a model based on assumptions: resource type, region, configuration, runtime hours, unit rates, and data recognizable by the tool. Actual invoices also depend on usage, traffic, storage, discounts, commitments, taxes, support plans, resources outside Terraform, and many factors that vary over time. Therefore, a cost estimate is a signal for decision-making and guardrails; it is not a guarantee of the amount that will appear on an invoice.

After this lesson, learners can:

- Read cost estimates attached to Terraform plans and understand pre/post-change costs.
- Distinguish monthly estimates, cost deltas, recurring costs, and one-time charges.
- Understand how resource configurations, regions, and usage assumptions affect estimates.
- Identify resources or cost components not modeled by the tool.
- Distinguish plan-based estimates from actual usage data and real invoices.
- Reconcile cost estimates against cloud billing exports, cost reports, and budgets.
- Design cost guardrails for pull requests, workspaces, and production environments.
- Handle replacements, autoscaling, shared resources, and changes not managed by Terraform.
- Communicate confidence levels, assumptions, and limitations of a cost estimate.

## 1. What Question Does a Cost Estimate Answer?

A cost estimate generally answers: if the proposed configuration is deployed and runs under the tool's assumptions, how will estimated recurring costs change?

Example Terraform plan:

- Create two compute instances.
- Upgrade a database instance class.
- Add a load balancer.
- Delete an old instance.

Cost estimation can aggregate the estimated monthly cost before and after the change and display the increase or decrease. The result helps reviewers see whether a technical change has budget impact before apply.

### Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| Current estimate | Estimated cost of the current configuration based on data recognized by the tool. |
| Proposed estimate | Estimated cost of the configuration after the plan is applied. |
| Cost delta | Difference between proposed estimate and current estimate. |
| Monthly recurring estimate | Recurring cost normalized to a monthly period under the tool's assumptions. |
| One-time cost | One-time charges if the tool and pricing model can represent them. |
| Usage-based cost | Costs depending on usage such as requests, GB-month, data transfer, or I/O. |
| Actual spend | Spending recorded by the provider's billing system. |
| Forecast | Projection of future spend based on usage data and trends. |

Cost delta may be shown in absolute currency or percentage. A positive delta usually indicates cost increases; a negative delta indicates decreases. Check how the tool treats unsupported or unpriced resources before interpreting the totals.

## 2. Where Does Cost Estimation Sit in the Terraform Workflow?

A Terraform plan describes intended changes to state and remote resources. Cost estimation uses the plan or corresponding configuration along with pricing data to compute financial impact.

```mermaid
flowchart TD
    A[Terraform configuration] --> B[Terraform plan]
    C[Current state] --> B
    B --> D[Cost estimation]
    E[Pricing catalog and assumptions] --> D
    D --> F[Current estimate]
    D --> G[Proposed estimate and delta]
    F --> H[Review and budget policy]
    G --> H
    H --> I{Within approved guardrails?}
    I -- No --> J[Revise plan or request exception]
    I -- Yes --> K[Approval and apply]
    K --> L[Cloud billing and usage data]
    L --> M[Reconcile estimate with actual spend]
```

In HCP Terraform/Enterprise, cost estimation can appear as part of the run workflow if the feature and workspace are configured to support it. An external tool can be called from CI or a run task to analyze the plan. Integration methods vary, but the general principle is that the estimate should be reviewed alongside the exact plan, commit, workspace, and environment it describes.

### Terraform CLI Does Not Know Your Bill

The `terraform plan` and `terraform apply` commands do not query the full billing account to forecast an invoice. Terraform knows resource configurations, state, and provider attributes; cost estimation tools add pricing catalogs and calculation logic. The cloud provider's billing system remains the authoritative source of usage records and actual charges.

## 3. Reading Pre- and Post-Change Estimates

Suppose a workspace has a current monthly estimate of 420 USD. A plan proposes adding a load balancer at 25 USD/month, upgrading a database class by 80 USD/month, and deleting an old instance currently estimated at 30 USD/month.

| Component | Illustrative Impact |
| --- | ---: |
| Current estimate | 420 USD/month |
| Add load balancer | +25 USD/month |
| Upgrade database class | +80 USD/month |
| Delete old instance | -30 USD/month |
| Net delta | +75 USD/month |
| Proposed estimate | 495 USD/month |

These are hypothetical numbers to illustrate reading a delta, not current cloud pricing.

### Questions During Review

- Does the estimate describe a workspace, a group of resources, or an entire account?
- Does the current estimate include resources outside Terraform?
- Does the proposed estimate accurately account for replaced or deleted resources?
- Is the delta monthly recurring or does it include one-time charges?
- Are any resources unsupported or missing pricing data?
- Do region, size, storage, and usage assumptions match the design?
- Is the increase within budget and approved by the owner?

Do not look only at the grand total. Inspect the breakdown by resource type and major changes. A small net delta can still hide a high-risk resource or an unmodeled cost component.

## 4. How Costs Are Estimated

For hourly-billed resources, a simple model can convert to monthly cost:

\[
\text{Monthly estimate} \approx \text{Hourly rate} \times \text{Billable hours per month}
\]

Some tools use a conventional number of hours to standardize a month, such as around 730 hours for a continuously running resource. This is a calculation assumption, not the exact hour count of every month and not a guarantee that the billing provider uses that exact conversion.

Illustrative example: if a compute instance has an assumed unit rate of 0.10 USD/hour and is modeled as running continuously for 730 hours:

\[
0.10 \times 730 = 73\text{ USD/month}
\]

If the instance runs for only 100 hours, actual compute cost for that usage will differ. However, a plan-based estimate may still assume continuous operation if the tool has no information about start/stop schedules or actual runtime.

### Common Pricing Models

| Model | Example Pricing Factors | What to Check |
| --- | --- | --- |
| Hourly/per-second | Instance size, runtime, operating system. | Operating duration and discounts. |
| Capacity-based | GB-month of volumes, object storage, or database storage. | Provisioned capacity vs. actual usage. |
| Request/operation-based | API requests, function invocations, queue operations. | Expected request volume and free tier. |
| Data transfer-based | Egress, inter-region, or inter-zone transfer. | Traffic direction, destination, and network topology. |
| Provisioned capacity | Provisioned throughput, IOPS, provisioned concurrency. | Configured capacity and utilization level. |
| License-based | Operating system or software licenses. | License terms, edition, and per-core/instance billing. |
| Commitment-based | Reserved capacity, savings plans, or committed use. | Term, utilization, and commitment conditions. |

A single resource can incur multiple pricing components simultaneously. For example, a database includes compute, storage, backups, I/O, network transfer, and licensing. An estimate is accurate only within the scope of components the pricing model can recognize.

## 5. Terraform Inputs That Affect Cost

Cost estimates generally rely on resource attributes recognized by the provider and tool. Common inputs include:

- Region and availability zone.
- Instance family, size, and operating system.
- Resource count via `count` or `for_each`.
- Storage capacity, volume type, and provisioned IOPS.
- Database engine, edition, instance class, and backup retention.
- Load balancer type, listeners, or capacity settings.
- Network topology and cross-region resources.
- Autoscaling min/max capacity if recognized by the tool.
- Lifecycle or scheduling assumptions if declared and supported by the tool.

Compute configuration example:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "instance_count" {
  type    = number
  default = 2
}

resource "aws_instance" "application" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Environment = var.environment
    Application = "orders"
  }
}
```

If `instance_count` increases from 2 to 4, the estimate can reflect two additional instances if the resource type and pricing attributes are supported. If `instance_type` changes, the estimated price changes as well. However, utilization, actual runtime hours, and discounts may still differ from assumptions.

### Region and Account

Unit prices often differ by region, service tier, and account agreement. A configuration with the same instance type running in a different region can have a different estimate. Verify provider aliases, actual regions, and environment variables so the estimate does not use the wrong scope.

### Tags Do Not Always Change the Estimate

Tags help allocate costs by owner, application, environment, or cost center in billing systems. However, tags themselves typically do not change resource unit prices. Exceptions may exist if an organization uses tags to apply internal chargeback rates or special pricing policies.

## 6. Plan-Based Cost Estimates and Resource Coverage Limits

A cost estimator can only price the resource types and attributes it understands. Terraform providers may support more resources than the cost estimation tool's catalog covers.

Cases that may not be fully priced include:

- Resource types not yet in the catalog.
- Resources with computed or unknown attributes at plan time.
- Data sources that only read information rather than representing new resource costs.
- Custom providers or resources outside the catalog.
- Services whose pricing depends on usage that configuration cannot describe.
- Resources created outside Terraform or belonging to another state.
- Enterprise licenses or contracts with custom unit pricing.

### Do Not Interpret "Unpriced" as "Free"

If a resource is unsupported by the tool, lacks data, or has unknown values, the estimate may omit that cost. A lower-than-expected summary table does not mean the resource is free.

During review, look for unsupported/unknown resource warnings and inspect components that can generate substantial costs. If the tool cannot price a critical resource, supplement with manual analysis or an official pricing calculator before approving.

## 7. Estimates Do Not Fully Reflect Actual Usage

Many services bill by usage rather than solely by resource configuration. HCL can declare a bucket, queue, or load balancer, but cannot accurately predict future request counts, bytes transferred, or read/write operations.

Examples:

| Service | Known Configuration Attributes | Variable Actual Usage |
| --- | --- | --- |
| Object storage | Bucket, versioning, lifecycle, encryption. | GB stored, requests, retrievals, and replication. |
| Load balancer | LB type, listeners, subnets. | Request volume, connections, processed bytes, or capacity units. |
| Database | Instance class, provisioned storage, backup settings. | I/O, storage growth, backup usage, and data transfer. |
| Serverless function | Memory, timeout, concurrency limit. | Invocation count, duration, and outbound data. |
| Network | NAT gateway, endpoints, peering, routes. | GB transferred, cross-zone traffic, and egress. |
| Logging/monitoring | Log groups, retention, metric configuration. | Ingestion volume, indexing, queries, and actual retention. |

Configuration estimates can reflect part of provisioned capacity, while usage-based charges require historical data or separate forecasting. For new systems without history, model low/medium/high scenarios.

## 8. What Additional Factors Appear on Actual Invoices?

Cloud invoices are computed from usage records, applicable rate cards, account agreements, and billing adjustments. They can include many components absent from a Terraform plan.

Common factors:

- Hourly/per-second usage and when resources actually ran.
- Intra-region, inter-region, internet egress, or cross-zone data transfer.
- Actual storage, snapshots, backups, and requests.
- API calls, log ingestion, metrics, tracing, and data retention.
- Autoscaling and workload spikes.
- Reserved Instances, Savings Plans, committed use, or enterprise discounts.
- Free tiers, promotional credits, and negotiated rates.
- Taxes, currency conversion, support plans, and marketplace charges.
- Shared services and resources managed by other teams.
- One-time fees, licenses, or contractual minimum spend.

Therefore, estimates and invoices can diverge even when the Terraform configuration has not changed. A shift in workload traffic or discount allocation can change the invoice without producing any Terraform diff.

## 9. Current Estimate Does Not Necessarily Equal Current Spend

The current estimate is usually computed from the configuration/state visible to the tool. It does not necessarily match the total account bill or the spend recorded in the billing system.

For example, a workspace's current estimate might omit:

- Resources created manually outside Terraform.
- Resources belonging to other workspaces or states.
- Shared networks, NAT gateways, or logging platforms managed by other teams.
- Usage-based charges generated by workloads.
- Support plans, taxes, marketplace fees, and credit adjustments.
- Unimported resources or resources absent from state.

When comparing estimates against actual spend, align the exact same scope: account, project, region, application, environment, and time window. Comparing a single workspace estimate against an entire account invoice creates meaningless discrepancies.

### State Drift and Billing Drift Are Different Issues

- **Terraform drift:** remote resources differ from the state/configuration Terraform expects.
- **Cost variance:** actual spend differs from estimates or budgets.
- **Billing allocation variance:** costs are not properly allocated to the right owner, tag, or cost center.

A system can have zero Terraform drift while its bill climbs due to traffic. Conversely, drift can exist without noticeably changing the bill if the drift does not affect usage or unit rates.

## 10. Reading Cost Deltas Across Create, Update, Replace, and Destroy

Cost deltas must be read alongside the Terraform plan actions.

| Plan Action | Cost Interpretation Notes |
| --- | --- |
| Create | Estimate may add the recurring cost of the new resource. |
| Update in-place | Cost may increase/decrease due to size, capacity, storage, or tier changes. |
| Replace | Old resource is replaced by a new one; consider both steady-state and migration overlap costs. |
| Destroy | Estimate may drop after deletion, but residual charges or data retention may continue. |
| No-op | Configuration unchanged; actual spend can still fluctuate with usage. |
| Unknown | Tool may be unable to price attributes until values are known. |

### Replacements Can Create Temporary Overlap Costs

Terraform replacement may create the new resource before destroying the old one depending on dependencies and lifecycle rules. A post-change monthly estimate may describe the final steady state without accounting for the period when both resources coexist during migration.

For database migrations, blue/green deployments, or region moves, overlap costs can be significant. Set aside a separate migration budget if cutover requires parallel operation for hours or days.

### Destroy Does Not Mean the Bill Drops Immediately

Some charges can persist after a resource is deleted: retained snapshots, backups, retained storage, logs, already-incurred data transfer, or purchased commitments. Check cleanup policies and billing terms before projecting savings.

## 11. Using Cost Estimates in Pull Requests and Run Reviews

Cost estimates are most valuable when shown alongside the plan before apply. Reviewers can evaluate both technical and financial impacts in a single decision.

Review workflow:

1. Confirm workspace, environment, and commit.
2. Read the plan summary and resource actions.
3. Read the current estimate, proposed estimate, and delta.
4. Inspect the breakdown by resource/service.
5. Check unsupported or unknown resources.
6. Verify region, runtime, storage, and usage assumptions.
7. Compare against the owner's budget/threshold.
8. Request justification if the delta exceeds thresholds.
9. Approve, request changes, or follow the exception process.
10. Store the plan and cost estimate with the change record.

### Example Pull Request Comment

```text
Environment: staging
Workspace: orders-staging
Plan: 2 resources added, 1 resource updated
Estimated monthly delta: +$86
Main drivers:
- Database class upgrade: +$62/month
- Additional worker instance: +$24/month
Unsupported/unknown items: 1 data transfer component
Decision: review required because delta exceeds the staging threshold.
```

This is an illustrative example. Reviewers should open the breakdown and verify each item rather than relying solely on the summary line.

## 12. Designing Cost Guardrails

A cost guardrail is a threshold or rule requiring additional review when changes have significant cost impact. Guardrails do not replace budget monitoring and billing alerts.

Example internal policy:

| Condition | Recommended Action |
| --- | --- |
| Delta under 25 USD/month with no cost-sensitive resources | Normal review. |
| Delta from 25 to 250 USD/month | Require owner explanation of cost drivers. |
| Delta over 250 USD/month | Require approval from cost owner or platform lead. |
| Adding high-cost resources or public services | Security/architecture review regardless of delta. |
| Unsupported resource in a cost-sensitive category | Supplement with manual estimate before apply. |

Thresholds are examples. Organizations should calibrate them to budgets, criticality, team ownership, and spending cycles.

### Absolute Delta vs. Percentage Delta

Using only percentage thresholds can be misleading when the baseline is tiny. For example, increasing from 2 USD to 8 USD is a 300% increase, yet only 6 USD/month. Conversely, a 5% increase on a platform with a 100,000 USD/month baseline is 5,000 USD.

Guardrails should consider jointly:

- Absolute delta.
- Percentage delta.
- Total proposed estimate.
- Sensitive resources/services.
- Environment and cost owner.
- Estimate confidence level.

### Policy Enforcement and Approval

HCP Terraform/Enterprise can integrate policy checks and run tasks depending on edition/configuration. An external CI system can also read cost output from an estimation tool to enforce thresholds. Do not assume every policy engine automatically has access to the same cost estimate object; verify what data is actually supplied to policies or tasks.

If thresholds are exceeded, the system can require approval, record an exception, or block apply per workflow. Exceptions need an accountable person, justification, expiration, and a link to the change record.

## 13. Combining Estimates with Budgets and Forecasts

Cost estimates answer the impact of a configuration/plan. Budgets track spending limits over a time window. Forecasts predict future total spend based on usage history and trends.

| Tool | Primary Question | Input Data |
| --- | --- | --- |
| Terraform plan cost estimate | How much might this change increase/decrease configuration cost? | Plan/configuration and pricing assumptions. |
| Budget | Is spend exceeding defined limits? | Actual spend, forecast, and budget scope. |
| Forecast | If current trends continue, how much will be spent by period end? | Usage/billing history and forecasting models. |
| Invoice/billing export | What did the provider charge? | Billing records, usage quantities, rates, and adjustments. |
| Cost allocation | Which team/application owns each charge? | Tags, accounts, projects, labels, and allocation rules. |

A change with a higher estimate that still fits within budget may be approved. Conversely, even a small delta warrants review if the budget is nearly exhausted or current spend is already above forecast.

## 14. Reconciling Estimates with Actual Billing

After apply, compare the initial estimate with actual spend over the matching scope and appropriate time window. Do not compare a steady-state monthly estimate right after deployment against a single day's partial invoice data.

Reconciliation workflow:

1. Record the estimate, plan ID, commit, and workspace before apply.
2. Confirm actual resources were created/updated successfully.
3. Identify account/project, region, service, and cost allocation tags.
4. Wait for billing data to update per provider lag.
5. Retrieve billing exports or cost reports for the corresponding period.
6. Normalize currency and time windows.
7. Separate recurring, usage-based, one-time, discount, and tax items.
8. Compare individual cost drivers rather than only the total bill.
9. Record variances and root causes.
10. Update assumptions or forecasts for the next estimate.

### Sample Reconciliation Table

| Cost Driver | Estimate/Month | Normalized Actual/Month | Variance | Explanation |
| --- | ---: | ---: | ---: | --- |
| Compute | 180 USD | 196 USD | +16 USD | Runtime higher than assumed. |
| Database | 220 USD | 228 USD | +8 USD | Additional backup/storage accrued. |
| Network | 35 USD | 61 USD | +26 USD | Egress and cross-zone traffic. |
| Logging | 20 USD | 33 USD | +13 USD | Log ingestion higher than expected. |
| Total | 455 USD | 518 USD | +63 USD | Usage assumptions need updating. |

Hypothetical numbers. Normalized monthly actuals must be computed over matching periods and scopes; do not treat an incomplete invoice as a monthly run rate without time normalization.

## 15. Understanding and Classifying Variance

Variance is the difference between estimate and actual. Variance is actionable when classified by root cause rather than merely noting that actuals were higher.

Common root-cause categories:

- **Usage variance:** requests, runtime, storage, or traffic differed from assumptions.
- **Price variance:** unit rates changed or the estimate used an outdated price catalog.
- **Coverage variance:** resources/charges were unsupported by the estimator.
- **Scope variance:** the invoice includes more workspaces, accounts, or shared services than the estimate.
- **Discount variance:** commitments, credits, or enterprise discounts applied differently than modeled.
- **Timing variance:** billing delay, partial month, one-time charges, or migration overlap.
- **Allocation variance:** missing tags/cost centers or mis-mapped owners.

### Analysis Example

If the network estimate is 35 USD/month while actual is 61 USD/month, do not automatically assume the unit price was wrong. Compute traffic may have grown, a NAT gateway may have processed more GBs, cross-zone transfer may have gone unmodeled, or shared network costs may have been allocated to the account.

Locate the corresponding cost line items in the billing export, inspect usage quantities and rates, and then decide whether to fix configuration, change architecture, update forecasts, or fix tag allocation.

## 16. Shared Resources and Out-of-Workspace Costs

An application often shares VPCs, NAT gateways, DNS, logging, monitoring, KMS, security tooling, or platform services. An application workspace may not manage these resources directly, yet the workload consumes them and incurs costs.

To avoid estimates understating actuals:

- Identify shared services the application depends on.
- Document how chargeback or showback allocates shared costs.
- Use cost allocation tags or account/project mappings.
- Reconcile resource owners with workspace owners.
- Do not add the full cost of a shared service to every application, which causes double counting.
- Build a dedicated allocation layer when billing exports must be split by usage.

A resource managed by another Terraform workspace can still generate costs for an application. Workspace-level estimates do not automatically reflect all cross-state consumption relationships.

## 17. Autoscaling and Load-Variable Costs

Autoscaling makes costs depend on load and time. Terraform can configure min/max capacity, scaling policies, and instance families, but cannot precisely forecast every future traffic spike.

Example:

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "orders-application"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.application.id
    version = "$Latest"
  }
}
```

Estimates may use configured capacity or assumptions supported by the tool. Actual spend depends on scaling events, instance run durations, and launched instance types. For forecasting, use historical utilization/scale-out data alongside load scenarios.

### Scenario Modeling

| Scenario | Average Instances | Equivalent Hours/Month | Purpose |
| --- | ---: | ---: | --- |
| Low | 2 | 730 | Baseline load. |
| Expected | 4 | 730 | Forecasted normal load. |
| Peak | 8 | 730 | Capacity under sustained high load. |

This is an assumption-modeling approach, not a default Terraform output. Hourly/daily utilization profiles can be substituted when sufficient data exists.

## 18. Costs on Destroy, Retention, and Commitments

Terraform destroy can remove resources from state and invoke deletion APIs, but not all costs stop immediately.

Examples:

- Snapshots or backups retained under retention policies.
- Object storage that persists after the bucket-managing resource is removed.
- Logs and metrics that continue being stored.
- Reserved capacity or committed-use contracts with ongoing payment obligations.
- Marketplace subscriptions with separate billing cycles.
- Data egress already incurred and billed in the current cycle.

A lower estimate after destroy may reflect only the primary resources removed from configuration. Check dependent resources, retained data, and commitments before claiming cost savings.

## 19. Cost Optimization Based on Estimates and Actuals

Estimates help identify cost drivers before deployment; billing actuals and telemetry confirm whether resources are used efficiently.

Common optimization paths:

- Right-size compute/databases based on utilization and latency requirements.
- Shut down or schedule non-production environments when unused.
- Use autoscaling with sensible min/max bounds and scaling policies.
- Select storage tiers and lifecycles matching access patterns.
- Reduce data transfer by colocating workloads near data or using caching.
- Optimize log retention, metric cardinality, and sampling.
- Clean up unused snapshots, volumes, and IPs under retention policies.
- Evaluate reserved capacity/commitments once usage stabilizes.
- Review resource licenses and editions.
- Attribute shared services to the right owners to avoid misdirected optimization.

Do not reduce costs by downgrading configurations below reliability, security, or performance requirements. Cost optimization is a trade-off; consider service levels, capacity headroom, backup, recovery, and risk.

## 20. Example Review of a Database Change

Suppose a module upgrades a database from a smaller class to a larger class, increases provisioned storage, and increases backup retention.

```hcl
resource "aws_db_instance" "orders" {
  identifier              = "orders-${var.environment}"
  engine                  = "postgres"
  instance_class          = var.db_instance_class
  allocated_storage       = var.allocated_storage_gb
  backup_retention_period = var.backup_retention_days
  storage_encrypted       = true
}
```

Changed inputs:

```hcl
db_instance_class     = "db.m6g.large"
allocated_storage_gb  = 200
backup_retention_days = 14
```

Reviewers should analyze at least three cost drivers:

1. Compute/database class: priced by instance family, size, engine, and region.
2. Storage: provisioned capacity, storage type, and potentially I/O.
3. Backup: actual backup volume and retention; some components have allowances or separate rates.

A cost estimate can reflect the class and provisioned storage, but cannot know how many GBs the database will grow or the daily backup delta. Reconcile post-deployment using billing usage and database metrics.

### Sample Review Comment

```text
Change: database class and storage increase
Environment: production
Estimate delta: +$120/month (illustrative)
Known drivers:
- Compute class upgrade
- Provisioned storage increase
Unmodeled assumptions:
- Backup growth and retained snapshots
- Actual I/O and data transfer
Required review:
- Database owner confirms capacity need
- Cost owner approves recurring delta
- Performance and recovery requirements remain satisfied
```

## 21. Integrating Cost Estimation into CI/CD

A pipeline can run cost estimation after Terraform plan and before apply:

```mermaid
flowchart TD
    A[Pull request] --> B[fmt, validate, tests]
    B --> C[Terraform plan]
    C --> D[Cost estimate]
    D --> E[Unsupported resource and assumption review]
    E --> F[Threshold / policy check]
    F --> G{Approval required?}
    G -- Yes --> H[Cost owner approval]
    G -- No --> I[Normal review]
    H --> J[Apply approved plan]
    I --> J
    J --> K[Billing export and usage reconciliation]
```

Steps should record:

- Commit SHA and configuration version.
- Workspace, project, account, and environment.
- Terraform plan artifact/reference.
- Cost estimate output and pricing timestamp if available.
- Unsupported/unknown resources.
- Threshold decision and exception approval.
- Apply result and actual billing follow-up.

### Prevent Cost Jobs from Exposing the Plan

Plan files or JSON plans can contain sensitive data. If a cost tool needs to read the plan, run it in a controlled runner and store only sanitized outputs. Never upload raw plans to public artifacts.

### When Cost Estimation Fails to Run

Do not automatically treat an estimator error as zero cost. Depending on policy, the pipeline can:

- Block apply for cost-sensitive resource groups.
- Require manual analysis from reviewers.
- Allow a time-bound exception with an owner.
- Re-run the estimator after fixing catalog/configuration issues.

The choice between fail-open and fail-closed must be clearly documented. For high-impact production changes, missing cost data should trigger additional review.

## 22. Using External Estimation Tools

Native Terraform plans do not calculate all costs. Some organizations integrate external tools like Infracost to analyze HCL or Terraform plans and produce cost breakdowns.

When selecting a tool, evaluate:

- Resource/provider coverage.
- Pricing catalog freshness and pricing sources.
- Handling of usage-based services.
- Support for current state and proposed plans.
- Presentation of monthly deltas and unsupported resources.
- Protection of plans, credentials, and outbound telemetry.
- Ability to run in CI/private networks.
- Operational cost and licensing of the tool itself.

Do not assume two tools will produce the same figure. Differences can arise from pricing catalogs, usage assumptions, resource coverage, discount handling, and monthly period conversions. When comparing, note tool versions, pricing dates, and assumptions.

## 23. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Estimate much lower than invoice | Missing usage, network, shared services, or unsupported resources. | Reconcile billing line items and coverage. |
| Estimate unchanged despite instance size change | Resource unsupported, unknown input, or plan parsed incorrectly. | Check plan artifact, resource address, and estimator diagnostics. |
| Delta jumps after region change | Region has different unit rates or wrong provider alias. | Confirm actual region and pricing catalog. |
| Destroy does not lower bill immediately | Backups, snapshots, logs, or commitments still exist. | Check retained resources and contracts. |
| Cost estimate lacks usage-based charges | Tool does not know workload traffic/requests/storage growth. | Add usage model or forecast from billing/telemetry. |
| Current estimate mismatches account spend | Workspace estimate vs. account invoice or unmanaged resources. | Align scope and cost allocation. |
| Monthly estimate differs from monthly invoice | Conversion period, partial month, billing delay, or one-time charge. | Normalize time periods and classify recurring/one-time items. |
| Spend increases with no Terraform diff | Usage growth, price changes, or shared service charges. | Check billing exports and telemetry. |
| Cost drops unusually after replacement | Estimate models steady state and ignores overlap. | Model migration window separately. |
| Cost job fails yet pipeline applies | Uncontrolled fail-open behavior. | Set policies for unsupported/high-risk changes and an exception path. |

## 24. Process for Reading Estimates and Reconciling Invoices

1. **Define scope:** workspace, account/project, region, application, and cost owner.
2. **Read plan:** list create/update/replace/destroy actions and price-affecting attributes.
3. **Read estimate:** current, proposed, delta, and per-resource breakdown.
4. **Check coverage:** unsupported resources, unknown values, and usage assumptions.
5. **Analyze cost drivers:** compute, storage, database, network, logging, licensing, and commitments.
6. **Compare with budget:** absolute delta, percentage delta, and remaining budget.
7. **Review exceptions:** require cost owner or service owner justification when thresholds are exceeded.
8. **Store evidence:** commit, plan, estimate, pricing timestamp, and approval.
9. **Controlled apply:** apply only reviewed plans per run policy.
10. **Reconcile actuals:** pull billing exports once data is sufficiently updated.
11. **Classify variance:** usage, price, coverage, scope, discount, timing, or allocation.
12. **Update model:** refine usage assumptions, tags, budgets, and guardrails.

## 25. Review Checklist

**Estimate and Plan**

- Is the estimate bound to the exact commit, workspace, and environment?
- Do the current estimate and proposed estimate share the same scope?
- Is the delta broken down by resource/service?
- Are there replacements or migration overlaps?
- Are there unsupported resources or unknown values?

**Pricing and Usage Assumptions**

- Are region, size, storage, runtime, and pricing date accurate?
- Are usage-based components modeled?
- Are discounts, commitments, free tiers, and licenses properly accounted for?
- Are shared services or out-of-Terraform resources missing?

**Budget and Approval**

- Are absolute and percentage deltas within guardrails?
- Does the total proposed estimate fit the budget?
- Has the cost owner reviewed changes exceeding thresholds?
- Do exceptions have justification, owner, and expiration?
- Is there a clear handling policy for cost estimation failures?

**Actual Billing**

- Do billing scope and estimate scope match?
- Have you waited for billing data to finish updating?
- Are actuals normalized to the same period and currency?
- Is variance classified by root cause?
- Are tags/cost allocations attached to the correct owners?

## Conclusion

Cost estimates attached to Terraform plans help teams see expected financial impact before apply. Read the current estimate, proposed estimate, delta, and per-resource breakdown; then verify pricing assumptions, usage, region, and resource coverage. Actual invoices also reflect traffic, storage growth, network transfer, discounts, commitments, taxes, shared services, and out-of-Terraform resources. Therefore, an estimate is not an absolute invoice forecast. A strong workflow combines plan review, cost guardrails, budget monitoring, and post-deployment billing export reconciliation, using variances to refine assumptions for subsequent changes.
