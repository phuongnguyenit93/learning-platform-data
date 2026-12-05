# Custom Relation Compatibility

In a hypermedia-driven REST API, a **link relation** (rel) describes the semantic relationship between the current resource and the target resource. Common relations such as **self**, **next**, or **collection** can use names registered with IANA. When an API needs to describe a business-specific relationship, such as approving an order or viewing payment history, the application can define a **custom relation**.

Custom relations are part of the API contract. Clients rely on relations to identify the capability or resource type a link represents; the server can change target URIs without forcing clients to change as long as the relation keeps the same meaning. Conversely, changing a relation can prevent older clients from finding the link even though `href` remains accessible.

Spring HATEOAS provides **LinkRelation**, **LinkRelationProvider**, **@Relation**, and **CurieProvider** to create, standardize, and serialize relations. To maintain compatibility, choose stable identifiers, publish clear semantics, manage changes on a planned roadmap, and test both server representations and client link discovery.

## Relations Are Part of the Hypermedia Contract

A link can be understood as a typed relationship between the current context and a target resource:

~~~json
{
  "_links": {
    "approve-order": {
      "href": "https://api.example.com/orders/42/approval"
    }
  }
}
~~~

In this example, **approve-order** describes the link's meaning; **href** specifies the URI the client can access. The two parts do not substitute for one another:

- **Relation** tells the client which capability or relationship it is looking at.
- **Href** tells the client where to go to use that capability.
- **HTTP method and affordances** describe how to interact if the media type supplies enough metadata.
- **Title** can provide a human-readable display label, but it is not an identifier for clients to drive business flows.

If the server moves the endpoint from /orders/42/approval to /approvals/42, it can keep the approve-order relation unchanged and only update href. Clients still find the right link by its known semantics.

Do not use relations as display labels or Java method names. Relation names must remain stable across refactors, controller renames, route restructuring, and internal application changes.

## Registered Relations and Extension Relations

RFC 8288 classifies relations into two groups:

| Group | Identification | When to Use |
| --- | --- | --- |
| Registered relation | Token registered in the IANA Link Relation Registry, e.g., self, next, about | When the meaning is universally defined and fits the API |
| Extension relation | Unique URI controlled by an organization or application | When expressing domain-specific relationships |

Prefer IANA relations when a relation with matching semantics already exists. Do not invent my-self, next-page, or another custom name just to replace standard relations like self or next.

If no registered relation fits, use an absolute URI controlled by your organization, for example:

~~~text
https://api.example.com/rels/approve-order
https://api.example.com/rels/payment-history
https://api.example.com/rels/reopen-case
~~~

A relation URI is a semantic identifier, not necessarily the endpoint URI that executes the operation. It may point to a contract documentation page, though under RFC 8288, clients should not automatically fetch the relation definition URI merely because they see it in a response. Use the link's separate href for navigation.

A custom relation URI should:

- Belong to a domain controlled by or delegated to the organization.
- Consistently use lowercase to avoid hard-to-distinguish variants.
- Have concise, specific, documented semantics.
- Remain stable once clients have integrated with it.
- Not be tightly coupled to class names, package names, or internal controller structures.

Do not use an arbitrary token such as approve-order as an extension relation on the wire if it is unregistered. LinkRelation.of(...) may accept the string, but constructing the Java object does not automatically prove the value conforms to protocol relation rules.

## Choosing Standard Relations with IanaLinkRelations

Spring HATEOAS provides **IanaLinkRelations** for registered relations. Using these constants makes the code explicitly show that a relation belongs to the standard set:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
Link next = Link.of("/orders?page=2", IanaLinkRelations.NEXT);
~~~

If a relation already exists in IANA, do not invent a similar-looking extension URI. For example, the next relation already has the general meaning of the next resource in a navigation sequence. Create custom relations only when the API genuinely needs different semantics.

## Creating Custom Relations with LinkRelation

**LinkRelation** is Spring HATEOAS's value type for representing relations. Shared constants can be defined in a dedicated class:

~~~java
import org.springframework.hateoas.LinkRelation;

public final class OrderLinkRelations {

    public static final LinkRelation ORDER =
        LinkRelation.of("https://api.example.com/rels/order");

    public static final LinkRelation ORDERS =
        LinkRelation.of("https://api.example.com/rels/orders");

    public static final LinkRelation APPROVE_ORDER =
        LinkRelation.of("https://api.example.com/rels/approve-order");

    public static final LinkRelation PAYMENT_HISTORY =
        LinkRelation.of("https://api.example.com/rels/payment-history");

