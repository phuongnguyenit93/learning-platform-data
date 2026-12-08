# Concurrent Claim Load

A campaign has only 100 benefit slots, yet thousands of users click claim at the same time. The API may respond quickly and show a low HTTP 5xx rate, while in reality 103 slots were granted, one account claimed twice, or quota was deducted even though the user was not authorized. Those outcomes violate business rules, even if the performance charts look good.

In the **Load Testing** chapter of the Business Logic Security module, concurrent claim load is load testing for the operation where multiple callers contend for a finite benefit. The verification target has two parts: the system preserves **business invariants under load**, and processing outcomes can be observed, reconciled, and recovered within defined limits.

## 1. Objectives and Understanding Claims

In this lesson, a claim is an operation in which a subject requests to receive a benefit, such as a promo code, participation slot, trial turn, or reward. Do not confuse a business claim with an identity attribute in a token.

After this lesson, you will be able to:

- Design load focused on a hot resource with a finite number of slots.
- Distinguish between a request, a claim intent, a slot allocation record, and an issued benefit.
- Verify no quota oversubscription, no duplicate claims, and no grants to unauthorized subjects.
- Separately design same-key, different-key, and multiple valid identity groups.
- Measure business throughput alongside latency, load-limiting responses, and undetermined outcomes.
- Reconcile the database, outbox, and benefit issuance system after load ends.
- Read reports without treating 429s, timeouts, or success responses as the whole truth.

A load test generally does not deterministically reproduce every interleaving schedule. It complements invariant tests, coordinated integration tests, and object-level authorization tests; it does not replace those layers.

## 2. Business Model and Invariants

### 2.1. Sample Campaign Contract

The fixture contains a campaign `CAMPAIGN-A` belonging to tenant `T1`:

- Remains `OPEN` throughout the baseline scenario.
- Capacity `C` is provisioned as a fixed value before the run.
- Each eligible participant may receive at most one slot in the campaign.
- No cancellations, transfers, or refunds of slots in the baseline scenario.
- Accepting a claim creates a committed `ALLOCATED` record; a worker later issues the benefit and transitions it to `ISSUED`.
- If issuance encounters a transient error, the claim retains its `ALLOCATED` slot for retry per policy and does not automatically turn into a new slot.

If the product includes cancelled, expired, or refunded states, model those state transitions separately. Do not arbitrarily exclude them from counts to make quota reports look right.

### 2.2. Slot Conservation

Let:

```text
C = fixed capacity of the campaign
R = number of remaining available slots
G = number of committed ALLOCATED or ISSUED claims
```

Invariants:

```text
R >= 0
0 <= G <= C
R + G = C
```

A slot in `ALLOCATED` already occupies capacity, even if the benefit has not yet been issued by the worker. Counting only `ISSUED` can miss cases where multiple requests were concurrently promised grants exceeding capacity.

At the same time:

```text
for each (tenant, campaign, participant):
    at most one granted claim in the baseline model

every granted claim:
    belongs to the right tenant and campaign
    is bound to an authorized and eligible participant at the defined boundary
```

If the campaign designates an eligible group upfront, verify eligibility against server-side sources. A client-sent `eligible = true` or `participantId` field does not prove entitlement.

### 2.3. Do Not Check Only the Counter

A non-negative remaining counter is insufficient. Two requests can both read `1`, both create a claim, and each write `remaining = 0`. Then `G = 2` for a capacity of `1`, yet the counter remains non-negative.

The oracle must cross-check the counter against authoritative claim records. Expected capacity must come from the fixture or an authorized allocation ledger, not merely by re-reading a field that the application might accidentally increment to balance numbers.

### 2.4. Issued Benefits Must Not Be Duplicated

Distinguish the units:

| Unit | Meaning |
|---|---|
| Request attempt | A single network send, including retries |
| Claim intent | A participant wanting to receive one slot in the campaign |
| Granted claim | One `ALLOCATED`/`ISSUED` record occupying one slot |
| Logical event | The slot allocation event, with a stable identifier |
| Message delivery | May occur multiple times under at-least-once semantics |
| Issuance effect | The benefit actually created in the receiving system |

An event can be redelivered without creating the benefit a second time. Therefore, do not use the number of network calls as the sole proxy for the number of issuance effects.

## 3. API and Initial Data

Example request:

```http
POST /v1/campaigns/CAMPAIGN-A/claims HTTP/1.1
Host: rewards.test
Authorization: Bearer <token-for-participant-A>
Content-Type: application/json
Idempotency-Key: claim-A-operation-1

{}
```

The server derives the participant and permitted scope from the identity and authorization relationship. For example, do not let the client freely specify the recipient in the body. An administrative claim-on-behalf API requires separate permissions and test cases.

Illustrative response contract:

| Outcome | Illustrative HTTP | Meaning |
|---|---:|---|
| GRANTED | 201 | Claim was allocated a slot and committed |
| REPLAYED | 200 | Same operation already applied; returns existing claim |
| ALREADY_CLAIMED | 409 | New key, but participant already has a claim |
| SOLD_OUT | 409 | No grantable slots remaining |
| CAMPAIGN_CLOSED | 409 | Claim not allowed in current state |
| FORBIDDEN | 403 | Caller is not permitted to claim |
| REQUEST_THROTTLED | 429 | Request-limited at the enforcement layer |

Exact codes must follow the project's API. If the API returns `202 PROCESSING`, do not count it toward `G` from that response alone; query the final state or ledger to determine whether it was granted.

In the sample contract, an already-granted operation must replay to the same claim ID. A new key must not let a participant bypass the one-slot rule. When a participant has already claimed and the campaign is also sold out, the precedence between `ALREADY_CLAIMED` and `SOLD_OUT` must be defined; do not let the oracle assume something not specified in the contract.

### 3.1. Minimal Fixture

- A fresh campaign with known capacity.
- A list of eligible participants with valid credentials.
- An ineligible group and a group belonging to a different tenant.
- Idempotency keys with a clear relationship to each participant and operation.
- A dedicated data namespace for each test run.
- A benefit issuance adapter in the test environment.
- Observability into claims, counters, outbox, and issuance effects.

Run control requests at low load first. If the campaign is in the wrong state or tokens are invalid, thousands of error responses do not prove safety under load.

## 4. Distinguishing Scheduled Load, Actual Load, and Business Effect

### 4.1. Three Load Levels to Record Separately

**Scheduled load:** the number of requests the plan intends to emit over time.

**Started load:** requests that the load generator actually initialized and placed onto the send path.

**Load reaching the business processing layer:** requests passing through the gateway, authentication, and load limiting to reach the claim operation.

The load generator may fall behind schedule. The gateway may return 429 before requests enter the service. Both reduce actual contention on the counter, even if the configured number looks large.

Once the dispatch schedule closes and no pending work remains in the scheduler:

```text
scheduledAttempts = startedAttempts + notStartedAttempts
```

After all client-side calls have completed:

```text
startedAttempts = httpResponsesObserved + transportFailures
```

This is a generator reconciliation check, not an equation for the number of claims. A 5xx response or transport error can still occur after the server has committed.

### 4.2. Do Not Infer Business Effect from Network Outcomes

A request timeout does not automatically mean rejection. It may not have entered the server, may be waiting on a lock, or may have been granted with the response lost.

Similarly:

- A `201` per contract must correspond to one durable claim.
- A `200` replay may occur multiple times pointing to the same claim.
- A `429` typically indicates the enforcement layer rejected additional requests, though the test still needs to know where in the system it is applied.
- A `5xx` must not automatically be treated as `SOLD_OUT`.
- A `202` reflects in-progress handling only if the contract defines it that way.

The final oracle must use authoritative data and reconcile operations with undetermined outcomes. Counting `201 + 200` to obtain the number of granted users will double-count.

### 4.3. One Virtual User Is Not Automatically One Participant

If every virtual user uses the same token, the load test mainly exercises a single participant resending or being blocked as a duplicate. It does not represent thousands of eligible users contending for slots.

Conversely, if every request uses a fresh participant, the test barely checks idempotency or per-recipient uniqueness. Different load groups are needed for different objectives.

## 5. Load Scenario Matrix

The values below are exercise parameters, not SLOs or recommended configurations for every system.

