# Determining End-to-End Contracts Rather Than Inferring From One Declarative Keyword

A declarative keyword usually states intent at a single layer of the system: `SELECT` describes data to query, `@Transactional` asks transaction infrastructure to apply transaction policy, `@Async` requests asynchronous execution, and `replicas: 3` states the desired instance count. Yet looking at a keyword alone cannot tell you everything the operation will do end-to-end, what state changes occur, whether it is atomic, how errors behave, or when results become visible.

To understand an operation end-to-end, define the **contract** connecting caller, declarative code, engine, resources, and external systems. Contracts must specify inputs, preconditions, outcomes, side effects, transaction boundaries, failure behavior, retries, consistency, and observability. Keywords are only partial evidence; actual semantics also depend on providers, configuration, runtime, call paths, and deployment environments.

This article shows how to build verifiable contracts for common declarative models in declarative programming: SQL, Java Streams, Spring annotations, DSLs, and desired-state controllers. The goal is determining end-to-end behavior rather than guessing from annotation names or isolated statements.

## 1. A declarative keyword is not the entire contract

Consider these examples:

~~~sql
SELECT balance
FROM accounts
WHERE account_id = :id;
~~~

~~~java
@Transactional
public void transfer(Money amount) {
    // ...
}
~~~

~~~java
customers.stream()
    .filter(Customer::isActive)
    .map(Customer::email)
    .toList();
~~~

~~~yaml
deployment:
  replicas: 3
~~~

Each snippet describes part of an intent:

- SQL specifies a dataset to fetch.
- `@Transactional` attaches transaction metadata to a method.
- Stream describes a data-transformation pipeline.
- Desired state declares target resource state.

Yet none of these snippets fully answer:

- Who interprets the declaration?
- Is the declaration discovered and activated in this runtime?
- Are inputs valid and callers authorized?
- Which resources does the operation read or mutate?
- Which changes share the same transaction?
- If a timeout occurs, did the operation succeed or not?
- Will calling again produce extra side effects?
- Do results appear immediately on the next read?
- Which tests, logs, traces, or runtime states prove the behavior?

A keyword can suggest answers, but cannot replace an end-to-end contract.

## 2. End-to-end contract model

An operation's contract can be documented with these elements:

| Element | Questions to answer |
|---|---|
| Actor and scope | Who calls it, and which resource or aggregate does it target? |
| Trigger | What initiates the operation? |
| Input | Which parameters, config, state, and context are used? |
| Preconditions | What must hold true before execution? |
| Guarantees | On success, what does the system promise? |
| Side effects | Which databases, messages, files, or services are affected? |
| Transaction boundary | Which changes commit/roll back together? |
| Concurrency | How are conflicts, locking, and versioning handled? |
| Failure semantics | What errors can happen and what is the post-failure state? |
| Retry/idempotency | Can it be safely retried? Using which identifier? |
| Timing/visibility | When do effects take effect and become visible? |
| Security | Which principals may read or mutate? |
| Observability | Which IDs, logs, metrics, traces, or states verify execution? |
| Versioning | Which schema, provider, or runtime versions govern the contract? |

Not every operation needs lengthy documentation for every item. However, every item affecting correctness, data, or side effects must be established before relying on a declaration.

### Four layers to inspect

~~~text
1. Declarative source
   Keyword, annotation, query, DSL, desired state
             |
             v
2. Interpretation
   Compiler, parser, provider, framework, controller
             |
             v
3. Runtime execution
   Plan, proxy, transaction, scheduler, resource adapter
             |
             v
4. Observable outcome
   Data, external effects, errors, timing, consistency
~~~

A syntactically valid declaration might never be interpreted due to a missing provider or unmet condition. Properly interpreted metadata may still fail to take effect if calls bypass proxies. Runtimes can execute properly while results lag behind in asynchronous read models. Inspect all four layers.

## 3. Separating syntax, semantics, and operational guarantees

One way to avoid guesswork separates three questions:

1. **Is syntax valid?** Do parsers/compilers accept the declaration?
2. **How are semantics defined?** How do providers/frameworks interpret it?
3. **What are operational guarantees?** What can the live system uphold across success, failure, and concurrency?

