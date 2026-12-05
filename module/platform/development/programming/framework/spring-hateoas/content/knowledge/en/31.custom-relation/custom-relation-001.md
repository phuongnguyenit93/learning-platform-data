# When Custom Relations Are Needed

In a hypermedia-driven REST API, each link needs a relation (`rel`) so the client understands the meaning of the resource or capability that the link represents. IANA has registered many standard relations such as `self`, `collection`, `item`, `next`, `prev`, `related`, and `edit`. When a standard relation expresses the semantics accurately, use it. When the API has a domain-specific relationship or action that the registry does not adequately describe, a custom relation can be defined.

Custom relations help clients recognize a capability by its business meaning, such as approving an order, requesting a refund, registering for participation, or downloading a report. In a public contract, an extension relation should be identified by an absolute URI according to Web Linking rules. With HAL, a CURIE can shorten a relation URI into a readable name such as `ex:approve`. Spring HATEOAS supports representing relations via `LinkRelation` and configuring CURIEs for HAL.

## Relations Describe the Meaning of a Link

A link consists of a target URI and a relation. The URI answers where the client can navigate or send a request; the relation answers what that link means in the context of the current representation.

Example:

```json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "curies": [
      {
        "name": "ex",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "collection": {
      "href": "https://shop.example/api/orders"
    },
    "ex:approve": {
      "href": "https://shop.example/api/orders/o-42/approval"
    }
  }
}
```

Clients can understand `self` and `collection` using standard semantics. The relation `ex:approve` is an API-defined extension relation: it indicates that the link leads to the order approval capability. The client does not need to know which controller builds the route, nor does it need to manually append `/approval` to the order URI.

A relation is not a Java method name, endpoint name, or HTTP method. `approve` expresses the action's semantics; the target URI and affordances describe how to perform that action. An operation may use `POST`, `PATCH`, or another mechanism while keeping the relation's meaning intact if the contract does not change.

## When to Use Standard IANA Relations?

Before creating a custom relation, look for a standard relation with matching semantics in the IANA Link Relation Type Registry. Use a standard relation when:

- The link's meaning matches a registered definition.
- Clients need to understand a common concept that does not depend on a specific domain.
- The relation describes general navigation or relationships such as self, collection, item, next, prev, alternate, describedby, or related.

For example, if an order links to the collection containing orders, use `collection`; if a collection links to a member, use `item`. Do not create `ordersCollection` just to rename the `collection` relation.

Spring HATEOAS provides `IanaLinkRelations` to use standard relations as constants:

```java
import org.springframework.hateoas.IanaLinkRelations;

IanaLinkRelations.SELF;
IanaLinkRelations.COLLECTION;
IanaLinkRelations.ITEM;
IanaLinkRelations.NEXT;
IanaLinkRelations.PREV;
IanaLinkRelations.RELATED;
```

Specific constant names depend on the Spring HATEOAS version. Use the constants available in your project's version rather than creating a custom relation that duplicates the meaning of a standard relation.

## When Are Custom Relations Needed?

Custom relations are appropriate when an API needs to publish domain semantics or a capability that standard relations do not adequately express. Examples:

| Need | Possible Relation to Define | Why a Custom Relation Is Needed |
| --- | --- | --- |
| Approve an order | `.../rels/approve` | `approve` is a specific business action, not merely a link to a related resource. |
| Request a refund | `.../rels/refund` | Distinguishes a refund request from a link to an invoice or transaction. |
| Register for an event | `.../rels/register` | Clients need to identify the registration capability with domain semantics. |
| Download a reconciliation report | `.../rels/reconciliation-report` | The link represents a specialized type of report. |
| Submit an order into the packing workflow | `.../rels/submit-for-fulfillment` | The action has a distinct meaning in the fulfillment process. |

Use a custom relation when clients actually need to distinguish that capability to decide their behavior. If the relation name only reflects how the code is organized, or if no client needs to understand separate semantics, a custom relation can add unnecessary complexity to the contract.

A good custom relation has stable semantics, is documented, and does not depend on the current route. For example, `approve` can still point to `/api/orders/{id}/approval`, `/workflow/approvals/{id}`, or another service after backend changes. Clients still look up the approval relation by the same identifier.

