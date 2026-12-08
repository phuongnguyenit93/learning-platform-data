# Distinguishing Input Validation from Business Decisions

In MVC, the Controller receives data from a request and must determine whether that data matches the input contract. Once the data is accepted structurally and syntactically, the application must still decide whether the user's requested action is permitted in the current state. These two tasks are related yet distinct: **input validation** checks whether submitted data matches the shape and constraints of the request; **business decisions** determine whether the action is valid according to the rules and context of the business domain.

For example, a room-booking request might contain a valid room ID, properly formatted start and end times, and a positive duration. Those conditions indicate the request can be understood and processed. However, the room might already be booked by someone else, the user might have reached their booking quota, or the room might be closed for maintenance. These are business decisions that must be evaluated against the application's current state.

Separating these two layers properly lets the Controller retain its role of intake and orchestration, while the Model or business services guard the rules governing application state.

## Two Different Questions

When receiving a request, separate two questions:

1. **Is the submitted data valid according to the endpoint's contract?** Are required fields provided? Do strings match the expected format? Are numbers within allowed ranges? Can fields be converted into the target data types?
2. **Given that data and the current state, should the application perform the action?** Does the user have permission to act on this resource? Does the current state allow the transition? Is enough quota left? Is the resource available?

The first question belongs to the request intake boundary and data contract. The second belongs to business logic and the actual context of the application.

Terminology note: in Vietnamese, *"xác thực đầu vào"* can mean *input validation* of data, as used in this lesson. It is distinct from **authentication**, which determines who sent the request. Once identity is known, the application still needs to verify permissions and corresponding business rules.

## What Does Input Validation Check?

Input validation checks whether request data satisfies the published contract. Common checks include:

- **Presence:** whether required fields were supplied.
- **Type and format:** whether values can convert to `long`, `LocalDate`, enum, or DTO.
- **Length and size:** whether strings, lists, bodies, or files exceed limits.
- **Value ranges:** whether quantity is positive, page is within accepted bounds, or percentage falls in the specified interval.
- **Field constraints:** whether an email matches basic formatting, a code matches a pattern, or a calendar date actually exists.
- **Cross-field relationships within the request:** end date must be after start date, or at least one of two search fields must be provided.

These conditions can usually be checked solely from the request and contract rules, without querying current business state.

Example with a booking creation request:

```java
public record CreateBookingRequest(
        @NotNull Long roomId,
        @NotNull LocalDateTime startsAt,
        @NotNull LocalDateTime endsAt,
        @NotBlank @Size(max = 200) String purpose) {
}
```

The annotations state that `roomId`, `startsAt`, and `endsAt` cannot be missing and `purpose` must contain non-blank text within a length limit. A class-level constraint can be added to check that `endsAt` is after `startsAt`, since that is a relationship between fields in the same request. When a value cannot parse into `LocalDateTime`, the framework can report a conversion error before validation runs.

Not every rule expressible via an annotation is input validation. For example, "a user may have at most three active bookings" requires knowing who the user is and how many bookings they currently have. This is a business decision even though the final outcome may still reject the request.

The boundary is not defined solely by where code is written or an annotation's name. A custom validator might query the database to check if an email already exists; fundamentally, that uniqueness condition depends on stored state. You can check early to show a friendly message, yet the service and database must still enforce uniqueness on write because two concurrent requests could both pass the pre-save check. Classify rules by their information source and meaning, not solely by the tool used to implement them.

## What Do Business Decisions Depend On?

A business decision evaluates an action within the application's context. It can depend on:

- the current state of an entity or workflow;
- related objects and persisted data;
- the actor's identity, roles, and resource-level permissions;
- quotas, policies, or organizational rules;
- the current time, deadlines, and operating hours;
- outcomes of preceding business steps;
- concurrency conditions, such as a resource just claimed by another request.

These rules typically belong to the Model, domain service, or application service depending on scope. Entities fit protecting invariants tied to their own state. Business services coordinate multiple entities, repositories, permissions, and workflows. The Controller receives the outcome and translates it into an appropriate response.

Example with room booking:

| Condition | Check category | Reason |
|---|---|---|
| `roomId` is missing | Input validation | Request lacks a required field |
| `startsAt` fails to parse | Input conversion | Timestamp value cannot be understood |
| `endsAt` is not after `startsAt` | Input validation | Two fields violate request time contract |
| Room does not exist | Business/lookup result | Requires looking up the resource by ID |
| Room is under maintenance | Business decision | Depends on the room's current state |
| Time slot is already booked | Business decision | Depends on persisted bookings and concurrency |
| User exceeded booking quota | Business decision | Depends on policy and user's data |
| User lacks permission to book this room | Authorization decision | Depends on identity and resource permissions |

