# Output Payload Metadata

In Spring HATEOAS, an affordance describes an operation that a client can perform on a resource: which HTTP method the operation uses, what input data to send, which query parameters exist, and what data type may be returned. Output payload metadata is the portion that describes the payload type the operation is expected to return.

For example, a link to an order can advertise an update operation with PUT. That operation's affordance can describe the request body as `UpdateOrderRequest` and the response body as `OrderRepresentation`. A client or a media type supporting affordances can use the output metadata to understand the expected result structure.

Spring HATEOAS allows declaring output metadata when creating an affordance manually using `withOutput(...)`. If the affordance is inferred from a Spring MVC method, the library can inspect the method's return type to collect metadata. This lesson focuses on the meaning, declaration, reading, and testing of output payload metadata, while distinguishing it from actual response data and request metadata.

After this lesson, you will be able to:

- Explain output payload metadata in the affordance model.
- Distinguish output metadata from input metadata and query parameters.
- Declare the response type using `withOutput(Class<?>)`.
- Use `ResolvableType` when the output payload has generic types.
- Combine `withInput(...)` and `withOutput(...)` when the request and response have different types.
- Use `withInputAndOutput(...)` when both sides share the same payload type.
- Understand `AffordanceModel.PayloadMetadata` and `PropertyMetadata`.
- Read output metadata from an affordance model by media type.
- Recognize the limitations of representing output metadata in HAL-FORMS.
- Test consistency between advertised metadata and the actual response.

## 1. Affordances Describe Both Operations and Payloads

A regular link mainly states the target URI and the relation of the target resource to the current resource. Example:

~~~java
Link self = Link.of("/orders/42").withSelfRel();
~~~

The client knows the order's URI. Yet from this link alone, the client does not know:

- Whether PUT can be sent to this URI.
- What structure the request body needs.
- Whether the operation accepts any query parameters.
- What data type the response is expected to contain.

An affordance adds a description of the operation capability attached to the link. Spring HATEOAS stores generic information such as the HTTP method, target link, input metadata, query parameters, and output metadata. Media types that support affordances convert this generic information into an appropriate representation.

An affordance can be understood through its components:

| Component | Description |
|---|---|
| Target link | The URI the operation targets |
| HTTP method | GET, POST, PUT, PATCH, DELETE... |
| Input metadata | The payload type sent by the client |
| Query parameters | Query parameters of the operation |
| Output metadata | The payload type the operation is expected to return |
| Name | Operation name, which can be declared explicitly |

Output payload metadata is the focus of this lesson. It describes the operation's result so clients and media types have additional information about the expected response.

## 2. Distinguishing Input and Output Payload Metadata

Input and output both describe payloads, yet sit on opposite directions of an HTTP exchange.

Suppose the API has an update-order operation:

~~~java
@PutMapping("/orders/{id}")
public OrderRepresentation update(
        @RequestBody UpdateOrderRequest request,
        @PathVariable UUID id) {
    // ...
}
~~~

The client sends an `UpdateOrderRequest` and the server returns an `OrderRepresentation`.

| Metadata | Data direction | Example |
|---|---|---|
| Input payload metadata | Client sends to server | `UpdateOrderRequest` |
| Output payload metadata | Server returns to client | `OrderRepresentation` |

Do not use the same type for input and output simply because they share some fields. The request may contain editable fields; the response may contain IDs, status, links, and read-only fields.

Example:

~~~java
public record UpdateOrderRequest(
    String shippingAddress,
    String note
) {}

public record OrderRepresentation(
    UUID id,
    String status,
    String shippingAddress,
    BigDecimal total
) {}
~~~

These two data types serve different purposes. The request contains only the information the client is allowed to submit for updates. The response describes the result returned by the server.

### 2.1. Output Metadata Is Not the Response Body

Distinguish three concepts:

- **Output payload:** actual response data serialized and sent back by the server.
- **Output payload metadata:** description of the data type and properties of the output payload in an affordance.
- **HTTP response metadata:** status code, headers, content type, and other protocol information.

For example, the actual response might be:

~~~json
{
  "id": "42",
  "status": "CONFIRMED",
  "shippingAddress": "12 Nguyễn Huệ",
  "total": 1250000
}
~~~

Output metadata can declare the type `OrderRepresentation.class`. It does not pre-contain the ID, status, or total values of a specific order. Nor does it generate the response body, replace controller logic, or validate returned data.

### 2.2. Output Metadata Is Not an Input Form

