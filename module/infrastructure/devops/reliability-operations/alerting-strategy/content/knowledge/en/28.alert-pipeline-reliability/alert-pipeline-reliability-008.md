# Preserving Alerting Configurations and Testing Disaster Recovery

An alerting system is only reliable if it can recover from misconfigurations, data loss, platform outages, or failures within the monitoring stack itself. A Prometheus cluster may keep scraping metrics while losing its alert rules; Alertmanager may stay up without receivers, routes, or templates; Grafana Cloud may retain dashboards while contact points and notification policies were altered; on-call schedules may live on another platform disconnected from current service owners. Merely backing up a single config file or checking that a backup job ran does not prove recoverability.

In DEVOPS_ALERTING_STRATEGY, alerting configuration is a critical operational asset encompassing rules, routing, grouping, inhibition, contact points, templates, dashboards, datasources, on-call schedules, escalation policies, and the secrets required to deliver notifications. This lesson guides how to inventory, version, back up, protect, and restore those components while designing restore tests confirming the system detects, routes, and delivers alerts accurately after recovery.

The goal goes beyond restarting monitoring services. After restoring, operations teams must verify critical alerts evaluate properly, notifications hit the right receivers, responders can acknowledge pages, escalations fire, runbooks remain accessible, and no duplicate pages or dropped alerts occur.

## Learning Outcomes

After this lesson, you will be able to:

- Inventory declarative configurations, runtime state, and required data across alerting systems.
- Establish authoritative sources of truth and version configurations by environment.
- Design backup schedules, retention, encryption, access controls, and integrity verification.
- Protect secrets, tokens, webhook URLs, and credentials with a secret manager.
- Distinguish configuration recovery from historical metric, log, and trace recovery.
- Define RPO, RTO, and dependency-ordered restore sequences.
- Restore Prometheus rules, Alertmanager, Grafana, and on-call integrations systematically.
- Validate configurations pre-deploy and verify end-to-end post-restore.
- Rehearse configuration loss, corrupted storage, lost secrets, broken receivers, and configuration drift.
- Document findings, limits, and follow-up actions after every restore drill.

## 1. Why Preserving Alerting Configuration Matters

### Configuration Governs Detection and Response

A monitoring system can collect complete metrics yet still fail to protect services if:

- Alert rules are deleted or reverted to stale versions.
- Recording rules go un-restored, starving SLO expressions of data.
- Alertmanager loses routes or dumps every alert into the default receiver.
- Inhibition or grouping changes hide critical pages or trigger duplicate bursts.
- Contact points, webhook tokens, or credentials expire.
- Grafana notification policies stop matching alert labels.
- On-call schedules, escalation policies, or team memberships drift out of sync.
- Runbook and dashboard links inside notifications break.
- Broken templates strip essential details from notifications.

These failures can linger silently. Healthy status checks from Prometheus or Grafana do not prove the alert pipeline functions completely.

### Recovery Must Span the Entire Path

Alert paths typically include:

~~~text
Metric / event source
    -> Collector / scrape / ingestion
    -> Recording rules and alert evaluator
    -> Alertmanager / notification policy
    -> Contact point / integration
    -> On-call schedule / incident platform
    -> Responder acknowledgement and escalation
~~~

Each hop carries distinct configurations, state, and dependencies. Backing up only Prometheus rule files will not restore webhook credentials or on-call schedules. Backing up only Grafana dashboards will not restore evaluators or receivers.

### Distinguishing Three Recovery Objectives

| Objective | Question | Examples |
|---|---|---|
| Restore detection | Do rules and required input data operate again? | Prometheus scrape targets, recording rules, alert rules |
| Restore notification | Are alerts grouped, routed, and sent to the right receivers? | Alertmanager config, Grafana contact points, webhook integrations |
| Restore response | Can responders receive, acknowledge, and escalate pages? | On-call schedules, escalation policies, team ownership, runbooks |

A restore is only complete when every applicable objective is verified according to service criticality.

## 2. Inventorying What Must Be Preserved

Before choosing backup tools, inventory each component. Do not assume any single platform exports all configurations and state.