| Scenario | Data and Load | What Must Be Proven |
|---|---|---|
| One campaign, many users | C = 100, 500 participants, one key each | Never grant more than 100; no wrong participant |
| Resend same operation | 50 participants, each repeating one key 10 times | At most one claim per participant, replay returns same ID |
| Change key to claim more | 50 participants, each using 10 different keys | Business uniqueness does not depend on the key |
| Mixed group | Valid, ineligible, and cross-tenant callers | No unauthorized grants, no result leakage |
| Multiple replicas | One campaign routed across instances | Does not rely on single-process in-memory locks |
| Multiple independent campaigns | Multiple separate capacity buckets | No quota mixing or overly broad global locks |
| Lost response and retry | Some requests commit but lose response | No double grant, outcomes can be reconciled |
| Overload beyond capacity | Keep campaign and pool observable | Controlled degradation, invariants still hold |

### 5.1. Separate Sufficient-Quota and Quota-Contention Scenarios

With `C` greater than or equal to the number of participants, you can test a longer successful grant path and benefit issuance rate.

With `C` smaller than the number of participants, most of the second half of the run may hit only the `SOLD_OUT` branch. This behavior is worth measuring, but it does not reflect grant throughput while resources remain.

Record the timestamp when slots are exhausted and analyze the before/after phases separately. If you want to repeat multiple contention waves, create a fresh campaign per wave; do not reset a counter that already has old claims without modeling that data.

### 5.2. Do Not Impose Unspecified Fairness Expectations

Concurrent claims do not guarantee first-come-first-served by client click time by default. Networks, gateways, and schedulers can reorder requests.

Only assert FIFO, per-tenant fair share, or priority for a group if the product makes that commitment and defines specific ordering points. Do not call a later client-side participant winning a business bug solely because of load-generator log order.

## 6. Load Generator Design

### 6.1. Concurrency-Driven Load vs. Arrival-Schedule Load

**Closed model:** keeps at most `W` requests in flight. When one request finishes, the next is dispatched. When the system slows down, request start rate drops accordingly.

**Open model:** dispatches requests according to a chosen arrival schedule, such as a target rate or a sudden spike. When the server slows down, request demand continues on schedule within generator resource limits.

The two models answer different questions:

- A closed model creates bounded contention and makes draining all tasks straightforward.
- An open model lets you observe behavior under independent arrival demand, but missed dispatches and backlog policy must be recorded.

Do not label a loop with `W` workers as "sustaining exactly X requests/sec" without measuring the actual rate. Do not let an open model accumulate an unbounded queue and burst-flush later without recording scheduling lag.

In steady state, the approximate relationship between in-flight requests, admitted rate, and average duration can serve as a sanity check:

```text
average inFlight ≈ actual throughput × average duration
```

This relationship requires the same measurement boundary and steady-state conditions; do not substitute p95 for average duration and treat it as an identity, nor use it to precisely predict a short burst.

### 6.2. Generator-Side Resource Limits

Explicitly configure:

- Maximum concurrent in-flight requests.
- Maximum duration or maximum attempt count.
- Timeouts for connection, request, and reconciliation steps.
- Handling for late arrivals: drop the slot, enqueue into a bounded backlog, or record lag.
- Retry count and retry budget.
- Trace volume limits so logging does not bottleneck the generator.

Monitor CPU, memory, connection pool, and generator errors. If the generator executes only part of the plan, the results can still be useful, provided the actual load is reported.

### 6.3. Pseudocode for a Bounded-Window Contention Wave

```text
plan = list of attempts, bound to participant and key
inFlight = set of running tasks
observations = storage for per-attempt results

dispatch up to W initial attempts

while unissued attempts remain or tasks are in flight:
    wait for one task to complete within deadline
    record response or exception with attemptId
    remove task from inFlight
    if attempts remain and budget is not exhausted:
        dispatch next attempt

stop creating new attempts
collect all remaining tasks or mark outcomes undetermined
reconcile operations with the server
wait for related pipeline to finish or report non-convergence
read final business snapshot
```

Do not ignore exceptions in futures. A harness timeout is not `SOLD_OUT`, and cancelling a future does not guarantee the server-side request was cancelled.

### 6.4. Creating Intentional Bursts

You can use a start gate so the initial wave launches nearly together or control the arrival schedule. That creates contention pressure, though it does not guarantee requests reach the quota update statement at the exact same instant.

If you need to prove a specific read-write bug, add a coordinated integration test at the appropriate boundary. Do not endlessly increase `W` as a substitute for understanding the race window.

## 7. Java Example: Generating a Claim Plan with Explicit Key Relationships

