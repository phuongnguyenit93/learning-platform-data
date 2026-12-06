# Preserving Evidence, Blocking Redeployment of Faulty Releases, and Communicating Status

After rolling back or choosing to roll forward, operational work is not over. Teams must preserve enough evidence to understand what happened, ensure the faulty artifact cannot be automatically redeployed by pipelines or GitOps, and communicate consistent status updates to affected stakeholders. Deleting Pods, overwriting image tags, purging logs, or letting pipelines auto-retry can destroy vital evidence and trigger the same outage again right after traffic returned to the old version.

This lesson focuses on three tasks spanning the entire release incident lifecycle: **preserving evidence**, **preventing redeployment of faulty artifacts/configurations**, and **communicating status clearly**. It applies to Recreate, Rolling Update, Blue-Green, and Canary on Kubernetes or cloud, while distinguishing rollback (reverting to a known-safe state) from roll-forward (fixing and releasing a new version).

```mermaid
flowchart TD
    A[Detect regression post-release] --> B[Contain: pause rollout / cut traffic]
    B --> C[Preserve: snapshot artifact, config, logs, traces, metrics]
    C --> D[Assess schema, data, and side effects]
    D --> E{Rollback safe?}
    E -- Yes --> F[Roll back to verified artifact]
    E -- No --> G[Contain and prepare roll-forward]
    F --> H[Block faulty digest + stop auto-promotion]
    G --> H
    H --> I[Fix GitOps desired state / quarantine artifact]
    I --> J[Verify SLOs, business data, and reconciliation]
    J --> K[Communicate status + update timeline]
    K --> L[Close incident, store evidence and action items]
```

## Learning objectives

After this lesson, learners will be able to:

1. Identify evidence to preserve before and after rollback/roll-forward.
2. Construct an incident timeline linking release IDs, image digests, configs, migrations, logs, traces, and metrics.
3. Protect evidence integrity, access control, retention, and chain of custody.
4. Distinguish a faulty artifact from tags, commits, builds, configurations, and rollout revisions.
5. Block pipelines, GitOps, and automated retry/promotion from redeploying the faulty version.
6. Choose rollback vs. roll-forward based on data compatibility and side-effect state.
7. Write status updates tailored to engineers, managers, and end users by impact level.
8. Close incidents with documented decisions, evidence, owners, and preventive actions.

## 1. Why preserve evidence after resolving an incident?

### 1.1. Restoring service and investigating root cause are separate goals

Rolling back can restore traffic and SLOs, yet still leaves unanswered:

- Which artifact or change introduced the regression?
- After which rollout step, config change, or database migration did failures start?
- How long did old and new versions process requests/messages concurrently?
- Were bad records, duplicate transactions, or external side effects created?
- Which pipelines could automatically rerun the release?
- Which criteria must pass before permitting another release?

Simply writing "rolled back, system healthy" loses the chance to pinpoint root cause and risks repeating the same outage in the next release.

### 1.2. Rollback can destroy observable state

When old Pods are deleted or ReplicaSets scale down to 0, local logs, process state, temporary files, and runtime diagnostics may become inaccessible. Some platforms keep container logs only briefly. Traces may be sampled; metrics may be downsampled; Kubernetes events have short retention. Image tags can be pushed over to another digest.

Therefore, decide which evidence to capture before altering state. Never delay containment when users are severely impacted; capture essential diagnostics in parallel while executing mitigation.

### 1.3. Evidence serves multiple purposes

- Technical investigation and bug reproduction.
- Reconciling data, transactions, and side effects.
- Security or access auditing when foul play is suspected.
- Justifying rollback/roll-forward decisions.
- Meeting audit, customer, or compliance retention obligations.
- Writing regression tests and strengthening release gates.

Not every incident demands security-grade forensic collection. Gather evidence proportional to severity, retention policy, and access controls; avoid copying sensitive data unnecessarily.

## 2. Distinguishing rollback, roll-forward, and containment

### 2.1. Rollback

Rollback shifts traffic or workloads back to a previously verified version/configuration. Examples:

- Kubernetes Deployment reverts to a prior revision.
- Blue-Green shifts traffic from Green back to Blue.
- Canary cuts weight to 0% or Stable.
- Recreate redeploys a verified older artifact.
- Feature flag turns off to disable the new code branch.

