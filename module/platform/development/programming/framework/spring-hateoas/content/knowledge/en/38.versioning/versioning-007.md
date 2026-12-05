# Deprecation Links

APIs often have to maintain resources and endpoints for many years. When a URI or navigation path is no longer recommended, the server needs to inform clients and provide transition guidance. Removing a link or changing a URI immediately can cause active clients to fail without time to prepare.

Spring HATEOAS supports deprecation metadata on `Link` objects. With HAL, this metadata is serialized as the `deprecation` property of a link object. Clients can read the documentation URL there to learn that the link will be removed and how to transition to the new option. Alongside HAL's mechanism, RFC 9745 defines the `Deprecation` HTTP response header and the `deprecation` link relation; RFC 8594 defines `Sunset` and the `sunset` link relation to announce when a resource is expected to stop responding.

This lesson focuses on advertising deprecation links with Spring HATEOAS, distinguishing single-link metadata from resource lifecycle status, and building a transition path discoverable through hypermedia.

## Objectives

After this lesson, you will be able to:

- Explain deprecation and why advance notice is needed before removing an API.
- Use `Link.withDeprecation()` to attach a deprecation guidance URL to a HAL link.
- Distinguish the `deprecation` property of a HAL link object from the `deprecation` link relation.
- Advertise a deprecation documentation link using `LinkRelation.of("deprecation")`.
- Use the `Deprecation` HTTP response header per RFC 9745.
- Distinguish the deprecation date from the sunset date per RFC 8594.
- Publish replacement links and migration guides.
- Test deprecation metadata and headers in responses.
- Plan API retirement while continuing to support active clients.

## What Is Deprecation?

Deprecation is an announcement that a resource, endpoint, version, or API capability is no longer recommended for use. The server encourages clients to move to an alternative, though marking something deprecated does not by itself alter how the resource behaves.

For example, a system has an endpoint:

~~~text
GET /api/v1/orders
~~~

After releasing API v2, the v1 endpoint can continue operating during a transition period. The server can:

- Keep the v1 endpoint active so existing clients continue working.
- Announce that the v1 path is or will be deprecated.
- Provide a link to documentation explaining the changes.
- Publish a link to the replacement resource or version.
- Provide an expected end-of-service date if a sunset plan exists.

Deprecation signals to client developers that they need to plan a migration. It does not mean the resource has been deleted, is no longer valid, or is guaranteed to stop working immediately on the announced date.

## Three Concepts to Distinguish

In a hypermedia API, there are three related mechanisms that do not replace each other:

| Mechanism | Scope | Purpose |
|---|---|---|
| `deprecation` property on a HAL link | A single link object | Indicates that the link is scheduled for removal and points to explanatory documentation |
| `Deprecation` header and `deprecation` relation | The resource in the response | Announces that the resource is or will be deprecated, and links to policy documentation |
| `Sunset` header and `sunset` relation | The resource or documented service scope | Indicates when the resource is expected to become unresponsive and where to find the sunset policy |

A single response can combine multiple mechanisms. For example, a HAL representation can mark a v1 link with the `deprecation` property, add a `deprecation` link relation pointing to a migration guide, while the HTTP response carries `Deprecation` and `Sunset` headers.

## The deprecation Property on a HAL Link

HAL defines an optional `deprecation` property on link objects. When present, it indicates that the link will be removed in the future. Its value is a URL that should provide further details about the deprecation. Clients should notify operators or developers when following that link, such as logging a warning along with the guidance URL.

Spring HATEOAS provides `Link.withDeprecation(String)` to create a new link with this property:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link legacyOrders = Link.of(
        "/api/v1/orders",
        IanaLinkRelations.COLLECTION)
    .withDeprecation(
        "https://developer.example.com/migrations/orders-v1");
~~~

`Link` is an immutable value object. `withDeprecation()` returns a new `Link` instance; therefore you must retain the return value as shown above. The `getDeprecation()` method reads back the attached URL.

The HAL representation can be serialized as follows:

~~~json
{
  "_links": {
    "collection": {
      "href": "/api/v1/orders",
      "deprecation": "https://developer.example.com/migrations/orders-v1"
    }
  }
}
~~~

