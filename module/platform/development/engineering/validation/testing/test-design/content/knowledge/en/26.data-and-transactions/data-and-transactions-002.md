# Distinguishing In-Memory State from Persisted State

In **VALIDATION_TESTING_TEST_DESIGN**, a data update operation can modify an object in memory immediately while data in the database still holds the old value. This difference easily causes confusion when writing tests: reading back the same object may show the new value and pass the test, yet a new request, another process, or the next restart reads the old data.

In-memory state is data residing in a process's memory, such as objects, entities managed by an ORM, caches, or write buffers. Persisted state is data that has been written across the storage boundary and can be read back according to the data store's guarantees. Between these two states there may be steps such as dirty tracking, flushing, sending SQL statements, committing transactions, updating caches, or asynchronous synchronization.

Test design must clearly identify which state is being inspected, at what point in time, and through which read path. Reading only an object in the same memory space does not prove the data has been persisted. Checking only a success response also does not prove the transaction committed or that the data can be read after the process terminates.

After this lesson, learners will be able to:

- Distinguish data in objects, caches, write buffers, and persisted storage.
- Describe the update lifecycle from in-memory modification to commit.
- Distinguish flush, commit, rollback, and asynchronous synchronization.
- Select appropriate observation points to verify data has been persisted.
- Design tests for insert, update, delete, and transactions.
- Test rollback, mid-operation failures, read-after-write, and readability from a fresh context.
- Identify how caches, read replicas, and eventual consistency can produce differing read results.
- Verify atomicity, isolation, and data invariants at the appropriate test layer.
- Trace tests from storage requirements to state, transactions, and evidence.

## 1. Two Data States to Distinguish

An application often holds multiple representations of the same data. For instance, when a user changes a shipping address, the UI may update an object immediately, even though the save request has not been sent or the transaction has not committed.

### In-Memory State

In-memory state may reside in:

- Objects or data structures within the process.
- Entities tracked by an ORM in a persistence context or identity map.
- Application caches.
- Request- or session-level caches.
- Write buffers awaiting flush.
- Temporary data inside an uncommitted transaction.
- Reference models used in tests.

In-memory changes can be visible immediately within the same process. That does not mean the changes are durably persisted.

### Persisted State

Persisted state is data that has crossed the data store's write mechanism according to the system's contract. Depending on technology, this may include:

- Write statements have executed.
- The transaction has committed.
- Constraints and data checks have been applied.
- The data store confirmed a successful write per durability configuration.
- Data can be read through a fresh connection or context.

Persisted state should not be interpreted simply as "save was called." A `save` method may only update an object or mark an entity dirty; the actual write may happen later.

### Comparison Table

| Aspect | In-Memory State | Persisted State |
|---|---|---|
| Location | Process RAM or cache | Database, file store, or durable storage |
| Timing of change | Can be immediate upon property assignment | After write and meeting commit conditions per contract |
| Visibility scope | Usually within current context or process | Authorized contexts/processes |
| Lifecycle | Can be lost when process exits | Retained per storage and durability policy |
| Suitable verification | Inspecting object or context state | Reading via fresh context/connection or independent API |
| Risk | Test passes even if unpersisted | Reading stale data due to replica/cache or isolation |

### A Simple Example

~~~text
order = repository.findById("ORD-100")
order.status = "CONFIRMED"

assert order.status == "CONFIRMED"
~~~

This assertion proves only that the in-memory object has the new status. It does not prove that the repository wrote the data.

A stronger check:

~~~text
orderService.confirm("ORD-100")

newContext = createPersistenceContext()
savedOrder = newContext.findById("ORD-100")

assert savedOrder.status == "CONFIRMED"
~~~

Reading via a new context avoids merely retrieving the modified object from the identity map. For systems using replicas or caches, specify which read path is the authoritative source for assertions.

## 2. Lifecycle of a Data Change

An update operation typically goes through several steps. Tests must know which steps have occurred and which conditions define data as persisted.

### Common Steps

