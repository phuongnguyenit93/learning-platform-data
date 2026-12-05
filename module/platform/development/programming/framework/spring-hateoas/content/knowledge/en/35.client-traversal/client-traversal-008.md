# LinkDiscoverers

A hypermedia client receives a representation from the server and needs to find links by relation to continue navigating. With HAL, links usually reside in the `_links` section; with other media types, the structure can be completely different. If the client parses each JSON structure manually, its code becomes tightly coupled to the representation format and difficult to extend when the API changes media types.

Spring HATEOAS provides two client-side abstractions: `LinkDiscoverer` parses a representation to locate links by relation; `LinkDiscoverers` manages a collection of implementations and selects the one matching a given media type. As a result, the client can use a uniform API to discover links across multiple hypermedia formats.

This lesson focuses on how Spring HATEOAS selects and uses link discoverers, how to handle missing relations, and how to test link discovery.

## Objectives

After this lesson, you will be able to:

- Distinguish between `LinkDiscoverer` and `LinkDiscoverers`.
- Explain how `LinkDiscoverers` selects an implementation by media type.
- Use `getLinkDiscovererFor()` and `getRequiredLinkDiscovererFor()`.
- Find a single link or all links by relation.
- Discover links inside HAL's `_embedded` section.
- Use the discoverer configured by Spring Boot or Spring HATEOAS.
- Register additional implementations when the application uses custom media types.
- Test link discovery and handle cases where no link is found.

## Why Are LinkDiscoverers Needed?

Suppose a client calls an API and receives a HAL response:

```json
{
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" },
    "cancel": { "href": "/orders/42/cancellation" }
  }
}
```

The client needs to retrieve the link with the `customer` relation to navigate to the customer. If it parses JSON manually, the client has to know that links live inside `_links`, know how to handle a relation having one or multiple links, and know how to read the `href` property.

A different media type can represent links with a different structure. When switching from HAL to HAL-FORMS or Collection+JSON, manual JSON parsing code in the client would have to change accordingly.

Spring HATEOAS splits this responsibility into two parts:

- `LinkDiscoverer` knows how to parse the structure of a specific media type.
- `LinkDiscoverers` is a registry facade for finding a `LinkDiscoverer` compatible with the response's media type.

The client simply selects a discoverer based on the actual `Content-Type` and asks it to locate a relation. Parsing the representation structure is delegated to the appropriate implementation.

## LinkDiscoverer vs. LinkDiscoverers

The two types have similar names but distinct roles:

| Type | Role | Example |
|---|---|---|
| `LinkDiscoverer` | Reads a representation and finds links by relation | `findLinkWithRel("customer", body)` |
| `LinkDiscoverers` | Selects a discoverer based on media type | `getLinkDiscovererFor(MediaType)` |

`LinkDiscoverer` implements a plugin keyed by `MediaType`. It provides methods to find a single link or multiple links in `String` or `InputStream` content. Key methods:

| Method | Result |
|---|---|
| `findLinkWithRel(relation, representation)` | `Optional<Link>` containing the first link if found |
| `findLinksWithRel(relation, representation)` | `Links` containing all links with the relation |
| `findRequiredLinkWithRel(relation, representation)` | `Link`; throws `IllegalArgumentException` if not found |
| `supports(mediaType)` | Indicates whether the discoverer supports that media type |

`LinkDiscoverers` provides two groups of methods:

| Method | Meaning |
|---|---|
| `getLinkDiscovererFor(mediaType)` | Returns `Optional<LinkDiscoverer>` |
| `getRequiredLinkDiscovererFor(mediaType)` | Returns the required discoverer for the media type |

Overloads accept either `String` or `org.springframework.http.MediaType`. Prefer `MediaType` when the response header has already been parsed by Spring.

Structurally, `LinkDiscoverers` is a value object wrapping `PluginRegistry<LinkDiscoverer, MediaType>`. The registry manages registered plugins; `LinkDiscoverers` offers a convenient API for looking up an implementation by media type. Note that `findRequiredLinkWithRel()` accepts a `LinkRelation`, whereas overloads of `findLinkWithRel()` and `findLinksWithRel()` can accept a relation as a `String`.

## Discoverer Selection Flow

The client receives a response, reads the media type in the `Content-Type` header, and asks the registry to select a plugin supporting that format:

```mermaid
flowchart TD
    A["HTTP response"] --> B["Read Content-Type"]
    B --> C["LinkDiscoverers"]
    C --> D{"Matching LinkDiscoverer available?"}
    D -->|"Yes"| E["LinkDiscoverer"]
    D -->|"No"| F["Handle unsupported media type"]
    E --> G["Find link by relation"]
    G --> H["Optional<Link> or Links"]
```

