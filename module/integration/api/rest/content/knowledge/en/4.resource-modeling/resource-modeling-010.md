# Designing Resources for Beyond-CRUD Business Logic

## Lesson Objectives

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, you have seen that resources must be viewed as business concepts with identity and contracts. This lesson moves forward to requirements hard to express with create, read, update, and delete alone: holds, confirmations, approvals, calculations, batch processing, and multi-system coordination.

After this lesson, you will be able to:

- Recognize when a requirement goes beyond simple data editing.
- Choose among updating an existing resource, creating a new business resource, and exposing an explicit operation.
- Design requests/responses for business flows with preconditions, side effects, or long-running execution.
- Identify transaction boundaries, deduplication guarantees, concurrency handling, and partial failures.
- Write contracts clear enough to implement and test in Java/Spring or equivalent technologies.

The primary example is an event-seat registration API for a conference. Preconditions, expiration times, and error codes in this lesson are conventions of the illustrative system.

## 1. Why Mapping Everything to CRUD Is Not Enough

CRUD describes common data operations:

| Operation | Simple example |
| --- | --- |
| Create | Create an attendee profile |
| Read | Read conference details |
| Update | Edit display name |
| Delete | Delete an unused draft |

Yet users typically express needs through intent:

- "Hold two seats for me for a few minutes."
- "Confirm registration from the seats I'm holding."
- "Cancel registration and return seats to the pool."
- "Show me the estimated total fee before I register."
- "Import a list of 5,000 attendees and tell me why each failing row failed."

If you only design column-editing endpoints, clients end up orchestrating business rules themselves:

```http
PATCH /events/evt-2026
Content-Type: application/json

{
  "remainingSeats": 18
}
```

This request gives the server no clue whether the caller wants to hold seats, confirm a booking, or edit configuration. It also lets clients submit stale seat balances, leading to lost updates or overselling capacity.

Similarly, letting clients submit `bookingStatus = CONFIRMED` does not automatically prove valid seats were held, the registrant is authorized, or confirmation did not already happen once before.

Beyond-CRUD design starts from **business intent, preconditions, and outcomes**. Only then do you pick matching resources, URIs, and HTTP methods.

## 2. Exploring the Domain with a Short Table

Before naming endpoints, describe each capability with these questions:

1. Who wants to do what, and to which object?
2. Which conditions must hold true beforehand?
3. Which data comes from the client, and which is decided by the server?
4. Does the result have identity, and does it need to be re-read or tracked?
5. Which data must change together?
6. What happens on retry, contention, or connection loss?

Applied to the conference system:

| Intent | Key conditions | Observable outcome |
| --- | --- | --- |
| Hold seats | Conference open for registration, enough seats left, valid quantity | A time-limited seat hold |
| Confirm booking | Hold still valid, belongs to caller, not yet used | An official booking |
| Cancel booking | Authorized, within cancellation window, not checked in | Cancellation outcome and seats released |
| Check-in | Valid booking, within valid time window, authorized staff | Booking marked as attended |
| Estimate fee | Valid inputs per current policy | Estimated fee breakdown |
| Bulk import | Valid file, authorized to act on conference | Import progress and per-row outcomes |

This table also surfaces invariants:

- Available seat count is non-negative.
- One seat hold can create at most one booking.
- Expired holds cannot be confirmed.
- Cancelling the same booking never releases seats multiple times.
- One user cannot operate on another user's seat hold simply by knowing its ID.

Enforcing these is the server's responsibility. Hiding UI buttons or checking counts before sending requests improves UX, not invariant safety.

## 3. Choosing API Shape by Nature of the Result

Not every intent needs a new resource. Three patterns commonly apply.

### 3.1. Updating Attributes of an Existing Resource

For example, editing an attendee's name:

```http
PATCH /attendees/att-91
Content-Type: application/merge-patch+json

{
  "displayName": "Nguyễn An"
}
```

This fits when the change primarily updates the resource's data, can be validated and finished in one pass, and needs no separate business record.

Editable fields still must be restricted. Never bind the entire request onto an entity and let callers alter `ownerId`, `confirmedAt`, or `remainingSeats`.

### 3.2. Creating a Resource Representing Intent or Business Outcome

A seat hold has an owner, quantity, expiration time, and its own status. It merits an identity:

```http
POST /seat-holds
Content-Type: application/json

{
  "eventId": "evt-2026",
  "quantity": 2
}
```

