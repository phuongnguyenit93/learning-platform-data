# Documenting Custom Relations

An order-processing API may expose links to approve an order, request a refund, or open a review case. These relationships carry domain-specific business meaning, so standard relations do not always exist for them in the IANA Link Relations Registry. In such cases, the API needs to define custom link relations and document their meaning so clients know how the link context relates to the target.

A good custom relation has a stable identifier, clearly describes the context–target direction, states its appearance conditions, and explains how to use the target. Spring HATEOAS represents relations with `LinkRelation`; for HAL, applications can use CURIEs to shorten extension relation URIs in `_links`. Relation documentation is a semantic contract for clients and development teams, not merely comments in code.

## What Is a Custom Relation?

A link relation describes the relationship between the resource containing the link (*context*) and the resource the link points to (*target*). For example, an order representation may contain an `approve` link pointing to the order approval endpoint.

```text
Order resource (context)
       |
       | rel = custom approve relation
       v
Approval endpoint (target)
```

A custom relation is a relation defined by an application or organization to express semantics not satisfied by a standard relation. Examples:

- `approve`: the target allows initiating the order approval workflow.
- `request-refund`: the target is used to request a refund.
- `risk-assessment`: the target provides the risk assessment result for the current case.
- `shipment-label`: the target provides the shipping label attached to a shipment.

A relation is not the target's URI. A relation answers the question "what does the target mean relative to the context?"; `href` is the URI for clients to navigate to the target.

## When Are Custom Relations Needed?

Before creating a custom relation, search the IANA registry to see if a standard relation already expresses the right semantics. If a suitable relation exists, reuse the standard relation so clients can understand it without an application-specific definition.

Custom relations are appropriate when:

- The relationship carries business meaning specific to a product or organization.
- No IANA relation accurately expresses the context–target relationship.
- Clients need to distinguish this target from other related resources.
- The API wants to advertise a specialized capability or relationship via hypermedia.

Do not create a custom relation merely to rename a standard relation. For example, if the target is truly help documentation for the context, use `help`; if the target is the collection containing the current resource, consider `collection`. Custom relations should appear only when distinct semantics need to be maintained.

## Choosing an Identifier for a Custom Relation

RFC 8288 distinguishes registered relation types from extension relation types. Registered relations use tokens registered with IANA. Extension relations use URIs that uniquely identify the relation's semantics.

Example extension relation URIs:

```text
https://api.example.com/rels/approve
https://api.example.com/rels/request-refund
https://api.example.com/rels/risk-assessment
```

Use a URI controlled by the organization defining the relation. Use lowercase URIs and keep the identifier stable throughout the relation's lifecycle. The URI can point to a documentation page explaining the semantics, though clients should not automatically fetch the relation URI every time they encounter a link; this URI is a semantic identifier, not a business endpoint.

Do not use the target URL in place of the relation URI. Example:

| Component | Example | Role |
| --- | --- | --- |
| Relation URI | `https://api.example.com/rels/approve` | Identifies the meaning "this is the approval operation for the order". |
| Target URI | `/api/orders/ord-1042/approval` | The endpoint the client can navigate to. |

The two URIs have different lifecycles. The target URI may vary per order or route version; the relation URI should stay stable so clients continue recognizing the same semantics.

### Short Tokens and Extension URIs

Some internal formats or APIs accept short relation tokens like `approve`. This is easy to read, but risks name collisions and does not provide a globally unique identifier on its own. Following the RFC 8288 extension relation model, custom relations should be identified by URIs.

With HAL, CURIEs allow representing long relation URIs using a shortened name such as `acme:approve`. A CURIE is a compact form that expands back to the full URI; it does not create new semantics and does not replace relation documentation.

## Documenting Relation Semantics

Every custom relation needs a definition that can be read independently of the implementation. Describe the relationship from context to target, rather than merely writing "used to approve".

Example definition of the `approve` relation:

| Item | Definition |
| --- | --- |
| Relation URI | `https://api.example.com/rels/approve` |
| CURIE in HAL | `acme:approve` |
| Context | An order resource. |
| Target | Endpoint that starts the approval workflow for that order. |
| Semantics | The target allows an authorized user to initiate order approval if the current state supports it. |
| Appearance condition | The order is in `PENDING_APPROVAL` status and the user has approval permission. |
| HTTP method | `POST` per the example endpoint contract. |
| Request media type | `application/json` if the target requires a body; may omit a body if the endpoint is designed as an action resource. |
| Result | Returns a representation of the approval status or task resource. |
| Key errors | `403` when lacking permission, `409` when state no longer permits approval. |

