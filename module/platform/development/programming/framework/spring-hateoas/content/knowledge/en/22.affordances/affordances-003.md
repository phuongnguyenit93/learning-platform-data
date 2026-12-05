# Affordances on Links

In REST, a link tells the client where a resource or the next target is located. However, `href` and `rel` alone are often not enough for the client to know which HTTP method to send, what the request body structure looks like, or what data type the response is expected to have. **Affordances** add a description of the actions that can be performed through a link.

Spring HATEOAS allows attaching one or more affordances to the same `Link`. For example, an order's `self` link can simultaneously describe a `PUT` operation to replace the order and a `PATCH` operation to partially update it. A client receiving the representation can discover the operations advertised by the server, along with input and output metadata appropriate for the negotiated media type.

## Objectives

After this lesson, you will be able to:

- Distinguish a regular link from an affordance attached to a link.
- Explain the key metadata of an affordance: HTTP method, target, input, output, and query parameters.
- Create an affordance from a Spring MVC method using `afford(methodOn(...))`.
- Attach multiple affordances to the same link using `andAffordance()`.
- Build affordances manually using `Affordances.of()`.
- Understand how HAL-FORMS represents affordances as `_templates`.
- Advertise affordances conditionally and test metadata in responses.

## How Are Links and Affordances Different?

A basic hypermedia link consists of a relation and a target URI:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    }
  }
}
```

The client knows that `self` is a link to the current representation and can use `href` to access it. However, this link does not yet describe whether the server supports `PUT`, `PATCH`, `DELETE`, or another operation on that URI. Nor does it describe the payload the operation needs to receive.

An affordance adds an action description attached to the link. An affordance can contain:

| Metadata | Meaning | Example |
|---|---|---|
| HTTP method | Supported HTTP method | `PUT`, `PATCH`, `POST` |
| Target | URI to which the operation sends the request | `/orders/42` |
| Input model | Request body data type | `OrderInput` |
| Output model | Result data type | `OrderView` |
| Input media type | Payload format expected by the server | `application/json` |
| Query parameters | Query parameters of the operation | `status`, `page` |
| Name | Operation name in the hypermedia representation | `updateOrder` |

One link can have multiple affordances. For instance, `self` still points to `/orders/42`, while the affordances attached to it describe `PUT /orders/42` and `PATCH /orders/42`. A link answers the question "where to go"; an affordance adds the question "what can be done there and what data needs to be sent".

An affordance is API contract metadata, not an executed command. Nor is it an authorization mechanism. The server must still check authentication, authorization, business state, and input data when receiving the actual request.

## Creating Affordances from Controller Methods

The most common approach is to let Spring HATEOAS inspect the controller mapping. The `afford(...)` API takes a proxy invocation created by `methodOn(...)`, and then extracts the HTTP method, request body, response type, and mapping information.

Suppose an order management API has the following DTOs:

```java
import java.util.List;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

record OrderInput(
    @NotBlank String reference,
    @NotNull String deliveryAddress
) {
}

record OrderPatch(String deliveryNote) {
}

record Order(long id, String reference, String deliveryAddress, String status) {
    boolean canBeReplaced() {
        return status.equals("DRAFT");
    }

    boolean canBeCancelled() {
        return status.equals("DRAFT") || status.equals("SUBMITTED");
    }
}

record OrderView(long id, String reference, String deliveryAddress) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.reference(), order.deliveryAddress());
    }
}

