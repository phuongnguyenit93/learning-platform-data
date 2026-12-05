# ResponseEntity with Models

In Spring MVC, a controller can directly return a representation model object such as `EntityModel<OrderResponse>` or `CollectionModel<OrderModel>`. Spring uses the registered `HttpMessageConverter`s to write the body in the format requested by the client. When the controller also needs to decide the HTTP status, add headers such as `Location` or `ETag`, or return a body conditionally based on the business outcome, `ResponseEntity<T>` is the appropriate choice.

With Spring HATEOAS, return types commonly take the form `ResponseEntity<EntityModel<T>>`, `ResponseEntity<CollectionModel<T>>`, or `ResponseEntity<PagedModel<T>>`. `ResponseEntity` manages the HTTP response parts—status, headers, and body; the representation model inside the body manages the business content along with hypermedia links. These two layers complement each other: one controls HTTP, and the other describes the resource.

In the SPRING_HATEOAS module, integrating `ResponseEntity` enables controllers to return representations with links following proper HTTP semantics. This lesson focuses on return type structure, returning a single resource and a collection, creating a new resource with `201 Created` status and a `Location` header, handling non-existent resources, choosing statuses for update/delete operations, content negotiation, and testing responses.

After this lesson, you will be able to:

- Distinguish `ResponseEntity<T>` from the representation model `EntityModel<T>`.
- Choose appropriate return types for items, collections, and paged collections.
- Combine status, headers, and HATEOAS body in the same response.
- Return `201 Created` with `Location` and a self link after creating a resource.
- Use `ResponseEntity.of(Optional<T>)` to map the presence or absence of a resource.
- Choose `200`, `202`, `204`, and `404` according to operation results.
- Use `produces`, `Accept`, and Content-Type when returning HAL.
- Test status, headers, and links using MockMvc.

## What roles do ResponseEntity and representation models play?

`ResponseEntity<T>` is Spring's HTTP response type. It allows the controller to control three parts:

1. **Status code:** e.g., 200, 201, 202, 204, or 404.
2. **Response headers:** e.g., Location, ETag, Cache-Control, or Vary.
3. **Body:** the object serialized as the HTTP representation.

`EntityModel<T>`, `CollectionModel<T>`, and `PagedModel<T>` are Spring HATEOAS representation types. They hold content and links, and can be serialized into HAL JSON or any configured hypermedia media type.

When combining both:

~~~java
ResponseEntity<EntityModel<OrderResponse>>
ResponseEntity<CollectionModel<EntityModel<OrderResponse>>>
ResponseEntity<PagedModel<EntityModel<OrderResponse>>>
~~~

`ResponseEntity` does not automatically add links to the body. The controller or assembler must construct the representation model and attach links before placing the model inside `ResponseEntity`.

### Distinguishing from HttpEntity and @ResponseBody

`@ResponseBody` instructs Spring to write the return value to the response body; the default status is typically 200, and headers can be configured via annotations or other mechanisms. `HttpEntity<T>` carries a body along with headers but does not carry an explicit status. `ResponseEntity<T>` extends `HttpEntity<T>` and adds a status code, making it suitable when the business outcome determines the status or headers.

| Return mechanism | Body | Headers | Status |
| --- | --- | --- | --- |
| `@ResponseBody T` | Yes | Not directly in the return type | Default or via annotation |
| `HttpEntity<T>` | Yes | Yes | Framework default |
| `ResponseEntity<T>` | Present or empty | Yes | Explicitly specifiable |

### Comparing return types

| Return type | Role | When to use |
| --- | --- | --- |
| `EntityModel<T>` | One content object with links | Returning a single resource |
| `CollectionModel<T>` | A collection with collection-level links | Returning a list |
| `PagedModel<T>` | Collection with page metadata and navigation links | Returning paginated results |
| `ResponseEntity<T>` | Status, headers, and body | Need HTTP response control |
| `ResponseEntity<EntityModel<T>>` | HTTP response containing an item representation | Need status/headers and HATEOAS links for a resource |

If an endpoint always returns `200 OK` and needs no dynamic headers, the controller can return `EntityModel<T>` directly. If an endpoint needs to return `201 Created`, `404 Not Found`, or outcome-specific headers, `ResponseEntity` makes the HTTP contract explicit.