1. **Load:** read data from storage or cache.
2. **Modify:** mutate the object in memory.
3. **Track:** ORM or unit of work records the entity as changed.
4. **Flush:** push pending changes down to the database or issue write statements.
5. **Commit:** confirm the transaction succeeded.
6. **Publish/update:** update caches, emit events, or sync to other systems per architecture.
7. **Read back:** read via a new context or read path to verify.

Not every system uses these exact steps or terms. Some repositories write immediately; some ORMs auto-flush before queries; some systems use event sourcing or asynchronous writes. Use the application's actual model.

### Dirty Tracking

Dirty tracking is the mechanism for detecting that an entity has changed relative to its initial state. For example:

~~~text
order = context.load("ORD-100")
order.status = "CONFIRMED"

context.hasChanges(order) == true
~~~

An entity can be dirty without yet being written. Dirty tracking tests belong in unit or persistence-context tests, not as substitutes for testing committed data.

### Flush

Flush typically sends pending changes to the database within the current transaction. However, flushing does not necessarily commit the transaction. Changes can still roll back.

Example:

~~~text
begin transaction
update order.status = "CONFIRMED"
flush

read within same transaction
assert status == "CONFIRMED"

rollback
~~~

After rollback, flushed state may no longer exist in the database. Thus, a test that only reads after flush in the same transaction does not prove data was committed.

### Commit

Commit successfully completes a transaction per the data store's mechanism. After commit, a new transaction can read the written data according to the system's isolation and consistency model.

A successful commit is usually the milestone confirming persistence, though you still need to check:

- Does the system write through replicas?
- Can a cache return stale data?
- What level of durability does commit acknowledgement guarantee?
- Do events or sync jobs run post-commit?

Do not conflate "the database committed" with "all other services are updated."

### Rollback

Rollback cancels uncommitted changes within a transaction. Tests should check both persisted data and in-memory object state after rollback, as objects in the context may still hold modified values depending on the ORM.

Do not reuse a context after rollback if its state is no longer reliable under the framework. Create a fresh context to verify data in the store.

## 3. Choosing Observation Points in Tests

The observation point determines what a test proves. A passing assertion at the wrong layer can create a false sense of security.

### Observing Objects in the Same Context

Suitable for testing:

- Property update logic.
- In-memory calculations.
- Dirty tracking.
- Results of a domain method.
- State transitions before persistence.

Insufficient to prove:

- SQL was sent.
- The transaction committed.
- Database constraints were enforced.
- Other processes can read the data.
- Data survives a restart.

### Observing Through a Fresh Context

Create a new persistence context or unit of work to prevent the identity map from returning the same object:

~~~text
service.updateCustomer("CUS-10", newAddress)

contextA.close()
contextB = newContext()
customer = contextB.findById("CUS-10")

assert customer.address == newAddress
~~~

This provides stronger evidence of committed data in the primary database. If `contextB` still uses an application cache or reads a replica, clarify the data source.

### Observing Through an Independent Connection or Client

For critical integration tests, read via a separate database connection or call an independent read API. This avoids sharing persistence contexts or object caches with the write path.

Directly querying the database is not required in every test. Pick the read path matching the contract being protected, and avoid coupling to internal schemas when testing at the API level.

### Observing After Restart

If the requirement states that data must survive process stop and restart, the test must:

1. Write data.
2. Confirm commit.
3. Close the context or process according to the test environment.
4. Reinitialize the application or client.
5. Read data via an independent path.

This tests persistence across the process lifecycle. It fits critical data, file stores, or configurations that must survive restarts.

### Choosing Observation Points by Goal

| Goal | Observation Point |
|---|---|
| Domain method updates property correctly | In-memory object |
| ORM marks entity dirty | Persistence context |
| SQL or write is executed | Database/test instrumentation |
| Transaction commits | Transaction boundary and read from new transaction |
| Data survives restart | Restart and independent read |
| Cache is refreshed | Read via cache path after invalidation/update |
| Replica converges | Read replica after defined convergence condition |

## 4. Testing Insert, Update, and Delete

Different write operations carry different failure-prone areas.

### Insert

Insert tests should verify:

- The new record did not exist prior to the operation.
- Valid data is created.
- IDs or keys are generated per contract.
- Default values are applied properly.
- Unique and foreign key constraints are respected.
- After commit, a fresh context reads the exact record.
- If insert fails, no partial records are left behind outside contract.

Example:

~~~text
given:
    no customer with email "a@example.test"

when:
    customerService.register(email, name)

then:
    newContext.findByEmail(email) exists
    savedCustomer.name == name
    savedCustomer.status == "PENDING"
~~~

If `PENDING` status is a required default, verify it from the persisted data, not solely from the newly instantiated object.

### Update

Update tests should verify:

- Allowed fields are saved with changes.
- Disallowed/immutable fields remain unchanged.
- `UpdatedAt` or `version` increments per contract.
- Concurrent updates are handled properly.
- No unrelated data is overwritten due to mapping or partial-update bugs.
- After commit, fresh reads show the updated values.

Example:

~~~text
customerService.changeAddress("CUS-10", "Address B")

saved = freshContext.findById("CUS-10")
assert saved.address == "Address B"
assert saved.email == originalEmail
~~~

### Delete

Delete can be physical (hard) delete or soft delete. Tests need to clarify:

- Does the record still exist in storage?
- Do normal read APIs return the record?
- Is a `deletedAt` flag or `INACTIVE` status saved?
- How are child relationships cascaded, retained, or rejected?
- Does a failed delete restore state?

Do not conclude a delete succeeded merely because the in-memory object was removed from a collection.

## 5. Transactions: Commit, Rollback, and Atomicity

A transaction groups multiple changes into a single unit under the data store's guarantees. Atomicity requires that a transaction is applied in full or not at all within the transaction scope.

### Money Transfer Example

Transferring 100,000 from account A to B requires:

~~~text
begin transaction
    A.balance = A.balance - 100000
    B.balance = B.balance + 100000
commit
~~~

Invariant:

~~~text
balanceA + balanceB == originalBalanceA + originalBalanceB
~~~

After commit, both changes must be visible. If updating B fails and the transaction rolls back, A's balance must remain as it was before.

### Successful Commit Test

1. Create two accounts with known balances.
2. Invoke transfer.
3. Wait for successful commit outcome.
4. Open a fresh context.
5. Read both accounts.
6. Verify new balances and preserved total balance.

Do not inspect only objects A and B in the same context that performed the transfer.

### Mid-Operation Failure Rollback Test

Simulate or inject a failure during the recipient account update step:

1. Start transaction.
2. Debit account A.
3. Induce failure when crediting B.
4. Verify transaction rolls back.
5. Open a fresh context and read both accounts.

Expected:

- A holds its initial balance.
- B holds its initial balance.
- No transfer record in a succeeded state if the contract requires an atomic transaction.
- No success events emitted violating commit timing.

### Checking Transaction Boundaries

A common bug is ending a transaction too early:

~~~text
debit A
commit
credit B
commit
~~~

If crediting B fails, funds were deducted from A without being credited to B. Tests must trigger a failure between the two steps and verify the global invariant.

Not every distributed workflow can use a single database transaction. For sagas or compensating workflows, expected results must follow the contract: intermediate states, compensation records, and eventual consistency may be acceptable.

## 6. Read-After-Write and Fresh Readability

Read-after-write describes reading immediately following a write. Distinguish reading within the same transaction, reading from the primary database, reading from a replica, and reading through a cache.

### Reading in the Same Transaction

A transaction can usually read its own uncommitted changes before commit. This is read-your-writes within the transaction. It does not prove the transaction has committed for other transactions.

### Reading from a New Transaction

After commit, open a new transaction to read. This is a good check for visibility of committed data in the primary database, subject to isolation level and read source.

### Reading from a Replica

If the system uses asynchronous read replicas, a replica may not have received changes immediately after commit. Tests should distinguish:

- Contract requires immediate fresh reads from the primary.
- Contract permits replica lag within a bounded window.
- System employs read-your-writes routing or session consistency.

Do not assert that replicas must update instantaneously if the architecture makes no such guarantee.

### Reading Through a Cache

A cache may:

- Be updated simultaneously with the write.
- Be invalidated after commit.
- Expire based on TTL.
- Be updated asynchronously.
- Retain stale values if invalidation fails.

Tests must determine whether the cache is part of the contract or merely an implementation optimization. If users must see new data immediately, test observable behavior via the API/UI after an update. If cache convergence latency is permitted, test within that bound.

### Read-After-Write Matrix

| Read Path | What to Verify | Notes |
|---|---|---|
| Same object | In-RAM change | Does not prove persistence |
| Same context | Read-your-writes within context | May return identity map instance |
| Fresh context, primary | Committed data | Suitable for database verification |
| Replica | Consistency per replication contract | May exhibit lag |
| Cache | Invalidation or refresh | May be stale per TTL |
| After restart | Data survives process lifecycle | Requires controlled environment |

## 7. ORMs, Identity Maps, and Write-Behind

ORMs often hide storage details. While convenient for application code, this can cause tests to read the wrong state.

### Identity Map

An identity map keeps one instance per entity key in a persistence context. If a test calls `findById` a second time in the same context, the ORM may return the managed object rather than querying the database again.

Example:

~~~text
context = newContext()
order = context.findById("ORD-100")
order.status = "CONFIRMED"

again = context.findById("ORD-100")

assert again.status == "CONFIRMED"
~~~

The assertion can pass simply because `again` and `order` are the same instance. To verify the database, flush/commit per contract, close the context, and read with a new context.

### Write-Behind or Deferred Writes

Some ORMs send SQL only on flush, commit, or before certain queries. Therefore:

- Assigning a property does not mean SQL ran.
- Calling `save` may only mark an entity.
- Flushing does not mean committing.
- Committing may auto-flush before finalizing.

Tests must use actual framework APIs and semantics rather than inferring behavior from method names.

### First-Level and Second-Level Cache

First-level caches are typically tied to a persistence context; second-level caches may be shared across contexts. A fresh context does not guarantee bypassing all caches.

When verifying database data:

- Disable or bypass caches if supported by the harness.
- Use a read path with an explicit data source.
- Verify cache invalidation separately if required.
- Do not treat a single cached read as sole evidence of persistence.

## 8. Caches, Replicas, and Eventual Consistency

Distributed systems may update multiple data copies over time. A successful write at the primary source does not mean every consumer or read model is updated immediately.

### Eventual Consistency

Eventual consistency allows replicas to converge if no new updates arrive and synchronization completes. Tests should define:

- Initial state.
- Synchronization trigger event.
- Condition defining convergence.
- Time limit or retries per contract.
- Behavior when synchronization fails.

Do not use fixed sleeps when you can wait for an observable condition. For instance, wait until the read model's version is greater than or equal to the source record's version.

### Testing Stale Reads

1. Read a record and note the old version.
2. Update the record at the primary source.
3. Read through a replica or cache.
4. Observe version and value.
5. Wait for convergence per contract.
6. Verify the new value after convergence.

If the contract requires read-your-writes, an immediate stale read after a write is a bug. If the contract permits lag, the test must evaluate within published bounds.

### Cache Invalidation

Test:

- Updates invalidate or refresh the cache per design.
- Deletes do not allow caches to keep returning deleted data beyond allowed windows.
- Invalidation failures are retried or have recovery mechanisms.
- Cache keys include necessary tenant or scope identifiers.
- One user does not receive another user's cached data.

### Not Conflating Persistence with Propagation

Two distinct conditions:

- Data is committed to the primary database.
- Data has propagated to caches, replicas, search indexes, or other services.

Two separate tests or two assertions at different times may be necessary.

## 9. Verifying After Closing Context or Restarting

For data that must persist long-term, tests need to prove it does not live solely in process RAM.

### Closing and Reopening Context

This is a lightweight way to eliminate the identity map:

1. Write data.
2. Commit.
3. Close persistence context.
4. Create a fresh context.
5. Read data.

### Restarting the Application

Use when requirements involve:

- Configuration data must survive restarts.
- Background jobs must recover state.
- Outbox or job queues must resume processing.
- File metadata or upload records must stay linked.
- Confirmed committed data must not be lost.

