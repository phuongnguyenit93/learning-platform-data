# Preserving Evidence from Failed, Cancelled, or Timed-Out Jobs

In the **DEVSECOPS_PIPELINE_SECURITY** module, pipeline logs and evidence are often most valuable when a job fails to complete as expected. A failed build may indicate altered dependencies, runner resource exhaustion, or script tampering. A cancelled job may be a response to an incident or a sign someone tried to prevent evidence collection. A timed-out job may reflect deadlocks, anomalous network egress, a hung scanner, or intentional resource exhaustion. If the runner is destroyed immediately afterward, local workspaces and logs can vanish before operations teams can investigate.

Therefore, pipelines must design evidence preservation from the start. Evidence must be shipped off the runner while the job is still active, bound to the exact repository, commit, workflow run, attempt, job, and runner identity; and must preserve integrity, provenance, and appropriate access controls. Failed, cancelled, or timed-out states must not cause loss of logs, scan reports, artifact metadata, or related audit events.

Preserving evidence does not mean retaining everything forever. Logs may contain tokens, cookies, source snippets, personal data, or infrastructure details. Scrub secrets, classify data, restrict read permissions, set retention, and audit accesses. The goal is to retain enough evidence to reconstruct what happened without turning the log store into a sensitive data leak.

## Learning Objectives

After this lesson, learners can:

- Distinguish operational evidence, security evidence, and diagnostic data.
- Identify data that must be preserved upon job failure, cancellation, or timeout.
- Design log streaming and artifact uploads independent of runner lifecycles.
- Bind evidence to run ID, attempt, job, commit, runner, and artifact digest.
- Handle cancellations, timeouts, runner crashes, and disconnections without relying solely on cleanup steps.
- Protect evidence integrity, timestamps, provenance, and chain of custody.
- Redact secrets and sensitive data before storing or sharing.
- Establish retention, access controls, alerts, and incident workflows for pipeline evidence.

## 1. Why Failed Jobs Require Evidence Preservation

Succeeded jobs normally produce artifacts and reports along the happy path. When a job fails or stops prematurely, final steps may not run; runners may be destroyed; workspaces may be wiped; logs may be partial; or storage may never receive reports. Recording only a final status like `failed`/`cancelled` leaves operations lacking the details needed to pinpoint root cause and blast radius.

Common scenarios requiring investigation:

- A build fails after dependencies were fetched or scripts executed.
- A scanner detects findings, yet the job is killed before uploading the report.
- A job times out while contacting a registry, secret manager, or deployment API.
- A user cancels a job immediately after a sensitive step.
- A runner disconnects or is terminated abruptly.
- A workflow is cancelled during an active security incident.
- An artifact is partially uploaded before the pipeline fails.
- A job retries and the new attempt overwrites logs or reports from the prior attempt.
- A runner is suspected of compromise and logs, process metadata, or file inventories must be kept.

Evidence helps answer:

- Which steps did the job actually execute and what was the last completed step?
- Which source commit, workflow revision, and dependencies were used?
- Which runner executed it, under which identity and permissions?
- Were any credentials issued or used during that timeframe?
- Which artifacts or data were produced, uploaded, or transmitted externally?
- Who requested cancellation, which system sent the signal, and when?
- Did the timeout occur in the runner, scanner, network, or a dependent service?
- Did other jobs share the runner, cache, or credentials during the same window?

Not every failure is a security incident. However, without preserved evidence, organizations cannot distinguish routine operational errors from tampering or compromise.

## 2. Distinguishing Job State from Evidence State

Execution state does not indicate whether evidence was completely saved. Track these two state groups separately.

| Job state | Meaning | Evidence state to record |
|---|---|---|
| Success | Job finished per platform conditions | Complete, partial, or unavailable per actual collection result. |
| Failure | A step/job failed | Logs/reports saved up to the failure point; failing step and exit code. |
| Cancelled | Job cancelled by user, workflow, or control plane | Cancellation actor/reason/time and logs captured prior to stop. |
| Timed out | Job exceeded time limit | Timeout source, deadline, last heartbeat, and flushed data. |
| Runner lost | Runner disconnected or terminated | Streamed external logs, control-plane events, and last runner heartbeat. |
| Partial upload | Artifacts/logs only partially transferred | Object size, checksum, completion marker, and `incomplete` state. |
| Retry/attempt | Job re-executed after failure | Evidence separated per attempt; never overwrite prior attempts. |

