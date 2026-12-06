# Idempotency and Step-by-Step Re-run Conditions

Deployment pipelines often consist of multiple steps: downloading artifacts, validating configuration, provisioning infrastructure, running migrations, updating workloads, shifting traffic, and verifying post-release state. A step can fail due to a timeout or connection drop even though the operation on the target system has already completed. If the pipeline re-runs completely without knowing which steps already produced impacts, it can create duplicate resources, send notifications twice, write duplicate data, or execute an irreversible operation.

**Idempotency** ensures an operation can be executed again while keeping the final state equivalent to executing it once. Combined with checkpoints, step states, and explicit re-run conditions, idempotency makes deployment automation resilient when jobs are interrupted. This is a core foundation of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, especially for CI/CD, migrations, IaC, and multi-step rollout workflows.

## 1. Why Pipelines Need Safe Re-runs

In distributed systems, a pipeline does not always know for sure whether an operation on the target system has occurred. For example, a job sends a request to create a release to the deployment API. The server creates the release, but the response is lost in transit. The pipeline times out and marks the step failed, even though the release actually exists.

If the create-release command runs again without checking state, the system might create a second release or repeat side effects. Similar situations happen when:

- A runner terminates after the cloud provider already created a resource.
- A job times out after the database already committed a transaction.
- The pipeline loses connection after publishing a message but before recording the result.
- An agent restarts while updating configuration files.
- A rollout replaced part of the replicas before being interrupted.
- An operator clicks re-run because the UI has not displayed results yet.

Therefore, a “job failed” status does not necessarily mean “no impact occurred.” Before re-running, determine whether the operation can be safely repeated and what the actual state on the target system is.

## 2. Defining Idempotency

An operation \(f\) is idempotent if applying it once or multiple times leads to the same final state:

\[
f(f(x)) = f(x)
\]

Where \(x\) is the initial state. For example, configuring desired replica count to 4 is idempotent if every execution sets the desired replica count to 4. Running this command multiple times does not increase the replica count further.

Conversely, “increment replicas by 1” is not idempotent. If run three times, the replica count increases by three. “Add 100 to balance” is also not idempotent; repeating it corrupts data.

| Operation | Idempotent? | Reason |
|---|---|---|
| Set desired replicas to 4 | Yes | Subsequent runs still set desired state to 4 |
| Increment replicas by 1 | No | Each run mutates state further |
| Ensure directory exists | Yes | If the directory exists, subsequent runs create nothing new |
| Create a new account without duplicate check | No | Can create multiple accounts |
| Set config value to INFO | Yes | Runs set the exact same value |
| Send a new email on every run | No | Each run produces an additional external impact |

Idempotency refers to the final state of an operation, not that repeat runs consume zero resources. A desired-state operation may still generate API requests or logs each time it is called.

## 3. Idempotency vs. Successful Re-run

A step succeeding on re-run does not prove it is idempotent. For example, re-sending a message might return HTTP 200 twice while creating two records on the consumer. Similarly, a deploy command might report success both times while creating a new resource with a random name each time.

Distinguish between:

- **Idempotent:** repeated execution causes no further business state changes after the first run.
- **Retryable:** can be retried upon failure under defined conditions and limits.
- **Repeatable:** can be executed again in a given context, though results may differ or produce additional impacts.
- **Resumable:** can continue from a completed point instead of starting over from the beginning.
- **Transactional:** changes within a transaction boundary are committed together or rolled back by the system mechanism.

An operation can be retryable without being naturally idempotent if protected by a deduplication lock; conversely, an idempotent operation should not be retried indefinitely if a dependency is overloaded. Designs must specify each property rather than using “safe to retry” loosely.

## 4. Business Impact Matters More Than Command Exit Codes

Pipelines often inspect exit codes or HTTP statuses to know if a step completed. Yet actual state can differ from the response:

- Request timed out, but the resource was created.
- Client received an error, but the server committed.
- Job was cancelled after data writes finished.
- A subset of resources was updated before the next step failed.
- Target system completed the operation, but the callback or webhook was lost.

Thus, when facing an ambiguous outcome, the next step should be **reconcile**: read state from the target system and compare it against desired state. Only after knowing whether the operation never occurred, occurred, or partially occurred should the pipeline decide to proceed, retry, or recover.

Never assume a timeout equals total failure. Nor should a success response be treated as sole proof; perform readbacks or postcondition verification for critical operations.