### Prometheus and Rule Evaluation

Assets to preserve:

- Prometheus configuration: scrape jobs, service discovery, relabeling, external labels, and remote write/read settings.
- Alerting rules and recording rules.
- Included rule file fragments from additional directories.
- Alertmanager endpoint settings.
- Critical runtime flags, binary/container image versions, and deployment manifests.
- Storage, retention, and persistent volume settings if historical metrics require recovery.
- Rule deployment, validation, and rollback workflows.

Rule files suit Git management well. TSDB data is a separate asset class requiring consistent snapshots or volume backups if historical telemetry recovery is required. Never confuse rule restoration with full TSDB restoration.

### Alertmanager

Assets to preserve:

- Route tree and default receiver.
- Child routes, matchers, and `continue` behavior.
- Grouping labels, `group_wait`, `group_interval`, and `repeat_interval`.
- Inhibition rules.
- Mute time intervals and active time intervals.
- Templates and template files.
- Cluster/peer settings, endpoints, and deployment topology.
- Persistent storage if silences and notification state must survive.
- Alertmanager version and deployment mechanics.

Alertmanager configuration and runtime state are distinct. Configuration files belong in version control; silence state or notification logs may reside in separate storage. Specify which runtime states require recovery, and never copy live mutable runtime data inconsistently.

### Grafana and Grafana Cloud

Depending on deployment model, inventory:

- Dashboards, folders, and folder/dashboard permissions.
- Datasources, query settings, and connection parameters.
- Grafana-managed alert rules and rule groups.
- Notification policies, contact points, and notification templates.
- Mute timings and policy-specific settings.
- Teams, folders, service accounts, and role mappings.
- Provisioning files or API-managed resources.
- Plugin lists and versions required by dashboards.
- Grafana server database or persistent storage for self-hosted state.
- Stack, organization, tenant, and account-level settings where exportable.

With Grafana Cloud, configurations may span UI edits, provisioning, APIs, or managed services. Verify export/import capabilities for your exact stack version and permissions. Never assume a dashboard export captures alert rules, contact points, policies, and org settings.

### On-Call and Incident Integrations

Inventory components outside metrics tooling:

- On-call schedules and rotation rules.
- Escalation policies and response targets.
- Team memberships, backup responders, and timezones.
- Incident services, routing rules, and deduplication keys.
- Webhook integrations, API clients, and service accounts.
- Contact methods across voice, push, chat, and email.
- Runbook, dashboard, and incident links.
- Post-recovery handoff and ownership processes.

On-call schedules and escalation policies often live in separate SaaS platforms. Assign owners and export/rebuild methods so they are never omitted simply because they reside outside the main repository.

### Secrets and Credentials

Secrets may include:

- API tokens and service account keys.
- Webhook URLs containing embedded tokens.
- SMTP credentials.
- OAuth client secrets.
- Cloud integration credentials.
- Pager/on-call integration keys.
- TLS private keys and certificates where applicable.

Never store plaintext secrets in Git, dashboard exports, or unencrypted backups. Configuration backups should store references pointing to a secret manager or secret identifier. Back up secret material separately under encryption and strict access control.

## 3. Distinguishing Declarative Configuration from Runtime State

### Declarative Configuration

Declarative configuration defines the desired system state:

- Rule definitions.
- Routes and receivers.
- Templates.
- Datasources and dashboard definitions.
- Notification policies.
- Deployment manifests and service configs.
- Code-managed role/permission mappings.

This tier fits version control and review via pull requests or formal change management.

### Runtime State

Runtime state reflects live operational activity:

- Active silences and expirations.
- Alert instances and firing/resolved status.
- Notification logs or delivery queues.
- Prometheus TSDB data.
- Self-hosted Grafana database state.
- Incident records, acknowledgements, and execution history.
- Active on-call handoffs.

Some runtime state warrants preservation; other state is better recomputed from configuration and live signals. For instance, firing alert instances naturally re-evaluate from metrics once the evaluator runs. Avoid restoring stale alert states that obscure current reality.

### Decision Matrix

