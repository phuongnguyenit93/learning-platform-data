# Richardson Maturity Model

The Richardson Maturity Model (often abbreviated as RMM) is a model used to evaluate how well a Web API leverages the properties of HTTP and hypermedia. The model divides API design into four levels, from level 0 to level 3. Each level represents a step forward in how clients interact with the server: from calling an RPC-style single endpoint, to identifying resources, using HTTP semantics, and then discovering actions through hypermedia links.

In the Spring HATEOAS module, RMM helps clarify the library's role: Spring HATEOAS provides its strongest support for level 3, where resource representations carry links and affordances so clients discover the next step. However, adding the dependency or returning JSON with a `_links` field does not automatically bring an API to level 3. What matters is that clients can use hypermedia relations to navigate and execute workflows without hardcoding the server's URI structure.

After this lesson, you will be able to:

- Explain the four levels—0, 1, 2, and 3—of the Richardson Maturity Model.
- Distinguish separating URIs by resources, using HTTP methods with accurate semantics, and providing hypermedia controls.
- Evaluate which level an API workflow is at and identify appropriate steps for improvement.
- Use Spring HATEOAS to create resource representations with links driven by business state.
- Test links, media types, and navigability of HAL responses.

## 1. What is the Richardson Maturity Model?

Leonard Richardson introduced this model as a way to describe how deeply an API design applies the ideas of the Web. Martin Fowler popularized the model in his article on the Richardson Maturity Model. The model has four levels:

| Level | Common name | Key characteristics |
|---|---|---|
| 0 | The Swamp of POX | A single endpoint or centralized invocation point; HTTP mainly acts as a transport |
| 1 | Resources | Multiple URIs identify distinct resources |
| 2 | HTTP Verbs | Combines resource URIs with semantically appropriate HTTP methods and status codes |
| 3 | Hypermedia Controls | Representations contain links and control metadata for clients to discover the next state |

RMM is a practical evaluation model, not an official REST certification standard. It focuses on how an API uses resources, HTTP, and hypermedia. A level 3 API still needs to consider other REST constraints such as client-server, stateless, cacheable, layered system, and (optional) code-on-demand. Therefore, you should not use a single RMM number to assert a system's overall quality or full REST compliance.

To understand the levels, we will use the same business flow: a customer books an appointment slot with a doctor, views the booking, and cancels the booking while still eligible.

## 2. Level 0 — The Swamp of POX

At level 0, the client calls a centralized endpoint and sends information about the action to perform inside the request body. The server typically distinguishes operations via an action field or payload structure. HTTP is used mainly as a tunnel to carry messages. The name "The Swamp of POX" comes from Plain Old XML, though modern examples may use JSON or other payload formats.

Example:

~~~http
POST /appointmentService HTTP/1.1
Content-Type: application/json

{
  "action": "book",
  "doctorId": "doctor-17",
  "slotId": "slot-42",
  "patientId": "patient-8"
}
~~~

To view an existing booking, the client still sends POST to the same endpoint:

~~~http
POST /appointmentService HTTP/1.1
Content-Type: application/json

{
  "action": "getBooking",
  "bookingId": "booking-99"
}
~~~

To cancel the booking, the client continues calling the same endpoint and changes the action value to cancel. One endpoint may contain many dispatch branches, closely resembling a remote procedure call (RPC).

Characteristics of level 0:

- A single centralized URI can handle many different business operations.
- Operation semantics live primarily inside the payload.
- Client and server must agree on the action structure and how payloads are interpreted.
- HTTP methods, status codes, and caching are typically underutilized relative to their semantics.

This approach is not always useless. RPC over HTTP can fit some internal systems or specialized command protocols. However, if the goal is designing a resource-oriented REST-style API, level 0 does not yet leverage how the Web identifies and manipulates resources.

## 3. Level 1 — Resources

Level 1 introduces resources into API design. Instead of using one URI for all operations, the server exposes different URIs to identify meaningful concepts in the business domain.

For the appointment booking system, there may be URIs such as:

- `/doctors/doctor-17` identifies a doctor.
- `/slots/slot-42` identifies a time slot.
- `/patients/patient-8` identifies a patient.
- `/bookings/booking-99` identifies a booking.

