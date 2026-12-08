# Schedule overlap — Controlling overlapping schedule runs

> Lesson in the **Schedulers** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on preserving business rules when multiple triggers, workers, or schedules act on the same target object: no authorization bypass, no skipped approvals, and no duplicate invoicing or double charging.

## 1. What is schedule overlap?

**Schedule overlap** occurs when execution runs have overlapping processing windows. For example, a schedule runs every minute, but one execution takes three minutes; the next run is triggered before the previous one has finished.

In business logic security, the more critical question is whether runs compete over the same obligation or resource. Two jobs running concurrently while processing two independent tenants may be completely valid. Two jobs created by two different schedules, however, might both attempt to collect payment for the same invoice.

Three forms should be distinguished:

| Overlap form | Example | Risk |
|---|---|---|
| The same schedule occurrence is executed multiple times | Two replicas both claim one occurrence | The same work is processed repeatedly |
| Two different occurrences run simultaneously | The 09:00 run is not finished when the 09:01 run starts | Contention on data or concurrent processing of one object |
| Different trigger sources share the same business intent | A recurring schedule, a retry, and a "run now" button all collect one invoice | Locking per individual schedule fails to cover all effect-producing paths |

A scheduler that runs only one callback at a time inside a single process is still insufficient to protect system-wide business logic. When there are multiple replicas, workers, schedules, or admin tools, the protective boundary must sit where business effects are decided and recorded.

## 2. Why is this a business logic security problem?

Suppose a system has a subscription billing schedule. Each run finds due invoices and submits payment commands.

Someone could create or edit a schedule with a very high frequency, invoke "run now" repeatedly, trigger retries while the previous attempt's outcome is unknown, or create two schedules targeting the same subscriber group. If every run assumes it is the sole run, they can produce:

- Two invoices for the same subscriber and same period.
- Two collection commands for a single payment obligation.
- Two decisions both observing sufficient limit and then both consuming it.
- Execution under a stale approval after the monetary amount or target object has changed.
- Results overwritten by a stale worker after execution ownership was handed off.

Even without direct user manipulation of schedules, duplicate messages, process restarts, slow networks, and manual support actions can produce the exact same scenarios.

Overlap protection must rely on invariants the system must uphold, rather than assuming triggers are "usually spaced far enough apart."

### Minimal threat model

When designing, consider that an actor can:

1. Request manual execution within their granted permissions.
2. Resend requests or cause multiple equivalent messages to be emitted.
3. Propose changing frequency, time zone, or backfill window if the system allows it.
4. Create multiple schedules with overlapping object selectors.
5. Exploit long processing times, timeouts, or worker lease expiry to induce contention.

An actor does not need system-wide administrative privileges to exploit overlap vulnerabilities. Legitimate permissions used in ways the system did not anticipate can be enough to break business rules.

## 3. Start with business invariants

For the subscription billing example, one can define:

- A subscriber has one primary billing obligation per period under the chosen policy. Adjustment invoices, if any, are a separate business flow with explicit rules.
- The same collection intent does not produce multiple effects merely because it was triggered from multiple sources.
- The sum of captured amounts and amounts reserved for unresolved attempts does not exceed the authorized limit.
- The actor or execution delegation is valid for the exact tenant and target object.
- Approved content still matches the content about to be executed.
- A worker whose ownership expired must not continue issuing new authorizations or overwriting coordination state.

An illustrative monetary invariant:

```text
confirmedCaptures + reservedCaptures <= authorizedChargeLimit
```

Here, `reservedCaptures` includes obligations allocated for authorized or submitted commands whose outcome is not yet determined. Limits and amounts come from authoritative business data.

Do not automatically subtract refunded amounts from `confirmedCaptures` to create permission to charge again. Whether a refund opens a new collection obligation must be specified separately.

### Three protection layers with distinct purposes

```text
Schedule control:
  Limits run counts and how overlapping occurrences are handled.

Resource coordination:
  Serializes or coordinates competing operations on the same object.

Business idempotency:
  Receiving the same intent again does not create unauthorized additional effects.
```

