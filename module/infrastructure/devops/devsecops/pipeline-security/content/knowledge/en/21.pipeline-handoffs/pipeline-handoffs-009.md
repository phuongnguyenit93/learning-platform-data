# Handling Retries, Duplicates, and Changed Input Conditions

Pipelines are commonly triggered by webhooks, pushes, pull requests, schedules, manual actions, or other pipelines. These events can be resent on network timeouts, missed responses, or platform uncertainty about whether a previous invocation completed. A job can also be retried after transient failures, manually re-run, or launched concurrently by two triggers. Meanwhile, source branches, dependencies, configurations, approvals, or input artifacts may have changed. If a pipeline relies only on job names or previous run states, it can process the same request twice, overwrite newer results with older ones, or deploy an artifact that no longer matches approved conditions.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, cross-pipeline handoffs must tolerate retries, duplicate events, and input changes. Each request must be distinctly identified, handoff state persisted durably, operations designed idempotently, shared resources locked or concurrency-controlled, and inputs frozen and verified by digest. When conditions change, the pipeline must explicitly decide whether to continue, cancel, spawn a new run, or require re-approval. Never assume the platform guarantees exactly-once event delivery.

## 1. Why Retries and Duplicates Are Normal Scenarios

In distributed systems, a sender may not know whether the receiver succeeded. For example, pipeline A calls an API to trigger pipeline B. B creates a run successfully, yet the response times out. A resends the request. Without duplicate detection in B, two runs may build, publish, or deploy concurrently.

Common causes of duplication:

- Webhooks resent due to endpoint timeouts or network errors.
- Message brokers redelivering messages when consumers fail to acknowledge in time.
- Operators clicking retry or rerun when results are not immediately visible.
- Schedulers creating two runs due to overlapping schedules, clock drift, or slow workers.
- Two different triggers requesting the same release: push event and release event.
- A job retried after completing side effects but before persisting state.
- An upstream pipeline sending the same artifact multiple times to downstream.
- A runner disconnecting and the control plane restarting the job while the old process has not fully stopped.

Retries can be essential for recovering from transient faults. Problems arise when a retry fails to distinguish among operations that have not run, are currently running, have completed, or partially completed.

## 2. Distinguishing Event, Request, Run, and Attempt

Do not use a single ID across all layers. Different identifiers serve distinct purposes:

| Identifier | Meaning | Example |
|---|---|---|
| Event ID | A single event emitted by the source system | Webhook delivery ID |
| Request/handoff ID | A business request requiring downstream processing | Release request ID |
| Run ID | A single pipeline execution created by the control plane | CI workflow run |
| Attempt ID | A single try within the same run or execution | Retry attempt 2 |
| Artifact digest | Immutable content produced or handed off | SHA-256 or OCI digest |
| Idempotency key | Key identifying the same logical operation | Promote request key |
| Correlation ID | Links logs and traces across multiple systems | Trace/request correlation |

One event can create one request; one request can have multiple runs or attempts; one run can create multiple artifacts. An idempotency key should represent the logical operation to deduplicate, not necessarily matching the event ID or run ID.

For example, a redelivered webhook may share the same event ID across two separate deliveries. An operator may intentionally create a new run for the same source commit with a different intent. Conversely, two distinct event IDs may represent a single request to promote the same digest to the same environment. Keys must be chosen according to action semantics.

## 3. Idempotency: Rerunning Without Unintended Side Effects

An idempotent operation can be executed multiple times with the same inputs while producing the same final state as executing once. This does not mean every pipeline step must re-run in full; it means side effects need mechanisms to detect or inspect state prior to execution.

Examples:

- Creating a deployment record by request ID via insert-if-absent.
- Promoting an artifact by digest; if the digest already exists at the destination, return completed status.
- Creating an immutable release tag; if the tag exists with the same digest, confirm it; if it points to a different digest, reject.
- Updating deployment status via compare-and-swap from the expected state.
- Creating a cloud resource with a stable name/identity and checking configuration before updating.

Not every operation is naturally idempotent. Sending notifications, billing/charging, incrementing versions, rotating credentials, or running migrations can cause new side effects on every call. For such steps, enforce idempotency keys at the target service, transactions, or state verification alongside handling uncertain outcomes.

## 4. Choosing Semantically Correct Idempotency Keys

An idempotency key must remain stable across redeliveries of the same operation, yet change when the business request genuinely differs.

A key for a deployment request can be constructed from:

- Service or application ID.
- Target environment.
- Artifact digest.
- Release/change request ID.
- Operation type, such as deploy or rollback.
- Handoff schema version.

Example representation:

~~~text
deploy/<service-id>/<environment>/<artifact-digest>/<change-id>/v1
~~~

Never include secrets, access tokens, or sensitive data in keys. If components must be hashed, canonicalize ordering and encoding first so two producers never compute different keys for the same request.

Do not use run ID alone as an idempotency key if retries spawn new runs for the same operation. Likewise, do not use commit SHA alone if the same commit can be deployed multiple times to different environments or under different change requests.

## 5. Persisting Durable Handoff State

The consumer must record requests before or atomically with side effects to handle restarts safely. A handoff record may include:

- Idempotency key and request ID.
- Producer identity, repository/project, and workflow revision.
- Event ID, run ID, attempt, and receipt timestamp.
- Source commit, artifact digest, and provenance reference.
- Target environment or resource.
- Processing state and update timestamp.
- Lease/lock owner if currently processing.
- Side-effect outcome or reference to deployment/promotion.
- Error classification, retry count, and next retry timestamp.

Common states:

| State | Meaning | Action on Receiving Same Key Again |
|---|---|---|
| RECEIVED | Request received, not yet processed | Claim via transaction |
| PROCESSING | A worker is currently processing | Do not run in parallel; check lease/heartbeat |
| SUCCEEDED | Side effect completed and recorded | Return previous result |
| RETRYABLE_FAILED | Transient failure, eligible for retry | Retry with backoff and limits |
| PERMANENT_FAILED | Invalid input or policy violation | Do not auto-retry; require modified request |
| UNKNOWN | Uncertain whether side effect occurred | Reconcile target system state before retrying |
| CANCELLED/SUPERSEDED | Request canceled or replaced by a newer request | Refuse further processing |

Never mark `SUCCEEDED` before verifying the side effect completed. If a side effect succeeds yet state persistence fails, a retry could duplicate actions; this is why target-system reconciliation is essential.

## 6. Preventing Two Consumers from Processing the Same Request

Two workers may read the same message before either writes state. Use atomic claims or time-bounded locks:

- Unique constraint on the idempotency key.
- Transaction to create/claim the record.
- Compare-and-swap state from `RECEIVED` to `PROCESSING`.
- Leases with expiration and heartbeats so another worker can take over if the old worker dies.
- Resource/environment locks when operations cannot run concurrently.

Locks must not live indefinitely. If a worker hangs, the lease must expire so the system can recover. However, an expired lease does not prove the old worker stopped; side effects at the target system may still be in flight. Use fencing tokens or monotonically increasing versions so target systems reject operations from old workers after a new lease is granted.

Do not rely on lockfiles inside ephemeral workspaces to coordinate across runners. State and locks must live in shared storage with atomicity, access controls, and proper auditing.

## 7. Controlled Retries by Error Class

Do not retry all errors identically. Classify errors first:

| Error Type | Examples | Action |
|---|---|---|
| Transient | Timeout, 429, temporarily unavailable service | Retry with backoff, jitter, and limits |
| Throttling | API rate limits, registry upload throttling | Respect `Retry-After` or quotas |
| Permanent input | Malformed digest, unauthorized repository | Stop; fix request or policy |
| Policy rejection | Invalid signature, missing approval | Do not auto-retry; address root cause |
| Conflict | Resource modified by another request | Read latest state and resolve conflict |
| Unknown outcome | Timeout after sending side effect | Reconcile target system before retrying |
| Partial failure | Some steps succeeded, later step failed | Resume from checkpoint or run compensation |

Use exponential backoff with jitter to prevent thundering-herd retries across workers. Enforce maximum retry counts, total duration, and retry budgets. Once limits are exceeded, transition the request to manual intervention, preserve evidence, and notify owners.

Retries should only repeat steps that are safe or guarded by idempotency. If a deploy command can create a new revision on every invocation, check current state before resending.

## 8. Never Assume Exactly-Once Delivery

Message brokers or CI providers may advertise delivery semantics like at-least-once. Even when a platform offers stronger guarantees within a narrow scope, side effects spanning multiple systems do not share a single transaction.

For example, a consumer receives an event, calls a cloud API to create a deployment, and then writes to a database. If the cloud API succeeds yet the consumer loses connectivity before writing the database, the system cannot know from internal records alone whether the side effect occurred.

Practical designs should assume:

