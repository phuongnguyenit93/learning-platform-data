# Link Relation Documentation

A hypermedia API does not only need to return URIs for clients to call next. Clients also need to understand what relationship that link expresses with the current resource. Relations such as `self`, `next`, `collection`, or `help` carry navigational meaning; if an API defines custom relations such as `approval` or `shipment-events`, their meaning must be documented stably so clients can integrate without guessing from path names.

Spring HATEOAS provides `LinkRelation`, standard IANA relations via `IanaLinkRelations`, and mechanisms to configure relations for domain types using `@Relation` and `LinkRelationProvider`. With HAL, `CurieProvider` lets extension relation URIs be represented as compact CURIEs. These components help keep relation names consistent in representations; public documentation must clearly describe the relationship between the source resource and target resource, appearance conditions, semantics, and how clients use them.

This lesson focuses on how to document standard and extension relations, choose the right relation, define stable relation URIs, and configure Spring HATEOAS to advertise those relations in HAL.

## Objectives

After this lesson, you will be able to:

- Explain how a relation describes the relationship between a link context and a link target.
- Distinguish a relation type from a target URI, media type, and HTTP method.
- Look up and use standard relations from IANA.
- Define extension relations using application-controlled URIs.
- Write relation semantics documentation so clients can integrate reliably.
- Use `LinkRelation` and `IanaLinkRelations` in Spring HATEOAS.
- Configure item and collection relation names using `@Relation`.
- Use `LinkRelationProvider` to obtain relations by domain type.
- Use CURIEs in HAL to shorten extension relation URIs.
- Test that relations are serialized properly in representations.

## What is a link relation?

A link is a typed connection between two resources. It has:

- **Link context:** the resource described by the current representation.
- **Link relation type:** the meaning of the relationship from context to target.
- **Link target:** the URI or URI template of the linked resource.
- **Target attributes:** optional metadata such as media type, title, or template indicator.

For example, an order representation has links:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    },
    "next": {
      "href": "/orders?page=1"
    }
  }
}
```

Here, the context is the order representation. The `self` relation points to that same resource; the `customer` relation points to the customer resource associated with the order; the `next` relation points to the next page in a navigation flow.

A relation answers the question: *how does the target resource relate to the source resource?* A target URI answers the question: *where does the client go?*

### A relation is not a URI, media type, or HTTP method

| Component | Meaning | Example |
|---|---|---|
| Relation | Semantics of the connection | `customer`, `next`, `approval` |
| Href | Address of the target resource | `/customers/7` |
| Media type | Representation format at the target | `application/hal+json` |
| HTTP method | Method used in the request | `GET`, `POST`, `PATCH` |
| Affordance | Description of an operation executable on the link | `POST` with input schema |

The `approval` relation does not itself state that the client must send `POST`, nor does it describe the request body to send. If you need to describe the method, payload, or form, use affordances and a media type that supports representing affordances, such as HAL-FORMS. Relation documentation should explain the semantics of the link; affordance or operation contract documentation describes how to invoke it.

A relation is also not the response media type. For example, `customer` can point to a HAL or another JSON representation while preserving the same relation semantics.

## Why must relations be documented?

If the server returns a link named `approval`, the client needs to know:

- Does this link point to an approval workflow, approval status, or a resource representing the approver?
- Is the relationship viewed from the order to the approval request or vice versa?
- When does the link appear and in what cases may it be absent?
- Can an order have one or multiple `approval` links?
- What is the client allowed to do with the target resource?
- Are there any permission, state, or business condition requirements?
- If semantics change, where can clients find documentation for the new version?

If relying solely on relation names or URIs, different clients may interpret them differently. Good relation documentation creates a shared vocabulary across the server, clients, integration teams, and operations teams.

Relation documentation also supports API evolution. The server can change target URIs, move resources to different controllers, or adjust representation structures while clients still rely on relations to find the right capability. When a relation's semantics actually change, that is a contract change that must be managed and communicated.

## Two types of relations per RFC 8288

RFC 8288 divides relation types into two groups:

| Group | Identification | When to use |
|---|---|---|
| Registered relation | Token registered in the IANA Link Relations Registry | When the semantics match an existing standard relation |
| Extension relation | Unique URI controlled by the defining party | When the API needs a specialized relationship with no suitable standard relation |

A relation type only defines the semantics of that relationship itself. According to RFC 8288, clients should not infer additional business semantics merely from whether another relation is present or absent, or solely from the number of links sharing the same relation. For example, having two `item` links does not automatically mean the two items have priority ordering; if order matters, the API must describe that via a separate contract.

### Registered relations

Standard relations are registered in the IANA Link Relations Registry. Examples:

| Relation | General meaning |
|---|---|
| `self` | Current resource |
| `item` | An item belonging to a collection |
| `collection` | Collection resource of the context |
| `next` | Next resource in a sequence |
| `prev` | Previous resource |
| `first`, `last` | First or last element of a sequence/collection |
| `describedby` | Resource providing a description for the context |
| `help` | Resource providing help for the context |
| `profile` | Profile describing the semantics or structure of the resource |
| `successor-version` | Next version of the resource |

The list above is only an example, not the entire registry. Before defining a new relation, consult the registry to avoid creating a relation whose semantics duplicate a standardized one.

In Spring HATEOAS, use `IanaLinkRelations` instead of typing raw strings:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
Link collection = Link.of(
    "/orders",
    IanaLinkRelations.COLLECTION
);
Link documentation = Link.of(
    "https://api.example.com/docs/orders",
    IanaLinkRelations.DESCRIBED_BY
);
```

