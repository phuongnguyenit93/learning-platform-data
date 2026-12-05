# Reconciling Quotas and Costs Across Multiple Instances or Tenants

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service broker may serve multiple tenants, each tenant may own multiple service instances, and each instance may run across one or more downstream infrastructures. As instance counts grow, the broker must answer three questions: how many resources a customer is still allowed to create, how much is actually being consumed, and which costs belong to each customer.

These three questions are related yet distinct. Quota is a policy limit; usage is measured consumption; cost is a monetary value derived from usage, pricing, and allocation rules. An instance can be provisioned with zero traffic yet still occupy resources and incur baseline costs. Conversely, a shared resource may serve multiple tenants, so the entire provider bill cannot be assigned to a single instance.

The Open Service Broker API (OSB API) standardizes service instance and binding lifecycles, but does not define a unified quota or billing system across all providers. The broker must integrate with cloud providers, Kubernetes, and product metering and billing systems to build attribution and reconciliation models. This lesson explains how to organize data, enforce concurrent quotas, allocate shared costs, and reconcile figures between the broker and infrastructure.

## 1. Distinguishing Quota, Capacity, Usage, and Cost

The first step is using accurate concepts. If a system shares a single "used" field across quotas, provider resources, and billing, figures become hard to explain and lead to wrong decisions.

| Concept | Question Answered | Example |
|---|---|---|
| **Quota** | What is the maximum the tenant is allowed to use? | At most 10 PostgreSQL instances or 2 TB storage |
| **Provider capacity** | How much more can the infrastructure currently allocate? | Cluster has 40 allocatable CPU cores remaining |
| **Allocated resource** | How much has the broker reserved or provisioned? | Instance configured with 4 vCPUs and 100 GB storage |
| **Measured usage** | How much resource was actually consumed over a period? | Average 1.2 CPU cores, 75 GB actual storage |
| **Billable usage** | Which portion of usage is billed under the contract? | 100 GB storage-month, 500 GB data transfer |
| **Cost** | What is the resulting monetary value? | 35 USD for the monthly period |
| **Price** | Which unit price or price book applies? | 0.12 USD/GB-month |

Quotas are typically checked before provision or update. Capacity reflects physical or account-level limits at the provider. Usage is collected from metrics or billing exports. Cost is calculated by applying prices, discounts, commitments, currency, and allocation rules.

Never use quota as a billing metric. For instance, a tenant has a 500 GB storage quota but only provisions 200 GB; billing may charge for 200 GB allocated or for actual usage, depending on the product. That rule must be published in commercial policy, not inferred from quota.

## 2. Defining Attribution Scope in a Multi-Tenant Model

The broker must accurately identify which customer owns which resources. A common model has this structure:

~~~text
Platform
└── Organization / Account
    └── Tenant
        ├── Service Instance A
        │   ├── Provider Resource A1
        │   └── Binding A1, A2
        └── Service Instance B
            └── Provider Resource B1
~~~

Depending on the platform, a tenant may map to an organization, space, project, subscription, account, or namespace. The broker should maintain a stable internal tenant identifier and an adapter mapping platform context to that tenant.

Examples:

| Platform Source | Received Context | Internal Attribution Key |
|---|---|---|
| Cloud Foundry | organization GUID, space GUID | `tenant_id`, `organization_id`, `space_id` |
| Kubernetes integration | cluster, namespace, tenant annotation | `tenant_id`, `cluster_id`, `namespace` |
| Cloud account | account, project, or subscription ID | `tenant_id`, `provider_account_id` |

Never take a user-submitted tenant ID from `parameters` and trust it directly. The broker must authenticate the platform client, identify the caller, and validate context through integration logic. If callers could arbitrarily edit tenant IDs, quotas could be bypassed or costs misattributed to another customer.

Also distinguish the service instance owner from binding consumers. An instance may belong to Tenant A yet be bound by multiple workloads. If the product bills by instance owner, all instance costs belong to Tenant A. If billing by consumer or namespace, separate allocation rules per binding or workload are required.

## 3. Designing Linking Keys from Broker to Provider

