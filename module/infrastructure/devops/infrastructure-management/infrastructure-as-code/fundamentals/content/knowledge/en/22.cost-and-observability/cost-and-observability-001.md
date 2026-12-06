# Cost Estimation and the Limits of Pre-Deployment Forecasting

Infrastructure as Code (IaC) helps describe infrastructure resources before creating them. From that configuration, teams can identify service types, server sizes, storage capacity, deployment regions, and part of the factors affecting cost. Pre-deployment estimation helps detect overly expensive designs, compare alternatives, and set budget limits before provisioning resources.

However, IaC configuration usually describes only part of the billing inputs. Actual costs also depend on runtime duration, utilization levels, network traffic, request counts, log volume, backups, discount tiers, taxes, and provider price changes. An estimate is therefore a forecasting model based on assumptions, not a commitment on the amount to be billed.

This article explains how to build a reviewable estimate, how to use plans and cost analysis tools, which items are commonly overlooked, and how to integrate cost control into the IaC review process.

## 1. What Is Pre-Deployment Cost Estimation For?

A cost estimate predicts the amount to be paid for an infrastructure design over a time period and under an assumed usage level. It helps teams answer questions such as:

- How much is a dev, staging, or production environment expected to cost per month?
- How does doubling the number of instances or database storage affect costs?
- Does using a smaller machine type, a different storage tier, or a serverless architecture reduce costs?
- Which component accounts for the majority of the total cost?
- Are there resources incurring continuous costs even with zero users?
- How much does a change in a pull request increase or decrease costs?
- Does the design exceed the organization's approved budget or cost threshold?

A good estimate does not just output a single total number. It must clearly state the scope, currency, time period, usage assumptions, pricing source, and the parts that cannot yet be predicted.

## 2. Distinguishing Estimate, Budget, Forecast, and Actual Cost

These financial concepts are related but do not replace one another.

| Concept | Meaning | Question Answered |
|---|---|---|
| Estimate | Cost prediction for a design or change based on assumptions | If we deploy this configuration, how much might it cost? |
| Budget | Approved spending limit within a period | What is the maximum the team is allowed to spend? |
| Forecast | End-of-period cost projection based on current spend and trend | If the current trend continues, how much will be spent by month-end? |
| Actual cost | Cost recorded or billed by the provider | How much has actually been incurred? |
| Unit cost | Cost per unit of activity | How much does each request, user, job, or GB of data cost? |

For example, the estimate for a compute cluster is 800 USD/month. The approved budget is 1,000 USD/month. By mid-month, the actual cost is already 600 USD and the forecast for the full month is 1,200 USD. The initial estimate, budget, and forecast serve different decisions.

A design with a low estimate can still exceed the budget if usage increases. Conversely, a high estimate does not mean that the entire amount must be spent.

## 3. Defining Scope and Units Before Calculating

Before opening a pricing tool, clearly define what is being estimated:

- A single resource, a module, an environment, or the entire system?
- A single deployment, one month, one year, or an expected lifecycle?
- A single region or multiple regions?
- Only cloud costs, or also licenses, support, external services, and operational labor?
- Are taxes, support fees, contract discounts, and credits included?
- Is the estimate for steady state, or also for creation, migration, and parallel-run phases?

Time periods should be standardized. For many compute services, estimation tools commonly convert to an assumed monthly hour count, such as roughly 730 hours for an average month. Actual months may have a different number of hours. If instances run 24/7, use a consistent assumption and document it clearly.

Currency must also be consistent. List prices may be in USD while internal budgets are in VND. Exchange rates, conversion timing, and taxes can change the total. Do not compare two estimates if they use different currencies or tax assumptions.

## 4. Major Components of Cloud Cost

Infrastructure cost is not just the price of servers. An architecture usually has multiple line-item groups:

| Group | Common Calculation Basis | Examples |
|---|---|---|
| Compute | Running hours × unit price | VM, node, container capacity |
| Memory/accelerator | Configuration or usage duration | RAM, GPU, accelerator |
| Block storage | Capacity/month, IOPS, or throughput | Persistent disk, EBS volume |
| Object storage | GB-month, requests, retrieval, and data transfer | Bucket, archive |
| Database | Instance hours, storage, I/O, backup | Managed database |
| Network | Data transfer, NAT, load balancer, IP, endpoint | Egress, inter-zone traffic |
| Logging/monitoring | Ingest, retention, queries, metrics, and traces | Log service, observability platform |
| Backup/replication | Capacity, replicas, requests, and transfer | Snapshot, cross-region replica |
| License/support | Hourly, per-node, per-user, subscription, or % of spend | OS, database license, support plan |