You can check whether a relation belongs to the IANA set:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

LinkRelation relation = IanaLinkRelations.HELP;
boolean registered = IanaLinkRelations.isIanaRel(relation);
```

Registered relation names are compared case-insensitively per RFC 8288, but when emitting representations you should use the canonical lowercase form as listed in the IANA registry.

Do not invent custom URIs for IANA relations. For example, `https://api.example.com/rels/self` is not equivalent to the registered relation `self`. If the semantics already exist in the registry, use the standard token so clients can recognize it interoperably across APIs.

If a relation has general-purpose semantics useful across many systems and needs broad interoperability, an organization can propose registering a new relation with IANA. A registration request requires a relation name, a short description in English stating the relationship between context and target, and a stable, public reference document. Registration under RFC 8288 requires expert review. For relations serving only a specific API or domain, an extension relation URI is usually more appropriate.

### Extension relations

When no standard relation fits, an application may define an extension relation. RFC 8288 requires extension relations to be unique URIs. The URI should be under the control of the organization defining the relation or authorized by it.

For example, an order management API defines an approval relation:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link approval = Link.of(
    "/orders/42/approval",
    LinkRelation.of("https://api.example.com/rels/approval")
);
```

In this example, the relation URI is:

```text
https://api.example.com/rels/approval
```

This URI identifies the semantics of the relation. The href `/orders/42/approval` is the target of a specific link. The two URIs play different roles and can change according to different rules.

An extension relation URI may point to a documentation page explaining its semantics. RFC 8288 advises clients not to automatically dereference relation URIs just to read documentation, to avoid placing unnecessary load on the server. Clients should learn relations through published contracts or API documentation; humans can open that URI to study the semantics.

Use stable, lowercase relation URIs under a domain controlled by the organization. Avoid:

- Using URLs from development or staging environments.
- Using URLs containing temporary deployment versions or specific resource IDs.
- Using Java class names or controller method names as relation identifiers.
- Using short strings like `approve` in serializations that do not support a namespace/compact URI mechanism.
- Changing the relation URI simply because the target resource URI changed.

## Structure of a relation document

Relation documentation should describe the relationship between context and target rather than merely repeating the relation name. You can standardize documentation content using a template:

| Field | Content to record |
|---|---|
| Relation name | IANA token or CURIE/extension relation name |
| Relation URI | Full URI identifying the relation if it is an extension relation |
| Summary | One sentence briefly describing the relationship |
| Context | Which resources may emit this link |
| Target | What the target resource represents |
| Direction | Meaning expressed from context to target |
| Availability | Conditions under which the link appears or is omitted |
| Cardinality | Whether there can be one or multiple links with the same relation |
| Target representation | Associated media type or profile if applicable |
| Operations | Supported HTTP methods, affordances, or operations if part of the contract |
| Authorization | Permission requirements relevant at the contract level |
| Failure behavior | Important error states when accessing the target |
| Evolution | Compatibility policy and how changes are communicated |
| Examples | Actual representation examples containing the link relation |

### Example documentation for the approval relation

```markdown
# approval

**URI:** https://api.example.com/rels/approval