    private OrderLinkRelations() {
    }
}
~~~

A class centralizing relation name constants ensures assemblers, processors, and tests use the exact same identifier. When changes are needed, the team can locate all usages via a single symbol.

Attaching a custom relation to a link:

~~~java
import org.springframework.hateoas.Link;

Link approve = Link.of(
    "/orders/42/approval",
    OrderLinkRelations.APPROVE_ORDER
);
~~~

Or generating href from a controller mapping:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link approve = linkTo(
        methodOn(OrderController.class).approve(order.getId()))
    .withRel(OrderLinkRelations.APPROVE_ORDER);
~~~

methodOn(...) ensures href tracks the actual mapping. The relation remains a business constant independent of the approve method name. If the controller is renamed or the route changes, the relation does not have to change.

## Item and Collection Relations with @Relation

When Spring HATEOAS needs to determine relations by representation type, you can use **@Relation** to declare item and collection names:

~~~java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "https://api.example.com/rels/order",
    collectionRelation = "https://api.example.com/rels/orders"
)
public class OrderModel extends RepresentationModel<OrderModel> {

    private UUID id;
    private String status;

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
~~~

@Relation helps Spring HATEOAS choose relations when representations are embedded or when item/collection relations are needed. If these values are extension relations, they need to be serialized as valid URI identifiers. The example above uses full URIs, which is suitable when not compacting with CURIEs. If you want to use CURIEs with a configured CurieProvider, you can declare local names such as itemRelation = "order" and collectionRelation = "orders"; the serializer will add the prefix when emitting HAL.

Do not let default relations vary implicitly with class names when they are part of a public contract. DefaultLinkRelationProvider typically takes the lowercased class name as the item relation and appends List for the collection relation; renaming a class can change the emitted relation. Declaring @Relation explicitly keeps names stable across refactors.

## LinkRelationProvider and Type-Based Relation Rules

**LinkRelationProvider** encapsulates how Spring HATEOAS resolves relations for an item or collection type. By default:

1. If the type is annotated with @Relation, the provider uses the annotation values.
2. If there is no annotation, the provider uses the lowercased class name as the item relation and appends List for the collection relation.
3. If the Evo Inflector library is on the classpath, collection relations can be generated using English pluralization rules.
4. A controller with @ExposesResourceFor can be associated with the domain type it exposes.

Spring HATEOAS provides a LinkRelationProvider automatically when hypermedia support is enabled. Applications can replace or supplement providers by implementing the interface and registering a bean when custom naming rules are needed.

For example, a custom provider can enforce a consistent relation convention across domain types. However, do not modify a shared provider just to fix a single relation. If only one model has a special name, @Relation is usually clearer and has less impact.

When implementing a custom provider, verify:

- Whether item and collection relations remain stable across builds.
- Whether types unsupported by the provider are delegated properly.
- That relation names do not collide with IANA relations or other modules' namespaces.
- That clients receive the expected relations after HAL serialization.

Example of a custom provider handling only one representation type:

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
class OrderModelRelationProvider implements LinkRelationProvider {

    @Override
    public LinkRelation getItemResourceRelFor(Class<?> type) {
        return OrderLinkRelations.ORDER;
    }

    @Override
    public LinkRelation getCollectionResourceRelFor(Class<?> type) {
        return OrderLinkRelations.ORDERS;
    }

    @Override
    public boolean supports(LinkRelationProvider.LookupContext context) {
        return context.getType().equals(OrderModel.class);
    }
}
~~~

This example assumes OrderLinkRelations declares the two extension URIs ORDER and ORDERS. The provider accepts only OrderModel; other types must be handled by the default provider or another provider. This is an alternative to @Relation on OrderModel; if using this provider, remove the @Relation annotation from that type to avoid two providers handling the same type. Do not let two providers accept the same type without clear precedence rules, because the selected relation may depend on the delegation mechanism and provider ordering.

## CURIE: Shortening Custom Relations in HAL

Extension relation URIs can be long. HAL supports **CURIE** (Compact URI) to represent URIs in a shortened form. Example:

~~~text
acme:approve-order
~~~

can represent:

~~~text
https://api.example.com/rels/approve-order
~~~

if the response defines the acme prefix using a matching URI template. A CURIE is a compact serialization form of an extension relation; it does not create new relation semantics.

Spring HATEOAS provides **CurieProvider** and the **DefaultCurieProvider** implementation. When this bean is present, the HAL serializer automatically adds the curies link so clients know how to expand the prefix:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HalRelationConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
            "acme",
            UriTemplate.of("https://api.example.com/rels/{rel}")
        );
    }
}
~~~

