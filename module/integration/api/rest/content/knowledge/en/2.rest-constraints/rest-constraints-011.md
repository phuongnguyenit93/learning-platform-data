# Richardson Maturity Model and Its Limits in Evaluating REST

## Lesson Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson introduces the **Richardson Maturity Model**, commonly abbreviated **RMM**, as a tool for describing how an API uses resources, HTTP semantics, and hypermedia.

After this lesson, you should be able to:

- Explain the four levels from 0 to 3 through concrete communication behaviors.
- Distinguish splitting URIs by resource, using HTTP semantics properly, and providing hypermedia to guide application navigation.
- Recognize why many real-world APIs called "REST" exhibit only Level 2 characteristics.
- Avoid using Richardson levels as a full REST compliance certificate or the sole measure of API quality.
- Apply the model when reading, designing, and testing APIs with Java/Spring or equivalent technologies.

The running example is a **meeting room booking** system. The same business needs are expressed in different ways to highlight what the model classifies and what it misses.

## 1. What Does the Richardson Model Describe?

RMM is commonly presented in four levels:

| Level | Defining Trait | Observation Question |
|---|---|---|
| 0 | Uses HTTP mainly as a transport tunnel for calls or messages | Is there a single entry point accepting multiple commands encoded in the body? |
| 1 | Identifies resources with distinct URIs | Do domain concepts have clear resource identifiers? |
| 2 | Uses HTTP method and status code semantics | Are intent and outcomes expressed accurately at the HTTP layer? |
| 3 | Uses hypermedia controls | Can clients follow links and controls provided in representations to take next steps? |

This framing is helpful when a team loosely claims "the API is already RESTful." It shifts discussion toward observable details in requests, responses, and how clients consume them.

However:

- These are not four versions of a REST specification.
- Assigning Level 3 does not automatically certify REST compliance.
- The levels are not a mandatory roadmap every product must march through.
- A higher level in the model does not automatically prove an API suits every problem better.

REST is an architectural style comprising multiple constraints. RMM focuses on certain aspects of interface structure and HTTP usage; it does not evaluate all architectural constraints.

## 2. Example Context: Meeting Room Booking

Clients need to perform three tasks:

1. Find available time slots for a room.
2. Reserve a time slot.
3. Cancel a reservation if current state and permissions allow.

Domain concepts include:

- Meeting room: `room`.
- Time slot: `slot`.
- Reservation: `reservation`.
- Cancellation request or record: `cancellation`.

Assume room ID is 17, slot ID is 731, and the created reservation ID is 204.

URIs, media types, and extension relations in this lesson are illustrative API conventions. They must be defined in a real contract; merely adopting these names does not grant a system any specific level.

## 3. Level 0: HTTP as a Call Transport Tunnel

At Level 0, a common pattern sends multiple operations to a single endpoint, usually with `POST`. Operation names and parameters sit inside the body.

Finding slots:

~~~http
POST /booking-api HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "operation": "findAvailableSlots",
  "roomId": 17,
  "date": "2026-12-01"
}
~~~

Reserving a slot:

~~~http
POST /booking-api HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "operation": "reserveSlot",
  "slotId": 731
}
~~~

A result might be returned as:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": true,
  "result": {
    "reservationId": 204
  }
}
~~~

In this design, most communication semantics reside inside a custom message envelope. Clients must know which `operation` names exist and how to decode `success`, `result`, or errors in the body.

### 3.1. What the Model Points Out

- HTTP is being used as a tunnel for a custom invocation protocol.
- Domain concepts do not necessarily have distinct resource URIs.
- Read, creation, and error semantics are not leveraged at the HTTP layer.

JSON versus XML does not decide the level. Switching bodies from XML to JSON can preserve this exact same structure.

### 3.2. Do Not Use Level 0 to Conclude "Worthless"

An RPC interface can have a crisp contract, solid security, and fit an integration need well. RMM describes how that interface relates to selected REST traits, not a verdict on software value.

Likewise, seeing a single `POST` request is not enough to label something Level 0. Inspect the full interaction: target endpoints, semantics, and representations.

## 4. Level 1: Resources Have Separate URIs

At Level 1, an API begins separating resources and identifying them via URIs.

For example:

~~~text
/rooms/17
/rooms/17/slots
/slots/731
/reservations/204
~~~

Yet the API may still route every operation through `POST` and keep command names inside the body.

Finding slots:

~~~http
POST /rooms/17/slots HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "operation": "findAvailable",
  "date": "2026-12-01"
}
~~~

Reserving a slot:

~~~http
POST /slots/731 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "operation": "reserve"
}
~~~