A single resource can have multiple cost line items. For example, a database instance charges compute per hour, storage per GB-month, I/O by usage, backups beyond the free tier, and data transfer by direction.

## 5. Building a Cost Model from Usage

Unit prices are only meaningful when quantity and usage levels are known.

A general formula:

\[
C_{\text{total}} = \sum_{i=1}^{n} Q_i \times P_i + C_{\text{usage}} + C_{\text{shared}}
\]

Where:

- \(Q_i\) is the quantity or consumption level of component \(i\).
- \(P_i\) is the corresponding unit price.
- \(C_{\text{usage}}\) covers charges billed by requests, I/O, data transfer, or operations.
- \(C_{\text{shared}}\) is shared cost allocated to the system.

Simple example with two VMs running continuously:

- 2 instances.
- 730 hours per month.
- Assumed unit price of 0.08 USD/instance-hour.

Estimated compute cost:

\[
2 \times 730 \times 0.08 = 116.80\ \text{USD/month}
\]

This is compute only. Storage, IP addresses, load balancers, network, backups, logging, licenses, and other applicable items must be added. The example unit price is not a provider quote.

### Distinguishing Provisioned Capacity and Consumed Usage

Some services bill by provisioned capacity or capability, even when not fully utilized. For example, a 500 GB block volume may be billed for its provisioned capacity even if the filesystem only uses 100 GB.

Other services bill by actual consumption, such as GB of data stored in object storage or request counts. Some services combine both—for example, a database billed by instance size and storage capacity, plus I/O.

When estimating, you must know whether the pricing unit is:

- Provisioned capacity.
- Running hours.
- Consumed usage.
- Number of requests or operations.
- Average stored capacity during the period.
- Peak level or reserved capacity.

## 6. Using IaC Configuration to Identify Billable Components

IaC provides structured data for estimation. For example:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_count" {
  type = number
}

variable "instance_type" {
  type = string
}

variable "ami_id" {
  type = string
}

variable "root_volume_size_gb" {
  type = number
}

resource "aws_instance" "app" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type

  root_block_device {
    volume_size = var.root_volume_size_gb
    volume_type = "gp3"
  }

  tags = {
    Environment = var.environment
    Service     = "payments"
    ManagedBy   = "terraform"
  }
}
~~~

From this configuration, an analysis tool can identify the instance type, count, volume type, and volume size. However, it does not necessarily know how many hours the instances run, actual CPU utilization, data transfer volume, or how many days the environment exists.

Configurations should use meaningful variables and modules so estimates can reflect different environments. For instance, production might run 3 instances continuously, while dev runs only during business hours or shuts down automatically after hours. Using a single shared configuration without declaring operating schedules can make estimates significantly inaccurate.

Do not hardcode prices into resource configurations as if pricing were an infrastructure property. Prices change by provider, region, time, contract, and commitment type. Let the estimation tool fetch pricing data from an appropriate source and record the query timestamp.

## 7. Pricing Estimation Sources

Different sources can be used depending on the design phase:

- **AWS Pricing Calculator:** builds estimates from AWS services, regions, configurations, and assumed usage.
- **Azure Pricing Calculator:** estimates Azure services by region, tier, and usage level.
- **Google Cloud Pricing Calculator:** estimates Google Cloud services by configuration and usage.
- **Infracost:** analyzes Terraform/OpenTofu configurations and plans to estimate costs as well as the cost delta of changes.
- **Cost management/billing tools:** use actual pricing and usage data to track costs after deployment.

Cloud pricing calculators are well suited for modeling architectures and usage assumptions. IaC analysis tools are useful during pull request reviews because they can show how much a resource change increases or decreases the estimate.

Support for resources, attributes, and pricing models depends on the tool, provider, version, and pricing source. If a resource is unsupported or an attribute is not read, results may be incomplete or require manual assumptions. Always check coverage scope before relying on the total estimate.

## 8. Using Plans to Estimate Change Deltas

