# MVC Content Negotiation

Content negotiation is the mechanism by which a client and server agree on the format of the representation exchanged over HTTP. In Spring MVC, a client typically sends an `Accept` header to request the desired media type; Spring selects the matching controller mapping and `HttpMessageConverter` to write the response. With Spring HATEOAS, this mechanism determines whether a representation model is serialized as HAL, HAL-FORMS, or another format.

For example, the same order can be returned as HAL JSON (`application/hal+json`) so the client navigates via `_links`, or HAL-FORMS (`application/prs.hal-forms+json`) so the client can also read `_templates` describing operations. Media type selection must remain consistent across `Accept`, `produces`, hypermedia configuration, and the converters registered in the application.

## Two headers to distinguish

`Accept` and `Content-Type` are often confused because both contain a media type, yet they describe opposite directions:

| Header | Direction | Meaning | Example |
|---|---|---|---|
| `Accept` | Client to server | What format the client wants to receive in the response | `application/hal+json` |
| `Content-Type` | Client body to server or server response | What format the current body is encoded in | `application/json` |

Example GET request without a body:

```http
GET /api/orders/ORD-2048 HTTP/1.1
Accept: application/hal+json
```

The server may respond:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "ORD-2048",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/api/orders/ORD-2048" }
  }
}
```

For a PUT request with a JSON body, the client sends both headers:

```http
PUT /api/orders/ORD-2048 HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "note": "Deliver in the morning"
}
```

`Content-Type` specifies how to read the request body; `Accept` specifies what format the client wants for the response. The server can read JSON and return HAL JSON within the same request.

## How does Spring MVC choose a media type?

By default, Spring MVC uses the `Accept` header to determine the media type requested by the client. The process can be visualized as follows:

```mermaid
flowchart TD
    A[Client sends request] --> B[Read Accept and Content-Type]
    B --> C[RequestMapping selects handler by path, method, consumes, produces]
    C --> D[Controller returns DTO or RepresentationModel]
    D --> E[HttpMessageConverter finds compatible converter]
    E --> F[Jackson/HAL module serializes body]
    F --> G[Response with matching Content-Type]
```

Each component plays a specific role:

- `Accept` participates in selecting the representation the client wants to receive.
- `produces` restricts the media types a handler can return.
- The request's `Content-Type` is matched against `consumes` when the handler accepts a body.
- `HttpMessageConverter` reads request bodies or writes response bodies according to media type and Java type.
- Hypermedia configuration registers Jackson modules and converters to serialize representation models into supported formats.

If the client sends multiple media types in `Accept`, it can include quality values (`q`) to express preference:

```http
Accept: application/prs.hal-forms+json;q=1.0, application/hal+json;q=0.8, application/json;q=0.5
```

The server selects a compatible format based on mappings and converter capabilities. If no format is acceptable, Spring MVC may return `406 Not Acceptable`.

## Declaring media types with produces

`produces` declares the response formats a controller method can generate. Spring MVC uses this condition to match against `Accept`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }
}
```

Here, the handler only accepts requests whose `Accept` is compatible with `application/hal+json`. Spring HATEOAS transforms `EntityModel<OrderResponse>` into HAL JSON through the hypermedia-aware message converter.

You can declare multiple media types in a single mapping if the same handler and representation can serve those formats:

```java
@GetMapping(
        value = "/{id}",
        produces = {
                MediaTypes.HAL_JSON_VALUE,
                MediaTypes.HAL_FORMS_JSON_VALUE
        }
)
public EntityModel<OrderResponse> one(@PathVariable UUID id) {
    return assembler.toModel(service.findRequired(id));
}
```

Only declare multiple `produces` values when the application has registered support for all corresponding media types. If responses need to differ significantly—for instance, one format includes `_templates` and another does not—consider separate handlers for each representation to keep the contract easier to control.

## Declaring consumes for request bodies

`consumes` restricts the media type of the body sent by the client. It does not determine the response format; the response format is still negotiated via `Accept` and `produces`.

```java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PutMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<EntityModel<OrderResponse>> update(
        @PathVariable UUID id,
        @Valid @RequestBody UpdateOrderRequest request
) {
    Order updated = service.update(id, request);
    return ResponseEntity.ok(assembler.toModel(updated));
}
```

