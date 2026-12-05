# Idempotent Retries and Recovery After Partial Update Failures

A command may update multiple records or call multiple services within a single business operation. If the process stops partway through, operators need to know which steps completed, which have not run yet, and which have an indeterminate outcome. Blindly rerunning the entire command without deduplication can create duplicate records, send notifications multiple times, or apply changes twice.

Safe design combines three capabilities: identifying the same request via an idempotency key, persisting execution state durably enough to resume after failure, and compensating already-completed steps via business actions when required. These mechanisms must be protected by access control, tenant scoping, and an audit trail so a retry or resume never becomes a way to replay operations outside a caller's authority.

## Distinguishing retry, idempotency, rollback, and compensation

These concepts frequently appear together yet hold distinct responsibilities:

| Concept | Question addressed | Mechanism |
|---|---|---|
| Retry | When should we try again after an error? | Error classification, timeouts, backoff, retry limits |
| Idempotency | If the same request is sent multiple times, does it cause extra effects? | Stable request ID, deduplication, persisted outcome, unique constraints |
| Rollback | How do we undo all changes within a local transaction? | Transaction manager and rollback rules |
| Compensation | How do we handle committed effects across multiple steps/systems? | Compensating business actions, sagas, or recovery workflows |
| Reconciliation | When it is unknown whether a prior request succeeded, how do we determine state? | Querying actual target state and reconciling against the operation ledger |

Retrying alone does not make an operation safe. A request may have been processed by the server while the response was lost. Idempotency lets you resend the same intent without producing new side effects. Rollback covers only changes participating in the same transaction. Compensation is a new business operation addressing already-committed effects; it can also fail and need retries of its own.

## Failure windows during multi-step updates

Suppose the command `release-apply` performs three steps:

1. Create a release configuration in the database.
2. Call the deployment service to update the environment.
3. Emit an event notifying that the release was deployed.

If step 2 succeeds yet the response times out, the command cannot conclude the deployment failed. If an operator retries with a new request ID, the service could trigger a second deployment. If step 2 succeeded yet the process died before saving a checkpoint, the operation ledger might also show that step as incomplete.

```text
CLI sends request
      |
      v
Record operation ID and request key
      |
      v
Step 1: update database --------> SUCCEEDED
      |
      v
Step 2: call deployment service ---> timeout / unknown outcome
      |
      v
Process stops
      |
      v
Resume with same operation ID
      |
      +--> look up status/key in deployment service
      |       |
      |       +--> already deployed: mark SUCCEEDED
      |       +--> not yet processed: resend with same idempotency key
      |       +--> status unknown: stop and require reconciliation
      |
      v
Step 3: emit event only after Step 2 is confirmed
```

The critical insight is that a step's state cannot depend solely on whether the client received a response. When a response is lost, keep the state as `UNKNOWN` or `RECONCILIATION_REQUIRED` until the target system is verified.

## Designing stable idempotency keys

An idempotency key identifies one concrete business intent. The same intent must reuse the same key across every retry; a new intent must receive a new key, even if the payload looks identical.

Example deployment command:

```text
release-apply \
  --environment staging \
  --version 2.7.1 \
  --request-id 9e25f97a-3b28-4ef2-9f4c-2c31d94e9c11
```

If the command times out, rerun it with the exact same `--request-id`. When a user intentionally triggers another release, generate a new key.

Never assume that two requests with identical payloads always represent the same intent. For example, creating two copies of the same configuration may be two valid distinct requests. AWS Builders' Library recommends having callers supply the request ID to express intent explicitly; this prevents the server from wrongly treating two identical requests as one. <Link url="https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/" title="Making retries safe with idempotent APIs"/>.

### Key scoping and ownership

Never use a bare key as a global key. The scope should include the caller/tenant and operation type, for example:

```text
(tenant_id, operation_name, idempotency_key)
```

This prevents two tenants from accidentally or intentionally using the same key string to read each other's results. Upon receiving a request, the service must authenticate the caller's identity and verify the caller is permitted to run that operation in that tenant. An idempotency key is not a password, bearer token, or proof of authorization.

Keys should have sufficient entropy and must not contain emails, usernames, account numbers, access tokens, or personal data. Avoid timestamps as keys because clock skew and concurrent clients can collide. A random UUID or a caller-generated ID following a consistent standard is usually suitable.

### Same key with a different payload

Store a fingerprint of the canonicalized request alongside the key. If the key already exists:

- Matching fingerprint: return the stored status/result or instruct the caller to inspect the in-flight operation.
- Different fingerprint: return a conflict/validation error; never execute a new request under an old key.
- Currently processing: return the operation ID and `IN_PROGRESS` status; never start a second execution.

The fingerprint should be computed from the business fields that affect the outcome, in canonical form so field ordering or serialization quirks do not alter the hash. Do not store the entire payload when only a hash and metadata are needed. Never put secrets into fingerprint logs or persist raw requests containing credentials.

AWS describes rejecting the same request ID with differing parameters as a validation error; reusing a key while changing intent makes retry outcomes unpredictable. <Link url="https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/" title="AWS Builders' Library"/>.

## Storing idempotency records alongside data changes

For changes within a single database, record the idempotency key, mutation, and outcome in the same transaction. If the key is saved first and the mutation fails, later requests could falsely appear completed. If the mutation succeeds yet the key is not saved, retries could reapply the change.

A minimal table might include:

```sql
CREATE TABLE idempotency_record (
    tenant_id          VARCHAR(80)  NOT NULL,
    operation_name     VARCHAR(100) NOT NULL,
    idempotency_key    VARCHAR(100) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_id       VARCHAR(80)  NOT NULL,
    status             VARCHAR(32)  NOT NULL,
    result_reference   VARCHAR(160),
    created_at         TIMESTAMP    NOT NULL,
    updated_at         TIMESTAMP    NOT NULL,
    expires_at         TIMESTAMP,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key),
    UNIQUE (operation_id)
);
```

This is an illustrative schema; column types and timestamp syntax must be adapted to your database. Never store passwords, access tokens, private keys, or full sensitive requests in the record. Store a result reference or filtered outcome so callers receive the same semantic result upon retry.

A simple processing flow:

1. Authenticate the caller and verify permissions on the tenant/resource.
2. Canonicalize the request and compute its fingerprint.
3. Generate an operation ID and attempt to insert the idempotency record with the unique key.
4. On insert conflict, read the existing record and compare fingerprints.
5. If the key is new, perform the mutation and update status/result within the same transaction.
6. Commit before returning a success response.

The unique constraint is the final barrier preventing two concurrent processes from claiming the same key. Performing a `SELECT` followed by `INSERT` without an appropriate unique constraint/transaction still suffers from race conditions.

The transaction above suits short operations inside one database. Never hold a database transaction open while waiting on multiple remote APIs. For long workflows, the initial transaction should record the operation/idempotency record and an outbox event and commit; each subsequent step updates the ledger in its own local transaction and passes its own idempotency key downstream. This lets another worker resume if the initial process terminates.

AWS Well-Architected recommends storing key state, using transactions/locks/optimistic concurrency to bind keys to mutations, setting a TTL, and storing only necessary state rather than full payloads. <Link url="https://docs.aws.amazon.com/wellarchitected/latest/framework/rel04-bp04.html" title="Make mutating operations idempotent"/>.

## When an operation spans multiple services

A database transaction cannot automatically roll back an API call that succeeded in another service, an email already sent, or an event already handled by a consumer. For multi-system workflows, persist an operation ledger and per-step states.

Example operation states:

| Status | Meaning |
|---|---|
| `ACCEPTED` | Request is valid and recorded |
| `RUNNING` | Executing steps |
| `PARTIAL` | Some steps completed, some failed or are indeterminate |
| `RETRY_WAIT` | A step encountered a transient error and awaits retry |
| `COMPENSATING` | Executing compensating actions |
| `COMPENSATED` | Compensating actions completed per policy |
| `SUCCEEDED` | All required steps confirmed successful |
| `FAILED` | Terminal failure; no further automatic retries |
| `RECONCILIATION_REQUIRED` | Target system state is unknown |
| `MANUAL_REVIEW` | Requires an authorized human to decide the next step |

Each step should have its own record with `step_id`, `attempt`, `status`, `started_at`, `completed_at`, `downstream_request_id`, `result_reference`, and compensation metadata. Store only the minimal data needed to resume or reconcile; never place credentials or sensitive payloads in the operation ledger.

### Per-step state machine

```text
PENDING
   |
   v
RUNNING ----> SUCCEEDED
   |
   +--------> RETRY_WAIT ----> RUNNING
   |
   +--------> UNKNOWN -------> RECONCILIATION_REQUIRED
   |
   +--------> FAILED
                   |
                   v
              COMPENSATING
                   |
          +--------+--------+
          v                 v
     COMPENSATED       MANUAL_REVIEW
```

