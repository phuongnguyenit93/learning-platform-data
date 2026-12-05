# Relation about

A product review can be published as its own resource. A client reading the review needs to know which product is the subject of the review. The review's representation can include a link with the `about` relation pointing to the product resource. This link expresses that the product is the subject of the review.

`about` is a link relation registered in the IANA Link Relations Registry and defined in RFC 6903. This relation is used when the target is the subject or topic that the context resource refers to. In Spring HATEOAS, the `IanaLinkRelations.ABOUT` constant lets you create links with this standard relation without typing `"about"` in multiple places.

## Meaning of the about relation

IANA defines `about` as a relation pointing to a resource that is the subject of the link's context. RFC 6903 illustrates this with a review that has an `about` link to the product being reviewed. A context can have multiple subjects; in that case, multiple links with the `about` relation can be advertised.

Distinguish the three components of a link:

- **Context:** the resource containing or emitting the link, such as review `review-42`.
- **Relation:** the relationship meaning between context and target, here `about`.
- **Target:** the resource that is the subject of the context, such as product `sku-73`.

```text
Review resource (context)
    |
    | rel="about"
    v
Product resource (subject / target)
```

The key point to remember is the link direction. If a review talks about a product, the `about` link is placed on the review's representation and points to the product. This relation does not mean “the target resource describes the context”; that meaning is closer to `describedby`.

## HTTP Link header example

RFC 6903 illustrates `about` using an HTTP `Link` header:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: <https://shop.example.com/api/products/sku-73>; rel="about"

{
  "id": "review-42",
  "rating": 5,
  "comment": "Good quality and fast delivery."
}
```

In this example, the context is the review representation; the target is the product resource. The client can follow the target to inspect the subject the review mentions.

RFC 8288 models a link as a connection with a context, a relation type, a target, and optional target attributes. `about` defines the semantics of the connection; the URI in `href` or the `Link` header identifies the specific target.

## Representing about in HAL

In HAL, link relations reside in `_links`. A review representation can look like this:

```json
{
  "id": "review-42",
  "rating": 5,
  "comment": "Good quality and fast delivery.",
  "_links": {
    "self": {
      "href": "https://shop.example.com/api/reviews/review-42"
    },
    "about": {
      "href": "https://shop.example.com/api/products/sku-73"
    }
  }
}
```

Here:

- `self` points to the review itself.
- `about` points to the product that is the subject of the review.
- `rating` and `comment` are review data, not link relations.

A resource can have multiple subjects. HAL allows representing multiple links with the same relation as an array:

```json
{
  "id": "article-18",
  "title": "Summer shopping experience review",
  "_links": {
    "self": {
      "href": "https://shop.example.com/api/articles/article-18"
    },
    "about": [
      {
        "href": "https://shop.example.com/api/products/sku-73"
      },
      {
        "href": "https://shop.example.com/api/campaigns/summer-2026"
      }
    ]
  }
}
```

The two `about` links indicate that the article has two subjects: the product and the campaign. RFC 6903 allows multiple `about` links to indicate multiple subjects. Clients should handle the relation appearing as either a single link or multiple links.

## Distinguishing about from related relations

Do not use `about` for every related resource. Choose the relation according to the actual meaning between context and target.

| Relation | Meaning | Example target when context is a review |
| --- | --- | --- |
| `about` | Subject or topic the context is about | The product being reviewed. |
| `related` | A generally related resource | Another review or related content. |
| `describedby` | Resource providing descriptive information about the context | Document explaining the review structure or schema. |
| `profile` | Profile that the context representation conforms to | Profile document describing the semantics of the review representation. |
| `type` | Resource identifying the abstract semantic type of the context | Document defining the `ProductReview` resource type. |
| `self` | The context resource itself | URI of the current review. |

For example, if an article talks about product A, link with `about` to product A. If a link leads to a document explaining how to interpret the article's structure, use `describedby`. If a link points to another article simply because its content is related, `related` is more appropriate.

## When should about be used?

`about` fits when clients need to discover the object or topic that the current resource is about. Some examples:

- A review pointing to the product being reviewed.
- An article pointing to the topics or entities discussed.
- A report pointing to the project, customer, or unit being analyzed.
- A newsletter pointing to the event its content covers.
- Meeting minutes pointing to the project or decision discussed.

Do not add `about` simply because two resources have a database relationship. Ask: “What entity is the current resource actually about that the client needs to discover?” If the answer is unclear, a specialized relation or `related` may express it more accurately.

## Using IanaLinkRelations.ABOUT in Spring HATEOAS

Spring HATEOAS provides `IanaLinkRelations.ABOUT` of type `LinkRelation`. Use this constant to represent the standard relation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class ReviewModelAssembler
        implements RepresentationModelAssembler<Review, EntityModel<ReviewView>> {

    @Override
    public EntityModel<ReviewView> toModel(Review review) {
        ReviewView view = ReviewView.from(review);

        EntityModel<ReviewView> model = EntityModel.of(view,
            linkTo(methodOn(ReviewController.class).one(review.getId()))
                .withSelfRel());

        model.add(linkTo(methodOn(ProductController.class)
            .one(review.getProductId()))
            .withRel(IanaLinkRelations.ABOUT));

        return model;
    }
}
```

