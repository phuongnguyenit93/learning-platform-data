# Relation item

A resource may represent an entire collection, such as a product catalog, a list of orders, or a group of articles. Clients often need to discover individual members of the collection to open detail views, read data, or continue navigating. IANA defines the `item` relation to express this exact relationship: when placed in the representation of a collection, an `item` link points to a resource that is a member of that collection.

The reciprocal relation is `collection`. When placed in the representation of a member, a `collection` link points to the resource representing the collection containing that member. Both relations are defined in RFC 6573 and registered in the IANA Link Relations Registry. Spring HATEOAS provides `IanaLinkRelations.ITEM` and `IanaLinkRelations.COLLECTION` to use these standard relations in Java.

This lesson belongs to the **IANA relation** chapter in the **SPRING_HATEOAS** module, focusing on the semantics of the `item` relation, how to distinguish it from `self`, `collection`, and other relations, how to create `item` links in Spring HATEOAS, how clients read multiple links with the same relation, and how to test HAL representations.

After this lesson, you will be able to:

- Explain accurately the semantics of the registered `item` relation according to RFC 6573.
- Distinguish the directions of the `item` and `collection` links.
- Identify cases to use `item` instead of `self`, `related`, or custom relations.
- Create links using `IanaLinkRelations.ITEM` in Spring HATEOAS.
- Understand how multiple links sharing the same relation are represented in HAL.
- Distinguish the `item` relation from collection names in `_embedded` and `@Relation`.
- Build clients that follow relations and `href` values instead of hard-coding URLs.
- Test `item` and `collection` links using MockMvc/JSONPath.

## 1. Semantics of the item relation

RFC 6573 defines `item` as follows: when included in a resource representing a collection, the `item` relation identifies a target resource that represents a member of that collection.

Example of a product catalog:

```text
Catalog resource: /catalogs/7
    item -> /products/42
    item -> /products/43
    item -> /products/44
```

In the representation of `/catalogs/7`, each link with the `item` relation points to a product belonging to the catalog. Clients can follow the link to open the detail resource without knowing the `/products/{id}` URL construction rule.

Importantly, `item` describes the relationship between the context resource and the target resource. It is not an endpoint name, does not require the target path to look like `/items/{id}`, and does not prescribe the HTTP method used to interact with the target.

A collection resource can advertise one or more `item` links. RFC 6573 does not require advertising every member in a single representation. For example, a page of results may contain only links to members on the current page; subsequent pages are discovered through pagination relations such as `next`.

## 2. The reciprocal collection relation

`collection` is the reciprocal relation to `item`. When the context resource represents a member, a `collection` link identifies a target resource representing the collection to which that member belongs.

Example representation of a product:

```json
{
  "id": 42,
  "sku": "KB-042",
  "name": "Mechanical Keyboard",
  "_links": {
    "self": {
      "href": "https://api.example.com/products/42"
    },
    "collection": {
      "href": "https://api.example.com/catalogs/7",
      "title": "Peripherals"
    }
  }
}
```

Here, the current resource is product 42. The `self` link points to the product itself; the `collection` link points to the catalog containing the product.

A resource can belong to multiple collections. For example, a product might belong to both the "Peripherals" catalog and the "On Sale" catalog. In that case, the product representation can contain multiple links with the `collection` relation, each pointing to a different collection.

The target of `collection` does not have to be a directly iterable list. RFC 6573 allows the target to be a document providing information about the collection that the context resource belongs to.

Both directions can be summarized as follows:

| Context resource | Relation | Target resource |
|---|---|---|
| Collection `/catalogs/7` | `item` | Member `/products/42` |
| Member `/products/42` | `collection` | Collection `/catalogs/7` |

Not every collection needs a backlink from every item. Only advertise `collection` when that relationship is meaningful and clients need to navigate back to the collection.

## 3. Distinguishing item, self, and related

These relations can appear together in a single representation while expressing different meanings:

| Relation | Semantics | Example |
|---|---|---|
| `self` | URI of the resource currently being represented. | Catalog representation points to `/catalogs/7`. |
| `item` | Target is a member of the context collection. | Catalog points to `/products/42`. |
| `collection` | Target is the collection that the context member belongs to. | Product points back to `/catalogs/7`. |
| `related` | Target is a related resource, without asserting collection membership. | Order points to a related support ticket. |

Do not use `item` merely because the target is an object or a record. If the current resource does not represent a collection, `item` semantics may be inappropriate. Similarly, do not use `related` when collection membership is clearly defined and the standard `item` relation expresses it more accurately.

