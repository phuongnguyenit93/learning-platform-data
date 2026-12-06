# Rehearsing Recovery Against Target Time and Acceptable Data Loss

Infrastructure as Code (IaC) helps recreate infrastructure from source code, yet the ability to re-run Terraform does not automatically guarantee a service can recover after an incident. Systems also depend on application data, state backends, identities, secrets, images, DNS, certificates, quotas, and external services. A recovery plan is trustworthy only when teams have practiced recovery under realistic conditions and measured actual time and data loss.

Recovery drills must be anchored in two key objectives: **RTO (Recovery Time Objective)** is the maximum acceptable time to restore the service; **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as a time span of data. Teams must translate these two targets into concrete scenarios, procedures, owners, and verification criteria.

## 1. RTO and RPO Describe Two Distinct Bounds

RTO and RPO are usually derived from business requirements, data classification, and the impact of service downtime.

- **RTO:** the maximum duration from service disruption until the service is restored to an acceptable level. RTO is not just server creation time; it must include incident detection, recovery decision, infrastructure provisioning, data recovery, verification, and reopening traffic.
- **RPO:** the maximum time span of data an organization accepts losing when recovering to a pre-incident point. A 15-minute RPO means the recovery point may lose at most roughly 15 minutes of the latest data, per agreed measurement methods and conditions.

For example, a system targeting a 2-hour RTO and 15-minute RPO must prove that under the chosen scenario, the service returns to acceptable operation within 2 hours and recovered data lags no further than 15 minutes behind the incident timestamp per measurement criteria.

| Objective | Question | Unit | Example |
|---|---|---|---|
| RTO | How long can the service stay down at most? | Time | 2 hours |
| RPO | How much time worth of data can be lost at most? | Time | 15 minutes |

The two objectives are independent. You can restore servers quickly yet lose extensive data if backups are stale; or preserve data near the incident timestamp yet spend hours rebuilding infrastructure. Drills must measure both.

## 2. Translating Business Objectives into Technical Criteria

Do not pick RTO/RPO solely based on existing technical capabilities. Service owners, data owners, and operations teams must agree on tolerable outage and data loss levels.

An objective table may include:

| Component | Target RTO | Target RPO | Recovery criteria |
|---|---:|---:|---|
| Order API | 2 hours | 15 minutes | Sample read/write requests succeed, errors and latency within thresholds |
| Transactional database | 1 hour | 5 minutes | Restored to a valid data point, consistency checks passed |
| Reporting system | 12 hours | 24 hours | Data pipelines re-run and reports regenerated |
| Observability system | 4 hours | 1 hour | Ingests new metrics/logs; history may recover under separate policy |

Numbers are illustrative only. Every service needs approved targets based on business impact, cost, and platform capabilities. Define clearly what "service recovered" means: merely an endpoint responding, or full write functionality, background processing, integrations, and reporting working.

Define explicitly:

- When RTO starts counting: when the fault is detected, when an incident is declared, or when the service stops operating.
- When RTO stops counting: when infrastructure is ready, when smoke tests pass, or when the service owner confirms stable operation.
- RPO reference point: incident timestamp, last confirmed transaction timestamp, or last backed-up/replicated data timestamp.
- Data types in RPO scope: primary database, object storage, queues, files, configuration, and external data.
- Exclusions and minimum service levels during degraded operation.

## 3. Distinguishing Infrastructure, State, and Application Data Recovery

An IaC system typically has at least three layers requiring separate recovery:

1. **Infrastructure:** networking, compute, database instances, storage, load balancers, IAM, DNS, and platform services.
2. **IaC state and code:** repositories, module versions, provider lock files, backend state, state versions/backups, backend configuration, and change history.
3. **Data and application state:** database records, object files, queues, transaction logs, runtime configuration, and user-generated data.

Recovering one layer does not automatically recover the other two. You can rebuild a cluster with Terraform yet lack database backups. You can restore a database yet lack networking, roles, or secrets for the application to connect. You can hold a state backup yet lose backend credentials and encryption keys.

| Layer | Recovery source | Verification question |
|---|---|---|
| Infrastructure | IaC repo, modules/providers, images, and cloud APIs | Can it rebuild in the right account, region, network, and permissions? |
| State | Remote backend, versioning, backups, and locking | Is valid state available with matching lineage/serial and resource mappings? |
| Data | Database backups, transaction logs, replication, object versioning | Can RPO be met and consistency verified? |
| Secrets/identity | Secret manager, KMS/key services, identity providers | Can credentials be issued and backups decrypted securely? |
| Service | Application artifacts, config, DNS, certificates, and runbooks | Can it start, pass checks, and open traffic within RTO? |

## 4. Selecting an Appropriate Recovery Strategy

DR (*Disaster Recovery*) architectures can be organized across tiers of readiness and cost:

| Strategy | How it works | Characteristics |
|---|---|---|
| Backup and restore | Provision infrastructure and recover data after an incident occurs | Lower ongoing cost, typically longer RTO |
| Pilot light | Critical core components stay ready; the rest scales out during an incident | Balances cost and recovery time |
| Warm standby | Standby environment runs continuously at reduced scale or load | Enables faster cutover, requires continuous syncing and regular checks |
| Active-active | Multiple regions/sites serve traffic concurrently | Low RTO if properly designed, yet complex with consistency/conflict challenges |

No single strategy fits every system. Choose based on RTO/RPO, cost, data consistency demands, cloud service limits, and operational maturity. IaC can describe both primary and standby environments, though you must prevent both sites from writing data in conflicting ways unless the application supports it.

## 5. Role of IaC in the Recovery Workflow

IaC rebuilds infrastructure components describable as code. To use IaC in DR, prepare beforehand:

- Repositories and module versions accessible even if the primary system suffers an outage.
- Pinned Terraform/OpenTofu, provider, and dependency versions.
- State backend and state recovery instructions; or import procedures if state cannot be recovered.
- Configuration for the standby region/site, including account, region, networking, and quotas.
- Recovery identities with least-privilege permissions sufficient to execute DR scenarios.
- Secret references, KMS permissions, and credential issuance usable independently of the affected environment.
- Application images and artifacts stored in registries accessible from the standby region.
- DNS, certificates, endpoints, routing, and traffic-switching procedures.

Do not assume simply running `terraform apply` recovers everything. Before running, verify the right backend, state, workspace, account, and region. If state is lost, evaluate restoring state from backups or importing existing resources via a controlled workflow. Never create a fresh state and apply over existing resources, as that can create duplicates or replace live resources unexpectedly.

Illustrative commands in a controlled recovery workflow:

```bash
# Select the right root module and initialize the verified backend
terraform init -input=false

# Validate configuration before planning
terraform validate

# Generate plan for the recovery environment and save for review
terraform plan \
  -var-file="environments/dr/terraform.tfvars" \
  -out="dr-recovery.tfplan"

# Apply only after reviewing backend, account, region, and actions
terraform apply "dr-recovery.tfplan"
```

Commands are illustrative only. Protect saved plans and state as sensitive data, use approved DR identities, and check provider/module versions. In real incidents, follow organizational runbooks and incident command authority.

## 6. Preparing Backups and Identifying Recovery Points

Backups are valuable only when they can be read, decrypted, and restored within the required window. A backup job reporting success does not prove data is recoverable.

A backup policy must specify:

- Frequency of full/incremental backups and transaction log shipping.
- Retention period and number of versions retained.
- Region or account holding copies, and isolation from the primary environment.
- Encryption, KMS keys, and how key access is recovered.
- Immutability or protections against deleting/altering backups.
- Time required to locate, download, decrypt, and restore data.
- How to verify backups are uncorrupted and restored data is consistent.

To hit a 15-minute RPO, taking a snapshot every 24 hours is insufficient without additional mechanisms such as point-in-time recovery or transaction log backups. Conversely, frequent backups do not guarantee RPO if copies lag, are inconsistent, or cannot be accessed.

Record the chosen recovery point during drills: timestamp, database transaction ID/LSN or equivalent, object version, and last verified record. With multiple data stores, define how recovery points align across them to avoid inconsistent states.

## 7. Designing Measurable Drill Scenarios

Every drill should start with a concrete scenario, scope, and success criteria. A solid scenario defines:

- Assumed incident and affected resources.
- Environment, region, account, and data scope.
- Approved RTO/RPO targets.
- Entry criteria, facilitator, and failover decision authority.
- Backup/replica or state version to be used.
- Sequence for recovering infrastructure, data, applications, and traffic.
- How integrity, functionality, and security are verified.
- Exit criteria, rollback, or fallback steps.

Scenarios may include:

1. Accidental deletion of a resource or resource group in a test environment.
2. Loss of state backend access or corrupted state.
3. Loss of an availability zone or region.
4. Deleted database, corrupted data, or restoring to an earlier timestamp.
5. Inaccessible secrets or encryption keys.
6. Revoked deployment credentials or identity provider outage.
7. Primary registry/images unreachable from the standby region.
8. DNS or routing needing to shift traffic to a standby site.

Do not start with a destructive production drill before processes, blast-radius limits, and approvals are in place. Use sandbox environments or sanitized data copies to test most of the recovery flow.

## 8. Tiers of Drills

Drills can escalate progressively in realism:

| Tier | Activity | What is verified |
|---|---|---|
| Tabletop exercise | Roles walk through scenarios and decisions on paper | Runbooks, communications, decision authority, and responsibility gaps |
| Backup validation | Inspect backups, checksums, encryption, and readability | Backups are accessible and uncorrupted |
| Restore test | Restore data into an isolated environment | Restore duration, data point, and consistency |
| Infrastructure rebuild | Rebuild infrastructure with IaC in a test environment | Code, modules, state/backend, and dependencies are reproducible |
| Service recovery drill | Recover infrastructure, data, apps, and run end-to-end tests | Actual RTO/RPO and service behavior |
| Failover/failback exercise | Shift to standby site and return to primary as planned | Traffic switching, data syncing, and ownership |

Tabletops are low-cost yet do not replace restore tests. An end-to-end drill must validate real technical operations while bounding impact through appropriate environments and data.

## 9. Step-by-Step Recovery Drill Workflow

A practical workflow can be divided into phases:

### Phase A: Preparation

1. Select the service and scenario; confirm RTO/RPO with business owners.
2. Pick the drill environment, test data, and resource scope.
3. Verify access to repositories, registries, backends, backups, secret managers, and standby cloud accounts.
4. Check quotas, IP ranges, DNS, certificates, and dependencies outside the primary region.
5. Record baseline state, timestamps, and measurement points.
6. Notify participants, observers, and potentially affected teams.

### Phase B: Activation and Recovery

1. Facilitator declares the drill start and logs timestamp T0.
2. Execute isolation or simulate the incident per scenario.
3. Select data recovery points and verify backups/transaction logs.
4. Restore or verify IaC state; confirm right backend and resource mappings.
5. Build missing infrastructure using pinned IaC versions.
6. Restore databases, objects, queues, and dependent data in a consistent order.
7. Supply identities, secrets, and certificates; start workloads.
8. Shift DNS/routes/traffic if required by the scenario.

### Phase C: Verification

1. Check resource status and IaC outputs.
2. Verify DNS, TLS, network paths, IAM, and secret access.
3. Run integrity checks, smoke tests, and representative business flows.
4. Compare the last recovered data point against RPO.
5. Measure the timestamp when the service meets acceptable operation to calculate RTO.
6. Monitor metrics, logs, alerts, and errors during stabilization.

### Phase D: Closure and Improvement

1. Record results, per-step durations, and operators.
2. Compare actual RTO/RPO against targets.
3. Gather bottlenecks, manual steps, and missing permissions.
4. Return the drill environment to a safe state or clean up temporary resources.
5. Update runbooks, IaC, policies, backup schedules, and contact lists.
6. Create action items with owners and deadlines; re-verify in the next drill.

## 10. Measuring RTO and RPO During Drills

For consistent measurement, standardize timestamps:

| Milestone | Meaning |
|---|---|
| T0 | Incident starts or declared timestamp per chosen definition |
| T1 | Incident detected and confirmed |
| T2 | Decision made to activate DR |
| T3 | Recovery infrastructure ready |
| T4 | Data restored to chosen point and initially verified |
| T5 | Application passes smoke/readiness tests |
| T6 | Service owner confirms acceptable operation and opens traffic |

If RTO is defined as ending at T6, measured RTO is `T6 - T0`. Use the exact same definition across all drills; measuring from detection once and from DR declaration another time renders results incomparable.

RPO is measured as the gap between the last recoverable consistent data timestamp and the incident timestamp or agreed reference mark. For example, if the incident occurred at 10:00 and the last recoverable consistent data point is 09:52, time-based data loss is 8 minutes. Against a 15-minute RPO target, this drill passes RPO.

Do not record merely the latest backup timestamp. Verify the actual data present in the restored copy, since a snapshot may start before its displayed timestamp and finish later, or log replication may lag. For distributed systems, reconcile transactions and consistency across data stores.

## 11. Example Drill: Restoring a Database and Rebuilding an Application

Suppose an order service targets a 2-hour RTO and 15-minute RPO. The scenario assumes the primary region becomes unreachable and the team must recover the application in the standby region.

A sequence could be:

1. Confirm the incident and activate the DR runbook.
2. Select database backups and transaction logs able to recover to the closest point before the incident.
3. Use version-pinned IaC to provision networking, security groups, IAM, database target, compute, and load balancer in the DR region.
4. Restore the database, run integrity checks, and confirm the latest transaction.
5. Provision secrets via the secret manager in the standby region; never copy passwords into logs or tickets.
6. Deploy verified images and application configuration.
7. Test application read/write operations, queues, and dependencies.
8. Route test traffic through the DR endpoint; verify DNS and TLS.
9. Service owner signs off on acceptance criteria before opening planned traffic.
10. Record recovery time and data point; compare against RTO/RPO.

Example results:

| Metric | Target | Drill result | Assessment |
|---|---:|---:|---|
| RTO | 120 minutes | 104 minutes | Pass |
| RPO | 15 minutes | 8 minutes | Pass |
| Integrity check | Zero errors | Zero errors | Pass |
| Smoke test | Core order flow succeeds | Succeeded | Pass |

Results merely illustrate reporting format. In real drills, store evidence for every milestone, including logs, transaction IDs, pipeline runs, resource IDs, and verifiers.

## 12. Recovering Terraform State and Backends

State is a key component of IaC recovery. If the backend is lost, corrupted, or unreachable, the team may not know exactly which resources are managed and how resource addresses map to actual IDs.

Runbooks must specify:

- Backend endpoint, bucket/container, key, workspace, and authentication mechanism.
- Who holds access permissions and how credentials are obtained during an incident.
- How to restore state versions/backups and verify checksums.
- How to confirm KMS/encryption keys remain available.
- How to handle lingering locks or interrupted operations.
- When to use import to rebuild mappings to existing resources.
- How to generate a verification plan post-recovery before permitting apply.

Never hand-edit state JSON as a quick fix. Actions like `terraform state push`, `state rm`, `import`, or editing mappings can break links or cause duplicate resource management. Execute them only per tested runbooks with backups and approvers.

State backups can contain secrets. Encrypt them, restrict read access, audit access, and maintain secret rotation procedures if a backup is exposed. State backups also do not substitute for application data backups.

## 13. Controlling Failover and Failback

Failover shifts a service to a standby region/site. Failback returns the service to the primary environment once recovered. Failback is often harder because data may have changed at the standby site.

Before failover, determine:

- Which site acts as the primary data writer after switching.
- How to prevent both sites from writing simultaneously and causing split-brain or conflicts.
- How to switch traffic and verify DNS caches/TTLs.
- How to sync new transactions occurring during the drill or incident.
- Acceptance criteria to declare the standby site active.

Before failback:

1. Confirm the primary environment is safe and has sufficient capacity.
2. Sync new data from the currently serving site back to primary.
3. Confirm replication lag and consistency meet requirements.
4. Choose a traffic cutover window and prepare a fallback plan.
5. Transfer write authority in a clear sequence, avoiding two concurrent primaries.
6. Run smoke tests, inspect metrics, and confirm with the service owner.
7. Maintain heightened monitoring after switching.

Never treat failback as a simple DNS flip. If data was written while running on the standby site, handle data synchronization and write authority before returning.

## 14. Common Mistakes in Recovery Drills

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only backup job success | Unknown whether backups actually restore | Run periodic restore tests |
| Measuring RTO from restore start time | Ignores detection and decision time | Standardize T0 and service recovery end mark |
| Measuring RPO by backup timestamp without checking data | Misjudges actual data loss | Inspect real transactions/records post-restore |
| Building infrastructure without restoring data | Servers exist without a usable service | Drill end-to-end across state, data, and application |
| Reusing production credentials in drills | Raises blast-radius risk | Use scoped DR identities and test data |
| Skipping KMS/secret access checks | Backups exist yet cannot decrypt or boot | Test key permissions and secret managers |
| Skipping DNS, TLS, and traffic routing tests | Internal service runs yet users cannot connect | Verify real access paths |
| Skipping failback drills | Primary recovers yet data cannot return safely | Test both outbound and return paths |
| Failing to track action items | Same gaps repeat in future drills | Assign owners, deadlines, and verify completion |

## 15. Pre- and Post-Drill Checklists

**Before the drill**

- [ ] RTO/RPO approved by service and data owners.
- [ ] Scenario, scope, facilitator, and stop conditions defined.
- [ ] Backups, transaction logs, state backups, and IaC artifacts accessible.
- [ ] Repositories, modules, providers, images, and dependencies version-pinned.
- [ ] Identities, secret managers, KMS, and DR permissions verified.
- [ ] Quotas, networking, DNS, certificates, and standby region ready.
- [ ] Drill environment isolated with a cleanup plan.
- [ ] Timing milestones and data reference points defined.

**After the drill**

- [ ] Measured RTO from start mark to acceptable service level.
- [ ] Measured RPO using actual recovered data.
- [ ] Integrity checks, smoke tests, and security checks passed.
- [ ] State/backend and infrastructure recovered in the right environment.
- [ ] Failover/failback caused no split-brain or data loss beyond target.
- [ ] Evidence, logs, timings, and verifiers recorded.
- [ ] Gaps against RTO/RPO have root causes and remediation actions.
- [ ] Runbooks, IaC, backup policies, and access permissions updated as needed.
- [ ] Drill environment cleaned up or returned to a safe state.

Recovery drills turn RTO and RPO from numbers on paper into verified capabilities. When IaC, state, data backups, secrets, identities, and traffic-switching workflows are exercised together, teams learn how far their system can recover, how long it takes, and which steps need improvement to meet committed targets.
