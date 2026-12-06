# Temporary Cost Spikes When Replacing or Running Two Resource Generations

An Infrastructure as Code (IaC) change may need to create new resources before deleting old ones. This approach reduces downtime, allows testing of the new target, and provides a window to shift traffic or data. However, while both generations coexist, the organization may pay for both: old and new servers, source and target databases, two sets of load balancers, doubled storage capacity, data replicas, snapshots, IP addresses, and cross-zone data transfer.

Overlap cost is the expenditure incurred during the transition window when old resources have not yet been stopped or deleted while replacement resources have already started billing. This is usually an intentional cost to reduce operational risk. The management goal is not to eliminate all overlap duration, but to forecast accurately, bound duration and scope, monitor usage, and clean up only once safety criteria are met.

## 1. Why Does Resource Replacement Temporarily Increase Cost?

When modifying a resource, a provider may update in place or require creating a new resource. To maintain continuous service, teams often must keep the old resource running while creating and verifying the new one.

Common scenarios:

- **Create-before-destroy:** creating a new instance or database before deleting the old one.
- **Blue-green deployment:** keeping the active blue environment serving while provisioning and testing the new green environment, then shifting traffic.
- **Rolling replacement:** replacing nodes in batches, resulting in both old and new nodes running for a period.
- **Database migration:** running the target database alongside the source during data synchronization and verification.
- **Storage migration:** creating a new volume/bucket, copying data, and retaining the old copy until verified.
- **Disaster recovery test:** standing up a standby environment for a drill that cannot be torn down immediately after testing.

For example, a service runs 4 instances. The team deploys 4 new instances, verifies health checks, shifts traffic, and then deletes the 4 old instances. If both groups run concurrently for 45 minutes, compute costs during that window nearly double for the service, not counting load balancers, disks, logs, and network charges.

## 2. Components That Can Be Billed Concurrently

Compute is not the only source of overlap. Inspect all resources tied to both the old and new lifecycles.

| Component | Potentially Overlapping Costs | Points to Check |
|---|---|---|
| Compute | VMs, instances, nodes, container capacity, or managed nodes | Count, machine type, runtime duration, licenses, and platform fees |
| Database | Instances, read replicas, clusters, provisioned IOPS | Engine/edition, storage, backups, replicas, and sync duration |
| Storage | Volumes, buckets, file systems, snapshots, and replicas | Old/new capacity, versioning, retention, and request fees |
| Load balancing | Load balancers, listeners, target groups, gateways | Operating hours, capacity units, rule count, and processed bytes |
| Network | NAT gateways, public IPs, cross-zone/cross-region transfer | Bytes transferred, gateway/IP hours, and data copy paths |
| Observability | Log groups, metrics, traces, dashboards, and alerts | Ingestion, retention, queries, and duplicate telemetry |
| Backup/DR | Snapshots, vaults, replicas, and additional backups | Stored capacity, cross-region copy, retrieval, and retention |
| Security/key services | KMS keys, secrets, certificates, or licenses | Requests, key usage, counts, and lifespan |
| SaaS/third-party | Per-node, agent, endpoint, or seat licenses | Concurrent count billing vs. billing cycle rules |

Some services bill by the hour, second, capacity, request, or transferred byte. Consequently, comparing instance counts alone can miss major spikes from storage, replication, log ingestion, or network egress.

## 3. Distinguishing Baseline Cost, Overlap Cost, and Cleanup Cost

For budgeting, split the total change cost into three parts:

1. **Baseline cost:** resources serving prior to the change that will continue running after migration completes.
2. **Overlap cost:** old and new resources coexisting during the transition window.
3. **Cleanup/retention cost:** final snapshots, retained backups, extra logs, deletion/retrieval fees, or policy-mandated retention of the old copy.

For example, prior to migration there are 4 VMs and a 500 GB volume. During cutover, the team creates 4 new VMs and a new 500 GB volume, syncs data for 2 hours, and retains the old volume for 24 hours for rollback capability. The cost increase is not just 4 new VMs for 2 hours; the old volume remains billed for 24 hours while the new volume begins billing upon creation.

An approximate model for overlap cost:

\[
C_{overlap} = C_{compute} + C_{database} + C_{storage} + C_{network} + C_{observability} + C_{other}
\]

Where each component must be calculated from its unit price and actual lifespan. For hourly-billed resources:

\[
C_i \approx Quantity_i \times Rate_i \times Duration_i
\]

