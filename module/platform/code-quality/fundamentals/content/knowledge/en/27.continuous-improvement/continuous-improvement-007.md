# Checking Side Effects and Induced Maintenance Costs

A change can turn existing tests green while silently adding a network call, holding database transactions open longer, triggering retries, adding configuration to manage, or forcing another team to update consumers. These consequences sometimes never show up in the main diff, yet determine whether the system remains operable and easy to change after merge.

**A side effect** is any effect of an operation beyond computing and returning a value—such as writing to a database, sending messages, mutating caches, logging, writing files, or calling external services. Side effects are normal in software. What needs checking is whether they match contracts, happen in the right order, stay controllable on failure, and incur proportionate maintenance costs.

This lesson belongs to the **Continuous Improvement** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module goal—understanding properties that make code **reliable, understandable, and easy to change**—this lesson shows how to map a change's impact, catch unintended consequences, evaluate newly induced maintenance costs, verify before and after deploy, and feed findings back into better engineering practices.

## 1. What Are Side Effects and Why Check Them?

A pure computation accepts inputs and returns a result without altering external state. For example:

~~~java
static long discountVnd(long subtotalVnd) {
    return subtotalVnd >= 500_000L ? subtotalVnd / 10L : 0L;
}
~~~

Given identical inputs, this method returns identical outputs without writing data, touching the network, or mutating shared state.

An operation with side effects may:
- Insert or update persisted records.
- Send email, SMS, or push notifications.
- Publish events to a message broker.
- Write logs or audit records.
- Mutate caches, files, or process state.
- Call payment, shipping, or auth APIs.
- Acquire locks, open connections, or consume resources.
- Alter permissions, configuration, or shared object state.

Side effects are not inherently bad. Applications must save orders and send notices to do business. Trouble starts when a change introduces **unplanned, misordered, hard-to-recover, hard-to-test, or unowned side effects**.

### 1.1. Distinguish Direct Results from Propagating Consequences

A change typically spans multiple layers of effect:

| Layer | Question | Example |
| --- | --- | --- |
| **Direct result** | What does the method or API return? | Returns order ID |
| **Persistent state** | What data is written? | An order record commits |
| **External side effects** | What do other systems receive? | Order event published |
| **Timing and ordering** | What happens before/after what? | Email sent after order commits |
| **Resources** | What extra resources are consumed? | One HTTP call and one connection |
| **Operations** | What needs monitoring and handling? | Retries, dead-letter queues, alerts |
| **Maintenance** | Who must update when contracts shift? | Notification team updates consumers |

A test checking only the return value can miss duplicate emails or events published before a transaction commits. Inspect **observable end-to-end flow behavior**, not just one method's return value.

## 2. Side-Effect Categories to Review

### 2.1. State and Data Mutations

- Database inserts, updates, deletes.
- Cache or session updates.
- File, object-storage, or temp-data writes.
- Workflow state transitions.
- Audit or history records created.

Key question: if the operation runs twice, runs halfway, or times out after succeeding, what is the final state?

### 2.2. External System Interactions

- HTTP/gRPC calls.
- Sending email, SMS, push notifications.
- Publishing messages/events.
- Calling payment gateways or partners.
- Querying identity or config services.

Check timeouts, retries, rate limits, authentication, outbound payload, versioning contracts, and unavailability handling.

### 2.3. Timing and Ordering

A change can keep the exact same operations while shifting when they happen:
- Publishing events before vs. after commit.
- Logging before vs. after validation.
- Invalidating cache before vs. after data updates.
- Opening transactions before vs. after network calls.
- Running synchronously vs. moving to background workers.

Ordering can be part of the contract. Sending confirmation email before saving the order may announce a nonexistent transaction; sending after commit without recovery leaves an order created without confirmation.

### 2.4. Resources and Load

- Database query counts.
- External API call counts.
- Threads, connections, locks, and file handles.
- Cache memory, queue depth, and message backlogs.
- CPU, serialization time, and payload size.
- Transaction or lock hold duration.

A small code edit can multiply calls by item count, tenant count, or request volume. Consider input scale and load growth over time.

### 2.5. Observability and Sensitive Data

Adding logs or tracing also changes operational behavior:
- Do logs expose tokens, emails, addresses, or payment details?
- Does log volume jump sharply?
- Does correlation ID propagate across async boundaries?
- Do metric labels create high cardinality?
- Do audit records meet traceability and retention requirements?

"Add logs for easier debugging" still needs access-control, storage-cost, and data-policy review.

## 3. Intended vs. Unintended Side Effects

