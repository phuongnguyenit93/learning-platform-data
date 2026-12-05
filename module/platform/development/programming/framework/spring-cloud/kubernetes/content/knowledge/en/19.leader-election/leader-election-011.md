# Idempotency, fencing, and protecting critical side effects

## 1. Leader election is the starting point of data protection

In Spring Cloud Kubernetes, leader election helps choose one application replica responsible for a coordination job: generating periodic invoices, dispatching sync commands, or scanning pending records. However, side effects such as ledger writes, invoice issuance, and payment requests must be protected right where they are executed.

This lesson belongs to the **Leader Election** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to design work that stays correct when Pods pause, networks partition, requests are resent, or leadership shifts to another Pod. `DiscoveryClient` and Spring Cloud LoadBalancer help locate and invoke services; they do not decide whether a business command has already been executed.

After this lesson, you should be able to explain and apply three layers of protection:

- **Idempotency:** resending the same business intent does not produce additional business outcomes.
- **Fencing:** the receiver rejects commands from a coordination session that has been superseded.
- **Transactions and durable handoff:** business data and side-effect emission intents are persisted consistently and can recover after failures.

The running example is an invoice-issuance service. Multiple Pods can run, one Pod coordinates, PostgreSQL stores invoices and an outbox, and an external service performs the actual issuance step.

## 2. Why can an old leader still cause side effects?

Consider a leader transition:

| Timestamp | Pod A | Pod B | Command-receiving system |
| --- | --- | --- | --- |
| T0 | Is leader, prepares invoice issuance command | Waiting | Has not received command yet |
| T1 | Long GC pause or loses API server connectivity | Continues participating in election | May still be reachable from A |
| T2 | Has not yet processed leadership-loss notice | Elected as leader | Receives commands from B |
| T3 | Resumes running or old request arrives late | Processing new work | May receive additional commands from A |

Losing connectivity to the Kubernetes API server does not mean losing connectivity to the database or payment provider. Similarly, a Pod becoming NotReady does not retract a request already sent externally.

A check like the following has a time-of-check to time-of-use gap:

```java
if (localLeaderFlag.get()) {
    paymentClient.charge(command);
}
```

After reading the flag and before the payment service receives the request, the Pod may already have lost leadership. Re-checking the Lease before each request also does not create an atomic transaction between Kubernetes and the payment service.