A job can fail while its evidence is complete. Conversely, if a job succeeds yet log upload fails, evidence remains incomplete. Do not collapse both states into one `success`/`fail` field.

### Never Rely Solely on Cleanup Steps to Save Logs

Cleanup steps or post-job hooks may fail to run if a runner crashes, is killed, loses power, or its VM is terminated by the control plane. Those steps help finalize uploads when available, yet critical evidence must be streamed or checkpointed continuously during execution.

## 3. Defining the Minimum Evidence Set

Every job needs a minimum evidence bundle for investigation. Exact components depend on job type, yet must capture context and sequence.

| Evidence group | Contents | Purpose |
|---|---|---|
| Execution identity | Repository/project ID, workflow, run ID, attempt, job ID, trigger, and actor | Identifies who/what initiated and which job ran. |
| Source context | Commit SHA, ref, workflow revision, submodules, and build definitions | Ties activity to exact source code. |
| Runner context | Runner ID, ephemeral VM/pod ID, image digest, OS, architecture, and agent version | Identifies the execution environment. |
| Timeline | Start/end, step transitions, heartbeats, cancellation/timeout events | Reconstructs event ordering. |
| Process/command metadata | Step names, command identifiers, exit codes, signals, and tool versions | Identifies actions executed and failure points. |
| Security results | SAST/SCA/secret/IaC/DAST/image scan reports and policy decisions | Retains findings and gate rationale. |
| Artifact metadata | Names, media types, digests, upload states, and registry references | Identifies outputs created or published. |
| Network/service events | Registry, package proxy, secret manager, cloud API, and deployment API request metadata | Investigates external accesses and actions. |
| Identity/permissions | Workload identity, role, audience, scope, and token issuance/revocation events | Identifies granted permissions. |
| Evidence integrity | Checksums, signatures, collector identity, and storage receipts | Proves evidence was not altered after collection. |

Raw secrets, private keys, and full sensitive payloads do not need to be logged. For data needed during investigations, store references to controlled systems or redacted versions.

## 4. Designing Log Streaming Instead of Waiting Until Job End

Ephemeral runners can be destroyed right after a job ends. Therefore, critical logs must stream to a centralized system while the job is running.

Reference architecture:

1. The CI control plane generates run/job identities and passes context to the runner.
2. The runner/agent writes timestamped logs tagged with run/job/attempt IDs.
3. The log collector receives data via streaming or short batches.
4. The collector ships logs to a central store independent of the runner.
5. Storage confirms receipt and records object ID/checksum.
6. Job heartbeats or checkpoints confirm the evidence pipeline remains healthy.
7. When the job ends, the collector closes the stream and marks `complete`/`partial`.
8. If the runner disconnects, the control plane retains received events and logs.

Avoid uploading one large log file only at the end of a job. If the job is killed before the file closes or uploads, all logs can be lost. Use streaming, periodic flushes, or checkpoints to shrink the data-loss window.

### Protecting the Log Collector

The collector accepts data from many runners. It must authenticate runner identities, validate sizes and formats, enforce rate limits, isolate tenants/projects, and emit audits. Never accept logs from a runner under an arbitrary run ID without verifying against the CI control plane.

If the collector is unavailable, the runner can keep a bounded buffer and retry with backoff. Buffers must be encrypted, size-capped, and securely wiped after receipt confirmation or expiry. For sensitive jobs, halt or withhold privileged access per policy if mandatory evidence cannot be recorded.

## 5. Binding Logs to Specific Runs, Attempts, and Jobs

Workflow names or branch names do not uniquely identify an execution. Each log stream and evidence object must tie to immutable invocation identifiers.

Metadata should include:

- CI provider/instance ID.
- Organization/project/repository ID.
- Workflow ID and workflow revision.
- Run ID and attempt number.
- Job ID and step ID/name.
- Trigger event ID, actor, and event type.
- Commit SHA/ref.
- Runner ID, runner group, and ephemeral instance ID.
- Environment/deployment target if applicable.
- Timestamps and timezone.

Retries must write to distinct evidence namespaces. Never overwrite attempt 1's reports with attempt 2's, even within the same workflow run. When summarizing, generate a run summary referencing all attempts rather than erasing history.

### Never Trust Self-Declared Script Metadata

A script can print any run ID, commit SHA, or runner label it chooses. Such output helps readability yet is not independent identity proof. Collectors or evidence services must pull identities from the CI control plane, authenticated runner agents, or verified workload identity claims.

## 6. Timestamps and Time Synchronization

Accurate timelines are critical when stitching logs from runners, registries, identity providers, scanners, and deployment control planes.

Record:

- UTC timestamps in a consistent format.
- Source clocks and measurable clock skew.
- Separate event time and collector receive time.
- Stream sequence numbers or offsets.
- Run/job/attempt IDs.
- Monotonic elapsed time for in-process durations where possible.

Do not assume runner timestamps are fully accurate. Runner clocks can skew or be tampered with. During investigations, compare against timestamps recorded by control planes, cloud audits, or storage services. Keep both event time and receive time to spot delayed or out-of-order logs.

## 7. Preserving Logs on Job Failure

When a step returns an error, the pipeline must record the failing step, exit code, signal, timestamp, and produced outputs. Evidence-collection steps should run under the CI platform's `always`/`finally` constructs while backed by streaming fallbacks.

Failure checklist:

- Record the failed step and command/tool version.
- Record the exit code or termination signal.
- Capture logs up to the final moment and confirm flushing.
- Retain test reports, scanner reports, and partial artifacts when investigatively valuable.
- Record partial artifact digests and sizes; mark them `incomplete`.
- Record network/service errors and retry histories.
- Retain runner heartbeats and control-plane events.
- Record evidence upload receipts or upload errors.
- Never auto-retry in ways that overwrite older evidence.

### Distinguishing Job Failure from Evidence Failure

For example, a scanner detects critical findings and exits with code `1`. That can be an expected security gate failure; the report must still be saved in full. Conversely, if the scanner never ran because a binary was missing or a database failed, the report must indicate `unavailable`, never zero findings.

Evidence pipelines must classify causes and statuses independently from security outcomes.

## 8. Preserving Logs on Job Cancellation

Cancellation can come from users, workflow concurrency policies, timeout handlers, administrators, or incident responders. Cancellation must not erase already-collected evidence.

Record:

- Who or which component requested cancellation.
- Event ID, run/job/attempt, and timestamp.
- Reason or cancellation context if provided by the platform.
- Currently running step and associated processes.
- Signals sent to the runner/process if available.
- When the runner received the signal and when it stopped.
- Logs/artifacts flushed before stopping.
- Cleanup/termination results and evidence collector receipts.

Do not assume every platform exposes full actor or reason details. Where missing, record `unknown` and supplement with control-plane events instead of guessing.

### Cancellation Must Not Erase Traces

Someone might cancel a job to block a scan step or prevent report upload. Audits must retain cancellation events and statuses of preceding gates. For privileged jobs, anomalous cancellations should trigger alerts and require review before re-running.

With workflow concurrency, when a new run auto-cancels an older run, record the link between the new run and the cancelled run. Do not treat concurrency cancellation as identical to user cancellation if the system can distinguish them.

## 9. Preserving Logs on Timeout

Timeouts can occur at multiple layers:

- CI platform job-level timeouts.
- Scanner/test step timeouts.
- Network timeouts or API deadlines.
- Container/VM runtime timeouts.
- Idle timeouts due to missing heartbeats.
- Cloud identity lease/session timeouts.
- Registry, package proxy, or secret manager timeouts.

Evidence must identify the timeout layer, configured deadline, elapsed time, last successful operation, and last heartbeat. Recording only `timed out` makes it hard to tell whether the timeout stemmed from slow code, blocked networks, or hung processes.

