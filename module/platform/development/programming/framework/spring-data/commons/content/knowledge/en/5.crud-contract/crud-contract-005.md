# existsById, count, and the Cost of Pre-Write Checks

The two methods `existsById` and `count` are often used before a write operation: checking whether a record exists before updating, checking whether it is absent before creating, or counting records to decide whether more may be added. These patterns look clean to read, but a check result does not automatically hold the data state steady for the next operation.

In Spring Data Commons' CRUD contract, `existsById` answers the existence question by identifier; `count` answers the entity count question. Both are read operations. They do not automatically create locks, reservations, uniqueness constraints, or an atomic transaction across a read-then-write sequence.

This lesson belongs to the **CRUD Contract** chapter, presenting how to use both methods properly, evaluate the cost of pre-write checks, and choose appropriate enforcement mechanisms for each business requirement. Query, transaction, and consistency details must be verified against the store module actually used.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read the `existsById(ID)` and `count()` contracts accurately.
- Choose `existsById`, `findById`, or `count` according to the information actually needed.
- Distinguish repository call count from store round-trips.
- Explain the race window between check and write using a concrete execution schedule.
- Recognize why existence checks do not replace unique constraints, optimistic locking, or atomic updates.
- Design meaningful batch checks and concurrency tests.

## 2. What Does the Shared Contract Say?

The corresponding signatures in `CrudRepository<T, ID>` are:

```java
boolean existsById(ID id);

long count();
```

### 2.1. `existsById` Checks by Identifier Metadata

`existsById(id)` returns whether an entity bearing that identifier exists according to the repository. The ID argument must not be `null`; the API contract specifies an error for this invalid argument.

The answer is a boolean and contains no entity state. It does not reveal email, status, version, or business access permissions of the record.

The method name is reserved for the repository's identifier operation, so understand it in terms of the model's ID metadata. It is not an arbitrary query on a regular field just because that field happens to be named `id`.

Things you cannot infer from `true` alone:

- That the record will still exist when the next call runs.
- That the record has not been modified since the check.
- That the record belongs to the current organization or acting user.
- That an email, business code, or other field is unique.
- That the caller has won the right to update the record.

A `false` value is also not an exclusive license to create. Another request can insert data before your write operation.

### 2.2. `count` Returns a Quantity, Not Permission to Add a Record

`count()` returns a `long` representing the number of entities within the repository's scope and mapping. By default, it does not mean the count of active customers, records in the current organization, or records matching an arbitrary filter.

If you need to count under a condition, the application must have a corresponding query, such as a derived query supported by the module:

```java
long countByActiveTrue();
```

Do not call repository-wide `count()` to enforce a limit that actually applies per organization or per event. Before discussing performance, make sure you define the exact dataset being counted.

A counting contract should not be silently replaced by an estimate merely because estimation is cheaper. If a feature accepts approximate or eventually updated numbers, express that through an appropriate contract and API, separate from callers' assumptions of an exact count.

A count result also does not promise that multiple read calls are looking at the same snapshot of data. Visibility of changes depends on the store, read source, and actual transaction boundaries.

## 3. Choosing a Method by the Information Needed

Suppose a repository manages `Customer` with a `UUID` ID, an `email` property, and an `active` property:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {

    boolean existsByEmail(String email);

    long countByActiveTrue();
}
```

The derived queries in the example require module support and a properly mapped model. They do not automatically create data constraints.

| Business question | API to consider | Reason |
| --- | --- | --- |
| Does a record exist by ID? | `existsById` | Only a boolean is needed |
| Do you need to read state for further processing? | `findById` | You need the object itself or its data |
| How many entities are in repository scope? | `count` | You need the quantity |
| How many entities match a condition? | Conditional count query | The count scope must match the requirement |
| Does at least one entity match a condition? | Conditional exists query if module supports it | No need for the total count |
| Must email never be duplicated? | Constraint or write mechanism enforcing uniqueness | A pre-check boolean is insufficient under concurrency |
| Should update succeed only if version still matches? | Optimistic locking or conditional update | Requires coordinated check-and-write where enforcement exists |

You should not read all data and check `.isEmpty()` or count in memory just to answer a question the store can handle directly. Nor should you assume every API named `exists` is implemented with the exact same optimal statement.

## 4. The Cost of a Check Is More Than a Comparison

A repository call can involve:

```text
Acquire data-access resource
    -> convert ID and build operation
    -> send request to store
    -> wait for execution and response data
    -> convert result into Java type
