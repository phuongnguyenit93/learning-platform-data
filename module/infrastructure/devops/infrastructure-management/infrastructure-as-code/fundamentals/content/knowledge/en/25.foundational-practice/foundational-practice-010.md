# Evaluating a Change That Forces Replacement of a Stateful Resource

An IaC change sometimes cannot update a resource in place. A provider may mark an attribute as `ForceNew`, or the underlying platform service does not support altering that attribute after creation. When that attribute changes, Terraform must destroy the old resource and create a new one. For stateless resources, replacement can be relatively simple. For databases, volumes, object storage, or stateful systems, replacement can cause data loss, service downtime, endpoint changes, and broken connections across numerous consumers.

This lab examines a scenario where a production database currently stores unencrypted data and must move to an encrypted configuration per policy. The provider indicates that this change forces database replacement. Learners will read the plan, identify blast radius, verify backups and recoverability, compare migration strategies, and define go/no-go and cutover criteria.

The goal is evaluating and preparing a controlled change. The lab stops at the plan and review stage; do not apply replacement or deletion operations on a production database.

## 1. Learning Objectives

After this lab, learners can:

- Identify a change that forces Terraform to replace a resource.
- Distinguish in-place updates from destroy/create replacements.
- Assess impact on data, availability, endpoints, permissions, and dependencies.
- Identify backups, snapshots, and restore tests required prior to replacement.
- Compare snapshot/restore, replication, logical migration, and blue/green strategies.
- Understand limitations of `create_before_destroy` and `prevent_destroy`.
- Read plans, store evidence, and establish go/no-go conditions.
- Plan cutover sequence, data verification, and rollback or forward-fix paths.

## 2. Lab Scenario

An e-commerce application uses PostgreSQL on Amazon RDS. The production database holds order data and is actively running. Its current configuration does not have storage encryption enabled. A new security policy mandates that stored data be encrypted using an organization-managed KMS key.

The infrastructure team updates Terraform configuration to enable encryption. The provider indicates that the `storage_encrypted` attribute cannot be changed in place on an existing database. The plan proposes replacing the resource.

Baseline details:

| Attribute | Current status |
|---|---|
| Service | Orders API |
| Database | RDS PostgreSQL |
| Environment | Production |
| Data | Orders and transaction records |
| Size | 450 GB |
| Current encryption | Disabled |
| Goal | Encrypted with approved KMS key |
| Availability requirement | Minimal disruption |
| RPO/RTO | Per service SLA |
| Consumers | API, order workers, and reporting |
| Projected change | Provider requires replacement |

These numbers are mock data for learning. For real systems, pull exact figures from inventory, monitoring, backup catalogs, and service owners.

### Questions to Answer Before Deployment

1. Which attribute forces the resource to be replaced?
2. Will the plan destroy the old resource first or create the new one first?
3. How is data migrated to the new database?
4. Do connection endpoints or secrets change?
5. Which applications and workers must switch to the new database?
6. Can we fall back to the old database once the app writes to the new one?
7. What evidence proves snapshots restore cleanly and data is synced?
8. Who has authority to approve cutover and who can halt the change?

## 3. Distinguishing In-Place Updates from Replacement

An in-place update changes one or more attributes of an existing resource without destroying and recreating it. Replacement creates a brand-new resource to take the old one's place.

In Terraform plans, replacement is commonly denoted by:

- `-/+` : destroy old resource, then create new resource.
- `+/-` : create new resource first, then destroy old resource, when lifecycle and provider allow.

The plan also notes which attribute forces replacement. Read the resource change details carefully rather than looking only at resource add/delete totals.

| Change symbol | Meaning | Risks to evaluate |
|---|---|---|
| `~` update in-place | Updates attributes on existing resource | Downtime, restart, connection or performance changes |
| `-/+` destroy then create | Destroys old resource then creates new | Downtime, data loss, lost endpoint or resource ID |
| `+/-` create then destroy | Creates new resource before destroying old | Name collisions, quotas, cost, migration, and cutover |
| `+` create | Creates independent new resource | Dependencies, permissions, networking, and cost |
| `-` destroy | Deletes resource | Data, consumers, and recoverability |

Not every replacement loses data, yet for stateful resources, assume data is at risk until data preservation and transfer strategies are proven.

