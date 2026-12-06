# Retrying with a New Transaction and Context When Appropriate in JPA

In the **Optimistic Locking** chapter, a familiar scenario is two transactions reading an entity at an old version and both trying to update it. When the entity has `@Version`, JPA can detect that the record was modified by another transaction and reject the overwrite with `OptimisticLockException` or a corresponding exception translated by the provider/framework.

The next question is not only **"which exception should we catch?"**, but also:

> After a transaction hits a version conflict, should it be retried, and if so, which transaction and persistence context must be used?

**Core principle:** once an update fails due to optimistic locking, do not keep working as though that transaction/persistence context were still healthy. When the business logic allows retrying, **roll back the failed attempt, close the failed working context, start a new transaction with an appropriate persistence context, re-read the current state, and re-execute the entire unit of work**.

Diagram:

~~~text
      ATTEMPT 1
┌─────────────────────────────────┐
│ Transaction A / Context A       │
│   find Product(v=7)             │
│   compute changes               │
│   UPDATE ... WHERE version=7    │
│           -> 0 rows / conflict │
│   ROLLBACK                      │
└─────────────────────────────────┘
                  |
                  | Retry only if business-appropriate
                  v
      ATTEMPT 2
┌─────────────────────────────────┐
│ Transaction B / Context B       │
│   find Product(v=8)             │
│   re-check invariants           │
│   recompute from fresh data     │
│   UPDATE ... WHERE version=8    │
│   COMMIT if successful          │
└─────────────────────────────────┘
~~~

This lesson explains **why a new transaction and context are needed**, how to identify cases eligible for retry, how to build a proper retry loop with JPA `RESOURCE_LOCAL`, Spring `@Transactional`/`TransactionTemplate`, and JTA, how to handle idempotency, backoff, and uncertain commit outcomes, as well as how to test retries using two real transactions.

## 1. Recap: @Version Detects Updates Based on Stale State

Example of a reward points record:

~~~text
reward_accounts
-------------------------------------------------
id | tenant_id | owner_id | points | version
10 | 100       | 25       | 200    | 4
~~~

Two separate point-credit operations both start from `points=200, version=4`.

~~~text
Transaction A                    Transaction B
-----------------------------    -----------------------------
SELECT -> 200 points, version=4  SELECT -> 200 points, version=4
add 30 -> 230                    add 50 -> 250
UPDATE ... WHERE version=4
  -> succeeds, version=5
COMMIT
                                 UPDATE ... WHERE version=4
                                   -> mismatch
                                 Optimistic conflict
                                 ROLLBACK
~~~

If both point additions are valid, independent business operations, the desired outcome may be `280`. B's update should not be dropped; yet `250` should not overwrite A's result `230` either.

A proper retry:

~~~text
B starts a NEW transaction.
B reads points=230, version=5.
B reapplies the +50 rule -> 280.
B UPDATE ... WHERE version=5.
B COMMIT, version=6.
~~~

### Version-Aware SQL

When using a managed entity with:

~~~java
@Version
private Long version;
~~~

the JPA provider can emit SQL essentially like:

~~~sql
UPDATE reward_accounts
SET points = 230, version = 5
WHERE id = 10 AND version = 4;
~~~

If another transaction has already raised the version to 5, the `version=4` predicate no longer holds. The provider detects that the update result does not match and reports an optimistic conflict.

**Note:** Exact SQL, parameter binding order, check timing, and exception wrappers vary by JPA provider/DBMS. What matters about `@Version` is the **version-checking protocol**, not one rigid fixed SQL string.

## 2. Why Not Simply Catch the Error and Call UPDATE Again?

A common mistake:

~~~java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    // Try mutating the same old entity again.
    account.addPoints(50);
    em.flush();
}
~~~

This snippet carries three distinct risks:

1. **The transaction may already be marked rollback-only.** An optimistic conflict is not a warning that the application can ignore and keep committing within the same transaction.
2. **The managed entity still holds stale state.** `account` may still hold `points=250, version=4` or an intermediate state, not matching the committed value `230, version=5`.
3. **Reapplying changes on an old object is not recomputing the business rule.** Calling `addPoints(50)` again could turn the in-RAM value from 250 into 300, even though the correct post-retry value must be 280.

Therefore, **catching the exception and re-running the statement** is not a reliable optimistic locking retry strategy.

### What JPA May Do Upon Detecting an Error

When `OptimisticLockException` occurs inside a transaction, JPA may mark the transaction rollback-only per contract; the provider may also leave bound managed objects in an unsafe state for continuation. In Spring/JTA, the transaction manager can mark rollback-only and fail at commit, even if code caught the exception in an inner method.

**Default rule:** end the failed transaction with rollback; never reuse the failed attempt's persistence context to infer fresh state, and especially never continue using a dirty entity.

## 3. New Transaction and New Context Are Two Distinct Requirements

A proper retry must distinguish:

| Component | Why Must It Start Fresh? |
| --- | --- |
| **Transaction** | To exit the failed/rollback-only state and establish a new commit boundary |
| **Persistence context** | To avoid reusing the identity map, stale snapshots/versions, or dirty state from the old attempt |
| **Data reads** | To compute business logic from appropriately committed state rather than stale values |
| **Invariant checks** | Because conditions like sufficient stock/credit limits may have changed |
| **Unit of work** | So state-dependent decisions repeat consistently |

### Is Calling clear() Alone Enough?

No. `em.clear()` detaches managed entities, but it **neither clears a transaction already marked rollback-only** nor starts a new transaction.

### Is Calling begin() Again on the Same EntityManager Enough?

With `RESOURCE_LOCAL`, one EntityManager can in many cases be used across multiple transactions, yet after a serious persistence/optimistic error, reusing the same context is hard to reason about safely. For a retry strategy that is easy to verify and test, **creating a new EntityManager per attempt** is the clearest choice.

With Spring/JTA transaction-scoped EntityManagers, ensure each attempt gets a **genuinely new transaction boundary** and corresponding persistence context, not just another method call on the same proxy.

## 4. Four Scenarios Often Confused with Each Other

| Scenario | How Should It Be Handled? |
| --- | --- |
| Two transactions automatically increment the same counter | Can retry after reloading, if computation and side effects are safe |
| Two clerks edit prices from stale forms | Usually **do not auto-retry**; return conflict so they can confirm |
| Database rejects due to deadlock/serialization failure | Can retry the whole transaction, but classify errors separately instead of calling everything an optimistic conflict |
| Request already committed, but client lost the response | Do not retry blindly; use idempotency / outcome verification |

The principle "retry when appropriate" matters as much as "new transaction and context." Retrying may be the right recovery for one operation, while becoming an **unasked silent overwrite** for another.

## 5. Preconditions for Safe Automatic Retries

Before adding a retry loop, answer:

1. Can the operation be **re-executed** without changing the original request's meaning?
2. Can the change be **recomputed from fresh state**, rather than writing an absolute outcome computed from stale state?
3. Are rules such as inventory, quotas, order status, or access permissions **re-checked inside the new attempt**?
4. Are there external side effects outside the database, such as sending emails, calling payment gateways, or publishing messages?
5. Is there an idempotency key or another mechanism preventing **an already-committed request from executing twice**?
6. Is the error genuinely a **retryable concurrency conflict**, or merely a validation/auth/constraint failure?
7. Are attempt bounds, backoff, and monitoring in place to prevent retry storms?
8. Is every attempt guaranteed to use a new transaction and context?

If a critical question remains unanswered, **report conflict or stop** instead of automatically looping.

### Suitable Example

An event `RewardEarned(eventId, +30 points)` designed to be idempotent and stored in the database alongside account balance. When two valid events concurrently credit the same account and one hits an optimistic conflict, reading the fresh balance and adding 30 in a new transaction is generally sound.

### Unsuitable Example

A manual update form:

~~~text
Clerk A sets price=110000, commits.
Clerk B still views old price 100000 and submits 120000.
~~~

Automatically retrying by reading price 110000 and forcing 120000 would wipe out A's update even though `@Version` caught the conflict. Return 409/412 per the API contract and let B view the fresh data.

## 6. A Minimal Retry Protocol

Practical flow:

~~~text
retry(operation, maxAttempts)
    |
    +-- attempt 1
    |     BEGIN new transaction
    |     new persistence context
    |     SELECT current data
    |     check business invariants
    |     compute and apply changes
    |     FLUSH / COMMIT
    |         |
    |         +-- success -> return result
    |         |
    |         +-- retryable conflict
    |                -> ROLLBACK
    |                -> close context
    |
    +-- backoff (outside transaction)
    |
    +-- attempt 2
          BEGIN new transaction
          new persistence context
          SELECT current data again
          ...
~~~

**The loop must surround the entire transaction**, never sit inside an already-open transaction. This directly shapes service structure in Spring, where the transaction proxy usually starts and commits the transaction outside the method body.

## 7. Example Entity: RewardAccount Using @Version

The following example uses a reward points account so additive recomputation is clear. This is a **simplified instructional model**, not a replacement for an actual financial system's ledger/audit design.

DDL:

~~~sql
CREATE TABLE reward_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    points BIGINT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_reward_account_member
        UNIQUE (tenant_id, member_id),
    CONSTRAINT ck_reward_nonnegative
        CHECK (points >= 0)
);
~~~