An update form needs to describe the fields a client can send. That is the responsibility of input metadata. Output metadata describes the result type of the operation.

If the request uses `UpdateOrderRequest` and the response uses `OrderRepresentation`, declare the two types separately:

~~~java
.withInput(UpdateOrderRequest.class)
.withOutput(OrderRepresentation.class)
~~~

Use `withInputAndOutput(...)` only when the exact same payload type is genuinely used on both sides.

### 2.3. Operations Without a Response Body

Some endpoints return `204 No Content`, such as delete or update operations that return no representation. In that case, there is no output payload to describe. You can omit `withOutput(...)` instead of declaring a dummy DTO just to fill metadata.

~~~java
Link delete = Affordances.of(Link.of("/orders/42"))
    .afford(HttpMethod.DELETE)
    .withName("deleteOrder")
    .toLink();
~~~

Response status codes and headers still belong to the HTTP contract. Omitting an output model does not mean the endpoint returns no status or headers.

## 3. Declaring Output with withOutput(Class)

The primary API for declaring an output model is:

~~~java
ConfigurableAffordance withOutput(Class<?> type)
~~~

The method accepts the Java type of the output payload and returns a `ConfigurableAffordance` to continue configuration. Example:

~~~java
Link orderLink = Link.of("/orders/42").withSelfRel();

Link enriched = Affordances.of(orderLink)
    .afford(HttpMethod.GET)
    .withOutput(OrderRepresentation.class)
    .withName("getOrder")
    .toLink();
~~~

Explanation:

1. `Affordances.of(orderLink)` starts building an affordance based on an existing link.
2. `afford(HttpMethod.GET)` declares a GET operation.
3. `withOutput(OrderRepresentation.class)` declares the expected return payload type.
4. `withName("getOrder")` assigns an explicit affordance name.
5. `toLink()` produces a link carrying the configured affordance.

The link still points to the same URI. The affordance adds information about the GET operation and the output model.

Imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.hateoas.mediatype.ConfigurableAffordance;
import org.springframework.http.HttpMethod;
~~~

### 3.1. The Output Type Should Be a Public Representation Type

When choosing an output type, use the type that the API actually publishes. Example:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Declaration:

~~~java
.withOutput(OrderRepresentation.class)
~~~

Do not automatically use a JPA entity or internal aggregate as the output model if the API actually returns only a DTO. Output metadata is part of the public contract description; declaring an internal type can mislead clients about the response structure and inadvertently expose implementation details.

### 3.2. Naming an Affordance

`withName(...)` sets a name for the operation. This name helps media types individually identify multiple affordances attached to the same link.

~~~java
Link updateLink = Affordances.of(Link.of("/orders/42"))
    .afford(HttpMethod.PUT)
    .withInput(UpdateOrderRequest.class)
    .withOutput(OrderRepresentation.class)
    .withName("updateOrder")
    .toLink();
~~~

The operation name does not replace the link relation. The relation describes the relationship between the current resource and the target resource; the affordance name identifies a specific operation supported at the target.

## 4. Creating Affordances with Different Input and Output

In many APIs, the request body and response body have different structures. Declare them independently.

Example order-creation endpoint:

~~~java
public record CreateOrderRequest(
    UUID customerId,
    List<CreateOrderLine> lines
) {}

public record CreateOrderLine(
    UUID productId,
    int quantity
) {}

public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Imports for the DTOs:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
~~~

POST affordance:

~~~java
Link orders = Link.of("/orders").withRel("orders");

Link createOrder = Affordances.of(orders)
    .afford(HttpMethod.POST)
    .withInput(CreateOrderRequest.class)
    .withOutput(OrderRepresentation.class)
    .withName("createOrder")
    .toLink();
~~~

The client can see that the order-creation operation accepts a payload matching `CreateOrderRequest` and is expected to return `OrderRepresentation`.

If only `withInput(...)` is declared, the affordance has information about the request yet no manually declared output type. If the operation has a response body important to clients, declare the output explicitly.

### 4.1. Multiple Affordances on the Same Target

A collection endpoint can support POST to create an order and GET to search orders. Both operations can be attached to the same collection link:

~~~java
Link orders = Link.of("/orders").withRel("orders");

Link ordersWithOperations = Affordances.of(orders)
    .afford(HttpMethod.POST)
    .withInput(CreateOrderRequest.class)
    .withOutput(OrderRepresentation.class)
    .withName("createOrder")
    .andAfford(HttpMethod.GET)
    .withOutput(OrderSearchResult.class)
    .addParameters(
        QueryParameter.optional("status"),
        QueryParameter.optional("customerId")
    )
    .withName("searchOrders")
    .toLink();