## 4. Reading the Plan and Identifying the Cause of Replacement

Suppose the database configuration is managed by Terraform:

~~~hcl
resource "aws_db_instance" "orders" {
  identifier              = var.db_identifier
  engine                  = "postgres"
  engine_version          = var.engine_version
  instance_class          = var.instance_class
  allocated_storage       = 500
  storage_encrypted       = true
  kms_key_id              = var.database_kms_key_arn
  db_subnet_group_name    = var.db_subnet_group_name
  vpc_security_group_ids  = var.database_security_group_ids
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = var.final_snapshot_identifier
}
~~~

This is an illustrative snippet, not a complete production configuration. Usernames, passwords, KMS keys, subnets, and other settings must follow security mechanisms and organizational standards.

When changing `storage_encrypted` from `false` to `true`, the provider may require replacement because the service does not support enabling encryption directly on an existing instance. Exact behavior depends on resource type, pinned provider version, and service capabilities; verify against the provider documentation pinned in the project.

Run read-only or plan-generation steps:

~~~bash
terraform fmt -check
terraform validate
terraform plan -out=database-change.tfplan
~~~

Inspect the plan:

~~~bash
terraform show database-change.tfplan
~~~

Never apply a plan just to see what happens. Saved plans can contain sensitive data; keep them in an access-controlled artifact store with retention limits and never attach raw plans to public logs.

### Identifying Critical Signals

When reading the plan, record:

- Terraform address of the resource.
- Current resource ID and identifier.
- Attribute triggering replacement.
- Ordered sequence of proposed actions.
- Which attributes stay intact and which change.
- Related snapshots, backups, or deletion protection settings.
- Dependent resources and outputs consumed elsewhere.
- Changes to endpoints, DNS, security groups, or KMS keys.
- Any destroy operations outside the database itself.

A plan is evidence of actions Terraform intends given current config, state, and provider. It does not prove data is backed up or the new database is ready to serve applications.

## 5. Identifying Blast Radius

Replacing a database affects multiple components beyond the database resource itself.

~~~mermaid
flowchart TD
    DBOLD["Existing database"] --> API["Orders API"]
    DBOLD --> WORKER["Order workers"]
    DBOLD --> REPORT["Reporting jobs"]
    API --> SECRET["Connection secret"]
    WORKER --> SECRET
    REPORT --> SECRET
    API --> DNS["Database endpoint / DNS"]
    DBOLD --> BACKUP["Snapshots / automated backups"]
    DBOLD --> MON["Metrics / alerts"]
    DBNEW["New encrypted database"] --> API
    DBNEW --> WORKER
    DBNEW --> REPORT
~~~

This diagram shows dependencies to inspect in the lab. Real environments may also include replication, proxies, connection pools, ETLs, read replicas, monitoring agents, and external services.

List all consumers:

| Consumer | Connection method | What to check |
|---|---|---|
| Orders API | Secret or connection string | Endpoint, TLS, credentials, and connection pool |
| Order workers | Secret and runtime IAM | Connectivity, retries, and message handling |
| Reporting jobs | Read endpoint or replica | Read permissions, lag, and schedule |
| Backup service | Snapshot policy | KMS permissions, retention, and restore |
| Monitoring | Metrics integration | Database identifier and alert targets |
| Operators | Console, CLI, or bastion | Access rights and runbooks |

Identify owners for the database, applications, KMS keys, networking, backups, and operations. Never start cutover without knowing every consumer still hitting the old endpoint.

## 6. Assessing Data and Irreversibility

With a database, replacement can create an empty instance. Terraform does not automatically copy business data from the old resource to the new resource just because a new one is created.

Questions to answer:

- Is data fully backed up?
- Does the snapshot sit in the right account and region?
- Is the snapshot encrypted with the desired key?
- Does the KMS key policy allow restore and runtime access?
- Has a restore been tested recently?
- How is data written continuously during migration synced?
- Are open transactions running during cutover?
- Can the old database stay intact during the rollback window?
- Once the new database accepts writes, how would data sync back if fallback is needed?

### A Snapshot Is Not Proof of a Verified Restore

A snapshot in `available` state only means the service created a snapshot. It does not prove:

- The snapshot can restore successfully.
- The application can authenticate against the restored database.
- Required schemas and extensions are intact.
- Critical data is uncorrupted.
- Restore duration meets RTO.
- The KMS key and key usage permissions are still valid.

Run a restore test in an isolated environment and verify data afterward.

### Defining RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically measured in time.
- **RTO (Recovery Time Objective):** target duration to restore service.

Restoring solely from a snapshot taken hours before migration means transactions arriving after that snapshot will be missing in the new database. RPO must be explicitly assessed and accepted prior to cutover.

## 7. Protecting Both Old and New Databases

During migration, prevent Terraform or operators from accidentally deleting the old database before verifying the new one.

Protective layers include:

- Service-level deletion protection.
- Terraform `lifecycle.prevent_destroy` during appropriate phases.
- Backups and snapshots with retention.
- IAM policies restricting delete permissions.
- Dedicated approval for replacement or destroy actions.
- Cutover and rollback runbooks.
- Audit log monitoring for sensitive operations.

Example lifecycle guard:

~~~hcl
lifecycle {
  prevent_destroy = true
}
~~~

`prevent_destroy` makes Terraform reject plans containing a destroy action while that resource block remains in configuration with the rule. It does not replace backups, deletion protection, or IAM guardrails. If the resource block is deleted from configuration, this rule no longer protects the resource the way operators might expect.

Service-level deletion protection can also cause deletions to fail. It is an extra safeguard, not a migration plan. Removing the old resource after cutover requires separate approval and snapshot/retention verification beforehand.

## 8. Understanding Limits of `create_before_destroy`

Terraform's `lifecycle.create_before_destroy` can instruct creating the new resource before destroying the old one:

~~~hcl
lifecycle {
  create_before_destroy = true
}
~~~

This reduces the window where a resource does not exist if two instances can coexist. However, it does not solve these issues:

- Does not copy database data automatically.
- Does not move transactions or replication streams.
- Does not update applications to the new endpoint.
- Does not validate data post-migration.
- Does not allow identical names/identifiers when two resources coexist.
- Does not guarantee quotas, IPs, storage, or service limits suffice for both.
- Does not provide a rollback path once the new database accepts writes.

For databases, creating the new resource first usually requires a distinct identifier, such as `orders-prod-v2`. After restoring or replicating, teams verify data and cut consumers over to the new endpoint.

If the new resource tries to reuse a unique identifier required by the service, `create_before_destroy` cannot succeed. Design explicit identifiers and cutovers rather than toggling lifecycle flags hoping they automate migration.

## 9. Comparing Data Migration Strategies

Several strategies exist for moving data to a new resource. Choice depends on data volume, write rate, allowable downtime, RPO/RTO, and database capabilities.

| Strategy | How it works | Fits when | Key considerations |
|---|---|---|---|
| Snapshot and restore | Take snapshot then restore into new database | Moderate data, maintenance window acceptable | Writes after snapshot are lost without delta sync |
| Native replication | Sync changes from old DB to new DB | Minimal downtime required | Monitor replication lag and consistency |
| Logical export/import | Dump data and import into new DB | Schema or engine change required | Duration scales with data, indexes, and constraints |
| Database migration service | Sync full load plus change data capture | Large data, low downtime requirement | Test mappings, lag, and cutover |
| Blue/green database | Spin up parallel environment, sync, then switch traffic | Service supports native workflow | Check compatibility and parallel run cost |

No single strategy is universally best. A simple snapshot restore fits low-write databases; high-throughput transactional systems often need replication or change data capture to minimize data loss.

## 10. Practicing a Snapshot/Restore Plan

In this lab, we pick snapshot/restore for illustration. This is a simulated plan; do not execute commands creating or deleting production databases.

With Amazon RDS, if the source snapshot is unencrypted, do not assume you can restore directly into an encrypted database. The workflow requires copying the snapshot to a new snapshot encrypted with the target KMS key, then restoring the database from that encrypted snapshot copy. Hence, `approved_encrypted_snapshot_identifier` in the Terraform example must reference the verified encrypted snapshot copy.

### Pre-Migration

1. Confirm database owner and change approver.
2. Check backup retention and existing snapshots.
3. Create snapshot per runbook.
4. Confirm snapshot finishes and is accessible.
5. Identify target KMS key and restore permissions.
6. Test-restore into an isolated environment.
7. Validate schema, extensions, and critical data.
8. Measure restore duration against RTO.
9. Define write-freeze window or delta sync mechanism.

