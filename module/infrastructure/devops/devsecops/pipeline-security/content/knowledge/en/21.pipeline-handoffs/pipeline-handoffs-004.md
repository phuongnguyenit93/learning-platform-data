# Completion Events Do Not Imply Trusting All Outputs

A pipeline may emit a `completed`, `success`, or `finished` event to notify that a workflow has ended. This event is useful for orchestrating subsequent steps, but it only describes the execution state recorded by the CI platform. It does not prove that the source code is trustworthy, the workflow was permitted to run, the artifact was not altered, check results are complete, or outputs are safe to execute. A workflow running successfully from an untrusted pull request can still produce malicious binaries; a job can be configured to skip security gates and still end in success; an artifact can be replaced after upload.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, the receiving pipeline must treat a completion event as a signal to begin verification. Before using outputs, verify the event source, producer identity, repository/workflow/run/attempt, trigger, and source revision; then download the exact artifact and verify digest, signature, provenance, SBOM, and security gates against policy. Job-generated outputs—including JSON, dotenv, manifests, or reports—must be treated as untrusted data until verified. The receiving pipeline must make an independent decision based on evidence and its own permissions.

## 1. What Does a Completion Event Prove?

A completion event typically indicates that a workflow or pipeline ended and the platform recorded a conclusion. It does not automatically prove the quality or trustworthiness of generated content.

| Information from Event | Can Be Concluded | Cannot Be Concluded from That Information Alone |
|---|---|---|
| Run has ended | Orchestration transitioned to a terminal state | All security steps ran and completed properly |
| Conclusion is success | Platform's completion condition was considered successful | Source, workflow, runner, or artifact is safe |
| Workflow has expected name | Event contains that workflow name | Workflow ID, repository, and revision are in the allowlist |
| Artifact was uploaded | An object was stored in the repository | Content belongs to the right commit/run and is unaltered |
| Job reports scan pass | Job emitted a pass result | Scanner covered full scope, used the right policy, or was not spoofed |
| Event came from CI platform | An event emitter exists | Payload was not replayed, cross-project confused, or spoofed via another integration |

`completed` is an orchestration state; `trusted` is a security conclusion requiring separate evidence. Never use a `success: true` field or a completion webhook as the sole condition for signing, promoting, or deploying.

## 2. Distinguishing Run Status, Job Status, and Policy Outcome

CI platforms represent statuses differently. A workflow may complete successfully even when an optional job was skipped, a step was marked `continue-on-error`, or a security check was omitted from the dependency graph.

The receiving pipeline must clearly distinguish:

- **Run status:** whether the workflow is queued, in progress, completed, canceled, or timed out.
- **Run conclusion:** success, failure, canceled, neutral, skipped, or platform equivalent.
- **Job/step status:** whether each required job actually ran and finished properly.
- **Required checks:** whether essential security checks are present and evaluated by policy.
- **Policy decision:** whether the security controller concludes allow, block, exception-approved, or incomplete.
- **Artifact state:** which output was generated, uploaded, verified, and bound to which digest.

Do not infer that run success means every job passed. Inspect the list of required jobs/steps, dependency conditions, skipped jobs, retries, and scanner status. If a required check did not run or lacks evidence, the outcome should be incomplete/indeterminate per policy.

## 3. Authenticating the Event Source

Completion events may arrive from webhooks, event buses, CI APIs, queues, or workflow triggers. The receiving pipeline must verify the event's origin and integrity before using internal fields.

- Verify webhook signatures or the platform's official authentication mechanism.
- Check issuer, audience, tenant/organization, and project/repository.
- Verify the event type and supported schema version.
- Check timestamp, expiry, and request/event ID.
- Use nonces or idempotency mechanisms to prevent replay when events can trigger side effects.
- Do not trust `repository`, `workflow_name`, `actor`, or `conclusion` self-declared by an unauthenticated source.
- Cross-check the event against the CI API/control plane when confirming real runs and final states.
- Reject events with invalid signatures, expired timestamps, missing critical fields, or unauthorized projects.

Do not log webhook secrets or bearer tokens. If the platform provides an event delivery ID and request ID, retain them to investigate duplicate deliveries and retries.

## 4. Verifying Producer Run, Workflow, and Revision