This example assumes `ReviewView.from(...)` converts the domain object to a DTO, `Review` has `getProductId()`, and `ProductController.one(...)` is the endpoint for reading a product. `methodOn(...)` captures controller mapping metadata to build the URI; it does not invoke controller business logic.

`withRel(IanaLinkRelations.ABOUT)` sets the standard `about` relation on the link pointing to the product. When the representation is serialized as HAL, the link appears in `_links.about`.

## Advertising multiple subjects

A resource can mention multiple subjects. Multiple links with the `about` relation can be added to the model:

```java
model.add(linkTo(methodOn(ProductController.class)
    .one(review.getProductId()))
    .withRel(IanaLinkRelations.ABOUT));

if (review.getCampaignId() != null) {
    model.add(linkTo(methodOn(CampaignController.class)
        .one(review.getCampaignId()))
        .withRel(IanaLinkRelations.ABOUT));
}
```

When there are multiple links with the same relation, the HAL serializer can represent them as an array. If an association is optional, add the link only when a valid target exists. Do not create an empty `href` or placeholder URI for an unspecified subject.

Do not use multiple `about` links to describe different operations. This relation describes the subjects of the context, not actions. Actions such as `edit`, `reply`, or `cancel` need relations that represent those operations.

## Creating an about link with a known URI

If the target is an external URI or a URI provided by another system, a `Link` can be created directly:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

EntityModel<ReviewView> model = EntityModel.of(view);

model.add(Link.of(
    "https://catalog.example.com/products/sku-73",
    IanaLinkRelations.ABOUT));
```

`Link.of(String, LinkRelation)` creates a link from a URI and a relation. Use `WebMvcLinkBuilder` when the target is a Spring MVC endpoint inside the application; use `Link.of(...)` when the URI is already known or belongs to another service. In both cases, the target must accurately identify the context's subject.

If the target URI comes from user input or an external system, validate the source and allowed schemes. Do not create links blindly from unvalidated strings, as clients might follow the link to an unintended host.

## About is not an embedded resource

An `about` link only advertises the subject's URI. It does not embed the subject's representation in the response.

Example:

```json
{
  "id": "review-42",
  "_links": {
    "about": {
      "href": "/api/products/sku-73"
    }
  }
}
```

The client must follow the link if it wants to retrieve the product representation. If the API wants to embed a projection of the product, use `_embedded` with an appropriate relation and optionally provide an `about` link to the canonical product resource at the same time.

Do not confuse the `about` relation name in `_links` with an embedded relation in `_embedded`. The two sections have different roles: `_links` expresses navigation and relationships; `_embedded` contains representations of related resources.

## About and link direction

The `about` relation has directional semantics from context to subject. Example:

```text
Review ──about──> Product
```

Do not automatically reverse it into:

```text
Product ──about──> Review
```

In a product representation, a review may be a related resource or part of a reviews collection. The API can use the `reviews` or `related` relation depending on its published semantics. `about` on a product is only appropriate if a review is genuinely the subject the product representation is about, not merely because the review references the product.

## Security and target accessibility

An `about` link can reveal the subject of the context resource. For example, a link from an internal report to a customer or project can disclose the existence of that entity.

Before advertising the link, consider:

- Whether the current user is allowed to know this subject exists.
- Whether the target belongs to the user's tenant or data scope.
- Whether the URI contains sensitive information or access tokens.
- Whether the target endpoint enforces authorization on its own when called.
- Whether caching could leak one user's links to another user.

The presence of a link does not grant access permission. Clients can call the target directly, so the target endpoint must still authenticate and authorize independently. If a subject must not be disclosed, omit the link from the representation according to API policy.

## Testing the about relation

Tests should verify that the relation is right, the target URI is right, and the number of links reflects the advertised subjects.

### Unit testing the assembler

```java
EntityModel<ReviewView> model = assembler.toModel(review);

assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
assertThat(model.hasLink(IanaLinkRelations.ABOUT)).isTrue();
assertThat(model.getLinks(IanaLinkRelations.ABOUT)).hasSize(1);
```

This test assumes the review has one product subject. For a review with an additional campaign subject, assert that the number of `about` links is `2` and verify both targets.

### Verifying the HAL response

```java
mockMvc.perform(get("/api/reviews/{id}", reviewId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.about.href")
        .value(org.hamcrest.Matchers.endsWith(
            "/api/products/" + productId)));
```

This test assumes there is only one `about` link so HAL serializes it as an object. When there are multiple subjects, inspect `_links.about` as an array and verify each `href`.

### Testing multiple subjects and permissions

Tests should cover these cases:

- Review with both a product and a campaign: has two `about` links.
- Review without a campaign: only has the link to the product.
- Subject hidden by permissions: response omits that link.
- Client calls target without permission: target endpoint denies access per authorization policy.
- Target URI is generated accurately when running behind a context path or reverse proxy.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `about` for every related resource | Clients cannot distinguish the subject from general related links. | Only use when the target is the subject/topic of the context. |
| Reversing context and target | Link misstates which resource is about which. | Place `about` on the context resource and point to the subject. |
| Using `about` to point to a schema document | Clients mistake descriptive docs for the resource's subject. | Use `describedby` for resources providing descriptions. |
| Using `about` as an action link | Clients cannot tell whether it is a subject or an operation. | Use an appropriate action relation such as `edit` or a published custom relation. |
| Assuming `about` automatically embeds the target | Clients do not receive the target representation in the response. | Follow `href` or add a separate embedded projection. |
| Supporting only a single subject | Misses other topics the context refers to. | Add multiple links with the `about` relation when needed. |
| Disclosing sensitive subjects | Response leaks relationships or data outside permissions. | Apply authorization before creating links and at the target endpoint. |
| Scattering the string `"about"` | Prone to typos or inconsistency. | Use `IanaLinkRelations.ABOUT`. |

## Key takeaways

- `about` points to a resource that is the subject or topic of the link's context.
- Its semantics are defined in RFC 6903 and registered in the IANA Link Relations Registry.
- For a review talking about a product, the context is the review and the target is the product.
- A context can have multiple subjects; multiple links with the `about` relation can be advertised.
- Use `IanaLinkRelations.ABOUT` and `withRel(...)` in Spring HATEOAS.
- `about` differs from `related`, `describedby`, `profile`, `type`, and `self`.
- `about` only creates a link; it does not embed the target representation.
- A link does not grant access permission; protect the target and evaluate what subject disclosure implies.
- Test the relation, target URI, multiple subjects, optional cases, and authorization.

## References

- [IANA Link Relations Registry – about](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 6903 – Additional Link Relation Types, Section 2](https://www.rfc-editor.org/rfc/rfc6903.html#section-2)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API – LinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkBuilder.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
