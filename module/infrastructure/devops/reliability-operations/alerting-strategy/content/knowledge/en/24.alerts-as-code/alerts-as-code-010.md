# Version Rollback and Storing Change Evidence

Alerting configuration is part of production operations. A small tweak to a Prometheus rule can make an alert fire prematurely, miss an outage, or trigger a page storm. A change in Alertmanager can route notifications to the wrong team, break silence matches, or alter grouping. When a rollout behaves unexpectedly, operations teams need to restore a known-good version rapidly while retaining enough evidence to explain what changed.

In the `DEVOPS_ALERTING_STRATEGY` module, versioning and rollback must be treated as integral parts of the alerts-as-code lifecycle. Every change must trace who made it, what changed, how it was tested, where it was deployed, what happened afterward, and how to revert to the previous version. This lesson covers packaging configuration, defining rollback targets, phased rollouts, preserving change evidence, and verifying system recovery after rollback.

## 1. Why alerting configuration needs version control

Alert rules and routing policies directly govern incident detection and response. If configurations are edited manually on live servers, operators lose visibility into how running settings differ from reviewed configs. When failures strike, recovery degrades into hunting for old files or guessing which edit broke things.

Version management enables you to:

- Know the exact configuration running in every environment.
- Compare before-and-after states via reviewable diffs.
- Link changes to tickets, pull requests, approvers, and deployments.
- Restore a previously validated configuration without manual reconstruction.
- Investigate why alerts began firing, disappeared, or switched receivers after a rollout.
- Prove which validation and testing steps ran.

Configurations belong in version control with full history, typically Git. Running versions must trace back to specific commits or immutable artifacts. Labels like `latest` or manually copied files do not uniquely identify a version.

## 2. Identifying what belongs in an alerts-as-code release

An alerting release can span multiple types of assets:

| Component | Examples | What to version |
|---|---|---|
| Prometheus configuration | Scrape jobs, external labels, rule file references | Configuration and binary version |
| Alert rules | Alert expressions, `for`, labels, annotations | Rule content and accompanying tests |
| Recording rules | SLIs, error ratios, burn rates | Expressions, label schemas, dependency order |
| Alertmanager configuration | Route tree, receivers, `group_by`, inhibition | Matchers, receivers, timings, and templates |
| Notification templates | Slack/email/webhook message bodies | Templates and receiver contracts |
| Supporting files | Runbook links, test fixtures, policy docs | Documentation and test data |
| Deployment manifests | ConfigMaps, Secret references, Helm values, operator CRs | Release packaging and artifact references |

Not every component necessarily resides in the same repository. When managed across multiple repositories, release records must pin exact commits or artifacts from each source. Pairing a new Prometheus rule commit with an outdated Alertmanager config can produce an incompatible combination.

Never put secrets, webhook tokens, or credentials into Git just to make releases reproducible. Manage secret references and access via a secret manager or platform security controls. Release evidence may record non-sensitive secret reference names or version IDs, never secret values.

## 3. Using Git as an auditable history source

Changes should flow through branches, pull requests, and clear commit messages. Pull requests help reviewers evaluate intent, scope, risk, and test results before deployment.

Example repository layout:

~~~text
alerts/
  prometheus/
    rules/
      checkout-slo.yml
      platform-health.yml
    tests/
      checkout-slo.test.yml
  alertmanager/
    alertmanager.yml
    templates/
      oncall.tmpl
  docs/
    release-checklist.md
    rollback-runbook.md
  manifests/
    production/
    staging/
~~~

This is a reference layout. You may organize by service or component type, provided ownership and file paths remain unambiguous. Services need owners to review rules and runbooks; platform teams may own shared schemas, core Alertmanager config, and release pipelines.

Commit messages should summarize the change and intent, for example:

~~~text
alerts(checkout): tighten fast-burn window for payment SLO
alerts(platform): route missing-owner alerts to fallback
alertmanager: add region to payments notification grouping
~~~

