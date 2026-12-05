# IANA link relation

In a REST API that uses hypermedia, a link does not contain only a target URI. The client also needs to understand how the target resource relates to the current resource. A link relation provides that meaning. For example, self refers to the current resource, next refers to the next resource in a sequence, search refers to an entry point for searching, and related refers to a related resource.

IANA maintains a registry of standard link relations so that different APIs and clients can share common semantics. Spring HATEOAS provides IanaLinkRelations to use registered relations as constants of type LinkRelation. When an API's relationship does not match a standard relation, the application can define an extension relation using a stable URI.

This lesson explains link relations according to RFC 8288, how to look up and choose relations from the IANA registry, how to use IanaLinkRelations and LinkRelation in Spring HATEOAS, how to distinguish standard relations from application-specific relations, and how to test relations exposed in representations.

## 1. What does a link relation describe?

A link has two fundamental components:

- Target URI: the address of the resource the client can navigate to.
- Relation: the meaning of the relationship between the current resource and the target resource.

Example:

~~~text
Current resource: /api/orders/42
Target URI:       /api/customers/7
Relation:         related
~~~

The related relation indicates that the customer is a resource related to the order. It does not tell the client whether to send GET or POST, nor does it describe the payload to send in the request. A relation answers the question “how does this target relate to the current resource?”.

In HAL, links are represented in the _links property:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/api/orders"
    },
    "related": {
      "href": "https://api.example.com/api/customers/7"
    }
  }
}
~~~

The keys self, collection, and related are the link relations. Clients can rely on their meaning to choose which link to follow without parsing the URI structure.

## 2. IANA link relation registry

IANA (Internet Assigned Numbers Authority) maintains the registry of registered link relations. Standard relations allow independent systems to interpret the same kind of link with consistent semantics.

The registry can be consulted at:

https://www.iana.org/assignments/link-relations/link-relations.xhtml

Some commonly used relations:

| Relation | Meaning |
| --- | --- |
| self | Link identifying the current resource |
| collection | Target is the collection containing the current resource |
| item | Target is a member of the current collection |
| related | Target is a related resource |
| next | Target is the next resource in a sequence |
| prev | Target is the immediately preceding resource in a sequence |
| first | Target is the first resource in a sequence |
| last | Target is the last resource in a sequence |
| search | Target can be used to search within the current context and related resources |
| up | Target is a parent document in a hierarchy |
| alternate | Target is an alternative representation or substitute for the current resource |
| describedby | Target provides descriptive information about the current resource |
| edit | Target can be used to edit the current resource |
| help | Target provides context-sensitive help |

These are common examples, not the entire registry. The list of relations may be expanded by IANA over time; consult the registry when you need to choose a relation for a specific case.

## 3. Why prefer registered relations?

An API could invent custom relation names such as order-details, customer-info, or next-page. However, if a standard relation already expresses the exact meaning to be advertised, using it allows clients to reuse existing knowledge.

Examples:

- Use self for the link pointing to the resource being represented.
- Use collection for the link from an item back to the collection containing it.
- Use item for the link from a collection to one of its members.
- Use next and prev for navigation within an ordered sequence.
- Use search for a search entry point.

Standard relations reduce the number of custom conventions a client has to learn. This is especially useful when a single client integrates with multiple APIs developed by different teams or organizations.

Do not choose a relation merely because its name sounds roughly similar. Read its description in the registry and verify the direction of the relationship. For example, collection and item have opposite directions: a collection points to a member with item; an item points back to the collection with collection.

## 4. Using IanaLinkRelations in Spring HATEOAS

Spring HATEOAS provides the IanaLinkRelations class in the org.springframework.hateoas package. Fields such as SELF, COLLECTION, ITEM, RELATED, NEXT, PREV, and SEARCH are LinkRelation values corresponding to standard relations.

Creating links:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of(
        "/api/orders/42",
        IanaLinkRelations.SELF
);

Link customer = Link.of(
        "/api/customers/7",
        IanaLinkRelations.RELATED
);
~~~

Using constants instead of strings avoids typos and makes it clear that the relation was chosen from the IANA registry. The constant's value is still serialized to the standard relation name, for example SELF to self.

Spring HATEOAS also supports Link.of(href) without passing a relation. In that case, the default relation is self. This shorthand is concise when the link actually identifies the current resource; for other links, pass the relation explicitly to avoid accidentally assigning the wrong semantics.