After authenticating the event, verify the exact workflow that generated the output. Workflow names or branch names are insufficient because they can collide, change, or be spoofed in payloads.

Fields to verify:

- CI platform, organization/project, and repository ID.
- Workflow/pipeline ID, workflow path, and revision of the workflow definition.
- Run ID, attempt, job ID, and producer step that created the output.
- Trigger type: push, pull request, schedule, dispatch, tag, or other event.
- Head repository, head branch/ref, and full source commit SHA.
- For pull requests: head SHA, base SHA, merge SHA, and fork origin if applicable.
- Protected branch/tag status, review/required checks, and caller trust policy.
- Run conclusion and status of each required job/step.

A workflow named `release` running from a fork or unprotected branch does not automatically become a valid release producer. A successful run is also invalid if the workflow revision differs from the approved version or the trigger is outside the allowlist.

## 5. Checking the Exact Run ID and Attempt

A workflow can be re-run multiple times. Run ID, attempt, and job ID must be linked to the specific artifact.

- Obtain the run ID from the verified event rather than searching for the latest run on a branch.
- Verify the exact attempt that produced the artifact.
- Do not use artifacts from failed, canceled, or unselected attempts.
- Record the relationship between the original run and retried attempts.
- If a new attempt produces different outputs, create a new event/manifest rather than overwriting old results.
- When multiple jobs or matrix targets exist, identify which job/target produced each artifact.
- Do not combine outputs from multiple runs without a manifest and policy approval.

If an event is redelivered, the consumer needs an idempotency key or processed state to avoid deploying twice. If the same event ID carries a different payload, reject and investigate.

## 6. Verifying Source Revision and Trigger Source

An artifact can only be evaluated in the context of the source that produced it. The receiving pipeline must compare the producer's commit SHA against the revision required downstream.

- Use full commit SHAs, not just branches or tags.
- Verify that release tags point to approved commits.
- For pull requests, distinguish the head commit from the actual merge commit built.
- Check whether the head repository is a fork and the contributor's trust level.
- Verify the workflow file/reusable workflow revision independently of the source revision.
- Check whether workflow changes were reviewed per code owner/policy rules.
- Verify that the source commit in provenance matches the event and release record.

A completion event may describe a valid run while the source changed afterward. Downstream must use the immutable revision identified by the event, not check out the current branch again and assume it matches the built code.

## 7. Checking Required Jobs and Skip Conditions

A pipeline may include security jobs, yet dependency or condition configurations can cause them not to run. Therefore, the consumer must inspect the policy graph and the result of each required control.

Conditions to detect:

- SAST/SCA/secret scans skipped due to unexpected branch or event conditions.
- Security jobs set to `continue-on-error` or configured as non-blocking for release.
- Required checks renamed, deleted, or replaced with non-equivalent jobs.
- Scan jobs running on a different commit than the build commit.
- Stale scan reports reused for new source/artifacts.
- Workflow succeeding because the final job passed even though critical jobs were skipped.
- A matrix target or platform missing from aggregated results.
- Scanner timeouts, insufficient permissions, or unreadable source while the pipeline still emits a completion event.

Policies should list required jobs/checks by ID or stable identifier, not just display name. Store the policy version and evaluated workflow graph so decisions can be reconstructed.

## 8. Outputs and Artifacts Are Untrusted Data

Workflow-generated outputs can be influenced by source code, build scripts, dependencies, plugins, or runners. A syntactically valid manifest can still point to the wrong image; a dotenv report can overwrite variables; an archive can contain malicious scripts or symlinks.

Before use:

- Download artifacts from the exact repository, workflow, run ID, attempt, and artifact ID.
- Verify the artifact belongs to an authorized producer job.
- Recompute the digest and compare against the handoff manifest/provenance.
- Check signatures and attestations against an independent trust root.
- Validate schema, file types, sizes, and component counts.
- Extract in a sandbox; prevent path traversal, symlink escapes, and archive bombs.
- Do not execute scripts, binaries, or plugins solely because they came from a successful run.
- Do not use outputs to choose roles, clusters, namespaces, or deploy commands without authorization.
- Preserve original outputs and digests for investigation on mismatches.

If outputs were generated from PR/fork code, treat them as untrusted data even when the consumer runs in a protected workflow. Never run executables from artifacts inside jobs holding secrets or deploy permissions.