Clients can interact with resources through separate URIs. However, at level 1, splitting URIs does not guarantee consistent use of HTTP methods. An API with many URIs that still sends every command via POST with an action field still primarily exhibits level 1 characteristics.

For example, the server may distinguish resource targets:

~~~http
POST /slots/slot-42 HTTP/1.1
Content-Type: application/json

{
  "action": "book",
  "patientId": "patient-8"
}
~~~

~~~http
POST /bookings/booking-99 HTTP/1.1
Content-Type: application/json

{
  "action": "cancel"
}
~~~

The URIs now identify the object the client wants to work with, yet the operation's meaning still depends on the payload. Clients may also have to know the path structure and how to construct URIs for related resources upfront.

Level 1 improves resource identification and organization. It lays the groundwork for each resource to have its own representation and for operations at the next level to leverage proper HTTP semantics.

## 4. Level 2 — HTTP Verbs

Level 2 combines resource URIs with semantically appropriate HTTP methods. The server uses methods to express the kind of operation, status codes to describe outcomes, and headers where appropriate to provide metadata about representations, caching, or resource versions.

Example with the booking workflow:

**Reading a time slot**

~~~http
GET /slots/slot-42 HTTP/1.1
Accept: application/json
~~~

The server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "slot-42",
  "doctorId": "doctor-17",
  "available": true
}
~~~

**Creating a booking**

~~~http
POST /bookings HTTP/1.1
Content-Type: application/json

{
  "slotId": "slot-42",
  "patientId": "patient-8"
}
~~~

If created successfully, the server can return:

~~~http
HTTP/1.1 201 Created
Location: /bookings/booking-99
Content-Type: application/json

{
  "id": "booking-99",
  "status": "CONFIRMED"
}
~~~

**Reading a booking**

~~~http
GET /bookings/booking-99 HTTP/1.1
Accept: application/json
~~~

**Canceling a booking**

~~~http
DELETE /bookings/booking-99 HTTP/1.1
~~~

In practice, canceling a booking can be modeled with DELETE if the domain treats the booking as a deleted resource, or with POST to an action resource such as `/bookings/booking-99/cancellation` if cancellation creates a business record that must be retained. What matters is that the method and URI accurately reflect the published semantics, rather than forcing every business operation into a single mold.

### 4.1. Semantics of HTTP methods

| Method | Common semantics | Key properties |
|---|---|---|
| GET | Retrieve a representation of a resource | Safe and idempotent |
| HEAD | Retrieve metadata like GET, but without a response body | Safe and idempotent |
| POST | Submit data for processing or create a subordinate resource | Not idempotent by default |
| PUT | Create or replace the representation at the target URI | Idempotent |
| PATCH | Apply a partial modification | Not idempotent by default |
| DELETE | Request deletion of a resource | Idempotent per HTTP semantics |

Safe means the client is not requesting any business state change on the server when invoking that method. Idempotent means executing the same request multiple times has the same intended effect on server state as executing it once. For example, DELETE may return 204 the first time and 404 on a subsequent call, yet remain idempotent because the resource ends up in the deleted state.

Do not infer idempotency merely because requests share the same payload. If a client sends POST to create a booking twice, the server might create two bookings. When safe retries are needed, the API can design an idempotency key or a dedicated request identifier mechanism.

### 4.2. Status codes and headers clarify the contract

Level 2 also leverages status codes so clients understand outcomes at the protocol level:

- 200 OK: the request succeeded and includes a response representation.
- 201 Created: a resource was created; Location typically points to the new resource.
- 202 Accepted: the request was accepted for asynchronous processing.
- 204 No Content: the request succeeded with no response body.
- 400 Bad Request: the request is invalid.
- 404 Not Found: the target resource was not found.
- 409 Conflict: the request conflicts with the resource's current state.
- 412 Precondition Failed: a precondition in the request, such as If-Match, was not met.

Headers also help make messages self-descriptive:

- Content-Type specifies the representation format sent by the server.
- Accept specifies the formats the client can receive.
- Location identifies the location of a newly created resource or redirect target.
- ETag identifies the version of a representation.
- If-Match lets the client request an update only if the resource version has not changed.
- Cache-Control describes the caching policy.

