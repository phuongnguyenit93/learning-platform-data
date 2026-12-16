# System Integration Testing and External Systems

## 1. Why Can a System Working Well in Isolation Still Fail When Integrated?

A meeting room booking application may pass every unit test in its Booking Service. Time-checking functions return right results, the booking creation API works fine with internal data, and the database saves records accurately. However, when a user books a room, the system must also authenticate identity, check permissions, fetch room info, synchronize with an enterprise calendar system, and send notifications. If just one contract between two systems is understood differently, the whole journey can fail.

For example, Booking Service saves the booking successfully yet Calendar Provider rejects the event due to an incorrect timezone. Or the notification system receives the same event twice and sends two confirmation emails. Individual components may function properly as tested while **interactions between them** still fail.

**System integration testing and external systems** focus on evaluating interfaces, data flows, protocols, contracts, and collaborative behaviors between the system under test and other systems. The goal is to detect discrepancies at integration boundaries: where data is exchanged, permissions are verified, states are synchronized, and failures on one side impact the other.

In the **Levels and Scope** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you define integration scope, design test cases for synchronous and asynchronous interactions, prepare dependent environments, use sandboxes or test doubles properly, handle errors, and assess residual risks.

After this lesson, you can:

1. Distinguish component integration testing, system integration testing, system testing, and end-to-end testing.
2. Identify boundaries between the system under test and external systems, including APIs, message brokers, webhooks, file exchanges, and authentication mechanisms.
3. Read integration contracts and turn requirements into observable test conditions, test cases, and oracles.
4. Check not only happy paths but also timeouts, authentication errors, rate limits, malformed data, retries, duplicates, and partial failures.
5. Select real systems, sandboxes, stubs, mocks, fakes, or service virtualization suited to objectives and limitations.
6. Prepare data, environments, access permissions, and observability so tests are reproducible.
7. Report integration results based on evidence and risks without over-generalizing from a single passing run.

**Running scenario (illustrative learning example):** an internal meeting room booking service integrates with Identity Provider, Room Directory, Calendar Provider, Notification Service, and a reporting system. Service names, APIs, status codes, and data in this lesson are illustrative examples only.

## 2. Distinguishing Integration-Related Test Levels

### 2.1. Component Integration Testing

**Component integration testing** evaluates interactions between modules or components within the same system. Examples:

- Booking API calls Booking Service.
- Booking Service writes data to the database via repository.
- Booking Service publishes an event to the message broker.
- Worker consumes the event and updates notification status.

At this level, the team typically controls the code, configurations, and environments of the components. Tests can run against a real database or broker in a test environment, or replace some dependencies with test doubles when focusing on one specific boundary.

### 2.2. System Integration Testing

**System Integration Testing (SIT)** evaluates coordination between the system under test and one or more other systems. Those systems may be built by the same organization or operated by external vendors.

Examples:

- Booking System authenticates users via Identity Provider.
- Booking System retrieves room info from Room Directory.
- Booking System creates events in Calendar Provider.
- Booking System sends notifications through an external email service.
- Booking System transfers booking data to a reporting system.

SIT focuses on **interactions across system boundaries**: contracts, formats, authentication, protocols, data, state, errors, and coordination.

### 2.3. System Testing

**System testing** evaluates the behavior of the complete system against functional and non-functional requirements. The system may be tested with some real or simulated dependencies depending on objectives and scope.

Example: a user logs in, searches rooms, makes a booking, views confirmation, and cancels via the UI. The objective is to verify flows and attributes of the product as a complete system.

### 2.4. End-to-End Testing

**End-to-end (E2E) testing** executes a journey close to how users or client systems use the product, typically crossing multiple components and integration boundaries.

Example: an employee logs in with a corporate account, selects a room, confirms the schedule, receives a notification, and sees the event on a personal calendar.

E2E can provide valuable evidence of real journeys, but is typically slower, reliant on more environments, and harder to isolate root causes. A passing E2E test does not by itself prove every contract, integration failure, or data combination is correct.

### 2.5. Comparison Table

| Activity | Primary Scope | Example |
| --- | --- | --- |
| Unit/component test | A unit of logic | Function checking overlapping time intervals |
| Component integration test | Interactions between modules in the same system | Booking Service writes DB and emits event |
| System integration test | Interactions between the system and other systems | Booking System creates event on Calendar Provider |
| System test | Complete system against requirements | Booking flow across web and API |
| End-to-end test | Journey across multiple components from user perspective | Log in, book room, sync calendar, and receive notification |
| Acceptance/validation | Fitness for user needs and usage context | Employee completes organizing a meeting |

Terms and boundaries may be defined differently across organizations. In test plans, specify **which systems, which components, which interfaces, and which objectives** instead of writing only SIT or E2E.

## 3. Identifying System Boundaries and Integration Maps

### 3.1. Start with a System Diagram

Before writing test cases, determine:

- What is the System Under Test (SUT)?
- Which systems supply data or functions to the SUT?
- Which systems consume data emitted by the SUT?
- Through which protocols does communication happen: HTTP, message queue, webhook, file, database view, or another protocol?
- Who owns each system and contract?
- Are there intermediaries such as API gateways, proxies, brokers, or integration platforms?

Conceptual diagram for the room booking example:

~~~mermaid
flowchart LR
    U["Employee"] --> WEB["Booking Web"]
    WEB --> API["Booking API / SUT"]
    API --> IDP["Identity Provider"]
    API --> DIR["Room Directory"]
    API --> DB[("Booking Database")]
    API --> CAL["Calendar Provider"]
    API --> MQ["Message Broker"]
    MQ --> NOTI["Notification Service"]
    MQ --> REP["Reporting System"]
~~~

The diagram shows illustrative boundaries only. Real architectures may differ: Identity Provider could be called via a gateway, Calendar Provider might send reverse webhooks, or Notification Service might be operated by the same organization.

### 3.2. Classifying Interaction Directions

| Direction | Meaning | Example |
| --- | --- | --- |
| **Inbound** | Data/requests enter the SUT from another system | Identity Provider sends tokens or webhooks |
| **Outbound** | SUT sends data/requests to another system | Booking Service calls Calendar API |
| **Synchronous** | Caller waits for response within the same request flow | REST API checking room availability |
| **Asynchronous** | Sender does not wait for completion within the same request | Publishing BookingConfirmed event to queue |
| **Bidirectional** | Both sides exchange data or events in both directions | Syncing calendar and receiving callbacks on changes |

Classification helps predict failure types. For synchronous flows, timeouts and response contracts are usually critical. For asynchronous flows, pay attention to delivery, retries, duplicates, ordering, eventual consistency, and dead-letter queues.

### 3.3. Building an Integration Interface Inventory

An interface inventory table should include:

| Field | Content |
| --- | --- |
| Interface ID | Unique code of the integration boundary |
| SUT / external system | Both communicating parties |
| Direction | Inbound, outbound, or bidirectional |
| Protocol | HTTP/REST, messaging, webhook, file, etc. |
| Contract/version | OpenAPI, schema, event definition, file format |
| Authentication | OAuth, mTLS, API key, service account, or approved mechanism |
| Data classification | Data type and sensitivity level |
| Owner | Owning teams at both ends and coordination contacts |
| Environment | Dev, integration, staging, sandbox |
| Criticality | Importance to the business flow |
| Observability | Request ID, trace ID, log, metric, or message ID |

An inventory prevents missing a dependent system merely because it does not appear on the UI.

## 4. Test Basis: Contracts and Expectations at Integration Boundaries

### 4.1. Sources to Collect

Integration test basis commonly includes:

- Business requirements and acceptance criteria.
- API contracts, OpenAPI/AsyncAPI, or message schemas.
- Data mapping and transformation rules.
- Sequence diagrams, architecture diagrams, and state models.
- Authentication, authorization, and credential management policies.
- Agreed SLAs/SLOs or service commitments.
- Vendor docs, sandbox guides, and API limits.
- Retry, idempotency, timeout, and error-handling rules.
- Operational docs, logging, monitoring, and recovery.

Identify versions and authority of each source. For instance, sandbox docs may lag behind the current contract; do not use an outdated sample response as an oracle if a newer contract has been approved.

### 4.2. Contracts Describe Shape and Behavior

An API contract may specify:

- HTTP method, endpoint, headers, query, and path parameters.
- Request/response schemas, data types, required fields, and enums.
- Status codes and business error codes.
- Authentication, authorization, and scopes.
- Timeouts, rate limits, pagination, retries, and idempotency.
- Versioning and compatibility policies.
- Callback/webhook conditions and signature verification.

Illustrative hypothetical contract for Calendar Provider:

~~~json
{
  "method": "POST",
  "path": "/v2/events",
  "headers": {
    "Authorization": "Bearer <access-token>",
    "Idempotency-Key": "<unique-key>"
  },
  "body": {
    "externalReference": "BOOKING-123",
    "calendarId": "ROOM-A",
    "startAt": "2027-04-12T09:00:00+07:00",
    "endAt": "2027-04-12T10:00:00+07:00",
    "title": "Team meeting"
  }
}
~~~

This is simulated data. In real tests, never put real tokens into documentation, logs, or source control.

### 4.3. Valid Schema Does Not Guarantee Business Validity

A payload can satisfy JSON schema yet violate rules:

- `startAt` is after `endAt`.
- `calendarId` does not belong to the organization.
- `externalReference` was already used for another booking.
- User lacks write permission on the calendar.
- Timezone/offset was converted wrongly.
- Event is created yet time or attendees are wrong.

Therefore check **both technical contracts and business semantics and side effects**. Receiving HTTP 200 or 201 alone does not prove data across both systems synchronized accurately.

### 4.4. Consumer/Provider Contracts

