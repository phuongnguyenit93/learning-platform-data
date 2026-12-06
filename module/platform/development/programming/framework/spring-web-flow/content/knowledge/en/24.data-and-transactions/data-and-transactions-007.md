# Reading Data Across Multiple Requests Before Confirming

> **Chapter:** Data and Transactions  
> **Module:** SPRING_WEB_FLOW  
> **Goal:** Design a flow that reads data across multiple HTTP requests before the user confirms; understand which data belongs in flow scope, how to manage short transactions, how to detect changed data, and how to protect confirmation with optimistic locking, reservation holds, transactions, and idempotency.

## 1. The problem: previously read data can change before confirmation

A user opens a scheduling flow and picks the 10:00 time slot. The application reads availability and renders the review page. The user checks email, calls a colleague, and returns several minutes later to click **Confirm**.

During that interval, someone else may have booked the same time slot. The data shown on the review page no longer reflects the latest state.

~~~text
Request 1: GET /booking
  -> read slot 10:00 as available
  -> render chooseSlot

Request 2: POST /booking (next)
  -> read price, policies, customer details
  -> render review

... user thinks ...

Request 3: POST /booking (confirm)
  -> data may have changed
  -> must re-verify before writing
~~~

This is a core characteristic of multi-step applications: **a flow execution can span multiple requests, whereas a database transaction must not span the entire flow execution**.

Users may take minutes or hours between submissions. Never hold transactions and database locks open across that entire interval. Instead, each request executes a short unit of read/write work; on confirmation, the service re-checks business conditions in a new transaction.

## 2. Two distinct lifecycles: flow execution and database transaction

Spring Web Flow preserves the navigation state of a flow run across multiple requests. A transaction manages the atomicity of a group of data operations in the database.

| Concept | Lifecycle | Purpose |
| --- | --- | --- |
| FlowExecution | Across multiple HTTP requests | Holds flow states, events, scopes, and progress |
| Database transaction | Typically within a single service call | Ensures a group of data operations is consistent |
| Flow scope | Within a flow execution | Holds selections/drafts needed in later states |
| Persistence context | Usually tied to an ORM transaction/session | Manages tracked entities |
| Reservation hold | Governed by business rules and expiration | Temporarily reserves a resource while the user confirms |

~~~mermaid
sequenceDiagram
    actor U as User
    participant W as Spring Web Flow
    participant S as BookingService
    participant DB as Database
    U->>W: Request 1: select time slot
    W->>S: loadAvailability()
    S->>DB: SELECT in short transaction
    DB-->>S: available data
    S-->>W: DTO + version
    W-->>U: Render review
    Note over U,DB: User thinks; read transaction has ended
    U->>W: Request 2: confirm
    W->>S: confirm(requestId, slotId, expectedVersion)
    S->>DB: Re-check + write in a new transaction
    DB-->>S: commit or conflict
    S-->>W: confirmed or unavailable
    W-->>U: Result
~~~

The flow execution holds data required for the user experience. The database transaction wraps only the operation that needs protection at that request's moment.

### 2.1. Do not hold a transaction open while the user views a page

Wrong design:

~~~text
BEGIN TRANSACTION
  read available slots
  render review
  wait 5 minutes for user to click confirm
  write booking
COMMIT
~~~

Long transactions can hold connections, row locks, or version snapshots; they increase contention, timeout risk, and connection pool exhaustion. In multi-step web flows, a transaction must never cover human interaction time.

Proper design:

~~~text
Request A:
  BEGIN
    read data needed for display
  COMMIT

  user views page and thinks

Request B:
  BEGIN
    re-read critical conditions
    verify version/availability
    write booking
  COMMIT
~~~

## 3. Which data should be kept across requests?

Not all data read on the initial request should be stored in flow scope.

| Data type | Suitable handling |
| --- | --- |
| Slot, product, or customer IDs | Can be kept in flow scope; re-verify permissions and existence on use |
| User-entered choices | Keep in form DTO/draft in flow scope |
| Mutable price/availability | Re-read or verify version on confirmation |
| Managed ORM entity | Do not assume the entity remains managed across requests |
| Large or sensitive data | Avoid storing full objects in execution snapshots; store IDs and reload as needed |
| Committed results | Store business ID and read from database for display |
| Single-render-only info | Use request/view scope or recompute |

### 3.1. Keep IDs and user input, not a managed entity

