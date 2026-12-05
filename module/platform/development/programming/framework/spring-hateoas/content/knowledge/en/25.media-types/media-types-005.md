# HAL media type

HAL (Hypertext Application Language) is a JSON format for representations of resources with hypermedia links. The media type of HAL JSON is `application/hal+json`. When a REST API returns a response with this media type, the client knows the payload follows HAL conventions: links are placed in `_links` and related resources can be embedded in `_embedded`.

In Spring HATEOAS, `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel` provide the data models for the framework to serialize into HAL. The media type is selected via HTTP content negotiation, usually based on the client's `Accept` header. Understanding `application/hal+json` helps you configure endpoints, test responses, and distinguish HAL from plain JSON or HAL-FORMS.

## Objectives

After this lesson, you can:

- Explain the role of the `application/hal+json` media type.
- Distinguish `Content-Type` and `Accept` when exchanging HAL.
- Recognize HAL structure consisting of content, `_links`, and `_embedded`.
- Use Spring HATEOAS models to create HAL responses.
- Enable HAL support in Spring Boot or manual Spring MVC configuration.
- Verify content negotiation and responses with MockMvc.
- Distinguish HAL JSON from `application/json` and HAL-FORMS.

## What is a media type?

A media type indicates the format of HTTP content. The `Content-Type` header describes the format of the body being sent; the `Accept` header tells which formats the client wants to receive.

Example of a client requesting an order in HAL format:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