Example catalog representation:

```json
{
  "id": 7,
  "name": "Peripherals",
  "_links": {
    "self": {
      "href": "https://api.example.com/catalogs/7"
    },
    "item": [
      { "href": "https://api.example.com/products/42" },
      { "href": "https://api.example.com/products/43" }
    ],
    "related": {
      "href": "https://api.example.com/recommendations/catalogs/7"
    }
  }
}
```

The two `item` links point to members of the catalog. The `related` link points to a related resource that is not a member of the catalog.

## 4. item is a standard relation, not an extension relation

`item` is registered in the IANA Link Relations Registry under RFC 6573. Therefore, when the semantics fit, use the standard relation rather than inventing custom relations such as `product`, `catalogEntry`, or `member` for the same meaning.

In Spring HATEOAS, use the `IanaLinkRelations.ITEM` constant:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link itemLink = Link.of("/products/42", IanaLinkRelations.ITEM);
```

The reciprocal relation also has a corresponding constant:

```java
Link collectionLink = Link.of("/catalogs/7", IanaLinkRelations.COLLECTION);
```

Using constants avoids typos and makes it explicit that this is a standard relation. `LinkRelation.of("item")` can also create a relation value, but `IanaLinkRelations.ITEM` expresses the intent to use a registered relation more clearly.

A standard relation does not turn the target URI into a special endpoint. The server still controls routing, representation, and access permissions for the target resource.

## 5. Creating item links in Spring HATEOAS

Suppose the application has controllers for catalogs and products:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductService productService;

    ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping("/{id}")
    EntityModel<ProductResponse> one(@PathVariable("id") Long id) {
        ProductResponse product = productService.findResponseById(id);
        return EntityModel.of(product);
    }
}
```

To create an `item` link from the controller mapping, use `WebMvcLinkBuilder`:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link item = linkTo(methodOn(ProductController.class).one(42L))
        .withRel(IanaLinkRelations.ITEM);
```

`methodOn` describes the target method so Spring HATEOAS can inspect the mapping; it does not execute product query logic. `withRel(IanaLinkRelations.ITEM)` attaches the `item` semantics to the link.

## 6. Adding multiple item links to a collection representation

A resource representing a collection can advertise multiple `item` links. For example, a catalog displaying the products on the current page:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

List<EntityModel<ProductResponse>> products = productService.findFeatured().stream()
        .map(productAssembler::toModel)
        .toList();

CollectionModel<EntityModel<ProductResponse>> catalog =
        CollectionModel.of(products,
                linkTo(methodOn(CatalogController.class).one(7L)).withSelfRel());

catalog.add(
        linkTo(methodOn(ProductController.class).one(42L))
                .withRel(IanaLinkRelations.ITEM),
        linkTo(methodOn(ProductController.class).one(43L))
                .withRel(IanaLinkRelations.ITEM)
);
```

This example assumes `CatalogController.one(7L)` returns the catalog representation and `ProductController.one(id)` returns the product representation. `CollectionModel` contains the embedded representations; the `item` links are added at the collection level to explicitly advertise the member URIs.

If each embedded `EntityModel` already has a `self` link, clients can also discover each product's URI from `_embedded`. Adding separate `item` links can be useful when the API wants to advertise membership explicitly or when full item representations are not embedded. Avoid creating two inconsistent link sources; both embedded items and `item` links must point to the same resources.

## 7. How does HAL represent multiple item links?