Tests must isolate databases or namespaces so they do not affect data in other environments.

### Distinguishing Data Loss from Incomplete Sync

After a restart, data might not yet appear in a read model due to asynchronous sync. Read the primary source or wait for convergence per contract before concluding data was lost.

### Testing Durability Within Realistic Scope

Durability depends on database configuration, replication, storage, and commit acknowledgements. An application integration test cannot prove every power-loss or disk-failure scenario. State accurately the exact level of guarantee the test verifies.

## 10. Handling Write Errors and In-Memory Object Consistency

When saving fails, an in-memory object may still hold new data even though the database rolled back. Tests need to check both sides and how the application handles the context.

### Failed Update Example

~~~text
customer = context.load("CUS-10")
customer.address = "Address B"

context.commit()  // throws persistence error
~~~

After the error:

- The database may still hold Address A.
- The in-memory `customer` object may still hold Address B.
- The context may be in an error state or unusable going forward.

Do not assert that the object automatically reverts to the old value unless the framework guarantees it. The application needs to reload, discard the context, or handle it per specific semantics.

### What Tests Should Verify

- API returns an error per contract.
- Database contains no partial updates.
- Transaction rolled back or failure state is clearly recorded.
- No success events emitted before commit.
- Failed context is not reused in a way that causes accidental writes.
- Request retries do not produce duplicate side effects.

### Optimistic Locking

If an entity has a version field, concurrent updates can use optimistic locking:

1. Context A and B both read version 5.
2. A updates and commits to become version 6.
3. B updates based on version 5.
4. B must receive a conflict or handle it per policy.

Tests must verify A's data is not silently overwritten by B. Re-read via a fresh context to confirm the final version and value.

## 11. Outbox and Data Persisted Alongside Events

A system may need to update a business record and create an outbox event within the same transaction.

### Invariant

If a business change commits and needs to emit an event:

~~~text
business update committed
    => corresponding outbox record exists
~~~

If the transaction rolls back:

~~~text
business update rolled back
    => outbox record from that transaction does not exist
~~~

### Commit Test

- Perform the business update.
- Create the outbox record.
- Commit the transaction.
- Read via a fresh context.
- Verify both the business record and outbox record exist with the same correlation ID.

### Rollback Test

- Induce a failure before commit.
- Verify neither the business update nor the outbox record is persisted.
- Verify the publisher does not emit an uncommitted event.

### Asynchronous Publisher Test

A publisher may send events post-commit. In that case, verify:

- Events are eventually sent per retry policy.
- Re-sending does not create duplicate business effects at consumers.
- Outbox records are marked processed at the proper time.
- Send failures do not drop unprocessed records.

Do not check that an event was immediately sent in a transaction unit test if the publisher runs in the background; use appropriate integration or component tests.

## 12. Designing Tests Across Test Layers

Not every test needs a real database. Choose the layer fitting the question.

| Test Layer | What It Can Verify | What It Cannot Prove Alone |
|---|---|---|
| Unit test | Object mutation logic, domain invariants, commit/rollback decisions via interfaces | Real SQL, transactions, and persistence |
| Repository test | Mapping, queries, insert/update/delete with a test database | Behavior of the whole application or distributed system |
| Integration test | Transactions, constraints, read-after-write, and multiple real components | All production infrastructure conditions |
| API/component test | Data observed via API contract | Internal storage details if unexposed by API |
| Restart/recovery test | Data and task recovery across process lifecycle | Every hardware or power failure scenario |
| Distributed/system test | Caches, replicas, event propagation, and convergence | Every possible execution schedule or environment fault |

### Unit Tests

Use objects or fakes to verify:

- Domain methods update the expected fields.
- In-memory invariants are maintained.
- When validation fails, objects do not mutate unexpectedly.
- Services invoke commit or rollback via a unit-of-work abstraction.

Explicitly document that these verify in-memory logic.

### Repository Tests

Run against a test database to verify:

- Data type mappings.
- Queries and filters.
- `UNIQUE`, `FOREIGN KEY`, and `CHECK` constraints.
- Insert/update/delete.
- Flush and commit per framework.
- Reading back from a fresh context.