```

Actual cost may include connection-pool wait time, network latency, index or data reads, condition evaluation, transactions, and result conversion.

### 4.1. `existsById` Often Has a Chance to Do Less Work Than Reading an Entity

Because the result is only a boolean, the implementation can use an existence check or a query returning only enough information to decide. That can avoid loading and mapping the entire entity.

However, the specific statement, number of round-trips, and optimization capability belong to the module, driver, and store. Do not write application docs assuming "every `existsById` is a `SELECT 1` SQL query" or "always takes exactly one round-trip."

If you still need the entity afterward, the benefit of avoiding entity loading disappears: the application has to call `findById` anyway.

### 4.2. `count` May Have to Process a Large Dataset

Counting all entities or counting by condition may require scanning many data items. Indexes can help, but they do not turn every count into a constant-time read.

Cost also depends on filter predicates, data distribution, visible data versions, and the engine's optimizer. Returning just a single `long` does not mean the work inside the store is small.

If the question is only "is there at least one record?", computing the full count can do more work than necessary. Pick a suitable existence query when the module supports it and measurements show it fits.

### 4.3. Adding a Pre-Check Means Adding Work

Roughly speaking, you can model it as:

```text
Without pre-check:
    write-path time + result/error handling

With pre-check:
    check-path time + write-path time + result/error handling
```

This is not a formula predicting exact query counts. A `save` operation may itself perform extra reads or writes depending on metadata and module. Repository call count is not the same as statement count or network request count.

A pre-check can be worthwhile if it rejects a common invalid request early, avoids a very expensive subsequent step, or supports UI feedback. Weigh that benefit against its cost while still keeping enforcement on the write path.

## 5. Avoid `existsById` Followed by `findById` When You Need the Object

A common pattern:

```java
if (!repository.existsById(customerId)) {
    throw new CustomerNotFoundException(customerId);
}

Customer customer = repository.findById(customerId)
        .orElseThrow(() -> new CustomerNotFoundException(customerId));

customer.changeEmail(newEmail);
return repository.save(customer);
```

Here `CustomerNotFoundException` is an application business exception. The snippet assumes the model has a `changeEmail` method and is mapped appropriately by the store.

If you need `Customer` to inspect and modify state, you can read it directly:

```java
Customer customer = repository.findById(customerId)
        .orElseThrow(() -> new CustomerNotFoundException(customerId));