- **Consumer:** system calling or consuming the API/event.
- **Provider:** system providing the API/event.
- **Consumer contract:** interactions and data fields the consumer actually depends on.
- **Provider verification:** checking whether the provider fulfills published contracts.

Consumer-driven contract testing helps two teams detect breaking compatibility changes early. However, contract tests focus on interfaces and described interactions; they do not replace system integration testing in integrated environments, nor do they automatically test all operational scenarios.

## 5. Testing Synchronous Integration

### 5.1. Request-Response Flows

Example: Booking API checks rooms via Room Directory:

1. Client sends room booking request.
2. Booking API verifies token.
3. Booking Service calls Room Directory to check room and capacity.
4. Room Directory returns room data.
5. Booking Service checks rules and persists booking.
6. API returns outcome to client.

Checkpoints:

- Does the request use the right endpoint, method, headers, and schema?
- Does the token have the right issuer, audience, scope, and expiration?
- Are timeouts configured per target?
- Is the response parsed with the right type and version?
- Are status codes and error codes mapped accurately?
- If the external service is slow or errors out, does the SUT respond safely?
- Is partial data written prior to failure?

### 5.2. Request-Response Scenario Matrix

| Scenario | Trigger | Expectation to Verify |
| --- | --- | --- |
| Success response | External API returns valid payload | SUT handles data properly and completes flow |
| Missing request field | Omit required field | SUT/provider rejects per contract, no wrong side effects |
| Wrong data type | Send mistyped timestamp or enum | Error handled clearly, no crash or corrupted data stored |
| Expired credential | Use expired test token | Refresh or reject per contract |
| Insufficient permission | Valid token lacking scope | Reject properly, no data leak |
| Rate limit | Sandbox returns 429 | Backoff/retry per policy, no infinite retries |
| Timeout | Simulate unresponsive provider | SUT times out within limit, state unambiguous |
| Server error | Provider returns 5xx | Error mapping, bounded retries, appropriate logging |
| Response violates schema | Missing field or wrong enum | SUT handles safely and logs diagnosable error |
| Very large response | Payload near/over limit | Limit handling, avoiding resource exhaustion or silent truncation |

Each scenario needs a concrete oracle. For instance, timeouts do not necessarily return the same status code in every system; the SUT's contract must specify how errors are surfaced to clients and the resulting business state.

### 5.3. Checking Data on Both Sides

For the calendar event creation flow, compare:

- Internal Booking ID and `externalReference`.
- Room/calendar ID.
- Start/end times and timezone.
- Title, organizer, attendees if applicable.
- Sync status and provider event ID.
- Fields allowed to sync or required to be excluded.

**Round-trip** verification is helpful when data is sent and then read back from the provider. However, providers may validly normalize or transform certain fields. Expected results must follow contracts and mapping rules rather than demanding byte-for-byte payload equality.

## 6. Testing Asynchronous Integration

### 6.1. Why Events and Queues Need Different Testing

In async flows, the SUT may return a response before event-consuming systems finish processing. Example:

1. Booking Service commits booking.
2. Service publishes BookingConfirmed event.
3. Message Broker stores event.
4. Notification Worker receives event.
5. Worker sends email or notification.
6. Worker records processing status.

The API response proves only that the contract-defined step completed. It does not by itself prove the email was sent or the event was processed.

### 6.2. Characteristics to Test

| Characteristic | Testing Question |
| --- | --- |
| **Delivery semantics** | Can messages be delivered once, at least once, or under another guarantee? |
| **Duplicate delivery** | Does a consumer processing the same event multiple times create duplicate side effects? |
| **Ordering** | Can an update event arrive before a create event? |
| **Retry** | How many times and at what intervals are transient errors retried? |
| **Dead-letter queue** | Where are unprocessable messages kept and who monitors them? |
| **Idempotency** | Does repeated processing produce an outcome equivalent to once? |
| **Eventual consistency** | Within what timeframe must states across systems converge? |
| **Poison message** | Does a malformed payload stall the worker or block other messages? |
| **Backpressure** | When queue backlog grows, how does the system react? |

Do not assume every message broker or provider shares the same delivery guarantees. Ground assumptions in the platform and contract in use.

### 6.3. Duplicate Event Example

Suppose Notification Worker receives an event with ID EVT-900 twice due to broker redelivery.

Expected under illustrative design:

- Notification Service records the processed event ID.
- One booking creates at most one confirmation notification for the same event type.
- Duplicate delivery produces no extra side effects.
- Logs indicate the message was redelivered and skipped due to idempotency.

Testing only that the worker does not crash is insufficient. Check the actual notification count or delivery status at a test sink, along with event ID and booking ID.

### 6.4. Event Ordering Example

Suppose two events arrive in order:

1. BookingCancelled.
2. Delayed old BookingConfirmed.

If the consumer processes strictly by arrival order, state may regress back to Confirmed. Design may need version/sequence numbers, event timestamps, or current-state checks.

Tests need clear oracles:

- Which event version is newer?
- Are stale events ignored?
- What final state is acceptable?
- If two events share the same version or timestamp, what is the tie-breaking rule?