## 5. Idempotency Keys for Creation Operations

Some operations are inherently non-idempotent, such as creating a payment, creating a release record, or submitting an order. They can be protected with an **idempotency key**: a stable identifier representing a specific business intent.

For example, a pipeline creates a release with the key:

~~~text
release:order-api:2026-12-02:build-1842
~~~

On the first request, the system stores the key alongside the result. If the client sends the same key again, the server returns the stored result instead of creating a new release. A new key is generated only for a new release intent.

An idempotency record typically needs:

- A key unique within the business or tenant scope.
- Operation type and target object.
- Payload hash to detect same key with different content.
- Processing state: in-progress, completed, or failed by convention.
- Result or reference to created resources.
- Creation timestamp and key retention TTL.

If the same key is reused with a different payload, the server should reject it rather than silently returning an old result for a semantically different request. The uniqueness scope of the key must be explicit; global, per-tenant, or per-operation-type keys behave differently.

## 6. Storing Idempotency Records Atomically

An idempotency key works only if recording the key and creating the effect are coordinated safely. If the server creates the resource first and saves the key afterward, the process might crash in between; a subsequent run would not find the key and would create a duplicate resource.

For operations within the same database, use unique constraints and transactions to guarantee a key is processed only once:

~~~sql
CREATE TABLE operation_dedup (
    idempotency_key text PRIMARY KEY,
    request_hash text NOT NULL,
    result_id text,
    status text NOT NULL
);
~~~

This is an illustrative schema. Processing logic should attempt to insert the key record within a transaction; only the request winning the unique constraint performs the business effect. Duplicate requests read the stored state or result. Handle in-progress states explicitly if operations are long-running or interruptible.

For effects outside the database, such as calling a payment provider or cloud API, local transactions cannot provide atomicity with remote systems. Use provider-supported idempotency keys, stateful workflows, or reconciliation mechanisms to handle lost responses.

## 7. Designing Operations Around Desired State

One way to achieve idempotency is describing the target state rather than requesting a relative delta.

~~~text
Avoid:  increment replica count by 1
Prefer: set desired replica count to 5

Avoid:  add a new firewall rule on every run
Prefer: ensure rule with ID X exists with definition Y

Avoid:  create a new user on every run
Prefer: ensure user with stable ID exists and belongs to desired role group
~~~

This is declarative thinking: declare desired state, inspect current state, and apply only the necessary delta. IaC tools and Kubernetes-style controllers follow this model.

However, “ensure state” also requires clear ownership. If multiple pipelines manage one resource, two jobs might continuously overwrite each other's config. Every resource should have a clear owner or management scope; when out-of-scope drift is detected, the pipeline should alert or reconcile per approved policy.

## 8. Comparing Set-Value vs. Incremental Operations

Certain operations can be made idempotent by writing final values:

| Goal | Non-idempotent Operation | More Idempotent Design |
|---|---|---|
| Replica count | Increment replicas by 1 | Set replica count to 5 |
| Configuration | Append a line to a file | Render the entire file from authoritative source |
| Group membership | Add member without checking | Ensure membership per user/group pair |
| Resource labels | Append label to a list | Set desired label map by key |
| Schema | Run create-table blindly | Check version/schema and apply only missing migrations |
| Artifact | Build and publish random tag on every retry | Use stable build identity and verify published digest |

Some actions still have side effects even if the final state is unchanged. For example, rendering an identical file may update timestamps; updating a resource may trigger audit events or rollouts if the controller treats metadata changes as Pod template changes. Define what counts as equivalent state in your system.

## 9. Re-run Conditions for a Pipeline Step

There should not be a single blanket rule like “re-run any failed step.” Each step must define:

1. **Precondition:** conditions that must hold true before execution.
2. **Action:** the effect the step will produce.
3. **Postcondition:** state that must be reached after execution.
4. **Idempotency:** whether repeating is safe and via which mechanism.
5. **Retry policy:** which error types are retryable, how many times, and for how long.
6. **Reconciliation:** how to inspect actual state when outcomes are unclear.
7. **Compensation:** how to mitigate or reverse effects if continuation is impossible.
8. **Ownership:** which system or pipeline owns that resource.

A step should re-run only when preconditions remain true, the action is deduplicated or verified not to have occurred, and postconditions are not yet satisfied. If the prior outcome is unclear, reconcile before retrying.

## 10. Classifying Errors Before Retrying

Not all errors should be retried. They can be classified as follows:

| Error Category | Examples | Action |
|---|---|---|
| Transient error | Network timeout, HTTP 503, throttling | Retry with backoff, jitter, and deadline |
| Transient resource contention | Insufficient capacity, lock busy | Wait conditionally, re-check state |
| Configuration error | Wrong hostname, missing required parameter | Stop and fix configuration |
| Permission error | Expired credential or missing authorization | Stop, fix identity/permissions; do not retry endlessly |
| Data error | Constraint violation, invalid payload | Stop and fix data or logic |
| Unknown outcome | Timeout after sending resource creation command | Reconcile using operation ID or idempotency key |
| Unrecoverable error | Invalid artifact, incompatible schema | Stop pipeline and escalate to remediation workflow |

Retries need exponential backoff, jitter, and maximum attempt count or time budget. A configuration error will not fix itself on retry; repeating requests only adds logs, load, and latency.

## 11. Never Blindly Retry Side-Effecting Operations

A side-effecting operation changes external state or creates impacts that do not vanish on their own. Examples:

- Charging or refunding payments.
- Sending emails, SMS, or webhooks.
- Creating tickets or user notifications.
- Crediting balances, deducting inventory, or recording orders.
- Provisioning billable cloud resources.
- Running migrations that can delete or transform data.
- Shifting traffic or activating a release.

If the client does not know whether the operation finished, do not send a new request with a new identifier. Query status using an operation ID, use an idempotency key, or reconcile with the receiving system.

For payments, after a timeout, the system must query the payment provider with the same idempotency key or transaction reference to determine if the payment was created. Generating a new key on retry can double-charge the customer.

## 12. Retries, Deduplication, and Exactly-Once

In distributed systems, messages or requests may be delivered multiple times due to retries, redeliveries, or lost acknowledgements. Many brokers and workflow engines provide at-least-once semantics: a message is guaranteed to be delivered at least once, but consumers may receive duplicates.

**Deduplication** identifies and ignores already-processed events. Consumers can store message IDs or business operation IDs in an inbox table with a unique constraint. When receiving the same ID again, the consumer skips repeating the business effect.

Do not assume end-to-end “exactly-once delivery” across the entire chain from producer, broker, consumer, and database to external services. A platform may provide exactly-once within a specific technical scope, yet external side effects still require idempotency and reconciliation.

A practical design typically combines:

- At-least-once delivery to prevent message loss.
- Idempotent consumers to handle duplicate messages.
- Unique keys or inbox records for deduplication.
- Outbox pattern to record events within the business transaction.
- Bounded retries and dead-letter queues for persistent errors.

## 13. Transactional Outbox and Inbox

A common bug occurs when an application writes to a database and emits a message as two separate operations. If the database commit succeeds but message publishing fails, data and events diverge. If message publishing succeeds while the database transaction rolls back, consumers receive an event with no corresponding record.

**Transactional outbox** solves the write side by saving the event into an outbox table within the same transaction as business data. A separate publisher reads the outbox and sends messages. The publisher may send duplicates if it crashes after sending but before marking as sent; hence consumers still need deduplication.

**Inbox** is where consumers record processed message IDs. Writing the inbox record and mutating business data should share the same transaction when in the same database, ensuring each message takes effect once at the business level.

This model does not turn all components into a single distributed transaction. It clarifies boundaries, enables safe retries, and controls duplication.

## 14. Checkpoints to Resume from Completed Steps

A long pipeline should persist step-level states rather than a single overall success or failed flag.

Example:

| Step | State | Evidence |
|---|---|---|
| Build artifact | Completed | Artifact digest |
| Publish artifact | Completed | Registry reference and digest |
| Preflight target | Completed | Account, cluster, and release ID |
| Expand schema | Completed | Migration version |
| Deploy workload | In progress | Deployment revision and replica status |
| Smoke test | Pending | Test run ID |
| Release feature | Pending | Flag change ID |

Checkpoints must be persisted durably with run and step identifiers, timestamps, states, input versions, and output references. Never store secrets or full sensitive payloads in checkpoints.

When the pipeline re-runs, it reads the checkpoint and verifies postconditions on the target system. If a step completed before its checkpoint was written, reconciliation identifies the actual result. If the checkpoint says completed yet the resource was deleted or altered, the pipeline must re-verify rather than blindly trusting stale data.

Checkpoints are useful evidence, but the target system's state remains the ultimate source of truth for resource creation or updates.