In this example, the server only accepts JSON request bodies. After updating successfully, the server returns a HAL JSON representation. If a client sends XML in `Content-Type`, the request does not satisfy `consumes` and Spring MVC returns `415 Unsupported Media Type`.

If `consumes` is omitted, Spring still scans registered `HttpMessageConverter`s to find one capable of reading the body. Declaring `consumes` is helpful when the API wants to strictly constrain its input contract.

## Common media types with Spring HATEOAS

Spring HATEOAS provides media type constants in `MediaTypes`, avoiding repeated string literals:

| Media type | Spring HATEOAS constant | Purpose |
|---|---|---|
| `application/hal+json` | `MediaTypes.HAL_JSON` / `HAL_JSON_VALUE` | HAL JSON with `_links` and `_embedded` |
| `application/prs.hal-forms+json` | `MediaTypes.HAL_FORMS_JSON` / `HAL_FORMS_JSON_VALUE` | HAL-FORMS with `_templates` describing actions |
| `application/alps+json` | `MediaTypes.ALPS_JSON` / `ALPS_JSON_VALUE` | ALPS profile describing semantics and descriptors |
| `application/vnd.collection+json` | `MediaTypes.COLLECTION_JSON` / `COLLECTION_JSON_VALUE` | Collection+JSON |
| `application/vnd.amundsen-uber+json` | `MediaTypes.UBER_JSON` / `UBER_JSON_VALUE` | UBER hypermedia format |

With the core Spring HATEOAS module, HAL and HAL-FORMS are the two most common formats. Only include a media type in `produces` if the application actually has hypermedia mappings and converters supporting it.

## Enabling hypermedia support for Spring MVC

Spring HATEOAS must register Jackson modules and corresponding converters to serialize `EntityModel`, `CollectionModel`, and subclasses of `RepresentationModel` into the selected media type.

### Spring Boot applications

With Spring Boot MVC, add the starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
}
```

Spring Boot auto-configures most of the Spring HATEOAS infrastructure. Auto-configuration registers the appropriate `JsonMapper` and required beans, so Boot applications generally do not need `@EnableHypermediaSupport`.

Boot has a special default behavior: requests accepting `application/json` may receive an `application/hal+json` response. This makes standard JSON clients compatible with the hypermedia API without explicitly sending the HAL media type. This alias can be disabled via configuration:

```yaml
spring:
  hateoas:
    use-hal-as-default-json-media-type: false
```

Once disabled, `application/json` and `application/hal+json` are clearly separated. This is useful when the API genuinely intends to serve plain JSON DTOs alongside HAL.

Do not add `@EnableHypermediaSupport` just to "turn on HATEOAS" in a Boot application already using auto-configuration. Enabling the annotation switches the application to manual hypermedia configuration, and Boot's default `JsonMapper` customizations will no longer apply automatically.

### Self-managed Spring MVC configuration

If not using Spring Boot auto-configuration, you can enable one or more hypermedia formats for Web MVC:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.support.WebStack;

@Configuration
@EnableHypermediaSupport(
        type = { HypermediaType.HAL, HypermediaType.HAL_FORMS },
        stacks = WebStack.WEBMVC
)
public class HypermediaMvcConfiguration {
}
```

`type` takes an array of `HypermediaType`, allowing HAL and HAL-FORMS to be enabled simultaneously. `stacks = WebStack.WEBMVC` restricts the configuration to Spring MVC; this is useful if the application also uses some WebFlux components for clients without wanting hypermedia automatically enabled for that stack.

The annotation registers the Jackson modules and infrastructure needed to render representation models. When using Spring Boot, choose either auto-configuration or deliberate manual control, avoiding overlapping declarations.

## Serving HAL and HAL-FORMS at the same URI

A resource can be represented as HAL or HAL-FORMS. HAL focuses on links and embedded resources; HAL-FORMS adds templates describing methods and inputs. You can use two handlers at the same path with different `produces` values so each media type has a clear representation:

```java
@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public EntityModel<EmployeeResponse> oneAsHal(@PathVariable UUID id) {
    return assembler.toModel(service.findRequired(id));
}

@GetMapping(value = "/{id}", produces = MediaTypes.HAL_FORMS_JSON_VALUE)
public EntityModel<EmployeeResponse> oneAsHalForms(@PathVariable UUID id) {
    return assembler.toModel(service.findRequired(id));
}
```

The assembler can attach a PUT affordance to the self link. With HAL JSON, the client receives links; with HAL-FORMS, the converter can additionally render `_templates` based on the affordances. The controller does not need to build JSON templates manually.

The client selects the representation via `Accept`:

```http
GET /api/employees/42 HTTP/1.1
Accept: application/hal+json
```

or:

```http
GET /api/employees/42 HTTP/1.1
Accept: application/prs.hal-forms+json
```

If the application only enables HAL without HAL-FORMS, the second request has no compatible converter and may receive `406 Not Acceptable`. Declaring `produces` alone does not register a converter for that media type.

## Distinguishing HAL and plain JSON in the same API

Some APIs must maintain plain JSON endpoints for legacy clients while simultaneously offering HAL for navigation-capable clients. With Spring Boot, first disable the default behavior mapping `application/json` to HAL:

```yaml
spring:
  hateoas:
    use-hal-as-default-json-media-type: false
```

Then you can declare two handlers on the same URL, one returning a JSON DTO and the other returning an `EntityModel`:

```java
@GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
public OrderResponse oneAsJson(@PathVariable UUID id) {
    return service.findRequired(id).toResponse();
}

@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public EntityModel<OrderResponse> oneAsHal(@PathVariable UUID id) {
    return assembler.toModel(service.findRequired(id));
}
```

When the client sends `Accept: application/json`, Spring selects the JSON handler; when the client sends `Accept: application/hal+json`, Spring selects the HAL handler. Both representations need separate contracts and independent tests. Only maintain both formats when there is a real compatibility or integration need, because each format increases the number of contracts the development team must protect.

## Configuring ContentNegotiationConfigurer

