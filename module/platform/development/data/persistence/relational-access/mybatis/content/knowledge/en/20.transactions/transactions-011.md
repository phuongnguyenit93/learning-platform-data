# Ambiguous outcomes when connection drops during commit

If the application loses its connection during commit, a Java-side exception does not always indicate whether the transaction was committed or not. The database may have confirmed the changes while the response was lost before reaching the application.

This is an ambiguous outcome state, distinct from a failure known to have rolled back. Handling it requires combining preservation of error details, closing untrusted resources, reconciling state against an authoritative data source, and an idempotency mechanism so retries do not duplicate business effects.

## 1. Two execution timelines with the same application symptom

### Case A: COMMIT was not executed

```text
Application                  Database
    |                             |
    | Uncommitted statements      |
    |---------------------------->|
    |                             |
    | Connection lost before      |
    | COMMIT executes             |
    X                             |
```

The transaction was not confirmed and will be handled by the DBMS's connection/transaction termination mechanism. The application still must verify state appropriately; it does not directly observe every moment server-side.

### Case B: COMMIT succeeded but response was lost

```text
Application                  Database
    | COMMIT                      |
    |---------------------------->|
    |                             | Records commit
    |      Success response       |
    |<----------------------------|
    X Response lost               |
```

The application may receive a connection error or timeout while the data has already been committed. Looking solely at the communication exception cannot distinguish these two timelines.

The key point is that there is a gap between "server executed the decision" and "client received confirmation of the decision."

## 2. Three outcome categories to distinguish

| Outcome | Typical evidence | Application behavior |
| --- | --- | --- |
| Committed | Success confirmation received or committed result reconciled matching request | Return confirmed result |
| Known failure | Sufficient evidence that transaction did not commit and was aborted | Handle failure or retry per policy |
| Ambiguous | Error occurred at commit boundary without knowing server decision | Hold state requiring reconciliation; do not jump to conclusions |

Do not lump every exception from `commit()` into one bucket. For example, with batch, errors can arise while flushing statements before the actual commit step. A server error confirming transaction abort also differs from a connection drop after sending COMMIT.

Conversely, an SQLState representing a connection error helps classify the communication issue but does not automatically encode "committed" or "uncommitted." You must examine the exact driver, cause, and failure phase.

## 3. Why calling rollback afterward does not solve every case

If the connection is still alive and the transaction has not committed, rollback can cancel pending work. However, if COMMIT already succeeded, rollback cannot revert those changes to uncommitted.

Calling rollback on a lost connection can also fail. Opening a new connection and calling rollback affects only the new connection's transaction, not the old transaction whose outcome already settled on the server.

Therefore:

```text
commit throws error
    -> attempt cleanup/rollback as possible
    -> do not infer the business operation definitely did not happen
```

Successful resource cleanup is not necessarily proof of business state either. Keep two questions separate: were resources properly terminated, and did the original transaction commit?

## 4. Preserving failure causes in direct MyBatis code

A rollback error should not obscure the original commit error:

```java
public static void commitPreservingFailure(
        org.apache.ibatis.session.SqlSession session) {
    try {
        session.commit();
    } catch (RuntimeException commitFailure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            commitFailure.addSuppressed(rollbackFailure);
        }
        throw commitFailure;
    }
}
```

This is a helper preserving error details for an application-managed raw session. It does not classify every commit error as an ambiguous outcome, nor does it prove rollback canceled the original transaction.

The session must still reside in `try-with-resources` or an appropriate closing scope. After a connection error, do not keep using the same session as a trusted object to rerun business logic or reconcile results. Detecting/evicting broken connections must also coordinate with the driver and connection pool.

For diagnostics, preserve the cause chain, suppressed exceptions, and phase reached. Wrapping into a new message saying only "failed" while dropping the cause destroys vital evidence.

## 5. Business example: decrementing stock and creating an order

Suppose a transaction performs:

```text
Decrease stock of 3 items
Create order 9001
Commit
```

If commit throws an error due to a lost response, automatically retrying with a new order ID could deduct another 3 items and create a new order, even though order 9001 committed on the first attempt.

Nor can you inspect current inventory and deduce accurately whether the previous call succeeded. Other transactions may have changed inventory during reconciliation.