For example, `@Transactional` may be valid annotation syntax on a method. Spring transaction infrastructure may recognize that metadata. Yet committing two writes atomically still depends on proxy invocation, which transaction manager participates, which resources repositories share, and whether errors match rollback rules.

Similarly, desired-state YAML may pass schema validation while the controller lacks permissions to provision resources. Valid syntax does not mean target state is achieved.

### Contracts must bind to versions

Semantics can shift across:

- Java, framework, or library versions.
- Database engines, drivers, and isolation levels.
- Compiler, annotation processor, or build plugin settings.
- Spring proxy modes, transaction managers, and executors.
- DSL versions, parsers, and function registries.
- Controller versions, API versions, and policies.

When documenting contracts, state versions or configurations that materially affect behavior. Otherwise, identical declarations can behave differently across development and production.

## 4. Applying contracts to SQL queries

Example:

~~~sql
SELECT id, total, status
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PAID'
ORDER BY created_at DESC;
~~~

Never write a contract simply as "`SELECT` so it is read-only." A complete contract specifies:

- Input: `customer_id` and calling principal.
- Preconditions: principal is authorized to view that customer's orders.
- Result: paid orders belonging to the customer, ordered newest first.
- Business side effects: does not change order states.
- Consistency: reads from primary, replica, or which snapshot?
- Concurrency: any locks? Which isolation level?
- Performance: expected indexes and pagination bounds?
- Failure: how are timeouts, connection drops, and authorization failures represented?

### `SELECT` does not automatically guarantee pure behavior

Plain `SELECT` statements are typically used for queries, yet SQL can invoke functions, sequences, extensions, or locking clauses. `SELECT ... FOR UPDATE` acquires locks; user-defined functions can produce side effects depending on the database.

Therefore check:

- Do called functions have side effects?
- Are locking clauses or special isolation behaviors present?
- Does it access foreign data wrappers or external services?
- Can the query consume unbounded resources?
- Is the caller authorized to read every returned row?

A "read-only" contract generally means the query does not alter managed business state. It does not mean zero CPU, I/O, connection, or lock usage.

### Contracts for paginated queries

If a query paginates results, clarify:

- Is the sort key stable and sufficiently unique?
- Does pagination use offset or keyset?
- Can data change between page requests?
- Is a consistent snapshot maintained across pages?
- Can clients see duplicate or skipped rows when data changes?

A `LIMIT` keyword does not solve stable ordering or snapshot consistency. Pagination contracts must state required consistency explicitly.

## 5. Applying contracts to SQL commands

Conditional balance update example:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

The contract must specify:

- Input: `account_id` and `amount`.
- Preconditions: `amount > 0`; account exists; caller is authorized.
- Atomic condition: balance must be sufficient at update time.
- Success: exactly one row updated.
- Failure: zero rows could mean missing account or insufficient funds; application must decide whether to distinguish them.
- Transaction: which transaction groups this update with related writes?
- Concurrency: `balance >= amount` is evaluated atomically with the update.
- Retry: if connection drops after commit before caller sees the reply, caller must know how to look up state.

### Checking affected row counts is part of the contract

~~~java
int updated = jdbcTemplate.update(sql, amount, accountId, amount);

if (updated != 1) {
    throw new AccountDebitRejectedException();
}
~~~

Ignoring affected row counts lets applications proceed as if debiting succeeded even when zero rows changed.

When updating two accounts, both statements must share a suitable transaction. If the source account is debited while the destination does not exist, the transaction must roll back the source change.

### Do not infer idempotency from `UPDATE`

Setting `balance` to a fixed value can be idempotent in final state. `balance = balance - amount` is not idempotent if re-sent. When timeouts obscure outcomes, idempotency keys, ledger transaction IDs, or operation lookup mechanisms are needed to avoid double-debiting.

## 6. Applying contracts to Java Streams

Example:

~~~java
List<InvoiceLine> overdueLines = invoices.stream()
    .filter(Invoice::isOverdue)
    .flatMap(invoice -> invoice.lines().stream())
    .filter(line -> line.remainingAmount().signum() > 0)
    .toList();