- Events may arrive multiple times.
- Events may arrive out of order.
- Consumers may crash mid-flight.
- Responses may be lost after side effects succeed.
- A request may be picked up by multiple workers without atomic claims.
- Target systems have independent state and eventual consistency.

Achieve near "business-level once" behavior through deduplication, idempotency, state reconciliation, and auditing—not by trusting generic pipeline-wide exactly-once promises.

## 9. Freezing Inputs to Avoid Running on Changed Data

A handoff must not pass only a branch or tag for downstream to resolve at runtime. Branches, tags, dependency ranges, base images, or configurations can change between request creation and consumer execution.

Input bundle to freeze:

- Source commit SHA.
- Workflow definition revision.
- Artifact digest and package coordinates.
- Dependency lockfile digest or critical materials.
- Container base image digest.
- Approved configuration snapshot/version.
- Environment and deployment target.
- Approval/change request reference.
- Handoff contract schema/version.

The consumer verifies these values before processing. If a producer sends branch `main`, the consumer must pull the commit SHA from the verified run and record it; never resolve `main` again and assume content remained unchanged.

Immutable inputs ensure retries process the exact same object. To use newer source or config, create a new request or mark the old request `SUPERSEDED`.

## 10. Handling Input Changes Between Runs

A request may be received when commit A is the head of a branch, yet by retry time the branch points to commit B. Never silently swap A for B within the same request.

Decision rules:

- **Artifact digest unchanged, evidence still valid:** may retry the same request if other conditions still hold.
- **Source commit changed yet artifact already frozen:** process according to the approved artifact's digest and provenance; never fetch new source to silently rebuild.
- **Artifact digest changed:** create a new request, re-run security gates, and require fresh approval if policy mandates.
- **Workflow revision changed:** verify the new revision; never reuse old workflow approvals/provenance for new artifacts.
- **Dependency or base image changed:** produce a new build and new evidence.
- **Environment/configuration changed:** re-evaluate policies and approvals bound to the new target.
- **Approval expired or revoked:** halt handoff until valid approval exists.

Record both initial inputs and current inputs for investigation. Never overwrite an old request with new values, as that erases decision history.

## 11. Checking Freshness of Approvals and Security Evidence

Approvals, scan results, and provenance can expire when context changes. Immediately before executing side effects, verify:

- Approval is unexpired, unrevoked, and bound to the exact digest/environment.
- Findings or risk exceptions have not expired.
- Scan results are fresh enough per policy and reference the exact digest.
- Certificate/signer identity remains acceptable.
- Artifact has not been quarantined or revoked.
- Deployment window and change record remain valid.
- Current policy version has not introduced new requirements since prior approval.

Do not treat a recent timestamp as sufficient proof. A fresh scan on an old digest does not verify a new digest; a fresh approval for a version string does not guarantee the package was not overwritten.

If evidence expired, non-side-effect verification steps may be re-run. If the artifact or inputs changed, rebuild/rescan/re-approve per policy rather than merely refreshing timestamps.

## 12. Pipeline Handoffs Require Explicit Contracts

Producer and consumer must agree on message schemas and semantics. A handoff contract should define:

- Schema version and required fields.
- Producer identity and accepted trigger types.
- Request ID, idempotency key, and correlation ID.
- Source commit, workflow revision, run/attempt.
- Artifact digest, provenance/signature reference, and evidence.
- Environment/target and requested action.
- Approval/change reference and expiration.
- Representations of retry, cancellation, supersede, and permanent failure.
- Consumer response, final status, and error codes.

Never let consumers guess missing fields or apply defaults that alter security behavior. If a schema version is unsupported, reject explicitly and preserve the message for investigation. When changing contracts, introduce a new version and a time-bound compatibility plan.

### 12.1. Example Handoff Payload

~~~json
{
  "schemaVersion": "1",
  "requestId": "release-request-7842",
  "idempotencyKey": "deploy/service-a/prod/sha256-DIGEST/change-7842/v1",
  "correlationId": "trace-91a2",
  "producer": {
    "repositoryId": "repo-123",
    "workflowRevision": "WORKFLOW_COMMIT_SHA",
    "runId": "run-456",
    "attempt": 2
  },
  "source": {
    "commit": "SOURCE_COMMIT_SHA"
  },
  "artifact": {
    "reference": "registry.example.invalid/service-a@sha256:DIGEST",
    "digest": "sha256:DIGEST",
    "provenanceReference": "evidence/provenance/attestation-456"
  },
  "target": {
    "environment": "production"
  },
  "approval": {
    "changeId": "change-7842",
    "expiresAt": "2026-12-14T18:00:00Z"
  }
}
~~~