Not every new consequence is a bug. A feature may require sending an email or emitting an event. Distinguish **intended, designed side effects** from **off-contract consequences**.

| Side effect | Intended when | Signals needing investigation |
| --- | --- | --- |
| Extra audit records | Clear audit requirement, schema, and retention | Missing, duplicated, or containing sensitive data |
| Confirmation emails | Email is part of business flow | Sent pre-commit, sent twice, or non-retryable |
| Added cache | Clear load-reduction goal and freshness policy | Stale reads, wrong-tenant keys, unbounded memory |
| Published events | Consumers need to react to changes | Wrong version, wrong order, or emitted on rollback |
| Added logs | Concrete operational question to answer | Leaked secrets, log flooding, untraceable requests |
| Moved work async | Clear requirement to decouple request latency | Dropped errors, lost context, unmonitored backlog |

A useful review note clarifies:
- What changed.
- Which contract permits or requires it.
- Which consequences are intentional.
- Which consequences remain unverified.
- What evidence confirms proper behavior.

## 4. Mapping Impact Before Making Changes

Before evaluating side effects, map which components a change touches.

A simple impact map:

~~~mermaid
flowchart TD
    A[API request] --> B[Checkout service]
    B --> C[Validate order]
    C --> D[Database transaction]
    D --> E[Order record]
    D --> F[Outbox event]
    F --> G[Background publisher]
    G --> H[Message broker]
    H --> I[Notification consumer]
    H --> J[Analytics consumer]
~~~

This diagram illustrates an outbox architecture. When analyzing real systems, map only verified flows and components; never infer an outbox or consumer solely from class names.

### 4.1. Trace Data from Input to Side Effects

For every key value, ask:
1. Who creates the value?
2. Is it validated and normalized?
3. Does it contain sensitive data?
4. Which modules does it traverse?
5. Where is it persisted or transmitted?
6. Is it transformed or serialized?
7. Who consumes it and under what contract?

For instance, tenant ID from authentication context means something very different from tenant ID passed in a request body. Switching data sources without authorization checks can cause side effects reading or writing the wrong tenant's data.

### 4.2. Identify Dependency Direction and Owners

Record:
- Caller component.
- Callee component.
- Data contract.
- Owners of each module or service.
- Transaction boundaries.
- Retry and timeout points.
- Where errors are observed.

If consumer owners are unknown, an event change may merge without compatibility verification. That coordination overhead is an induced cost to include in planning.

### 4.3. Separate Synchronous and Asynchronous Paths

**Synchronous:** the caller waits for the result. Failures propagate back to the caller and raise latency.

**Asynchronous:** the caller typically does not wait for consumers to finish. Errors surface later, queues can back up, and dedicated observability is required.

Moving work from sync to async is more than an API swap. It changes:
- When callers learn success or failure.
- How context and identity propagate.
- Retry and deduplication strategies.
- Testing and debugging workflows.
- Operational ownership of queues and workers.

## 5. End-to-End Example: Adding Order Confirmation Email

Suppose the system currently creates and saves orders in the database. A new requirement asks to send a confirmation email after order placement.

### 5.1. Initial Flow

~~~java
record Order(String id, String customerEmail, long amountVnd) {}

interface OrderRepository {
    Order save(Order order);
}

final class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    Order place(Order order) {
        return orders.save(order);
    }
}
~~~

Current behavior: persists the order and returns it per repository contract. This snippet omits full real-world validation and transaction setup.

### 5.2. A Simple Change Creating New Consequences

~~~java
interface ConfirmationSender {
    void send(Order order);
}

final class OrderService {
    private final OrderRepository orders;
    private final ConfirmationSender confirmations;

    OrderService(
            OrderRepository orders,
            ConfirmationSender confirmations) {
        this.orders = orders;
        this.confirmations = confirmations;
    }

    Order place(Order order) {
        Order saved = orders.save(order);
        confirmations.send(saved);
        return saved;
    }
}
~~~

The diff adds only one dependency and one call. Yet impact shifted substantially:

- Every order now triggers a network or email-service call.
- API latency depends on the email provider if sent synchronously.
- Email sending can fail after the order is already persisted.
- Callers may receive errors even though the order exists.
- Retrying the request can create duplicate orders or duplicate emails.
- Tests must verify interactions with the sender.
- Local/CI environments need fakes or sender config.
- Operations must monitor failures, quotas, timeouts, and backlogs if moved async.

A seemingly small diff created significant maintenance costs. That does not mean skip emails; it means **agree on success and recovery contracts** before shipping.

## 6. Analyzing Failure Modes of Side Effects

For saving an order then sending email synchronously, examine:

| Scenario | Possible resulting state | Decision needed |
| --- | --- | --- |
| Order save fails | No order; sender never called | What error does caller receive? |
| Save succeeds, email succeeds | Order saved and email sent | Expected happy path? |
| Save succeeds, email fails | Order exists yet caller may get an error | Retry email separately or retry whole request? |
| Email succeeds, response lost | Order and email exist; caller sees failure | Will retry duplicate order or email? |
| Sender times out after accepting | Send outcome indeterminate | Is there an idempotency key or status lookup? |
| Email sent before DB commit | Email could announce an order that rolls back | How is ordering guaranteed? |

This is why **partial success** must be tested. Spanning multiple systems does not automatically give you an atomic transaction.

### 6.1. Do Not Hold Transactions Open Across Network Calls Unnecessarily

If a database transaction opens and then calls an email provider, the transaction holds connections and locks throughout network wait. When the provider slows down, DB resources stay tied up longer, raising contention and blocking other requests.

Some cases require tight coordination between data and side effects, yet standard HTTP calls cannot participate in database ACID transactions. Design explicit boundaries instead of assuming everything rolls back together.

## 7. Choosing an Appropriate Strategy for Side Effects

No single pattern fits all systems. Choose based on response-time needs, reliability, tolerance for delayed delivery, and operational cost.

| Strategy | When suitable | Cost / risk |
| --- | --- | --- |
| **Send synchronously** | Send outcome is part of response under clear contract | Latency, external errors leak to caller, tricky retries |
| **Send after commit** | Must avoid announcing uncommitted data | Events can be lost if process crashes between commit and publish |
| **Transactional outbox** | Need durable data and event writes in one DB transaction | Extra table, publisher, retries, cleanup, monitoring |
| **Message queue** | Need load decoupling and async processing | Queues, consumers, duplicates, ordering, ops overhead |
| **Scheduled background job** | Batch or periodic processing acceptable | Delay, scheduling, idempotency, job observability |
| **Best effort** | Side effect may be lost without breaking business rules | Must state what can drop and avoid false promises |

### 7.1. What Does Transactional Outbox Solve?

If the order and an outbox row are written inside the **same database transaction**, committing saves both and rolling back discards both. A separate worker reads the outbox and dispatches events/emails afterward.

~~~mermaid
flowchart TD
    A[Place order] --> B[Begin DB transaction]
    B --> C[Save order]
    C --> D[Insert outbox event]
    D --> E{Commit?}
    E -- No --> F[Rollback both]
    E -- Yes --> G[Publisher reads pending event]
    G --> H[Send to broker/provider]
    H --> I[Mark event delivered]
~~~

Outbox closes the gap between "order committed" and "process crashed before publishing." Yet it **does not guarantee exactly-once delivery** to external systems. A publisher can send successfully and crash before marking delivered, triggering a resend next run. Consumers or providers still need appropriate idempotency.

### 7.2. Java Example Writing Outbox in the Same Transaction

~~~java
record OrderPlaced(String eventId, String orderId) {}

interface OutboxRepository {
    void append(OrderPlaced event);
}

final class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    OrderService(OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    // Assumes both repositories participate in the same DB transaction.
    Order place(Order order) {
        Order saved = orders.save(order);
        outbox.append(new OrderPlaced(
                "order-placed:" + saved.id(), saved.id()));
        return saved;
    }
}
~~~

The comment is critical: if the repositories do not share one transaction or hit different databases, atomicity fails. In real apps, transaction annotations, managers, and connection binding depend on the framework.

### 7.3. Testing at the Right Boundary

Unit tests can verify the service requests saving the order and appending an outbox event with the expected ID. Yet verifying **same-transaction semantics** requires integration tests against a real database and transaction manager or equivalent environment.

Useful checks:
- On commit, both order and outbox row exist.
- On rollback, neither exists.
- Publisher sends pending events and marks delivered only after valid confirmation.
- If delivery succeeds yet worker crashes before marking, resending does not duplicate business impact at the consumer.
- Stuck/failing outbox rows are observed and handled.

## 8. Verifying Idempotency and Retries

**Idempotent** means an operation can run repeatedly with the same key/intent without creating unintended extra business effects.

Retries require checking:
- Is the failure genuinely transient?
- Could the first attempt have succeeded despite caller timeout?
- Is there a stable idempotency key?
- Do retries have deadlines, backoff, and attempt limits?
- Are non-retryable failures separated from transient ones?
- Who monitors persistently failing messages/jobs?

