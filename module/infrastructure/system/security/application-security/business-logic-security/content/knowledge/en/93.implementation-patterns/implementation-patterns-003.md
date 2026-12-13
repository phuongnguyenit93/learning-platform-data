# Command Handler Pattern

Within the **Implementation Patterns** chapter, the command handler pattern structures each business state-change intent into an explicit processing flow. For business logic security, the primary value of this pattern is making visible where permissions are checked, where state invariants are enforced, and the boundary across which a change is allowed to commit.

A well-designed handler answers: **who is allowed to perform which action, on which object, in which state, and with what guarantees when a request is retried or executed concurrently?**

This lesson uses a refund request example. It is a technical model illustrating how to protect business rules, not a complete specification of a specific product's refund policy.

## 1. What Problem Does a Command Handler Solve?

Suppose refund logic is currently spread across multiple places:

- A controller checks transaction ownership.
- A service checks the remaining refundable amount.
- A batch import invokes the repository directly.
- A consumer receives a message and calls the payment provider API.
- A retry path creates another request without knowing whether the previous attempt committed.

Each piece may look correct in isolation, yet the system as a whole still has paths that bypass authorization, exceed limits, or issue duplicate refunds.

A command handler consolidates orchestration of **one state-changing use case** behind an explicit application boundary:

```text
RequestRefundCommand
        ↓
RequestRefundHandler
        ↓
Authorization + authoritative state + invariants + transaction
        ↓
Committed business outcome
```

The handler does not need to contain every algorithm itself. It coordinates policies, domain objects, and persistence so steps execute in a valid order.

### Commands, Handlers, and Events Differ

| Concept | Meaning | Example |
|---|---|---|
| Command | An intent asking the system to perform work; may be rejected | `RequestRefund` |
| Handler | Component processing that intent under active rules | `RequestRefundHandler` |
| Domain event | A business occurrence recorded within a defined boundary | `RefundRequested` |
| Query | A request to read existing state | `GetRefundStatus` |

`RefundRequested` means the request was accepted and recorded; it does not mean the payment provider has already completed the refund.

A command handler may return a receipt such as an ID and status. This lesson uses "command" in the sense of an application use case; it does not mechanically apply method-level Command–Query Separation's “commands return void” rule. [Reference: Martin Fowler on Command–Query Separation](https://martinfowler.com/bliki/CommandQuerySeparation.html).

### Full CQRS Is Not Required

Command handlers work cleanly in a monolithic Spring application using synchronous calls and a single database for reads and writes. You do not need a message broker, command bus, event sourcing, or separate read/write databases.