| Component | Common Preservation Method | During Restore |
|---|---|---|
| Prometheus rules | Git/version control, release artifacts | Deploy and validate rules |
| Prometheus config | Git or encrypted config backups | Restore scrapes, labels, endpoints |
| TSDB | Snapshots/volume backups if history required | Restore per storage and version instructions |
| Alertmanager config | Git/version control | Validate then reload/deploy |
| Alertmanager silences | Persistent state backups if needed | Restore cautiously; inspect expiries |
| Grafana dashboards | Provisioning/Git/API exports | Import or provision |
| Grafana alert rules/policies | Provisioning/API exports or supported backups | Restore and test evaluator/routing |
| Contact point credentials | Secret manager | Re-link or rotate secrets |
| On-call schedules | Exports/APIs or versioned config docs | Restore owners, timezones, and escalations |
| Incident history | Incident platform retention/exports | Restore or retain per SaaS policy |

## 4. Choosing Sources of Truth and Versioning

### One Authoritative Source per Config Type

If a route gets edited in both Git and a UI without precedence rules, the next deploy overwrites manual fixes or causes drift. Establish clear sources of truth:

- Git repositories for Prometheus rules, Alertmanager configs, and provisioning files.
- Terraform or IaC tools for provider-supported resources.
- Versioned API exports for SaaS configs that cannot be fully file-driven.
- Secret managers for secret material.
- Incident/on-call platforms as authoritative for schedules and escalations if managed there natively.

Not everything must sit in a single tool, yet each asset class needs one canonical home and one accountable owner.

### Separating Environments and Parameters

Organize configurations by environment to avoid restoring staging over production or paging live schedules during tests.

Example repository layout:

~~~text
observability-config/
  prometheus/
    base/
      prometheus.yml
      rules/
    production/
      values.yml
    staging/
      values.yml
  alertmanager/
    base/
      alertmanager.yml
      templates/
    production/
    staging/
  grafana/
    dashboards/
    alert-rules/
    notification-policies/
    datasources/
  oncall/
    schedules/
    escalation-policies/
  manifests/
    backup-manifest.yml
~~~

This layout is illustrative, not mandatory. Folder names, pipelines, and tools should fit your actual repository.

### Every Config Release Needs an Audit Trail

Record:

- Commit or version ID.
- Deployment timestamp.
- Reviewer and approver.
- Target environment and stack/cluster.
- Rule, route, receiver, or permission changes.
- Validation results.
- Smoke test results.
- Rollback procedure.

For SaaS configs, store versioned exports with checksums whenever possible, noting schema/API/platform versions at export time so migration requirements during restore are known.

## 5. Designing Backup Policies

### Defining RPO and RTO

Two core recovery targets:

- **RPO (Recovery Point Objective):** maximum tolerable loss of data or configuration changes measured in time.
- **RTO (Recovery Time Objective):** maximum time allowed to restore service to required operational capability.

Illustrative targets:

| Asset | Target RPO | Target RTO | Rationale |
|---|---|---|---|
| Alert rules and routing config | Every merged/deployed change versioned | 30 minutes | Missing rules risk missed incidents |
| Contact point references | After every change | 1 hour | Broken receivers block paging |
| Secret integrations | Per secret manager policy | 1 hour | Valid credentials needed for delivery |
| On-call schedules | After every rotation edit | 1 hour | Pages must reach right responder |
| Dashboard/runbook links | After every change | 4 hours | Aids triage and response |
| Historical metrics | Per analytics and compliance rules | Per telemetry policy | May not block live paging restoration |

These figures are illustrative. Base targets on severity, architecture, compliance requirements, and platform capabilities. SEV1 services may require far tighter RTOs.

### Backup Cadence

Combine multiple triggers:

- Scheduled daily/weekly backups for configurations and necessary state.
- Immediate snapshots/exports after major changes.
- Version control on every configuration edit.
- Pre-migration, pre-upgrade, or pre-change backups.
- Backups prior to rotating credentials, datasources, or notification integrations.

Git commits restore versioned config files, yet do not replace backups of external SaaS state or secret managers.

### Retention and Multiple Copies

Maintain multiple recovery points:

- Latest copy for rapid restoration.
- Daily/weekly copies to roll back before latent misconfigurations appeared.
- Pre-upgrade/pre-migration copies.
- Immutable or permission-isolated copies protecting against accidental deletion and ransomware.

Follow organizational backup standards—such as cross-region/independent storage copies and separated delete privileges—so a single production incident cannot wipe backups too.

### Verifying Consistency

When files or resources cross-reference each other, capture backups around consistent releases/versions. For example:

- Prometheus alert rules match recording rules from the same release.
- Alertmanager routes reference receivers that exist.
- Grafana policies reference contact points with valid UIDs.
- Dashboard datasource UIDs match provisioned datasources.
- On-call integration keys align with target services/receivers.

Exports taken at staggered times can form incompatible sets. Tag every artifact with timestamps and versions; where atomic snapshots are impossible, document sequence and dependencies.

## 6. Securing Backups and Secrets

### Encryption and Access Control

Backups reveal topology, service names, internal URLs, rules, and sensitive operational metadata. Therefore:

- Encrypt in transit and at rest.
- Enforce role-based read, write, delete, and restore permissions.
- Use dedicated least-privilege backup accounts.
- Enable audit logging for exports, downloads, and restores.
- Separate production administration privileges from backup deletion privileges.
- Review access periodically and revoke unused permissions.

### Never Embed Secrets in Config Exports

Store secret references rather than plaintext values:

~~~yaml
receivers:
  - name: commerce-oncall
    webhook_url_ref: "secret://production/alerting/commerce-webhook"
    credential_version: "v12"
~~~

This syntax is illustrative; Alertmanager and Grafana do not necessarily parse this reference notation natively. Deployment pipelines must resolve references from the secret manager at deploy or runtime without baking plaintext values into artifacts.

If export tools output secrets, scrub or encrypt files immediately prior to storage. Inspect exports carefully because APIs vary: some mask values, some return references, and some omit secrets entirely.

### Secret Recovery and Rotation

During incidents, secrets may have been revoked or rotated. Restoring stale secrets will not fix broken integrations. Follow this sequence:

1. Recover secret references or credentials from approved sources.
2. Verify secrets remain valid and properly scoped.
3. If compromise is suspected, mint new credentials rather than restoring old ones.
4. Update receivers/contact points.
5. Dispatch a test notification to a test endpoint.
6. Revoke legacy credentials once cutover succeeds.

Never print tokens or credentialed webhook URLs in restore job logs.

## 7. Validating Backups Before Emergencies

### Exit Code Zero Does Not Mean Usable Backups

A backup job can exit `0` while producing unusable results:

- Empty exports or missing resource subsets.
- Inconsistent snapshots.
- API exports capturing dashboards while silently omitting alert rules.
- Masked or missing secrets.
- Corrupted or undecryptable files.
- Artifacts tied to incompatible legacy schemas.
- Backups locked behind lost credentials or encryption keys.

### Automated Post-Backup Verification

Perform automated checks:

- Confirm artifacts exist with reasonable non-zero sizes.
- Write a manifest listing files, versions, timestamps, and owners.
- Compute checksums to catch tampering or corruption.
- Validate JSON/YAML syntax and export schemas.
- Run configuration validators on config artifacts.
- Verify encryption and metadata readability.
- Report backup status and failures to an independent monitoring system.

Example manifest:

~~~yaml
backup:
  id: alerting-config-2026-12-01T0200Z
  created_at: "2026-12-01T02:00:00Z"
  environment: production
  source_version: "release-2026.12.01"
  artifacts:
    - name: prometheus-rules
      path: prometheus/rules.tar.gz
      sha256: "replace-with-real-checksum"
      owner: observability
    - name: alertmanager-config
      path: alertmanager/config.tar.gz
      sha256: "replace-with-real-checksum"
      owner: observability
    - name: grafana-provisioning
      path: grafana/provisioning.tar.gz
      sha256: "replace-with-real-checksum"
      owner: observability
    - name: oncall-config-export
      path: oncall/config-export.json
      sha256: "replace-with-real-checksum"
      owner: oncall-platform
  secrets:
    stored_in: "approved-secret-manager"
    reference_manifest: "secrets/references.yml"