### Timeout Handlers

As deadlines approach, runners can send final checkpoints, flush logs, and write process/step summaries. However, do not extend timeouts indefinitely just to upload evidence. Reserve dedicated shutdown/flush windows and cap buffer sizes. If a hard timeout kills the runner before handlers execute, streaming logs and control-plane telemetry act as the fallback.

## 10. Runner Crashes or Disconnections

Runners can be terminated by autoscalers, host failures, network partitions, kernel panics, or administrative actions. In these cases, shell traps and post-job hooks cannot be relied upon.

Preventive design:

- Stream logs to an independent collector.
- Emit periodic heartbeats from the runner agent.
- Store control-plane events and runner lifecycles off-VM.
- Use ephemeral runners with distinct identities and lifecycle events.
- Record runner image digest, instance ID, and zone/host metadata.
- Retain cloud control-plane, orchestration, and autoscaler audits.
- Periodically upload small checkpoints for critical reports.
- Enforce heartbeat timeouts and distinguish lost runners from job timeouts.

If a runner is suspected of compromise, never reuse the instance for subsequent jobs. Quarantine the instance per incident workflows, preserve snapshots/logs under controls if needed, and revoke identities. Do not log in interactively or run ad-hoc investigative commands on a production runner if doing so alters evidence; follow approved forensic procedures.

## 11. Storing Partial Artifacts Without Treating Them as Releases

A job may build an artifact and then fail during tests, signing, or upload. That artifact may aid investigation yet must never count as a valid release candidate.

Measures:

- Separate staging/quarantine namespaces from release repositories.
- Tag artifact state as `partial`, `unverified`, or `failed-run`.
- Record producer run ID, attempt, digest, and timestamp.
- Never attach official release tags or versions.
- Deny deploy/publish permissions to standard consumers.
- Restrict read permissions and retention.
- Compute digests upon receipt and verify transfer integrity.
- Permit promotion only after a fresh pipeline run builds a valid artifact and passes gates.

Do not delete partial artifacts immediately if they have investigative value. Yet never leave them in namespaces where deployment jobs could pull them via `latest` tags.

## 12. Protecting Evidence Integrity

Logs and reports can be altered by runners or users with workspace permissions. To raise trust, compute checksums, sign evidence manifests, or use storage with immutability/retention locks where appropriate.

An evidence manifest may contain:

- Evidence bundle ID.
- Producer run/job/attempt and runner identity.
- File list, media types, sizes, and digests.
- Event timeline and sequence ranges.
- Collector identity and receive timestamps.
- Signature/attestation references.
- Storage object versions and receipts.
- `complete`/`partial` status and rationale.

Digests prove current bytes match recorded values; they do not prove initial logs were truthful if the runner was compromised before sending. Combine runner logs with control-plane events, cloud audits, registry logs, and identity provider events. Multiple independent sources enable cross-checking.

### Tamper and Deletion Resistance

- Ship logs off runners.
- Use storage with versioning or retention locks for critical evidence.
- Separate evidence write permissions from delete permissions.
- Restrict administrators and audit all reads/exports/deletions.
- Sign manifests using collector or evidence service identities.
- Store receipts and object versions outside workspaces.
- Deny pipeline jobs administrative rights over evidence stores.

## 13. Chain of Custody and Investigation Workflows

When evidence may support incident response or audits, record who collected, stored, read, exported, or transferred the data.

Chain of custody should record:

- Evidence ID and originating source.
- Collection timestamp and collector identity.
- Digest/checksum at time of receipt.
- Storage location and object version.
- Every access/export/copy operation.
- Recipients and transfer purposes.
- Format changes or redactions applied.
- Approvers and ticket/incident references.

Keep originals under tight permissions and create separate redacted copies for analysis/sharing. Never edit originals to strip secrets; instead generate processed derivatives recording their digests and links to raw evidence.

## 14. Redacting Secrets and Sensitive Data

Pipeline logs can accidentally capture:

- Access tokens, API keys, passwords, and private keys.
- Authorization headers, cookies, and session IDs.
- Signed URLs or query parameters holding credentials.
- Secret environment variables or config file contents.
- Proprietary source code, customer data, or personal information.
- Internal hostnames, IPs, account IDs, and architectural details.

Controls:

- Use CI platform secret masking, without relying on it alone.
- Avoid enabling shell tracing/debugging around secret operations.
- Never pass secrets in command-line arguments where process lists can read them.
- Never echo full environments or request headers.
- Redact at collectors or before writing into shared stores.
- Keep raw evidence in restricted investigative vaults only when genuinely needed.
- Detect secret patterns and alert without printing values inside alerts.
- If credentials appeared in logs, treat them as potentially exposed and revoke/rotate.

### Redaction Must Not Destroy Investigability

Preserve secret reference names, credential types, identities, scopes, and usage timestamps when needed. Replace secret values with stable placeholders or approved references to correlate events without exposing secrets. Record redaction rules/versions and application timestamps.

## 15. Classifying and Controlling Evidence Read Access

Not all logs require identical access permissions. Public build logs are less sensitive than deployment logs holding account metadata or DAST reports with request/response payloads.

Reference classification:

| Data tier | Examples | Access control |
|---|---|---|
| Internal operational | Job timing, exit codes, filtered tool versions | Project and operations teams on a need-to-know basis. |
| Security-sensitive | Scanner findings, provenance, runner identity, deployment events | Security/DevSecOps and authorized owners. |
| Confidential | Source snippets, internal topology, request/responses, host metadata | Approved investigation teams; audited access. |
| Restricted secret-bearing | Raw logs potentially containing credentials or personal data | Isolated store, tightly restricted personnel, encrypted with strict retention. |

Apply least privilege, SSO/MFA, service identities, encryption at rest/in transit, and access auditing. Do not grant every developer read access to all production logs simply because they can view pipeline status.

## 16. Retention and Legal/Incident Holds

Retention must balance investigability, compliance obligations, costs, and risks of keeping sensitive data too long.

Policies should specify:

- Distinct retention for console logs, audit events, scan reports, artifacts, and raw forensic evidence.
- Durations by sensitivity level and pipeline type.
- How legal holds or incident holds are applied.
- Who may extend retention and under what justification.
- Secure deletion methods upon expiry.
- Handling of backups, replicas, and exports.
- Proof that objects expired or were deleted per policy.

Never pick one generic duration for all organizations. Set durations per legal, contractual, incident response, and artifact lifecycle needs. During incidents, apply approved holds so lifecycle jobs do not purge related evidence.

### Keeping Evidence Linked to Artifacts

Build/deploy evidence must be kept at least long enough to support the artifact's lifespan and corresponding traceability needs. While an artifact remains deployed, provenance, scan reports, deployment records, and related audits must remain queryable by digest.

## 17. Artifact Uploads and Completion Markers

Log/report uploads need explicit states so consumers do not mistake partial objects for complete evidence.

A workflow:

1. Build the evidence bundle in a staging location scoped to the run/attempt.
2. Write a manifest listing files, sizes, and digests.
3. Upload each object with checksums and metadata.
4. Verify objects at target storage.
5. Write a completion marker only after all required objects are confirmed.
6. Record receipts, object versions, and collector timestamps.
7. If a job fails or is cancelled, close the bundle as `partial`/`incomplete` with reasons.
8. Consumers use only `complete` bundles for gates; investigators can access `partial` under separate permissions.

Do not treat a report file's mere existence as proof of complete upload. Completion markers do not prove contents are valid either; consumers still verify manifests, digests, producers, and schemas.

## 18. Retries, Duplicates, and Out-of-Order Logs

When collectors or storage experience transient errors, runners may retry. Retries can create duplicate events or log batches. Without sequence numbers or idempotency, timelines suffer duplicates or ordering ambiguity.

Design:

- Every event carries an event ID or sequence number.
- Every batch carries a stream ID, offset, and checksum.
- Consumers deduplicate by event/batch ID.
- Store both event time and receive time.
- Never overwrite older batches on retry.
- Record retry counts, errors, and backoffs.
- Distinguish retry duplicates from genuinely new events with similar content.
- Check sequence gaps to detect missing logs.