Schedule locks help reduce contention, but they do not guarantee an invoice is charged only the right number of times. Idempotency likewise does not replace limit checks for two distinct business intents sharing a single balance.

## 4. Choosing an overlap policy by business meaning

The policies below are design concepts. Actual names and behaviors must be defined explicitly in the specific system.

| Policy | How new triggers are handled | Suitable when | What must be controlled |
|---|---|---|---|
| Allow concurrent runs | Accept additional runs | Data is independent or operations have suitable concurrency controls | Permissions, resource scope, and idempotency remain mandatory |
| Skip while busy | Record that the new occurrence did not run | A subsequent scan can cover remaining work | Do not report a skipped occurrence as succeeded |
| Queue | Retain each occurrence to run sequentially | Each occurrence carries a distinct obligation | Backlog, time bounds, and approval validity |
| Coalesce pending runs | Merge multiple triggers into one processing run | Only the latest state update or a bounded scan is needed | Must not lose independent obligations per period |
| Request replacing active run | Signal the old run to stop, then switch to the new one | Old results can be superseded under an explicit contract | Cancellation is a protocol; do not assume the old process stopped instantly |

### 4.1. Skipping an occurrence does not mean skipping an obligation

A per-minute invoice-scanning schedule can skip a scan while the previous one is still running, provided the next scan still finds unprocessed invoices. This differs from permanently dropping a billing period that the system is obligated to process.

Record a status such as `SKIPPED_DUE_TO_OVERLAP`, along with a reference to the run currently holding ownership. Never record `SUCCEEDED` for an occurrence that performed no work.

### 4.2. Coalescing must not corrupt the work set

Ten "scan due invoices" signals can be coalesced into one scan. Ten different contract periods cannot implicitly be coalesced into a single charge if business rules prohibit it.

A coalesced run must define the covered data range, watermark, or set of periods. Advancing a watermark past committed work can permanently drop obligations.

### 4.3. Replacement is not rollback

If an old run already sent money or notifications, starting a new run does not erase those effects. Prevent further authorizations, track in-flight work, and reconcile outcomes before deciding how to proceed.

For work with irreversible effects, queuing or per-object coordination is typically easier to reason about than promising "the new run always replaces the old one."

## 5. Distinguishing trigger time from business period

An occurrence is a scheduled trigger instance. It has a planned time, while when the worker actually starts may be much later.

```text
scheduledFor:   Planned timestamp of the occurrence
startedAt:      Actual processing start time
businessPeriod: Business period the run is resolving
```

Do not use `startedAt` or "today's date" as the sole basis for determining the period. A run delayed past midnight may still need to process the previous period.

### 5.1. Time zones and daylight saving time

Local-time schedules can encounter non-existent or repeated timestamps in regions observing daylight saving time. Define resolution rules and store the resolved occurrence rather than letting each replica interpret it differently.

UTC timestamps identify an instant unambiguously, yet billing periods may still be based on the contract's time zone. Converting to UTC does not by itself resolve the meaning of a business period or make machine clocks perfectly synchronized.

### 5.2. Misfires and catch-up

After long scheduler downtime, many missed occurrences may accumulate. Catch-up policy must answer:

- Run each occurrence individually or only one consolidated pass?
- Which business periods genuinely still have an obligation?
- What are the limits on count, monetary value, and processing rate?
- Are permissions, approvals, and input data still valid?

Do not turn "missed 60 scans" into "permitted to charge the same invoice 60 times." Trigger sources only request checking work; authority to create effects must rely on business state.

Changing frequency or time zone must also never implicitly recreate an already-completed obligation. All schedule edits must preserve links to recorded periods and operations.

## 6. Choosing the right keys: occurrence, resource, and business intent

These keys answer different questions:

| Key type | Conceptual example | Question answered |
|---|---|---|
| Occurrence key | Tenant, schedule, revision, resolved scheduled timestamp | Is this the same trigger being redelivered? |
| Resource coordination key | Tenant, target object, or conflicting business domain | Which operations must not make concurrent decisions on this resource? |
| Business idempotency key | Tenant, subscriber, obligation type, business period | Is this the same intent already completed or in progress? |
| Attempt ID | One specific try of the operation | Which attempt was sent and what result did it receive? |

### 6.1. Do not put per-run variable factors into the business key

Example for a primary billing obligation:

```text
businessKey = (
    tenantId,
    subscriptionId,
    operationType = PRIMARY_BILLING,
    businessPeriod
)
```

Components are normalized and sourced from authoritative data. The business period must have a consistent definition, not merely a client-supplied date string.

Do not add `attemptId`, start time, worker name, trigger source, or schedule revision to this key just to avoid conflicts. If the same obligation is triggered by a new schedule or a "run now" button, it must still link to the original operation.

Schedule revision is useful for control history. It does not by itself create authority to invoice or charge again.

### 6.2. Schedule-scoped locks can be too narrow

```text
Schedule A -> charge invoice I-81
Schedule B -> charge invoice I-81
Manual run -> charge invoice I-81
```

Three sources can hold three different schedule locks and still act on `I-81` concurrently. The charge authorization point must coordinate by invoice or the appropriate balance domain.

Conversely, a system-wide lock across all tenants may be too broad: reducing availability and enabling a slow job to cause contention everywhere. Choose the smallest scope that still covers all operations capable of violating the same invariant.

If the invariant sits on an account's shared balance, locking individual invoices may be insufficient. Two different invoices still compete on the same limit; in that case, coordinate at the account level or use corresponding atomic balance updates.

### 6.3. Resource selectors must not be arbitrarily chosen by requests

If a client can pick `lockKey`, they can swap keys to run in parallel against the same target object. Keys must be derived server-side from the tenant, resource, and operation type that passed authorization.

When a run needs multiple locks, define a consistent lock acquisition order to reduce deadlocks. If locks must be narrowed or partitioned for throughput, verify that relevant invariants remain protected.

## 7. Leases and fencing: preventing stale workers from retaining authority

### 7.1. A lease does not prove the old process is dead

A worker acquires a lease for a finite duration. If processing slows down, pauses temporarily, or loses connectivity, the lease can expire while the worker is still alive.

```text
T0: Worker A acquires lease.
T1: A stalls temporarily or loses connectivity.
T2: Lease expires; worker B is authorized to take over.
T3: A resumes and continues from stale data.
```

Simply increasing TTL beyond normal run duration does not guarantee correctness: execution can exceed estimates, heartbeats can fail, and processes can pause unusually long.

### 7.2. Fencing tokens identify the execution authority generation

A design can issue a monotonically increasing generation number on each handoff:

```text
A: owner = worker-A, epoch = 104
B: owner = worker-B, epoch = 105
```

Protected mutations must verify the current generation. Worker A must not issue new authorizations or overwrite state with epoch 104 after ownership moved to 105.

Checking the epoch and writing the business change must be coordinated atomically at the data store or execution boundary. Reading the epoch and then writing in a separate unconditional step still leaves a race window.

A conceptual protocol:

```text
Acquire:
  Atomically verify the coordination record is available or expired.
  Increment its persistent epoch.
  Record owner and expiry using the authority's time semantics.

Renew:
  Update only if owner and epoch still match.
  Do not revive a superseded ownership generation.

Release:
  Release only if owner and epoch still match.
  Do not let a delayed release remove a successor's ownership.
```

The coordination store must provide conditional operations and consistency matching the promised guarantees. Do not assume a stale read replica or a non-atomic write suffices to decide ownership.

Do not delete and recreate the generation counter starting from its initial value while stale tokens may still exist. Maintain monotonicity within the domain used by the protective boundary.

### 7.3. Leases do not replace external idempotency

A payment provider may not understand internal fencing tokens. A stale worker can still send an HTTP request if the outbound path or provider does not enforce corresponding conditions.

Therefore, maintain a stable business operation ID, use provider-side deduplication mechanisms if supported, and reconcile unknown outcomes. Never describe database fencing as a guarantee that no stale request can ever hit the network.