## Extension Relations Under RFC 8288

RFC 8288, *Web Linking*, distinguishes registered relation types from extension relation types. Registered relations use tokens in the registry; extension relation types are represented by absolute URIs. Therefore, for a public API, do not just pick an arbitrary token like `approve` and expect every client to treat it as a standard relation.

Example relation URIs:

```text
https://api.example.com/rels/approve
https://api.example.com/rels/refund
https://api.example.com/rels/reconciliation-report
```

A relation URI is a semantic identifier, not necessarily the endpoint URI that executes the action. It should be stable and can point to documentation explaining the relation, including:

- Meaning and usage context.
- Resource types on which the relation typically appears.
- Conditions under which the link is published.
- HTTP method, request representation, and response behavior if the relation represents an action.
- Authorization rules and possible business errors.
- Compatibility rules and semantic changes.

Clients do not need to dereference the relation URI on every request in order to use the link. Clients can recognize known URIs and rely on pre-integrated documentation. Having the relation URI resolve to documentation helps developers and tools discover semantics when needed.

Do not embed route versions in the relation URI if the semantics do not change. For example, `/api/v2/orders/42/approval` may be the new target, while the relation `https://api.example.com/rels/approve` remains unchanged. If the action's meaning changes incompatibly, define a new relation or version the documentation/contract according to a clear policy.

## Distinguishing Custom Relations from Embedded Resource Relations

Spring HATEOAS has several similarly named concepts that solve different problems:

| Component | Role | Example |
| --- | --- | --- |
| `LinkRelation` | Represents the relation of a link in `_links`. | `https://api.example.com/rels/approve` |
| `IanaLinkRelations` | Constants for standard IANA relations. | `self`, `collection`, `next` |
| `@Relation` | Sets the item relation and collection relation names when serializing resources/collections, commonly used for `_embedded`. | `order` and `orders` |
| `LinkRelationProvider` | Determines the item/collection relation names for a resource type. | Looks up relations for `OrderResource.class`. |
| `CurieProvider` | Shortens relation URIs into CURIEs when serializing HAL. | URI `.../rels/approve` into `ex:approve`. |

`@Relation(itemRelation = "order", collectionRelation = "orders")` does not register a custom link relation `approve`. `LinkRelationProvider` also does not replace `CurieProvider`: the first determines relation names for item/collection models; the second supports namespaces and compact relation URIs in HAL.

## Using LinkRelation in Spring HATEOAS

`LinkRelation` represents a relation as a typed object instead of passing raw strings everywhere. For an extension relation, create the relation from an absolute URI:

```java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    public static final LinkRelation APPROVE = LinkRelation.of(
            "https://api.example.com/rels/approve");

    public static final LinkRelation REFUND = LinkRelation.of(
            "https://api.example.com/rels/refund");

    private ApiRelations() {
    }
}
```

An assembler can attach that relation to a link built from a controller mapping:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
class OrderAssembler {

    EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(order.getId(), order.getStatus().name());

        EntityModel<OrderDto> model = EntityModel.of(dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel());

        if (order.canBeApproved()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .approve(order.getId(), null))
                    .withRel(ApiRelations.APPROVE));
        }

        return model;
    }
}
```

`withRel(ApiRelations.APPROVE)` attaches the extension relation to the link. During serialization, the HAL converter writes the relation into `_links`; if a corresponding CURIE provider is configured, the relation URI can be shortened. `methodOn(...)` describes the mapping for building the URI; it does not invoke the approve endpoint.

The `canBeApproved()` condition is only a domain example. In a real application, whether a capability is published may depend on order status, user roles, policies, or loaded data. Even when a link does not appear, the endpoint must still check permissions and state when receiving a request.

## Using CURIEs to Shorten Custom Relations in HAL

HAL allows publishing a CURIE (Compact URI) to shorten extension relation URIs. For example, the full relation URI:

```text
https://api.example.com/rels/approve
```

can be represented in `_links` as `ex:approve` if the response declares the `ex` CURIE:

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
      "href": "https://shop.example/api/orders/o-42"
    },
    "ex:approve": {
      "href": "https://shop.example/api/orders/o-42/approval"
    }
  }
}
```