Providers typically do not know OSB service instance IDs. The broker must persist mappings between OSB identifiers and real infrastructure resources.

A mapping can include:

| Field | Meaning |
|---|---|
| **instance_id** | Service instance ID supplied by the platform |
| **tenant_id** | Internal tenant owning the instance |
| **service_id** | Service offering in the catalog |
| **plan_id** | Selected plan |
| **provider_name** | Provider or infrastructure type |
| **provider_account_id** | Account/project/subscription hosting the resource |
| **provider_resource_id** | Actual resource ID at the provider |
| **external_resource_key** | Stable name/label used for lookup and reconciliation |
| **cluster_id / namespace** | Kubernetes scope if applicable |
| **lifecycle_state** | Provision/update/deprovision state |
| **created_at / deleted_at** | Lifecycle timestamps for reconciliation |

Use a stable external resource key, such as a name embedding a hashed or shortened instance ID per provider naming rules. Tags or labels can also be attached to resources:

~~~json
{
  "managed_by": "spring-cloud-service-broker",
  "broker_instance_id": "instance-7f3a",
  "tenant_ref": "tenant-42",
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "environment": "production"
}
~~~

The tags/labels above are examples. Do not place emails, usernames, secrets, or personal data in provider metadata unnecessarily. Tenant references should be non-sensitive internal identifiers with controlled read access.

Tags assist in finding and matching resources, but do not replace database mappings or authorization. Anyone with tag-editing permissions at the provider must never be able to change the broker's tenant owner merely by editing a label.

## 4. Designing Multi-Dimensional Quotas

Quotas are rarely a single number. A tenant may be bounded by instance count, storage capacity, CPU, RAM, binding count, or periodic spend.

Quota example:

| Dimension | Tenant Quota | Unit |
|---|---:|---|
| PostgreSQL instances | 10 | instance |
| Redis instances | 20 | instance |
| Storage | 2,000 | GB |
| Allocated vCPU | 64 | vCPU |
| Allocated memory | 256 | GB |
| Active bindings | 100 | binding |
| Monthly spending limit | 1,500 | USD/month |

Quotas can be enforced across multiple scopes:

- **Tenant scope:** customer's total resources.
- **Service scope:** limits specific to PostgreSQL, Redis, or RabbitMQ.
- **Plan scope:** instance count cap for an enterprise plan.
- **Region/cluster scope:** capacity limits within a region or cluster.
- **Account scope:** limits imposed by a cloud provider.
- **Binding scope:** limits on how many consumers may bind to an instance.

A tenant might still have storage quota remaining while the cluster is out of capacity. Conversely, the cluster might have capacity while the tenant has hit their spending limit. Therefore, provisioning must check both tenant policies and provider capacity.

### 4.1. Hard Quotas, Soft Quotas, and Spending Limits

| Policy | Behavior | Use Case |
|---|---|---|
| Hard quota | Reject when limit is exceeded | Instance count, maximum storage, CPU allocation |
| Soft quota | Warn or require approval near/above threshold | Storage growth, binding count |
| Spending limit | Block or require approval when forecast/cost hits limit | Tenant monthly budget |
| Burst allowance | Permit temporary overages within bounded time or scope | Spiky workloads |

Never automatically deprovision running resources solely because usage exceeds quota unless the product contract explicitly allows it. Normally, quotas block creating or scaling up resources; handling existing instances requires separate policies, alerts, and controlled change workflows.

## 5. Checking Quotas Safely Under Concurrent Requests

A common bug is checking quotas via two separate operations:

~~~text
Request A: read usage = 8, quota = 10
Request B: read usage = 8, quota = 10
Request A: provision 2 instances
Request B: provision 2 instances
Result: usage = 12, quota exceeded
~~~

This is a race condition. The broker needs atomic reservations and updates in the database.

A simple model:

- **committed_usage:** resources already provisioned and counted toward quota.
- **reserved_usage:** quota held for in-flight operations.
- **quota_limit:** current limit.

Acceptance condition:

\[
committed\_usage + reserved\_usage + requested\_amount
\leq quota\_limit
\]

