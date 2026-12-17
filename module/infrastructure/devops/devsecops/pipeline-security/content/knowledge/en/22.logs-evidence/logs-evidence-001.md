# Minimum Information on Triggering Actor, Code Source, Permissions, and Outcome

Pipeline logs only have audit value when a reader can answer four basic questions: **which actor or workload triggered the run**, **which code source and revision the request came from**, **what permissions that principal held at execution time**, and **what the pipeline actually did and how it ended**. A log line merely stating `build succeeded` or a committer's name is insufficient to prove the origin, authorization, or outcome of a run.

In `DEVSECOPS_PIPELINE_SECURITY`, each run requires a minimum event record that can be linked across SCM, the identity provider, the CI runner, the artifact registry, the security gate, and the deployment controller. The record must distinguish the initiator from the execution account, commit metadata from an authenticated identity, requested permissions from effective permissions, and job status from the security decision. Record enough data for investigation, but do not log tokens, secrets, or unnecessary personal data.

## 1. Four Mandatory Information Groups

A pipeline audit record should contain four core data groups:

| Group | Question to answer | Key fields |
|---|---|---|
| Triggering actor | Who or which system initiated the event? | Actor ID, actor type, provider, event ID, initiator, and approver if any |
| Code source | Which code and workflow were used? | Repository ID, commit SHA, ref, pull request/merge request, workflow revision |
| Permissions | By what mechanism was the action allowed and what are the effective permissions? | Workload identity, token/session reference, permission scope, authorization decision, policy version |
| Outcome | What did the job run and produce? | Run/job/attempt ID, runner ID, start/end, status, exit code, artifact digest, gate decision |

These groups must be tied to the same `run_id` or `correlation_id`. If each system uses its own ID, the record needs to store mappings between IDs so queries can trace from an SCM event to the corresponding job, artifact, and deployment.

## 2. Distinguishing Initiator, Approver, and Execution Principal

A pipeline may be initiated by a user but execute under a workload identity. For example, a release engineer clicks the deploy button; the CI platform authenticates that person; then the job assumes a temporary role to call the deployment API. These three identities have different meanings and should not be collapsed into a single `user` field.

They should be recorded separately:

- **Initiator:** the person or system that created the initial request.
- **Approver:** the person or policy authority that approved the action if required by the workflow.
- **Authenticated caller:** the principal verified by SCM/CI/API at the event ingestion boundary.
- **Effective principal:** the identity actually used to access resources or call APIs.
- **Runner identity:** the machine/agent executing the job, including runner ID and trust pool.
- **Delegator/delegate:** the delegation relationship if pipeline A triggers pipeline B or assumes a role.

Do not use the commit author name, commit email, or a self-asserted `actor` field from a payload as the sole proof of the initiator. Those fields can be self-declared by the committer. Audit identity must come from an identity provider or an authenticated platform audit event.

## 3. Standardizing Actor Types

Actors should have explicit types so querying systems do not confuse human users with automation:

| `actor_type` | Examples | Identifying information to store |
|---|---|---|
| `human` | Developer, release operator, approver | Stable user ID, identity provider, tenant/org |
| `service_account` | Bot managing releases or repositories | Service principal ID, owner team, purpose |
| `workload` | CI job using OIDC or managed identity | Issuer, subject, audience, workflow/repository claims |
| `webhook_provider` | SCM sending push/pull request events | Provider ID, installation/app ID, delivery ID |
| `scheduler` | Cron or pipeline schedule | Schedule ID, owning project, configured job |
| `deployment_controller` | GitOps or release controller | Controller identity, cluster/account, and policy scope |
| `system` | Platform event or automated retry | Service/component ID and event source |

Do not use display names as primary keys. Display names can change or collide; keep stable IDs and provider details for lookup. If a system does not provide a stable ID, document the limitation clearly and use a scoped reference, such as tenant + subject.

## 4. Trigger Event Information

Each run should explicitly record what caused the pipeline to start:

- `trigger_type`: push, pull request, merge, tag, release, schedule, manual dispatch, webhook, or upstream pipeline.
- `event_id`/`delivery_id`: unique identifier of the source event if provided by the provider.
- `event_action`: opened, synchronize, merged, published, or the corresponding action.
- `event_time`: timestamp when the provider generated the event.
- `received_time`: timestamp when the CI receiver received the event.
- `accepted_time`: timestamp when policy allowed enqueueing or starting processing.
- `trigger_source`: SCM provider, scheduler, upstream pipeline, or integrated system.
- `requested_target`: requested pipeline/project/environment before authorization decides.
- `idempotency_key`: key preventing duplicate action creation if supported by the system.