Mark `SUCCEEDED` only after obtaining valid confirmation from the target system. On timeout, do not blindly transition to `FAILED` and mint a new key. Look up by downstream request ID/idempotency key or query target resource state before deciding to retry.

## Ensuring state persistence and downstream dispatch

A common bug is committing database changes and then publishing an event; the process can crash between those two actions, leaving data mutated while no event is emitted. Conversely, publishing an event before the transaction commits can expose consumers to uncommitted state.

For systems using a message broker, consider the Transactional Outbox pattern:

1. In the same transaction, update business data and write an outbox event.
2. A publisher reads the outbox and sends the event to the broker.
3. Once published, mark the event as published.
4. Consumers handle events using an idempotency key/message ID since brokers may redeliver.

An outbox closes the lost-event window between commit and publish. It does not by itself guarantee exactly-once consumer processing; consumers must still guard against duplicate delivery. Each downstream step should carry the corresponding operation ID or request ID for end-to-end traceability.

## Bounded retries that preserve intent

Retry only errors likely to be transient, such as connection timeouts, rate limits, or temporary service unavailability per the API contract. Never keep retrying validation, authorization, conflict, or permanent business errors.

| Error category | Handling |
|---|---|
| Timeout / lost response | Query state using the same key; if unprocessed, retry with the same key |
| HTTP 429/503 or transient network error | Retry with bounded attempts, backoff, and jitter per service retry policy |
| Validation / parameter mismatch | Stop; fix the request or start a new operation with a new key if intent changed |
| Authorization denied | Stop; resolve permissions. Never silently retry under a different principal |
| Conflict / version mismatch | Re-read state, reconcile, and make a fresh business decision |
| Unknown whether side effect occurred | Mark `UNKNOWN`, query the target system, or route to reconciliation |

A retry policy needs a max attempt count, overall deadline, per-attempt timeout, and exponential backoff with jitter. Avoid stacking multiple retry layers that multiply call counts. Across retries, keep the exact same key, operation ID, and fingerprint. Mint a new key only when the caller intentionally starts a new business intent.

## Recovering from partial updates

When an operation enters `PARTIAL`, never blindly rerun every step. Read the ledger, inspect actual target states, and choose one of these paths:

- **Resume:** continue `PENDING`/`RETRY_WAIT` steps after confirming earlier steps completed.
- **Retry a single step:** resend the exact downstream request with the same idempotency key.
- **Reconcile:** query the target resource/service to resolve `UNKNOWN` steps.
- **Compensate:** run compensating actions for committed steps if business rules require aborting the whole operation.
- **Manual review:** pause when compensation is high-risk or state cannot be determined automatically.

A CLI can expose operational commands:

```text
operation-status --operation-id op-7d1a...
operation-resume --operation-id op-7d1a...
operation-reconcile --operation-id op-7d1a...
operation-compensate --operation-id op-7d1a... --reason "release cancelled"
```

This syntax is illustrative. Resume/compensate commands must enforce dedicated authorization checks, audit the actor/reason, and verify the operation belongs to a tenant the caller can access. Never treat knowing an operation ID as permission to view or modify that operation.

## Compensation is not rollback

Database rollback returns a local transaction to its pre-commit state. Compensation is a new business action executed after one or more steps have already committed. It does not necessarily restore byte-for-byte prior state because other actors may have modified data while the workflow ran.

Example resource-provisioning workflow:

| Executed step | Possible compensating action |
|---|---|
| Create reservation | Cancel reservation if it still belongs to this operation |
| Grant temporary access | Revoke the exact grant created by this operation |
| Create deployment | Roll back deployment to the prior version if policy allows |
| Send notification | Sent emails cannot be unsent; send a correction notice if required |
| Charge payment | Issue a refund transaction per policy; never delete payment history |

Persist the metadata required for compensation up front: created resource IDs, before/after versions, owner, downstream request IDs, and valid compensating actions. Compensating actions must have their own idempotency keys linked to the original operation. If compensation runs again, it must never revoke someone else's permissions or refund twice.

Microsoft describes compensating transactions as an independent workflow that can itself fail; progress must be persisted to resume, each compensating step made idempotent, correlation/audit preserved, and points of no return identified. <Link url="https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction" title="Compensating Transaction pattern"/>.

### Identifying points of no return

Some actions cannot be fully compensated, such as sent emails, downloaded data, published disclosures, or finalized legal transactions. Place irreversible actions after the most critical validation and precondition checks. When human approval is required, pause in an awaiting-approval state before crossing the point of no return.

Never auto-compensate a workflow with major financial/legal consequences when state is unclear. Transition to `MANUAL_REVIEW`, present the evidence, and require an authorized decision-maker to act.

