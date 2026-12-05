# URI-Based Relations

In Spring HATEOAS, a link relation indicates what the target resource means in relation to the current resource. IANA provides a set of registered relations such as `self`, `next`, `collection`, and `profile`. When an API needs a domain-specific relationship for which no IANA relation is suitable, an extension relation type can be used as an absolute URI.

For example, an order representation may publish a link to an approval workflow. The relation `https://api.example.com/rels/approval` identifies the meaning of that relationship; the link's `href` is the endpoint URI for the client to call. These two URIs play different roles: the relation URI describes the relationship, whereas `href` specifies the navigation target.

Spring HATEOAS represents relations using `LinkRelation`. You can create a relation URI with `LinkRelation.of(...)` and attach it to a `Link` or `RepresentationModel`. When using HAL, the relation URI can be serialized in full or shortened with a CURIE to make the response easier to read.

## Registered Relations and Extension Relations

RFC 8288 distinguishes two types of link relations:

| Type | How It Is Identified | When to Use |
|---|---|---|
| Registered relation | Token name registered in the IANA Link Relation Registry, e.g. `self`, `next`, `first` | Common relationships with shared semantics across many applications |
| Extension relation | Absolute URI uniquely identifying the relation, e.g. `https://api.example.com/rels/approval` | Relationships specific to a business domain or an application's protocol |

If an existing IANA relation already expresses the right meaning, use that standard relation. Do not create a custom URI just to rewrite a standard relation, because other applications will not treat the two values as the same relation. For instance, `https://api.example.com/rels/next` is not equivalent to the standard `next` relation.

Extension relations are appropriate when the meaning is too specialized to be registered as a general-purpose relation. Examples:

- `https://api.example.com/rels/approval`: link to the approval resource or workflow associated with an order.
- `https://api.example.com/rels/approver`: link to the person or group responsible for approval.
- `https://api.example.com/rels/invoice`: link to the invoice of the current transaction.
- `https://api.example.com/rels/retry-payment`: link to the endpoint allowing payment retry.

The relation name should clearly describe the relationship between the source resource and the target. Do not choose a name simply because it matches a controller method name or URL; a good relation describes the stable meaning that clients need to understand.

## Why Must an Extension Relation Be a URI?

A short relation name such as `approval` can have different meanings across two systems. A client using `approval` in an order management API might interpret it differently from a client using the same name in a document management API. URIs create a global namespace, avoiding collisions between applications.

RFC 8288 specifies that extension relation types are URIs. For HTTP Link headers, an extension relation must be an absolute URI. Therefore, use absolute URIs from the beginning to maintain compatibility across link serialization formats.

Examples:

```text
https://api.example.com/rels/approval
https://api.example.com/rels/approver
https://api.example.com/rels/retry-payment
```

These values are URIs that identify relations. They are not endpoint URLs for actions. The target endpoint is provided separately in `href`:

```json
{
  "_links": {
    "https://api.example.com/rels/approval": {
      "href": "/api/orders/ORD-2048/approval"
    }
  }
}
```

Here:

- The key in `_links` is the relation URI, meaning "the order's approval relationship".
- `href` is the endpoint path that the client can follow to access the approval workflow.

Do not use the relation URI as `href` just because both values look like URIs. They answer two different questions: "What does this link mean?" and "Where should I go?".

## Choosing Durable Relation URIs

A relation URI is a public identifier in the API contract. Once clients rely on it, changing the URI can prevent clients from recognizing the relationship. Therefore, design the URI according to the following principles:

1. **Use a domain controlled by your organization.** Choose a hostname that the organization can maintain long-term or is explicitly delegated.
2. **Use HTTPS and lowercase.** RFC 8288 recommends lowercase extension URIs for consistent comparison.
3. **Keep the URI stable.** Do not include dev environment hostnames, local ports, pod names, user IDs, or temporary deployment versions in the relation.
4. **Define the semantics once and stay consistent.** Do not reuse an old URI for a different meaning.
5. **Decouple the relation from the endpoint.** The endpoint path in `href` can change without changing the relation URI as long as the relationship's meaning remains the same.
6. **Consider hosting documentation at the URI.** The URI can point to a page describing the relation for humans to look up, though clients should not automatically dereference every relation URI while processing responses.