The application needs a stable business request identifier to look up the outcome and retry under control.

## 6. Request idempotency must be persisted in the same transaction

A minimal model includes a record marking the request and result:

```text
request_execution
    request_id       unique key
    payload_hash     fingerprint of business content
    order_id         resulting order ID
```

The key must be scoped appropriately to the caller/tenant; lookups must enforce proper authorization and ownership. A composite key by scope can be used if the system identifies requests that way.

A transaction can execute:

```text
1. Claim request_id via insert with unique constraint.
2. Deduct stock via atomic conditional update.
3. Insert order.
4. Commit only if all work completes.
```

The request record and business data must share the same transaction on resources providing corresponding atomicity guarantees. If the marker is stored in a separate transaction, the marker could exist while the order was not created, or the order could exist without the marker saved.

When committing only after completion, a committed marker serves as evidence for the entire unit of work's outcome. An uncommitted marker is not completion evidence that other transactions may rely on.

`payload_hash` should be generated from a stable, properly normalized business representation. Do not use a transient Java `hashCode()` as a long-term reconciliation contract. The same request ID with a different payload must be detected and rejected rather than silently returning the old request's outcome.

## 7. Reconciling against an authoritative data source

After an ambiguous error, use a new session/transaction to look up the result by request ID or stable business key.

Illustrative query:

```sql
SELECT request_id, payload_hash, order_id
FROM request_execution
WHERE request_id = #{requestId}
```

Consider the following conditions:

| Condition | Why needed |
| --- | --- |
| Read from authoritative primary/source | Replica lag can make a committed result look absent |
| New read transaction with proper consistency | An old snapshot may miss recent commits |
| Control application/MyBatis caches | Stale cache can hide actual state |
| Reconcile payload and principal | Do not confuse a reused key with the same request |
| Verify linked outcome data | Marker must belong to the designed contract, not an arbitrary row |

Finding a committed marker with matching payload allows returning the confirmed outcome of the earlier call, under the model's atomicity guarantee.

Not finding the marker in a single read does not necessarily prove the old transaction will not commit. It may still be finishing, or the read may be affected by snapshots or misrouted reads. Therefore, do not switch to a new request ID just because the first reconciliation read returned empty.

## 8. Retrying with the same key and letting constraints arbitrate

A general workflow can be:

```text
Receive request_id and payload
    -> Look up confirmed result if present
    -> If absent, execute in transaction with the same request_id
    -> Unique constraint arbitrates concurrent/duplicate executions
    -> If hitting duplicate on exact request_id, end current attempt
       and read existing outcome in an appropriate transaction
```

If the original transaction is still active, an insert with the same key may block waiting for that lock/transaction's outcome. Once the earlier transaction commits or rolls back, the database arbitrates execution rights via the unique constraint.

This is why you must not drop the unique constraint and rely solely on a pre-check SELECT before inserting. Two requests can both see no record and both start executing without DB-level protection.

Do not treat every duplicate-key error as "this request already succeeded." Only an error accurately identified as matching the request-key conflict participates in that reconciliation branch. Violating a different unique constraint can be an entirely different business error.

After a constraint error, do not assume the current transaction still permits normal SELECTs. Some DBMSs mark the transaction aborted; roll back/end the attempt and re-read in an appropriate new scope.

## 9. What a retry must preserve

| Element | Rule |
| --- | --- |
| Request ID | Keep the same ID for the same business intent |
| Payload | Verify via fingerprint/properly normalized fields |
| Principal scope | Keep exact tenant/caller and verify authorization |
| Transaction boundary | Each attempt needs a new transaction; do not reuse failed transactions |
| DB conditions | Still rely on unique constraints and required data predicates |
| Returned result | Duplicate returns confirmed outcome without creating new effects |

Retries must have limits and wait mechanisms suited to system load. When the authoritative data source cannot be reached to reconcile, you can keep a `PENDING` or `UNKNOWN` state per API contract instead of asserting permanent failure.

An outcome needing further processing can be placed into a stateful reconciliation workflow. Do not force users to create a new request with a new key just to escape an ambiguous state, as that defeats duplicate protection.

## 10. Auto-generated keys do not prove commit

