# Distinguishing Deletion Protection from Ensuring Availability

In Infrastructure as Code (IaC), a resource may need to be protected against accidental deletion while the system using that resource must continue serving when faults occur. Both goals relate to the infrastructure lifecycle, yet they address different risks.

**Deletion protection** prevents or makes it difficult to delete a resource when the operation has not been authorized. **Availability** expresses a service's ability to continue providing its function over a committed period and quality level. A database with deletion protection enabled can still go down due to hardware failure, lost connectivity, or running out of storage. Conversely, an application cluster with multiple replicas can continue serving when one server is deleted, even if individual servers are not protected from deletion.

To design a safe lifecycle, combine controls for destructive operations, data retention and recovery, redundancy, failover, observability, and operational procedures.

## 1. Two Different Protection Goals

### Deletion Protection

Deletion protection focuses on preventing a resource from being removed unintentionally or before control conditions are met. Common causes include:

- An operator selects the wrong resource in the management console.
- An IaC change accidentally produces a destroy or replace plan.
- A pipeline runs with the wrong environment variable or workspace.
- An overly privileged account is misused or compromised.
- A module is removed or renamed, causing the tool to interpret that the resource is no longer needed.
- An automated cleanup operation accidentally deletes data or resources still in use.

Protection mechanisms can reside in the IaC tool, the provider's API, IAM/RBAC permissions, retention policies, or storage systems. Each mechanism blocks a different type of action and has a different scope.

### Availability

Availability focuses on a service's ability to operate when a component fails or becomes unreachable. A service can lose availability even though no resource was deleted, such as:

- A server still exists, but the application process hangs.
- A database is not deleted, but cannot accept connections.
- A deployment zone loses power or network connectivity.
- DNS or the load balancer encounters an issue.
- Capacity, connections, or quotas are exhausted, causing new requests to be rejected.
- A new release introduces a bug across all replicas.

Measures to increase availability typically include multiple replicas, multiple fault zones, load balancing, health checks, failover, autoscaling, monitoring, and incident response procedures.

## 2. Protecting a Resource Is Not the Same as Protecting a Service

Consider a production database with only a single instance. The team enables deletion protection and restricts delete permissions. That reduces the risk of the database being accidentally deleted, yet the instance can still suffer storage failure, lose network connectivity, or lack query-processing capacity.

Conversely, a web service with three servers behind a load balancer can keep serving when one server fails or is replaced. Each server can be recreated from a tested image. Service continuity comes from having replacement replicas and traffic-shifting mechanisms, not from preventing deletion of individual machines.

| Question | Deletion Protection | Ensuring Availability |
|---|---|---|
| Primary risk | Resource deleted unintentionally | Service stops or degrades serving capability |
| Focus target | Resources, data, backups | Services and user request flows |
| Common measures | Deletion protection, `prevent_destroy`, IAM deny, retention | Redundancy, health checks, load balancing, failover |
| When a resource fails | Can retain the resource for investigation or recovery | Shift load to healthy replicas or recover the service |
| Success condition | Deletion operations must be controlled | Service meets defined SLI/SLO |
| What it does not guarantee | That the resource continues functioning well | That data will not be deleted or corrupted |

A good design may require both. Critical databases need protection from accidental deletion, recoverable backups, and a redundancy architecture aligned with availability requirements.

## 3. Deletion Protection Layers in IaC

Do not rely on a single mechanism. The following control layers can be combined.

### Lifecycle Guard in Terraform

Terraform supports `prevent_destroy` inside the `lifecycle` block to reject plans containing a destroy action for the resource while the rule remains applied.

