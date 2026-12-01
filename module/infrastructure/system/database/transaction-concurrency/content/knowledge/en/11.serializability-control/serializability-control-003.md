# Checking Read Sets and Write Sets During Transaction Validation

In serializability control, a transaction may read data at one point in time and only request a commit later after finishing its computations. During that interval, another transaction may have modified the data on which the current transaction relied. If the DBMS simply writes the changes without re-checking what the transaction read, the committed outcome may not be equivalent to any valid serial execution order.

One approach is **Optimistic Concurrency Control (OCC)**. Transactions are allowed to read and compute first; when preparing to commit, the DBMS checks the read set and write set to determine whether the transaction can be accepted while preserving serializability.

## 1. What Do the Read Set and Write Set Represent?

For a transaction T, we typically track two data sets:

- **Read Set RS(T):** the data items that the transaction read from the database during execution. Each read item needs to be associated with the version or timestamp that the transaction actually observed.
- **Write Set WS(T):** the data items that the transaction intends to insert, update, or delete. In OCC, changes are typically held in a private workspace before being published to the database.

For example, a transaction calculates the order total from product price and quantity:

~~~sql
BEGIN;

SELECT price
FROM product
WHERE product_id = 7;

SELECT quantity
FROM cart_item
WHERE product_id = 7;

UPDATE purchase_order
SET total_amount = 500
WHERE order_id = 91;

COMMIT;
~~~

If the read values come from the database, this can be modeled as:

- RS(T) = {product(7).price, cart_item(7).quantity}
- WS(T) = {purchase_order(91).total_amount}

These sets tell the DBMS which data the transaction depended on and which data it intends to change. When another transaction modifies an item in the read set, the current decision may be based on stale data. When two transactions write the same item, there is a risk of overwriting or violating the intended execution order.

In real implementations, a read set may store row keys with versions, page IDs, index ranges, or evaluated predicates. A write set may store keys, operations, and new values. The representation depends on the storage engine and concurrency control mechanism.

## 2. The Three Phases of Optimistic Concurrency Control

OCC is commonly described in three phases:

1. **Read phase:** the transaction reads data and computes. Changes are written to a private workspace; they are not yet published to other transactions.
2. **Validation phase:** when the transaction requests a commit, the DBMS checks whether its reads and writes conflict with concurrently running transactions.
3. **Write phase:** if validation succeeds, the DBMS applies the transaction's changes atomically. If it fails, the transaction is aborted and may be retried.

~~~mermaid
flowchart TD
    A["Start transaction"] --> B["Read phase: read data, record RS"]
    B --> C["Compute, prepare private WS"]
    C --> D["Validation phase: check RS and WS"]
    D --> E{"Validation passed?"}
    E -->|Yes| F["Write phase: atomically publish changes"]
    E -->|No| G["Abort transaction"]
    F --> H["Commit"]
    G --> I["Rollback and possibly retry"]
~~~

The idea behind OCC is avoiding having to lock all data up front. The system lets transactions read and compute concurrently, then checks for conflicts at confirmation time. This can be effective when write conflicts are rare. If data is frequently contended, the number of transactions that must roll back and retry can increase significantly.

## 3. Why Re-Check at Commit Time?

Suppose the initial account balance is 1,000. T1 reads the balance and plans to subtract 200. While T1 is computing, T2 subtracts 500 and commits.

**T1:**

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 10;

-- T1 reads 1000 and computes the new balance as 800.
-- Changes are not published yet.

UPDATE account
SET balance = 800
WHERE account_id = 10;

COMMIT;
~~~

**T2 running concurrently:**

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 500
WHERE account_id = 10;

COMMIT;
~~~

Suppose T2 commits before T1 completes validation. T1 computed the value 800 from the old balance of 1,000, whereas the current balance after T2 is 500. If T1 overwrites with 800 without checking, T2's deduction of 500 can be lost.

Using the data set model:

- RS(T1) contains account(10).balance.
- WS(T1) contains account(10).balance.
- WS(T2) also contains account(10).balance.

When T1 validates after T2 has written, the DBMS recognizes that T2 modified data that T1 read. T1 must be handled according to the validation rule—typically aborted so it re-reads the new balance and recomputes. T1 must not simply replay the value 800.

This example illustrates read–write and write–write conflicts on the same item. In a real system, an additive/subtractive `UPDATE` statement may be executed using locking and computed on the current value; exact behavior depends on the statement, isolation level, and engine. The goal of this example is to illustrate the case where an application computes a new value from previously read data and then writes an absolute value.

## 4. Types of Intersections Between Read Sets and Write Sets

When comparing two transactions Ti and Tj, the following relationships may arise:

| Set Relationship | Meaning | What to Examine |
|---|---|---|
| RS(Ti) ∩ RS(Tj) | Both read the same item | Normally non-conflicting since no write occurs |
| RS(Ti) ∩ WS(Tj) | Ti reads an item that Tj writes | May cause Ti to rely on a stale version |
| WS(Ti) ∩ RS(Tj) | Ti writes an item that Tj reads | Serial order must reflect which transaction read before the write occurred |
| WS(Ti) ∩ WS(Tj) | Both write the same item | Requires coordination to avoid overwrites or non-serializable results |

An intersection between a read set and a write set is a signal to check, but not every intersection automatically means a transaction must be aborted. Start time, end time, validation time, and the version read by the transaction determine whether a valid serial order exists.

For example, suppose Tj committed before Ti began. Ti reads the new version created by Tj. Even though RS(Ti) and WS(Tj) share the same item, Tj before Ti is a valid order. Conversely, if Ti read the old version and Tj later wrote and committed while Ti was still running, accepting Ti in the order Tj before Ti is invalid if Ti used the stale value.

Therefore, the validator must combine set intersections with timing or version information; simply checking whether two sets overlap is not enough.

## 5. Checking by Validation Order in OCC

A common OCC algorithm chooses the serial order according to the time each transaction passes validation. Let Ti be the transaction currently seeking validation. For each transaction Tj that passed validation before Ti, the validator examines when Tj completed relative to when Ti started and when Ti validates.

The conditions are commonly described as follows:

| Case for Tj | Condition for Ti to Be Accepted in the Order Tj Before Ti |
|---|---|
| Tj finished before Ti started | No overlapping execution window; no intersection check needed for this pair |
| Tj finished after Ti started but before Ti validates | RS(Ti) ∩ WS(Tj) must be empty |
| Tj is still executing when Ti validates | RS(Ti) ∩ WS(Tj) must be empty and WS(Ti) ∩ WS(Tj) must be empty |

Explanation:

**Case 1 – Non-overlapping**

Tj committed and finished before Ti began. Since Ti started afterward, it can read a state that already includes Tj's changes. The two transactions have a clear order: Tj then Ti.

**Case 2 – Tj finished while Ti was running**

Ti may have read some data before Tj committed. If Tj wrote to an item that Ti read, Ti may be relying on an old version. Therefore, we must ensure:

RS(Ti) ∩ WS(Tj) = ∅

If the two sets intersect, Ti cannot validly be considered to have run after Tj given the values it actually read.

**Case 3 – Tj is still running when Ti validates**

In addition to ensuring Ti did not read an item that Tj writes, we must prevent both transactions from writing the same item:

RS(Ti) ∩ WS(Tj) = ∅

WS(Ti) ∩ WS(Tj) = ∅

If Tj is still writing and the two write sets intersect, the system cannot arbitrarily publish both sets of changes and assume the order Tj before Ti. One of the transactions must be delayed, aborted, or handled by another system mechanism.

The conditions above describe one OCC validation variant using validation-order serialization. Other systems may use forward validation, backward validation, timestamps, version checks, or locking. This table should not be applied as a universal rule for every database engine without identifying the specific algorithm in use.

## 6. Example of Validation Detecting Modified Data

Suppose T1 reads a product price and creates an order. Meanwhile, T2 updates the product price.

Initial state:

| product_id | price |
|---:|---:|
| 7 | 100 |

T1 starts first:

~~~sql
BEGIN;

SELECT price
FROM product
WHERE product_id = 7;

-- T1 reads price = 100.
-- T1 computes total_amount = 2 * 100 = 200.
-- T1 prepares to write purchase_order(91).
~~~

T2 updates and commits:

~~~sql
BEGIN;

UPDATE product
SET price = 120
WHERE product_id = 7;

COMMIT;
~~~

Then T1 requests validation:

~~~sql
UPDATE purchase_order
SET total_amount = 200
WHERE order_id = 91;

COMMIT;
~~~

T1's data sets:

- RS(T1) = {product(7).price}
- WS(T1) = {purchase_order(91).total_amount}

T2's write set:

- WS(T2) = {product(7).price}

Because:

RS(T1) ∩ WS(T2) = {product(7).price}

T1 read data that T2 modified after T1 started. If the validator picks the order T2 before T1, T1 would have had to see the price 120 to compute the order. The value 200 computed from the old price 100 does not match that order. T1 must be aborted or handled under the conflict rules so the application re-reads the price and recomputes.

If T2 had committed before T1 started, T1 would have read price 120 from the beginning. In that case, the order T2 before T1 is valid and T1 does not need to be aborted simply because the two sets share the same data item.

## 7. The Read Set Must Also Track Predicates and Ranges