Keep the event timestamp separate from the system receive/ingest timestamp. Webhooks may arrive late, be retried, or arrive out of order; having only one timestamp makes timeline reconstruction difficult.

## 5. Identifying Code Sources with Stable IDs

Repository names can change, be transferred between organizations, or collide across hosts. The record should store the provider-assigned ID alongside a human-readable name:

- SCM provider/host, organization, or namespace.
- Numeric or immutable repository/project ID assigned by the provider.
- Normalized canonical repository URL without credentials.
- Repository name at runtime for human readability.
- Source ref: branch, tag, or pull request ref.
- Full commit SHA, unabbreviated when used as an evidence identifier.
- Merge commit or synthetic merge revision if CI builds from a merge result.
- Pull request/merge request ID and source/target branches where applicable.

Do not log clone URLs containing embedded tokens or credentials. Repository URLs must have sensitive userinfo/query parameters stripped before storage.

## 6. Recording the Commit and Ref Matching What Was Actually Built

A workflow may build a branch commit, a synthetic merge commit, a tag, or a source snapshot. Logging `branch=main` without a commit SHA is insufficient to reproduce the build.

You should store:

- `source_commit`: the commit SHA actually used during checkout.
- `source_ref`: the triggering ref or resolved ref.
- `target_ref`: the target branch/tag of a pull request, if any.
- `merge_commit`: the merge/synthetic merge commit built if different from the source commit.
- `checkout_depth` or shallow clone status if it affects provenance.
- Submodule commits and LFS object references when they are build inputs.
- Source snapshot digest if the build system creates a separate source archive.

Do not assume the commit in the webhook is the commit that was built. CI may check out a merge ref or resolve the ref at a different point in time. Record both the event reference and the actual checkout revision.

## 7. Recording Workflow Source and Revision

Application source code and workflow definitions are two separate inputs. A pull request may build new source code using a workflow fetched from a trusted branch, or run a candidate workflow inside the pull request itself. The record needs to indicate which workflow controlled the job.

Fields to include:

- Workflow file/path or pipeline definition ID.
- Workflow repository/project if the workflow resides elsewhere.
- Executed workflow commit/revision.
- Referenced reusable workflows, templates, or composite actions.
- Action/plugin/tool versions and commit SHAs/digests when available.
- Pipeline configuration/profile and policy version.
- Workflow trust mode: protected revision, pull request candidate, or centrally managed.

Do not record only a workflow name like `release.yml`; the same filename can have different contents across commits. If a reusable workflow comes from another repository, store its source identity and revision.

## 8. Recording Effective Permissions, Not Just Role Names

A role name such as `deploy-role` or `ci-bot` does not reveal actual permissions at runtime. Policies or attachments can change; a role may be assumed with a session policy; a token may carry a specific scope.

The permissions record should describe:

- Authenticated principal/workload identity.
- Issuer, audience, subject, and relevant claims if using OIDC.
- Assumed role/service account and session ID/reference.
- Effective permission scope or capabilities needed to understand the action.
- Target account/project/cluster/namespace/environment.
- Requested permissions and granted permissions, if distinguishable.
- Authorization result: allow, deny, partial, not evaluated, or unknown.
- Policy/ruleset revision that produced the decision.
- Session start/expiry or token lifetime metadata.

There is no need to log full access tokens, credentials, or policy documents that could contain secrets. You can log a permission summary, policy ID/version, and a link/reference to a controlled audit system. For broad permissions, store a normalized snapshot or hash of the effective policy state per procedure.

## 9. Distinguishing Requested Permissions from Granted Permissions

A job may request `write` permission while platform policy only grants `read`; or a job may be granted a broader role due to organization configuration. Logging only the requested scope misleads reviewers about the permissions the process actually held.

Store separately:

| Field | Meaning |
|---|---|
| `requested_permissions` | Permissions declared as needed by the workflow/job |
| `granted_permissions` | Permissions actually received by the token/session or principal |
| `effective_permissions` | Permissions after applying roles, policies, conditions, and session restrictions |
| `authorization_decision` | Decision for a specific action on a target |
| `authorization_policy` | Policy ID/revision or ruleset that produced the decision |

If the platform does not provide an effective permission snapshot, explicitly record which fields are unavailable and retain an audit reference for investigation. Do not infer actual permissions solely from the workflow file.

## 10. Recording Authorization Decisions

Each sensitive action should have its own authorization event rather than recording only a single authentication at the start of the pipeline. For example, a pipeline might be allowed to build but not allowed to sign or deploy.

An authorization record should include:

- Actor/effective principal.
- Requested action, such as `artifact.push`, `artifact.sign`, `environment.deploy`.
- Specific resource/target.
- Policy ID and revision.
- Decision: allow, deny, require_approval, not_applicable, or unknown.
- Safely shareable reason code/rule ID.
- Approval/change reference if the decision depends on approval.
- Event/request ID and timestamp.

Do not log reasons containing secrets or unnecessary sensitive information. For denials, still log the event; rejected requests can be critical for detecting privilege escalation attempts.

## 11. Recording Approvals and Separation of Duties

If a release/deploy requires approval, the record must link the approval to the exact artifact and target. An `approved=true` field in a payload does not prove who approved it.

Store:

- Approval ID and source system.
- Approver ID/type and role at the time of approval.
- Timestamps of request, approval, rejection, or revocation.
- Change/ticket reference.
- Approved artifact digest/source revision.
- Approved environment/target.
- Policy requiring approval and the required number of approvers.
- Whether separation of duties was satisfied.

If the artifact digest or target changes after approval, record that the prior approval is no longer valid and store the new approval. Do not carry over staging approvals to production if policy requires separate approvals.

## 12. Pipeline and Job Execution Information

To reconstruct a run, you need to identify the run, job, attempt, and execution machine:

- CI provider/instance and project ID.
- Pipeline/run ID, job ID, step/task ID, and attempt number.
- Parent/upstream run ID if triggered from another pipeline.
- Runner/agent ID, pool/group, host/instance ID, and runner image/version.
- Workflow/job name and stage.
- Start/end timestamps, queue duration, and execution duration.
- Retries, cancellations, timeouts, and dependency status.
- Workspace/cache identity or reference if relevant to trust boundaries.

Do not store a full environment dump to describe execution context. Record non-sensitive variables that influence decisions, and store references to secret/config versions instead of values.

## 13. Distinguishing Job Status from Security Outcomes

A succeeded job does not mean the security gate passed. Conversely, a job may exit non-zero because findings were detected while the scanner still completed and produced a valid report.

Record two layers separately:

| Field | Example values | Meaning |
|---|---|---|
| `execution_status` | succeeded, failed, cancelled, timed_out, partial, skipped | Execution state of the job/pipeline |
| `security_decision` | allow, deny, hold, allow_with_exception, unknown | Policy decision on the artifact/action |
| `scan_status` | completed, partial, failed, no_target, invalid_report | Status of the scanner and evidence |
| `release_status` | candidate, published, quarantined, promoted, revoked | Lifecycle state of the artifact |
| `deployment_status` | requested, accepted, running, verified, failed, rolled_back | Deployment state |

Do not use a single `status=success` field to replace all the states above. If a job succeeds while the policy decision is `deny`, the pipeline must clearly reflect that the build finished but the artifact is not permitted to be published/deployed.

## 14. Recording Exit Codes and Investigable Errors

Exit codes help show how a step terminated, but they do not describe the cause on their own. Record the raw exit code alongside normalized status, tool name/version, and error code.

Information to include:

- `exit_code` and signal/cancellation reason if any.
- Failed step/job.
- Error category: source, authentication, authorization, network, scanner, artifact, policy, or deployment.
- Error code from provider/tool and redacted message.
- Retry count and attempt IDs.
- Timeout threshold and actual duration.
- Report/log reference.

Do not log tokens, secrets, private keys, full commands containing credentials, or sensitive request bodies. If raw logs must be retained for investigation, protect them in a separate evidence store and generate a redacted view for display.

## 15. Linking Artifacts and Outputs to the Run

Build outputs need to be tied to the exact source, workflow, and run. For container/package artifacts, the digest is a more important identifier than the tag.

The record should include:

- Artifact type, registry/repository, and immutable digest.
- Display tag/version, without using the tag as the sole identifier.
- Producer run/job ID and builder identity.
- Source commit and workflow revision.
- SBOM/report/signature/provenance references.
- Scan status and security decision.
- Upload/publish time and registry event ID.
- Promotion/deployment target if any.

If a run produces multiple artifacts, store each artifact in a separate list entry. Do not record a single shared digest for all outputs. If downstream steps transform an artifact, record the input digest, output digest, transform job identity, and linked provenance.

## 16. Time and Event Ordering

For accurate investigation, timestamps need both timezone and source. Pipelines, SCM, identity providers, registries, and cloud control planes may have different clocks or ingest logs with latency.

Practices:

- Normalize stored timestamps to UTC in ISO 8601 format.
- Keep source timestamps and ingest timestamps separate.
- Record event time, receive time, processing time, and completion time where meaningful.
- Synchronize runner/host clocks via a managed time source.
- Record clock skew or timestamp quality if the source is untrusted.
- Use event IDs, request IDs, and resource versions to supplement ordering.
- Do not infer absolute ordering solely from timestamps when clock skew or late-arriving events exist.