Entity:

~~~java
package com.example.rewards;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "reward_accounts")
public class RewardAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "member_id", nullable = false)
    private Long memberId;

    @Column(nullable = false)
    private long points;

    @Version
    @Column(nullable = false)
    private Long version;

    protected RewardAccount() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public long getPoints() {
        return points;
    }

    public Long getVersion() {
        return version;
    }

    public void addPoints(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "amount must be positive");
        }

        points = Math.addExact(points, amount);
    }

    public void redeemPoints(long amount) {
        if (amount <= 0 || amount > points) {
            throw new IllegalArgumentException(
                "Insufficient points balance");
        }
        points -= amount;
    }
}
~~~

`@Version` makes JPA perform concurrency checks when updating managed entities per provider rules. The application exposes no setter to manually edit the version.

### Why Use long and Math.addExact?

Reward points are integers; `Math.addExact` fails on overflow instead of silently wrapping `long` values. If a domain supports exceptionally large point quantities or fractional units, choose data types accordingly.

### Why Separate addPoints and redeemPoints?

The two operations have **different invariants**:

- Adding points: amount must be positive, avoiding overflow.
- Redeeming points: deducted amount must be positive and current balance must suffice.

When retrying, call the **exact domain operation** on fresh state and re-check invariants, rather than assigning an old calculated value.

## 8. Unit of Work for a Point Addition

Suppose the business command is:

> Add 30 points to RewardAccount#10 if the account belongs to the active tenant.

Inside one attempt:

~~~java
RewardAccount account =
    em.find(RewardAccount.class, accountId);

if (account == null
        || !Objects.equals(account.getTenantId(), tenantId)) {
    throw new AccountNotFoundException(accountId);
}

account.addPoints(30);
~~~

This is **read-modify-write** logic. If the account version is changed by another transaction while the operation is running, the attempt may receive an optimistic conflict at flush/commit.

When retrying, **do not** write:

~~~java
account.setPoints(previouslyComputedPoints);
~~~

if `previouslyComputedPoints` was computed from the stale record. Instead, reload the fresh account and invoke `addPoints(30)` again.

### Unit of Retry

If the operation also records `RewardEvent` and `OutboxEvent` in the same transaction, all three writes must live inside the **same attempt**. Never retry only the account UPDATE after events or outbox rows committed separately.

## 9. RESOURCE_LOCAL: Creating a New EntityManager per Attempt

In plain `RESOURCE_LOCAL` JPA, the clearest pattern is for each attempt to:

1. Call `EntityManagerFactory.createEntityManager()`.
2. Begin a new `EntityTransaction`.
3. Read data and reapply the business operation.
4. Flush/commit.
5. Roll back on error.
6. Close the EntityManager in `finally`.

Example:

~~~java
package com.example.rewards;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.util.Objects;

public class RewardAccountWriter {

    private final EntityManagerFactory emf;

    public RewardAccountWriter(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public RewardSnapshot addPointsOnce(
            long tenantId,
            long accountId,
            long amount) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            RewardAccount account =
                em.find(RewardAccount.class, accountId);

            if (account == null
                    || !Objects.equals(
                        account.getTenantId(), tenantId)) {
                throw new AccountNotFoundException(accountId);
            }

            account.addPoints(amount);

            // Optimistic conflicts may surface before commit.
            em.flush();
            tx.commit();

            // Return result only after commit succeeds.
            return new RewardSnapshot(
                account.getId(),
                account.getPoints(),
                account.getVersion()
            );

        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

Result DTO:

~~~java
package com.example.rewards;

public record RewardSnapshot(
        Long accountId,
        long points,
        Long version) {
}
~~~

Illustrative custom exception:

~~~java
public class AccountNotFoundException
        extends RuntimeException {

    public AccountNotFoundException(long id) {
        super("Reward account not found: " + id);
    }
}
~~~

### Key Points

- `emf` is a shared/thread-safe resource under the JPA contract; `em` is created **exclusively for the attempt**.
- Never share one `EntityManager` across two threads.
- `tx.begin()`/`commit()`/`rollback()` apply only to `RESOURCE_LOCAL`, not JTA-managed EntityManagers.
- `em.flush()` may report conflicts early, yet **commit can still fail**.
- `finally em.close()` guarantees the attempt context cannot be reused as a data source for the next attempt.
- After commit succeeds, the method returns a data snapshot; never return a managed entity for external mutation.

### Why Is the Rollback Error Added as Suppressed?

If rollback also fails, we do not want to lose the original exception. This is only a technical handling pattern. Production still needs logging for transaction/resource failures and must not guess commit status when a connection drops right at confirmation time.

## 10. Retry Loop Outside addPointsOnce

A retry coordinator calls **`addPointsOnce` again**, instead of repeating setters inside the same EntityManager.

~~~java
package com.example.rewards;

import jakarta.persistence.OptimisticLockException;
import java.util.concurrent.ThreadLocalRandom;

public class RewardRetryCoordinator {

    private final RewardAccountWriter writer;

    public RewardRetryCoordinator(RewardAccountWriter writer) {
        this.writer = writer;
    }

    public RewardSnapshot addPointsWithRetry(
            long tenantId,
            long accountId,
            long amount) {

        final int maxAttempts = 3;

        for (int attempt = 1;
                attempt <= maxAttempts;
                attempt++) {

            try {
                // Each call opens a new TX and EntityManager.
                return writer.addPointsOnce(
                    tenantId, accountId, amount);

            } catch (RuntimeException ex) {
                if (!isOptimisticConflict(ex)
                        || attempt == maxAttempts) {
                    throw ex;
                }

                // Old transaction already rolled back and context closed.
                pauseBetweenAttempts(attempt);
            }
        }

        throw new IllegalStateException(
            "Unreachable retry state");
    }

    private static boolean isOptimisticConflict(
            Throwable error) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (current instanceof OptimisticLockException) {
                return true;
            }
        }
        return false;
    }

    private static void pauseBetweenAttempts(int attempt) {
        long baseMillis = 40L << (attempt - 1);
        long jitter = ThreadLocalRandom.current()
            .nextLong(0, 30);

        try {
            Thread.sleep(baseMillis + jitter);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Retry interrupted", ex);
        }
    }
}
~~~

### Conditions for Using This Pattern

This pattern illustrates only the **optimistic retry mechanism** for a recomputable point addition. It does not yet handle idempotency across independent request submissions; later sections add that.

`isOptimisticConflict` recognizes only `jakarta.persistence.OptimisticLockException` in the exception cause chain. In Spring, include framework-translated exceptions such as `ObjectOptimisticLockingFailureException` or `OptimisticLockingFailureException` matching your stack.

**Never treat every `RuntimeException` as retryable.** `AccountNotFoundException`, `IllegalArgumentException`, schema errors, authorization errors, or invalid data should not be retried merely because they happened inside a transaction.

### Backoff Must Sit Outside the Transaction

In the example above, `addPointsOnce` already ended the transaction and closed the context before the coordinator called `pauseBetweenAttempts`. Thus the thread never sleeps while holding row locks, transactions, or resources from the failed attempt.

In high-load web applications, calling `Thread.sleep` also ties up request threads; a retry scheduler or suitable framework can be used, but **never turn a retry loop into one long-running transaction**.

## 11. What Must Be Recomputed in a New Attempt?

Do not merely load the new version; re-evaluate every data-dependent decision.

Point redemption example:

~~~text
Initial account: 100 points, v=7
A wants to redeem 80 points.
B wants to redeem 50 points.
~~~

If A commits first:

~~~text
Account after A: 20 points, v=8
~~~

B hits an optimistic conflict. In the new attempt, B **cannot blindly subtract 50** because the invariant `points >= 50` no longer holds.

Correct:

~~~java
RewardAccount fresh = em.find(
    RewardAccount.class, accountId);

fresh.redeemPoints(50);
// If only 20 points remain -> domain validation failure.
// Do not keep retrying as if this were a transient conflict.
~~~

### Why Not Retry with the Old Computed Result?

If B computed from `points=100` and decided "50 left after redemption," setting `points=50` in the new attempt would accidentally add points relative to state 20. And if B forced `-50` regardless of the invariant, points would go negative.

**A proper retry re-runs business rules on current state**, rather than replaying SQL or absolute values from the failed attempt.

## 12. After Rollback: The Old Managed Entity Is No Longer the Source of Truth

In the failed attempt:

~~~java
RewardAccount account = em.find(...);
account.addPoints(30);
em.flush(); // OptimisticLockException
~~~

The Java object `account` may still hold the incremented points in RAM. After rollback:

- It does not reflect a committed write.
- It may be detached / no longer managed by the provider in an expected state.
- Its version may be stale or intermediate.
- Loaded associations and pending changes may be inconsistent.

Do not do:

~~~java
RewardAccount retryTarget = oldAccount;
retryTarget.addPoints(30);
~~~

Instead:

~~~java
EntityManager newEm = emf.createEntityManager();
// Begin new transaction.
RewardAccount fresh =
    newEm.find(RewardAccount.class, accountId);
~~~

Only then reapply rules on `fresh`.