Flow scope outlives a single transaction. A JPA/Hibernate entity loaded inside one persistence context can become detached after the transaction/request finishes.

Example not to rely on:

~~~java
// Do not treat this entity as still managed in a later request.
flowScope.put("product", managedProductEntity);
~~~

On the next request:

- The entity may already be detached.
- Lazy associations may fail to load once the persistence context has closed.
- Entity data may be stale compared to the database.
- Snapshot serialization can fail or bloat if the object graph is complex.

Instead, keep IDs and a small DTO:

~~~java
public class BookingDraft implements Serializable {
    private String slotId;
    private String customerId;
    private Integer attendeeCount;
    private String requestId;
    private Long expectedSlotVersion;

    // getters/setters
}
~~~

On the confirm request, the service reloads the entity by ID and checks current state. The DTO holds only what is needed to express the user's intent.

### 3.2. Do not trust flow-scope data as validated truth

Flow scope stores execution state, not a security boundary or authoritative source of truth.

Before using an ID, price, or quantity to write data, the service must:

- Verify the current user has permission to act on the resource.
- Load authoritative data from the database.
- Recalculate prices/totals from a trusted source.
- Check current status and preconditions.
- Ignore any client-tamperable values.

## 4. Reading data at individual states

A scheduling flow can read data at different points:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="loadOptions">

    <action-state id="loadOptions">
        <evaluate expression="bookingAction.loadOptions(flowRequestContext)"/>
        <transition on="success" to="chooseSlot"/>
    </action-state>

    <view-state id="chooseSlot" view="booking/choose-slot">
        <transition on="next" to="loadReview"/>
    </view-state>

    <action-state id="loadReview">
        <evaluate expression="bookingAction.loadReview(flowScope.bookingDraft)"/>
        <transition on="success" to="review"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
    </action-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="confirmBooking"/>
    </view-state>

    <action-state id="confirmBooking">
        <evaluate expression="bookingAction.confirm(flowScope.bookingDraft)"/>
        <transition on="confirmed" to="completed"/>
        <transition on="conflict" to="loadReview"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
</flow>
~~~

This is an illustrative flow. Beans and views must be registered in the application; event and transition names must match Action outcomes.

### 4.1. Reading lists for display

`loadOptions` can query open slots and return DTOs to the view. The read transaction ends once the service returns.

### 4.2. Re-reading before review

Once the user selects a slot, `loadReview` reloads slot details, pricing, and conditions. If the slot is no longer available, the flow returns to selection.

### 4.3. Confirming is a fresh verification and write operation

Never use availability data from `loadOptions` as proof that the slot is still free on the confirm request. `confirmBooking` must call a service with a fresh transaction, verify conditions, and write the outcome atomically.

## 5. Designing data-reading services with short transactions

A service can use `@Transactional(readOnly = true)` for read-only queries:

~~~java
@Service
public class BookingQueryService {

    private final SlotRepository slotRepository;

    public BookingQueryService(SlotRepository slotRepository) {
        this.slotRepository = slotRepository;
    }

    @Transactional(readOnly = true)
    public SlotReviewDto loadReview(String slotId) {
        Slot slot = slotRepository.findById(slotId)
                .orElseThrow(SlotNotFoundException::new);

        return new SlotReviewDto(
                slot.getId(),
                slot.getStartAt(),
                slot.getPrice(),
                slot.getVersion(),
                slot.isAvailable());
    }
}
~~~

`readOnly = true` is metadata/a hint for the transaction manager and persistence provider. It does not replace authorization checks, does not guarantee every database blocks writes, and does not create a consistent snapshot across requests.

### 5.1. Using DTOs/projections to read just enough

There is no need to load an entire entity graph when the review page only shows time, price, and status:

~~~java
public record SlotReviewDto(
        String slotId,
        Instant startAt,
        BigDecimal price,
        long version,
        boolean available) {
}
~~~

DTOs reduce data fetched and passed through the flow, avoid depending on lazy associations after the transaction, separate UI models from persistence entities, and capture the version to detect later changes.

If the project uses a Java version prior to records, create a regular DTO class.

## 6. Re-verifying data when the user confirms

For example, the review page displays:

~~~text
Time slot: 10:00 - 10:30
Price: 250,000 VND
Status: Available
~~~

This data was read at render time. It may change before the user submits.