## Responsibility Boundaries in MVC

The Controller can execute or trigger input checks via the framework, then translate valid data into a typed command. The Controller invokes the business service to request executing the action. The service checks contextual conditions, tells the Model to execute behavior, and coordinates saving the outcome. Finally, the Controller maps the result into a View or HTTP response.

```mermaid
sequenceDiagram
    actor User as User
    participant Controller
    participant Validator as Input Validator
    participant Service as BookingService
    participant Model as Model / Policy
    participant Repository
    User->>Controller: POST /bookings
    Controller->>Validator: Validate request
    alt Request invalid
        Validator-->>Controller: Field or format errors
        Controller-->>User: 400 / Re-render form
    else Request valid
        Validator-->>Controller: Typed data
        Controller->>Service: createBooking(command, actor)
        Service->>Repository: Read room and related bookings
        Repository-->>Service: Current state
        Service->>Model: Evaluate and execute rules
        alt Business conditions met
            Model-->>Service: Success result
            Service->>Repository: Save changes
            Repository-->>Service: Saved
            Service-->>Controller: Success
            Controller-->>User: 201 / Redirect
        else Action not permitted
            Model-->>Service: Rejection result
            Service-->>Controller: Business error
            Controller-->>User: Appropriate 403 or 409
        end
    end
```

The diagram shows logical boundaries; in a specific framework, validation might run automatically before the Controller method is invoked, and access control might be checked by a security filter or annotation. Implementation placement can vary, yet responsibilities must remain clear.

## Spring MVC Example: Validating Requests Before Calling Business Logic

The request DTO describes only the data the client is permitted to send:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.LocalDateTime;

public record CreateBookingRequest(
        @NotNull Long roomId,
        @NotNull LocalDateTime startsAt,
        @NotNull LocalDateTime endsAt,
        @NotBlank @Size(max = 200) String purpose) {
}
```

The Controller receives the request and converts it into a command:

```java
@RestController
@RequestMapping("/api/bookings")
public class BookingController {
    private final BookingService bookingService;