If logs arrive late after a job ends, attach them to the same evidence bundle and update completeness state under audit. Never alter original timestamps; store receive times separately.

## 19. Auditing Identities and Permissions During Job Failure

When investigating failures, you need to know which credentials were issued and which permissions were used. Shell logs alone cannot prove which cloud APIs were called or which permissions were actually effective.

Correlate:

- CI workload identity token issuance/claims (without storing tokens).
- Role assumption/session IDs and policy versions.
- Cloud audit events and API request IDs.
- Registry pull/push/delete events.
- Secret manager access audits.
- Deployment/control-plane actions.
- Runner lifecycle, network egress, and process metadata where available.

Record identity, audience, subject, role, scope, and credential lifetimes. Never store raw tokens or private keys. If a job is cancelled after receiving a token, verify the token was revoked or expired and inspect API events during its active window.

## 20. Alerts and Detecting Anomalous Indicators

Not every failure needs a security alert. However, certain patterns indicate suspicious behavior:

- Privileged jobs cancelled right before emitting audits or uploading evidence.
- Runners losing heartbeats while production credentials remain valid.
- Repeated timeouts in scanners or secret managers.
- Interrupted log streams while jobs continue sensitive operations.
- Artifact uploads completing after job status flips to failed/cancelled.
- New attempts overwriting or deleting prior attempts' evidence.
- Runners shipping logs under nonexistent run IDs or mismatched repositories.
- Evidence manifest digests mismatching stored objects.
- Off-hours log reads/deletions or actions from unusual identities.
- High-privilege jobs attempting to access evidence vaults or alter retention policies.

Alerts need run/job/attempt, runner, stage, target, event time, evidence reference, and severity. Never put secrets or raw payloads inside alerts. Direct recipients to the appropriately access-controlled evidence store.

## 21. Handling Unavailable Evidence Collectors or Storage

If evidence collection systems become unavailable, pipelines must classify evidence criticality.

Procedure:

1. Record collector/storage errors in control-plane logs if available.
2. Buffer logs locally within encrypted, quota-bounded storage.
3. Retry with backoff; never create unbounded files or retain data indefinitely.
4. Halt privileged steps if mandatory evidence is unavailable per policy.
5. For unprivileged jobs, allow finishing with `incomplete` evidence status if policy permits.
6. When storage recovers, upload buffers and verify receipts/checksums.
7. Update evidence bundle completeness, preserving original event times and adding receive times.
8. Alert if buffers fill, expire, or fail recovery.

Never treat an unavailable collector as justification to skip auditing. If minimum evidence cannot be recorded for a sensitive production action, stop or require an approved break-glass workflow.

## 22. GitHub Actions Example: Preserving Logs and Reports on Failure/Cancellation

The example below illustrates saving reports and metadata in steps evaluated after main steps. Syntax and post-cancellation execution depend on the CI platform and runner type; test on your active version. This mechanism supplements rather than replaces log streaming.

    name: build-with-evidence

    on:
      push:
        branches: [main]

    permissions: {}

    jobs:
      build:
        runs-on: ubuntu-latest
        timeout-minutes: 30
        permissions:
          contents: read
        steps:
          - name: Checkout source
            uses: actions/checkout@FULL_COMMIT_SHA
            with:
              persist-credentials: false

          - name: Run build and tests
            id: build
            run: |
              mkdir -p evidence
              ./trusted-tools/build-and-test 2>&1 | tee evidence/build.log

          - name: Capture failure context
            if: failure() || cancelled()
            run: |
              printf 'run_id=%s\n' "$GITHUB_RUN_ID" > evidence/failure-context.txt
              printf 'run_attempt=%s\n' "$GITHUB_RUN_ATTEMPT" >> evidence/failure-context.txt
              printf 'sha=%s\n' "$GITHUB_SHA" >> evidence/failure-context.txt
              printf 'ref=%s\n' "$GITHUB_REF" >> evidence/failure-context.txt

          - name: Upload evidence
            if: always()
            uses: actions/upload-artifact@FULL_COMMIT_SHA
            with:
              name: evidence-run-attempt
              path: evidence/
              if-no-files-found: warn
              retention-days: 14