This is an illustrative payload, not a standard schema. The consumer must still verify producer, run, and approval via trusted sources; never trust JSON values solely because the message is structured. Never place secrets or bearer tokens in payloads. Use access-restricted references to retrieve evidence.

## 13. Handling Out-of-Order Messages

Events can arrive late or out of order. For example, `release-approved` arrives after `release-cancelled` due to retries or queue partitions. Consumers need version/sequence numbers or conditional state transitions:

- Permit only valid transitions, such as `RECEIVED` to `PROCESSING`.
- Reject stale events if their sequence is lower than recorded state.
- Query current approval instead of trusting a stale approval event.
- Prevent `SUCCEEDED` from being overwritten by `PROCESSING` from a late-arriving message.
- Record processed event IDs for deduplication.
- When ordering cannot be determined, read authoritative state from the resource-owning system.

Do not order solely by producer timestamps if clocks may drift. Prefer sequence numbers or versions issued by a consistent control plane/database.

## 14. Limiting Contention When Multiple Pipelines Affect One Resource

Two release requests may both attempt to deploy a service to production. If both validate against stale state and deploy together, the older request can overwrite the newer one.

Measures:

- Serialize by service/environment or resource key.
- Use a deployment controller with queues and policies.
- Check expected current digest/version before updating.
- Use compare-and-swap or optimistic concurrency.
- Use fencing tokens so older workers cannot write after newer workers.
- Define precedence policy: whether a newer release supersedes or must wait for the current release to finish.
- Record desired and actual state to reconcile when jobs fail.

Locks only prevent contention if the target system also respects locks/versions. If an older job still holds credentials and can call APIs after lock expiration, enforce short-lived tokens/sessions or fencing at the target resource.

## 15. Handling Partial Side Effects and Compensation

A pipeline handoff may complete several steps before failing:

1. Artifact was copied to the target registry.
2. Promotion metadata was recorded.
3. Approval expired before deployment.
4. Deployment controller partially updated the workload.
5. Job lost connectivity before writing final status.

Do not re-run everything blindly without checking which steps already finished. Use checkpoints and per-step status:

| Step | State to Record | On Retry |
|---|---|---|
| Fetch artifact | Downloaded and verified digest | Reuse exact digest or re-fetch by digest |
| Verify evidence | Policy version and decision | Verify freshness before reusing |
| Promote | Source/destination digest and promotion ID | If same digest already promoted, return existing result |
| Approve | Approval ID, scope, and expiry | Check approval remains valid |
| Deploy | Target, desired digest, operation ID | Reconcile actual state before resending |
| Record result | Deployment ID and final status | Write idempotently by request ID |

Compensation is corrective action when transactions cannot be rolled back. For instance, if artifact promotion succeeded yet deployment was rejected, keep the artifact in release candidate or quarantine rather than deleting arbitrarily. If deployment partially updated, the controller must reconcile or roll back to a verified digest. Compensation itself can create side effects and needs its own idempotency.

## 16. Example Idempotent Processing at the Consumer

The pseudocode below illustrates the logic. Actual storage and APIs must provide transactions/unique constraints or equivalent primitives.

~~~text
on_handoff(message):
  validate_schema(message)
  verify_producer_and_request(message)
  verify_artifact_digest_and_provenance(message)

  key = message.idempotencyKey
  record = atomic_get_or_create(key)

  if record.state == SUCCEEDED:
      return record.previous_result

  if record.state == PROCESSING and record.lease_is_valid:
      return ACCEPTED_ALREADY_PROCESSING

  claim = atomic_claim_with_new_fencing_token(key)
  if claim.failed:
      return RETRY_LATER

  revalidate_input_and_approval(message)
  reconcile_target_state(message)

  if target_already_matches(message.artifact.digest):
      save_success_once(key, target_reference)
      return target_reference

  perform_side_effect_with_operation_id(key, claim.fencing_token)
  verify_actual_target_digest(message.artifact.digest)
  save_success_once(key, target_reference)
  return target_reference
~~~

The critical points are verifying inputs and approvals immediately before side effects, atomic claiming, reconciling target state, and idempotent result persistence. Do not treat this pseudocode as a complete distributed transaction; if the target system does not support operation IDs or fencing, design appropriate reconciliation and accept an `UNKNOWN` state when side-effect occurrence is uncertain.

## 17. Avoiding Infinite Retries and Load from Poison Messages