These requests illustrate Level 1 classification traits, not a recommendation to use `POST` for all operations in new designs.

### 4.1. Value of Identifying Resources

Clients can address a specific room, slot, or reservation directly instead of calling function names on one shared endpoint.

The server can also route, log, and apply resource-scoped policies more clearly.

Still, when all operations remain buried in the body, HTTP tools and intermediaries cannot fully leverage read or write intent.

### 4.2. Splitting Into Many URLs Is Not Enough for REST

Breaking one endpoint into dozens of function-named URLs does not automatically create a coherent resource model.

For example:

~~~text
/findRoom
/getRoomDetail
/createReservation
/cancelReservation
~~~

Those URLs may be convenient, yet counting URLs or renaming them to nouns is insufficient for architectural evaluation.

Examine which concepts resources represent, how they are identified, and what contract governs client interaction.

## 5. Level 2: Leveraging HTTP Semantics

At Level 2, the API keeps using resources while appropriately leveraging HTTP methods, status codes, and related features.

### 5.1. Reading Slots with GET

~~~http
GET /rooms/17/slots?date=2026-12-01 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "slots": [
    {
      "id": 731,
      "startsAt": "2026-12-01T09:00:00+07:00",
      "endsAt": "2026-12-01T10:00:00+07:00",
      "available": true
    }
  ]
}
~~~

The request expresses read intent. The server must not create a reservation just because a client read the list.

Side activities like logging do not strip `GET` of safety; what must be avoided is attaching business-state mutations to read intent.

### 5.2. Creating a Reservation with POST

~~~http
POST /reservations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "slotId": 731
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /reservations/204
Content-Type: application/json

{
  "id": 204,
  "slotId": 731,
  "status": "CONFIRMED"
}
~~~

Here:

- `POST` asks the collection resource to process the payload to create a reservation.
- `201` reports resource creation.
- `Location` points to the newly created reservation's URI.
- The body represents the outcome per data contract.

A client wanting to re-read it can call `GET /reservations/204`.

### 5.3. Errors Carry Semantics at the HTTP Layer

If the slot was already taken by someone else, the API can specify:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "SLOT_ALREADY_RESERVED",
  "message": "The time slot is already reserved. Please choose another slot."
}
~~~

`409` expresses conflict with current state in the illustrative contract. The `code` field lets clients distinguish concrete business errors.

Returning this code does not by itself stop two people from booking simultaneously. The server must still protect creation via transactions, constraints, or proper concurrency control.

### 5.4. Level 2 Does Not Require Using Every Method

A resource does not need all of `GET`, `POST`, `PUT`, `PATCH`, and `DELETE`. Expose only operations meaningful to the contract.

If the domain needs to record a cancellation and apply cancellation rules, one can design:

~~~http
POST /reservations/204/cancellations HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "reason": "No longer need the room."
}
~~~

This is a choice to model cancellation as a resource, not mandatory behavior for every API.

Never force every business transition into CRUD solely to make an interface look like a neat method matrix.

## 6. Level 3: Hypermedia Guides Next Steps

At Level 2, clients usually know URI templates ahead of time and decide how to call next steps from docs or hardcoded logic.

At Level 3, representations also supply **hypermedia controls** so clients discover and invoke interactions valid in the current state.

This aspect is commonly called **HATEOAS**: Hypermedia as the Engine of Application State.

"Application state" here refers to the client's interaction progress through received representations and controls. It does not mean the server keeps an implicit conversational session, nor is it identical to business rows in a database.

### 6.1. Links and Action Controls

Suppose a reservation response uses an API extension media type:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.reservation+json

{
  "id": 204,
  "status": "CONFIRMED",
  "slotId": 731,
  "links": [
    {
      "rel": "self",
      "href": "/reservations/204"
    },
    {
      "rel": "https://api.example.com/rels/room",
      "href": "/rooms/17"
    }
  ],
  "actions": [
    {
      "rel": "https://api.example.com/rels/cancel-reservation",
      "href": "/reservations/204/cancellations",
      "method": "POST",
      "contentType": "application/json",
      "fields": [
        {
          "name": "reason",
          "type": "string",
          "required": false
        }
      ]
    }
  ]
}
~~~

The format above is illustrative, not a standard hypermedia specification. Media type contracts must define how `links`, `actions`, `rel`, `fields`, and related components are interpreted.

URIs used as extension relations identify relationship semantics in this example; do not confuse them with operation target URIs. The operation URI sits in `href`.

A client understanding the cancellation relation can:

1. Read the current representation.
2. Find the action carrying the supported cancel relation.
3. Extract URI, method, media type, and input details per contract.
4. Present an appropriate option to the user.
5. Send the request to the provided URI.
6. Proceed based on the returned representation or outcome.

The client does not need to construct `"/reservations/" + id + "/cancellations"` itself when the contract provides the interaction target.

### 6.2. Controls Can Vary by State and Permissions

After cancellation, the representation can become:

~~~json
{
  "id": 204,
  "status": "CANCELLED",
  "slotId": 731,
  "links": [
    {
      "rel": "self",
      "href": "/reservations/204"
    }
  ],
  "actions": []
}
~~~

The client no longer receives a cancel action because that action is no longer appropriate in the represented state.

Similarly, the same reservation can offer different controls to the owner versus a read-only viewer when the contract allows permission-aware representations.

This helps UIs adapt to current capabilities, yet does not replace authorization enforcement at the endpoint. Callers can still craft requests directly, or a previously received action may become stale before use.

The server must re-verify state, permissions, and concurrency preconditions when executing the operation.

### 6.3. Adding a `links` Array Is Not Enough

The following cases do not prove full hypermedia interaction:

- Adding only `self` while clients still hardcode every business URI.
- Adding links lacking clear relations or parsing rules.
- Returning a cancel URL without contract rules for method and inputs.
- Listing every action regardless of current state while clients infer all rules themselves.
- Returning controls that no client uses in the evaluated flow.

`self` links, pagination links, or `Location` are all helpful. A few isolated links alone do not demonstrate application state transitions driven by hypermedia.

Evaluation notes should state specifically which capabilities exist: "has pagination links," "has state-dependent cancel controls," or "clients follow relations to advance the flow," instead of slapping a Level 3 label on an API just because JSON has a `links` field.

## 7. What Kind of Coupling Does Hypermedia Reduce?

Suppose the server changes the cancel target URI from:

~~~text
/reservations/204/cancellations
~~~

to:

~~~text
/reservation-workflows/204/cancellation-requests
~~~

If clients follow the `href` of the cancel relation while relation semantics and input contracts stay compatible, clients may not need any path-construction changes.

However, clients still must understand:

- The initial URI or how to discover the API entry point.
- Media types and representation structures.
- Meanings of relations they consume.
- Domain-meaningful data fields.
- Authentication, error handling, and content negotiation.
- How to handle new unknown relations or fields.

Hypermedia does not make clients magically understand unprogrammed business concepts. A new action does not automatically teach an app how to design a UX for an entirely new workflow.

Evolvability also has limits. If the "cancel reservation" relation gets redefined to mean "transfer ownership," keeping the relation name cannot protect clients. Breaking semantics, preconditions, or inputs can still break the contract.

## 8. Why Level 3 Is Not Full REST Certification

REST encompasses constraints broader than the signals RMM typically uses to classify levels.

| Aspect | How Far RMM Observes | What Still Needs Evaluation |
|---|---|---|
| Resource identification | Clear from Level 1 onward | Are resource boundaries and identifier stability sound? |
| HTTP semantics | Core of Level 2 | Do runtime behaviors truly obey safe, idempotent, status, and HTTP preconditions? |
| Hypermedia | Core of Level 3 | In which flows do clients actually consume controls per contract? |
| Self-descriptive messages | Touches method, media type, and controls | Are metadata and contracts clear enough to process messages? |
| Client–server | Not verified by a single level | Are responsibilities and independent evolution clear? |
| Stateless | No dedicated level checks this | Is every request self-contained, or reliant on hidden server session state? |
| Cache | May appear when leveraging HTTP | Do responses declare proper freshness, validators, and storage scope? |
| Layered system | Not proven by level numbers | Do clients depend on backend topology or lose semantics through intermediaries? |
| Code on demand | Not measured by the levels | Optional REST constraint; unnecessary to qualify as REST |

For example, an API may have crisp hypermedia actions yet still:

- Require the server to remember an implicit choice in session from an earlier request.
- Have a proxy drop `If-Match` update preconditions.
- Leak personal responses via a shared cache to the wrong user.
- Force clients to know internal addresses of individual services to finish a flow.

These issues require direct evaluation; a Level 3 badge does not resolve them.

Conversely, an API that cannot cache sensitive data does not automatically violate REST. What matters is having the right cache policy—including forbidding storage—rather than demanding cache hits on every response.

## 9. Other Limitations of the Model

### 9.1. Not an Overall Quality Scorecard

RMM does not directly score:

- Latency and throughput.
- Reliability when a downstream dependency fails.
- Protection against duplicate operations from retries.
- Transaction correctness and concurrency control.
- Authentication, authorization, and data protection.
- Documentation quality, operability, and client ergonomics.