Application rollback does not automatically undo database migrations, emitted messages, written records, or external side effects. Before rolling back, verify old-code compatibility against current schema and data.

### 2.2. Roll-forward

Roll-forward fixes the bug and ships a new artifact, typically from updated code/config. It fits when:

- Schemas or data changed such that old code cannot run safely.
- Migrations cannot be cleanly reversed.
- The old version carries vulnerabilities or other defects.
- A small hotfix restores service faster than restoring data.

Roll-forward must create a fresh build/artifact with its own identity. Never patch inside a released image or reuse an old digest for different code. Run required tests, verify migration compatibility, and deploy through proper gates.

### 2.3. Containment

Containment limits impact while a decision or full rollback is still pending:

- Stop ramping Canary traffic.
- Drop candidate traffic to 0%.
- Disable the faulty feature flag.
- Pause consumers or schedulers generating new side effects.
- Block an affected route or job type.
- Pause pipeline promotion or GitOps sync for the affected service.
- Apply rate limiting/load shedding to protect dependencies.

Containment must specify scope, expiration, owner, and removal criteria. Never leave temporary containment in place indefinitely without an explicit decision.

### 2.4. Selecting actions based on data state

| Condition | Commonly considered action | What to verify |
|---|---|---|
| Code bug only, schema/data unchanged | Code or traffic rollback | Old artifact remains compatible and tested |
| New feature faulty, flag safely toggleable | Disable flag / containment | Old branch works cleanly against current data |
| Expanded schema compatible with both versions | Code rollback may fit | Old code reads/writes expanded schema cleanly |
| Schema contracted or data uses new semantics | Controlled roll-forward/adapter/restore | RPO, post-snapshot writes, and recoverability |
| External side effects occurred | Containment + reconciliation | How far payments/emails/webhooks progressed |
| Signs of security/data exposure | Containment and dedicated incident process | Data scope, access logs, notification obligations |

Never pick rollback purely because the mechanics are fast. An incompatible rollback can worsen failures or lose valid data.

## 3. Identifying the evidence set to preserve

### 3.1. Release and artifact identity

Record:

- Service, environment, cluster, namespace, and region.
- Release ID, application version, and build ID.
- Git commit SHA and source repository/ref built.
- Container image repository and immutable digest.
- SBOM, build provenance, and artifact signatures if available.
- Deployment/ReplicaSet revision or Blue/Green slot.
- Traffic weights and stage start/end timestamps.
- Person or automation triggering, promoting, pausing, and rolling back.

Image tags such as `2.8.1` or `latest` can change depending on registry policies; image digests provide immutable identity for image contents. Record both the human-readable tag and the exact digest.

### 3.2. Kubernetes and cloud state

Capture relevant snapshots:

- Deployments, ReplicaSets, Pods, StatefulSets/Jobs if involved.
- Pod UIDs, nodes, container image IDs/digests, and termination reasons.
- Events, rollout history, status conditions, and probe failures.
- Services, EndpointSlices, Ingress/Gateways, and traffic routing configs.
- HPAs, PDBs, resource requests/limits, and autoscaling events.
- ConfigMap/Secret versions or checksums; never copy raw secret values into routine evidence.
- Cloud load balancer target health, deployment events, and audit logs.

Example Kubernetes snapshot commands:

```bash
kubectl -n production get deployment orders-api -o yaml
kubectl -n production get rs,pods -l app=orders-api -o wide
kubectl -n production rollout history deployment/orders-api
kubectl -n production get events --sort-by=.lastTimestamp
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-api -o yaml
```

These commands inspect current state only and cannot recover already-deleted state. Run them before deleting Pods/ReplicaSets or changing routes if time permits. Output may contain sensitive annotations/configs; inspect and redact before archiving or sharing.

### 3.3. Logs, traces, and metrics

Retain data spanning before, during, and after rollout:

- Structured application logs, error types, trace IDs/span IDs, and versions.
- Gateway/Ingress/load balancer access logs.
- Distributed traces covering failing, slow, and baseline successful requests.
- Error rate, p50/p95/p99 latency, request volume, saturation, and dependency health metrics.
- Queue depth, oldest message age, retries, redeliveries, and dead-letter counts if workers exist.
- Health probe failures, restarts, OOMKills, and scheduling events.
- Deployment annotations, traffic weights, feature flags, and config revisions.

Save queries, filters, time ranges, and sampling policies alongside outputs. Dashboard screenshots do not replace raw data or reproducible queries, though they help record state at decision time.