Actions in this example are placeholders and must be pinned to reviewed commit SHAs. Build scripts must log safely; `tee` only illustrates writing simultaneously to console and file, while runner/collector streaming must still operate. When using shell pipelines with pipes, check exit status appropriately for your shell so `tee`'s exit code does not mask build command failures. `always()` upload steps may not execute if runners suffer hard termination or platforms grant no remaining grace time; therefore, external off-runner collectors are required.

Do not upload the entire workspace if it holds secrets, credential files, or unrelated data. Select only filtered evidence directories. Reports must attach run ID, attempt, commit, and digest; consumers must still verify contents before use.

## 23. Example Checkpoint-Based Evidence Recording

Long-running processes can emit small checkpoints after major stages:

    #!/usr/bin/env bash
    set -euo pipefail

    EVIDENCE_DIR="evidence"
    mkdir -p "$EVIDENCE_DIR"

    write_checkpoint() {
      local stage="$1"
      local state="$2"
      local now
      now="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
      printf '%s stage=%s state=%s\n' "$now" "$stage" "$state" \
        >> "$EVIDENCE_DIR/checkpoints.log"
      ./trusted-tools/flush-evidence \
        --run-id "$CI_RUN_ID" \
        --attempt "$CI_RUN_ATTEMPT" \
        --file "$EVIDENCE_DIR/checkpoints.log"
    }

    write_checkpoint "dependency-resolution" "started"
    ./trusted-tools/resolve-dependencies
    write_checkpoint "dependency-resolution" "completed"

    write_checkpoint "build" "started"
    ./trusted-tools/build
    write_checkpoint "build" "completed"

    write_checkpoint "artifact-validation" "started"
    ./trusted-tools/validate-artifact
    write_checkpoint "artifact-validation" "completed"

This is an illustrative example; `CI_RUN_ID`, `CI_RUN_ATTEMPT`, and the flush tool must be supplied by a trusted environment. Never let PR scripts choose the evidence collector's destination or credentials. Checkpoints must exclude secrets and ship off-runner. If flushing fails, explicitly record an evidence gap and enforce the job's policy.

## 24. Controlling Logs from Scanners and Test Tools

Scanners can log requests/responses, source paths, package metadata, and secret patterns. Test frameworks can print environments or fixtures. Configure outputs for investigative needs.

Practices:

- Keep raw tool output in restricted stores when needed; generate redacted reports for standard consumers.
- Record scanner/tool version, rule/database version, and input digest.
- Preserve `complete`/`incomplete` status and coverage.
- Do not store only a `PASS`/`FAIL` summary if finding investigation is required.
- Store references to original reports, checksums, and storage receipts.
- Cap retention of raw responses holding sensitive data.
- Protect report parsers and renderers; never open untrusted HTML reports in browsers carrying sensitive sessions.
- Never allow scanners to delete or edit logs from prior runs.

If a scanner times out, save findings discovered up to that point and clearly record that the scan did not finish. Never convert a partial report into a clean result.

## 25. Preserving Evidence on Deployment Failure

Deploy jobs may execute partial changes before failing. Evidence must show which resources changed and what final state remains.

Collect:

- Deployment request/change ID and approval reference.
- Artifact digest, provenance, and release record.
- Approved rendered manifest/IaC plan hash.
- Target account/cluster/namespace/region.
- Deployment identity, role/session ID, and permission scope.
- API request IDs, operations, resource IDs, and response statuses.
- Completed steps/phases and the failing phase.
- Rollout revisions, replica states, and health checks.
- Rollback/compensating actions if any.
- Runtime/infrastructure state after job termination.

Never log secret values or tokens. If a deployment times out, do not assume the operation failed completely; APIs may have applied changes while the response was lost. Query target state with a read-only identity and reconcile against audit events before retrying.

### Avoiding Duplicate Actions on Retry