A cost analysis tool can read a Terraform plan to compare the current configuration against the post-change configuration. For example, a pull request increasing instance count from 2 to 4 can nearly double the compute estimate if all other factors remain constant.

General workflow:

~~~bash
terraform init -input=false -lockfile=readonly
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
infracost breakdown --path=tfplan.json
infracost diff --path=tfplan.json
~~~

Command names and how data is passed may vary by Infracost version and integration method. Follow the documentation for the version in use. Plan files and JSON outputs may contain sensitive data, so protect artifacts, limit logging, and do not push them to public repositories.

Cost diff helps reviewers see the expected cost impact of a pull request. It does not replace plan reviews for security, dependencies, replacements, or downtime. A change might reduce cost while degrading availability; conversely, a cost increase may be necessary to meet RTO/RPO requirements.

### Reading Cost Deltas

Illustrative example:

| Component | Before Change | After Change | Delta |
|---|---:|---:|---:|
| Compute | 120 USD/month | 240 USD/month | +120 |
| Block storage | 40 USD/month | 60 USD/month | +20 |
| Load balancer | 25 USD/month | 25 USD/month | 0 |
| Total estimate | 185 USD/month | 325 USD/month | +140 |

This table only illustrates how to read a delta. Reviewers need to know the assumptions regarding running hours, region, pricing tier, and usage. If the estimate excludes egress or backups, actual total costs may be higher.

## 9. Commonly Overlooked Items

### Network and Data Transfer

Network costs are often harder to estimate than compute because they depend on data paths:

- Data egress to the Internet.
- Cross-region data transfer.
- Cross-availability-zone transfer.
- NAT gateway hourly and per-GB processing charges.
- Load balancer hourly, capacity unit, or request charges.
- Public IPv4 or IP address charges under current pricing policies.
- Private endpoints, interconnects, or VPNs.
- CDN requests and cache misses.

An architecture with many small services can incur much higher network costs than expected if they exchange data across multiple zones or regions. Map out data flows and estimate GB by direction, rather than just counting network resources.

### Storage and Backups

Commonly overlooked items:

- Snapshots and backups exceeding free capacity or retention thresholds.
- Cross-region replicas.
- Object versioning retaining multiple versions.
- Lifecycle transitions and retrieval fees.
- PUT/GET/LIST requests.
- Provisioned IOPS and throughput.
- Log archives and retention periods.
- Temporary capacity during migrations.

If a bucket stores 1 TB of data but versioning retains multiple prior versions, storage costs can exceed the current capacity visible in the application.

### Logging and Observability

Logs, metrics, traces, and events can all be billed by ingest, retention, queries, or series count. Enabling debug logs across all services can rapidly drive up costs. Estimate:

- GB of logs per day.
- Hot storage retention days.
- Transition rate to archive.
- Metric cardinality and number of time series.
- Trace sampling rate.
- Query and dashboard frequency.
- Alerting costs or data egress to external tools.

### Databases and Licenses

Databases can incur fees for instances, storage, I/O, backups, replicas, proxies, and licenses. Some engines or editions carry significant license costs. High availability features may require additional instances or standby capacity.

### Support and External Services

Support contracts, OS licenses, security software, secret managers, CI runners, SaaS monitoring, and third-party services may not appear in IaC tool estimates. Add them as separate cost line items.

## 10. Modeling Runtime Duration and Operating Schedules

Environments do not necessarily run 24/7. Dev, test, demo, and ephemeral preview environments can be automatically stopped or deleted when unused.

Example assumptions:

| Environment | Assumed Running Hours/Month | Purpose |
|---|---:|---|
| Production | 730 | Continuous serving |
| Staging | 300 | Runs on testing schedule |
| Development | 220 | Runs during business hours only |
| Pull request preview | 40 | Created on demand, auto-reclaimed |

If an estimation tool defaults to assuming every instance runs the entire month, dev and preview costs will be overestimated. Conversely, if environments are not actually shut down automatically, a low estimate based on a planned schedule will err in the opposite direction.

Document the schedule mechanism, TTL, cleanup process, and owner of temporary resources. A shutdown schedule does not necessarily stop all charges: volumes, IPs, snapshots, databases, NAT gateways, or load balancers may continue accruing fees while compute is stopped.

## 11. Autoscaling and Variable Load

Autoscaling changes the number of instances or Pods based on load. An estimate based on current desired capacity may not reflect peak levels.