A carefully designed Level 2 API can serve product needs better than an API with hypermedia controls whose contract is confusing, errors are inconsistent, and authorization is broken.

That is not an argument to ignore hypermedia; it shows why evaluation needs multiple dimensions.

### 9.2. Do Not Assign One System-Wide Level from One Endpoint

An API can contain:

- A resource-based catalog using proper HTTP.
- A bulk-import endpoint using a custom protocol.
- A booking flow with hypermedia.
- A legacy section still using a single command endpoint.

Calling the entire system Level 3 because one response contains controls obscures real differences.

State the scope explicitly:

> Reading and cancelling reservations use state-aware controls; slot lookup uses resources and HTTP, though clients still construct queries from prior knowledge.

This description is far more useful than an unsubstantiated level number.

### 9.3. Not a Rule About URI Surface Syntax

Noun URIs alone do not guarantee well-modeled resources. A URI containing an action-like word does not automatically disqualify the whole system from REST either.

Inspect what the URI identifies, what semantics the method carries, how request/response express the contract, and how clients use that information.

Similarly, never award Level 2 merely because source code contains `@GetMapping`, `@PostMapping`, and `@DeleteMapping`. A `GET` mutating business state still breaks semantics despite the annotation name.

### 9.4. Does Not Replace Cost Decisions

Hypermedia carries costs:

- Designing and maintaining relations, media types, or control conventions.
- Constructing representations tailored to state and permissions.
- Increasing response metadata size.
- Building clients that genuinely consume controls.
- Testing flow compatibility.
- Managing caching when controls vary by caller or state.

Weigh these costs against reduced coupling to URI layouts and runtime-discovered interactions.

There is no need to tack on a `links` field just to bump a label if the team has not decided how clients will use it. Nor should hypermedia be dismissed as worthless solely because existing clients still hardcode paths.

### 9.5. Does Not Replace OpenAPI or Contract Documentation

OpenAPI documents paths, methods, schemas, errors, and interaction details. It primarily describes the static contract; the mere existence of documentation does not prove clients are guided by runtime controls in real representations.

Conversely, hypermedia does not render documentation obsolete. Clients still must understand media types, relations, and data semantics.

Distinguish documentation describing an API's capabilities from runtime controls reflecting interactions currently offered in a specific representation.

## 10. Connection to Java/Spring

Representations can be built with plain DTOs or hypermedia helper libraries. Tooling helps format links, yet cannot decide resource semantics, permissions, or business state on its own.

The example below illustrates a factory constructing a DTO from state and permissions. The snippet assumes Java with `record` support; paths assume the public API sits at the URI root.

~~~java
import java.util.List;

public final class ReservationRepresentationFactory {

    private ReservationRepresentationFactory() {
    }

    public static ReservationView create(
        long id,
        String status,
        boolean allowedToCancel
    ) {
        String selfUri = "/reservations/" + id;

        List<LinkView> links =
            List.of(new LinkView("self", selfUri));

        List<ActionView> actions = List.of();

        if ("CONFIRMED".equals(status) && allowedToCancel) {
            actions = List.of(
                new ActionView(
                    "https://api.example.com/rels/cancel-reservation",
                    selfUri + "/cancellations",
                    "POST",
                    "application/json",
                    List.of(new FieldView("reason", "string", false))
                )
            );
        }

        return new ReservationView(id, status, links, actions);
    }

    public record ReservationView(
        long id,
        String status,
        List<LinkView> links,
        List<ActionView> actions
    ) {
    }

    public record LinkView(String rel, String href) {
    }

    public record ActionView(
        String rel,
        String href,
        String method,
        String contentType,
        List<FieldView> fields
    ) {
    }

    public record FieldView(
        String name,
        String type,
        boolean required
    ) {
    }
}
~~~

The DTO is trimmed to focus on controls without repeating all room and slot data.

In a Spring MVC application:

- The business layer determines state and permissions from trusted data.
- The factory builds the representation; `allowedToCancel` must never be taken directly from an arbitrary caller-supplied parameter.
- The controller returns the payload with HTTP status and `Content-Type` matching the contract.
- The cancellation execution endpoint still re-verifies permissions, state, and concurrency conflicts.
- URI generation must match the public host/prefix when behind proxies or gateways.

`@RestController`, a class named `Resource`, or a link-building library does not certify Level 3. Inspect actual representations and client behavior.

If responses carry permission-dependent controls, cache policy must also ensure one user's controls or data are never reused for another.

## 11. Using RMM to Evaluate a Specific Flow

A concise review can follow this sequence.