The `deprecation` property is not an expiration date. It is a URL where clients can learn about the deprecation, including reasons, scope, timeline, and alternatives. Without reliable documentation at that URL, the metadata will not help clients plan migration.

### When should you attach the deprecation property?

Attach this property to a link when that link itself will be removed or replaced. For example:

- A link to an API v1 endpoint that will be removed after a transition window.
- A link to an old collection that will be replaced by a new collection URI.
- A link to an old operation that will be replaced by a new affordance or action resource.

Do not attach this property to every link just because one endpoint in the system is deprecated. Only mark the links that clients need to know will be removed. If the entire current resource is deprecated, consider also sending the `Deprecation` header per RFC 9745.

## The deprecation Property vs. the deprecation Link Relation

Two uses of the word `deprecation` are easily confused:

1. `Link.withDeprecation(uri)` attaches a `deprecation` property to a link object. The link's relation remains unchanged, such as `collection`.
2. `Link.of(uri, LinkRelation.of("deprecation"))` creates a link whose relation is `deprecation`, meaning the link points to documentation about the current resource being deprecated.

Example:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link deprecationGuide = Link.of(
    "https://developer.example.com/migrations/orders-v1",
    LinkRelation.of("deprecation"));
~~~

In a HAL response, the link can be represented as:

~~~json
{
  "_links": {
    "deprecation": {
      "href": "https://developer.example.com/migrations/orders-v1",
      "type": "text/html",
      "title": "Orders API v1 Migration Guide"
    }
  }
}
~~~

The `deprecation` relation is registered by RFC 9745 in the IANA Link Relation Types Registry. Spring HATEOAS 3.1.2 provides `LinkRelation.of()` to create relations by name; `IanaLinkRelations` currently does not have `DEPRECATION` or `SUNSET` constants, so use `LinkRelation.of("deprecation")` and `LinkRelation.of("sunset")` for these two relations.

You can advertise both mechanisms together:

~~~java
Link legacyOrders = Link.of(
        "/api/v1/orders",
        IanaLinkRelations.COLLECTION)
    .withDeprecation(
        "https://developer.example.com/migrations/orders-v1");

Link deprecationGuide = Link.of(
    "https://developer.example.com/migrations/orders-v1",
    LinkRelation.of("deprecation"));
~~~

The first link tells clients the old collection will be removed and where to read more. The second link provides an explicit navigation relation to deprecation documentation for the current resource.

## Advertising Deprecation Links in Spring HATEOAS Representations

An API root or resource can advertise the old collection, replacement collection, and migration guide:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiRootController {

    @GetMapping("/")
    EntityModel<ApiRoot> root() {
        Link legacyOrders = Link.of(
                "/api/v1/orders",
                IanaLinkRelations.COLLECTION)
            .withDeprecation(
                "https://developer.example.com/migrations/orders-v1");

        Link currentOrders = Link.of(
            "/api/v2/orders",
            IanaLinkRelations.SUCCESSOR_VERSION);

        Link migrationGuide = Link.of(
            "https://developer.example.com/migrations/orders-v1",
            LinkRelation.of("deprecation"))
            .withType("text/html")
            .withTitle("Orders API v1 Migration Guide");

        return EntityModel.of(
            new ApiRoot("Orders API"),
            legacyOrders,
            currentOrders,
            migrationGuide
        );
    }
}

record ApiRoot(String name) {
}
~~~

In this example, the `collection` relation points to the v1 collection; the link's `deprecation` property points to documentation explaining the removal of that link. The `successor-version` relation points to the next version. The `deprecation` relation points to documentation about the deprecation of the current resource.

The resulting HAL response might look like:

~~~json
{
  "name": "Orders API",
  "_links": {
    "collection": {
      "href": "/api/v1/orders",
      "deprecation": "https://developer.example.com/migrations/orders-v1"
    },
    "successor-version": {
      "href": "/api/v2/orders"
    },
    "deprecation": {
      "href": "https://developer.example.com/migrations/orders-v1",
      "type": "text/html",
      "title": "Orders API v1 Migration Guide"
    }
  }
}
~~~

When a relation has only one link, Spring HATEOAS usually serializes the link object directly. If the same relation has multiple links, HAL may serialize them as an array of link objects. Clients must follow the media type's rules instead of assuming every relation is always a single object.

### Advertising replacement links