### How does Spring MVC process ResponseEntity?

Spring MVC receives `ResponseEntity` from the controller, applies the status and headers to the HTTP response, and then writes the body using the matching `HttpMessageConverter`. When the body is a representation model and the client requests `application/hal+json`, the Spring HATEOAS configuration serializes the content along with links into HAL JSON.

For example:

~~~java
@GetMapping(value = "/orders/{id}", produces = MediaTypes.HAL_JSON_VALUE)
ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable Long id) {
    EntityModel<OrderResponse> model = assembler.toModel(orderService.get(id));
    return ResponseEntity.ok(model);
}
~~~

`ResponseEntity.ok(model)` sets status 200 with the representation model as the body. Spring MVC performs body serialization; the controller does not need to convert the model into a JSON string manually.

## Returning a resource with ResponseEntity<EntityModel<T>>

For an endpoint reading a single resource, the body is typically `EntityModel<T>`. The assembler converts the domain object into a DTO and attaches the self link along with appropriate relations.

Example assembler:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
            order.id(),
            order.orderNumber(),
            order.status().name());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
    }
}
~~~

The controller can return the response as follows:

~~~java
@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable Long id) {
    Order order = orderService.get(id);
    EntityModel<OrderResponse> model = assembler.toModel(order);

    return ResponseEntity.ok(model);
}
~~~

This example assumes the service returns a valid order and the assembler is injected. If the service does not find the order, that outcome must be translated into 404 rather than letting an unhandled error become 500.

### Handling non-existent resources

If the service returns `Optional<Order>`, you can map the Optional to an Optional representation and use `ResponseEntity.of`:

~~~java
@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable Long id) {
    return ResponseEntity.of(
        orderService.findById(id).map(assembler::toModel));
}
~~~

`ResponseEntity.of(Optional<T>)` returns `200 OK` with a body when the Optional has a value and `404 Not Found` with an empty body when the Optional is empty. This API has been available since Spring Framework 5.1.

If an error body matching a custom schema is required, handle it with an exception handler or construct an error response according to the API contract. `ResponseEntity.of` only handles a simple 200/404 choice; it does not automatically generate detailed error information.

You can write explicit branches if you need to add headers or logging:

~~~java
Optional<Order> result = orderService.findById(id);

if (result.isEmpty()) {
    return ResponseEntity.notFound().build();
}

EntityModel<OrderResponse> model = assembler.toModel(result.get());
return ResponseEntity.ok(model);
~~~

## Creating a new resource: 201 Created, Location, and self link

When a client sends a POST to create a resource, the response typically uses `201 Created`. The `Location` header indicates the URI of the newly created resource. The body can contain the representation model of that resource, including the self link and other relations the client can use.

Example request:

~~~http
POST /orders
Content-Type: application/json
Accept: application/hal+json

{
  "productId": 900,
  "quantity": 2
}
~~~

Controller:

~~~java
import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping(
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<EntityModel<OrderResponse>> create(
        @Valid @RequestBody CreateOrderRequest request) {

    Order created = orderService.create(request);
    EntityModel<OrderResponse> model = assembler.toModel(created);

    URI location = URI.create(model.getRequiredLink("self").getHref());

    return ResponseEntity.created(location)
        .contentType(MediaTypes.HAL_JSON)
        .body(model);
}
~~~

The example assumes the assembler always adds the `self` relation and the service returns the saved resource with its generated ID. `ResponseEntity.created(location)` produces status 201 and the `Location` header. `body(model)` places the representation model into the response body.

### How do Location and self link differ?

Both values usually point to the same URI, yet they serve roles at two different layers:

| Component | Where it lives | Meaning |
| --- | --- | --- |
| `Location` | HTTP response header | Indicates the URI of the newly created resource |
| `self` | Hypermedia links in the body | Tells the client the link identifying the current representation |

An HTTP client can read `Location` even without parsing the body. A HATEOAS client can read the `self` link in the representation and continue navigating. Keeping the two URIs consistent makes the contract clear and avoids conflicting identifiers.

If you do not want to rely on the assembler to retrieve the self link, you can build the URI from the controller mapping:

~~~java
URI location = linkTo(methodOn(OrderController.class)
    .one(created.id())).toUri();
~~~

`WebMvcLinkBuilder` builds the URI from the controller mapping and current request, avoiding hardcoded paths. If using this approach, ensure the assembler still produces a self link with the same target.

### When to use 202 Accepted?

If POST only accepts work for asynchronous processing, the business resource might not yet be created when the response is sent. In that case, `202 Accepted` may be more appropriate than `201 Created`. The body should describe the running operation or job, including a link for the client to check status:

~~~java
return ResponseEntity.accepted()
    .body(operationAssembler.toModel(operation));
~~~

Do not return 201 if the resource specified in `Location` has not actually been created according to the endpoint's semantics.

## Returning collections and paged collections

For collections, the body is usually `CollectionModel<T>` or `CollectionModel<EntityModel<T>>`. `ResponseEntity` lets you attach HTTP-level status and headers without altering the collection representation structure.

~~~java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<CollectionModel<EntityModel<OrderResponse>>> all() {
    CollectionModel<EntityModel<OrderResponse>> model =
        assembler.toCollectionModel(orderService.findAll());

    return ResponseEntity.ok(model);
}
~~~

A collection model can be empty and still be a valid response. If the collection has no elements, the server typically returns `200 OK` with an empty collection and a self link rather than returning 404.

For paginated results:

~~~java
@GetMapping(value = "/search", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<PagedModel<EntityModel<OrderResponse>>> search(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.search(pageable);
    PagedModel<EntityModel<OrderResponse>> model =
        pagedAssembler.toModel(page, assembler);

    return ResponseEntity.ok(model);
}
~~~

`PagedResourcesAssembler` generates page metadata and navigation links based on the request and the `Page` result. Here, `ResponseEntity` simply wraps the entire paged representation with status 200. It does not replace pagination functionality or generate page links on its own.

### Choosing the body model by response shape

| Data from service | Representation model | ResponseEntity type |
| --- | --- | --- |
| Single order | `EntityModel<OrderResponse>` | `ResponseEntity<EntityModel<OrderResponse>>` |
| List of orders with item links | `CollectionModel<EntityModel<OrderResponse>>` | `ResponseEntity<CollectionModel<EntityModel<OrderResponse>>>` |
| Page of orders with item links | `PagedModel<EntityModel<OrderResponse>>` | `ResponseEntity<PagedModel<EntityModel<OrderResponse>>>` |

Keeping concrete generic types helps readers understand the body and helps the compiler catch mismatched model assignments. Avoid using raw types or `ResponseEntity<Object>` if the endpoint has a stable success body type.

## Choosing status codes by operation outcome

`ResponseEntity` provides static builders that express statuses clearly:

| Builder | Status | Common scenario |
| --- | --- | --- |
| `ResponseEntity.ok(body)` | 200 OK | Reading or updating and returning a representation |
| `ResponseEntity.created(uri)` | 201 Created | Creating a new resource, with Location |
| `ResponseEntity.accepted()` | 202 Accepted | Accepted for asynchronous processing |
| `ResponseEntity.noContent()` | 204 No Content | Operation succeeded, no body returned |
| `ResponseEntity.notFound()` | 404 Not Found | Target resource does not exist |
| `ResponseEntity.badRequest()` | 400 Bad Request | Invalid request when handled manually |
| `ResponseEntity.status(status)` | Custom status | Contract requires another status |

Examples for update and delete:

~~~java
@PutMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<EntityModel<OrderResponse>> update(
        @PathVariable Long id,
        @Valid @RequestBody UpdateOrderRequest request) {

    return orderService.update(id, request)
        .map(assembler::toModel)
        .map(ResponseEntity::ok)
        .orElseGet(() -> ResponseEntity.notFound().build());
}

@DeleteMapping("/{id}")
public ResponseEntity<Void> delete(@PathVariable Long id) {
    boolean deleted = orderService.delete(id);

    return deleted
        ? ResponseEntity.noContent().build()
        : ResponseEntity.notFound().build();
}
~~~

The example assumes the service returns an Optional on update and a boolean on delete. If PUT returns the updated representation, `200 OK` with the model is appropriate. If DELETE succeeds and does not need to return a representation, `204 No Content` is the standard choice.

Do not send a body with status 204. Once `noContent().build()` is chosen, the response has no representation body; the client can reload the collection or resource via existing links if UI synchronization is needed.

## Adding response headers alongside a HATEOAS body

In addition to status and body, `ResponseEntity.BodyBuilder` supports adding headers:

- `header(name, values...)` adds custom headers.
- `contentType(mediaType)` sets Content-Type.
- `eTag(value)` sets ETag.
- `lastModified(value)` sets Last-Modified.
- `cacheControl(value)` sets Cache-Control.
- `varyBy(headers...)` declares request headers that affect the response.

Example HAL response with ETag and cache policy:

~~~java
import java.time.Duration;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;

@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable Long id) {
    Order order = orderService.get(id);
    EntityModel<OrderResponse> model = assembler.toModel(order);

    return ResponseEntity.ok()
        .eTag(order.versionTag())
        .cacheControl(CacheControl.maxAge(Duration.ofMinutes(1)).cachePrivate())
        .varyBy(HttpHeaders.ACCEPT)
        .body(model);
}
~~~

This example assumes `versionTag()` returns a version value suitable for ETag and the order can be cached privately per user. `Vary: Accept` is helpful when the same URI can return multiple media types depending on the Accept header; caches will know the representation varies by that header.

Do not apply a public cache policy to representations containing personal data or permission-restricted data if a shared cache could leak content. Choose Cache-Control based on data sensitivity and mutability.

### Avoid manually serializing the body

Do not do the following:

~~~java
String json = objectMapper.writeValueAsString(model);
return ResponseEntity.ok(json);
~~~

This turns the body into a String and can cause Spring to treat it as plain text, preventing Content-Type and the hypermedia converter from being selected by model type. Return the model directly:

~~~java
return ResponseEntity.ok(model);
~~~

Let Spring MVC and its message converters handle serialization.

## Content negotiation for ResponseEntity containing a model

`ResponseEntity` does not decide the hypermedia media type. The media type is determined via converter configuration, controller mappings, and request headers.

Example endpoint exposing only HAL JSON:

~~~java
@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable Long id) {
    // Build and return model.
}
~~~