A common mistake is recording only the row keys returned by a SELECT statement. That can miss **phantoms**: another transaction inserts a new row that changes the result of the query condition.

For example, T1 checks the number of room bookings:

~~~sql
SELECT COUNT(*)
FROM room_booking
WHERE room_id = 5
  AND booking_date = DATE '2026-11-20';
~~~

T1 sees zero bookings. Meanwhile, T2 inserts a new booking matching the condition above and commits. If T1 only stored a read set containing the returned rows, that set could be empty; the validator would not know that a new row appeared within the query scope.

Therefore, to protect serializability for conditional queries, the system must track the range or predicate that was read, not only existing rows. Implementation approaches can include:

- Predicate locking or logical predicate tracking.
- Key-range locks over index ranges.
- Tracking page versions, lock ranges, or range timestamps.
- Recording predicate-level read–write dependencies in SSI.

An example predicate might be: all rows with room_id = 5 and booking_date = requested date. A transaction inserting a new row matching the predicate can conflict with the earlier read even though the primary key of the new row never appeared in a row-key list RS.

## 8. Distinguishing OCC Validation from Serializable Snapshot Isolation

Both OCC validation and Serializable Snapshot Isolation (SSI) can use read–write information to ensure serializability, but their operation differs.

| Criterion | Traditional OCC Validation | SSI |
|---|---|---|
| Detection timing | Usually checks when the transaction requests commit | Tracks dependencies while transactions run and decides to abort when a risk is detected |
| Primary information | Read set, write set, timestamps, and transaction state | Read–write dependencies, especially rw-antidependencies |
| Handling | Transactions failing validation are aborted before publishing WS | A transaction may be aborted to break a dependency structure posing a non-serializable risk |
| Writing data | Typically keeps WS private then publishes after validation | Integrates with MVCC and the engine's commit mechanism |
| Example | OCC in some transactional systems or academic algorithms | PostgreSQL SERIALIZABLE using SSI |

In SSI, a transaction reading an older version of data written by another transaction can create a read–write dependency. If dependencies form a dangerous structure, the DBMS can abort a transaction. SSI does not simply compare RS and WS at a single commit point; it tracks dependency relationships and transaction history in its own way.

Therefore, when speaking of "checking read sets and write sets", clarify whether you mean an OCC validator or SSI's dependency tracking mechanism. Both aim for serializability, but they do not share the exact same checking algorithm.

## 9. What Should a Transaction Do When Validation Fails?

If validation fails, the transaction must not publish part of its write set and continue as if the commit succeeded. Typically, the system aborts the transaction and discards the unpublished workspace.

The application should follow this sequence:

1. Recognize the serialization or optimistic conflict error from the driver/framework.
2. Roll back or close the current transaction.
3. Start a new transaction and re-read current data.
4. Recompute all decisions that depend on the read data.
5. Retry with an appropriate attempt limit and backoff.
6. Ensure external side effects such as sending emails, charging money, or emitting messages are not duplicated when the transaction retries.

Do not keep old computed results and merely resend the UPDATE statement. Input data may have changed; the new transaction must repeat both reading and condition checking.

## 10. When Is OCC Suitable?

OCC is typically suitable when:

- Write conflicts are much rarer than read operations.
- Transactions have short or moderate execution times.
- Data can be read without holding long-lived locks.
- The cost of validation and retries is lower than the cost of locking, waiting, and coordinating up front.

OCC can be inefficient when many transactions continuously update the same hot data set. If the abort rate is high, the system wastes resources computing transactions that ultimately do not commit.

Some systems combine approaches: optimistic reads for low-contention parts, locks or coordinator rows for hot resources, and the SERIALIZABLE level for business logic with complex invariants.

## 11. Checklist for Checking Read Sets and Write Sets

- [ ] Does the read set store the version or timestamp of the observed data?
- [ ] Does the write set include insert, update, and delete operations?
- [ ] Which transactions that have committed or passed validation does the validator compare against?
- [ ] Does it distinguish transactions that finished before the current transaction started from those that finished while it was running?
- [ ] Does it check for intersections between the current transaction's RS and concurrent transactions' WS?
- [ ] When another transaction is still running, does it also check for intersections between the two write sets?
- [ ] Are predicate/range reads tracked to detect phantoms?
- [ ] Does a validation failure discard all unpublished changes?
- [ ] Does the application retry the entire transaction and recompute from fresh data?
- [ ] Is the algorithm in use OCC validation, SSI, or a custom database engine mechanism?

Recording read sets and write sets tells the DBMS which data a transaction depended on and which items it intends to change. When validating a transaction, the validator combines these sets with execution timestamps or data versions to decide whether a serial order is valid. To protect conditional queries, the read set must also reflect ranges and predicates, because a newly appearing row can also alter the result a transaction relied on.
