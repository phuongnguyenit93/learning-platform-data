# Affordance Documentation

An affordance describes an operation that a client can perform on a resource: which HTTP method to send, to which URI, what input data is required, and what the result looks like. When using Spring HATEOAS, affordance documentation helps clients understand the actions the server advertises directly in the hypermedia representation, rather than inferring from endpoint names or reading a detached list of routes.

An ordinary link indicates where to navigate and the meaning of the relationship (href, rel). An affordance adds an operation description to the link. For example, a cancel link may point to /orders/42/cancellations; the affordance indicates that the client sends POST, the body has a reason field, and the server returns the order representation after cancellation.

Affordance documentation should describe business meaning, appearance conditions, input/output, access permissions, and possible errors. Spring HATEOAS can represent operation metadata with HAL-FORMS; static documentation such as OpenAPI remains useful for describing schemas, authentication, and broader operational rules.

## 1. Distinguishing link, relation, and affordance

These components answer different questions:

| Component | Question | Example |
| --- | --- | --- |
| href | Where does the client go? | /orders/42/cancellations |
| rel | What does the link mean in the current resource? | cancel |
| HTTP method | How does the client perform the operation? | POST |
| Input | What data does the client need to send? | CancelOrderRequest |
| Output | Which representation can the server return? | OrderRepresentation |
| Condition | When is the operation advertised or accepted? | Order is still PENDING |

The cancel relation is a hypermedia relationship name, not an HTTP method. Looking at the relation alone is not enough to conclude whether the client must send POST, DELETE, or PATCH. The affordance describes the method and metadata needed for the operation.

An API can have navigational links without affordances, such as a self link or a link to a help page. Conversely, a link can carry multiple affordances if the same URI supports multiple HTTP operations.

## 2. What to include in affordance documentation

For each advertised business action, documentation should answer:

- **Relation name:** standard name clients use to look up the link.
- **Meaning:** what the operation does in business terms.
- **Target:** link href provided by the server; do not require clients to assemble URLs.
- **Method and media type:** POST, PUT, PATCH, or other method; accepted request data type.
- **Input:** fields, data types, required/optional fields, limits, and validation rules.
- **Output:** status codes, response media type, and representations that may be received.
- **Availability conditions:** resource state, caller permissions, or business conditions.
- **Errors:** possible status codes and business scenarios.
- **Idempotency:** whether the request is idempotent; under which conditions the client can retry.
- **Versioning:** how to evolve the contract without breaking existing clients.

Example description table for the cancel action:

| Attribute | Contract |
| --- | --- |
| Relation | acme:cancel |
| Meaning | Cancel an unprocessed order |
| Method | POST |
| Request media type | application/json |
| Input | reason: string, required |
| Success | 200 OK with updated order or 204 No Content per contract |
| Conditions | Caller has cancel permission; order is in PENDING status |
| Errors | 400, 401, 403, 404, 409, 412 depending on conditions |
| Retry | Requires an idempotency policy if clients may resend the command |

Documentation must reflect the actual contract. If the endpoint returns 202 Accepted and processes asynchronously, do not describe it as if the response always contains a fully cancelled order.

## 3. Declaring commands and request DTOs

Suppose the API has an order cancellation action:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CancelOrderRequest(
        @NotBlank
        @Size(max = 250)
        String reason) {
}
~~~

The DTO expresses the constraints that the server actually checks. If using Bean Validation, the controller needs to enable validation with @Valid:

~~~java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderCommandController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderCommandController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @PostMapping(
            value = "/orders/{id}/cancellations",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = "application/hal+json")
    EntityModel<OrderRepresentation> cancel(
            @PathVariable UUID id,
            @Valid @RequestBody CancelOrderRequest request) {

        Order updated = orderService.cancel(id, request);
        return assembler.toModel(updated);
    }
}
~~~

Types like OrderService, Order, OrderRepresentation, and OrderModelAssembler are illustrative domain contracts. In an actual project, use the application's services and DTOs. What matters is that the request DTO, validation annotations, and controller mapping are consistent with the documentation.

## 4. Attaching affordances to links with Spring HATEOAS

Spring HATEOAS allows creating affordances from controller methods. This keeps operation metadata tied to the actual handler:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    EntityModel<OrderRepresentation> toModel(Order order) {
        var self = linkTo(methodOn(OrderController.class)
                .one(order.id()))
                .withSelfRel();

        var cancel = linkTo(methodOn(OrderCommandController.class)
                .cancel(order.id(), null))
                .withRel(OrderRelations.CANCEL)
                .andAffordance(afford(methodOn(OrderCommandController.class)
                        .cancel(order.id(), null)));

        return EntityModel.of(
                OrderRepresentation.from(order),
                self,
                cancel);
    }
}
~~~