Level 2 gives an API clear HTTP semantics and takes advantage of caching, retries, conditional updates, and standard HTTP tooling. However, clients may still have to build URIs themselves from path templates, IDs, and API docs. They know how to call each endpoint because it was programmed in advance, not necessarily because they discovered the next action from the response.

## 5. Level 3 — Hypermedia Controls

Level 3 adds hypermedia controls to resource representations. The server does not just return data and the current resource's address; it also provides links with semantic relations so clients discover related resources and available actions.

For example, a client reads a booking:

~~~http
GET /bookings/booking-99 HTTP/1.1
Accept: application/hal+json
~~~

The server returns HAL:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "booking-99",
  "status": "CONFIRMED",
  "appointmentTime": "2026-12-03T09:30:00+07:00",
  "_links": {
    "self": {
      "href": "https://api.example.com/bookings/booking-99"
    },
    "patient": {
      "href": "https://api.example.com/patients/patient-8"
    },
    "slot": {
      "href": "https://api.example.com/slots/slot-42"
    },
    "cancel": {
      "href": "https://api.example.com/bookings/booking-99/cancellation"
    }
  }
}
~~~

The client checks for the `cancel` relation to learn whether the current representation offers the cancellation capability. The client uses the provided href to send a request according to the published contract. It does not need to concatenate `/bookings/` with the ID and guess the cancellation path. In basic HAL, links primarily supply a relation and an href; if the client also needs to discover the HTTP method or body structure dynamically, the API needs affordances or an appropriately published operation contract.

After the appointment has taken place, the server can return the same resource with status COMPLETED and omit the cancel link. Links such as `receipt` or `feedback` may appear instead. The representation thus reflects the state transitions available at the time the client reads the resource.

### 5.1. Links are controls, not just paths

A hypermedia link has at least two components:

- `href`: the target URI for the client to access.
- `rel`: the relation describing the link's meaning relative to the current resource.

Common relations include `self`, `next`, `prev`, `first`, `last`, and `collection`. Domain-specific relations such as `cancel`, `approve`, `submit`, or `receipt` should be clearly defined so clients can rely on stable meanings.

Clients should look up links by relation and treat href as an opaque value. Do not parse href to extract IDs, depend on link ordering, or manually append path segments. If the URI changes while the relation retains its meaning, clients can keep working without knowing the new routing structure.

### 5.2. Links reflect capabilities at the current point in time

The server can generate links based on business state, user permissions, or other conditions. For example:

| Booking status | Links that may appear |
|---|---|
| PENDING | self, patient, slot, confirm, cancel |
| CONFIRMED | self, patient, slot, cancel |
| COMPLETED | self, patient, slot, receipt, feedback |
| CANCELLED | self, patient, slot |

This is only an example of one application's contract. The actual set of links depends on business rules and permissions. If a user lacks permission to cancel, the server may omit the cancel link for them.

Emitting a link does not replace authentication and authorization. Clients can craft requests manually, use a saved URL, or act on stale data. The server must check permissions and resource state on every request, returning an appropriate status code if the action is no longer valid.

### 5.3. Affordances describe how to perform actions

A basic link tells the client where it can go, but may not sufficiently describe how to send the request. An affordance adds metadata about supported operations, such as the HTTP method, content type, or input payload structure.

For example, an affordance to update patient details can describe that the client sends PATCH with a representation containing a `phoneNumber` field. Formats such as HAL-FORMS can serialize form metadata so clients discover how to submit data.

Affordances are useful when clients need to discover both actions and request structures. They do not define all business rules on their own, nor do they guarantee the request will succeed: the server still validates input and checks permissions upon receiving the request.

## 6. Spring HATEOAS supports level 3

Spring HATEOAS provides classes and APIs to attach links to resource representations, generate URIs from Spring MVC mappings, and render hypermedia formats such as HAL. Commonly used types:

| Type | Purpose |
|---|---|
| RepresentationModel | Base class for representations with links |
| EntityModel<T> | Wraps a single representation along with links |
| CollectionModel<T> | Wraps a collection of representations and collection links |
| PagedModel<T> | Represents a collection with pagination metadata |
| Link | Holds an href and relation |
| RepresentationModelAssembler<T, D> | Converts domain objects or DTOs into hypermedia representations |

Spring HATEOAS can be used together with Spring MVC. In a Spring Boot application, the commonly used dependency is `spring-boot-starter-hateoas`; its version should be managed by the project's Spring Boot dependency management.