~~~

In this example:

- POST accepts `CreateOrderRequest` and returns `OrderRepresentation`.
- GET has no request body and returns `OrderSearchResult`.
- GET accepts optional query parameters `status` and `customerId`.
- Each affordance has its own name.

`andAfford(HttpMethod.GET)` ends the previous affordance configuration and begins configuring a new operation. Subsequent `withOutput(...)` calls apply to the current affordance.

Additional import:

~~~java
import org.springframework.hateoas.QueryParameter;
~~~

Do not place query parameters into output metadata. Query parameters are part of how the client invokes the operation; output metadata describes the data type returned by the server.

## 5. withInputAndOutput When Both Sides Use the Same Type

If the same type is used for both request and response, Spring HATEOAS provides:

~~~java
withInputAndOutput(Class<?> type)
~~~

Example:

~~~java
Link update = Affordances.of(Link.of("/profiles/42"))
    .afford(HttpMethod.PUT)
    .withInputAndOutput(ProfileDocument.class)
    .withName("replaceProfile")
    .toLink();
~~~

This syntax is equivalent to declaring the same type for both sides:

~~~java
.withInput(ProfileDocument.class)
.withOutput(ProfileDocument.class)
~~~

Use this shorthand only if the contracts are truly identical. In real applications, requests usually exclude server-managed fields such as IDs, creation timestamps, approval statuses, or hypermedia links. In those cases, use separate DTOs and declare input/output independently.

## 6. Output Payloads with Generic Types via ResolvableType

`Class<?>` works for a concrete type, yet cannot preserve full generic information in cases such as:

- `List<OrderSummary>`.
- `Page<OrderRepresentation>`.
- `ApiResult<OrderRepresentation>`.
- `Map<String, OrderSummary>`.

Java type erasure means generic element type information may not be fully preserved if only a raw class is passed. Spring HATEOAS supports the overload:

~~~java
withOutput(ResolvableType type)
~~~

Example where the output is a list of orders:

~~~java
ResolvableType outputType = ResolvableType.forClassWithGenerics(
    List.class,
    OrderSummary.class
);

Link search = Affordances.of(Link.of("/orders"))
    .afford(HttpMethod.GET)
    .withOutput(outputType)
    .withName("searchOrders")
    .toLink();
~~~

Then the metadata preserves the information that the output payload is a list of `OrderSummary`.

Imports:

~~~java
import java.util.List;

import org.springframework.core.ResolvableType;
~~~

### 6.1. Wrapper Output Types

Suppose an API returns:

~~~java
public record ApiResult<T>(
    boolean success,
    T data,
    String message
) {}
~~~

If the response is `ApiResult<OrderRepresentation>`, it can be described as:

~~~java
ResolvableType outputType = ResolvableType.forClassWithGenerics(
    ApiResult.class,
    OrderRepresentation.class
);

Link getOrder = Affordances.of(Link.of("/orders/42"))
    .afford(HttpMethod.GET)
    .withOutput(outputType)
    .toLink();
~~~

Accurate generic metadata gives media types or affordance consumers more information about the payload type. Passing only `ApiResult.class` may leave the `T` type undetermined.

### 6.2. Using Generic Types Matching the Actual Response

Do not declare `List<OrderSummary>` if the controller actually returns an `OrderSearchResult` object that also contains pagination, filter, or total-count metadata.

Output metadata must reflect the response contract the client actually receives. If the controller returns `PagedModel<EntityModel<OrderRepresentation>>`, clearly identify the public representation type the application intends to describe and how the media type handles that wrapper.

## 7. PayloadMetadata and PropertyMetadata

In addition to overloads accepting `Class<?>` and `ResolvableType`, `ConfigurableAffordance` also has:

~~~java
withOutput(AffordanceModel.PayloadMetadata metadata)
~~~

`AffordanceModel.PayloadMetadata` is the abstraction describing a payload. Its API provides two key parts:

- `getType()` returns the payload type if determinable.
- `stream()` returns the `PropertyMetadata` of the properties present in the payload.

The overload accepting `PayloadMetadata` fits cases where an application or integration already has custom payload metadata. Most application code can use `Class<?>` or `ResolvableType`; there is no need to implement the metadata SPI yourself unless a media type specifically requires it.