### Integration Tests

Verify:

- Multi-repository transactions.
- Rollback when a step fails.
- Concurrency and locking.
- Outbox and event publishing.
- Cache invalidation or replicas when in scope.

### API Tests

Call the write API then read via an independent API or client. Verify user-observable contracts, including status and returned data.

Do not substitute direct database checks for API assertions when the goal is protecting the external contract.

## 13. Practical Example: Updating Customer Profile

Suppose the requirements are:

- Authorized users can change their shipping address.
- Once the API returns success, the change is committed to the primary store.
- A new read request must see the new address.
- Email and verification status must remain unchanged.

### Test Case

| Field | Content |
|---|---|
| Test ID | TC-DATA-CUSTOMER-01 |
| Preconditions | `CUS-10` has address A, email E, status `VERIFIED` |
| Action | Call API to change address to B |
| Expected response | Success per API contract |
| State assertion | Fresh context reads address B |
| Invariant | `email` remains E; `status` remains `VERIFIED` |
| Persistence assertion | Read via fresh context/connection from primary |
| Evidence | Response, customer record, version, and audit log |

### Commit Failure Test

Simulate a write failure or constraint violation:

- API does not return success.
- Database still holds address A.
- No successful `AddressChanged` event is emitted.
- Request retries are handled per idempotency if specified by the contract.

Do not merely check whether the object inside the service still holds address B; the object may retain uncommitted changes.

## 14. Practical Example: Money Transfer Rollback

Suppose account A has 500,000 and B has 200,000. Transferring 100,000 must preserve the total balance.

### Successful Commit Test

| Account | Before | After |
|---|---:|---:|
| A | 500,000 | 400,000 |
| B | 200,000 | 300,000 |
| Total | 700,000 | 700,000 |

After transfer returns success, open a fresh context and verify both balances along with the persisted transfer record.

### Mid-Operation Rollback Test

Inject a failure when writing account B after A's update has been processed in the transaction:

| Account | Before | Expected After Rollback |
|---|---:|---:|
| A | 500,000 | 500,000 |
| B | 200,000 | 200,000 |
| Total | 700,000 | 700,000 |

Additional expectations:

- No successful transfer record.
- No `TransferCompleted` event emitted.
- Reading via a fresh context shows initial balances.
- Error returned per contract.

If the system uses a saga instead of a local transaction, the expected state might be `COMPENSATION_PENDING` followed by compensation. In that case, tests must verify the full workflow and convergence point rather than expecting instant rollback.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Reading back the same object after assignment | Test passes even if unpersisted | Read via a fresh context or connection |
| Treating `save` as `commit` | Misses deferred flush or incomplete transaction | Verify repository/ORM semantics |
| Treating `flush` as `commit` | Test misses rollbacks | Verify from a new transaction |
| Using same identity map for read-back | Receives cached object instead of database row | Close context and create a fresh one |
| Checking only HTTP 200 response | Misses unpersisted or corrupted data | Read back state per contract |
| Checking only database, ignoring response | Fails to protect API contract | Check both response and persistence when needed |
| Skipping mid-operation rollback | Partial data may persist | Induce controlled failure and verify all records |
| Ignoring replica lag | False failures before system converges | Clarify read source and consistency contract |
| Cache masking stale data | Test cannot tell if database updated | Bypass cache or test cache separately |
| Using fakes to prove real transactions | Misses constraints and isolation | Add repository/integration tests |
| Reusing context after transaction error | Dirty data may be written unintentionally | Discard/reload per framework semantics |
| Not checking post-commit side effects | Events may emit before data is persisted | Check outbox and transaction boundaries |

## 16. Test Case Template and Traceability Matrix

### Persistence Specification Template

| Field | Content |
|---|---|
| Persistence Rule ID | Storage rule identifier |
| Entity / Aggregate | Data object or aggregate |
| Operation | Insert, update, delete, or transaction |
| Initial state | Pre-operation state |
| In-memory expectation | Value in context after processing |
| Persistence boundary | Flush, commit, or write API |
| Read path | Fresh context, primary, replica, cache, or API |
| Consistency requirement | Read-your-writes, eventual, or other level |
| Failure behavior | Rollback, compensation, or retry |
| Invariant | Rule that must hold |
| Evidence | Records, versions, events, or responses |

