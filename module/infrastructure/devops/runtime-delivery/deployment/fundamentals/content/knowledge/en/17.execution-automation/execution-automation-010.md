# Structured Logging and Execution Evidence for Every Run

CI/CD pipelines and automated deployment tools generate many execution runs: building artifacts, running tests, changing configuration, applying migrations, rolling out workloads, checking health, or rolling back. When a step fails, the team needs to know precisely which run executed, which person or system triggered it, which inputs were used, which actions occurred, and how outcomes were verified.

If only a block of plain text logs or a final status such as `success`/`failed` is stored, investigation often lacks key context. Two runs of the same pipeline may use different commits, artifacts, config revisions, environments, or permissions. Structured logs and execution evidence attached to each run enable tracing those differences, supporting operations, auditing, and process improvement.

**Structured logging** records events with consistent data fields that can be queried and correlated rather than free-form text lines. **Execution evidence** is verifiable data and documentation proving a step ran with specific inputs and achieved specific outcomes. Evidence may include logs, test reports, artifact digests, deployment records, approvals, metric snapshots, or post-release check results.

## 1. Why Every Execution Run Needs a Distinct Identifier

A pipeline can run multiple times on the same commit. One run can spawn multiple jobs, and each job has multiple steps. If logs only record the pipeline name, teams struggle to distinguish which run deployed to staging, which was cancelled, and which updated production.

Each execution run should have a unique, non-reused `execution_id`. Child jobs and steps must maintain links to that execution. For a release, also link a `release_id` or `deployment_id` to connect related build, test, deploy, and rollback runs.

Common identifiers:

| Identifier | Scope | Purpose |
|---|---|---|
| `execution_id` | One workflow/pipeline run | Retrieve all activities within the run |
| `run_attempt` | One attempt of the same run or job | Distinguish retries from the initial run |
| `job_id` | One job within an execution | Group logs and results of a work unit |
| `step_id` | One step within a job | Pinpoint exact action that succeeded or failed |
| `release_id` | One logical release | Link builds, approvals, rollouts, and verification |
| `deployment_id` | One application to a target environment | Identify environment, scope, and deployment status |
| `artifact_digest` | Immutable artifact content | Prove which exact artifact was deployed |
| `trace_id` / `span_id` | One distributed processing flow | Correlate logs with traces across services |

Do not overload a single identifier for every purpose. `execution_id` answers “which run,” `deployment_id` answers “which deployment application,” and `trace_id` answers “which activities belong to the same distributed flow.” Link them via metadata.

## 2. Core Fields of a Structured Log

A log record should have a stable schema, explicit data types, and consistent field names across workflows. JSON is a common format because most log collectors can parse it directly.

Fields typically needed:

| Field | Meaning | Example |
|---|---|---|
| `timestamp` | Event time, preferring UTC and standard formatting | `2026-12-02T09:15:30.125Z` |
| `level` | Event severity | `INFO`, `WARN`, `ERROR` |
| `event_name` | Stable event name | `deployment.health_check.completed` |
| `message` | Short human-readable description | `Production readiness checks passed` |
| `execution_id` | ID of the execution run | `run-8421` |
| `job_id` / `step_id` | Job and step emitting the event | `deploy-prod` / `switch-traffic` |
| `service` | Associated service | `orders-api` |
| `environment` | Target or source environment | `production` |
| `status` | Outcome using a stable enum | `started`, `succeeded`, `failed` |
| `duration_ms` | Execution duration | `1840` |
| `actor` | Initiating user or service account | `release-bot` |
| `source_revision` | Selected commit/tag | `a1b2c3d` |
| `artifact_digest` | Artifact digest | `sha256:...` |
| `config_revision` | Configuration version | `orders-prod-r18` |
| `trace_id` | Link to trace if present | `4bf92f...` |

Example JSON event:

```json
{
  "timestamp": "2026-12-02T09:15:30.125Z",
  "level": "INFO",
  "event_name": "deployment.health_check.completed",
  "message": "Production readiness checks passed",
  "execution_id": "run-8421",
  "job_id": "deploy-prod",
  "step_id": "verify-readiness",
  "service": "orders-api",
  "environment": "production",
  "status": "succeeded",
  "duration_ms": 1840,
  "actor": "release-bot",
  "source_revision": "a1b2c3d",
  "artifact_digest": "sha256:example-digest",
  "config_revision": "orders-prod-r18"
}
```

The digest value in the example illustrates format only. Real systems must log the full digest returned by the registry or build system. Never fabricate digests or rely on mutable tags as sole proof of artifact content.