methodOn(...) describes the controller method the link builder needs to reference; the proxy does not execute the handler body. afford(...) creates metadata for the cancel(...) operation, and andAffordance(...) attaches that operation to the cancel link relation. The null argument for the request body is a placeholder to identify the method signature, not a body the client will send.

If an action has its own relation and its own URI, create a link for that relation and attach the affordance:

~~~java
var cancel = linkTo(methodOn(OrderCommandController.class)
        .cancel(order.id(), null))
        .withRel(OrderRelations.CANCEL)
        .andAffordance(afford(methodOn(OrderCommandController.class)
                .cancel(order.id(), null)));

// model is an EntityModel already created in the assembler.
model.add(cancel);
~~~

Do not create an affordance for a handler simply because the handler exists. Only advertise an operation when the current resource and caller can actually perform it. The server must still verify permissions and state inside the command endpoint.

## 5. HAL and the limits of ordinary links

HAL represents links using href and relation:

~~~json
{
  "_links": {
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.test/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "/orders/42"
    },
    "acme:cancel": {
      "href": "/orders/42/cancellations"
    }
  }
}
~~~

Basic HAL does not fully describe the method, request body, and fields of a form. Clients can know where cancel points, but cannot reliably infer from the link alone that the request requires POST with a JSON body.

Therefore, if clients need to discover operations and inputs in a machine-readable way, use an affordance-capable media type such as HAL-FORMS. If the API only needs to provide navigation capabilities, standard HAL links may suffice; method/input details can be further described in static API documentation.

## 6. How does HAL-FORMS describe operations?

HAL-FORMS adds _templates to representations. A template describes the method, content type, and list of properties a client can send:

~~~json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.test/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "/orders/42"
    },
    "acme:cancel": {
      "href": "/orders/42/cancellations"
    }
  },
  "_templates": {
    "cancel": {
      "title": "Cancel order",
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "prompt": "Reason for cancellation",
          "required": true,
          "type": "text"
        }
      ]
    }
  }
}
~~~

This is an example illustrating the HAL-FORMS contract. Actual template names, properties, and metadata are generated from the affordance model and serializer configuration. Check the application's actual JSON output before hard-coding JSONPaths or template names in client documentation.

Template attributes commonly describe:

- method: HTTP method the client sends.
- contentType: media type of the request body.
- properties: input fields.
- name: field name in the request.
- prompt: suggested label for client UIs.
- required: whether the field is mandatory.
- readOnly: display-only field, not for input.
- type: control or data type the client can use.
- value, min, max, regex: values or constraints if provided by the serializer and contract.

Not all business rules can be expressed with form metadata. For example, the rule that an order can only be cancelled before packing still needs to be described in business documentation and verified by the server when receiving the request.

## 7. Requesting HAL-FORMS from Spring MVC

A controller can declare HAL and HAL-FORMS as supported response media types:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/orders/{id}", produces = {
            MediaTypes.HAL_JSON_VALUE,
            MediaTypes.HAL_FORMS_JSON_VALUE
    })
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
~~~

Client request:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
~~~

The server returns a HAL-FORMS representation if the converter and media type configuration are registered. If the client requests HAL JSON, the server can return a basic HAL representation via content negotiation.

When writing documentation, explicitly state the media type clients need to send. Do not describe _templates as a section that is always present in every HAL response.

## 8. Documenting relations and CURIEs

A relation is the vocabulary clients use to find actions. Standard relations already have broadly defined semantics; domain-specific relations should have stable URIs and documentation explaining their meaning.

Example of declaring a custom relation:

~~~java
import org.springframework.hateoas.LinkRelation;

final class OrderRelations {

    static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.test/rels/cancel");

    private OrderRelations() {
    }
}
~~~

In HAL, CURIEs can shorten extension relations:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HalConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "acme",
                UriTemplate.of("https://api.example.test/rels/{rel}"));
    }
}
~~~

With the configuration above, clients can see the acme:cancel relation while using the CURIE link to expand the prefix into the full relation URI. Documentation should list both the shortened name clients see and the canonical relation URI, along with the relation's semantics. Do not change the meaning of a published relation merely because the implementation route changed.