interface OrderService {
    OrderView findById(long id);
    Order getOrder(long id);
    OrderView replace(long id, OrderInput input);
    OrderView patch(long id, OrderPatch input);
    OrderView cancel(long id);
    List<OrderView> findAll(String status, int page);
}
```

The controller exposes endpoints to read, replace, and partially update an order:

```java
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    List<OrderView> all(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") int page) {
        return orders.findAll(status, page);
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);

        Link self = linkTo(methodOn(OrderController.class).one(id))
            .withSelfRel()
            .andAffordance(afford(methodOn(OrderController.class)
                .replace(null, id)))
            .andAffordance(afford(methodOn(OrderController.class)
                .patch(null, id)));

        return EntityModel.of(order, self);
    }

    @PutMapping(path = "/{id}", consumes = "application/json")
    ResponseEntity<OrderView> replace(
            @Valid @RequestBody OrderInput input,
            @PathVariable long id) {
        return ResponseEntity.ok(orders.replace(id, input));
    }

    @PatchMapping(path = "/{id}", consumes = "application/json")
    ResponseEntity<OrderView> patch(
            @RequestBody OrderPatch input,
            @PathVariable long id) {
        return ResponseEntity.ok(orders.patch(id, input));
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<OrderView> cancel(@PathVariable long id) {
        return ResponseEntity.ok(orders.cancel(id));
    }
}
```

`OrderService` is the application's business service, providing `findById`, `replace`, and `patch`. In the `one()` method:

1. `linkTo(methodOn(OrderController.class).one(id))` creates the `self` link to the order read mapping.
2. `afford(methodOn(OrderController.class).replace(null, id))` references the `PUT` method.
3. `afford(methodOn(OrderController.class).patch(null, id))` references the `PATCH` method.
4. `andAffordance()` attaches each affordance to the same `self` link.

The `null` value in the request body position is only a placeholder argument to select the method and let Spring HATEOAS know the input type from the method signature. The proxy created by `methodOn()` does not execute the controller method and does not call the service. The path variable `id` is used to build the target URI; the request body and response types are inferred from the method declaration.

`Link` is an immutable value object. `andAffordance()` returns a new `Link` containing the added affordance, so you need to assign the result back to the `self` variable if adding affordances inside a conditional branch. You can inspect attached metadata via `link.getAffordances()` when server-side inspection or processing is needed.

`@RequestBody` helps Spring HATEOAS identify the input payload. `@Valid` and Bean Validation annotations on the DTO provide additional metadata so supporting media types can express field rules. If the method specifies `consumes` or the affordance has an explicit input media type configured, the metadata can describe the payload format to send.

## One Link Can Describe Multiple Operations

In the order example, `self` is the link to the current representation. That same link can describe two operations:

| Affordance | HTTP method | Target | Input |
|---|---|---|---|
| `replace` | `PUT` | `/orders/42` | `OrderInput` |
| `patch` | `PATCH` | `/orders/42` | `OrderPatch` |

This is an important benefit of affordances: there is no need to create a separate link for each HTTP method if the operations act on the same resource URI. The representation keeps a single `self` relation, while action metadata is attached alongside it.

When an operation points to a different URI, the affordance can still be attached to the current link, but its target will be the URI of the action endpoint. Media types can represent the separate target if the affordance target differs from the link it is attached to.

## Advertising Affordances Based on Resource State

Not every operation is available in every state. For example, a `DRAFT` order may allow submission, a `SUBMITTED` order may allow confirmation or cancellation, whereas a shipped order no longer allows changing the delivery address.

You can attach affordances only when business conditions permit:

```java
@GetMapping("/{id}")
EntityModel<OrderView> one(@PathVariable long id) {
    Order order = orders.getOrder(id);

    Link self = linkTo(methodOn(OrderController.class).one(id))
        .withSelfRel();

    if (order.canBeReplaced()) {
        self = self.andAffordance(afford(methodOn(OrderController.class)
            .replace(null, id)));
    }

    if (order.canBeCancelled()) {
        self = self.andAffordance(afford(methodOn(OrderController.class)
            .cancel(id)));
    }

    return EntityModel.of(OrderView.from(order), self);
}
```

The snippet assumes the controller has a `cancel(...)` endpoint and the domain object has state-checking methods. If the current user does not have permission to perform an operation, security policies must also be evaluated before advertising the affordance. Avoid querying or computing different policies between where links are advertised and where business logic is executed.

Conditionally advertising affordances helps clients build interfaces appropriate for the current state. However, the state can change after the response is sent. Therefore, the `replace`, `patch`, or `cancel` endpoint must still re-validate state and permissions on the server side. A request based on a stale affordance can receive `409 Conflict` if the operation is no longer valid.

## Building Affordances Manually with `Affordances`

When the full description cannot be inferred from a controller method, Spring HATEOAS provides the `Affordances` API in the `org.springframework.hateoas.mediatype` package. This approach lets you specify the HTTP method, input/output types, operation name, and query parameters directly.

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.http.HttpMethod;

import static org.springframework.hateoas.mediatype.Affordances.of;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

Link collection = linkTo(OrderController.class).withSelfRel();

Link collectionWithActions = of(collection)
    .afford(HttpMethod.POST)
        .withInput(OrderInput.class)
        .withOutput(OrderView.class)
        .withName("createOrder")
    .andAfford(HttpMethod.GET)
        .withOutput(OrderView.class)
        .addParameters(
            QueryParameter.optional("status"),
            QueryParameter.optional("page")
        )
        .withName("searchOrders")
    .toLink();
```

