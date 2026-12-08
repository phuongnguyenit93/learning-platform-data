# Constraint error translation

## 1. Why must constraint errors be translated into business language?

Database constraints are the final line of defense for many business invariants: preventing duplicate refund intents, preventing references to another tenant's order, rejecting negative monetary amounts, or preventing exceeding defined data limits.

When a constraint blocks an operation, the application receives a technical error from the driver or framework. Returning that raw error to the client can leak table names, column names, SQL statements, key values, or the existence of data the caller is not permitted to know. Collapsing every error into a generic uncategorized message leaves the client unable to tell whether to fix the request, read an existing result, or wait and retry.

**Constraint error translation** is interpreting an identified constraint failure within the operation's context and turning it into an appropriate business result or safe system error. Translating errors does not make the constraint disappear and does not replace rollback requirements.

In business logic security, the translation layer must uphold these goals:

- Never turn a database-rejected request into a fake success.
- Never let retries bypass constraints or create duplicate side effects.
- Never leak cross-tenant data or information outside object-level authorization.
- Never mask programming bugs by blaming every integrity failure on the user.
- Keep public error codes stable as database structures evolve.

## 2. Distinguish three outcome categories

A database error does not by itself tell you whether the user was at fault. Distinguish:

| Category | Example | Handling direction |
|---|---|---|
| Expected business rejection | Two concurrent requests confirm the same single-use intent | Return conflict or handle idempotency based on evidence |
| Unexpected integrity failure | Server forgot to assign `tenant_id`, or wrote an invalid internal state | Abort operation, return safe system error, and investigate |
| Non-constraint error | Deadlock, connection loss, timeout, or uncertain commit outcome | Apply corresponding transaction and recovery policy |

For instance, a `NOT NULL` error on `amount_minor` may be missing client input if the input contract allows reaching that point, or it could be a server mapping bug. The same error on `created_by_actor_id`, which the server must assign itself, is usually an internal bug.

Do not map the entire "integrity violation" category to HTTP 400. Misclassification can cause the system to miss alerts about corrupt data or cause clients to keep retrying a command that can never succeed.

## 3. Sources of information for error identification

Prefer structured metadata from the driver or framework:

```text
configured database/dialect
SQLSTATE or DBMS error code
constraint name supplied by driver
table/column name if available and safe for internal use
server-determined operation context
failure phase: statement, flush, or commit
```

Never take the operation name, constraint name, or database type from the client request to decide how to translate. These values must come from trusted execution paths and configuration.

### 3.1. SQLSTATE examples in PostgreSQL

| SQLSTATE | Meaning | Enough to infer the business error? |
|---|---|---|
| `23505` | Unique violation | No; need to know which identifier collided and in which operation |
| `23503` | Foreign key violation | No; could be invalid reference, race condition, or internal bug |
| `23502` | `NOT NULL` violation | No; need to identify which field and who was responsible for supplying it |
| `23514` | `CHECK` violation | No; need to know the specific invariant and change context |
| `23P01` | Exclusion constraint violation | No; could be a time-interval conflict or another rule |
| `40001` | Serialization failure | Not a constraint error; see transaction retry policy |
| `40P01` | Deadlock detected | Not a constraint error; handle aborted transaction and concurrency |

These codes are PostgreSQL examples. Other DBMSs may use vendor codes, different exception structures, or different details. Do not apply this table across all drivers without an appropriate adapter.

SQLSTATE categories enable broad classification but do not replace a specific constraint catalog. A unique violation on an idempotency key and a unique violation on a user identifier have different public behaviors.

### 3.2. Do not parse message strings as the primary contract

Fragile pattern:

```java
if (exception.getMessage().contains("duplicate key")) {
    return conflict("Already exists");
}
```

Messages can vary by version, locale, wrapper layer, or embedded data values. Substring matching can also confuse an error at a different step with the error the handler anticipated.

If reliable metadata cannot be extracted, fall back to a safe system error branch and record it for investigation rather than guessing a business outcome from a message fragment.

## 4. Name constraints under a clear internal contract

Intentional constraint names help the application identify invariants much more reliably than unmanaged auto-generated names.

Abbreviated PostgreSQL schema example:

```sql
CREATE TABLE orders (
    tenant_id       UUID   NOT NULL,
    order_id        UUID   NOT NULL,
    paid_minor      BIGINT NOT NULL,
    refunded_minor  BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT pk_orders
        PRIMARY KEY (tenant_id, order_id),

    CONSTRAINT ck_orders_paid_nonnegative
        CHECK (paid_minor >= 0),

    CONSTRAINT ck_orders_refunded_within_paid
        CHECK (refunded_minor >= 0 AND refunded_minor <= paid_minor)
);

CREATE TABLE refunds (
    refund_id         UUID   NOT NULL,
    tenant_id         UUID   NOT NULL,
    order_id          UUID   NOT NULL,
    refund_intent_id  UUID   NOT NULL,
    amount_minor      BIGINT NOT NULL,

    CONSTRAINT pk_refunds
        PRIMARY KEY (refund_id),

    CONSTRAINT uq_refunds_tenant_intent
        UNIQUE (tenant_id, refund_intent_id),

    CONSTRAINT fk_refunds_tenant_order
        FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id),

    CONSTRAINT ck_refunds_amount_positive
        CHECK (amount_minor > 0)
);
```

This is an example for error identification, not a complete refund model. The tables also need appropriate data and rules such as currency, approvals, intent state, transaction linkage, and total refund controls.

The composite foreign key constrains the order to belong to the same tenant recorded on the refund. It does not prove the caller has permission on that order; `tenant_id` must still come from trusted context and object-level authorization must be enforced.

The constraint on `refunded_minor` guards the value on the orders row, without proving by itself that it equals the sum of refunds in the other table. Protecting that aggregate invariant requires corresponding transaction design, updates, and reconciliation.

SQL `CHECK` typically does not reject an expression evaluating to unknown due to `NULL`. Therefore, required fields in the example declare `NOT NULL` separately rather than relying on `> 0` conditions to substitute.

## 5. Map by constraint and operation context

A translation catalog should combine at least constraint name, error type, and the operation the server is executing.

| Constraint or group | Confirmed context | Meaning safe to expose |
|---|---|---|
| `uq_refunds_tenant_intent` | Creating a refund for an intent the caller is authorized to act on | Intent already has an outcome or is conflicting; inspect idempotency flow |
| `fk_refunds_tenant_order` | Order no longer available within valid operation scope | Object unavailable or state changed, per disclosure policy |
| `ck_orders_refunded_within_paid` | A total-increase path known to be the limit-check branch | Refund limit conflict, if cause matches expected rule |
| `ck_refunds_amount_positive` | Server already normalized amount yet still wrote invalid value | Likely implementation bug requiring investigation; do not blame client by default |
| Constraint not in catalog | Any | Safe system error; do not guess and do not expose database structure |

A constraint name alone does not supply the full root cause. For example, `ck_orders_refunded_within_paid` can be violated by exceeding the limit, or by a code path writing a negative number or improperly reducing `paid_minor`. Translate it into a limit error only when context proves it came from the expected valid branch.

Never infer permission to view an object because a foreign key error mentions it. The handler may only use information within the scope the caller is authorized to receive.

### 5.1. Pre-checks do not eliminate concurrent failures

The application may check "no refund exists for this intent yet", yet another request can write before the current transaction inserts. The constraint remains necessary to make the final decision.

Early input validation yields clear errors and lowers cost. Constraint error translation handles the remaining line of defense, especially races and alternate write paths. The two layers complement rather than replace each other.

## 6. Stable public error contracts

