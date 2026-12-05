# Accept header

In HTTP, the **Accept** header tells the server which media types the client can handle for the response and their corresponding priorities. With Spring HATEOAS, clients can use this header to request a HAL JSON (`application/hal+json`) or HAL-FORMS (`application/prs.hal-forms+json`) representation. Spring MVC/WebFlux combines controller mappings, content negotiation, and message converters to select the appropriate response format.

Accept only describes the format the client wants to receive. It does not automatically turn a plain DTO into hypermedia. For a response to include `_links`, `_embedded`, or `_templates`, the application must return an appropriate representation model and enable serializer configuration for the corresponding media type.

## How do Accept and Content-Type differ?

These two headers often appear together but serve different purposes:

| Header | Direction | Meaning |
| --- | --- | --- |
| Accept | Request → Response | Client requests the server to return one or more media types it can handle |
| Content-Type | Request body or Response body | Describes the format of the content being sent |

Example of a client sending JSON to create an order and wanting HAL JSON in return:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": "6d2b8e4a-2a10-4d10-a5d3-9b9f5e3a2002",
  "deliveryAddress": "12 Nguyen Hue"
}
~~~

`Content-Type: application/json` describes the request body. `Accept: application/hal+json` requests the response in HAL JSON format. If resource creation succeeds, the server may return `201 Created`, a `Location` header, and a HAL body containing `_links.self`.

If the request body sends XML while the endpoint only accepts JSON, the server may return `415 Unsupported Media Type`. If the request has `Accept: application/xml` while the endpoint can only produce HAL JSON, the server may return `406 Not Acceptable`. These two errors pertain to two different negotiation directions.

## Accept syntax and q-values

Accept can contain one or more media ranges separated by commas. Each option can include a `q` parameter to indicate preference from 0 to 1. The default value of `q` is 1; higher `q` means higher priority for that media type. `q=0` means the client does not accept that media type.

Example:

~~~http
Accept: application/prs.hal-forms+json;q=1.0, application/hal+json;q=0.8, application/json;q=0.5
~~~

The client prefers HAL-FORMS first, then HAL JSON, and finally plain JSON. The server can only choose a representation that the endpoint and message converters actually support; `q`-values cannot make an unconfigured format available.

Some common media ranges:

| Accept value | Meaning |
| --- | --- |
| application/hal+json | Accepts HAL JSON |
| application/prs.hal-forms+json | Accepts HAL-FORMS JSON |
| application/json | Accepts plain JSON |
| application/* | Accepts media types in the application group |
| */* | Accepts any media type |

`application/json` and `application/hal+json` are two distinct media types even though both use JSON syntax. Spring Boot configures Spring HATEOAS by default so that an `Accept: application/json` request receives HAL JSON; if that behavior is disabled or a different configuration is used, clients needing HAL structure should explicitly request `application/hal+json` instead of assuming `application/json` will return `_links` and `_embedded`.

A client can send multiple specific types together to declare fallbacks. With wildcards, the server still needs to select a format with a matching converter. Do not rely on `*/*` assuming the server will always return HAL; send a specific media type when the client depends on hypermedia structure.

If `Accept` is omitted from a request, HTTP treats the client as placing no media type restriction and able to accept any format. The actual format still depends on mapping, content negotiation configuration, and server priority order.

## Common media types in Spring HATEOAS

Spring HATEOAS defines media type constants in the `org.springframework.hateoas.MediaTypes` package. Key values:

| Spring HATEOAS constant | Media type | Usage |
| --- | --- | --- |
| MediaTypes.HAL_JSON | application/hal+json | HAL JSON representation with _links and _embedded |
| MediaTypes.HAL_FORMS_JSON | application/prs.hal-forms+json | Extended HAL with _templates describing affordances/forms |
| MediaTypes.ALPS_JSON | application/alps+json | Semantic profile descriptions using ALPS |
| MediaTypes.COLLECTION_JSON | application/vnd.collection+json | Collection+JSON format when enabled by the application |
| MediaTypes.UBER_JSON | application/vnd.amundsen-uber+json | UBER format when enabled by the application |

Not every application needs all of these formats. Choose media types according to the API contract and client capabilities. A HAL-only API can advertise only `application/hal+json`; an API needing clients to discover interactive forms can additionally advertise HAL-FORMS.

You can use constants `MediaTypes.HAL_JSON_VALUE` and `MediaTypes.HAL_FORMS_JSON_VALUE` in the `produces` annotation attribute, which requires a media type string. In code that matches or passes a `MediaType`, use the constants without the `_VALUE` suffix.

Special note for Spring Boot: under default Spring HATEOAS auto-configuration, requests with `Accept: application/json` return `application/hal+json`. You can disable this behavior with the property `spring.hateoas.use-hal-as-default-json-media-type=false`. Thus, `application/json` and `application/hal+json` remain two distinct media types in HTTP, while the actual outcome for `application/json` also depends on Spring Boot configuration. If a client explicitly requires a HAL contract, `application/hal+json` remains the clearest choice.

