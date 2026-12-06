# Resource Quotas, Service Limits, and Budgets

Infrastructure as Code (IaC) can describe the quantity and configuration of resources to create, but deployability also depends on quotas, service limits, and allocated budgets. A syntactically valid configuration can still fail when an account has exhausted available IP addresses, reached its instance limit, exceeded API quotas, or lacks sufficient service capacity in the deployment region.

Costs are also not automatically controlled simply by setting a budget. Budgets generally help track spending and fire alerts; many platforms do not automatically stop resources when thresholds are exceeded. Teams need to combine IaC design, pre-deployment limit checks, usage monitoring, cost forecasting, and response procedures when approaching thresholds.

## 1. Distinguishing Quotas, Service Limits, and Budgets

These concepts are related but solve different problems:

| Concept | Meaning | Example |
|---|---|---|
| Quota | Maximum resource quantity or capacity allocated to an account, project, region, or service scope | Number of vCPUs allowed in a region |
| Service limit | Technical or policy limit enforced by a service on a resource type or operation | Number of rules in a security group or maximum connections |
| Rate limit / API throttling | Limit on request frequency or count within a time window | Number of resource creation API calls per second |
| Capacity | Actual physical/available capacity the platform can currently provide at request time | Insufficient capacity for a machine type in an Availability Zone |
| Budget | Target spending level or financial control threshold over a period | Monthly cloud budget for an application team |
| Forecast | Projected future cost or usage based on existing data | Projection that this month will use 85% of the budget |

Quotas are typically tracked with a specific unit and scope. Service limits may be fixed by design or eligible for a support increase request. Rate limits throttle API call speed rather than necessarily limiting total resource count. Capacity reflects actual provisioning availability, which can vary by zone or time.

A budget is a financial concept. An account may have remaining quota yet be over budget; conversely, having remaining budget does not guarantee a service has available quota or capacity.

## 2. Quotas Have Specific Scopes and Units

Before checking a quota, know exactly where it applies and how it is measured. A limit can be scoped by:

- Account or subscription.
- Project or organization.
- Region or Availability Zone.
- Resource type or SKU.
- Environment, service, or API group.
- Total resource count, vCPU count, storage capacity, IP addresses, or concurrent requests.

For example, an account's vCPU quota in region A may differ from region B. A quota for one instance family may not be shared with another family. A project might have overall quota remaining while a specific service has hit its own limit.

Therefore, a quota figure must always include scope and unit. Saying "20 machines remaining" is insufficient without knowing which region, machine type, which states are counted, and which workloads consume the quota.

## 3. Allocated Quota, Current Usage, and Headroom

Three values to track:

- **Allocated quota:** the maximum allowed by the platform within the defined scope.
- **Current usage:** the amount of quota currently consumed.
- **Headroom:** the remaining amount usable before hitting the quota.

Simple formula:

\[
\text{Headroom} = \text{Allocated Quota} - \text{Current Usage}
\]

If the quota is 100 vCPUs and 72 vCPUs are in use, headroom is 28 vCPUs. An IaC change planning to add 24 vCPUs will leave only 4 vCPUs of buffer after deployment, not counting other workloads that may scale concurrently.

Do not plan based solely on point-in-time headroom. Account for:

- Organic workload growth.
- New resources from other pipelines.
- Temporary resources during replacement or parallel deployments.
- Resources pending deletion that have not yet released quota.
- Scaling surges or incident recovery.

With create-before-destroy replacements, quota must accommodate both generations during the transition period. A change that appears within quota at steady state can still fail because it needs extra temporary headroom.

## 4. Hard Quotas, Adjustable Quotas, and Service-Specific Limits

Not all quotas can be adjusted in the same way:

| Type | Characteristics | Handling |
|---|---|---|
| Adjustable default quota | Initial allocated limit; organizations can request an increase | Submit requests early, specifying region, SKU, target level, and justification |
| Fixed limit by design | Limit enforced by the service or API architecture | Redesign architecture, shard workloads, or choose another service |
| Account/region limit | Values differ by scope | Check the exact account/project and region before deploying |
| Rate limit | Throttles requests or operations within a time interval | Add backoff retries, limit concurrency, and distribute load |
| Dynamic capacity | Provisioning capacity fluctuates over time | Choose alternative zones/SKUs; design retry capability |

Quota increase requests are not guaranteed immediate approval. Platforms may require review time, apply account-condition constraints, or reject requests if capacity is unavailable.