## 15. Re-run Conditions by Deployment Step Type

Each step type requires tailored safeguards:

| Step | Conditions Before Re-running | Safe Approach |
|---|---|---|
| Build | Check whether commit and build inputs match prior run | Use explicit build identity; reuse verified artifact if applicable |
| Publish artifact | Check if digest already exists in registry | Publish by immutable digest/tag or verify content before writing |
| Provision infrastructure | Inspect current resource and backend state | Declarative apply, stable resource identity, state locking |
| Database migration | Check migration version and actual schema | Versioned migrations, serialization, preconditions, post-checks |
| Backfill | Read checkpoint and unprocessed row conditions | Idempotent batches, durable checkpoints, conditional updates |
| Deploy workload | Inspect revision, image digest, and replica status | Set desired state, wait for rollout, and reconcile |
| Shift traffic | Check current routes and release ID | Set target weight/destination; never increment blindly |
| Smoke test | Check whether test data was already created | Use test run ID and idempotent cleanup |
| Notify | Check whether notification ID was already sent | Deduplication key and persisted delivery state |
| Enable feature | Read current flag and cohort | Set desired value, audit, and verify propagation |

A step may be safe to retry yet still require checking quotas, rate limits, or cost impacts. For instance, reading cloud state repeatedly is far lower risk than creating resources repeatedly, yet aggressive polling can still trigger throttling.

## 16. Idempotency in Infrastructure as Code

IaC tools typically declare desired state and compare it against actual state. Re-running plan or apply may create no additional resources if config and state remain synchronized. This is a benefit of the declarative model.

Still, watch out for caveats:

- Resource identities must be stable; random names or keys per run can create new resources.
- State backends need locking to prevent concurrent applies from overwriting each other.
- Providers may have API side effects or specific retry limits.
- Provisioners or scripts running outside resource lifecycle management may not be idempotent.
- Data sources and refreshes can return state that changes over time.
- Drift caused by manual edits should be reviewed before reconciling.

Never run two apply pipelines concurrently against the same state. Use backend locking and orchestration so only one state mutation executes at a time.

## 17. Idempotency in Database Migrations

Migrations need clear identifiers and states. An already-applied migration version should never re-run as if it never existed.

Principles:

- Use migration versions or checksums to identify applied content.
- Serialize migration jobs so two runners never alter the schema simultaneously.
- Inspect actual schema and migration history before running.
- Design batchable operations to be resumable.
- Use preconditions to confirm target objects are in expected states.
- Post-verify columns, indexes, constraints, data, and migration status.
- Know clearly whether DDL is transactional on your specific database engine.

Do not sprinkle `IF NOT EXISTS` on every DDL statement and assume migrations are idempotent. If an object exists with a different data type, index definition, or constraint than desired, the statement silently skips the mismatch and leaves the system broken. Compare actual definitions against desired definitions.

## 18. Idempotency in Rollouts and Traffic Shifting

Rollout control operations should set target states rather than making relative adjustments. For example, “set canary weight to 10%” is safer to control than “increase canary weight by 10%.”

Before re-running:

1. Read current release ID and artifact digest.
2. Read replica counts, readiness status, and rollout revision.
3. Read currently active routes or traffic weights.
4. Compare with the pipeline's desired state.
5. Update only the difference.
6. Wait for controllers and routing to converge.
7. Verify via readback and per-version metrics.

If a traffic shift completed but the pipeline timed out before saving the checkpoint, the next run should detect that the current ratio already matches and proceed to verification. Never increase the percentage again just because the previous job was marked failed.

## 19. Re-run Conditions and Compensation Conditions Are Different

Some operations cannot be made idempotent or reversed directly. When a workflow has produced side effects and cannot continue, it may require **compensation** instead of a retry or technical rollback.

Examples:

- Customer notification already sent: cannot “unsend”; a corrective follow-up notification may be sent per procedure.
- Payment already captured: requires a separate refund transaction rather than deleting transaction history.
- Message published to external system: may emit a compensating event or request reconciliation.
- Cloud resource provisioned: can be deleted if verified to belong to the current run and unused.
- Data-destructive migration executed: may require restoring from backup or rolling forward, with no automatic rollback guaranteed.

Compensation is a new business operation with its own idempotency key and re-run conditions. Never assume a multi-step sequence can simply be reversed in reverse order.

## 20. Leases, Locks, and Fencing with Multiple Runners