The key point is selecting the discoverer based on the representation the server actually returned. The `Accept` header only expresses the client's preferred format; the server may negotiate and return a different media type. Therefore, use the response's `Content-Type` to select the parser.

## Built-in Implementations

Spring HATEOAS provides several implementations for common hypermedia formats:

| Implementation | Format |
|---|---|
| `HalLinkDiscoverer` | HAL, `application/hal+json` |
| `HalFormsLinkDiscoverer` | HAL-FORMS |
| `CollectionJsonLinkDiscoverer` | Collection+JSON |
| `AlpsLinkDiscoverer` | ALPS |
| `UberLinkDiscoverer` | UBER |
| `JsonPathLinkDiscoverer` | JSONPath foundation for JSON structures |

There is no need to write a custom parser for HAL when the corresponding implementation is already registered. Implementations act as media-type plugins, allowing the registry to pick the right one when a client handles multiple representations.

## Auto-Configuration in Spring Boot

Spring Boot provides auto-configuration for Spring HATEOAS. In an application using Spring Boot and the appropriate starter, the context can supply the `LinkDiscoverers` bean along with the hypermedia components needed by the client.

For a Spring MVC application, the typical dependency is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
}
```

You can inject the registry via constructor:

```java
import org.springframework.hateoas.client.LinkDiscoverers;
import org.springframework.stereotype.Component;

@Component
class HypermediaClientSupport {

    private final LinkDiscoverers linkDiscoverers;

    HypermediaClientSupport(LinkDiscoverers linkDiscoverers) {
        this.linkDiscoverers = linkDiscoverers;
    }
}
```

In a Spring Boot application, you usually do not need to instantiate `LinkDiscoverers` manually. Auto-configuration registers components matching the enabled hypermedia support.

If configuring Spring HATEOAS manually with `@EnableHypermediaSupport`, the framework registers the `LinkDiscoverer` for the configured hypermedia type. When explicitly enabling multiple configurations or using a different web stack from the one serving the API, verify the configuration to ensure the desired discoverer is present in the context.

Dependency note: `spring-boot-starter-hateoas` is intended for Spring MVC. For Spring WebFlux applications, use `spring-boot-starter-webflux` together with `org.springframework.hateoas:spring-hateoas` instead of combining the MVC HATEOAS starter with WebFlux.

## Selecting a Discoverer from Content-Type

The example below takes the body and content type from an HTTP response already fetched by the client:

```java
import java.util.Optional;

import org.springframework.http.MediaType;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverers;
import org.springframework.stereotype.Component;

@Component
class OrderLinkReader {

    private final LinkDiscoverers discoverers;

    OrderLinkReader(LinkDiscoverers discoverers) {
        this.discoverers = discoverers;
    }

    Optional<Link> findCustomerLink(
            MediaType contentType,
            String responseBody) {

        return discoverers.getLinkDiscovererFor(contentType)
            .flatMap(discoverer ->
                discoverer.findLinkWithRel("customer", responseBody)
            );
    }
}
```

The method returns `Optional<Link>` in both cases—when no compatible discoverer exists and when the relation is not found. This is appropriate when the link is optional in the API contract.

If the application requires the media type to be supported, you can use `getRequiredLinkDiscovererFor()`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.client.LinkDiscoverer;

LinkDiscoverer discoverer =
    discoverers.getRequiredLinkDiscovererFor(contentType);

Link self = discoverer.findRequiredLinkWithRel(
    LinkRelation.of("self"),
    responseBody
);
```

Here there are two mandatory conditions:

1. The registry must have a discoverer supporting `contentType`.
2. The representation must contain the `self` relation.

If either condition is not met, processing throws an error. Only use the required variant when the application contract strictly mandates that the link exist; otherwise, handle the `Optional` result so the client can respond appropriately.

## Finding a Single Link vs. Finding Multiple Links

A relation often has only one link in a representation, such as `self` or `profile`. Use `findLinkWithRel()`:

```java
Optional<Link> self = discoverer.findLinkWithRel(
    "self",
    responseBody
);

self.ifPresent(link ->
    System.out.println(link.getHref())
);
```

A relation can also appear multiple times, such as a collection linking to several resources of the same kind or a representation offering multiple choices. Use `findLinksWithRel()` to retrieve all of them:

```java
import org.springframework.hateoas.Links;

Links payments = discoverer.findLinksWithRel(
    "payment",
    responseBody
);

payments.forEach(link ->
    System.out.println(link.getHref())
);
```