When a limit cannot be raised, the solution is usually a design change: reduce resource count, partition load, switch service types, reuse resources, or distribute workloads across multiple regions according to policy.

## 5. Rate Limits and API Throttling in IaC Pipelines

Terraform and IaC tools can create or read many resources in a short time. Providers routinely call APIs to refresh, create, update, and delete. If multiple pipelines run concurrently, services may return throttling errors even when overall resource quotas still have headroom.

Common causes:

- Many resources created in parallel.
- Multiple pipelines refreshing large resource sets simultaneously.
- A module iterating over a long list and making continuous API calls.
- Aggressive retries adding even more load to the API.
- A service enforcing per-operation request quotas.

Mitigations:

- Limit pipeline concurrency and tool parallelism where appropriate.
- Use retries with exponential backoff and jitter as supported by the SDK/provider.
- Split large deployments into ordered batches.
- Avoid unnecessary repeated API calls in scripts and data sources.
- Monitor throttling error codes and request success rates.
- Do not retry non-idempotent operations or unrecoverable errors indefinitely.

Reducing parallelism can slow deployments down, but it reduces transient errors and prevents API traffic spikes.

## 6. Checking Quotas Before Deployment

Pre-deployment checks catch limit-exceeding changes before apply. The workflow should combine information from configuration, state, quota APIs, and other workloads.

Basic steps:

1. Identify resources and quota types relevant to the change.
2. Identify the exact account/project, region, SKU, and unit.
3. Read current quotas and actual usage from the API or console.
4. Estimate the quota consumed by the change.
5. Add temporary resources required during replacement or rolling deployments.
6. Reserve headroom for other workloads and short-term growth.
7. Block or require additional review if projected usage exceeds internal thresholds.

For example, a pipeline plans to add three 8-vCPU machines. Additional demand is 24 vCPUs. If current headroom is 20 vCPUs, the pipeline should stop at the check stage or trigger a quota increase workflow rather than waiting until apply fails.

Checking quota at plan time is not a guarantee that apply will succeed. Another pipeline may consume quota between the check and the deployment. This is a race condition. For critical resources, coordinate concurrency or use centralized allocation mechanisms if supported by the platform.

## 7. Using IaC to Express Limits and Guardrails

IaC can express limits directly controlled by the team, such as autoscaling min/max, volume sizes, node counts, or allowed machine types. These limits keep configurations within design boundaries.

Example limiting machine count in an Auto Scaling Group:

~~~hcl
variable "min_size" {
  type    = number
  default = 2
}

variable "max_size" {
  type    = number
  default = 8

  validation {
    condition     = var.max_size >= var.min_size && var.max_size <= 8
    error_message = "max_size must be at least min_size and no greater than the approved limit of 8."
  }
}

resource "aws_autoscaling_group" "application" {
  name                = "application-asg"
  min_size            = var.min_size
  max_size            = var.max_size
  desired_capacity    = var.min_size
  vpc_zone_identifier = var.private_subnet_ids
}
~~~

This example enforces a team-defined limit in code. It does not read the account's vCPU quota on its own and does not prove cloud quota is sufficient. IaC guardrails and platform quotas must be checked separately.

Additional controls include:

- Validation for variable value ranges.
- Preconditions to verify input assumptions.
- Policy as code to block disallowed SKUs, regions, or sizes.
- Rules mandating owner, environment, and cost center tags.
- Min/max caps on autoscaling and resource counts.
- Mandatory review when changes sharply increase cost or quota consumption.

## 8. Managing Quotas Using Platform Services

Cloud providers offer tools to view and manage quotas, though names and scopes vary:

| Platform | Tool/Concept | Usage Example |
|---|---|---|
| AWS | Service Quotas, Service Quotas API, and service-specific quotas | View vCPU quotas or request a quota increase for a region |
| Microsoft Azure | Azure Quotas and subscription/service limit pages | Check compute quotas by region and VM family |
| Google Cloud | Quotas and System Limits in Cloud Console and Service Usage API | View quotas by project, service, and region |

When using APIs to check quotas in pipelines, verify:

- Does the API return the allocated quota or current usage?
- Are values updated in real time or with latency?
- Is the scope project, subscription, account, or region?
- Does the pipeline identity have permission to read quotas?
- Does the API have its own rate limit?
- Does that quota count resources in pending or deleting states?

Do not hardcode current quotas across multiple repositories. Centralize limit data in a managed source or shared policy so teams do not work off conflicting figures.

