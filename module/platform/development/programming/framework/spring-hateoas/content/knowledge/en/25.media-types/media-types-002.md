# Content negotiation

## Objectives

After this lesson, you can explain content negotiation in HTTP, distinguish the roles of the `Accept` and `Content-Type` headers, configure Spring HATEOAS endpoints to support multiple hypermedia media types, choose between HAL and HAL-FORMS, handle 406/415 errors, and test content negotiation results with MockMvc.

## 1. What is content negotiation?

A resource can be represented in multiple formats. The same order can be returned as plain JSON, HAL, or HAL-FORMS. The business data may be identical, yet each media type provides a different structure and hypermedia capability.

**Content negotiation** is the process by which a client and server agree on the format of the representation exchanged. In HTTP, two important headers are:

- `Accept`: the client indicates which media types it can receive.
- `Content-Type`: the sender indicates the format of the body being sent.

Example of a client requesting HAL:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
```

If the client sends JSON data to update an order:

```http
PUT /orders/42 HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "note": "Deliver after 17:00"
}
```

In this request, `Content-Type` describes the JSON body the server receives; `Accept` describes the response the client wants to receive. The two headers can carry different media types because they control two different exchange directions.

## 2. Media types and hypermedia representations

A media type defines the format and semantics of a representation. Several common media types encountered when building APIs with Spring HATEOAS:

| Media type | Purpose |
|---|---|
| `application/hal+json` | HAL-formatted JSON, containing `_links` and optionally `_embedded` |
| `application/prs.hal-forms+json` | HAL-FORMS, adding interactive templates in `_templates` |
| `application/json` | Plain JSON, does not inherently carry HAL semantics |
| `application/problem+json` | Error representation per Problem Details if configured by the application |

Both HAL and HAL-FORMS can represent data alongside hypermedia links, but their ability to describe interactions differs:

- HAL focuses on relations and URIs in `_links`, along with embedded resources in `_embedded`.
- HAL-FORMS can advertise templates in `_templates`, including method, target, content type, and input fields.
- Plain JSON only defines JSON structure; clients cannot assume HAL relation semantics or affordances.

HAL example:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "collection": {
      "href": "/orders"
    }
  }
}
```

HAL-FORMS example adding an update template:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "update": {
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "note",
          "required": false
        }
      ]
    }
  }
}
```

The client should choose the media type based on its processing capabilities. If the client needs to read templates to build forms, it should request HAL-FORMS; if it only needs to follow links and read embedded resources, HAL may suffice.

## 3. Spring HATEOAS and media types

Spring HATEOAS provides media types and message converters to serialize representation models into the corresponding hypermedia format. For example, `EntityModel`, `CollectionModel`, and subclasses of `RepresentationModel` can be serialized as HAL when the request negotiates `application/hal+json`.

Commonly used constants are in `MediaTypes`:

```java
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;

MediaType hal = MediaTypes.HAL_JSON;
MediaType halForms = MediaTypes.HAL_FORMS_JSON;
```

In Spring MVC, content negotiation works together with registered `HttpMessageConverter` instances. The matching converter reads the request body or writes the response body according to the selected media type.

A controller returning `EntityModel<OrderView>` does not solely determine the response format. The format also depends on:

1. The media type the client sends in `Accept`.
2. The media types the mapping allows via the `produces` attribute.
3. The active converters and hypermedia configuration.
4. The object type returned by the controller and the converter's serialization capability.

Therefore, check the actual response over HTTP instead of looking only at the Java return type.

## 4. Declaring endpoints supporting HAL and HAL-FORMS

An endpoint can declare multiple media types in the `produces` attribute. Spring MVC uses this list when selecting a representation:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping(
        value = "/{id}",
        produces = {
            "application/hal+json",
            "application/prs.hal-forms+json"
        }
    )
    public EntityModel<OrderView> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PutMapping(
        value = "/{id}",
        consumes = "application/json",
        produces = {
            "application/hal+json",
            "application/prs.hal-forms+json"
        }
    )
    public EntityModel<OrderView> updateOrder(
            @PathVariable UUID id,
            @Valid @RequestBody OrderUpdate input) {
        return assembler.toModel(orderService.update(id, input));
    }
}
```

With this configuration:

- When a client requests `application/hal+json`, the server returns HAL if the corresponding converter is configured.
- When a client requests `application/prs.hal-forms+json`, the server can return HAL-FORMS.
- The update request must send a body with `Content-Type: application/json`, because the mapping declares `consumes`.
- The update request's response is still negotiated independently via `Accept`.

Simply listing media type strings in `produces` does not mean every converter is ready. The application must have the corresponding Spring HATEOAS configuration and required converters. In a Spring Boot application using the HATEOAS starter, configuration is usually auto-configured. With manual configuration, enable the hypermedia types the application wants to support.

## 5. Enabling hypermedia support

When using Spring Boot and the appropriate HATEOAS starter dependency, auto-configuration typically registers the necessary components. In manual Spring configuration, you can use `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = {
        HypermediaType.HAL,
        HypermediaType.HAL_FORMS
})
public class HypermediaConfiguration {
}
```

The configuration above asks the infrastructure to support both HAL and HAL-FORMS. If the application only needs HAL, configure that single type accordingly. Avoid declaring manual configuration that duplicates Boot's auto-configuration unnecessarily; duplicate registration of converters or Jackson modules can cause confusing diagnostics.

Media type configuration and mapping configuration work together:

- `@EnableHypermediaSupport` registers support for hypermedia formats.
- `produces` restricts the formats an endpoint can return.
- `Accept` selects the format the client wants.
- Affordances attached to links provide metadata so HAL-FORMS can represent them in templates.

## 6. Accept and Content-Type across scenarios

Consider three common scenarios:

| Scenario | Request header | Meaning |
|---|---|---|
| Reading an order as HAL | `Accept: application/hal+json` | Client wants to receive HAL |
| Reading an order as HAL-FORMS | `Accept: application/prs.hal-forms+json` | Client wants to receive interactive templates |
| Updating an order with JSON and receiving HAL | `Content-Type: application/json`, `Accept: application/hal+json` | Sent body is JSON; desired response is HAL |

Example update request:

```http
PUT /orders/42 HTTP/1.1
Content-Type: application/json
Accept: application/prs.hal-forms+json

{
  "note": "Deliver after 17:00"
}
```

The server reads the body per `Content-Type` as JSON, processes the request, and selects the response per `Accept` as HAL-FORMS if the endpoint and converter support it.

Do not use `Content-Type` to request a response format. If the client wants HAL, it must send `Accept: application/hal+json`; if it wants HAL-FORMS, it must send the HAL-FORMS media type in `Accept`.

## 7. Handling multiple options in Accept

A client can send multiple media types with equal priority or with a quality factor `q`:

```http
Accept: application/prs.hal-forms+json;q=1.0, application/hal+json;q=0.8
```

In the example, the client prefers HAL-FORMS over HAL. If the endpoint and converters support both, Spring MVC can select the representation according to priority order and capability.

Some notes:

- `q` ranges from 0 to 1; higher values indicate higher priority.
- `*/*` means the client accepts any media type, though the default outcome still depends on server and converter configuration.
- Do not rely on implicit ordering when the client can send an explicit `Accept`.
- If the client requests a media type unsupported by the endpoint, the server typically returns `406 Not Acceptable`.

For clients capable of handling multiple formats, send the `Accept` list in preference order. For public APIs, document supported media types so clients do not have to guess blindly.

## 8. 406 Not Acceptable and 415 Unsupported Media Type

These two errors relate to the two different directions of content negotiation:

**406 Not Acceptable** occurs when the server cannot produce a response in the media type requested by the client. For example, the endpoint only declares HAL and HAL-FORMS, but the client sends:

```http
Accept: application/xml
```

**415 Unsupported Media Type** occurs when the server does not accept the body format sent by the client. For example, the mapping requires JSON:

```java
@PostMapping(
    value = "/orders",
    consumes = "application/json"
)
public EntityModel<OrderView> createOrder(
        @RequestBody OrderCreate input) {
    // ...
}
```

Yet the client sends:

```http
Content-Type: text/plain
```

The server has no matching mapping or converter to read the body in that format and may return 415.

When diagnosing:

- Check `Accept` if the response is 406.
- Check the request body's `Content-Type` and the `consumes` attribute if the request gets 415.
- Check converters and HATEOAS configuration if the media type is right but the representation still fails to serialize as expected.

Do not fix 406 by changing the request's `Content-Type`, nor fix 415 by changing `Accept`. The two headers have different roles.