### Do Not Mechanically Transfer Old Objects via merge

`em.merge(oldAccount)` can copy stale state—including values calculated on a failed snapshot—into the new managed entity instead of recomputing business logic. While merge may detect stale versions, using `merge` as a "retry trick" is confusing and risks overwrites if versions diverge or get dropped.

**Pass an immutable command like `AddPoints(accountId, amount, requestId)` for retries, not a dirty entity from the prior attempt as payload.**

## 13. Why Are clear() and refresh() Not Enough to Replace a New Transaction?

### clear()

~~~java
em.clear();
~~~

Detaches all managed entities. It **does not**:

- Roll back the current transaction.
- Clear a rollback-only flag.
- Create a new transaction.
- Undo SQL already flushed inside the database transaction.

### refresh()

~~~java
em.refresh(account);
~~~

Can reload persistent state from the database when the entity is managed and the transaction/context is valid. However, after an optimistic conflict that failed the transaction, `refresh()` inside the old transaction is not a valid recovery step replacing rollback. Moreover, refresh can overwrite unflushed pending changes.

### Flush

~~~java
em.flush();
~~~

Is not a "retry." It sends the context's pending SQL; if the context/transaction already failed, repeating flush never turns a stale version into a fresh one.

### Summary

| API | Creates New Transaction? | Guarantees Fresh Context? | Suitable for Retry After Conflict? |
| --- | --- | --- | --- |
| `em.flush()` | No | No | No |
| `em.refresh(entity)` | No | No | Not a substitute for rollback |
| `em.clear()` | No | Empties old context, does not create a separate one | Insufficient |
| `em.merge(staleEntity)` | No | No | Not a business retry |
| New transaction + new EntityManager + reload | Yes | Yes | Clear pattern |

## 14. Do Not Retry Business Errors

Example:

~~~java
if (requestedPoints > account.getPoints()) {
    throw new InsufficientPointsException();
}
~~~

This is typically a **business precondition failure**, not an optimistic locking conflict. Looping three times immediately will not create extra points.

Errors typically not retried:

- Entity not found or missing tenant access.
- Negative, null, or malformed input.
- Invalid SKU.
- Exceeding current business limits.
- Unique key violation caused by an identified duplicate request.
- SQL syntax errors, mapping errors, or missing routines.
- Actions confirmed by a user against an old version when current state differs.

Some validation failures might become valid after an external event, but those call for an **event-driven wait workflow** or a new user action—not short-term optimistic retries.

## 15. Do Not Auto-Retry Overwriting Human Choices

A clerk opens a Product form:

~~~text
GET Product#10:
    price=100000
    version=7
~~~

While that clerk is thinking, someone else updates:

~~~text
price=110000
version=8
~~~

The first clerk submits:

~~~json
{
  "newPrice": 120000,
  "expectedVersion": 7
}
~~~

The server must treat `expectedVersion=7` as a **precondition of the user's decision**. If the current version is 8, silently loading version=8 and writing price=120000 turns optimistic locking into a "last write wins" policy.

### Better Handling Path

1. Return conflict (typically 409 for body version contracts).
2. For stale HTTP `If-Match`, return 412 Precondition Failed per HTTP semantics.
3. Inform the user that the data has changed.
4. Show the new version alongside the change they intended to make.
5. Save only after the user confirms against the current version.

**Automatic retries suit recomputable operations, not arbitrary absolute-value writes.**

## 16. Both Version Sources Must Be Protected Together

In an editing API, there are two contention windows:

~~~text
A. Between the client's GET and the client's PUT/PATCH.
B. Between the service's SELECT and the service's UPDATE.
~~~

`@Version` on the managed entity helps protect **B** when the provider emits version-aware UPDATEs.

`expectedVersion` from the request or `If-Match` helps protect **A**.

Example:

~~~text
B's GET -> version=7
A commits version=8

B's PUT:
  Service opens new transaction
  Current SELECT -> version=8
  If it DOES NOT compare expectedVersion=7, @Version still sees
  a managed entity at version=8 and can update it to 9.
~~~

That is not an optimistic conflict inside the service transaction; it is **stale client intent**. You must check the version from the prior GET.

## 17. @Version Does Not Replace Idempotency

When a point addition succeeds:

~~~text
POST add 30 points
  Transaction commits balance 230.
  200 response is lost due to network failure.
Client resends POST add 30 points.
~~~

If the server repeats the addition in a new transaction, balance becomes `260`, even though there was only **one reward event**.

`@Version` can guarantee two concurrent writes do not silently overwrite each other, but it **does not automatically know two HTTP requests represent the same intent**.

### Distinction

| Problem | Primary Mechanism |
| --- | --- |
| Two attempts concurrently modifying a row from an old version | Optimistic locking |
| Retrying after a rolled-back transaction | New transaction/context and recomputation |
| Retrying an already-committed request after lost response | Idempotency key and looking up processed outcome |
| Submitting a stale form from a user | `ExpectedVersion`/ETag, report conflict |

In production, point-crediting operations need an idempotency mechanism whenever requests might be resent.

## 18. Idempotency Key Model for Point-Addition Events

Add a table recording each point-reward request:

~~~sql
CREATE TABLE processed_reward_commands (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_key VARCHAR(120) NOT NULL,
    account_id BIGINT NOT NULL,
    amount BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_reward_command
        UNIQUE (tenant_id, request_key),
    CONSTRAINT ck_reward_command_amount
        CHECK (amount > 0)
);
~~~

An operation can run inside the **same transaction**:

~~~text
BEGIN
    Verify/record request_key via unique constraint
    Read latest RewardAccount/version
    Apply addPoints(amount)
    INSERT outbox event if needed
COMMIT
~~~

If the attempt fails due to an optimistic conflict and rolls back:

~~~text
Command record uncommitted -> rolls back together with account change.
New retry transaction -> safe to try again.
~~~

If the transaction already committed yet the response was lost:

~~~text
Command record committed, UNIQUE(tenant, request_key).
Resent request with same key -> do not credit points a second time;
application looks up old request result/status.
~~~

### A Unique Constraint Is Necessary, Not the Whole Implementation

Do not simply:

~~~text
SELECT whether request_key exists.
If not -> INSERT.
~~~

and assume safety against two concurrent requests. Two transactions can both SELECT "does not exist"; a **database unique constraint** must serve as the final guard.

The application must also check if the same key is resent with a **different amount/account**—treating that as an invalid request or contract conflict rather than reusing the outcome of a different operation.

### Do Not Blindly Retry Unique Violations

A unique constraint conflict on `request_key` may mean **the request was already processed**, not necessarily a transient optimistic conflict. Query the request's outcome in a fresh transaction and return the right result without applying the credit again.

## 19. What If Commit Returns an Error Even Though the DB Committed?

This is a harder case than an optimistic conflict:

~~~text
Application sends COMMIT.
Database COMMIT succeeds.
Network connection drops before application receives acknowledgment.
Application sees an exception, unsure whether commit succeeded.
~~~

From the client exception alone, you cannot conclude the transaction certainly **did not commit**.

If the application immediately retries a non-idempotent operation:

~~~text
Credit 30 points
  COMMIT succeeded (response lost)
Retry 30 points
  COMMITs a second time
=> +60 instead of +30
~~~

### Design Approach

- Attach a stable request ID / idempotency key.
- Persist the request record/result in the same transaction as the business update.
- When commit outcome is ambiguous, open a new transaction to **verify by request key**.
- If already committed, return the recorded outcome.
- Only re-execute when certain it did not commit or when safe retry mechanics exist.
- For non-DB resources, use outbox/compensation models as appropriate.

**A connection drop or timeout at commit must never be assumed to be an optimistic conflict safe to retry.**

## 20. Retry Must Encompass the Entire Unit of Work

Suppose the point-addition business logic includes:

~~~text
1. Verify event has not been processed.
2. Load RewardAccount.
3. Verify account is active.
4. Add points.
5. Insert RewardEvent.
6. Insert OutboxEvent.
7. Commit.
~~~

If an optimistic conflict occurs at step 7, the retry cannot merely do:

~~~text
Load RewardAccount -> add points -> commit
~~~

while skipping checks and event inserts. Everything depending on stale state must be revalidated.

### Defining Transaction Boundaries Around Business Logic

A sensible transaction:

~~~text
BEGIN
    SELECT account/version
    Validate status/tenant/points
    Update account/version
    Insert command record/event/outbox
COMMIT
~~~

All atomically related database writes should belong to the same transaction/resource. Retry the **entire operation** whenever the previous attempt rolled back.

### Do Not Send Email Before Commit

If email is sent during attempt 1:

~~~text
Send email "You received 30 points"
Flush -> optimistic conflict
Rollback
Retry -> sends email again
~~~

the customer could receive duplicate emails even though only one credit succeeded. Use a transactional outbox: INSERT an "intent to notify" inside the transaction; have a worker send post-commit with idempotent handling.

## 21. Backoff and Jitter: Avoiding Repeated Retry Collisions

When many transactions contend on one hot RewardAccount:

~~~text
100 requests concurrently read version=7
1 request commits version=8
99 requests conflict

If all 99 retry immediately:
  all read version=8 together
  again only a few transactions succeed
  most conflict again
