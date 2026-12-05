# Designing Stable Relationships

In a REST API using Spring HATEOAS, relationships between resources are exposed via links and relations. An order can link to its customer, line items, invoice, and shipment. Clients inspect the relation to understand a link's meaning, then use `href` to access the related resource. When relations have stable names and semantics, the server can change database schemas or endpoint organization while clients continue navigating under the same contract.

Designing stable relationships starts from the public resource perspective. JPA relationships like `@ManyToOne`, `@OneToMany`, or foreign key names only describe storage and domain models. They do not dictate which relations the API should expose. The API must choose names based on business semantics, determine cardinality, define behavior when a relationship is absent, and build links to the right resources.

## Relationships in the Domain vs. Relationships in Hypermedia

Suppose an order has a customer, many line items, and optionally an invoice. At the domain layer, these relationships may be modeled as object references or foreign keys. At the API layer, they are exposed as links with relations:

```mermaid
flowchart TD
    O[Order] -->|customer| C[Customer]
    O -->|items| I[Order items collection]
    O -.->|invoice, if issued| V[Invoice]
    O -->|self| O
```

| Business relationship | Common cardinality | Suggested API relation |
| --- | --- | --- |
| An order belongs to a customer | Many orders to one customer | `customer` |
| An order has many line items | One to many | `items` |
| An order has an invoice once issued | Zero or one | `invoice` |
| A product appears in many orders | Many to many | `product` from item; `orders` from product if use case needs it |

API relations express the semantics clients need to understand, not necessarily Java property names. If an entity has a `buyerAccount` field, the API can still expose the `customer` relation if that is the stable contract term. Conversely, never automatically turn a field named `customerEntity` into a relation just because it exists in code.

A relation also does not mean an embedded resource. A link in `_links.customer` gives clients the URI to reach the customer. If the response also needs the customer's name, the application can add a summary in `_embedded.customer`. Deciding whether to embed or only provide a link is a payload decision; the meaning of the `customer` relation must remain consistent in both cases.

## Principles for Keeping Relations Stable

A good relation has clear semantics, is implementation-independent, and is used consistently:

- **Business-oriented:** use `customer`, `items`, `invoice` instead of table names or foreign key names.
- **Stable across refactoring:** renaming `BuyerEntity` to `Account` does not silently change the public `customer` relation.
- **Consistent:** the same relation always leads to the same kind of resource or capability.
- **Accurate cardinality:** single-item relations and collection relations must have clear semantics.
- **No semantic overloading:** do not repurpose `customer` to point to a billing account merely because two concepts were merged in the database.
- **Evolvable:** add a new relation when introducing a new concept; never silently alter the meaning of a relation that existing clients rely on.

Relation names should be treated as part of the API contract. Renaming a relation can prevent clients from finding the link even though the target URI still works. Therefore, treat relation changes as carefully as JSON field renames or media type changes.

## Choosing Standard vs. Extension Relations

Spring HATEOAS uses `LinkRelation` to represent a `Link`'s relation. Common relations are registered with IANA, such as `self`, `next`, `prev`, `collection`, and `item`. When semantics match, using standard relations lets clients understand links without API-specific documentation.

For domain-specific relationships like `customer`, `invoice`, or `items`, the API can expose extension relations. In contracts needing global identifiers, extension relations should be URIs; HAL CURIEs let you represent URI relations as short namespaced tokens. A short token like `customer` is also commonly used by internal API conventions, though clients only understand it when the contract defines its meaning.

| Relation type | Example | When to use |
| --- | --- | --- |
| IANA standard relation | `self`, `next`, `prev` | When the meaning strictly matches the standard definition. |
| API-convention extension relation | `customer`, `items`, `invoice` | When the domain has stable, documented terminology. |
| URI relation | `https://api.example.com/rels/customer` | When globally namespaced extension identifiers are required. |
| CURIE | `ex:customer` | When HAL needs concise shorthand for namespaced extension relations. |

Do not use standard relations merely because the name sounds close. For instance, `item` and `collection` have specific standard definitions; do not assign them to arbitrary links just because the target happens to be an item or collection. Choose relations by their defined semantics.

Example HAL declaring a `ex` CURIE to shorten relation URIs:

```json
{
  "_links": {
    "curies": [
      {
        "name": "ex",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "https://api.example.com/orders/o-42"
    },
    "ex:customer": {
      "href": "https://api.example.com/customers/c-17"
    }
  }
}
```

Clients can expand `ex:customer` via the CURIE to discover the full relation URI. CURIEs keep relation names compact in HAL; they do not alter the target resource's `href`.

## Link Relations and Embedded Relations Are Separate Concerns

`withRel("customer")` sets the relation for a link in `_links`. `@Relation(itemRelation = ..., collectionRelation = ...)` and `LinkRelationProvider` determine a resource's key when embedded inside `_embedded` or when naming a collection. The annotation does not create association links on its own.

