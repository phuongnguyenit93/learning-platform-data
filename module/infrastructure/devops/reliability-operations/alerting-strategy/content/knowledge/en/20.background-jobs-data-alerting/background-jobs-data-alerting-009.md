# Alerting on Backup Failures and Failed Restore Tests

A backup only has value if the organization can restore the required data within the allowed time. A job reporting success does not prove the backup is complete, uncorrupted, has enough logs to recover to the desired point in time, or that applications can actually use the restored data. Likewise, a failed restore test can be a critical signal even when recent backup jobs have all been green.

In **DEVOPS_ALERTING_STRATEGY**, backup and restore alerting must reflect service recoverability, protected data scope, RPO/RTO, and the impact if a real recovery is needed. This lesson covers monitoring backup outcomes and freshness, data integrity and consistency, retention/immutability, restore testing, designing actionable alerts, and building runbooks when backups or restore tests fail.

## 1. Distinguishing successful backups from recoverability

A backup pipeline involves multiple steps: selecting data, taking snapshots or dumps, writing data to storage, confirming completion, verifying integrity, maintaining backup chains, and preserving metadata required for recovery. A single step reporting success does not validate reliability across the whole workflow.

Distinguish at least four states:

| State | What has been proven | What has not been proven |
|---|---|---|
| Job completed | The backup tool exited with a reported success status | Whether data is complete and readable |
| Backup artifact verified | Artifact exists, size is reasonable, and checksum/manifest is valid | Whether it can be decrypted and restored into a target environment |
| Restore test passed | The restore procedure ran in a test environment | Whether the application and data fully meet business requirements if application checks are missing |
| Recovery validated | Data, application, and recovery criteria passed verification | Future incident recoverability still requires ongoing periodic testing |

A backup job can exit cleanly while backing up only partial data due to misconfigured include/exclude rules. An artifact may exist yet lack the encryption key, catalog, or transaction logs needed. A restore may finish while leaving missing records, broken relationships, or inconsistencies between databases and object storage.

Alerting must therefore observe both backup creation and recovery evidence. Never treat a green job icon as sole proof of recoverability.

## 2. Defining RPO and RTO per service

RPO and RTO anchor whether backups meet recovery needs.

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as the time between an incident and the most recent recoverable data point.
- **RTO (Recovery Time Objective):** target time to restore a service to an operational state after an incident.

For example, a service with a 15-minute RPO needs a recent enough recovery point so maximum data loss stays within roughly 15 minutes. If the latest successful backup or log shipping happened 45 minutes ago, the RPO policy is breached or at risk.

A service with a 2-hour RTO must demonstrate that restore procedures, infrastructure provisioning, decryption, log replay, and application checks finish inside that window. A backup completing in 10 minutes does not prove a 2-hour RTO if actual restore takes 5 hours.

| Attribute | Operational question | Required evidence |
|---|---|---|
| RPO | How much data can we afford to lose at most? | Timestamp of the latest recovery point, backup/log chain |
| RTO | How long until the service is back online? | Restore time, validation, and return to serving |
| Retention | How long must recovery points be kept? | Policies and artifact lifecycle status |
| Coverage | Which datasets, databases, volumes, or accounts must be protected? | Inventory and backup scope reconciliation |
| Restore confidence | Is there recent proof the procedure works? | Restore drills, checksums, and application validation |

Define RPO/RTO per service or data tier. Never apply one backup-age threshold across every workload. Payment services, transactional stores, and analytics datasets have vastly different recovery requirements.

## 3. Monitoring schedules and backup freshness

One of the most actionable signals is the timestamp of the latest successful backup. Jobs can fail, miss schedules, hang, be skipped, or finish too late relative to RPO.

Attributes to monitor:

- Scheduled start time vs. actual start time.
- Completion time and final status.
- Timestamp of the latest successful backup per dataset/policy.
- Retry counts and failure reasons.
- Job duration compared to baseline.
- Bytes read, bytes written, and artifact size.
- Covered datasets, databases, volumes, or tenants.
- Associated backup chain or recovery point.

Backup age equals current time minus the latest successful backup timestamp. As age approaches RPO, alert severity should escalate per policy; once past RPO, notify at a level aligned with criticality.