~~~

The pipeline contract should clarify:

- Is the data source stable during traversal?
- Which clock and timezone govern `isOverdue`?
- Are mapping functions pure and stateless?
- Do operations mutate the source or shared state?
- Does result order matter?
- Is parallel stream usage safe?
- If one element throws an exception, how is overall outcome handled?

### Lazy evaluation is part of semantics

Intermediate operations usually just assemble the pipeline. They run only when a terminal operation runs. Short-circuiting operations such as `findFirst`, `anyMatch`, or `limit` can leave elements unprocessed.

Therefore, side effects inside `map`, `filter`, or `peek` are unreliable contracts for guaranteeing audits or API calls per element. If every element must be processed, use an explicit command/loop with clear error, retry, and progress semantics.

### Parallel streams alter execution contracts

Switching from sequential to parallel streams requires reviewing:

- Are functions thread-safe?
- Are there ordering dependencies?
- Are collectors associative and suited for parallel reduction?
- Has shared mutable state been eliminated?
- Can external resources handle concurrency?
- Can exceptions occur across multiple workers, and how are they reported?

Parallel streams do not add transactions or rollback for side effects. If one worker sends an email and another fails, sent emails are not recalled.

### Separating transformations from side effects

~~~java
List<Reminder> reminders = overdueLines.stream()
    .map(Reminder::from)
    .toList();

reminderPublisher.publishBatch(reminders);
~~~

The stream builds the `Reminder` list; the publisher is the side-effect boundary. Mapping can be unit-tested independently, while the publisher is integration-tested against real brokers or test containers.

## 7. Applying contracts to Spring transactions

Example:

~~~java
@Transactional
public TransferResult transfer(
        AccountId source,
        AccountId destination,
        Money amount) {
    debit(source, amount);
    credit(destination, amount);
    return TransferResult.completed();
}
~~~

The annotation is only metadata. The transaction contract must clarify:

- Is transaction management enabled?
- Is the bean managed by Spring?
- Do calls pass through the proxy?
- Which transaction manager executes?
- Do repositories share the same resource transaction?
- What are propagation and isolation settings?
- Which exceptions trigger rollback?
- Are there non-database side effects inside the method?
- When does commit occur relative to the caller's response?

### Rollback rules cannot be inferred from a bare annotation

Under typical Spring defaults, unchecked exceptions (`RuntimeException`) and `Error` trigger rollback; checked exceptions do not automatically roll back by default. `rollbackFor` and `noRollbackFor` customize this behavior.

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // read and write data
}
~~~

The contract must list which failure types roll back data. If a method catches an exception without rethrowing, the transaction interceptor may never learn the inner operation failed.

### Proxy boundaries are part of the contract

In proxy-based AOP, self-invocation normally skips the proxy:

~~~java
public void process() {
    save(); // call on this
}

@Transactional
public void save() {
    // ...
}
~~~

One cannot assume `save()` gets a transaction merely because the annotation sits on the method. Verify actual call paths and proxy setup. Common options are placing transactions on public entry points invoked through proxies or moving transactional parts to separate beans.

### `readOnly` is a hint, not a universal guardrail

`@Transactional(readOnly = true)` helps transaction managers or persistence providers optimize reads. Enforcement varies across databases, drivers, and providers; never treat it as a universal guarantee blocking all writes.

If security or correctness requires strict write prohibition, rely on database permissions, read-only connections, or verifiable enforcement mechanisms.

## 8. Contracts for desired-state controllers

Example:

~~~yaml
deployment:
  name: billing-api
  replicas: 3
  image: registry.example/billing:v5
~~~

The `replicas` key does not represent a single API call. It describes desired state that a controller maintains over multiple reconciliation cycles.

The contract must define:

- Who owns each field of desired state?
- Which controller executes changes?
- Which source provides actual state?
- When desired state changes, what is the target convergence time?
- If the controller crashes mid-way, how does the next pass resume?
- Are resource creation/deletion side effects idempotent?
- If multiple controllers touch overlapping fields, how are conflicts resolved?
- When a resource is removed from desired state, does the controller delete the real resource?
- Where do users observe progress and failures?