### 3.4. Databases, migrations, and business data

If the release touched data, preserve:

- Migration IDs/versions, checksums, and start/end times.
- Before/after schema versions and migration status.
- Lock waits, query durations, DB errors, and replication lag.
- Backfill checkpoints, row counts, validation outcomes, and failed record counts.
- Transaction creation/update/cancellation counts during the incident window.
- Masked or aggregated business reconciliation totals.
- Backup/PITR decisions and recoverable timestamps.

Never dump an entire database solely "for evidence." Data snapshots must follow access permissions, encryption, retention, and recovery policies; prefer aggregates, controlled copies, or read-only queries whenever sufficient.

### 3.5. Pipelines and configuration changes

Preserve:

- Pipeline run IDs, job logs, runner identities, and per-stage outcomes.
- Test reports, skipped/flaky tests, security scans, and artifact attestations.
- GitOps commits/revisions, sync status, and before/after diffs.
- Helm chart versions, values checksums, and rendered manifests.
- Feature flag states, targeting rules, and toggle timestamps.
- Approval records, manual overrides, and actors.
- Admission policy or release gate decisions.

A release can fail due to accompanying configs or migrations, not just the binary. Evidence must cover the entire change set.

## 4. Preserving integrity and chain of custody

### 4.1. Recording evidence provenance

For each evidence artifact, record:

- Unique Evidence ID.
- Evidence type and brief description.
- Source system (cluster, system, tool, or query).
- Collector (person/automation).
- UTC timestamp and covered time window.
- Associated Release ID/Incident ID.
- Checksum hash if file/snapshot integrity matters.
- Storage location and retention policy.

Chain of custody tracks who collected, accessed, copied, or transferred evidence and when. For incidents with legal/security requirements, follow specialist procedures; never alter metadata or edit original files.

### 4.2. Hashing files to detect tampering

PowerShell example generating SHA-256 for an evidence file:

```powershell
Get-FileHash -LiteralPath '.\evidence\deployment.yaml' -Algorithm SHA256
```

Linux example:

```bash
sha256sum evidence/deployment.yaml
```

Store hashes alongside the evidence manifest. Hashes detect post-collection modification; they do not prove original source validity or collector authorization. For stricter needs, use storage with versioning/immutability, access auditing, and digital signatures per policy.

### 4.3. Separating originals from redacted copies

When logs or manifests include tokens, secrets, PII, or customer data:

1. Restrict access to original files.
2. Store originals in approved encrypted, audited storage.
3. Produce separate redacted copies for review/sharing.
4. Record who redacted, which rules applied, and hashes of both copies.
5. Never paste secrets into tickets, chat updates, or training docs.

Do not delete originals merely because redacted versions exist if retention or legal holds require them. Conversely, do not retain sensitive data past policy limits.

### 4.4. Time synchronization and timelines

Record timestamps in UTC, retaining original timezones if sources differ. Distinguish event time from ingestion time, as log shippers can lag. Account for clock skew across nodes, applications, and cloud control planes. Timelines should specify:

- When the build/artifact was created.
- When deployment started and new Pods became Ready.
- When traffic/feature flags changed.
- When the first alert fired.
- When containment/rollback/roll-forward started and finished.
- When SLOs recovered and the incident moved to monitoring/resolved.

Never order events purely by log display sequence if sources suffer clock skew or ingestion delay.

## 5. Evidence collection workflow during a live incident

### 5.1. Prioritize containment before further damage

If failures impact users, protect service first. Reduce candidate traffic, disable flags, pause rollouts, or roll back immediately per runbook. Gather essential evidence in parallel if personnel allows; never let building a pristine dossier delay mitigation.

### 5.2. Minimum pre-rollback evidence set

When time is tight, capture at minimum:

1. Release ID, version, image digest, and rollout revision.
2. Traffic weights, time candidate began taking traffic, and failure onset time.
3. Alert/metric snapshots: error rate, latency, request volume, and dependency saturation.
4. Sample error/slow traces and baseline successful traces.
5. Logs filtered by trace ID, error type, and Pod UID.
6. Pod/container status, image ID, restart reason, and deployment events.
7. Config/feature flag revisions and migration state.

Once service stabilizes, append pipeline runs, test reports, queries, reconciliation data, and chain-of-custody metadata.

### 5.3. Building the incident timeline