The confirmation service must reload data itself:

~~~java
@Service
public class BookingCommandService {

    private final SlotRepository slotRepository;
    private final BookingRepository bookingRepository;

    public BookingCommandService(
            SlotRepository slotRepository,
            BookingRepository bookingRepository) {
        this.slotRepository = slotRepository;
        this.bookingRepository = bookingRepository;
    }

    @Transactional
    public BookingConfirmation confirm(
            String slotId,
            String customerId,
            String requestId,
            long expectedVersion) {

        Slot slot = slotRepository.findById(slotId)
                .orElseThrow(SlotNotFoundException::new);

        if (slot.getVersion() != expectedVersion) {
            throw new SlotChangedException();
        }

        if (!slot.isAvailable()) {
            throw new SlotUnavailableException();
        }

        slot.reserve();
        Booking booking = Booking.create(slot, customerId, requestId);
        bookingRepository.save(booking);
        return BookingConfirmation.from(booking);
    }
}
~~~

This example illustrates the verification flow. In applications with real concurrency, reading the version and checking it in Java alone is insufficient if another transaction can write between the read and the commit. You need ORM optimistic locking, a conditional update, or an appropriate pessimistic lock to protect the check-and-write.

### 6.1. Recalculating prices on the server

If the user sends a price from the browser or flow scope, the service must never trust that price when creating the booking. Fetch current pricing from the database or pricing service, recalculate the total, and store the applied price snapshot on the booking.

If the price changed, return an outcome like `priceChanged` so the flow shows the new price and asks the user to re-confirm.

### 6.2. Checking ownership and permissions

Do not verify only slot availability. The service must verify the customer/draft belongs to the current principal. Do not allow altering customer ID in the form to book on behalf of another user unless business rules permit it.

## 7. Optimistic locking with version

When many users read the same data and conflict probability is low, optimistic locking is a suitable choice. The entity carries a version:

~~~java
@Entity
public class Slot {

    @Id
    private String id;

    private boolean available;

    @Version
    private long version;

    public void reserve() {
        if (!available) {
            throw new SlotUnavailableException();
        }
        available = false;
    }
}
~~~

When the ORM updates the entity, the version detects whether another transaction modified the record. If a conflict occurs, the persistence provider can throw an optimistic locking exception at flush/commit.

### 7.1. Why must the version be checked at write time?

Suppose two transactions read the same record:

~~~text
Slot 10:00, version = 7, available = true
~~~

Two users confirm concurrently:

~~~text
Transaction A: reads version 7
Transaction B: reads version 7
Transaction A: reserves and commits version 8
Transaction B: attempts update with version 7
Transaction B: optimistic lock conflict
~~~

Only one transaction can update against the old version. The other request must handle the conflict and prompt the user to choose again.

### 7.2. Do not treat entity/version in flow scope as the sole source of truth

Flow scope can hold `expectedVersion` to detect that the review page became stale. However, storing a version in a DTO does not protect the database by itself. Real protection must live in the conditional update/flush/commit statement.

### 7.3. Converting conflicts into an Event

An Action can translate an optimistic locking conflict into a displayable business outcome:

~~~java
public String confirm(BookingDraft draft) {
    try {
        bookingCommandService.confirm(
                draft.getSlotId(),
                draft.getCustomerId(),
                draft.getRequestId(),
                draft.getExpectedSlotVersion());
        return "confirmed";
    } catch (OptimisticLockingFailureException
             | SlotChangedException ex) {
        return "conflict";
    }
}
~~~

This is a conceptual example. Catch the exact exceptions thrown by your persistence provider/Spring Data and ensure the transaction has rolled back before the flow proceeds. If a transaction is marked rollback-only, do not continue using that same transaction to write more data.

The flow can route:

~~~xml
<action-state id="confirmBooking">
    <evaluate expression="bookingAction.confirm(flowScope.bookingDraft)"/>
    <transition on="confirmed" to="completed"/>
    <transition on="conflict" to="loadReview"/>
</action-state>
~~~

On conflict, `loadReview` reloads price and availability. The view should explain what changed and ask the user to re-confirm if needed.

## 8. Pessimistic locking when short-lived resource protection is required

For scarce resources or frequent contention, you can use a pessimistic lock inside the confirmation transaction:

~~~java
public interface SlotRepository extends JpaRepository<Slot, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select s from Slot s where s.id = :id")
    Optional<Slot> findByIdForUpdate(@Param("id") String id);
}
~~~