### Desired state is not an instant promise

When an API accepts a manifest, that usually confirms only that the request was persisted or accepted—not that three replicas are ready. Distinguish:

| Status | Meaning |
|---|---|
| Accepted | Desired state accepted |
| Persisted | Desired state stored |
| Reconciling | Controller working toward target |
| Progressing | Partial changes applied |
| Ready/Converged | Readiness conditions satisfied |
| Degraded/Failed | Unable to converge or errors need handling |

API contracts should state clearly which acknowledgement clients receive. Avoid generic success responses that mislead callers into assuming live state is already ready.

### Reconciliation must tolerate repeated execution

Controllers can re-run due to duplicate events, retries, or periodic resyncs. Operations should inspect actual state before creating side effects and bring resources toward target state safely.

For example, if three replicas already exist, the next reconcile must not spawn three more. It must recognize target state is met.

## 9. Contracts for DSLs and declarative configs

A DSL can express policies or workflows:

~~~yaml
retry:
  maxAttempts: 4
  retryOn:
    - TEMPORARY_UNAVAILABLE
  backoff:
    initial: 200ms
    maximum: 3s
~~~

Do not infer full semantics from the word `retry` alone. Clarify:

- Which schema/version does the parser accept?
- Does `maxAttempts` include the initial call or only retries?
- Which errors count as temporary?
- Is there a separate overall timeout limit?
- Do retries apply to side-effecting operations?
- Does the engine require idempotency keys?
- Does backoff include jitter?
- When retries exhaust, does it return an error, route to dead-letter, or trip a circuit breaker?
- Do config updates take effect immediately or only after restart?

### Valid configuration does not guarantee safe runtime behavior

A schema can verify `maxAttempts` is a positive integer and `initial` is a valid duration. Yet schemas cannot prove a retried operation is idempotent or that downstream services tolerate added load.

Validation should span multiple layers:

1. Parsing: valid syntax.
2. Schema: valid fields and types.
3. Semantic validation: values relate sensibly.
4. Capability validation: runtime supports chosen options.
5. Operational validation: policy is safe for actual side effects and load.

## 10. End-to-end example: creating an order and emitting `OrderCreated`

Suppose an order-creation request must:

1. Save `Order`.
2. Save `OrderCreated` event.
3. Publish the event to downstream systems.
4. Allow clients to retry on timeouts.
5. Return observable status.

### Contract to declare

| Element | Contract |
|---|---|
| Input | `customerId`, `lines`, `idempotencyKey` |
| Preconditions | Customer exists, products valid, positive quantities |
| Invariant | Order has valid total; never create two orders for the same idempotent request |
| Local transaction | Order and outbox record commit together |
| External side effect | Outbox dispatcher publishes `OrderCreated` |
| Delivery | Duplicates may be published; consumers must deduplicate |
| Retry | Same idempotency key returns the outcome of the processed operation |
| Visibility | Command response confirms commit; projections may update asynchronously |
| Failure | Operation/order can be queried by ID |
| Observability | Correlation ID, order ID, event ID, outbox state |

### Execution flow

~~~text
Client request + idempotency key
              |
              v
        Validate command
              |
              v
      Claim idempotency key
              |
              v
       Local DB transaction
         |             |
         v             v
      Save Order   Save Outbox
         |             |
         +---- COMMIT -+
                       |
                       v
                Return order ID
                       |
                       v
               Outbox dispatcher
                       |
                       v
                  Message broker
                       |
                       v
              Idempotent consumer
                       |
                       v
                Read projection
~~~

Database transactions protect Order, outbox, and idempotency records only if they share the same resource/transaction. Broker publishing runs outside that transaction. Because publishing can repeat, consumers need event IDs or unique keys to prevent duplicate processing.

### Failure points to check