## 3. Designing Stable Event Names and Log Schemas

Structured logs are only useful when systems share the same meaning for the same fields. If pipeline A uses `runId`, pipeline B uses `execution`, and pipeline C embeds the ID in free-form text, cross-system queries become difficult and error-prone.

Standardize on:

- Consistent field naming convention, such as `snake_case`.
- ISO 8601 UTC timestamps; never mix local timestamps lacking timezones.
- Stable string-formatted IDs; never embed secrets or personal data in IDs.
- Controlled enum values for `status` and `level` rather than dozens of variations for the same state.
- `event_name` describing the action that occurred rather than repeating free-form messages.
- Numeric types for numbers; explicit units for durations, such as `duration_ms`.
- Optional fields may be omitted; never change field types between releases.
- Log schema changes must remain compatible with active parsers, dashboards, and alerts.

Event names can follow a `domain.action.result` pattern, such as `artifact.publish.succeeded`, `deployment.rollout.started`, `deployment.rollback.completed`, or `approval.granted`. Keep the event catalog concise and owned to prevent individual scripts from inventing ad-hoc names.

Do not dump all raw input data into logs just for troubleshooting convenience. Log the fields needed to identify the action and link to controlled artifact/evidence storage.

## 4. Linking Logs to Executions, Releases, and Deployments

One CI/CD run may build an artifact and finish; a deployment run may later trigger from a previously built artifact. Hence, linking only by the deploy pipeline's run ID is insufficient to trace artifact provenance.

A typical linkage chain:

1. **Source revision:** selected commit or tag.
2. **Build execution:** run that produced the artifact.
3. **Artifact identity:** package/image and immutable digest.
4. **Test execution:** unit, integration, security, and policy check results for that exact digest.
5. **Release record:** release decision and related approvals.
6. **Deployment execution:** application of the artifact to a specific environment.
7. **Post-deployment verification:** health checks, smoke tests, metrics, and business outcomes.
8. **Rollback or follow-up:** new execution linked to the release/deployment that triggered it.

```mermaid
flowchart TD
    A[Source revision] --> B[Build execution]
    B --> C[Artifact digest]
    C --> D[Test evidence]
    D --> E[Release approval]
    E --> F[Deployment execution]
    F --> G[Runtime verification]
    G --> H[Release record]
    F --> I[Rollback execution if needed]
    I --> H
```

When an artifact is promoted through staging to production, deployment records must reference the exact same digest. If production rebuilds from source instead of promoting the tested artifact, explicitly record that it is a different artifact and re-run required checks.

## 5. Recording Step States and Outcomes

Every critical step should emit start and finish events alongside queryable states. States must have clear definitions:

- `started`: step has begun.
- `succeeded`: step finished and output criteria passed.
- `failed`: step failed to finish or mandatory criteria did not pass.
- `skipped`: step did not run per workflow condition; record the reason.
- `cancelled`: stopped by human or system.
- `timed_out`: exceeded deadline.
- `waiting_approval`: awaiting approval or external condition.
- `retried`: new attempt started; maintain link to previous attempt.

Never record `succeeded` solely because a command returned exit code 0 if the step has post-verification conditions. For instance, a deploy command may finish while only part of the replicas are ready. States must reflect actual outcomes, such as `partially_succeeded` or `failed_verification` per defined enum.

For mutating operations, record before and after states at an appropriate level: desired/actual replica counts, before/after traffic weights, before/after migration versions, or processed record counts. Do not log full data payloads when counts, digests, or reference IDs suffice.

## 6. Recording Inputs, Outputs, and Tool Versions

To reproduce an execution, record not only code but also inputs affecting outcomes:

- Source revision, branch/tag, and working tree status if built from checkout.
- Artifact name, version, and digest.
- Config revision, manifest revision, and relevant feature flags.
- Environment, region, cluster, namespace, or resource scope.
- Versions of runners, deploy tools, compilers, container builders, and key actions/plugins.
- Non-sensitive run parameters, chosen rollout strategy, and verification thresholds.
- Service account/role identity that executed the operation.
- Applied policy bundle or rule version.

For sensitive inputs, log only secret reference names, versions, or authorized secret manager paths; never log secret values. If config values could contain sensitive details, log a config revision or safely designed hash instead of serializing the entire config into logs.

Tool versions matter when pipeline behavior shifts across runners or plugins. Running the same commit with two different deploy tool versions can yield different results. Evidence should identify the toolchain used without dumping every process environment variable.