If the server supports that format, the response can be:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": 42,
  "status": "NEW",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    }
  }
}
```

The client uses `Accept` to negotiate the desired format. The server uses `Content-Type` to confirm the actual format of the response. These two headers have different roles:

| Header | Exchange direction | Meaning |
|---|---|---|
| `Accept` | Client to server | Which media types the client accepts or prefers |
| `Content-Type` | Server to client | Which media type the response body is represented in |
| `Content-Type` in request | Client to server | Which format the request body uses |

For requests with a JSON body, the client can send `Content-Type: application/json` while requesting a HAL response with `Accept: application/hal+json`. Request and response formats are negotiated independently.

## application/hal+json

`application/hal+json` is the media type for HAL represented in JSON. It indicates that the payload uses HAL conventions, not just an arbitrary JSON object.

A HAL representation typically has:

- Resource content properties, such as `id`, `status`, `total`.
- `_links` containing link objects grouped by relation.
- `_embedded` containing representations of related resources embedded inline.

Example:

```json
{
  "id": 42,
  "status": "NEW",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "customer": {
      "href": "https://api.example.test/customers/7"
    }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "Nguyen An"
    }
  }
}
```

`_links` and `_embedded` are characteristic components of HAL. Fields such as `id`, `status`, `total`, and `name` are defined by the API. HAL does not require every API to share the same business schema.

### Link objects in HAL

A link object has `href` as the target URI and may contain additional descriptive attributes:

| Attribute | Meaning |
|---|---|
| `href` | Target URI of the link |
| `templated` | Indicates that `href` is a URI template requiring expansion |
| `type` | Expected media type of the target resource |
| `deprecation` | URI to information about the relation or link being deprecated |
| `name` | Name distinguishing a link within the same relation |
| `profile` | Profile URI describing additional representation or link details |
| `title` | Human-readable title |
| `hreflang` | Language of the target resource, if applicable |

Example:

```json
{
  "_links": {
    "search": {
      "href": "/orders{?status,page,size}",
      "templated": true,
      "title": "Search orders"
    }
  }
}
```

When multiple links share the same relation, HAL allows representing that relation either as a single link object or as an array of link objects. Clients should process according to HAL structure rather than assuming each relation always has only one URI.

### Relations and CURIEs

Key names in `_links` are link relations. For standard registered relations, short names like `self`, `next`, or `related` can be used. For custom API extension relations, identify them with URIs to avoid semantic conflicts across systems.

HAL supports CURIEs (Compact URIs) to represent long relation URIs with shortened names. Example:

```json
{
  "_links": {
    "curies": [
      {
        "name": "ea",
        "href": "https://api.example.test/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "ea:cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

Clients can expand `ea:cancel` using the declared CURIE to determine the corresponding relation URI. The CURIE prefix and URI template are part of the API contract; do not change them arbitrarily if clients depend on them.

## Distinguishing HAL JSON from plain JSON

`application/json` only specifies that the body is JSON. It does not mandate any specific hypermedia structure. `application/hal+json` is also JSON, but adds HAL conventions for links and embedded resources.

| Criterion | `application/json` | `application/hal+json` |
|---|---|---|
| Syntax format | JSON | JSON |
| `_links` structure | Not specified | Standard HAL component |
| `_embedded` structure | Not specified | Standard HAL component |
| Relations and link objects | Application-defined | Follows HAL conventions |
| Resource discovery | Depends on separate schema or docs | Client can follow links and relations |
| Purpose | General JSON data exchange | Exchanging hypermedia-enabled JSON representations |

A JSON response having a `_links` field does not automatically become HAL. The server must declare and serialize per the HAL contract while sending the corresponding media type.

## Spring HATEOAS and the HAL media type

Spring HATEOAS provides the infrastructure to convert representation models into HAL JSON. Some common types:

| Model type | Role |
|---|---|
| `RepresentationModel<T>` | Base class for models that can carry links |
| `EntityModel<T>` | Wraps a single resource's content along with links |
| `CollectionModel<T>` | Represents a collection of resources along with collection-level links |
| `PagedModel<T>` | Represents a collection with pagination metadata and navigation links |
| `Link` | Represents a hypermedia link |

Spring HATEOAS provides the constant `MediaTypes.HAL_JSON` to reference the HAL media type in code and tests:

```java
import org.springframework.hateoas.MediaTypes;

var halJson = MediaTypes.HAL_JSON;
```

The corresponding value is `application/hal+json`. Using this constant avoids repeating raw media type strings across Java tests or configurations.

## Adding dependencies

For a Spring Boot application using Spring MVC, add the Spring HATEOAS starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
}
```

The HATEOAS starter pulls in the components needed to build hypermedia models and integrate with Spring MVC. Let Spring Boot manage dependency versions through the project's dependency management; do not manually mix a Spring HATEOAS version different from your Spring Boot version without checking the compatibility matrix.

In a typical Spring Boot application, the starter's auto-configuration already registers the necessary hypermedia components. You do not need to add `@EnableHypermediaSupport` just to enable HAL in this case.

### Manual Spring MVC configuration

If the application does not use Spring Boot auto-configuration, HAL can be enabled with `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

This annotation registers hypermedia infrastructure for the selected format, including serialization of representation models into HAL. When using self-managed configuration, ensure Spring MVC message converters can handle the HAL media type.

Do not enable manual configuration mechanically in a Spring Boot application that already uses auto-configuration. Manual hypermedia configuration can alter how Spring HATEOAS integrates with Boot's Jackson and `ObjectMapper`. Choose a single configuration mechanism consistent with how the application initializes its context.

## Creating HAL responses with EntityModel

`EntityModel<T>` wraps a resource's data and list of links. When serialized by the HAL converter, links are placed in `_links` while content sits at the root level of the representation.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

record OrderView(long id, String status, long total) {
}

interface OrderService {
    OrderView findById(long id);
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);

        return EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

When a client sends `Accept: application/hal+json`, the response may have the structure:

```json
{
  "id": 42,
  "status": "NEW",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "http://localhost/orders/42"
    }
  }
}
```

The exact URI is generated from the request and controller mapping. The example above uses `linkTo(methodOn(...))`, avoiding manual concatenation of `"/orders/"` with the ID.

## Creating HAL responses for collections

`CollectionModel<T>` represents a collection of resources. Spring HATEOAS uses the collection relation to place items under `_embedded`.

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.server.core.Relation;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Relation(itemRelation = "order", collectionRelation = "orders")
record OrderView(long id, String status, long total) {
}

interface OrderService {
    List<OrderView> findAll();
}

@RestController
@RequestMapping("/orders")
class OrderCollectionController {

    private final OrderService orders;

    OrderCollectionController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<OrderView> all() {
        return CollectionModel.of(
            orders.findAll(),
            linkTo(methodOn(OrderCollectionController.class).all()).withSelfRel()
        );
    }
}
```

With `@Relation` on `OrderView`, the collection relation is declared as `orders`, so the HAL response may contain:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "NEW",
        "total": 1250000
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost/orders"
    }
  }
}
```

If the collection is empty, how `_embedded` is represented can depend on the model and relation configuration. When the contract needs to represent an empty collection explicitly, test the actual response and choose a model creation approach that preserves the desired relation.

## Content negotiation in controllers

Spring MVC uses the request's `Accept` header and the media types supported by message converters to select a representation. If a controller returns `EntityModel` or `CollectionModel` and the application has HAL enabled, the client can request HAL via `Accept`.

Example using `curl`:

```bash
curl -i \
  -H "Accept: application/hal+json" \
  http://localhost:8080/orders/42
```

A successful response should have a `Content-Type` compatible with `application/hal+json`. If the client requests a media type the endpoint does not support, the server may return `406 Not Acceptable`.

You can restrict the format exposed by an endpoint using `produces`:

```java
@GetMapping(
    value = "/{id}",
    produces = "application/hal+json"
)
EntityModel<OrderView> one(@PathVariable long id) {
    // Create EntityModel as in the previous example.
}
```

Declaring `produces` is useful when an endpoint only provides HAL. If the API supports multiple representations, intentionally configure content negotiation and test each media type. Avoid declaring a media type on a controller without having the matching converter in the application context.

### Accept with multiple choices

A client can send multiple media types with priority weights:

```http
Accept: application/hal+json, application/json;q=0.8
```

The server will choose the best matching representation among the formats supported by the endpoint and converters. Ordering and quality factors (`q`) help the client express preferences; they cannot make the server support a media type the application has not configured.

When the same URI returns different representations based on `Accept`, intermediate caches need to know which header the response depends on. Ensure content negotiation and caching mechanisms emit an appropriate `Vary: Accept` to avoid serving the wrong cached representation.

## Testing the HAL media type with MockMvc

Endpoint tests should verify status, `Content-Type`, content, and links. Example:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderHalMediaTypeTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void returnsHalJsonWhenClientRequestsHal() throws Exception {
        given(orders.findById(42L))
            .willReturn(new OrderView(42L, "NEW", 1_250_000L));

        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

With the Spring Boot HATEOAS starter, test slices usually receive hypermedia configuration from the appropriate auto-configuration. If tests use manual MVC configuration, import the configuration with `@EnableHypermediaSupport(type = HypermediaType.HAL)`. Do not simultaneously enable manual configuration and rely on auto-configuration without checking the impact on Jackson.

Additional tests to include:

- `Accept: application/hal+json` returns a response with the corresponding `Content-Type`.
- The response includes `_links.self` and required domain relations.
- Collections are serialized under `_embedded` with the proper collection relation.
- Unsupported `Accept` returns `406 Not Acceptable` if the endpoint restricts media types.
- Requests with bodies use `Content-Type` matching the input format, independent of response `Accept`.
- Appropriate cache headers when the same URI has multiple representations by `Accept`.

## Distinguishing HAL and HAL-FORMS

Both HAL and HAL-FORMS are JSON-based and can use similar link/embedded structures, yet they are two distinct media types with different goals:

| Criterion | HAL | HAL-FORMS |
|---|---|---|
| Media type | `application/hal+json` | `application/prs.hal-forms+json` |
| Links | `_links` | `_links` |
| Embedded resources | `_embedded` | `_embedded` |
| Action/form descriptions | No standard form template structure | `_templates` |
| HTTP methods and input properties | Not fully described in HAL JSON | Can be described via templates |
| Use when | Client needs to discover and navigate resources | Client also needs to discover how to submit actions and input data |

In Spring HATEOAS, affordances can be attached to a `Link`. When a client negotiates HAL-FORMS, affordance metadata can be serialized into `_templates`. If the client requests HAL JSON, it receives the corresponding HAL representation; do not assume HAL-FORMS `_templates` will appear in every HAL response.

## Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Returning JSON with `_links` while declaring `application/json` | Client does not know the response commits to HAL | Use the `application/hal+json` media type when the response follows HAL |
| Confusing `Accept` with `Content-Type` | Broken content negotiation or request body handling | Use `Accept` for response format, `Content-Type` for the body being sent |
| Adding the starter only while returning plain DTOs | Response lacks hypermedia links | Return `EntityModel`, `CollectionModel`, or an appropriate HATEOAS model |
| Enabling `@EnableHypermediaSupport` alongside Boot configuration without checking | Jackson or message converter configuration may change | Use Boot auto-configuration or consistent manual configuration |
| Forcing `produces` without registering a converter | Requests may receive `406 Not Acceptable` | Ensure the HAL converter and hypermedia configuration are registered |
| Thinking HAL and HAL-FORMS are the same media type | Client expects `_templates` in a HAL JSON response | Use the right `Accept` and media type for the required capability |
| Omitting `Vary: Accept` when caching multiple representations | Cache may serve the wrong format to clients | Configure cache keys per negotiated headers |
| Assuming every relation has a single link | Client misses links under the same relation | Handle both single link objects and arrays of link objects per HAL |

## Summary

`application/hal+json` is the media type for JSON representations adhering to HAL. Clients request the format using `Accept`; servers confirm the actual representation using `Content-Type`. In Spring HATEOAS, `EntityModel`, `CollectionModel`, and `PagedModel` help create responses with `_links` and `_embedded`; `MediaTypes.HAL_JSON` provides a media type constant for use in code and tests. Spring Boot usually auto-configures HAL via the HATEOAS starter, while self-managed Spring MVC applications can enable `@EnableHypermediaSupport(type = HypermediaType.HAL)`. HAL focuses on resource navigation; when form and action descriptions are needed, negotiate the HAL-FORMS media type separately.

## References

- [HAL specification](https://stateless.group/hal_specification.html)
- [Spring HATEOAS – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS – Hypermedia support configuration](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#configuration)
- [Spring HATEOAS – MediaTypes API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