| Failure point | Possible state | Recovery |
|---|---|---|
| Validation fails | Nothing written | Return error, do not auto-retry |
| DB rollback | Neither order nor outbox exists | Caller can retry per policy |
| Commit succeeds, response lost | Order exists, client unaware | Use idempotency key to look up outcome |
| Publish fails | Outbox stays pending | Dispatcher retries |
| Publish succeeds, mark-sent fails | Message may be resent | Consumer deduplicates |
| Consumer finishes, ACK lost | Broker may redeliver | Consumer handles idempotently |
| Projection lags | Order missing from read model | Indicate syncing status or return data from command |

Looking solely at `@Transactional` on the handler cannot tell you broker, consumer, or read-projection guarantees. Only an end-to-end contract reveals atomicity boundaries and where eventual consistency applies.

## 11. Contracts must qualify guarantees rather than using loose absolutes

Terms like `exactly once`, `atomic`, `safe`, `read-only`, and `eventually consistent` are often overgeneralized. Bind them to explicit scopes.

| Common term | What to clarify |
|---|---|
| Exactly once | Within database transaction, broker delivery, consumer effect, or full workflow? |
| Atomic | Which resources participate in the same transaction? |
| Read-only | Does not mutate business data, or database actively blocks writes? |
| Safe retry | Same key, same payload, for what retention window, and at which layer? |
| Eventual consistency | Which components converge, target lag, and how stuck updates are detected? |
| Durable | Written to memory, local disk, replicated log, or database commit? |
| Success | Accepted, committed, published, or converged? |

For example, a broker may offer specific delivery semantics, while consumer database side effects still need transactions or deduplication. A cross-system workflow does not become end-to-end exactly-once merely because one component claims exactly-once support.

## 12. Testing contracts layer by layer

A solid contract translates into executable tests and observable evidence.

### Syntax and metadata tests

- Parsers/compilers accept valid declarations.
- Invalid declarations fail with clear errors.
- Annotations have expected retention/targets.
- DSLs apply expected schema versions and defaults.
- Conditions/profiles evaluate properly.

### Engine semantics tests

- SQL returns expected datasets and execution plans.
- Streams enforce expected data, ordering, and short-circuiting semantics.
- Spring contexts register expected beans, proxies, and advisors.
- DSL interpreters enforce retry/timeout policies.
- Controllers translate desired state into accurate change plans.

### Transaction and side-effect tests

- Commits and rollbacks match error categories.
- No unintended side effects occur on validation errors.
- External calls are not mistaken for part of database transactions.
- Post-commit timeouts create no duplicates on retry.
- Outbox and consumers tolerate duplicate messages.
- Repeated controller reconciliation creates no extra resources beyond target.

### Concurrency tests

- Two concurrent commands do not break invariants.
- Optimistic lock conflicts are handled cleanly.
- Unique idempotency keys block two requests from duplicating side effects.
- Parallel streams do not unsafely mutate shared state.
- Multiple controllers do not overwrite fields outside their ownership.

### Failure injection tests

Actively break boundary points:

- DB connection drops before commit.
- Response lost after commit.
- Downstream times out after accepting request.
- Broker unavailable.
- Consumer crashes before or after writing data.
- Controller restarts mid-reconcile.
- Read replicas or projections lag.

Tests covering only the happy path provide insufficient evidence for side-effect contracts.

## 13. Observability to verify contracts at runtime

Every critical operation should carry identifiers linking steps:

- Request ID or command ID.
- Correlation ID and causation ID.
- Aggregate/resource ID.
- Transaction outcome.
- Idempotency key or safe key hash.
- Event ID and delivery attempt.
- Controller reconcile ID or generation.
- Provider, schema, and configuration versions.

Useful states:

| Subject | States to observe |
|---|---|
| Command | accepted, processing, succeeded, failed |
| Transaction | active, committed, rolled back |
| Outbox | pending, published, retrying, dead-letter |
| Consumer | received, processed, duplicate, failed |
| Desired state | observed generation, progressing, ready, degraded |
| Retry | attempt count, next attempt, terminal failure |

Do not log tokens, secrets, or sensitive payloads. Use reference IDs and minimal metadata for tracing.

Metrics should track both successes and lag:

- Query/command latency.
- Transaction rollback rate.
- Duplicate command/event count.
- Retry counts and retry exhaustion.
- Outbox oldest pending age.
- Consumer lag.
- Reconcile duration and non-converged resource counts.
- Conflict counts and operations needing manual intervention.