For example, generating a fresh random event ID on every retry prevents consumers from recognizing duplicates. Using a stable key derived from order ID and event type lets consumers deduplicate within contract rules.

**Never blindly retry** operations that charge cards, create orders, or send notices without understanding prior state.

## 9. What Do Induced Maintenance Costs Include?

A change can keep features working today while adding cost to every future edit.

| Cost category | Manifestation |
| --- | --- |
| **Cognitive cost** | Maintainers must track more states and code paths |
| **Coupling cost** | Changing one module requires editing or coordinating many consumers |
| **Testing cost** | Tests need more mocks, containers, fixtures, or environments |
| **Operational cost** | Needs dashboards, alerts, retries, queues, and runbooks |
| **Resource cost** | Extra DB connections, network calls, storage, CPU, or memory |
| **Compatibility cost** | Must support multiple API/event/schema versions |
| **Data lifecycle cost** | Needs retention, cleanup, migrations, and legacy-data handling |
| **Security/privacy cost** | More places storing, transmitting, or logging sensitive data |
| **Ownership cost** | Needs new owners or cross-team coordination |
| **Change coordination cost** | PRs wait on consumers, release windows, or approvals |

Costs need not surface in the current sprint. A new event may commit consumers for years; a new cache may need invalidation across every write path; a new dependency brings CVE monitoring and upgrades.

### 9.1. Direct vs. Hidden Costs

**Direct:** adding a service, table, job, config, or test suite.

**Hidden:** newcomers must learn another lifecycle; failures occur asynchronously later; two data stores need reconciliation; extra permissions are needed; older clients need backward compatibility.

An impact review listing only modified files misses most hidden costs.

### 9.2. Long-Term Operational Costs

Adding a queue obligates the team to answer:
- Who watches queue depth?
- What backlog level triggers alerts?
- How are poison messages handled?
- Is there a dead-letter queue?
- Is replaying messages safe?
- Who is accountable if consumers stall?
- Are storage limits and cleanup configured?

Without owners and runbooks, "make it async to be faster" merely shifts complexity from the request path into operations.

## 10. Reviewing Changes with an Impact Matrix

Before merge, build a table:

| Aspect | Before change | After change | Evidence needed |
| --- | --- | --- | --- |
| Business outcome | Creates order only | Creates order and requests confirmation | Unit/contract tests |
| Database | Writes order | Writes order and outbox (if chosen) | Integration/transaction test |
| External calls | No email | Publisher/worker sends email | Contract test, failure test |
| Latency | No email wait | Request skips worker wait if async | Benchmark/tracing |
| Retries | Request retry per old contract | Publisher retries with idempotency | Duplicate/failure test |
| Monitoring | Checkout metrics | Add backlog and delivery failures | Dashboard/alert |
| Privacy | Email in order record | Email may enter events/logs | Data classification and log review |
| Ownership | Checkout team | May need notification/platform owner | Owner sign-off |

This matrix is not mandatory paperwork for trivial edits. Use it when changes add side effects, dependencies, or significant operational overhead.

### 10.1. Classifying Impact Levels

Mark items as:
- **Unchanged:** evidence confirms behavior and structure remain intact.
- **Intended:** change matches requirements with tests and owners.
- **Needs verification:** consumers, ordering, or contracts remain unclear.
- **Out of scope:** uncovered follow-up requiring a separate issue or decision.

Do not mark "unchanged" just because a file is absent from the diff. An interface change can break consumers untouched in the PR.

## 11. Checking Costs Before and After Changes

Establish a baseline before claiming a change lowered costs.

Examples:
- Policy unit-test runtime before/after.
- HTTP or DB calls per request.
- p50/p95/p99 latency on representative workloads.
- Concurrent connections and connection hold times.
- Queue depth, retry count, and oldest message age.
- Duplicate send or duplicate processing rate.
- Review turnaround and count of touched modules.
- Related alerts or incidents over the watch window.

### 11.1. Measure Under Matching Conditions

Before/after checks require:
- Matching workloads or equivalent datasets.
- Identical environment configurations.
- Consistent metric collection rules.
- Explicit code and dependency versions.
- Isolation from concurrent changes.
- Explicit limits if samples are small or noisy.

Never compare pre-change local machine tests against post-change CI runners and blame or credit code for the delta.

### 11.2. Do Not Optimize One Metric by Shifting Cost Elsewhere

For instance, moving email sending async lowers API latency while growing queues and delaying email arrival for users. Evaluate together:
- Request latency.
- Delivery latency.
- Failure rate.
- Backlog and retries.
- Operational cost.

One green metric does not mean the whole system improved.

## 12. Testing Side Effects at Appropriate Levels