Service:

~~~java
@Transactional
public BookingConfirmation confirm(String slotId, String requestId) {
    Slot slot = slotRepository.findByIdForUpdate(slotId)
            .orElseThrow(SlotNotFoundException::new);

    if (!slot.isAvailable()) {
        throw new SlotUnavailableException();
    }

    slot.reserve();
    return bookingRepository.save(
            Booking.create(slot, requestId)).toConfirmation();
}
~~~

A pessimistic lock holds a row lock during the active transaction. The transaction must stay short—never wait on the user or remote APIs while holding the lock.

### 8.1. Never lock a row while rendering review and hold it across the next request

Never open a transaction to acquire `PESSIMISTIC_WRITE`, render a view, and wait for the user to click Confirm. Doing so holds the lock indefinitely.

If you need to guarantee a slot stays reserved for a few minutes, use a stateful, expiring reservation hold in the database—not a long transaction.

### 8.2. Choosing optimistic vs. pessimistic

| Criterion | Optimistic locking | Pessimistic locking |
| --- | --- | --- |
| Conflict handling | Detected at write time | Blocks competing transactions |
| Best suited for | Read-heavy, write-light, low contention | Hot resources needing short serialization |
| Impact | May roll back and ask to retry | Can increase lock waits/deadlocks |
| Lock duration | No row lock held across read phase | Held during the transaction |
| Requirement | Version column or conditional update | Database supporting locking semantics |

Neither option is universally better. Measure conflict rates, latency, and database load to choose.

## 9. Reservation holds when resources must be held while the user confirms

Sometimes business rules require not only reading availability but also placing a temporary hold—for example, giving the user 5 minutes to complete payment.

~~~text
AVAILABLE
   |
   | create hold
   v
HELD (expiresAt)
   |               \
   | confirm        \ timeout/expire
   v                 v
CONFIRMED          AVAILABLE
~~~

A hold is a time-bounded business record:

~~~java
public class ReservationHold {
    private String holdId;
    private String slotId;
    private String ownerId;
    private Instant expiresAt;
    private HoldStatus status;
}
~~~

When the user selects a slot:

1. Service creates a hold in a short transaction.
2. Database marks the slot or capacity as reserved.
3. Flow scope stores `holdId`, holding no row lock.
4. User reviews and completes the next step.
5. On confirm, service verifies the hold is still valid and belongs to the owner.
6. If valid, transitions the hold to confirmed inside a transaction.
7. If expired, returns a `holdExpired` outcome so the user can choose again.

### 9.1. Holds must be controlled atomically

Never create a hold by SELECTing remaining spots, incrementing a counter in Java, and INSERTing without constraints or locking. Two concurrent requests can both observe one available spot. Use a conditional update, unique constraint, row lock, or suitable atomic strategy so total holds/bookings never exceed capacity.

### 9.2. Holds must expire and be cleaned up

A hold can be abandoned when a user closes the browser. The system needs:

- Explicit `expiresAt`.
- Expiration check right inside the confirm operation.
- Cleanup job for expired holds or release-on-access logic.
- Handling for delayed cleanup jobs.
- Database-enforced rules ensuring expired holds no longer consume capacity.

Do not rely solely on a scheduler to determine hold validity. Confirm must check expiration itself inside the transaction.

### 9.3. Displayed countdown does not replace server expiration

A browser countdown is purely a UI hint. Client clocks can drift or be tampered with. Only the server/database decides whether a hold is still valid using trusted time.

## 10. Transaction boundaries when reading multiple data sources

A review page may need data from multiple services: slots/availability, pricing, customer profile, cancellation policy, taxes/fees. A single database transaction across all sources is not always required. Define consistency requirements clearly.

### 10.1. Display-only data

Each source can be read via short queries to assemble a Review DTO. The review page should indicate the timestamp or data version when meaningful.

### 10.2. Data governing write validity

Availability, capacity, applied pricing, and account status must be re-verified inside the confirmation transaction or backed by a snapshot/version with an explicit contract.

### 10.3. Data from remote services

Never hold a database transaction open while calling a slow remote API. When coordinating across systems, consider saving a pending request for background processing, expiring holds/reservations, business sagas/workflows, outbox/inbox patterns, or reconciliation when timeouts leave outcomes uncertain.