### 6.1. Building representations and links with an assembler

Suppose the application has a domain class `Booking`, a `BookingService` with query and business methods, and a public DTO:

~~~java
public record BookingRepresentation(
    UUID id,
    String status,
    OffsetDateTime appointmentTime
) {}
~~~

The assembler converts Booking into an EntityModel and adds links based on status:

~~~java
@Component
public class BookingModelAssembler
        implements RepresentationModelAssembler<Booking, EntityModel<BookingRepresentation>> {

    @Override
    public EntityModel<BookingRepresentation> toModel(Booking booking) {
        UUID id = booking.getId();

        EntityModel<BookingRepresentation> model = EntityModel.of(
            new BookingRepresentation(
                id,
                booking.getStatus().name(),
                booking.getAppointmentTime()
            ),
            linkTo(methodOn(BookingController.class).one(id)).withSelfRel()
        );

        model.add(
            linkTo(methodOn(BookingController.class).all())
                .withRel("bookings")
        );

        if (booking.canBeCancelled()) {
            model.add(
                linkTo(methodOn(BookingController.class).cancel(id))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

Here:

- `EntityModel` wraps public data and links in the same representation.
- `linkTo(...)` obtains URIs from Spring MVC mappings.
- `methodOn(...)` describes the controller method and arguments to construct the URI; it does not invoke actual business logic.
- The `cancel` relation is added only when the booking allows cancellation.

The controller can return the hypermedia models directly:

~~~java
@RestController
@RequestMapping("/bookings")
public class BookingController {

    private final BookingService service;
    private final BookingModelAssembler assembler;

    public BookingController(
            BookingService service,
            BookingModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<BookingRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<BookingRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(BookingController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

Main imports for the assembler and controller:

~~~java
import java.time.OffsetDateTime;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

The `Booking` and `BookingService` types are domain components of the illustrative application. In a real project, replace them with the corresponding data types and service methods. Avoid coupling the assembler to persistence details when the API can use DTOs to control exposed data.

The `cancel` method must still validate status and permissions. The cancel link helps clients discover current capabilities, while the service remains responsible for deciding whether the request is permitted to execute.

### 6.2. HAL is a widely used link representation format

HAL (Hypertext Application Language) specifies:

- `_links` contains the resource's links.
- `_embedded` contains embedded resources.
- Keys inside `_links` are relations; each link typically contains `href`.

When the client sends:

~~~http
GET /bookings/booking-99 HTTP/1.1
Accept: application/hal+json
~~~

Spring HATEOAS can serialize EntityModel into HAL with media type `application/hal+json`. Example response structure:

~~~json
{
  "id": "booking-99",
  "status": "CONFIRMED",
  "appointmentTime": "2026-12-03T09:30:00+07:00",
  "_links": {
    "self": {
      "href": "https://api.example.com/bookings/booking-99"
    },
    "bookings": {
      "href": "https://api.example.com/bookings"
    },
    "cancel": {
      "href": "https://api.example.com/bookings/booking-99/cancellation"
    }
  }
}
~~~

If the booking can no longer be canceled, the assembler does not add the cancel relation and HAL omits that link. Clients should handle the absence of a relation as a normal part of the contract.

## 7. Distinguishing levels when evaluating an API

When evaluating an API, pick a concrete workflow and trace the full client-server interaction. Do not merely count endpoints or check whether the API uses Spring HATEOAS.

| Evaluation question | Level indicated |
|---|---|
| Are multiple actions funneled into a single endpoint and distinguished by payload? | Characteristic of level 0 |
| Do separate URIs identify doctors, time slots, patients, and bookings? | Level 1 |
| Are GET, POST, PUT, PATCH, DELETE, status codes, and headers used with accurate semantics? | Level 2 |
| Can clients discover resources and next actions via link relations in representations? | Level 3 |

Several situations are easy to misjudge:

- An API with hundreds of URIs can still remain at level 1 if clients must send every command via POST with an action in the payload.
- An API using GET, POST, and DELETE properly may sit at level 2 even if responses are plain JSON with no hypermedia.
- An API that includes `_links.self` while clients still construct URIs manually for every action has not yet realized the full control model of level 3.
- OpenAPI documentation describing endpoints and schemas is very useful, but static documentation itself does not replace hypermedia controls in runtime representations received by clients.
- Installing Spring HATEOAS or returning EntityModel does not guarantee level 3 if relations do not enable clients to discover the workflow.

A single API can have endpoints at different levels. For instance, a new workflow might already provide navigation links while a legacy endpoint still requires clients to construct URIs themselves. Therefore, evaluate per key workflow and clearly identify which parts have reached which level.

## 8. Migration path from lower to higher levels

You do not have to rewrite an entire API all at once. Improvements can proceed through the following steps:

1. **Split out resources (level 0 to level 1):** identify entities and business concepts with distinct identities; publish stable URIs for each resource.
2. **Standardize HTTP (level 1 to level 2):** choose methods matching operation semantics; use appropriate status codes, Content-Type, Accept, Location, ETag, and cache headers.
3. **Define relations:** identify relations such as self, collection, next, cancel, or approve; clearly document their meanings so clients can rely on them.
4. **Add state-driven links:** use assemblers to emit links appropriate to resource state and user permissions.
5. **Add affordances when needed:** describe methods and input payloads for operations clients need to discover.
6. **Test the contract:** verify links, relations, hrefs, media types, absent-link cases, and outcomes when clients invoke an action that is no longer valid.

Prioritize workflows with multiple steps or state-dependent transitions, such as order approvals, appointment booking, payment processing, or process tracking. Simple, stable read flows may not yet require complex affordances.

## 9. Testing level 3 with MockMvc

At level 3, tests need to verify hypermedia content alongside status codes and data. For example, for a booking that is CONFIRMED and still cancellable, test the cancel link:

~~~java
@WebMvcTest(BookingController.class)
@Import(BookingModelAssembler.class)
class BookingControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    BookingService service;

    @Test
    void exposesCancelLinkWhenBookingCanBeCancelled() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.getRequired(id)).willReturn(confirmedBooking(id));

        mvc.perform(get("/bookings/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/bookings/" + id)))
            .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
~~~

For a completed or canceled booking, verify that the cancel relation is absent:

~~~java
.andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

Common imports in tests:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

In a real project, `confirmedBooking(id)` is a test fixture defined by the team. Beyond the two cases above, verify:

- Collections include a self link and appropriate navigation links.
- Clients can follow returned links without assembling URIs from IDs.
- Relations preserve their meaning when internal mappings change.
- Content negotiation returns the exact media type requested.
- Direct cancellation requests are still rejected if the booking can no longer be canceled or the user lacks permission, even if the client retains an old href.
- Links generated behind a reverse proxy or gateway have the accurate public host, scheme, and context path.

MockMvc verifies controllers, assemblers, and serialization within the test application context. With gateways, proxies, or real deployment configurations, add integration tests to confirm public URIs and navigation behavior.

## 10. When should you aim for level 3?

Level 3 is valuable when the server needs to describe workflows and capabilities that change with state. Suitable scenarios include:

- Public APIs consumed by multiple clients developed by different teams.
- Multi-step workflows with conditional state transitions.
- Cases where the server needs to evolve URI structures while keeping business relations stable.
- Clients needing to discover available actions rather than inferring them from status fields and static documentation.
- Multiple user roles seeing different capabilities on the same resource.

Level 2 can be a reasonable choice for internal APIs with co-managed clients, simple workflows, and tightly controlled contract changes. Level 3 adds flexibility but also requires relation design, client-side hypermedia support, documentation, and careful contract testing. The goal is to choose the level suited to how the API is used and evolved, not to chase the highest number at all costs.

## 11. Conclusion

The Richardson Maturity Model describes four evolutionary stages in Web API design: level 0 centers on an RPC-style single invocation point; level 1 identifies resources with multiple URIs; level 2 leverages HTTP methods, status codes, and headers; level 3 embeds hypermedia controls in representations so clients discover resources and next actions.

Spring HATEOAS directly supports level 3 via RepresentationModel, EntityModel, CollectionModel, Link, RepresentationModelAssembler, and formats such as HAL. When relations are defined stably, links accurately reflect state, and clients genuinely navigate via links, the server can change how URIs are structured with minimal impact on clients. Checking permissions and business rules always remains the server's responsibility.
