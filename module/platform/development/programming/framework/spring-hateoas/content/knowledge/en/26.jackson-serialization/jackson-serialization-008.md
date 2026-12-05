# Deserializing resource models

When a client receives a HAL response from a REST API, Jackson must convert the JSON into usable Java objects. If the client only reads the payload into a DTO, business properties may be preserved, but hypermedia elements such as `_links` and `_embedded` are no longer represented as Spring HATEOAS types. **Deserializing resource models** is the process of reading representations into models such as `EntityModel<T>`, `CollectionModel<T>`, or `PagedModel<T>` while preserving both content and links.

Spring HATEOAS adds Jackson configuration and message converters/decoders suited to hypermedia media types. When the client requests `application/hal+json`, the HAL module helps convert the `_links` structure into `Link` instances and the `_embedded` structure into collection content or nested models. Clients can read data, inspect relations, and follow links without manually parsing JSON via strings or maps.

In the `SPRING_HATEOAS` module, deserialization is a key part of the representation lifecycle: the server constructs a model with links and serializes it into a hypermedia media type, and the client receives the response and deserializes it back into a typed resource model. This lesson focuses on reading HAL resources, handling generic types, configuring `WebClient` and `RestTemplate`, using `Traverson`, testing deserialization, and resolving common issues.

After this lesson, you will be able to:

- Explain why deserializing HAL into a plain DTO can lose hypermedia links.
- Distinguish `EntityModel<T>`, `CollectionModel<T>`, and `PagedModel<T>` when reading responses.
- Understand how Jackson and the HAL module convert `_links` and `_embedded`.
- Avoid losing generic types due to Java type erasure using `TypeReferences` or `ParameterizedTypeReference`.
- Configure `WebClient`, `RestTemplate`, and `WebTestClient` to read hypermedia.
- Use `Traverson` to follow relations and deserialize target resources.
- Design DTOs that match embedded content.
- Test data, links, and collections with Spring test tools.

## What is deserializing a resource model?

Serialization converts a Java object into JSON or another representation. Deserialization works in the reverse direction: reading the body and creating Java objects from its contents.

With ordinary JSON, a client can read the body into a DTO:

~~~json
{
  "id": 42,
  "orderNumber": "ORD-0042",
  "status": "PAID"
}
~~~

~~~java
OrderResponse order = objectMapper.readValue(json, OrderResponse.class);
~~~

If the response is HAL, the body also contains hypermedia elements:

~~~json
{
  "id": 42,
  "orderNumber": "ORD-0042",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "invoice": {
      "href": "https://api.example.com/orders/42/invoice"
    }
  }
}
~~~

Reading directly into `OrderResponse` only captures the business properties mapped by the DTO. Links do not become `Link` objects in the DTO. If the client needs to discover follow-up actions or navigate to related resources, deserialize into `EntityModel<OrderResponse>`.

~~~java
EntityModel<OrderResponse> orderModel = ...;

OrderResponse content = orderModel.getContent();
Link self = orderModel.getRequiredLink("self");
Optional<Link> invoice = orderModel.getLink("invoice");
~~~

A resource model keeps two parts with distinct roles:

- **Content** holds the business data the client needs to read.
- **Links** hold the relations and URIs for client navigation.

Deserialization does not automatically send requests to those links. It only reads links into `Link` data; the client decides when to follow a relation.

## How are HAL structures converted by Jackson?

HAL JSON uses `_links` to represent links and `_embedded` to represent embedded resources. Spring HATEOAS provides Jackson modules and media type configurations to map these structures onto representation models.

### Reading _links into Links

Example response:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    }
  }
}
~~~

When deserialized into `EntityModel<OrderResponse>`, Spring HATEOAS places the content in `getContent()` and converts relations and `href` values into `Link` objects on the model:

~~~java
OrderResponse order = model.getContent();
String selfHref = model.getRequiredLink("self").getHref();
String customerHref = model.getRequiredLink("customer").getHref();
~~~

Links can carry additional metadata such as `title`, `type`, `hreflang`, `name`, `profile`, or `deprecation` depending on the representation and configuration. Clients should not assume only `href` exists.