## 17. Correlation IDs Across the Pipeline

A single pipeline may spawn multiple jobs, call multiple services, and deploy through multiple controllers. Correlation IDs connect records without relying on names or proximate timestamps.

Design:

- Generate a `correlation_id` upon receiving a valid trigger.
- Attach `parent_event_id` or `parent_run_id` when an upstream exists.
- Propagate correlation context across APIs/queues via schema-defined fields.
- Give each downstream run/job its own ID and a reference to its parent.
- Have registries, signing services, and deployment controllers store the correlation ID or ID mapping.
- Do not let untrusted payloads overwrite the system's correlation ID.
- If a target system generates its own trace ID, store a mapping between IDs.

A correlation ID is not a credential and must not be used as an authorization mechanism. It only supports traceability; knowing the ID must not grant permission to read logs or call APIs.

## 18. Example Minimal Pipeline Event Schema

The JSON example below illustrates a run triggered by a pull request, built on a specific commit, and completed with a security gate allow decision:

```json
{
  "schema_version": "1.0",
  "event_type": "pipeline.run.completed",
  "event_id": "evt-<unique-id>",
  "correlation_id": "corr-<unique-id>",
  "timestamps": {
    "event_time": "2026-12-14T10:00:00Z",
    "received_at": "2026-12-14T10:00:02Z",
    "started_at": "2026-12-14T10:00:05Z",
    "finished_at": "2026-12-14T10:04:30Z"
  },
  "actor": {
    "initiator": {
      "type": "human",
      "id": "idp:user-123",
      "provider": "corp-idp"
    },
    "authenticated_caller": {
      "type": "scm_webhook",
      "id": "scm-app-17",
      "delivery_id": "delivery-<id>"
    },
    "effective_principal": {
      "type": "workload",
      "issuer": "https://ci.example.internal",
      "subject": "repo:team/service-api:workflow:ci.yml",
      "audience": "artifact-registry"
    }
  },
  "source": {
    "provider": "scm.example.internal",
    "repository_id": "repo-4821",
    "repository": "team/service-api",
    "event_type": "pull_request",
    "ref": "refs/pull/81/merge",
    "source_commit": "<full-commit-sha>",
    "workflow_path": ".ci/pipeline.yml",
    "workflow_revision": "<workflow-commit-sha>"
  },
  "authorization": {
    "requested_permissions": ["contents:read"],
    "granted_permissions": ["contents:read"],
    "decision": "allow",
    "policy_id": "ci-pr-policy",
    "policy_revision": "v12"
  },
  "execution": {
    "provider": "ci.example.internal",
    "run_id": "run-9912",
    "job_id": "job-9912-build",
    "attempt": 1,
    "runner_id": "runner-ephemeral-51",
    "status": "succeeded",
    "exit_code": 0
  },
  "artifacts": [
    {
      "type": "container-image",
      "repository": "registry.example.internal/team/service-api",
      "digest": "sha256:<full-artifact-digest>",
      "provenance_ref": "attestation://run-9912"
    }
  ],
  "security": {
    "scan_status": "completed",
    "finding_count": 0,
    "decision": "allow",
    "policy_revision": "release-policy-v8"
  }
}
```

IDs, hosts, digests, and timestamps are illustrative placeholders, not real data. A production schema must define data types, required fields, representations of missing values, and size limits. Do not allow a job to self-report `granted_permissions` or `decision` without evidence from the control plane/policy engine; adapters must obtain them from authoritative sources.

## 19. Example Record When Authorization Is Denied

Denied events also need to be recorded to verify trust boundary enforcement:

```json
{
  "schema_version": "1.0",
  "event_type": "pipeline.trigger.denied",
  "event_id": "evt-<unique-id>",
  "correlation_id": "corr-<unique-id>",
  "actor": {
    "type": "workload",
    "id": "repo:team/sandbox:workflow:test.yml"
  },
  "source": {
    "repository_id": "repo-991",
    "ref": "refs/heads/feature/test"
  },
  "request": {
    "action": "environment.deploy",
    "target": "production/service-api"
  },
  "authorization": {
    "decision": "deny",
    "reason_code": "SOURCE_NOT_ALLOWED_FOR_TARGET",
    "policy_id": "production-deploy-policy",
    "policy_revision": "v8"
  },
  "execution": {
    "status": "not_started"
  }
}
```

Do not log secrets or full token claims if they contain sensitive data. This record must distinguish `not_started` from `failed`: the pipeline did not run because policy denied it, not due to an execution error.