**Summary:** Links to the order's approval workflow.

**Context:** Representation of an order.

**Target:** Resource describing the approval request and processing status.

**Availability:** The link appears when the order is awaiting approval.
The link may be absent when the order has been cancelled or does not require approval.

**Cardinality:** At most one approval link per order.

**Authorization:** Client must have permission to read the approval workflow.

**Operations:** The target representation advertises permitted affordances
to submit a decision. Clients do not infer the HTTP method from the relation name.

**Evolution:** The relation URI remains stable when the target resource URI changes.
Semantic changes must be published in API version documentation.
```

The example above describes both appearance conditions and target semantics. Documentation should not promise that every client has permission to perform approval merely because the link appears; actual permissions are still checked by the server on the execution request.

## Using LinkRelation in Spring HATEOAS

`LinkRelation` is an abstraction for working with relations as string values. It can represent an IANA relation or a custom relation:

```java
import org.springframework.hateoas.LinkRelation;

LinkRelation standard = LinkRelation.of("self");
LinkRelation custom = LinkRelation.of(
    "https://api.example.com/rels/approval");
```

Useful methods:

| API | Purpose |
|---|---|
| `LinkRelation.of(String)` | Create a relation from a string |
| `LinkRelation.manyOf(String...)` | Create a collection of relations from multiple strings |
| `value()` | Get the string value of the relation |
| `isSameAs(LinkRelation)` | Compare relation values across implementations |

Example creating a link and checking its relation:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link approval = Link.of(
    "/orders/42/approval",
    LinkRelation.of("https://api.example.com/rels/approval"));

boolean isApproval = approval.hasRel(
    LinkRelation.of("https://api.example.com/rels/approval"));
```

Clients should not depend on casing differences in extension relations. RFC 8288 specifies comparing relation URIs according to URI rules; use a canonical, consistent, lowercase spelling to avoid mismatches between components.

## Naming item and collection relations with @Relation

Spring HATEOAS often needs to determine a relation when creating links or serializing elements inside HAL `_embedded`. `LinkRelationProvider` supplies relations for item resources and collection resources based on domain types.

By default, the item relation is derived from the class name converted to lowercase at the start. The default collection relation may use the item name plus `List`; if the Evo Inflector library is on the classpath, the collection relation can be generated using an English pluralization algorithm.

For public APIs, explicitly declare relations using `@Relation` instead of letting Java class names accidentally become the contract:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "order",
    collectionRelation = "orders"
)
class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;

    OrderModel(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

The two attributes in the annotation have distinct roles:

- `itemRelation`: relation used when pointing to a single order.
- `collectionRelation`: relation used when pointing to an order collection or placing order items under `_embedded`.

`value` is an alias for `itemRelation`. When you need to describe both item and collection, declare both attributes explicitly so readers clearly understand the contract.

### Looking up relations with LinkRelationProvider

When you need the relation configured for a type, inject `LinkRelationProvider`:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
class OrderRelationCatalog {

    private final LinkRelationProvider relations;

    OrderRelationCatalog(LinkRelationProvider relations) {
        this.relations = relations;
    }

    LinkRelation itemRelation() {
        return relations.getItemResourceRelFor(OrderModel.class);
    }

    LinkRelation collectionRelation() {
        return relations.getCollectionResourceRelFor(OrderModel.class);
    }
}
```

`LinkRelationProvider` is a Spring HATEOAS SPI. When using `@EnableHypermediaSupport`, Spring HATEOAS automatically exposes a provider as a Spring bean. The default provider supports naming conventions; the annotation provider reads `@Relation`; the delegating provider selects the appropriate implementation. Applications can register a custom provider if domain relation rules are more complex.

You do not need to implement a custom provider just to name a few relations. `@Relation` is usually sufficient for item and collection rels. Only write a custom provider when there is a shared type-to-relation mapping rule that needs to be reused across many representations.

### @Relation does not replace semantic documentation

`@Relation` controls the relation name used in representations. The annotation does not by itself define:

- The business relationship between context and target.
- The condition under which the link is added to the representation.
- Access permissions for the target.
- HTTP methods or input schemas.
- Documentation explaining the relation's semantics.

That information must still be recorded in relation documentation and implemented consistently in controllers, assemblers, or `RepresentationModelProcessor`.

## Using CURIEs to shorten extension relations in HAL

Extension relations use full URIs. When an API has many custom relations, repeating long URIs as HAL keys can make representations harder to read. HAL supports CURIEs (Compact URIs) to shorten extension relations.

For example, the relation URI:

```text
https://api.example.com/rels/orders
```

can be represented briefly as:

```text
ex:orders
```

if the response declares the `ex` prefix with the URI template:

```text
https://api.example.com/rels/{rel}
```

Clients can read the `curies` link in the response to expand the prefix. A CURIE is only a compact representation of a relation URI in HAL; it does not change the relation's semantics.

### Configuring DefaultCurieProvider

Spring HATEOAS provides `CurieProvider` and `DefaultCurieProvider`:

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
            "ex",
            new UriTemplate("https://api.example.com/rels/{rel}")
        );
    }
}
```

When this configuration is active, matching extension relations are serialized using the `ex:` prefix. For example, the `orders` collection relation retrieved from `LinkRelationProvider` can be used to create a link:

The code snippet below continues from the component that injected the `LinkRelationProvider` bean in the previous section; the `relations` variable references that bean.

```java
LinkRelation collectionRel =
    relations.getCollectionResourceRelFor(OrderModel.class);

// relations is a LinkRelationProvider injected by Spring.
Link orders = Link.of("/orders", collectionRel);
```

The HAL document will contain a `curies` link describing how to expand the prefix:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "curies": {
      "name": "ex",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "ex:orders": {
      "href": "/orders"
    }
  }
}
```

Clients substitute the part after the colon into the URI template to obtain the full relation URI. In the example, `ex:orders` corresponds to `https://api.example.com/rels/orders`. If there are multiple CURIE links, the serializer can represent them in a form suitable for the number of links; the example above uses a single CURIE.