## Controlling concurrency and unauthorized replay

Two processes can receive the same request ID nearly simultaneously. Defend on the server side with unique constraints, transactions, or optimistic locking; never rely on the CLI running only a single instance.

For an in-flight operation:

- Only one worker may claim a step at a time; use a time-bounded lease or optimistic version.
- Stale workers must not overwrite a newer worker's result after a lease expires; verify fencing/version tokens.
- Each downstream request has its own stable key or one deterministically derived from operation ID + step ID.
- On same key with different payload, reject rather than overwriting the old operation with the new request.
- Check tenant, caller, and resource permissions on every status/resume/compensate command.

Idempotency does not replace authorization. A caller whose permissions were revoked must not be allowed to resume an operation just because the key already exists. For long-running workflows, clearly define whether permissions are evaluated at intake, at each step, or both; for sensitive actions, re-check permissions before proceeding to the next step or compensating.

## Auditing and protecting operational data

Emit structured logs keyed by operation ID, step ID, attempt number, state transition, duration, downstream status, and actor ID. These fields support investigation and resumption without logging the full request.

Never log:

- Passwords, API tokens, private keys, or Authorization headers.
- Payloads containing personal data unnecessary for investigation.
- Full external service requests/responses if they contain secrets or sensitive data.
- Import/export file contents that may hold customer information.

Although idempotency keys are not normally credentials, still restrict log read access and avoid keys containing PII. When lookups are needed, use operation IDs or normalized/partially masked keys per audit policy.

Idempotency records and operation ledgers also need a retention policy. Retain them at least as long as the retry window, workflow duration, compensation window, and late-arriving request window. Purging keys too early risks reprocessing old requests; keeping them indefinitely raises storage costs and risks collisions if keys were reused. Never reuse keys within the same scope even after an operation completes.

## Example integration with Spring Shell 3.x

The command accepts a non-secret request ID and a config file path. The service owns idempotency, transactions, and the operation ledger; the command never decides on its own whether a step succeeded based solely on output.

```java
import java.nio.file.Path;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class ReleaseCommands {

    private final ReleaseOperationService operationService;

    ReleaseCommands(ReleaseOperationService operationService) {
        this.operationService = operationService;
    }

    @ShellMethod(key = "release-apply")
    public String apply(
            @ShellOption("request-id") String requestId,
            @ShellOption("environment") String environment,
            @ShellOption("version") String version,
            @ShellOption("config") Path config) {

        ReleaseRequest request = new ReleaseRequest(
                environment, version, config);
        OperationReport report = operationService.execute(requestId, request);

        return switch (report.status()) {
            case SUCCEEDED -> "Release completed: " + report.operationId();
            case RUNNING, RETRY_WAIT -> "Operation in progress: " + report.operationId();
            case PARTIAL, RECONCILIATION_REQUIRED ->
                    "Operation requires reconciliation: " + report.operationId();
            case MANUAL_REVIEW -> "Operation requires authorized manual handling: "
                    + report.operationId();
            case FAILED -> "Operation failed: " + report.operationId();
        };
    }
}
```

`ReleaseOperationService.execute()` must authenticate the caller, verify tenant scope, compare fingerprints, atomically claim the operation, and execute steps per the ledger. The command example above illustrates only the adapter; add exit-code mapping so `PARTIAL`, `RECONCILIATION_REQUIRED`, and `FAILED` return non-zero statuses per the CLI contract.

Because `--config` accepts a file path, the fingerprint must include the normalized configuration contents or a checksum of those contents at intake time; hashing only the path string could cause the same key with modified file contents to be mistaken for the same request. Store only the checksum and required metadata, never secrets from files or fingerprint logs.

Never put passwords/tokens into `ReleaseRequest` and log the record. If the service needs secrets to call downstream APIs, fetch them from a secret manager or credential provider and use them only at the exact step that needs them.

## Testing idempotency and recovery

Tests must simulate failures before, during, and after side effects. Specifically, test the case where the server processed the request yet the client lost the response.