~~~

This is a **retry storm**. Backoff and jitter spread out attempts.

Example policy:

| Attempt | Delay Before Next Attempt | Idea |
| --- | --- | --- |
| 1 | 40–70 ms | Short backoff + jitter |
| 2 | 80–110 ms | Increasing delay |
| 3 | Exhausted | Return conflict/busy per business rules |

These numbers are **illustrative values only**; tune them against actual SLAs, load, and latency.

### Exponential Backoff

Formula:

\[
d_n = \min(d_{\max}, d_0 \cdot 2^{n-1}) + J_n
\]

Where:

- `d0` is base delay.
- `dmax` is the cap.
- `J_n` is random jitter.

Prevent exponential growth overflow when shifting or multiplying with high attempt counts; bound attempts and use overflow-safe arithmetic.

### Where Does Backoff Run?

**After the failed transaction has rolled back and resources have been released.** Never sleep inside a `@Transactional` method holding a persistence context or DB locks.

## 22. Bounded Attempts and Time Budgets

Do not retry infinitely:

~~~java
while (true) {
    try {
        return update();
    } catch (OptimisticLockException ex) {
        // retry forever
    }
}
~~~

Under high contention, this loop can:

- Overload the database.
- Slow down unrelated requests.
- Exhaust request threads and the connection pool.
- Escalate a localized conflict into a widespread outage.
- Mask an invariant or query design bug where every attempt is doomed to fail.

### Practical Policy

- Small, configurable/monitored `maxAttempts` (e.g., 2–3 attempts).
- A request or job deadline.
- Backoff with jitter.
- Strict error classification.
- Contention reduction if a row is a hotspot.
- Clear error reporting upon exhaustion.

### Retry Exhaustion

When attempts run out, do not return `200 OK` or pretend "points were added." Return an appropriate conflict/busy error, or enqueue the job with an idempotency key if deferred processing is permitted. Whether to return HTTP 409, 503, or another domain result depends on cause and contract; JPA imposes no mandatory HTTP rule.

## 23. Do Not Turn Every DB Error into an Optimistic Retry

Different error sources:

| Error Type | Can Auto-Retry? | Reason |
| --- | --- | --- |
| `OptimisticLockException` | Potentially | If operation can safely recompute |
| Spring `ObjectOptimisticLockingFailureException` | Potentially | Adapter/provider translation |
| Deadlock victim | Potentially | Retry new transaction after backoff |
| Serialization failure | Potentially | DB requires another transaction history |
| Lock timeout | Depends | May relate to contention/configuration |
| UNIQUE constraint from same request ID | Usually check idempotency outcome | Do not duplicate side effects |
| Validation error | No | Invalid input |
| Authorization failure | No | Retrying grants no new permissions |
| SQL syntax/mapping error | No | Requires code/schema fix |
| Ambiguous commit outcome from connection drop | Do not retry blindly | Verify via request key |

### Retry Only Classified Errors

Do not write:

~~~java
catch (Exception ex) {
    retry();
}
~~~

or:

~~~java
catch (PersistenceException ex) {
    retry();
}
~~~

broadly catching all database failures. Some errors—such as missing tables or bad field mappings—always fail and cause pointless retries.

### SQLSTATE / Error Codes

For deadlocks and serialization failures, each DBMS uses specific error codes (for instance, PostgreSQL uses SQLSTATE codes for serialization failures and deadlocks). To extend retries beyond optimistic locks, base classifiers on your **actual provider/database** and test them; do not treat every `PersistenceException` as transient.

## 24. Spring @Transactional: Retrying Inside the Same Method Is a Common Mistake

Example:

~~~java
@Transactional
public void awardPoints(...) {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            RewardAccount account =
                repository.findById(...).orElseThrow();

            account.addPoints(30);
            entityManager.flush();
            return;

        } catch (OptimisticLockException ex) {
            // Attempt immediate loop.
        }
    }
}
~~~

Problem: the Spring transaction proxy already opened **one transaction spanning the entire method**. Every loop iteration typically shares the same transaction and persistence context, not three independent attempts.

Moreover, the method may `return` **before the transaction interceptor commits**; a commit-time exception surfaces outside the method body, bypassing the inner catch.

### Proper Boundary Placement

~~~text
Non-transactional RetryCoordinator
      |
      +-- calls AttemptService.creditOnce()
      |     @Transactional
      |     -> transaction #1 -> rollback
      |
      +-- backoff
      |
      +-- calls AttemptService.creditOnce()
            @Transactional
            -> transaction #2 -> commit
~~~

The retry coordinator must sit **outside** each attempt's transaction boundary and catch exceptions from the **proxy invocation** after the interceptor handles commit.

## 25. Spring: Two Services Clearly Separating Coordinator and Single Attempt

One organization pattern:

~~~java
package com.example.rewards;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RewardAttemptService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public RewardSnapshot addPointsOnce(
            long tenantId,
            long accountId,
            long amount) {

        RewardAccount account = em.find(
            RewardAccount.class, accountId);

        if (account == null
                || !Objects.equals(
                    account.getTenantId(), tenantId)) {
            throw new AccountNotFoundException(accountId);
        }

        account.addPoints(amount);
        em.flush();

        return new RewardSnapshot(
            account.getId(),
            account.getPoints(),
            account.getVersion()
        );
    }
}
~~~

Here `RewardSnapshot` is constructed inside the method, yet the transaction interceptor commits only **after the method body returns**. The outer caller only receives the result once the proxy finishes handling the transaction; if commit throws an exception, the return value never reaches the caller on the normal path.

Coordinator:

~~~java
package com.example.rewards;

import org.springframework.stereotype.Service;
import org.springframework.transaction.support
    .TransactionSynchronizationManager;

@Service
public class RewardRetryService {

    private final RewardAttemptService attemptService;

    public RewardRetryService(
            RewardAttemptService attemptService) {
        this.attemptService = attemptService;
    }

    public RewardSnapshot addPoints(
            long tenantId,
            long accountId,
            long amount) {

        if (TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                "Retry coordinator must be called outside " +
                "any active transaction");
        }

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return attemptService.addPointsOnce(
                    tenantId, accountId, amount);

            } catch (RuntimeException ex) {
                if (!RetryClassifier.isRetryable(ex)
                        || attempt == 3) {
                    throw ex;
                }
                RetryBackoff.pause(attempt);
            }
        }

        throw new IllegalStateException(
            "No valid execution branch reached");
    }
}
~~~

`RetryClassifier` and `RetryBackoff` are project utilities implementing error classification and backoff as shown in sections 10 and 23. This snippet illustrates responsibility separation rather than a standalone source file with all helper imports.

### Ensuring a Fresh Context

In typical Spring JPA setups, a new transaction using a transaction-scoped EntityManager receives a persistence context bound to that transaction. However, if the application enables **Open EntityManager in View**, extended persistence contexts, or custom EntityManager binding, explicitly verify that stale state is never reused across attempts.

### Avoid Self-Invocation

Do not write inside the same bean:

~~~java
this.addPointsOnce(...); // May bypass the Spring proxy.
~~~

When `@Transactional` is applied via proxy-based AOP, calling `this.method()` bypasses the proxy so transaction annotations may not execute as expected.

## 26. Propagation.REQUIRED, REQUIRES_NEW, and Outer Boundaries

Spring `@Transactional` defaults to `Propagation.REQUIRED`.

### When the Coordinator Has No Transaction

~~~text
Coordinator (non-transactional)
    |
    +-- AttemptService @Transactional(REQUIRED)
    |      -> Spring creates new transaction
    |
    +-- AttemptService @Transactional(REQUIRED)
           -> Next call creates new transaction
~~~

This structure works well when each attempt should be independent.

### When the Caller Already Has a Transaction

~~~text
Outer @Transactional
    |
    +-- Retry coordinator
         |
         +-- AttemptService REQUIRED
               -> joins Outer transaction
~~~

Then the retry coordinator **cannot guarantee a new transaction** merely by calling the method again. If the inner attempt marks rollback-only, the outer transaction is affected as well.

### Should You Switch to REQUIRES_NEW?

`Propagation.REQUIRES_NEW` can open a new physical transaction and suspend the outer transaction:

~~~text
Outer Transaction A
    |
    +-- Inner Transaction B (REQUIRES_NEW) -> COMMIT
    |
    +-- Outer A -> ROLLBACK
~~~

This **breaks atomicity** whenever outer and inner work must commit or roll back together. Do not use `REQUIRES_NEW` as a "quick fix" for retries without understanding the full unit of work.

### Design Approaches

- Place retries at an entrypoint **outside any transaction**, letting each attempt run its own transaction.
- If a large operation consists of multiple atomic steps, rerun that entire operation inside the new attempt transaction.
- If an outer transaction is enforced by a framework, adjust boundary architecture or use appropriate transaction orchestration—never open detached inner commits on your own.

## 27. Spring TransactionTemplate: One Transaction per Callback

A programmatic way to make boundaries explicit is `TransactionTemplate`.

~~~java
package com.example.rewards;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction
    .PlatformTransactionManager;