A local database transaction cannot guarantee atomicity with an external HTTP API on its own.

## 11. Isolation levels and their meaning across requests

Isolation levels govern how concurrent transactions observe each other's changes. However, transaction isolation does not span across two independent HTTP requests.

| Isolation | Overview |
| --- | --- |
| READ_UNCOMMITTED | May read uncommitted data if supported by the database |
| READ_COMMITTED | Reads only committed data; each query may see newer commits |
| REPEATABLE_READ | Within one transaction, repeated reads see consistent values per DB semantics |
| SERIALIZABLE | Provides stronger isolation, may increase contention/retries |

Even if request A runs under `REPEATABLE_READ`, request B several minutes later is a new transaction. It does not inherit transaction A's snapshot.

### 11.1. Never use isolation levels to keep data consistent across user think time

To lock in a quoted value, create an explicit business snapshot:

- A price quote with `quoteId`, version, and validity window.
- A reservation hold with `holdId` and `expiresAt`.
- An order storing the exact prices/taxes applied at confirmation time.

A business snapshot has explicit rules and a lifecycle; it is distinct from a database transaction snapshot.

### 11.2. Choose isolation according to invariants

For example, an invariant such as "never book beyond capacity" must be enforced via appropriate database/transaction mechanisms—not solely by reading available count. Use conditional updates, unique constraints, row locks, or serializable transactions depending on the data model.

## 12. Idempotency when the user confirms multiple times

A user may double-click, refresh after a dropped response, hit Back and resubmit, open two tabs on the same draft, or retry after a timeout.

A request may have already committed even if the browser never received the response. If the Action invokes the service again without idempotency, the system may create a second booking/order.

### 12.1. Creating a request ID for business intent

When initializing a draft, generate a stable request ID:

~~~java
String requestId = UUID.randomUUID().toString();
draft.setRequestId(requestId);
~~~

The request ID must correspond to one business intent, persist across requests, and never be regenerated on each Confirm click.

### 12.2. Unique constraint as the final safeguard

Schema example:

~~~sql
CREATE TABLE booking (
    id            VARCHAR(64) PRIMARY KEY,
    request_id    VARCHAR(64) NOT NULL,
    slot_id       VARCHAR(64) NOT NULL,
    customer_id   VARCHAR(64) NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    CONSTRAINT uq_booking_request UNIQUE (request_id)
);
~~~

When two requests try to insert the same request ID, the database permits only one row. The service catches duplicate-key errors appropriately for its transaction/provider and reads back the existing booking to return the same result.

### 12.3. Do not use the execution key as a request ID

A flow execution can finish or be restarted. A business request ID needs to survive across retries and be queryable independently of the flow. The two keys have different lifecycles.

## 13. Changed data and user experience

If confirmation detects that data changed, do not merely throw a generic technical error.

~~~text
Review page:
  10:00 - 10:30
  250,000 VND

At confirm time:
  slot was booked by someone else

Result:
  "This time slot is no longer available.
   Please select another time slot."
~~~

Possible outcomes:

| Outcome | Flow behavior |
| --- | --- |
| confirmed | Transition to completion page |
| slotUnavailable | Return to slot selection |
| priceChanged | Reload price and ask for re-confirmation |
| holdExpired | Explain hold expired and choose again |
| customerChanged | Refresh customer information |
| conflict | Reload review and let user decide |

### 13.1. Do not silently accept price changes

If the price increases after review, do not automatically create the booking at the new price without notice. Display the updated price and require the user to confirm again per product rules.

### 13.2. Do not blindly restore stale form data

When returning to review, preserve valid user selections while reloading authoritative data. Distinguish user input to keep, system data to refresh, and invalidated data to discard.

## 14. Action orchestrating reads and confirmation

A POJO action can call the query service and command service:

~~~java
public class BookingAction {

    private final BookingQueryService queryService;
    private final BookingCommandService commandService;

    public BookingAction(
            BookingQueryService queryService,
            BookingCommandService commandService) {
        this.queryService = queryService;
        this.commandService = commandService;
    }

    public String loadReview(BookingDraft draft,
                            RequestContext context) {
        SlotReviewDto review = queryService.loadReview(draft.getSlotId());

        context.getFlowScope().put("slotReview", review);
        draft.setExpectedSlotVersion(review.version());
        return review.available() ? "success" : "slotUnavailable";
    }

