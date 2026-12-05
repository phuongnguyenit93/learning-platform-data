# Profile Relations

A custom relation tells a client what type of resource or operation a link leads to. Sometimes, however, the relation name and media type are not enough to explain the vocabulary, data conventions, or business semantics of a representation. In such cases, the API can publish a profile to describe the additional semantics that the representation conforms to.

Web Linking defines the standard `profile` relation to express the relationship between the current representation and its profile. Spring HATEOAS provides `IanaLinkRelations.PROFILE` to create this link. A profile can be described using ALPS (Application-Level Profile Semantics), a media type for semantic metadata about resources. Spring HATEOAS provides the value objects `Alps`, `Descriptor`, `Doc`, and `Ext` to build ALPS documents directly in a controller.

This lesson focuses on publishing profile links in representations, building ALPS documents, and distinguishing profiles from custom relation URIs/CURIEs.

## Objectives

After this lesson, you will be able to:

- Explain the meaning of the IANA `profile` link relation under RFC 6906.
- Distinguish a profile URI, a profile link, and a custom link relation.
- Use `IanaLinkRelations.PROFILE` to publish a profile from a representation.
- Build an ALPS document using the Spring HATEOAS API.
- Describe data properties and operation semantics with ALPS descriptors.
- Serve ALPS with the `application/alps+json` media type.
- Test profile links and ALPS documents in HTTP responses.
- Design stable profile URIs to support clients and API evolution.

## What Is a Profile?

A profile describes additional semantics of a representation, such as:

- Conventions and constraints on data fields.
- The business meaning of a property.
- The vocabulary clients can use to interpret the data.
- Meaningful operations or states within the business domain.

According to RFC 6906, a profile supplements semantics that the base media type does not describe. A profile must not alter the basic semantics of the representation for clients that do not recognize that profile. As a result, clients that only understand the media type can still process the representation according to its baseline rules, while profile-aware clients can apply specialized rules.

For example, two APIs may both return JSON or HAL and include a `status` field. The media type explains how to parse the data structure, but it does not fully explain what `PENDING_REVIEW`, `READY_TO_SHIP`, or `CANCELLED` mean in business terms. A profile can define that vocabulary and those state conventions.

A profile is identified by a URI. This URI primarily serves as an identifier; it is not required to be dereferenceable like a web page. However, if the API can serve machine-readable or developer-readable documentation at that URI, clients can discover semantics more easily.

## The IANA profile Link Relation

RFC 6906 registers the `profile` relation. This relation indicates that a resource representation conforms to a specific profile without changing the representation's baseline semantics.

In Spring HATEOAS, use the `IanaLinkRelations.PROFILE` constant:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link profileLink = Link.of(
    "https://api.example.test/profiles/orders",
    IanaLinkRelations.PROFILE
);
```

When serialized as HAL, the link may appear as follows:

```json
{
  "_links": {
    "profile": {
      "href": "https://api.example.test/profiles/orders"
    }
  }
}
```

The client sees the `profile` relation and knows the target URI identifies the profile to which the representation conforms. This is a standard IANA relation, not a custom relation invented by the API.

### Attaching a Profile Link to a Representation

A representation can contain a `self` link, business links, and a `profile` link. Example:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;

EntityModel<OrderView> model = EntityModel.of(
    order,
    Link.of("/orders/42").withSelfRel(),
    Link.of("/profiles/orders", IanaLinkRelations.PROFILE)
        .withType(MediaTypes.ALPS_JSON_VALUE)
        .withTitle("Semantics of the order resource")
);
```

`withType(MediaTypes.ALPS_JSON_VALUE)` indicates the media type the client can expect at the profile resource. `withTitle()` adds a human-readable label. When returning the model as HAL, the response may have this structure:

```json
{
  "id": 42,
  "status": "READY_TO_SHIP",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "profile": {
      "href": "/profiles/orders",
      "type": "application/alps+json",
      "title": "Semantics of the order resource"
    }
  }
}
```

