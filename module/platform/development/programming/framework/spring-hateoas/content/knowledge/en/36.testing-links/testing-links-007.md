# Testing affordances

Affordances describe the operations a client can perform in the context of a resource. In Spring HATEOAS, affordances are attached to links and can describe the HTTP method, target URI, input data type, output data type, and field metadata. When a representation is serialized using an affordance-capable media type such as HAL-FORMS, clients can discover operations and construct requests without guessing endpoint structures.

Testing affordances requires verifying two things. First, whether the representation publishes the right operations and the right metadata that clients need. Second, whether the endpoint actually executes those operations under the same validation, access permission, and business state rules. A properly serialized template does not prove the server will accept the request; conversely, a working endpoint with a wrong affordance can cause clients to send invalid requests.

This lesson demonstrates how to test affordances across layers: business conditions for emitting affordances, link metadata, HAL-FORMS serialization, content negotiation, actual requests, and unavailable-action cases. Examples use an order API with a cancellation-request operation, though the workflow applies equally to updates, approvals, payments, or other operations.

After this lesson, you will be able to:

- Explain affordances and why they must be tested as part of the API contract.
- Distinguish ordinary link testing from affordance testing.
- Create affordances from Spring MVC controller methods using afford(...) and andAffordance(...).
- Configure HAL-FORMS and inspect _templates.
- Verify a template's method, target, content type, and properties.
- Verify metadata inferred from data types and Bean Validation.
- Test conditional affordances based on resource state.
- Test the no-affordance branch and the returned media type.
- Send requests based on an affordance and verify the actual outcome.
- Distinguish advisory metadata from server-side validation and authorization.
- Write resilient contract tests using MockMvc and JSONPath.

## 1. What is an affordance and what should we test?

An ordinary link tells the client it can navigate to a resource. An affordance adds a description of the operations that can be performed in the context of that link.

For example, an order representation has a self link. Depending on the order's state, that link may carry additional affordances:

- GET: read the order.
- PUT: replace updatable fields.
- PATCH: partial update.
- POST to a sub-endpoint: request order cancellation.

Spring HATEOAS lets you attach multiple affordances to a link. When the serialized media type supports affordances, general metadata is translated into that media type's specific format.

### 1.1. Link tests vs. affordance tests

| Link testing | Affordance testing |
|---|---|
| Verifies relation and href | Verifies operations attached to a link |
| Checks whether the URI points to the right target resource | Checks the operation's HTTP method and target |
| Can use HAL JSON | Requires a media type capable of representing affordances to test templates |
| Does not describe the request body | Verifies input properties and content type |
| Tests navigation | Tests workflow execution capability |

For example, the following test only proves that the self link exists:

~~~java
.andExpect(jsonPath("$._links.self.href").exists());
~~~

It does not prove that a POST cancellation affordance is published, nor that the client knows which reason field to send.

### 1.2. Recommended testing layers

An affordance test suite should include at least these layers:

1. Business conditions: in which resource states is the operation advertised?
2. Model/link: is the affordance attached to the right link and the right controller method?
3. Serialization: does the media type represent the right method, target, and input metadata?
4. Content negotiation: are HAL and HAL-FORMS returned properly according to the request?
5. Workflow: does the server handle requests following the affordance properly?
6. Rejection: does the server reject invalid or unauthorized operations?

Avoid testing only the JSON template. Clients ultimately interact with the endpoint, so tests must cover both metadata and behavior.

## 2. Preparing the example: order cancellation request affordance

Suppose the API has an order resource:

~~~text
GET  /orders/{id}
POST /orders/{id}/cancellations
~~~

An order in the PENDING state allows customers to request cancellation. A SHIPPED order no longer permits that operation.

The cancellation request accepts a reason:

~~~java
public record CancellationRequest(

    @NotNull
    @NotBlank
    @Size(max = 300)
    String reason
) {}
~~~

Imports:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
~~~

@NotNull helps describe a required field in HAL-FORMS metadata. @NotBlank and @Size are used to validate the actual payload on the server. Spring HATEOAS can use validation annotations to produce appropriate metadata, but clients must still send valid data and the server must still run validation.

The application needs a Bean Validation provider, usually included via the spring-boot-starter-validation dependency, so validation annotations are enforced when the controller receives requests.

The order read representation can be:

~~~java
public record OrderRepresentation(
    UUID id,
    String status
) {}
~~~

Import:

~~~java
import java.util.UUID;
~~~

In this example, services and repositories are application components. What needs testing is the decision to advertise the affordance, the template contents, and the behavior of the cancellation endpoint.