Build at least three scenarios:

- **Low:** low load or normal off-peak periods.
- **Expected:** anticipated usage level.
- **Peak:** peak load or major campaigns.

Example:

| Scenario | Average Instance Count | Running Hours per Instance | Purpose |
|---|---:|---:|---|
| Low | 2 | 730 | Baseline load |
| Expected | 4 | 730 | Normal load |
| Peak | 8 | 200 peak hours | Capacity boost during heavy load |

For autoscaling, define min/max capacity, duration at high levels, instance type, warm pools, scale-in delay, and workload runtime. Max capacity does not mean you always bill that full count for the entire month, but it helps identify maximum cost exposure during scale-out events.

For serverless, costs can depend on invocation count, execution duration, memory allocation, concurrency, requests, and data transfer. Resource counts in IaC alone are usually insufficient for forecasting without usage assumptions.

## 12. On-Demand, Commitment, Spot, and Free Tier

The same configuration can have different costs depending on the purchasing model:

- **On-demand:** pay-as-you-go; flexible, though unit prices are typically higher than committed rates.
- **Reserved/committed use:** discounted rates when committing to a resource type or spend level over a term.
- **Savings plans or subscription commitments:** discounts on eligible usage under specific terms.
- **Spot/preemptible:** uses spare capacity at lower prices, though instances can be reclaimed.
- **Free tier/credits:** cost reductions within specific limits, durations, and conditions.

Do not apply commitment discounts across an entire estimate if the organization does not yet have a commitment or is unsure whether the workload qualifies. Review term length, region, family, minimum usage, upfront fees, and unused commitment risk.

Spot is suitable for interruptible and restartable workloads. Do not use it by default for databases or workloads without recovery mechanisms. Free tiers and credits are not long-term costs either; production estimates should reflect costs after promotional allowances expire.

## 13. Sensitivity and Scenario Analysis

A single number easily creates a false sense of certainty. For workloads without historical data, establish an estimate range or multiple scenarios.

For example, a web system has the following variables:

- Average instance count.
- Running hours.
- Storage capacity.
- Monthly egress GB.
- Daily log ingest.
- Backup ratio and retention.

Vary each factor individually to see which driver affects total cost most strongly. If egress increasing from 1 TB to 5 TB drives a large jump in total cost, the team should measure traffic or evaluate CDN, caching, and service placement prior to deployment.

### Sensitivity Analysis

A sensitivity table can show the impact of usage changes:

| Variable | Low Scenario | Base Scenario | High Scenario |
|---|---:|---:|---|
| Average instances | 2 | 4 | 8 |
| Monthly egress | 0.5 TB | 2 TB | 6 TB |
| Daily log ingest | 5 GB | 15 GB | 40 GB |
| Storage | 500 GB | 1 TB | 3 TB |

The values above are illustrative assumptions. Replace them with benchmarks, telemetry, product forecasts, or data from similar systems. For each scenario, record the total estimate, dominant line items, and data confidence level.

## 14. Shared Costs and Cost Allocation

Some resources are shared across multiple teams or services:

- Network hubs, NAT gateways, and firewalls.
- Shared Kubernetes clusters.
- Logging/monitoring platforms.
- CI runners and artifact storage.
- Backup vaults.
- Shared databases or caches.
- Organization support plans and licenses.

If the entire cost is assigned to one project, unit reports can become skewed. If unallocated, consuming teams do not see the costs they generate.

Costs can be allocated by:

- Project, Service, Owner, or CostCenter tags.
- Share of actual requests, CPU, memory, or storage.
- Number of users or workloads.
- Usage by namespace or account.
- Agreed fixed percentages for platform resources.

Separate **direct cost** (costs directly tied to a service) from **shared cost** (allocated shared costs). Document the allocation methodology so teams understand why report figures differ from resource-level billing.

Tags are a useful foundation, but not all services support tagging or propagate tags into billing. Supplement them with inventories, account mappings, or allocation rules for untaggable items.

## 15. Cost Control in Pull Requests and CI/CD

Cost estimation can become part of IaC review:

1. Format and validate the configuration.
2. Generate the Terraform plan.
3. Run the cost analysis tool on the plan or configuration.
4. Display the total estimate and delta compared to the base branch.
5. Check cost increase thresholds or policies by resource type.
6. Require the owner to explain major changes.
7. Approve before applying.
8. Reconcile against actual costs after deployment.