Example standardized metrics emitted by a backup pipeline:

~~~text
backup_last_success_timestamp_seconds{service="orders",policy="daily-db"}
backup_job_success{service="orders",policy="daily-db"}
backup_job_duration_seconds{service="orders",policy="daily-db"}
backup_artifact_bytes{service="orders",policy="daily-db"}
~~~

These are illustrative metric names, not defaults across all backup tools. Standardize metrics from real systems and confirm semantics, timestamps, labels, and units.

Example alert for overly stale backups:

~~~promql
time() - backup_last_success_timestamp_seconds{
  service="orders",
  policy="daily-db"
} > 900
~~~

900 seconds is only an example for a tight-RPO policy. Real thresholds must factor in schedules, completion duration, replication/log shipping, and buffer time before breaching RPO. Never wait until RPO is already breached before alerting if the team needs lead time to remediate.

Maintain a separate alert when timestamp metrics fail to appear. A disappearing series does not mean a backup just succeeded or that age equals zero.

~~~promql
absent(
  backup_last_success_timestamp_seconds{
    service="orders",
    policy="daily-db"
  }
)
~~~

Separate missing-telemetry alerts from job-failure alerts. If monitoring stops emitting metrics, the team still needs to know backup state cannot be confirmed.

## 4. Alerting on backup job failures and retries

Backups can fail due to expired credentials, quotas, full storage, network timeouts, database locks, snapshot errors, permission changes, or software bugs. A single retry may recover automatically without paging, yet prolonged retry chains or jobs failing to beat RPO pose risk.

Distinguish among:

| Situation | Suggested action |
|---|---|
| One attempt fails, automatic retry succeeds, and backup finishes on time | Log event or file a tracking ticket if recurring |
| Job fails after all retries | Priority ticket or page based on criticality and RPO |
| Job has not started past allowed schedule window | Missed-schedule alert |
| Job still running yet duration spikes sharply | Investigation ticket; page if RPO breach threatens |
| Job reports success yet artifact does not appear | Integrity/verification alert |
| Backup chain broken or log segments missing | High-severity alert since recovery points may be unusable |

Example rule for job failure:

~~~yaml
groups:
  - name: backup-alerts
    rules:
      - alert: BackupJobFailed
        expr: backup_job_success{environment="production"} == 0
        for: 5m
        labels:
          severity: ticket
          team: data-platform
        annotations:
          summary: "Production backup job failed"
          description: "Check attempts, retries, storage, and backup policy logs."
          runbook_url: "https://runbooks.example/backup/job-failure"
~~~

`backup_job_success` is an illustrative standardized metric. If the system emits metrics only when a job exits, build stale/missing detection to distinguish unscheduled, running, and lost-exporter states. Never use `0` for every state if causes cannot be told apart.

For critical short-RPO backups, job failure past retries or imminent RPO breach may require paging. For deferrable secondary backups, an owned ticket with a clear SLA is more appropriate.

## 5. Verifying protected data scope

A successful backup can still fall short if it omits datasets, schemas, volumes, accounts, or data regions. Reconcile required data inventories against backup manifests.

Questions to verify:

- Are all critical databases, schemas, buckets, volumes, and file stores covered by policies?
- Are newly created datasets automatically added to backup inventories?
- Were any resources excluded unintentionally?
- Do backups include configs, metadata, permissions, and encryption key references needed to restore?
- Are dependencies required to boot applications backed up or reproducible?
- Is data spanning multiple systems captured at a consistent point?

Maintain a coverage catalog reconciled periodically. Alert when required resources lack backups within their scheduled window or when inventories and manifests diverge.

Avoid putting short-lived resource IDs in alert labels if they drive high cardinality. Aggregate by service, policy, environment, and data type; place specific missing resource details in annotations, dashboards, or inventory reports.

## 6. Verifying integrity with checksums and manifests

An artifact can exist yet be corrupted during creation, transfer, or storage. Checksums and manifests detect byte-level and metadata mismatches.

A verification workflow can include:

1. Compute checksum once artifact writes finish.
2. Store checksum alongside a protected manifest or metadata.
3. Read the artifact back from storage and compute an independent checksum.
4. Compare against the recorded value.
5. Verify size, part count, format, and upload status.
6. Confirm the manifest references all components needed for restore.
7. Periodically test decryption and data reading in a test environment.