## 3. Attaching affordances to links with Spring HATEOAS

Spring HATEOAS lets you build links from controller mappings with WebMvcLinkBuilder and attach affordances pointing to the action-handling methods.

Example controller:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final CancellationService cancellationService;

    OrderController(
            OrderService orderService,
            CancellationService cancellationService) {
        this.orderService = orderService;
        this.cancellationService = cancellationService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {

        Order order = orderService.findById(id);

        Link self = linkTo(
            methodOn(OrderController.class).one(id)
        ).withSelfRel();

        if (order.canBeCancelled()) {
            self = self.andAffordance(
                afford(
                    methodOn(OrderController.class)
                        .requestCancellation(id, null)
                )
            );
        }

        OrderRepresentation representation =
            new OrderRepresentation(
                order.getId(),
                order.getStatus().name()
            );

        return EntityModel.of(representation, self);
    }

    @PostMapping(
        value = "/{id}/cancellations",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<?> requestCancellation(
            @PathVariable UUID id,
            @Valid @RequestBody CancellationRequest request) {

        if (!orderService.canBeCancelled(id)) {
            return ResponseEntity.status(HttpStatus.CONFLICT).build();
        }

        cancellationService.request(id, request.reason());
        return ResponseEntity.accepted().build();
    }
}
~~~

Relevant imports:

~~~java
import jakarta.validation.Valid;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

Key points:

- linkTo(methodOn(...)) builds the self link from the controller mapping.
- afford(methodOn(...)) describes the POST method mapped by requestCancellation(...).
- andAffordance(...) attaches that operation to the self link.
- The order.canBeCancelled() condition decides whether the affordance is published in the current representation.
- The endpoint still re-checks state when receiving a request.

Do not use affordances as a substitute for business logic. An order's state can change after the client reads the representation, so the server must always re-verify before executing the operation.

## 4. Enabling HAL-FORMS to inspect templates

HAL JSON describes links in _links. HAL-FORMS extends HAL with _templates to represent operations and input fields.

Spring HATEOAS configuration:

~~~java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
~~~

Clients request HAL-FORMS with the header:

~~~http
GET /orders/42
Accept: application/prs.hal-forms+json
~~~

When the cancellation affordance is published, the response can include:

~~~json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "http://localhost:8080/orders/42"
    }
  },
  "_templates": {
    "default": {
      "method": "post",
      "target": "http://localhost:8080/orders/42/cancellations",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "required": true,
          "type": "text"
        }
      ]
    }
  }
}
~~~

Attributes to verify:

| Attribute | Meaning | Evidence to assert |
|---|---|---|
| method | HTTP method on submit | post |
| target | URI receiving the request | Cancellation path |
| contentType | Media type of the request body | application/json |
| properties | Fields the client submits | Contains the reason field |
| required | Whether the field is mandatory | true per metadata |
| type | Input type hint | text |

target is only rendered when the affordance's target differs from the link it is attached to. In this example, the self link points to the order while the affordance points to the cancellation endpoint, so target is emitted.

When there is only one template, HAL-FORMS uses the name default. When multiple affordances exist, template names can be derived from method names or configured explicitly on the affordance. Tests should verify the exact template name emitted by the real API.

## 5. Testing HAL-FORMS with MockMvc

MockMvc sends requests through Spring MVC and checks status, headers, and JSON bodies without starting an external HTTP server.

A test class can look like this:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAffordanceTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderTestFixture fixture;

    UUID pendingOrderId;
    UUID shippedOrderId;

    @BeforeEach
    void setUp() {
        pendingOrderId = fixture.createPendingOrder();
        shippedOrderId = fixture.createShippedOrder();
    }
}
~~~

Imports:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

OrderTestFixture is a test-suite helper: each method creates and saves an order in the corresponding state and returns its ID. Replace the helper name and data seeding with your application's actual fixture.

### 5.1. Testing the affordance when the operation is permitted

For a PENDING order:

~~~java
@Test
void publishesCancellationAffordanceForPendingOrder() throws Exception {

    mvc.perform(get("/orders/{id}", pendingOrderId)
            .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_FORMS_JSON
        ))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._templates.default.method").value("post"))
        .andExpect(jsonPath("$._templates.default.target")
            .value(containsString("/orders/" + pendingOrderId + "/cancellations")))
        .andExpect(jsonPath("$._templates.default.contentType")
            .value("application/json"))
        .andExpect(jsonPath("$._templates.default.properties[0].name")
            .value("reason"))
        .andExpect(jsonPath("$._templates.default.properties[0].required")
            .value(true));
}
~~~