Do not check only that each event was received; check the **final state after the whole sequence**.

### 6.5. Testing Eventual Consistency

For async flows, state may not synchronize immediately. Specify:

- Initial state right after response.
- Condition defining event processing completion.
- Maximum wait deadline per target.
- Polling method or callback mechanism.
- Expected final state.
- How to distinguish "in progress" from "permanent failure."

Illustrative example: after booking is Confirmed, the event must appear in Calendar Provider within 60 seconds in the integration environment. This number must be agreed upon by product and system owners; it is not a default standard.

## 7. Error Handling, Retries, and Cross-System Consistency

### 7.1. Timeout Does Not Mean Transaction Definitely Failed

A critical scenario:

- SUT sends POST to create event.
- Provider receives and creates the event.
- Response is lost on the network.
- SUT receives a timeout and does not know whether the provider created the event.

If the SUT resends a new request without idempotency, the provider may create two events. This is an **ambiguous outcome**, not simply a "failed request."

Tests should verify:

- Is an idempotency key or stable external reference used?
- Do retries preserve the same key/payload per contract?
- Does the SUT query status before creating anew?
- Can events created despite lost responses be reconciled?
- Does internal state properly reflect Pending, Confirmed, or SyncFailed?

### 7.2. Integration Failure Matrix

| Failure Type | Example | Behavior to Verify |
| --- | --- | --- |
| Network | DNS fail, connection reset | Timeout, bounded retries, logging |
| Authentication | Token expired/invalid | Refresh or reject per policy |
| Authorization | Missing scope | No side effects, return proper error |
| Rate limit | HTTP 429 | Backoff, honor Retry-After if contract specifies |
| Provider unavailable | HTTP 5xx or outage | Circuit breaker/fallback if designed |
| Invalid payload | Schema mismatch | Do not store invalid data, log diagnosable error |
| Duplicate request/event | Retry or redelivery | Idempotency, no doubled side effects |
| Partial failure | Booking saved yet calendar sync fails | Consistent state, retry/compensation |
| Out-of-order | Events arrive out of sequence | Versioning and state transition rules |
| Data mapping | Wrong timezone or ID | Check mapping and round-trip |

### 7.3. Retries Must Have Bounds and Strategy

Retries help with transient errors, but infinite retries or retrying every error type can worsen outages.

Determine:

- Which errors are retried and which are not?
- Maximum retry attempts.
- Fixed interval or exponential backoff.
- Is jitter used to prevent simultaneous retry storms?
- Are Retry-After headers or provider limits respected?
- When retries exhaust, where does the message go?
- Who can replay messages and how are duplicate side effects prevented?

Do not retry a 400 validation error as if it were a transient network glitch unless the contract defines a special case.

### 7.4. Partial Failure and Compensation

A workflow may have multiple steps:

1. Create internal booking.
2. Create external event.
3. Send notification.

If step 2 fails after step 1 has committed, the system needs clear rules:

- Does booking stay Confirmed with calendar sync Pending?
- Does booking transition to an action-needed status?
- Is the internal booking canceled (compensation)?
- What message does the user see?
- From which step will retries resume?

With distributed transactions, a single ACID transaction spanning all systems is not always feasible. Some architectures use **Sagas** or compensating actions to manage multi-step state.

Tests must verify success, mid-flow failure, retries, and compensating actions. Never assume "full rollback" is always possible.

## 8. Test Doubles, Sandboxes, and Service Virtualization

### 8.1. Why Simulate External Systems?

External systems may:

- Not be available around the clock.
- Incur costs or request limits.
- Disallow arbitrary error injection.
- Contain real data forbidden in tests.
- Change outside the team's control.
- Make timeouts, duplicates, or rare responses hard to trigger.

Test doubles isolate the test target and produce repeatable data and scenarios. However, simulation cannot prove the real provider behaves identically in every scenario.

### 8.2. Distinguishing Stub, Mock, Fake, and Service Virtualization

| Type | General Meaning | Example |
| --- | --- | --- |
| **Stub** | Returns preset responses to calls | Room Directory always returns ROOM-A available |
| **Mock** | Simulated object capable of verifying call interactions/expectations | Verify Booking Service calls Calendar API with right payload |
| **Fake** | Simplified implementation with real behavior for test goals | In-memory repository instead of real DB |
| **Service virtualization** | Simulates a dependent service or system over its interface | Virtual Calendar Provider returns 201, 429, timeout, or bad payloads by scenario |
| **Sandbox** | Provider-supplied environment for testing against realistic contracts | Payment/Calendar sandbox with test data and credentials |

Names vary across frameworks. What matters is knowing **what is replaced, what behavior is simulated, and what remains unverified**.

### 8.3. Selecting Test Doubles by Objective

- Use stubs to check how Booking Service handles success and error responses.
- Use mocks to verify requests are constructed per contract.
- Use fake repositories to check internal logic quickly and independently.
- Use service virtualization to check various provider error scenarios.
- Use sandboxes to verify more realistic interactions with provider APIs.
- Use real providers in approved environments when real integration evidence is required.