Multiple links can be added to a representation:

~~~java
import org.springframework.hateoas.EntityModel;

public record OrderDto(Long id, String status) {
}
~~~

With the DTO declared, its content and links can be combined into an EntityModel:

~~~java
import org.springframework.hateoas.EntityModel;

OrderDto order = new OrderDto(42L, "PAID");

EntityModel<OrderDto> model = EntityModel.of(
        order,
        self,
        customer
);
~~~

EntityModel holds the resource's content along with its links. When serialized with HAL, Spring HATEOAS places them into _links.

## 5. Common standard relations and choosing the right one

### self

self identifies the resource being represented. Most item resources should include a self link:

~~~java
Link self = Link.of(
        "/api/orders/42",
        IanaLinkRelations.SELF
);
~~~

Spring HATEOAS also provides the withSelfRel() convenience method when building links from controller mappings:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class)
        .one(42L))
        .withSelfRel();
~~~

### collection and item

collection is used when linking from an item to the collection containing that item:

~~~java
Link collection = Link.of(
        "/api/orders",
        IanaLinkRelations.COLLECTION
);
~~~

item is used when a collection points to an element:

~~~java
Link item = Link.of(
        "/api/orders/42",
        IanaLinkRelations.ITEM
);
~~~

Do not use collection to refer to an arbitrary set if the target is not the collection of the current resource according to the registry semantics.

### next, prev, first, and last

These relations represent navigation within an ordered sequence. For paginated results, they can point to the next page, previous page, first page, and last page:

~~~java
Link next = Link.of(
        "/api/orders?page=2",
        IanaLinkRelations.NEXT
);

Link previous = Link.of(
        "/api/orders?page=0",
        IanaLinkRelations.PREV
);
~~~

The client follows the link to continue navigating. The next relation does not mean “any arbitrary next operation”; it states that the target is the next element in the sequence.

### search

search indicates a resource that can be used to search within the context of the link:

~~~java
Link search = Link.of(
        "/api/orders/search",
        IanaLinkRelations.SEARCH
);
~~~

If the endpoint accepts query parameters, the search relation can be combined with a URI template to advertise the search variables. The relation only describes the meaning of the link; the template describes the URI variables.

## 6. LinkRelation as the relation data type

In Spring HATEOAS, LinkRelation is the abstraction representing a relation value. Link uses LinkRelation rather than forcing applications to work directly with String everywhere.

Creating a relation from a string:

~~~java
import org.springframework.hateoas.LinkRelation;

LinkRelation relation = LinkRelation.of("https://api.example.com/rels/approve");
~~~

That relation can be used when creating a link:

~~~java
Link approval = Link.of(
        "/api/orders/42/approval",
        relation
);
~~~

LinkRelation.of(...) returns a LinkRelation value. It allows code to pass relations in a type consistent with IanaLinkRelations constants.

To read the relation value:

~~~java
String value = approval.getRel().value();
~~~

To check relation equality:

~~~java
boolean sameRelation =
        approval.getRel().isSameAs(relation);
~~~

isSameAs compares the relation value logically, regardless of the specific LinkRelation implementation.

## 7. Distinguishing standard relations and extension relations

RFC 8288 defines two categories of relations:

| Category | Identification | Example |
| --- | --- | --- |
| Registered relation type | Name registered in the IANA registry | self, next, search |
| Extension relation type | Absolute URI used as a custom relation identifier | https://api.example.com/rels/approve |

If an API needs a custom relationship such as approve, cancel, or assign-reviewer for which no suitable relation exists in the registry, use an extension relation with an absolute URI:

~~~java
LinkRelation approveRel = LinkRelation.of(
        "https://api.example.com/rels/approve"
);

Link approve = Link.of(
        "/api/orders/42/approval",
        approveRel
);
~~~

This URI is the semantic identifier of the relation. The organization owning the API should keep it stable and document its meaning, context, and how clients should use it. The URI may point to a documentation page to assist humans and tools, but what matters most is that the identifier is not changed arbitrarily.

Do not use an unregistered short word such as approve as an extension relation. According to RFC 8288, extension relation types are represented by absolute URIs to avoid naming collisions across APIs.

## 8. Checking whether a relation belongs to IANA

IanaLinkRelations provides isIanaRel to check whether a relation is a registered standard relation recognized by Spring HATEOAS:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link self = Link.of("/api/orders/42", IanaLinkRelations.SELF);
LinkRelation approveRel = LinkRelation.of(
        "https://api.example.com/rels/approve"
);