Spring MVC defaults to `Accept`. If legacy systems need to select the media type via a query parameter, mappings can be registered through `WebMvcConfigurer`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.web.servlet.config.annotation.ContentNegotiationConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebContentNegotiationConfiguration implements WebMvcConfigurer {

    @Override
    public void configureContentNegotiation(ContentNegotiationConfigurer configurer) {
        configurer
                .favorParameter(true)
                .parameterName("format")
                .mediaType("hal", MediaTypes.HAL_JSON)
                .mediaType("json", MediaType.APPLICATION_JSON);
    }
}
```

Clients can then call `/api/orders/ORD-2048?format=hal` or `?format=json`. The query parameter strategy requires corresponding media type mappings. If this strategy is enabled, define a clear precedence between query parameters and `Accept` so clients do not send conflicting choices.

For new APIs, prefer the standard HTTP `Accept` header. Avoid using path extensions like `/orders/42.json` as a primary strategy; Spring Framework recommends query parameters if URL-based content negotiation is strictly necessary, due to security concerns and ambiguity when inferring media types from path extensions.

## Errors 406 and 415

These two errors correspond to two different media type directions:

| Status | Cause | Example |
|---|---|---|
| `406 Not Acceptable` | The server cannot produce a response matching the client's `Accept` | Endpoint only `produces = application/hal+json`, client requests `application/xml` |
| `415 Unsupported Media Type` | The server cannot read the request body per its `Content-Type` or the body does not match `consumes` | Endpoint `consumes = application/json`, client sends XML |

When encountering 406, check `produces`, `Accept`, hypermedia support, and response-writing converters. When encountering 415, check `Content-Type`, `consumes`, and request-reading converters. Do not resolve either error by changing headers at random; identify which side of the exchange is incompatible.

## Testing Content Negotiation with MockMvc

MockMvc helps verify the selected handler, status, and actual `Content-Type`. Example HAL test:

```java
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
class OrderContentNegotiationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsHalWhenClientAcceptsHalJson() throws Exception {
        mockMvc.perform(get("/api/orders/ORD-2048")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

Testing 406 when requesting a media type unsupported by the endpoint:

The following 406 and 415 test snippets are additions to the `OrderContentNegotiationTest` class above.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(get("/api/orders/ORD-2048")
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
```

Testing 415 when sending an invalid `Content-Type` to a JSON-only endpoint:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(put("/api/orders/ORD-2048")
        .contentType(MediaType.APPLICATION_XML)
        .accept(MediaTypes.HAL_JSON)
        .content("<order><note>Deliver in the morning</note></order>"))
    .andExpect(status().isUnsupportedMediaType());
```

If the application uses Spring Boot's default `application/json` to HAL alias, test that behavior:

```java
mockMvc.perform(get("/api/orders/ORD-2048")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
```

If `spring.hateoas.use-hal-as-default-json-media-type=false` is set, the final assertions must reflect the plain JSON representation exposed by the API. Do not share one test across two opposing configurations.

For endpoints supporting HAL-FORMS, add the corresponding test:

```java
mockMvc.perform(get("/api/employees/42")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._templates").exists());
```

The test requires affordances to actually be attached to the model; enabling the HAL-FORMS converter alone does not generate templates if the controller or assembler does not expose operations.

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `Content-Type` to select response format | Client sends the header for the wrong purpose | Use `Accept` and `produces` for responses |
| Using `Accept` to describe the request body | Server does not know how the body is encoded | Use `Content-Type` and `consumes` |
| Only declaring `produces` and expecting a converter automatically | May receive 406 when hypermedia support is missing | Enable the corresponding Spring HATEOAS media type/converter |
| Enabling only HAL while requesting HAL-FORMS | No compatible converter available | Enable `HypermediaType.HAL_FORMS` and verify affordances |
| Declaring `produces` too broadly | Handler may be selected for a format it cannot serialize properly | Declare only genuinely supported media types |
| Not understanding Boot's default JSON alias | Clients sending `Accept: application/json` unexpectedly receive HAL | Keep the default intentionally or set the property to `false` |
| Adding `@EnableHypermediaSupport` into Boot arbitrarily | Interferes with auto-configuration and mapper customizations | Prefer Boot auto-configuration unless manual control is required |
| Using path extensions to select media types | Ambiguous URLs and security risks | Use `Accept`; if URL-based is required, prefer query parameters |
| Not testing 406/415 | Integration bugs surface only in real client environments | Write MockMvc tests for both media type directions |

## Implementation workflow

1. Choose the media types the API will expose, such as HAL or HAL-FORMS.
2. Enable hypermedia support for Spring MVC via Spring Boot auto-configuration or explicit configuration.
3. Use `produces` to declare response media types on each handler.
4. Use `consumes` to restrict request body media types when needed.
5. Verify the `Accept` and `Content-Type` headers clients actually send.
6. Decide explicitly whether to keep Spring Boot's default `application/json` to HAL alias.
7. If serving multiple representations, separate mappings or handlers by `produces` and define distinct contracts.
8. Test successful media types, `406`, `415`, HAL-FORMS templates, and JSON alias behavior.

## Conclusion

Content negotiation in Spring MVC connects the client's media type request with the representation the server can produce. `Accept` and `produces` govern response formats; `Content-Type` and `consumes` govern request body formats. Spring HATEOAS provides media type constants and hypermedia-aware converters to serialize representation models into HAL or HAL-FORMS. In Spring Boot, auto-configuration is usually sufficient and maps `application/json` to HAL by default; in self-managed MVC configurations, `@EnableHypermediaSupport` registers infrastructure for the selected hypermedia types. By understanding the default alias, declaring media types accurately, and testing both 406 and 415, an API can serve diverse clients with appropriate representations while keeping its HTTP contract clear.

## References

- [Spring Framework – Content Types in Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/content-negotiation.html): how Spring MVC resolves requested media types and configures `ContentNegotiationConfigurer`.
- [Spring Framework – Request Mapping: Consumes and Produces](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html): how `consumes` matches `Content-Type` and `produces` matches `Accept`.
- [Spring HATEOAS Reference – Configuration](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#configuration): enabling hypermedia support and Jackson modules.
- [Spring HATEOAS – MediaTypes API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html): constants for HAL, HAL-FORMS, and other media types.
- [Spring Boot – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html): auto-configuration and `spring.hateoas.use-hal-as-default-json-media-type`.