Never replace all external systems with mocks and declare SIT complete. Combine test doubles, contract verification, and testing in suitable integration environments.

### 8.4. Environment Confidence Matrix

| Environment | Strengths | Limitations |
| --- | --- | --- |
| Local stub/mock | Fast, controllable responses and errors | Does not verify network, auth, or real provider |
| Service virtualization | Repeatable scenarios and timing control | Simulates only configured behavior |
| Provider sandbox | Verifies protocol and near-real contracts | Data, limits, and availability may differ from production |
| Integration environment | Verifies multiple real systems in shared config | Shared, data harder to isolate, owner-dependent |
| Production-like/pre-production | Close to deployment conditions | High cost, requires data and permission controls |
| Production canary/monitoring | Evidence from real operations in bounded scope | Does not replace pre-release tests; real impact on failure |

### 8.5. Safety Rules When Testing External Providers

- Call only approved sandboxes or test endpoints.
- Never send real transactions, emails, or notifications outside permitted scope.
- Use test credentials stored securely.
- Respect provider rate limits, terms, and test data policies.
- Never deliberately load, fuzz, or fault-inject real services without approval.
- Clean up test data per procedure; do not delete others' data.
- State clearly that sandbox results do not guarantee all production behavior.

## 9. Checking Schemas, Mapping, and Version Compatibility

### 9.1. Mapping Between Two Data Models

Example Booking System fields:

- `bookingId`
- `roomId`
- `startAt`
- `endAt`
- `organizerId`

Calendar Provider fields:

- `externalReference`
- `calendarId`
- `start.dateTime`
- `end.dateTime`
- `organizer.email`

Clear mapping is required:

| Booking System | Calendar Provider | Rule |
| --- | --- | --- |
| `bookingId` | `externalReference` | Keep stable identifier for reconciliation/idempotency |
| `roomId` | `calendarId` | Map only to permitted calendars |
| `startAt` | `start.dateTime` | Convert timezone per contract |
| `endAt` | `end.dateTime` | Preserve time interval meaning |
| `organizerId` | `organizer.email` | Pass only permitted info, handle privacy |

Tests must cover null/optional values, Unicode, max lengths, timezones, offsets, date-time formats, enums, and extra fields returned by providers.

### 9.2. Version Compatibility

When a provider upgrades API v1 to v2, changes may include:

- Field names or nested structures.
- Enums or error codes.
- Authentication rules.
- Pagination and request limits.
- Retry or idempotency behavior.
- Required vs. deprecated fields.

Testing must verify the SUT uses the right version, handles old/new payloads per policy, and does not silently drop important fields. Consumer-driven contract and schema compatibility checks catch some breaking changes early.

### 9.3. Checking Timezones and Dates

Date/time is a frequent integration bug source because systems may:

- Use UTC or local time.
- Require explicit offsets.
- Store timestamps yet display in user timezones.
- Apply daylight saving time in some regions.
- Normalize millisecond/second precision.

Cases to consider:

- Times with `+07:00` offset and equivalent UTC instant.
- Midnight or day boundaries.
- Daylight saving transitions if DST regions are supported.
- Timestamps missing offsets when contract requires them.
- End time before start time.
- Provider rounding or normalizing precision.

Expected results must rely on contracts and confirmed timezone policies.

## 10. Security and Privacy at Integration Boundaries

### 10.1. Points to Check

- **Authentication:** how does the SUT authenticate to the provider and vice versa?
- **Authorization:** do tokens/service accounts hold only minimal required scopes?
- **Credential handling:** are secrets ever logged in logs, URLs, or error messages?
- **Transport security:** does communication use TLS and certificate verification per policy?
- **Data minimization:** is only necessary data sent to the provider?
- **Webhook verification:** do callbacks verify signatures, sender identity, and replay protection?
- **Tenant isolation:** can Org A's data be accessed by Org B?
- **Auditability:** can we trace who/which flow created or changed data?

### 10.2. Permission and Data Check Example

Suppose Calendar Provider lets Booking Service write to calendar `ROOM-A` only when the token has scope `calendar.write` and belongs to the right tenant.

Tests should check:

1. Valid token, right tenant, sufficient scope → succeeds per contract.
2. Token missing scope → rejected, no new event created.
3. Expired token → refreshed or rejected per policy.
4. Tenant A token used on Tenant B calendar → access denied.
5. Webhook without valid signature → booking not updated.
6. Error logs contain no access tokens or sensitive data.

Checking only status codes is insufficient. Verify **no unauthorized side effects occur** and sensitive data is not exposed in responses or logs.

## 11. Preparing Environment, Data, and Observability

### 11.1. What Does an Integration Environment Need?

Before running SIT, check:

- SUT and external provider/sandbox versions.
- Endpoints, DNS, network routes, TLS/certificates.
- Credentials, scopes, and token lifetimes.
- API versions, schemas, and feature flags.
- Queues/topics, subscriptions, and webhook callbacks.
- Database schemas, seed data, and initial states.
- Synchronized clocks/timezones.
- Rate limits, quotas, and test limits.
- Logs, traces, metrics, and access rights.
- Test data cleanup and rollback.

An environment where "the URL opens" is not necessarily ready for integration testing. Run health checks and verify specific interfaces.

### 11.2. Test Data Should Be Representative and Isolated

Commonly needed data categories:

- Accounts with different roles and scopes.
- Rooms/calendars across different tenants.
- New, confirmed, canceled, and conflicting bookings.
- Existing external references.
- Payloads with optional fields, nulls, Unicode, and boundaries.
- Duplicate, out-of-order, or stale-version events.
- Data large enough for pagination and rate limits if in scope.

Each test should know which data it created, which are shared, and how cleanup works. Avoid relying on a record that another test may mutate.

### 11.3. Correlation IDs and Distributed Tracing

In multi-service systems, one fault can span many logs. Steps must be linkable:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant B as Booking API
    participant D as Room Directory
    participant DB as Booking DB
    participant Q as Message Broker
    participant N as Notification Worker
    C->>B: POST booking + correlation ID
    B->>D: Check room
    D-->>B: Room available
    B->>DB: Commit booking
    DB-->>B: Booking ID
    B->>Q: Publish BookingConfirmed
    B-->>C: 201 + booking ID
    Q->>N: Deliver event
    N->>N: Send notification
~~~

Useful observation points:

- Correlation/request ID across requests.
- Trace/span ID per service call.
- Message ID and event ID.
- Timestamps with timezone or UTC standard.
- Status, retry count, queue lag.
- Booking ID/`externalReference` for reconciliation.
- Logs scrubbed of sensitive info.

Not every system has full distributed tracing. If missing, define alternative evidence and state diagnostic limits.

## 12. Designing a Risk-Based Integration Test Suite

### 12.1. Scenario Partitioning

An SIT suite should consider:

1. **Happy path:** all dependencies respond validly.
2. **Validation:** missing fields, wrong types, boundary values.
3. **Authentication/authorization:** wrong credentials, expired, missing scope.
4. **Availability:** external service unavailable, timeout, connection reset.
5. **Rate limit/capacity:** 429, quotas, large payloads.
6. **Retry/idempotency:** retry after timeout, duplicate requests/events.
7. **Ordering/consistency:** out-of-order events, delayed status updates.
8. **Partial failure:** one step succeeds, next step fails.
9. **Version/schema:** provider changes schema, optional/deprecated fields.
10. **Security/privacy:** tenant isolation, webhook signatures, secret leakage.
11. **Observability/recovery:** logs, alerts, replay, reconciliation.
12. **Compatibility:** multiple supported client/provider versions.

Not every integration needs every scenario. Prioritize by failure consequence, exposure, defect history, and boundary complexity.

### 12.2. Test Condition Matrix Example

| ID | Risk/Condition | Test Data or Trigger | Expected to Verify |
| --- | --- | --- | --- |
| SIT-01 | Provider responds successfully | Valid token, standard payload | Booking and external event linked accurately |
| SIT-02 | Token expired | Expired test token | Refresh or clear error per contract, no unintended side effects |
| SIT-03 | Provider times out after processing | Virtualization delays response after creating event | Retry creates no duplicate; state reconcilable |
| SIT-04 | Provider rate limits | Return 429 and Retry-After | Bounded backoff, no infinite retries |
| SIT-05 | Event delivered twice | Publish same event ID twice | Single side effect per idempotency rules |
| SIT-06 | Events arrive out of order | Cancelled arrives before stale Confirmed | Final state follows version/ordering rule |
| SIT-07 | Incompatible schema | Drop required field or new enum | SUT handles safely with logs and error state |
| SIT-08 | Cross-tenant | Tenant A token uses Tenant B resource | Rejected, no cross-tenant data read/write |
| SIT-09 | Calendar sync fails after booking commit | Provider returns 5xx | Pending/SyncFailed status or compensation per design |
| SIT-10 | Forged webhook | Bad signature or stale timestamp | Booking unchanged, security event recorded |

### 12.3. Sample Test Case: Calendar Provider Integration

**TC-SIT-CALENDAR-CREATE-01 — Create calendar event after booking confirmation**

- **Test basis:** BR-BOOK-01, API contract CAL-v2, mapping doc MAP-01.
- **Objective:** verify booking data maps accurately to Calendar Provider.
- **Preconditions:** SUT and sandbox ready; test token has scope; calendar `ROOM-A` belongs to test tenant; `externalReference` unused.
- **Test data:** `bookingId` BK-1001; `roomId` ROOM-A; start 09:00 +07:00; end 10:00 +07:00; title containing Vietnamese characters.
- **Steps:** (1) create valid booking; (2) wait/observe integration call; (3) read event from sandbox by `externalReference`; (4) compare mapped fields; (5) check internal sync status.
- **Expected:** one event created; `externalReference` matches `bookingId`; `calendarId` accurate; times represent the same instant; sync status succeeded.
- **Actual:** recorded after execution.
- **Evidence:** credential-redacted request/response, correlation ID, provider event ID, booking record, timestamp.
- **Cleanup:** delete test event and booking per permissions, or flag test data for cleanup.
- **Limitations:** sandbox results do not fully prove production behavior.