### During Restore

1. Create new database with a distinct identifier.
2. Select source snapshot and target KMS key.
3. Configure subnets, security groups, parameter groups, and monitoring.
4. Wait for `available` status.
5. Verify encryption and KMS key.
6. Test TLS connectivity and read-only queries.
7. Compare row counts, checksums, or business invariants.
8. Verify runtime permissions and backup policies.

### Post-Restore

1. Sync changes arriving after snapshot if strategy requires.
2. Confirm replication lag reaches 0 or cutover threshold.
3. Pause writes during transition if needed.
4. Switch connection secrets or endpoints.
5. Restart or reload connection pools per runbook.
6. Run business smoke tests.
7. Monitor error rates, latency, and database metrics.
8. Retain old database through approved rollback window.

## 11. Designing Cutover and Data Verification

Cutover is the moment consumers shift from the old database to the new database. This is high-risk because two databases could begin receiving diverging write streams.

A cutover plan should specify:

- Maintenance window start time.
- How new writes to the old database are blocked.
- How in-flight transactions finish cleanly.
- How replication or delta sync catch-up is verified.
- Which connection strings or secrets update.
- Order for shifting APIs, workers, and reporting consumers.
- How connectivity and permissions are verified.
- Conditions for reverting to the old endpoint.
- Who holds authority to declare cutover successful.

### Data Verification

Do not just check that the new database accepts connections. Verify integrity against business semantics:

- Row counts in critical tables.
- Total order counts across time ranges.
- Aggregate values or checksums across selected records.
- Foreign keys and constraints.
- Indexes and extensions.
- Sequences or identity counters.
- Transactions near cutover time.
- Jobs and consumers pointing to the right endpoint.

Use read-only queries or test replicas. Never run heavy queries impacting live production databases during peak hours.

## 12. Defining Rollback and Forward-Fix

Database rollback is harder than rolling back a stateless VM. Once the new database accepts writes, the old database lacks those new transactions. Pointing endpoints backward risks losing or splitting data.

Before cutover, answer:

- How long is the old database kept?
- Is reverse replication configured from new to old?
- Can writes stop and flip back safely?
- If rollback is impossible, what forward-fix is prepared?
- Which snapshot serves as the recovery point?
- Who approves data recovery actions?

| Timing | Potentially appropriate handling |
|---|---|
| Before new DB accepts writes | Can revert endpoint to old DB if zero retained writes occurred |
| Mid-cutover, consistency unverified | Halt switchover, keep writes per runbook, and investigate |
| After new DB accepted writes | Requires reverse replication, data reconciliation, or forward-fix; do not blindly repoint to old DB |
| New DB suffers data corruption | Stop writes per incident plan, pick recovery point, and assess data loss |
| Old DB already deleted | Recover from snapshot/backup per RPO and runbook |

Never call repointing endpoints to the old database a safe rollback without proving both sides are in sync.

## 13. Crafting a Safe Terraform Plan

In real configurations, separate migration stages from an uncontrolled single apply.

One approach declares the new database as a separate resource with a unique identifier, cuts consumers over, and finally removes the old database in a separate change.

Illustrative structure:

~~~hcl
resource "aws_db_instance" "orders_v2" {
  identifier              = "orders-prod-v2"
  engine                  = "postgres"
  engine_version          = var.engine_version
  instance_class          = var.instance_class
  storage_encrypted       = true
  kms_key_id              = var.database_kms_key_arn
  snapshot_identifier     = var.approved_encrypted_snapshot_identifier
  db_subnet_group_name    = var.db_subnet_group_name
  vpc_security_group_ids  = var.database_security_group_ids
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = var.final_snapshot_identifier_v2
}
~~~

This is an illustrative example. Restore-from-snapshot parameters and compatible attributes must be verified against the exact AWS provider version and snapshot type. When restoring from a snapshot, certain attributes may be inherited or follow special rules.

The final snapshot identifier must be unique and unused within service scope. Verify snapshot names, retention, and KMS permissions before approving deletion of the old database.