### Step 1: Define the Scope

Pick a concrete journey, such as find slots → reserve → view → cancel. Name the client type and user role under inspection.

Do not start by hunting for one single score for the entire system.

### Step 2: Record Request/Response Evidence

For each step, record:

- Target URI.
- Method.
- Status code.
- Meaningful headers.
- Schema and media type.
- Provided links, relations, or actions.
- How the client determines the next step.

Do not inspect only controller names or API doc screenshots.

### Step 3: Compare Against Model Characteristics

For example:

| Observation | Finding You Can State |
|---|---|
| All commands hit `POST /booking-api` | Exhibits Level 0 traits in the reviewed flow |
| Rooms, slots, and reservations have distinct URIs | Demonstrates Level 1 resource traits |
| Reads use GET, creates return 201, errors use fitting HTTP codes | Exhibits Level 2 traits |
| Client finds cancel action by relation and uses returned URI | Evidence of Level 3 hypermedia interaction |

Conclusions must match evidence scope. Do not leap from "has resource URIs" to "follows all HTTP semantics."

### Step 4: Evaluate Remaining REST Constraints Separately

Check statelessness, caching, layered system, and other uniform interface aspects. None of these may be skipped merely because hypermedia was spotted.

### Step 5: Evaluate Product-Fit Quality

Examine access control, data contracts, latency, pagination, retries, concurrency, error handling, and testability.

Findings should lead to concrete actions, for example:

> Keep the current read flow; fix writes happening via GET; standardize 409 errors; add permission-aware cancel controls for clients that need them; audit cache policies independently.

That is an actionable, verifiable outcome, unlike a vague goal to "reach Level 3."

## 12. Testing Where the Model Is Commonly Misused

| Test Scenario | What to Confirm |
|---|---|
| Calling list GET repeatedly | Creates no reservations and causes no write side effects |
| Creating a valid reservation | `201` and `Location` match the created resource |
| Two users booking the same slot | Double-booking prevention enforced on the server |
| Reading a cancellable reservation | Cancel control present per contract |
| Reading a cancelled or unauthorized reservation | Controls reflect contract eligibility without leaking restricted data |
| Sending cancel request directly despite no action | Server still enforces authorization and business checks |
| Client receives action, then state changes | Re-checked on execution; conflict error handled cleanly |
| Changing cancel URI while keeping relation and inputs compatible | Link-following client still works without old URI template coupling |
| Adding a new relation | Client handles unknown element per contract compatibility policy |
| Retrying creation after timeout | Idempotency mechanism works as designed, independent of RMM label |

To prove hypermedia's benefit, a test changing the target URI has far more value than asserting `links` is non-empty.

To prove broader REST compliance, other architectural constraints still must be tested. To prove security and reliability, add dedicated tests; the model does not replace them.

## 13. Self-Check

### Questions

1. An API uses one POST endpoint and JSON with an `operation` field. Does switching JSON to XML raise its Richardson level?
2. An API has many resource URIs, yet every operation uses POST. Does it fully exhibit Level 2 characteristics?
3. An API uses GET for reads, POST for creates, returns proper HTTP codes, and includes `Location`. From that alone, can we claim Level 3 hypermedia?
4. A response has a `self` link, yet the client hardcodes all next-step URIs. Why is this insufficient evidence of HATEOAS?
5. Does having a cancel action in the response replace authorization checks when executing cancellation?
6. An API has hypermedia yet relies on an implicit conversational session to interpret requests. Does Level 3 fix this statelessness issue?
7. One endpoint has rich controls. Should we label the whole system Level 3 right away?
8. Do OpenAPI and a link-generating library automatically certify full REST compliance?

### Suggested Answers

1. No. Wire format differs from resource organization, HTTP semantics, and hypermedia.
2. No. Identifying resources is one step; method and HTTP outcome semantics must also be evaluated.
3. No. `Location` helps locate a new resource, yet one must check whether subsequent application transitions are guided by contract controls.
4. Because the mere presence of a link does not prove the client uses hypermedia to navigate application flow.
5. No. Actions may be stale or callers may craft requests directly; the server must always re-verify.
6. No. Statelessness must be evaluated separately; a level label does not fix implicit conversational coupling.
7. No. Define scope and evaluate real interaction flows; multiple design styles may coexist in one system.
8. No. Tooling and documentation assist implementation; compliance must be judged by actual architecture and runtime behavior.

When using RMM in a review, explicitly state **which flow is under review, which evidence demonstrates each trait, and which concerns sit outside the model**. That keeps team discussions around REST design accurate while staying grounded in real API needs and quality.