For storage billed per GB-month, prorate usage duration into a fraction of a month according to the provider's billing rules. For data transfer, estimate copy volume and network path since cross-region or egress rates may differ from intra-region transfer.

This is an estimation model, not an exact invoice. Use the platform's pricing calculator, rate cards, and billing exports to calculate with actual units, regions, and purchasing models.

## 4. Cost Estimation Example for Blue-Green Deployment

Suppose a service has 4 identical instances, each with an assumed rate of 0.10 USD/hour. During migration, the team creates 4 new instances and runs both generations for 3 hours. Load balancers and storage are excluded in this example.

Estimated additional compute cost:

\[
4 \times 0.10 \times 3 = 1.20\ USD
\]

If the team retains the old generation for 12 more hours post-cutover to preserve a rollback window, the old generation's cost during that time is:

\[
4 \times 0.10 \times 12 = 4.80\ USD
\]

The illustrative total overlap compute cost is 6.00 USD. This must be added to disks, load balancers, logs, network transfer, databases, and other components. The unit rate above is purely hypothetical to illustrate the math; do not use it as market pricing or a quote for a specific cloud.

| Item | Quantity | Assumed Unit Price | Duration | Cost |
|---|---:|---:|---:|---:|
| New generation during cutover | 4 instances | 0.10 USD/hour | 3 hours | 1.20 USD |
| Old generation kept for rollback | 4 instances | 0.10 USD/hour | 12 hours | 4.80 USD |
| **Total compute overlap** | | | | **6.00 USD** |

In actual planning, build a table per resource group listing creation time, traffic cutover time, eligible deletion time, and retention expiration. This reveals maximum overlap cost if migration runs long or requires rollback.

## 5. Impact of Replacement Strategy on Cost

Deployment strategies create different cost profiles:

| Strategy | Resource Usage Pattern | Cost Characteristics |
|---|---|---|
| In-place update | Reuses existing resources | Minimal overlap, but may require downtime and carry higher rollback risk |
| Rolling replacement | Replaces nodes in batches | Batch-by-batch overlap; spike depends on batch size and spare capacity |
| Blue-green | Runs nearly full old and new environments | High overlap, though cutover/rollback can be faster |
| Canary | Runs a subset of the new version alongside the old | Smaller overlap than blue-green, requires traffic control and telemetry |
| Database side-by-side | Two databases run concurrently during copy/replication | Can incur significant instance, storage, IOPS, backup, and data transfer costs |

Do not choose a strategy solely on cost. In-place updates may be cheaper but unsuitable if attributes cannot change safely or the service requires fast rollback. Blue-green costs more temporarily while reducing traffic-shift risk. Decisions should balance RTO, data loss tolerance, SLOs, complexity, and cost.

## 6. How Terraform Lifecycle Changes Overlap

Terraform supports `create_before_destroy` to require creating a new resource before deleting the old one when a change forces replacement.

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

When the provider requires replacement, the new resource can be created first, after which Terraform deletes the old resource per the dependency graph. This simultaneous existence creates overlap cost.

Before enabling this lifecycle setting, verify:

- Does the resource allow two copies to coexist?
- Do names, IPs, volumes, or identifiers require uniqueness?
- Is quota sufficient for both generations?
- Are capacity and service limits sufficient to hold both?
- Can the new resource pass health checks before traffic shifts?
- In what order will dependencies be created or deleted?

`create_before_destroy` does not automatically execute blue-green cutover, data synchronization, or hold the old resource for a team-chosen rollback window. Terraform can still destroy the old resource as soon as dependencies allow. If a controlled retention period is needed, split the migration into phases and manage cleanup separately rather than assuming lifecycle keeps resources indefinitely.

## 7. Planning the Overlap Timeline and Cleanup Point

Every migration should have a timeline showing when each generation starts and stops billing.

Example:

```mermaid
gantt
    title Illustrative Blue-Green Migration Timeline
    dateFormat HH:mm
    axisFormat %H:%M
    section Old generation
    Serving traffic       :active, old1, 09:00, 2h
    Held for rollback     :old2, after old1, 3h
    Cleanup               :milestone, old3, 14:00, 0m
    section New generation
    Provision and test    :new1, 10:00, 1h
    Cutover and serving   :active, new2, 11:00, 3h
```

In this example, the new generation starts billing when provisioned at 10:00. The old generation continues billing until cleanup at 14:00. The 10:00–11:00 window is parallel testing; 11:00–14:00 is the phase where the new generation serves while the old generation is retained for rollback.

The timeline should state clearly:

- Creation time of new resources and start of billing.
- Data copy, replication, and verification window.
- Traffic/write cutover time.
- Post-cutover observation window.
- Conditions permitting deletion of old resources.
- Retention expiration or when snapshots may be deleted per policy.
- Person responsible for confirming cleanup.

If cutover fails, the timeline must include a rollback branch and extended cost estimate. Do not schedule cleanup at a fixed clock time if safety criteria have not been met.

## 8. Controlling the Lifespan of Temporary Resources

Overlap should last only as long as necessary. Control mechanisms:

- Tag temporary resources with `migration_id`, `temporary`, `owner`, and `expires_at`.
- Create a ticket or change record containing the retention deadline for old resources.
- Set reminder schedules before the rollback deadline expires.
- Use automation to list overdue resources and request owner confirmation.
- Create cleanup jobs with dry-run, allowlists, and approvals for sensitive resources.
- Check attachments, traffic, snapshots, backups, and consumers before deletion.
- Record post-cleanup evidence for billing reconciliation.

Do not automatically delete every resource tagged `temporary` upon hitting its expiration date. A migration may be extended due to an incident or require keeping backups per policy. Automation should alert and request confirmation; for stateful/data resources, require dedicated policies and safeguards against accidental deletion.

## 9. Observing Costs During Migration

Before and during migration, teams should track both cost and technical signals. Billing data has latency, so you cannot rely solely on real-time cost dashboards to decide on cleanup.

Metrics to observe:

| Group | Metrics | Purpose |
|---|---|---|
| Compute | Instance count, vCPU-hours, node-hours | Confirm counts of both generations and runtime |
| Database | Instance-hours, storage, IOPS, replica lag | Track cost and data sync health |
| Storage | GB-month, snapshot size, object versions | Identify doubled capacity and lingering copies |
| Network | Bytes transferred, cross-zone/cross-region traffic | Estimate copy and egress fees |
| Load balancing | Capacity units, processed bytes, target count | Track costs while two pools are active |
| Logs/metrics | Ingestion volume, retention, query usage | Detect duplicate logs or sudden spikes |
| Application | Error rate, latency, throughput, health | Confirm migration meets operational criteria |
| Data integrity | Replication lag, checksum, row count | Decide whether traffic shift or cleanup is safe |

Cost observability should combine billing exports, cost allocation tags, cloud cost explorers, and runtime metrics. Billing shows recorded charges; resource metrics explain root causes and enable earlier action.

## 10. Pre-Estimating and Comparing with Actuals

Before the change window, estimate costs for multiple scenarios:

- **Standard scenario:** migration completes on the expected timeline.
- **Extended scenario:** replication or testing takes longer, requiring both generations to run extra hours/days.
- **Rollback scenario:** reverting to the old generation while keeping the new one for investigation or planned teardown.
- **Delayed cleanup scenario:** old resources, snapshots, and logs persist longer than planned.

After migration, compare actual costs against estimates by migration ID, tag, account, project, or cost center. Separate overlap-driven increases from normal load growth, price changes, or other concurrent changes in the period.

Example tracking table:

| Item | Estimated | Actual | Variance | Explanation/Action |
|---|---:|---:|---:|---|
| Compute overlap | 6 hours | 8 hours | +2 hours | Extended health checks; update buffer duration |
| Storage overlap | 24 hours | 48 hours | +24 hours | Old volume kept for rollback; confirm cleanup |
| Data transfer | 200 GB | 310 GB | +110 GB | Multiple resyncs; investigate replication strategy |
| Snapshot retention | 7 days | 14 days | +7 days | Snapshot retained per incident request |

Figures are illustrative. What matters is that every increase has an identified cause, owner, and decision: accept, optimize next time, or execute cleanup.

## 11. Setting Budgets and Guardrails for Temporary Cost Spikes

A migration should have an approved cost limit. Guardrails may include:

- Maximum overlap budget per migration or change ticket.
- Maximum number of resources allowed to run concurrently.
- Maximum duration for keeping the old generation post-cutover.
- Hourly/daily cost thresholds with breach alerts.
- Additional approval required if migration stretches or scope expands.
- Rule prohibiting unplanned replicas/snapshots without owner confirmation.

Budget alerts cannot always stop spending immediately because billing data lags. Therefore, combine deployment-layer limits (quotas, counts, policies, expiry) with cost alerts and operational checks.

Do not set budgets so tight that teams are forced to clean up before verifying safety. Estimates need contingency for retries, replication lag, and rollback, along with defining who can approve budget overruns.

