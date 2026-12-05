# Link title

An API may return an `orders` link so the client can navigate back to the order list. The `orders` relation indicates what the link means in the API contract, while `href` indicates the target to access. However, when displaying links to users, a human-friendly label such as “Order list” is more helpful than a technical relation name. Spring HATEOAS lets you attach `title` metadata to a `Link` to provide this text hint.

`title` is an optional attribute carrying human-readable descriptive information about the link. It helps clients or API consumers understand more about the link target, but it does not replace `rel`, `href`, or affordances. In Spring HATEOAS, you can set the title with `withTitle(...)` and read it back with `getTitle()`.

## What is a link title?

In the Web Linking model, a link typically has a target (`href`) and a relation (`rel`). Beyond those two components, a link can carry additional metadata such as a title, media type, target language, or a name used to distinguish links.

`title` is a short, human-readable text label describing the link. For example:

| Component | Value | Meaning |
| --- | --- | --- |
| `rel` | `orders` | The link has an “order list” relationship with the current resource. |
| `href` | `/api/orders` | The URI that the client can access. |
| `title` | `Order list` | A friendly label describing the link to readers or clients. |
| `type` | `application/hal+json` | Media type hint for the target resource if declared. |

In HTTP Web Linking, the `title` attribute is defined as a descriptive parameter carrying human-readable information for the link. HAL also allows link objects to contain a `title` field. Spring HATEOAS provides APIs to build and serialize that metadata.

HAL example:

```json
{
  "_links": {
    "orders": {
      "href": "https://api.example.com/api/orders",
      "title": "Order list"
    }
  }
}
```

Clients can use `title` as a display label hint. Whether to display it is up to the client; a client might use the relation to select an icon or behavior and use `title` as the text content.

## Distinguishing title from rel and href

These three attributes answer three different questions:

- **`rel` – what relationship does this link have?** This is the machine-readable semantics used to recognize the link's role, such as `self`, `next`, `orders`, or `cancel`.
- **`href` – where should the client go?** This is the target URI. Clients follow the link instead of constructing URLs from IDs or path conventions.
- **`title` – how can the link be described in words?** This is a text hint for humans or clients, such as “Next page” or “Customer profile”.

Do not use `title` to decide business behavior. Clients should rely on `rel`, affordances, and the media type contract to understand actions; `href` determines the target. `title` can change by language or phrasing without changing the meaning of the relation.

For example, the following values describe a link to the order collection:

```json
{
  "rel": "orders",
  "href": "/api/orders",
  "title": "Order list"
}
```

If `title` changes to “My orders” while the relation and target remain the same, clients still recognize the link via `rel="orders"`. If `rel` changes to another relation, that is a semantic change to the contract and must be treated as an API change.

## Distinguishing title from other link attributes

A Spring HATEOAS `Link` can carry multiple pieces of metadata. Each attribute has its own role:

| Attribute | Purpose | Example |
| --- | --- | --- |
| `rel` | Relationship of the link to the current resource | `self`, `orders`, `next` |
| `href` | Target URI | `/api/orders?page=1` |
| `title` | Short, human-readable description of the link | `Next page` |
| `type` | Media type hint for the target | `application/hal+json` |
| `hreflang` | Language of the target representation | `vi`, `en` |
| `name` | Name distinguishing a link, useful when multiple links share a relation | `primary`, `archive` |
| `deprecation` | URI with information that the link has been deprecated | `https://api.example.com/deprecations/orders-v1` |
| `profile` | URI describing the profile of the target representation | `https://api.example.com/profiles/order` |

`title` does not replace `hreflang`: `title` is a label describing the link, whereas `hreflang` indicates the language of the target resource. An English label does not mean the target representation is guaranteed to be in English.

`title` also does not replace `type`. Clients should not infer the media type of the target resource from the `title` text. Similarly, `name` is metadata identifying a link in certain cases; it is not display text for users.

## Creating title with Spring HATEOAS

Spring HATEOAS provides `Link.withTitle(String)` to create a new link with a title. `Link` is an immutable value type; the `with...` methods return a link with updated metadata, so you must retain the returned value.

### Creating a link directly

```java
import org.springframework.hateoas.Link;

Link ordersLink = Link.of("/api/orders")
    .withRel("orders")
    .withTitle("Order list");
```

The link has the `orders` relation, target `/api/orders`, and a descriptive title. You can add this link to a model:

```java
EntityModel<OrderView> model = EntityModel.of(order,
    Link.of("/api/orders/" + order.id()).withSelfRel(),
    ordersLink);
```

In real applications, you should create links from controller mappings to avoid concatenating URLs manually. The next example uses `WebMvcLinkBuilder`.

### Creating title from controller mappings

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link ordersLink = linkTo(methodOn(OrderController.class).all())
    .withRel("orders")
    .withTitle("Order list");
```

`linkTo(methodOn(...))` generates the target based on the controller mapping. `withRel("orders")` attaches the relation semantics; `withTitle(...)` adds the label. Creating links via mappings keeps URIs aligned with endpoint configuration changes.

### Adding title to EntityModel

A controller can set titles for links in a representation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<OrderView> all() {
        return CollectionModel.of(orders.findRecent(),
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        OrderView order = orders.get(id);

        Link self = linkTo(methodOn(OrderController.class).one(id))
            .withSelfRel()
            .withTitle("Order details");

        Link collection = linkTo(methodOn(OrderController.class).all())
            .withRel("orders")
            .withTitle("Order list");

        return EntityModel.of(order, self, collection);
    }
}
```

The example assumes `OrderService.get(...)` returns `OrderView` and the controller has an `all()` method for the collection. Here, `title` is metadata on each link, not a data field added to `OrderView`.

## Title in HAL responses