A business error can have a stable code and a safe message:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "REFUND_INTENT_CONFLICT",
  "message": "The request cannot be completed in its current state.",
  "request_id": "request-73"
}
```

The response contains no SQLSTATE, table name, constraint name, SQL statement, colliding key value, or stack trace. `request_id` supports internal correlation without becoming a handle that lets outsiders read logs.

Public error codes should express business meaning, such as `REFUND_LIMIT_EXCEEDED` or `RESOURCE_NOT_AVAILABLE`, rather than coupling directly to `ck_...` names or exception class names.

### 6.1. Choose HTTP status by business meaning

| Classified outcome | Possible mapping direction |
|---|---|
| Malformed request | `400 Bad Request` |
| Content fails input/business rules per API contract | `422 Unprocessable Content` or agreed code |
| Conflict with current state or already-used identifier | `409 Conflict` |
| Object unavailable under non-disclosure policy | `404 Not Found` or agreed representation |
| Unexpected integrity failure | `500 Internal Server Error` with safe content |
| Infrastructure temporarily unavailable | Appropriate transient code, such as `503`, with dedicated retry policy |

These are design choices, not a one-to-one mapping from SQLSTATE to HTTP. A unique violation on a public sign-up flow may require a response avoiding confirming whether an account exists, rather than returning a detailed message like an authorized admin screen.

Declare retryability only when you know which action the client should retry. On a conflict from an already-executed intent, sending a new key to "retry" can create business risk rather than recovery.

## 7. Transaction boundaries must close cleanly before recovery

A constraint failure can occur at the SQL statement, during ORM flush, or at commit for deferred constraints. Do not merely wrap `repository.save()` in try/catch and assume all errors are caught.

In PostgreSQL, after many statement errors, the transaction enters an aborted state. Roll back the entire transaction or roll back to a valid savepoint created before the error to proceed under supported semantics.

Dangerous pattern:

```text
BEGIN
  INSERT refund → unique violation
  catch exception
  SELECT existing refund inside the same aborted transaction
  return success
```

Continuing to read can fail; even if another layer lets data be observed, the overarching transaction may already be rollback-only. Never treat catching an exception as recovering the transaction.

A safe design is typically:

1. Let the transaction manager or JDBC code properly terminate the failed transaction.
2. Classify the error using preserved metadata and context.
3. If recovery requires reading the existing outcome, use a suitable new transaction/context.
4. Check authorization and match full intent before returning a result.

When the database confirms a constraint error prevented commit, that is different evidence from losing connection at commit. Never lump an uncertain network error into the "constraint rejected" branch.

## 8. Architecture of a translation layer in Java

One way to organize this separates three responsibilities:

```text
Driver/framework exception
    → adapter extracts technical metadata
    → classifier by operation and invariant catalog
    → handler returns business error, conditional recovery, or system error
```

The adapter depends on the driver/framework. The classifier uses business codes and trusted context. The HTTP layer receives only classified results and never searches messages for "duplicate".

Java pseudocode:

```java
record DbFailure(
    String sqlState,
    String constraintName,
    String schemaName,
    String tableName,
    String columnName
) {}