For example, an organization might set a rule: pull requests increasing the production estimate by more than 10% or more than 500 USD/month require additional approval from the service owner or FinOps. These are illustrative thresholds; real thresholds should be based on budget, criticality, and estimate confidence.

Do not automatically block every change that increases cost. More compute may be needed to meet an SLA; adding replicas may reduce downtime; enabling backups may raise costs while lowering data loss risk. Reviews should balance cost against reliability, security, and performance.

### Example Review Rules

| Condition | Action |
|---|---|
| Estimate decreases or increases slightly within threshold | Standard review |
| Cost increase exceeds threshold | Require explanation and owner approval |
| Expensive resource type or GPU created | Specialist review |
| Max autoscaling capacity increased | Check peak cost and budget alerts |
| NAT, cross-region replication, or egress added | Review network/data transfer |
| Backups or retention removed | Review data risk, not just savings |
| Estimate lacks pricing data for critical resource | Require supplemental estimate before approval |

## 16. Budgets, Alerts, and Cost Limits

Budgets help track spending against limits, but they are not always hard caps. Many budget services only fire alerts when spending reaches a threshold or is forecasted to exceed it.

Thresholds can be configured such as:

- 50% of budget: early warning.
- 80% of budget: notify owner and review forecast.
- 100% of budget: critical alert requiring decision.
- Forecast exceeding 110%: open investigation before the billing period closes.

These are example thresholds; adjust them based on billing cycles, data latency, and organizational policy.

Do not assume that when a budget reaches 100%, the cloud provider automatically stops resources. Automatically stopping or deleting resources based on budget can cause data loss or service disruption. If automated remediation is desired, define eligible resources, grace periods, owners, production exceptions, and rollback mechanisms.

Cost anomaly detection can catch abnormal spending compared to a baseline. It complements budget alerts because a single service can spike sharply even while overall spending remains under budget.

## 17. Reconciling Estimates with Actual Costs

After deployment, compare forecasts against actual billing and usage data. This is how assumptions are improved for future estimates.

Analyze by:

- Account, project, environment, and service.
- Resource type and region.
- Compute hours and utilization.
- Storage GB-months and requests.
- Data transfer by direction and zone.
- Log ingest, retention, and queries.
- Backup and snapshot growth.
- Discounts, credits, taxes, and support fees.

If the estimate was lower than actual, look for causes: missing network costs, resources running longer, excessive logs, backup growth, autoscaling holding higher capacity, or a different pricing model than assumed.

If the estimate was higher than actual, perhaps environments shut down on schedule, commitments were used, workload was lighter, or the estimate assumed excess capacity. Do not just adjust the final total; fix the specific assumptions so the forecasting model becomes progressively more accurate.

### Selected FinOps Metrics

| Metric | Interpretation |
|---|---|
| Estimate vs actual variance | Difference between forecast and actual cost |
| Cost per request | Infrastructure cost per request |
| Cost per user | Average cost per user |
| Cost per transaction | Cost per business transaction |
| Cost per environment | Cost by dev/staging/prod |
| Idle resource cost | Cost of underutilized or unused resources |
| Unit cost trend | Cost trend per unit of activity |

Cost per request can increase even when the total bill decreases, if traffic drops faster than cost. Tracking unit economics helps evaluate efficiency rather than looking solely at total spend.

## 18. Optimizing Costs Without Breaking Operational Requirements

Optimization measures should be grounded in metrics and technical constraints:

- Right-size compute based on actual CPU, memory, and latency.
- Automatically shut down unused environments.
- Clean up preview resources by TTL.
- Choose storage tiers matching access frequency.
- Configure lifecycle and retention policies for logs, snapshots, and artifacts.
- Reduce egress via caching, CDN, or co-locating workloads where appropriate.
- Select commitments for stable, predictable workloads.
- Use spot instances for interruptible workloads.
- Reduce unnecessary logs and configure trace sampling.
- Remove orphaned resources after confirming with the owner.
- Review replica counts and minimum capacities.

Do not optimize solely for the lowest price. Smaller machines can increase latency; fewer replicas can reduce availability; shorter backup retention can compromise recoverability; moving storage to archive can increase retrieval fees and access times.