| Test type | What to verify |
| --- | --- |
| **Unit test** | Logic deciding which side effects occur with what data |
| **Interaction test** | Dependency called right number of times with right arguments when interaction is the contract |
| **Integration test** | Transactions, persistence, adapters, and serialization work properly |
| **Contract test** | Provider and consumer share schema/semantics |
| **Failure-path test** | Timeouts, exceptions, rollbacks, and retries leave valid state |
| **Concurrency test** | Concurrent requests/messages avoid duplicates or lost updates |
| **Performance/load test** | Load, latency, and resources hold under representative traffic |
| **Operational smoke test** | Health, logs, metrics, alerts, and workers function post-deploy |

Not every change needs every test type. Choose based on impact paths and failure severity.

### 12.1. Interaction Tests Do Not Replace Outcome Tests

Verifying `notifier` was called once proves neither that the email actually delivered correctly nor that the transaction committed. Separate:
- Did the service request sending?
- Did the adapter issue the right request?
- Did the provider accept it?
- Did the recipient receive it?
- Could retries send duplicates?

Each question belongs to a distinct evidence layer.

### 12.2. Partial-Failure Tests

Critical scenarios:
- Database succeeds, provider fails.
- Provider succeeds, response times out.
- Outbox insert fails before commit.
- Worker crashes after publishing yet before marking delivered.
- Consumer processes the same message twice.
- Cache update fails after database commits.

Tests must verify final state and recoverability, not just thrown exceptions.

## 13. Security and Privacy Review of Side Effects

Every new place receiving or storing data is a boundary to audit:
- Do events include unnecessary personal data?
- Do logs record tokens, passwords, or payment details?
- Could wrong email/tenant ID send notifications to the wrong person?
- Do consumers authenticate origins and enforce permissions?
- How are provider secrets stored and rotated?
- Do outbox tables, queues, and dead-letter queues have retention rules?
- Could message replay re-trigger dangerous side effects?

**Data minimization** reduces both risk and cost. Events should carry only what contracts require—never dump entire domain objects by habit.

## 14. Post-Deployment Monitoring

Changes adding side effects must monitor both successes and failures.

For a notification worker:
- Events created.
- Events pending.
- Oldest pending event age.
- Publish success rate.
- Retries and dead-letter counts.
- Time from order creation to send completion.
- Duplicate detection rate if provider/consumer tracks it.
- Auth, quota, and timeout errors.

### 14.1. Alerts Must Link to Actions

A good alert answers:
- Which threshold was breached?
- Who receives the alert?
- Which dashboard/logs should they inspect?
- Is there a runbook?
- When should it escalate?

Alerts that only boost notification counts without owners or actions add operational burden.

### 14.2. Observation Windows Depend on Behavior

Low-traffic flows or weekly batch jobs cannot be judged in a few post-deploy minutes. Size watch windows by:
- Transaction frequency.
- Batch/job cadence.
- Maximum queue dwell time.
- Provider response times.
- Sample count needed for comparison.
- Severity of late detection.

## 15. Rollout and Rollback When Side Effects Change

When a change adds events, queues, outbox tables, or schemas, rolling back code does not undo what was already emitted.

Before deploy, verify:
- Can old artifacts read new data?
- Can old consumers process new events?
- Can publishers pause without losing events?
- Can emitted messages be replayed?
- Does any data need compensation or reconciliation?
- Do feature flags govern both write and read paths?
- During rollback, how are in-flight events handled?

### 15.1. Phased Compatible Changes

For schemas/events, you may need to:
1. Expand schema so old consumers still function.
2. Deploy consumers supporting both old and new formats.
3. Switch producers to the new format.
4. Monitor and reconcile.
5. Drop old formats only once zero consumers depend on them.

This is an example migration strategy, not a universal sequence. Verify actual schema and consumer compatibility.

### 15.2. Do Not Rely Solely on Rollback as Recovery

An emailed message cannot be recalled via Git. A settled payment requires reconciliation or compensating entries, not just re-running old code. Consumed events may have created downstream state.

Plans must distinguish:
- **Code rollback:** revert to prior artifact.
- **Config/flag rollback:** turn off new path if safe.
- **Data recovery:** restore or repair corrupted records.
- **Compensating action:** offsetting business transaction.
- **Replay/reconciliation:** reprocess or cross-check events.

## 16. Long-Term Lifecycle Maintenance Costs

A change accepted today creates obligations for months or years.

### 16.1. Dependencies and Upgrades