| Scenario | What to verify |
|---|---|
| First submission with a new key | Creates one operation and the expected mutation |
| Resubmission with same key and payload after success | Returns the same semantic operation/result; creates no new side effects |
| Submission with same key but different payload | Conflict/validation error; executes no mutation |
| Two concurrent requests with the same key | Only one execution is claimed; no duplicate resources created |
| Timeout after downstream commit | Reconciles or retries with the same downstream key; creates no duplicate |
| Process crash after each step | Resumes from ledger without repeating confirmed steps |
| Lost checkpoint after side effect | Downstream idempotency/reconciliation determines true outcome |
| Retry hits validation/authorization error | Stops without infinite retries |
| Compensation times out | Reuses the same compensation key and checks state before resending |
| Compensation fails repeatedly | Records `MANUAL_REVIEW`, alerts, and preserves full audit trail |
| Cross-tenant caller uses operation ID | Rejected without exposing status/result |
| Caller loses permission before resume | Permissions re-checked per policy; unauthorized continuation blocked |
| Idempotency record passes TTL | Late requests obey retention contract without silently re-executing old operations |
| Payload/logs contain secrets | Secrets never appear in logs, reports, or the operation ledger |

Include integration tests backed by a real or containerized database to verify unique constraints and transaction races. Unit tests with mocked repositories cannot prove storage-layer deduplication under concurrent requests.

## Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Rerunning command creates extra resources | Every retry generates a new request ID | Reuse the same key for the same intent |
| Same key overwrites old data with new request | Did not store/compare request fingerprint | Return conflict when payload differs |
| Idempotency record exists but mutation did not happen | Saved key and mutation in separate transactions | Combine in one transaction or use a recoverable workflow state machine |
| Mutation occurred yet no record exists | Side effect ran before persisting result | Use transaction/outbox or downstream idempotency and reconciliation |
| Two processes handle the same key | Checked with SELECT before insert without unique constraint/lock | Use unique constraints and atomic claims |
| Retries repeat permanent errors | Did not classify errors or lacked retry caps | Retry only transient errors; set deadlines/backoff/jitter |
| Resume skips a failed step | Relied on log text instead of an operation ledger | Persist a state machine and per-step statuses |
| Compensation undoes newer changes by mistake | Overwrote state without checking version/owner | Use version checks, ownership checks, and business-specific compensation |
| Compensation runs twice | Compensating action is not idempotent | Assign a stable compensation key and persist outcomes |
| Caller from another tenant reads operation | Keys/operations not scoped by tenant and authorization | Check tenant/caller on every command |
| Logs leak payloads or tokens | Logged full requests/exceptions | Log only allowlisted metadata and result references |
| Idempotency keys purged too early | TTL shorter than retry/recovery window | Align retention with operation lifecycle and late requests |

## Safe implementation workflow

1. Classify the operation: read-only, local mutation, multi-service mutation, or irreversible side effect.
2. Assign one request ID per intent; preserve the key across all retries.
3. Scope keys by tenant/caller and operation; never use keys as authorization tokens.
4. Canonicalize requests, store fingerprints, and reject same key with different intent.
5. Use unique constraints, transactions, or optimistic locks to prevent concurrency races.
6. Combine idempotency records with mutations in the same transaction when possible; use an outbox for publishing steps.
7. Persist an operation ledger and per-step statuses before running long workflows.
8. Classify transient/permanent/unknown errors; bound retries and preserve the key.
9. On partial failure, query target states then choose resume, retry, reconcile, compensate, or manual review.
10. Design idempotent, audited compensation with version/ownership checks.
11. Identify points of no return and place them after validation/approval.
12. Enforce authorization on every status/resume/compensate command; never log secrets or sensitive payloads.
13. Configure retention/TTL sufficient for retries, recovery, and late-arriving requests.
14. Test duplicates, races, timeout-after-commit, process crashes, compensation failures, and cross-tenant access.

When an update is interrupted, the system must be able to prove which steps happened, which did not, and which need further resolution. Idempotency prevents the same intent from causing duplicate effects; an operation ledger lets workflows resume at the exact right point; compensation resolves committed effects per business rules. Combining all three with authorization and auditing enables safe state recovery without turning retries into a privilege-escalation bypass.

## References

- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): caller-provided request IDs, atomicity between keys and side effects, handling same key with different intent, late-arriving requests, and retention.
- [AWS Well-Architected — REL04-BP04 Make mutating operations idempotent](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel04-bp04.html): storing idempotency state, transaction/concurrency controls, TTLs, downstream propagation, and testing duplicate requests.
- [Microsoft Azure Architecture Center — Compensating Transaction pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction): operation ledgers, failable compensation, resumption, idempotent compensation, auditing, and points of no return.
- [Microsoft Azure Architecture Center — Saga distributed transactions pattern](https://learn.microsoft.com/azure/architecture/reference-architectures/saga/saga): local transactions, compensable/pivot/retryable transactions, and handling anomalies in multi-service workflows.