CQRS refers to separating update and read models. It relates to command naming conventions but is a broader architectural decision. [Source: Martin Fowler — CQRS](https://martinfowler.com/bliki/CQRS.html).

## 2. Define Invariants Before Writing the Handler

Suppose a payment tracks totals in the smallest currency unit defined by the application:

```text
capturedMinor       = captured amount
refundedMinor       = successfully refunded amount
refundReservedMinor = amount currently reserved for pending requests
```

Conditions that must always hold:

```text
capturedMinor >= 0
refundedMinor >= 0
refundReservedMinor >= 0

refundedMinor + refundReservedMinor <= capturedMinor
```

Amount still available to accept new refund requests:

```text
available = capturedMinor - refundedMinor - refundReservedMinor
```

The **reserved** portion must be included. Subtracting only completed refunds lets two in-flight requests consume the same remaining budget simultaneously.

For example, a payment captured 1,000 units, refunded 200, and currently reserves 500. A new request for 400 must be rejected because only 300 remains available, even though 800 units have not yet been refunded.

Use-case conditions:

| Group | Condition |
|---|---|
| Identity | Actor and tenant originate from a trustworthy authentication mechanism |
| Action permission | Holds `refund:request` authority |
| Object permission | Is the payment owner or holds an explicitly granted special permission |
| Data scope | Payment belongs to the actor's exact tenant |
| State | Payment is in a state allowing refunds under this model |
| Data | Positive amount in the payment's exact currency |
| Limit | Amount does not exceed the remaining reservable balance |
| Replay | Same idempotency key and payload do not create a new request |
| Concurrency | Concurrent commands cannot consume the same slice of the limit |

These conditions are an illustrative design. If a product requires dual approval, expiration deadlines, business evidence, or daily caps, those must be added to invariants/policies and matching consistency mechanisms.

## 3. Responsibility Boundaries

```mermaid
flowchart LR
    A["HTTP / import / consumer"] --> B["Adapter: authenticate and map input"]
    B --> C["Command handler"]
    C --> P["Policy: action and object authorization"]
    C --> D["Domain: invariants and state transitions"]
    C --> R["Persistence ports"]
    R --> DB[("Database")]
    DB --> O["Outbox worker"]
    O --> X["Payment provider"]
```

| Component | Should Do | Sign of Boundary Violation |
|---|---|---|
| Adapter | Validate structure, authenticate, construct command, map errors | Mutates reserved amounts directly in the database |
| Handler | Orchestrate the use case and transaction | Contains all formulas, all policies, and external API calls |
| Policy | Decide actor permissions for action/object | Trusts client-asserted roles or owner flags |
| Domain | Enforce invariants, produce valid new state | Exposes public setters that break invariants |
| Repository/store | Access scoped data with proper concurrency | Crosses tenants or silently swallows write errors |
| Outbox worker | Communicate externally using a retryable protocol | Treats successful message publish as completed refund |

One handler typically serves one command type. It can update multiple tables in the same database when those changes belong to a single atomic operation.

There is no need for a separate handler per SQL statement. The “request refund” action spans reserving capacity, creating the request, and writing the event; splitting them into three independent commands can leave partial state behind.

## 4. Commands Hold Only Data the Client Is Allowed to Decide

Examples use Java 17 or later. Public types are shown individually; in practice, each type belongs in its own file and package.

```java
import java.util.Objects;
import java.util.UUID;

public record RequestRefundCommand(
        UUID paymentId,
        long amountMinor,
        String idempotencyKey) {

    public RequestRefundCommand {
        Objects.requireNonNull(paymentId, "paymentId");
        Objects.requireNonNull(idempotencyKey, "idempotencyKey");

        if (amountMinor <= 0) {
            throw new IllegalArgumentException("amountMinor must be positive");
        }
        if (idempotencyKey.isBlank() || idempotencyKey.length() > 128) {
            throw new IllegalArgumentException("Invalid idempotency key");
        }
    }
}
```

The 128-character limit is an example choice, not a mandatory standard for every API. Adapters also need request size limits and type validation before building commands.

Commands must not contain:

- `actorId`, `tenantId`, or roles to self-assert permissions.
- Captured/refunded totals for the server to trust as baseline.
- `refundStatus = SUCCEEDED`.
- An override currency substituting for the payment's currency.
- Flags like `skipValidation`, `isAdmin`, or `force` lacking dedicated authorization policies.

In this example, the client chooses the requested amount, while the server decides whether that amount is valid. Currency rules and storage units must be enforced uniformly on the server; never represent money as `double` and compare with equality.

Hidden or disabled fields in the UI remain untrusted inputs. The server must validate ownership and business data on every request. [Source: OWASP — Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 5. Identity and Policy Stay Outside the Payload

A minimal actor model:

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public record Actor(
        UUID userId,
        UUID tenantId,
        Set<String> authorities) {

    public Actor {
        Objects.requireNonNull(userId, "userId");
        Objects.requireNonNull(tenantId, "tenantId");
        authorities = Set.copyOf(authorities);
    }

    public boolean has(String authority) {
        return authorities.contains(authority);
    }
}
```

```java
public interface CurrentActor {
    Actor require();
}
```

`CurrentActor` is a port retrieving verified identity from the runtime environment, such as a security context. Implementations must reject missing valid identities; never synthesize a superuser actor just to make an internal call path work.

Use exceptions with fixed error codes:

```java
public class CommandRejected extends RuntimeException {

    public enum Code {
        FORBIDDEN,
        RESOURCE_NOT_ACCESSIBLE,
        INVALID_AMOUNT,
        INVALID_STATE,
        REFUND_LIMIT_EXCEEDED,
        IDEMPOTENCY_CONFLICT
    }

    private final Code code;

    public CommandRejected(Code code) {
        super(code.name());
        this.code = code;
    }

    public Code code() {
        return code;
    }
}
```

Policy for the example:

```java
public class RefundAuthorization {

    public void requireAction(Actor actor) {
        if (!actor.has("refund:request")) {
            throw new CommandRejected(CommandRejected.Code.FORBIDDEN);
        }
    }

    public void requireObject(Actor actor, Payment payment) {
        boolean sameTenant = actor.tenantId().equals(payment.tenantId());
        boolean owner = actor.userId().equals(payment.customerId());
        boolean canRequestForOthers = actor.has("refund:request:any");

        if (!sameTenant || (!owner && !canRequestForOthers)) {
            throw new CommandRejected(CommandRejected.Code.FORBIDDEN);
        }
    }
}
```

The `refund:request:any` authority only broadens subject scope within the same tenant. It does not permit crossing tenants, bypassing states, or exceeding captured amounts. Users holding that special permission must still hold `refund:request` under this example's contract.

OWASP recommends denying by default and checking permissions on every request rather than relying merely on authentication. [Source: Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

If permissions must be revocable immediately, an authority set cached inside an old token may be insufficient. Design live permission queries or an appropriate invalidation mechanism. Permissions derived from concurrently mutable data also require proper consistency, not just a pre-transaction read.

## 6. Domain Protects Limits With a Valid Transition

This example uses an immutable domain object to make clear that new state is produced only through validated behavior. This is not a JPA entity.

```java
import java.util.Currency;
import java.util.Objects;
import java.util.UUID;

public record Payment(
        UUID id,
        UUID tenantId,
        UUID customerId,
        Currency currency,
        State state,
        long capturedMinor,
        long refundedMinor,
        long refundReservedMinor) {

    public enum State {
        AUTHORIZED, CAPTURED, CANCELLED
    }

    public Payment {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(state, "state");

        if (capturedMinor < 0
                || refundedMinor < 0
                || refundReservedMinor < 0
                || refundedMinor > capturedMinor
                || refundReservedMinor > capturedMinor - refundedMinor) {
            throw new IllegalArgumentException("Invalid refund totals");
        }
    }

    public Payment reserveRefund(long amountMinor) {
        if (amountMinor <= 0) {
            throw new CommandRejected(CommandRejected.Code.INVALID_AMOUNT);
        }
        if (state != State.CAPTURED) {
            throw new CommandRejected(CommandRejected.Code.INVALID_STATE);
        }

        long available = capturedMinor - refundedMinor - refundReservedMinor;
        if (amountMinor > available) {
            throw new CommandRejected(
                    CommandRejected.Code.REFUND_LIMIT_EXCEEDED);
        }

        return new Payment(
                id, tenantId, customerId, currency, state,
                capturedMinor, refundedMinor,
                refundReservedMinor + amountMinor);
    }
}
```

The constructor validates totals using subtraction to avoid adding two large numbers before checking the upper bound. Once `amountMinor <= available` passes, the increased reservation cannot exceed `capturedMinor - refundedMinor`.

The two validation layers serve distinct purposes:

- The command constructor rejects malformed inputs.
- Domain behavior continues protecting invariants when invoked from another path.

The domain object does not read HTTP requests, parse roles from JSON, or call payment APIs. It defines valid transitions on data loaded by the handler.

Immutability of Java objects does not eliminate database race conditions. Two handlers can still read the same snapshot unless the persistence layer protects read–write concurrency.

## 7. Ports Must Have Explicit Transaction Contracts

Before writing the handler, define the semantics of the persistence ports. The interfaces below are contracts requiring real implementations; on their own they do not provide locking or idempotency.

### Payments and Refund Requests

```java
import java.util.Optional;
import java.util.UUID;

public interface PaymentStore {
    Optional<Payment> findForUpdate(UUID tenantId, UUID paymentId);
    void save(Payment payment);
}
```

Contract in this example:

- `findForUpdate` loads only a payment matching the tenant and holds a write lock on the record within the current transaction.
- `save` updates the exact loaded payment without using an independent connection/transaction.
- Other handlers modifying refund totals must lock the same record or follow an equivalent protocol.

```java
public enum RefundStatus {
    REQUESTED,
    PROCESSING,
    SUCCEEDED,
    FAILED_FINAL,
    RECONCILIATION_REQUIRED
}
```

```java
import java.time.Instant;
import java.util.UUID;

public record RefundRequest(
        UUID id,
        UUID tenantId,
        UUID paymentId,
        UUID requestedBy,
        long amountMinor,
        String currency,
        RefundStatus status,
        Instant requestedAt) {
}
```

```java
public interface RefundStore {
    void insert(RefundRequest request);
}
```

### Results and Idempotency

```java
import java.util.UUID;

public record RefundRequestResult(UUID refundId, RefundStatus status) {
}
```

```java
import java.util.UUID;

public record CommandKey(
        UUID tenantId,
        UUID actorId,
        String commandType,
        String key) {
}
```

```java
import java.util.UUID;

public record RefundPayload(UUID paymentId, long amountMinor) {
}
```

```java
import java.util.Optional;

public interface RefundDedupStore {
    Optional<RefundRequestResult> beginOrReplay(
            CommandKey key, RefundPayload payload);

    void complete(CommandKey key, RefundRequestResult result);
}
```

Contract for `beginOrReplay`:

1. Claiming a key must be atomic, backed by a unique constraint over the full key scope.
2. If the current transaction claims a new key, return `Optional.empty()`.
3. If the key already completed with the same payload, return the stored result.
4. If the key exists with a different payload, throw `IDEMPOTENCY_CONFLICT`.
5. The new key record and the `complete` result participate in the business transaction.
6. Competing requests must wait, retry the transaction, or receive a transient error per contract; never treat “in progress” as having claimed a new key.

This example stores structured payload fields rather than just a hash string. If an implementation uses hashing, it needs a canonical payload representation and a stable schema version. Never hash raw JSON directly if field ordering or numeric formatting could yield different hashes for the same logical payload.

### Outbox and Audit

```java
import java.time.Instant;
import java.util.UUID;

public record RefundRequested(
        UUID eventId,
        UUID refundId,
        UUID tenantId,
        UUID paymentId,
        long amountMinor,
        String currency,
        Instant occurredAt) {
}
```

```java
public interface OutboxStore {
    void append(RefundRequested event);
}
```

```java
import java.time.Instant;
import java.util.UUID;

public interface RefundAudit {
    void recordRequested(
            Actor actor, UUID refundId, UUID paymentId, Instant occurredAt);
}
```

`append` only writes to the outbox table inside the current transaction. It does not mean the message has been published to a broker. In this example, `recordRequested` writes success audits to the same database/transaction rather than calling an external service that could cause dual writes.

## 8. A Handler Orchestrating Request Intake

A generic interface is optional but useful when handlers follow uniform conventions:

```java
public interface CommandHandler<C, R> {
    R handle(C command);
}
```

There is no need for deep inheritance hierarchies or reflective dispatchers just to use this pattern. Controllers can inject and invoke concrete handlers directly.

Illustrative handler:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RequestRefundHandler
        implements CommandHandler<RequestRefundCommand, RefundRequestResult> {

    private final CurrentActor currentActor;
    private final RefundAuthorization authorization;
    private final PaymentStore payments;
    private final RefundStore refunds;
    private final RefundDedupStore dedup;
    private final OutboxStore outbox;
    private final RefundAudit audit;
    private final Clock clock;

    public RequestRefundHandler(
            CurrentActor currentActor,
            RefundAuthorization authorization,
            PaymentStore payments,
            RefundStore refunds,
            RefundDedupStore dedup,
            OutboxStore outbox,
            RefundAudit audit,
            Clock clock) {
        this.currentActor = currentActor;
        this.authorization = authorization;
        this.payments = payments;
        this.refunds = refunds;
        this.dedup = dedup;
        this.outbox = outbox;
        this.audit = audit;
        this.clock = clock;
    }

    @Override
    @Transactional
    public RefundRequestResult handle(RequestRefundCommand command) {
        Actor actor = currentActor.require();
        authorization.requireAction(actor);

        Payment payment = payments.findForUpdate(
                        actor.tenantId(), command.paymentId())
                .orElseThrow(() -> new CommandRejected(
                        CommandRejected.Code.RESOURCE_NOT_ACCESSIBLE));

        authorization.requireObject(actor, payment);

        CommandKey key = new CommandKey(
                actor.tenantId(), actor.userId(),
                "RequestRefund:v1", command.idempotencyKey());

        RefundPayload payload = new RefundPayload(
                command.paymentId(), command.amountMinor());

        Optional<RefundRequestResult> replay =
                dedup.beginOrReplay(key, payload);
        if (replay.isPresent()) {
            return replay.get();
        }

        Payment updated = payment.reserveRefund(command.amountMinor());
        UUID refundId = UUID.randomUUID();
        Instant now = clock.instant();
        String currency = payment.currency().getCurrencyCode();

        refunds.insert(new RefundRequest(
                refundId, actor.tenantId(), payment.id(), actor.userId(),
                command.amountMinor(), currency,
                RefundStatus.REQUESTED, now));

        payments.save(updated);

        outbox.append(new RefundRequested(
                UUID.randomUUID(), refundId, actor.tenantId(), payment.id(),
                command.amountMinor(), currency, now));

        audit.recordRequested(actor, refundId, payment.id(), now);

        RefundRequestResult result =
                new RefundRequestResult(refundId, RefundStatus.REQUESTED);
        dedup.complete(key, result);
        return result;
    }
}
```

Key ordering properties in this sequence:

- Action permission is checked before loading the payment.
- The payment is looked up by tenant and locked before computing available capacity.
- Payment-level permission is verified before returning any replay result.
- Replay runs before reserving additional capacity, preventing re-execution of initial mutations.
- The new result, request, reservation, audit, and outbox either all commit or all roll back together.

The replay result is the **original receipt**. Even if the request has progressed from `REQUESTED` to `SUCCEEDED`, the original receipt may still report `REQUESTED`; querying current status has its own contract. Never conflate those two meanings in the API.

In this use case, access permission on the payment was chosen as the condition for retrieving the receipt. Products with stricter result-visibility policies must add checks against the refund/result itself.

### Conditions for the Example to Work Correctly With Spring

The application requires:

- Persistence implementations that actually share the same transaction manager and database.
- Beans configured for `CurrentActor`, `RefundAuthorization`, the stores, and `Clock`.
- Transaction management enabled and calls routed through the Spring proxy.
- Error-handling and retry policies placed at the appropriate boundary.

`@Transactional` does not create a datasource or transaction manager on its own. In proxy mode, instantiating the handler with `new` or calling an internal method via `this` does not provide the same transaction boundary as calling through the proxy. [Source: Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

`CommandRejected` extends `RuntimeException`. Under default rollback rules, this exception type triggers transaction rollback. Never catch it inside the handler and return a failure result after mutating data while allowing the transaction to commit. [Source: Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

When a handler participates in an outer transaction, the method returning does not mean the outer transaction has committed. Only report external success after the actual transaction boundary completes.

## 9. Implementing Locking and Idempotency in the Database

This section uses PostgreSQL as a concrete persistence-contract example. The SQL illustrates adapter behavior; named placeholders must be bound via the data-access library, never concatenated from request strings.

### Locking the Object Owning the Invariant

```sql
SELECT id, tenant_id, customer_id, currency, state,
       captured_minor, refunded_minor, refund_reserved_minor
FROM payments
WHERE tenant_id = :tenant_id
  AND id = :payment_id
FOR UPDATE;
```

In PostgreSQL, row locks acquired by `FOR UPDATE` are held until transaction end and block conflicting operations on the same row. Locking does not mean every read operation is blocked. [Source: PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

If two requests concurrently ask for 600 on a payment with only 1,000 remaining:

| Step | Handler A | Handler B |
|---|---|---|
| 1 | Locks payment, reads 1,000 remaining | Waits for payment lock |
| 2 | Reserves 600 and commits | Has not reserved funds yet |
| 3 | Finishes | Reads updated state showing 400 remaining per DB/isolation protocol |
| 4 | No further effect | Rejected because 600 exceeds remaining balance |

If the database/isolation level reports a conflict instead of proceeding with a fresh read as shown, handle it at the transaction boundary. Do not rely on a single exception type across all database engines.

Locking can be replaced by optimistic locking or an atomic conditional `UPDATE`, provided affected row counts are verified and conflicts handled. Simply adding a `version` field and comparing two numbers in Java does not make the overall flow atomic.

With JPA, `@Lock` on repository queries is one way to declare lock mode; the adapter must still obey transactions and avoid accidentally using stale snapshots for decisions. [Source: Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html).

### Claiming Idempotency Keys With an Atomic Constraint

Example table schema dedicated to this command:

```sql
CREATE TABLE refund_command_dedup (
    tenant_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    command_type VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    payload_version INTEGER NOT NULL,
    payment_id UUID NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    refund_id UUID,
    result_status VARCHAR(32),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, actor_id, command_type, idempotency_key),
    CHECK (
        (refund_id IS NULL AND result_status IS NULL AND completed_at IS NULL)
        OR
        (refund_id IS NOT NULL AND result_status IS NOT NULL
         AND completed_at IS NOT NULL)
    )
);
```

To attempt claiming a key:

```sql
INSERT INTO refund_command_dedup (
    tenant_id, actor_id, command_type, idempotency_key,
    payload_version, payment_id, amount_minor
)
VALUES (
    :tenant_id, :actor_id, :command_type, :idempotency_key,
    1, :payment_id, :amount_minor
)
ON CONFLICT (tenant_id, actor_id, command_type, idempotency_key)
DO NOTHING
RETURNING idempotency_key;
```

If a row is returned, the current transaction created the new record. Otherwise, the adapter must query the existing row, compare the payload, and retrieve the result. Never infer from “insert returned nothing” that the payloads match.

`ON CONFLICT DO NOTHING` handles unique conflicts without deliberately provoking unique-violation exceptions. `RETURNING` reports the rows actually inserted in this statement. [Source: PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html).

Under Read Committed, each query statement sees a snapshot as of the start of that statement. A concurrent insert may insert nothing because of another transaction, so the subsequent read must be designed around the active isolation level. Never arbitrarily mix inserts and reads under one assumed snapshot expecting to always see the winning row. [Source: PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

In this lesson's model, the new record is completed within the same transaction before commit. The schema allows result fields to be temporarily null; the application must ensure an incomplete record is never committed. If an already-committed incomplete record is observed, treat it as a protocol violation or handle it via a defined recovery mechanism—never return false success.

If you instead use a separate transaction to commit an “in-progress” state, you must add leases, timeouts, and crashed-worker recovery. That is a different design from the handler in Section 8.

### Key Scope and Retention

The same key for a different actor or tenant defines a distinct scope in this example. That choice prevents one actor from guessing a key and retrieving another actor's receipt; it does not replace authorization.

The same actor and key with a different payment or amount must be rejected. Never overwrite the prior payload with the new payload and proceed.

Key retention must match the retry contract. Once dedup rows are purged, old keys may be treated as new; if longer-lived deduplication is needed, add stable business keys or constraints on refund requests. Idempotency keys do not stop an authorized user from intentionally submitting multiple requests with different keys; limit invariants and abuse controls remain essential.

## 10. Boundary Between Intake and External Execution

Minimal request state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROCESSING: worker picks up for processing
    PROCESSING --> SUCCEEDED: completion verified
    PROCESSING --> FAILED_FINAL: final failure verified
    PROCESSING --> RECONCILIATION_REQUIRED: outcome uncertain
    RECONCILIATION_REQUIRED --> SUCCEEDED: reconciliation succeeded
    RECONCILIATION_REQUIRED --> FAILED_FINAL: reconciliation failed finally
```

The intake handler only creates `REQUESTED`. A separate workflow calls the provider and updates the final outcome.

When the provider succeeds, the result-updating transaction moves the corresponding amount from reserved to refunded. Only on verified final failure is the reservation released. Each terminal transition must consume or release the reservation exactly once.

Network timeouts do not prove the provider did not process the request. Releasing the reservation immediately upon timeout and allowing a new request can over-refund if the provider completes the earlier call. Uncertain states require reconciliation or retrying with the same stable operation identifier per the provider's protocol.

### Why Use an Outbox?

If you commit the database and then publish directly, the process can crash between the two steps. If you publish first and the database rolls back, downstream consumers may process a request that never validly existed.

An outbox persists the intent to emit an event in the same transaction as business data; a separate process delivers the event after commit. Events may still be delivered more than once, so consumers must handle duplicates. [Source: AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

An undelivered outbox entry remains durable work to retry. Workers need claiming mechanisms, bounded/backoff retries, and backlog observability.

A simple “event processed” flag does not make a provider call atomic with the database. External systems require a stable operation/idempotency key at the provider if supported, paired with state persistence and reconciliation for ambiguous outcomes. Never claim the entire flow is “exactly once” merely because an outbox table exists.

## 11. Decorators and Pipelines: Use When Clear Need Exists

When multiple commands share logging, timing, or transaction needs, they can be organized as decorators:

```text
Authenticated adapter
    → Request/correlation observability
        → Action authorization check
            → Transaction boundary
                → Load object and check object authorization
                    → Claim key / replay
                        → Domain logic and persist outcome
```

This ordering is a design choice for the example, not an immutable law for every system.

Parts suitable for sharing:

- Extracting the actor from a trusted context.
- Correlation IDs and timing metrics.
- Exception mapping at adapters.
- Retry handling for classified database errors.
- Infrastructure for key storage, outbox, and transactions.

Parts that still require domain awareness:

- Which subject may act on which payment.
- Which fields belong to the idempotency comparison payload.
- Whether replays may be returned to the current actor.
- Which invariants require locking and at what granularity.
- When reservations may be released.

When retrying due to deadlocks or serialization failures, each attempt needs a fresh transaction and freshly loaded data. Retrying a write inside an already-failed transaction does not restore transaction validity.

Never automatically retry every `CommandRejected`. Missing permissions, conflicting key payloads, and exceeded limits are business outcomes; immediate retries will not make them valid.

When combining decorators and AOP annotations, verify which layer actually opens the transaction and what the retry wraps around. The textual order of annotations in source files is not proof of runtime execution order.

## 12. Implementation Mistakes That Undermine the Pattern

| Practice | Potential Vulnerability | Remedy |
|---|---|---|
| Using `UpdatePaymentCommand` with every field | Overwrites owner, totals, or state | Intent-specific commands with restricted fields |
| Checking permissions only in controllers | Imports/consumers reach writes directly | Check at the application boundary |
| Checking limits outside the transaction | Reads valid data, writes against stale state | Protect read–decide–write with concurrency control |
| Each store opens its own transaction | Creates refund without reservation/outbox | Single atomic boundary for related writes |
| Checking keys via SELECT then INSERT without constraint | Two requests both think they are first | Unique constraint and atomic key-claim protocol |
| Returning dedup results before checking permissions | Leaks results or honors revoked permissions | Authorize replays as well |
| Calling provider while holding payment locks | Increases contention without cross-system atomicity | Persist request and outbox; process via workflow |
| Treating timeouts as final failure | Releases budget while funds may have refunded | Explicit uncertain state and reconciliation |
| Command bus allowing commands with no registered policy | New dispatch path becomes a bypass | Explicit registry/policy; deny when unconfigured |
| Handlers calling other handlers cyclically | Transactions, keys, and side effects hard to reason about | Clear use-case orchestration or workflow |

When a use case spans multiple commands across multiple services, do not open a local database transaction assuming it covers the entire network. Design workflows/sagas and compensating actions with their own invariants.

## 13. Testing Behavior and Committed Data

Do not merely test “handler returns an ID.” You must prove unauthorized actions produce no effects.

### Domain Tests for Amount Invariants

JUnit Jupiter example, independent of the database:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Currency;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PaymentTest {

    @Test
    void pendingRefundsAlreadyConsumeTheRefundLimit() {
        Payment payment = new Payment(
                UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID(),
                Currency.getInstance("VND"), Payment.State.CAPTURED,
                1_000, 200, 500);

        CommandRejected error = assertThrows(
                CommandRejected.class,
                () -> payment.reserveRefund(400));

        assertEquals(
                CommandRejected.Code.REFUND_LIMIT_EXCEEDED, error.code());
        assertEquals(500, payment.refundReservedMinor());
    }

    @Test
    void reservingExactlyTheRemainingAmountIsAllowed() {
        Payment payment = new Payment(
                UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID(),
                Currency.getInstance("VND"), Payment.State.CAPTURED,
                1_000, 200, 500);

        Payment updated = payment.reserveRefund(300);

        assertEquals(800, updated.refundReservedMinor());
        assertEquals(500, payment.refundReservedMinor());
    }
}
```

These two tests verify limit boundaries and domain object immutability; they do not prove handler atomicity.

### Handler and Persistence Tests

| Scenario | Evidence to Verify |
|---|---|
| Valid actor, authorized payment, sufficient limit | One refund, one reservation, one dedup result, and one outbox entry |
| Missing `refund:request` | Rejected before loading/writing the payment |
| Cross-tenant payment | Neither reads nor mutates another tenant's data |
| Same tenant, non-owner without special permission | Creates no refund, reservation, or outbox entry |
| Special permission but exceeds limit | Still rejected |
| Uncaptured or cancelled payment | Creates no request |
| Same key, same payload after initial success | Same refund ID, no added reservation or events |
| Same key, different payload | `IDEMPOTENCY_CONFLICT`, no new state changes |
| Same key after permission revocation | Does not return receipt via an unchecked path |
| Failure writing outbox or completing key | All business writes roll back |
| Two different keys competing for remaining limit | Refunded plus reserved never exceeds captured |
| Lost response after commit | Retry returns receipt without creating a new request |
| Provider timeout after possible processing | Reservation retained for workflow reconciliation |
| Redelivered event/callback | Does not consume or release reservation a second time |

Handler tests with mocks help verify orchestration order, yet mocked repositories do not prove locking, unique constraints, or rollback behavior.

Integration tests require a database matching the target environment, two independent transactions/connections for concurrency scenarios, and a fresh read after transactions finish. Synchronize execution timing to actually force contention; do not fire two requests sequentially and call it a race-condition test.

Rollback tests should inject failures after an initial write has occurred, then verify that payments, refunds, dedup, and outbox leave no partial success behind. Never rely solely on HTTP status codes or thrown exceptions.

With Spring, unit tests instantiating the handler with `new` can test internal Java code but do not exercise transaction proxies. Integration tests must invoke the managed bean under real transaction configuration.

## 14. Operational Observability and Business Errors

A successful intake should log actor, tenant, command type, payment ID, refund ID, amount in defined units, and correlation ID. Denial reasons should be structured to distinguish permission, state, limit, and idempotency errors.

Never log credentials, tokens, or unnecessary sensitive payment details. Never disclose out-of-scope payment details just to help a client tell “not found” from “belongs to someone else”.

Suggested error mapping:

| Outcome | Possible HTTP Contract |
|---|---|
| Malformed request | `400 Bad Request` |
| Authenticated actor lacking permission | `403 Forbidden` |
| Not found within permitted scope | `404 Not Found` |
| State/limit/key conflict | `409 Conflict` |
| Accepted for asynchronous processing | `202 Accepted` with refund ID |

This is an API contract to be implemented explicitly, not something the framework infers automatically from the example's exceptions.

Denial audits need an appropriate write path so records are not lost when the business transaction rolls back. Success audits must reflect actual commits; avoid logging “refund succeeded” when the handler only created the request.

Useful operational signals include replay counts, key conflicts, lock timeouts/deadlocks, outbox backlog, age of open requests, and reconciliation counts. Separate business-rejection metrics from infrastructure errors so operators do not retry the wrong failure class.

## 15. Checklist for Designing a Safe Command Handler

Before finalizing a new handler, verify:

- The command name expresses a specific business intent.
- The payload holds only choices the client is authorized to make.
- Identity and tenant come from verified sources.
- Both action-level and object-level permissions have explicit enforcement points.
- Decision data is loaded from authoritative sources at processing time.
- Invariants are protected in the domain and via appropriate concurrency control.
- Writes requiring atomicity share the same transaction boundary.
- Idempotency has clear scope, payload, unique constraint, retention, and replay rules.
- External side effects use an outbox/workflow with handling for uncertain outcomes.
- Tests verify rejections, rollbacks, retries, and committed state under concurrency.

The command handler pattern pays off when it creates an orchestration boundary that is readable and verifiable. Safety comes from authorization contracts, invariants, and persistence guarantees enforced consistently across every call path—including retries and asynchronous work running after the initial request.