Additional import:

~~~java
import static org.hamcrest.Matchers.containsString;
~~~

This test protects key parts of the contract:

- The self link remains present.
- The template uses POST.
- The target points to the current order's cancellation endpoint.
- The request body uses the JSON media type.
- The client knows the reason field must be sent.
- Metadata indicates that this field is required.

Do not merely check that _templates exists. A template could exist while pointing to the wrong endpoint, using the wrong method, or missing input properties.

### 5.2. Testing that the affordance is absent when the operation is unavailable

For a SHIPPED order:

~~~java
@Test
void doesNotPublishCancellationAffordanceForShippedOrder()
        throws Exception {

    mvc.perform(get("/orders/{id}", shippedOrderId)
            .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._templates").doesNotExist());
}
~~~

There is a Spring HATEOAS detail to keep in mind: HalFormsHttpMessageConverter checks whether the representation has any templates. If no templates are registered, the converter may fall back to application/hal+json for the response media type instead of returning an empty HAL-FORMS document.

Therefore, to test the no-affordance branch thoroughly, verify Content-Type as well:

~~~java
mvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._templates").doesNotExist());
~~~

This fallback behavior belongs to Spring HATEOAS's HAL-FORMS converter. If your application uses a custom message converter or custom media type configuration, verify your application's actual response.

### 5.3. Testing HAL JSON and HAL-FORMS separately

A client can request HAL JSON instead of HAL-FORMS:

~~~java
@Test
void returnsRegularHalWhenClientRequestsHalJson() throws Exception {

    mvc.perform(get("/orders/{id}", pendingOrderId)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._templates").doesNotExist());
}
~~~

HAL JSON and HAL-FORMS are two distinct media types. Do not write tests assuming affordances always appear in _templates regardless of the Accept header.

### 5.4. Avoiding tests coupled to host or property order

URIs generated from a request may be relative or absolute depending on configuration. When you do not need to verify scheme or host, assert the path portion using containsString or an appropriate matcher.

Similarly, if an input model has multiple properties, do not assume property order is always part of the contract. You can use a JSONPath filter by property name to locate the right entry instead of relying on array indexes.

## 6. Testing input property metadata

Spring HATEOAS can infer HAL-FORMS metadata from types and annotations on the input model. Common metadata mappings include:

| Annotation or data type | Inferred metadata |
|---|---|
| @NotNull | required: true |
| @Size(min, max) | min and max |
| @Email | type: email |
| @Pattern | regex |
| String | type: text |
| LocalDate | type: date |

Verify the metadata serialized by your actual Spring HATEOAS version and configuration. Not every validation annotation from every library is translated into HAL-FORMS metadata.

Example test for an email field:

~~~java
.andExpect(jsonPath(
    "$._templates.default.properties[?(@.name == 'email')].type[0]"
).value("email"));
~~~

If the property is required:

~~~java
.andExpect(jsonPath(
    "$._templates.default.properties[?(@.name == 'email')].required[0]"
).value(true));
~~~

This test catches regressions when an input model or annotation is modified and the template no longer accurately describes what clients must send.

### 6.1. Testing contentType from the consumes mapping

If the controller declares:

~~~java
@PostMapping(
    value = "/{id}/cancellations",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
~~~

HAL-FORMS can include the corresponding contentType in the template. If the mapping changes to another media type, contract tests should detect that change.

Do not test only the POST method while ignoring content type. A client might build a valid body but send the wrong media type, resulting in 415 Unsupported Media Type.

### 6.2. Testing template target

If an affordance is attached to the self link while the operation submits to a different endpoint, HAL-FORMS can emit target.

Target tests catch mistakes such as:

- Missing or wrong ID.
- URI pointing back to the self resource instead of the action endpoint.
- Controller mapping changed without updating the affordance.
- Link constructed manually and drifting from the real mapping.

Using controller methods with methodOn(...) and afford(...) reduces URI duplication in code; response tests must still verify the final target.

## 7. Testing real requests following the affordance

Metadata is only a description for clients. Send requests to the endpoint and verify that the server enforces the rules properly.

Example client request following the template:

~~~http
POST /orders/42/cancellations
Content-Type: application/json

{
  "reason": "Customer requested cancellation"
}
~~~

MockMvc test:

~~~java
@Test
void acceptsCancellationForPendingOrder() throws Exception {

    mvc.perform(post("/orders/{id}/cancellations", pendingOrderId)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "reason": "Customer requested cancellation"
                }
                """))
        .andExpect(status().isAccepted());
}
~~~

Additional imports:

~~~java
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
~~~

This test verifies that the endpoint accepts the method and payload described by the published affordance.

### 7.1. Testing that the server rejects operations no longer valid

Suppose the order transitions to SHIPPED after the client received the representation. The client can still send a POST using the previously saved URI.

The server must inspect the current state and reject it:

~~~java
@Test
void rejectsCancellationWhenOrderIsAlreadyShipped() throws Exception {

    mvc.perform(post("/orders/{id}/cancellations", shippedOrderId)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "reason": "Customer requested cancellation"
                }
                """))
        .andExpect(status().isConflict());
}
~~~

This confirms that an affordance does not grant permanent permission to execute an action. It only describes what was possible at the moment the representation was built.

### 7.2. Testing request body validation

HAL-FORMS may describe the reason field as required, yet the server must still validate the incoming payload:

~~~java
@Test
void rejectsCancellationWithoutReason() throws Exception {

    mvc.perform(post("/orders/{id}/cancellations", pendingOrderId)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "reason": ""
                }
                """))
        .andExpect(status().isBadRequest());
}
~~~

If the API uses Problem Details or a custom validation status code, adjust expectations to match the published error contract. What matters is that the server never accepts invalid data just because the client followed a template.

### 7.3. Testing authorization independently

An affordance may be omitted for users lacking permissions. Nevertheless, the endpoint must still protect direct requests.

Write two tests:

- An unauthorized user reading the resource does not see the affordance.
- An unauthorized user sending a direct POST still receives the appropriate authorization error.

For example, if the contract uses 403 Forbidden:

~~~java
mvc.perform(post("/orders/{id}/cancellations", pendingOrderId)
        .with(user("viewer").roles("READ_ONLY"))
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "reason": "Customer requested cancellation"
            }
            """))
    .andExpect(status().isForbidden());