Adding an SDK/provider brings:
- Tracking releases and CVEs.
- Adapting to breaking API updates.
- Managing credentials and quotas.
- Updating contract tests.
- Reviewing vendor terms and lock-in.

If the gain is minor convenience, a new dependency may cost more than it saves.

### 16.2. Schemas and Historical Data

Adding fields or events can require:
- Migrations.
- Backfills.
- Version compatibility.
- Retention and cleanup.
- Replay tooling.
- Malformed-data policies.

Never judge cost solely by adding one column or Java record field.

### 16.3. Documentation and Onboarding

If a change introduces a worker, queue, or state, update:
- Flow diagrams.
- Event contracts.
- Runbooks.
- Environment configs.
- Debugging and replay guides.
- Owners and escalation channels.

Missing docs trap knowledge with the original author and lengthen future incident recovery.

### 16.4. Single-Person or Single-Team Bottlenecks

If only one engineer knows how to replay dead-letter messages or rebuild a cache, that is an organizational cost. Ensure:
- Shared operational knowledge.
- Suitable backup personnel.
- Documented procedures and required permissions.
- Recovery drills in safe environments.
- Clear team ownership of external contracts.

## 17. Weighing Benefits Against New Costs

Never add abstractions, queues, caches, or services purely because they are trendy. Every mechanism carries obligations.

| Choice | Potential benefit | Costs to weigh |
| --- | --- | --- |
| Cache | Lower load and latency | Invalidation, stale data, memory, tenant isolation |
| Queue | Decouple load and retries | Backlogs, ordering, duplicates, monitoring, replay |
| Event-driven | Lower runtime coupling | Schemas, consumer ownership, eventual consistency |
| Audit log | Traceability | Retention, access control, storage volume |
| Retries | Handle transient faults | Duplicate side effects, backoff, retry storms |
| Circuit breaker | Contain failing dependencies | Threshold tuning, states, alerts, tests |
| Extra abstraction | Isolate change | Contracts, indirection, onboarding, maintenance |
| Extra dependency | Reuse existing capability | Upgrades, CVEs, licensing, compatibility |

### 17.1. Evaluate Total Cost of Ownership

A mental model:

~~~text
Total lifecycle cost =
    initial implementation cost
  + testing and integration cost
  + operations and observability cost
  + maintenance/upgrade cost
  + compatibility and migration cost
  + failure handling and recovery cost
~~~

This is an analytical checklist, not an exact accounting formula. Comparing options requires concrete data and assumptions per item.

### 17.2. Do Not Count Unmeasured Benefits

If adding a cache, do not claim "50% load drop" before measuring. If adding a queue, do not claim "higher reliability" just because requests stopped waiting on providers. Define goals:
- How much latency reduction on which workload?
- What event loss/duplicate rate is acceptable?
- What notification delay is tolerable?
- Who bears the new operational cost?

## 18. When to Reject or Defer a New Side Effect

Hold off on adding a side effect if:
- No business or user requirement calls for it.
- Provider/consumer ownership is undefined.
- Outbound data contents are unclear.
- Timeout, retry, or duplicate handling is missing.
- Operational costs outweigh current benefits.
- No safe environment exists to test the side effect.
- The change breaks contracts or rollback without a plan.
- High-risk new flows lack metrics or runbooks.

Consider staged delivery:
- Start with internal audit records if confirmed required.
- Run shadow or dry-run modes only when they trigger zero real side effects.
- Limit rollouts to specific user cohorts.
- Put expiration dates and owners on feature flags.
- Isolate provider integration into a separate step.

Avoid introducing temporary mechanisms that linger indefinitely without retirement criteria.

## 19. Documenting Change Impact

A brief note tells reviewers, operators, and future maintainers what shifted.

~~~markdown
### CHANGE-IMPACT-007 — <change name>

Goal:
- Requirement or problem to solve:

Behavior before change:
- Input/output:
- Persisted state:
- Existing side effects:

Behavior after change:
- New or modified side effects:
- Ordering and timing:
- Dependencies/consumers:
- Data transmitted:

Correctness and recovery:
- Timeouts/failures:
- Retries/idempotency:
- Transactions/rollback:
- Compatibility:

Maintenance costs:
- Tests and environments:
- Monitoring/alerts/runbooks:
- Resources and dependencies:
- Owners and coordination:

Evidence:
- Unit/integration/contract tests:
- Performance/load data if any:
- Staging/production results:
- Unverified items:

Rollout:
- Scope and expansion criteria:
- Stop signals:
- Rollback/data recovery:
- Decision maker:

Monitoring:
- Metrics:
- Observation window:
- Owner:
- Closure criteria:
~~~