Example:

| UTC Time | Event | Evidence |
|---|---|---|
| 09:00 | Candidate 2.8.1 starts taking 5% traffic | Release ID, image digest, routing snapshot |
| 09:06 | 5xx on `POST /orders` breaches threshold | Metrics query, alert ID |
| 09:08 | Traces show inventory call timeouts | Trace IDs, spans, correlated logs |
| 09:10 | Canary ramp halted, held at 5% | Rollout controller event, actor |
| 09:13 | Candidate cut to 0% | Traffic routing snapshot |
| 09:18 | Error rate returns to baseline | Post-containment metrics |
| 09:25 | Incident transitions to monitoring | Status update and owner |

Times and numbers above are illustrative. Real timelines must cite collected evidence without fabricating timestamps.

### 5.4. Explicitly documenting unknowns

Incident records should distinguish:

- **Confirmed:** verified by logs/metrics/traces or reconciliation.
- **Likely:** supported hypothesis without ruling out alternatives yet.
- **Unknown:** missing data or uninspected.

Never turn temporal correlation into a root-cause conclusion. Failures appearing after a rollout do not prove new code caused them if migrations, configs, or dependency outages occurred concurrently.

## 6. Blocking redeployment of the faulty artifact

### 6.1. Block by immutable identity

A tag like `orders-api:2.8.1` can point to another digest if registry policy permits overwrites. Once an artifact is confirmed faulty, log and block by:

- Immutable image digest.
- Build ID/provenance and commit SHA.
- Release ID and pipeline run ID.
- Config/chart/manifest revision if tied to configuration.

Never block only a mutable tag. Equally, avoid blocking every commit or an entire service indefinitely if the fault belongs to one specific artifact; blocks need explicit rationale, owners, and review dates.

### 6.2. Freeze promotion without necessarily halting all pipelines

Pause promotion pipelines or apply release locks for the affected service/environment. Distinguish:

- Build pipelines producing new artifacts.
- Test/scan pipelines validating artifacts.
- Promotion pipelines advancing artifacts across environments.
- Deployment controllers/GitOps syncing desired state.

Often you must halt auto-promotion/deployment of the broken release while still permitting emergency build/test of a new hotfix. Do not disable the entire organization's CI/CD when the incident affects a single service.

### 6.3. Stopping retries and auto-promotion

Inspect mechanisms that could re-trigger deployment automatically:

- Pipeline retries upon deploy stage timeouts.
- Auto-promotion after passing smoke tests.
- Progressive delivery controllers auto-ramping traffic.
- Scheduled deployments or release trains.
- GitOps controllers continuously reconciling desired state.
- Rollback automation or remediation jobs reapplying old manifests.
- Bots resuming rollouts once metrics temporarily dip back to green.

Pause or disable relevant mechanisms per runbook, logging before/after states and actors. Ensure no controller reintroduces the faulty digest after manual intervention.

### 6.4. GitOps: fix desired state, not just the live cluster

When Git holds desired state, patching the cluster directly gets overwritten by reconciliation. During rollback:

1. Locate the repository/path/branch managing the workload.
2. Revert or edit the desired-state commit via reviewed workflow.
3. Verify the updated image digest/config/traffic policy matches safe target state.
4. Monitor sync status and controller events.
5. Re-enable auto-sync/promotion only after the faulty release is removed from desired state or blocked by policy.

Do not merely pause sync and forget to fix desired state; re-enabling sync later will redeploy the bug. Conversely, never rewrite commit history, preserving the audit trail.

### 6.5. Quarantining artifacts while keeping investigability

Mark faulty artifacts as quarantined/blocked in the release catalog or registry policy without deleting them right away. Retain them in quarantine per retention rules for investigation, diffing, or reproduction. Block promote/deploy permissions while allowing controlled read access.

If an artifact contains vulnerabilities or leaked secrets, follow dedicated security incident workflows to revoke, restrict, or purge per policy. Never arbitrarily delete needed evidence.

### 6.6. Allowlisting the fix

Once a hotfix is built, allow promotion by its new immutable digest, tied to a new release ID and matching test results. Never reuse the faulty tag if it blurs artifact identity; if tagging conventions require version names, enforce registry immutability and log digests in release records.

## 7. Preventing redeployment by deployment strategy

### 7.1. Recreate