Translation classify(DbFailure failure, TrustedWriteContext context) {
    if (!context.matchesExpectedRelation(
            failure.schemaName(), failure.tableName())) {
        return Translation.unexpectedIntegrityFailure();
    }

    if ("23505".equals(failure.sqlState())
            && "uq_refunds_tenant_intent".equals(failure.constraintName())
            && context.operation() == Operation.CREATE_REFUND) {
        return Translation.requireExistingIntentResolution();
    }

    if ("23514".equals(failure.sqlState())
            && "ck_orders_refunded_within_paid".equals(failure.constraintName())
            && context.isKnownPositiveRefundIncrement()) {
        return Translation.domainConflict("REFUND_LIMIT_EXCEEDED");
    }

    return Translation.unexpectedIntegrityFailure();
}
```

This is pseudocode for a PostgreSQL adapter and two known branches. `isKnownPositiveRefundIncrement` must reflect a genuinely controlled write path, not a client-sent flag or a guess derived from the exception.

`requireExistingIntentResolution` is neither a success nor an immediate return of an old resource. It requires an authorized recovery step after the failed transaction has terminated.

### 8.1. Exceptions may be wrapped in multiple layers

JDBC, ORMs, and Spring can wrap the root error in different exceptions. A generic integrity exception is insufficient to distinguish unique, foreign key, or check violations.

The adapter must walk the cause chain and driver-provided metadata, with bounds to avoid cycles. For batches, it should also know which statement an error may belong to; never attribute one row's error to all remaining rows without evidence.

Metadata does not always include a constraint name. For example, a not-null error may be identified by table/column instead of a named constraint. Use those fields only through an approved internal catalog; never reflect technical column names directly to the API.

If the adapter cannot identify the failure, fall back to the safe, observable branch. Never silently default an unnamed violation to a common business error.

## 9. Unique violations do not automatically equal successful idempotency

Suppose two requests create a refund for the same `refund_intent_id`. One succeeds; the other hits `uq_refunds_tenant_intent`.

To return the old result as a valid replay, verify:

- Same tenant and exact intent scope.
- Current caller is authorized to receive the outcome.
- Meaningful content matches: target object, amount, currency, version, and contract-defined conditions.
- The existing record truly represents a matching outcome, not an indeterminate state or a different rejection.
- No approval step is bypassed by borrowing another request's result.

Same idempotency key with a different fingerprint must be rejected per contract. Never use a unique error as an excuse to return success for a new payload.

With idempotency claim models, `INSERT ... ON CONFLICT DO NOTHING` avoids throwing an error on the expected contention branch. You still must read the exact record, compare fingerprints, and handle state. Failing to read a row after conflict also grants no authority to proceed.

Unique keys hold only within their designed scope. If a key is unique only within a tenant, a recovery lookup omitting tenant can read the wrong data. If two users use two different keys for the same intent, business constraints must still prevent duplicate side effects when required.

## 10. Foreign key violations: do not turn the database into a data-probing oracle

A foreign key error can happen because the object does not exist, was concurrently deleted, belongs to another tenant, or the server passed the wrong identifier. These cases have different causes and should not expose all distinctions to every caller.

For example, `fk_refunds_tenant_order` rejects a mismatched `(tenant_id, order_id)`. The handler must not look up the order across all tenants and return "this order belongs to tenant B". Responses must follow the non-disclosure policy and the scope the caller is permitted to know.

If the caller had valid permission and the object was deleted in a race, the API can return unavailable or conflict per contract. If a reference should always be server-generated validly yet fails, treat it as an internal error instead of asking the client to fix an identifier they do not control.

### 10.1. Asynchronous dependencies

A consumer might receive a dependent event before the related record appears in the local store. In that case, a foreign key failure may need a bounded wait or retry mechanism.

That policy must specify the allowed relationship types and event sources. Never infinitely retry every foreign key error: a cross-tenant reference or a parent that will never be created will stall queues and never become valid across retries.

Never disable constraints or insert fake parent records to "let it pass". Doing so breaks ownership, state machines, and reconciliation.

## 11. CHECK and NOT NULL: guard data without arbitrary blame

Input validation should reject invalid inputs early, such as non-positive amounts or unsupported currencies. Constraints protect the database against races, code bugs, and alternate write paths.

When a constraint still reports an error, identify the value's source:

| Case | Interpretation |
|---|---|
| Client sent an invalid value clearly governed by contract | Return an appropriate validation error without exposing technical column names |
| Server computed a value violating an invariant | System or concurrency bug needing analysis; do not blame client by default |
| Total update rejected because limit changed | May return conflict if that is an expected business branch |
| Server-assigned required field was null | Usually an internal mapping/context bug needing investigation |

Never parse "failing row contains ..." details and return them to the client. They can include more fields than the client sent, including internal data or values from other objects.

### 11.1. Protect the whole business unit on failure

If a transaction updated a total and then a refund insert violated a check, cancel any changes that must be atomic with that refund. Translating an error into an error object does not roll back the transaction automatically.

Use savepoints and partial success only when the business contract allows. For instance, an import might accept independent rows by design, yet must never skip a mandatory ledger entry and commit the refund-total increment.

In batches, per-row responses must reflect the actual outcome of the corresponding transaction or savepoint. Never mark earlier rows as succeeded if the entire batch ultimately rolled back.

## 12. Catching errors at flush and commit in Java applications

ORMs can defer SQL until flush or commit. A `save()` call returning normally does not prove the database accepted the data.

```text
Controller calls transactional service
  → service mutates entity
  → service returns value
  → interceptor flushes/commits
  → constraint violation occurs