~~~

Checksums above are placeholders. Pipelines must compute real digests and re-verify prior to restore.

### Monitoring Backups Independently

Do not rely solely on alerts inside the platform being backed up. If Grafana Cloud breaks or Alertmanager loses config, backup failure alerts hosted there will not fire either.

Push backup job status to an external monitor, keep out-of-cluster audit logs, or run periodic checks from a separate control plane. Alert on:

- Overdue backups.
- Missing artifacts or anomalous sizes.
- Checksum mismatches.
- Unreachable encryption keys.
- Failed restore tests.
- Approaching retention or storage quota limits.

## 8. Preparing the Recovery Environment

### Maintain an Isolated Restore Environment

Maintain a sandbox or staging setup able to rebuild components without paging production schedules:

- Compatible Prometheus, Alertmanager, and Grafana versions.
- Test receivers or mock webhooks.
- Test on-call services and schedules.
- Dedicated test secrets.
- Sample datasources and metrics or synthetic data.
- Network reachability to mock endpoints.
- Equivalent permissions without production credentials.

Never test restoring production config straight onto live incident-handling infrastructure. A misrouted rule can flood schedules with pages or silence real alarms.

### Dependency-Ordered Startup

A typical restore sequence:

1. Storage, networking, DNS, identity, and secret manager.
2. Collectors/exporters or remote-write/ingest paths.
3. Prometheus or rule evaluators and recording rules.
4. Alert rules.
5. Alertmanager or Grafana notification policies.
6. Contact points and integration credentials.
7. On-call schedules, escalations, and incident routing.
8. Dashboards, runbooks, and investigation links.
9. Synthetic tests and end-to-end notification checks.

Exact ordering depends on architecture. For example, if Grafana Cloud evaluates rules and routes notifications, standing up Alertmanager as a prerequisite is unnecessary. Always restore foundational layers before dependent ones.

### Recovery Mode

During active recovery:

- Route pages temporarily to test receivers or test groups.
- Enable rules gradually unless grouping and inhibition have already been validated.
- Avoid broad silences merely to quiet notifications during restore.
- Tag recovery status and coordinator explicitly.
- Maintain an independent verification path for critical alerts.
- Cut over to production receivers once routing and ownership pass checks.

Recovery mode needs an explicit timeout and exit checklist so test receivers or temporary suppressions never linger post-restore.

## 9. Alerting System Restore Procedure

### Step 1 — Assess Incident and Scope of Loss

Document:

- Which components are down or which configurations are lost?
- Are metrics still collected?
- Is the rule evaluator running?
- Are notifications delivering?
- Are on-call receivers accepting events?
- Which recent change or backup applies?
- Is credential compromise or revocation suspected?

Do not wipe and restore the whole stack for one broken receiver. Scope restoration to the minimum blast radius needed.

### Step 2 — Select a Restore Point

Choose artifacts considering:

- Last known-good verified configuration timestamp.
- Version compatibility with running software.
- Valid changes deployed after the backup timestamp.
- RPO and RTO targets.
- Secret and integration currency.
- Dependency recoverability.

If a faulty config push caused the outage, rolling back one Git commit may suffice. If storage or accounts were lost, restore from independent backups.

### Step 3 — Verify Artifacts and Permissions

Prior to import:

1. Verify checksums.
2. Confirm non-empty artifacts matching the manifest.
3. Decrypt using approved keys.
4. Confirm version/schema compatibility.
5. Check target owner and environment.
6. Resolve secret references and validate credentials.
7. Inspect diffs to see what will be added, modified, or deleted.

Never overwrite production configs from an unverified or unknown backup source.

### Step 4 — Restore Layer by Layer

Deploy foundational configurations first, followed by rules, routing, and receivers. At each layer:

- Apply configuration.
- Run validators.
- Inspect service health and logs.
- Verify resources appear properly.
- Confirm owners and permissions.
- Record restored versions.

Avoid giant monolithic restores that hide which component broke. Layered restoration simplifies isolation and rollback.

### Step 5 — Verify Live Evaluation State

Once evaluators start:

- Confirm scrape targets and datasources update normally.
- Confirm recording rules populate samples.
- Confirm alert rules load with zero evaluation errors.
- Confirm live alert states reflect live metrics.
- Confirm routes, receivers, and grouping.
- Check that silences, mute timings, and inhibitions do not block valid alerts.
- Ensure no default route pages the wrong team.

Reconcile any alerts firing prior to restore via fresh evaluation. Never assume old notification logs mean an alert resolved.

### Step 6 — Run End-to-End Notification Tests

Inject a representative test alert carrying realistic labels and annotations, and verify:

1. Rule evaluator creates the alert.
2. Alert reaches the router.
3. Grouping/deduplication works as expected.
4. Receiver receives the notification.
5. Summary, severity, service, region, and runbook links render properly.
6. Test responder can acknowledge.
7. Escalation fires on missed acknowledgement in test mode.
8. Resolved event sends and updates incident state cleanly.

Use test receivers and test schedules. Never page live production phones outside approved drill windows.

### Step 7 — Cut Over to Production and Monitor

Once tests pass:

- Switch receivers back to production per change plan.
- Re-enable rules by priority group.
- Confirm zero duplicate notifications.
- Verify live page delivery and acknowledgement readiness.
- Monitor evaluation errors, webhook failures, and receiver health.
- Confirm dashboards and runbooks load cleanly.
- Remove recovery mode and test-only routes.
- Record completion time, actual RPO/RTO, and remaining gaps.

## 10. Pre-Deploy and Pre-Restore Configuration Validation

### Prometheus Rules and Configuration

Example checks:

~~~bash
promtool check rules prometheus/rules/
promtool check config prometheus/prometheus.yml
~~~

Run with a `promtool` version matching production Prometheus. These validate syntax and basic structure, though not receiver routing or SLO accuracy—pair them with expression unit tests and end-to-end tests.

### Alertmanager Configuration

Example:

~~~bash
amtool check-config alertmanager/alertmanager.yml
~~~

After syntax checks, inspect template files, receiver references, route trees, inhibitions, and time intervals. Clean parsing does not prove webhook credentials work or responders receive pages.

### Grafana and SaaS Configurations

Depending on management workflow:

- Validate provisioning files and JSON/YAML syntax.
- Verify dashboard JSON references valid datasource UIDs.
- Validate alert rule queries, labels, and evaluation settings.
- Verify contact point and notification policy references.
- Diff live exports against managed versions.
- Send test notifications to test endpoints.

For APIs, inspect status codes, pagination, permissions, and resource UIDs. Partial API success does not mean all resources backed up.

### Infrastructure as Code

When using Terraform or IaC tools:

- Pin provider/module versions.
- Store state under dedicated protection policies.
- Review plans before applying.
- Keep plaintext secrets out of state and artifacts.
- Verify resource import/adoption behavior for pre-existing assets.
- Watch for drift and unintended resource deletions.

Never apply a restore plan showing unexplained deletions of contact points, rules, or policies.

## 11. Designing Restore Tests

Every restore test needs clear goals, scope, pass criteria, and evidence.

### Testing Tiers

| Tier | Goal | Example |
|---|---|---|
| Artifact check | Backup is readable and intact | Checksum, schema, decryption |
| Component restore | Single component restores cleanly | Restore Alertmanager config in sandbox |
| Integration test | Components interoperate accurately | Prometheus alert -> Alertmanager -> test receiver |
| End-to-end recovery | Responders receive and acknowledge | Synthetic alert, test schedule, and escalation |
| Disaster recovery exercise | Full recovery from platform/account/region loss | Rebuild alert stack from independent backups |

Artifact checks alone are insufficient. Periodically execute at least component restores and end-to-end tests.

### Scenario Matrix