For example, a tenant has a 10-instance quota, 8 active instances, and 1 reservation currently provisioning. A request for 1 additional instance can be accepted; a request for 2 additional instances must be rejected.

A conditional update statement can guard the quota:

~~~sql
UPDATE tenant_quota
SET reserved_instances = reserved_instances + :requested
WHERE tenant_id = :tenant_id
  AND committed_instances + reserved_instances + :requested
      <= instance_limit;
~~~

The application checks the updated row count. If zero rows were updated, either quota is insufficient or the row changed concurrently. Across multiple dimensions, reserve all dimensions within the same transaction or roll back reservations if any dimension fails.

### 5.1. Reservation Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> COMMITTED
    RESERVED --> RELEASED
    COMMITTED --> RELEASE_PENDING
    RELEASE_PENDING --> RELEASED
    COMMITTED --> ADJUSTED
    RELEASED --> [*]
~~~

- When provision is accepted, the broker creates a reservation.
- When the provider allocates successfully and the instance is verified, convert the reservation into committed usage.
- When provision fails completely, release the reservation.
- When an update increases resources, reserve the delta before calling the provider.
- When an update decreases resources, reduce committed usage only after the provider confirms the change.
- When deprovision succeeds, release committed usage per metering and billing rules.

Never release quota solely because a worker timed out. A timeout does not prove the provider did not create the resource. Before releasing a reservation, inspect the operation and provider state to avoid granting quota for a resource that already exists before the broker recorded it.

## 6. Quotas for Provision, Update, Binding, and Deprovision

Each lifecycle operation affects quotas differently.

| OSB Operation | Typical Quota Impact |
|---|---|
| Provision | Reserve instance count, storage, CPU/RAM, or estimated spend |
| Update scaling up plan/resources | Reserve the incremental delta before provider mutation |
| Update scaling down resources | Reduce committed usage only after provider confirmation |
| Bind | Increment binding count or connection entitlement if limited by product |
| Unbind | Decrement binding count after access has been revoked |
| Deprovision | Release quota after resource deletion/release is confirmed |

Not every binding consumes a unit of provider compute/storage. Nonetheless, products may cap binding counts to limit consumers, credentials, or connection policies. Keep business quotas separate from physical quotas.

For async operations, reservations must tie to an operation ID and carry a duration/lease. A reconciler needs to detect stuck reservations if a worker crashes, releasing them only after verifying provider state and operation state.

## 7. Measuring Usage: Allocated vs. Actual Consumption

An instance may count toward quota by allocated resources, while billing may rely on actual consumption or a hybrid model.

Kubernetes example:

- A pod requests 2 CPU cores and 4 GiB memory.
- Metrics record an average of 0.7 CPU cores and 2.1 GiB memory working set.
- Cluster quotas may count requests.
- Product billing may charge by allocation, actual usage, or a flat plan fee.

Never use a single number for both quota and cost. Store allocated, measured, and billable usage separately so you can explain why numbers differ.

Common usage types:

| Resource | Allocation Metric | Possible Actual/Billable Metric |
|---|---|---|
| CPU | vCPU or CPU request | CPU core-seconds/core-hours |
| Memory | Memory request/limit | GB-hours or GB-seconds |
| Storage | Provisioned capacity | GB-months or average capacity |
| Database | Instance tier, storage, IOPS | Instance-hours, storage-months, I/O |
| Network | Committed bandwidth | Egress GB or request count |
| Object storage | Capacity tier | GB-months, operation count, retrieval |
| Binding | Active binding count | Credentials/licenses or connection entitlements |

Clearly define units, sampling intervals, and aggregation formulas. For instance, CPU core-hours must specify whether it measures CPU requests, CPU usage, or CPU allocation. Changing definitions without versioning prevents customers from comparing invoices across periods.

## 8. Collecting Usage from Kubernetes

When the broker provisions resources on Kubernetes, usage and quotas can come from multiple sources:

- Kubernetes API: objects, requests, limits, PVC sizes, namespaces, and workload status.
- `ResourceQuota`: aggregate requests/limits or object counts within a namespace.
- Metrics API or metrics pipeline: CPU, memory, and network usage over time.
- Storage metrics: provisioned and used volume capacity, depending on the storage driver.
- Cloud provider billing: node, disk, load balancer, network, and managed service costs.

Example `ResourceQuota`:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-payments
  namespace: payments
spec:
  hard:
    requests.cpu: "16"
    requests.memory: 64Gi
    limits.cpu: "32"
    limits.memory: 128Gi
    persistentvolumeclaims: "20"
    requests.storage: 1Ti
~~~

`ResourceQuota` is Kubernetes's namespace-level enforcement mechanism. It does not automatically produce accurate bills per service instance. The broker still needs mappings from OSB instance IDs to namespaces, workloads, PVCs, and associated cloud resources.

Apply consistent labels to broker-created objects, such as tenant ID, instance ID, service ID, and plan ID. A controller or collector can aggregate metrics by labels. If multiple instances run in the same namespace, distinguish resources by instance label rather than attributing the entire namespace's usage to one instance.

### 8.1. CPU and Memory

CPU usage fluctuates over time. Memory can be measured via working set, RSS, or request/limit. These metrics carry different meanings. If billing by allocation, use request/plan entitlement; if billing by actual usage, define sampling, percentiles, or averages.

For CPU, total core-hours in a period can be computed as:

\[
CPU\ core\ hours = \sum_i CPU_i \times \Delta t_i
\]

Where `CPU_i` is the billable core count during interval \(\Delta t_i\) in hours. For memory, GB can be integrated over time similarly. Define consistent handling for pod restarts, missing samples, and periods before a workload becomes ready.

### 8.2. Storage

A PVC request typically represents provisioned capacity, whereas storage metrics may reflect used filesystem space. Providers may bill based on provisioned volume size even if the filesystem is mostly empty.

The broker must know whether the product calculates quotas and billing by:
- Provisioned PVC capacity.
- Actual used capacity.
- Average capacity over the period.
- Disk tier or class.
- Separate snapshot and backup storage.

Never substitute filesystem usage metrics for provider invoice figures when the provider bills by volume allocation.

## 9. Collecting Usage and Cost from Cloud Providers

Cloud providers typically offer billing exports, cost and usage reports, or usage APIs scoped by account/project/subscription. Data may arrive delayed, adjusted, or categorized by SKU, region, resource ID, and tags.

The broker should store provider resource IDs and tags to link cost line items back to instances. A typical pipeline:

1. Ingest billing exports on a schedule or stream.
2. Normalize provider account, resource ID, SKU, region, currency, and usage unit.
3. Map resources to service instances via provider mappings or tags.
4. Apply direct/shared/unallocated rules.
5. Compute costs using price versions, discounts, and currency policies.
6. Write the cost allocation ledger.
7. Reconcile total allocations against total provider costs.
8. Route discrepancies into an investigation queue.

Never assume billing exports appear the instant a resource is created or deleted. Delays, adjustment line items, and credits can arrive in later periods. Consequently, usage metrics serve near-real-time operations, while provider billing serves as a delayed financial source requiring reconciliation.

## 10. Allocating Direct Costs and Shared Costs

Some costs map directly to a resource ID, such as a managed database or dedicated disk. Shared costs are harder to tie directly, such as the Kubernetes control plane, node pools, NAT gateways, load balancers, logging pipelines, or monitoring platforms.

### 10.1. Direct Cost

If a provider invoice contains a resource ID matching a service instance, the broker can directly attribute that cost to the tenant owning the instance. Verify the resource mapping and the time interval during which the resource existed.

### 10.2. Shared Cost

For shared costs, publish and enforce a consistent allocation policy. Common methods:

| Method | Allocation Basis | When Appropriate |
|---|---|---|
| By measured usage | Share of CPU, memory, storage, or network usage | Reliable granular metrics exist |
| By allocation | Share of requested CPU, memory, or reserved capacity | Product bills by entitlement |
| By instance count | Split evenly across active instances | Instances are roughly comparable in scale |
| By plan weight | Fixed weight or share per plan | Detailed metrics unavailable or simplicity needed |
| By tenant baseline | Fixed base share per tenant, remainder by usage | Both fixed and variable costs exist |
| Unallocated/shared overhead | Retained in platform cost center | No fair allocation basis exists yet |

For example, a shared node pool costs 1,000 USD for the month. If policy allocates by CPU core-hours and Tenant A accounts for 40% of total usage, Tenant A is allocated 400 USD. If a fixed 100 USD control-plane fee is kept as platform overhead, only 900 USD is split by usage. Document rules so customers understand why their cost share changes.

### 10.3. Avoid Double Allocation

A provider invoice line item must be allocated only once, or split into parts summing to the original line. If a resource carries an instance ID tag while also residing in a shared pool, never count both its direct cost and a shared allocation.

Every allocation record should reference the source cost line and the allocation policy version. A checksum check can be enforced:

\[
\sum tenant\_allocated\_cost + platform\_unallocated
= provider\_source\_cost
\]

If currency conversion or rounding applies, define tolerances and rules for handling rounding remainders.

## 11. Calculating Cost Over Time and Pricing

Cost is typically computed as usage multiplied by unit price, though prices can vary by time, region, plan, tier, discount, or contract.

A simple formula:

\[
Cost = BillableUsage \times UnitPrice
\]

For example, storage is billed in GB-months. If an instance uses 100 GB for half the month and 200 GB for the other half, time-weighted GB-month usage can be calculated as:

\[
100 \times 0.5 + 200 \times 0.5 = 150\ GB\text{-}month
\]

At a unit price of 0.10 USD/GB-month, storage cost is 15 USD before taxes and discounts.

For accurate calculation, store:

- Resource start/end timestamps.
- Timezone and billing period boundaries.
- Usage units and conversion rules.
- Price version effective at the time of usage.
- Currency, discounts, credits, and tax treatment.
- Rounding and precision rules.

Use decimal types with appropriate precision for money—never binary floating point for invoice arithmetic. Store unit prices and costs at defined decimal scales. Avoid rounding individual samples prematurely; aggregate at high precision and round according to billing policy.

### 11.1. Catalog Pricing Is Not a Financial Ledger

The OSB catalog may publish cost metadata so platforms can display reference pricing. However, catalog metadata does not replace a price book or billing ledger. Billing systems must rely on versioned price sources with explicit effective dates and commercial rules.

If the catalog displays monthly prices while billing calculates hourly charges, document the conversion clearly. If a plan combines a flat recurring fee plus metered usage, separate recurring charges from metered charges to avoid double billing.

## 12. Data Model for Quotas, Usage, and Cost Allocation

A design can separate tables as follows:

| Entity | Main Contents | Purpose |
|---|---|---|
| `tenant` | tenant ID, status, billing account | Owner |
| `tenant_quota` | dimension, limit, committed, reserved | Quota enforcement |
| `service_instance` | instance ID, tenant, service, plan, provider mapping | Resource registry |
| `quota_reservation` | operation ID, dimension, amount, state | Quota hold |
| `usage_sample` | resource, metric, value, unit, interval | Metering data |
| `provider_cost_line` | invoice/export line, resource ID, amount, currency | Source cost |
| `price_version` | SKU, unit price, currency, effective interval | Price source |
| `cost_allocation` | cost line, tenant/instance, allocated amount, policy version | Attribution |
| `reconciliation_run` | period, source, run timestamp, outcome | Reconciliation tracking |
| `reconciliation_issue` | discrepancy type, amount, owner, status | Discrepancy investigation |

Example usage record:

~~~json
{
  "event_id": "usage-2026-11-27-00017",
  "tenant_id": "tenant-42",
  "instance_id": "instance-7f3a",
  "provider_resource_id": "db-resource-991",
  "metric": "storage_allocated",
  "value": 100,
  "unit": "GB",
  "period_start": "2026-11-27T00:00:00Z",
  "period_end": "2026-11-28T00:00:00Z",
  "source": "provider-meter"
}
~~~