customer.changeEmail(newEmail);
return repository.save(customer);
```

This change eliminates a repository call that supplied no additional needed data. It also avoids creating the false impression that the earlier existence check guaranteed the later read would succeed.

However, reading directly and then saving still leaves a window for concurrent updates. If business logic must prevent lost updates, look at versioning, locking, or conditional updates. Removing a pre-check does not solve concurrency by itself.

## 6. The Race Window Between Check and Write

This race is often called **time-of-check to time-of-use**: the state observed at check time may differ from the state when the result is used.

### 6.1. Check Absent Then Create

Two requests both try to create a record with the same identifier:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | `existsById(id)` returns `false` | |
| 2 | | `existsById(id)` returns `false` |
| 3 | Executes write | |
| 4 | | Executes write |

Both passed the check. The final outcome depends on constraints and the semantics of the write operation: a duplicate-key error or other behavior may occur depending on the store and API used.

Do not assume `save` always means "insert only if not yet present." The shared save contract is not a universal create-only API.

### 6.2. Check Present Then Update

```text
A: existsById(id) -> true
B: deletes or modifies the record
A: performs update based on stale result
```

A's check does not lock the record until A writes. If the update flow requires "only update a record that still exists and has not changed," that condition must be enforced by a suitable mechanism on the write path.

### 6.3. Count Then Create Under a Limit

A workshop allows at most 100 registrations. Two requests both see 99 registrations:

```text
A: count registrations for workshop -> 99
B: count registrations for workshop -> 99
A: create new registration
B: create new registration
```

Without a coordination mechanism, the limit can be exceeded. Even when the count accurately returns 99 at read time, the rule "do not exceed 100" is still not guaranteed.

The problem is not solved by renaming `count` to a longer method name. It lies in coordinating the decision to allow creation with the creation itself under concurrency.

## 7. Having a Transaction Does Not Automatically Eliminate the Race Window

Putting check and write in one transaction can be a necessary condition for a design, but it does not by itself prove the design is correct.

Consider:

- Does the store support the needed transaction semantics?
- Which operations share the same transaction manager and resource?
- What guarantees does the active isolation level provide?
- What lock or conflict-control mechanism actually protects the business condition?
- If a transaction aborts due to conflict, how does the application handle or retry it?

Do not assume `@Transactional` means serializable or that every read query locks the relevant range of data. Isolation levels and locking mechanisms are also not uniform across stores.

For a limit based on counting multiple records, merely locking one arbitrary customer record does not automatically protect the whole count condition. You must identify the exact resource or condition that must be serialized.

If reading and writing span two different store types, you certainly cannot assume a single transaction annotation creates atomicity across both.

## 8. Choosing Enforcement Mechanisms by Business Rule

### 8.1. Uniqueness: Enforce at Write Time

If emails must be unique, you usually need a unique constraint or unique index appropriate to the store and data model.

The rule must clearly specify:

- System-wide uniqueness or per-organization uniqueness.
- Whether emails are normalized for case sensitivity.
- Whether soft-deleted records continue occupying the unique value.
- Which write paths must obey the constraint.

`existsById` does not check email uniqueness. `existsByEmail` is also only an observation prior to write time. Only a constraint on the write path can arbitrate concurrent requests according to store-supported mechanisms.

A pre-check may be kept to give early user feedback. Even so, the write path must still handle constraint violation errors because state can change after the pre-check.

When translating errors into business responses, identify the exact conflict or constraint involved. Do not turn every data-integrity error into "email already exists": the error might come from a different constraint.

### 8.2. Preventing Overwrites: Version or Conditional Update

If a user reads a record and edits it, the requirement may be: the update succeeds only if the record is still at the version that was read.

The module's optimistic locking mechanism, when configured and used on the right write path, can detect a version mismatch. Version metadata must match the store; simply having a field named `version` does not create a guarantee on its own.

Another option is an adapter performing a conditional update, with the idea:

```text
UPDATE if:
    ID matches
    data scope matches
    version still equals expectedVersion

Then:
    inspect update result per adapter contract
```

This is a behavioral description, not a method Commons auto-generates for every store. The implementation must use an appropriate API or query.

An update count of zero can mean the record does not exist, is out of scope, or its version has changed. Define how to map outcomes rather than assuming every case is the same error.

### 8.3. Quantity Limits: Coordinate Condition and Operation

For a workshop, a relational database design might use a capacity-tracking record:

```sql
UPDATE workshop_capacity
SET reserved = reserved + 1
WHERE workshop_id = :workshopId
  AND reserved < capacity;