A manageable convention is placing relations under a dedicated namespace:

```text
https://api.example.com/rels/{relation-name}
```

For example, `https://api.example.com/rels/approval`. During design, distinguish between a link to an approval resource (`approval`) and a link that executes an approval action (`approve`). The name must accurately express the target: a workflow resource, an approver, or an action endpoint.

### Does a Relation URI Need to Be Accessible?

RFC 8288 allows an extension relation URI to point to a resource containing its semantic definition. However, clients should not automatically fetch that URI just to process a link; doing so can generate unnecessary requests and load the documentation server.

Serving documentation at the URI is still useful for developers, operators, and contract-checking tools. The documentation page should explain:

- Which source resources typically publish the relation.
- What the target resource represents.
- When the relation appears or is omitted.
- Which operations or states the client can expect at the target.
- Semantic changes and compatibility policies.

If the URI is not dereferenceable, it can still be a valid identifier as long as it is an absolute, unique, and controlled URI. Even so, a durable, accessible documentation URL generally makes the contract easier for humans to discover.

## Creating Custom Relations with LinkRelation

Spring HATEOAS provides `LinkRelation` to represent relations as a value type rather than passing raw strings in multiple places.

```java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    private ApiRelations() {}

    public static final LinkRelation APPROVAL =
            LinkRelation.of("https://api.example.com/rels/approval");

    public static final LinkRelation APPROVER =
            LinkRelation.of("https://api.example.com/rels/approver");

    public static final LinkRelation RETRY_PAYMENT =
            LinkRelation.of("https://api.example.com/rels/retry-payment");
}
```

Putting shared relations in one place prevents typos and keeps identifiers consistent when multiple assemblers or controllers build links. These constants do not replace contract documentation; they simply ensure the code uses the same value.

Creating a link with a relation URI:

```java
import org.springframework.hateoas.Link;

Link approvalLink = Link.of(
        "/api/orders/ORD-2048/approval",
        ApiRelations.APPROVAL
);
```

Or adding a relation to an already created link:

```java
Link approvalLink = Link.of("/api/orders/ORD-2048/approval")
        .withRel(ApiRelations.APPROVAL);
```

`Link.of(href)` defaults to the `self` relation, so when a link points to a related resource, specify the relation explicitly. `withRel(...)` returns a new `Link` because `Link` is immutable.

## Creating Links from Controller Mappings

When `href` points to a Spring MVC endpoint, use `WebMvcLinkBuilder` to derive the URI from the controller mapping. The relation URI is still declared separately:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler {

    public EntityModel<OrderResponse> toModel(Order order) {
        UUID id = order.getId();

        Link self = linkTo(methodOn(OrderController.class).one(id))
                .withSelfRel();

        Link approval = linkTo(methodOn(OrderController.class).approval(id))
                .withRel(ApiRelations.APPROVAL);

        return EntityModel.of(
                new OrderResponse(id, order.getStatus().name()),
                self,
                approval
        );
    }
}
```

The controller can declare the target endpoint as follows:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        // Read the order and build the representation.
    }

    @GetMapping("/{id}/approval")
    public EntityModel<ApprovalResponse> approval(@PathVariable UUID id) {
        // Return the status and details of the approval workflow.
    }
}
```

`methodOn(...)` provides the mapping to build `href`; `ApiRelations.APPROVAL` supplies the relation semantics. When the mapping changes from `/api/orders/{id}/approval` to another path, Spring HATEOAS updates `href` from the controller while the relation URI remains unchanged.

If the link should appear only when the order is eligible for approval, add the link conditionally based on capability or business state:

```java
if (order.canBeApproved()) {
    model.add(linkTo(methodOn(OrderController.class)
            .approval(order.getId()))
            .withRel(ApiRelations.APPROVAL));
}
```

The absence of a link only describes the capabilities the server is currently advertising in the representation. The target endpoint must still authenticate, authorize, and validate state when receiving a request.

## Custom Relations in HAL

