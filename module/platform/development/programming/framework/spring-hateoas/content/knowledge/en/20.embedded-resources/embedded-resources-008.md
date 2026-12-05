# Depth Limiting

## Objectives

After this lesson, you will be able to determine resource embedding depth in a hypermedia response, limit the number of `_embedded` layers to avoid oversized or cyclic representations, build nested HAL using `HalModelBuilder`, preserve links to resources at non-embedded levels, and test the enforced limits.

## 1. Why Is Depth Limiting Necessary?

A resource often links to many other resources. For example, an order has a customer, the customer has an address, the address belongs to a region, and the region has a list of administrative subdivisions. If an API embeds every relationship recursively, a single response can contain many layers of data.

A simple resource graph:

```mermaid
flowchart TD
    O[Order] --> C[Customer]
    C --> A[Address]
    A --> R[Region]
    R --> D[District]
    D --> W[Ward]
```

If a client only needs order, customer, and address information, embedding region, district, and ward makes the response larger than necessary. In models with bidirectional relationships—for instance, a customer has orders and each order contains the customer—recursive embedding can even repeat the same resource multiple times.

Embedding depth limiting defines how many levels of child resources are placed directly inside `_embedded`. Once the limit is reached, the API can still provide links to the next resources so clients can fetch them separately when needed.

Key benefits:

- Keeps responses compact and reduces data transferred over the network.
- Prevents generating cyclic or excessively deep representations.
- Reduces mapping and serialization cost for unnecessary relationships.
- Gives clients control over fetching additional resources on demand.
- Gives the API contract consistent rules on how much data is embedded.

## 2. How Is Depth Calculated?

An intuitive convention treats the root resource as depth 0. Each time a relationship is traversed and a child resource is embedded, depth increases by 1.

Example with a limit of `maxDepth = 2`:

| Depth | Resource | Representation |
|---:|---|---|
| 0 | Root order | Primary payload |
| 1 | Customer | Embedded |
| 2 | Customer address | Embedded |
| 3 | Address region | Link only |
| 4 | District | Not expanded in this response |

Illustrative HAL structure:

```json
{
  "id": "order-42",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    }
  },
  "_embedded": {
    "customer": {
      "id": "customer-7",
      "_links": {
        "self": {
          "href": "/customers/customer-7"
        }
      },
      "_embedded": {
        "address": {
          "id": "address-15",
          "_links": {
            "self": {
              "href": "/addresses/address-15"
            },
            "region": {
              "href": "/regions/3"
            }
          }
        }
      }
    }
  }
}
```

In this example, the region does not appear in `_embedded` because the limit has been reached. The `region` link still allows the client to load that resource in a separate request.

The depth convention must be clearly defined in the API. Some systems count the root as 1 instead of 0; what matters is that documentation, code, and tests share the same convention.

## 3. How Does Spring HATEOAS Control Embedding?

Spring HATEOAS provides representation models such as `EntityModel` and `CollectionModel`, along with the dedicated HAL builder API `HalModelBuilder`. With `HalModelBuilder`, the application explicitly specifies which resources are embedded via `embed(...)`. The builder can also embed another HAL representation, enabling nested `_embedded` structures.

This means the assembler or representation-building component decides which relationships to embed and at which level to stop. `HalModelBuilder` does not take a global `maxDepth` parameter to automatically traverse an entire object graph. Place the depth policy inside your model-building logic.

For example, the builder creates a HAL representation from a primary payload and adds a child resource:

```java
RepresentationModel<?> model = HalModelBuilder
        .halModelOf(orderSummary)
        .link(orderSelfLink)
        .embed(customerRepresentation, LinkRelation.of("customer"))
        .build();
```

Where:

- `halModelOf(...)` sets the primary payload of the representation.
- `link(...)` adds a link at the current representation level.
- `embed(..., LinkRelation.of("customer"))` embeds the customer representation under the `customer` relation.
- `build()` builds the representation for Spring HATEOAS to serialize as HAL.