Matching checksums prove bytes read back match the bytes originally checksummed; they do not prove logical data validity or that every table/collection was included. Combine them with database- and application-level checks.

For segmented or incremental backups, manifests must specify dependencies and apply order. A readable full backup cannot recover to the target point if needed incrementals or transaction logs are missing.

Signals that can be standardized:

~~~text
backup_verification_success{service="orders",policy="daily-db"}
backup_checksum_mismatch_total{service="orders",policy="daily-db"}
backup_manifest_complete{service="orders",policy="daily-db"}
backup_artifact_bytes{service="orders",policy="daily-db"}
~~~

Checksum mismatches or incomplete manifests warrant high severity because the backup may be untrustworthy. Avoid exposing full checksums, sensitive filenames, or paths containing secrets in notifications; link to access-controlled storage systems instead.

## 7. Ensuring data consistency

A backup can capture pieces of data written at different instants. If applications write during backup, related tables or files may not reflect a single logical state.

Consistency techniques depend on workload:

- Database snapshots or native backup mechanisms supporting consistency.
- Application quiescing/freezing for the required window where appropriate.
- Transaction logs or write-ahead logs for point-in-time recovery.
- Coordinated multi-volume snapshots when data spans multiple volumes.
- Backing up required metadata/configurations alongside data.
- Application-level consistency checks after restore.

Distinguish crash-consistent from application-consistent. Crash-consistent roughly matches state after an abrupt power loss; databases may require log recovery at startup. Application-consistent involves coordination so data reflects a coherent point the application can use directly.

In distributed systems, snapshotting components individually can produce out-of-sync states. Runbooks must define restore order, log replay, service synchronization, and post-restore data relationship checks.

## 8. Monitoring backup chains and point-in-time recovery

Many systems pair full backups with incrementals/differentials or transaction logs to recover to an exact point in time. Recoverability depends on the entire chain, not solely the newest backup file.

Verify:

- Baseline full backups still exist and are readable.
- Required incrementals/differentials are not missing or expired before dependent recovery points.
- Transaction logs/WALs are collected continuously and in order.
- Log sequences or checkpoints contain no gaps.
- Catalogs map backup parts and recovery timestamps accurately.
- Required encryption keys and metadata remain accessible.
- Retention never deletes parts still required by an active recovery point.

For example, a clean full backup from yesterday cannot recover to 10 minutes ago if continuous transaction logs are required yet log shipping halted 2 hours ago.

Emit metrics for latest log segment timestamp, replication lag, chain gaps, and catalog status. Whenever recovery to the committed RPO is impossible, alerts must reflect the real usable recovery point rather than only the full backup timestamp.

## 9. Retention, immutability, and backup protection

Backups can be accidentally deleted, overwritten, or tampered with via ransomware or compromised credentials. Retention and immutability protect required recovery points.

Attributes to monitor:

- Retention policies applied properly per data class.
- Artifacts not deleted prior to required retention age.
- Object locks or immutable retention actively enforced.
- Delete/overwrite permissions restricted by role.
- Copies stored in independent accounts, regions, or failure domains where required.
- Encryption at rest and in transit enabled per policy.
- Key management reachable during disaster recovery scenarios.
- Replication to secondary backup vaults completing on time.

Do not check only that a bucket enables versioning or object lock; verify policies apply to the right artifacts and retention durations. Encrypted backups with lost keys cannot be restored. Disaster recovery procedures must verify both access permissions and key recovery.

Abnormal changes such as bulk deletions, shortened retention, disabled immutability, or altered permissions require dedicated audit alerts. If backup tampering is suspected, escalate through security/incident procedures and preserve evidence.

## 10. Restore testing as mandatory proof

A restore test (recovery drill) confirms the organization can retrieve artifacts, decrypt, reconstruct data, and bring applications to a usable state. This is the difference between "backed up" and "proven recoverable."

A restore drill should exercise the full workflow or a representative slice:

1. Select a recovery point and target RPO.
2. Retrieve artifacts, manifests, and dependent logs.
3. Verify access permissions and decryption.
4. Restore into an isolated environment or test resources.
5. Run database recovery/log replay per procedure.
6. Check checksums, table/record counts, or relevant data invariants.
7. Start the application and run smoke/functional tests.
8. Measure elapsed time from restore start until recovery criteria pass.
9. Record errors, per-step timings, and evidence.
10. Clean up test resources per procedure once results are verified.

Schedule restore tests periodically across critical data classes. Never test one tiny database and assume every system will recover. For multi-dependency systems, rehearse restore ordering and synchronized startup.

## 11. Protecting production during restore tests

Restore drills must be designed never to overwrite production data, notify real users, or trigger unintended side effects.

Principles:

- Restore into isolated accounts, projects, namespaces, or networks.
- Use least-privilege credentials; never reuse production write permissions unnecessarily.
- Block outbound traffic to real payment gateways, email providers, webhooks, and partners.
- Disable schedulers/workers that might run jobs over test data.
- Point endpoints and DNS to test addresses.
- Mask data when personal or secret data is present.
- Enforce quotas and TTLs on test resources.
- Use controlled cleanup and capture evidence before deleting.
- Never run destructive tests against the sole backup or live production instances.

If real production failover or recovery must be tested, treat it as a separate drill with explicit plans, approvers, scope, and rollback. Routine restore tests should keep impact strictly inside isolated environments.

## 12. Evaluating restore test outcomes

Never record only a single pass/fail field. Track individual stages and pass criteria to pinpoint where a test fails.

| Stage | Verification | Example failures |
|---|---|---|
| Artifact discovery | Locate recovery point and manifest | Missing catalog or invalid metadata |
| Download/read | Read complete artifacts | Missing object, permission denied, checksum mismatch |
| Decryption | Keys available and decryption works | Expired key, missing KMS permissions |
| Restore engine | Database/filesystem restore finishes | Incompatible format, broken chain |
| Consistency | Data satisfies invariants | Missing tables, bad records, or log gaps |
| Application startup | App boots and connects to dependencies | Config, secret, or schema mismatch |
| Functional validation | Sample business flows succeed | Smoke test failure |
| Recovery timing | Total elapsed time within RTO | Restore too slow or insufficient capacity |

Mark a restore test `PASS` only when all mandatory policy criteria succeed. If artifact restore succeeds yet application smoke tests fail, overall status must remain `FAIL` or `PARTIAL` per standardized states; never report success merely because the restore command exited 0.

Record start/end timestamps, recovery point, tool version, data type, test environment, pass/fail breakdown by stage, and evidence links. Never put secrets, credentials, or sensitive data into metric labels.

## 13. Alerting on failed or overdue restore tests

A failed restore test means the organization lacks recent proof that backups recover as required. Response level depends on criticality, time since the last passing test, and RPO/RTO.

Example standardized metrics:

~~~text
restore_test_success{service="orders",policy="daily-db"}
restore_test_last_success_timestamp_seconds{service="orders",policy="daily-db"}
restore_test_duration_seconds{service="orders",policy="daily-db"}
restore_test_rto_seconds{service="orders",policy="daily-db"}
restore_test_recovery_point_age_seconds{service="orders",policy="daily-db"}
~~~

Example alert when a restore test fails:

~~~yaml
groups:
  - name: restore-validation-alerts
    rules:
      - alert: RestoreTestFailed
        expr: restore_test_success{environment="production"} == 0
        for: 1m
        labels:
          severity: ticket
          team: data-platform
        annotations:
          summary: "Backup restore validation failed"
          description: "Check failing stage, recovery point, and restore evidence."
          runbook_url: "https://runbooks.example/backup/restore-test"
~~~

Example alert when the latest passing restore test is overdue:

~~~promql
time() - restore_test_last_success_timestamp_seconds{
  service="orders",
  policy="daily-db"
} > 604800
~~~

604,800 seconds equals 7 days and is an example only. Test cadence must align with policy and criticality. Add an alert when the metric is missing, because an absent timestamp does not mean a test recently passed.

A single test failure may create a ticket if verified backups and remediation time remain. When a critical service loses trustworthy recovery points, RPO/RTO is threatened, or tests fail repeatedly, escalate severity per incident policy.