boolean standard = IanaLinkRelations.isIanaRel(self.getRel());
boolean extension = IanaLinkRelations.isIanaRel(approveRel);
~~~

In the example, standard is true and extension is false. This check is useful when handling relations coming from configuration or external data. It does not replace verifying whether the relation is semantically appropriate in the API's context.

If you receive a relation from an external string, do not automatically treat an arbitrary value as an IANA relation just because its name resembles a common word. Use the registry or the Spring HATEOAS API to check.

## 9. A relation is not an endpoint name or HTTP method

Several concepts are commonly confused:

| Concept | Question answered |
| --- | --- |
| URI | Where is the target resource located? |
| Link relation | How does the target resource relate to the current resource? |
| HTTP method | Which HTTP operation does the client send? |
| Affordance | Which operations are advertised and what input/output metadata is required? |
| Authorization | Is the current user allowed to perform the operation? |

For example, the edit relation indicates that the target link is related to editing the resource. It does not by itself tell the client whether to use PUT or PATCH. If the API needs to advertise the HTTP method and input structure, use an affordance or a media type capable of describing operations.

Similarly, having a delete link relation does not mean the server has granted permission to delete. Do not invent arbitrary relations just to represent HTTP methods. Use affordances to describe operations and enforce authorization on the server.

## 10. Standard relations in a HAL representation

Example of an order representation with self, collection, and related:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

OrderDto order = new OrderDto(42L, "PAID");

EntityModel<OrderDto> model = EntityModel.of(
        order,
        Link.of("/api/orders/42", IanaLinkRelations.SELF),
        Link.of("/api/orders", IanaLinkRelations.COLLECTION),
        Link.of("/api/customers/7", IanaLinkRelations.RELATED)
);
~~~

HAL serializes the model into:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/api/orders"
    },
    "related": {
      "href": "https://api.example.com/api/customers/7"
    }
  }
}
~~~

The relations appear as key names in _links. Clients can look up links by relation instead of depending on link order or their positions in the JSON.

## 11. Relations and @Relation in Spring HATEOAS

Spring HATEOAS has the @Relation annotation in the org.springframework.hateoas.server.core package. This annotation is commonly used to configure the item and collection relations when Spring HATEOAS builds representations for a data type:

~~~java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(
        itemRelation = "order",
        collectionRelation = "orders"
)
public class OrderRepresentation
        extends RepresentationModel<OrderRepresentation> {

    private Long id;
    private String status;

    // Constructors, getters, and setters.
}
~~~

@Relation configures the relations used when referencing a single resource type or a collection of that type. It does not register new relations in the IANA registry and does not replace IanaLinkRelations.

Spring HATEOAS uses LinkRelationProvider to determine the item and collection relations. The provider can read @Relation configuration; if absent, the framework applies default rules based on the type name and pluralization configuration.

Distinguish the two purposes:

- IanaLinkRelations provides standard relations for links such as self, next, and search.
- @Relation helps define the resource type's relation names in representations, such as order and orders.

Short values like order and orders in the example should be mapped with a CURIE when serialized in HAL. If not using CURIEs, declare the relation using a full extension URI. When using custom relations in HAL, document the namespace so clients can understand the relation.

## 12. Curied relations for custom relations

HAL supports CURIE (Compact URI) to represent long relation URIs as short namespaced names. For example, the relation URI:

~~~text
https://api.example.com/rels/approve
~~~

can be represented as a compact name such as ex:approve when the API declares the corresponding CURIE. CURIEs make representations easier to read while still preserving the full relation identifier.

Spring HATEOAS supports configuring CURIEs through CurieProvider. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
@EnableHypermediaSupport(
        type = EnableHypermediaSupport.HypermediaType.HAL
)
public class HalConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "ex",
                UriTemplate.of("https://api.example.com/rels/{rel}")
        );
    }
}
~~~

When the provider is used in the HAL configuration, Spring HATEOAS can publish the CURIE declaration and serialize relations with the prefix. Clients need to read the CURIE declaration to resolve the full relation URI. Do not shorten a relation URI by dropping the namespace yourself unless the corresponding mapping is advertised.

An application scope should have only one CurieProvider bean because the provider is responsible for mapping namespaces for extension relations in representations.

## 13. Finding relations in RepresentationModel