~~~

Import:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
~~~

Security configuration and roles in the example must match your application. Never treat hiding an affordance as the sole proof that an operation is protected.

## 8. Testing affordances with multiple operations

A resource can advertise multiple affordances on the same link, such as PUT and PATCH. Each template must be verified independently.

Spring HATEOAS allows:

~~~java
Link self = linkTo(
    methodOn(EmployeeController.class).findOne(id)
).withSelfRel()
 .andAffordance(
    afford(methodOn(EmployeeController.class).update(null, id))
 )
 .andAffordance(
    afford(methodOn(EmployeeController.class).partiallyUpdate(null, id))
 );
~~~

When serialized by HAL-FORMS, the representation can contain multiple templates. Template names are derived from the referenced methods when multiple operations exist; when there is only one template, the name default is used.

Test reviews should verify:

- The PUT template has method put.
- The PATCH template has method patch.
- Each template has the right target.
- Input properties and required rules match each operation.
- PATCH is not validated like a full PUT.
- Templates do not collide in name or overwrite each other unintentionally.

Example:

~~~java
.andExpect(jsonPath("$._templates.update.method").value("put"))
.andExpect(jsonPath("$._templates.partiallyUpdate.method").value("patch"));
~~~

Template names in the example assume the controller methods are named update and partiallyUpdate. Verify the actual serialized names before locking down JSONPath expressions in tests.

## 9. Testing manually constructed affordances

In some cases, the API has no matching controller method from which to infer metadata. Spring HATEOAS supports building affordances manually using Affordances.

Example:

~~~java
Link search = Affordances.of(
        Link.of("/orders", IanaLinkRelations.SEARCH))
    .afford(HttpMethod.GET)
    .withOutput(OrderSearchResult.class)
    .addParameters(
        QueryParameter.optional("status"),
        QueryParameter.optional("createdAfter")
    )
    .withName("searchOrders")
    .toLink();
~~~

Imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;
~~~

When testing manually built affordances, there is no controller mapping acting as an automatic source of truth. Therefore, verify:

- The declared method matches the real endpoint.
- Query parameters are supported by the endpoint.
- The output type matches the response.
- The affordance name is stable.
- The target URI is managed centrally.

In particular, write an integration test that sends a request to the described endpoint. If you only assert on the constructed affordance object without testing the HTTP response, tests can miss mismatches between metadata and the endpoint.

## 10. Reviewing errors and affordance contract changes

Affordances are part of the contract that clients may depend on. The following changes must be reviewed carefully:

| Change | Potential impact |
|---|---|
| Changing method from POST to PUT | Clients send requests with the wrong method |
| Changing target URI | Clients cannot submit the operation |
| Removing an input property | Older clients still send that field |
| Changing required from false to true | Older requests may be rejected |
| Changing content type | Clients need to serialize the body differently |
| Renaming a template | Clients or tests relying on the name may break |
| Removing an affordance | Clients can no longer discover the workflow |
| Advertising an affordance in an invalid state | Clients guided to execute the action get rejected |

When changing an affordance, update contract tests to reflect the new contract. If a change breaks older clients, establish a versioning strategy or transition period.

### 10.1. Avoid testing overly fragile serialization details

A good test should focus on what clients need to rely on:

- HTTP method.
- Target.
- Input property names and important constraints.
- Content type.
- Presence or absence of the operation based on state.

Avoid asserting JSON key ordering, whitespace, field ordering when not part of the contract, or fixed test-environment hosts. Those details cause tests to fail when environment settings change even though API semantics remain unchanged.

### 10.2. Testing affordances across multiple points in time

When state can change concurrently, tests should cover two points in time:

1. GET the representation while the operation is available.
2. POST after state has changed so the operation is no longer valid.

This simulates a common race condition: the client received a valid form, but server state changed before submission. The server must reject the operation with an appropriate status code and perform no side effects.

## 11. Common pitfalls when testing affordances

| Pitfall | Consequence | Fix |
|---|---|---|
| Checking only the self link | Fails to verify the operation | Inspect _templates and metadata |
| Checking only that _templates exists | Template may have the wrong method or target | Assert method, target, and inputs |
| Testing only HAL JSON | Cannot verify HAL-FORMS templates | Send Accept HAL-FORMS |
| Assuming the response is always HAL-FORMS | Misses fallback when no template exists | Assert the actual Content-Type |
| Testing templates without calling the endpoint | Metadata is right while execution is broken | Send integration test requests |
| Treating required as server validation | Invalid payloads can still be accepted | Test Bean Validation at the endpoint |
| Treating affordances as authorization | Direct endpoint calls can bypass UI checks | Test permissions on real requests |
| Testing only valid states | Fails to catch affordances advertised incorrectly | Test invalid states too |
| Hardcoding hosts in JSONPath | Tests fail in other environments | Assert path or use a matcher |
| Depending on property order | Tests break when models change | Look up properties by name |
| Using the default template name in all cases | Tests fail when multiple affordances exist | Verify the actual template name |

## 12. Affordance testing workflow in a project

When adding or modifying an affordance, you can follow this workflow:

1. Identify the workflow and business states that permit the operation.
2. Identify the controller method, HTTP method, target, and request model.
3. Attach the affordance to the appropriate link using afford(...) and andAffordance(...).
4. Enable an affordance-capable media type such as HAL-FORMS.
5. Create fixtures for permitted and non-permitted operation states.
6. Use MockMvc GET with Accept: application/prs.hal-forms+json.
7. Assert method, target, content type, and input properties inside _templates.
8. Test the response when no affordance is available and verify Content-Type fallback.
9. Send requests following the template to confirm the endpoint executes properly.
10. Test validation, authorization, and state changes after the client reads the representation.
11. Add contract tests covering future affordance changes.
12. Evaluate compatibility if templates or semantics are already consumed by clients.

## 13. Conclusion

Testing affordances requires verifying both the published metadata and the actual HTTP behavior. With Spring HATEOAS, affordances can be derived from controller methods or built manually, then rendered into an appropriate representation by a supporting media type. HAL-FORMS provides _templates so clients can discover the method, target, content type, and input properties.

A complete test suite must cover permitted states, non-permitted states, HAL-FORMS serialization, fallback to HAL when no templates exist, real request execution, validation, and authorization. Affordances help clients understand a resource's capabilities at the time a representation is received; the server must still re-verify every condition when a request arrives. Testing both sides protects the hypermedia contract and prevents situations where clients see an action advertised but cannot execute it properly.

## References

- [Spring HATEOAS Reference — Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances): creating affordances from controller methods and the manual builder API.
- [Spring HATEOAS Reference — HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms): configuring HAL-FORMS, template metadata, and input properties.
- [Spring HATEOAS API — Affordances](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/Affordances.html): API for manually creating affordances.
- [Spring HATEOAS API — HalFormsHttpMessageConverter](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/forms/HalFormsHttpMessageConverter.html): how the converter checks templates and media type fallback.
- [Spring Framework — MockMvc Expectations](https://docs.spring.io/spring/reference/testing/mockmvc/hamcrest/expectations.html): verifying responses and hypermedia links using JSONPath.