## 14. Alerting on RPO/RTO breach risk

Alerts should warn before targets break wherever possible. Recovery point freshness, backup lag, and projected restore time forecast risk.

Cases to monitor:

- Backup age nearing RPO.
- Rising transaction log/WAL shipping lag.
- Gaps in recovery chains.
- Restore duration nearing or breaching RTO.
- Consecutive restore test failures.
- Backup storage lacking capacity for the next job.
- Slow or failing replication to secondary backup copies.
- Keys/credentials nearing expiration before the next backup/restore cycle.

Alerts can be tiered:

| State | Meaning | Action |
|---|---|---|
| Healthy | Recovery point fresher than warning threshold and restore test valid | Monitor |
| At risk | Backup age or restore lag nearing RPO | Priority ticket, investigate before deadline |
| RPO breached | Recovery point older than allowed RPO | Page/incident per criticality |
| Restore validation overdue | No passing test within policy cadence | Ticket; escalate if critical service |
| RTO exceeded in drill | Restore test took longer than target | Incident/problem follow-up, capacity or process fix |

Never infer RPO solely from a full backup timestamp when transaction logs or replication are involved. Use the actual applicable recovery point. Likewise, measure RTO until both application and data meet recovery criteria, not merely until the restore process exits.

## 15. Managing retries, backlogs, and backup windows

Retries can smooth over transient errors yet also mask a degrading system. If nightly jobs need multiple retries and barely finish within RPO, file an investigation ticket rather than treating everything as normal.

Monitor:

- Attempt counts and retry counts.
- Job queue depth and wait time.
- Backup duration by dataset.
- Storage throughput and throttling.
- Concurrent job counts.
- Locks/contention on data sources.
- Fraction of jobs finishing before deadline.
- Jobs skipped due to schedule or dependencies.

Never allow infinite retries. Cap retries, use backoff, and alert when total retry time threatens the backup window. An overlong job can queue subsequent jobs, breaching RPO across multiple datasets.

When a backup window slips, alerts should report affected policies and datasets, projected completion time, and remaining RPO margin. That gives responders what they need to prioritize instead of a bare "backup failed" message.

## 16. Backup job failure runbook

When a backup failure alert fires:

1. Identify service, policy, dataset, environment, and job start time.
2. Check final status, attempt/retry count, and error code.
3. Confirm the latest valid backup and compare recovery point age against RPO.
4. Inspect the data source: database availability, locks, snapshots, permissions, and workload.
5. Inspect the destination: quotas, capacity, network, object storage responses, and throttling.
6. Check credentials, encryption keys, certificates, and required permissions.
7. Determine whether the backup chain broke or log segments are missing.
8. Retry or rerun per runbook within approved limits.
9. Verify artifacts, manifests, and checksums once the job finishes.
10. Update recovery point and confirm RPO returns within limits.
11. If recovery before deadline is impossible, open an incident/escalation per criticality.
12. Record root cause and create follow-ups if errors recur.

Never delete old artifacts or shorten retention to free space before mapping recovery-chain dependencies. Doing so can destroy remaining recovery points.

## 17. Failed restore test runbook

When a restore drill fails:

1. Identify recovery point, backup policy, and the first failing stage.
2. Confirm artifacts exist, are readable, and pass checksum/manifest checks.
3. Check access permissions, encryption keys, and key recovery paths.
4. Verify full/incremental/log chains and replay ordering.
5. Confirm database versions, engines, plugins, and restore tools match.
6. Check test environment capacity, network throughput, quotas, and resources.
7. Inspect restore logs and separate data failures from test-environment errors.
8. Verify consistency, schemas, record counts, or invariants per policy.
9. Run application smoke tests and post-restore dependency checks.
10. Measure per-stage timings and compare against RTO.
11. Fix inside the isolated environment and rerun the test per procedure.
12. Save evidence, update policy status, and notify owners.

If a test fails due to test-environment misconfiguration, still record that the drill did not prove recoverability. Never manually flip an outcome to `PASS` merely because you suspect the test environment caused it.

## 18. Designing dashboards and notifications for backup/recovery