The CURIE `ex` is a prefix defined in the response. Clients can expand `ex:approve` using the template to obtain the full relation URI. A CURIE only shortens the relation name; it does not change the target `href` of the link.

In Spring HATEOAS, you can configure a `CurieProvider` so the HAL serializer generates CURIEs:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "ex",
                UriTemplate.of("https://api.example.com/rels/{rel}"));
    }
}
```

With this configuration, custom relations whose URIs match the template can be serialized as CURIEs. Verify the output of the Spring HATEOAS version in use, especially when the application has multiple namespaces or custom HAL configurations. Choose a short, stable prefix that does not collide with other prefixes in the same representation.

Do not use a CURIE to hide a relation that lacks clear semantics. The prefix is only a compact presentation format; the full identifier and documentation of the relation still need to be stable.

## Custom Relations for Actions and Affordances

A relation indicates which capability a link represents. Affordances add metadata about the operation the client can execute, such as HTTP method, input type, and templates. The two mechanisms complement each other.

For example, the `approve` link can have an affordance attached that describes the request body:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Affordances;
import org.springframework.hateoas.Link;

Link approveLink = linkTo(methodOn(OrderController.class)
        .approve(order.getId(), null))
        .withRel(ApiRelations.APPROVE);

Link linkWithAffordance = Affordances.of(approveLink)
        .afford(afford(methodOn(OrderController.class)
                .approve(order.getId(), null))
                .withInput(ApprovalRequest.class))
        .toLink();
```

This pattern illustrates attaching an affordance to a link with a custom relation. The controller needs a corresponding `approve(...)` method; `ApprovalRequest` is an input DTO defined by the application. When serialized with a format supporting affordances such as HAL-FORMS, clients can receive operation metadata. When serialized only as HAL JSON, the link relation still communicates navigation/action semantics, though it does not describe the entire form input on its own.

If an operation requires a specific template name, specify the template name in the affordance according to the HAL-FORMS contract. The template name and the link relation are two separate identifiers: the relation answers what the link means; the template name helps the client select a request template in `_templates`.

## A Custom Relation Is Not a Complete Endpoint Contract

Simply publishing `ex:approve` is not enough for clients to know every detail of sending a request if the response does not include corresponding affordances or documentation. The relation should help the client recognize the action; the target URI tells it where to send the request; affordances or documentation describe the method, content type, and input.

| Component | Question Answered |
| --- | --- |
| Relation URI | What does this link mean? |
| `href` | Where does the client access the target? |
| HTTP method | Which HTTP operation does the client use? |
| Request media type | In what format is the body sent? |
| Input schema/affordance | Which fields does the client need to send? |
| Authorization and validation | Will the server accept the request in the current state? |

Do not infer the HTTP method solely from the relation name. For example, `approve` does not implicitly mean `POST`; the API must advertise the method via affordances/HAL-FORMS or contract documentation. Likewise, the presence of a link does not guarantee that the request will succeed, because state and permissions can change after the representation is generated.

## Managing Custom Relations as a Public Contract

Once clients use a relation, its name and semantics become part of the contract. Manage relations like API identifiers:

- Use a URI namespace controlled by the organization, not personal domains or environment-specific hosts.
- Keep relation URIs stable across changes to routes, controllers, services, and databases.
- Maintain a documentation page for each relation URI; describe its semantics and appearance conditions.
- Do not reuse a relation URI for an action with a different meaning.
- Only create a new relation when the new semantics are genuinely different; do not create arbitrary aliases for the same action.
- Have a compatibility policy when retiring old relations; consider a transition period if clients already depend on them.
- Use CURIEs consistently to avoid multiple spellings for the same relation URI.

For example, if an approval workflow is split into two distinct stages, do not silently change the meaning of `.../rels/approve` from "final approval" to "submit approval request." You can define a separate relation `.../rels/request-approval` so clients can distinguish the two capabilities.

## When Not to Create Custom Relations