Examples of information readable from payload metadata:

| API | Meaning |
|---|---|
| `getType()` | Payload type |
| `stream()` | Stream of property metadata |
| `PropertyMetadata.getName()` | Property name |
| `PropertyMetadata.getType()` | Property type |
| `PropertyMetadata.isReadOnly()` | Read-only property |
| `PropertyMetadata.isRequired()` | Property required or always present in the metadata context |
| `PropertyMetadata.getPattern()` | Regular expression if present |
| `PropertyMetadata.getMin()/getMax()` | Numeric bounds |
| `PropertyMetadata.getMinLength()/getMaxLength()` | Length bounds |

`PropertyMetadata` is a structural description of a property, not the value of the property in a specific response.

### 7.1. Reading Output Metadata from AffordanceModel

A `Link` can carry multiple affordances. Each affordance has models corresponding to supported media types.

Example of retrieving output metadata from a HAL-FORMS model:

~~~java
Affordance affordance = link.getAffordances().get(0);

AffordanceModel model =
    affordance.getAffordanceModel(MediaTypes.HAL_FORMS_JSON);

if (model != null) {
    AffordanceModel.PayloadMetadata output = model.getOutput();

    Class<?> outputType = output.getType();

    output.stream().forEach(property -> {
        String name = property.getName();
        ResolvableType type = property.getType();
        boolean readOnly = property.isReadOnly();
    });
}
~~~

Explanation:

1. `link.getAffordances()` retrieves the list of affordances attached to the link.
2. `getAffordanceModel(MediaTypes.HAL_FORMS_JSON)` retrieves the model for the selected media type.
3. `getOutput()` returns the output payload metadata.
4. `getType()` retrieves the payload type.
5. `stream()` allows iterating over each property's metadata.

`getAffordanceModel(...)` may return `null` if the affordance has no model for that media type. Do not assume every media type supports every affordance.

Key imports:

~~~java
import org.springframework.hateoas.Affordance;
import org.springframework.hateoas.AffordanceModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.core.ResolvableType;
~~~

### 7.2. Output Metadata and Read-Only Properties

Suppose a response has:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

`id` and `total` are usually server-managed, whereas the client might only be allowed to modify certain fields. Property metadata can describe read-only characteristics or data types for media types to interpret.

However, the meaning of a property depends on its input or output role:

- In an input model, `required` can indicate whether the client must submit that property.
- In an output model, a property can represent data always present in the representation.
- `readOnly` indicates the property should not be manipulated in state-changing requests.

Never use this metadata as a data protection mechanism. The server must still validate requests, access permissions, and business rules.

## 8. Automatically Inferring Output Metadata from Controller Methods

When an affordance is created from a Spring MVC method, Spring HATEOAS can inspect the method to gather request body and response type information.

Example:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable("id") UUID id) {
        // ...
    }

    @PutMapping("/{id}")
    public EntityModel<OrderRepresentation> update(
            @RequestBody UpdateOrderRequest request,
            @PathVariable("id") UUID id) {
        // ...
    }
}
~~~

Controller-related imports:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
~~~

Creating a self link with a PUT affordance:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel()
 .andAffordance(
    afford(methodOn(OrderController.class).update(null, orderId))
 );
~~~

Spring HATEOAS inspects the `update(...)` method to collect:

- The HTTP method PUT from `@PutMapping`.
- The input type from the `@RequestBody UpdateOrderRequest` parameter.
- The output type from the `EntityModel<OrderRepresentation>` return type.
- The mapping and path variable from the controller.

Calling `methodOn(...).update(null, orderId)` only describes the method and arguments to build the affordance. It does not execute the update logic.

Static imports:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

### 8.1. When Is Manual withOutput Declaration Needed?

Automatic inference from controller methods works well when:

- The method has a clear Spring MVC mapping.
- The return type is concretely declared.
- Input and output are expressed via the method signature.
- The affordance binds directly to a controller endpoint.

Manual declaration with `withOutput(...)` fits when:

- Creating an affordance not based on a controller method.
- URIs or operations are generated from configuration.
- The response type to describe differs from the inferable type.
- Generic payloads need to be specified explicitly using `ResolvableType`.
- The application integrates a custom media type or metadata provider.

If a controller method returns a overly generic type such as `Object` or `ResponseEntity<?>`, the inferred metadata may not be specific enough. Declare a clear return type or provide explicit output metadata.

## 9. How Is Output Metadata Used by Media Types?

