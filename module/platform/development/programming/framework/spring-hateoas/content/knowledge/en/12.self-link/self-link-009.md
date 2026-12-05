# Duplicate Self Links in Spring HATEOAS

A resource representation typically needs only one `self` link pointing to the official URI of that resource itself. However, when multiple layers in an application participate in building a representation, the same item can receive a self link more than once. For example, an assembler adds `self`, and then a controller or helper adds another `self` link. As a result, the response can contain multiple links with the same relation, making it unclear to clients which URI is the primary address.

This lesson explains how duplicate self links arise, why they differ from having self links at the collection level, how to organize link-creation responsibilities, and how to detect duplicates via tests. The goal is for each item to publish one consistent self link pointing to the right resource-reading endpoint.

## 1. What is a duplicate self link?

A duplicate self link occurs when a single representation contains two or more links sharing the `self` relation. The links may share the same `href` or carry different URIs.

Example of two links pointing to the same URI:

```json
{
  "_links": {
    "self": [
      { "href": "/orders/42" },
      { "href": "/orders/42" }
    ]
  }
}
```

Or two links sharing the relation while pointing to two different URIs:

```json
{
  "_links": {
    "self": [
      { "href": "/orders/42" },
      { "href": "/api/orders/42" }
    ]
  }
}
```

HAL permits multiple links under one relation and serializes them as an array. Thus, having multiple links for a relation is not always wrong. For instance, multiple `alternate` links might point to different language editions. Yet for a representation's self link, multiple primary URIs usually signal unclear design: clients do not know which URI is the canonical one for reading the resource itself.

## 2. Distinguishing duplicate self links from two-level self links

A collection response can have one self link at the collection level and an individual self link on each item. Because those links belong to different representations, that is not a duplicate.

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "_links": {
          "self": { "href": "/orders/42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
```

In this example, the outer self link identifies the `/orders` collection; the inner self link identifies item `/orders/42`. Each representation has exactly one self link of its own. The problem occurs only when the `self` relation is added multiple times to the same item model.

## 3. Common cause: both assembler and controller add self

A frequent cause is that the assembler already builds the self link for each item, yet the controller loops over the items after building the collection and adds links again.

Assembler already adding a self link:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel()
        );
    }
}
```

If the controller calls `toCollectionModel(...)` and then iterates over each item to add `self`, the same item receives two links with the same relation:

```java
CollectionModel<EntityModel<OrderView>> result =
        orderAssembler.toCollectionModel(orderService.findAll());

// Do not re-add self to each item if the assembler already owns this.
result.getContent().forEach(item ->
        item.add(linkTo(methodOn(OrderController.class)
                .one(item.getContent().id())).withSelfRel())
);
```

The controller only needs to add the collection's self link:

```java
CollectionModel<EntityModel<OrderView>> result =
        orderAssembler.toCollectionModel(orderService.findAll());

result.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
return result;
```

Here, the assembler owns item-level links; the controller owns collection-level links. This separation prevents two layers from modifying the same relation on the same model.

## 4. Other sources of duplicate self links

Besides the assembler-and-controller case, duplicate self links can stem from:

- **Base model and specialized model:** a parent class adds `self`, and then a subclass or specialized assembler adds it again.
- **Shared helper and assembler:** a helper automatically injects `self`, while the assembler also builds the link.
- **Decorators or response enrichers:** a post-processing step adds links to an already assembled model without checking existing relations.
- **Mapper and controller:** a mapper converts a DTO into a model with links, and the controller also builds links from the same mapping.
- **Combining multiple link sources:** a model receives links from a service and from another integration component, both using the `self` relation.
- **Building links against two URI aliases:** one layer uses a legacy path and another uses a new path, both assigning the `self` relation.

When tracking down the bug, trace the entire model-building pipeline: mapper, assembler, base class, controller, and any pre-serialization link-enrichment steps. Checking only the controller can miss where the first link was added.

## 5. Why you should not rely on add to deduplicate

`RepresentationModel.add(...)` appends links to a model. Treat it as an append operation, not a policy guaranteeing only one link per relation. If multiple layers call `add` with the `self` relation, the model can hold multiple links for that relation.

Methods like `hasLink("self")` or `getLink("self")` are useful for checking presence, yet they only verify that at least one link exists. They do not prove the model has exactly one self link. Consequently, a test checking only `hasLink("self")` can still pass even when the response contains a duplicated `self` array.

When a relation is allowed to carry multiple links, such as `alternate`, keeping multiple links is intentional. When `self` is designed to be the item's single primary URI, assert the link count and `href` value rather than merely checking whether the relation exists.

## 6. Design rule: a single owner for each item's self link

The durable fix is to pick a single component responsible for creating an item's self link. In applications using `RepresentationModelAssembler`, it is usually best for `toModel(...)` to build the self link. `toCollectionModel(...)` reuses `toModel(...)` for every element; the controller only adds collection-level links or other relations belonging to the collection itself.

Example separation of responsibilities:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(view,
                linkTo(methodOn(OrderController.class).one(order.getId()))
                        .withSelfRel());
    }
}
```

Controller:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    CollectionModel<EntityModel<OrderView>> model =
            orderAssembler.toCollectionModel(orderService.findAll());

    model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    return model;
}
```

Each item gets its self link from the assembler. The collection gets its own self link from the controller. No step repeats adding `self` to an item.

If a project designates the controller or a response enricher as the owner of self links, apply that rule consistently and remove the corresponding link creation from the assembler. What matters is that each item model has only one source of its self link.

## 7. When an existing self link must be replaced

Sometimes a model is created by a shared component with a default self link, while a specialized layer needs to replace it with the current API's canonical URI. In that scenario, adding a new link without handling the old one yields multiple `self` relations.