Crucially, the new database gets a distinct identifier and is managed as an independent resource during transition. Once data migrates and consumers cut over, retiring the old database is a separate reviewed change.

### Splitting Changes into Multiple Pull Requests or Change Steps

- Change A: provision new database and required dependencies.
- Change B: restore/replicate and verify data.
- Change C: update endpoints or secrets for consumers.
- Change D: monitor post-cutover and wait out rollback window.
- Change E: separate approval to retire old database.

Not every step strictly requires its own pull request if your change workflow uses another mechanism, yet evidence and approval per stage must remain distinct.

## 14. Using Plan JSON to Inspect Replacement Actions

Terraform can export plans as JSON for pipelines to inspect resource actions. For example, printing only addresses and actions of resources containing a `delete` action:

~~~bash
terraform show -json database-change.tfplan \
  | jq -r '.resource_changes[]
    | select(.change.actions | index("delete"))
    | [.address, (.change.actions | join(","))]
    | @tsv'
~~~

This flags resources undergoing deletion or replacement. However, never rely solely on this script for auto-approval. Pipelines must combine policies based on resource type and sensitivity.

Example policies:

- Block destroying production databases without separate approval.
- Block replacing storage holding critical data without backup evidence.
- Require owner confirmation when changing KMS keys.
- Block network or IAM changes exceeding declared scope.
- Allow replacement in test environments when resources exist solely for tests.

Plan JSON can expose sensitive values. Never dump full JSON to public logs. Inspection scripts should print only safe fields like resource addresses, actions, and non-sensitive metadata.

## 15. Lifecycle Guardrails and Their Limits

Terraform provides mechanisms to control actions, though they do not replace migration workflows.

| Mechanism | Effect | Limitation |
|---|---|---|
| `prevent_destroy` | Blocks plan destroy while resource block retains rule | Does not protect if resource block is deleted; not a backup |
| `create_before_destroy` | Creates new resource before deleting old when feasible | Does not copy data or cut over; can collide on names/quotas |
| Deletion protection | Service refuses deletion while enabled | Can cause destroy runs to fail; needs approved disable flow |
| Final snapshot | Captures final snapshot before delete if configured | Does not prove snapshot restores cleanly |
| Backup retention | Retains backups per policy | Requires testing restores and KMS permissions |
| IAM guardrail | Restricts principals allowed to delete or edit | Must verify roles, policies, and break-glass paths |

Never toggle guardrails arbitrarily just to make a plan succeed. Any guardrail adjustment must be part of a reviewed plan.

## 16. Setting Go/No-Go Criteria

Before starting migration, define criteria permitting continuation and conditions mandating a stop.

| Area | GO when | NO-GO when |
|---|---|---|
| Plan | Replacement targets exact resource and is reviewed | Unexpected destroy/replace out of scope |
| Backup | Snapshot finished, restore test passed | Missing backup or unverified restore |
| Encryption | KMS key, policy, and permissions confirmed | Key or restore permissions unavailable |
| Data | Sync and validation plans ready | Unclear how post-snapshot writes are handled |
| Network | New DB reachable from required sources | Route, firewall, or TLS tests fail |
| Application | Consumers compatible with new endpoint | Consumers not fully inventoried |
| Operations | Monitoring, alerts, and runbooks ready | No on-call owner or recovery plan |
| Approval | Owner and change approver signed off | Missing mandatory approvals |

If any mandatory condition fails, halt migration. Never lower criteria just to fit a change window.

## 17. Exercise: Reading a Plan and Making a Decision

Use the following simulated output:

~~~text
# aws_db_instance.orders must be replaced
-/+ resource "aws_db_instance" "orders" {
      identifier        = "orders-prod"
      storage_encrypted = false -> true # forces replacement
      kms_key_id        = null -> "arn:aws:kms:region:account:key/example"
      ...
  }

Plan: 1 to add, 0 to change, 1 to destroy.
~~~

Answer these questions:

1. Why does Terraform propose replacement?
2. What order does `-/+` indicate?
3. If applied directly, what could happen to the data?
4. Can enabling `create_before_destroy` eliminate all risks? Why or why not?
5. How must snapshot, KMS key, and restore tests be verified?
6. Which consumers must switch endpoints?
7. How do you ensure writes occurring during migration are not lost?
8. What conditions allow cutover?
9. Once the new database accepts writes, is rollback still simple?
10. When is it safe to retire the old database?