Dashboards should let on-call engineers answer fast: which data is unprotected, where the latest recovery point sits, whether backup chains are intact, and what the latest restore test proved.

Useful panels:

- Backup status by service, policy, and dataset.
- Latest successful backup timestamp and backup age.
- Job duration, retry counts, and missed schedules.
- Artifact sizes, checksum verification, and manifest completeness.
- Storage capacity, quotas, replication lag, and immutable retention.
- Transaction log/WAL age and chain continuity.
- Latest successful restore test, test age, and test duration.
- RPO/RTO targets vs. observed values.
- Stage-by-stage restore validation results.
- Change timeline for retention, credentials, encryption keys, and backup configuration.

Notifications should include service, policy, dataset group, environment, severity, last known good recovery point, remaining RPO, failing stage, and runbook link. Never expose secrets, sensitive key IDs, or data contents in alerts.

When one service owns hundreds of datasets, group by service and policy while summarizing counts and prominent failing datasets. Keep granular details in dashboards to avoid separate pages per file or object.

## 19. Testing backup and restore alerts

Testing must confirm failure detection, routing paths, and recovery behavior.

| Scenario | Expected outcome | What to verify |
|---|---|---|
| Backup job fails after all retries | Failure alert reaches owner | Job status, retry count, and receiver |
| Job misses schedule | Missed-schedule or backup-age alert | Scheduler and last success timestamp |
| Backup succeeds yet artifact missing | Verification alert | Manifest, object count, and artifact presence |
| Checksum mismatch | High-severity integrity alert | Re-read artifact and independent checksum |
| Transaction log/WAL shipping interrupted | Recovery chain/lag alert | Actual usable recovery point and RPO |
| Backup age nears RPO | At-risk warning before deadline | Thresholds and escalation |
| Backup age exceeds RPO | Page/incident per criticality | Owner, severity, and recovery point |
| Restore test fails at decryption | Restore validation failure | Key access and KMS permissions |
| Restore engine succeeds yet smoke test fails | Overall test fails | Application-level validation |
| Restore test exceeds RTO | RTO breach alert | Per-stage durations and bottleneck |
| Restore test overdue | Overdue-test alert | Timestamp of last PASS test |
| Backup metrics disappear | Missing-telemetry alert | Never treats no data as success |
| Retention/immutability altered outside policy | Security/backup-protection alert | Audit logs and policy drift |
| Restore test in isolated environment | Zero writes or side effects to production | Network, credential, and scheduler isolation |
| Retry succeeds within window | Final job PASS, retries logged | No repeat pages if RPO remains safe |

Run tests in staging or isolated recovery environments. Simulate job failures, missing artifacts, checksum mismatches, and restore smoke-test failures using fixtures/test data. Never deliberately delete production backups or break real recovery chains to test alerts.

## 20. Pre-production backup/recovery alerting checklist

- [ ] Every critical service/dataset has a backup policy, owner, and RPO/RTO.
- [ ] Metrics exist for job status, last success, duration, retries, and missed schedules.
- [ ] Alerts fire when backup age approaches or breaches RPO.
- [ ] Inventories reconcile against manifests to detect omitted data.
- [ ] Artifacts pass checksum/manifest verification and read-back checks.
- [ ] Full/incremental/log chains and point-in-time recovery are monitored.
- [ ] Database- and application-level consistency checks exist.
- [ ] Retention, immutability, encryption, and key recovery are monitored.
- [ ] Restore drills run periodically in isolated environments.
- [ ] `PASS` is recorded only when artifacts, data validation, and application checks all pass.
- [ ] Restore durations are measured and compared against RTO.
- [ ] Alerts cover restore failures, overdue tests, and missing telemetry.
- [ ] Pages/tickets are tiered by criticality and RPO/RTO breach risk.
- [ ] Backup-failure and restore-failure runbooks include owners, verification steps, and escalation.
- [ ] Rehearsed failures, checksum mismatches, chain gaps, restore failures, and RTO breaches.

A trustworthy backup policy must prove that the right scope of data is protected, recovery points stay fresh, artifacts remain intact, and restore procedures have been tested. When alerting builds on RPO/RTO alongside real recovery proof, operations teams catch risks before data loss occurs and fix unusable backups early.
