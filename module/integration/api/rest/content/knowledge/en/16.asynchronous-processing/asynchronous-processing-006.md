# Job Cancellation and Cases Where Side Effects Have Already Started

## 1. Cancelling a Job Does Not Mean Undoing Its Results

A REST API receives a request to export reports, send bulk emails, or process payments, and returns **202 Accepted** because the work will run asynchronously. Later, the user clicks **Cancel**. If the job has not yet been picked up by a worker, the system can prevent it from running. But if the email has already been sent, the money has already been captured, or the message has already been published to another system, what happens?

**Cancellation is a request to attempt stopping work that has not yet occurred, not a transaction rolling back every side effect that already happened.** Policies must distinguish:

- **Cancellation request accepted:** the API recorded the cancellation intent, though a worker may still be running.
- **Cancellation succeeded:** the system confirms the job stopped before producing the side effects that the contract promises to prevent.
- **Too late to cancel:** an irreversible step already committed or the job already finished.
- **Unknown outcome:** an external system may have executed the side effect, yet the response was lost; reconcile instead of declaring it cancelled.
- **Compensation:** if the business allows, execute a **new action** to reduce or reverse the impact (such as a refund), without erasing prior transaction history.

This lesson belongs to the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module. The focus is on resource/URI design, HTTP methods/status codes, data contracts, idempotency, authentication/authorization, errors, and testing REST APIs with Java/Spring or equivalent technology.

**Objective:** after this lesson, you will be able to design a cancellation resource, handle races between workers and users, define the “point of no return,” record accurate state when side effects have already started, and verify the mechanism with concurrency tests and fault injection.

## 2. Running Example: Report Export and Notification Job

Suppose a client requests generating a financial report and sending an email notification upon completion:

~~~http
POST /v1/report-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "6ed92942-93ab-412b-a05e-6df548a92b35"

{"reportId":"r-42","notifyByEmail":true}

HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-701
Retry-After: 3
Content-Type: application/json

{"id":"job-701","status":"QUEUED"}
~~~

**202 only confirms the request was accepted for processing**; it does not promise the report was generated or the email was sent. The API exposes a status resource:

~~~http
GET /v1/report-jobs/job-701 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id":"job-701",
  "status":"RUNNING",
  "phase":"RENDERING",
  "cancellation":{"requested":false},
  "result":null
}
~~~

To cancel, the client **does not call GET with `?cancel=true`**. Instead, we model a resource recording the intent:

~~~http
POST /v1/report-jobs/job-701/cancellation-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "c4f0a337-96ea-419a-8b21-f83ab2edb94e"

{"reason":"USER_REQUESTED"}

HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-701/cancellation-requests/cr-19
Content-Type: application/json
Cache-Control: no-store

{
  "id":"cr-19",
  "jobId":"job-701",
  "status":"ACCEPTED",
  "message":"Cancellation request recorded; outcome not yet confirmed."
}
~~~

The client continues calling **GET on the job or cancellation-request** to see the final outcome. **Do not display “Cancelled” based solely on 202.** Once safely stopped, the job transitions to `CANCELLED`; if the email already went out, the response may report **TOO_LATE** while the job remains `SUCCEEDED`.

## 3. Two Lifecycles: Job State and Cancellation Request State

Do not collapse the two questions “what is the job doing?” and “has the cancellation request been resolved?” into a single boolean flag.

### 3.1. Job State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Worker claims
    QUEUED --> CANCELLED: Cancelled before claim
    RUNNING --> CANCEL_REQUESTED: Cancellation recorded
    RUNNING --> SUCCEEDED: Side effects completed
    RUNNING --> FAILED: Confirmed failure
    CANCEL_REQUESTED --> CANCELLED: Stopped before commit point
    CANCEL_REQUESTED --> SUCCEEDED: All work already committed
    CANCEL_REQUESTED --> PARTIALLY_COMPLETED: Partial effects committed
    CANCEL_REQUESTED --> OUTCOME_UNKNOWN: External outcome unclear
    OUTCOME_UNKNOWN --> SUCCEEDED: Reconciliation confirms done
    OUTCOME_UNKNOWN --> CANCELLED: Reconciliation confirms not done and stopped