## 9. Content negotiation with affordances

Affordances are built from controller mappings and attached to links. When the client requests HAL-FORMS, Spring HATEOAS can serialize those affordances into `_templates`. When the client requests plain HAL, the representation can still include links without providing full HAL-FORMS templates.

Assembler example:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class)
                .updateOrder(order.getId(), null)));

return EntityModel.of(order.toView(), self);
```

If the client requests HAL-FORMS, the response can describe the update template:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "default": {
      "method": "put",
      "contentType": "application/json"
    }
  }
}
```

The illustrated template name depends on how the affordance is named and how many templates are in the representation. If clients depend on a specific template name, name it explicitly using the affordance API and test that name.

Affordances do not automatically make an endpoint support HAL-FORMS. All three conditions are needed: the referenced mapping/controller is valid, the affordance is attached to the representation, and the HAL-FORMS media type is supported during serialization.

## 10. Testing content negotiation with MockMvc

MockMvc allows sending `Accept` and `Content-Type` headers to verify that the server selects the right representation. Example testing HAL:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
```

Testing HAL-FORMS:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates").exists());
```

Testing 406 when the client requests an unsupported media type:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
```

Testing 415 when sending a body with the wrong media type to a JSON-only endpoint:

```java
mockMvc.perform(post("/orders")
        .contentType(MediaType.TEXT_PLAIN)
        .accept(MediaTypes.HAL_JSON)
        .content("not-json"))
    .andExpect(status().isUnsupportedMediaType());
```

The tests assume the endpoint restricts `produces` and `consumes` as in the earlier examples. If the application has custom exception handlers or different mappings, statuses may be normalized per its own contract; verify actual behavior.

Additional cases worth testing:

1. Requests without a body but with an appropriate Accept still select the right response format.
2. When a client sends multiple media types with quality factors, the server chooses an appropriate format.
3. Valid JSON requests are read and responses are returned according to Accept.
4. HAL-FORMS includes templates when the representation contains affordances.
5. Plain HAL is not confused with HAL-FORMS.
6. The response has a Content-Type compatible with the negotiated media type.

## 11. Common mistakes

**Confusing Accept and Content-Type.** Accept selects the response format; Content-Type describes the request body. Check the right header when errors occur.

**Declaring produces without a converter.** The mapping may allow a media type while the application lacks the corresponding serialization infrastructure. Check starters or hypermedia configuration.

**Expecting HAL to have _templates.** Interactive templates are a HAL-FORMS extension. Request the exact media type if the client needs this metadata.

**Assuming affordances automatically enable HAL-FORMS.** Affordances are interaction metadata; converters and content negotiation must still support HAL-FORMS.

**Not declaring consumes for request bodies.** The server may accept more formats than intended or fail to report errors per contract. Explicitly declare input media types if the API requires constraints.

**Relying on wildcard Accept.** When a client sends `*/*`, the selected media type can depend on default configuration. Clients needing a specific format should send an explicit Accept.

**Not testing 406/415 errors.** Testing only the happy path misses clients sending wrong media types or servers misadvertising support.

## 12. Design principles

- Use `Accept` to select response representations and `Content-Type` to describe request bodies.
- Clearly declare the media types each endpoint supports using `produces`.
- Restrict request body formats with `consumes` when required by the contract.
- Use HAL for links and embedded resources; use HAL-FORMS when clients need interactive templates.
- Ensure converters and Spring HATEOAS configuration support the declared media types.
- Do not depend on wildcard default results if the client needs a deterministic format.
- Test status codes, Content-Type, HAL/HAL-FORMS structure, and 406/415 errors.
- Treat media types and representation semantics as part of the API contract to manage during evolution.

## Conclusion

Content negotiation enables clients and servers to agree on the exchanged representation. In Spring HATEOAS, `Accept` selects between HAL and HAL-FORMS, while `Content-Type` identifies the request body format; `produces` and `consumes` constrain endpoint capabilities. Configure appropriate converters, use HAL-FORMS when clients need affordance templates, and test both success paths and 406/415 errors to keep the media type contract clear and consistent.

## References

- [Spring HATEOAS Reference – Hypermedia formats](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring Framework Reference – Content Types](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html#mvc-ann-requestmapping-produces)
- [RFC 9110 – HTTP Semantics: Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#name-content-negotiation)