Recreate stops old workloads before starting new ones. Post-rollback, confirm the desired Deployment/manifest points to the safe digest; verify no Jobs or scripts still reference the faulty digest. Patching only the live Deployment while GitOps keeps the faulty image will trigger redeployment on next sync.

### 7.2. Rolling Update

Rolling Update can resume progressing if the controller still sees the candidate Pod template in desired state. Once halted:

- Pause rollout if supported by controller and policy.
- Revert the Pod template to the safe digest.
- Confirm the candidate ReplicaSet stops scaling up.
- Verify HPAs/automation do not spawn Pods from the faulty template.
- Record both the blocked revision and the rollback revision.

### 7.3. Blue-Green

After shifting traffic back to Blue, Green may still exist. Mark Green's release as blocked, preserve evidence, and prevent routers or deployment automation from auto-cutting back over. Delete Green only after evidence and investigative needs are secured. If Green wrote data, preserve schema/data compatibility during investigation.

### 7.4. Canary

When Canary fails, drop weight to 0 or pause the controller per policy, then verify the candidate has zero traffic-receiving endpoints. Progressive delivery controllers may auto-resume or retry if metrics recover transiently; check controller status, analysis runs, and promotion policies. Block the faulty digest so future rollouts cannot accidentally pick it.

## 8. Safe rollback and roll-forward

### 8.1. Pre-rollback checklist

- Can the old version run against the current schema?
- Did the migration perform destructive or contract operations?
- Was new data written with changed semantics?
- Do queues hold new messages old workers cannot parse?
- Have side effects like payments, emails, webhooks, or exports occurred?
- Can feature flags be turned off without data loss?
- Are backups/PITR and RPO sufficient if data recovery is needed?
- Will rollback destroy audit/evidence or states awaiting reconciliation?

### 8.2. Rolling back applications on Kubernetes

Reference commands:

```bash
kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

`rollout undo` reverts the Pod template to a prior Deployment history revision. It does not automatically undo database migrations, external configs, feature flags, emitted messages, or written data. When GitOps manages the workload, update desired state so controllers do not redeploy the faulty candidate.

### 8.3. Blue-Green rollback

Switching traffic back to Blue is safe only if Blue remains compatible with data, events, configs, and side effects created by Green. Before cutover, verify:

- Blue is healthy and has enough capacity.
- Routing policies can revert to Blue.
- Blue can read current schema/data.
- Workers/consumers are no longer processing incompatible payloads.
- Green has drained or stopped accepting new work.
- In-flight transactions are completed/reconciled.

### 8.4. When roll-forward is required

If rollback is unsafe:

1. Contain the faulty path using flags, routes, or traffic weights.
2. Preserve evidence and data state.
3. Build a hotfix from verified source.
4. Run mandatory tests, migration compatibility, and business invariant checks.
5. Publish a new artifact with its own digest/provenance.
6. Deploy to Canary or a small stage with quality gates.
7. Reconcile data/side effects before expanding.

Never modify a running image in place or push new layers under an existing digest. Every hotfix needs a distinct artifact identity for auditing and subsequent rollback.

### 8.5. Reconciling side effects

After rollback or roll-forward, check operations that may have partially completed:

- Payment authorizations/captures/refunds.
- Sent emails/SMS/webhooks.
- Published events and consumer processing.
- Inventory or booking reservations.
- Generated file exports/objects.
- Mid-flight background jobs/checkpoints.

Use idempotency keys, provider references, outbox/inbox tables, task IDs, and reconciliation reports. Never issue compensating actions like refunds or duplicate emails based on a single log line alone; verify against authoritative sources.

## 9. Communicating incident status

### 9.1. Communication goals

Incident updates should clarify for recipients:

- Which service or capability is affected?
- When did it start and what is the confirmed scope?
- What symptoms might users see?
- What is the team doing to mitigate impact?
- Are there any verified workarounds?
- When is the next update expected?
- Is the issue resolved, under monitoring, or still under investigation?

End-user updates should omit full stack traces, Pod names, or speculative root causes. Engineers need deeper technical details, yet must still separate facts from hypotheses.

### 9.2. Single source of truth for status

Designate an incident commander or status communications owner. Maintain one incident record/status page as the source of truth; link other channels there so teams never broadcast conflicting messages.

Fields to include:

- Incident ID and severity.
- Status: Investigating, Identified, Mitigating, Monitoring, or Resolved.
- Affected services/regions/features.
- Start timestamp and last updated timestamp.
- Confirmed impact.
- Mitigation actions taken.
- Verified workarounds.
- Next scheduled update time.
- Owner and link to internal incident record.

### 9.3. Separating incident status from release status

An incident may enter Monitoring while the release remains blocked. A release may have rolled back cleanly while the incident stays open awaiting data reconciliation. Conversely, an incident might be Resolved while a hotfix has not yet been promoted.

Track separately:

- **Incident status:** user impact and service restoration state.
- **Release status:** candidate paused/blocked, rollback complete, hotfix testing, or promotion approved.
- **Data/reconciliation status:** data reconciled, needs repair/compensation, or unknown.

Never mark "release resolved" merely because traffic returned to the old version while data remains unverified.

### 9.4. Update cadence

Match update intervals to severity and rate of change, for example:

- High-severity incidents: every 15–30 minutes or upon major changes.
- Moderate incidents: every 30–60 minutes.
- Incidents in monitoring: at verification milestones and state transitions.

These are illustrative intervals, not universal SLAs. Even without new breakthroughs, send brief updates confirming active investigation and stating the next update time. Never promise an unfounded recovery ETA.

### 9.5. Tailoring content by audience

| Audience | Necessary details | What to avoid |
|---|---|---|
| Engineering/on-call | Release ID, digest, traces/logs, impact, actions, owners, next steps | Unlabeled speculation or missing timestamps |
| Management/coordination | Impact scope, severity, risk, rollback/roll-forward decision, grounded ETA if any | Stack-trace noise unhelpful for decisions |
| Customer support | Symptoms, affected user groups, verified workarounds, unified messaging | Unconfirmed timelines or causes |
| Users/customers | Affected capability, timeframe, current status, temporary workaround | Internal sensitive details, security info, or blame |
| Security/legal/compliance | Data scope, evidence, timeline, containment, reporting procedures | Declaring legal obligations without specialist counsel |

## 10. Status update templates

### 10.1. Initial update — Investigating

```text
[INCIDENT-2026-042] [Investigating] — Orders API