## 9. Appearance conditions and affordance lifecycle

Affordances can appear or disappear based on resource state and caller permissions. For example:

| Order status | Advertised link/affordance |
| --- | --- |
| PENDING and caller has permission | cancel |
| PENDING but caller lacks permission | No cancel |
| PAID | May have create-shipment |
| SHIPPED | No longer has cancel; may have track |
| CANCELLED | No cancel or create-shipment |

Documentation must explain the appearance conditions of each affordance. Clients need to understand that the absence of a link can be a valid state, not necessarily a server error.

The disappearance of a link does not replace authorization. Clients may retain old URLs or craft requests manually; the server must verify permissions and domain conditions at every command endpoint. If state changes between the time the client reads the representation and sends the command, the server may return 409 Conflict or 412 Precondition Failed per contract.

## 10. Describing input and output accurately

For each affordance, documentation needs to specify the request schema:

~~~json
{
  "reason": "Customer requested cancellation"
}
~~~

And the possible response:

~~~json
{
  "id": "42",
  "status": "CANCELLED",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

Documentation should clearly state:

- Which fields are required and which are optional.
- Data types, lengths, value ranges, and formats.
- Validation rules and corresponding errors.
- Response status codes for success and errors.
- Response media type.
- Which links/affordances may appear in the next representation.

Do not copy a sample JSON without specifying which fields are illustrative and which are required. For enums or selectable values, describe the value set and the meaning of each value.

## 11. OpenAPI and hypermedia documentation complement each other

OpenAPI is well suited for publishing static documentation for endpoints, request/response schemas, security schemes, status codes, and examples. Hypermedia affordances are a runtime contract: the server sends current capabilities alongside the resource representation.

| Static documentation (OpenAPI) | Runtime affordances |
| --- | --- |
| Lists general operations and schemas | Indicates operations currently available on a specific resource |
| Describes authentication schemes and response codes | Clients discover links based on current state |
| Useful for code generation, linting, and contract review | Useful for hypermedia-driven client navigation |
| Typically published outside business responses | Travels with HAL/HAL-FORMS representations |

Neither should be treated as a complete replacement for the other. OpenAPI can describe the overall API; affordances tell clients which actions the server is advertising in the context of the current resource. If maintaining both, establish a verification process so static schemas do not diverge from actual request DTOs or controller mappings.

In particular, do not claim that every affordance automatically generates a complete OpenAPI document. Affordance metadata and OpenAPI serve different purposes, structures, and levels of detail; keeping them synchronized requires dedicated tooling or processes.

## 12. Example action documentation for clients

A short documentation block can describe how a client executes an action:

~~~text
Relation: acme:cancel
Meaning: Cancel a pending order.
Available when: Caller has ORDER_CANCEL permission and status = PENDING.
Target: Use the href in the acme:cancel link of the current representation.
Method: POST
Content-Type: application/json
Input:
  reason: string, required, maximum 250 characters.
Success:
  200 OK, returns the updated OrderRepresentation.
Errors:
  400: invalid request.
  401: caller is not authenticated.
  403: caller lacks permission.
  404: order does not exist or is not visible.
  409: current status does not allow cancellation.
~~~

The client does not take the /orders/{id}/cancellations path from documentation and splice in the ID itself. It looks up the acme:cancel relation, reads the href, method, and input metadata from the affordance, and then sends the request to that target. This allows the server to change routes without forcing clients to depend on old URI structures.

## 13. Testing affordance documentation with MockMvc

Documentation must match actual representations. Tests can verify that HAL-FORMS responses include links and templates:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAffordanceDocumentationTest {

    private static final UUID ORDER_ID =
            UUID.fromString("a6a1f2b4-1f0d-4a7c-8e12-123456789abc");

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @Test
    void publishesCancelAffordanceForPendingOrder() throws Exception {
        given(orderService.getRequired(ORDER_ID))
                .willReturn(OrderFixtures.pending(ORDER_ID));

        mockMvc.perform(get("/orders/{id}", ORDER_ID)
                        .accept(MediaTypes.HAL_FORMS_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_FORMS_JSON))
                .andExpect(jsonPath("$._links['acme:cancel'].href").exists())
                .andExpect(jsonPath("$._templates").exists());
    }
}
~~~

OrderFixtures, OrderService, and OrderModelAssembler are illustrative test components. A CurieProvider must be configured if the test uses the acme:cancel relation. Template names and property structures should be confirmed from the application's actual JSON output before writing detailed assertions.

The example uses MockitoBean from Spring Framework 6.2 or later. For older Spring Boot/Spring Framework versions, replace it with MockBean per your project version. Imports for OrderService and OrderFixtures belonging to the application package should be added according to actual sources.

You can check the method and input properties more deeply once the serializer contract is stable:

~~~java
.andExpect(jsonPath("$._templates.cancel.method").value("POST"))
.andExpect(jsonPath("$._templates.cancel.contentType")
        .value("application/json"))
.andExpect(jsonPath("$._templates.cancel.properties[?(@.name == 'reason')]")
        .exists());
~~~

The _templates.cancel path above is only an example. If the HAL-FORMS serializer places the template under default or another name, update assertions to match the actual contract instead of assuming every version generates the exact same key.

Tests should also cover cases where the affordance does not appear when the order is no longer PENDING or the caller lacks permission. In addition, send a direct request to the command endpoint with an unauthorized caller to confirm the server still rejects the request.

## 14. Verifying the contract between DTOs, controllers, and documentation

A change in a request DTO can make old documentation inaccurate even if the route does not change. For example, renaming reason to cancellationReason, reducing a length limit, or turning an optional field into a required one will impact clients.

During review, cross-check:

| Source | What to verify |
| --- | --- |
| Controller mapping | HTTP method, path, consumes, produces |
| Request DTO | Fields, types, validation, and nullability |
| Response DTO | Returned fields and representations |
| Affordance | Link relation, method, and input/output metadata |
| OpenAPI/documentation | Schemas, status codes, security, and examples |
| Tests | Actual HAL/HAL-FORMS JSON and available states |

Write contract tests for important relations and review DTO/controller changes alongside documentation. If a relation is renamed or removed, treat it as a contract change requiring a compatibility plan, not a mere internal refactor.

## 15. Versioning and deprecation

Relation URIs should remain stable over time. If an action's semantics change significantly, create a new relation or version semantics explicitly rather than silently changing the meaning of the old relation.

When deprecating an affordance:

1. Stop advertising the new affordance in appropriate states.
2. Document the timeline and deprecation conditions.
3. If needed, keep the old endpoint during a transition period.
4. Return structured errors and migration guidance when clients invoke a discontinued action.
5. Remove the old relation after the compatibility window ends.

Do not let clients depend on link position or ordering in JSON. Clients must look up by relation and handle cases where an affordance is absent.

## 16. Common mistakes

**Documenting only relation names without semantics:** clients do not understand what the action does. Document business meaning and availability conditions.

**Confusing relations with HTTP methods:** the cancel relation does not itself state that the request uses POST. Describe the method in the affordance.

**Using plain HAL while expecting form metadata:** HAL links do not contain full method/input details. Use HAL-FORMS when clients need form discovery.

**Documenting inputs different from request DTOs:** clients send fields the server does not accept. Synchronize DTOs, validation, affordances, and documentation.

**Assuming fixed template keys:** serializers may name templates differently based on the affordance model. Inspect actual responses.

**Treating affordances as access control:** clients can still call old URLs. Authorization must be enforced on the server.

**Ignoring resource state:** documentation leads clients to assume actions are always available. Clearly describe appearance conditions and state transitions.

**Assuming affordances automatically generate complete OpenAPI specs:** the two contracts have different goals. Maintain and test consistency between them.

## 17. Affordance documentation checklist

- Relation has stable semantics and is documented.
- Link provides an href for clients to use directly.
- Affordance advertises the correct HTTP method.
- Request media type and input properties match DTOs/controllers.
- Output media type, response schema, and status codes are described.
- Conditions based on state and caller permissions are clearly stated.
- Business errors and retry policies are recorded.
- HAL-FORMS is used when clients need method/input metadata.
- Custom relations have stable URIs and CURIEs where appropriate.
- OpenAPI supplements schemas and static contracts; not confused with runtime affordances.
- MockMvc tests verify actual links/templates.
- Tests verify affordances disappear when actions are no longer available.
- Changes to relations, DTOs, or methods follow a versioning/deprecation process.

Affordance documentation provides structured explanations for the actions an API advertises through hypermedia. When relations, methods, inputs, outputs, and availability conditions are documented consistently with controllers and HAL-FORMS responses, clients can discover and execute business workflows without relying on hard-coded routes. OpenAPI and business documentation continue to supply high-level details that runtime affordances are not meant to replace.

## References

- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [HAL-FORMS Specification](https://rwcbook.github.io/hal-forms/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