The Java 17 snippet only generates input data for the generator. It does not send HTTP requests and is not itself a load runner. A participant alias is a synthetic fixture identity mapped by an adapter to valid credentials; do not pass the alias as an arbitrary recipient field in the body.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Random;

enum ClaimPattern {
    UNIQUE_PARTICIPANTS,
    REPEAT_SAME_KEY,
    REPEAT_DIFFERENT_KEYS
}

record ClaimAttempt(
        String attemptId,
        String participantAlias,
        String campaignId,
        String idempotencyKey) {}

final class ClaimPlans {
    static List<ClaimAttempt> build(
            String runId,
            String campaignId,
            List<String> participants,
            int copies,
            ClaimPattern pattern,
            long shuffleSeed) {

        if (copies <= 0) {
            throw new IllegalArgumentException("copies must be positive");
        }
        if (new HashSet<>(participants).size() != participants.size()) {
            throw new IllegalArgumentException("participant aliases must be unique");
        }
        if (pattern == ClaimPattern.UNIQUE_PARTICIPANTS && copies != 1) {
            throw new IllegalArgumentException("unique pattern requires one attempt");
        }

        List<ClaimAttempt> attempts = new ArrayList<>();
        int sequence = 0;

        for (int actorIndex = 0; actorIndex < participants.size(); actorIndex++) {
            String participant = participants.get(actorIndex);
            String operationKey = runId + "-actor-" + actorIndex + "-claim";

            for (int copy = 0; copy < copies; copy++) {
                String key = pattern == ClaimPattern.REPEAT_DIFFERENT_KEYS
                        ? operationKey + "-copy-" + copy
                        : operationKey;

                attempts.add(new ClaimAttempt(
                        runId + "-attempt-" + sequence++,
                        participant,
                        campaignId,
                        key));
            }
        }

        Collections.shuffle(attempts, new Random(shuffleSeed));
        return List.copyOf(attempts);
    }
}
```

In the fixture, `runId` must be fresh for a new run and conform to the header format accepted by the API. Keep the key identical across retries of the same operation. `attemptId` differs so each call can be reconciled individually.

A shuffle seed reproduces plan ordering for the same inputs. It does not reproduce thread scheduling, lock ordering, or routing across replicas. Traces must retain configuration, plan, and observed outcomes.

Do not generate a new random key inside each retry if the goal is to test the same operation. Nor should you use the same key for every participant unless that matches the scope scenario under test.

## 8. Post-Load Data Oracle

### 8.1. Choosing a Consistent Read Point

Before taking the final snapshot:

1. Stop dispatching new attempts.
2. Collect client results and record the list of undetermined ones.
3. Identify server-side requests that may still be running using the run's correlation/operation IDs.
4. Reconcile via lookup APIs or authoritative sources.
5. Wait for fixture issuance workers to reach their defined state within a deadline.
6. Read counters, claims, and ledgers using an appropriate consistent snapshot.

If you have not verified that requests and workers have finished, do not clean up and report pass. In-flight tasks could commit after the snapshot or after the campaign is reused.

Opening a new read transaction does not automatically guarantee every query inside it sees the same snapshot across every database. Choose an isolation level or point-in-time extraction method appropriate to the DBMS and architecture under test.

### 8.2. Reconciling Capacity and Claims

Illustrative query using a hypothetical schema:

```sql
SELECT
    p.tenant_id,
    p.campaign_id,
    p.capacity,
    p.remaining,
    COUNT(c.claim_id) AS granted_count
FROM campaign p
LEFT JOIN campaign_claim c
    ON c.tenant_id = p.tenant_id
   AND c.campaign_id = p.campaign_id
   AND c.status IN ('ALLOCATED', 'ISSUED')
WHERE p.tenant_id = :tenant_id
  AND p.campaign_id = :campaign_id
GROUP BY
    p.tenant_id, p.campaign_id, p.capacity, p.remaining;
```

The oracle verifies capacity equals the provisioned fixture value, `remaining` is non-negative, and `remaining + granted_count == expectedCapacity`. Use `COUNT(c.claim_id)` instead of `COUNT(*)` so a campaign with zero claims is not counted as one due to the `LEFT JOIN`.

The scope must cover the exact data of the run. Do not filter only by requests that received `201`, as that misses claims that committed while the client timed out.

### 8.3. Finding Duplicate Participant Grants

```sql
SELECT
    tenant_id,
    campaign_id,
    participant_id,
    COUNT(*) AS granted_per_participant