Avoid custom relations in the following cases:

- IANA already has an appropriate relation with the same semantics.
- The name merely repeats the URL structure, such as `orderDetail` for an order's self link.
- The name only reflects the HTTP method, such as `postOrder` or `deleteItem`.
- The name is tied to internal classes, tables, or services, such as `orderJpaEntity`.
- The relation has no clear definition or no client needs to distinguish it.
- A standard relation already describes the relationship accurately, but the development team wants a custom name by preference.

If you only need to distinguish embedded items and collections, use `@Relation`/`LinkRelationProvider` for that purpose. If you need to describe a domain navigation link, use `LinkRelation` and a relation URI. If you need to describe form/action inputs, add affordances and HAL-FORMS. Choosing the right mechanism keeps the contract understandable and avoids mixing semantic layers.

## Testing Custom Relations

Tests should verify that the relation is serialized properly, CURIEs expand to the right URI, and the link appears only when the action is available. Example with MockMvc:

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
class CustomRelationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesApproveRelationForApprovableOrder() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.curies[0].name").value("ex"))
                .andExpect(jsonPath("$._links['ex:approve'].href").exists());
    }

    @Test
    void omitsApproveRelationWhenOrderCannotBeApproved() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-43")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links['ex:approve']").doesNotExist());
    }
}
```

Fixtures should have `o-42` in an approvable state and `o-43` in a non-approvable state. The test above assumes the HAL CURIE `ex` is configured. If the serializer preserves the full relation URI instead of a CURIE, check the key corresponding to the actual configuration.

Additional tests to consider:

- The relation URI expands to the expected published namespace.
- `href` leads to an accessible endpoint and the endpoint returns the expected representation.
- Affordances/templates have methods and inputs matching the action.
- Unauthorized users do not receive sensitive links; the endpoint still rejects unauthorized requests.
- The relation stays unchanged when routes change.
- No two different relation URIs are unintentionally used for the same semantics.

## Common Mistakes

| Issue | Consequence | How to Handle |
| --- | --- | --- |
| Using arbitrary tokens for public extension relations | Clients lack a global identifier and semantics easily collide. | Use an absolute relation URI per RFC 8288. |
| Creating custom relations that duplicate IANA meanings | Clients must handle multiple names for the same concept. | Check the registry first and use standard relations when appropriate. |
| Using an endpoint URI as the relation | The relation changes with routes or environments. | Use a dedicated namespace URI for semantics; `href` is the endpoint. |
| Confusing `@Relation` with custom link relations | `_embedded` names are used in place of relations in `_links`. | Use `LinkRelation` for links; `@Relation` for item/collection representations. |
| Assuming CURIEs create new semantics | A prefix only shortens the URI and does not define behavior. | Maintain a stable relation URI and root documentation. |
| Assuming a link means the request is permitted | Clients may attempt operations after state has changed. | Endpoints must always check authorization and business state. |
| Naming a relation without describing inputs | Clients do not know how to submit the action. | Add affordances/HAL-FORMS or API documentation. |

## Design Principles

- Prefer IANA relations if the semantics already fit.
- Create custom relations only when the API has domain-specific meanings or capabilities that clients need to recognize.
- Use stable absolute URIs as extension relations according to RFC 8288.
- Keep relations independent of routes, HTTP methods, and internal class names.
- Use `LinkRelation.of(...)` and `withRel(...)` to attach relations in Spring HATEOAS.
- Use CURIE/`CurieProvider` to shorten relation URIs when serializing HAL.
- Distinguish custom link relations from `@Relation`, `LinkRelationProvider`, and template names.
- Add affordances/HAL-FORMS when clients need to know the method and inputs.
- Document semantics, appearance conditions, permissions, and evolution policies.
- Test relations, `href` values, CURIEs, and endpoint behavior.

Custom relations are necessary when an API needs to expose a domain-specific concept or action that standard relations do not accurately express. By identifying them with stable URIs, using `LinkRelation` to attach them to links, and using CURIEs for concise presentation in HAL, Spring HATEOAS enables clients to discover capabilities by business semantics without depending on paths or internal implementation structures.