Similarly, a successful result from an old attempt must not be discarded merely because the worker lost its lease. Verified result-ingestion flows must record business truth; that is distinct from letting the old worker continue coordinating or creating new effects.

## 8. The business transaction remains the decisive safeguard

The examples below use pseudocode rather than prescribing specific SQL syntax or locking libraries.

### 8.1. Recording or retrieving the period obligation

```text
resolveBillingOperation(trigger):
  BEGIN
  load authoritative schedule / manual command and execution authority
  determine tenant, subscription and canonical business period
  verify scope and approved business inputs

  create or load operation with unique business key:
      (tenant, subscription, PRIMARY_BILLING, businessPeriod)

  if an operation already exists:
      verify the new request is compatible with its recorded intent
      return its current identity and state

  persist operation and input version
  persist audit / outbox if further work is needed
  COMMIT
```

A unique constraint in the authoritative store prevents two runs from creating two primary obligation records concurrently. Handle conflicts by loading the existing operation and checking its content, rather than inventing another key to "let it keep running."

Two triggers sharing the same key with different amounts or currencies represent an intent conflict requiring inspection, not an identical retry. Price, discount, currency, and contract version must come from authoritative data per that period's policy.

An invoice adjustment decision must go through the designed adjustment workflow. Do not mutate an old operation's content after effects occurred and treat prior attempts as belonging to the new content.

### 8.2. Authorizing an effect per object

```text
authorizeCapture(operationId, executionToken):
  BEGIN
  lock and verify the relevant coordination / ownership record
  verify executionToken is current where this token is required
  lock the business operation and relevant balance records

  verify tenant and execution authority
  verify business state and required approvals
  verify the recorded input version is still permitted

  if operation already succeeded:
      return stored result without creating another capture

  if operation is in flight or outcome is unknown:
      return tracking / reconciliation work, not a new capture

  verify confirmed + reserved amount stays within authorized limit
  reserve the permitted amount atomically
  record the authorized attempt with a stable business operation identity
  create a uniquely identified dispatch / outbox record
  COMMIT
```

Every path producing the same effect must use equivalent controls: recurring schedules, retries, admin APIs, and manual commands. One direct update path can break every guarantee even if the scheduler itself is locked properly.

If fencing is used, the generation check and mutation commit must sit within an appropriate coordination mechanism. The pseudocode does not guarantee that automatically if implemented across two independent systems lacking a linked protocol.

Locking order must be consistent across calling paths. If a transaction retries due to conflict, re-evaluate current state, permissions, and the old identity rather than regenerating a fresh intent.

### 8.3. Outbox does not make an external API part of a DB transaction

An outbox records outbound work in the same transaction as business changes. The dispatcher can still send and fail before saving the response, or receive a timeout while the provider actually processed it.

Resends for the same intent must keep appropriate deduplication identifiers. If a payment route was already chosen for an unresolved attempt, do not switch to a different provider merely because of a timeout: the new provider may not know the old provider's key, resulting in double charges.

When the outcome is unknown, query or reconcile per the provider's contract. If they do not support sufficiently reliable mechanisms, preserve an unknown state and appropriate handling workflows; never promise exactly-once external effects from an internal unique constraint alone.

## 9. Execution permissions, approvals, and schedule edits

A schedule created yesterday may run after the creator's role, contract state, or approval content has changed. Define whether the schedule executes under the actor's current permissions or a separate bounded, time-limited business delegation.

In either case, a broadly privileged service must not implicitly use its own privileges to legitimize arbitrary targets named in a payload.

Before creating an effect, verify:

- The tenant and target object set belong to the permitted execution scope.
- The schedule or manual command is still valid under contract.
- Amounts, recipients, currency, and limits come from authoritative data.
- Approval binds to the exact content version.
- Schedule edits were permitted to increase frequency, expand tenant scope, or create additional obligations.

### Races between schedule edits and active runs