~~~

This diagram is a **reference design**, not an HTTP status standard. `FAILED` differs from `CANCELLED`; `PARTIALLY_COMPLETED` records that some effects committed even though the rest was stopped. **Never rewrite `SUCCEEDED` to `CANCELLED`** to hide history; if a refund or file deletion is required, create an audited compensating workflow.

### 3.2. Cancellation Request State Machine

| Cancellation request status | Meaning | Corresponding job state |
|---|---|---|
| `ACCEPTED` | Recorded, awaiting worker or transaction confirmation | `CANCEL_REQUESTED` / `RUNNING` |
| `COMPLETED` | Job actually stopped per cancellation guarantee | `CANCELLED` |
| `TOO_LATE` | Job already finished or side effects could not be prevented | `SUCCEEDED` / `PARTIALLY_COMPLETED` |
| `REJECTED` | Caller is ineligible to cancel under business rules | Job unchanged |
| `REQUIRES_RECONCILIATION` | Unknown whether external operation committed | `OUTCOME_UNKNOWN` |

An implementation might not need to persist every status above; however, **the contract must clearly separate acceptance from outcome**. Do not use `status=CANCELLED` on a cancellation request to imply that an already-captured payment was reversed.

### 3.3. The “Point of No Return” Depends on the Type of Side Effect

| Work step | What cancellation can guarantee | Action needed if too late |
|---|---|---|
| Queued, not yet claimed | Prevent worker from starting if claim/cancel is atomic | No compensation needed |
| Computing/writing temporary file | Stop at checkpoint, clean up unpublished data | Cleanup may need retries |
| File already published to users | Cannot claim “file was never created” | Revoke access / delete artifact via separate operation |
| Email accepted/sent by provider | Cannot recall an email already delivered | Optionally send a correction notice |
| Payment captured | Cannot make the capture “never have happened” | Create a refund/void request per provider state |
| Event published to broker | Cannot control all consumers that already processed it | Compensating event and idempotent consumers if business supports it |

**A phase name is not proof:** transitioning to `phase=EMAIL_SENDING` does not prove the email was sent; a request timeout does not prove the email was not sent either. Conclusions must rest on **outcome evidence** from the provider, transaction, or business reference.

## 4. HTTP Contract: Accepting, Rejecting, and Querying Outcomes

You may choose **DELETE /jobs/{id}** to request removing a resource if system semantics truly mean deleting or terminating the job and this is documented clearly. However, many systems must retain jobs for auditability and have a prolonged cancellation process. In that case, **POST /jobs/{id}/cancellation-requests** explicitly models an **intent with its own lifecycle**, which is clearer than deleting the job immediately.

| Request or scenario | Suggested HTTP status | Body/Header |
|---|---|---|
| POST creating a job gets queued | `202 Accepted` | Job `Location`, tracking URI |
| GET status of an authorized job | `200 OK` | `status`, `phase`, result or error |
| POST cancellation request, job is running | `202 Accepted` | Cancellation request `Location`, `status=ACCEPTED` |
| POST cancellation request, job still QUEUED and atomically cancelled | `201 Created` or `200 OK` per contract | Can return cancellation request `COMPLETED` immediately |
| POST to cancel a job already `SUCCEEDED`/`CANCELLED` as a **new intent** | `409 Conflict` | Problem Details with code `JOB_ALREADY_TERMINAL` |
| Resending **same Idempotency-Key/payload** | Replay stored outcome | Do not create a new cancellation request/effect |
| Missing or invalid credentials | `401 Unauthorized` | Appropriate `WWW-Authenticate` |
| Authenticated but lacking cancellation permission | `403 Forbidden` | Do not disclose unauthorized data |
| Job belongs to another tenant or must be hidden | `404 Not Found` | Neutral body |
| Same key with different payload | `409`/`422` per contract | Deterministic error code, no new processing |
| Malformed body or missing required field | `400 Bad Request` | `application/problem+json` |