In a real application, use `WebMvcLinkBuilder` or `WebFluxLinkBuilder` to build URIs from controller mappings instead of manually concatenating paths. Example:

```java
Link profileLink = linkTo(ProfileController.class)
    .slash("orders")
    .withRel(IanaLinkRelations.PROFILE)
    .withType(MediaTypes.ALPS_JSON_VALUE);
```

This snippet assumes `ProfileController` has a class-level mapping of `/profiles` and the profile method is mapped to `/orders`.

## How Does a Profile Relation Differ from a Custom Relation?

A profile link and a custom relation URI answer two different questions:

| Mechanism | Question Answered for the Client | Example |
|---|---|---|
| Custom relation | What resource type or operation does this link lead to? | `ex:cancel`, `ex:payments` |
| Profile relation | What vocabulary or additional semantics does the current representation follow? | `profile` pointing to `/profiles/orders` |
| Profile URI | By what URI is the profile identified? | `https://api.example.test/profiles/orders` |
| ALPS descriptor | What does a term or operation in the profile mean? | `status`, `cancelOrder`, `createOrder` |

For example, the `ex:cancel` relation might point to the order cancellation endpoint. The representation's profile explains what `cancel` means in the order domain, which state conditions allow cancellation, and related terms.

A custom link relation should be identified by a unique URI, or shortened with a CURIE in HAL. A profile does not replace the relation of an action link. If clients need to discover a cancel operation, the API must still publish a link with the corresponding relation; the profile only supplements semantic documentation for the API's vocabulary.

### Distinguishing rel=profile from Link.withProfile

Spring HATEOAS has two APIs that are easy to confuse:

- `withRel(IanaLinkRelations.PROFILE)` sets the link's relation to `profile`. This is how you publish a link to the current representation's profile.
- `withProfile(uri)` sets the `profile` attribute on the link object itself. This attribute describes the profile associated with the link's target in representations that support that attribute.

Example:

```java
Link profileRelation = Link.of(
    "/profiles/orders",
    IanaLinkRelations.PROFILE
);

Link customerLink = Link.of("/customers/7", "customer")
    .withProfile("https://api.example.test/profiles/customer");
```

These two links have different meanings. The first has the `profile` relation, so it advertises the profile of the current representation. The second still has the `customer` relation; its `profile` attribute provides metadata about the profile of the target resource the link points to.

If the goal is to tell clients which profile the current representation conforms to, publish a link with the `profile` relation. Do not use `withProfile()` as if it automatically creates a `profile` relation.

In HAL, the `profile` attribute on a link object can be serialized as its own property:

```json
{
  "_links": {
    "customer": {
      "href": "/customers/7",
      "profile": "https://api.example.test/profiles/customer"
    }
  }
}
```

Here the relation is still `customer`. The `profile` property only describes the profile associated with the link's target resource.


## What Is ALPS?

ALPS (Application-Level Profile Semantics) is a media type used to provide profile-based metadata for another resource. An ALPS document describes application semantics independently of the media type representing the resource. Thus, the same profile can explain HAL, Collection+JSON, Siren, or another application-specific format.

Spring HATEOAS supports ALPS through the package:

```java
org.springframework.hateoas.mediatype.alps
```

Key types:

| Type | Role |
|---|---|
| `Alps` | Root ALPS document containing version, doc, and descriptors |
| `Descriptor` | Describes a term, property, or operation semantics |
| `Doc` | Textual description section or documentation link |
| `Ext` | Reference to external metadata extensions |
| `Type` | Classifies descriptors such as `SEMANTIC`, `SAFE`, `IDEMPOTENT`, `UNSAFE` |
| `Format` | Content format of the `Doc` section, e.g., `TEXT`, `HTML`, `MARKDOWN`, `ASCIIDOC` |