Do not use `findLinkWithRel()` if the logic needs to process all links sharing a relation. The singular method returns only the first matching link; appearance order should not become an implicit business rule in the client.

If a relation is required to exist, use `findRequiredLinkWithRel()`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link self = discoverer.findRequiredLinkWithRel(
    LinkRelation.of("self"),
    responseBody
);
```

This method throws `IllegalArgumentException` if the link is not found. In a real application, you can catch the error at the integration boundary to translate it into a contextual API communication error, log the media type and missing relation, and return an appropriate error to the caller.

## Discovering Links in HAL Embedded Resources

HAL can place sub-representations inside `_embedded`. A standard `HalLinkDiscoverer` looks up links according to HAL structure; if you need to recursively search links inside embedded sections as well, use `inspectEmbeddeds()`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

String body = """
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "_links": {
          "self": { "href": "/orders/42" },
          "customer": { "href": "/customers/7" }
        }
      }
    ]
  }
}
""";

LinkDiscoverer embeddedAware =
    new HalLinkDiscoverer().inspectEmbeddeds();

Link customer = embeddedAware
    .findRequiredLinkWithRel(LinkRelation.of("customer"), body);
```

`inspectEmbeddeds()` returns a new discoverer capable of searching HAL links recursively, including links inside `_embedded`. This feature is useful when a client needs to read links located inside items of an embedded collection.

When working with collections, be clear about whether you want to search links at the root representation or inside a specific embedded item. If multiple items share the `self` relation, searching the entire document may return the first link in traversal order. For logic that processes individual items, iterate over each child representation and discover links within that item's scope.

## Instantiating HalLinkDiscoverer Manually

When working only with HAL in a small snippet or unit test, you can instantiate it directly:

```java
import java.util.Optional;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

String body = """
{
  "_links": {
    "foo": { "href": "/foo/bar" }
  }
}
""";

LinkDiscoverer halDiscoverer = new HalLinkDiscoverer();

Optional<Link> foo = halDiscoverer.findLinkWithRel("foo", body);
```

The default constructor of `HalLinkDiscoverer` supports `MediaTypes.HAL_JSON`. Direct instantiation is useful for unit tests or a client fixed to one media type. If the application needs multiple media types or needs to pick an implementation based on responses, use `LinkDiscoverers` to avoid managing a parser list manually.

## Integrating with an HTTP Client

`LinkDiscoverers` only selects link parsers; it does not send HTTP requests on its own, deserialize full domain objects, or automatically follow links to the next request. A client can combine it with `WebClient` or `RestTemplate`:

1. Send a request to the entry point.
2. Read the response body and `Content-Type` header.
3. Use `LinkDiscoverers` to select a `LinkDiscoverer`.
4. Locate the needed relation.
5. Use the HTTP client to send a request to the URI in the link.

Spring HATEOAS provides `HypermediaWebClientConfigurer` and `HypermediaRestTemplateConfigurer` to register the appropriate message converters when you need to deserialize representations into hypermedia models. If you only need to locate links from raw JSON, you can use `LinkDiscoverer` directly; if you need to map responses into `EntityModel<T>` or `CollectionModel<T>`, configure converters for the corresponding media type.

A discovered link can also be a URI template. `LinkDiscoverer` returns a `Link` along with template metadata; it does not fill in variables automatically. The client can check `isTemplated()`, read variable names with `getVariableNames()`, and expand the link with `expand()`:

Assume `discoverer` has been selected based on the response's media type and `responseBody` contains the representation to read:

```java
import java.util.Map;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link search = discoverer.findRequiredLinkWithRel(
    LinkRelation.of("search"),
    responseBody
);

String searchUri = search.expand(
    Map.of("status", "OPEN", "page", 0)
).getHref();
```

Only provide variables that the URI template expects. If required variables are missing, the client cannot produce a complete URI to send the request.

### Link Discovery and Traverson

`Traverson` is a higher-level abstraction for stepping through multiple relation-based navigation hops. Internally, it uses link discoverers to find links and follow the next URI. You can choose:

| Need | Suitable API |
|---|---|
| Find a link in the current body | `LinkDiscoverer` |
| Select a parser by media type | `LinkDiscoverers` |
| Step through a relation chain and send the next request | `Traverson` |
| Deserialize a representation into a typed model | `HttpMessageConverter` and `TypeReferences` |

You do not need `Traverson` if you only want to inspect a single link in a response. Conversely, if the client needs to traverse multiple hops, writing your own HTTP and discovery loop duplicates functionality that `Traverson` already provides.

## Registering a Discoverer for a Custom Media Type