**Distinguish two cases:** a fresh cancellation request sent after the job finished may return **409**, whereas a **replay of a cancellation request already accepted earlier** must be recognized by key and return the original request's outcome per policy. Never let a natural network-loss retry fail just because the job's state advanced in the meantime.

### 4.1. Polling Without Mutating State

`GET /v1/report-jobs/job-701/cancellation-requests/cr-19` returns `200` with the current receipt (e.g., `status=COMPLETED`) without causing side effects. Clients use the 202's `Retry-After` or bounded backoff to poll. For private data, consider `Cache-Control: no-store`; if using ETags, **304 only means the representation did not change**, not that the job was cancelled.

### 4.2. Job Version and HTTP Preconditions

If the client needs to cancel **only while the job matches the exact version seen**, it can:

- Send `PATCH /jobs/{id}` with `If-Match` for **the job resource itself**, under a contract allowing status/cancellation updates; return `412` when the ETag no longer matches.
- Or use `POST /jobs/{id}/cancellation-requests` with an **application-defined** `expectedJobVersion` field; the handler checks the version inside the transaction and returns `409` if mismatched.

**Do not grab the ETag from GET job and pass it as `If-Match` on a POST to cancellation-requests** expecting HTTP to automatically check the parent resource's version. `If-Match` applies to the **target resource of the request**; protecting the job's version when POSTing to a sub-resource requires an explicit contract and check.

## 5. Races Between Cancellation and Workers: Checking a Flag Is Not Enough

Cancellation and execution start can arrive **concurrently**, even across multiple instances. Storing a `cancelled` variable in JVM memory gives each instance a different view; doing a bare `SELECT` followed by an unconditional `UPDATE` allows both sides to think they won.

### 5.1. Claiming and Cancelling While Still QUEUED

Both transitions should happen **atomically at the storage layer**:

~~~sql
-- Worker claims only a job that is still queued.
UPDATE jobs
SET status = 'RUNNING', version = version + 1
WHERE id = :jobId
  AND tenant_id = :tenantId
  AND status = 'QUEUED';

-- Cancellation handler can immediately terminate an unclaimed job.
UPDATE jobs
SET status = 'CANCELLED', version = version + 1
WHERE id = :jobId
  AND tenant_id = :tenantId
  AND status = 'QUEUED';
~~~

With proper transactions/locking, **only one update applies to the QUEUED state**. The runner-up observes 0 affected rows and re-reads the new state to decide: the worker skips a `CANCELLED` job; the handler records `CANCEL_REQUESTED` if the job is already `RUNNING` and still stoppable.

Note that `WHERE id + tenant_id` only guards **existence scoping**; prior to that, the handler must verify the principal is authorized to cancel the job. Never use a `tenant_id` taken directly from an unverified body or request header.

### 5.2. Checkpoints and the Check-Then-Act Window

A worker might observe `cancelRequested=false` at 10:00:01 and immediately afterward the handler sets the cancel flag. If the worker starts sending the email at 10:00:02 without checking again, the cancel request arrived **before the side effect** yet failed to prevent it.

For **side effects inside the same database**, lock the job or issue a conditional update within the **same transaction** that writes the effect:

~~~text
transaction:
  lock job row
  if status == CANCEL_REQUESTED: stop before effect
  if status != RUNNING: do not process
  write business effect (same database)
  record effect committed and terminal status
commit
~~~

If the cancellation handler locks the job first, it transitions the cancellation state; the worker sees it and stops. If the worker locks first, it writes the effect and terminal status and commits; the cancellation handler reads the new state and reports **too late**. This is the **linearization point**: the outcome reflects commit order, independent of when the user clicked the button.

**Never hold a database transaction or row lock across a long HTTP call to a payment provider.** That lock does not cover the provider's side effect and can stall the system. For external systems, use the operation, idempotency, and reconciliation model in Section 6.

### 5.3. Cooperative Worker Stopping, Not Arbitrary Killing

After seeing `CANCEL_REQUESTED`, the worker should stop at a safe checkpoint: before starting a new step, between data batches, or before publishing/recording the final output. Conclude `CANCELLED` only after confirming remaining steps will not continue generating side effects outside the contract.