HAL uses relations as key names inside `_links`. Without CURIE configuration, the relation URI may be serialized in full:

```json
{
  "id": "ORD-2048",
  "_links": {
    "self": {
      "href": "/api/orders/ORD-2048"
    },
    "https://api.example.com/rels/approval": {
      "href": "/api/orders/ORD-2048/approval"
    }
  }
}
```

Clients can look up the agreed relation URI key and read `href`. This approach shows the full identifier, but long JSON keys can make responses harder to read and more cumbersome to work with in clients.

HAL allows using CURIEs (Compact URIs) to shorten extension relations. A CURIE does not create a new relation; it is a compact serialization form of the original relation URI. For example:

```text
acme:approval
```

can represent:

```text
https://api.example.com/rels/approval
```

When using CURIEs, the response must advertise the prefix definition in scope via the `curies` relation. Clients can expand the CURIE based on the provided URI template.

## Configuring CurieProvider

Spring HATEOAS provides `CurieProvider` and `DefaultCurieProvider` to shorten extension relations in HAL. Declare a bean as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
public class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "acme",
                UriTemplate.of("https://api.example.com/rels/{rel}")
        );
    }
}
```

`DefaultCurieProvider` takes the prefix `acme` and a URI template containing a single `{rel}` variable. For extension relation URIs in that namespace, Spring HATEOAS can serialize the relation as `acme:approval` and automatically add the `curies` link to the HAL document.

In a Spring Boot application that already has hypermedia auto-configuration enabled, check the existing configuration before adding `@EnableHypermediaSupport` again. The goal is to register a `CurieProvider` in the application context; do not create multiple competing `CurieProvider` beans. Spring HATEOAS supports one `CurieProvider` per application scope.

The HAL response after configuration may look like this:

```json
{
  "id": "ORD-2048",
  "_links": {
    "self": {
      "href": "/api/orders/ORD-2048"
    },
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approval": {
      "href": "/api/orders/ORD-2048/approval"
    }
  }
}
```

The `acme` prefix makes the response cleaner. The `curies` link explains how to expand shortened relations. If a client does not know the prefix ahead of time, it can read the `name` and `href` of the CURIE to determine the full URI from the template.

## CURIEs and Full Relation URIs

When processing relations in HAL, clients need to understand that `acme:approval` is the compact form of a URI, not a completely independent business string. Use `curies` to expand it when comparing or storing relations in full form.

| Form | Example | Role |
|---|---|---|
| Full relation URI | `https://api.example.com/rels/approval` | Canonical identifier of the extension relation |
| CURIE | `acme:approval` | Shortened form when serialized in HAL |
| Link target | `/api/orders/ORD-2048/approval` | URI the client calls to access the target resource |

Do not confuse a CURIE with `href`. A CURIE shortens the relation; it does not shorten or replace the target URI. Furthermore, CURIE is a mechanism of the HAL format; other media types may serialize extension relations differently.

## When Should URI-Based Custom Relations Be Used?

Use extension relations when a relationship has domain-specific semantics and no suitable standard relation exists. For example, an order may link to a "refund request", "reconciliation result", or "approval workflow". These are concepts specific to a sales API and are not necessarily suited to a universal Internet-wide relation.

Do not create custom relations for every link. Common relationships such as `self`, `next`, `prev`, `first`, `last`, `collection`, `item`, and `profile` should use IANA relations when the semantics match. Using standard relations allows generic clients to recognize common relationships.

A custom relation also does not necessarily require a new endpoint. It identifies the meaning of a link; the target can be an existing endpoint or another resource. Conversely, multiple links can share the same relation if they represent the same kind of relationship to multiple targets.

## Testing Custom Relations

Tests should verify that the relation is correct, `href` is accurate, and HAL serialization matches the application's CURIE policy.

### Unit Test for the Model

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;

class OrderRelationTest {