    public String confirm(BookingDraft draft) {
        try {
            commandService.confirm(
                    draft.getSlotId(),
                    draft.getCustomerId(),
                    draft.getRequestId(),
                    draft.getExpectedSlotVersion());
            return "confirmed";
        } catch (SlotUnavailableException
                 | SlotChangedException ex) {
            return "conflict";
        }
    }
}
~~~

This is a structural example; add principal/ownership checks and idempotency handling in the service. Do not treat the Action receiving `BookingDraft` from flow scope as proof the draft is valid.

### 14.1. Actions do not own long transactions

The query service has its own read transaction; the command service has its own write transaction. The Action only calls these methods and maps results to Events. Avoid placing a transaction on an orchestrating method spanning multiple operations or trying to hold a transaction across a flow execution.

### 14.2. Avoid calling services repeatedly from view expressions

If EL expressions in views or `on-render` invoke heavy queries, every render/refresh repeats the query. Centralize reads in appropriate actions or use caches with clear invalidation, and measure query counts per request.

## 15. Testing data across multiple requests

A service unit test verifying transaction logic is not enough. Test the full gap between the read request and the write request.

| Scenario | What to verify |
| --- | --- |
| Read slot then confirm immediately | Booking created when preconditions still hold |
| Read slot, someone else books first | Confirm returns conflict, no duplicate write |
| Price changes between review and confirm | User sees new price and re-confirms |
| Hold expires before confirm | Confirm rejects stale hold |
| Two confirm requests with same request ID | Only one booking is created |
| Two confirm requests with different request IDs on same slot | Capacity is never exceeded |
| Session/flow execution expires | Committed business data is never lost |
| Customer ID tampered with in request | Ownership check rejects |
| Remote service timeout | Pending/unknown state is reconciled |
| Lazy entity accessed in later request | Does not rely on old persistence context |

### 15.1. Two-request integration test

~~~text
start booking flow
request 1: load slots and review

external actor:
  reserve the selected slot and commit

request 2: submit confirm using the old review data

assert:
  no second booking is created
  result is conflict or slotUnavailable
  flow returns to a state that can reload availability
~~~

The test must use an independent database transaction for the external actor; if the test holds an uncommitted outer transaction, the flow request may not observe the change under the test's isolation settings.

### 15.2. Testing optimistic locking

1. Two transactions load the same entity at version N.
2. Transaction A updates and commits.
3. Transaction B updates the stale entity.
4. Verify B hits an optimistic locking conflict.
5. Verify transaction B rolls back.
6. Verify the Action translates the conflict into the appropriate Event.

### 15.3. Testing reservation holds

- Hold is created and bound to an owner.
- Active hold allows confirm to succeed.
- Expired hold prevents confirm from creating a booking.
- Two concurrent confirm requests for one hold create only one booking.
- Cleanup job does not release an already-confirmed hold.

## 16. Diagnosing common failures

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Review page shows stale availability | Not re-read before confirm | Check query timing and version |
| `LazyInitializationException` | Entity detached after request | Use DTO/ID and reload in service |
| Optimistic lock conflict | Entity modified by another transaction | Read version, bounded retry/reload |
| Overbooking past capacity | Checked only in Java before insert | Conditional update/constraint/lock |
| Transaction timeout | Transaction too long or lock wait | Measure transaction duration and DB waits |
| Price modified by client | Trusted price in flow/request | Recalculate price on server |
| Duplicate bookings created | Missing idempotency | Request ID + unique constraint |
| Hold still blocks capacity after timeout | Inconsistent cleanup/expiry | Check `expiresAt` and status |
| Flow scope too large | Storing entity graphs or unneeded data | Keep minimal DTO/ID |
| Subsequent request misses new data | Misunderstood transaction snapshots/cache | Check fresh transactions, caches, and isolation |

### 16.1. Distinguishing stale data from transaction rollback

A review page displaying an old price does not mean the confirm transaction rolled back. The page may simply be reading a DTO cached in flow scope. Reload from the service to confirm the current price.

### 16.2. Do not blindly retry when commit status is unknown

If the client times out after sending confirm, it is unknown whether the server committed. Look up by request ID before retrying. An idempotent service returns the existing result if the prior attempt succeeded.

## 17. Operations and transaction observability

Monitor:

- Query duration per state.
- Repeated reads of the same data.
- Transaction duration of query/command services.
- Optimistic lock conflict rate.
- Slot unavailable rate at the confirm step.
- Number of holds created, confirmed, and expired.
- Number of duplicate request IDs.
- Connection pool utilization and database lock waits.
- Rate of request timeouts after command submission.

### 17.1. Logging with correlation IDs

~~~text
flowId=booking
stateId=confirmBooking
requestId=...
slotVersionExpected=7
slotVersionCurrent=8
outcome=conflict
correlationId=...
~~~

Do not log personal information, tokens, or the entire flow scope. Request IDs should be technical identifiers containing no customer data.

### 17.2. Alerting on elevated conflict rates

If conflicts spike, multiple users may be targeting a hot resource, reviews may linger too long before confirm, availability caches may live too long, actions may read data at the wrong time, or a background job may update the same entity frequently.

Do not disable optimistic locking to lower error counts. Identify the source of contention and improve the re-selection/hold experience.

## 18. Hands-on exercise: confirming a slot across multiple requests

Build the flow:

~~~text
loadOptions → chooseSlot → loadReview → review → confirmBooking
                                             |             |
                                             |             +→ confirmed → completed
                                             |             +→ conflict → loadReview
                                             |
                                             +→ back → chooseSlot
~~~

**Requirements:**

1. Create `BookingDraft` holding only IDs, user choices, request ID, and expected version.
2. Create a query service using short read transactions returning `SlotReviewDto`.
3. Create a command service using dedicated write transactions.
4. Use `@Version` or a conditional update to guard the slot.
5. Translate conflicts into the `conflict` Event.
6. On conflict, reload review and display what changed to the user.
7. Do not retain managed JPA entities in flow scope across requests.
8. Generate a stable request ID and add a unique constraint to prevent duplicate bookings.
9. If business rules require holding inventory, create `ReservationHold` with `expiresAt`.
10. Test another actor booking the slot between two requests.
11. Test two concurrent confirm requests.
12. Test timeout after commit by querying by request ID.
13. Measure transaction duration, query count, and conflict rate.

**Results table:**

| Item | Expected outcome |
| --- | --- |
| Data in flow scope | Minimal DTO/ID |
| Read transaction | Short, ends before rendering/waiting on user |
| Confirmation transaction | Checks and writes inside the same protective boundary |
| Changed data | Explicit `conflict`/`priceChanged`/`slotUnavailable` |
| Optimistic locking | Detects concurrent modifications |
| Idempotency | One request ID creates at most one booking |
| Reservation hold | Has owner, `expiresAt`, and cleanup |
| Retry after timeout | Looks up prior result first, never writes duplicates |

**Success criteria:** data is re-read when necessary; transactions never span human think time; resources are never overbooked past capacity; flow state holds no stale managed entities; users receive clear messages when conditions change.

## 19. Summary and self-check questions

A multi-step flow can read data on the initial request, preserve user choices in flow scope, and confirm in a later request. Because the gap between requests is unbounded, previously read data can become stale. Keep small DTOs/IDs in flow scope, reload authoritative data in services, and verify permissions, availability, pricing, and version at confirmation time.

Each request should execute short transactions. Use optimistic locking or conditional updates to detect conflicts; use pessimistic locks inside short transactions when warranted; use expiring reservation holds if business rules genuinely require reserving resources while the user thinks. Idempotency and unique constraints protect writes when requests are retried. Transaction isolation does not preserve snapshots across separate HTTP requests, and ORM entities must not be assumed to remain managed across requests.

**Self-check questions:**

1. Why should a single database transaction not span the entire flow execution?
2. How do flow scope and persistence context lifecycles differ?
3. Why keep IDs/DTOs instead of ORM entities in flow scope?
4. What data must be re-read when the user clicks Confirm?
5. Does `@Transactional(readOnly = true)` guarantee data does not change between requests?
6. How does optimistic locking detect conflicts?
7. Why does checking the version in Java without write-time protection still suffer from race conditions?
8. When should pessimistic locking be used?
9. How does a reservation hold differ from holding a transaction/row lock while the user thinks?
10. Why does transaction isolation not share a snapshot across two requests minutes apart?
11. How does an idempotency key differ from an execution key?
12. Which test cases prove confirm neither relies on stale data nor creates duplicate bookings?

## References

- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)
- [Spring Web Flow 2.5.x Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/)