When a new endpoint exists, provide a replacement link in the same representation or in the migration documentation. For resource versions, you can use standard relations:

- `successor-version`: resource containing the next version.
- `predecessor-version`: resource containing the previous version.
- `version-history`: resource containing the version history.

Spring HATEOAS provides corresponding constants in `IanaLinkRelations`. They help clients understand version relationships without parsing path names such as `/v1/` or `/v2/`.

Example:

~~~java
Link successor = Link.of(
    "/api/v2/orders",
    IanaLinkRelations.SUCCESSOR_VERSION);
~~~

A replacement link does not automatically convert payloads or requests. Clients still need to read the migration guide to understand changes in fields, semantics, validation, permissions, and how to invoke actions.

## The Deprecation HTTP Response Header per RFC 9745

RFC 9745 defines the `Deprecation` header so servers can announce that the resource in the response context is or will be deprecated. The header value is a Structured Field Date, represented by `@` followed by Unix seconds.

Example:

~~~http
Deprecation: @1782863999
~~~

The value can point to a date in the future or in the past:

- Date in the future: the resource will become deprecated at that time.
- Date in the past: the resource was deprecated at that time.

This header applies to the resource identified by the response's URI. It is not a header for describing an arbitrary link inside the body.

### Adding headers with Spring MVC

Spring HATEOAS builds the hypermedia body; Spring MVC `ResponseEntity` can attach HTTP response headers. Example:

~~~java
import java.time.Instant;

import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LegacyOrdersController {

    private static final Instant DEPRECATION_DATE =
        Instant.parse("2026-06-30T23:59:59Z");

    @GetMapping("/api/v1/orders")
    ResponseEntity<String> all() {
        HttpHeaders headers = new HttpHeaders();
        headers.set(
            "Deprecation",
            "@" + DEPRECATION_DATE.getEpochSecond());
        headers.add(
            "Link",
            "<https://developer.example.com/migrations/orders-v1>; rel=\"deprecation\"; type=\"text/html\"");

        return ResponseEntity.ok()
            .headers(headers)
            .body("Legacy orders response");
    }
}
~~~

The example uses a `String` body to focus on headers. In a HATEOAS application, return `EntityModel`, `CollectionModel`, or `PagedModel` instead of a string; adding headers works the same way.

The `Link` header here uses the `deprecation` relation per RFC 9745. You can include `title` or `type` so clients know the document format at the target URI.

### The deprecation relation can appear before the header

RFC 9745 permits advertising the `deprecation` link relation before the resource is formally deprecated. For example, an API can publish a policy stating that resources receive at least 90 days' advance notice. Once the deprecation start date arrives, the server begins adding the `Deprecation` header.

This helps clients discover API lifecycle policies and plan early. The presence of a `deprecation` relation does not by itself assert that the resource is already deprecated.

## Sunset: When a Resource Is Expected to Stop Responding

Deprecation and sunset are two distinct milestones:

- Deprecation: the resource is no longer recommended for use.
- Sunset: the resource is expected to become unresponsive at a future point in time.

RFC 8594 defines the `Sunset` header, formatted as an HTTP-date:

~~~http
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
~~~

Sunset is an expected signal, not an absolute guarantee that the resource will certainly stop working at that exact instant. After the sunset time, the server may return `410 Gone`, `404 Not Found`, a redirect, or another behavior documented in the migration policy.

RFC 8594 also registers the `sunset` relation. This relation points to documentation about the retirement policy, upcoming sunset details, or mitigation options:

~~~java
Link sunsetPolicy = Link.of(
    "https://developer.example.com/policies/api-retirement",
    LinkRelation.of("sunset"));
~~~

In HAL:

~~~json
{
  "_links": {
    "sunset": {
      "href": "https://developer.example.com/policies/api-retirement",
      "type": "text/html",
      "title": "API Retirement Policy"
    }
  }
}
~~~

The `sunset` relation can be advertised before the `Sunset` header, similar to how the `deprecation` relation can precede the `Deprecation` header.

### Combining Deprecation and Sunset

RFC 9745 allows using both headers together. The `Sunset` timestamp must not be earlier than the `Deprecation` timestamp.

Example:

~~~http
Deprecation: @1782863999
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
Link: <https://developer.example.com/migrations/orders-v1>; rel="deprecation"; type="text/html"
Link: <https://developer.example.com/policies/api-retirement>; rel="sunset"; type="text/html"
~~~

Clients can use this information to:

- Warn development teams about deprecated APIs.
- Prioritize migration before the sunset date.
- Follow guidance documentation and replacement versions.
- Avoid introducing new dependencies on resources scheduled for removal.

Do not use `Sunset` merely to say an API is no longer recommended. If the API will remain operational indefinitely with no planned shutdown, only advertise deprecation when appropriate.

## Combining Metadata in One Response

A controller can publish metadata at both the HTTP layer and the representation layer. The following example illustrates adding `Deprecation`, `Sunset`, two HTTP `Link` headers, and HAL links:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LegacyOrderCatalogController {

    private static final Instant DEPRECATION_DATE =
        Instant.parse("2026-06-30T23:59:59Z");

    private static final Instant SUNSET_DATE =
        Instant.parse("2027-06-30T23:59:59Z");

    @GetMapping("/api/v1/order-catalog")
    ResponseEntity<EntityModel<OrderCatalog>> catalog() {
        String migrationUri =
            "https://developer.example.com/migrations/orders-v1";
        String sunsetPolicyUri =
            "https://developer.example.com/policies/api-retirement";

        Link legacy = Link.of(
                "/api/v1/order-catalog",
                IanaLinkRelations.SELF)
            .withDeprecation(migrationUri);

        Link successor = Link.of(
            "/api/v2/order-catalog",
            IanaLinkRelations.SUCCESSOR_VERSION);

        Link deprecation = Link.of(
                migrationUri,
                LinkRelation.of("deprecation"))
            .withType(MediaType.TEXT_HTML_VALUE);

        Link sunset = Link.of(
                sunsetPolicyUri,
                LinkRelation.of("sunset"))
            .withType(MediaType.TEXT_HTML_VALUE);

        EntityModel<OrderCatalog> body = EntityModel.of(
            new OrderCatalog("Legacy order catalog"),
            legacy,
            successor,
            deprecation,
            sunset
        );

        HttpHeaders headers = new HttpHeaders();
        headers.set(
            "Deprecation",
            "@" + DEPRECATION_DATE.getEpochSecond());
        headers.set(
            "Sunset",
            DateTimeFormatter.RFC_1123_DATE_TIME.format(
                SUNSET_DATE.atZone(ZoneOffset.UTC)));
        headers.add(
            "Link",
            "<" + migrationUri + ">; rel=\"deprecation\"; type=\"text/html\"");
        headers.add(
            "Link",
            "<" + sunsetPolicyUri + ">; rel=\"sunset\"; type=\"text/html\"");

        return ResponseEntity.ok()
            .headers(headers)
            .body(body);
    }
}

record OrderCatalog(String name) {
}
~~~

This example illustrates how to combine metadata layers. In a real application, load deprecation dates, sunset dates, and documentation URIs from API lifecycle configuration rather than hard-coding them in controllers. If the sunset date changes, all related headers and documentation must be updated in sync.

Note: the example attaches the `deprecation` property to the `self` link because the v1 API resource itself is going to be removed. If only another link in the representation is deprecated, attach the metadata to that specific link. The `Deprecation` header communicates the lifecycle of the response's resource.

## Planning Migration

A deprecation plan can be divided into phases:

| Phase | Server behavior | What clients should do |
|---|---|---|
| Plan announcement | Deprecation or sunset documentation links present; date headers not necessarily set yet | Discover policy and prepare changes |
| Deprecation start | Send `Deprecation` header, keep resource operational | Stop adding new dependencies, begin migration |
| Transition period | Maintain old API, advertise successor links and guidance | Gradually shift traffic to the new API |
| Before sunset | Also send `Sunset` header, highlight end-of-service time | Finish migration and verify in production |
| After sunset | Execute published policy, e.g., `410 Gone` or redirect | Do not continue depending on the old endpoint |

Publish:

- Reason for deprecation and scope of affected resources.
- Deprecation start date.
- Sunset date if determined.
- URI or relation to the replacement version.
- Changes to schemas, semantics, authentication, authorization, and affordances.
- Instructions for handling differences that cannot be converted automatically.
- Contact channel for client developers if questions arise.