```

This is a store-specific SQL example, not a shared CRUD API. It assumes each workshop has a clearly identified capacity record, valid relevant columns, and an engine providing the required update semantics.

The application checks the number of updated rows:

- One row: a seat was reserved under the update condition.
- Zero rows: no seat was reserved; either full or workshop absent, per the designed contract.

If incrementing the counter and creating the registration record must succeed together, place them in a supported transaction. When registration creation fails, the counter must not remain permanently incremented unintentionally.

If one person is forbidden from registering twice, you also need an appropriate constraint on the `(workshop, registrant)` pair. Cancellation paths must keep the counter consistent as well.

A document store can offer conditional updates on the same document. If business logic spans multiple documents or resources, re-examine atomicity scope and transaction support.

A shared counter can also become a contention hotspot under heavy load. This design must be evaluated against real requirements; it is not a default replacement for every `count`.

## 9. When Is a Pre-Check Still Useful?

Not every pre-check should be removed. The key is assigning it the right role.

| Scenario | Reasonable role of check | Enforcement still needed on write path |
| --- | --- | --- |
| UI warns that an email may already be taken | Early feedback, subject to later change | Unique constraint and conflict handling |
| Avoid an expensive processing step when ID is absent | Early rejection if non-existence rate is high enough | Handling records that disappear or change later |
| Endpoint only returns existence status | Result of the read operation itself | Contract for scope and data visibility |
| Display total customer count | Provide metric within defined scope | Do not use displayed count as exclusive write permission |
| Warn when approaching quota | Support UX or operations | Mechanism blocking quota overflow at actual write |

If you keep a pre-check, make clear in code and design that it assists feedback or optimizes a processing path. The write step must never rely solely on a stale check result to preserve invariants.

Also consider the read source. If checking against a cache or a source lagging behind the write target, the result may not reflect the latest state. Do not use such an observation as the sole arbiter of uniqueness or capacity.

## 10. `count` in the Write Path: Identifying the True Need

Three needs are easily confused:

1. **Display metric:** the user wants to know the total.
2. **Advisory condition:** the system wants to warn when nearly full.
3. **Mandatory invariant:** the system must strictly never exceed the limit.

The same count query can serve the first two needs under an appropriate contract, but the third also demands concurrency control.

### 10.1. Avoid Full Counting Just to Check Non-Emptiness

If code only needs to know whether any active customers exist, a conditional exists query may fit better than `countByActiveTrue() > 0`.

Do not conclude performance from API names alone. Inspect the implementation and measure on representative data, indexes, and environments. Stores can optimize different query shapes differently.

### 10.2. Do Not Use Counts to Generate Sequential IDs

Generating IDs via `count() + 1` has several flaws:

- Two requests can produce the same ID.
- Deleting data causes the count to diverge from the maximum ID.
- Entity count is not a sequence allocation mechanism.

If you need business identifiers or sequence numbers, use a mechanism designed for that purpose, suited to the store's capabilities and domain rules. A count query does not reserve the next value.

### 10.3. Do Not Assume Count and List Share the Same Snapshot

If a UI calls `count()` and then a separate list query, data can change between the two operations. Total and items do not necessarily reflect the exact same point in time.

Even a paged result containing a total must be interpreted under the specific implementation and consistency boundary. If business logic requires a stable snapshot, that requirement must be designed and verified separately.

## 11. Batch Checking to Avoid Many Independent Calls

Suppose a process receives many IDs and wants to know which IDs are missing. Calling `existsById` per element creates many repository calls:

```java
for (UUID id : ids) {
    boolean exists = repository.existsById(id);
    // process check result
}
```

If the list is large, total communication overhead can be significant. Another approach is fetching existing records in a batch, then comparing IDs:

```java
Set<UUID> requested = new HashSet<>(ids);
Set<UUID> missing = new HashSet<>(requested);

for (Customer customer : repository.findAllById(requested)) {
    missing.remove(customer.getId());
}
```

The example requires `Set`, `HashSet`, `UUID`, and a model with an appropriate ID getter. Input must be validated to contain no `null` IDs before calling the repository.

Keep these limits clear:

- `findAllById` does not guarantee result order matches input ID order.
- Nonexistent IDs produce no corresponding result element.
- Do not infer that one `findAllById` call always issues only one request to the store.
- Reading full entities can be expensive if only IDs are needed; a dedicated query or projection may be better when the module supports it.
- Large ID sets may need batching according to store limits, request size, and memory.

This optimizes data observation, not locking the ID set. If a write follows, data can still change between the two steps.

## 12. Error Handling and Retries by Business Meaning

Whether you drop or keep a pre-check, the write path must still handle possible outcomes:

| Outcome | How to reason |
| --- | --- |
| Not found when updating | Map per nonexistent or out-of-scope contract |
| Unique constraint violation | Identify exact constraint; return conflict or suitable outcome |
| Version mismatch | Report data changed or retry after re-reading and re-evaluating |
| Connection or transient failure | Do not assume duplicate or missing data |
| Uncertain whether write succeeded | Requires an idempotency or reconciliation strategy |

Do not retry every write failure by generating a new ID. If the first write actually succeeded and only the response was lost, retrying can create duplicate business records.

If a request requires idempotency, design a key or duplicate-request detection mechanism. `existsById` before writing does not provide exactly-once processing semantics.

With optimistic locking, retrying is also not simply calling `save` again on stale state. You typically need to re-read and re-evaluate business rules against fresh data, under an appropriate retry limit policy.

## 13. Measure Cost Before Optimizing

A useful evaluation looks at path ratios too:

- How many requests are rejected at the pre-check?
- Is the entity still needed after the pre-check?
- Does the write path itself perform extra reads?
- Which index is the store using?
- Does resource wait time dominate latency?
- How many writes still hit conflicts after the pre-check?

You can inspect query logs, tracing, driver call counts, connection-pool wait times, and query plans for the technology in use. Distinguish tiny test environments from datasets whose size and distribution resemble production.

A sound conclusion looks like: "On this update path, the application needs the entity to apply rules; removing `existsById` eliminates one repository call, and checking the store confirms reads dropped as expected."

An unfounded conclusion is: "Every `existsById` is slow" or "`count` is always fast because it just returns a number." Cost belongs to the execution path, not just the return type.

## 14. Properly Testing Concurrency Assumptions

Sequential unit tests with mock repositories can verify service branching, but they cannot verify unique constraints or store isolation.

Valuable scenarios when an application depends on the corresponding guarantees:

1. **Concurrent creation of a unique value:** two requests both pass the pre-check, yet the constraint still allows only a rule-compliant outcome.
2. **Concurrent edit of one version:** both sides read the same version; the chosen mechanism detects the conflict instead of silently overwriting.
3. **Concurrent grab for the last slot:** only one request wins the slot; total never exceeds the limit.
4. **Record disappears after check:** the write path returns a defined outcome without assuming the record still exists.
5. **Failure between counter increment and registration insert:** the transaction or consistency mechanism leaves no unintended broken state.

To build a controlled concurrency schedule, use barriers or latches at appropriate points in tests across independent transactions. Simply adding arbitrary sleep delays usually does not guarantee two requests actually overlap the same race window.

Outcomes must be evaluated by invariants and business responses, not by whether every thread succeeded. For a value that must be unique, one request being properly rejected may be the exact desired result.

## 15. Practice Scenario

A service currently does three things before saving a customer:

```text
existsById(customerId)
    -> findById(customerId)
    -> count() to check organization quota
    -> save(customer)