Client request:

~~~http
GET /orders/42
Accept: application/hal+json
~~~

Response looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

If the controller declares `produces = application/hal+json`, a client requesting an incompatible media type may receive `406 Not Acceptable`. If the endpoint supports multiple representations, declare the corresponding media types and let Spring pick the right converter.

Content-Type can be set explicitly on the builder:

~~~java
return ResponseEntity.ok()
    .contentType(MediaTypes.HAL_JSON)
    .body(model);
~~~

Only set it explicitly when the contract requires fixing the media type. Avoid setting a Content-Type that does not match the body or the media types declared by the endpoint.

## Error handling and error representations

Error responses also need consistent status codes and bodies. You can use `@RestControllerAdvice` to map exceptions to HTTP responses. With Spring Framework's Problem Details support, `ProblemDetail` can represent errors in a standard format.

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(OrderNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            exception.getMessage());

        problem.setTitle("Order not found");
        return ResponseEntity.of(problem).build();
    }
}
~~~

This example uses the `ResponseEntity.of(ProblemDetail)` overload introduced in Spring Framework 6.0; the response status is taken from the ProblemDetail. If your application runs an older Spring Framework version, use `ResponseEntity.status(problem.getStatus()).body(problem)` or exception handling appropriate for that version.

This overload creates a builder that already holds ProblemDetail as its body, so call `build()` to create `ResponseEntity<ProblemDetail>`; do not call `body(problem)` again.

Problem Details is an HTTP-level error representation. It does not automatically become an `EntityModel` and does not automatically contain HATEOAS links. If the API wants errors to also include hypermedia links, design a dedicated error representation or enrich the model per the published contract.

Do not mix a success body of type `EntityModel<OrderResponse>` and an error body of type `ProblemDetail` into an overly broad return type without documentation. Use a dedicated exception handler so success endpoints keep clear generic types.

## Testing ResponseEntity and HATEOAS models with MockMvc

Tests need to verify three parts: status code, HTTP headers, and representation body. A test checking only `200 OK` is not enough to confirm the response has the right media type or hypermedia links.