```

If try/catch sits only inside the service and the error arises after the method returns, that catch block does not cover commit time. Error handling boundaries must wrap the actual transaction invocation or use appropriate framework exception handling after the transaction manager finishes.

Explicit flushing can surface some errors earlier, but does not replace commit and does not guarantee every constraint is checked there. Deferred constraints can still fail only at transaction end.

### 12.1. Framework exception rules still matter

If catching a persistence error and converting it into a checked exception, ensure rollback rules still align with the transaction manager and active configuration. Do not assume every new exception rolls back the transaction.

If the transaction is already marked rollback-only, catching an exception and returning a success response does not clear that state. Errors may surface when the outer boundary closes, such as an unexpected rollback failure from the framework.

A clean design lets the transaction executor return results only after commit, while the translation layer handles contextualized failures. Recovery actions that read the database execute after the old transaction has properly closed.

### 12.2. Do not trigger external side effects before knowing the outcome

Sending success emails, publishing events directly, or calling payment APIs before commit can create side effects even if a constraint later forces a database rollback.

When durable events must be emitted after changes, write to an outbox in the same transaction. Workers deliver with delivery-path deduplication. Translating a constraint error does not undo an email or external transaction that already happened.

## 13. Retry policies by error category

| Identified failure type | Automatic retry appropriate? | Conditions to maintain |
|---|---|---|
| Unique on same intent/idempotency | Usually look up outcome or return conflict; do not blindly re-run as new | Same scope, fingerprint, and current permissions |
| Invalid input check | Do not retry the exact request expecting a different result | Fix content per contract while preserving intent rules |
| Invalid or out-of-scope foreign key | Do not retry arbitrarily | Classify root cause and authorization first |
| Allowed late-arriving async dependency | May wait and reprocess with bounds | Only for defined relationships/sources |
| Confirmed aborted deadlock or serialization failure | May retry entire transaction | No non-deduplicated external side effects; re-read data |
| Connection loss or uncertain commit | Do not conclude no effect occurred | Look up operation, reconcile, and keep stable identifier |
| Unknown constraint or internal mapping bug | Do not relax conditions to let request pass | Abort safely and investigate |

Do not lump every database exception into a blanket retry annotation. Each attempt could re-trigger external calls or consume resources, and a data error never turns into a transient error simply by retrying.

When transaction retries are allowed, start a fresh transaction from the proper boundary, re-read data, and re-verify authorization/approvals per policy. Cap attempts and total time, using suitable backoff; never sleep inside a transaction holding locks.

A client losing connection does not prove the server aborted. A new key is not a general fix for an error response. Public guidance must help clients keep the exact intent identity when querying or retrying.

## 14. Information security in responses and telemetry

### 14.1. Avoid existence oracles

Responses like "email already exists", "this order belongs to another customer", or "admin username is taken" can aid data enumeration if exposed in the wrong context.

Enforce authorization before making changes and apply consistent response policies. The translation layer is a supplementary defense, not a place to use database error details to determine permissions that should have been checked upfront.

In an authorized admin UI, richer diagnostics may be appropriate. Distinguish that authority via server-side context, never via a client-supplied `debug=true` or `isAdmin` flag.

### 14.2. Minimize data internally too

Structured logs can record:

```json
{
  "event": "persistence_write_rejected",
  "operation": "CREATE_REFUND",
  "sql_state": "23505",
  "constraint": "uq_refunds_tenant_intent",
  "classification": "EXISTING_INTENT_RESOLUTION_REQUIRED",
  "request_id": "request-73"
}
```

Do not include raw SQL, bind parameters, failing rows, tokens, or payment payloads in logs by default. Logging full database exception stack traces can also pull in data-bearing messages; apply redaction policies and appropriate log access controls.

If logging `transaction_outcome`, use only evidenced values. Detecting a statement error does not prove all effects outside the transaction were undone.

Metrics should use bounded dimensions such as operation, error type, and known classification code. Never use raw messages, keys, user IDs, or unnormalized arbitrary constraint names as unbounded labels.

## 15. Managing the translation catalog across migrations

Constraints are an internal contract between the database and the application. Renaming, splitting tables, or changing constraint mechanisms can blind the translation layer if deployed out of sync.

A catalog entry can record:

```text
dialect and schema/table scope
allowed constraint name or fallback metadata
operation/write-path group
stable business code
conditions for classifying as expected failure
recovery or retry policy
invariant owner
```

Constraint names can collide across different tables or schemas under DBMS rules. Therefore, never assume a single name is globally unique. Combine relation metadata and trusted write paths when needed, as in the guard in the Java example.

When renaming a constraint across multi-version deployments, you may need to support both old and new names during a transition window, then remove the old mapping once no old nodes or schemas remain.

Public error codes need not change merely because a constraint was renamed. If the invariant's meaning changes, re-evaluate business behavior rather than keeping the old mapping mechanically.

Do not use overly broad wildcards like "every constraint starting with `uq_` is `ALREADY_EXISTS`". A new unique constraint may guard an entirely different rule, and turning it into a generic error hides implementation bugs.

## 16. Testing the error translation layer

### 16.1. Test recognition against the real DBMS

Mocking an exception containing the string "duplicate" tests only an assumed string pattern. For critical branches, verify the actual metadata and wrapper hierarchy supplied by the driver/framework upon constraint violation.

Test unique, foreign key, check, not-null, and whichever constraint types are actually used. When an error lacks a constraint name, verify the adapter does not guess an ungrounded mapping.

Tests should focus on business-impacting constraints and translation boundaries rather than repeating every SQL statement just to prove the database has constraint features.

### 16.2. Test rollback and failure timing

Trigger a failure after another required mutation has run, then read the database on an independent connection/context after the transaction ends. Confirm no partial data violating invariants remains.

Test failures at statement, flush, and commit when the model includes deferred constraints. Test cases where exceptions are wrapped or translated, along with framework rollback rules.

Do not rely solely on tests that auto-roll back at the end and conclude production behaves the same. Know which tests actually observe commits and exceptions at real transaction boundaries.

### 16.3. Test concurrency and idempotency

Send two requests with the same intent over independent connections. Confirm only the permitted number of business effects occur and the remaining request gets the contract-defined outcome or conflict.

Then keep the key while changing amount/currency, tenant, principal, or target object. Never return an old outcome outside permissions or mark a different payload as succeeded.

For unique violations requiring lookup, verify the lookup runs after the failed transaction has closed and uses the proper scope. Do not assert only HTTP status codes.

### 16.4. Test public error content

Responses must not contain table/column/constraint names, SQL, key values, stack traces, or unauthorized data existence confirmations.

Test unknown constraints, missing metadata, failures in other tables sharing the same constraint name, and names changed during migrations. Expect accurate classification or safe fallback, never turning an unfamiliar error into success.

Inspect logs/traces on the error path too: a clean response does not guarantee sensitive data was not pushed into telemetry.

## 17. Monitoring and handling unexpected failures

Track error rates by known constraint group, operation, recovery outcome, and unrecognized failure counts. A surge in unique violations can come from clients misusing intents, concurrent traffic, or deployment changes; context is needed to distinguish them.

Unexpected check/not-null spikes after deployment may point to mapping bugs or a write path violating invariants. Do not fix them by dropping constraints or loosening the classifier to return client errors for operational convenience.

An investigation runbook should establish:

1. Which operation and transaction failed, and whether any non-database side effects occurred.
2. Which SQLSTATE and metadata were identified, and whether the relation/constraint matched.
3. Which data came from the client and which was server-generated.
4. Whether the constraint blocked a legitimate race or exposed an implementation bug.
5. Whether reading an old result, reconciling, or fixing code/data per process is required.
6. Whether public error codes or logs leaked unnecessary data.

If a translation bug is found, update the catalog alongside regression tests for the exact scenario. Keep the constraint guarding the invariant while addressing root causes; changing business policy must be a deliberate decision.

## 18. Self-check questions

1. Which metadata identifies a constraint failure, and does it depend on message strings?
2. Where can the same SQLSTATE carry different business meanings?
3. Are constraint, schema/table, and write path matched accurately?
4. Can exceptions arise at statement, flush, or commit, and who terminates the aborted transaction?
5. When should a unique violation return a conflict versus read an old result, and based on what evidence?
6. Could responses or logs leak key values, cross-tenant data, or account existence?
7. Which errors are retryable, which require fixing the request, and which demand internal investigation?
8. When a migration renames a constraint, do public error codes and invariant protection remain stable?

Constraint error translation must preserve the database's protective decision, interpret it accurately in business context, and terminate transactions according to proper semantics. A solid translation layer gives clients stable guidance while never turning invariant violations, authorization errors, or indeterminate outcomes into fake successes or unintended disclosures.