The child resource can be a plain data object or another HAL representation containing its own links and deeper embedded resources. This ability to nest HAL representations is what lets the application control each layer.

## 4. Building Depth-Limited HAL Representations

Suppose a system manages hierarchical categories. Each category may have a parent category. The API wants to embed the parent category chain up to two levels; beyond that, it exposes only a link to the next parent category.

Create a compact DTO for the exposed data:

```java
public record CategorySummary(
        UUID id,
        String name
) {
}
```

The assembler uses `HalModelBuilder` to build the representation recursively:

```java
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class CategoryHalAssembler {

    private static final int MAX_EMBED_DEPTH = 2;

    public RepresentationModel<?> toModel(Category category) {
        return toModel(category, 0, MAX_EMBED_DEPTH);
    }

    private RepresentationModel<?> toModel(
            Category category, int depth, int maxDepth) {

        int remainingDepth = Math.max(0, maxDepth - depth);

        HalModelBuilder builder = HalModelBuilder
                .halModelOf(new CategorySummary(
                        category.getId(),
                        category.getName()))
                .link(linkTo(methodOn(CategoryController.class)
                        .getCategory(category.getId(), remainingDepth))
                        .withSelfRel());

        Category parent = category.getParent();

        if (parent != null) {
            int childDepth = Math.max(0, maxDepth - depth - 1);

            Link parentLink = linkTo(methodOn(CategoryController.class)
                    .getCategory(parent.getId(), childDepth))
                    .withRel("parent");

            // Always expose the link; embed the payload only while depth budget remains.
            builder.link(parentLink);

            if (depth < maxDepth) {
                builder.embed(
                        toModel(parent, depth + 1, maxDepth),
                        LinkRelation.of("parent")
                );
            }
        }

        return builder.build();
    }
}
```

The controller receives the client's requested embed depth and clamps it to the server's maximum policy:

```java
@RestController
@RequestMapping("/categories")
public class CategoryController {

    private static final int SERVER_MAX_EMBED_DEPTH = 2;

    private final CategoryService categoryService;
    private final CategoryHalAssembler assembler;

    public CategoryController(
            CategoryService categoryService,
            CategoryHalAssembler assembler) {
        this.categoryService = categoryService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public RepresentationModel<?> getCategory(
            @PathVariable UUID id,
            @RequestParam(defaultValue = "1") int embedDepth) {

        int effectiveDepth = Math.min(
                Math.max(embedDepth, 0),
                SERVER_MAX_EMBED_DEPTH
        );

        Category category = categoryService.getRequired(id);
        return assembler.toModel(category, effectiveDepth);
    }
}
```

In this example, the assembler can provide an overload accepting the validated depth:

```java
public RepresentationModel<?> toModel(Category category, int maxDepth) {
    return toModel(category, 0, maxDepth);
}
```

The `getCategory(id, remainingDepth)` calls in the link builder preserve the remaining embed depth when clients follow links to child resources. If you do not want to expose depth control via a query parameter, omit `embedDepth` from the controller and keep a policy constant inside the assembler.

How it works:

1. The root starts at depth 0.
2. If the resource has a parent relationship, the assembler always creates a `parent` link.
3. While `depth < maxDepth`, the assembler builds the parent representation and embeds it under the `parent` relation.
4. Once the limit is reached, the assembler stops recursing; the `parent` link remains so the client can load it separately.
5. Each representation has a self link reflecting the corresponding resource's URI.

The snippet assumes `Category` has `getId()`, `getName()`, and `getParent()`, with corresponding service and controller mappings implemented. For another relationship such as customer, address, or order items, adapt the child resource lookup and relation accordingly.

## 5. Clamping Client-Supplied Values

If the API allows clients to specify `embedDepth`, the server must still enforce a maximum threshold. Never trust request values directly:

```java
int effectiveDepth = Math.min(
        Math.max(requestedDepth, 0),
        SERVER_MAX_EMBED_DEPTH
);
```

Rules:

- Negative values are clamped to 0, meaning no child resources are embedded.
- Values within the allowed range are used as-is.
- Values greater than the server limit are capped at the maximum.
- If the parameter has an invalid data type, Spring MVC may return a binding error; align error handling with the API contract.

Server-side limits protect both processing cost and response size. Letting clients request arbitrary unbounded depth allows a single request to trigger loading and serializing a massive resource graph.

You do not need to offer a depth parameter on every API. If clients have no practical need for it, a fixed per-endpoint depth is usually easier to document and test.

## 6. Handling Cyclic Relationships and Repeated Resources

Maximum depth guarantees recursion stops after a finite number of levels, even when data contains cycles. However, it does not prevent the same resource from appearing repeatedly across multiple branches of the same representation.

For example, two orders might embed the same customer, or two categories might point to a shared parent category. When the relationship graph is complex, consider tracking a set of visited IDs along the current branch.

Approach:

```java
if (depth >= maxDepth || visitedIds.contains(resource.getId())) {
    builder.link(resourceLink);
} else {
    visitedIds.add(resource.getId());
    builder.embed(toModel(child, depth + 1, maxDepth, visitedIds),
            LinkRelation.of("child"));
    visitedIds.remove(resource.getId());
}
```

Here, `visitedIds` represents resources present along the current recursion branch. When backtracking from a branch, remove the ID from the set so another branch can still embed the same resource if the contract allows it.

If you want to eliminate every resource that has already appeared in any branch, use a global ID set across the entire representation build. The two policies have different semantics:

- **Per-branch:** prevents cycles along the current path while allowing the same resource to appear in two different branches.
- **Global:** embeds each resource only once in the entire response; subsequent occurrences expose only a link.

Choose the policy that matches the data's semantics. Do not suppress a resource merely because its ID repeats if clients need to see that same resource in multiple contexts.

## 7. Depth Differs from Element Count

Depth limiting controls only the number of nesting levels. It does not limit the number of elements at each level.

For example, an order might embed a list of 10,000 line items. Even with `maxDepth = 1`, the response can still be huge. For large collections, combine depth limiting with:

- Pagination or item count limits.
- Linking to a separate collection endpoint.
- Embedding only a subset of elements or summary fields when appropriate.
- Bounding response size and processing time.
- Separating detailed data from the overview representation.

HAL example embedding only a summary subset while providing a link to the full collection:

```json
{
  "id": "order-42",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "items": {
      "href": "/orders/order-42/items"
    }
  },
  "_embedded": {
    "recentItems": [
      {
        "id": "item-1",
        "name": "Keyboard"
      },
      {
        "id": "item-2",
        "name": "Mouse"
      }
    ]
  }
}
```

The `recentItems` relation represents only the summary subset committed to by the endpoint. The `items` link leads to the full collection, which can support pagination. If clients need deeper data or more items, they fetch them separately via that link.

## 8. Do Not Let Persistence Entities Dictate Response Depth

A common mistake is returning a JPA entity with bidirectional relationships directly and letting Jackson serialize the entire object graph. That makes the response structure depend on persistence mapping, leading to:

- Reference cycles between two entities.
- Lazy loading triggering unexpected queries.
- Internal data being exposed.
- Payloads changing whenever database relationships change.
- Difficulty defining exact hypermedia depth limits.

Use DTOs or representation models to explicitly decide which fields and relationships are embedded. The service can load just the data needed; the assembler or `HalModelBuilder` builds the representation up to the permitted depth.

`@JsonIgnore`, `@JsonManagedReference`, or `@JsonBackReference` can assist serialization in some Jackson models, but they do not replace a hypermedia embedding policy. Those annotations control property serialization rather than expressing the navigation relationships the API intends to publish.