    @Test
    void addsApprovalRelation() {
        EntityModel<OrderResponse> model = new OrderModelAssembler()
                .toModel(OrderFixtures.pendingOrder());

        assertTrue(model.hasLink(ApiRelations.APPROVAL));
        assertEquals(
                "/api/orders/ORD-2048/approval",
                model.getRequiredLink(ApiRelations.APPROVAL).getHref()
        );
    }
}
```

The factory `OrderFixtures.pendingOrder()` represents application test data. If the link depends on state, add a test for an order that cannot be approved to verify the relation does not appear.

### Integration Test with HAL and CURIE

When `CurieProvider` is configured, HTTP tests verify the prefix and target:

```java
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
class CustomRelationHalTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void serializesCustomRelationAsCurie() throws Exception {
        mockMvc.perform(get("/api/orders/ORD-2048")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.curies.name").value("acme"))
            .andExpect(jsonPath("$._links.curies.templated").value(true))
            .andExpect(jsonPath("$._links['acme:approval'].href")
                    .value("/api/orders/ORD-2048/approval"));
    }
}
```

If CURIEs are not configured, tests should check for the key using the full relation URI instead of `acme:approval`. If the API changes its CURIE prefix, that is a serialization change to verify with clients; the underlying relation URI must remain unchanged.

## Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using the short string `approval` as an extension relation | May violate URI requirements and easily collide | Use an absolute URI controlled by the organization |
| Creating a custom relation URI for an existing IANA relation | Clients do not recognize it as a standard relation | Use `IanaLinkRelations` when the semantics already match |
| Using the relation URI as `href` | Clients navigate to the definition URI instead of the target endpoint | Separate the relation from the link target |
| Including dev hostnames or ports in the relation | The relation changes across environments | Use a stable URI namespace |
| Changing the meaning of an old URI | Existing clients misinterpret the relationship | Preserve semantics or create a new relation URI |
| Assuming clients must GET the relation URI | Generates unnecessary requests | Provide documentation for developers; clients do not auto-dereference |
| Using CURIEs without publishing `curies` | Clients cannot expand shortened relations | Configure `CurieProvider` so HAL adds the prefix definition link |
| Passing `acme:approval` as the canonical relation in code | Coupled to HAL serialization | Store the full relation URI in `LinkRelation` |
| Creating multiple `CurieProvider` beans in the same scope | Ambiguous relation prefix configuration | Use one consistent `CurieProvider` per application scope |

## Design and Implementation Workflow

1. Look for a suitable IANA relation before creating a custom relation.
2. If no suitable relation exists, define an extension relation using an absolute URI.
3. Choose a namespace under the organization's control and keep the URI stable and lowercase.
4. Clearly document the relation's semantics, source resources, target resources, and publishing conditions.
5. Declare shared `LinkRelation` constants in code.
6. Create `Link` instances with the full relation URI and an `href` pointing to the target endpoint/resource.
7. If using HAL and wanting shorter relations, configure `CurieProvider` and verify the `curies` link.
8. Test the relation, `href`, appearance conditions, and CURIE/URI form in responses.
9. Keep relation documentation aligned with the API's lifecycle and compatibility policy.

## Conclusion

URI-based relations allow Spring HATEOAS to publish domain-specific hypermedia relationships without colliding with relation names from other applications. Under RFC 8288, extension relations are identified by URIs; the URI should be absolute, unique, stable, and controlled by the defining party. In code, `LinkRelation.of(...)` holds the full relation URI, while `Link` carries a separate `href` to navigate to the target. With HAL, `CurieProvider` and `DefaultCurieProvider` can shorten URIs into CURIEs and automatically advertise how to expand the prefix. By cleanly separating relations from targets, preferring IANA relations when appropriate, and testing serialization, an API can expand its vocabulary while keeping its contract discoverable.

## References

- [RFC 8288 – Web Linking, Section 2.1](https://www.rfc-editor.org/rfc/rfc8288.html#section-2.1): registered relation types and extension relation types.
- [IANA Link Relation Registry](https://www.iana.org/assignments/link-relations/): list of registered relations.
- [Spring HATEOAS Reference – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations): `LinkRelation` and standard IANA relations.
- [Spring HATEOAS Reference – CurieProvider](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie-provider): configuring CURIEs in HAL.
- [DefaultCurieProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/DefaultCurieProvider.html): configuring prefix and URI template.