If a sunset date has not been decided, do not invent an arbitrary placeholder date. You can publish policy documentation and the `Deprecation` header without sending `Sunset`.

## Testing Deprecation Metadata

HAL representation tests should verify that deprecated links carry the `deprecation` property and replacement links are published:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
class LegacyOrderCatalogTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesDeprecationAndSuccessorLinks() throws Exception {
        mockMvc.perform(get("/api/v1/order-catalog")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.deprecation")
                .value("https://developer.example.com/migrations/orders-v1"))
            .andExpect(jsonPath("$._links.successor-version.href")
                .value("/api/v2/order-catalog"))
            .andExpect(jsonPath("$._links.deprecation.href")
                .value("https://developer.example.com/migrations/orders-v1"))
            .andExpect(jsonPath("$._links.sunset.href")
                .value("https://developer.example.com/policies/api-retirement"));
    }
}
~~~

Testing HTTP headers:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/v1/order-catalog")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string("Deprecation", "@1782863999"))
    .andExpect(header().string(
        "Sunset",
        "Wed, 30 Jun 2027 23:59:59 GMT"))
    .andExpect(header().string(
        "Link",
        containsString("rel=\"deprecation\"")));
~~~

Dates in assertions must match the application's configuration. If using a dynamic clock or dynamic configuration, inject a `Clock` or a properties bean so tests can fix timestamps and avoid depending on the current date when tests run.

Additional tests to include:

- API v1 responses include the `Deprecation` header with a valid Structured Field Date value.
- API v1 responses include the `deprecation` relation pointing to the migration guide.
- API v1 responses include the `successor-version` relation pointing to the replacement API.
- The `Sunset` header is not earlier than the deprecation date.
- API v2 does not carry deprecated metadata unless planned.
- Old endpoints continue operating during the announced transition window.
- Post-sunset behavior matches the documented policy.

## Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Confusing `Link.withDeprecation()` with the `deprecation` relation | Clients cannot find docs by relation or miss that the old link will be removed | Use the link property and the relation to documentation for their respective purposes |
| Assuming deprecated means already shut down | Clients may stop calling the resource prematurely | Maintain behavior during the announced deprecation period |
| Using `Sunset` as the deprecation start date | Clients misread when the resource stopped being recommended | Use `Deprecation` for the deprecation date and `Sunset` for the expected unresponsive date |
| Using HTTP-date format for the `Deprecation` header | Value does not match RFC 9745 Structured Field Date | Use `@` followed by a Unix timestamp |
| Using a Unix timestamp for the `Sunset` header | Value does not match RFC 8594 HTTP-date | Use HTTP-date format in UTC |
| Setting the sunset date before the deprecation date | Violates the chronological ordering required by RFC 9745 | Ensure sunset is not earlier than deprecation |
| Announcing only a date with no guidance | Clients know the old endpoint is going away but not where to migrate | Provide a migration guide and successor link |
| Hard-coding dates across multiple controllers | Headers and docs drift out of sync when schedules change | Manage lifecycle metadata centrally via configuration |
| Trusting a deprecation link as proof of document authenticity | Clients could follow untrusted documentation URIs | Use HTTPS and verify documentation sources before automatically applying guidance |
| Removing endpoints immediately after sending headers | Clients have no time to migrate | Maintain the transition period per published policy |

## Key Takeaways

`Link.withDeprecation(uri)` marks a HAL link as slated for future removal and provides a documentation URL. The `deprecation` relation per RFC 9745 points to deprecation documentation for the resource in the current context; the `Deprecation` header announces when the resource was or will be deprecated. `Sunset` per RFC 8594 indicates when the resource is expected to become unresponsive, while the `sunset` relation points to the retirement policy. Deprecation does not change resource behavior by itself. Publish successor links, migration guides, and consistent timelines; test both HAL metadata and HTTP headers before executing a retirement roadmap.

## References

- [Spring HATEOAS – Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS – HAL LinkMixin API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/LinkMixin.html)
- [RFC 9745 – The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html)
- [RFC 8594 – The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html)
- [JSON Hypertext Application Language – Link Objects](https://datatracker.ietf.org/doc/draft-kelly-json-hal/11/)
- [Spring Framework – StandardApiVersionDeprecationHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/accept/StandardApiVersionDeprecationHandler.html)