## 20. Identifying Authoritative Sources per Field

One system should not self-attest its entire record. Choose authoritative sources by data type:

| Field | Preferred source |
|---|---|
| Initiator/authenticated user | SCM/CI identity audit or identity provider |
| Webhook provider/delivery ID | Webhook receiver/provider metadata after verification |
| Repository ID, event, ref | Authenticated SCM API/audit event |
| Actual checkout commit | CI checkout step or source acquisition metadata |
| Workflow revision | CI platform or checked-out source repository revision |
| Effective permissions/session | CI token service, identity provider, cloud/IAM audit |
| Approval | Environment protection/change management system |
| Runner identity | CI control plane and host/cloud inventory |
| Job status/exit code | CI execution engine |
| Artifact digest | Registry/content store after upload and digest verification |
| Security decision | Authenticated policy engine/gate service |
| Deployment result | Deployment controller/control plane and runtime observation |

If a field is aggregated from multiple sources, store the source reference and confidence level. When a source lacks data, use `unknown` or `not_available` rather than filling in speculative values.

## 21. Cross-Checking Consistency Across Sources

An event can be spoofed or misrecorded at one layer. Cross-checking helps detect mismatches:

- Does the initiator in the CI run match the actor in the SCM event?
- Do the repository/ref in the webhook match the actual checkout?
- Does the commit in provenance match the commit recorded in the run?
- Does the workflow revision belong to a protected source or a PR candidate?
- Does the effective principal match the issued workload identity?
- Does the requested target match the target the deployment controller actually modified?
- Does the artifact digest in the run match the registry and runtime deployment?
- Does the security decision use the right report and policy revision?
- Do timestamps/IDs form a coherent sequence of events?

A mismatch is not always an attack: merge queues, generated merge commits, retries, or promotions can produce different IDs. However, there must be an explainable mapping. If it cannot be explained, maintain an `UNKNOWN` status and investigate before using the record as release evidence.

## 22. Protecting Log Integrity

Untrusted jobs must not be able to modify authoritative records or overwrite gate outcomes. Logs should be emitted by the CI control plane, trusted runner agent, policy service, or a collector with its own identity.

Measures:

- Separate job logs from audit events emitted by the control plane.
- Forward logs to a centralized system over authenticated transport.
- Restrict append/write permissions and separate delete/retention administration permissions.
- Use immutable retention/WORM or an equivalent mechanism for critical audit data.
- Attach event IDs, source IDs, and checksums/digests where appropriate.
- Sign records/batches or use authenticated transport to protect integrity.
- Audit log exports, access, retention changes, and deletions.
- Monitor log gaps, collector outages, and ingestion delays.

Hashes only prove data has not changed since the hash was computed. They do not prove the original log was not altered beforehand. You must trust the originating source and protect the forwarding path.

## 23. Not Logging Tokens, Secrets, or Sensitive Data into Records

Records must suffice to trace credentials without becoming a credential store. Avoid logging:

- Bearer tokens, PATs, full OIDC tokens, or refresh tokens.
- HMAC webhook secrets, private keys, passwords, cookies, or connection strings.
- Full environment dumps or request headers containing `Authorization`.
- Secret manager values or `.env` file contents.
- Source code or customer payloads unnecessary for audit.
- PII unrelated to the audit objective.

Substitute token IDs/fingerprints, issuer, audience, subject, session IDs, secret versions, or secret references. If a claim must be analyzed, store only the non-sensitive claims required by policy. Redaction must be tested; ideally, secrets never enter logs in the first place.

## 24. Minimizing Personal Data and Restricting Read Access

Triggering actor identities are personal data in many environments. Store only what is needed to verify accountability and trace events.

Practices:

- Prefer stable user IDs and identity providers over full names/emails when unnecessary.
- Do not store IP addresses, locations, or personal devices unless there is an explicit security purpose permitted by policy.
- Restrict log access by role to security, platform, audit, and service owners.
- Audit searches and exports of user data.
- Set retention according to purpose, regulations, and incident/legal hold requirements.
- Redact or pseudonymize data when used for analytics that do not need direct identities.
- Do not place logs containing identities/permissions on public dashboards.

Minimization must not destroy investigability. Define which fields are required, which are optional, and how to resolve identities through protected systems.

## 25. Standardizing Schemas and Versioning Events

Multiple teams inventing different field names and statuses makes data difficult to aggregate. Maintain schema versions, field definitions, and compatibility rules.

The schema should define:

- Event types and event versions.
- Required/optional fields and data types.
- Enums for actor type, trigger type, execution status, and security decision.
- Timestamp formats/timezones.
- Identifier formats and correlation fields.
- Rules for representing `unknown`, `null`, and `not_applicable`.
- Payload limits and prohibited sensitive data.
- Authoritative source for each field.
- Backward/forward compatibility policies.

When changing a schema, do not silently alter the meaning of existing fields. Release a new version, update parsers/consumers, and test events from both old and new producers during the transition period.

## 26. Distinguishing Unknown, Absent, and Not Applicable

Missing values have multiple causes and should not be collapsed into empty strings:

- `unknown`: the field is expected, but the source could not determine it.
- `not_available`: the authoritative source does not provide the field.
- `not_applicable`: the field does not apply based on trigger/job type and confirmed policy.
- `redacted`: a value existed but was removed for sensitivity.
- `null`: use only when the schema explicitly defines its meaning.

For example, a scheduled job may have no human initiator, so `initiator=not_applicable`, yet it must still have a scheduler identity. If a job was triggered by a user but the identity provider failed to return an ID, that is `unknown` and requires investigation; do not change it to `not_applicable` to make reports look complete.

## 27. Recording Status Across the Entire Pipeline Chain

A high-level run can contain multiple jobs and downstream runs. Recording only the final overall pipeline status hides which steps failed or were skipped.

Record per unit:

- Pipeline run: queued, running, succeeded, failed, cancelled, partial.
- Job/step: started, succeeded, failed, skipped, timed_out, cancelled.
- Scanner: completed, partial, failed, invalid_report, no_target.
- Gate: allow, deny, hold, allow_with_exception, unknown.
- Artifact: created, uploaded, verified, quarantined, published, revoked.
- Deployment: requested, accepted, running, verified, failed, rolled_back.

Each status needs a timestamp and producer identity. If an optional job is skipped, record the reason and the policy confirming it was not required. Do not turn skipped into succeeded in aggregate reports.

## 28. Recording Retries and Partial Actions

Retries can create multiple attempts for the same pipeline run. Retain attempt history to investigate actions that occurred in prior failed attempts.

Information to include:

- Attempt number and parent run/job ID.
- Timestamps for each attempt.
- Retry reason and the actor/policy allowing the retry.
- Exit code/status for each attempt.
- Artifact digest produced in each attempt.
- Side effects that occurred before failure.
- Credentials/sessions issued for each attempt.
- Which attempt was selected as authoritative and why.

Do not store only the final attempt. A failed deploy attempt may have created resources or granted roles before a retry succeeded. Record partial side effects and compensating actions.

## 29. Logging Security Gate Results and Exceptions

Security gates must record both findings and the policy decision. If a finding is waived by an exception, do not simply record `passed`.

The record should include:

- Scanner name/version and scan report reference.
- Target: commit, artifact digest, or resource snapshot.
- Scan execution status, coverage, and data freshness.
- Finding counts by severity/category.
- Policy ID/revision and threshold profile.
- Decision: allow, deny, hold, or allow_with_exception.
- Exception ID, approver, scope, and expiry if any.
- Reason code/rule ID and timestamp.

Do not place full reports or sensitive source snippets inside summary events. Store a reference to the report with appropriate access controls. If a scanner fails or a report is invalid, the decision must be `unknown`/`hold` per policy rather than zero findings.

## 30. Logging Deployment Outcomes and Post-Deploy Verification

For pipelines that deploy, the record must link the run to the target and observed post-deployment state:

- Change/deployment ID and environment.
- Approver/change reference.
- Effective deployment principal and role/session.
- Artifact digest and source revision.
- Modified resource/cluster/namespace/account.
- Control-plane operation IDs and API audit references.
- Rollout/health result and post-deployment verification status.
- Runtime artifact/identity/security posture where verifiable.
- Rollback/compensating actions and final status.

Distinguish `accepted` from `verified`. An API accepting a request does not prove the workload converged or is running the right artifact. If post-deploy verification did not run or the data source is unreachable, the status must reflect `unknown`/`not_verified`.

## 31. Indexing and Investigative Queries

A good schema should support common investigative questions:

- All pipeline runs triggered by an actor or workload identity.
- All jobs using a specific runner ID or runner image version.
- Every run built from a commit or workflow revision.
- All uses of a token/session ID (without needing the token value).
- All authorization denials or bypasses within a time window.
- Which runner/job produced an artifact digest.
- Which releases/deployments consumed that digest.
- Runs using a specific policy revision or scanner version.
- Jobs with partial/unknown status or missing audit evidence.

Index on stable IDs, timestamps, repository ID, commit SHA, runner ID, artifact digest, policy revision, and correlation ID. Avoid indexing entire payloads or secrets. Enforce query permissions by tenant/project and role.