The ALPS JSON media type is `application/alps+json`, provided by Spring HATEOAS via `MediaTypes.ALPS_JSON` and `MediaTypes.ALPS_JSON_VALUE`.

ALPS is not a media type that replaces HAL. HAL describes how to serialize representations containing links; ALPS describes the semantics of the vocabulary used by the representation.

## Descriptors in ALPS

A descriptor can describe either a property or an operation:

| Field | Meaning |
|---|---|
| `id` | Unique identifier of the descriptor within the profile |
| `name` | Name of the term or operation that clients can recognize |
| `type` | Semantic type of the descriptor |
| `doc` | Content explaining the descriptor |
| `href` | Related reference URI if needed |
| `descriptor` | Child descriptors to describe nested structures |
| `ext` | Externally referenced extension metadata |
| `rt` | Resource type associated with the descriptor |

Important `Type` values:

| Type | Meaning |
|---|---|
| `SEMANTIC` | Meaningful term or data element in the application domain |
| `SAFE` | Operation that does not alter resource state |
| `IDEMPOTENT` | Operation that produces the same effect when executed repeatedly |
| `UNSAFE` | Operation that may alter resource state |

For example, `status` is a `SEMANTIC` descriptor; a query operation can be `SAFE`; a data replacement operation is typically `IDEMPOTENT`; an order cancellation operation can be `UNSAFE`.

ALPS describes application-level vocabulary and semantics. It does not automatically create endpoints, grant permission to execute operations, or replace validation or affordance metadata from another media type.

## Building an ALPS Document with Spring HATEOAS

Spring HATEOAS does not require enabling a separate configuration to generate ALPS. You create an `Alps` object and return it from an MVC or WebFlux controller. The following example describes an order:

```java
import java.util.List;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.mediatype.alps.Alps;
import org.springframework.hateoas.mediatype.alps.Descriptor;
import org.springframework.hateoas.mediatype.alps.Format;
import org.springframework.hateoas.mediatype.alps.Type;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/profiles")
class ProfileController {

    @GetMapping(
        value = "/orders",
        produces = MediaTypes.ALPS_JSON_VALUE
    )
    Alps orders() {
        return Alps.alps()
            .version("1.0")
            .doc(Alps.doc()
                .href("https://api.example.test/docs/order-profile")
                .value("Vocabulary and semantics of the order resource.")
                .format(Format.TEXT)
                .build())
            .descriptor(List.of(
                Descriptor.builder()
                    .id("order")
                    .name("order")
                    .type(Type.SEMANTIC)
                    .descriptor(List.of(
                        Descriptor.builder()
                            .id("order-id")
                            .name("id")
                            .type(Type.SEMANTIC)
                            .build(),
                        Descriptor.builder()
                            .id("order-status")
                            .name("status")
                            .type(Type.SEMANTIC)
                            .build(),
                        Descriptor.builder()
                            .id("order-total")
                            .name("total")
                            .type(Type.SEMANTIC)
                            .build(),
                        Descriptor.builder()
                            .id("cancel-order")
                            .name("cancel")
                            .type(Type.UNSAFE)
                            .build()
                    ))
                    .build()
            ))
            .build();
    }
}
```

The code uses `Alps.alps()` to create the document builder, `Alps.doc()` to create the documentation section, and `Descriptor.builder()` to declare the vocabulary. `Type.UNSAFE` indicates that the `cancel` descriptor represents an operation that may modify state.

The controller exposes the profile endpoint with `produces = MediaTypes.ALPS_JSON_VALUE`. When a client requests:

```http
GET /profiles/orders HTTP/1.1
Accept: application/alps+json
```

Spring HATEOAS serializes the `Alps` object to ALPS JSON. A condensed response may look like this:

```json
{
  "version": "1.0",
  "doc": {
    "format": "TEXT",
    "href": "https://api.example.test/docs/order-profile",
    "value": "Vocabulary and semantics of the order resource."
  },
  "descriptor": [
    {
      "id": "order",
      "name": "order",
      "type": "SEMANTIC",
      "descriptor": [
        { "id": "order-id", "name": "id", "type": "SEMANTIC" },
        { "id": "order-status", "name": "status", "type": "SEMANTIC" },
        { "id": "order-total", "name": "total", "type": "SEMANTIC" },
        { "id": "cancel-order", "name": "cancel", "type": "UNSAFE" }
      ]
    }
  ]
}
```

This is profile metadata, not the order payload itself. Child descriptors define the vocabulary clients can use when interpreting the representation or related operations.

## Publishing a Profile Link Alongside a HAL Representation

Once a profile endpoint exists, an order resource can publish a link to the profile:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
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

        Link self = linkTo(methodOn(OrderController.class).one(id))
            .withSelfRel();

        Link profile = linkTo(ProfileController.class)
            .slash("orders")
            .withRel(IanaLinkRelations.PROFILE)
            .withType(MediaTypes.ALPS_JSON_VALUE)
            .withTitle("Vocabulary and semantics of the order resource");

        return EntityModel.of(order, self, profile);
    }
}
```

Here `ProfileController` has a class-level mapping `/profiles`, so `linkTo(ProfileController.class).slash("orders")` creates a link to the `/profiles/orders` profile endpoint. `withRel(IanaLinkRelations.PROFILE)` sets the standard relation; `withType()` advertises the ALPS media type of the target.

A client can navigate in two steps:

```mermaid
flowchart TD
    A["GET /orders/42<br/>Accept: application/hal+json"] --> B["Order representation"]
    B -->|"rel=profile"| C["GET /profiles/orders"]
    C -->|"application/alps+json"| D["ALPS vocabulary and semantics"]
    B --> E["Client interprets data and operations"]
    D --> E
```

Not every client needs to fetch the profile. A client unaware of profiles can still process HAL using baseline semantics; a profile-aware client can retrieve the ALPS document to understand additional vocabulary.

## Profile Links and Custom Relation URIs/CURIEs

In HAL, standard relations are identified by IANA-registered names. API-defined extension relations must use URIs to avoid name collisions or semantic conflicts. Spring HATEOAS supports `CurieProvider` to shorten those relation URIs into CURIEs.

Example:

```json
{
  "_links": {
    "curies": {
      "name": "ex",
      "href": "https://api.example.test/rels/{rel}",
      "templated": true
    },
    "ex:cancel": {
      "href": "/orders/42/cancellation"
    },
    "profile": {
      "href": "/profiles/orders",
      "type": "application/alps+json"
    }
  }
}
```

In this example:

- `ex:cancel` is a custom relation that expands to the URI `https://api.example.test/rels/cancel`.
- `profile` is a standard IANA relation.
- The ALPS document at `/profiles/orders` can describe the semantics of `cancel` and other terms.

CURIEs shorten relation URI names; profiles explain the additional semantics of the representation. Both mechanisms can be used together.

## When Should Profiles Be Used?

Profiles are useful when multiple resources or multiple media types share a common vocabulary:

- Multiple endpoints share the concept of order statuses.
- Different HAL and JSON formats need to use the same business glossary.
- Clients need property semantics that JSON Schema alone cannot fully explain.
- The API wants to advertise a shared vocabulary across multiple resource types.
- The provider wants to describe the semantics of custom relations and operations in one place.

A profile should not become a lengthy copy of an API user guide. Focus on vocabulary, semantics, and machine-identifiable conventions. Workflow guides, complex examples, and user-facing prose can be linked via `Doc` or separate documentation.

## Designing and Managing Profile URIs

A profile URI is part of the contract that clients can store and recognize. Therefore:

1. Use a stable URI with a namespace controlled by your organization.
2. Name the profile after the resource or vocabulary it describes.
3. If the URI is dereferenceable, return an appropriate profile document, such as ALPS JSON.
4. Preserve the semantics of an existing profile; if making incompatible changes, publish a new profile URI.
5. Multiple profiles can be published if a representation conforms to multiple supplementary semantic sets.
6. Do not assume clients will automatically fetch the profile; clients may simply treat the URI as an identifier.