This is an example application contract. If the actual API uses a different method, body, or status code, the documentation must accurately reflect the published endpoint.

A relation page should answer at least the following questions:

1. What does the relation identify?
2. Which contexts can contain this relation?
3. Which resource or capability does the target represent?
4. What is the direction of the relationship from context to target?
5. Can a context contain one or multiple links with the same relation?
6. Which conditions cause the link to appear or disappear?
7. Which methods and media types does the target support?
8. What permissions does the client need and what errors can it receive?
9. Are the semantics stable across API versions?

Do not infer additional meaning solely from the fact that a relation appears or has multiple links with the same relation. If a relation is allowed to appear multiple times, the documentation must clarify how the targets differ.

## Writing Relation Definitions by Context and Target

Definitions should use active voice and clearly identify both ends of the link.

Unclear example:

> `approve`: link to approve.

Clearer example:

> From an order pending approval, the `approve` relation points to the endpoint that allows an authorized user to initiate the approval workflow for that order. The link is published only when the order's state allows the operation. The client sends POST to the target; the server re-verifies permissions and state at processing time.

The second definition helps clients understand the context, target, conditions, and limits of the operation. It also prevents misinterpreting the link as an already-executed command.

## Creating Custom Relations in Spring HATEOAS

Spring HATEOAS provides `LinkRelation` to represent both standard and custom relations. `LinkRelation.of(String)` creates a relation from a string. For custom relations following extension relation URIs, use the full URI:

```java
import org.springframework.hateoas.LinkRelation;

final class OrderRelations {

    static final LinkRelation APPROVE = LinkRelation.of(
        "https://api.example.com/rels/approve");

    private OrderRelations() {
    }
}
```

Extracting relations into constants prevents string duplication and reduces typo risk. The Java constant name is an implementation detail; the URI value is the identifier published in the contract.

Adding a link to a representation:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

EntityModel<OrderView> model = EntityModel.of(orderView);

if (order.canBeApproved() && authorization.canApprove(order)) {
    model.add(Link.of(
        "/api/orders/" + order.getId() + "/approval",
        OrderRelations.APPROVE));
}
```

This example uses a relative URI for illustration. In a Spring MVC application, derive the target from the controller mapping using `WebMvcLinkBuilder` to avoid hardcoding paths:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

model.add(linkTo(methodOn(OrderApprovalController.class)
        .approve(order.getId()))
    .withRel(OrderRelations.APPROVE));
```

`methodOn(...)` records the controller mapping and arguments to build the URI. It does not invoke the controller method or perform the approval action. The `canBeApproved()` and `authorization.canApprove(...)` conditions only illustrate the link publishing policy; the endpoint must still re-verify permissions and state upon receiving a request.

## Using CURIEs to Shorten Relation URIs in HAL

If every custom relation were serialized as a long URI, HAL representations could become hard to read. CURIEs allow defining a prefix and URI template to represent extension relations concisely.

Example configuring a `CurieProvider`:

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
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
            "acme",
            new UriTemplate("https://api.example.com/rels/{rel}"));
    }
}
```

The `acme` prefix represents the URI template `https://api.example.com/rels/{rel}`. When the HAL serializer applies the CURIE provider, the relation URI `https://api.example.com/rels/approve` can be represented as `acme:approve`.