Time: 09:10 UTC, Nov 30, 2026
Confirmed impact: A subset of order creation requests in the APAC region may time out.
Symptoms: Users may need to check order status before retrying.
Actions: The team is restricting rollout of release 2.8.1 and inspecting affected requests/transactions.
Root cause: Not yet confirmed.
Next update: 09:30 UTC or sooner if significant changes occur.
```

Include only facts verified for the actual incident. Never invent regions, timestamps, releases, or impacts without evidence.

### 10.2. Contained/rolled back — Monitoring

```text
[INCIDENT-2026-042] [Monitoring] — Orders API

Time: 09:25 UTC, Nov 30, 2026
Impact: New order creation requests have returned within monitored error thresholds in verified regions.
Actions: Traffic has been shifted off candidate 2.8.1; this release is blocked from auto-promotion.
Data: Reconciling requests with unknown outcomes prior to rollback.
Root cause: Under investigation; no final conclusion published yet.
Next update: 10:00 UTC or upon reconciliation completion.
```

Transition to Monitoring only after stability evidence holds across the defined observation window. If any region or route remains unverified, state that explicitly.

### 10.3. Restored — Resolved

```text
[INCIDENT-2026-042] [Resolved] — Orders API

Time: 11:00 UTC, Nov 30, 2026
Impact: Order creation is operating within SLOs across monitored regions.
Resolution: Hotfix 2.8.2 passed quality gates and was deployed in stages.
Data: Unknown-outcome transactions have been reconciled per the incident report.
Prevention: Artifact 2.8.1 remains blocked from promotion; regression tests and release gates added.
Follow-up: Remaining action items are tracked in the post-incident review.
```

Declare Resolved only once recovery, reconciliation, and monitoring criteria meet policy. An incident may close while longer-term preventive action items remain open.

### 10.4. Internal engineering update

```text
Incident: INC-2026-042
Service/environment: orders-api / production
Candidate: 2.8.1, image digest sha256:<digest>
Stable: 2.8.0, image digest sha256:<digest>
Release/pipeline: rel-2026-11-30-04 / run <run-id>
Current action: Canary weight 0%; promotion paused; digest blocked.
Observed: 5xx and p95 elevated on POST /orders; sample traces show inventory dependency timeouts.
Confirmed: Candidate began receiving traffic at 09:00 UTC; regression started at 09:06 UTC.
Hypothesis: New query path increased call volume; verifying.
Data risk: Some requests have indeterminate payment/order states; reconciliation owner engaged.
Evidence: Dashboard <link>, trace <link>, pipeline <link>, deployment snapshot <link>.
Next owner/action: <team/person> inspecting query plans and idempotency.
Next update: <time UTC>.
```

Replace placeholders with real values in incident records; never publish internal links or dummy digests in official updates.

## 11. Handling uncertainty and avoiding misinformation

### 11.1. Separate facts, hypotheses, and actions

Example:

- Fact: "Candidate 5xx jumped from 0.2% to 2.1% over a 5-minute window."
- Hypothesis: "A new query may be causing lock contention."
- Action: "Halted Canary ramp and captured trace/DB lock evidence."

Do not write "the new release broke the database" based solely on timing correlation. When hypotheses evolve, update the record citing new evidence.

### 11.2. Never give ungrounded ETAs

If recovery time is unknown, state that it is under assessment and give the next update time. A next-update timestamp is not a resolution ETA. When offering an ETA, include its estimation basis, confidence, and conditions that could shift it.

### 11.3. Never expose sensitive data

Never paste stack traces containing secrets, access tokens, raw payloads, customer identifiers, or payment data into public status pages. Share details by access role using redacted versions. For suspected security/data exposure, align messaging and timing with specialist teams.

### 11.4. Transparent corrections

If a prior update was inaccurate or impact scope changed:

1. Explicitly state which information is being corrected.
2. Provide the updated fact and verification source.
3. Update the canonical status record.
4. Sync secondary channels.
5. Preserve revision history rather than silently deleting older updates.

## 12. Post-rollback or post-roll-forward runbook

| Step | Action | Evidence/outcome |
|---|---|---|
| 1. Contain | Pause rollout, cut traffic, or toggle flag per severity | Traffic weights and action timestamps |
| 2. Preserve | Capture artifacts, Pods, logs, traces, metrics, configs, migration state | Evidence inventory and hashes |
| 3. Decide | Evaluate rollback compatibility, data state, and side effects | Owned rollback/roll-forward decision |
| 4. Recover | Execute rollback or release hotfix via change process | New Deployment revision/digest |
| 5. Block | Block faulty digest/release and halt retries/auto-promotion | Release catalog/pipeline/GitOps state |
| 6. Verify | Check SLOs, health, routing, data, and queues | Metrics, smoke tests, reconciliation |
| 7. Communicate | Update incident/release/data status per audience | Status updates and next update time |
| 8. Monitor | Observe full window, regions, and related workflows | Monitoring evidence |
| 9. Close | Archive timeline, chain of custody, and decisions | Complete incident record |
| 10. Prevent | Add regression tests, policies, alerts, and owned actions | Post-incident action items |

### 12.1. Criteria to lift a release block

Never lift a block simply because traffic stabilized. At minimum require:

- Root cause or risk scope understood well enough to decide.
- Faulty artifact clearly distinguished from fixed artifact.
- Mandatory tests and business invariant checks pass on the new digest.
- Migration/schema/data compatibility verified.
- Quality gates and telemetry operational.
- Authorized owner/approver sign-off.
- Pipelines/GitOps no longer reference the old artifact erroneously.
- Next-step rollback/roll-forward plan ready.

If re-testing the faulty artifact is needed to reproduce the bug, do so only in an isolated environment without production promotion access and using safe data.

## 13. Checklist for evidence, release blocks, and communications

### Evidence preservation

- [ ] Incident ID, release ID, and UTC timeline recorded.
- [ ] Application version, image digest, commit, build, and pipeline run recorded.
- [ ] Rollout revision, Pod UIDs, container status, and traffic routing captured.
- [ ] Log/trace/metric queries, time ranges, and sampling policies saved.
- [ ] Config/flag/chart/migration revisions saved without exposing secrets.
- [ ] Related data, queues, and side effects reconciled.
- [ ] Source, collector, timestamp, owner, and hash recorded for integrity-critical evidence.
- [ ] Originals secured under access control with redacted copies for sharing.

### Preventing redeployment

- [ ] Blocked by immutable image digest/build identity.
- [ ] Affected release/commit/config revisions explicitly documented.
- [ ] Pipeline retries/auto-promotion paused appropriately.
- [ ] Progressive delivery controllers verified not to auto-resume.
- [ ] GitOps desired state fixed to prevent redeploying the faulty version.
- [ ] Faulty artifact quarantined; evidence not deleted reflexively.
- [ ] Only the new hotfix digest allowlisted after passing tests/gates.
- [ ] Owner, review deadline, and unblock criteria recorded.

### Communications and closure

- [ ] Single canonical status source and designated updater established.
- [ ] Incident status, release status, and data reconciliation status tracked separately.
- [ ] Updates state confirmed impact, mitigation, workarounds, and next update time.
- [ ] Facts, hypotheses, and unknowns labeled; no ungrounded ETAs.
- [ ] Secrets/PII redacted; security/legal processes followed when applicable.
- [ ] SLOs, business invariants, and side effects verified prior to Resolved.
- [ ] Decisions, evidence links, and owned action items archived.

## 14. Practice exercises

### Exercise 1 — Selecting pre-rollback evidence

Canary 2.8.1 raises 5xx on `POST /orders`. The team can roll back immediately, after which candidate Pods will be deleted. List the minimum evidence to capture and explain priority order.

**Hint:** Record release ID/version/image digest, traffic weight, and timestamps; save error/latency/request volume metrics, error/slow traces, and logs by trace ID; snapshot Pods/containers/ReplicaSets/events, configs/flags, and migration state. Then contain/roll back without delay if impact is severe. Append pipeline/test reports and data reconciliation once service stabilizes.

### Exercise 2 — Blocking GitOps redeployment

The team rolled back the live Deployment using `kubectl rollout undo`, yet the GitOps repository still specifies the faulty candidate digest. What can happen when the controller syncs again? List steps to prevent redeployment.

**Hint:** The controller can reconcile the live cluster back to the faulty digest. Fix desired state via a reviewed commit, pause promotion/sync appropriately, verify the safe image digest, and re-enable auto-sync only once the faulty release is removed from desired state or policy-blocked.

### Exercise 3 — Rollback or roll-forward?

Candidate wrote data under a new schema; a migration dropped a column required by the old version. Candidate traffic is failing. Propose containment and recovery decisions.

**Hint:** Stop traffic/faulty feature paths, preserve evidence and data state. Never roll back code blindly if the old version cannot read the schema. Consider a forward fix/adapter or RPO-guided restore; reconcile side effects before reopening traffic.

### Exercise 4 — Writing a status update

A subset of users cannot create orders. The team reduced Canary to 0%, error rate is returning to baseline, yet payments are still unreconciled. Write a Monitoring update covering impact, mitigation, data status, and next update.

**Hint:** State the affected capability and confirmed scope; note the candidate was removed from traffic; state service metrics are recovering; note payment reconciliation is ongoing; give the next update time without declaring Resolved or promising an ETA.

### Exercise 5 — Criteria to lift a block

Artifact digest `sha256:abc...` was blocked after an incident. The team created a hotfix with a new digest whose unit tests pass, yet integration tests were skipped and business reconciliation is incomplete. Should the block be lifted / promoted? What extra evidence is needed?

**Hint:** Do not promote while mandatory integration tests lack results and critical business reconciliation is incomplete. Rerun tests against the exact digest, verify migration/contract compatibility and business invariants, check telemetry/quality gates, obtain approver sign-off, and record audit. Keep the faulty digest blocked.

## Key takeaways

- Restoring traffic does not finish an incident; preserve evidence and verify data/side effects.
- Record image digests, release/build IDs, commits, configs, migrations, and rollout revisions; tags alone do not identify immutable artifacts.
- Capture logs, traces, metrics, Pod events, and routing before runtime state vanishes, without delaying urgent containment.
- Protect integrity via provenance, UTC timestamps, hashes, access audits, retention, and proper chain of custody.
- Block by immutable artifact identity; pause retries/auto-promotion and update GitOps desired state so controllers do not redeploy faulty releases.
- Quarantine faulty artifacts for investigation; allow only hotfixes with new digests after tests and gates pass.
- Code rollback does not automatically reverse databases, messages, or side effects; when data is incompatible, consider controlled roll-forward/adapter/restore.
- Status updates must cover confirmed impact, mitigation, data status, and next update time; separate facts from hypotheses and avoid ungrounded ETAs.
- Lift release blocks only with clear technical, business, compatibility, and approval evidence.