Likewise, a bulk list import may need a job resource to track progress. This resource does not have to map to a single table; it is an external contract the server is responsible for fulfilling.

### 3.3. Exposing a Meaningful Operation on a Resource

A short operation lacking an independent lifecycle for clients can be exposed directly:

```http
POST /bookings/bkg-501/check-in
```

This design must document preconditions, outcomes, permissions, and repeat-call behavior. Never use `GET` for check-in because GET has safe semantics and is not meant to cause caller-requested business changes.

If check-in involves multiple attempts, scanner devices, fraud investigation, or per-record lookup, promote it to a `check-ins` resource. API shape follows business observation and management needs.

### Decision Matrix

| Question | If the answer is yes |
| --- | --- |
| Only editing data on an existing resource? | Consider `PATCH` or `PUT` per contract |
| Outcome has an ID, history, or separate permissions? | Consider a new business resource |
| Need progress tracking, retries, or per-item errors? | Consider a request/job resource |
| Short action tightly coupled to a resource, no separate read needed? | A POST operation endpoint may make sense |
| Only calculating and returning a result? | Return a computed representation without persisting a long-lived record |

Renaming `cancel` to `cancellation` only helps if you define what that resource represents. Conversely, a verb in a path does not automatically strip an API of HTTP semantics.

## 4. A Resource Model for the Reservation System

Choosing an illustrative model:

| Resource | Sample URI | Meaning |
| --- | --- | --- |
| Conference | `/events/evt-2026` | Information and registration policies |
| Seat availability | `/events/evt-2026/availability` | Snapshot of available seats at read time |
| Seat hold | `/seat-holds/hold-81` | Right to hold a number of seats until a deadline |
| Booking | `/bookings/bkg-501` | Official attendance confirmation |
| Cancellation request | `/bookings/bkg-501/cancellations/can-18` | Cancellation handling record and reason |
| Import batch | `/registration-imports/imp-72` | Progress and outcome of an import run |

Key relationships:

```mermaid
flowchart LR
    E[Conference] --> H[Time-limited seat hold]
    H --> B[Official booking]
    B --> C[Cancellation request]
    I[Import batch] --> B
```

Arrows indicate business relationships, not an assertion that all steps run in one transaction.

In this model, creating a `booking` expresses "confirming registration." No separate `confirm` endpoint is needed if no draft booking exists beforehand. If your system has draft bookings, choose another model; avoid exposing multiple paths with the same effect yet different rules.

The `cancellation` resource is chosen because support staff need to inspect reasons, requesters, and processing results. Without that need, a simpler cancel operation might suffice.

## 5. Designing the Seat-Hold Operation

### Requests Express Demand, Not Outcomes

```http
POST /seat-holds HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: hold-request-7a91

{
  "eventId": "evt-2026",
  "quantity": 2
}
```

The server determines on its own:

- Owner from the authenticated identity.
- Creation time and expiration time.
- Remaining seats from authoritative data.
- Per-person hold limit policies.

Do not let clients declare `ownerId` to hold seats for arbitrary people unless that is an explicitly authorized capability.

### Responses Carry Identity and Expiration

```http
HTTP/1.1 201 Created
Location: /seat-holds/hold-81
Content-Type: application/json
Cache-Control: no-store

{
  "id": "hold-81",
  "eventId": "evt-2026",
  "quantity": 2,
  "status": "ACTIVE",
  "expiresAt": "2026-11-17T03:05:00Z",
  "links": {
    "self": "/seat-holds/hold-81",
    "bookings": "/bookings"
  }
}
```

`201 Created` indicates the seat hold was created. `Location` points to the hold URI, not a promise that official registration is complete.

`expiresAt` needs clear rules: in the example, the hold is usable only when server time is strictly before this deadline. Client clocks only drive countdown displays.

### Protecting Seat Counts Under Contention

Two requests both reading "two seats left" does not mean both can hold two seats. Checking and allocating seats must happen atomically within the right data boundary.

One implementation decrements available seats conditionally while inserting the hold record in the same transaction. If seats run out, no successful hold record may remain.

With counter-based designs, expiration and release must also be guarded so seats are never returned twice. With designs summing active holds, queries and locking must still protect invariants under contention. A plain `SELECT` before writing never provides that guarantee.

Cleanup jobs for expired holds may lag. Therefore, when confirming a booking, the server must still check expiration time, not merely `status = ACTIVE`.

## 6. Confirming Registration by Creating the Outcome Resource

When the user proceeds to register from a seat hold:

```http
POST /bookings HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-request-b18f

{
  "seatHoldId": "hold-81",
  "attendee": {
    "displayName": "Nguyễn An",
    "email": "an@example.com"
  }
}
```

The request excludes:

- Client-chosen `status: CONFIRMED`.
- `confirmedAt` or `ownerId`.
- A new seat count differing from the held quantity.
- Remaining conference seat count.

The server checks hold ownership, validity, attendee data, and registration rules. On success:

```http
HTTP/1.1 201 Created
Location: /bookings/bkg-501
Content-Type: application/json
ETag: "booking-bkg-501-v1"
Cache-Control: no-store

{
  "id": "bkg-501",
  "eventId": "evt-2026",
  "seatHoldId": "hold-81",
  "quantity": 2,
  "status": "CONFIRMED",
  "confirmedAt": "2026-11-17T03:02:00Z",
  "links": {
    "self": "/bookings/bkg-501",
    "cancellations": "/bookings/bkg-501/cancellations"
  }
}
```

### Changes That Must Be Consistent

In a single-database deployment, the confirmation transaction may include:

1. Validating and consuming the active hold.
2. Creating the official booking.
3. Writing required history.
4. Writing an outbox event if notifications follow afterward.

A uniqueness constraint on the booking's hold reference protects "one hold creates at most one booking." It complements domain checks and deduplication rather than relying purely on pre-write reads.

Consuming a hold transfers the seat allocation to the booking. Never keep the hold counting against capacity while deducting seats a second time for the booking.

Confirmation emails can be sent after the local transaction commits. If email delivery fails, the booking may still have succeeded; the system should track and retry notifications without recreating the booking.

## 7. Distinguishing Computation Resources from Business Commitments

Before holding seats, clients may need a fee estimate:

```http
POST /booking-estimates HTTP/1.1
Content-Type: application/json

{
  "eventId": "evt-2026",
  "quantity": 2,
  "discountCode": "EARLY_ACCESS"
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "eventId": "evt-2026",
  "quantity": 2,
  "estimatedTotal": {
    "amount": "900000",
    "currency": "VND"
  },
  "calculatedAt": "2026-11-17T03:00:00Z",
  "binding": false
}
```

In this contract, the API returns a point-in-time calculation. There is no durable resource to re-read later, so the response omits fake IDs or non-existent `Location` headers.

POST can fit when calculation inputs have complex structure. Even though this operation alters no business data, do not assume HTTP components treat POST like GET for automatic caching or retries.

Distinguish three levels:

| Capability | Commitment |
| --- | --- |
| Read availability | Informational snapshot at read time |
| Estimate fee | Computed from inputs and current policy |
| Create seat hold | Commitment holding seats per published duration and terms |

If the product needs a guaranteed price for a time window, design a quote resource with an ID, expiration, and usage rules. Never call an estimate a binding quote if the server can freely recalculate on confirmation.

Preview results also do not exempt the server from rechecking at execution time. Permissions, capacity, or policies may change between requests.

## 8. Cancellation Is a Business Workflow, Not Just Data Deletion

Suppose confirmed bookings must be retained for lookup and reporting. Then cancelling a booking should be expressed as a business action:

```http
POST /bookings/bkg-501/cancellations HTTP/1.1
Content-Type: application/json
Idempotency-Key: cancellation-request-c301

{
  "reasonCode": "ATTENDEE_REQUEST",
  "comment": "Unable to arrange schedule to attend"
}
```

If processed immediately, the server may return:

```http
HTTP/1.1 201 Created
Location: /bookings/bkg-501/cancellations/can-18
Content-Type: application/json
Cache-Control: no-store

{
  "id": "can-18",
  "bookingId": "bkg-501",
  "status": "COMPLETED",
  "bookingStatusAfter": "CANCELLED",
  "releasedQuantity": 2
}
```

The local transaction must ensure updating booking status and releasing seats never drift out of sync.

`DELETE /bookings/bkg-501` can be defined for deleting a resource, yet does not naturally convey "cancel with reason, enforce policy, and keep record." Do not choose DELETE merely because a UI button is labeled "Cancel."

If refunds via a payment system are added later, the cancellation model must describe its relationship to refunds: request received, attendance cancelled, and money refunded are distinct outcomes. Never return a generic completed status while an obligation remains unsettled.

### When a Direct Operation Suffices

For check-in, the contract might choose:

```http
POST /bookings/bkg-501/check-in HTTP/1.1
Idempotency-Key: checkin-scan-88
```