If an application uses a custom hypermedia media type, you can write a `LinkDiscoverer` implementation to parse that format's link structure. The implementation should:

- Declare the media type it supports via the plugin mechanism `supports(MediaType)`.
- Implement lookup for single or multiple links by relation.
- Convert the media type's link data into Spring HATEOAS `Link` objects.
- Handle missing relations and invalid representation content consistently.
- Be registered in the plugin registry used by `LinkDiscoverers` so the registry can select it.

Do not register a discoverer for a media type it cannot parse accurately. If two implementations both claim support for the same media type, review the plugin configuration to avoid ambiguous selection.

Most applications do not need to write a custom discoverer because Spring HATEOAS already ships implementations for common formats. Only extend it when the API genuinely uses an unsupported hypermedia structure.

## Testing LinkDiscoverers

You can test HAL link discovery directly using `HalLinkDiscoverer`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

class HalLinkDiscovererTest {

    private final LinkDiscoverer discoverer = new HalLinkDiscoverer();

    @Test
    void findsLinkByRelation() {
        String body = """
            {
              "_links": {
                "customer": { "href": "/customers/7" }
              }
            }
            """;

        Link customer = discoverer
            .findRequiredLinkWithRel(LinkRelation.of("customer"), body);

        assertThat(customer.getHref()).isEqualTo("/customers/7");
    }

    @Test
    void returnsEmptyWhenOptionalRelationIsMissing() {
        String body = """
            {
              "_links": {
                "self": { "href": "/orders/42" }
              }
            }
            """;

        assertThat(discoverer.findLinkWithRel("cancel", body)).isEmpty();
    }
}
```

In a Spring Boot integration test, you can inject `LinkDiscoverers` to confirm the registry has a discoverer for the application's media type:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.LinkDiscoverers;

@SpringBootTest
class LinkDiscoverersConfigurationTest {

    @Autowired
    LinkDiscoverers discoverers;

    @Test
    void hasDiscovererForHalJson() {
        assertThat(discoverers.getLinkDiscovererFor(MediaTypes.HAL_JSON))
            .isPresent();
    }
}
```

Additional test cases to cover:

- Unsupported media types return `Optional.empty()` from `getLinkDiscovererFor()`.
- An optional relation absent from the body returns `Optional.empty()`.
- A required relation absent from the body causes `findRequiredLinkWithRel()` to throw `IllegalArgumentException`.
- A relation appearing multiple times is retrieved completely by `findLinksWithRel()`.
- Links inside `_embedded` are found when using a discoverer from `inspectEmbeddeds()`.
- A malformed body is handled as a parse error rather than being treated as a missing relation.

## Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Using a single `LinkDiscoverer` for every media type | Parser does not understand other representation structures | Select an implementation via `LinkDiscoverers` by `Content-Type` |
| Selecting parser by `Accept` instead of response `Content-Type` | Parser may not match the format returned by the server | Use the actual media type from the response |
| Assuming the registry always has a parser | Client fails when the API returns a new media type | Use `getLinkDiscovererFor()` and handle `Optional.empty()` |
| Using the required method for optional links | Missing relation breaks the processing flow | Use `findLinkWithRel()` and check `Optional` |
| Fetching only one link when a relation has multiple results | Client ignores remaining options | Use `findLinksWithRel()` |
| Searching embedded links with the default discoverer | Links in `_embedded` are not searched recursively | Use `HalLinkDiscoverer.inspectEmbeddeds()` |
| Thinking discovery sends requests automatically | Client only gets a `Link` object without navigating | Use an HTTP client or `Traverson` to follow the href |
| Hardcoding `_links` structure in the client | Code becomes locked to HAL | Use the `LinkDiscoverer` abstraction |
| Ignoring relative URIs | Client may send requests to the wrong host or path | Resolve href against the response's URI before sending the next request |

## Summary

`LinkDiscoverer` parses a representation and finds links by relation; `LinkDiscoverers` selects the implementation matching a media type. Use the response's `Content-Type` to pick the parser, then use `findLinkWithRel()`, `findLinksWithRel()`, or `findRequiredLinkWithRel()` depending on how strictly the link is required. For HAL embedded resources, `inspectEmbeddeds()` supports recursive link lookup. Spring Boot can auto-configure the registry bean; only write a custom discoverer when the application uses a custom media type. Link discovery only finds the link's URI and metadata; an HTTP client or `Traverson` performs the next navigation step.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [LinkDiscoverers API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverers.html)
- [LinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [HalLinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalLinkDiscoverer.html)
- [Spring Boot – Spring HATEOAS auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