An application scope should declare only one `CurieProvider`. If there are multiple relation groups, use a single provider with clear namespace conventions rather than declaring conflicting prefixes.

### CURIEs are not IANA relations

Do not add a CURIE prefix to registered relations such as `self`, `next`, or `help`. CURIEs are used to shorten extension relations. Registered relations retain their standard IANA names so clients recognize their semantics properly.

CURIEs are also a HAL serialization feature. If the API emits relations via an HTTP Link header or another media type, do not assume clients will understand HAL CURIE syntax. When passing an extension relation URI elsewhere, use the full URI according to the rules of that media type or protocol.

## Using describedby to point to resource documentation

When you need to advertise a page describing the current resource, the standard `describedby` relation is usually appropriate:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link documentation = Link.of(
    "https://api.example.com/docs/orders",
    IanaLinkRelations.DESCRIBED_BY
);
```

The `describedby` relation states that the target provides descriptive information about the context. It is a way to point to documentation about the resource or its structure. It does not automatically replace documentation for individual extension relations.

Distinguish:

- `describedby`: link from a resource to documentation describing that resource.
- Extension relation URI: identifies a custom relationship type, e.g., `https://api.example.com/rels/approval`.
- `help`: resource providing contextual help.
- `profile`: profile describing the semantics or constraints of a resource representation.

An API can advertise both a `describedby` link for general API documentation and CURIEs to identify extension relations. General API documentation should link to each relation page for developer lookup.

## Title and relation documentation

HAL allows adding a `title` property to link objects. Spring HATEOAS supports configuring titles via the `rest-messages` resource bundle using keys:

```properties
_links.approval.title=Open approval workflow
_links.customer.title=View customer
```

When serialized to HAL, titles can help UIs display friendly labels:

```json
{
  "_links": {
    "approval": {
      "href": "/orders/42/approval",
      "title": "Open approval workflow"
    }
  }
}
```

A title is a display label for users, not a full semantic definition. Do not cram business conditions, HTTP methods, or long instructions into titles. Keep titles short, localizable, and provide separate relation documentation for the integration contract.

## Workflow for designing and publishing a relation

When adding a new link relation, you can proceed in this order:

1. Clearly identify context and target. Write a sentence in the form "context has target with relationship ...".
2. Search the IANA registry for a standard relation with the same semantics.
3. If no suitable relation exists, create an extension relation URI under a domain controlled by the organization.
4. Write relation documentation following the template: semantics, context, target, availability, cardinality, operations, and evolution.
5. Declare item/collection names with `@Relation` if the relation is derived from a domain type.
6. Configure CURIEs if the API uses HAL and has many extension relations.
7. Publish the relation in representations along with overview documentation or a `describedby` link.
8. Test serialization and verify documentation matches actual behavior.
9. Keep relation URIs stable when target URIs or controller structures change.