`RepresentationModel` provides a method to remove links by relation. If the current component is authorized to establish the canonical self link, it can remove the old relation and then add the new link:

```java
Link canonicalSelf = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();

model.removeLinks(IanaLinkRelations.SELF);
model.add(canonicalSelf);
```

This snippet ensures the model retains only the self link built by this component. Use this approach only when the handling layer truly owns establishing the official URI. Avoid stripping self links arbitrarily if the model might already carry a canonical URI provided by another trusted source.

A simple guard before adding is:

```java
if (!model.hasLink(IanaLinkRelations.SELF)) {
    model.add(canonicalSelf);
}
```

This condition prevents adding a link when `self` already exists, though it will not fix cases where the existing link has the wrong URI or multiple self links already exist. If you need to guarantee a canonical URI, inspect the current `href` and replace it per an explicit policy. Avoid calling parameterless `removeLinks()` when you only want to replace the self link, as that clears every relation on the model.

## 8. Self links with differing URIs: choosing the canonical URI

A trickier case is two `self` links with the same relation but different URIs. For instance, one link points to `/orders/42` while the other points to `/api/orders/42`. Both may be reachable due to an alias or legacy mapping, yet the client cannot tell which URI is the canonical identifier the API intends to maintain.

Define one canonical URI in the API contract. If the legacy endpoint must remain supported, publish it with a suitable relation such as `alternate` or maintain an HTTP redirect per your compatibility policy. Never attach both the old and new URIs under `self` if the API means to designate a single primary URI.

A self link must point to the representation of the resource itself. A link to an action endpoint such as `/orders/42/cancel` should not carry the `self` relation; use the domain relation `cancel`. Likewise, the collection link `/orders` is not the self link for item `/orders/42`.

## 9. Checking self link count in unit tests

Tests using only `hasLink("self")` cannot catch duplicates. Count the links with the `self` relation and assert there is exactly one:

```java
@Test
void itemHasExactlyOneSelfLink() {
    EntityModel<OrderView> model = orderAssembler.toModel(order);

    long selfCount = model.getLinks().stream()
            .filter(link -> link.getRel().equals(IanaLinkRelations.SELF))
            .count();

    assertThat(selfCount).isEqualTo(1);
    assertThat(model.getRequiredLink(IanaLinkRelations.SELF).getHref())
            .endsWith("/orders/" + order.getId());
}
```

If the assembler uses `WebMvcLinkBuilder`, tests need a suitable request context to build URIs. You can use web tests to verify the full `href` and unit tests to confirm the assembler does not emit multiple `self` relations.

When testing a collection, inspect each item individually:

```java
for (EntityModel<OrderView> item : collection.getContent()) {
    long selfCount = item.getLinks().stream()
            .filter(link -> link.getRel().equals(IanaLinkRelations.SELF))
            .count();

    assertThat(selfCount).isEqualTo(1);
}
```

Also verify the collection-level self link on the outer model. Do not sum all `self` links across the response into a single total, because the collection and each item are distinct representations and each representation has its own self link.

## 10. Inspecting HAL serialization to catch self arrays

When multiple links share a relation, HAL can serialize that relation as an array. Therefore, HTTP tests should assert that the item's `_links.self` is a single link object, not a multi-element array.

For example, with MockMvc, you can parse the response into a `JsonNode`:

```java
MvcResult result = mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

JsonNode root = objectMapper.readTree(result.getResponse().getContentAsString());
JsonNode self = root.path("_links").path("self");

assertThat(self.isObject()).isTrue();
assertThat(self.path("href").asText()).endsWith("/orders/" + orderId);
```

For items in a collection, retrieve each node under `_embedded.orders` and confirm `_links.self` is an object with the expected `href`. The `orders` relation name must match your application's `@Relation` or relation provider configuration.

Serialization testing catches an issue unit tests can overlook: the in-memory model holds links, yet when multiple links with the same relation are serialized, clients unexpectedly receive an array.

## 11. Principles for preventing duplicate self links

- **Assign a single owner:** pick the assembler, mapper, or controller as the sole creator of an item's self link.
- **Separate scopes:** the controller can build the collection's self link without re-adding `self` to individual items.
- **Avoid blind helpers:** any link-enrichment helper must know whether the model already has `self` and who owns the canonical URI.
- **Do not treat `hasLink` as sole proof:** assert both the link count and `href`.
- **Do not mix canonical URIs with aliases:** pick one primary self link; use another relation or a redirect for alternative URIs when appropriate.
- **Test both the model and HAL output:** verify the in-memory count and the serialized structure.
- **Keep action relations separate:** `cancel`, `approve`, or `pay` must never replace `self`.

## 12. Hands-on exercise and completion criteria

Create an order collection and intentionally reproduce the duplicate self link bug:

1. Write `OrderModelAssembler` to add a self link to each `EntityModel<OrderView>`.
2. In the controller, add the collection-level self link.
3. Create a buggy test version by re-adding a self link to each item.
4. Confirm that `hasLink("self")` still returns true even when an item has multiple links with that relation.
5. Count the `self` links and confirm the test catches cases with more than one link.
6. Remove the redundant self-link addition from the controller or helper.
7. If you need to override the canonical URI, use a policy that removes the old relation before adding the canonical link at the designated owner.
8. Verify in HAL JSON that each item has a single `_links.self` object with the right `href`.
9. Verify that the collection's self link still points to the list and is not stripped when replacing an item's self link.

You have handled duplicate self links well when you can pinpoint where links are created first, separate item self links from collection self links, maintain one canonical URI per item, assert relation counts, and verify that HAL responses do not emit unexpected `self` arrays. This guarantees clients can always locate a resource's primary address consistently.