## 9. Verifying Digest, Signature, and Provenance

An artifact retrieved from the right run can still be altered in the registry, cache, or transit. Digests identify content; signatures and provenance identify who created it and by what process.

Verification process:

1. Identify the artifact ID and storage location from the verified event.
2. Download the exact artifact from the verified run/attempt.
3. Compute the digest of the received content.
4. Compare the digest with the event/manifest and registry metadata.
5. Verify the signature using an independently governed trust root.
6. Check provenance subject digest, source repository/commit, workflow revision, and builder identity.
7. Check that SBOM, scan results, and policy decisions reference the same digest.
8. Reject if the signature is invalid, provenance is missing, or the subject mismatches.

Never fetch public keys or trust roots from the untrusted artifact itself. If an artifact is copied or repackaged, store source and destination digests along with transformation evidence.

## 10. Evaluating Provenance and Builder Identity

Provenance must indicate which builder produced the artifact, from which sources/materials, and by which workflow. The consumer should check claims against policy rather than merely verifying cryptographic signatures.

Key claims:

- Subject digest matches the downloaded artifact.
- Source repository and commit are in the allowlist.
- Workflow identity/path and revision are approved.
- Builder identity/issuer belongs to a trusted platform.
- Run ID/attempt match the event and producer record.
- Materials/dependencies are described or linked to the SBOM.
- Build parameters and environment comply with policy.
- Attestation was created within a valid window and has not been revoked.

A valid signature only proves the signer corresponds to a key/trust policy. If the signer identity is overly broad or the builder is compromised, the artifact may still be unsafe. Identity and source claims must be bound to trust policy.

## 11. Independently Verifying Scanner Results and Security Gates

Do not trust a producer-generated `security_passed=true` output without verifiable evidence. The consumer should retrieve or verify gate outcomes via records with immutable identifiers.

- Scanner/version and rule pack used.
- Commit or artifact digest scanned.
- Scan scope and required jobs/checks.
- Findings, triage, suppressions, and time-bound exceptions.
- Outcome: passed/failed/incomplete.
- Policy ID/revision, thresholds, and evaluation timestamp.
- Run ID/attempt and scanner/builder identity.

If downstream policy requires a fresh scan, re-run the scanner on the received artifact digest. Never reuse reports from another commit or digest. If a scanner did not run or the report cannot be retrieved, the status is incomplete rather than pass.

## 12. Protecting the Workflow Receiving Completion Events

The downstream workflow may run in a more trusted context than the source workflow. This is a common risk point when the receiving workflow has secrets or write permissions.

- Do not check out and execute pull request/fork code in jobs holding production secrets.
- Do not forward tokens from the source workflow to the receiving workflow.
- Issue a new identity via OIDC/secret manager after verifying the event and source.
- Restrict permissions to read-only for artifact download/inspection steps.
- Separate data-verification jobs from signing/publishing/deploying jobs.
- Use ephemeral runners for handling untrusted artifacts.
- Do not let outputs from the source workflow drive shells or choose credentials.
- Protect the consumer workflow definition via reviews, pinning, and code owners.

With GitHub Actions `workflow_run`, the receiving workflow may have privileges and secrets of the target repository. Treat artifacts from the source workflow as untrusted, verify `workflow_id`, repository, event, head SHA, conclusion, and run ID, and never run scripts packaged inside artifacts before verification.

## 13. CI Platform Considerations

### GitHub Actions

- `workflow_run` fires when a source workflow completes; the consumer must verify workflow ID, repository, event, head repository/ref/SHA, conclusion, and run ID.
- Use the exact run ID to download artifacts; never query the latest artifact by name.
- Distinguish `workflow_run` from `workflow_call`: reusable workflows share execution context under distinct semantics, whereas workflows triggered by `workflow_run` execute as separate runs.
- Restrict `permissions` on the receiving workflow; do not grant `contents: write`, `actions: write`, or `id-token: write` unless necessary.
- Do not execute scripts or binaries from PR/fork workflow artifacts.
- If report upload is needed, validate the data before sending it using a narrowly scoped token.

### GitLab CI