Avoid vague messages like `update config`. Clear descriptions speed up incident triage and release comparisons.

## 4. Binding releases to commits and immutable artifacts

Commit SHAs identify Git content, while deployment systems consume packages, container images, ConfigMaps, or bundles built from those commits. Release records must link these layers together.

A release manifest can record:

~~~yaml
release:
  id: alerts-prod-2026-12-01.3
  source:
    repository: platform-alerting
    commit: 8f31a7c2
  artifacts:
    prometheus_rules: sha256:REPLACE_WITH_REAL_DIGEST
    alertmanager_config: sha256:REPLACE_WITH_REAL_DIGEST
    templates: sha256:REPLACE_WITH_REAL_DIGEST
  target:
    environment: production
    cluster: monitoring-prod-01
  change:
    ticket: CHG-1234
    pull_request: PR-567
  owner:
    team: observability
~~~

All IDs, commits, digests, and tickets here are illustrative. Real deployments must record actual pipeline-generated values. Never copy placeholders into production manifests.

Use immutable artifacts or digests instead of mutable tags. If a tag gets rebuilt with different content, rolling back by tag does not guarantee restoring the exact prior configuration. For auto-generated ConfigMaps or packages, store deployed content hashes linked to source commits.

## 5. Defining last known good and rollback points

Before rolling out, identify which version qualifies as last known good. Never wait until production breaks to hunt for the previous commit.

A release record should capture:

- Currently running commit/artifact prior to the change.
- Candidate commit/artifact slated for deployment.
- Designated rollback target version.
- Which environments received which versions.
- Conditions requiring the rollout to halt or roll back.
- Individuals authorized to call a rollback.
- Post-rollback verification steps.

A version earns "last known good" status after running under comparable conditions with working rules and routes, healthy receiver delivery, and no unresolved critical defects. "Previous commit" does not automatically mean "known good"; an earlier commit might itself contain bugs or incompatibilities with current binary versions.

If you lack a release record or hash of running config, inspect live state first. Never roll back based on the assumption that repository files match production.

## 6. Defining rollback triggers before deployment

Rollback triggers must be concrete and measurable. Examples:

- Pages fail to reach expected receivers or fallback route traffic spikes unexpectedly.
- A critical alert fails to fire during known test conditions.
- False positive rates or page volumes spike sharply post-rollout.
- Rule evaluation errors appear or increase significantly.
- Prometheus fails to load rule groups or Alertmanager rejects configuration.
- Notification delivery failures exceed operational thresholds.
- Label changes alter fingerprints and spawn unexpected duplicate notifications/incidents.
- Overly broad inhibition or silences suppress essential alerts.

Triggers must tie to baselines, observation windows, and impact levels. "Notification failures increase" needs exact figures, duration, and impacted receivers. For severe paging failures or misrouting to wrong teams, halt rollout immediately upon confirmed test failure.

Do not roll back solely because dashboard colors or alert counts shifted if that shift was intended and documented in the change. Conversely, never delay rollback when paging paths break just to gather extra unneeded data.

## 7. Pre-release validation

Static checks and logic tests must run prior to merge or deployment. Common tools include:

~~~bash
# Validate Prometheus configuration
promtool check config prometheus.yml