Not every small change needs a full document. Use this when introducing new side effects, external dependencies, schemas, retries, or substantial operational costs.

## 20. Examples of Focused Review Comments

### 20.1. Synchronous Email After Save

**Weak comment:** "Don't call email here."

**Useful comment:**

> "After repository save succeeds, the sender call still runs inside the request. If the provider times out, callers can receive an error even though the order exists; retries may duplicate orders or emails. Agree on error contracts and idempotency before merging. If confirmation does not belong in the synchronous response, consider outbox/worker plus integration tests for transaction boundaries."

### 20.2. Caching Without Invalidation Keys

**Weak comment:** "Caching is buggy."

**Useful comment:**

> "Results cache by product ID, yet pricing also depends on tenant and currency. Two tenants can receive the same cache entry despite differing policies. Include every dimension affecting output in the cache key or confirm data is truly shared; add tests across two tenants and currencies."

### 20.3. Logging Sensitive Payloads

**Weak comment:** "Don't log requests."

**Useful comment:**

> "The request object can hold tokens and email addresses and is logged verbatim on provider failures. Logs may be accessible to broader teams and retained longer than business records. Log only correlation ID and essential error codes, mask or strip sensitive fields, and verify against current logging policy."

### 20.4. Unbounded Retries

**Weak comment:** "Retries are bad."

**Useful comment:**

> "This retry loop has no cap and does not separate transient faults from auth errors. If the provider rejects credentials, the worker will hammer it and spike load. Add deadlines/backoff, attempt limits, error classification, and an owned dead-letter state."

## 21. Continuous Improvement from Observed Side Effects

Post-deployment, compare expectations against reality:

1. Which expected side effects occurred?
2. Which expected side effects failed to appear?
3. Did partial failures or indeterminate states occur?
4. Did new operational costs surface?
5. Which metrics confirm expected gains?
6. Did any cost shift onto another team or system?
7. Which docs, tests, or workflows need updates?
8. Which temporary mechanisms can now be removed?

An improvement loop:

~~~mermaid
flowchart TD
    A[Propose change] --> B[Map impact]
    B --> C[Define verification and costs]
    C --> D[Controlled rollout]
    D --> E[Observe real behavior]
    E --> F{Results acceptable?}
    F -- Yes --> G[Document and standardize]
    F -- No --> H[Investigate side effects/costs]
    H --> I[Fix, roll back, or tune]
    I --> E
    G --> J[Update checklists and next plans]
~~~

Continuous improvement does not mean every metric climbs after every PR. It means the team **learns from real outcomes and refines practices**, even when evidence disproves the original hypothesis.

## 22. Common Mistakes

**"Side effects are bad, eliminate all of them."** No. Applications must interact with data and the external world. The goal is managing contracts, ordering, failures, and costs.

**"Adding an email call is just one line."** It can add external dependencies, latency, partial failures, retries, and ongoing ops burden.

**"Once the database commits, publishing events definitely succeeds."** No. Processes can crash between commit and publish. Durable event guarantees require persisted intent and safe replay.

**"Transactional outbox guarantees exactly-once."** No. It writes state and events in one DB transaction; publishing/consuming can still repeat, requiring idempotency.

**"More retries mean higher reliability."** Unbounded retries trigger retry storms, duplicate side effects, and backlogs. Use deadlines, backoff, limits, and error classification.

**"Going async simplifies the system."** It may trim request latency while adding queues, workers, eventual consistency, monitoring, and replay.

**"Testing that notifier ran once is enough."** That proves neither delivery, commit, nor duplicate protection.

**"No side effects in the diff means no broader impact."** Contract or state changes propagate across callers, consumers, configs, and external stores.

**"More logs always help debugging."** Logs can leak sensitive data, inflate storage bills, and drown alerts.

**"One better metric means the whole system improved."** Costs may simply have moved to queues, workers, or other teams. Measure both sides.

**"Code rollback reverses everything."** Emitted messages, sent emails, settled payments, and persisted rows need separate handling.

**"Every change needs a long impact map."** No. Scale analysis depth to side-effect complexity, blast radius, and failure consequences.

## 23. Applied Exercises

### Case A — Email After Saving Order

A PR adds an email call right after repository save. On email timeout, the request errors while the order already exists.

**Question:** What contracts and tests need defining?

**Hint:** API success semantics, request retries, duplicate order/email risk, timeouts, idempotency, and commit timing. If email can be delayed, consider outbox/worker; integration tests must verify order and outbox share one transaction if chosen.

### Case B — Caching by Product ID

Product prices depend on tenant and currency, yet the cache key uses only product ID.