Each change must be evaluated for its impact on SLA, SLO, RPO/RTO, security, and user experience.

## 19. Limits of Pre-Deployment Forecasting

Estimating from IaC has several fundamental limits:

**Unknown future actual usage.** Code describes configuration, not exact future request counts, CPU hours, egress GB, or stored data volume.

**Not every resource is supported by tools.** Some resources, attributes, or external services may lack pricing models in estimation tools.

**Prices can change.** Providers update unit prices, regions, tiers, licenses, and service fees. Estimates must record the timestamp and pricing source.

**Contract discounts are hard to infer from code.** Commitments, enterprise discounts, savings plans, and credits may not be fully reflected in pricing catalogs.

**Shared costs are hard to allocate.** NAT gateways, clusters, logging, support, and network hubs may serve multiple workloads.

**Billing data has latency.** Actual costs may not update immediately after resources are consumed.

**Taxes and exchange rates fluctuate.** Final invoices can differ from list prices or the currency used in the estimate.

**Runtime behavior can diverge from design.** Autoscaling, retries, log volume, backup growth, and traffic peaks can generate unforecasted costs.

Therefore, present estimates as figures accompanied by assumptions and uncertainty ranges. If a significant component lacks data, clearly state that it is excluded or requires verification.

## 20. A Reviewable Estimation Process

A practical process:

1. **Lock the scope:** module, environment, region, duration, and currency.
2. **List resources:** compute, database, storage, network, backup, logging, licenses, and support.
3. **Gather configuration:** counts, instance types, capacities, tiers, HA, and retention.
4. **Define usage:** running hours, requests, egress, I/O, log ingest, storage growth, and peaks.
5. **Look up pricing:** use an appropriate calculator or pricing data, recording timestamp and discount assumptions.
6. **Create a baseline:** estimate the current design or baseline option.
7. **Calculate delta:** compare the new plan against the baseline.
8. **Run scenario analysis:** low, expected, and peak; highlight the most sensitive drivers.
9. **Review and approve:** check against budget, owner, SLA, and policies.
10. **Track actuals:** compare billing/usage post-deploy and update the model.

Each estimate should record the author, creation date, commit, tool version, region, usage assumptions, and excluded items. When configurations or prices change, regenerate the estimate rather than reusing an old figure of unclear origin.

## 21. Common Mistakes

**Only multiplying VM count by hourly rate.** Compute may be only a small fraction. Include storage, network, backups, load balancers, logging, and licenses.

**Assuming every resource runs 730 hours/month.** Environments have different shutdown schedules or TTLs. State running hours per environment and verify that automated shutdown mechanisms actually work.

**Applying uncommitted discount rates.** Estimates will be artificially low. Separate on-demand prices from committed prices; apply discounts only when valid eligibility exists.

**Ignoring data transfer.** Egress, inter-zone, cross-region, and NAT charges can be substantial. Model data flows and GB by direction.

**Omitting logs and backups.** Long retention, trace sampling, and snapshots grow over time. Forecast data growth rather than just day-one capacity.

**Assuming estimation tools cover every resource.** Unsupported resources or missing attributes may be skipped. Check coverage and note items requiring manual calculation.

**Treating budgets as automatic kill switches.** Budget alerts usually only notify. If automation stops resources, design allowlists and data protections.

**Blocking every pull request that increases cost.** A change that costs more may be essential for security, HA, or performance. Review cost deltas alongside benefits and risks.

**Failing to reconcile against actual costs.** Incorrect assumptions will repeat in subsequent deployments. Track variance and update the model.

**Optimizing only the total bill.** A lower total does not automatically mean higher efficiency. Track cost per request, transaction, or user alongside SLOs.

## 22. Key Takeaways

Pre-deployment cost estimation is a forecast based on IaC configuration, unit prices, and usage assumptions. IaC helps identify resources and changes; calculators or tools like Infracost help compute prices and cost deltas; post-deployment billing and telemetry reveal actual costs.

Account fully for compute, storage, database, network, backups, logging, licenses, and shared costs; model runtime duration, autoscaling, and load scenarios; document region, currency, pricing source, discounts, and exclusions. Bring cost estimates into pull requests for review, use budgets and anomaly alerts for monitoring, and reconcile actual costs to refine assumptions. An estimate is valuable when readers understand where the numbers come from, what could change them, and what decisions need to be made before deployment.