Usage records need an event ID or idempotency key so collector retries do not double-count usage. Distinguish replacement samples (corrections) from additive samples. If a provider revises historical data, store adjustment records linked to the original record rather than silently overwriting and losing the audit trail.

## 13. Metering and Cost Allocation Pipeline

A reference architecture:

~~~mermaid
flowchart TD
    A["OSB lifecycle events"] --> B["Instance / Tenant Registry"]
    C["Kubernetes metrics"] --> D["Usage Collector"]
    E["Cloud billing export"] --> F["Cost Importer"]
    B --> D
    B --> F
    D --> G["Normalized Usage Ledger"]
    F --> H["Provider Cost Ledger"]
    G --> I["Pricing and Allocation Engine"]
    H --> I
    I --> J["Tenant Cost Ledger"]
    J --> K["Reconciliation"]
    K --> L["Billing / Chargeback"]
    K --> M["Discrepancy Queue"]
~~~

Components have distinct responsibilities:

- **Instance registry:** maps tenants, service instances, and provider resources.
- **Usage collector:** fetches metrics or usage reports and normalizes units and time windows.
- **Cost importer:** ingests provider billing lines and adjustments.
- **Pricing engine:** applies price books, discounts, and currencies.
- **Allocation engine:** assigns direct costs or distributes shared costs.
- **Reconciliation:** compares source totals, usage-derived costs, and tenant allocations.
- **Billing/chargeback:** exports reconciled figures to commercial systems.

Store ledgers as append-only or with full audit history. Correct historical data via adjustment records carrying version, source, and reason so invoices remain explainable later.

## 14. Reconciling Quotas and Usage

Quota reconciliation checks whether broker records match actual resource inventories.

Example:

| Source | Instance count |
|---|---:|
| Broker registry | 25 |
| Provider inventory after tag filter | 24 |
| Discrepancy | 1 |

Possible scenarios include:

- The broker recorded an instance as `PROVISIONING`, but the provider has not created the resource yet.
- The provider created the resource successfully, but the broker failed to persist the mapping.
- The instance was deprovisioned at the provider, yet the broker still shows `ACTIVE`.
- A resource was deleted manually outside the broker.
- Tags/labels were lost, preventing the collector from identifying the tenant.
- A retried operation created an unexpected resource.

Reconciliation should compare by external resource key, provider resource ID, tenant tags, and timestamps. Never automatically delete an "unowned" resource without verification; it could belong to another system or simply be missing tags.

Discrepancy handling workflow:

1. Detect the discrepancy and create an issue with an ID.
2. Gather data sources, timestamps, and resource mappings.
3. Classify as missing in broker, orphan at provider, stale state, duplicate, or tag mismatch.
4. Verify the latest operation and provider state.
5. Choose a safe repair action: update mapping, retry lifecycle, flag for manual review, or perform approved cleanup.
6. Record an audit entry and re-run reconciliation to confirm.

## 15. Reconciling Costs Against Provider Invoices

Cost reconciliation compares total provider charges against total allocated amounts plus unallocated overhead.

Example:

| Item | Amount |
|---|---:|
| Provider invoice for cluster | 10,000 USD |
| Direct costs assigned to instances | 6,200 USD |
| Shared costs allocated to tenants | 3,000 USD |
| Unallocated platform overhead | 500 USD |
| Discrepancy requiring investigation | 300 USD |

Discrepancies can stem from:

- Delayed billing exports or adjustments.
- Unmapped resources.
- Currency conversion or rounding.
- Credits, discounts, taxes, or committed-use discounts.
- Resources deleted mid-period yet billed for a full hour/day on the invoice.
- Shared costs lacking an allocation policy.
- Network or support fees without a specific resource ID.

Never force total allocations to equal the invoice by arbitrarily distributing the remainder. Record the discrepancy, identify its cause, and route it to a temporary cost center if policy allows. Once adjustment data arrives, create audited adjustment records.

## 16. Spring Cloud: Organizing Quota and Cost Services