## 14. Contract template for code reviews

For significant declarative operations, document briefly using this template:

~~~text
Operation name:
Goal:
Caller / owner:
Declarative source:
Consumer / engine / provider:
Relevant versions and config:

Input:
Preconditions:
Success result:
Invariants:

Read resources:
Write resources:
External side effects:
Transaction boundary:
Concurrency / conflict behavior:

Failure modes:
Retry policy:
Idempotency strategy:
Timing / visibility / consistency:

Authorization:
Observability IDs and states:
Contract tests:
~~~

If any critical item cannot be filled in, that signals a need to investigate further or clarify requirements before claiming the system provides that guarantee.

### Brief review example

Declaration: `@Transactional` on `TransferService.transfer()`.

Do not immediately conclude: "Money transfer is atomic."

Verify:

1. Does the caller retrieve the bean from `ApplicationContext` or instantiate via `new`?
2. Does the call pass through a proxy?
3. Do both repositories use the same transaction manager/resource?
4. Are debit and credit inside the same transaction?
5. Are affected row counts checked?
6. Which exceptions trigger rollback?
7. How does optimistic/pessimistic locking guard concurrency?
8. Are payment providers called or messages sent inside the transaction?
9. If the response drops after commit, how does the caller look up the outcome?
10. Which integration tests prove all the above?

Only with evidence for each item can you state the use case's exact level of atomicity.

## 15. Common reasoning mistakes

### Inferring behavior from annotation names

`@Async` does not guarantee every call runs on another thread; async infrastructure and proper call paths must exist. `@Transactional` does not automatically merge multiple external systems into one transaction.

### Inferring side effects from syntax

A Stream pipeline looks like a pure transformation, yet a lambda may call APIs or mutate shared state. A `SELECT` may call functions or acquire locks.

### Inferring completion from an accepted response

HTTP `202` or an `accepted` status normally means only that the request was accepted. Desired state may not have converged; events may not have been consumed yet.

### Inferring atomicity from a single annotation

Transactions protect only resources enlisted with the transaction manager. HTTP, emails, and brokers do not automatically roll back with database transactions.

### Inferring safe retries from timeouts

A timeout means only that the caller did not receive a result in time. It does not prove downstream never applied side effects.

### Ignoring configuration and versions

The same declaration can have different semantics when providers, proxy modes, isolation levels, schemas, or controller versions change.

### Testing only the happy path

The most critical contract boundaries show up during crashes, timeouts, conflicts, retries, and concurrency. Without testing those cases, end-to-end guarantees lack evidence.

## 16. Process for determining an end-to-end contract

When reviewing a declarative keyword or configuration, follow this sequence:

1. Identify exact business intent—do not start from annotation names.
2. Identify callers, inputs, resources, and ownership.
3. Locate the parser/compiler/provider/framework/controller interpreting the declaration.
4. Confirm metadata or config is genuinely active at runtime.
5. Identify read/write resources and side effects.
6. Choose transaction boundaries around invariants to protect.
7. Define concurrency, ordering, and conflict behavior.
8. List failure modes and states that can exist after each error.
9. Design idempotency, retries, deduplication, or compensation.
10. State when results take effect and where they become visible.
11. Specify security, versions, and operational configuration.
12. Write tests for success, failure, timeouts, duplicates, and concurrency.
13. Add logs/metrics/traces to verify what happened.
14. Claim only guarantees that have been tested and evidenced.

## Conclusion

A declarative keyword expresses intent at one layer, whereas an end-to-end contract defines what the system actually guarantees across parsers, providers, runtimes, resources, and external systems. Defining the contract requires clarifying inputs, preconditions, invariants, side effects, transaction boundaries, concurrency, errors, retries, idempotency, effective timing, consistency, and observability. `SELECT`, Stream pipelines, `@Transactional`, retry DSLs, and desired-state manifests must all be evaluated within concrete engines and runtime environments. When contracts are written as testable conditions and verified against runtime state, teams can explain accurately what the system does, where it fails, and how it recovers.