import org.springframework.transaction.support
    .TransactionSynchronizationManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class RewardTemplateCoordinator {

    private final TransactionTemplate template;

    @PersistenceContext
    private EntityManager em;

    public RewardTemplateCoordinator(
            PlatformTransactionManager manager) {
        this.template = new TransactionTemplate(manager);
    }

    public RewardSnapshot award(
            long tenantId, long accountId, long amount) {

        if (TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                "Coordinator does not accept an outer transaction");
        }

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return template.execute(status -> {
                    RewardAccount account =
                        em.find(RewardAccount.class, accountId);

                    if (account == null
                            || !account.getTenantId()
                                .equals(tenantId)) {
                        throw new AccountNotFoundException(
                            accountId);
                    }

                    account.addPoints(amount);
                    em.flush();

                    return new RewardSnapshot(
                        account.getId(),
                        account.getPoints(),
                        account.getVersion()
                    );
                });

            } catch (RuntimeException ex) {
                if (!RetryClassifier.isRetryable(ex)
                        || attempt == 3) {
                    throw ex;
                }
                RetryBackoff.pause(attempt);
            }
        }

        throw new IllegalStateException(
            "No valid execution branch reached");
    }
}
~~~

`TransactionTemplate.execute(...)` returns **after the transaction manager finishes committing or rolling back** the callback. Because the catch sits **outside the execute call**, it can also handle errors detected at commit time.

### Prerequisites

- `PlatformTransactionManager` is configured for the right JPA/DataSource.
- The injected `EntityManager` is a transaction-scoped proxy bound to the active resource/transaction.
- The coordinator is invoked when **no outer transaction exists**, enforced by the guard above.
- No extended/OSIV context is inadvertently reused; verify settings if present.
- `RetryClassifier` accepts only truly retryable failures.

`TransactionTemplate` defaults to the propagation configured on the template. If using `REQUIRED` when the caller already holds a transaction, the callback joins that transaction **without creating a new boundary**. The guard makes this requirement explicit.

## 28. Spring @Retryable and @Transactional: Advice Ordering Matters

If a project uses Spring Retry, you might consider annotating:

~~~java
@Retryable(...)
@Transactional
public void update(...) {
    // ...
}
~~~

Yet placing both annotations next to each other **does not guarantee each attempt gets a new transaction**. That depends on AOP advice/interceptor ordering and how the bean is invoked.

### Two Orderings with Different Outcomes

**Desired order: Retry outside Transaction.**

~~~text
Retry advice
  attempt 1 -> Transaction advice BEGIN/ROLLBACK
  delay
  attempt 2 -> Transaction advice BEGIN/COMMIT
~~~

**Dangerous order: Transaction outside Retry.**

~~~text
Transaction advice BEGIN
  Retry advice
    attempt 1 -> error, transaction rollback-only
    attempt 2 -> still same transaction
Transaction advice COMMIT -> fails/rolls back
~~~

### Things to Verify

- Spring Retry / Spring AOP version and advisor ordering.
- Are annotations actually invoked through a proxy?
- Do exceptions raised at flush/commit pass through the retry interceptor?
- Is a genuinely new transaction and persistence context created per attempt?
- Is there an enclosing outer transaction?
- Could the retry classifier accidentally catch validation/authorization errors?

When a critical system needs clear transaction behavior, **separating `RetryCoordinator` and transactional `AttemptService`**, or using `TransactionTemplate`, is easier to reason about and test than relying on subtle advice ordering.

## 29. JTA-Managed EntityManager and Retries

In Jakarta EE / JTA, transaction boundaries belong to the container or JTA transaction manager, not `em.getTransaction()`.

Diagram:

~~~text
Non-transactional coordinator
    |
    +-- Calls CDI/EJB service with transaction boundary
    |      -> JTA Transaction #1
    |      -> JTA-managed EntityManager participates
    |      -> conflict, rollback
    |
    +-- Re-invokes business service through container
           -> JTA Transaction #2
           -> Appropriate EntityManager/context for #2
           -> reload, commit
~~~

### Do Not Use EntityTransaction on JTA-Managed EM

Incorrect:

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();
~~~

for a JTA-managed EntityManager.

The right approach is letting the container/JTA transaction manager begin, roll back, and commit independent transactions coordinated by the application—for example via `jakarta.transaction.Transactional` and corresponding propagation semantics/infrastructure.

### Transaction-Scoped vs Extended Persistence Context

With an **extended persistence context**, an EntityManager can retain state across multiple transactions. Therefore starting a new JTA transaction **does not automatically guarantee a clean identity map** like a transaction-scoped context does.

If retries require clean state, design an appropriate persistence-context lifecycle or obtain an explicit new boundary/EntityManager per container rules. Do not assume "new JTA tx = new context" across all setups.

## 30. A New Transaction Does Not Guarantee a Newer Data Snapshot

A new attempt with a fresh EntityManager removes stale first-level cache state from the previous attempt, yet the data it sees remains subject to:

- Database isolation level.
- Transaction snapshots / MVCC.
- Replication lag if reading from a replica.
- Second-level cache if enabled and invalidation is misconfigured.
- Other uncommitted transactions.

### Example

If a transaction reads from a read replica lagging by a few seconds, a new attempt may keep seeing an old version even after primary committed. When retrying an optimistic write, ensure all entity reads and writes run on a resource consistent with the transaction and version check.

### Things to Verify

- Does retry read from primary when about to write to primary?
- Does the provider use caching reliably so fresh versions are visible?
- Does each attempt's transaction obtain a fresh snapshot under the DBMS/isolation level?
- Are there extended persistence context or OSIV traps reusing stale state?

**A fresh context is necessary, but it does not replace a consistent database read/write architecture.**

## 31. @OptimisticLocking and Hibernate-Specific Behavior

Standard JPA recommends `@Version`. Some providers also support optimistic locking modes without a version column, using all or dirty columns to detect conflicts.

For example, Hibernate offers related extensions such as:

- `@DynamicUpdate` to adjust columns in the SQL UPDATE `SET` clause.
- Provider-specific optimistic locking strategies based on dirty/all columns in certain cases.

These extensions **do not yield the same portable contract** as a consistent `@Version`. When writing a retry classifier, know what errors the provider throws and when.

Do not generalize `@Version` examples into assuming every entity has a numeric version, nor drop the requirement for rollback and a fresh context after transaction failure.

## 32. Optimistic Conflict, Lock Timeout, and Deadlock Differ

An operation can fail due to:

~~~text
Optimistic conflict:
  UPDATE ... WHERE version=7 affects 0 rows

Deadlock:
  Two transactions hold locks and wait for each other

Lock timeout:
  Waiting for lock exceeds limit

Serialization failure:
  DBMS disallows a transaction history from committing under SERIALIZABLE
~~~

All of these may call for retrying **a whole new transaction** when appropriate, yet:

- Error codes / exceptions differ.
- Retry policies may differ.
- Root causes to monitor differ.
- Some databases mark transactions aborted and require rollback.

### SQLSTATE Example

PostgreSQL exposes SQLSTATE codes for serialization failures and deadlock detection. However, never hardcode one SQLSTATE assuming it applies to every DBMS/JDBC driver. Infrastructure-level classifiers must be tested against your production stack.

### Do Pessimistic Exceptions Always Roll Back the Entire Transaction?

Some lock timeouts are specified by JPA/providers at statement level, while others trigger transaction rollback. For a retry strategy **after transaction failure**, the safest approach is letting the attempt boundary enforce rollback/cleanup; never blindly proceed inside a transaction whose state is uncertain.

## 33. Retries and Transaction Isolation

With optimistic locking, an attempt may do:

~~~text
BEGIN
SELECT account(version=7)
...
UPDATE WHERE version=7
COMMIT
~~~

When retrying:

~~~text
BEGIN NEW transaction
SELECT account(version=8)
...
UPDATE WHERE version=8
COMMIT
~~~

If the application keeps a single `SNAPSHOT` / `REPEATABLE READ` transaction and merely calls `clear()`, subsequent queries may still read the **same stale snapshot** depending on the DBMS, even though the identity map was emptied.

### Why Is a New Transaction More Important Than Calling find Again?

Because a new transaction creates a new isolation/commit scope. In MVCC systems, the fresh transaction's snapshot can observe prior commits. While **dependent on DBMS/isolation**, this is the right model giving the application a chance to update from current state.

### SERIALIZABLE and Retries

Under `SERIALIZABLE`, a transaction can be rolled back for a serialization conflict even without updating the exact same versioned entity. If business logic permits, retry the **entire transaction**, not just one SQL statement.

## 34. Do Not Use REQUIRES_NEW Inside a Transaction Executing a Larger Business Workflow

CheckoutService example:

~~~text
Outer Transaction:
  Insert Order
  Reserve Inventory
  Create PaymentRecord
  Commit
~~~

If ReserveInventory is retried using a `REQUIRES_NEW` service that commits independently:

~~~text
Outer TX:
  Insert Order (uncommitted)
  |
  +-- Inner TX:
        Reserve Inventory
        COMMIT
  |
  Outer TX encounters an error
  ROLLBACK
~~~

inventory gets deducted even though no Order exists. That **breaks atomicity**, even though the inner retry succeeded.

### Solution

Place retries **outside the entire checkout operation**, so each attempt opens a new transaction containing **all** checkout database writes:

~~~text
Retry CheckoutCoordinator
    |
    +-- Attempt #1:
    |     BEGIN
    |     Insert Order
    |     Reserve Inventory
    |     PaymentRecord
    |     CONFLICT -> ROLLBACK
    |
    +-- Attempt #2:
          BEGIN
          Insert Order
          Reserve Inventory
          PaymentRecord
          COMMIT
~~~

All external side effects outside the DB must still be coordinated separately via outbox/idempotency.

## 35. Retries with Cascades and Entity Relationships

A transaction rarely touches just one row:

~~~text
PurchaseOrder
   |
   +-- OrderLine#1
   +-- OrderLine#2
   |
   +-- InventoryItem
~~~

If the transaction has:

- `persist(order)`.
- `persist(lines)` via cascade.
- Deducted stock through managed InventoryItem.
- Incremented InventoryItem's version.

and then one step hits an optimistic conflict, **never retry only InventoryItem** while keeping the rolled-back Order/Lines.

### Why Is the Old Object Graph Unsuitable?

After rollback, newly persisted entities may still carry generated IDs in RAM even though those rows were undone in the database. Collection ownership and cascade state are no longer a valid snapshot for a new unit of work.

In the new attempt, reconstruct or reload the graph from the business command. Never merge a dirty/managed graph from a failed attempt and assume relationships are cleanly restored.

### Generated IDs Can Have Gaps

Database sequence/identity values allocated in a rolled-back attempt need not be reclaimed. Retries may obtain a different Order ID or leave gaps in sequences. **Contiguous IDs are not a transactional guarantee.**

## 36. Retries and @Version on the Aggregate Root

An operation updating an `OrderLine` might not automatically increment `PurchaseOrder.version` across all providers/mappings.

If the invariant requires aggregate-level protection at Order level, the application may invoke:

~~~java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

inside the appropriate transaction to force incrementing the root version under supported semantics.

### Notes

- Not every collection mutation increments the owner's version under all mappings/providers.
- A native write straight to `OrderLine` can bypass `Order`'s optimistic version.
- Retrying based on `Order` version helps only if **all relevant writers** follow the aggregate protocol.
- If an invariant spans multiple rows without a shared parent/version row, another lock, constraint, or isolation strategy is needed.

**Retries cannot fix a concurrency protocol that lacks invariant protection.** Retries only try again once a conflict has been detected.

## 37. When Contention Is High, Should You Switch to Pessimistic Locking?

Suppose a `RewardAccount` receives thousands of point credits per second. Many optimistic attempts updating the same row can trigger heavy conflicts and retries.

Alternative approaches:

~~~java
RewardAccount account = em.find(
    RewardAccount.class,
    id,
    LockModeType.PESSIMISTIC_WRITE);
~~~

Or for simple addition:

~~~sql
UPDATE reward_accounts
SET points = points + :amount,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant;
~~~

### Comparison

| Option | Pros | Trade-offs |
| --- | --- | --- |
| `@Version` + retry | Holds no read-time lock; good when conflicts are rare | Can cause many rollbacks |
| `PESSIMISTIC_WRITE` | Coordinates access before editing | Lock waits, deadlocks, lower throughput |
| Atomic UPDATE | Fewer round-trips for simple add/subtract | Bypasses managed state; manual version/invariant management |
| Queue per key | Prevents multiple writers on the same row | Adds latency and complexity |
| Event ledger / append-only | Records every change as an event | Requires projections/aggregation and consistency policy |

"More retries" is not always better. When conflicts mount, revisit data modeling, locking mechanisms, and hotspots instead of merely raising `maxAttempts`.

## 38. Atomic Updates Do Not Require Optimistic Retries in the Same Way

For pure addition:

~~~sql
UPDATE reward_accounts
SET points = points + :amount,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant;
~~~

the operation reads and updates the **database's current value inside the UPDATE statement itself**. With the DBMS coordinating appropriate row locks/isolation, it avoids assigning absolute values computed from a stale snapshot.

However:

- It does not enforce business rules outside the SQL predicate.
- Idempotency is still required to prevent duplicate events.
- It can still fail due to lock timeout, deadlock, or constraints.
- Previously loaded JPA managed `RewardAccount` instances become stale.
- Version must be incremented/coordinated manually since bulk/native SQL bypasses automatic `@Version`.

This is an option to **reduce optimistic retry pressure** for a specific class of operations, not a universal fix for every domain workflow.

## 39. Does a New Transaction Need to Use the Same DB Connection?

No. When an attempt finishes, the connection can return to the pool; the next attempt may receive either the same physical connection or a different one. What the application must guarantee is:

- Each attempt has an **independent transaction boundary**.
- EntityManager/context holds no stale state across attempts.
- The entire operation targets the right database/resource and tenant.
- The transaction manager can commit/roll back cleanly.

Forcing retries to pick a different physical JDBC connection is **not the core requirement**. A pooled connection can be reused safely once rolled back and session state is properly reset; transactions remain distinct transactions.

### The Real Issue

If the old connection/session remains in an aborted transaction state or has not rolled back, running a "retry" on it does not mean starting a fresh transaction successfully. The transaction manager must close/roll back/reset resources cleanly before the next attempt.

## 40. Request Isolation and UI Optimistic Conflicts

Having retries in the backend does not mean the UI should always receive success.

### Background Job Case

An event "customer completed lesson, +10 points" has an idempotency key and clear additive semantics. The service can safely retry a few times upon collision.

### Admin Page Case

A user edits an order:

~~~text
expectedVersion=3
currentVersion=4
~~~

The service must not turn 409 into an automatic retry writing against version 4. Users need to know someone else modified the data.

### Automatic Fee/Price Calculation Case

If the backend recomputes a fee from fresh order state within a well-defined invariant workflow, retrying may be reasonable—provided limits, promotions, totals, and customer-agreed terms are re-checked. Do not merely "re-add a number" when underlying state changed.

## 41. Basic Test: Two EntityManagers Reading the Same Old Version

To test optimistic conflicts, use **two EntityManagers and two independent transactions**.

Fixture:

~~~text
RewardAccount#10:
    points=200
    version=4
~~~

Diagram:

~~~text
EM_A / TX_A                           EM_B / TX_B
----------------------------------    ----------------------------------
BEGIN                                 BEGIN
find(id=10) -> 200,v=4                find(id=10) -> 200,v=4
addPoints(30)                         addPoints(50)
flush / commit -> 230,v=5
                                      flush/commit -> conflict
                                      rollback
~~~

Expectations:

- A commits.
- B is rejected due to stale version (or DBMS raises the corresponding conflict).
- The committed database never ends up storing 250.
- Retrying B in a **new** transaction/context reads 230 and computes 280 if the operation is allowed.

### Why Not Share One EntityManager?

An EntityManager is not designed for concurrent cross-thread access. Two transactions require two independent contexts. A test sharing one EM risks testing the identity map rather than real optimistic concurrency.

## 42. RESOURCE_LOCAL Integration Test Skeleton

The snippet below illustrates two contexts reading stale state concurrently; coordinate transactions according to your DBMS to avoid unintended snapshot/lock retention:

~~~java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    emA.getTransaction().begin();
    emB.getTransaction().begin();

    RewardAccount a =
        emA.find(RewardAccount.class, accountId);
    RewardAccount b =
        emB.find(RewardAccount.class, accountId);

    // Both read the same version before A commits.
    a.addPoints(30);
    b.addPoints(50);

    emA.flush();
    emA.getTransaction().commit();

    boolean conflictDetected = false;
    try {
        emB.flush();
        emB.getTransaction().commit();
    } catch (OptimisticLockException ex) {
        conflictDetected = true;
        if (emB.getTransaction().isActive()) {
            emB.getTransaction().rollback();
        }
    }

    if (!conflictDetected) {
        throw new AssertionError(
            "Expected optimistic conflict");
    }
} finally {
    if (emA.getTransaction().isActive()) {
        emA.getTransaction().rollback();
    }
    if (emB.getTransaction().isActive()) {
        emB.getTransaction().rollback();
    }
    emA.close();
    emB.close();
}
~~~

### Limitations of This Skeleton

- You must import `jakarta.persistence.OptimisticLockException`, `EntityManager`, `BigDecimal`/other types if used.
- Providers may wrap optimistic exceptions inside another exception or throw at commit.
- Some DBMS/isolation levels report serialization failure instead of `OptimisticLockException`.
- If a test framework auto-rolls back an outer transaction or shares a persistence context, the test may fail to reproduce conflicts.
- Do not catch any arbitrary `RuntimeException` and declare optimistic locking works.

Production tests should run against a real DBMS/provider, clean up resources properly, and assert exact exception classification matching the stack.

## 43. A More Important Test: Does a Retry Actually Read Fresh State?

After B's conflict, create another EntityManager:

~~~java
EntityManager retryEm = emf.createEntityManager();

try {
    retryEm.getTransaction().begin();

    RewardAccount fresh =
        retryEm.find(RewardAccount.class, accountId);

    // Expected after A's commit:
    assertEquals(230L, fresh.getPoints());

    fresh.addPoints(50);
    retryEm.flush();
    retryEm.getTransaction().commit();
} finally {
    if (retryEm.getTransaction().isActive()) {
        retryEm.getTransaction().rollback();
    }
    retryEm.close();
}
~~~