### 12.4. Sample Test Case: Timeout Without Duplicate Events

**TC-SIT-CALENDAR-RETRY-02 — Retry after timeout with ambiguous provider outcome**

- **Preconditions:** service virtualization simulates provider processing POST yet dropping the response; fixed idempotency key.
- **Steps:** send event creation request; let client hit timeout; trigger policy retry; query provider by `externalReference`.
- **Expected:** only one event exists; SUT resolves status or has reconciliation process; does not falsely report success when unconfirmed.
- **Evidence:** idempotency key, request IDs, provider event IDs, retry logs, internal state.
- **Note:** this is a critical scenario because timeout does not prove the provider never processed the request.

## 13. Evaluating Results and Handling Integration Defects

### 13.1. Distinguishing SUT, Provider, Environment, and Test Issues

When an integration test fails, the cause may lie in:

- SUT sending wrong requests or mishandling responses.
- Provider violating its published contract.
- Two sides using incompatible versions/schemas.
- Wrong credential, scope, or tenant configuration.
- Network, DNS, TLS, or proxy issues.
- Wrong test data or oracle.
- Sandbox limitations or undocumented sandbox behavior.

Do not conclude the provider is "broken" just because a response differs from expectations before verifying the contract. Nor blame the environment without evidence.

### 13.2. Integration Defect Report Template

| Field | Illustrative Example |
| --- | --- |
| **Issue ID** | BUG-SIT-CALENDAR-001 |
| **Title** | Retry after timeout creates two calendar events with same externalReference |
| **Interface** | Booking Service → Calendar Provider CAL-v2 |
| **Build/environment** | booking-rc-X, integration-test, virtualization profile V3 |
| **Test ID** | TC-SIT-CALENDAR-RETRY-02 |
| **Precondition** | Provider processes POST yet response is lost |
| **Expected** | Single event; retry with same key creates no duplicate |
| **Simulated actual** | Two distinct event IDs sharing the same externalReference |
| **Frequency** | 2/5 runs on recorded simulation config |
| **Evidence** | Request IDs, sanitized idempotency keys, provider event IDs, logs, timestamps |
| **Impact** | User calendars may contain duplicate entries |
| **Suspected cause** | SUT generates a new idempotency key on retry; needs verification |
| **Status** | New / Triage |

The table illustrates a simulated scenario, not real execution results. Clearly separate **observed actual** from **suspected cause** to avoid misdirecting investigation.

### 13.3. Retest and Regression After Fixes

After fixing an integration defect:

- Retest the original timeout/duplicate scenario.
- Rerun normal success flows.
- Check related retries, rate limits, and provider errors.
- Verify mapping and data across both systems.
- Verify no duplicates or unintended side effects occur.
- Verify logs/traces remain sufficient for diagnosis.
- Run contract tests against supported provider versions.

A passing retest confirms only the tested case under recorded conditions. Do not automatically assume all integrations are safe.

## 14. Planning and Exit Criteria for Integration Testing

### 14.1. Pre-Start Checklist

- [ ] SUT and external systems are identified.
- [ ] Interface inventory and owners on both sides exist.
- [ ] Authoritative contracts/schemas/versions exist.
- [ ] Authentication, authorization, and data classification are defined.
- [ ] Environments, endpoints, test credentials, and network access exist.
- [ ] Seed data and cleanup mechanisms exist.
- [ ] Test doubles/sandboxes match the objectives.
- [ ] Correlation IDs, logs/traces, or alternative evidence exist.
- [ ] Success, error, timeout, retry, and partial failure scenarios are prioritized by risk.
- [ ] Issue reporting rules and provider owner contacts exist.
- [ ] Scope limits and exit criteria are agreed upon.

### 14.2. Exit Criteria Beyond Pass Counts

Consider:

- Critical interfaces checked on target versions/builds.
- Core data flows and mappings pass.
- Key authentication, permission, and tenant isolation checks evaluated.
- Evidence gathered for critical timeouts, retries, duplicates, and partial failures.
- Severe defects resolved or have authorized risk acceptance decisions.
- Blocked/Not Run tests and sandbox limits clearly documented.
- Evidence traceable to tests, builds, contracts, and environments.
- Monitoring/reconciliation plans exist for residual operational risks.

### 14.3. Integration Test Summary

A summary report should state:

- Systems and interfaces tested.
- Providers, versions, sandboxes/environments, and builds.
- Pass/Fail/Blocked/Not Run counts.
- Verified contracts and mappings.
- Key defects, frequency, and impact.
- Untested scenarios.
- Sandbox/test double limitations.
- Residual risks, owners, and actions.