    public BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @PostMapping
    public ResponseEntity<BookingResponse> create(
            @Valid @RequestBody CreateBookingRequest request,
            Principal principal) {

        CreateBookingCommand command = new CreateBookingCommand(
                request.roomId(),
                request.startsAt(),
                request.endsAt(),
                request.purpose());

        BookingResponse created = bookingService.create(
                command, principal.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}
```

If the JSON is malformed or violates validation annotations, Spring can reject the request before business logic is invoked. Identity is taken from `Principal` in the authenticated context, not from a client-declared `userId` field.

The Controller does not conclude the room is available merely because the request is valid. It passes the command to the service to evaluate against current data.

## Example of Business Decisions in the Service and Model

The business service can coordinate looking up the user, room, and existing bookings:

```java
@Transactional
public BookingResponse create(
        CreateBookingCommand command,
        String authenticatedUsername) {

    User actor = userRepository.findByUsername(authenticatedUsername)
            .orElseThrow(UserNotFoundException::new);
    Room room = roomRepository.findById(command.roomId())
            .orElseThrow(RoomNotFoundException::new);

    bookingPolicy.checkCanBook(actor, room);
    room.ensureAvailableFor(command.startsAt(), command.endsAt());

    if (bookingRepository.existsOverlapping(
            room.getId(), command.startsAt(), command.endsAt())) {
        throw new BookingConflictException();
    }

    Booking booking = Booking.create(
            room, actor, command.startsAt(), command.endsAt(), command.purpose());
    bookingRepository.save(booking);
    return BookingResponse.from(booking);
}
```

`bookingPolicy` evaluates policies involving the user and room. `room.ensureAvailableFor` can guard rules tied to the room's state, such as the room being active and the interval falling within opening hours. The repository supplies persisted data for the service to evaluate conflicts.

The example above illustrates responsibility structure. In a system receiving concurrent requests to book the same room, merely querying `existsOverlapping` before saving is not enough to prevent double booking. Two requests can both read "no overlapping booking" before either commits. Proper concurrency protection is required, such as locked transactions, database exclusion/unique constraints, or an atomic booking strategy. Business decisions must be protected at state-update time, not solely in an earlier check.

## Do Not Confuse Validation with Authentication and Authorization

Three concepts must be kept distinct:

| Concept | Question | Example |
|---|---|---|
| Input validation | Does request data match the contract? | Is `roomId` provided and in valid numeric format? |
| Authentication | Who is sending the request? | Session or token identifies the current user |
| Authorization / business policy | Is that person allowed to perform this action in the current context? | Does the user have permission to book a room in another department? |

A request can have valid data yet come from an unauthenticated user. An authenticated user may still lack permission on the resource. A user with general permission may still be unable to perform the action because business state disallows it. Each layer must be checked explicitly.

Never trust client-supplied fields like `ownerId`, `role`, `isAdmin`, `approved`, or `currentStatus` to decide permissions or state. Obtain identity from the authenticated context, load trusted state from the system, and apply policies on the server side.

## Classifying and Mapping Errors

When rejecting a request, the application needs to respond according to the cause. Common conventions:

| Cause | Example | Usually appropriate response |
|---|---|---|
| Malformed request or validation failure | Missing `roomId`, unparseable date | `400 Bad Request` |
| Unauthenticated | No valid session/token | `401 Unauthorized` |
| Unauthorized | User not permitted to book this room | `403 Forbidden` |
| Resource not found | Room ID does not exist | `404 Not Found` |
| State conflict | Room just booked for the same slot | `409 Conflict` |
| Unexpected system error | Storage infrastructure failure | `500 Internal Server Error` |

Exact status codes must follow the application's API contract. Do not use one generic error code for everything, because clients need to know whether to fix input data, log in, request permission, or pick another time.

For HTML forms, the Controller can re-render the View with per-field errors when validation fails. If data is valid yet a business rule rejects it, the View can display a form-level or page-level notice. For APIs, use a stable error structure with machine-readable error codes and safe messages. Never return stack traces, SQL queries, or sensitive data to clients.

## Avoiding Duplicate Checks and Bypassed Rules

Several problems occur when validation and business logic are mixed:

- **Validating only in the UI:** other clients can bypass HTML validation and send requests directly. All important data must be validated on the server side.
- **Putting business rules in the Controller:** one endpoint may be guarded, while another endpoint or background job forgets to apply the same rule. Place domain decisions in the Model or a shared service.
- **Putting current state into the request for self-checking:** clients can send stale or spoofed state. Read trusted state from the system.
- **Using validation in place of authorization:** `@NotNull userId` only proves the field has a value; it does not prove the sender is allowed to act on behalf of that user.
- **Checking and then ignoring race conditions:** if business state changes between check and write, the stale check result is unreliable. Proper transactions and concurrency control are needed.
- **Duplicating the same rule across multiple places:** copies can drift over time. Keep one authoritative source of decision and use boundary validation for early feedback where helpful.

You can check certain rules across multiple layers for different purposes. For instance, a form can check that end date is after start date for early user feedback; the Model must still guard the matching invariant when a command arrives from another API. What must be avoided is letting layers hold conflicting definitions of the same rule.

## Testing Both Responsibilities Separately

Separating tests clarifies whether a failure lies in the request contract or domain rules.

**Input validation tests** should cover:

- required fields missing or `null`;
- wrong format, wrong type, or out-of-range values;
- empty, whitespace-only, or overly long strings;
- relationships between fields in the same request;
- invalid requests not calling the business service.

**Business decision tests** should cover:

- action succeeds when state permits;
- action is rejected when state disallows;
- user lacks permission on the resource;
- quota reached or policy unsatisfied;
- resource already claimed or modified by another request;
- outcome leaves state unchanged when business logic fails.

Example test matrix for room booking:

| Scenario | Primary test layer | Expected outcome |
|---|---|---|
| `roomId` missing | Controller/validation | Returns 400, service not called |
| `endsAt` before `startsAt` | Request validation | Returns field error or request error |
| Room does not exist | Business service | Not-found result |
| User quota exhausted | Policy/service | Rejected per policy |
| Room under maintenance | Model/policy | Booking not created |
| Two requests book same slot | Concurrency integration test | Only one transaction succeeds |

Controller tests can use `MockMvc` to send requests and verify responses. Model or policy tests can invoke methods directly with known input state. Integration tests should verify transactions, persistence constraints, and behavior under concurrent access.

## How to Decide Which Layer Owns a Rule

When it is unclear whether a condition is validation or a business decision, ask:

1. Can the condition be evaluated solely from request data and the endpoint contract? If yes, it usually fits input validation.
2. Does the condition need to read current state, related data, or user identity? If yes, it is usually a business decision or authorization check.
3. Must the condition always hold regardless of whether the request arrives via web, API, or background job? If yes, enforce it in the Model or shared business service.
4. Does the condition involve multiple entities or workflows? If yes, the business service is usually the right place to coordinate.
5. If two requests run concurrently, could the condition change after being checked? If yes, guard the decision inside a transaction or atomic update mechanism.

The Controller does its job well when it rejects malformed contracts early, turns valid data into clear commands, and delegates state evaluation to the business layer. The Model and business services guard critical decisions regardless of which channel initiates the action. That separation yields accurate error feedback, consistent state, and straightforward testing.