## How does Spring perform content negotiation?

When receiving a request, Spring handles representation selection through a general sequence of steps:

1. Read `Accept` from the request.
2. Determine the media types the controller mapping can produce, such as via the `produces` attribute.
3. Find a message converter capable of writing the return value type to an accepted media type.
4. Select a matching format based on media range, priority, and converter capability.
5. Write the response body and corresponding `Content-Type`.

With Spring HATEOAS, the HAL message converter knows how to serialize `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel` into HAL structure. The HAL-FORMS converter can additionally represent affordances under `_templates` when the representation has appropriate interaction metadata.

Content negotiation does not automatically generate links or affordances. If a controller returns a plain DTO, merely sending `Accept: application/hal+json` is not enough to get `_links`. The controller or assembler must return a hypermedia model and attach the necessary links.

## Declaring produces on controllers

The `produces` attribute limits the media types an endpoint declares it can return. Example of an order endpoint supporting both HAL JSON and HAL-FORMS:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(
        value = "/{id}",
        produces = {
            MediaTypes.HAL_JSON_VALUE,
            MediaTypes.HAL_FORMS_JSON_VALUE
        }
    )
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }
}
~~~

The example assumes the assembler creates an `EntityModel<OrderRepresentation>` and attaches a self link. When the client sends `Accept: application/hal+json`, the server chooses HAL JSON; when the client sends `Accept: application/prs.hal-forms+json`, the server can choose HAL-FORMS if the application has configured the corresponding converter and the model has affordances to represent.

If an endpoint only declares `produces = MediaTypes.HAL_JSON_VALUE`, a request asking for HAL-FORMS does not match that mapping and may receive `406 Not Acceptable`. Explicitly list the media types actually supported. Do not add a media type to `produces` if the application lacks a message converter able to write the return type in that format.

## Enabling HAL and HAL-FORMS support

With Spring Boot and Spring MVC, `spring-boot-starter-hateoas` provides Spring HATEOAS integration and auto-configuration for common hypermedia components. This starter is intended for Spring MVC and should not be combined with Spring WebFlux. For WebFlux, use `spring-boot-starter-webflux` together with the `org.springframework.hateoas:spring-hateoas` dependency directly. Check your Spring Boot version and existing configuration before manually registering message converters.

In Spring configurations without auto-configuration, hypermedia support can be enabled with `@EnableHypermediaSupport`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = {
    HypermediaType.HAL,
    HypermediaType.HAL_FORMS
})
class HypermediaConfiguration {
}
~~~

If the application only uses HAL JSON, you can enable only `HypermediaType.HAL`. When HAL-FORMS is desired, enable the corresponding type and ensure affordances are attached to links. Specific configuration may vary across Spring HATEOAS and Spring Boot versions; avoid combining duplicate converter configurations.

## Requesting HAL JSON with Accept

Client requesting HAL JSON:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
~~~

Example request using curl:

~~~bash
curl -i \
  -H "Accept: application/hal+json" \
  http://localhost:8080/orders/42
~~~

The response may look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "a7c1f4d2-55a1-4e51-93a2-88a12d1e1001",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "http://localhost:8080/orders/a7c1f4d2-55a1-4e51-93a2-88a12d1e1001"
    }
  }
}
~~~

`Content-Type` in the response indicates that the server actually chose HAL JSON. Clients should inspect this header when relying on `_links` or `_embedded`, rather than relying solely on the body having JSON syntax.

## Requesting HAL-FORMS with Accept

Clients needing to discover forms and affordances can request:

~~~http
GET /orders HTTP/1.1
Accept: application/prs.hal-forms+json
~~~

If the response has a link with an attached POST affordance to create an order, HAL-FORMS can represent the template in `_templates`:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    }
  },
  "_templates": {
    "create": {
      "method": "post",
      "contentType": "application/json",
      "properties": [
        {
          "name": "customerId",
          "required": true
        },
        {
          "name": "note"
        }
      ]
    }
  }
}
~~~

Accept only requests the HAL-FORMS format. `_templates` only appears when the model has exposed affordances and serialization configuration supports it. If there are no affordances, the response may still be HAL-FORMS without interactive templates.

## Fallbacks and priority order

Clients can request multiple media types to support servers with different capabilities:

~~~http
Accept: application/prs.hal-forms+json;q=1.0, application/hal+json;q=0.9
~~~

If the server supports HAL-FORMS, the client prefers that format. If the endpoint only produces HAL JSON, the server can select HAL JSON since it is still in the accepted list. If no format matches, the server returns a 406 error.

Do not assume every server always picks the media type with the highest `q` regardless of configuration. Mappings, converters, and the application's content negotiation rules still constrain the selection. Test the `Accept` combinations that clients actually send.

Some cases:

| Request Accept | Endpoint supports | Expected outcome |
| --- | --- | --- |
| application/hal+json | HAL JSON | Returns HAL JSON |
| application/prs.hal-forms+json | HAL-FORMS | Returns HAL-FORMS |
| HAL-FORMS preferred, HAL JSON fallback | HAL JSON only | Can select HAL JSON |
| application/xml | HAL JSON and HAL-FORMS only | 406 Not Acceptable |
| */* | Multiple formats | Server chooses default/appropriate format per configuration |

## 406 Not Acceptable and 415 Unsupported Media Type

These two errors are often confused when debugging:

- **406 Not Acceptable:** the client requested a response media type that the endpoint/converter cannot provide. Check `Accept`, `produces`, and message converters.
- **415 Unsupported Media Type:** the request body uses a media type that the endpoint does not accept. Check `Content-Type` and the `consumes` attribute.

Example of a POST endpoint that accepts only JSON and returns HAL JSON:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.net.URI;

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
ResponseEntity<EntityModel<OrderRepresentation>> create(
        @RequestBody CreateOrderRequest request) {
    Order created = orderService.create(request);
    EntityModel<OrderRepresentation> body = assembler.toModel(created);
    URI location = linkTo(methodOn(OrderController.class)
        .one(created.getId())).toUri();
    return ResponseEntity.created(location).body(body);
}
~~~

If the client sends an XML body, the server may return 415 because `consumes` only allows JSON. If the client sends a JSON body while setting `Accept: application/xml`, the server may return 406 because an XML response is not declared by the endpoint.

## Testing the Accept header with MockMvc

MockMvc can verify that Spring selects the right representation and `Content-Type`:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMediaTypeTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsHalJsonWhenRequested() throws Exception {
        mockMvc.perform(get("/orders/{id}", EXISTING_ORDER_ID)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
~~~

`EXISTING_ORDER_ID` is a fixture ID loaded in the test. This test confirms the response is HAL JSON and has a self link. A similar test can be written with `MediaTypes.HAL_FORMS_JSON`, checking `Content-Type` and `_templates` when the controller exposes affordances.

Testing an unsupported `Accept` case:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(get("/orders/{id}", EXISTING_ORDER_ID)
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
~~~

The snippet assumes the endpoint only declares HAL JSON and HAL-FORMS, with no XML converter. If the application also supports XML or wildcard mappings, the outcome will depend on actual configuration.

## Testing with WebTestClient for WebFlux

For WebFlux controllers, use `WebTestClient` to verify negotiation on the reactive stack:

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveOrderMediaTypeTests {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void returnsHalWhenRequested() {
        webTestClient.get()
            .uri("/orders/{id}", EXISTING_ORDER_ID)
            .accept(MediaTypes.HAL_JSON)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
            .expectBody()
                .jsonPath("$._links.self.href").exists();
    }
}
~~~

The example assumes the test fixture has the corresponding order and the application is configured with HAL for WebFlux. Use MockMvc for Spring MVC and WebTestClient for WebFlux so tests exercise the application's actual infrastructure.

## Accept, caching, and the Vary header

If the same URI can return either HAL JSON or HAL-FORMS depending on `Accept`, intermediate caches need to know which request header the response depends on. The **Vary: Accept** header notifies caches that the chosen representation may vary by `Accept`. If a cache fails to distinguish `Accept`, a client could mistakenly receive a format cached from a prior request.

Check the application's cache/CDN configuration and response headers. If an endpoint negotiates multiple formats, ensure the cache key or `Vary` header reflects `Accept`. Do not cache a HAL-FORMS representation and serve it to a client that only accepts HAL JSON.

## Media type design principles

- **Declare supported formats accurately:** `produces` must match converters and actual representations.
- **Use specific Accept headers:** clients relying on hypermedia should explicitly request HAL/HAL-FORMS media types.
- **Distinguish request and response:** use `Content-Type` for the incoming body, `Accept` for the desired response.
- **Preserve representation semantics:** HAL JSON for links/embedded resources; HAL-FORMS adds interactive templates when affordances exist.
- **Do not rely on wildcards when needing a specific structure:** `*/*` gives the server authority to choose the format.
- **Test fallbacks and errors:** cover q-values, unsupported media types, 406, and 415.
- **Protect caches:** use `Vary: Accept` when responses vary by Accept.
- **Do not treat media types as the sole versioning mechanism:** if the contract structure changes incompatibly, a dedicated versioning and compatibility strategy is needed.

The Accept header is a key input to content negotiation in Spring HATEOAS. When clients request the right media type, controllers declare `produces` clearly, the application configures matching converters, and tests verify both `Content-Type` and HAL structure, parties can exchange appropriate representations without confusing plain JSON, HAL JSON, and HAL-FORMS.

## References

- [Spring HATEOAS – Media types](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring Boot – Spring HATEOAS auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [Spring Framework – HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html)
- [RFC 9110 – Accept](https://www.rfc-editor.org/rfc/rfc9110.html#name-accept)
- [Spring HATEOAS – MediaTypes API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
