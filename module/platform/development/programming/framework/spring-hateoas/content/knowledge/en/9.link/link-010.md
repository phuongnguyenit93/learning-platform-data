# Creating Immutable Links in Spring HATEOAS

In Spring HATEOAS, `Link` is an immutable value object representing a hypermedia link. Once created, you cannot directly modify the URI, relation, or metadata of that object itself. Methods prefixed with `with`, such as `withRel`, `withTitle`, or `withType`, create and return a new `Link` with the adjusted values.

This design makes link-building code predictable: a shared link retains its value, while each variant is stored as a separate object. Distinguish the immutability of the `Link` object from the permanence of the target URI. An immutable `Link` does not make the resource at that URI immutable or guarantee that the URI will exist forever.

## 1. Link is a value object

A hypermedia link has a target URI and a relation describing the link's meaning. Spring HATEOAS represents it using the `org.springframework.hateoas.Link` class.

Example creating a link to an order:

```java
import org.springframework.hateoas.Link;

Link orderLink = Link.of("/orders/42", "self");
```

Two core components:

- `href`: the URI that the client can access.
- `rel`: the relation indicating what the link represents, such as `self`, `collection`, `next`, or a business relation defined by the API.

A link can contain additional metadata such as title, media type, language, name, or deprecation information. These values help clients understand the context and how to use the link.

`Link` belongs to the HTTP representation layer. It is not a JPA entity, does not hold business state, and does not execute requests on behalf of the client.

## 2. Why is Link immutable?

An immutable object does not allow its state to change after creation. Instead of providing setters to mutate an instance directly, Spring HATEOAS provides `with...` methods that return a new instance.

For example, create an initial link and then create a version with a different relation:

```java
Link original = Link.of("/orders/42", "item");

Link selfLink = original.withRel("self");
```

After calling `withRel`:

- `original` still keeps the `item` relation.
- `selfLink` has the same URI but the `self` relation.
- The two variables reference two distinct `Link` values.

You can continue creating new variants without affecting previous ones:

```java
Link original = Link.of("/orders/42", "self");

Link titledLink = original.withTitle("Order details");

Link typedLink = titledLink.withType("application/hal+json");
```

`titledLink` has a title; `typedLink` keeps that title and adds a media type. `original` remains the initial link.

This is why you should assign the return value of a `with...` method to a variable or pass it into the next expression. If you merely call the method and ignore the return value, the original link is not updated:

```java
Link link = Link.of("/orders/42", "self");

// The new result is discarded; the link variable still holds the original value.
link.withTitle("Order details");
```

Write it as:

```java
link = link.withTitle("Order details");
```

The assignment only changes which object the variable references. It does not mutate the old `Link` object.

## 3. Common with methods

The `with...` methods create a new `Link` with one attribute changed or added.

| Method | Effect |
|---|---|
| `withRel(...)` | Assigns a different relation |
| `withHref(...)` | Creates a link with a different target URI |
| `withTitle(...)` | Adds or replaces the title |
| `withType(...)` | Adds or replaces the media type |
| `withHreflang(...)` | Adds the language of the target resource |
| `withName(...)` | Assigns a name to the link |
| `withDeprecation(...)` | Provides a URI describing deprecation status |
| `withProfile(...)` | Attaches a profile URI describing representation semantics |
| `withMedia(...)` | Attaches media information |
| `withTemplated(...)` | Sets the URI template state |

Example combining metadata:

```java
Link documentation = Link.of(
        "https://api.example.com/docs/orders",
        "describedby"
    )
    .withTitle("Order API documentation")
    .withType("text/html")
    .withHreflang("vi");
```

Each step returns a new `Link`. You can chain the calls to build the final value or split them into separate variables if you need to reuse intermediate versions.

Only add metadata that is meaningful to the API contract. For example, `type` should reflect the actual media type of the target resource; `hreflang` should reflect the language provided.

## 4. Using standard and extension relations

The relation indicates the meaning of the link. For registered relations, use constants from `IanaLinkRelations` to avoid typos:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42")
    .withRel(IanaLinkRelations.SELF);

Link collection = Link.of("/orders")
    .withRel(IanaLinkRelations.COLLECTION);
```

Common relations include:

- `self`: the current resource.
- `collection`: the collection containing or related to the resource.
- `next`, `prev`: the next page and previous page.
- `first`, `last`: the first page and last page.
- `related`: a related resource.

For custom business relationships such as canceling an order or making a payment, the API needs to define clear semantics and keep the relation stable. In HAL, extension relations should be represented as URI relations or CURIEs following the format's conventions.

```java
private static final String CANCEL_REL =
    "https://api.example.com/rels/cancel";

Link cancel = Link.of("/orders/42/cancel")
    .withRel(CANCEL_REL)
    .withTitle("Cancel this order");
```

Clients can rely on documented relations to recognize the meaning of a link. The URI in `href` specifies the concrete target; the relation tells the client what kind of navigation it is looking at.

## 5. Distinguishing Link from LinkBuilder

`Link` is the resulting link representation. `WebMvcLinkBuilder` is a tool for generating URIs from Spring MVC controller mappings.

Example:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
```

The `linkTo(...)` and `methodOn(...)` calls allow Spring HATEOAS to resolve the URI from the controller mapping and parameters. `withSelfRel()` completes the building process and returns a `Link`.

If you need to add metadata, continue chaining on the `Link` result:

```java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
)
    .withSelfRel()
    .withTitle("Order details");
```