If someone disables a schedule, changes its time zone, or edits its selector while a worker is active, define whether the change affects future occurrences or also already-authorized work.

Do not use a new revision to erase the history of old revisions. Decisions must record the version used, authorization timestamp, and affected objects.

Disabling a schedule does not automatically cancel already-sent commands. To stop remaining work, use a controlled cancellation protocol; if an effect already occurred, handle it through corresponding reconciliation or compensation workflows.

## 10. Recovery, backlogs, and progress without duplicating obligations

### 10.1. Recovering after a worker stops

Recovery should classify operations:

| Business state | Recovery behavior |
|---|---|
| Not yet authorized | Can re-evaluate permissions, state, and limits to proceed |
| Authorized, not proven whether sent | Check attempts and possible effects; do not blindly create a new one |
| Sent, outcome unknown | Reconcile using original identifier |
| Confirmed success | Return or use recorded result; do not resend |
| Confirmed failure, no effect can appear | Retry per policy, keeping linkage to original intent |

Lease expiry or process termination must not reset all `IN_FLIGHT` items back to `NEW`. That approach can create multiple charges while an earlier attempt is still being processed by the provider.

### 10.2. Watermarks and checkpoints

For interval-scanning schedules, checkpoints must reflect data that has been durably processed or durably recorded enough to resume safely.

If "processed up to 10:00" is marked before the corresponding work commits, a crash can lose data. If the checkpoint is not updated after an effect occurs, the next scan may encounter the object again; idempotency and business state must make that safe.

Do not use a single watermark to infer all tenants or partitions finished if their progress is independent. Model progress according to how work is partitioned.

### 10.3. Backlogs must be bounded by obligations

After downtime, queuing every missed tick can create a massive surge of work. Rate-limit processing while identifying which periods genuinely still hold obligations.

Do not boost throughput by skipping balance checks, approvals, or idempotency. If batching or parallelizing, partition by independent resources; objects sharing a limit still require shared control.

## 11. Running scenario: overlapping billing schedules

### 11.1. Context

Tenant `shop-a` has subscriber `S-7`, business period `2026-11`, and a valid collection obligation of 900,000 VND. The system has a per-minute scanning schedule, though one run can take three minutes. There is also a backup schedule and a manual run button.

The primary schedule's policy is to skip a new occurrence while the previous one still holds ownership. That reduces load; business controls must still cover the other two sources.

### 11.2. Correct sequence of events

1. Occurrence `O-1` starts on worker A. A acquires epoch 104 for the corresponding coordination domain and finds or creates the primary obligation with key `(shop-a, S-7, PRIMARY_BILLING, 2026-11)`.
2. The system records invoice `I-81` and collection operation `C-81`, reserves 900,000 VND, and sends the first attempt. The provider has not yet returned a clear outcome.
3. Occurrence `O-2` arrives while the previous run is still executing. Under schedule policy, it is recorded as skipped due to overlap, not reported as successful payment collection.
4. A backup schedule and a manual command also select `I-81`. They may pass through different schedule locks, but the business boundary recognizes `C-81` has an unresolved attempt. No additional charge is created and no additional 900,000 VND is reserved.
5. Worker A loses connectivity and its lease expires. Worker B takes over with epoch 105. Changing workers does not create a new collection obligation.
6. B queries or reconciles `C-81` using the original identifier. It does not treat A's timeout as proof of definite failure.
7. A recovers and attempts to authorize new work using epoch 104. The authoritative boundary rejects the stale authority.
8. A valid result confirms the provider successfully captured `C-81`. Ingestion records the effect and consistently moves 900,000 VND from reserved to confirmed.
9. Duplicate responses or callbacks simply attach to that result without creating a second charge. Subsequent triggers see the period obligation is already resolved.

### 11.3. What creates the guarantees

| Control | Role in the scenario |
|---|---|
| Schedule overlap policy | Avoids accumulating redundant scans |
| Unique business key | Prevents creating two primary obligations for the same subscriber and period |
| Coordination by invoice and limit | Prevents authorizing two competing operations on the same receivable |
| Fencing token | Blocks A's stale coordination authority |
| Effect idempotency | Links retries to the same collection operation |
| Reconciling unknown outcomes | Avoids creating a new charge when the previous one may have succeeded |
| Audit and version history | Explains why each run was processed, skipped, or handed off |