The response returns the checked-in booking with `200 OK`. The contract specifies that repeating the same intent does not record extra check-ins or increment attendance counters.

If the booking is cancelled, the operation is rejected. Even with a valid booking code, the server must verify the scanning staff member has permission on the conference.

## 9. Using Job Resources for Long-Running Processing

Large list imports should not hold HTTP connections open indefinitely and leave clients unaware of outcomes on network drops.

Suppose the user uploaded a file to system-managed storage and received `fileId`. They launch an import:

```http
POST /registration-imports HTTP/1.1
Content-Type: application/json
Idempotency-Key: import-request-81af

{
  "eventId": "evt-2026",
  "fileId": "file-77",
  "mode": "PARTIAL"
}
```

```http
HTTP/1.1 202 Accepted
Location: /registration-imports/imp-72
Content-Type: application/json
Cache-Control: no-store

{
  "id": "imp-72",
  "status": "QUEUED",
  "processedRows": 0,
  "links": {
    "self": "/registration-imports/imp-72",
    "rowResults": "/registration-imports/imp-72/row-results"
  }
}
```

`202 Accepted` indicates the request was accepted for processing. It does not claim all rows were registered successfully.

Creating the job record and the unfinished import business process are two distinct facts. A contract could also choose `201 Created` to emphasize job-resource creation; if so, it still must document the pending status. This lesson uses `202` to emphasize the pending business outcome.

### Tracking Results

```http
GET /registration-imports/imp-72 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "imp-72",
  "status": "COMPLETED_WITH_ERRORS",
  "totalRows": 5000,
  "processedRows": 5000,
  "succeededRows": 4980,
  "failedRows": 20,
  "completedAt": "2026-11-17T03:12:00Z",
  "links": {
    "rowResults": "/registration-imports/imp-72/row-results"
  }
}
```

HTTP `200` means only that reading the job resource succeeded. Import outcomes reside in business fields.

Documentation must specify:

- Which statuses are in-progress and which are terminal.
- Whether progress counters are exact immediately or updated in batches.
- How per-row results are paginated.
- Retention lifetime for jobs and result files.
- Recommended polling cadence, backoff, or alternative notification mechanisms.
- Behavior after worker failures and process restarts.
- Permissions to read files, view errors, and download result data.

Never let workers fetch arbitrary client-supplied URLs merely because a request has a `sourceUrl` field. In the example, the server validates that `fileId` lies within allowed access scope and permitted data types.

## 10. Decide Explicitly Between Atomic and Partial Batch Execution

"Import a list" is not enough to define behavior. Pick an execution model.

### All-or-Nothing

If any row fails, the entire batch creates zero bookings.

The advantage is a simple overall result for users. However, enforcing atomicity on a huge file can require long transactions, broad locks, and heavy resources. Design within realistic limits.

Simply validating the whole file first and then writing row by row does not create atomicity. Data can change between validation and writes, and processes can stop mid-way.

### Partial Success

In the example, `mode = PARTIAL` allows each row to succeed or fail independently:

```json
{
  "items": [
    {
      "rowNumber": 1,
      "status": "SUCCEEDED",
      "bookingId": "bkg-601"
    },
    {
      "rowNumber": 2,
      "status": "FAILED",
      "code": "EVENT_CAPACITY_EXCEEDED"
    }
  ],
  "nextCursor": "opaque-next-page"
}
```

Clarify further:

- Each row must be processed atomically within its own scope.
- When a worker retries, an already-succeeded row must not create a second booking.
- Whether allocating the last remaining seats is ordered by row, by batch, or not guaranteed.
- Whether users resubmit failed rows in a new job or resume the existing job.
- How long failed records retain personal data.

An idempotency key on the job-creation request prevents duplicate jobs only. It does not automatically protect individual rows inside. Stable per-row identity and corresponding storage constraints may be needed.

The HTTP status code for reading a job must not hide per-row errors. When a job finishes with errors, clients need a clear status and result structure.

## 11. Defining Transaction Boundaries and Recovery

One HTTP request can coordinate multiple components. It does not automatically turn the whole chain into an atomic transaction.

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant W as Worker
    participant N as Notification System

    C->>A: Create booking from hold
    A->>D: Consume hold + create booking + write outbox
    D-->>A: Commit
    A-->>C: 201 Created
    W->>D: Read pending event
    W->>N: Send notification
    N-->>W: Delivery result