In Java, `Future.cancel(true)` or `Thread.interrupt()` **only requests interruption** of the running thread and depends on whether code/libraries handle interrupts cooperatively. It **does not roll back committed transactions**, does not retract requests already sent to a provider, and cannot stop a worker in another process/pod. Force-killing a process/container even strips the system of evidence about the outcome.

### 5.4. Leases When Workers Can Run Duplicates

Queues typically deliver events **at least once**. After a timeout or crash, two workers may both believe they own the job. Use bounded leases, `ownerId`, version/fencing tokens, and verify the token on every result write. An old worker must never overwrite the new worker's state.

However, fencing only protects systems that **actually verify the token**; it cannot make a sent email or captured payment vanish. Each side effect needs its own business reference/idempotency. **Cancellation and duplicate delivery are two separate risks** that must both be handled.

## 6. When External Side Effects Have Already Started

Suppose a job has this sequence of steps:

~~~text
QUEUED -> build report -> upload file -> send email -> SUCCEEDED
~~~

At each point, the cancellation policy must answer: **can the next step be blocked, have any effects already committed, do we know for sure, and how must we compensate?**

### 6.1. Three Outcome Categories for a Side Effect

| Category | Evidence | Decision |
|---|---|---|
| **Not started** | Command not yet sent and lock/checkpoint blocks next step | Safe to cancel before the step |
| **Committed** | Provider transaction ID, event receipt, transaction record, or published artifact | **Never claim rollback**; if needed, trigger compensation |
| **Unknown outcome** | Command sent, connection timed out, no final response | Move to `OUTCOME_UNKNOWN`, reconcile via reference/webhook |

**A timeout does not prove failure.** If a payment provider times out after receiving a capture command, retrying with a new key can charge twice. Keep the **same provider idempotency key** or query the outcome via the business reference; never automatically issue a reversing action before knowing whether the first step committed.

### 6.2. Using Outbox/Operations and Per-Step Records

One design stores **jobs** (status, phase, version, cancelRequested, lease), **job_steps** (type, state, externalReference, committedAt), and **outbox** (eventId, stepId, payload, publishedAt).

Inside one transaction, create the job/step and outbox; the worker calls the external system using a **step-stable key**. When the outcome returns, store the reference and state. If cancellation is requested while awaiting the provider, the handler **does not declare `CANCELLED`**; it marks verification needed and decides the next step afterward.

Avoid publishing an outbox event **outside a transaction** and then marking the job `CANCELLED` as soon as the flag is seen: a consumer may already have received the event. Also never assume “deleting an outbox row” recalls an already-sent event.

### 6.3. Compensation Is a New Workflow

Once an effect commits, you can only **execute a new action** if business rules allow: refund/void after payment capture, releasing an inventory reservation, revoking a published file, or sending a correction email. Those steps have their own permissions, idempotency, states, and errors; refunds can incur fees, downloaded files cannot be pulled back off a user's disk, and delivered emails cannot be deleted from an inbox.

If a command was sent and the provider timed out, store `OUTCOME_UNKNOWN` and reconcile using the business reference. Only after knowing whether the effect occurred should you choose compensation or confirm cancellation. For example, an email provider returning “accepted” does not necessarily mean “delivered”: the contract must define which milestone is the point of no return.

## 7. Java/Spring Boot: Atomic Cancellation Acceptance

The example uses **Java 17+, Spring Boot 3, Spring MVC, and JPA**; this illustrates the core logic and requires adding entities, repositories, mappers, exception handlers, and security configuration to run standalone. In particular, the **queue/outbox mechanism** and workers must share a durable state store rather than merely sharing JVM variables.

### 7.1. DTOs and Controller

~~~java
enum JobStatus {
    QUEUED, RUNNING, CANCEL_REQUESTED, CANCELLED,
    SUCCEEDED, PARTIALLY_COMPLETED, FAILED, OUTCOME_UNKNOWN
}

enum CancelStatus {
    ACCEPTED, COMPLETED, TOO_LATE, REJECTED, REQUIRES_RECONCILIATION
}

record CancelJobRequest(@NotBlank String reason) {}