This is JUnit-style pseudocode assuming an appropriate fixture. Afterward, open a **separate verification EntityManager**:

~~~text
Expected:
    points=280
    version=6 (if started at v=4 and each update incremented by one)
~~~

Exact version increments depend on provider rules/version strategy and should not be hardcoded universally across all providers or version types. With common `Long @Version`, asserting two successful updates advance the version appropriately can be tested for your stack.

### Verifying What Matters

The test must prove B added 50 **onto 230**, rather than:

- Overwriting 250 from a stale snapshot.
- Adding 50 twice on an old object already holding 250.
- Using the same stale persistence context.

## 44. Testing the Retry Coordinator and Transaction Count

A unit test can mock `RewardAccountWriter.addPointsOnce`:

~~~text
Call 1 -> throw OptimisticLockException
Call 2 -> return RewardSnapshot
~~~

The test verifies the coordinator:

- Retries up to the configured max attempts.
- Does not retry validation errors.
- Does not back off before the first attempt.
- Stops immediately on success.
- Rethrows the original/appropriate exception upon exhaustion.

However, a mock test **does not prove new transactions or contexts**. An integration test must verify:

1. The writer creates a new EntityManager in `RESOURCE_LOCAL`, or Spring transaction manager opens a new transaction.
2. The previous transaction rolled back before the next attempt.
3. The entity version actually changed and the new attempt reloaded it.
4. No database side effects were persisted twice.

### SQL Logging and Transaction IDs

Logs/metrics can observe begin/rollback/commit, EntityManager creation, and SQL:

~~~text
attempt=1 transaction=txA SELECT version=4
attempt=1 transaction=txA UPDATE conflict
attempt=1 transaction=txA ROLLBACK
attempt=2 transaction=txB SELECT version=5
attempt=2 transaction=txB UPDATE success
attempt=2 transaction=txB COMMIT
~~~

Never put sensitive data or session credentials into production logs.

## 45. Testing Failures After Related Entities Were Created

Suppose the operation runs:

~~~text
BEGIN
  INSERT RewardEvent
  UPDATE RewardAccount
  INSERT OutboxEvent
COMMIT
~~~

When updating the account hits an optimistic conflict, the entire transaction rolls back. Tests must verify:

- The failed attempt's `RewardEvent` does not exist after rollback.
- The failed attempt's `OutboxEvent` does not exist.
- The account reflects the winning transaction's committed write.
- The retry inserts the rows **exactly once** upon commit.
- Unique `request_key` continues preventing duplicates if the request is resent.

### Avoid Asserting on Stale Java Objects

Never call `emFailed.find()` on a rolled-back persistence context to assert database contents. Open a new verification context/transaction and read committed state.

## 46. Concurrent Testing with a Barrier / Latch

To test true parallel contention:

~~~text
Worker A                        Worker B
----------------------------    ----------------------------
BEGIN                           BEGIN
find account v=4                find account v=4
     \                            /
      \ ---- CountDownLatch ---- /
       \                        /
addPoints(30)                  addPoints(50)
flush/commit                   flush/commit
~~~

Never rely on `Thread.sleep(...)` assuming B finished reading before A; timing depends on CPU and scheduler. Use barriers/latches to enforce exact coordination.

### Notes

- Both threads use separate EntityManagers/transactions.
- Test pool has enough connections.
- Configure timeouts to prevent hung test harnesses.
- Observe commits, rollbacks, and exact error types.
- Ensure assertions cannot deadlock if one worker fails before releasing a barrier.
- Read final state through a new context.

If your test database has different snapshot behavior, adjust the timeline so both genuinely read the old version before either commits.

## 47. When Immediate Retries Cannot Keep Up, What Next?

A heavily loaded system may face too many conflicts or resource pressure. After bounded attempts:

1. Return a domain conflict/busy error and let the caller decide.
2. For idempotent background jobs, re-enqueue onto a queue with a retry policy.
3. Use longer scheduler backoff instead of blocking HTTP threads.
4. Revisit hot-row data design, locking strategies, or atomic UPDATEs.
5. Track conflict rates per entity/key to pinpoint hotspots.

### Never Auto-Schedule a Non-Idempotent Task

If a job charges a payment or sends a notification outside the database transaction, a unique state/key must exist before asynchronous retries. "Retry in 5 minutes" does not automatically make side effects safe.

## 48. Observability: What Should Be Measured?

In production, monitor:

- Optimistic conflict rates per operation/entity.
- Average attempt counts and attempt distribution.
- Post-retry success rate.
- Requests exhausting retry budgets.
- Latency of the first attempt vs total operation.
- Backoff duration.
- Deadlocks / serialization / lock timeouts distinguished from optimistic conflicts.
- Duplicate request keys and idempotency hits.
- Transaction rollbacks and commit failures.
- Hotspot keys, while avoiding logging sensitive information directly.

### Diagnostic Indicators

| Observation | Hypothesis to Investigate |
| --- | --- |
| High conflict on one account | Hotspot, single-row aggregate contention |
| Retries succeed, yet latency spikes | Too many contenders / backoff / DB contention |
| Conflicts almost always keep failing | Logic/version mapping bug or broken transaction boundary |
| Duplicate notifications appear | Side effects sit outside transaction/idempotency |
| 409 spikes after deployment | Changed fetch/version/DTO contract or clients sending stale versions |
| Every retry attempt still SELECTs old version | Cache/snapshot/context reuse or replica lag |

Never log only `"retry=2"` without knowing whether the prior transaction rolled back or whether the request had actually committed.

## 49. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong / Risky | Alternative |
| --- | --- | --- |
| Catch `OptimisticLockException` and call `em.flush()` again | Transaction may be rollback-only, entity stale | Roll back, new transaction/context |
| Call `em.clear()` thinking the transaction is reset | Clear neither rolls back nor starts a new TX | New transaction boundary |
| Retry using a dirty entity from the failed attempt | Stale state and computed values | Retry from business command and reload |
| Retry loop inside a single `@Transactional` method | Shared transaction/context | Coordinator outside TX, separate attempts |
| Call `this.transactionalMethod()` | May bypass Spring proxy | Call through appropriate bean/proxy |
| Use `REQUIRES_NEW` nested inside an outer unit of work | Detached commits break atomicity | Retry the entire outer unit |
| Retry every `RuntimeException` | Masks schema/validation/auth errors | Controlled retry classifier |
| Infinite retry loop | Retry storm, overload | Bounded attempts/deadline/backoff |
| Sleep while transaction remains active | Holds locks/connections too long | Backoff after rollback |
| Auto-retry stale UI updates | Overwrites another user's decision | 409/412, UI resolution |
| Rely solely on `@Version` without GET `expectedVersion` | Multi-request stale forms slip through | ETag/If-Match or body version |
| Retry an already-committed request after lost response | Duplicates business effect | Idempotency key / outcome lookup |
| Send email before attempt commits | Duplicate/spurious emails despite rollback | Transactional outbox |
| Bulk SQL omitting version increments/checks | JPA unaware of non-managed writes | Unified concurrency protocol |
| Write absolute values calculated from old snapshots | Lost updates can still occur | Recompute on fresh entity or atomic SQL |
| Retry without re-checking stock/credit limits | Business invariants may have changed | Revalidate in every attempt |
| Share an EntityManager across threads | Not thread-safe, corrupted context | Dedicated EM per TX/thread |
| Rely on caches for latest version | Can be stale | Fresh context, sound cache/DB policy |
| Test retries with mocks only | Does not prove DB/version checks | Two-transaction integration tests |
| Return success right after setters/flush | Commit can still fail | Confirm after transaction boundary |

## 50. Pre-Production Checklist for Retries

1. **Define the retry scope:** one SQL statement, one entity, or the entire unit of work?
2. **Classify exceptions:** optimistic conflict, deadlock, serialization, lock timeout, business error.
3. **Check retry semantics:** is the operation safely recomputable?
4. **Design an immutable command:** tenant, entity ID, amount/delta, request key.
5. **Protect against stale human decisions:** `expectedVersion`/ETag for form editing.
6. **Start a fresh transaction per attempt.**
7. **Use a fresh persistence context or guarantee zero stale state remains.**
8. **Reload current data and revalidate invariants.**
9. **Place the retry coordinator outside transactions so it catches commit errors.**
10. **Never use `REQUIRES_NEW` to break outer atomicity.**
11. **Complete rollback before backoff.**
12. **Set bounded attempts and deadlines.**
13. **Apply backoff/jitter under contention.**
14. **Verify tenant/ACL on every attempt.**
15. **Increment/check `@Version` on every relevant write path.**
16. **Design idempotency keys against duplicate requests.**
17. **Move external side effects to an outbox/idempotent worker.**
18. **Verify commit outcome when commit failure leaves status ambiguous.**
19. **Integration-test with two real EntityManagers/transactions.**
20. **Monitor conflict rates and throughput/latency impact.**

## 51. Practice Exercises

### Exercise 1 — Where Is the Bug?