## 9. How Do Budgets Differ from Quotas?

A budget sets a spending threshold or financial target for a defined scope and period. Scope may be:

- Entire organization or account.
- Subscription or project.
- Product group or environment.
- Service or cost category.
- Cost center, team, or owner via tags/labels.

Budgets commonly include alert milestones, such as 50%, 80%, and 100% of budget. Some platforms support automated actions upon threshold breach, but never assume every budget automatically halts resources. Budget actions may require separate configuration, exhibit latency, and disrupt workloads.

Example: a team has a monthly budget of 10,000 USD. When spend reaches 8,000 USD, the system alerts the owner. When spend reaches 10,000 USD, the team triggers a review and expansion approval workflow. Exceeding the threshold does not necessarily shut down the cloud account.

Budgets answer "Does spending align with the plan?" Quotas answer "Does the platform allow creating or using additional resources?" Both questions must be tracked independently.

## 10. Designing Budgets and Alerts

A useful budget needs an owner, scope, budget period, and threshold actions:

| Field | Details to Define |
|---|---|
| Scope | Account, project, subscription, service, team, or cost center |
| Period | Monthly, quarterly, or project lifecycle |
| Amount | Allocated amount and currency |
| Threshold | Alert milestones based on actual cost or forecast |
| Owner | Person or team responsible for acting |
| Notification | Email, ticket, chat, or incident management system |
| Response | Review usage, optimize, request budget increase, or pause deployments |

Combine actual cost thresholds with forecasts. If the forecast indicates month-end spend will exceed budget even though actual spend is only at 60%, the team gains extra time to respond.

Do not send all alerts to an unowned shared inbox. Alerts should specify the scope, current level, threshold, forecast, top contributing services, and a link to investigate.

## 11. Forecasting Cost Before and After IaC Changes

An IaC plan indicates which resources are created, updated, replaced, or deleted. To estimate cost, combine the plan with service pricing, configuration, runtime duration, and usage models.

Common cost-driving factors:

- Instance type, vCPU count, RAM, and runtime hours.
- Storage capacity, IOPS, throughput, and snapshots.
- Data transfer across zones, regions, or the Internet.
- Request counts, invocations, operations, or processing units.
- Log, metric, and trace volumes and retention periods.
- Licenses, support plans, reservations, and commitments.
- Standby resources or temporary resources during deployment.

A simple estimation formula:

\[
\text{Period Cost} \approx \sum_i
(\text{Quantity}_i \times \text{Unit Price}_i \times \text{Duration}_i)
\]

This formula is only an approximation. Actual costs also include tiers, discounts, free tiers, commitments, request fees, data transfer, taxes, and provider rounding rules.

Before applying, use IaC-integrated cost estimation tools or cloud pricing data. Treat results as forecasts with explicit assumptions, not exact invoices. After deployment, reconcile against actual costs to refine assumptions.

## 12. Monitoring Cost and Usage After Deployment

Post-deployment monitoring helps detect resources consuming more than expected:

- Cost by service, account, region, and environment.
- CPU, memory, storage, network, and request utilization.
- Idle or persistently underutilized resources.
- Growth of logs, snapshots, backups, and stored data.
- Resources lacking an owner or cost tag.
- Variance between forecast, budget, and actuals.

Do not look only at total cost. A small organization-wide increase can mask a single service growing rapidly; conversely, a brief spike may be a legitimate batch job. Analyze by service, workload, and time window.

Billing data typically lags behind resource activity. Operational metrics update faster, though they do not always map 1-to-1 to cost. Combine cost reports with metrics and logs to pinpoint root causes.

## 13. Tags and Labels for Cost Allocation

Tags/labels associate resources with owners and usage purposes. A consistent attribute set may include:

| Tag | Example | Purpose |
|---|---|---|
| Environment | production, staging, dev | Distinguish environments |
| Owner | platform-team, payments-team | Identify responsible team |
| Service | billing-api, web-portal | Associate resource with service |
| CostCenter | CC-204 | Financial cost allocation |
| ManagedBy | terraform | Identify IaC-managed resources |
| Project | migration-2026 | Allocate by project |

Example declaring tags in Terraform:

~~~hcl
locals {
  common_tags = {
    Environment = var.environment
    Owner       = var.owner
    Service     = var.service_name
    CostCenter  = var.cost_center
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name
  tags   = local.common_tags
}
~~~

Not all resources or services support tagging identically. Some costs such as data transfer, support, or shared services require separate allocation rules. Teams should define mandatory tags and enforce them with policy as code before deployment.

## 14. Managing Shared Resources and Allocated Costs

Some resources serve multiple teams, such as NAT gateways, clusters, logging platforms, shared databases, or network hubs. Assigning the full cost to one team can cause reports to misrepresent actual consumption.

Allocation can be based on:

- Number of workloads or tenants using the resource.
- Storage capacity or data transfer volume.
- Request counts, CPU time, or node count.
- Fixed ratios agreed upon across teams.
- A blend of base platform cost and actual usage.

For example, a cluster has fixed base platform costs and variable compute costs. Teams might allocate the base portion by an agreed ratio while allocating compute by each namespace's CPU/memory requests or usage. Methods must remain consistent and publish assumptions to prevent unfair comparisons across teams.

## 15. Responding When Approaching Quotas or Budgets

A response procedure should define severity levels and owners:

| Condition | Recommended Response |
|---|---|
| Large quota headroom, budget within threshold | Continue normal monitoring |
| Quota approaching warning threshold | Review deployment plans, workload growth, and reclaimable resources |
| Insufficient quota for upcoming change | Halt the affected change, request quota increase, or adjust design |
| Forecast exceeds budget | Investigate contributing services, optimize, and update forecast |
| Actual exceeds budget | Execute financial workflow, identify cause, and approve remediation |
| Rising rate limits | Reduce concurrency, apply backoff, and coordinate pipelines |
| Capacity shortage in a region/zone | Try alternative zones/SKUs per validated architecture |

Do not automatically delete critical resources solely because a budget was exceeded. Emergency actions must account for impact on services, data, recoverability, and user commitments. If automated budget actions exist, verify blast radius and recovery procedures beforehand.

## 16. Example of Quota and Budget Controls in CI/CD

A pipeline can add pre-apply validation steps:

~~~mermaid
flowchart TD
    A["IaC Commit"] --> B["Validate and policy checks"]
    B --> C["Generate plan"]
    C --> D["Estimate resources and cost"]
    D --> E["Read current quota and usage"]
    E --> F{"Sufficient headroom and budget compliant?"}
    F -->|"Yes"| G["Review and approval"]
    F -->|"No"| H["Block, warn, or require adjustment"]
    G --> I["Apply"]
    I --> J["Monitor usage and actual cost"]
    J --> K["Reconcile forecast and budget"]
~~~

Checks can generate a report containing:

- New and replaced resources.
- Expected quota consumption by region/service.
- Post-change headroom.
- Estimated monthly cost increase or decrease.
- Remaining budget and forecast.
- Assumptions, missing data, and estimation limits.

If quota or pricing data is unreachable, the pipeline should mark the result as undetermined and handle it per policy. Never treat missing data as unlimited quota or zero cost.

## 17. Limits of IaC-Based Controls

IaC can set guardrails in code and pipelines, but it does not replace all platform mechanisms:

- Terraform validation only checks input values against declared logic; it does not know current account quotas without supplemental data/APIs.
- A plan is a point-in-time snapshot; quotas and capacity can change before apply.
- Budget alerts have latency and are usually not hard spend blocks.
- Tags are not supported on every resource type and do not automatically allocate all shared costs.
- Estimation tools cannot fully predict traffic, data transfer, discounts, or every fee.
- A quota increase at the control plane may take time to take effect.

Therefore, combine IaC with Service Quotas, cost management, monitoring, policy engines, financial workflows, and operational accountability.

## 18. Principles for Managing Quotas, Limits, and Budgets

- Document quotas explicitly by account/project, region, service, SKU, and unit.
- Track allocated quota, usage, headroom, and growth demand.
- Account for temporary resources during replacement or parallel deployments.
- Distinguish quotas, service limits, API rate limits, capacity, and budgets.
- Check quotas before deployment while remaining prepared for race conditions.
- Use validation and policy as code to block configurations exceeding internal standards.
- Pair budgets with actual costs, forecasts, owners, and clear response actions.
- Apply tags/labels to allocate costs and identify owners.
- Monitor costs and usage post-deployment rather than relying solely on plans.
- Never automatically stop or delete critical workloads without assessing impact and recovery procedures.

Managing resource limits and budgets aligns IaC configurations with organizational capacity and financial constraints. When quotas, service limits, rate limits, and budgets are tracked independently yet connected in pipelines, teams can catch infeasible changes early, prevent deployment disruptions, and control costs with clear accountability.