## 32. Example Investigative Queries

The queries below are SQL pseudocode over a normalized log schema, not tied to a specific SIEM.

Find runs using a specific runner:

```sql
SELECT run_id, job_id, repository_id, source_commit,
       actor_id, started_at, execution_status
FROM pipeline_execution
WHERE runner_id = 'runner-ephemeral-51'
  AND started_at >= TIMESTAMP '2026-12-14 00:00:00 UTC'
  AND started_at <  TIMESTAMP '2026-12-15 00:00:00 UTC'
ORDER BY started_at;
```

Trace an artifact digest:

```sql
SELECT a.digest, a.producer_run_id, p.repository_id,
       p.source_commit, d.environment, d.deployment_status
FROM artifacts a
JOIN pipeline_execution p ON p.run_id = a.producer_run_id
LEFT JOIN deployments d ON d.artifact_digest = a.digest
WHERE a.digest = 'sha256:<full-digest>';
```

Table/column names are illustrative only. In real systems, determine cardinality, partitioning, timezone, and access controls. Do not run broad scan queries on production logs if they can cause load; bound time ranges and tenant/project scopes.

## 33. Dashboards and Alerts on Evidence Quality

Dashboards should reflect evidence completeness, not just run counts and success rates.

Suggested metrics:

- Percentage of runs with complete actor/authenticated caller/effective principal fields.
- Percentage of runs with repository ID, actual commit, and workflow revision.
- Percentage of jobs with permission/authorization records.
- Percentage of artifacts with digests and producer run mappings.
- Percentage of deployments with approvals, targets, and post-deploy results.
- Number of events with `unknown`, `not_available`, or schema validation failures.
- Log ingestion latency from SCM, CI, identity, registry, and deployment control plane.
- Number of broken correlation chains or mismatched IDs.
- Number of bypasses/exceptions and effective permissions exceeding baseline.
- Number of log gaps, collector outages, or integrity verification failures.

Alert when a required field suddenly disappears, a workflow revision becomes untraceable, a runner ID is missing from inventory, or a deployment lacks control-plane audit. Do not treat field completeness rate as a KPI that pressures producers into filling fake values; `unknown` must remain explicit.

## 34. Example Audit Event Generation and Emission Flow

A design can emit separate events at each boundary:

```mermaid
flowchart TD
    A[SCM event] --> B[Verify provider and actor]
    B --> C[Record trigger and source revision]
    C --> D[Authorize requested action]
    D --> E[Record granted identity and policy]
    E --> F[Run pipeline jobs]
    F --> G[Record runner, job and outcome]
    G --> H[Record artifact digest and scan evidence]
    H --> I[Record gate decision]
    I --> J[Deploy or publish if allowed]
    J --> K[Record target and observed result]
    K --> L[Correlate events in evidence store]
```

Each producer emits schema-compliant events over authenticated transport. The collector authenticates the producer, validates the schema, attaches ingest metadata, and stores records per retention policy. If a required event is missing, the evidence chain must be marked incomplete rather than synthesizing a succeeded state.

## 35. Validating Record Quality Before Storage

The collector or adapter should validate:

- Schema version is supported.
- Event ID and correlation ID have valid formats.
- Timestamps include timezone and do not exceed unreasonable clock skew bounds without an alert.
- Actor type/ID/provider align with the event source.
- Repository/commit/workflow revision have authoritative sources.
- Permission decisions include policy references.
- Execution status and exit code do not contradict each other.
- Artifact digests are well-formed and have producer mappings.
- Secret/credential patterns do not appear in prohibited fields.
- Payload size and field counts are within limits.

Invalid records should be sent to quarantine/dead-letter for processing while triggering an alert. Do not silently drop events or auto-fix critical fields just to make the schema pass. Log validation errors and the producer source.

## 36. Protecting Transport and Log Storage

Logs can contain information about sources, permissions, artifacts, and production environments. Protect them from producer to collector and from collector to reader:

- Authenticate producers using appropriate workload identities or certificates.
- Encrypt transport and verify the collector endpoint.
- Separate ingest, query, export, and retention administration permissions.
- Use append-only/immutable storage for critical audit records.
- Encrypt at rest and manage keys independently from runners.
- Audit log reads/exports and retention policy changes.
- Protect backups and test recoverability.
- Provide queues/buffers to prevent log loss when the collector is temporarily unavailable.
- Monitor dropped events, retries, duplicates, and dead-letters.

If the collector is unavailable, producers can maintain an integrity-protected buffer and retry within limits. Do not allow a production pipeline to consider an audit event recorded if it only exists inside a runner workspace that may be deleted.