In this example:

- `Affordances.of(collection)` creates a context from an existing link.
- `.afford(HttpMethod.POST)` begins describing the create-order operation.
- `.withInput(OrderInput.class)` declares the input payload type; `.withOutput(OrderView.class)` declares the result type.
- `.andAfford(HttpMethod.GET)` completes the previous description and begins the search affordance.
- `.withOutput(OrderView.class)` describes the search result type.
- `addParameters(...)` declares optional query parameters.
- `.withName(...)` gives an explicit name to the operation.
- `.toLink()` returns the link carrying the configured affordances.

`QueryParameter.required("name")` can be used for required parameters; `QueryParameter.optional("name")` is used for optional parameters. If a default value or specific value is needed, `QueryParameter` can be configured accordingly using that type's API.

Prefer affordances inferred from controller methods when possible, since the method signature serves as the direct source describing mapping, input, and output. Use the manual API when you need to describe an operation not bound to a specific handler method, customize metadata, or integrate an external API.

## Affordances and Media Types

Affordances in Spring HATEOAS are format-neutral metadata. Spring HATEOAS keeps action descriptions inside `Link`, and the negotiated media type determines how that metadata is serialized. Thus, the same model can be represented differently depending on the `Accept` header.

### HAL JSON

Standard HAL focuses on `_links` and `_embedded`. Basic links are still represented by `href` and relation. HAL JSON does not define a general form structure to describe all input fields of an affordance. If a client receives only HAL JSON, it can discover links, yet may not receive the complete operation schema.

### HAL-FORMS

HAL-FORMS extends HAL with the `_templates` property. Spring HATEOAS can convert affordances into templates containing the HTTP method, target, content type, operation name, and request body properties.

A client can request HAL-FORMS with the header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Accept: application/prs.hal-forms+json
```

An illustrative response might contain:

```json
{
  "id": 42,
  "reference": "ORD-2026-0042",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    }
  },
  "_templates": {
    "replace": {
      "method": "put",
      "properties": [
        { "name": "reference", "required": true, "type": "text" },
        { "name": "deliveryAddress", "required": true, "type": "text" }
      ]
    },
    "patch": {
      "method": "patch",
      "properties": [
        { "name": "deliveryNote", "required": false, "type": "text" }
      ]
    }
  }
}
```

This is an illustrative structure. Template names are usually inferred from the controller method names when multiple affordances exist; if there is only one template, HAL-FORMS uses the name `default`. Target may be omitted separately when it matches the link to which the affordance is attached. Attributes such as `required`, `type`, `regex`, `min`, `max`, or `prompt` are inferred or customized from the input type and validation metadata.

Some common HAL-FORMS properties:

| Property | Meaning |
|---|---|
| `method` | HTTP method for submitting the template |
| `target` | URI receiving the request; only needed when different from the parent link |
| `contentType` | Media type of the request body |
| `title` | Display title of the template |
| `properties` | Fields the client needs to send |
| `required` | Whether the field is required |
| `type` | Input type, such as `text`, `date`, `email` |
| `regex`, `min`, `max` | Data constraints when provided |

HAL-FORMS helps clients generate forms or action interfaces from metadata. It does not replace server-side validation by itself; all data sent by clients still needs to be validated again.

## Customizing Input Metadata

Spring HATEOAS can extract property information from the input type. Bean Validation annotations provide constraints that can be translated into HAL-FORMS metadata.

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

record CustomerInput(
    @NotBlank
    @Size(max = 80)
    String name,

    @NotBlank
    @Email
    String email
) {
}
```