## 7. Evidence by Deployment Step Type

Not every step needs the same type of evidence. Choose evidence that directly proves the condition the step must meet.

| Step | Appropriate Evidence | What It Proves |
|---|---|---|
| Build | Build logs, source revision, artifact digest, build metadata | From which source and toolchain the artifact was built |
| Test | Test reports, test case summaries, coverage, or relevant test results | Which test suite ran on which artifact/source and its result |
| Security scan | Scan reports, policy version, finding summaries | Under which rules the artifact was scanned and remaining findings |
| Approval | Approver person/role, timestamp, release/change reference | Who authorized the release and for what scope |
| Deploy | Deployment ID, target environment, artifact digest, config revision | Which artifact was applied where |
| Migration | Migration version, execution ID, checkpoints, validation results | Which data changes ran and post-migration state |
| Traffic switch | Routing revision, before/after weights, target health | How traffic shifted per plan |
| Health verification | Probe results, readiness counts, timestamps, endpoint/check names | Whether workloads met defined health criteria |
| Smoke/business tests | Test runs, case results, reference test data | Whether critical business flows work properly |
| Rollback | Rollback execution, prior artifact/config, reason, and outcome | Which recovery action occurred and subsequent state |

Evidence must link to the exact execution and artifact. A dashboard screenshot lacking timestamps or environments may not prove the state of the deployment under review.

## 8. Distinguishing Logs, Metrics, Traces, and Audit Records

Telemetry types complement each other without replacing one another:

- **Logs:** record discrete events, contextual details, and errors at a point in time.
- **Metrics:** measure counts or distributions over time, such as error rate, latency, restart count, and ready replica count.
- **Traces:** link spans across multiple components to follow a distributed request or flow.
- **Audit records:** capture accountability and control events, such as who approved, who changed policy, or who triggered a production deployment.
- **Artifacts/evidence files:** store detailed results such as test reports, scan reports, applied manifests, or verification summaries.

Logs might show when a rollout started, metrics show error rates spiking, traces pinpoint the service causing latency, and audit records show who approved. Relying only on logs makes trends hard to spot; relying only on metrics obscures which specific action caused a change.

## 9. Correlation IDs, Trace Context, and Timestamps

To connect events across tools, propagate correlation context throughout pipelines and runtime systems where appropriate.

Principles:

- Attach `execution_id` to runner, job, and step logs.
- Attach `release_id`/`deployment_id` to release-related events.
- For runtime requests, propagate standard trace context so services emit spans in the same trace.
- Log `trace_id` and `span_id` when available, without substituting them for execution IDs.
- Synchronize clocks across runners, nodes, and log ingestion services; record UTC timestamps.
- Retain both event occurrence time and ingestion time if analyzing ingest lag is needed.
- Never embed personal data, tokens, or secrets in correlation IDs.

When a job calls a deployment API, the API sends a request to an orchestrator, and the orchestrator emits events to a control plane, correlation IDs tie the pieces together. If external systems do not propagate context, record the request/operation reference ID returned by that system.

## 10. Protecting Secrets and Sensitive Data in Logs

Logs and evidence are often stored longer than the processes that generated them, shared across teams, and indexed for search. Consequently, logs can leak secrets if full environments, command lines, HTTP headers, or request bodies are logged.

Never log these values in regular logs:

- Passwords, API keys, access tokens, refresh tokens, private keys, or certificate private materials.
- Cookies, authorization headers, or session IDs usable for access.
- Connection strings containing credentials.
- Personal data, payment data, or sensitive business payloads unnecessary for investigation.
- Secret file contents or raw output from secret manager read commands.

Safeguards:

- Redact by field name and pattern before shipping logs to centralized storage.
- Prefer allowlists of permitted log fields rather than relying solely on denylists.
- Inject secrets via secret managers or secure mechanisms; avoid echoing environment variables.
- Restrict read access to logs and evidence by role, environment, and purpose.
- Enforce retention and deletion policies aligned with data classification.
- If a secret leaks into logs, treat it as a credential incident: restrict access, assess scope, rotate/revoke, and purge copies per procedure.

Partial token masking can still leak enough material to abuse in some cases. The safest approach is never logging secret values in the first place.

## 11. Retaining and Protecting Evidence Integrity

Evidence is valuable only when retrievable for the required duration and trustworthy against silent tampering.

A retention policy should define:

- Which evidence types to keep for builds, tests, deploys, approvals, and rollbacks.
- Retention periods by environment, risk level, and operational/audit requirements.
- Authoritative storage locations and linkage from release records.
- Read, write, delete permissions and access lifetimes.
- Handling of large artifacts/evidence, log indexes, and attachments.
- Legal/incident holds preserving evidence during investigations.

For critical evidence, use object storage with versioning, retention locks, or write-once policies where supported by platform and policy. Store file checksums/digests in release records to detect content tampering. A hash proves content matches the recorded digest; it does not by itself prove who created the file or whether initial inputs were valid—combine with identity, write controls, and audit logs.

Avoid storing every debug log indefinitely. Excessive data drives up costs, slows queries, and widens blast radius on unauthorized access. Tailor retention to evidentiary value and compliance obligations.

## 12. Building an Execution Evidence Bundle for a Release

An evidence bundle aggregates references and results for a release/deployment under a single identifier so operators or reviewers can inspect them.

A bundle may contain:

1. Release ID, deployment ID, and execution ID.
2. Source revision and artifact digest.
3. Build metadata and toolchain versions.
4. Test summaries and links to detailed reports.
5. Security/policy scan summaries and finding status.
6. Approval records and change references.
7. Environment, region, cluster, namespace, and config revision.
8. Applied deployment plan or manifest.
9. Migration records and data status, if applicable.
10. Rollout events, traffic switches, and health verification.
11. Metric/log/trace references during the post-deployment window.
12. Rollback plan, final state, and open follow-ups.

Bundles need not copy every file into one directory. A bundle can be a manifest listing URIs/references, digests, timestamps, and owners for each piece of evidence, avoiding massive data duplication while enabling single-point retrieval.

Condensed manifest example:

```json
{
  "release_id": "rel-orders-2026-12-02-04",
  "deployment_id": "prod-orders-042",
  "execution_id": "run-8421",
  "service": "orders-api",
  "environment": "production",
  "source_revision": "a1b2c3d",
  "artifact": {
    "name": "orders-api",
    "digest": "sha256:example-digest"
  },
  "config_revision": "orders-prod-r18",
  "result": "succeeded",
  "evidence": [
    {"type": "test-report", "ref": "evidence://run-8421/tests", "digest": "sha256:..."},
    {"type": "approval", "ref": "evidence://rel-orders-2026-12-02-04/approval"},
    {"type": "health-check", "ref": "evidence://prod-orders-042/health"}
  ]
}
```

Real manifests must conform to a defined schema, validate reference accessibility, and contain no credentials. `evidence://` here is a hypothetical URI for illustration, not a standard protocol.

## 13. Evidence for Approvals and High-Impact Operations

For production deployments, data changes, or hard-to-reverse actions, record approvals as traceable events.

Approval records should show:

- Who or which role approved.
- When it was approved and under which change/release.
- Approved scope: service, environment, artifact digest, and operation type.
- Attached conditions or exceptions.
- Which system recorded the decision and reference to the audit record.
- Whether the approval remains active or was revoked/expired.

Never log just `approved=true` without actor, timestamp, and scope. A staging approval does not automatically cover production; an approval for an old artifact digest must not count as approval for a new artifact.

For high-impact actions such as destructive migrations, resource deletions, traffic shifts, or financial transactions, record the preview/plan step, reviewer, preconditions prior to execution, and post-operation results. Evidence must demonstrate what actually executed, not merely what the plan intended.

## 14. Querying Logs to Investigate a Deployment

Structured logs allow filtering by identifiers instead of keyword searching across giant text blobs. Hypothetical query example:

```text
execution_id = "run-8421"
```

Or filtering errors for a deployment:

```text
deployment_id = "prod-orders-042"
AND level IN ["ERROR", "FATAL"]
```

Common investigative questions:

- Which run built the artifact currently running in production?
- Which test report was generated against that exact artifact digest?
- Who approved the release and for which environment?
- Which step started right before the rollout failed?
- How many replicas updated and how many remain on the old version?
- Which config revision was active at the time of failure?
- Which health check failed, from which endpoint, and during what window?
- Did a rollback run, using which artifact, and with what final state?

Build dashboards or saved queries for recurring questions, but avoid high-cardinality IDs as metric labels. Unique IDs belong in logs or traces; metrics should use bounded-cardinality labels like `service`, `environment`, `result`, and `release_phase`.

## 15. Integrating Logging and Evidence into Pipelines

Logging and evidence collection should be built into the workflow rather than performed manually post-release.

A pipeline can:

1. Generate an execution ID and record metadata about source revision, actor, trigger, and intended environment.
2. Emit start/finish events for every critical job and step.
3. After building, record the artifact digest and persist build metadata.
4. After testing/scanning, store reports, outcomes, and rule set versions.
5. Before production, record approval records bound to the release and artifact digest.
6. During deployment, log targets, config revisions, rollout phases, and actual states.
7. Post-deployment, persist health checks, smoke tests, metric references, and business outcomes.
8. Create or update the evidence manifest with final status.
9. On rollback, create a dedicated execution record linked to the triggering deployment.

Pseudocode example:

```text
execution = create_execution_record(
    service = "orders-api",
    source_revision = commit,
    actor = triggering_identity
)

emit_event("pipeline.started", execution_id = execution.id)

artifact = build_and_publish()
record_evidence("artifact", digest = artifact.digest)

test_result = run_tests(artifact.digest)
record_evidence("test-report", ref = test_result.report_ref)
require(test_result.passed)

approval = require_production_approval(artifact.digest)
record_evidence("approval", ref = approval.audit_ref)

deployment = deploy(artifact.digest, environment = "production")
record_evidence("deployment", ref = deployment.record_ref)

verification = verify_runtime(deployment.id)
record_evidence("verification", ref = verification.report_ref)

finalize_execution(status = verification.status)
```

This pseudocode illustrates sequence, not a concrete API. Real pipelines must handle retries, timeouts, cancellations, and cases where a step mutates external state before the runner disconnects. For non-idempotent steps, use operation IDs or query target state before retrying.

## 16. Common Pitfalls

- **Logging only free-form text:** hard to filter by execution, release, artifact, or environment.
- **Lacking unique execution IDs:** logs from multiple runs mix together and prevent reconstructing sequences.
- **Recording only artifact tags:** tags can move; missing digests prevent confirming exactly what deployed.
- **Marking success too early:** deploy command finished yet health checks or business flows have not passed.
- **Failing to link builds to deployments:** impossible to trace which commit and build produced the production artifact.
- **Dumping entire environments or command outputs:** risks exposing tokens, passwords, and personal data.
- **Using unique IDs as metric labels:** causes high cardinality and strains metric backends.
- **Saving only dashboard screenshots:** lacks verifiable queries, timestamps, environments, and data sources.
- **Scattering evidence without a manifest:** reviewers hunt manually and easily miss proof.
- **Allowing un-audited edits or deletions of evidence:** undermines trust in execution records.
- **Omitting retry/attempt tracking:** hard to tell failed first attempts from successful retries.
- **Omitting partial states:** hides that some replicas, migration batches, or traffic phases completed.

## 17. Checklist for Execution Logs and Evidence

**Identifiers and Context**

- [ ] Every execution has a unique ID linked to jobs/steps.
- [ ] Release/deployment IDs connect builds, tests, approvals, deploys, and rollbacks.
- [ ] Source revision, artifact digest, config revision, and actual environment are captured.
- [ ] Actor, trigger, and toolchain versions are appropriately recorded.

**Log Quality**

- [ ] Logs follow a stable schema, UTC timestamps, and consistent event names.
- [ ] `status`, `level`, `duration`, and outcomes have explicit data types.
- [ ] Retries, timeouts, cancellations, and partial successes are distinguished.
- [ ] Correlation/trace context is propagated where appropriate.
- [ ] No secrets or unnecessary sensitive data are logged.

**Evidence and Integrity**

- [ ] Each step type produces evidence matching its completion criteria.
- [ ] Test/scan reports bind to the exact artifact digest and policy version.
- [ ] Approvals bind to actor, timestamp, scope, and specific artifact.
- [ ] Deployment records reflect actual targets and states.
- [ ] Evidence is stored in authoritative locations with proper permissions and retention.
- [ ] Digests/checksums or integrity protections exist for critical files.
- [ ] Evidence manifests enable retrieving an entire release from one entry point.

**Operations and Investigation**

- [ ] Queries exist to retrieve all logs by execution/deployment ID.
- [ ] Failed steps and side-effecting steps can be pinpointed.
- [ ] Correlated logs/metrics/traces cover pre- and post-deploy windows.
- [ ] Rollbacks have separate execution records linked to the original deployment.
- [ ] Procedures exist for handling missing, corrupted, or secret-leaking logs/evidence.

A reliable automation workflow must leave a queryable, verifiable trail for every execution. When identifiers, log schemas, artifact digests, approvals, and verification outcomes are linked end-to-end, teams know precisely what occurred, can reconstruct release state, and make operational decisions grounded in evidence rather than guesswork.