| Scenario | Check | Expected Outcome |
|---|---|---|
| Lost alert rules | Restore rule bundle from Git/backup | Rules load and evaluate cleanly |
| Broken Alertmanager config | Restore routes, receivers, templates | Test alert hits right receiver |
| Lost contact point credentials | Resolve or rotate secrets | Test notification succeeds |
| Deleted Grafana policies | Import/provision policies and contact points | Rules match intended policies |
| Dashboard missing datasource UID | Restore datasource and dashboard | Queries run and panels render |
| Corrupted on-call schedule | Restore rotation and timezone | Test page reaches right responder |
| Inconsistent silence state | Review/restore per policy | New or critical alerts remain unsuppressed |
| Storage corruption | Restore snapshot or rebuild evaluator | Service runs with required rules/data |
| Bad backup checksum | Attempt artifact verification | Pipeline rejects artifact and alerts |
| Revoked secret | Rotate and update receiver | Test endpoint passes; old secret unusable |
| UI/Git config drift | Compare drift | Authoritative source applied via review |
| Full pipeline recovery | End-to-end synthetic alert | Delivery, ack, escalation, and resolve pass |

### Pass/Fail Criteria

Set measurable criteria prior to drills:

- All mandatory artifacts present with valid checksums.
- Configuration restored within RTO.
- Configuration loss within RPO.
- Zero missing critical rules.
- Test alerts hit the right receiver and owner.
- Acknowledgements and escalations meet response targets.
- Resolved notifications process cleanly.
- Zero unexpected duplicate pages.
- Zero unintended silences/mute timings blocking critical alerts.
- Runbooks and dashboard links accessible.

If any criterion fails, record exactly what stayed unrestored and what must be fixed before declaring recovery complete.

## 12. Measuring RPO, RTO, and Backup Reliability

Track:

- Time from configuration edit to stored backup/version.
- Age of latest backup.
- Backup job success rate.
- Checksum/schema validation pass rate.
- Restore test pass rate.
- Actual restore duration per component.
- Time from alert firing to notification delivery post-restore.
- Time to acknowledgement and escalation.
- Missing rules or receivers post-restore.
- Drift occurrences between source of truth and live platforms.

A 24-hour-old backup may suffice for infrequently edited dashboards yet fail for recently rotated on-call schedules or contact points. Assess RPO per asset class rather than imposing one global schedule.

## 13. Example Recovery Record

The YAML below illustrates an exercise record rather than a product-mandated schema:

~~~yaml
alerting_recovery_test:
  id: "DR-ALERT-2026-12-01"
  environment: production-like-sandbox
  started_at: "2026-12-01T02:00:00Z"
  completed_at: "2026-12-01T02:24:00Z"

  objectives:
    rpo_minutes: 15
    rto_minutes: 30

  restore_point:
    config_release: "alerting-config-v42"
    backup_id: "alerting-config-2026-12-01T0200Z"
    checksum_verified: true

  components:
    prometheus_rules: restored
    alertmanager_config: restored
    grafana_policies: restored
    contact_points: restored
    oncall_schedule: restored
    dashboards: restored

  tests:
    rule_evaluation: pass
    route_match: pass
    test_notification_delivery: pass
    acknowledgement: pass
    escalation: pass
    resolved_notification: pass
    duplicate_page_check: pass
    runbook_links: pass

  result:
    status: pass
    actual_rto_minutes: 24
    actual_rpo_minutes: 8
    gaps:
      - "One dashboard panel required datasource UID correction"
    owner: observability-oncall
    follow_up_ticket: OBS-1842
~~~

Figures and IDs above are hypothetical. Real records should link to backup manifests, change records, test receiver logs, and acknowledgement evidence.

## 14. Common Recovery Pitfalls

- **Backing up only rule files:** omits routes, receivers, templates, and secrets.
- **Exporting only dashboards:** skips alert rules, notification policies, and datasource configs.
- **Storing plaintext secrets:** turns backups into credential-leak risks.
- **Skipping on-call schedules:** alerts fire yet reach nobody.
- **Restoring incompatible versions:** schema or API resources fail to apply.
- **Ignoring dependencies:** rules load while recording rules or datasources lack data.
- **Restoring stale silences unreviewed:** suppresses fresh alerts unexpectedly.
- **Testing against production receivers:** drills trigger real pages and wake uninvolved people.
- **Checking only health endpoints:** misses broken delivery or escalation paths.
- **Skipping resolved checks:** leaves incidents open or closes them improperly.
- **Not measuring RPO/RTO:** unknown whether backups meet objectives.
- **Skipping drills:** discovering dead decryption keys or missing restore permissions mid-incident.