**Question:** What side effects or consequences can arise?

**Hint:** The cache can serve another tenant's or currency's price. Check every input dimension affecting output, cache keys, invalidation, and test across tenants/currencies. Do not monitor hit rate alone.

### Case C — Retrying After Timeouts

A client calls a payment creation API. The request times out, the client retries, yet the provider had already processed the first call.

**Question:** What design prevents double charging?

**Hint:** Stable idempotency keys, transaction status lookup, separating timeouts from declines, and reconciliation for indeterminate outcomes. Never assume timeout means nothing happened.

### Case D — Logging Full Payloads

A worker logs full event payloads to help debug. Events contain customer emails and addresses.

**Question:** What new costs and risks arise?

**Hint:** Privacy, log access controls, retention, storage volume, cardinality, and searchability. Log minimal fields, use correlation IDs, and mask sensitive data per policy.

### Case E — Moving Notifications to a Queue

API responds faster after moving notifications to workers. Yet some notices arrive late and the queue keeps growing.

**Question:** Which metrics evaluate the full change?

**Hint:** Request latency, delivery latency, queue depth, oldest message age, retries/dead-letters, provider errors, and worker cost. Set delivery SLOs and backlog ownership.

### Case F — Outbox with Duplicate Consumer Delivery

The publisher emits an event, then crashes before marking it delivered. The next run resends it.

**Question:** Did the outbox break, or must the consumer adapt?

**Hint:** This is normal at-least-once delivery. Consumers need idempotency by event ID or business key; verify downstream side effects and marking state. Never claim exactly-once from outbox alone.

### Case G — Adding an Audit Table

A change logs an audit row on every record read. Data explodes and reporting queries slow down.

**Question:** Which costs need reviewing?

**Hint:** Volume, indexing, retention, partitioning/archival, access control, query load, and actual audit requirements. Specify which events require logging rather than logging every read identically.

### Case H — Changing Cache/Database Ordering

New code deletes cache entries before database commit. When transactions roll back, caches clear despite unchanged data, spiking read load.

**Question:** What side effect emerged and how to test it?

**Hint:** Changed invalidation order triggers unnecessary cache misses. Check consistency model, commit timing, and failure paths; test rollbacks and monitor cache hit/miss alongside DB load.

## 24. Checklist for Side Effects and Maintenance Costs

### Before Changing

- **Contract:** what are the current direct outputs and observable behaviors?
- **Data:** what state is read, written, deleted, or transmitted?
- **Dependencies:** which systems, providers, and consumers are involved?
- **Timing:** what are ordering, transactions, async boundaries, and timeouts?
- **Failures:** if any step fails, what is the resulting state?
- **Repetition:** can retries or duplicate requests repeat side effects?
- **Resources:** how do DB, network, threads, storage, and queues change?
- **Security:** what sensitive data and access checks sit at each boundary?
- **Ownership:** who owns the code, consumers, and operations?

### During Review and Testing

- **Impact map:** inspected callers and consumers outside the diff?
- **Tests:** appropriate unit, integration, contract, and failure-path tests present?
- **Transactions:** commit/rollback and linked side effects tested?
- **Idempotency:** retries and duplicate deliveries handled?
- **Performance:** comparable workloads and baselines measured?
- **Observability:** adequate logs, metrics, traces, and alerts without data leaks?
- **Costs:** new dependencies, configs, runbooks, and tests have owners?
- **Scope:** avoids mixing refactors, features, and migrations?

### Post-Deployment

- **Behavior:** do real side effects match expectations?
- **Metrics:** latency, errors, backlogs, resources, and duplicates within limits?
- **Recovery:** rollback, replay, reconciliation, and compensation verified?
- **Costs:** did new maintenance or coordination work appear?
- **Docs:** diagrams, contracts, runbooks, and owners updated?
- **Learning:** should checklists or processes update to prevent recurrence?

## 25. Conclusion

**Checking side effects shows what a change does across the system, while assessing maintenance costs shows what the team must care for after deploy.** A new network call, cache, event, or log can be justified, provided it sits inside clear contracts for data, ordering, failures, retries, permissions, and operational ownership.

Map impact, test both success and failure paths, measure before/after under comparable conditions, and monitor post-deploy. If benefits fail to justify new obligations, narrow or defer the change; if side effects are essential, design observability and recovery from day one.

In **CODE_QUALITY_FUNDAMENTALS**, checking side effects and induced maintenance costs makes code **more reliable by managing state and failures across boundaries, easier to understand through explicit contracts and impact paths, and easier to change by catching lifecycle costs before they become burdens**.