In HAL, the relation name becomes a key under `_links`. When a collection advertises multiple links with the `item` relation, the relation value is represented as an array of link objects:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/catalogs/7"
    },
    "item": [
      {
        "href": "https://api.example.com/products/42",
        "title": "Mechanical Keyboard"
      },
      {
        "href": "https://api.example.com/products/43",
        "title": "Wireless Mouse"
      }
    ]
  }
}
```

If there is only a single `item` link, Spring HATEOAS serializes that relation as a single link object by default. When there are multiple links with the same relation, the serializer uses an array. Therefore, generic clients should handle both shapes.

If the application needs a single link to always be represented as an array, `HalConfiguration` can be configured with `RenderSingleLinks.AS_ARRAY`. This is a HAL serialization policy and does not change the semantics of the `item` relation. Only change this policy when clients have an explicit, tested contract for it.

## 8. Reading item links on the client

The client should look up the `item` relation in `_links`, normalize the value to a list, and follow each `href`:

```javascript
function getLinksByRelation(document, relation) {
  const value = document?._links?.[relation];

  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

async function loadCatalogItems(catalogDocument) {
  const itemLinks = getLinksByRelation(catalogDocument, "item");

  return Promise.all(itemLinks.map(async link => {
    const response = await fetch(link.href, {
      headers: { Accept: "application/hal+json" }
    });

    if (!response.ok) {
      throw new Error(`Failed to load item: HTTP ${response.status}`);
    }

    return response.json();
  }));
}
```

The client does not need to know which table the target resource is stored in or how URLs are generated from IDs. It only needs to know that `item` means a collection member and use the `href` advertised by the server.

If the collection already embeds representations in `_embedded`, the client can use the embedded data directly and follow `item` links only when it needs to fetch the full representation or refresh a resource. Avoid refetching every item if the data is already present and fresh enough for the use case.

## 9. item does not mean all collection members

A collection representation may advertise only a subset of `item` links. For example:

- The current page has 20 products out of a large collection.
- The catalog shows only featured products.
- The client lacks permission to view certain members.
- The server only advertises items matching the current filter.

Therefore, clients should not infer that the list of `item` links in a single response always represents every member of the collection. If the collection is paginated, the client needs to follow pagination relations such as `next`, `prev`, `first`, and `last`. If the API supports filtering or searching, use the advertised affordances/links for those queries.

The `item` relation also does not define sort order. If ordering matters, the representation should convey order in the embedded collection or via appropriate metadata/contract. Clients should not re-sort items based solely on their URIs.

## 10. item and collection can appear multiple times

A collection can have multiple `item` links. Conversely, an item can belong to multiple collections, so the item's representation can have multiple `collection` links.

RFC 6573 also allows a single target link to carry both the `item` and `collection` relations if the target is both a member of the context collection and itself represents a collection. For example, a subcatalog that is an item of a parent catalog while having its own items:

```http
Link: </catalogs/7/subcatalogs/3>; rel="item collection"
```

This does not mean the two relations must always appear together. Only advertise multiple relations on the same link when all semantics hold true for the context and target resource.

In HAL, relations can be represented as separate keys or multiple relation values depending on serializer support. When advertising two relations for the same target, inspect the actual JSON output and ensure clients can recognize both meanings properly.

## 11. Distinguishing item links from embedded relations in HAL

HAL has two mechanisms that are often confused:

- `_links.item`: standard IANA relation, linking to a resource that is a member of the collection.
- `_embedded.products`: one or more representations embedded under the `products` relation.

Example:

```json
{
  "_links": {
    "self": { "href": "/catalogs/7" },
    "item": [
      { "href": "/products/42" },
      { "href": "/products/43" }
    ]
  },
  "_embedded": {
    "products": [
      { "id": 42, "name": "Mechanical Keyboard" },
      { "id": 43, "name": "Wireless Mouse" }
    ]
  }
}
```

`item` describes the relationship between the collection and each target URI. `products` under `_embedded` is the relation name used to group the embedded representations. Both mechanisms can appear together, but they are not synonymous and do not have to share the same name.

## 12. `@Relation` does not declare an IANA item link

Spring HATEOAS provides the `@Relation` annotation to customize a resource's relation name when embedded in HAL. Example:

```java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "product", collectionRelation = "products")
public record ProductResponse(Long id, String name) {
}
```

`itemRelation = "product"` and `collectionRelation = "products"` control the names used for single and collection representations in the `_embedded` context. They do not automatically create links with the IANA `item` relation in `_links`.

If you need a link to a collection member, add a `Link` with `IanaLinkRelations.ITEM`. If you need to rename an embedded relation, use `@Relation` or `LinkRelationProvider`. These two configurations serve two different purposes.

## 13. Link headers and other media types

The `item` relation is not specific to HAL. RFC 6573 defines it as a Web Link Relation usable across multiple media types. An HTTP `Link` header can advertise `item` links:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </products/42>; rel="item"; title="Mechanical Keyboard"
Link: </products/43>; rel="item"; title="Wireless Mouse"
```

In HAL, the same semantics are expressed inside `_links`. In HTML, the relation can appear on an anchor as `rel="item"`. The syntax differs, but the relation's meaning remains that the target resource is a member of the context collection.

This lets clients understand `item` semantics across multiple formats, provided the client supports the link representation of the media type in use.

## 14. Testing the item relation with MockMvc