### Test Case Template

~~~text
Test ID:
Name:
Requirement / Persistence Rule / Risk ID:
Entity / Aggregate:
Operation:

Initial persisted state:
Initial in-memory state:
Preconditions:
Input:
Action:
1.
2.

Expected in-memory state:
Expected persistence behavior:
- Flush:
- Commit / rollback:

Read-back path:
- Context/connection:
- Primary/replica/cache:
- Read timing:

Expected persisted state:
Expected side effects:
Forbidden side effects:
Evidence:
~~~

### Example Traceability Matrix

| Requirement / Rule | Test ID | Observation Point | Evidence |
|---|---|---|---|
| RULE-CUSTOMER-01: Address change is persisted | TC-DATA-CUSTOMER-01 | Fresh context reading from primary | Customer record and version |
| INV-TRANSFER-01: Atomic transfer | TC-DATA-TRANSFER-01 | After commit or rollback | Balances of A, B, and transfer record |
| RULE-ORDER-02: No event emitted before commit | TC-DATA-OUTBOX-01 | Outbox and publisher | Outbox record, event ID |
| RULE-CACHE-01: Cache reflects updates per contract | TC-DATA-CACHE-01 | Read path through cache | Value and cache version |
| RULE-RECOVERY-01: Data survives restart | TC-DATA-RESTART-01 | Client after restart | Persisted record and recovery state |

These IDs are illustrative examples. In real projects, use managed requirement, risk, and test IDs.

## 17. Process for Designing In-Memory vs. Persisted State Tests

1. **Identify the requirement:** does the rule speak to the current object, committed data, or data propagated to read models?
2. **Map the write lifecycle:** load, modify, track, flush, commit, publish, and read back per real architecture.
3. **Define transaction boundaries:** which changes must commit or roll back together?
4. **Select observation points:** object, fresh context, primary, replica, cache, API, or post-restart.
5. **Select test layers:** unit, repository, integration, API, restart/recovery, or distributed.
6. **Write success tests:** insert/update/delete and read back via an appropriate independent path.
7. **Write failure tests:** errors before/after flush, mid-flight failures, rollback, and retries.
8. **Verify invariants:** balances, totals, data relationships, outbox, and side effects.
9. **Handle consistency:** determine read-your-writes, cache invalidation, and convergence conditions.
10. **Traceability:** link requirements, persistence rules, transactions, test IDs, and evidence.

## 18. Pre-Completion Checklist

- [ ] In-memory state and persisted state are clearly distinguished.
- [ ] `save`, `flush`, and `commit` are defined per real semantics.
- [ ] Observation points align with test objectives.
- [ ] Persistence is not proven solely by re-reading an object or identity map.
- [ ] Tests exist that read back via a fresh context or connection when needed.
- [ ] Insert, update, and delete have explicit expected states.
- [ ] Successful transaction commits are tested.
- [ ] Rollback on mid-operation failures is tested.
- [ ] Data invariants are verified after commit/rollback.
- [ ] Caches and replicas are accounted for per consistency contract.
- [ ] Events or outbox entries are not emitted before commit.
- [ ] Asynchronous propagation has convergence conditions and timeouts.
- [ ] Post-restart tests are used when durability across process lifecycle is required.
- [ ] Test doubles are not treated as proof of real persistence.
- [ ] Data, initial states, and environments are reproducible.
- [ ] Requirement ID, Persistence Rule ID, Risk ID, and Test ID are linked.

## Conclusion

Modifying an object in RAM, flushing data, and committing a transaction are distinct milestones. A test that reads back only an object or identity map can pass even when data was never saved. To verify persistence, select proper observation points such as a fresh context, an independent connection, or post-restart reads, while testing commit, rollback, invariants, and side effects. Clearly separating database commits from cache/replica propagation and eventual consistency ensures test cases accurately reflect the storage contract and avoid false conclusions from in-memory state.