Also note that limiting representation depth does not automatically limit database query depth. If the service loads a huge graph before the assembler stops embedding, query costs remain high. Pair representation limits with appropriate projections, fetch plans, or queries.

## 9. Testing Depth Limits

Tests should verify both the `_embedded` structure and the remaining links at the cutoff level. With HAL, you can use MockMvc:

```java
mockMvc.perform(get("/categories/{id}", rootId)
        .param("embedDepth", "1")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.parent").exists())
    .andExpect(jsonPath("$._embedded.parent._embedded.parent")
            .doesNotExist())
    .andExpect(jsonPath("$._embedded.parent._links.parent.href")
            .exists());
```

With `embedDepth=0`, the response does not embed the parent resource but still includes the link:

```java
mockMvc.perform(get("/categories/{id}", rootId)
        .param("embedDepth", "0")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.parent").doesNotExist())
    .andExpect(jsonPath("$._links.parent.href").exists());
```

Test values exceeding the threshold to verify that the server enforces the limit:

```java
mockMvc.perform(get("/categories/{id}", rootId)
        .param("embedDepth", "99")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.parent").exists())
    .andExpect(jsonPath("$._embedded.parent._embedded.parent")
            .exists())
    .andExpect(jsonPath("$._embedded.parent._embedded.parent._embedded.parent")
            .doesNotExist());
```

In addition, test that:

1. A resource with no child relationships does not produce an unintended empty `_embedded`.
2. Depth 0 returns only the root payload and related links.
3. Maximum depth returns the exact configured number of embedded layers.
4. Cyclic relationships do not cause infinite recursion.
5. Links at the cutoff level still point to valid endpoints.
6. Large collections are paginated or item-bounded independently of depth.
7. The self link preserves the depth parameter if that parameter is part of the representation.

When asserting JSONPaths, use the exact relation names exposed by `LinkRelation` or `@Relation`. Relation names in `_embedded` are part of the contract clients rely on.

## 10. Common Mistakes

**Confusing depth limits with element count limits.** A single level can contain thousands of items. Paginate or limit item counts separately.

**Omitting embedded data without providing a link.** Clients lose the ability to discover resources at the next level. When not embedding, keep the relation link if the resource remains accessible.

**Letting clients request arbitrary depth.** Large values can produce massive responses. Always enforce a server-side maximum.

**Letting Jackson auto-serialize the entity graph.** Persistence structure is not a hypermedia contract. Use DTOs, assemblers, and `HalModelBuilder` to control what is embedded.

**Limiting serialization without limiting queries.** The response may be short while the service still loads the entire graph. Design fetch plans around the data actually needed.

**Failing to check for cycles.** Depth limits guarantee termination, yet the graph can repeat the same resource multiple times. Consider per-branch or global visited ID sets.

**Self link not reflecting the depth parameter.** If depth changes the representation and is controlled via a query parameter, the self link should preserve the effective value so clients can reload the same representation.

## 11. Design Principles

- Define clearly whether the root is depth 0 or 1 and document the convention in the contract.
- Set a server-side maximum limit; allow client selection within permitted bounds only when needed.
- Call `embed(...)` only while depth budget remains.
- When stopping embedding, continue exposing links to related resources.
- Use DTOs or HAL representations instead of letting persistence entities dictate structure.
- Track visited IDs if the graph has cycles or shared resources across branches.
- Limit item counts and paginate collections independently of depth limits.
- Test both the final embedded layer and the fallback links.

## Summary

Depth limiting helps Spring HATEOAS produce HAL responses structured just right for client needs. `HalModelBuilder` lets you explicitly embed both plain data objects and nested HAL representations; assemblers can use a depth counter to stop embedding while keeping links to the next resources. Combine layer limits with element count limits, cycle handling, DTOs, and proper fetch plans, and test the HAL JSON to protect the API contract.

## References

- [Spring HATEOAS Reference – Building HAL representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [HalModelBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html)