No single lock replaces this entire set of controls.

### 11.4. Abuse variants

If a user edits the schedule and the system puts the new schedule revision into the charge key, the old obligation can be mistaken for a new one. If retries create new operation IDs or switch providers while the prior outcome is unknown, both providers might capture funds.

If locks exist only per schedule ID, a user creating a second schedule or clicking manual run can bypass controls. If idempotency exists only per invoice while the system allows creating two primary invoices for the same period, each invoice can be charged once and the total is still duplicated.

These variants show why proper identity must be maintained at both the obligation layer and the effect layer.

## 12. Audit trails, occurrence outcomes, and operational metrics

### 12.1. Distinguishing coordination outcomes from business outcomes

An occurrence may have outcomes such as:

```text
EXECUTED
SKIPPED_DUE_TO_OVERLAP
COALESCED_INTO_OTHER_RUN
WAITING
FAILED_TO_ACQUIRE_OWNERSHIP
```

These are illustrative labels for coordination. `EXECUTED` only indicates the processing flow ran; it does not implicitly mean every invoice was captured successfully.

The system must link occurrences to business operations that have their own states, such as pending authorization, in flight, succeeded, confirmed failed, or outcome unknown.

A valid scan might find no new obligations. A skipped occurrence also does not prove data was lost if another run covered that portion. Reporting must express coverage relationships rather than inferring from a single generic label.

### 12.2. What should audit logs link?

- Tenant, schedule ID, revision, and controlling actor or delegation.
- Occurrence ID, scheduled time, execution time, and business period.
- Overlap policy and decision applied to the trigger.
- Coordination domain, owner, epoch, and related handoffs.
- Business object, business key, operation ID, and content version.
- Attempts, deduplication identifiers, provider codes, and reconciliation outcomes.
- Checkpoints, watermarks, or processed object sets if applicable.

Do not record payment secrets or access tokens in audit logs. Schedule-edit permission should not imply permission to delete evidence of runs that produced effects.

Write critical changes together with durable audit or outbox records inside appropriate transactions. If exporting evidence to another system, deduplicate and reconcile so you know which events have not yet been delivered.

### 12.3. Measuring risk-reflecting metrics

Useful metrics include:

- Execution duration and active run count per business domain.
- Count of skipped, queued, or coalesced occurrences, plus backlog age.
- Count of business key conflicts and how they were resolved.
- Count of updates rejected due to stale fencing tokens.
- Count or monetary value of obligations in unknown-outcome states, split by currency.
- Count of over-limit effects or actual duplicate effects confirmed by reconciliation.
- Count of checkpoints advancing past durably persisted work.

Many blocked conflicts can indicate controls are working while also signaling suboptimal schedule frequency or partitioning. Do not remove constraints merely to make conflict counters drop.

## 13. Overlap and attack-scenario testing matrix

The scenarios below are test recommendations for systems applying this design, not a report of tests executed in this document.