record CancelReceipt(
    UUID id,
    UUID jobId,
    CancelStatus status
) {}

record CancelResult(
    CancelReceipt receipt,
    boolean completedSynchronously
) {}

@RestController
@RequestMapping("/v1/report-jobs/{jobId}/cancellation-requests")
class JobCancellationController {
    private final JobCancellationService service;
    private final ActorFactory actors;

    JobCancellationController(
            JobCancellationService service, ActorFactory actors) {
        this.service = service;
        this.actors = actors;
    }

    @PostMapping
    ResponseEntity<CancelReceipt> cancel(
            @PathVariable UUID jobId,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CancelJobRequest body,
            @AuthenticationPrincipal Jwt jwt) {

        Actor actor = actors.fromVerifiedJwt(jwt);
        CancelResult result = service.requestCancel(
            actor, jobId, key, body.reason()
        );
        URI uri = URI.create(
            "/v1/report-jobs/" + jobId
            + "/cancellation-requests/" + result.receipt().id()
        );

        return ResponseEntity.status(
                result.completedSynchronously()
                    ? HttpStatus.CREATED
                    : HttpStatus.ACCEPTED
            )
            .location(uri)
            .cacheControl(CacheControl.noStore())
            .body(result.receipt());
    }
}
~~~

The controller uses **UUID**, whereas `job-701` above was a simplified ID. **`ActorFactory` must rely on a verified JWT**, never trusting tenant/roles from the body.

**Replays must return the original acceptance outcome** (stored status/Location/body). This illustrative controller does not freeze the response if the receipt later changes from `ACCEPTED` to `COMPLETED`; production code should snapshot the initial response. Clients use **GET cancellation resource** to check the updated state.

### 7.2. Service Recording the Cancel Request and Updating Job State

~~~java
@Service
class JobCancellationService {
    private final JobRepository jobs;
    private final CancelRequestRepository requests;
    private final JobPolicy policy;
    private final OutboxRepository outbox;

    // Constructor injection omitted.

    @Transactional
    CancelResult requestCancel(
            Actor actor, UUID jobId, String rawKey, String reason) {

        String key = validateIdempotencyKey(rawKey);
        Job job = jobs.lockVisibleInTenant(
            jobId, actor.validatedTenantId()
        ).orElseThrow(HiddenNotFoundException::new);
        policy.requireCanRequestCancellation(actor, job);

        // Scope: tenant + job + actor + key.
        CancelRequest existing = requests.findByScopeAndKey(
            job.getTenantId(), jobId, actor.id(), key
        );
        if (existing != null) {
            if (!existing.sameOriginalReason(reason)) {
                throw new IdempotencyKeyReusedException(); // 422
            }
            return existing.originalHttpResult();
        }

        boolean immediate;
        if (job.getStatus() == JobStatus.QUEUED) {
            job.setStatus(JobStatus.CANCELLED);
            immediate = true;
        } else if (job.getStatus() == JobStatus.RUNNING) {
            job.setStatus(JobStatus.CANCEL_REQUESTED);
            immediate = false;
        } else {
            // Includes terminal states and an existing cancel request under a different key.
            throw new JobCannotBeCancelledException(); // 409
        }

        CancelRequest created = requests.create(
            job, actor, key, reason,
            immediate ? CancelStatus.COMPLETED : CancelStatus.ACCEPTED
        );
        jobs.save(job);
        requests.save(created);
        outbox.enqueueCancellationSignal(job.getId());

        // Transaction commits job, receipt, and outbox together.
        return created.originalHttpResult();
    }
}
~~~

`JobRepository.lockVisibleInTenant` assumes **SELECT ... FOR UPDATE** inside the same transaction. Every path for **worker job claiming, state transitions, and effect commits** must apply compatible locking/CAS; if only the cancellation handler locks while workers write freely, races remain.

**Idempotency keys require a unique constraint** on the exact scope, even though the handler locks the job to serialize cancel requests. `sameOriginalReason` represents a **canonicalized request fingerprint**, not merely string equality if the body contains extra fields.