RepresentationModel provides methods for working with links by relation:

~~~java
boolean hasSelf = model.hasLink(IanaLinkRelations.SELF);

Link self = model.getRequiredLink(IanaLinkRelations.SELF);

model.getLink(IanaLinkRelations.RELATED)
        .ifPresent(link -> {
            // Use the related link if present.
        });
~~~

Commonly used methods:

| Method | Purpose |
| --- | --- |
| hasLink(relation) | Checks whether the model has a link for the relation |
| getLink(relation) | Returns an Optional<Link> for the relation |
| getRequiredLink(relation) | Returns a required link; throws an error if missing |
| getLinks(relation) | Returns all links with the same relation |
| add(link) | Adds a link to the model |

Do not use getRequiredLink for optional relations. If a link may be absent depending on state or permissions, use getLink or hasLink to handle the missing case.

## 14. Testing relations with unit tests

You can verify a Link's relation before serialization:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

class IanaRelationTest {

    @Test
    void createsLinkWithRegisteredRelation() {
        Link link = Link.of(
                "/api/orders/42",
                IanaLinkRelations.SELF
        );

        assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
        assertThat(IanaLinkRelations.isIanaRel(link.getRel())).isTrue();
    }

    @Test
    void representsApplicationRelationAsExtensionUri() {
        LinkRelation approve = LinkRelation.of(
                "https://api.example.com/rels/approve"
        );

        Link link = Link.of("/api/orders/42/approval", approve);

        assertThat(link.getRel().value())
                .isEqualTo("https://api.example.com/rels/approve");
        assertThat(IanaLinkRelations.isIanaRel(link.getRel())).isFalse();
    }
}
~~~

Unit tests help catch misusing a relation or creating a custom relation with an identifier that does not match the agreed convention.

## 15. Testing relations in HAL responses with MockMvc

HTTP-level tests verify that relations are serialized under the expected names in _links:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderRelationMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesStandardRelationsInHal() throws Exception {
        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.collection.href").exists())
                .andExpect(jsonPath("$._links.related.href").exists());
    }
}
~~~

This is an illustrative test slice. OrderController requires its corresponding dependencies; mock services and import the assembler/configuration used by the controller. Assert relations by their stable names without depending on the hostname or JSON field order.

If the API includes extension relations, add assertions for CURIEs or the serialized relations according to the active HAL configuration. Tests should ensure that relation URIs do not lose their namespace or get altered unexpectedly.

## 16. Common mistakes

**Using arbitrary custom relations when a standard relation exists.** This introduces extra conventions that clients must learn. Check the IANA registry before defining a new relation.

**Mixing up the direction of collection and item.** From an item back to its collection, use collection; from a collection to a member, use item.

**Using next for any subsequent action.** next describes the next element in an ordered sequence. It does not replace affordances for business actions.

**Using unregistered short names as extension relations.** Custom relations should use absolute URIs per RFC 8288 to avoid naming conflicts.

**Treating a relation as an HTTP method.** A relation only describes a semantic relationship; use affordances or media type metadata to describe HTTP operations.

**Treating a relation as access permission.** Seeing a link on the client does not guarantee the user is allowed to perform the action. The server must still enforce authentication and authorization.

**Confusing @Relation with IanaLinkRelations.** @Relation configures relations for resource types and collections; IanaLinkRelations provides standard IANA relations.

**Changing custom relations without maintaining compatibility.** Relations are part of the hypermedia contract. Keep identifier URIs stable or publish changes with a compatibility strategy.

## 17. Key takeaways

A link relation describes the relationship between the current resource and the target resource. The IANA registry provides standard relations such as self, collection, item, related, next, prev, and search so clients across different systems can share the same semantics.

In Spring HATEOAS, use IanaLinkRelations to reference standard relations and LinkRelation to represent relations consistently. Use Link.of(href, relation) to create links with explicit relations. When an API needs a custom relationship, use an extension relation with an absolute URI, keep the identifier stable, and document its semantics. CURIEs can be used to represent long relation URIs in HAL.

Do not confuse relations with URIs, HTTP methods, affordances, or authorization. @Relation also serves a different purpose: it configures relations for item and collection resource types rather than registering new relations with IANA. Test both the relation values in the model and the serialized key names in HAL to keep the hypermedia contract stable.

## References

- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [Spring HATEOAS Reference – Link Relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Relation annotation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