| Scenario | What to verify |
|---|---|
| Same occurrence claimed by two replicas | Consistent coordination decision; no duplicate effect |
| Run takes longer than schedule interval | Chosen allow, skip, queue, or coalesce policy executes accurately |
| Two schedules pick the same subscriber and period | Both link to the existing primary obligation |
| Manual command races with recurring schedule | No path bypasses permissions, limits, or idempotency |
| Retry with same intent but altered operation ID or content | Detects prior obligation relation or content conflict; no blind new effect |
| Two different obligations share one balance | Total limit is upheld even though each obligation has its own key |
| Worker A loses lease, B takes over, A resumes | A cannot issue new authorizations or overwrite coordination with stale token |
| Delayed release from A arrives after B takes over | Does not remove B's ownership |
| Provider succeeds while worker sees timeout | Preserves obligation and reconciles; does not blindly recharge |
| Retry attempts switching provider | Does not create a charge elsewhere while old effect remains unknown |
| Result event for old attempt arrives late | Records truth via verified, deduplicated ingestion; does not restore stale worker authority |
| Edit schedule revision or create new schedule | Does not recreate an already-existing period obligation |
| Backfill many missed occurrences | Processes the right set of periods; does not multiply charges by tick count |
| Run delayed past midnight or period boundary | Business period is not arbitrarily re-derived from start time |
| Repeated or non-existent local time | Applies chosen rules and consistent occurrence identity |
| Disable schedule while worker is running | Follows contract for already-authorized work and remaining work |
| Process crashes between effect and checkpoint update | Next scan encounters object again without causing unauthorized extra effects |
| Client picks different tenant, filter, or coordination key | Server checks permissions and derives keys from authoritative data |
| Permissions or approval content change while queued | Authorization point enforces the proper permission contract and content version |

### Tests must control concurrency ordering

Simply running two requests sequentially does not prove race behavior. Create synchronization checkpoints, for example:

```text
1. Let A read or prepare to process the same obligation.
2. Hold A before the consequential authorization point.
3. Let B or a manual command process and commit.
4. Let A proceed.
5. Inspect the obligation record, reserved amount, attempts, and external effects.
```

For leases, hold A long enough for ownership to hand off and then let A resume. For providers, use an emulator or appropriate sandbox to simulate timeouts, duplicate responses, and late callbacks.

Assertions must verify business invariants and effects, not merely active thread counts or a lock function returning true.

## 14. Designs that commonly lose guarantees

| Design | Why it is insufficient | Remediation |
|---|---|---|
| In-memory lock inside one process | Other replicas and manual commands still run | Move coordination and business checks to a shared boundary |
| Locking only by schedule ID | Another schedule can act on the same object | Protect additionally by resource and business intent |
| Setting a huge TTL | Long pauses and incorrect handoffs still happen | Add fencing, current-permission checks, and recovery |
| Deleting lease without checking owner/epoch | Stale worker can release the new worker's ownership | Conditional release |
| Reading balance then writing separately | Two runs both consume the same slice of limit | Atomic check and reservation per conflict domain |
| Generating a new operation ID on every retry | Provider may treat it as a new intent | Keep business identity stable |
| Putting schedule revision in the billing key | Editing the schedule can double-charge the same period | Separate control version from obligation identity |
| Treating timeout as definite failure | The previous attempt may have succeeded | Keep unknown state and reconcile |
| Marking all skipped occurrences as succeeded | Masks uncovered obligations | Record accurate coordination outcomes and link work coverage |
| Advancing watermark before persisting work durably | Crashes can lose obligations | Checkpoint by commit evidence with safe resume mechanisms |
| Skipping controls during catch-up or manual support | Creates a bypass around normal business logic | Apply the same invariants, permissions, and idempotency |

Protection layers should be chosen based on actual impact. Not every job needs a distributed lock; independent operations or conditional DB updates may suffice. However, any decision to omit a lock must rely on another mechanism protecting the invariant, never on assuming overlap is rare.

## 15. Self-assessment questions

1. Which target objects can two schedules, retries, and manual commands select concurrently? Where is the shared boundary preventing unauthorized effects?
2. Is the lock protecting the schedule, occurrence, invoice, or balance? Does it match the domain containing the invariant?
3. Does the business key stay constant across schedule changes, worker handoffs, and retries of the same obligation?
4. What can a stale worker still do after its lease expires? Which boundaries actually verify the fencing token?
5. Could a timeout or provider switch cause the same obligation to be executed twice?
6. How do delayed runs, catch-up, and time zone changes determine the business period?
7. Does reporting distinguish skipped occurrences, covered work, and truly succeeded effects?

Schedule overlap control achieves its goal when multiple triggers still converge on the exact obligation, proper permissions, and consistent state. The crucial proof is that invariants hold at the effect-creation point, even when schedules, workers, and networks act out of expected order.
