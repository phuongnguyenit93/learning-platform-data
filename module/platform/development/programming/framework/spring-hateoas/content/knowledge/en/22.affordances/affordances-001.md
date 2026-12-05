# What Is an Affordance

## Objectives

A REST resource does more than provide data and URIs. A resource can also describe the operations a client can perform on it, such as viewing details, updating, canceling, or searching. In hypermedia, a description of such an available operation is called an affordance.

Spring HATEOAS attaches an affordance to a Link. A Link indicates the target and the target's relation to the current representation; an affordance adds information about how to interact with the target, such as the HTTP method, input data type, output data type, and query parameters. Hypermedia media types can translate this metadata into a suitable structure for the client.

After this lesson, you will be able to:

- Explain what an affordance is and distinguish an affordance from a regular Link.
- Understand the information an affordance describes for an operation.
- Create an affordance from a controller method using afford(methodOn(...)).
- Attach multiple affordances to the same link.
- Build an affordance manually using Affordances.
- Recognize how HAL-FORMS represents affordances and test the metadata.
- Understand the limitations of affordances regarding security and request validity.

## What Is an Affordance?

An affordance describes an interaction capability that the server advertises to the client. For example, an order might allow:

- Reading order information with GET.
- Replacing all updatable information with PUT.
- Partially updating properties with PATCH.
- Canceling the order with POST to an action endpoint.

A regular link might advertise:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders/42"
    }
  }
}
~~~

The client knows the order's URI. However, from href and the self relation alone, the client does not yet know the update contract: whether PUT or PATCH is supported, what payload needs to be sent, what fields the payload has, and which media types are accepted.

When a link includes affordances, the server can describe the operations associated with that exact URI. For example, the same URI /api/orders/42 can support GET to read, PUT to replace, and PATCH to partially update. Affordances tell the client how to use the URI according to the contract advertised by the server.

An affordance does not necessarily create a new URI. Multiple operations can point to the same URI while using different HTTP methods or payloads. This is why Spring HATEOAS allows attaching multiple affordances to a single Link.

## Links and Affordances Complement Each Other

| Component | Question Answered | Example |
|---|---|---|
| href | Where should the request be sent? | /api/orders/42 |
| rel | How does this URI relate to the current resource? | self, orders, cancel |
| HTTP method in affordance | Which HTTP operation can the client use? | GET, PUT, PATCH |
| Input model | What input data does the client need to send? | ReplaceOrderRequest |
| Output model | What representation type is the operation expected to return? | OrderRepresentation |
| Query parameters | Which query parameters are supported? | status, page, size |
| Affordance name | How can the client or UI identify the operation? | replaceOrder, searchOrders |

Relations and affordances do not replace each other. A relation describes the semantics of the link; an affordance describes the operation attached to the link. For example, the self relation states that the link points to the resource itself, while affordances on that link can describe PUT and PATCH.

An affordance is also not an HTML form. It is structured metadata about an operation and its payload. A hypermedia media type such as HAL-FORMS can turn that metadata into a template so a client or a tool like HAL Explorer can render an interactive form.

## Information an Affordance Can Describe

Spring HATEOAS builds a generic affordance from information such as:

- **Target link:** the link that the operation targets.
- **HTTP method:** GET, POST, PUT, PATCH, DELETE, or another method.
- **Input payload:** the data type the client sends in the request body.
- **Output payload:** the data type the operation is expected to return.
- **Query parameters:** query parameters supported by the endpoint.
- **Input media type:** the media type the server accepts for the payload.
- **Name:** the identifying name of the affordance, which can be specified or inferred.

Not every media type can represent all of this metadata. Spring HATEOAS keeps the affordance description in a generic form, and each specific media type decides how to serialize it. HAL-FORMS can represent the HTTP method and form properties; a format that only represents links might not display the full input description.

## Creating Affordances from Controller Methods

This is the common approach when an application uses Spring MVC. Spring HATEOAS can inspect the mapping and method signature to infer operation information. Use methodOn(...) to reference the method, afford(...) to create an affordance from that method, and attach it to a Link with andAffordance(...).

Suppose a controller provides endpoints to read, replace, and partially update an order:

~~~java
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderRepresentation findOne(@PathVariable UUID id) {
        // Read the order.
        return null;
    }

    @PutMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    OrderRepresentation replaceOrder(
            @PathVariable UUID id,
            @RequestBody ReplaceOrderRequest request) {
        // Replace the updatable fields.
        return null;
    }

    @PatchMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    OrderRepresentation patchOrder(
            @PathVariable UUID id,
            @RequestBody PatchOrderRequest request) {
        // Partially update the order.
        return null;
    }
}
~~~

Request representations can declare constraints that HAL-FORMS uses to describe input properties:

~~~java
import jakarta.validation.constraints.NotNull;

record ReplaceOrderRequest(
        @NotNull String shippingAddress,
        String note) {
}

record PatchOrderRequest(String note) {
}
~~~