Example bounded conclusion:

> On booking-rc-X in integration-test, booking creation and successful Calendar sync flows passed against sandbox CAL-v2. Timeout/retry testing detected a duplicate event risk; issue BUG-SIT-CALENDAR-001 is under investigation. Real provider webhook callbacks and load at quota limits have not been tested. Current evidence supports basic flows in sandbox, insufficient to conclude all integration error and operational scenarios are controlled.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Checking only HTTP 200/201 API responses | Misses wrong mappings and side effects | Read back data at provider and SUT state |
| Mocking all of SIT and claiming real integration works | Fails to check network, auth, and real providers | Combine test doubles, contracts, sandboxes, and integration environments |
| Testing only happy paths | Misses timeouts, retries, duplicates, and partial failures | Design error scenarios by risk |
| Assuming timeout means provider never processed | Retries can create duplicate transactions | Use idempotency and reconciliation |
| Not testing duplicate/out-of-order events | State and side effects may corrupt | Test redelivery, out-of-order, and versioning |
| Treating sandbox as production | Overestimates reliability | Record limits and add approved verification |
| Not recording versions/schemas | Hard to reproduce and catch breaking changes | Tie tests to contract versions |
| Reading only SUT logs | Misses provider/queue states | Use correlation IDs and evidence from both sides |
| Skipping tenant isolation checks | Risk of leaking or miswriting cross-tenant data | Test roles, tenants, and side effects |
| Skipping test data cleanup | Subsequent tests affected by stale data | Assign owners, reset rules, and isolate data |

## 16. Practice Exercise: Testing Calendar Provider Integration

### 16.1. Problem Statement

Booking System has hypothetical rules:

- When booking transitions to Confirmed, the system creates an event on Calendar Provider.
- The event must have `externalReference` equal to `bookingId`.
- If the provider times out, the system must retry without creating duplicate events.
- When a booking is canceled, the corresponding event must be updated or deleted per contract.
- If sync fails, UI must not display "Calendar synced" without evidence.

You are given a sandbox and service virtualization capable of simulating 201, 429, 500, timeouts, duplicate callbacks, and malformed payloads.

**Tasks:**

1. Draw SUT and provider boundaries; list crossing requests, responses, and events.
2. Write a minimal interface inventory including protocol, version, auth, owner, and environment.
3. Design at least six test conditions: happy path, expired token, 429, timeout after provider processed, duplicate callback, and booking cancellation.
4. Select test double/sandbox per scenario and explain why.
5. Write one complete test case for timeout/retry.
6. Specify evidence to collect on both Booking System and Calendar Provider sides.
7. Identify two risks a sandbox cannot eliminate.
8. Write a short test summary stating what passed and limitations.

### 16.2. Reference Solution Guide

| Scenario | Environment/Trigger | Expected |
| --- | --- | --- |
| Happy path | Provider sandbox returns valid response | One event linked properly to booking |
| Expired token | Expired test credential | Refreshes or rejects per contract; no unauthorized side effects |
| Rate limit | Virtualization returns 429 | Bounded backoff/retry |
| Timeout after processing | Virtualization creates event then drops response | Retry creates no duplicate |
| Duplicate callback | Send webhook with same event ID twice | Internal state updates idempotently once |
| Booking cancelled | Cancel synced booking | Event updated/deleted per contract; states consistent on both sides |

### 16.3. Self-Evaluation Criteria

A solid solution ensures:

- Clear boundaries and owners for each interface.
- Test basis/version documented.
- Tests cover both request-response and async events if architecture uses both.
- Expected results verify both responses and side effects.
- Timeouts are not assumed to be definite failures.
- Duplicates, ordering, and idempotency are considered.
- Evidence is traceable and contains no real credentials.
- Conclusions state which sandbox and environment were used.

## 17. Summary: Testing Boundaries to Evaluate System Coordination

System integration testing and external systems evaluate how the SUT exchanges data, authenticates, coordinates state, and handles errors across boundaries. Individual components may pass their own tests yet the system still fails if contracts, mappings, timing, permissions, or error handling between parties are incompatible.

When planning, always determine:

1. **Which boundary is under test?** Parties, protocol, version, and owners.
2. **Which contract defines expected results?** Schema, statuses, events, permissions, retries, and mappings.
3. **Which flows need testing?** Synchronous, asynchronous, errors, timeouts, duplicates, ordering, and partial failures.
4. **Which environment produces valid evidence?** Mocks, virtualization, sandboxes, or approved real integrated systems.
5. **Where to observe?** Requests/responses, events, states in both systems, logs, traces, and final data.
6. **What limits remain?** What the sandbox or current test suite has not proven.

An integration result is valuable when others can trace from **test basis → interface → conditions → results → evidence → residual risks**. That enables the team to evaluate not just individual components, but how systems collaborate properly in real usage contexts.