Do not create a new relation merely to mirror each endpoint or method. Relations should describe semantics meaningful to clients, not internal route names.

## Testing relations in HAL

Tests should verify that relation names are correct, hrefs are correct, and CURIEs are advertised when extension relations are used. Example with MockMvc:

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
class OrderRelationDocumentationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesNamespacedCollectionRelation() throws Exception {
        mockMvc.perform(get("/orders/42")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href")
                .value("/orders/42"))
            .andExpect(jsonPath("$._links['ex:orders'].href")
                .value("/orders"))
            .andExpect(jsonPath("$._links.curies.name")
                .value("ex"))
            .andExpect(jsonPath("$._links.curies.href")
                .value("https://api.example.com/rels/{rel}"));
    }
}
```

If the API does not use CURIEs and serializes extension relations as full URIs, assertions should check the corresponding full relation URI key. Do not write tests that depend on link ordering because link order is not part of relation semantics.

The test sample assumes the endpoint and application configuration return a representation containing a collection link built from `OrderModel`. If the test is placed in a different package from the model, import the `OrderModel` type.

You can test the relation provider separately:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.server.LinkRelationProvider;

@SpringBootTest
class OrderLinkRelationProviderTest {

    @Autowired
    LinkRelationProvider relations;

    @Test
    void exposesExplicitItemAndCollectionRelations() {
        assertThat(relations.getItemResourceRelFor(OrderModel.class).value())
            .isEqualTo("order");

        assertThat(relations.getCollectionResourceRelFor(OrderModel.class).value())
            .isEqualTo("orders");
    }
}
```

Beyond serialization, review relation documentation:

- Is the relation URI stable and under the organization's control?
- Does the documentation describe context and target in the right direction?
- Do link appearance conditions match the code?
- Does the documentation promise cardinality or operations that the server does not guarantee?
- If clients use the relation for navigation, does the target actually support the documented semantics?
- Was a standard relation accidentally replaced with an unnecessary custom relation?

## Common mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Using relation names like endpoint names | Clients depend on route structure | Name according to semantic relationship between context and target |
| Recreating a relation already in IANA | Clients must handle two names for the same meaning | Consult the registry and use `IanaLinkRelations` |
| Using a short string for an extension rel in a protocol without namespace support | Relation lacks a unique identifier | Use a full extension relation URI |
| Using a relation URI from a temporary domain | Contract breaks when changing environments or domains | Use a stable URI controlled by the organization |
| Assuming a relation describes the HTTP method | Clients call the wrong operation or payload | Use affordances and operation docs to describe method/input |
| Assuming media type is a relation | Clients confuse format with connection semantics | Document relation, href, and media type separately |
| Only declaring `@Relation` and assuming it counts as documentation | Clients know the rel name but not its semantics | Write relation documentation and publish the documentation URI |
| Relying on default class names as a long-term contract | Renaming classes can change rels | Explicitly declare `itemRelation` and `collectionRelation` |
| Adding CURIEs to IANA relations | Clients fail to recognize standard tokens | Only use CURIEs for extension relations |
| Using CURIEs outside HAL without defining serialization | Clients cannot expand prefixes | Use full URIs outside HAL |
| Changing target URI and also changing relation URI | Older clients lose known vocabulary | Keep relation URIs stable; only change href when semantics are unchanged |
| Using titles instead of semantic documentation | Clients cannot integrate reliably | Keep titles short and provide complete relation documentation |

## Key takeaways

A link relation describes the relationship between a context resource and a target resource; it is not a target URI, media type, or HTTP method. Prefer standard relations from IANA and use `IanaLinkRelations` in Spring HATEOAS. When a custom relation is needed, identify it with a stable URI controlled by the organization and write documentation describing semantics, appearance conditions, cardinality, and client usage. `@Relation` together with `LinkRelationProvider` helps manage item/collection names; `CurieProvider` helps shorten extension relations in HAL. Test representations and keep relation URIs stable as the API evolves.

## References

- [Spring HATEOAS – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [Spring HATEOAS – LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS – IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS – LinkRelationProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html)
- [Spring HATEOAS – Relation annotation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [Spring HATEOAS – CurieProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/CurieProvider.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA – Link Relation Types Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