- Pipeline completion webhooks or downstream triggers must be authenticated and cross-checked for project ID, pipeline ID, source, ref, SHA, and status via the API/control plane.
- Do not trust only upstream-forwarded variables or dotenv reports.
- Verify that required jobs/artifacts completed and artifacts bind to the exact pipeline/job.
- Restrict `CI_JOB_TOKEN` and cross-project permissions; do not grant broad tokens to every downstream pipeline.
- Check merge request pipelines and protected refs before permitting deployment.

### Jenkins

- `post { success }` or downstream `build` steps only describe job outcomes per Jenkins configuration.
- Verify build number, job path, SCM revision, parameters, and artifact fingerprint/digest.
- Do not use upstream-passed parameters or environments as sole evidence.
- Check `Job/Build` permissions, credential bindings, and folder/job ownership.
- Store upstream/downstream build number relationships and artifact fingerprints.

Field/API names vary across platform versions. Use official APIs and verify actual semantics before enforcing policies.

## 14. Preventing Replay and Handling Late Events

Webhooks or event queues may redeliver an event on retries, timeouts, or slow acknowledgments. A valid replayed event can cause duplicate deployments or reuse stale approvals.

- Use unique event delivery IDs/request IDs and store processed state.
- Bind events to run ID, attempt, source SHA, artifact digest, and target.
- Check timestamps/expiry and signatures.
- Use idempotency keys for promotions/deployments.
- Do not reuse approvals if the digest or environment changes.
- Handle late events by checking current state and release records; never automatically switch to the newest artifact.
- If an old event is superseded by a new run, keep the old record without silently substituting new outputs.
- Detect the same event ID arriving with different payloads.

The consumer must handle terminal states consistently. If the API reports still-running while the event says completed, or run metadata is out of sync, wait/re-evaluate per policy instead of proceeding with unstable data.

## 15. Race Conditions Between Completion Events and Artifact Availability

Some platforms emit completion events around the time artifacts are persisted or metadata is updated. Consumers may receive events before artifacts are downloadable or provenance is published.

- Verify via API that the run is truly in a terminal state.
- Verify the artifact ID appears in the listing for the exact run/attempt.
- Confirm upload completion and readiness of digest/metadata.
- If data is not yet ready, retry with limits and backoff; never fall back to another artifact.
- Set an overall timeout and record incomplete status if the limit is reached.
- Emit handoff events only after the producer completes uploads and creates manifests/attestations in the defined order.
- Use versioned manifests with digests to prevent consumers from reading partial artifact sets.

Artifact download retries must preserve linkage to the source run. Each retry should retain the same event/run/artifact ID and log correlation ID.

## 16. Handling Mismatches and Insufficient Evidence

The receiving pipeline must have clear behavior when data is contradictory or missing.

| Scenario | Safe Action |
|---|---|
| Invalid event signature | Reject event, log audit, and investigate origin |
| Repository/workflow not in allowlist | Reject handoff |
| Run not completed or conclusion unacceptable | Do not download/use output for release |
| Required job skipped | Mark incomplete or block per policy |
| Source SHA mismatches release record | Reject artifact and require re-evaluation |
| Artifact does not belong to run/attempt | Quarantine and investigate |
| Digest mismatch | Halt pipeline, preserve evidence, and inspect registry/transport |
| Missing or invalid provenance/signature | Do not promote/deploy |
| Missing or stale scan report | Re-run scan or block per policy |
| Replayed event | Return idempotent result or reject duplicate effect |
| Artifact not yet available | Bounded retry on the same artifact ID; no fallback |
| Invalid output schema | Reject before parsing or executing |

Never auto-correct data or pick a "close enough" output to keep the pipeline moving. If an emergency exception is required, require approval bound to digest, target, reason, expiration, and compensating controls.

## 17. Example Decision Record for a Completion Event

The following JSON illustrates a record proving the consumer verified the event before using artifacts. This is not a mandatory schema for any specific CI platform:

```json
{
  "event_id": "<delivery-id>",
  "event_type": "workflow.completed",
  "received_at": "<UTC-timestamp>",
  "producer": {
    "platform": "ci.example.invalid",
    "repository_id": "<repository-id>",
    "workflow_id": "<workflow-id>",
    "workflow_revision": "<workflow-commit-sha>",
    "run_id": "<run-id>",
    "attempt": 1,
    "conclusion": "success"
  },
  "source": {
    "commit": "<full-source-sha>",
    "ref": "refs/heads/main",
    "trigger": "push"
  },
  "artifact": {
    "artifact_id": "<artifact-id>",
    "digest": "sha256:<artifact-digest>"
  },
  "verification": {
    "required_jobs_complete": true,
    "provenance_verified": true,
    "scan_policy_revision": "<policy-revision>",
    "decision": "allow"
  },
  "consumer": {
    "workflow_run_id": "<consumer-run-id>",
    "identity": "<verified-workload-identity>"
  }
}
```