In Spring Cloud Service Broker, do not embed quota, provider billing, and cost allocation logic inside HTTP handlers. Separate use cases so they can be tested independently:

| Component | Responsibility |
|---|---|
| `TenantContextResolver` | Identifies tenant from authenticated platform context |
| `QuotaService` | Checks and reserves quotas |
| `ReservationRepository` | Persists reservations with transactions/unique keys |
| `LifecycleCoordinator` | Orchestrates provision/update/deprovision |
| `ProviderAdapter` | Creates, reads, updates, and deletes resources |
| `ResourceInventoryService` | Synchronizes provider resource mappings |
| `UsageCollector` | Collects and normalizes usage |
| `CostImporter` | Imports billing exports/provider costs |
| `PricingService` | Computes billable amounts per price version |
| `CostAllocationService` | Allocates direct/shared costs |
| `ReconciliationService` | Reconciles quotas, inventory, usage, and invoices |

A provision flow can execute:

~~~java
@Transactional
public ProvisionReservation reserveProvision(ProvisionCommand command) {
    TenantId tenantId = tenantContextResolver.requireTenant(command.context());

    quotaService.reserve(
        tenantId,
        command.planId(),
        command.requestedResources(),
        command.operationId()
    );

    return reservationRepository.create(
        tenantId,
        command.instanceId(),
        command.operationId(),
        command.requestedResources()
    );
}
~~~

This is pseudocode illustrating responsibilities, not fixed Spring Cloud Open Service Broker API signatures. The transaction must cover both the quota update and reservation in the same database. Provider calls should happen outside long transactions; once the provider succeeds, the application service converts the reservation into committed usage in a new transaction.

If quota and reservation reside in two separate databases, use a compensation/outbox workflow rather than assuming automatic distributed transactions.

### 16.1. Committing and Releasing Reservations

Pseudocode:

~~~java
@Transactional
public void commitReservation(String operationId, ProviderResource resource) {
    ProvisionReservation reservation =
        reservationRepository.requireByOperationId(operationId);

    if (reservation.isCommitted()) {
        return;
    }

    resourceInventoryRepository.saveMapping(
        reservation.instanceId(),
        resource.providerId(),
        resource.externalKey()
    );

    quotaService.commit(reservation);
    reservationRepository.markCommitted(operationId);
}
~~~

Commit functions must be idempotent and guarded by unique constraints/state transitions. If a worker retries after commit succeeded, the subsequent run must never increment committed usage a second time.

### 16.2. Asynchronous Usage Collection

Usage collectors typically run on schedules or consume events. Maintain a watermark per source to track import progress. Every sample carries an event ID or source key to prevent duplicate ingestion.

Never block provision requests waiting on provider billing exports. Provisioning only needs to check quota/capacity and create reservations. Billing reconciliation runs on its own schedule and applies adjustments afterward.

## 17. Security and Integrity of Attribution Data

Quotas and costs directly govern access limits and billing. Wrong tenant attribution can charge customers for someone else's usage or bypass limits.

Principles:

- Derive tenants from authenticated platform contexts and registries.
- Never trust tags/labels that workloads can modify unchecked.
- Protect usage, cost, and quota read APIs by tenant scope.
- Never allow tenants to edit provider resource IDs or owner mappings.
- Audit changes to quotas, prices, allocation policies, and manual adjustments.
- Version price books and allocation policies.
- Synchronize clocks, timezones, and period boundaries.
- Restrict access to billing exports and provider account credentials.
- Encrypt financial data and enforce retention limits per product requirements.
- Never log secrets or personal data inside metering events.

A tenant may only view its own cost ledger and usage, except for explicitly authorized operational roles. Admin dashboards may view aggregates, subject to auditing and role-based access control.

## 18. Testing Quotas, Usage, and Cost Reconciliation