~~~java
@Transactional
public void add(...) {
    for (int i = 0; i < 3; i++) {
        try {
            account.addPoints(30);
            em.flush();
            break;
        } catch (OptimisticLockException ex) {
            em.clear();
        }
    }
}
~~~

**Hint:** the loop remains inside the same transaction; after an optimistic conflict it may be rollback-only; `account` is stale; `clear` does not create a new transaction.

### Exercise 2 — Transaction or EntityManager?

An application rolls back the old transaction yet keeps an extended EntityManager holding a dirty `RewardAccount`. Is it ready to retry?

**Hint:** no; stale state/context lifecycle must be handled and fresh data loaded inside a new transaction.

### Exercise 3 — Recomputing from Fresh State

Initially `points=200, v=4`. A adds 30 and commits. B tries to add 50 and conflicts. Should B write 250 or 280 when retrying?

**Hint:** read 230, then add 50 to get 280.

### Exercise 4 — Deducting Points and Invariants

Initially `points=100`. A deducts 80 and commits. B intended to deduct 50 and conflicted. Upon retry B reads `points=20`. Should it proceed with deducting 50?

**Hint:** no; sufficient balance is an invariant that must be re-checked; return a business error.

### Exercise 5 — Where to Catch in Spring?

Why might a `try/catch` **inside** a `@Transactional` service fail to catch an optimistic conflict thrown at commit?

**Hint:** the transaction interceptor commits after the method body returns; catch at a coordinator outside the proxy invocation.

### Exercise 6 — Propagation

A retry coordinator invokes a `@Transactional(REQUIRED)` method three times, yet the coordinator runs inside an outer `@Transactional`. Are three physical transactions guaranteed?

**Hint:** no; `REQUIRED` joins the outer transaction.

### Exercise 7 — REQUIRES_NEW

An outer checkout transaction persists an Order; an inner `REQUIRES_NEW` deducts stock and commits. The outer rolls back. How can the result be wrong?

**Hint:** stock is deducted while the Order is aborted; retry/run the entire checkout as one transaction.

### Exercise 8 — Backoff Timing

Should you sleep before or after rolling back the failed transaction?

**Hint:** after rollback and resource release; never hold locks/transactions while sleeping.

### Exercise 9 — Error Categories

A retry classifier treats every `PersistenceException` as transient. What is the risk?

**Hint:** retrying schema/mapping/constraint errors that can never resolve on their own.

### Exercise 10 — Stale Form

Client B submits `expectedVersion=7`; the server loads the current Product at `version=8`. Should it auto-retry and apply B's price?

**Hint:** generally no; return 409 or 412 per the API contract for the user to resolve.

### Exercise 11 — Commit Outcome

A client loses network connectivity after COMMIT and does not know whether the transaction committed. Should it retry a point-addition operation lacking an idempotency key?

**Hint:** no; it could credit twice.

### Exercise 12 — Idempotency Key

Why is `SELECT` to check if a request key exists followed by `INSERT` unsafe under two concurrent requests?

**Hint:** both can concurrently SELECT "not found"; a `UNIQUE` constraint and duplicate-outcome lookup are needed.

### Exercise 13 — Outbox

An attempt sends an email before hitting an optimistic conflict, and the retry sends the email again. Why is this a bug even if the final database state is right?

**Hint:** email is an external side effect that is not rolled back; use outbox/idempotency.

### Exercise 14 — New Context

Can `em.clear()` followed by `em.find()` inside a rollback-only transaction substitute for a fresh retry?

**Hint:** no; the transaction has still failed.

### Exercise 15 — Provider Exceptions

A Spring app catches only `jakarta.persistence.OptimisticLockException` directly. Might it miss optimistic conflicts?

**Hint:** yes; Spring/providers may translate or wrap exceptions, especially at commit.

### Exercise 16 — Counting Attempts

If `maxAttempts=3`, does "3" mean 3 retries after the first try or 3 total attempts?

**Hint:** define it clearly. In this lesson's examples, there are at most **3 total attempts** (initial try + up to two retries).

### Exercise 17 — Hotspot

A `RewardAccount` sees thousands of credits per second, and most optimistic attempts fail. Should you just bump `maxAttempts` from 3 to 100?

**Hint:** no; look into atomic SQL, queues/partitioning/pessimistic locks, or redesigning the hotspot.

### Exercise 18 — Batch Update

A bulk JPQL UPDATE modifies `points` without incrementing `@Version`. Will older JPA transactions reliably detect it?

**Hint:** no; every writer must obey the concurrency protocol.

### Exercise 19 — Entity Graph from Old Attempt

An attempt persists an Order and OrderLines, then rolls back. Should that graph be merged into the new attempt as a valid retry?

**Hint:** not by default; the object graph retains old generated IDs and pending state. Rebuild from the business command.

### Exercise 20 — Testing Concurrency

How do you ensure both transactions read `version=4` before either commits?

**Hint:** use two EntityManagers/transactions and coordinate the read point via barrier/latch or explicit test ordering; never share an EM.

### Exercise 21 — TransactionTemplate

If `TransactionTemplate` uses `REQUIRED` and the caller already has a transaction, will the callback certainly open a new transaction?

**Hint:** no; the callback may join it. Place the coordinator outside any outer TX or configure boundaries appropriately.

### Exercise 22 — API Success

A service calls `em.flush()` successfully and returns 200 before the transaction manager commits. Is the write guaranteed committed?

**Hint:** no; commit can still fail. Confirm success outside the transaction boundary.

### Exercise 23 — Caching

A new attempt opens an EntityManager yet still reads an old version via cache or replica. What can be checked?

**Hint:** examine read/write consistency, cache invalidation, replica routing, and isolation.

### Exercise 24 — Row-Level vs Aggregate Invariant

Two transactions modify different OrderLines yet jointly exceed the Order's total limit. Is per-Line `@Version` sufficient?

**Hint:** not necessarily; protect the shared aggregate/invariant via root version, locks, or appropriate constraints/isolation.

### Exercise 25 — One Unit of Work

An operation increments points, inserts a `RewardEvent`, and inserts an `OutboxEvent`. If a conflict happens on the points update, which steps should the retry repeat?

**Hint:** the entire business transaction, with an idempotency key to prevent duplicate events when outcomes are unclear.

## 52. Decision Summary: Retry or Stop?

~~~text
Operation fails
        |
        v
Is the error a retryable concurrency conflict?
        |
     +-- NO ---> Return the real error, do not retry blindly.
        |
       YES
        |
        v
Did the prior attempt certainly roll back, with no
commit-outcome uncertainty or external side effects?
        |
     +-- NO ---> Check idempotency/outcome,
        |        compensate if needed.
        |
       YES
        |
        v
Is the business command safe to recompute?
        |
     +-- NO ---> Return conflict, prompt the user
        |        or another workflow to decide.
        |
       YES
        |
        v
Are attempts / deadline exhausted?
        |
     +-- YES --> Stop, return appropriate conflict/busy error.
        |
       NO
        |
        v
ROLLBACK + close failed context
        |
        v
Backoff (outside transaction)
        |
        v
BEGIN new transaction/context
        |
        v
SELECT fresh state + revalidate invariants
        |
        v
Re-execute entire unit of work
        |
        v
COMMIT or handle next conflict
~~~

### Quick Reference Table

| Scenario | Action to Consider |
| --- | --- |
| `OptimisticLockException` on idempotent additive operation | Roll back, new context, reload, bounded retry |
| `OptimisticLockException` during user form edit | Return conflict, do not silently overwrite |
| Transaction rollback-only | Do not proceed, roll back |
| Dirty entity from failed attempt | Never reuse as retry data |
| Spring retry placed inside `@Transactional` | Move retry outside transaction boundary |
| Retry inside outer transaction with multiple workflows | Retry entire outer unit, avoid detached inner commits |
| Tight retries on a hot row | Backoff/jitter, measure contention |
| Retrying a request that may have committed | Idempotency / outcome lookup |
| Email/payment/message outside transaction | Outbox / idempotency / compensation |
| Native/bulk writer ignoring version | Fix concurrency protocol |
| Retry under `SERIALIZABLE` | New transaction and revalidate all reads |
| Need verification | Two-context integration test checking committed state |

## Conclusion

**Retrying with a new transaction and context when appropriate** is the natural follow-up to a sound optimistic locking design: when an attempt fails, end the old transaction, discard the stale persistence context, reload modified data, and **re-execute the entire business decision** inside an independent transaction. Merely calling `flush()`, `merge()`, or mutating the stale entity fails to clear rollback-only state and risks incorrect values.

However, **not every conflict should be retried automatically**. For idempotent additive operations, bounded retries with backoff are an effective recovery strategy. For edits submitted from stale forms, silent retries defeat the purpose of `@Version`; use `expectedVersion`/ETag and let the user resolve conflicts. When `COMMIT` outcomes are unclear or external side effects exist, rely on idempotency, outboxes, and outcome lookups instead of replaying blindly.

Most importantly, **place the retry coordinator outside each attempt's transaction, keep the unit of work atomic, revalidate invariants against fresh state, and test with multiple real transactions and persistence contexts**. Doing so equips the application to handle concurrent conflicts predictably without silently losing updates or duplicating business effects.