For `QUEUED` jobs, setting `CANCELLED` immediately is only valid if the system **guarantees no worker/effect has already claimed it** and the queue consumer ignores late-arriving messages. For `RUNNING` jobs, setting `CANCEL_REQUESTED` **does not kill the thread**; the worker must read the flag and stop safely.

### 7.3. Worker Checking Before Steps with Side Effects

~~~java
@Service
class JobStepService {
    private final JobRepository jobs;
    private final ReportRepository reports;
    private final CancelRequestRepository requests;

    @Transactional
    void commitInternalReport(UUID jobId, UUID tenantId, ReportData data) {
        Job job = jobs.lockVisibleInTenant(jobId, tenantId)
            .orElseThrow(JobGoneException::new);

        if (job.getStatus() == JobStatus.CANCEL_REQUESTED) {
            job.setStatus(JobStatus.CANCELLED);
            requests.markAcceptedAsCompleted(jobId);
            return;
        }
        if (job.getStatus() != JobStatus.RUNNING) {
            return; // Stale worker must not write when job is not RUNNING.
        }

        reports.saveReportResult(jobId, data); // Same database transaction.
        job.setStatus(JobStatus.SUCCEEDED);
        requests.markAcceptedAsTooLate(jobId);
    }
}
~~~

This snippet illustrates **committing a report within the same database**. If the report involves uploading to object storage or sending emails, `reports.saveReportResult` cannot make external side effects atomic on its own: separate steps/operations and reconciliation are required. Marking `TOO_LATE` in the example applies to an accepted cancel request that **arrived too late to stop the commit**; if a job had no cancellation request, no record needs updating.

### 7.4. Response When Too Late

If a worker already committed effects and the job is `SUCCEEDED`, a new cancel request is rejected:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/job-already-terminal",
  "title":"Conflict",
  "status":409,
  "code":"JOB_ALREADY_TERMINAL",
  "detail":"The job has already completed; it cannot be cancelled via this operation."
}
~~~

If the user needs to **delete a generated report or refund a captured payment**, the API should expose a **new authorized resource/workflow**, rather than reusing the old cancel request with false promises of rollback.

## 8. Security and Observability During Job Cancellation

Someone authorized to **view** a job is not automatically authorized to **cancel** it. Workers and APIs must never treat knowing `jobId`/`cancellationId` as proof of permission.

- **Authentication and tenant isolation:** GET job, POST cancel request, GET cancellation request, and compensation resources all verify principal/tenant from a trusted source; return neutral 404s to avoid probing out-of-scope IDs.
- **Action-level authorization:** owners cancel their own exports; managers within scope; payment jobs may require separate approval. Re-check permissions even on key replays.
- **Do not blindly authorize via links:** if a representation includes a `cancel` action link, that is purely a UX hint; the endpoint still enforces permissions, state, and race checks.
- **Abuse prevention:** rate-limit cancellation/retry/poll requests so users cannot flood workers with churn; audit who cancelled, when, why, and the outcome.
- **Protect outcomes:** receipts must not leak file URLs, recipient emails, provider transaction IDs, or another tenant's data; viewing reconciliation details requires separate permissions.

Track `jobId`, `cancelRequestId`, phase, commit timestamps, provider outcomes, `TOO_LATE`, **cancellation latency**, stuck `CANCEL_REQUESTED` jobs, overdue `OUTCOME_UNKNOWN` jobs, and compensation failures. Configure alerts; never log tokens or sensitive data.

## 9. Testing Real Contention Points

| Case | Condition | What to verify |
|---|---|---|
| T01 | Cancel before worker claims | Job becomes `CANCELLED`, worker creates no effects |
| T02 | Worker claim and cancel arrive concurrently | One deterministic commit order; never both “cancelled for sure” and a new effect |
| T03 | Job RUNNING, cancelled before checkpoint | Worker sees flag, stops safely, receipt becomes `COMPLETED` |
| T04 | Effect committed before cancel | Job still reflects true outcome, request gets `TOO_LATE` or 409 |
| T05 | Provider times out right after accepting capture/email | `OUTCOME_UNKNOWN`, reconciled; never resent with a new key |
| T06 | Two workers process duplicate event, one loses lease | Fencing/idempotency prevents duplicate writes |
| T07 | Retry same key after losing HTTP response | Returns original request result; no new cancel request created |
| T08 | Same key, different reason/payload | Fingerprint error; job unchanged |
| T09 | Another tenant sends jobId or cancellationId | 404/hidden per policy; state not leaked |
| T10 | Read-only actor POSTs cancel | 403; job untouched |
| T11 | Artifact cleanup fails after worker stopped | Does not claim cleanup finished; retried/monitored |
| T12 | Cancellation accepted, worker crashes and restarts | Cancellation state/flag durable, prohibited steps never resume |