When creating the representation for an order, attach the affordances of the two update methods to the self link:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    UUID id = order.getId();

    Link self = linkTo(methodOn(OrderController.class)
            .findOne(id))
            .withSelfRel()
            .andAffordance(afford(methodOn(OrderController.class)
                    .replaceOrder(id, null)))
            .andAffordance(afford(methodOn(OrderController.class)
                    .patchOrder(id, null)));

    return EntityModel.of(OrderRepresentation.from(order), self);
}
~~~

In this example:

1. linkTo(methodOn(...).findOne(id)) creates the self link from the GET mapping.
2. afford(methodOn(...).replaceOrder(id, null)) describes the PUT operation.
3. afford(methodOn(...).patchOrder(id, null)) describes the PATCH operation.
4. andAffordance(...) attaches each operation to the same self link.

methodOn(...) creates a proxy to record the method and its parameters; it does not execute the controller, call services, or send a request. null in the request body position is only a placeholder value when referencing the method. Spring HATEOAS inspects the signature and annotations such as @PutMapping, @PatchMapping, and @RequestBody to infer metadata for the affordance.

The return type of a method referenced via methodOn must support proxying under Spring HATEOAS's mechanism. If a method returns a type that cannot be proxied, use another API-supported way to create the link or affordance instead of assuming every signature works with methodOn.

For path variables, the ID value is used to build the target URI. Other parameters are not necessarily included in href; query parameters and payloads are described from the mapping along with the method's metadata. Do not pass real business data into the body position just to create an affordance.

## One Link Can Have Multiple Affordances

A detail resource usually has a single self link, yet can support multiple operations on the same URI:

| Link | Affordance | Input | Meaning |
|---|---|---|---|
| self | GET | No body | Read the resource. |
| self | PUT | ReplaceOrderRequest | Replace updatable data. |
| self | PATCH | PatchOrderRequest | Partially update data. |

This differs from creating three links with the same href but arbitrary relations. Affordances let you attach different ways of interacting to a link that already has an established semantic meaning.

If an action has its own URI, such as /api/orders/42/cancellation, create a link with the cancel relation pointing to that endpoint and optionally attach the corresponding POST affordance. Choose the representation based on your resource design and the API's HTTP contract.

## Building Affordances Manually with Affordances

An operation does not always correspond directly to a controller method. You may need to describe an affordance from an HTTP method, payload types, and query parameters. Spring HATEOAS provides the Affordances API for this case:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.hateoas.mediatype.QueryParameter;
import org.springframework.http.HttpMethod;

Link employeeCollection = Link.of("/api/employees", "employees");

Link collectionWithActions = Affordances.of(employeeCollection)
        .afford(HttpMethod.POST)
        .withInputAndOutput(Employee.class)
        .withName("createEmployee")
        .andAfford(HttpMethod.GET)
        .withOutput(Employee.class)
        .addParameters(
                QueryParameter.optional("name"),
                QueryParameter.optional("role"))
        .withName("searchEmployees")
        .toLink();
~~~

This code describes two affordances on the same collection link:

- POST accepts and returns the Employee model, named createEmployee.
- GET returns Employee while advertising two optional query parameters name and role, named searchEmployees.

Affordances.of(link) creates a context from an existing link. afford(HttpMethod) starts describing an operation. Methods like withInput(...), withOutput(...), or withInputAndOutput(...) declare payload types. addParameters(...) adds query parameters. andAfford(...) finishes the current affordance and begins describing the next operation. toLink() returns the link with affordance metadata attached.

Use manual construction when metadata cannot be inferred from a controller method or when you need to describe a custom query interface. If the operation is already clearly declared in Spring MVC, referencing the method usually avoids repeating the HTTP method, payload type, and query parameters.

## How Does HAL-FORMS Represent Affordances?

Basic HAL focuses on links and embedded resources. HAL-FORMS extends HAL to describe interactive operations using _templates. Each template can declare an HTTP method, target, content type, title, and a list of properties that the client sends.

To enable HAL-FORMS in Spring HATEOAS configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
~~~

The client requests the application/prs.hal-forms+json media type via the Accept header. When the response contains affordances, the HAL-FORMS serializer can convert them into templates:

~~~http
GET /api/orders/42
Accept: application/prs.hal-forms+json
~~~

Abbreviated example response:

~~~json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/api/orders/42"
    }
  },
  "_templates": {
    "replaceOrder": {
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "shippingAddress",
          "required": true
        },
        {
          "name": "note"
        }
      ]
    },
    "patchOrder": {
      "method": "patch",
      "contentType": "application/json",
      "properties": [
        {
          "name": "note"
        }
      ]
    }
  }
}
~~~

The template name is usually inferred from the name of the controller method that the affordance references, unless a name is explicitly configured. If there is only one template, HAL-FORMS uses the name default; when there are multiple templates, they can be identified by the affordance name. The example above illustrates how a client can discover two update operations; the actual shape and properties depend on the input model, annotations, configuration, and library version.

HAL-FORMS can infer part of the property metadata from the input type and validation annotations. For example:

- @NotNull can cause a property to be described as required.
- @Pattern can provide a format validation expression.
- @Size, @Min, and @Max can provide length or value bounds.
- @Email can help infer an appropriate input type.

In the controller example, consumes = application/json allows HAL-FORMS to advertise the template's contentType. The required attribute defaults to false so the current serializer may omit required=false; @NotNull causes the shippingAddress field to be described as required.

Therefore, you should use a dedicated request representation as the input model. This type accurately describes the data the client is allowed to send, the required fields, and the input constraints. Do not use a persistence entity directly as a form payload if it contains internal fields or fields the client is not authorized to modify.

HAL-FORMS is a separate media type, not synonymous with HAL JSON. The client must negotiate the right media type and process _templates according to the HAL-FORMS specification. A client that only understands basic HAL may ignore HAL-FORMS-specific affordance metadata.

## Affordances Help Clients Discover Actions

When a response advertises affordances, a client can:

1. Read the link to know the target URI.
2. Read the affordance to know the HTTP method and payload to prepare.
3. Rely on input metadata to build a form or request body.
4. Send a request to the target with the appropriate method and media type.
5. Read the next response to discover new links and affordances.

The client does not need to hardcode every URL and operation for each state of a resource. The server can advertise operations appropriate for the current resource; when the state changes, the new representation can advertise a different set of affordances.

For example, a PENDING order may advertise a cancel affordance, whereas a SHIPPED order does not advertise that affordance. This is how the server expresses interaction capabilities based on the current state. The client still needs to handle errors if the state changes between reading the representation and sending the request.

## Affordances Do Not Replace Security or Validation

An affordance is metadata describing an operation, not an authorization mechanism. Having a cancel affordance in the response does not prove that the client is definitely permitted to cancel at the time the request arrives. The endpoint must still:

- Authenticate the request identity.
- Check access permissions and permission to perform the operation.
- Check the latest resource state.
- Validate the payload against business rules.
- Return an appropriate HTTP status if the operation is no longer valid.

Similarly, HAL-FORMS describing a property as required or providing a regex does not replace server-side validation. A client can ignore metadata or send an invalid payload; the server is always the place that enforces rules.

Only advertise operations that a client in the current context should discover. If operation availability depends on the user, tenant, or business state, build the representation based on the appropriate context and still enforce permission checks at the endpoint.

## Testing Affordances

Tests should verify both the target link and the operation metadata. With HAL-FORMS, MockMvc can verify templates and methods:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_FORMS_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._templates.replaceOrder.method")
                .value("put"))
        .andExpect(jsonPath("$._templates.patchOrder.method")
                .value("patch"));
~~~

The template name in the assertion must match the actual affordance name emitted by the application. If using the default name from a controller method, check the exact method name; if explicitly named through the manual builder API, check the configured name.

You should also verify:

- Input properties, required, type, and contentType match the request model.
- The affordance's target link points to the expected endpoint.
- A resource in a state that disallows an operation does not advertise the corresponding affordance.
- A client sending a valid request to the endpoint receives the expected response.
- Requests lacking permissions, with invalid payloads, or in an invalid state are still rejected by the server.

If the application supports both HAL and HAL-FORMS, test each media type separately. Do not assume that metadata is rendered identically across all hypermedia formats.

## Common Mistakes

- **Confusing affordances with links:** a link provides the target and relation; an affordance describes how to interact with the target.
- **Assuming the edit relation describes the entire operation:** a relation does not by itself indicate PUT or PATCH, the payload, or the media type.
- **Creating a separate URI for each HTTP method unnecessarily:** multiple operations can be attached to the same link when the target URI is the same.
- **Thinking methodOn(...) executes the controller:** methodOn only records a method invocation to inspect mapping and metadata.
- **Passing a real payload when creating an affordance:** use null as a placeholder in the @RequestBody position; do not send a request body while building links.
- **Assuming every media type renders affordances:** metadata is transformed according to each media type's capabilities. HAL-FORMS provides _templates.
- **Using a persistence entity as the input model:** a dedicated request representation helps control the fields and validation that clients are allowed to send.
- **Treating affordances as access permissions:** the server must still authenticate, authorize, and check state when the request arrives.
- **Not testing the template contract:** renaming a method or changing the input model can alter template names and properties, affecting clients.

## Affordance Design Workflow

1. Identify the resource and the link the client needs to navigate to.
2. List the valid operations on the target, along with the HTTP method for each operation.
3. Declare controller methods with appropriate input/output models and mappings.
4. Use afford(methodOn(...)) to infer metadata from a method, or use Affordances when manual description is needed.
5. Attach one or more affordances to a Link using andAffordance(...).
6. Choose a media type capable of representing the metadata to advertise, such as HAL-FORMS for form templates.
7. Test the link, method, payload properties, template name, and actual endpoint behavior.

Affordances help a REST API advertise not only where a client can go, but also how a client can interact with a resource. When Spring HATEOAS attaches affordances to a Link and the media type converts metadata into an appropriate format, clients can discover operations, prepare payloads, and continue navigating according to the hypermedia contract provided by the server.