MyBatis can assign a generated key onto the Java object before the transaction commits. After a commit error, `order.getId()` having a value does not prove the row was durably persisted.

Similarly, having re-read the record inside the same transaction before commit only proves that transaction observed its own change. It does not resolve whether the subsequent commit decision completed.

A generated key can assist lookup, yet a stable request ID remains useful for linking caller intent, especially when a response containing the result ID never reached the caller.

Do not use `MAX(id)`, row counts, or aggregate balance changes as sole proof of a specific request. Those metrics can be altered by concurrent work.

## 11. Notes when Spring performs commit

With `@Transactional`, commit is usually executed by the transaction interceptor after the service method body returns normally. A catch block solely inside the method body may miss commit errors occurring after that point.

Visualize the flow as:

```text
Caller
    -> Transaction proxy starts transaction
    -> Service body runs mapper calls
    -> Service body returns tentative result
    -> Proxy commits
    -> Caller receives result or commit error
```

The boundary handling ambiguous outcomes may need to sit in a coordinator/caller outside the proxied service call. A retry mechanism must also ensure each attempt enters a fresh transaction; do not loop SQL inside a transaction already marked rollback-only expecting it to recover.

Proxy ordering between retry and transaction annotations must be verified in actual configuration. Placing two annotations alone does not prove attempts receive the intended scopes.

## 12. Notifications and side effects outside the transaction

If the business operation also calls other systems, ambiguous commit errors make identification discipline even more critical. A DB transaction does not automatically roll back a notification or network request already processed by another party.

An outbox written in the same transaction helps verify that event-emission intent committed along with the order. The event-publishing worker still needs retries and duplicate handling at the appropriate boundary.

Do not resend every off-DB side effect simply because the caller received a commit exception. Determine the state of the unit of work and the idempotency contract of each involved system.

## 13. Evidence to preserve when an incident occurs

Useful details include:

- Request ID, business scope, and expected result identifier if available.
- Last observed phase: before commit, commit initiated, or commit returned.
- Error type, relevant SQLState/vendor information, and cause chain.
- Timestamp, application instance, and transaction correlation info if provided by the environment.
- Reconciliation state and confirmation read results from the authoritative source.

"Calling commit" in logs only proves the application reached a line of code, not that the database confirmed it. A log after `commit()` returns normally has different value, yet the API still needs identification to handle cases where the caller never received the response.

Keep diagnostic data sufficient per application conventions; avoid logging full sensitive payloads just to correlate a request.

## 14. Testing ambiguous states

A test that merely mocks `commit()` to throw an error before any real commit occurs does not test the branch "server committed but client saw an error." Cover both sides of the boundary:

| Scenario | What to verify |
| --- | --- |
| Transaction uncommitted and aborted | Retry with same key executes properly after reconciliation/arbitration |
| DB committed but app receives simulated lost-ack error | Repeat call with same key returns old outcome without deducting stock twice |
| Old transaction still finishing | An empty read is not treated as proof to generate a new key |
| Two concurrent retries with same key | Exactly one business outcome is confirmed per constraints |
| Same key with different payload | Rejected per contract |
| Read via stale replica/cache | Not used to conclude rollback occurred |
| Rollback cleanup also fails | Original commit error preserved with suppressed error |

Fault injection or test network proxies can disrupt connectivity around commit time. A simulation throwing an error after DB commit is also useful to test business reconciliation workflows, though it does not replace all real driver/network behavior tests.

The key outcome to verify is the count of actual business effects, not just service call counts or exception counts.

## 15. Handling workflow at the commit boundary

1. Determine whether the error leaves commit outcome ambiguous or provides clear failure evidence.
2. Preserve the original error and close the session/connection per resource-management mechanics.
3. Do not reuse the failed session to re-execute the business operation.
4. Reconcile using the request ID against the authoritative data source with an appropriate read transaction.
5. If a matching outcome is confirmed and payload matches, return that outcome.
6. If retrying is required, keep the same key and use a fresh transaction with duplicate-prevention constraints.
7. If still unconfirmed, retain state for continued reconciliation and audit trail rather than asserting arbitrarily.

Connection loss during commit is a caller-knowledge problem, not merely an exception to catch. Designing request and outcome identification alongside transaction boundaries lets the application recover without guessing whether the business operation took place.