Example resource type declaring relations for embedding:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;

    public OrderModel(UUID id) {
        this.id = id;
    }

    public UUID getId() {
        return id;
    }
}
```

Meanwhile, links to an order or customer are still built explicitly in the assembler using `withSelfRel()` or `withRel("customer")`. Keeping these two mechanisms separate prevents confusing `_embedded` keys with navigation relations in `_links`.

## Building Association Links in Assemblers

Spring HATEOAS builds links from controller mappings using `linkTo(...)` and `methodOn(...)`. An assembler converts a domain object into a representation and attaches relationship links.

Order DTO containing only public data:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummary(
        UUID id,
        String status,
        BigDecimal totalAmount
) {
}
```

Assembler exposing relationships to the customer and line-item collection:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderSummary>> {

    @Override
    public EntityModel<OrderSummary> toModel(Order order) {
        OrderSummary summary = new OrderSummary(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());

        EntityModel<OrderSummary> model = EntityModel.of(summary,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.getCustomer().getId())).withRel("customer"),
                linkTo(methodOn(OrderItemController.class)
                        .allForOrder(order.getId())).withRel("items"));

        if (order.getInvoiceId() != null) {
            model.add(linkTo(methodOn(InvoiceController.class)
                    .one(order.getInvoiceId())).withRel("invoice"));
        }

        return model;
    }
}
```

The `one(...)` and `allForOrder(...)` methods represent application endpoints. The assembler does not concatenate URL strings; it references controller methods so Spring HATEOAS generates URIs from active mappings.

In this example, `customer` is a singular relationship, `items` is a collection, and `invoice` is an optional relationship. Before an invoice is issued, the `invoice` link does not appear. When the contract allows, clients understand that the invoice relationship is not yet available. If you need to distinguish "no invoice yet" from "not permitted to view invoice", model state explicitly in the payload or via dedicated relations/actions; do not force clients to infer permissions solely from a missing link.

The assembler should receive domain objects already loaded with required data by the service. Calling separate repositories per association inside `toModel` can trigger N+1 queries when mapping collections. Use projections, fetch plans, or batch loading appropriately.

## Cardinality and How Relationships Are Exposed

Domain association cardinality influences API shape, yet does not force the API to mirror storage structures.

| Cardinality | Common exposure pattern | Behavior when data is absent |
| --- | --- | --- |
| One to one | Single link such as `customer` or `invoice`. | Omit link if association is genuinely optional and currently has no target. |
| One to many | Collection link such as `items`. | Can retain collection link even when empty; endpoint returns empty collection. |
| Many to one | Each child resource has a single link such as `order` or `customer`. | Follow business rules and access permissions. |
| Many to many | Link to related collection; may have dedicated association resources. | Collection may be empty or show only items the user is authorized to access. |

For collections, having zero elements usually does not mean the relationship is absent. For instance, an order still has an `items` collection even before line items are added; clients can follow the `items` link and receive an empty collection. For an optional singular association such as `invoice`, if no invoice exists yet, there is typically no target URI to expose.

Distinguish three states clearly:

1. The relationship exists and the resource is accessible.
2. The relationship exists yet currently has no items, such as an empty collection.
3. The relationship does not exist, is unavailable, or the current user is not authorized to access it.

Do not use the same representation for all states if clients need to tell them apart. For optional singular relationships, you can add a status field such as `invoiceStatus`; for collections, expose the link to the collection and let the endpoint return an empty list.

## Association Links in HAL

When serialized as HAL, relations become property names inside `_links`:

```json
{
  "id": "o-42",
  "status": "PAID",
  "totalAmount": 125000,
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "customer": {
      "href": "https://shop.example/api/customers/c-17"
    },
    "items": {
      "href": "https://shop.example/api/orders/o-42/items"
    },
    "invoice": {
      "href": "https://shop.example/api/invoices/v-9"
    }
  }
}
```

Clients look up the `customer` relation instead of assuming customer URLs always look like `/api/customers/{id}`. The server can move the endpoint to `/api/accounts/{id}` or to a different service while clients continue locating the link via the `customer` relation.

If the API also embeds a customer summary, the response can contain `_embedded.customer` alongside `_links.customer`. Matching relation names tell clients both refer to the same association: embedded content is the summary, while the link points to the full resource.

## Keeping Relations Independent of Database Schemas

Suppose the database initially stores `order.customer_id`. Later the system evolves so customers are managed by an Account service, and orders store `account_reference`. Because the API exposed the `customer` relation, clients can still follow that relation after the backend changes its storage.

Useful rules:

- Do not derive relations directly from foreign key names such as `customerId` or `accountRef`.
- Do not expose table names like `order_customer` or `invoice_record`.
- Do not let persistence class names such as `CustomerJpaEntity` become relation names.
- Use mappers/assemblers to translate domain associations into resource relations.
- Keep target URIs server-generated and have clients follow `href` instead of constructing URIs from IDs.

IDs can appear in payloads for display or reference, yet clients should not need IDs to reconstruct URIs. Even if internal identifiers change, self links and association links remain the authoritative navigation mechanism.

## Nested URIs vs. Canonical URIs for Associations

An association collection can be accessed through a URI nested under the parent resource, such as `/api/orders/{orderId}/items`. Individual item resources can have a nested self link `/api/orders/{orderId}/items/{itemId}` or a canonical URI `/api/order-items/{itemId}`.

Choose nested URIs when items only make sense within the parent's scope or their identity depends on the parent. Choose canonical URIs when items have an independent lifecycle and are referenced from multiple contexts. Either way, the `items` relation from an order still means that order's collection of line items.

Changing a route does not require changing a relation. If the items collection moves from `/api/orders/{id}/items` to `/api/order-items?orderId={id}`, the assembler simply generates the new `href` while keeping the `items` relation. Clients keep following the relation without needing to know the route changed.

## When an Association Itself Is a Resource

For simple many-to-many relationships, a link to the related collection may be enough. However, when the relationship itself has attributes or its own lifecycle, consider modeling it as a resource.

For example, membership between a project and a user can carry role, join date, invitation status, and granter. Instead of only linking `project` to `users`, the API can expose a `memberships` collection:

```json
{
  "id": "project-7",
  "_links": {
    "self": {
      "href": "https://work.example/api/projects/project-7"
    },
    "memberships": {
      "href": "https://work.example/api/projects/project-7/memberships"
    }
  }
}
```

A membership has its own self link and links to both ends of the relationship:

```json
{
  "id": "membership-31",
  "role": "EDITOR",
  "status": "ACTIVE",
  "_links": {
    "self": {
      "href": "https://work.example/api/memberships/membership-31"
    },
    "project": {
      "href": "https://work.example/api/projects/project-7"
    },
    "member": {
      "href": "https://work.example/api/users/user-12"
    }
  }
}
```

An association resource lets clients read or update properties of the relationship itself without knowing about join tables in the database. This is a clean fit for memberships, subscriptions, assignments, enrollments, or any relationship with its own state and behavior.

## Relations Are Not an Authorization Mechanism

Assemblers may expose action links only when operations match resource state and user permissions. For example, a `cancel` link appears only while the order is pending and the user is permitted to cancel. However, hiding a link does not replace security checks at the endpoint.

The server must authenticate, authorize, and re-check state whenever a client follows a link. Permissions can change between representation generation and request execution. Do not expose association links to sensitive data merely because a relationship exists in the database; only expose resources the current user is permitted to discover.

## Testing Association Contracts

HAL response tests should assert that relations appear when expected, point to the right resource types, and preserve their semantics across implementation changes. Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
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
class OrderAssociationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderPublishesStableAssociationRelations() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.customer.href").exists())
                .andExpect(jsonPath("$._links.items.href").exists());
    }

    @Test
    void invoiceRelationIsAbsentWhenInvoiceDoesNotExist() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-43")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.invoice").doesNotExist());
    }
}
```