## 15. Periodic Operational Cadence

### Daily or per Backup Schedule

1. Check backup jobs and artifact manifests.
2. Verify checksums, sizes, and timestamps.
3. Check storage capacity and retention.
4. Confirm replication to independent storage.
5. Report status to an independent monitor.

### After Every Significant Config Change

1. Review and merge per change process.
2. Run validators.
3. Deploy under change control.
4. Verify rules, routes, and notifications.
5. Tag versions or commits to releases.
6. Snapshot/export assets not fully managed in Git.

### Monthly or per DR Cadence

1. Restore an artifact bundle into sandbox.
2. Verify components and dependencies.
3. Push synthetic alerts across the full pipeline.
4. Verify acknowledgement, escalation, and resolve.
5. Measure actual RTO/RPO.
6. Log gaps with owners and deadlines.

### After Platform Upgrades or Migrations

Verify export/import compatibility, UID/resource mappings, API permissions, secret references, notification templates, and semantic changes. Update restore runbooks if procedures shifted.

## 16. Preservation and Recovery Checklist

- [ ] Inventory covers Prometheus, Alertmanager, Grafana, on-call, and integrations.
- [ ] Declarative config is separated from runtime state and telemetry history.
- [ ] Every config type has an authoritative source of truth, owner, and version.
- [ ] Backups include rules, routing, templates, contact points, policies, dashboards, and required schedules.
- [ ] Secrets use secret-manager references and separate encrypted backups.
- [ ] RPO/RTO targets exist for every critical asset.
- [ ] Backups have retention, independent copies, and separated deletion permissions.
- [ ] Manifests, checksums, and post-backup validation run automatically.
- [ ] Backup status is monitored outside the platform being backed up.
- [ ] Sandbox and test receivers exist for restore drills.
- [ ] Restore ordering and dependency maps are documented.
- [ ] Diff review precedes any configuration overwrite.
- [ ] Validators exist for Prometheus, Alertmanager, and Grafana/IaC.
- [ ] End-to-end tests cover delivery, acknowledgement, escalation, and resolve.
- [ ] Silences, inhibition, grouping, and duplicate-page checks run post-restore.
- [ ] Recovery records track RPO/RTO actuals, gaps, and follow-up owners.

## 17. Practical Exercise

Suppose a bad push broke Alertmanager routing to Commerce on-call. Prometheus still scrapes metrics and evaluates firing rules; Grafana dashboards display data. A critical checkout alert fails to generate a page, and you must restore configuration from the latest backup.

Outline your plan:

1. Identify which components broke and which continue working.
2. Locate the source of truth and latest backup; verify version, timestamp, and checksum.
3. Confirm RPO/RTO targets and pick an appropriate restore point.
4. Inspect route trees, receivers, secret references, team ownership, and escalation policies.
5. Restore into a sandbox or target test receivers first.
6. Run Alertmanager config validators and inspect templates.
7. Emit a synthetic alert carrying labels matching the Commerce route.
8. Verify notification delivery, acknowledgement, escalation, and resolved handling.
9. Plan cutover/rollback to restore production routing without duplicate pages.
10. Record actual RTO/RPO, gaps, and follow-up actions.

Extend the exercise to handle a revoked webhook secret and an active legacy silence. Explain how to restore notification flow without putting raw credentials into backups or inadvertently suppressing fresh alerts.

## Conclusion

Preserving alerting configuration demands managing rule definitions, routing, receivers, templates, dashboards, on-call schedules, and secrets—while separating declarative configs from runtime state and telemetry history. Version, encrypt, validate, and isolate backups independently. Restore in dependency order, validate configurations, and test end-to-end delivery all the way to responders.

An alerting system proves resilient only when operators have rehearsed and demonstrated that rules evaluate accurately, routes target the right responders, notifications deliver, acknowledgements and escalations fire, and resolved states process cleanly. Periodic restore testing turns backups from passive files on disk into measurable recovery capability.