When the application returns HAL (`application/hal+json`), `title` is serialized as the `title` property inside the link object under `_links`.

Example response:

```json
{
  "id": "ord-1042",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042",
      "title": "Order details"
    },
    "orders": {
      "href": "https://api.example.com/api/orders",
      "title": "Order list"
    }
  }
}
```

`title` is optional metadata. If `title` is omitted, the link is still valid and the client can still navigate via `href`. The client can fall back to `rel` as a label, or generate its own label according to its UI conventions.

Do not assume every media type serializes links the same way HAL does. If the API supports multiple media types, check each format's documentation and test responses under the corresponding `Accept` header.

## When should you set title?

`title` is useful when a technical relation is not friendly enough to display directly or when links need to be clearly distinguished within a set of multiple links.

Common cases:

- **Navigation:** `self` can have the title “Order details”, while `orders` has the title “Order list”.
- **Pagination:** the `next` link has the title “Next page”; the `prev` link has the title “Previous page”.
- **Related resources:** the `customer` link has the title “Customer profile”.
- **Business actions:** the `cancel` link has the title “Cancel order” if the action is currently available.
- **Multiple links with the same relation:** `title` can help readers distinguish targets such as “Guide documentation” and “Archived documentation”, while the relation and `name` are defined according to the appropriate contract.

You do not need to set `title` on every link. If the relation is already clear and clients have no need to display labels, this attribute can be omitted. Adding `title` does not grant a link new capabilities and does not replace affordances when clients need to know the HTTP method, content type, or input fields.

## Writing concise and consistent titles

A title should describe the link's target or purpose in clear language. Some principles:

1. **Short and meaningful:** use “Order list” instead of a long sentence explaining the entire workflow.
2. **Accurately describe the target:** a `customer` link should have a title about the customer profile, not an unrelated operation.
3. **Consistent:** the same relation should use consistent phrasing across endpoints.
4. **Do not embed sensitive data:** avoid putting emails, phone numbers, tokens, or private information into `title`.
5. **Do not encode logic into text:** clients should not parse title strings to determine state or permissions.
6. **Localizable:** if the API serves multiple languages, `title` should be generated according to the agreed locale.

`title` is display text or a hint for users, so avoid misleading content. If a link is only available in certain states, emit the link only when appropriate and let the server re-verify permissions and business rules when receiving the request.

## Localizing title

Spring HATEOAS does not automatically translate `title` according to the user's language. The application can use Spring's `MessageSource` to look up a label by locale and pass it to `withTitle(...)`.

Example:

```java
Link ordersLink = linkTo(methodOn(OrderController.class).all())
    .withRel("orders")
    .withTitle(messageSource.getMessage(
        "api.link.orders",
        null,
        locale));
```

Here, `messageSource` is a `MessageSource` bean and `locale` is the language resolved for the request. Message bundles can declare:

```properties
# messages_vi.properties
api.link.orders=Danh sách đơn hàng
```

```properties
# messages_en.properties
api.link.orders=Order list
```

Apply the same locale policy to all titles in a single response. If the server negotiates language via `Accept-Language`, make sure responses and caches handle the `Vary: Accept-Language` header properly so labels are not mixed up across languages.

`hreflang` is separate metadata used to describe the language of the target resource. It does not automatically determine the language of `title` and does not replace string localization.

## Testing link title

Tests should verify that `title` is included on the right relation and serialized according to the published media type. With MockMvc and HAL:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.title")
        .value("Order details"))
    .andExpect(jsonPath("$._links.orders.title")
        .value("Order list"));
```

You can test link creation at the unit test level:

```java
Link link = Link.of("/api/orders")
    .withRel("orders")
    .withTitle("Order list");

assertThat(link.getRel().value()).isEqualTo("orders");
assertThat(link.getHref()).isEqualTo("/api/orders");
assertThat(link.getTitle()).isEqualTo("Order list");
```

Beyond the `title` value, verify that `href` and `rel` remain correct. Testing `title` alone does not prove the link points to the right resource.

If `title` is localized, test at least one other locale to ensure the string changes properly while the relation and link target remain unchanged. If `title` is not configured, check that clients still handle links missing the `title` field normally.

## Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `title` instead of `rel` | Clients lack a stable relation to identify link semantics. | Keep meaningful relations; `title` only adds a readable label. |
| Using `title` instead of `href` | Clients do not know the target URI to access. | Provide a valid `href` and use `title` as metadata. |
| Parsing `title` strings to decide actions | Language or wording changes can break clients. | Rely on `rel`, affordances, and media types. |
| Setting overly long or vague titles | Labels are hard to read and do not help distinguish links. | Use short phrases accurately describing the target or action. |
| Thinking `hreflang` is the language of `title` | Clients may misunderstand the language of the target representation. | Localize `title` separately; use `hreflang` for the target resource's language. |
| Not keeping the result of `withTitle(...)` | The title is not attached to the returned link. | Assign the link returned from the `with...` chain because `Link` is immutable. |
| Assuming every media type includes `title` | Clients depend on metadata absent in the active format. | Test each media type and treat `title` as optional. |

## Key takeaways

- `title` is optional metadata providing a human-readable text label for a link.
- `rel` describes the relationship semantics; `href` is the target; `title` is a descriptive hint for readers or clients.
- Spring HATEOAS supports setting a title with `Link.withTitle(...)` and reading it with `getTitle()`.
- With HAL, `title` appears inside the link object under `_links`.
- `title` does not replace affordances, does not determine permissions, and should not be parsed for business logic.
- Localize `title` via `MessageSource` if the API serves multiple locales; `hreflang` describes the language of the target.
- Test `title` alongside `rel`, `href`, and the media type to protect the hypermedia contract.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [HAL – Hypertext Application Language](https://stateless.group/hal_specification.html)