A deployment API might process a request while the client times out awaiting a response. Blind retries can duplicate resources or re-run non-idempotent actions. Use request IDs/idempotency keys, inspect target state, and record verification outcomes before resubmitting.

## 26. Incident Holds and Preserving Suspected Compromised Runners

When signs of runner compromise appear, preserve evidence per incident response procedures. Do not let automated cleanup delete workspaces, log buffers, or instance metadata before investigators decide.

Steps:

1. Flag the runner/instance and related runs as suspected compromise.
2. Block the runner from receiving new jobs and revoke workload identities/credentials per procedure.
3. Preserve log streams, heartbeats, control-plane events, and cloud audits.
4. Quarantine or snapshot the instance per approved forensic procedures.
5. Record digests and metadata of evidence at collection time.
6. Protect raw evidence and generate separate analysis/redacted copies.
7. Identify other jobs sharing the host, caches, workspaces, or credentials.
8. Inspect artifacts, packages, and reports produced during the window of risk.
9. Maintain incident holds per retention policy.
10. Return runner pools to service only after sanitization/replacement and verification.

Do not log in interactively or run filesystem-altering tools on a suspected compromised instance without forensic collection procedures. Investigative actions must be logged and approved by the incident owner.

## 27. Checklist for Preserving Evidence from Failed, Cancelled, or Timed-Out Jobs

- [ ] Logs stream/checkpoint to an off-runner collector while the job executes.
- [ ] Evidence binds repository/project, workflow revision, run ID, attempt, job ID, commit, and runner identity.
- [ ] Job state and evidence state are stored separately; failures/cancellations/timeouts do not lose collected data.
- [ ] Cancellation events capture actor/reason/time when provided by the platform; missing data is explicitly marked `unknown`.
- [ ] Timeouts record timeout layer, deadline, elapsed time, and last heartbeat.
- [ ] Runner crashes/losses rely on control-plane events and independent log streams as fallbacks.
- [ ] Partial artifacts are marked `incomplete`/`quarantined`, never becoming release candidates.
- [ ] Retries/attempts use distinct namespaces; prior attempts' evidence is never overwritten.
- [ ] Uploads include manifests, checksums, receipts, and completion markers; partial uploads are distinguished.
- [ ] Logs/reports are redacted; sensitive raw evidence has separate storage, permissions, and retention.
- [ ] Evidence integrity is protected with digests/signatures or storage immutability where appropriate.
- [ ] Chain of custody records collector, accesses/exports, transfers, and redactions.
- [ ] Runners, collectors, and storage obey least privilege; jobs cannot delete their own audits.
- [ ] Cloud/registry/secret/deployment audits are linked to runs/jobs/identities.
- [ ] Scanner reports record tool/rule/database versions, input digests, and coverage.
- [ ] Deployment failures record resource actions, request IDs, and post-failure target states.
- [ ] Unavailable collectors have bounded buffers/retries/alerts and policies governing privileged actions.
- [ ] Incident holds prevent lifecycles from deleting related evidence.
- [ ] Alerts fire on anomalous cancellations, log gaps, digest mismatches, and evidence deletions.
- [ ] Negative tests cover runner kills, timeouts, cancellations, partial uploads, and duplicate retries.

If any item is unmet, record the job/stage, missing evidence type, compensating source, owner, and remediation deadline. Prioritize jobs authorized to read secrets, publish artifacts, sign, or modify production; these jobs require independent evidence even if the runner disappears.

## Conclusion

Failures, cancellations, and timeouts are the moments when pipelines most easily lose evidence. Stream logs and checkpoints off runners, bind all data to run/attempt/job/commit/runner identities, store execution state separately from evidence state, and mark partial outputs explicitly. Protect digests, signatures, timestamps, chain of custody, and audits; redact secrets before sharing; enforce retention and incident holds per policy. Cleanup hooks remain only a supplemental layer because runners can terminate before they execute. When evidence is collected continuously across runners, control planes, and related services, DevSecOps teams can reconstruct incidents, verify which actions occurred, and determine whether artifacts or environments were affected.