### MockMvc: Permissions and Terminal Jobs

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class JobCancellationApiTest {
    @Autowired MockMvc mvc;

    UUID finishedJobId; // Fixture: SUCCEEDED in tenant-a

    @Test
    void terminalJobRejectsNewCancellation() throws Exception {
        mvc.perform(post(
                "/v1/report-jobs/{id}/cancellation-requests",
                finishedJobId
            )
            .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-a")))
            .header("Idempotency-Key", "\"new-intent-test\"")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reason\":\"USER_REQUESTED\"}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("JOB_ALREADY_TERMINAL"));
    }

    @Test
    void otherTenantCannotCancel() throws Exception {
        mvc.perform(post(
                "/v1/report-jobs/{id}/cancellation-requests",
                finishedJobId
            )
            .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-b")))
            .header("Idempotency-Key", "\"another-test\"")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reason\":\"USER_REQUESTED\"}"))
            .andExpect(status().isNotFound());
    }
}
~~~

This is an **illustrative test**, needing fixtures, appropriate `cancel` permissions, imports, and a real ProblemDetail mapper. Spring Security Test's `jwt()` does not verify real token signatures, issuers, or audiences; add separate security integration tests. Concurrency tests T02/T06 must run against a **production-like database and worker/queue**, using barriers or fault injection right at claim/commit points; sequential MockMvc tests cannot prove race safety.

## 10. Exercise and Checklist

**Exercise:** An invoice-generation job has three steps: (1) computation, (2) payment capture via a provider, (3) sending an email. Define the cancellation policy if the cancel request arrives **before step 1**, **while calling step 2**, and **after the email was accepted**.

**Reference solution:** Before claim, atomically cancel the `QUEUED` job so no steps start; if computation is running, stop at a safe checkpoint. While calling the provider, record `CANCEL_REQUESTED` without **declaring CANCELLED**; if the outcome is unclear, move to `OUTCOME_UNKNOWN` and reconcile using the business reference/idempotency key. If capture succeeded, trigger a separate refund/void workflow if allowed by business rules. If the email was accepted by the provider, deleting the job cannot “recall” the email; record the real outcome and optionally send a correction notice.

**Pre-implementation checklist:**

- [ ] Contract distinguishes **cancellation request accepted** from **job actually stopped**.
- [ ] States `QUEUED`/`RUNNING`/`CANCEL_REQUESTED`/terminal exist with atomic transition rules.
- [ ] Workers check cancellation flags at checkpoints; never equate thread interruption with rollback.
- [ ] Steps with side effects define commit points and how to detect **unknown** outcomes.
- [ ] Idempotency exists for both cancellation requests and external side effects; retries never create new side effects.
- [ ] Outbox, leases/fencing, reconciliation, and compensation exist where architecture requires.
- [ ] HTTP `202/201/200/409/401/403/404` and Problem Details are documented; `Location` points to a tracking resource.
- [ ] Cancel permission is distinct from read permission, with tenant isolation and full auditing.
- [ ] Tests cover claim-vs-cancel races, crashes, provider timeouts, replays, cross-tenant attempts, and cleanup failures.

**Further reading:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (202, POST, GET, preconditions); [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0).

**Conclusion:** Cancelling an asynchronous job is a **state-coordination protocol** among the client, API, worker, and side-effecting systems. Proper design never promises to roll back what already happened; it accurately reports **accepted, stopped, too late, or unknown outcome**, prevents new steps via transactions/checkpoints, and recovers via reconciliation or compensation when necessary.