This example uses @EnableHypermediaSupport for a Spring application without corresponding hypermedia configuration. With Spring Boot where HAL is already auto-configured, integrate the CurieProvider bean into the existing configuration rather than enabling a duplicate MVC configuration.

When using this CurieProvider, local unregistered relations are declared using short names:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link approve = Link.of(
    "/orders/42/approval",
    LinkRelation.of("approve-order")
);
~~~

With the acme CURIE configuration above, Spring HATEOAS serializes the local relation approve-order as acme:approve-order and provides the curies link for clients to expand it. If CURIEs are not enabled, use full URIs such as OrderLinkRelations.APPROVE_ORDER declared earlier.

The HAL response may contain:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approve-order": {
      "href": "https://api.example.com/orders/42/approval"
    }
  }
}
~~~

Clients read curies, retrieve the acme prefix and URI template, and expand acme:approve-order into the full relation URI. Clients do not need to guess the base URI. If a CURIE is used, the prefix definition must appear within the response scope so clients can resolve the relation.

An application scope should have only one default CurieProvider bean. If multiple namespaces are needed, use DefaultCurieProvider's CURIE map configuration and clearly define the default prefix; avoid arbitrarily changing prefixes between responses.

## Distinguishing CURIE, Relation, and href

These three values serve distinct roles:

| Value | Example | Role |
| --- | --- | --- |
| CURIE | acme:approve-order | Shortened relation name in HAL |
| Full relation URI | https://api.example.com/rels/approve-order | Stable semantic identifier |
| Href | https://api.example.com/orders/42/approval | Target endpoint URI for performing the operation |

Do not use href as a relation. Do not use a CURIE if the response does not publish the prefix definition. Do not treat a relation URI as an endpoint clients must call to execute the operation.

## Compatibility When Relations Change

Suppose the initial version of an API publishes the relation:

~~~text
https://api.example.com/rels/approve
~~~

Later, the development team wants to use a more specific name:

~~~text
https://api.example.com/rels/approve-order
~~~

If the old relation is replaced immediately, clients looking for approve will no longer find the link. Even though href still points to the same endpoint, a client cannot know the new link carries the same semantics if it does not understand the new relation.

A safer transition path:

1. Define the new relation and document its semantics.
2. Release a server update adding the new relation while retaining the old relation as a temporary alias if legacy clients must be supported.
3. Update clients to prefer the new relation and fall back to the old relation only during the transition period.
4. Track which clients have migrated via telemetry or integration versions.
5. Announce the deprecation date for the old relation in accordance with the API compatibility policy.
6. Remove the old alias only after dependent clients have upgraded or the support window has ended.

Example of the server emitting both relations pointing to one endpoint:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link approveTarget = Link.of("/orders/42/approval");

model.add(approveTarget.withRel(OrderLinkRelations.APPROVE_ORDER));
model.add(approveTarget.withRel(
    LinkRelation.of("https://api.example.com/rels/approve")));
~~~

The old relation should be kept only as an alias during the transition period. Avoid keeping aliases indefinitely if they cause semantic confusion or let new clients keep using the old contract.

Clients can prefer the new relation and fall back to the old one:

~~~java
import java.util.Optional;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Optional<Link> approveLink =
    model.getLink(OrderLinkRelations.APPROVE_ORDER);

if (approveLink.isEmpty()) {
    approveLink = model.getLink(
        LinkRelation.of("https://api.example.com/rels/approve"));
}

approveLink.ifPresent(link -> follow(link.getHref()));
~~~

follow(...) is the application's HTTP client helper. Clients should check whether a link exists before enabling an action; if neither relation is supported, hide or disable the action instead of guessing an endpoint.

## Do Not Change the Semantics of an Existing Relation

A relation is a semantic identifier. If the approve-order relation previously meant submitting an approval request, do not change it to confirming order completion simply because the two actions sound similar.

When semantics change significantly:

- Create a new relation.
- Keep the old relation for the old behavior during the compatibility window if the server still supports it.
- Update the documentation describing the relations.
- Update clients to recognize the new relation.

If only the target URI changes, there is no need to change the relation. If only the display label changes, use the title attribute instead of changing the relation. If a controller or route changes, keep the relation and update href.

## Clients Must Tolerate Unknown Relations