Tests should verify that the relation appears on the right resource, with the right target, and with the right media type. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ItemRelationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void catalogPublishesLinksToItsMemberResources() throws Exception {
        mockMvc.perform(get("/catalogs/7").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("/catalogs/7")))
                .andExpect(jsonPath("$._links.item[0].href")
                        .value(containsString("/products/42")))
                .andExpect(jsonPath("$._links.item[1].href")
                        .value(containsString("/products/43")));
    }

    @Test
    void productPublishesItsContainingCollection() throws Exception {
        mockMvc.perform(get("/products/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("/products/42")))
                .andExpect(jsonPath("$._links.collection.href")
                        .value(containsString("/catalogs/7")));
    }
}
```

This example assumes the fixture for catalog `7` contains at least two products `42` and `43`, and product `42` advertises a link back to catalog `7`. If the response contains only one `item` link, Spring HATEOAS may by default serialize `$._links.item` as an object instead of an array; in that case, the assertion must read an object or normalize object/array in the test client.

In server-side unit tests, you can check the number of links with the same relation directly on the model:

```java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(catalog.getLinks(IanaLinkRelations.ITEM)).hasSize(2);
```

`getLinks(relation)` returns all links with that relation; `getLink(relation)` is only appropriate when the code expects at most one link.

Additional test cases to consider:

- A collection with no `item` links.
- A collection with exactly one `item` link.
- A collection with multiple `item` links.
- An item belonging to multiple collections with multiple `collection` links.
- An `item` relation whose target URI matches the `self` link of the embedded resource.
- HAL response having the proper `Content-Type`.
- A user lacking permission to access the item target.

## 15. Security and item accessibility

An `item` link helps clients discover member URIs, but it does not grant access permission. The server must still enforce authentication and authorization at the target endpoint. Avoid advertising links to resources the user is not allowed to see if disclosing the URI also leaks sensitive information.

When a collection is filtered by tenant or permissions, the list of `item` links should reflect the scope of data allowed to be disclosed. The item endpoint must still check permissions independently because clients can request a known URI directly.

Clients should also treat `href` as data coming from the server. If a link may point to an external origin, do not automatically forward cookies or bearer tokens of the current API to that origin. Apply appropriate origin and credential policies.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `item` for any link to an object | The relation does not reflect collection membership semantics. | Only use when the context is a collection and the target is a member. |
| Confusing `item` with `self` | Clients misinterpret the URI of the current resource. | `self` points to the current resource; `item` points from a collection to a member. |
| Confusing `collection` with `item` | Navigation direction is reversed. | Collections use `item`; members use `collection`. |
| Assuming an `item` link must have path `/items/{id}` | Clients become locked into URL structure. | Use any valid URI and advertise it via `href`. |
| Assuming `_links.item` is always an array | Client fails when there is only one link. | Support both object and array shapes. |
| Treating the list of `item` links as the entire collection | Clients miss pages or restricted members. | Use pagination/filter links and do not infer completeness. |
| Confusing `@Relation(itemRelation=...)` with IANA `item` | Renames the embedded relation without creating an `item` link. | Use `IanaLinkRelations.ITEM` to create the link. |
| Assuming an `item` link grants access permission | The endpoint can still be called directly. | Enforce authorization at the target resource. |
| Using `related` when member semantics are clear | Clients lose reusable standard semantics. | Prefer the registered `item` relation. |

## 17. Workflow for applying the item relation

When designing links to the members of a collection, follow these steps in order:

1. Determine whether the context resource actually represents a collection.
2. Determine whether the target resource is a member of that collection.
3. Use the standard `item` relation; in Spring HATEOAS, prefer `IanaLinkRelations.ITEM`.
4. Build `href` from controller mappings, `EntityLinks`, or an appropriate link factory.
5. If the item also needs reverse navigation, advertise the `collection` relation in the item's representation.
6. If a relation can have multiple targets, ensure clients handle both object and array forms in HAL.
7. Distinguish `item` links in `_links` from embedded relations in `_embedded`.
8. Preserve pagination/filter links if the collection only advertises a subset of members.
9. Test the relation, target URI, media type, and access control.

The `item` relation allows a collection to advertise its members with standard semantics understandable across media types. When used with the proper direction, clients can follow each `href` without guessing endpoint structures, while the server remains free to change URIs and resource organization.

## References

- [RFC 6573 – The Item and Collection Link Relations](https://www.rfc-editor.org/rfc/rfc6573.html)
- [IANA – Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [Spring HATEOAS – IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS – LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