Testing must cover concurrency, retries, provider drift, and billing adjustments.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Quota boundary | Request equals remaining quota | Accepted if policy allows |
| Quota exceeded | Request exceeds quota by one unit | Rejected |
| Concurrent reservation | Two requests reserve remaining quota simultaneously | Limit is never exceeded |
| Provision failure | Provider fails after reservation | Reservation released after verification |
| Timeout ambiguity | Provider creates resource but broker times out | Reconciliation finds resource without double-allocating |
| Update increase | Increase storage/CPU | Delta reserved before side effects |
| Update decrease | Reduce resources | Committed usage reduced after provider success |
| Deprovision | Resource already absent | Quota release is idempotent |
| Duplicate usage event | Collector resends same event | Ledger does not double-count |
| Late billing adjustment | Provider revises prior-period cost line | Linked adjustment created |
| Shared allocation | Allocate shared cost by usage | Total allocations match source cost within tolerance |
| Unallocated resource | Provider resource lacks mapping | Discrepancy logged, not arbitrarily assigned to a tenant |
| Tenant isolation | Tenant A queries Tenant B's costs | Rejected |
| Price version | Usage spans price change boundary | Correct effective price applied per interval |

Include tests with databases and simulated provider adapters covering failure windows: provider succeeds before broker commits, worker retries, queue redelivers duplicate events, and billing exports arrive late. Tests must assert final ledger states, not merely HTTP responses.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using quota as billing data | Invoices fail to reflect commercial rules | Separate quota, usage, and cost |
| Using namespace as tenant without ownership checks | Misattributes resources across customers | Context resolver and tenant registry |
| Checking quota with SELECT only | Race condition exceeding quota | Reservations and atomic updates |
| Releasing reservation on timeout | Provider may have created the resource | Reconcile provider before releasing |
| Using Kubernetes metrics instead of provider invoices | Misses disk, network, control plane, or discounts | Reconcile with billing exports |
| Allocating shared costs without a policy | Invoices become unexplainable | Versioned allocation policies |
| Assigning entire shared cost to one instance | Wrong chargeback | Allocate or track separate overhead |
| Not deduplicating usage events | Usage/costs get double-counted | Event IDs and unique constraints |
| Overwriting historical billing data | Loses audit trail | Sourced adjustment records |
| Using floating point for money | Rounding errors | Decimals and rounding policies |
| Not storing price versions | Cannot explain older invoices | Effective-dated price books |
| Auto-deleting orphan resources | Risks deleting valid resources | Discrepancy workflow and ownership verification |

## 20. Implementation Checklist for Multi-Tenant Environments

Before releasing a broker to multiple customers, verify:

- [ ] Tenant IDs are derived from authenticated platform contexts.
- [ ] Every OSB instance maps to a provider resource ID and stable external key.
- [ ] Provider resources carry required tags/labels for inventory and cost attribution.
- [ ] Tags/labels are not treated as the sole source of truth.
- [ ] Quotas are separated into clear dimensions and scopes.
- [ ] Provider capacity is checked separately from tenant quotas.
- [ ] Provisions and updates use atomic reservations to prevent race conditions.
- [ ] Reservations bind to operation IDs with recovery if workers crash.
- [ ] Quota commits and releases are idempotent.
- [ ] Allocated, measured, and billable usage are stored separately.
- [ ] Usage events have deduplication keys and clear units/time windows.
- [ ] Provider billing exports are imported and normalized by source ID.
- [ ] Direct and shared costs have versioned allocation policies.
- [ ] Total cost allocations reconcile against provider source costs.
- [ ] Discrepancies are recorded, classified, and resolved with auditing.
- [ ] Price books define currency, effective times, discounts, and rounding policies.
- [ ] Cost/usage/quota APIs enforce tenant isolation.
- [ ] Tests cover concurrent quotas, provider timeouts, duplicate events, and late billing adjustments.

Reconciling quotas and costs across multi-instance environments requires the broker to maintain links from tenants to OSB instances, provider resources, usage samples, and cost lines. Quotas must be reserved atomically prior to allocation; usage requires clear sources, units, and time intervals; costs require price versions and allocation policies; reconciliation must surface discrepancies without blindly auto-correcting. When these layers are cleanly separated and integrated via Spring services, repositories, workers, and provider adapters, a service broker can scale across tenants while maintaining control over capacity, chargeback, and financial transparency.