The official Kubernetes `client-go` source documentation explicitly states that its leader election mechanism does not guarantee fencing. This is a limit to understand when building critical side effects, even when a Java application uses a different client library. [Source: Kubernetes client-go](https://github.com/kubernetes/client-go/blob/master/tools/leaderelection/leaderelection.go).

## 3. Distinguishing three independent questions

| Mechanism | Question it answers | What still needs protection |
| --- | --- | --- |
| Leader election | Which Pod should coordinate work right now? | Stale requests, retries, and business state |
| Idempotency | Has this business intent already been executed? | A different command from an old leader session |
| Fencing | Is the session sending this command still allowed to write? | Resending the same command within a valid session |
| Transaction | Do related data changes succeed or abort together? | Side effects outside the database |
| Outbox and receiver deduplication | How are committed intents delivered and reprocessed? | Contract limits of each target system |

For example, A has epoch 41 and B has epoch 42:

- Both A and B send a command to issue invoice `INV-2026-11-001`: the idempotency key recognizes the same intent.
- A sends a new command for `INV-2026-11-002` after being superseded: the idempotency key does not exist yet so it cannot block it on its own; fencing is needed.
- B resends a command due to a timeout: the epoch is still valid so fencing does not deduplicate it; idempotency is needed.

A UUID identifying a request does not solve the two questions above by itself. The meaning of the key and how the receiver stores, checks, and updates it create the guarantee.

## 4. Designing idempotency keys around business intent

### 4.1. Keys must survive retries and leader switches

For issuing an invoice for a tenant, you can use this structure:

```text
issue-invoice:v1:<tenant-id>:<invoice-id>
```

Identifier components must be encoded unambiguously. In the SQL example below, tenant and invoice accept only letters, digits, hyphens, and underscores, so colon separators are safe.

Do not include the following values in the key for the same intent:

- Pod name or Pod UID.
- Leader epoch.
- Retry attempt number.
- Request send timestamp.
- A fresh UUID generated per attempt.

If A and B use two different keys simply because the leader changed, the target system may treat them as two valid issuances. Conversely, a UUID generated once, persisted durably with the intent, and reused across all attempts can be a valid key.

For periodic tasks, use a business period with an explicit time zone, such as `tenant-42:monthly-close:2026-11`; do not take each Pod's current time to generate a different period on retry.

### 4.2. Same key must correspond to same content

The receiver must store the key, the content or a content fingerprint, and the processed result:

```text
operation_key -> canonical_payload, result
```

Processing rules:

1. Key absent: execute and persist the result in the same transaction as business changes.
2. Key present, same content: return the stored result.
3. Key present, different content: report conflict; do not silently accept a new amount.

If hashing, canonicalize content first: property order, currency units, number formatting, defaults, and schema version. Do not hash arbitrary JSON strings and assume two different strings always represent two different intents.

A unique key in the database is the final barrier against two requests both seeing "does not exist yet." A `SELECT` followed by a write in two separate transactions does not provide atomicity.

### 4.3. Choose key retention according to replay capability

Retain keys at least across the entire timeframe in which the same intent can return: automatic retries, replayed messages, backup restores, reconciliation, and manual operations.

If you purge keys after one day while replaying data after one month, the deduplication layer loses effect. For invariants such as "each tenant has only one invoice with this ID," keep a unique constraint on the business data itself as well.

Provider contracts may have specific lifetimes and rules. For example, Stripe API v1 allows pruning keys after they have existed for at least 24 hours and checks parameter consistency. Do not assume every payment API behaves identically. [Source: Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

## 5. Fencing must be enforced where side effects are accepted

### 5.1. Epoch represents a write-authority session

A fencing token is typically an incrementing sequence number called an epoch:

```text
Session A: epoch = 41
Session B: epoch = 42
```

Once the target system has activated epoch 42, it must reject requests carrying epoch 41, even if A is still running.

Two common checking styles:

- **Store the highest token seen:** reject tokens lower than the stored watermark; tokens equal to the watermark remain valid for multiple commands in the same session.
- **Activate a single current session:** record the current epoch and holder first, then accept only requests matching that session.

This lesson uses the second style. The new-session activation step and business write transactions contend on the same row in PostgreSQL, establishing a clear ordering.

The cutoff point must be stated precisely: fencing blocks the old session **after the new-session activation step has committed at the target system**. It does not retroactively undo a side effect accepted prior to that cutoff.

### 5.2. Tokens must come from an authoritative source

A proper token-issuing system must ensure:

1. Write authority is granted in a consistent order per resource scope.
2. Tokens are bound to the exact grant and never reused for another session.
3. An old session cannot obtain a new token on its own to bypass the fence.
4. The receiver verifies token and holder against trustworthy state.
5. Data restoration or resource recreation does not make old tokens valid again.

You cannot patch a leader election callback by adding an arbitrary `SELECT nextval(...)` and treat it as a complete fencing protocol. An old callback can be delayed, run after a new callback, and draw a higher number. A sequence only orders draws; it does not prove leadership grant order.

There are two practical design approaches:

- Use a coordinator with a grant protocol issuing incrementing tokens bound to that grant.
- Place business write authority inside the database or a durable coordination service; Kubernetes election picks the Pod proposing to run, while that authority decides which session is actually permitted to write.

If choosing the second approach, acknowledge that the write-authority decision point sits at the business authority. Reading a Kubernetes Lease and updating PostgreSQL does not automatically form an atomic distributed transaction.

The example in this lesson **assumes epoch issuance and activation are performed by a trusted coordinator**. The epoch-switching commands in the hands-on section simulate the coordinator via an administrative session; they are not snippets for every Pod to run on its own upon receiving an event.

### 5.3. Values you should not turn into fencing tokens on your own

- Pod UID identifies a Pod but does not represent session ordering.
- Machine clocks and timestamps are not a consistent authority issuer.
- `holderIdentity` identifies a holder, not an incrementing epoch.
- `leaseTransitions` does not guarantee token lifecycle across Lease deletion and recreation.
- `metadata.resourceVersion` is an opaque value per Kubernetes' contract; do not parse it as a number to build a fencing protocol for data outside Kubernetes. [Source: Kubernetes ObjectMeta](https://kubernetes.io/docs/reference/kubernetes-api/definitions/object-meta-v1-meta/).

Passing a value merely in a header such as `X-Fencing-Token` creates no protection. The receiver must validate and accept the side effect atomically. With multiple target systems, identify which system enforces which fence.

## 6. PostgreSQL example: writing invoice and outbox in one transaction

### 6.1. Scope and assumptions

The example uses PostgreSQL 17+, with PostgreSQL 17-compatible syntax. Each tenant has a scope `invoice:<tenant>`. All invoice-issuance operations for the tenant must go through the same fence-checked write path.

This is a runnable example in a lab database. It illustrates the **enforcement** of idempotency and fencing; production authority issuance must satisfy the contract in section 5.

Data tables:

```sql
CREATE TABLE billing_writer (
    scope  text PRIMARY KEY,
    epoch  bigint NOT NULL CHECK (epoch > 0),
    holder text NOT NULL
);

CREATE TABLE billing_invoice (
    tenant_id  text NOT NULL,
    invoice_id text NOT NULL,
    amount     numeric(18, 2) NOT NULL CHECK (amount > 0),
    currency   text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    PRIMARY KEY (tenant_id, invoice_id)
);

CREATE TABLE billing_operation (
    scope         text NOT NULL,
    operation_key text NOT NULL,
    payload       jsonb NOT NULL,
    result        jsonb NOT NULL,
    PRIMARY KEY (scope, operation_key)
);

CREATE TABLE billing_outbox (
    event_id      text PRIMARY KEY,
    scope         text NOT NULL,
    operation_key text NOT NULL,
    payload       jsonb NOT NULL,
    state         text NOT NULL DEFAULT 'PENDING'
                  CHECK (state IN ('PENDING', 'SENDING', 'SENT', 'UNKNOWN')),
    created_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (scope, operation_key)
);
```

The `billing_writer` row must not be auto-created inside the request-processing path. A missing row, wrong holder, or wrong epoch must all halt the write.

In the lab, the coordinator grants the initial session:

```sql
INSERT INTO billing_writer (scope, epoch, holder)
VALUES ('invoice:tenant-42', 41, 'pod-a-session-1');
```

### 6.2. Atomic write function

The function below builds the key from business identifiers, matches payload on retry, inserts the invoice, and inserts the outbox event. It makes no HTTP calls.

```sql
CREATE OR REPLACE FUNCTION record_invoice(
    p_epoch      bigint,
    p_holder     text,
    p_tenant     text,
    p_invoice    text,
    p_amount     numeric,
    p_currency   text
) RETURNS jsonb
LANGUAGE plpgsql
AS $$
DECLARE
    v_scope   text;
    v_key     text;
    v_payload jsonb;
    v_result  jsonb;
    v_writer  billing_writer%ROWTYPE;
    v_old     billing_operation%ROWTYPE;
BEGIN
    IF p_epoch IS NULL OR p_epoch <= 0
       OR p_holder IS NULL OR p_holder = ''
       OR p_tenant IS NULL OR p_tenant !~ '^[A-Za-z0-9_-]+$'
       OR p_invoice IS NULL OR p_invoice !~ '^[A-Za-z0-9_-]+$'
       OR p_amount IS NULL OR p_amount <= 0
       OR p_amount <> round(p_amount, 2)
       OR p_currency IS NULL OR p_currency !~ '^[A-Z]{3}$' THEN
        RAISE EXCEPTION 'INVALID_COMMAND';
    END IF;

    v_scope := 'invoice:' || p_tenant;
    v_key := 'issue-invoice:v1:' || p_tenant || ':' || p_invoice;
    v_payload := jsonb_build_object(
        'version', 1,
        'tenantId', p_tenant,
        'invoiceId', p_invoice,
        'amount', p_amount,
        'currency', p_currency
    );

    SELECT * INTO v_writer
    FROM billing_writer
    WHERE scope = v_scope
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'MISSING_FENCE';
    END IF;

    IF v_writer.epoch <> p_epoch OR v_writer.holder <> p_holder THEN
        RAISE EXCEPTION 'STALE_WRITER';
    END IF;

    SELECT * INTO v_old
    FROM billing_operation
    WHERE scope = v_scope AND operation_key = v_key;

    IF FOUND THEN
        IF v_old.payload IS DISTINCT FROM v_payload THEN
            RAISE EXCEPTION 'IDEMPOTENCY_CONFLICT';
        END IF;
        RETURN v_old.result;
    END IF;

    INSERT INTO billing_invoice (
        tenant_id, invoice_id, amount, currency
    ) VALUES (
        p_tenant, p_invoice, p_amount, p_currency
    );

    v_result := jsonb_build_object(
        'status', 'RECORDED',
        'invoiceId', p_invoice,
        'operationKey', v_key
    );

    INSERT INTO billing_operation (
        scope, operation_key, payload, result
    ) VALUES (
        v_scope, v_key, v_payload, v_result
    );

    INSERT INTO billing_outbox (
        event_id, scope, operation_key, payload
    ) VALUES (
        v_key, v_scope, v_key, v_payload
    );

    RETURN v_result;
END;
$$;
```

`RECORDED` means the intent was durably persisted, not yet that the provider has issued the invoice. Status names should reflect this boundary accurately.

The `FOR UPDATE` row lock serializes epoch transitions and business writes. PostgreSQL holds the row lock until the transaction ends. Do not split fence reading into a separate transaction before writing the invoice. [Source: PostgreSQL 17 — Explicit Locking](https://www.postgresql.org/docs/17/explicit-locking.html).

Because every request in the same scope locks the fence row first, two concurrent requests for the same tenant are serialized at this point. Invoice and operation primary keys must still be kept to protect business invariants. Switching scope to per-partition can increase throughput, provided token issuance scope, lock scope, and every write path change in lockstep.

Any exception inside the function must fail the calling transaction. Do not catch the error and commit earlier writes. For high-traffic tenants, measure lock hold times, bound transaction durations, and enforce consistent lock ordering when an operation touches multiple scopes.

### 6.3. Activating the next session

Suppose the coordinator granted session 42 to B. A trusted coordination session runs:

```sql
BEGIN;

UPDATE billing_writer
SET epoch = 42, holder = 'pod-b-session-1'
WHERE scope = 'invoice:tenant-42'
  AND epoch = 41
  AND holder = 'pod-a-session-1';

-- Must verify exactly one row was updated.
-- If 0: ROLLBACK and re-read state; do not force overwrite.
COMMIT;
```

In production, the coordinator's API must check the updated row count and commit before allowing B to run. Only the coordinator may update epoch and holder; workers must never be permitted to bump their own epoch or read a current token and impersonate the new session.

Two contention cases have clear outcomes:

- A locked the row first: A's short transaction can commit; B's activation step waits and commits afterward.
- B activated and committed first: A reads epoch 42 and fails with `STALE_WRITER`.

Thus, an old transaction ordered before the cutoff can finish. Past the cutoff, transactions from the old session are rejected. There is no promise that every statement from A stops at the exact instant B is elected by Kubernetes.

In the lab, the same learner may use administrative privileges to create tables and switch sessions. In production, the write path should be encapsulated and permissioned so no application account bypasses the check. The `p_holder` parameter is validation data, not caller authentication.

### 6.4. Calling from Spring

A Spring service can invoke the function via JDBC inside a transaction:

```java
@Service
public class InvoiceWriter {
    private final JdbcTemplate jdbc;

    public InvoiceWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public String record(
            long epoch, String holder,
            String tenantId, String invoiceId,
            BigDecimal amount, String currency) {
        return jdbc.queryForObject(
            "select record_invoice(?, ?, ?, ?, ?, ?)::text",
            String.class,
            epoch, holder, tenantId, invoiceId, amount, currency
        );
    }
}
```

The example requires configured Spring JDBC, transaction manager, and PostgreSQL driver. Annotations and types are imported from Spring and Java accordingly. Invoke the service through the Spring bean so transaction management applies; do not rely on self-invocation to start a new transaction.

Each created task must hold an **immutable snapshot of the session**: scope, epoch, and holder. If an in-flight task from A reads a new epoch from a global variable, it might attach the new session's token to old work. When work needs to resume, the new session must re-read durable data and decide retries using the same business key.

## 7. Integrating with Spring Cloud Kubernetes leader lifecycle

On the Spring Cloud Kubernetes 3.3 branch with the ConfigMap-based Fabric8 mechanism, the application receives `OnGrantedEvent` and `OnRevokedEvent`. Another implementation branch may use different event types and lock resources; select documentation matching the project's dependencies. [Source: Spring Cloud Kubernetes 3.3 — Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Integration flow at the design level:

```text
Leadership granted
  -> create local generation for this grant
  -> request coordinator to issue/activate write session
  -> confirm activation committed and generation has not been revoked
  -> run scheduler using that session snapshot

Leadership revoked
  -> mark old generation inactive
  -> stop accepting new work
  -> cancel scheduler and request running tasks to stop
  -> rely on receiver-side fencing and idempotency as final barrier
```

This is architectural pseudocode, not built-in Spring Cloud Kubernetes APIs. In particular, the coordinator must not be implemented with callbacks invoking an arbitrary sequence as warned in section 5.

If activation is in progress and a revoke arrives before activation returns, the late activation result must not restart the scheduler for the revoked generation. If yielding an issued session is required, revoke only that exact epoch/holder; do not accidentally delete the next session.

Cancelling a `Future`, interrupting a thread, or setting a stop flag reduces wasted work, but does not guarantee rollback of an HTTP request already received by another system. Shutdown should have a deadline; transactions and individual requests must also have appropriate timeouts.

If PostgreSQL is unreachable or the coordinator cannot verify the session, stop emitting new side effects. Do not use a cached token as a way to bypass checks. Transient errors may retry per policy, but `STALE_WRITER` must stop the old session and return to the coordination flow.

## 8. Outbox protects intent, receiver protects side effects

### 8.1. The gap when combining DB writes and HTTP calls

Both naive orderings have failure windows:

```text
Call provider succeeds -> Pod crashes -> DB not written yet
DB write succeeds -> Pod crashes -> provider not called yet
```

Keeping a PostgreSQL transaction open during an HTTP call does not make the provider a participant in that transaction. That approach also prolongs fence lock hold times and impedes handover.

In the example, invoice, operation, and outbox commit together. A dispatcher reads the outbox to send afterward. Dispatchers can be a separate worker pool; a leader is not necessarily needed if claiming and retry mechanisms are correct.

### 8.2. Using the same key at the target system

Illustrative request for an API supporting idempotency keys:

```http
POST /invoices
Idempotency-Key: issue-invoice:v1:tenant-42:INV-001
Content-Type: application/json

{"tenantId":"tenant-42","invoiceId":"INV-001","amount":125000,"currency":"VND"}
```

Endpoint name and header in the example are a hypothetical contract. Apply only when the target API truly supports them and provides clear documentation.

The dispatcher flow must handle at least:

1. Claim records via an atomic mechanism, with a lease timeout or recovery capability when a worker dies.
2. Send the stored payload, keeping `event_id` and business key identical across all attempts.
3. Confirmed success: mark `SENT`.
4. Timeout after sending: treat the outcome as potentially having occurred; persist a status requiring verification or retry per the idempotency contract.
5. Worker dies after target succeeded but before saving `SENT`: subsequent attempt still uses the same key.

The `SENDING` and `UNKNOWN` statuses in the schema represent lifecycle states, yet merely adding a status column does not create a safe claiming mechanism. Design claim ownership, claim lease duration, and conditional updates separately so an old attempt cannot overwrite a newer attempt's outcome.

If the receiver is an internal service, store an inbox with a unique key on `event_id` and commit the inbox alongside business changes. An in-RAM "message received" flag does not survive restarts.

### 8.3. When fencing is needed for HTTP

Idempotency at the provider prevents issuing the same invoice twice; it does not block a different invoice created by an old leader.

There are two ways to place the boundary:

- All intents are accepted via a fenced transaction in the DB; the dispatcher sends only committed intents. A valid intent from before handover may then still be sent after handover.
- The target API also checks session or version atomically if business rules require rejecting stale commands at the exact moment of execution at the target.

Do not pass the old producer's epoch and assume every old outbox entry must be cancelled. A committed outbox row may be valid work that should finish. If business rules genuinely require revoking old intents, there must be a cancellation/version state and validation rules at the execution point.

When a provider does not support idempotency or lookup by reference ID, you cannot conclude a timeout means failure and resend unconditionally. Place it in an indeterminate state, reconcile, or intervene via business procedures. DB-level fencing cannot undo side effects that have already occurred at the provider.

## 9. Hands-on fault tests and expected observations

The operations below are for the lab database where the schema and function from section 6 were created. Each error case should run in its own transaction; after an exception, roll back before running the next case.

### 9.1. Resending the same intent

In session A, call the same command twice:

```sql
SELECT record_invoice(
    41, 'pod-a-session-1',
    'tenant-42', 'INV-001', 125000, 'VND'
);

SELECT record_invoice(
    41, 'pod-a-session-1',
    'tenant-42', 'INV-001', 125000, 'VND'
);

SELECT count(*) FROM billing_invoice
WHERE tenant_id = 'tenant-42' AND invoice_id = 'INV-001';

SELECT count(*) FROM billing_outbox
WHERE event_id = 'issue-invoice:v1:tenant-42:INV-001';
```

Expected: both calls return the same result, and each count query returns `1`. With the same key but changing the amount to `126000`, it must raise `IDEMPOTENCY_CONFLICT` with no extra invoice or outbox row.

### 9.2. Old leader sends a new command

Run the epoch 42 activation step from section 6.3, then test:

```sql
-- A is stale, even if this is a brand-new invoice.
SELECT record_invoice(
    41, 'pod-a-session-1',
    'tenant-42', 'INV-002', 200000, 'VND'
);
-- Expected: STALE_WRITER.

SELECT record_invoice(
    42, 'pod-b-session-1',
    'tenant-42', 'INV-002', 200000, 'VND'
);
-- Expected: RECORDED.
```

B can retry `INV-001` with the same payload to receive the result A committed. A retrying `INV-001` with epoch 41 is still rejected because the function checks the fence first. That is the protocol choice here: only valid sessions may call the write path; if old results need querying, provide a separate authenticated read API.

### 9.3. Observing contention with two DB sessions

In the first session, using active valid session B:

```sql
BEGIN;
SELECT record_invoice(
    42, 'pod-b-session-1',
    'tenant-42', 'INV-003', 300000, 'VND'
);
-- Do not COMMIT yet.
```

In the second session, simulate the coordinator activating session 43:

```sql
BEGIN;
UPDATE billing_writer
SET epoch = 43, holder = 'pod-c-session-1'
WHERE scope = 'invoice:tenant-42'
  AND epoch = 42
  AND holder = 'pod-b-session-1';
-- This UPDATE waits for the first session to finish.
```

Commit the first session, verify the second session updates exactly one row, and then commit. Afterward, new write commands from epoch 42 must fail. The experiment shows the cutoff sits at the activation transaction, not in a JVM leader flag.

### 9.4. Faults to include in system testing

| Scenario | Invariant to verify |
| --- | --- |
| Stop Pod after commit but before returning response | Retry creates no extra invoice or outbox row |
| Two requests with same key run concurrently | Only one business outcome is created |
| Leadership revoked while task is waiting | Old task does not borrow new token; receiver blocks past activation |
| API server lost while DB remains reachable | Old session cannot write past the switched fence |
| Dispatcher dies after target receives request | Redelivery uses same key; do not assume side effect did not happen |
| DB restore or election resource delete/recreate | Old tokens are not resurrected; procedure exists to invalidate old workers and requests |
| Provider key retention window expires | Reconcile before replaying outside protection window |

Do not just check the log "B became leader." Key evidence consists of record counts, receiver outcomes, rejected operations, and recovery from indeterminate states.

## 10. Operating alongside ConfigMap, Secret, RBAC, and health

Retry config, batch sizes, and timeouts can come from ConfigMaps; connection credentials can come from Secrets. When using Configuration Watcher or refresh mechanisms, do not reset durable epochs and do not regenerate idempotency keys for existing intents.

RBAC allows the application to access required election resources; it does not replace PostgreSQL write permissions or authentication to the target API. Choose permissions matching the ConfigMap or Lease implementation, namespace, and resource scope. Accounts updating fences, accounts writing business data, and dispatchers need permissions matching their actual roles.

Monitor these signals:

- Leader switch count and latency from election to activation.
- Requests rejected due to stale writer.
- Idempotency cache hits and payload conflicts.
- Fence row wait times, transaction timeouts, and deadlocks.
- Outbox lag, indeterminate intent count, and reconciliation time.

Logs can carry scope, epoch, session ID, and operation key for investigation. Avoid placing invoice IDs or operation keys in metric labels with unbounded cardinality. Do not log Secrets, credentials, or sensitive payloads.

Followers can still be healthy and serve HTTP. Do not fail liveness merely because a Pod is not yet leader; that can cause pointless restart loops. Readiness reflects ability to receive traffic for serving roles, not proof that a background task is permitted to write. An endpoint reporting "leader=true" also does not substitute for fence verification at the target.

Enable only the Spring Cloud Kubernetes features truly needed. If the problem is solved with a queue and idempotent consumers, a leader may not be needed for dispatchers. If services call each other via Kubernetes Service DNS, adding `DiscoveryClient` or Spring Cloud LoadBalancer adds no deduplication guarantees for write operations.

## 11. Criteria for evaluating a complete design

Before using for critical side effects, you must be able to answer:

1. How is business intent identified, and does it stay unchanged across Pod changes, retries, and replays?
2. Which component issues epochs, and why can an old callback not acquire new authority?
3. Where does the receiver validate authority and record the side effect within the same atomic boundary?
4. At which commit step does the session-handoff cutoff sit?
5. If a request reached the provider but the response was lost, how does the system recover?
6. Does idempotency expiration or backup restoration break guarantees?
7. Which write path could bypass the fence, unique constraint, or inbox?

The goal is a system with clear authority ordering, consistent recognition of the same business intent, and recoverability from indeterminate outcomes. Leader election reduces the number of coordinators; idempotency, fencing, and transactions are what protect the changes users actually care about.