## 12. Assigning Accountability and Cost Tagging

To trace overlap costs to a specific migration, both new and old resources need consistent metadata. Useful tags/labels:

- `service`: service or application.
- `environment`: dev, staging, production.
- `owner_team`: responsible team.
- `migration_id`: change or migration identifier.
- `generation`: blue/green, old/new, or deployment version.
- `lifecycle`: active, temporary, retained, pending-cleanup.
- `expires_at`: scheduled review or expiration timestamp.
- `cost_center`: cost allocation unit.

Not every cloud provider propagates all tags into billing immediately or supports identical allocation mechanisms. Activate cost allocation tags/labels and verify data appears in reports. For untaggable resources, use accounts, projects, resource groups, or inventory mappings.

A `generation=old` tag does not authorize deletion. It only aids analysis and management; cleanup still requires verifying consumers, retention, and approvals.

## 13. Post-Migration Cleanup Workflow

Cleanup should be a pre-designed phase with explicit gates and evidence. Reference sequence:

1. Service owner confirms the new generation meets health, SLO, and business criteria.
2. Data owner confirms data is synchronized and recovery points meet requirements.
3. Verify traffic, DNS, scheduled jobs, webhooks, and consumers have moved to the new target.
4. Verify the old generation receives no traffic or data writes.
5. Confirm the rollback window has ended or formally approve an extension exception.
6. Check snapshots, backups, legal holds, and retention policies before deleting.
7. Generate a dedicated Terraform plan for cleanup; review every destroy action.
8. Apply after approval and verify old resources were removed within scope.
9. Check billing/asset inventory after an appropriate interval to catch orphaned resources.
10. Close the migration record, record actual costs, and update runbooks.

Do not bundle old resource cleanup into the same plan as cutover if the team requires an observation or rollback window. A separate cleanup plan lets reviewers clearly inspect destructive actions and verify when they are permitted.

## 14. Common Mistakes When Managing Overlap Cost

| Mistake | Consequence | Improvement |
|---|---|---|
| Counting compute only | Misses storage, backups, network, and observability | List every related resource |
| Not recording create/delete timestamps | Unknown overlap duration | Use a timeline and migration ID |
| Deleting old generation immediately after cutover | Loses rollback path if late issues surface | Retain for an approved observation window |
| Keeping old resources indefinitely | Ongoing cost growth and orphans | Expiry tags, owners, and cleanup reviews |
| Auto-deleting based solely on tags | Risk of deleting needed backups or active resources | Verify consumers, retention, and approval |
| Ignoring data transfer | Bill spikes from cross-region/zone copies | Estimate bytes and transfer paths |
| Using budget alerts as the sole blocker | Billing delay causes budget overrun before alert | Combine quotas, policies, and expiry |
| Missing old/new generation tags | Hard to attribute migration costs | Standardize generation and migration IDs |
| Treating `create_before_destroy` as full blue-green | Lacks cutover/rollback control | Separate provisioning, traffic shift, observation, and cleanup |
| Not comparing actuals against estimates | Future plans fail to improve | Record variance, cause, and action items |

## 15. Pre- and Post-Migration Checklist

**Before Deployment**

- [ ] Identified which resources must coexist concurrently.
- [ ] Estimated compute, database, storage, backups, network, and observability.
- [ ] Calculated costs across overlap duration and post-cutover retention.
- [ ] Prepared standard, extended, and rollback scenarios.
- [ ] Defined budget, alert thresholds, and overrun approver.
- [ ] Old/new resources carry tags or mappings for cost allocation.
- [ ] Verified quotas and capability to run two generations concurrently.
- [ ] Defined cutover timeline, observation window, and cleanup conditions.

**After Cutover**

- [ ] New generation passes health, SLO, data, and traffic criteria.
- [ ] Old generation has no unexpected consumers or data writes.
- [ ] Rollback window has ended or been formally extended with approval.
- [ ] Backups/snapshots are retained per policy and protected from accidental deletion.
- [ ] Cleanup plan reviewed and applied separately when appropriate.
- [ ] Inventory and billing checked for leftover resources.
- [ ] Actual costs compared against estimates with variances explained.
- [ ] Migration record, owner, and runbooks updated.

Temporary cost spikes are a predictable consequence of replacing or maintaining two resource generations. When teams inventory all billable components, chart an overlap timeline, set budgets, and monitor both billing and telemetry, this spike becomes a controlled part of the change plan. Clean up only once services and data are verified, while preserving the exact copies required by recovery policies.