### Reading _embedded into collection content

A HAL collection typically looks like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": { "href": "/orders/42" }
        }
      },
      {
        "id": 43,
        "status": "DRAFT",
        "_links": {
          "self": { "href": "/orders/43" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
~~~

When read into `CollectionModel<EntityModel<OrderResponse>>`, the client receives collection content consisting of item models. Each item retains its own content and self link; the collection holds outer-level links:

~~~java
CollectionModel<EntityModel<OrderResponse>> collection = ...;

Link collectionSelf = collection.getRequiredLink("self");

for (EntityModel<OrderResponse> item : collection.getContent()) {
    OrderResponse content = item.getContent();
    Link itemSelf = item.getRequiredLink("self");
}
~~~

The `orders` relation in `_embedded` identifies the group of embedded resources. It does not necessarily become a Java field name on `CollectionModel`; content is accessed via `getContent()`.

### Reading paginated collections

Paginated responses may add `page` metadata and links such as `next`, `prev`, `first`, and `last`. Use `PagedModel<T>` when the client needs to retain content, page metadata, and navigation links.

~~~java
PagedModel<EntityModel<OrderResponse>> page = ...;

int pageNumber = page.getMetadata().getNumber();
long totalElements = page.getMetadata().getTotalElements();
Link next = page.getLink("next").orElse(null);
~~~

Metadata names and links may vary by media type configuration or pagination strategy. Follow the links returned by the server rather than manually assembling the next page URL.

## Choosing the right resource model type

Spring HATEOAS provides wrappers matching resource shapes:

| Java type | When to use | Data payload |
| --- | --- | --- |
| `EntityModel<T>` | A single resource | One content object `T` and links |
| `CollectionModel<T>` | A collection | Multiple content items and collection-level links |
| `PagedModel<T>` | A paginated collection | Content, page metadata, and links |
| `RepresentationModel<T>` | Custom model with links | Properties declared by subclass and links |

If an endpoint returns a single order, choose `EntityModel<OrderResponse>`. If an endpoint returns a list of orders, choose `CollectionModel<EntityModel<OrderResponse>>` when each item has links. If an endpoint returns a page, choose `PagedModel<EntityModel<OrderResponse>>`.

Do not deserialize every response into `EntityModel<T>`. A HAL collection with `_embedded` does not share the same structure as a single item representation; choosing the wrong wrapper can lead to empty content or mapping errors.

## Generic types and Java type erasure

Java erases generic type information at runtime in many situations. When passing `EntityModel.class` to a deserializer, the inner type `T` is no longer known. Jackson may read content as a `LinkedHashMap` instead of `OrderResponse`.

Example prone to losing type information:

~~~java
EntityModel model = objectMapper.readValue(json, EntityModel.class);
Object content = model.getContent();
// content may be a LinkedHashMap, not an OrderResponse.
~~~

To preserve generic types, provide a `ParameterizedTypeReference` or `TypeReference` carrying the full nested type.

### Using Spring HATEOAS TypeReferences

Spring HATEOAS provides utility classes in `org.springframework.hateoas.server.core.TypeReferences`:

- `EntityModelType<T>` represents `EntityModel<T>`.
- `CollectionModelType<T>` represents `CollectionModel<T>`.
- `PagedModelType<T>` represents `PagedModel<T>`.

Example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.core.TypeReferences;

var orderType = new TypeReferences.EntityModelType<OrderResponse>() {};
~~~

For a collection of items with links:

~~~java
var ordersType =
    new TypeReferences.CollectionModelType<EntityModel<OrderResponse>>() {};
~~~

These classes extend `ParameterizedTypeReference`, so they can be passed directly into client APIs accepting a generic type reference.

### Using ParameterizedTypeReference directly

If not using Spring HATEOAS helpers, Spring Framework provides `ParameterizedTypeReference`:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;

ParameterizedTypeReference<EntityModel<OrderResponse>> orderType =
    new ParameterizedTypeReference<>() {};
~~~

For collections:

~~~java
ParameterizedTypeReference<CollectionModel<EntityModel<OrderResponse>>> ordersType =
    new ParameterizedTypeReference<>() {};
~~~

Both approaches preserve generic type information so the decoder knows which content type to instantiate.

## Configuring hypermedia deserialization

Default Jackson knows how to read basic JSON, but does not inherently understand all HAL semantics. Spring HATEOAS provides modules and message converters/decoders to convert representation model types along with links.

### Enabling HAL support in ApplicationContext

For manually configured Spring MVC or WebFlux applications, HAL support can be enabled:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
~~~

`EnableHypermediaSupport` registers Spring HATEOAS infrastructure and the Jackson modules required for the chosen media type. It can also register `LinkDiscoverer` and hypermedia helper beans in the application context.

In a Spring Boot application using the Spring HATEOAS starter, auto-configuration can provide many of these components. If the application has custom MVC/WebFlux configuration, verify that hypermedia support is enabled for the appropriate web stack.

Note: `EnableHypermediaSupport` configures Spring infrastructure. It does not automatically configure any `ObjectMapper` created manually via `new ObjectMapper()` outside the application context.

### Why should you not create a default ObjectMapper manually?

Example:

A mapper instantiated independently with a default constructor, such as a new `ObjectMapper`, does not automatically carry the application context's HAL configuration. Reading JSON into `EntityModel<OrderResponse>` only works fully if the mapper has registered the modules and configuration appropriate for HAL and representation model types. A plain Jackson mapper can parse JSON syntax, but will not necessarily turn `_links` into `Link` objects or process `_embedded` by relation.

In a Spring application, prefer using the message converters/decoders configured by Spring HATEOAS. If you must create a standalone mapper, register the HAL module and handlers/configuration matching the exact Spring HATEOAS and Jackson versions in use. Module APIs and packages can differ across Jackson generations; do not copy a module name from another version's example without checking current dependencies.

## Deserializing with WebClient

`WebClient` is a common choice when calling services from a reactive application or using a fluent API. Spring HATEOAS provides `HypermediaWebClientConfigurer` to register encoders and decoders for hypermedia media types.

### Configuring WebClient

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.HypermediaWebClientConfigurer;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class ClientConfiguration {

    @Bean
    WebClient orderWebClient(HypermediaWebClientConfigurer configurer) {
        return configurer
            .registerHypermediaTypes(WebClient.builder())
            .baseUrl("https://api.example.com")
            .build();
    }
}
~~~

The configurer registers the necessary encoders and decoders on `WebClient.Builder`. This allows the client to handle hypermedia media types supported by Spring HATEOAS.

### Reading an EntityModel

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.server.core.TypeReferences;
import reactor.core.publisher.Mono;

Mono<EntityModel<OrderResponse>> findOrder(Long id) {
    return orderWebClient.get()
        .uri("/orders/{id}", id)
        .accept(MediaTypes.HAL_JSON)
        .retrieve()
        .bodyToMono(new TypeReferences.EntityModelType<OrderResponse>() {});
}
~~~

The decoder uses the type reference to construct `EntityModel<OrderResponse>`. Upon subscribing, the client receives a model with `OrderResponse` content and Spring HATEOAS links.

### Reading a CollectionModel

~~~java
Mono<CollectionModel<EntityModel<OrderResponse>>> findOrders() {
    return orderWebClient.get()
        .uri("/orders")
        .accept(MediaTypes.HAL_JSON)
        .retrieve()
        .bodyToMono(
            new TypeReferences.CollectionModelType<EntityModel<OrderResponse>>() {});
}
~~~

The nested generic type explicitly states that each embedded item is an `EntityModel<OrderResponse>`. If the API only embeds DTOs without links, the element type can be `OrderResponse`; pick the type matching the actual representation.

### Reading a PagedModel

~~~java
Mono<PagedModel<EntityModel<OrderResponse>>> findOrderPage(int page, int size) {
    return orderWebClient.get()
        .uri(builder -> builder.path("/orders")
            .queryParam("page", page)
            .queryParam("size", size)
            .build())
        .accept(MediaTypes.HAL_JSON)
        .retrieve()
        .bodyToMono(
            new TypeReferences.PagedModelType<EntityModel<OrderResponse>>() {});
}
~~~

After receiving the page, the client can read metadata and look up the `next` link. When traversing to the next page, follow the `href` of the `next` link instead of computing page parameters manually.

## Deserializing with RestTemplate

For synchronous applications, `RestTemplate` can be configured using `HypermediaRestTemplateConfigurer`. The configurer inserts hypermedia message converters into the client's converter list.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.HypermediaRestTemplateConfigurer;
import org.springframework.web.client.RestTemplate;

@Configuration
class RestClientConfiguration {

    @Bean
    RestTemplate hypermediaRestTemplate(
            HypermediaRestTemplateConfigurer configurer) {
        return configurer.registerHypermediaTypes(new RestTemplate());
    }
}
~~~

Use `ParameterizedTypeReference` to read the resource:

~~~java
import java.util.List;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<EntityModel<OrderResponse>> type =
    new ParameterizedTypeReference<>() {};

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaTypes.HAL_JSON));

ResponseEntity<EntityModel<OrderResponse>> response =
    restTemplate.exchange(
        "https://api.example.com/orders/42",
        HttpMethod.GET,
        new HttpEntity<>(headers),
        type);

EntityModel<OrderResponse> model = response.getBody();
~~~

Do not pass `EntityModel.class` in non-generic overloads when strongly typed content is required. Use a type reference to avoid getting a `LinkedHashMap` from `getContent()`.

## Deserializing with Traverson

`Traverson` is Spring HATEOAS's client API for traversing link relations. It can read a HAL representation, find a relation, follow the link, and deserialize the final resource into the requested type.

~~~java
import java.net.URI;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;
import org.springframework.hateoas.server.core.TypeReferences;

Traverson traverson = new Traverson(
    URI.create("https://api.example.com/"),
    MediaTypes.HAL_JSON);

EntityModel<OrderResponse> order = traverson
    .follow("orders")
    .follow("$._embedded.orders[0]._links.self.href")
    .toObject(new TypeReferences.EntityModelType<OrderResponse>() {});
~~~

The example illustrates starting from an entry point, following the `orders` relation, selecting the `self` link of the first item, and reading the item into `EntityModel<OrderResponse>`. The JSONPath in `follow` depends on the actual HAL structure. In real applications, handle empty collections before attempting to access the first element.

`Traverson` is useful when clients want to explore an API via relations rather than hard-coding URIs. It still needs the appropriate media type and accurate generic type in the `toObject` step.

## Testing deserialization with WebTestClient

When testing WebFlux applications or hypermedia controllers, `HypermediaWebTestClientConfigurer` can be used to register hypermedia support for `WebTestClient`.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.config.HypermediaWebTestClientConfigurer;
import org.springframework.hateoas.server.core.TypeReferences;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class OrderHypermediaClientTest {

    @Autowired
    WebTestClient.Builder builder;

    @Autowired
    HypermediaWebTestClientConfigurer configurer;

    @Test
    void deserializesOrderResource() {
        WebTestClient client = builder.apply(configurer).build();

        client.get()
            .uri("/orders/42")
            .accept(MediaTypes.HAL_JSON)
            .exchange()
            .expectStatus().isOk()
            .expectBody(
                new TypeReferences.EntityModelType<OrderResponse>() {})
            .consumeWith(result -> {
                EntityModel<OrderResponse> model = result.getResponseBody();

                assertThat(model).isNotNull();
                assertThat(model.getContent().id()).isEqualTo(42L);
                assertThat(model.getRequiredLink("self").getHref())
                    .endsWith("/orders/42");
            });
    }
}
~~~

The example assumes the application has HAL configured, endpoint `/orders/42` returns a HAL representation, and the test uses AssertJ. With Spring Boot, the builder is auto-configured; `apply(configurer)` adds hypermedia support for the test client.

When using MockMvc to test server-side controllers, you can inspect JSONPath on responses. However, to truly test Jackson deserializing into `EntityModel` or `CollectionModel`, you need a client with a configured hypermedia decoder or a direct test against a mapper registered with the HAL module.

## Handling custom model types

An application can create custom models extending `RepresentationModel`:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {

    private Long id;
    private String status;

    public OrderModel() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

If the JSON response contains matching properties and `_links`, the hypermedia mapper can instantiate `OrderModel` with its links. For model classes that only have parameterized constructors, provide a constructor or creator supported by Jackson, such as `JsonCreator` and `JsonProperty` per the application's Jackson configuration.

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.hateoas.RepresentationModel;

public class OrderModel extends RepresentationModel<OrderModel> {

    private final Long id;
    private final String status;

    @JsonCreator
    public OrderModel(
            @JsonProperty("id") Long id,
            @JsonProperty("status") String status) {
        this.id = id;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
~~~

The annotation example uses Jackson 2 packages (`com.fasterxml.jackson`). On platforms moving to Jackson 3, corresponding annotation packages and mapper APIs may change. Use the exact Jackson major version managed by the application's Spring Framework/Spring Boot version.

When a custom model type is not needed, `EntityModel<OrderResponse>` is usually simpler. It separates content DTOs from links and reduces the number of classes to maintain.

## Multiple embedded relations in the same representation

A HAL resource may embed multiple relations:

~~~json
{
  "_embedded": {
    "items": [
      {
        "id": 101,
        "sku": "KB-001"
      }
    ],
    "customer": {
      "id": 7,
      "name": "Nguyen An"
    }
  },
  "_links": {
    "self": { "href": "/orders/42" }
  }
}
~~~

This is a parent representation containing both an `items` collection and a `customer`. You cannot assume the entire `_embedded` block maps to a single `CollectionModel<T>` if the client needs to preserve both relations with distinct types.

In that case, define a representation model with properties for each embedded relation, use appropriate DTO types, or parse the JSON tree with `JsonNode` and convert each branch according to the contract. Different relations can differ in cardinality and data types.

Example:

~~~java
public class OrderDetails {
    private List<OrderItemResponse> items;
    private CustomerResponse customer;

    // Getters and setters
}
~~~

For composite models with top-level links, wrap content in `EntityModel<OrderDetails>`. Configure the HAL mapper so it maps embedded relations onto content properties according to the structures and annotations supported by the library version; verify with real response tests.

## Common errors when deserializing resource models

### Content becomes LinkedHashMap

The cause is usually that the client passed a raw class such as `EntityModel.class` or `CollectionModel.class`, so Jackson did not receive a concrete generic type.

Resolution:

- Use `TypeReferences.EntityModelType<T>`.
- Use `TypeReferences.CollectionModelType<T>`.
- Use `ParameterizedTypeReference` when supported by the client API.

### Links are not deserialized

The cause may be that the mapper or message converter lacks the appropriate hypermedia module, or the response was not read under the corresponding media type.

Checks:

- Does the response have `Content-Type: application/hal+json`?
- Did the client send `Accept: application/hal+json`?
- Were `HypermediaWebClientConfigurer` or `HypermediaRestTemplateConfigurer` applied?
- Does a standalone mapper have the HAL module for the right version?

### Collection content is empty or wrong type

Check whether the response has the expected `_embedded` relation and whether the element type matches the JSON. For example, `CollectionModel<OrderResponse>` is not equivalent to `CollectionModel<EntityModel<OrderResponse>>` if each item carries its own `_links` and the client needs to retain them.

### Relation not found

`getRequiredLink("invoice")` throws an error if the representation lacks that relation. If the link is optional, use `getLink("invoice")` and handle the `Optional`:

~~~java
model.getLink("invoice").ifPresent(link -> {
    // Follow or store the link when available.
});
~~~

Not every resource has every relation. Links can depend on state, permissions, or current data.

### JSON does not match DTO

Jackson can report errors when data types are incompatible, no suitable constructor can be called, or required properties are missing. Check:

- Property names and data types in JSON.
- Constructors, getters/setters, or `JsonCreator`.
- Temporal types and the corresponding Jackson module.
- Rules for handling unknown properties.
- Schema version of the API the client is calling.

### Confusing deserializing with following links

Deserialization only converts the current body into objects. It does not automatically fetch URIs inside `_links`. To retrieve related resources, use `WebClient`, `RestTemplate`, or `Traverson` to issue requests following the links.

## Boundary between resource models and domain entities

Do not deserialize responses from external services directly into JPA entities managed by a persistence context. HAL representations are HTTP contracts; domain entities may contain internal state, bidirectional relationships, internal keys, and their own invariants.

Prefer DTOs:

~~~java
public record OrderResponse(
    Long id,
    String orderNumber,
    String status
) {}
~~~

Read into `EntityModel<OrderResponse>`, then convert the content to a domain model via a service or mapper. Links serve a navigation role at the client/integration layer; they should not become JPA associations or persistence data by default.

For incoming data, always validate and authorize on the server. A link present in a representation does not prove the user is authorized to invoke it; a successfully deserialized resource model does not prove the data is trustworthy.

## Testing checklist

When testing resource model deserialization, verify:

1. The client requests the proper hypermedia media type.
2. The response carries a matching `Content-Type`, such as `application/hal+json`.
3. Content is converted into the right DTO or custom model.
4. Generic types are preserved accurately without falling back to `LinkedHashMap`.
5. `_links` are converted into `Link` objects retaining relation and `href`.
6. `_embedded` is converted into the proper collection content.
7. Paginated collections preserve metadata and navigation links.
8. Optional links are handled safely when absent.
9. Empty collections and empty embedded relations are handled properly.
10. Unknown fields or new relations do not unexpectedly break the client.
11. The mapper and decoder use the matching Jackson major version.
12. Deserialization does not automatically invoke links or mutate domain state.

## Common mistakes

**Deserializing HAL into a plain DTO and expecting links.** DTOs only retain mapped properties. Use `EntityModel<T>` or a subclass of `RepresentationModel` when hypermedia is needed.

**Using raw `EntityModel.class`.** Java type erasure can cause content to become a `LinkedHashMap`. Use `TypeReferences` or `ParameterizedTypeReference`.

**Using a default `ObjectMapper` for HAL.** A mapper without hypermedia modules will not properly handle links/embedded structures. Use configured converters or register the appropriate HAL module.

**Confusing collections with single-item resources.** Choose `EntityModel`, `CollectionModel`, or `PagedModel` according to the response shape.

**Thinking deserialization automatically follows links.** Links are only read as data. Use a client or `Traverson` to send follow-up requests.

**Deserializing directly into JPA entities.** Separate DTOs from domain entities to avoid coupling HTTP contracts to persistence models.

**Assuming every relation always exists.** Relations may depend on state or permissions. Use `getLink` when a link is optional.

**Using Jackson APIs that mismatch versions.** Module and package configurations can differ between Jackson 2 and Jackson 3; use Spring-managed dependencies and check documentation for the exact version.

## Conclusion

Deserializing resource models lets clients convert HAL representations into Spring HATEOAS types while keeping both content and hypermedia links. `EntityModel<T>` fits a single resource, `CollectionModel<T>` fits a collection, and `PagedModel<T>` fits a paginated collection. Jackson needs hypermedia modules and clients need matching message converters/decoders to understand `_links` and `_embedded`.

Preserve generic types using `TypeReferences` or `ParameterizedTypeReference`, configure `WebClient`/`RestTemplate` with hypermedia configurers, and use `Traverson` when traversing relations. Deserialization only reads the current representation; it does not follow links, authorize actions, or replace mapping DTOs into domain models. Test content, relations, `href` values, collections, and media types to ensure clients interpret the hypermedia contract properly.

References:

- Spring HATEOAS Reference — Client-side support: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client-side
- Spring HATEOAS Reference — Configuring WebClient instances: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#webclient
- Spring HATEOAS API — TypeReferences: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/TypeReferences.html
- Spring HATEOAS API — HypermediaWebClientConfigurer: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaWebClientConfigurer.html
- Spring HATEOAS API — HypermediaRestTemplateConfigurer: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaRestTemplateConfigurer.html