### Analysis Hints

- Replacement occurs because the encryption attribute cannot be altered in place under this schema/provider scenario.
- `-/+` indicates destroying the old resource first, then creating the new one in that plan.
- The new database may be empty without snapshot restore or replication.
- `create_before_destroy` affects only lifecycle order; it neither copies data nor switches traffic.
- Verify restore, encryption, KMS rights, networking, schema, and business invariants.
- Inventory every consumer, secret, DNS record, connection pool, and worker.
- Freeze writes or use replication/delta sync and verify lag.
- Cutover happens only when data validation, networking, permissions, readiness, and owner approvals pass.
- Once the new database takes writes, reverting to the old database risks losing new transactions without reverse sync.
- Retire the old database only after the rollback window, backup verification, and separate approval.

## 18. Recording Decisions and Evidence

A change record should capture:

- Commit SHA, pull request, and pipeline run ID.
- Terraform version, provider version, and lock file.
- Backend, workspace, and resource address.
- Reviewed plan artifact.
- Attribute triggering replacement.
- Old and new resource IDs.
- Backup/snapshot identifier and creation timestamp.
- Restore test results.
- KMS key reference and permission validation.
- Data validation results.
- Consumers cut over.
- Maintenance window start and end times.
- Go/no-go decision and approvers.
- Rollback/forward-fix decision.
- Timestamp when old database is cleared for retirement.

Never write passwords, tokens, private keys, raw state, or business data into change records. Link to an access-controlled artifact store with suitable retention.

## 19. Common Mistakes When Evaluating Replacement

| Mistake | Consequence | Fix |
|---|---|---|
| Reading only the plan summary line | Misses attribute forcing replacement | Read full resource change details |
| Applying immediately upon seeing replacement | Risks data loss or downtime | Halt, assess data migration and approvals |
| Thinking `create_before_destroy` moves data | New database launches empty | Design separate snapshot/replication |
| Skipping restore testing | Snapshot might fail when needed | Test restore and verify data |
| Switching DNS alone and forgetting other consumers | Workers or reports keep writing to old DB | Inventory consumers and cutover sequence |
| Ignoring replication lag | Loses final writes | Wait for sync and verify before cutover |
| Falling back to old DB after new DB took writes | Data loss or split-brain | Prepare reverse replication or forward recovery |
| Disabling deletion protection too early | Old DB deleted before verification | Separate approval and keep rollback window |
| Treating `prevent_destroy` as a backup | Zero data recovery options | Maintain backups and restore tests |
| Combining create new, cutover, and delete old in one apply | Hard to pause safely | Split migration into stages |
| Skipping KMS policy checks | Restore or runtime access fails | Test key usage with exact runtime role |
| Using stale plan after state changed | Actions no longer match current state | Regenerate plan and review again |

## Pre-Approval Checklist for Stateful Resource Replacement

- [ ] Identified exact resource and attribute forcing replacement.
- [ ] Confirmed `-/+` or `+/-` ordering in plan.
- [ ] Identified current resource ID, endpoint, and all consumers.
- [ ] Assessed data, downtime, cost, and quota impacts.
- [ ] Verified backup/snapshot completion.
- [ ] Executed restore test and verified data.
- [ ] Verified KMS key and usage permissions.
- [ ] Selected snapshot/restore, replication, or logical migration strategy.
- [ ] Defined how writes occurring during migration stay synced.
- [ ] Defined maintenance window and cutover sequence.
- [ ] Network, TLS, IAM, and readiness tests passed for new resource.
- [ ] Established go/no-go criteria and stop authority.
- [ ] Defined rollback or forward-fix matching data state.
- [ ] Not relying on `create_before_destroy` as a substitute for data migration.
- [ ] Old database protected during rollback window.
- [ ] Retiring old resource treated as a separate decision and change.
- [ ] Plan, test evidence, approvals, and decisions stored securely.

When a change forces replacement of a stateful resource, the plan is only the starting point of evaluation. Teams must understand why replacement occurs, how data is preserved and migrated, how consumers cut over, and whether recovery fits RPO/RTO limits. Only when backups, restores, data validation, networking, permissions, readiness, and approvals all pass is replacement ready for execution.