FROM campaign_claim
WHERE tenant_id = :tenant_id
  AND campaign_id = :campaign_id
  AND status IN ('ALLOCATED', 'ISSUED')
GROUP BY tenant_id, campaign_id, participant_id
HAVING COUNT(*) > 1;
```

The result must be empty in the baseline model. An appropriate unique constraint can prevent the bug, but tests still need to check that the application handles conflicts without falsely returning success or leaving orphan outbox records.

### 8.4. Reconciling Identity and Authorization

Compare the set of granted participants with the fixture's eligible set, and verify the tenant/campaign of every claim. A total of 100 can still be wrong if an unauthorized caller claimed on behalf of an eligible user.

Additional checks:

- A's response does not reference a claim belonging to B.
- Using the same key string in another tenant does not retrieve T1's result.
- Unauthorized callers do not create claims or benefits, even while the campaign has available slots.
- A claim does not point to a nonexistent campaign or the wrong tenant.

Under high load, unauthorized callers may be rate-limited before reaching the authorization branch. That group tests admission at the observed boundary but does not prove full authorization. Keep a dedicated authorization test at low enough load to reach the business branch.

### 8.5. Reconciling Outbox and Issuance Effects

For a design with one allocation event per claim:

```text
each granted claim has exactly one logical ClaimAllocated event
the event binds to the right claim, tenant, and participant
no allocation event exists for rolled-back operations
each claim has at most one actually issued benefit
```

By the contractual issuance completion deadline, claims should converge to `ISSUED` or a clearly reported actionable state. Do not demand `ISSUED` immediately upon response if the pipeline is asynchronous.

Count claims, events, and benefits in separate sets or queries before reconciling. Joining multiple one-to-many tables and running `COUNT` can multiply rows and cause false-positive duplicate reports from the oracle.

## 9. Measuring Performance Without Losing Business Correctness

### 9.1. Metric Groups to Separate

| Group | Example Metrics | Question Answered |
|---|---|---|
| Generator | Scheduled, started, not started, scheduler lag | Did it actually generate the planned load? |
| HTTP | RPS, latency by outcome, transport error | What did callers observe? |
| Admission | Rate-limited requests, entered service, queue wait | How much load reached quota contention? |
| Business | New claims/sec, replays, sold out, duplicates | How many valid benefits were granted? |
| Database | Lock wait, transaction retry, deadlock, pool wait | Where are bottlenecks and conflicts? |
| Pipeline | Outbox lag, grant-to-issue time, dedupe hits | Are downstream effects keeping up? |
| Correctness | Oversubscription, wrong scope, remaining unknowns | Were rules preserved and reconciled? |

Latency should be split at least across `GRANTED`, `REPLAYED`, `SOLD_OUT`, throttled, and infrastructure errors. Once slots run out, fast `SOLD_OUT` responses can pull overall p95 down and mask a very slow grant path.

### 9.2. Request Throughput vs. Benefit Throughput

```text
requestThroughput = attempts with outcomes / corresponding measurement interval
grantThroughput = new durable claims / corresponding measurement interval
```

Specify the time denominator clearly: entire run, while-slots-remain phase, or steady window. Once the campaign sells out, `grantThroughput` can drop to `0` while `requestThroughput` stays high. This is not automatically a performance bug.

Measure acceptance-to-issuance duration separately. Prefer timestamps with a reliable relationship or measurements from the same clock; do not arbitrarily subtract clocks on two unsynchronized machines to conclude latency.

### 9.3. Acceptance Thresholds

Safety invariants such as no capacity oversubscription or no cross-tenant grants should not be replaced by an allowable error rate. A single oversubscribed slot is still a rule violation in this model.

Thresholds for p95, reconciliation time, technical error rate, and pipeline lag must be defined by system requirements. Numbers in these exercises are not ready-made production thresholds.

If every request gets `429`, quota may stay intact, yet there is insufficient evidence of claim processing capacity. Report correctness, load entering the service, and whether performance targets were met together.

## 10. Overload, Retries, and Controlled Load Shedding

### 10.1. Load Limiting Does Not Replace Atomicity

Rate limits can reduce requests reaching the service, yet still let two requests race for the final slot. The backend needs proper quota protection, uniqueness, and transaction mechanisms.

One implementation pattern conditionally updates `remaining`, inserts the claim, and writes the outbox in the same transaction, backed by a per-participant unique constraint. A load test does not assume this is implemented correctly; the oracle must verify outcomes after both conflicts and rollbacks.

If inserting the claim fails because the participant already claimed, the `remaining` decrement must roll back or not happen. A slot must not be lost simply because a user changed keys and was caught as a duplicate late.

### 10.2. Controlling Retry Storms

Retries must distinguish:

- `SOLD_OUT` or `FORBIDDEN` are business outcomes; do not retry endlessly hoping to bypass rules.
- Transient errors may be retried per defined policy and budget.
- Undetermined outcomes after a lost response must preserve the original operation key when required by protocol.
- Wait hints or in-progress states must be respected per contract.

Separate runs without retries from runs with a retry policy. Record original requests alongside retry-generated requests so a retry-storm run is not labeled as the same input load.

### 10.3. Post-Peak Recovery Checks

After the load peak subsides, observe:

- Do queues and lock waits return to normal?
- Does the outbox continue draining?
- Are undetermined operations resolved within the deadline?
- Can valid new requests on another campaign be processed?
- Are there leaked workers or transactions holding locks abnormally?

A sold-out campaign returning only `SOLD_OUT` is insufficient to evaluate recovery of the new-grant path. Use another campaign fixture with remaining capacity for that check.

## 11. Example Reconciliation of a Run

Assume a scenario with capacity 100, 500 eligible participants, one attempt each, and no automatic retries.

### 11.1. Client Metrics

| Observation | Count |
|---|---:|
| Scheduled attempts | 500 |
| Started attempts | 500 |
| HTTP 201 GRANTED | 98 |
| HTTP 409 SOLD_OUT | 397 |
| HTTP 429 REQUEST_THROTTLED | 3 |
| Transport failures, effect initially unknown | 2 |

Observed responses total 498; adding 2 transport failures equals 500 started attempts. This is only the generator reconciliation.

You cannot conclude only 98 slots were granted. Nor can you treat the 2 timeouts as two `SOLD_OUT` cases.

### 11.2. Server Data

After confirming related requests have finished:

```text
capacity = 100
remaining = 0
ALLOCATED or ISSUED claims = 100
distinct granted participants = 100
wrong tenant/eligibility claims = 0
```

The two participants with transport failures are looked up by valid identity and both have committed claims. Those are two granted outcomes with lost responses; do not create new operations to "compensate" under the assumption the requests failed.

Upon reconciliation:

- 98 `GRANTED` responses map to 98 valid claims.
- Two transport failures map to the remaining two claims.
- 397 participants receiving `SOLD_OUT` and 3 throttled participants have no claims in this run.
- No extra, missing, or misattributed claims exist.

Thus, the allocation side satisfies invariants. Performance can only be judged based on actual load, latency, and load entering the service, not merely from granting all 100 slots.

### 11.3. Issuance Data

Immediately after the claim phase, there may be 98 `ISSUED` and 2 `ALLOCATED`. If workers are still processing within the contractually allowed window, you cannot yet conclude an issuance failure or report full completion.

At the reconciliation deadline, assume:

```text
ISSUED claims = 100
ClaimAllocated logical events = 100
distinct actual benefits = 100
deliveries to adapter = 104
unknown operations = 0
```

The four extra deliveries are retries of the same events and did not create new benefits. Under an at-least-once model with proper deduplication, 104 is not automatically a duplication bug.

If two `ALLOCATED` claims remain at the deadline, report issuance as failing requirements or failing to converge. Correct quota does not erase that issue.

### 11.4. Metrics That Look Close Yet Still Fail

| Outcome | Why It Fails |
|---|---|
| remaining = 0, G = 101, C = 100 | Exceeded capacity and broke conservation |
| G = 100 but only 99 distinct participants | Someone received two slots |
| G = 100, including one ineligible user | Broken authorization/eligibility check |
| G = 99, remaining = 0, no other hold state | One slot leaked from the model |
| G = 100, actual benefits = 101 | Pipeline created duplicate effects |
| All responses collected but one server request still running | Final snapshot not yet valid for conclusion |

## 12. Multiple Replicas, Multi-Tenancy, and Hot Resources

### 12.1. Do Not Let a Single Process Hide Bugs

An in-memory lock may preserve quota when every request hits one instance, then fail once another replica processes concurrently.

Multi-instance runs require:

- Confirming requests actually distribute across instances.
- Instances sharing the quota source and consistency mechanism by design.
- Idempotency and uniqueness scopes applying across instances.
- Traces sufficient to show whether retries switched instances.

Sticky sessions can skew distribution away from expectations. Configuring multiple replicas does not prove requests created contention across them.

### 12.2. One Hot Campaign vs. Multiple Independent Campaigns

Measure these two scenarios separately:

- One hot campaign exposes lock contention, counter contention, and final-slot races.
- Multiple independent campaigns demonstrate concurrent throughput across distinct buckets.

High aggregate throughput across many campaigns does not prove a single hot campaign preserves invariants. Conversely, locking an entire tenant or service might keep one campaign safe while making independent campaigns wait unnecessarily.

Reconcile correctness per bucket before aggregating. If campaign X oversubscribed by one slot while Y lost one slot, the system-wide sum might still equal total capacity.

### 12.3. Same Key in Different Scopes

Have a participant belonging to two valid tenants/campaigns use the same key string in contractually independent scopes. Each scope must preserve its own quota and outcome.

If the product defines keys with a broader scope, the generator must follow that definition. Verify there is no accidental cross-scope data return or mis-scoped deduplication.

### 12.4. Eligibility Changes Under Load

This is an extended scenario: a participant is removed from the eligible list or the campaign transitions to `CLOSED` while requests are in flight.

Define the effective boundary. For example, a claim is valid only if `OPEN` status and eligibility hold at the protected update boundary. Requests relying on stale reads must not commit after the change without re-checking.

Another policy may allow already-accepted operations to complete. Do not use client response time as a substitute boundary if the system does not commit to it.

Keep campaign-closing/eligibility-change scenarios separate from the baseline capacity run so the oracle does not conflate unspecified rules.

## 13. Observability and Evidence Collection

### 13.1. Linking Attempts to Operations and Claims

A useful trace records:

```text
runId
scenarioId
attemptId
participantAlias
campaignAlias
idempotencyKey or safe fingerprint for reconciliation
start/end timestamps per generator clock
HTTP status and business code or exception
returned operationId/claimId
handling instance if available
final lookup outcome
```

Do not log credentials or tokens. Use fixture aliases where possible. High-cardinality IDs belong in appropriate traces/logs; do not turn every `attemptId` or `participantId` into unbounded metric labels.

### 13.2. Server-Side Evidence

Collect relevant signals depending on system capabilities:

- Requests passing admission and reaching the handler.
- Quota update row counts, unique conflict outcomes, and transaction retry counts.
- Lock wait, connection wait time, and transaction errors.
- Committed claims/events and completed operations.
- Publisher, consumer, deduplication, and issuance effect states.

Do not infer global ordering solely from timestamps across different machines. Claims such as "the operation committed before the client retried" require verifiable signals or data, not just two log lines with close clocks.

### 13.3. Keep a Minimal Counterexample on Failure

If 101 granted slots are detected, preserve the run's campaign and ledger alongside the attempts contending for the final slots. Then shrink the participant count or use a capacity-1 fixture to intentionally reproduce the failure window.

Do not save only latency charts. A logic bug requires evidence of quota, identity, state, and effect-producing operations. Load test findings should lead to a smaller, more deterministic regression test for the root cause found.

## 14. Execution and Reporting Workflow

### Step 1: Lock the Contract

Document scope, capacity, eligibility, per-participant limits, slot-occupying states, replay policy, and issuance checkpoints. Define which outcomes require follow-up lookup.

### Step 2: Verify the Fixture at Low Load

Run one valid claim, one replay, one new key for the same participant, and one unauthorized caller on appropriate fixtures. Verify the generator sends the intended identities and keys.

### Step 3: Run Separate Scenarios

Start with sufficient-quota data, then quota contention, same key, different keys, and independent scopes. Record configuration and actual load for each run.

Do not collapse all scenarios into a single "success" rate. For example, business-correct `SOLD_OUT` differs from `5xx`, and a valid replay differs from granting a new claim.

### Step 4: Stop Load and Reconcile

Collect tasks, resolve undetermined outcomes, wait on the pipeline per deadline, and take a consistent snapshot. Clean up only once the run's data and workers are settled or isolated.

If effects remain undetermined, keep the undetermined status in the report. Do not create a new campaign under the same namespace to mask old data.

### Step 5: Report Three Conclusions

**Business correctness:** did quota, uniqueness, authorization, state machine, idempotency, and external effects pass?

**Performance at actual load:** did load level, outcome-grouped latency, requests reaching service, and issuance time meet agreed requirements?

**Recovery and reconciliation:** after overload or lost responses, did the system resolve all operations, drain the pipeline, and return to a usable state?

Example report template:

```text
Scenario:
Environment and replica count:
Capacity / participants / key pattern:
Load model / in-flight cap / duration / retry policy:
Scheduled / started / not started:
HTTP outcomes / transport failures:
Actual requests reaching service:
Latency by outcome group:

Expected capacity / remaining / granted / distinct participants:
Unauthorized or out-of-scope claims:
Logical events / issued effects / duplicate effects:
Unknown operations before and after reconciliation:
Pipeline convergence time:

Correctness: PASS / FAIL / INCONCLUSIVE
Performance: PASS / FAIL / NOT_EVALUATED
Recovery: PASS / FAIL / INCONCLUSIVE
Related traces and snapshots:
```

A run with intact quota where the generator missed target load may `PASS` correctness within the observed scope while remaining `NOT_EVALUATED` for performance. A run with unresolved operations cannot `PASS` end-to-end correctness.

### Step 6: Turn Failures into Regressions

Preserve invariants and counterexamples. Add coordinated integration tests for known races, uniqueness tests for different keys, and pipeline tests for event redelivery as needed. After fixing, re-run the relevant scenario under real load to verify.

## 15. Hands-On Exercise

Create a campaign with capacity 20 and 100 eligible participants in a test environment. Use a simulated issuance adapter that records effects by claim ID.

Execute:

1. Run one attempt per participant with an explicitly configured in-flight cap.
2. Verify at most 20 claims, no duplicate recipients, and `remaining + G == 20`.
3. Using a fresh fixture, have 10 participants each repeat the same key 5 times.
4. Using a fresh fixture, have 10 participants each use 5 different keys.
5. Add ineligible callers and cross-tenant callers; verify no invalid effects occur.
6. Distribute requests across two instances and verify actual routing.
7. Simulate lost responses after commit for several operations and reconcile using the proper key/identity.
8. Redeliver several issuance events; verify only one benefit per claim.
9. Increase load until admission limits or contention appear, then verify recovery using a fresh campaign with remaining slots.

For each run, record actual load, client outcomes, final snapshot, issued benefits, and undetermined operations. Do not mix fixtures into the same capacity count.

Extension: generate small capacities and participant/attempt counts from a seed. When a bug is found, shrink it to a final-slot contention scenario rather than just increasing request counts in subsequent runs.

## 16. Completion Checklist

- [ ] Claim, capacity, slot-occupying states, and entitlement are clearly defined.
- [ ] Counters are reconciled against durable claims, not merely checked to be non-negative.
- [ ] Expected capacity is independent of application values that could be erroneously modified.
- [ ] Participants are genuinely distinct in the multi-user load group.
- [ ] Same-key and different-key patterns are tested as separate scenarios.
- [ ] Keys are preserved across retries of the same operation per contract.
- [ ] Ineligible and cross-tenant callers are tested.
- [ ] Scheduled load, started load, and load reaching the service are distinguished.
- [ ] Generator enforces in-flight limits, deadlines, retry budgets, and records unstarted attempts.
- [ ] Latency is broken down by outcome and while-available vs. sold-out phases.
- [ ] `429`, `5xx`, and timeouts are not lumped into business rejections.
- [ ] Every undetermined operation is reconciled or reported as undetermined.
- [ ] Final snapshot is read after related tasks finish and at an appropriate consistency level.
- [ ] Logical outbox/events are distinguished from delivery counts and issuance effects.
- [ ] Multiple replicas and multiple buckets do not mask scope or local-lock bugs.
- [ ] Report separates correctness, performance, and recovery; bugs are captured as regressions.

Concurrent claim load has security value only when it connects input load to actually granted benefits. A system may slow down, shed excess load, or require status lookups per contract, but it must never create extra slots, grant to unauthorized subjects, or turn a retried request into a new benefit.