Boolean fields in the record reflect the results of verification steps, not data trusted solely because the producer sent it. The consumer must store references and digests of supporting evidence for each conclusion. Do not put tokens, secrets, or raw environments into the record.

## 18. Example Verification Flow Before Using Outputs

```mermaid
flowchart TD
    A[Receive completion event] --> B[Verify event signature, issuer and freshness]
    B --> C[Fetch producer run from CI control plane]
    C --> D[Check repository, workflow, revision, trigger and attempt]
    D --> E[Verify required jobs and policy result]
    E --> F[Download artifact by exact run and artifact ID]
    F --> G[Validate schema, digest, signature and provenance]
    G --> H{All trust checks pass?}
    H -->|No| I[Reject/quarantine and preserve evidence]
    H -->|Yes| J[Consumer applies its own authorization and policy]
    J --> K[Use exact verified output]
    K --> L[Record consumer decision and deployment linkage]
```

Consumer authorization must still execute after verifying the producer. A valid artifact does not itself grant deploy permission; the receiving pipeline must inspect caller, environment, approval, and its own identity permissions.

## 19. Completion Event and Output Verification Checklist

- [ ] Event signature/issuer/audience/schema are verified.
- [ ] Event ID, timestamp, expiry, and replay/idempotency are checked.
- [ ] Repository/project ID and workflow ID/path are in the allowlist.
- [ ] Workflow revision and source commit SHA are recorded and verified.
- [ ] Run ID, attempt, job ID, and trigger match event/control plane.
- [ ] Run conclusion and each required job/check are verified separately.
- [ ] Skipped, canceled, `continue-on-error`, and incomplete scans are handled per policy.
- [ ] Artifacts are downloaded by exact run/attempt/artifact ID, never by `latest`.
- [ ] Digests are recomputed; signatures/provenance subjects match content.
- [ ] SBOM, scan reports, and gate decisions reference the exact digest/revision.
- [ ] Outputs/manifests/dotenvs are schema-validated and treated as untrusted prior to verification.
- [ ] Scripts/binaries from PRs/forks are not executed in jobs with secrets or deploy permissions.
- [ ] Consumer uses a separate identity and performs independent authorization.
- [ ] Race conditions/artifact availability have bounded retries on the same artifact ID.
- [ ] Mismatches or missing evidence lead to reject/incomplete, never fallback.
- [ ] Audit records link event, producer run, artifact digest, consumer run, and deployment.

## 20. Records to Retain for Auditing

For each completion event and output usage, retain:

1. **Event:** event/delivery ID, event type, signature/issuer, receipt time, source timestamp, schema version, and correlation ID.
2. **Producer:** platform, repository/project ID, workflow ID/revision, run ID, attempt, job, trigger, ref, and conclusion.
3. **Source:** commit SHA, PR/head/base/merge SHA if applicable, fork status, protected ref, and review evidence.
4. **Required checks:** job/step ID, status/conclusion, scanner version, policy revision, skipped/incomplete reason, and result.
5. **Artifact:** artifact ID, repository, recomputed digest, upload timestamp, manifest, and retention.
6. **Trust evidence:** signature, provenance, builder identity, SBOM, scan report, and digest of each piece of evidence.
7. **Consumer:** consumer workflow/run/attempt, identity, authorization decision, input validation, and consumed output.
8. **Response:** reject/quarantine, retries, mismatches, exceptions, approver, and remediation actions.
9. **Deployment:** release ID, environment, approved digest, deployment ID, and runtime digest.
10. **Integrity/retention:** storage location, access controls, audit logs, holds, retention period, and deletion events.

Review whenever changing event triggers, CI platforms, artifact APIs, workflow dependencies, or release policies. A completion event should only initiate the next verification step. Use outputs only after proving origin, run, revision, digest, provenance, and policy compliance; the receiving pipeline must still independently decide permissions and permitted actions.