Even when individual steps are idempotent, two concurrent runners can contend. For example, both might read “migration not yet applied” and start altering the schema simultaneously.

Coordination mechanisms include:

- **Distributed lock:** ensures only one runner can execute a set of operations at a time.
- **Lease:** time-bounded lock ownership that must be renewed.
- **Fencing token:** monotonically increasing sequence number allowing target systems to reject operations from an old runner whose lease expired.
- **Optimistic concurrency:** conditional updates by version or ETag to detect concurrent modifications.
- **Unique constraints:** preventing duplicate objects or operation records.

An expired lock does not guarantee the old runner stopped. If the old runner resumes after losing its lease, a new runner may start and both processes write concurrently. Fencing tokens or compare-and-swap enable target systems to distinguish new operations from stale ones.

Do not rely solely on a pipeline-level lock if the target system does not enforce ownership on writes. For critical operations, protect both the orchestration layer and the data layer.

## 21. Example: Deployment Pipeline Timing Out After Creating Workloads

A pipeline deploys an order API on Kubernetes. The job submits a Deployment update with a new image digest. Kubernetes accepts the manifest and the controller begins creating Pods, but the runner loses connection before receiving the result. The job terminates with a timeout.

On re-run, the pipeline neither sends a relative change nor creates a new Deployment with a random name. Instead, it:

1. Reads the existing Deployment in the verified cluster and namespace.
2. Checks the image digest declared in the Pod template.
3. If the digest matches, reads rollout status and waits for replicas to reach Available.
4. If the digest does not match, updates desired state using the same release manifest.
5. If a rollout is already progressing, continues monitoring instead of triggering a competing rollout.
6. Once Available, runs smoke tests with a stable test run ID.
7. Records the checkpoint and proceeds to traffic shifting or feature release per policy.

If new Pods are running yet smoke tests fail, the pipeline preserves deployment state for investigation and enforces defined stop conditions. Retrying smoke tests is safe if tests do not create duplicate side effects; if tests create test orders, they need idempotency keys or cleanup mechanisms.

## 22. Logging and Metrics for Investigating Re-runs

Every run needs a run ID and every step needs a stable step ID within the workflow. Logs should capture:

- Workflow ID, run ID, step ID, and attempt number.
- Release ID, artifact digest, and target environment.
- Checked preconditions and postconditions.
- Operation ID or idempotency key (never secrets).
- Reconciliation result and target state source.
- Error category, retry delay, and remaining deadline.
- Recorded checkpoint or state requiring operator intervention.

Metrics can track retry counts, step success rate after retry, unknown outcome counts, reconciliation duration, rejected duplicate requests, and workflows requiring compensation.

Logs must never contain passwords, tokens, connection strings, or sensitive payloads. If keys may contain business information, log opaque identifiers or policy-compliant hashes instead of raw values.

## 23. Checklist for Designing Re-runnable Automation Steps

Before moving a workflow into CI/CD, teams can review:

- [ ] Every step has explicit preconditions, actions, postconditions, and an owner.
- [ ] Identified which steps are idempotent and which require idempotency keys or deduplication.
- [ ] Keys remain stable per business intent and do not change across retries.
- [ ] Same key with different payload is detected and rejected.
- [ ] Unknown outcomes are reconciled from target systems before retrying.
- [ ] Transient errors are distinguished from configuration, permission, and data errors.
- [ ] Retries have backoff, jitter, attempt limits, and overall deadlines.
- [ ] Side effects such as payments, notifications, migrations, and resource creation have anti-duplication or reconciliation mechanisms.
- [ ] Checkpoints are persisted durably and can be re-verified.
- [ ] Migrations, IaC applies, and rollout changes are serialized where necessary.
- [ ] Locks, leases, fencing, or optimistic concurrency exist when multiple runners can write.
- [ ] Compensations have dedicated identifiers and re-run conditions.
- [ ] Logs and metrics trace runs, steps, attempts, and releases without exposing secrets.
- [ ] Tested timeouts occurring after the target system completes but before the pipeline receives the response.
- [ ] Tested runner termination mid-step and resuming the workflow from checkpoints.

Reliable automation must assume a step can be submitted multiple times and responses can be lost. Designing operations around desired state, using idempotency keys for creations, saving checkpoints, and reconciling before retrying allow pipelines to recover without multiplying impacts. For non-idempotent or irreversible steps, explicit deduplication, reconciliation, or compensation ensures every re-run acts on actual state.