Example HAL after serialization:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    },
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "acme:approve": {
      "href": "https://api.example.com/api/orders/ord-1042/approval"
    }
  }
}
```

Clients expand `acme:approve` using the CURIE declared in `curies` to identify the full relation URI. A CURIE is only a compact representation in HAL; in code, relations should still be created with full URIs.

Spring HATEOAS `DefaultCurieProvider` supports a URI template and prefix; the application can provide a `CurieProvider` bean. Under the current API, only one `CurieProvider` should be configured per application scope. If using multiple namespaces, configure an appropriate CURIE map and test the serializer.

CURIEs are a HAL feature. Do not assume other media types such as HAL-FORMS or custom JSON will serialize relations using the same prefix format.

## Distinguishing Custom Link Relations from @Relation

Spring HATEOAS has several abstractions with "relation" in their names that serve different purposes.

| Component | Purpose | Example |
| --- | --- | --- |
| `LinkRelation` | Represents the relation of any link, whether IANA or custom. | `https://api.example.com/rels/approve` |
| `IanaLinkRelations` | Constants for relations registered in IANA. | `IanaLinkRelations.SELF`, `IanaLinkRelations.NEXT`. |
| `CurieProvider` | Shortens extension relation URIs when serializing HAL. | `acme:approve`. |
| `@Relation` | Defines item and collection relations when representing embedded resources. | `itemRelation = "order"`, `collectionRelation = "orders"`. |
| `LinkRelationProvider` | Determines item/collection relations based on resource type. | Derives item/collection relations from `OrderView`. |

Example of `@Relation`:

```java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(UUID id, String status) {
}
```

This annotation helps the serializer place items inside `_embedded.orders`. It does not define the `approve` action relation and does not replace `LinkRelation` when adding custom links to `_links`.

Similarly, a custom `LinkRelationProvider` is used when customizing how the framework determines relations by resource type. There is no need to implement a provider just to add a custom link to a representation; using `LinkRelation` and `Link` is sufficient.

## How Should Relation Documentation Be Organized?

You can maintain a relation catalog in the API documentation. Each relation has a dedicated page or section referenced from the hypermedia overview documentation.

A catalog table can include:

| Field | Content |
| --- | --- |
| Relation URI | Full, stable identifier. |
| CURIE | Shortened name if the API uses HAL CURIEs. |
| Readable name | Business name for developer communication. |
| Context type | Representation type that may emit the relation. |
| Target meaning | Resource or capability the target represents. |
| Availability | Required state/permissions for the link to appear. |
| Method/media type | How to interact with the target. |
| Response/error | Outcomes and errors the client must handle. |
| Version/deprecation | Support status and retirement plan. |

Example catalog:

| Relation | Context | Target | Condition |
| --- | --- | --- | --- |
| `acme:approve` | Order | Endpoint starting approval | Order is pending approval and user has permission. |
| `acme:request-refund` | Paid order | Endpoint creating a refund request | Order is eligible for refund. |
| `acme:risk-assessment` | Transaction case | Risk assessment result resource | Assessment has been generated and user is allowed to view it. |

Do not let relation definitions live only in assembler comments. Clients and integration teams need a stable documentation source that can be consulted independently.

## Versioning and Semantic Evolution

Relation URIs should remain stable long-term. Changing a target route does not necessarily require changing the relation URI because the relation describes semantics, not the endpoint location.

If only the target's implementation changes while semantics stay the same, keep the relation URI and update interaction documentation if needed. If semantics change incompatibly—for instance, if `approve` previously initiated an approval step but now immediately finalizes order acceptance—create a new relation URI rather than silently changing the old meaning.

When deprecating a relation:

1. Mark the old relation as deprecated in the catalog.
2. Publish the new relation and migration guidance.
3. Optionally publish both the old and new links during a transition period if semantics permit.
4. Monitor client usage and announce the sunset date.
5. Remove the old relation only according to the published versioning policy.

Do not reuse a retired relation URI for a different meaning. A relation URI must continue identifying the same semantics.

## Relation Documentation vs. API Endpoint Documentation

A relation page describes link semantics; endpoint documentation describes HTTP operation details. The two are related, but do not replace each other.

| Relation Documentation | Endpoint Documentation |
| --- | --- |
| How are context and target related? | What is the exact route? |
| When does the relation appear? | What path/query/headers/body does the request need? |
| What capability/resource does the target represent? | What are the specific method, media type, and schema? |
| Are the relation semantics stable? | What status codes, response schemas, and errors are returned? |

OpenAPI can describe endpoints and request/response schemas. However, it does not replace advertising link relations in runtime representations. Conversely, a link relation does not have to contain full schemas and every endpoint validation rule. Use both to support both static and hypermedia clients.

## Security When Publishing Custom Relations

Custom relations can describe sensitive capabilities such as approval, refunds, or locking accounts. The mere appearance of a link can reveal what state a resource is in or what permissions a user holds.

Before publishing a link, verify:

- Whether the current user has permission to see the capability.
- Whether the resource state allows the target to be used.
- Whether the target is within the right tenant and data scope.
- Whether the link leaks sensitive information via its URI or query string.
- Whether caching could serve one user/tenant's links to another user/tenant.

Omitting a link does not replace endpoint authorization. Clients can craft requests directly to the target URI or replay an older response. Endpoints must always authenticate, authorize, and validate state when receiving requests.

## Testing Custom Relations

Tests should verify both the relation in the Java model and how the relation is serialized in the API's published media type.

### Unit Testing a Relation

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;

LinkRelation approve = LinkRelation.of(
    "https://api.example.com/rels/approve");

EntityModel<OrderView> model = assembler.toModel(order);

assertThat(model.hasLink(approve)).isTrue();
assertThat(model.getRequiredLink(approve).getHref())
    .endsWith("/api/orders/ord-1042/approval");
```

This test verifies the relation and target URI in the representation model. Include a separate test for cases where the order does not meet the conditions to ensure the link does not appear.

### Testing HAL with CURIEs

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.curies[0].name").value("acme"))
    .andExpect(jsonPath("$._links['acme:approve'].href")
        .exists());
```

This test assumes `DefaultCurieProvider` is registered and the order is eligible for approval. If the application does not use CURIEs, verify the relation key according to how the actual HAL configuration serializes extension URIs.

### Testing Semantics and Permissions

Check the following:

- Relation URIs/CURIEs match the published catalog.
- Target URIs point to the right resource or capability.
- Links appear only when business conditions and permissions are satisfied.
- Target endpoints reject direct requests when the user lacks permission.
- Multiple links sharing a relation are handled according to documented cardinality.
- New and old relations coexist properly during deprecation periods, if applicable.
- HAL responses have consistent CURIE declarations and relation keys.

## Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Using un-namespaced custom token strings | Easy name collisions and hard to share across APIs. | Use extension relation URIs and CURIEs when shortening in HAL. |
| Using the target URI as the relation | Clients confuse semantic identifiers with concrete endpoints. | Separate the relation URI from the target `href`. |
| Listing only the relation name without defining context/target | Clients do not know which direction the relationship goes. | Describe semantics from context to target. |
| Documenting a relation as an already-executed command | Clients may treat the link as a result rather than a capability. | Clarify that the link only advertises the target; the request performs the action. |
| Changing semantics while keeping the relation URI | Existing clients misinterpret behavior. | Create a new relation URI for incompatible changes. |
| Confusing `@Relation` with custom link relations | Embedded relations and action relations are misconfigured. | Use `@Relation` for item/collection embedding; `LinkRelation` for links. |
| Treating a CURIE as a new relation | Clients fail to expand the relation back to its canonical URI. | Declare CURIEs and keep the full URI as the identifier. |
| Using relations to replace endpoint documentation | Clients lack specific methods, schemas, and errors. | Link relation docs with OpenAPI/endpoint docs. |
| Relying solely on hiding links for security | Clients can still call the target directly. | Enforce independent authorization at the endpoint. |

## Key Takeaways

- Custom relations express specialized semantics between the link context and target.
- Prefer IANA relations when a matching standard relation exists; otherwise, use extension relation URIs per RFC 8288.
- Relation URIs and target URIs are two distinct components with separate lifecycles.
- Relation documentation must state context, target, semantics, appearance conditions, cardinality, method/media type, permissions, and errors.
- Use `LinkRelation.of(...)` to create custom relations in Spring HATEOAS.
- Use `CurieProvider`/`DefaultCurieProvider` to shorten extension relation URIs during HAL serialization.
- A CURIE is a compact representation of a relation URI, not separate semantics.
- `@Relation` and `LinkRelationProvider` handle embedded item/collection naming; custom link relations use `LinkRelation`.
- Keep relation URIs stable; create a new URI if semantics change incompatibly.
- Test relations in models, HAL serialization, target URIs, publishing conditions, and authorization.

## References

- [RFC 8288 – Web Linking, Section 2.1](https://www.rfc-editor.org/rfc/rfc8288.html#section-2.1)
- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [Spring HATEOAS Reference Documentation – Link Relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links)
- [Spring HATEOAS Reference Documentation – CURIEs](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS API – DefaultCurieProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/DefaultCurieProvider.html)
- [Spring HATEOAS API – CurieProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/CurieProvider.html)