```

A booking may already exist even before notification delivery succeeds. The server must design recovery accordingly.

### Across Multiple Independent Systems

If holds, payments, and ticket issuance live in three separate services, decide:

- Which step establishes the user commitment.
- Which status reflects pending work.
- Which steps can retry safely.
- What must be compensated when progress cannot continue.
- Which cases require staff intervention.

Compensation is a new business action, not rewinding time. An already-sent email cannot be "unsent"; a captured charge may require a separate refund transaction.

The API should surface results clearly enough for clients to know whether to wait, fix input, retry the same intent, or contact support. Never return final success merely because a message was placed onto a queue.

## 12. Distinguishing Deduplication, Versioning, and Business Conditions

These three problems often appear together:

| Problem | Example | Mechanism to consider |
| --- | --- | --- |
| Request resent | Client missed booking-creation response | Idempotency key and persisted processing result |
| Contention for shared data | Two users grab the last seats | Transactions, locks, conditional updates |
| Client edits from stale representation | Staff cancels booking after check-in occurred | ETag/`If-Match` or contract versioning |
| Condition no longer holds | Seat hold expired | Business validation at execution time |

`If-Match` does not replace capacity protection across multiple resources. Idempotency keys do not stop two different users from competing for the same seats either.

For examples using `Idempotency-Key`, the contract must define at minimum:

- Key scope tied to caller/tenant and operation type.
- How equivalent payloads are identified.
- Outcome when the same key is sent with a different payload.
- Retention lifetime for keys and results.
- How two concurrent requests with the same key are handled.
- Consistency between deduplication records and business data.

This header is used as an API convention in this lesson. The server must genuinely implement request identification and arbitration; the header name alone provides no guarantees.

A timed-out client cannot know for sure that the request failed. It should reuse the same key for the same intent or read the known result resource instead of immediately issuing a fresh intent.

## 13. Structured Errors and Supporting Next Decisions

Suppose a user confirms an expired hold:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/seat-hold-expired",
  "title": "Seat hold has expired",
  "status": 409,
  "detail": "Cannot create a booking from this seat hold.",
  "instance": "/seat-holds/hold-81",
  "code": "SEAT_HOLD_EXPIRED"
}
```

The client can inspect `code` to offer creating a new hold. Never parse `detail` wording.

Illustrative error table:

| Scenario | HTTP | Example business code |
| --- | --- | --- |
| Unreadable JSON | `400 Bad Request` | `MALFORMED_REQUEST` |
| Quantity outside request bounds | `422 Unprocessable Content` | `INVALID_HOLD_QUANTITY` |
| Missing valid authentication credentials | `401 Unauthorized` | `AUTHENTICATION_REQUIRED` |
| Unauthorized on conference | `403 Forbidden` | `EVENT_ACCESS_DENIED` |
| Resource does not exist | `404 Not Found` | `RESOURCE_NOT_FOUND` |
| Insufficient seats left | `409 Conflict` | `EVENT_CAPACITY_EXCEEDED` |
| Same idempotency key with different content | `409 Conflict` | `IDEMPOTENCY_KEY_REUSED` |
| `If-Match` precondition mismatch | `412 Precondition Failed` | `RESOURCE_VERSION_MISMATCH` |

These are choices of the illustrative contract. What matters is consistent categorization so clients know when to fix requests, re-read, or stop.

Temporary system errors occurring when a commit may have happened must be handled carefully. Clients must not conclude data remained unchanged solely from an error or lost response. Deduplication and result lookup resolve that uncertainty.

## 14. Sketching Implementation Boundaries in Java

Do not let controllers directly decrement seat counters and insert booking records across scattered statements.

An application layer can expose business capabilities:

```java
public interface RegistrationUseCases {
    SeatHoldResult createSeatHold(
            Caller caller,
            CreateSeatHoldCommand command,
            String idempotencyKey);

    BookingResult createBooking(
            Caller caller,
            CreateBookingCommand command,
            String idempotencyKey);

    CancellationResult cancelBooking(
            Caller caller,
            CancelBookingCommand command,
            String idempotencyKey);
}
```

`Caller`, `Command`, and `Result` here are illustrative application types, not a specific library API.

Example booking-creation input:

```java
public record CreateBookingCommand(
        String seatHoldId,
        String attendeeDisplayName,
        String attendeeEmail
) {}
```

There are no `confirmedAt`, `remainingSeats`, or `ownerId` fields for clients to assign. Caller identity passes through a separate parameter produced by the authentication layer.

Responsibility breakdown:

| Layer | Primary responsibility |
| --- | --- |
| HTTP/controller | Parse URI, headers, DTOs; validate structure; map responses |
| Application layer | Orchestrate authorization, deduplication, transactions, and business steps |
| Domain model / policies | Guard preconditions and invariants |
| Persistence | Store data, uniqueness constraints, concurrency mechanisms |
| Worker / integration | Execute long jobs, retries, track external side effects |

In Java/Spring, these boundaries can be implemented with controllers, services, repositories, and workers. Even when frameworks support transactions, verify that read–check–write sequences and constraints genuinely guard invariants under contention.

Do not return persistence entities directly simply because they already have a `status` field. Response DTOs expose exact business details while keeping internal fields hidden.

## 15. Capturing Decisions in the API Contract

For each beyond-CRUD capability, OpenAPI and accompanying documentation must answer:

| Info group | Required contents |
| --- | --- |
| Semantics | What intent the operation expresses; which resources it creates or modifies |
| Inputs | Dedicated schema, required fields, limits, and trusted data sources |
| Permissions | Who can act, and on resources in which scope |
| Success | HTTP status, body, `Location`, business status, and completed side effects |
| Contention | Versioning, preconditions, behavior when concurrent requests race |
| Retries | Idempotency keys, retention, and repeat-call outcomes |
| Async | Tracking resource, terminal states, results, and errors |
| Batch | All-or-nothing vs. partial, ordering, pagination, and continuation |
| Operations | Data retention, request limits, and recovery behavior |

Naming `operationId` after intent such as `createSeatHold` or `createBooking` helps SDK consumers understand behavior. It does not replace documenting preconditions, errors, and side effects.

Never merely document that an endpoint "returns success." State explicitly whether success means seats are held, a booking is created, or an async request was queued for processing.

### Behavior-Level Scenarios to Test

- Two callers race for the last seats: capacity is never exceeded.
- Two requests use the same hold: never create two bookings.
- Hold expired yet cleanup job has not run: still cannot be confirmed.
- Client retries after losing response: receives appropriate outcome without duplicating side effects.
- Repeated cancellation or worker retry: never releases seats multiple times.
- User knows another user's ID: cannot read or act outside permissions.
- Import job crashes mid-way and reruns: never duplicates already-succeeded rows.
- Notification fails after booking commits: booking stays intact and notification can be retried.

Tests must observe final data and business side effects, not just HTTP status codes.

## 16. Designs Worth Reconsidering

| Design | Common issue | Improvement direction |
| --- | --- | --- |
| `PATCH remainingSeats` from client | Client computes shared resource itself | Create holds or bookings via conditional business operations |
| Single `/execute` endpoint with arbitrary `action` | Hard to describe per-capability schemas, permissions, and errors | Expose each capability with a clear contract |
| Creating an `operation` for every tiny edit | Too many intermediate resources nobody needs to observe | Use simple updates when sufficient |
| `GET /confirmBooking` | GET triggers caller-requested side effects | Use appropriate method and contract |
| Returning `202` with no way to learn outcome | Users only know request was sent | Provide tracking resource and terminal statuses |
| Import file has errors yet response just says "OK" | Unknown which rows need retry | Provide per-row results and partial policy |
| Checking permissions only in the UI | Direct callers bypass checks | Enforce resource permissions on the server |
| Dispatching commands to multiple services and assuming atomicity | No plan for mid-way failure | Model workflows, retries, and compensation explicitly |

A generic endpoint occasionally makes sense in a specialized protocol or tooling system. For business APIs serving regular clients, weigh the cost of losing per-behavior schemas and controls.

## 17. Application Exercise

Design a book-lending API with these requirements:

- Readers view how many copies remain available to borrow.
- Readers place a 15-minute hold on a copy.
- Staff confirm checkout from a valid hold.
- Returning a book can trigger condition inspection.
- The library imports 10,000 return records from a legacy system.
- Requests may be retried, and multiple readers may race for the last copy.

Complete:

1. List intents, preconditions, and observable outcomes.
2. Choose resources for holds, loans, and import batches.
3. Identify one operation that does not need a lifecycle-bearing resource and explain why.
4. Write request/response pairs for holding a book and confirming checkout.
5. Distinguish "copies available" info from a "copy held" commitment.
6. Describe atomicity, deduplication, and partial-error handling.
7. Pick invariants and contention scenarios to test.

Check your design against one question: if a request is retried, arrives late, or runs concurrently with another request, does the server still protect the business meaning promised by the contract?