A failing message can cause retry storms, exhaust workers, or deplete registry/cloud API quotas. Enforce:

- Maximum retry count and maximum duration limits.
- Exponential backoff with jitter.
- Respect rate limits and `Retry-After`.
- Dead-letter queues or manual-intervention states after thresholds.
- Limits on payload size, schema depth, and reference counts.
- Producer authentication before downloading artifacts or calling expensive services.
- Concurrency limits per repository/service/environment.
- Break loops where pipeline A triggers B and B triggers A without termination conditions.
- Alert when the same key retries repeatedly or a producer emits anomalous request volumes.

Do not log secrets or full sensitive payloads during retries. Log request ID, event ID, digest, error code, and controlled references for investigation.

## 18. Observing and Auditing the Handoff Lifecycle

Logs/traces must connect steps via correlation ID while preserving separate identifiers:

- Producer repository, workflow revision, run ID, and attempt.
- Event ID, request ID, idempotency key, and schema version.
- Consumer identity, worker ID, and lease/fencing token reference.
- Source commit, artifact digest, and provenance reference.
- Target environment/resource and expected current version.
- Retry count, delay, error class, and final state.
- Approval/change ID and expiry.
- Side-effect operation ID, actual digest/version, and reconciliation outcome.
- User or service that canceled, superseded, or manually intervened.

Audit logs should go to a system independent of runners and consumers. Never store tokens, secrets, or private keys. For production operations, deployments must be traceable back to handoff requests, artifact-producing runs, and verified evidence.

## 19. Testing Retries, Duplicates, and Input Drift

Do not test only the happy path. Simulate:

- Sending the same event two or more times.
- Sending two distinct event IDs sharing the same idempotency key.
- Timeout after side effect succeeds yet before response returns.
- Worker crashing after claim, before side effect, and after side effect.
- Two workers claiming the same request concurrently.
- Lease expiring while the old worker is still running.
- Out-of-order message arrival.
- Approval revoked between verification and deployment.
- Branch/tag moving after request creation.
- Artifact digest changing while downstream retries.
- Registry or cloud API returning 429/5xx and then recovering.
- Pipeline canceled mid-way through partial promotion/deployment.

Expected outcomes:

- One logical request produces no duplicate side effects.
- Old workers cannot overwrite results of new workers.
- Changed inputs are never silently substituted within the same request.
- Expired/revoked approvals or evidence halt execution.
- Retries only repeat safe steps or reconcile before re-running.
- Every `UNKNOWN`, conflict, and permanent failure has an owner and audit record.

## 20. Checklist for Handling Retries, Duplicates, and Changed Inputs

- [ ] Event ID, request ID, run ID, attempt, and idempotency key have distinct semantics.
- [ ] Idempotency keys remain stable for the same operation and change when business requests differ.
- [ ] Consumer persists durable handoff state with unique constraints or atomic claims.
- [ ] Side effects have operation IDs/idempotency guards or reconciliation mechanisms.
- [ ] Two workers cannot process the same request simultaneously without coordination.
- [ ] Leases/locks have appropriate expiry, heartbeats, and fencing.
- [ ] Retries distinguish transient, permanent, conflict, partial, and unknown outcomes.
- [ ] Backoff, jitter, retry budgets, rate limits, and dead-letter handling are configured.
- [ ] Source commit, workflow revision, dependencies/materials, and artifact digest are frozen.
- [ ] Input drift creates a new request or supersedes the old request; values are never silently swapped.
- [ ] Approval, scan, signature, and provenance freshness are checked immediately before side effects.
- [ ] Out-of-order messages cannot regress state or deploy older artifacts.
- [ ] Multiple pipelines modifying the same resource are serialized or use optimistic concurrency.
- [ ] Partial side effects have checkpoints, reconciliation, and compensation.
- [ ] Logs/audits link producer, consumer, request, digest, retries, and deployment.
- [ ] Duplicates, timeouts, worker crashes, races, approval revocations, and input drift have been tested.

## Conclusion

Retries and duplicate events are normal characteristics of distributed pipelines. Safe handoffs require semantically accurate request identification, durable state persistence, atomic claims and idempotency for side effects, and target-system state reconciliation when outcomes are uncertain. Inputs must be frozen by commit, workflow revision, dependencies, and artifact digest; if they change, issue a new request or mark the old request superseded. Approvals and security evidence must be re-verified immediately before privileged actions. With bounded retries, coordination, reconciliation, and complete audits, pipelines can recover from transient errors without causing duplicate deployments or acting on stale inputs.