## 37. Retention and Legal/Incident Holds

Not every log needs the same retention period. Define retention by purpose: operations, audit, incident investigation, regulations, or contracts.

The retention policy should specify:

- Retention periods by event type and sensitivity level.
- Authoritative sources and backup copies.
- Who is allowed to view, export, delete, or modify retention.
- How incident/legal holds prevent automated deletion.
- How to redact/pseudonymize after the period requiring direct identification.
- Secure deletion procedures upon expiry and deletion auditing.
- How to preserve links between events and artifacts/reports when artifacts are retained longer than logs.

Do not keep personal data indefinitely just because storage is cheap. Conversely, do not set retention so short that deployed releases cannot be traced or late-discovered incidents cannot be investigated.

## 38. Common Design Mistakes

The following mistakes destroy traceability:

- Recording only the committer name instead of the authenticated initiator.
- Recording only the branch/tag without the actual checked-out commit.
- Failing to store the workflow/reusable workflow revision.
- Recording only the role name without effective permissions or policy references.
- Using a single `status=success` across execution, scan, gate, and deployment.
- Not recording attempts/retries and side effects before failure.
- Using artifact tags instead of digests.
- Lacking correlation IDs across SCM, CI, registry, and deployment.
- Trusting actors/decisions self-reported by untrusted payloads or jobs.
- Logging tokens/secrets to "aid debugging".
- Collapsing `unknown`, `absent`, and `not applicable` into empty strings.
- Keeping only dashboard summaries without raw events or source references.
- Granting runners/jobs permission to edit or delete authoritative audit records.

Fix these mistakes with a unified schema, per-field sources of truth, clear producer identities, event correlation, and collector-side integrity checks.

## 39. Minimum Information Checklist for Each Pipeline Run

Before considering a run to have sufficient evidence, verify:

- [ ] A unique event/run ID and correlation ID exist.
- [ ] Trigger type, event ID, source provider, and event timestamps are recorded.
- [ ] Initiator, authenticated caller, effective principal, and runner identity are distinguished.
- [ ] Repository ID/provider, ref, and actual commit SHA are stored.
- [ ] Pull request/merge context and merge commit are recorded if applicable.
- [ ] Workflow path and workflow revision are identified.
- [ ] Requested, granted/effective permissions, and authorization policy reference are stored.
- [ ] Approval/change reference is tied to the exact action/target if required.
- [ ] Pipeline/run/job/attempt ID and runner ID are stored.
- [ ] Start/end times, execution status, exit code, and error category are recorded.
- [ ] Artifact digest, producer mapping, and provenance/report references are stored.
- [ ] Scan status, finding summary, and security gate decision are kept separate.
- [ ] Deployment target, deployment status, and post-deploy verification are recorded if applicable.
- [ ] `unknown`/`not_available`/`not_applicable` values are distinguished.
- [ ] No tokens, secrets, or unnecessary personal data are present.

## 40. Audit and Investigation Checklist

When investigating a run or release, verify:

- [ ] Actors across SCM/CI/identity provider match or have a clear explanation.
- [ ] Actual checkout commit matches the source/provenance record.
- [ ] Workflow revision and reusable dependencies are traceable.
- [ ] Effective principal and permission scope match authorization audits.
- [ ] Policy decision was issued by a trusted source at the right revision.
- [ ] Artifact digest matches the registry, release, and runtime deployment.
- [ ] Retries/partial actions and side effects are fully preserved.
- [ ] Event timestamps, ingest times, and correlation IDs suffice to build a timeline.
- [ ] Log source/integrity/retention are verified.
- [ ] Logs have credentials redacted and read access is restricted.
- [ ] Any missing required event is flagged as an evidence gap.
- [ ] Queries can trace from actor, commit, runner, digest, or deployment ID to the entire linked chain.

## 41. Operating Principles

Each pipeline run must store enough information to identify which actor or workload triggered it, which code source and workflow revision were executed, which permissions were requested/granted/used, and the actual outcome of each step. Distinguish initiator, approver, authenticated caller, effective principal, and runner; record repository ID, actual commit SHA, ref, workflow revision, run/job/attempt ID, policy reference, artifact digest, and deployment outcome.

Link events with correlation IDs, obtain data from authoritative sources, keep execution status separate from scan/gate/deployment decisions, and represent `unknown` or `not applicable` explicitly. Protect logs with authenticated transport, separated append/query permissions, integrity verification, and appropriate retention. Do not log tokens/secrets or unnecessary personal data. When required fields are missing or contradictory, mark the evidence incomplete and investigate; do not fill in speculative values to produce a report that merely looks complete.