A hypermedia client may receive relations that its client version does not yet recognize. This is normal when the server adds new capabilities. Clients should:

- Ignore unrecognized relations if they do not affect required flows.
- Look up known relations rather than relying on link order in JSON.
- Use curies to expand shortened relations before comparing.
- Not infer that the presence or absence of another relation alters the meaning of the relation being inspected.
- Not invoke the href of an unknown relation merely because it appears in the response.
- Maintain intentional fallbacks for legacy relations during migration periods.

Do not write clients that accept only a hardcoded allowlist of every relation the server might emit. Doing so turns adding any new link into a breaking change even when the API is merely expanding capabilities.

## Cardinality and HAL Shape

A relation may appear with one or multiple links. In HAL, a relation with a single link is typically serialized as an object; when multiple links share a relation, the serializer may represent them as an array. Therefore, clients should not assume a relation is always a single JSON object if the API permits multiple targets.

When designing custom relations, specify clearly:

- Whether the relation can have multiple links or only one link.
- If multiple links are possible, what criteria clients use to choose among them, such as title, type, or another attribute.
- Whether link ordering is meaningful; by default, do not rely on ordering.
- Whether links appear consistently across responses or vary by permissions/state.

If changing from a single link to multiple links, client tests must verify that the parser handles both shapes. Avoid unexpected cardinality changes when existing clients only read a single object.

## Testing Custom Relations on the Server

Server tests should verify that the relation is serialized properly and that href remains decoupled from the relation identifier. Example with MockMvc:

~~~java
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
class OrderCustomRelationTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesApproveOrderRelation() throws Exception {
        mockMvc.perform(get("/orders/{id}", EXISTING_ORDER_ID)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath(
                "$._links['https://api.example.com/rels/approve-order'].href")
                .exists());
    }
}
~~~

EXISTING_ORDER_ID is an existing fixture ID in a state that allows approval. This test verifies the custom relation appears in the HAL response. Add another test for a non-approvable state to confirm the link is omitted when the action is unavailable.

If using CURIEs, verify both the prefix declaration and the compacted relation:

~~~java
mockMvc.perform(get("/orders/{id}", EXISTING_ORDER_ID)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.curies.name").value("acme"))
    .andExpect(jsonPath("$._links['acme:approve-order'].href").exists());
~~~

Tests must match the actual CURIE configuration. If multiple CURIEs exist, do not assume the first element is always acme; locate the element by name or check the compacted relation key.

## Testing Client-Side Compatibility

Clients should have tests for the following scenarios:

- Response contains only the new relation.
- Response contains only the old relation during the transition period.
- Response contains both relations.
- Response contains no relation recognized by the client.
- Response contains a CURIE and the client must expand it to the right URI.
- Response contains multiple links with the same relation.
- Href changes while the relation stays the same.
- New relations appear and older clients safely ignore them.

A contract test should compare semantics and essential structure rather than overly rigid full-JSON snapshots. Assert relation, href, CURIE, and cardinality according to the contract; do not depend on JSON property ordering.

## Common Mistakes

- **Using arbitrary tokens as custom rels:** the relation is unregistered yet not a unique URI.
- **Using class names as the contract:** refactoring a class alters relations generated by the default provider.
- **Changing the relation at the same time as the route:** clients lose the ability to find the link even though only href needed to change.
- **Changing the semantics of an old relation:** older clients perform the wrong action because they still trust the prior meaning.
- **Changing a CURIE prefix without testing:** clients hardcoding acme: may fail to resolve relations.
- **Omitting the curies link:** clients cannot expand CURIEs into full URIs.
- **Using relation URIs as endpoints:** clients invoke the semantic definition URI instead of the link's href.
- **Removing old relations too early:** un-upgraded clients lose navigation capability.
- **Assuming only a single link exists:** valid responses may contain multiple links for the same relation.
- **Relying on link order:** serialization order is not a stable navigation contract.

Compatible custom relations require a unique identifier, stable semantics, and a controlled change roadmap. With Spring HATEOAS, use IanaLinkRelations for standard relations, LinkRelation for extension URIs, @Relation or LinkRelationProvider for type-based relations, and CurieProvider when compact forms are needed in HAL. When servers retain aliases during transitions, clients ignore unknown relations, and both sides test real contracts, the API can add or evolve capabilities without breaking active clients.

## References

- [Spring HATEOAS – Reference documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – LinkRelationProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS API – DefaultCurieProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/DefaultCurieProvider.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA – Link Relation Types](https://www.iana.org/assignments/link-relations/)