`Affordance` is a generic model, not a fixed JSON format. Spring HATEOAS provides affordance models per media type. `AffordanceModelFactory` converts generic configuration into a model that a specific media type can represent.

This means:

- `withOutput(...)` stores the output payload type inside the affordance.
- `AffordanceModel.getOutput()` provides output metadata in the corresponding model.
- The media type decides whether to display that information and in what structure.

Do not assume every media type serializes output metadata into the same JSON fields.

### 9.1. HAL and HAL-FORMS

Basic HAL focuses on links and embedded resources. A regular HAL link does not by itself fully describe the request body or response schema of every operation.

HAL-FORMS adds the ability to describe operation templates. A template can contain:

- HTTP method.
- Target URI.
- Input content type.
- Title.
- List of properties sent by the client.

Template properties are mainly built from input payload metadata. Therefore, output metadata is not a list of fields for clients to fill into a form.

HAL-FORMS template example:

~~~json
{
  "_templates": {
    "updateOrder": {
      "method": "put",
      "properties": [
        {
          "name": "shippingAddress",
          "required": true
        },
        {
          "name": "note",
          "required": false
        }
      ]
    }
  }
}
~~~

The properties in the template describe the request sent by the client. Declaring `withOutput(OrderRepresentation.class)` does not turn response fields into form input properties.

Output metadata remains part of the generic affordance model. A specialized media type or integration can use it to describe responses. If clients need a public and independently verifiable response schema, provide appropriate contract documentation such as JSON Schema or corresponding API docs.

### 9.2. Output Metadata Does Not Replace produces and Accept

`withOutput(...)` declares the output payload model type. It does not declare the HTTP media type that the server will send.

Distinguish:

| Mechanism | Role |
|---|---|
| `withOutput(OrderRepresentation.class)` | Describes the output payload type |
| `@RequestMapping(produces = ...)` | Declares media types the endpoint can return |
| `Accept` | Client requests a response media type |
| `withInputMediaType(...)` | Declares the input payload media type |
| Response `Content-Type` | Actual media type of the response |

There is no `withOutputMediaType(...)` method on `ConfigurableAffordance`. If you need to control response media types, configure content negotiation and HTTP mappings accordingly.

## 10. Do Not Confuse Output Metadata with Validation

Output metadata describes the payload for an affordance. It does not automatically:

- Generate the response body.
- Convert domain objects into DTOs.
- Validate whether the actual response conforms to a schema.
- Replace Bean Validation.
- Grant access permissions to data fields.
- Guarantee the endpoint always returns the right status code.
- Advertise all HTTP response headers.

For example, if you declare:

~~~java
.withOutput(OrderRepresentation.class)
~~~

but the controller actually returns `PaymentRepresentation`, the advertised metadata no longer matches the actual contract.

To avoid drift:

1. Use the response DTO as the source for output declarations.
2. Avoid raw types or wildcards when a concrete type can be declared.
3. Update output metadata when the response contract changes.
4. Test both affordance metadata and actual response bodies.
5. Check permissions before including data fields in representations.

## 11. Testing Output Payload Metadata

Tests should verify that output metadata is properly attached to the affordance and reflects the expected response type.

Example creating an affordance manually:

~~~java
@Test
void registersOutputPayloadType() {
    Link link = Affordances.of(Link.of("/orders/42"))
        .afford(HttpMethod.GET)
        .withOutput(OrderRepresentation.class)
        .withName("getOrder")
        .toLink();

    assertThat(link.getAffordances()).hasSize(1);

    Affordance affordance = link.getAffordances().get(0);
    AffordanceModel model =
        affordance.getRequiredAffordanceModel(MediaTypes.HAL_FORMS_JSON);

    assertThat(model.getOutput().getType())
        .isEqualTo(OrderRepresentation.class);
}
~~~

This example assumes the application has registered HAL-FORMS support so the corresponding affordance model exists.

Minimal configuration for a test context using Spring MVC:

~~~java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class TestHypermediaConfiguration {
}
~~~

With Spring Boot, this configuration can be loaded into the test context via `@Import(TestHypermediaConfiguration.class)` or by using the application's existing hypermedia configuration.

Common imports:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Affordance;
import org.springframework.hateoas.AffordanceModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.http.HttpMethod;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;
~~~

### 11.1. Testing Generic Output Types

If the output is a list:

~~~java
@Test
void preservesGenericOutputType() {
    ResolvableType outputType = ResolvableType.forClassWithGenerics(
        List.class,
        OrderSummary.class
    );

    Link link = Affordances.of(Link.of("/orders"))
        .afford(HttpMethod.GET)
        .withOutput(outputType)
        .toLink();

    AffordanceModel model = link.getAffordances().get(0)
        .getRequiredAffordanceModel(MediaTypes.HAL_FORMS_JSON);

    assertThat(model.getOutput().getType()).isEqualTo(List.class);
}
~~~

This example checks the raw class of the payload. For applications needing to verify full generic arguments, also check metadata or contract tests of the media type in use. Do not check only `List.class` and conclude that element type information was preserved accurately.

### 11.2. Testing Output Metadata and Response Bodies Separately

A contract test via MockMvc can verify the actual response:

~~~java
mvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$.status").value("CONFIRMED"))
    .andExpect(jsonPath("$.total").value(1250000));
~~~

Affordance tests verify the operation description. HTTP tests verify the actual response. The two tests protect two different parts of the API contract.

If the output type is inferred from a controller method, include tests verifying that the controller method still returns the right representation type after refactoring.

## 12. Common Mistakes When Declaring Output Metadata

| Mistake | Consequence | Fix |
|---|---|---|
| Using the input type as the output type when both sides differ | Clients misunderstand the response | Declare `withInput` and `withOutput` separately |
| Not declaring output for operations with a response body | Affordance lacks result information | Use `withOutput(...)` or let the controller method supply a concrete type |
| Using a raw generic type | Loses element type information | Use `ResolvableType` |
| Using a JPA entity as the output model | Metadata does not match the public DTO | Use the response representation |
| Treating output metadata as the response body | Expecting metadata to auto-generate data | Controller must still return the actual payload |
| Treating output metadata as schema validation | Invalid data can still be returned | Use validation and contract tests |
| Using `withInputAndOutput` when the two types differ | Incorrect request/response contract | Declare both sides independently |
| Thinking HAL-FORMS output metadata is form fields | Clients may submit wrong fields | Distinguish input properties from the output model |
| Thinking `withOutput` declares Content-Type | Broken content negotiation | Use produces, Accept, and converter configuration |
| Not updating metadata when changing the response DTO | Affordance describes a stale contract | Keep code and tests synchronized |

## 13. Workflow for Designing Output Payload Metadata

When building an affordance with a response body, follow these steps:

1. Identify the operation and HTTP method.
2. Identify the endpoint's actual response body.
3. Choose the public DTO or representation as the output type.
4. If the affordance is inferred from a controller method, declare a concrete return type.
5. If creating manually, use `withOutput(Class<?>)`.
6. If the payload has generic types, use `withOutput(ResolvableType)`.
7. If input and output differ, declare `withInput(...)` and `withOutput(...)` separately.
8. Use `withInputAndOutput(...)` only when the exact same type is genuinely used on both sides.
9. Identify the media types to support and how they represent affordances.
10. Test output metadata and the response body as two separate parts of the contract.
11. Update metadata and contract tests whenever the response representation changes.

## 14. Conclusion

Output payload metadata describes the data type an affordance is expected to return. Spring HATEOAS provides `withOutput(Class<?>)`, `withOutput(ResolvableType)`, and `withOutput(PayloadMetadata)` to declare that information. When requests and responses have different types, declare input and output separately; use `withInputAndOutput(...)` only when the same type is used on both sides.

`AffordanceModel.PayloadMetadata` provides the payload type and stream of property metadata for media types to interpret. `AffordanceModel.getOutput()` gives access to the corresponding model's output information. Output metadata is not the response body, does not validate data on its own, and does not replace content negotiation. When metadata accurately reflects public DTOs, is tested alongside real responses, and is updated with contract changes, affordances help clients better understand the results of operations offered by the API.

## References

- [Spring HATEOAS Reference — Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances): creating affordances from controller methods and manually.
- [Spring HATEOAS API — ConfigurableAffordance](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/ConfigurableAffordance.html): `withOutput`, `withInput`, `withInputAndOutput` overloads, and affordance configuration.
- [Spring HATEOAS API — AffordanceModel.PayloadMetadata](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/AffordanceModel.PayloadMetadata.html): payload type and property metadata stream.
- [Spring HATEOAS API — AffordanceModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/AffordanceModel.html): `getOutput()` and components of the affordance model.
- [Spring HATEOAS Reference — HAL-FORMS metadata](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms.metadata): how HAL-FORMS describes templates and input properties.