With an affordance pointing to a method accepting `CustomerInput`, HAL-FORMS can describe `name` as required with a length limit, while marking `email` as a required email field. Supported annotations and exact mappings depend on Spring HATEOAS metadata providers and the validation provider in the application.

If a data type or property requires special metadata, specialized HAL-FORMS annotations and configuration such as `@InputType`, `HalFormsConfiguration`, or resource bundles can be used to add patterns, options, prompts, placeholders, and titles. Do not expose secret information or internal data in metadata advertised to clients.

## Testing Affordances

Tests should verify both the base links and the action metadata advertised by the media type. Example with MockMvc:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderAffordanceTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void exposesUpdateTemplatesInHalForms() throws Exception {
        given(orders.findById(42L)).willReturn(
            new OrderView(42L, "ORD-2026-0042", "12 Nguyen Trai")
        );

        mockMvc.perform(get("/orders/{id}", 42)
                .accept("application/prs.hal-forms+json"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._templates.replace.method").value("put"))
            .andExpect(jsonPath("$._templates.patch.method").value("patch"))
            .andExpect(jsonPath("$._templates.replace.properties").isArray());
    }
}
```

This is a test skeleton; `OrderService` and DTOs need to match the application's complete controller. Template names in assertions must match the method names or configured affordance names. If the application only enables HAL JSON without registering HAL-FORMS mappings, enable the HAL-FORMS media type in the hypermedia configuration.

You should add cases for:

- `GET` returns the `self` link and `PUT`/`PATCH` affordances according to the right state.
- A state that disallows updates does not advertise the corresponding template.
- Templates contain the right HTTP method and target.
- Input models produce the right properties and validation metadata.
- Required and optional query parameters are represented accurately.
- Clients receive the media type matching the `Accept` header.

## Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Assuming `href` fully describes an action | Client does not know the method or request body | Attach affordances to the link when operations need to be described |
| Creating a separate link for every method on the same target unnecessarily | Representation repeats URIs and operations are hard to group | Attach multiple affordances to the appropriate resource link |
| Thinking `methodOn()` executes the controller method | Can confuse metadata creation with business processing | `methodOn()` creates a proxy for Spring HATEOAS to inspect the mapping and method signature |
| Treating the `null` placeholder as real data | Misunderstanding that a request body is sent when creating the affordance | The placeholder only selects the method and supplies the type; the handler is not invoked |
| Using HAL JSON while expecting a form schema | Client only sees basic links | Negotiate `application/prs.hal-forms+json` if `_templates` are needed |
| Advertising affordances as an authorization mechanism | Clients can call endpoints directly even if the link is absent | Always verify permissions and state on the server |
| Input DTO lacking validation metadata | Forms may lack useful constraints | Use Bean Validation or explicit metadata configuration |
| Renaming methods/affordances without testing | Template names or client contracts break | Keep names stable and test `_templates` |

## Key Takeaways

Affordances add action descriptions to a link. Spring HATEOAS can infer affordances from controller methods using `afford(methodOn(...))`, and attach them to a link using `andAffordance()`. When manual control is needed, use `Affordances.of(link).afford(HttpMethod)` to declare input, output, name, and query parameters. Affordance metadata is turned into format-specific representations by the media type; HAL-FORMS uses `_templates` to describe the HTTP method, target, and input fields. Advertise actions according to current state and permissions, and always re-validate every request on the server side.

## References

- [Spring HATEOAS – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Affordances API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/Affordances.html)
- [ConfigurableAffordance API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/ConfigurableAffordance.html)