Treat the builder as a tool serving the link construction process, and `Link` as the constructed value to attach to representations, store, or serialize. Do not confuse creating a builder with already having a complete `Link`.

## 6. Attaching immutable Links to RepresentationModel

Spring HATEOAS representation models such as `RepresentationModel`, `EntityModel`, and `CollectionModel` can hold `Link` instances.

Example using a DTO and `EntityModel`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

OrderDto dto = new OrderDto(42L, "PENDING", total);

Link self = Link.of("/orders/42", "self");
Link collection = Link.of("/orders", "collection");

EntityModel<OrderDto> model = EntityModel.of(dto);
model.add(self);
model.add(collection);
```

Each `Link` is created independently and can be reused. `EntityModel` provides the `add` API to assemble links while building the representation.

Key distinction: immutability refers to the `Link` object. Adding or organizing links on a representation model is part of model construction. Do not infer that the entire `EntityModel` or controller response is immutable merely because the `Link` instances inside it are immutable value objects.

## 7. Reusing Links safely

Because a `Link` cannot be modified in place, you can reuse a shared value across multiple representations when its URI and semantics are truly identical.

Example of a shared API documentation link:

```java
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
public class ApiDocumentationLinks {

    private static final Link ORDER_DOCUMENTATION =
        Link.of(
            "https://api.example.com/docs/orders",
            "describedby"
        ).withTitle("Order API documentation");

    public Link orderDocumentation() {
        return ORDER_DOCUMENTATION;
    }
}
```

Each call returns the same immutable `Link` value. One representation can add it without altering the value used by another representation.

If you need to build a URI that depends on an ID, tenant, user, or current request, create a separate `Link` for that context. Do not use a shared constant for URLs with dynamic data.

Sharing an immutable `Link` also does not mean the target URI will always be reachable. The target resource may be deleted, redirected, have its permissions changed, or change content over time.

## 8. Immutable Link does not mean immutable URI

The phrase “immutable link” can be interpreted in two different ways:

| Concept | Meaning |
|---|---|
| Immutable `Link` object | The `Link` object cannot be mutated in place; `with...` methods return a new `Link` |
| Stable/permanent URI | A URI kept stable in the contract so clients can continue using it |

Spring HATEOAS guarantees the immutable value model of the `Link` object. Maintaining long-lived URIs is an API design and operational responsibility.

For example, a `Link` may never change:

```java
Link payment = Link.of(
    "https://api.example.com/payments/91",
    "payment"
);
```

Yet later the server may stop serving that URI or change access permissions. The `Link` object in the application still holds the constructed URI string; that does not guarantee a request to the URI will succeed.

To support API evolution, maintain relations with stable semantics and let clients follow the returned URIs. If a target endpoint changes, the server can update `href` in new representations without requiring clients to construct paths themselves.

## 9. Testing immutable behavior

Tests should verify that `with...` methods create a new value and do not mutate the original `Link`.

Example with JUnit and AssertJ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;

class LinkImmutabilityTest {

    @Test
    void withTitleReturnsANewLinkAndKeepsOriginalValue() {
        Link original = Link.of("/orders/42", "self");

        Link titled = original.withTitle("Order details");

        assertThat(titled).isNotSameAs(original);
        assertThat(original.getHref()).isEqualTo("/orders/42");
        assertThat(titled.getHref()).isEqualTo("/orders/42");
        assertThat(original.getRel()).isEqualTo(titled.getRel());
    }
}
```

The test above verifies that a new instance is created and existing URI and relation values are preserved. You can add assertions on the title metadata using the corresponding getter API of the Spring HATEOAS version used in your project.

Besides testing the value object, test the HTTP representation after the `Link` is attached to a model:

```java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.self.title").value("Order details"));
```

Results must be checked against the application's actual media type and URI configuration. If the system generates absolute URIs, the `href` values in tests must reflect the corresponding host and context path.

## 10. Common mistakes

| Mistake | Why it is wrong | Resolution |
|---|---|---|
| Calling `withTitle` and ignoring the return value | The original `Link` does not change | Assign the result to a variable or chain calls |
| Expecting `withRel` to mutate the current relation | The method creates a new `Link` | Use the returned `Link` |
| Confusing `Link` with `LinkBuilder` | The builder constructs the URI/link; `Link` is the result | Complete the builder and store the `Link` |
| Using arbitrary undocumented relations | Clients do not understand the semantics | Use standard relations or stable URI relations |
| Using a shared `Link` for request-dependent URIs | The link may point to the wrong resource or context | Create `Link` instances per request |
| Assuming immutable means permanent | The target can still go offline | Design and maintain URIs as part of the API contract |
| Assuming `EntityModel` is also immutable | The model has APIs to add links during construction | Distinguish `Link` immutability from representation assembly |

## 11. Workflow for creating and using Links

When creating links in Spring HATEOAS, you can follow this sequence:

1. Identify the target resource and the relation describing the link's meaning.
2. Build the URI using `WebMvcLinkBuilder` or `Link.of(...)` depending on context.
3. Attach a standard relation or a documented extension relation.
4. Use `with...` methods to create variants with the necessary metadata.
5. Keep the `Link` returned from each call rather than expecting the old object to be mutated.
6. Attach the `Link` to the appropriate representation model.
7. Test both `Link` values and the serialized HTTP representation.

Immutable `Link` objects make constructing and reusing links predictable. Each variant is a distinct value that does not alter previously created links. When combined with clear relations, contract-maintained URIs, and Spring HATEOAS representation models, links become a stable, easily testable part of a hypermedia API.