A profile URI is not an operational endpoint. Fetching a profile does not grant permission to execute the operations described by the profile. The server must still enforce authentication, authorization, and business state checks at the real endpoint.

## Testing Profile Links and ALPS Documents

Tests should confirm that the representation includes a link with the `profile` relation, that the link points to the expected URI, and that the target returns the ALPS media type.

Integration test example:

```java
import static org.mockito.BDDMockito.given;
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderProfileLinkTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void publishesProfileLinkFromOrderRepresentation() throws Exception {
        given(orders.findById(42L))
            .willReturn(new OrderView(42L, "READY_TO_SHIP", 1_250_000L));

        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.profile.href", endsWith("/profiles/orders")))
            .andExpect(jsonPath("$._links.profile.type")
                .value(MediaTypes.ALPS_JSON_VALUE));
    }

    @Test
    void servesAlpsProfileDocument() throws Exception {
        mockMvc.perform(get("/profiles/orders").accept(MediaTypes.ALPS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.ALPS_JSON))
            .andExpect(jsonPath("$.version").value("1.0"))
            .andExpect(jsonPath("$.descriptor[0].id").value("order"));
    }
}
```

This example assumes `OrderController`, `ProfileController`, and `OrderService` are in the same application context. If using a test slice instead of `@SpringBootTest`, import the profile controller, mock services, and hypermedia configuration accordingly.

In addition, consider testing that:

- The `profile` link is still published when the representation includes additional custom relations.
- The profile endpoint returns `application/alps+json`.
- The ALPS document contains stable descriptors for public fields and operations.
- Clients that do not understand the profile can still read the representation under its base media type.
- Old profile URIs retain their published semantics or are intentionally replaced with new URIs.

## Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Defining a custom `profile` relation manually | Can be confused with the standard IANA relation | Use `IanaLinkRelations.PROFILE` |
| Confusing the `profile` relation with `Link.withProfile()` | The current representation's profile is not published as expected | Add a link with the `profile` relation; use `withProfile()` only for the profile attribute of a link target |
| Using ALPS instead of HAL | Clients lose representation structure and navigation links | Return HAL for resources and ALPS separately for profiles |
| Assuming ALPS generates endpoints or affordances | Clients see vocabulary but lack actual action links | Publish links/affordances separately for operations |
| Using unstable profile URIs | Clients struggle to recognize semantics across versions | Use stable URIs and issue a new URI for incompatible changes |
| Stuffing full tutorial docs into descriptors | Profiles become hard to read and reuse | Describe vocabulary concisely; link detailed docs via `Doc` |
| Assuming profile URIs must always be downloadable | Clients may fail when a URI is used purely as an identifier | Dereference only if the profile is designed to serve docs at that URI |
| Treating profiles as a substitute for security | Clients may attempt unauthorized operations | Enforce permissions and business rules at the endpoint |

## Key Takeaways

The `profile` relation under RFC 6906 indicates that a representation adheres to an additional set of semantics without changing the base semantics of the media type. Spring HATEOAS provides `IanaLinkRelations.PROFILE` to publish a link to a profile. ALPS (`application/alps+json`) can describe vocabulary, properties, and operation semantics via descriptors; Spring HATEOAS supports creating this document via `Alps`, `Descriptor`, `Doc`, and `Type`. A profile supplements the meaning of custom relation URIs/CURIEs, but does not replace actual navigation links or affordances. Keep profile URIs stable, advertise the profile's media type, and test both the profile link and the ALPS document.

## References

- [RFC 6906 – The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906.html)
- [ALPS – Application-Level Profile Semantics](https://alps.io/spec/)
- [Spring HATEOAS – ALPS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.alps)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Alps API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/alps/Alps.html)
- [Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