```

Evaluate each step:

| Step | Question to ask | Direction to adjust |
| --- | --- | --- |
| `existsById` | Is the entity needed in the next step? | If yes, usually read directly with `findById` |
| `findById` | Have organization scope and status been verified? | Use a query or service matching business scope |
| `count` | Counting the whole repository or the right organization? Is it a strict limit? | Pick the right scope; if it is a strict limit, add suitable concurrency control |
| `save` | Are overwrite protection or required constraints present? | Use version, constraints, or conditional update per requirements |

If the operation only updates an existing customer's email, check whether customer-count quota is even relevant. A check copied from a creation path onto every write path can increase cost without enforcing any real rule.

After adjustments, the service should express required business conditions directly. Every check should have a reason, and every invariant should have a clear place responsible for enforcing it under concurrency.

## 16. Self-Check Questions

### Question 1

`existsById(id)` returns `true`. Can you be sure the next `findById(id)` call will find the record?

**Answer hint:** There is no general guarantee like that. Data can change between the two operations; check transaction boundaries and the actual consistency mechanism.

### Question 2

If you need to read a customer to change its state, why is calling `existsById` beforehand usually unnecessary?

**Answer hint:** `findById` both tells you whether it was found and provides the needed data. A prior boolean check usually adds no useful information on this path.

### Question 3

Two requests both observe a registration count of 99 under a limit of 100. Why does an accurate count still fail to guarantee the limit is not exceeded?

**Answer hint:** Each result is only an observation. The decision to allow adding and the add operation itself are not coordinated; both requests can create one more record.

### Question 4

Can you replace a unique constraint with `existsByEmail`?

**Answer hint:** No. A pre-check can help provide early feedback, but a race window remains. You need a uniqueness mechanism on the write path and proper conflict handling.

### Question 5

Does a single `findAllById` call guarantee issuing only one query and preserving input ID order?

**Answer hint:** There is no general guarantee like that. Read the result contract and inspect the module's implementation to draw conclusions about actual operation counts.

### Question 6

Is wrapping `count` followed by `save` in `@Transactional` enough to prove a quantity limit holds?

**Answer hint:** Not enough. You must know the isolation level, participating resources, and what actually protects the condition under concurrency.

### Question 7

When should you keep a pre-write check?

**Answer hint:** When it provides a concrete benefit such as early feedback or avoiding an expensive step, its cost has been evaluated, and the write path still enforces the required invariants.