### Testing resource creation

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderResponseEntityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void createsOrderAndReturnsLocationAndHalModel() throws Exception {
        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaTypes.HAL_JSON)
                .content("""
                    {
                      "productId": 900,
                      "quantity": 2
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
~~~

This test assumes a valid request, that the service saves the order, and that the assembler adds a self link. If the endpoint returns status 201, verify that `Location` points to the same resource as the self link.

### Testing non-existent resources

~~~java
@Test
void returnsNotFoundWhenOrderDoesNotExist() throws Exception {
    mockMvc.perform(get("/orders/{id}", 999999L)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isNotFound());
}
~~~

This test assumes the ID does not exist and the controller converts an empty Optional into 404. You can additionally assert an empty response body or Problem Details depending on the error contract.

### Testing collections and 204

~~~java
@Test
void returnsHalCollection() throws Exception {
    mockMvc.perform(get("/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists());
}

@Test
void deleteReturnsNoContent() throws Exception {
    mockMvc.perform(delete("/orders/{id}", 42L))
        .andExpect(status().isNoContent())
        .andExpect(content().string(""));
}
~~~

The example assumes the collection endpoint adds a self link and order 42 exists for deletion. For the DELETE test, do not send a HAL Accept header if the 204 response has no representation body.

Cases worth testing:

1. GET item returns 200 with EntityModel and self link.
2. GET non-existent item returns 404.
3. POST creation returns 201, Location, and body model.
4. Location and self link point to the same resource.
5. GET collection returns CollectionModel and collection-level links.
6. GET search returns PagedModel with page metadata and navigation links.
7. PUT returns 200 with model or 204 with no body per contract.
8. Successful DELETE returns 204 and an empty body.
9. Response has Content-Type compatible with Accept.
10. Unsupported Accept receives 406 when mapping restricts via produces.
11. ETag, Cache-Control, and Vary have expected values if used by the endpoint.
12. Error handler returns the status and error representation published in the contract.

## Common mistakes

**Confusing ResponseEntity with EntityModel.** ResponseEntity manages status/headers/body; EntityModel manages content and links. When both are needed, use ResponseEntity<EntityModel<T>>.

**Returning plain DTOs when clients need hypermedia.** DTOs do not automatically include links. Convert DTOs/domain objects into representation models using an assembler.

**Returning 200 when creating a new resource.** If the operation created a resource, 201 Created with Location usually describes the outcome more accurately.

**Setting Location while forgetting the self link.** HTTP clients get Location, but HATEOAS clients need the self relation in the body to navigate via the representation.

**Location and self link pointing to two different URIs.** Build them from the same controller mapping or derive Location from the model's self link.

**Using 204 while still returning a body.** 204 No Content has no representation body. If a model must be returned after the operation, use an appropriate status such as 200.

**Manually serializing the model to a JSON String.** Return the model directly so Spring HATEOAS converters handle media types and links.

**Setting a Content-Type that does not match the body.** Use produces and Accept for negotiation; only set contentType explicitly when necessary.

**Using ResponseEntity<Object> for every endpoint.** Keep concrete generic types so the contract stays clear and mismatched body assignments are caught early.

**Treating ResponseEntity.of(Optional) as a complete error handler.** It only maps present/empty Optional to 200/404. Errors needing details should be handled by a dedicated error contract.

**Assuming ResponseEntity automatically generates affordances or links.** Links must be added to the representation model by the assembler or controller before returning the response.

## Conclusion

`ResponseEntity<T>` enables Spring MVC to control HTTP status, headers, and body in a single return type. When working with Spring HATEOAS, place the representation model inside the body: `EntityModel<T>` for a single resource, `CollectionModel<T>` for a collection, and `PagedModel<T>` for a paginated collection. Spring MVC uses configured message converters to serialize the body according to the media type requested by the client.

For resource creation operations, return `201 Created` along with `Location` and a body containing a self link. For queries that may not find a resource, `ResponseEntity.of(Optional<T>)` expresses 200 or 404 concisely. For operations returning no body, use 204; for collections or paged results, let the assembler generate links and metadata before wrapping in ResponseEntity. Test status codes, headers, Content-Type, and links to ensure a consistent HTTP and hypermedia contract.

References:

- [Spring HATEOAS Reference — Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models).
- [Spring HATEOAS Reference — Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder.mvc).
- [Spring Framework Reference — ResponseEntity](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html).
- [Spring Framework API — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html).