# Validate rule files
promtool check rules alerts/prometheus/rules/*.yml

# Run rule unit tests
promtool test rules alerts/prometheus/tests/*.test.yml

# Validate Alertmanager configuration
amtool check-config alerts/alertmanager/alertmanager.yml
~~~

These commands assume compatible Prometheus and Alertmanager environments. Verify shell syntax, tool versions, and multi-file handling for your CI runner. On Windows or shells lacking standard glob expansion, pass explicit file lists or use tested pipeline scripts.

Beyond parsing, verify:

- Rule expressions return expected label sets.
- Counters apply `rate`/`increase` before aggregation.
- Numerators and denominators share matching label dimensions.
- Histograms retain `le` before computing quantiles.
- Alert rules include required owner, severity, and runbook fields.
- Route matchers pick expected receivers for representative label sets.
- Grouping, inhibition, and silences never mask independent alerts.
- Templates handle firing, resolved, and multi-alert groups.
- Diffs contain no secrets or personal data.

Clean parsing never proves correct operational behavior. Test logic and delivery in an appropriate environment.

## 8. Testing rules and routing prior to rollout

Prometheus rule tests verify firing/resolved transitions against defined input data. Alertmanager route tests confirm expected receiver selection for specific label sets.

Rule test example:

~~~yaml
rule_files:
  - ../rules/checkout-slo.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",region="ap-southeast-1",outcome="good"}'
        values: '0+100x10'
      - series: 'http_requests_total{service="checkout",region="ap-southeast-1",outcome="bad"}'
        values: '0+10x10'
    alert_rule_test:
      - eval_time: 10m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              region: ap-southeast-1
              severity: page
~~~

This structure is illustrative; data, rule names, labels, and `eval_time` must reflect actual rules. Verify test syntax against your `promtool` version and include non-firing, missing-telemetry, low-traffic, and recovery cases.

Route test example:

~~~bash
amtool config routes test --config.file=alerts/alertmanager/alertmanager.yml alertname=CheckoutHighErrorRatio service=checkout team=payments environment=production severity=page region=ap-southeast-1
~~~

Compare outputs against expected receivers. Add cases for staging, warnings, new services, missing `team`, missing `environment`, and routes using `continue`. Route tests do not dispatch real notifications; follow up with integration tests against a sandbox receiver.

## 9. Phased rollout and limiting blast radius

Avoid shipping major changes to all services and environments simultaneously when phased rollout is possible. A typical sequence:

1. Local validation and unit tests.
2. Pull request review by service owners and relevant platform teams.
3. Deployment to development or staging.
4. Test alert dispatch to a test receiver.
5. Canary on one service, cluster, or narrowly scoped rule group.
6. Observation of rule evaluation, active alerts, routing, and notification delivery.
7. Expansion across remaining services/regions.
8. Release confirmation and evidence archival.

Canary scope must genuinely isolate impact. If shared rules load onto all Prometheus servers, editing a shared file affects the entire fleet despite intending to test one service. Verify rule distribution, label selectors, and deployment boundaries before calling a rollout a canary.

For Alertmanager route edits, verify via staging Alertmanager or test receivers first. Never test by modifying a production receiver and firing live pages at on-call engineers without controlled coordination.

## 10. Capturing pre- and post-deployment state

Before deploying, snapshot enough baseline state for comparison:

- Release ID, commit SHA, and running configuration digest.
- Prometheus and Alertmanager versions.
- List of rule groups and loaded rule count.
- Rule evaluation errors and duration baseline.
- Pending/Firing alert counts by severity and service.
- Route tree, receiver mapping, and active silences.
- Baseline notification failures and retries.
- Recent test alerts and outcomes.
- Start timestamp, environment, cluster, and operator.

Post-deployment, gather the same metrics over a defined observation window. Never compare before/after metrics across mismatched windows without explanation. Note confounding factors such as traffic spikes or concurrent application releases.

Evidence must include UTC timestamps (or explicit offsets), commits and artifact digests, collection sources, and responsible owners. Screenshots add helpful context but never replace logs, test outputs, and verifiable hashes.

## 11. Types of evidence to retain for every change

A change record should capture these categories:

| Evidence category | Contents |
|---|---|
| Identity | Change ID, PR, commit SHA, release ID |
| Scope | Modified files, service, environment, cluster/region |
| Ownership | Author, reviewers, approvers, deployer, service owner |
| Rationale | Problem solved, expected impact, chosen approach |
| Validation | `promtool`/`amtool` versions, commands, exit codes, outputs, test results |
| Artifact | Digests/hashes of deployed configs and templates |
| Deployment | Timestamp, target, pipeline run, reload/reconcile outcome |
| Observation | Rule health, active alerts, receiver delivery, acknowledgements |
| Rollback | Trigger, target version, decision maker, post-rollback outcome (if executed) |
| Follow-up | Incident/ticket, action items, owners, and deadlines |

Never log merely "tests passed." Preserve test names, tool versions, results, and links to pipeline runs. If a failing test was waived, document the justification, approver, and compensating controls.

Evidence must suffice for another engineer to reconstruct exact state: which commit deployed, which files comprised the artifact, which environments received it, and what post-deploy checks showed.

## 12. Rolling back by reverting a known commit

In Git repositories, the standard way to undo a merged change is a revert commit rather than rewriting history via `reset` or force-push. Reverting preserves the audit trail showing a change landed and was subsequently backed out.

Example:

~~~bash
# Identify the commit to revert
git log --oneline -- alerts/

# Inspect the change contents
git show --stat <commit-sha>
git show <commit-sha>

# Create a revert commit
git revert <commit-sha>

# Inspect diff and working tree status
git diff --check
git status --short
git diff --cached
~~~

Replace placeholders like `<commit-sha>` with real hashes. For merge commits, confirm the right mainline parent before using `git revert -m`—never guess. If subsequent commits landed after the faulty one, reverting may hit conflicts or undo dependent edits; always review the final diff carefully.

In GitOps setups, a revert commit establishes a new desired state for the controller to reconcile. Never edit live resources manually when GitOps is authoritative, as controllers will overwrite manual edits. For artifact-driven pipelines, re-select the last known good digest via managed release workflows and record a new rollback release.

## 13. Prometheus configuration rollback procedure

When rolling back Prometheus configuration or rule files:

1. Identify the last known good commit/artifact and faulty change scope.
2. Create a revert or re-select the known artifact while preserving history.
3. Run `promtool check config` and `promtool check rules` on the restored config.
4. Run `promtool test rules` for critical rules.
5. Deploy to the right target via managed configuration delivery.
6. Reload Prometheus using the environment's enabled mechanism, or let the controller roll out.
7. Confirm reload succeeded and rule groups loaded.
8. Inspect targets, queries, rule evaluation errors, and active alerts.
9. Verify critical alerts fire/resolve accurately against real SLIs.
10. Record the rollback release, timestamps, and post-recovery evidence.

Prometheus reloads config via `SIGHUP` or HTTP POST to `/-/reload` when the lifecycle endpoint is explicitly enabled. Never assume the reload endpoint is open. In Kubernetes/operator setups, updates may happen via custom resources or ConfigMaps reconciled by controllers; follow platform procedures.

If a new config is invalid, Prometheus typically logs a reload error and continues running the previously loaded config. Even so, never rely on that behavior as a rollback plan. Inspect logs, reload status metrics, and rule health to know for certain which configuration is active.

## 14. Alertmanager rollback procedure

When routes, receivers, grouping, inhibition, or templates fail:

1. Inspect actual active alert labels and the applied route tree.
2. Pinpoint the misbehaving receiver, matcher, or template.
3. Select the last known good Alertmanager config/template bundle.
4. Run `amtool check-config` against the restored configuration.
5. Run route tests against captured label sets.
6. Restore the artifact and deploy via managed workflows.
7. Reload Alertmanager via enabled mechanisms or wait for controller reconciliation.
8. Verify cluster/replica health and confirm the new config loaded.
9. Send a test notification to a sandbox receiver or approved test channel.
10. Verify firing production alerts reach expected receivers without unintended silences or inhibition.

Label edits alter fingerprints; `group_by` edits split or merge notification groups. Rolling back changes grouping again and may re-dispatch some alerts. Never assume reverting a file instantly restores identical notification state.

If a rollback impacts silences, route matchers, or inhibition, audit active silences and suppressed alerts. Never create sweeping silences to hide rollback side effects; fix the config or apply tightly scoped, owned, expiring mitigations.

## 15. States to verify after rollback

A rollback is complete only after configuration is restored and operational behavior returns to normal. Check every layer:

| Layer | Verification question |
|---|---|
| Source of truth | Is the rollback commit/artifact recorded? |
| Deployment | Did the right environments/clusters receive the target version? |
| Config reload | Did Prometheus/Alertmanager reload or controllers reconcile? |
| Rule engine | Are rule groups healthy, error-free, and alerts in sane states? |
| Routing | Do representative label sets select the right receivers? |
| Grouping | Are group labels and notification timings accurate? |
| Inhibition/silences | Are independent alerts free from erroneous suppression? |
| Receivers | Are test notifications delivered and acknowledgements working? |
| SLI/SLO | Are real services measured accurately, not just green alerting dashboards? |
| Evidence | Are logs, outputs, digests, timestamps, and actors archived? |

Never declare success merely because Prometheus or Alertmanager processes are running. Processes can look healthy while rule files fail to load, receivers error out, or alerts sit silenced. Combine technical checks with appropriate end-to-end verification.

## 16. Factors to weigh before rolling back

Not every post-deploy issue calls for rolling back an entire release. Classify the fault:

- **Single-rule bug:** revert only that rule or disable/narrow it via controlled change.
- **Routing error:** restore route or receiver mappings, then test representative labels.
- **Template bug:** restore the template or swap in safe fallback formatting.
- **Changed metric schema:** rolling back to old rules may break compatibility with new metrics; either restore instrumentation or ship compatible rules.
- **Changed label schema:** reverting rules alters fingerprints and emits fresh alerts; monitor notification transitions.
- **Upgraded binary version:** legacy configs may fail on newer binaries; check compatibility matrices before rolling back config alone.
- **Receiver outage:** reverting routes does not fix a broken endpoint; address the receiver or fail over channels.
- **True positive from real outage:** never roll back a rule solely to quiet pages when SLIs reflect genuine user impact.

Multi-component rollbacks require ordering. If a new alert rule relies on a new recording rule, never roll back the recording rule before reverting the alert rule. If new Alertmanager routes rely on new labels, coordinate producer and consumer rollbacks so alerts never fall into an unrouted gap.

## 17. Retaining complete rollback evidence

A rollback is itself a production change and requires its own record linked to the faulty release.

Minimal rollback record:

~~~yaml
rollback:
  id: RLB-2026-12-01-01
  triggered_by: CHG-1234
  reason: "Page alerts were routed to the fallback receiver"
  detected_at: "2026-12-01T03:12:00Z"
  approved_by: "incident-commander"
  executed_by: "observability-oncall"
  from_release: "alerts-prod-2026-12-01.3"
  to_release: "alerts-prod-2026-11-28.2"
  target:
    environment: production
    cluster: monitoring-prod-01
  validation:
    config_check: PASS
    route_tests: PASS
    receiver_test: PASS
    rule_health: PASS
  completed_at: "2026-12-01T03:21:00Z"
  evidence:
    change_record: "CHG-1234"
    pipeline_run: "PIPELINE-9876"
    incident: "INC-4567"
~~~

All IDs, actors, releases, timestamps, and outcomes are illustrative. Real records must pull actual data from change management, pipelines, and incident trackers. Never mark a check `PASS` unless it actually ran. Record unrun or blocked checks as `NOT_RUN` or `BLOCKED` with reasons.

Archive diffs of both the faulty release and revert commit, validation outputs, before/after config digests, reload logs, test notification results, and decision timelines. Store evidence in an access-controlled repository with appropriate retention; omit secrets and unnecessary user data.

## 18. Timeline example of a release and rollback

Suppose the Observability team deploys a routing change splitting pages by region:

| UTC Time | Event | Evidence |
|---|---|---|
| 02:00 | PR approved | PR, reviewers, and diff |
| 02:10 | CI validation passed | `promtool`/`amtool` outputs |
| 02:20 | Deployed to staging | Release ID and artifact digest |
| 02:25 | Route and receiver tests passed | Test matrix and acknowledgement |
| 02:40 | Production canary | Target cluster and commit SHA |
| 02:44 | Pages hit fallback | Notification logs and labels |
| 02:47 | Rollback decision | Incident timeline and approver |
| 02:52 | Revert release deployed | Revert commit and pipeline run |
| 02:58 | Route/receiver tests passed | Validation output |
| 03:05 | Confirmed alerts reach right on-call | Notification ID and acknowledgement |
| 03:15 | Rollback change completed | Release record and post-checks |

These timestamps are illustrative. Real timelines must record source-system timestamps normalized to UTC. This reconstructs when the change was approved, when faults began, who called the rollback, and what evidence proved recovery.

After rollback, open follow-ups to determine why staging tests missed the bug or how production labels differed from test fixtures. Rollback restores service state; it does not fix process gaps on its own.

## 19. Preventing incomplete rollbacks

Common mistakes that leave a rollback half-finished:

- Reverting alert rules while leaving dependent recording rules out of sync.
- Reverting Alertmanager config while leaving templates on the newer version.
- Reverting files while a deployment controller continues reconciling the newer artifact.
- Referencing mutable image tags instead of immutable digests.
- Reverting routes without checking external labels or label schemas.
- Failing to verify silences still match after label shifts.
- Skipping receiver and acknowledgement checks after reloads.
- Retaining no evidence, leaving future responders unsure which release was restored.
- Rolling back one component across an incompatible binary or metric schema upgrade.

Before rolling back, list dependencies and execution order. Afterward, compare both desired and live configs. Where controllers reconcile state, inspect desired/current status to confirm the rollback is not immediately overwritten.

## 20. Standard workflow from change to rollback

An alerts-as-code lifecycle can follow these steps:

1. Open a change/PR stating goal, scope, impact, and owner.
2. Keep diffs small with clear commits and zero secrets.
3. Run static validation, rule tests, route tests, and template tests.
4. Obtain review from service owners and relevant platform teams.
5. Generate a release manifest tying commits to artifact digests.
6. Deploy to staging, test receivers, and observe behavior.
7. Canary in production within a controllable scope.
8. Monitor defined rollback triggers and capture post-deploy evidence.
9. If criteria pass, expand rollout and finalize the release record.
10. If criteria fail, halt rollout, create a rollback record, and restore last known good.
11. Re-run validation and end-to-end checks post-rollback.
12. Archive all evidence, update incident/change records, and file action items.

Provide a defined exception path for emergency changes, still requiring decision maker, rationale, scope, actions, and minimum evidence. Post-incident reviews can complete formal approvals per policy, without skipping change IDs or live-state records.

## 21. Release and rollback review checklist

**Before release**

- Does every file have an owner and reside in version control?
- Does the diff state intent and scope?
- Are commit SHAs and artifact digests recorded?
- Are last known good and rollback targets clearly identified?
- Did `promtool`/`amtool` validation and tests pass?
- Were routes, grouping, inhibition, silences, and templates verified?
- Did receiver tests confirm delivery?
- Are rollback triggers, observation windows, and decision makers defined?
- Are secrets managed outside source files?

**During rollout**

- Did target environments and clusters receive the exact release?
- Did config reloads or controller reconciliations succeed?
- Are rule evaluations and notification deliveries healthy?
- Does the canary constrain blast radius?
- Are fallback hits, pages, repeats, and acknowledgements monitored?
- Does evidence include timestamps and pipeline links?

**After release or rollback**

- Are running commits/artifacts verified?
- Do rules, routes, templates, and receivers operate properly?
- Do firing/resolved alerts reflect real SLIs?
- Are any silences or inhibitions mis-scoped?
- Are diffs, hashes, logs, and test outputs archived?
- Do incident/change records have owners and follow-ups?

Versioning, rollback, and change evidence make alerting configurations controllable like production software. When every release traces to exact commits and artifacts, rollback criteria are pre-defined, recovery procedures are tested, and evidence is thoroughly preserved, operations teams can respond swiftly to faulty changes while maintaining a clear audit trail for continuous improvement.