Test fixtures need order `o-42` with a customer and items collection, plus order `o-43` without an invoice. These tests verify relations without locking the contract to a specific hostname. You can add a step that extracts `href` from the response and requests that URI to confirm the link leads to the right resource type. That verifies both the relation and actual navigation.

Additional tests to include:

- An empty `items` collection still has a link if the collection endpoint always exists.
- The `invoice` relation appears once an invoice is issued and disappears when the association is unavailable.
- Unauthorized users do not receive links to sensitive associations.
- Changing routes does not change public relations.
- Extension relations or CURIEs serialize according to the published HAL configuration.
- Clients can follow association links without building URIs from IDs.

## Common Pitfalls

| Issue | Consequence | Fix |
| --- | --- | --- |
| Using field names or foreign keys as relations | Clients depend on the persistence model. | Choose relations based on business terminology. |
| Changing relations when refactoring classes | Existing clients cannot find links. | Lock relations with contracts and tests. |
| Reusing one relation for two meanings | Clients cannot distinguish target resources. | Pick distinct relations; never overload semantics. |
| Confusing link relations with `@Relation` on embedded models | Expecting `@Relation` to emit links in `_links`. | Use `withRel` for links; `@Relation` names embedded resources. |
| Omitting collection links when collections are empty | Clients cannot discover the collection endpoint. | Keep collection links if the endpoint still exists and is accessible. |
| Embedding associations instead of exposing links everywhere | Large responses and easily stale data. | Embed based on need; always consider links to full resources. |
| Treating links as access permissions | Endpoints can be called directly without authorization. | Enforce permissions on the server for every request. |

## Design Guidelines

- Name relations by business meaning, independent of entities, tables, and foreign keys.
- Keep relations stable when routes or persistence structures change.
- Use standard IANA relations when semantics match; use documented extension relations or namespaced URIs when needed.
- Distinguish link relations in `_links` from item/collection relations in `_embedded`.
- Express cardinality and optional states consistently.
- Model associations as standalone resources when the relationship has its own attributes or lifecycle.
- Generate links with Spring HATEOAS and test both relations and link traversal.
- Expose only relationships allowed by current permissions; endpoints must always re-check authorization.

Designing stable relationships helps clients understand the resource graph through business semantics rather than implementation details. When relations preserve their meaning and the server publishes URIs via links, the backend can change schemas, classes, or routes while clients continue discovering related resources under the same hypermedia contract.