~~~hcl
resource "aws_db_instance" "primary" {
  identifier          = "orders-production"
  deletion_protection = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

In this example:

- **`prevent_destroy = true`** is a guard at the Terraform configuration layer. It blocks a plan requesting Terraform to destroy the resource while the configuration block still applies the lifecycle rule.
- **`deletion_protection = true`** is an attribute of the RDS service provided by AWS. It instructs the service to reject deletion operations while protection is enabled.

These two mechanisms operate at different layers and complement each other. `prevent_destroy` does not stop someone with permissions from calling the API or deleting the resource directly outside Terraform. Platform deletion protection can block deletion operations across multiple management paths, depending on the service and permissions.

There is an important limitation: `prevent_destroy` is not a permanent lock attached to the resource in the cloud. If the resource block is deleted completely from the configuration, the lifecycle rule is also no longer in the configuration to protect against the destroy action resulting from removing that block. Therefore, review diffs and plans when deleting or moving resources, and combine with platform-level protections and access controls.

### Platform-Provided Deletion Protection

Many cloud services offer deletion protection attributes or flags. For example, a database service may require disabling deletion protection before the API allows deleting the instance. Some storage services support versioning, soft delete, or Object Lock to retain data by policy.

Specific mechanisms vary by resource type. Read the documentation for the exact service and provider, verifying which operations the attribute affects, who can disable it, and whether any exceptions exist.

### IAM, RBAC, and Least Privilege

Access permissions can limit who is allowed to delete resources or disable protection mechanisms. For example:

- Plan pipelines only have permission to read resources and read state.
- Apply pipelines may only modify resources belonging to their assigned environment.
- Permission to delete production databases is granted only to approved operational roles.
- Disabling deletion protection requires separate permissions or an additional approval step.
- Break-glass accounts are protected, logged, and used only during incidents.

Least privilege limits blast radius when credentials leak or a pipeline is misconfigured. However, policies must be tested to avoid blocking legitimate recovery operations.

### Retention and Soft Delete

Retention policies specify that data or resources are kept for a period of time. Soft delete retains objects in a recoverable state for a set period before permanent deletion. Versioning keeps old versions so content can be restored.

These mechanisms are useful for object storage, backups, and some data services. They do not automatically keep an application running continuously; they improve the chances of recovery when data is deleted or overwritten.

### Immutable Backups and Object Lock

Immutable backups are protected from modification or deletion for a set period. Object Lock or equivalent WORM mechanisms can support this requirement. This is an important defense layer against human error, ransomware, or compromised accounts.

Choose appropriate retention periods, protect policy administration permissions, and test recoverability from backups. An immutable copy that is unreadable, incomplete, or lacks a restore process still fails to recover the service on time.

## 4. Commonly Confused Mechanisms

Several IaC attributes sound protection-related but actually solve different problems.

| Mechanism | Purpose | Does Not Guarantee |
|---|---|---|
| `prevent_destroy` | Blocks Terraform destroy plans while the lifecycle rule remains applied | Does not block direct deletion via API or console |
| Deletion protection | Instructs the service to reject deletion operations per platform mechanism | Does not prevent operational errors, lost connectivity, or data corruption |
| IAM/RBAC deny delete | Restricts identities allowed to delete | Does not protect against all admin accounts or errors outside policy scope |
| Backup/snapshot | Restores data or saved state | Does not keep the service running continuously when a resource fails |
| Retention/Object Lock | Keeps data or versions for a retention period | Does not automatically provide compute, networking, or failover |
| `create_before_destroy` | Creates the new resource before reclaiming the old one in certain changes | Not a deletion-blocking mechanism and does not shift traffic automatically |
| `ignore_changes` | Ignores certain attribute differences during planning | Does not protect a resource from destroy |
| State locking | Prevents concurrent state writes per backend mechanism | Does not prevent a resource from being deleted directly on the cloud |

In particular, `create_before_destroy` controls replacement ordering, whereas `prevent_destroy` blocks certain destruction plans. These two lifecycle rules do not replace one another. `ignore_changes` should also not be used as a way to shield critical resources from all changes.

## 5. Architectural Layers That Increase Availability

Availability usually requires multiple coordinated layers. A redundant component is only useful if it can take over responsibility and its dependencies remain functional.

### Redundancy

Running multiple copies of a component helps the system keep operating when one copy fails. For example, an application has three instances instead of just one.

Redundancy must be placed across independent failure domains. Three servers sitting on the same physical host or depending on a single network zone can still all be affected by a single shared outage.

### Multi-AZ (Multiple Availability Zones)

Deploying replicas across multiple Availability Zones reduces reliance on a single fault zone. If one zone experiences an outage, traffic can shift to remaining zones when the application, networking, database, and routing mechanisms are designed appropriately.

Multi-AZ does not mean every outage switches over instantaneously or without data loss. Behavior depends on the service, replication mode, failure detection time, and failover capability.

### Load Balancing and Health Checks

Load balancers distribute requests to instances eligible to receive load. Health checks remove unhealthy instances from the serving pool. Health checks must inspect true health signals: a process still listening on a port may not be able to serve business requests.

If health checks are too sensitive, the system may continuously remove and re-add healthy instances. If too lenient, traffic continues going to failed instances. Select appropriate thresholds, intervals, and check paths.

### Failover

Failover is shifting a role or traffic from a failing component to a standby component. Failover can be automatic or operator-triggered.

A failover workflow must define:

- What conditions count as a failure?
- Which component has authority to decide the switch?
- How long does it take to detect and switch roles?
- How do we prevent two instances from both claiming the primary role?
- To what degree is data synchronized?
- When and how do we switch back?

### Autoscaling and Reserve Capacity

Autoscaling adjusts resource counts based on load or policy. It helps maintain serving capacity when traffic increases or an instance is lost. However, autoscaling does not replace quotas, capacity planning, cost controls, and launch rate limits.

A system may fail to scale if the deployment zone runs out of quota or the image boots too slowly. Maintain capacity buffers or fallback options for traffic spikes.

## 6. Backup, Replication, High Availability, and Disaster Recovery

These terms often appear together but do not share the same objective.

**Backup** is a copy of data or state saved for recovery after accidental deletion, data corruption, or an incident. Backups are usually scheduled or event-driven and require a restore workflow.

**Replication** copies data or state to another copy. Replication can be synchronous or asynchronous. It supports failover and reduces data loss, though logic errors or accidental deletions can be replicated to the secondary copy.

**High Availability (HA)** is a design that helps a service keep operating when one or more components fail within assumed bounds. HA typically uses redundancy, health checks, failover, and elimination of single points of failure.

**Disaster Recovery (DR)** is the ability to recover a system after a major incident such as losing an entire region, widespread data corruption, or a security incident. DR usually includes off-domain backups outside the primary failure domain, standby infrastructure, runbooks, and recovery drills.

| Measure | Problem Addressed | Verification Question |
|---|---|---|
| Backup | Data lost or corrupted | Can it be restored, and how long does it take? |
| Replication | Maintain data copy, support failover | What is replication lag and the risk of replicating errors? |
| HA | Component fails while service must keep serving | Does failover meet targets? |
| DR | Major incident destroys primary environment | Can it be rebuilt elsewhere within the required time? |
| Deletion protection | Prevent unintended delete operations | Who can disable protection and what is the approval workflow? |

A database replica in another region is not automatically an independent backup. If an account or admin credential is compromised, an attacker can delete both the primary and the replica if they share the same permission boundary. Backups need separate protection boundaries and retention policies.

## 7. RPO and RTO: Measuring Recoverability

Two metrics commonly used when designing backups and DR are:

- **Recovery Point Objective (RPO):** the maximum acceptable data loss, typically measured as the time between the incident and the recoverable data point.
- **Recovery Time Objective (RTO):** the target duration to restore service after an incident.

For example, if RPO is 15 minutes, the backup or replication design must limit maximum data loss to that corresponding window. If RTO is 2 hours, the workflow must restore the service within that time, including incident detection, decision-making, resource provisioning, restore, and verification.

RPO/RTO are targets that must be validated through testing. Backup frequency alone does not prove actual RPO; snapshot creation time is not equal to restore time. Both data recovery time and bringing the application back to a serving state must be measured.

## 8. Combining Deletion Protection and Availability in IaC

IaC can describe multiple layers of a design:

- Guards preventing Terraform from generating unintended destroy plans.
- Deletion protection attributes of the target service.
- IAM/RBAC and policies restricting deletion operations.
- Backups, snapshots, and retention.
- Multiple instances, subnets, or zones.
- Load balancers, health checks, and autoscaling.
- Replication and failover configurations.
- Logs, metrics, alerts, and operational metadata.

High-level example for a critical database:

~~~hcl
resource "aws_db_instance" "primary" {
  identifier                = "orders-production"
  engine                    = "postgres"
  instance_class            = var.database_instance_class
  allocated_storage         = 100
  deletion_protection       = true
  backup_retention_period   = 14
  skip_final_snapshot       = false
  final_snapshot_identifier = var.final_snapshot_identifier

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This example illustrates several RDS attributes. Engine, version, size, encryption, subnet group, security group, and other parameters must be declared according to the actual environment. `backup_retention_period` configures automated backup retention duration; it does not prove backups can be restored. `deletion_protection` and `prevent_destroy` protect at two different layers.

For the application tier, multiple instances can be deployed across multiple zones behind a load balancer. Each instance can be replaced on failure. The database requires its own HA or failover mechanism, because multiple application servers do not keep a single database from becoming a single point of failure.

## 9. Controlled Workflow for Deleting a Critical Resource

Deletion protection does not mean a resource can never be deleted. Resources may need to be retired, replaced, or removed at the end of their lifecycle. Deletion must follow a process to avoid data loss or unintended outages.

A workflow may include:

1. **Identify owner and purpose:** which environment does the resource belong to, who is responsible, and which systems depend on it?
2. **Check usage:** verify whether traffic, connections, volume attachments, DNS, jobs, and consumers are still active.
3. **Evaluate data:** determine which data must be kept, backups to create, and retention periods.
4. **Verify recoverability:** confirm snapshots or backups are readable and can be restored in a test environment.
5. **Create a change plan:** inspect the plan for destroys, replaces, and dependency changes.
6. **Approve:** authorized approvers confirm impact, timing, and rollback plan.
7. **Unlock per process:** if needed, change deletion protection or lifecycle guards in a separately reviewed change.
8. **Execute deletion:** apply the approved plan, monitoring logs and API status.
9. **Verify:** check that the resource was handled properly, retained data still exists, and dependencies were not left behind.
10. **Update documentation:** record approvers, timestamp, snapshots, results, and retention periods.

With Terraform, do not delete the resource block from code and then look for protection. Once the block disappears, `prevent_destroy` inside that block also ceases to apply. Separate the process into reviewed changes: first adjust guards and protection attributes as planned; then generate a separate destroy plan, check the final snapshot, and only then execute deletion.

## 10. Incident Response Workflow When a Critical Resource Fails

When a critical database or server fails, the first objective is usually restoring service according to a defined runbook. Whether to delete or retain the resource should depend on the incident type.

1. Detect and triage the fault via metrics, logs, health checks, and alerts.
2. Identify blast radius and healthy resources.
3. If a ready replica exists, shift load or fail over per policy.
4. Preserve logs, snapshots, and evidence needed for investigation.
5. Evaluate data and replication lag before selecting a recovery copy.
6. Restore or replace the failed component.
7. Verify data integrity and business flows.
8. Monitor post-recovery and update incident status.

Deletion protection can stop someone from accidentally deleting a database under investigation. However, if an instance is severely broken, the team may still need to fail over or replace it. Protection mechanisms must support legitimate recovery workflows, not turn recovery into an impossible action.

## 11. Integrated Example: Web Application Using a Production Database

Suppose a web application has three layers:

- A load balancer receiving HTTPS.
- Multiple application instances running in two Availability Zones.
- A database storing order data.

A protection and availability design could include:

| Layer | Deletion Protection | Availability Measures |
|---|---|---|
| Load balancer | Restrict delete permissions, plan review | Deployed via managed service with health checks and stable endpoint |
| Application instances | Managed via IaC and per-environment permissions | Multiple instances, autoscaling, rolling replacement |
| Database | Deletion protection, `prevent_destroy`, IAM, backup retention | Service-managed Multi-AZ/failover, monitoring, and recovery testing |
| Backups | Retention, separate delete permissions, immutable copies | Rehearsed restore and DR procedures |
| DNS and network | Review destructive changes, restricted admin permissions | Stable endpoints, routing, and region failover options |

When an application instance fails, autoscaling or a controller can create a replacement instance. The service keeps operating if enough healthy instances remain and the load balancer removes the failed instance.

When the primary database encounters an issue, the HA mechanism can switch to the standby if supported by the service and configuration. Enabling deletion protection does not perform failover; it only protects against deletion operations. Backups help recover when data is corrupted or deleted, though restore time may be longer than failover.

If the team needs to delete the database when decommissioning an environment, they must check retention, final snapshots, consumers, and approvals before disabling guards. If the database fails and needs replacement, determine whether failover, restore, or migration is the right option before deleting the old resource.

## 12. Testing Protection and Availability

A design cannot be verified merely by enabling attributes in code. Controlled testing is required.

### Testing Deletion Protection

- Generate a plan intending to destroy in a test environment and verify `prevent_destroy` blocks the right cases.
- Verify platform deletion protection rejects delete operations when enabled.
- Verify standard roles cannot disable guards or delete production resources.
- Verify logs record who changed protection policies.
- Test the permitted workflow to disable guards and delete a resource when approved.

Do not run deletion tests on real production resources just to test protection mechanisms. Use a test environment or non-critical resources containing no important data.

### Testing Backup and Restore

- Verify backups are created on schedule.
- Check retention periods and delete permissions.
- Restore into an isolated environment.
- Reconcile record counts, schema, and data integrity.
- Measure actual restore time.
- Confirm the application can connect and operate after recovery.

### Testing HA and Failover

- Simulate losing an instance or a component in a test environment.
- Verify health checks remove the failed component accurately.
- Measure traffic-shifting or failover time.
- Check whether remaining count and capacity handle the load.
- Assess whether data is lost or delayed in synchronization.
- Rehearse returning to normal state after the incident.

A system can only be considered to meet availability goals when measured test results align with the established SLO and failure assumptions.

## 13. Common Misconceptions

**"Enabling deletion protection keeps the service always available."** This mechanism only controls deletion operations. The resource can still fail, lose networking, or fail to handle load.

**"Having backups means HA is unnecessary."** Backups restore data; HA maintains service continuity when components fail. Restoring from backup can take significant time and cause downtime.

**"Replication replaces backups."** Replication can replicate deleted or corrupted data as well. Backups with appropriate retention and protection boundaries are still needed.

**"`prevent_destroy` blocks all ways to delete a resource."** It blocks destroy plans through Terraform while the lifecycle rule remains applied. It does not block direct deletion outside Terraform and is not a standalone guard on the cloud.

**"`create_before_destroy` protects critical resources."** It controls replacement ordering in certain scenarios; the old resource is still intended to be reclaimed after creating the new one.

**"Multiple instances always create HA."** If all instances depend on the same single database, zone, or network, a shared single point of failure can still bring the service down.

**"A created snapshot means it is recoverable."** Only testing a restore verifies that a backup is complete and usable within the required timeframe.

**"Never deleting production resources is safe."** Outdated, misconfigured, or compromised resources may need to be replaced or decommissioned. A safe, approved deletion process is required.

## 14. Resource Lifecycle Design Checklist

When designing or reviewing a critical resource, answer:

- Does the resource hold critical data or serve a critical business role?
- Who owns the resource and who has delete permissions?
- Are `prevent_destroy` or platform deletion protections configured?
- If the resource block is removed from code, will the Terraform guard still apply?
- Does IAM/RBAC separate read, update, disable-protection, and delete permissions?
- Are there retention, versioning, snapshots, or immutable backups?
- Have backups been restore-tested and timed?
- Is the resource a single point of failure for the service?
- Is there redundancy across independent failure domains?
- Do health checks and failover operate properly?
- Have RPO and RTO been agreed upon and verified?
- Does the plan contain any unexpected replace or destroy actions?
- Does the workflow for disabling guards and deleting the resource include approval, snapshots, and verification?
- Are logs, metrics, and runbooks sufficient to respond to incidents?

Deletion protection helps govern the lifecycle and reduces the risk of losing resources unintentionally. Availability requires an architecture capable of fault tolerance, failover, recovery, and validation. By combining guards, permissions, retention, backups, redundancy, failover, and operational procedures, teams can protect critical data while maintaining services according to committed targets.
