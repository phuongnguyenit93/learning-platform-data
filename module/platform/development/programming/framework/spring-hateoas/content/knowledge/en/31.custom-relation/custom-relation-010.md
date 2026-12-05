# Avoiding Ambiguous Relations

Link relations are part of the hypermedia contract. They tell the client how the target resource relates to the current resource and why the client should follow that link. If multiple links carry generic relations such as `related`, `data`, or `action` without specific definitions, clients cannot reliably distinguish their purposes. When that happens, hypermedia loses the semantic value that reduces client coupling to URL structures.

Spring HATEOAS supports both standard IANA relations and application-defined extension relations. For standard relations, use the constants in `IanaLinkRelations`. When no standard relation fits, the application can create an extension relation type using a unique, stable URI under the control of the defining organization. In HAL, `CurieProvider` also allows representing that URI with a concise CURIE.

This lesson focuses on avoiding ambiguous relations: distinguishing standard relations from extension relations, writing clear semantic definitions, choosing durable URIs, using `LinkRelation.of(...)` and `DefaultCurieProvider`, and testing relations after serialization.

After this lesson, you will be able to:

- Explain why ambiguous relations force clients to rely on guesswork.
- Distinguish registered relation types from extension relation types under RFC 8288.
- Choose an existing IANA relation when its semantics already match.
- Define custom relations using stable URIs controlled by your organization.
- Avoid using generic names, endpoint names, or method names as relations.
- Create custom relations using `LinkRelation.of(...)` and `Link.of(...)`.
- Use CURIEs to shorten extension relations in HAL.
- Distinguish custom relations from media types, URI templates, affordances, and resource names.
- Test relations and HAL representations to safeguard the contract.

## 1. Relations Are Responsible for Describing Semantics

A link connects the current resource to a target resource. The relation describes the relationship between those two resources.

For example, an order can publish:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "https://api.example.com/rels/order-approval-history": {
      "href": "/orders/42/approval-history"
    }
  }
}
~~~

The relation `https://api.example.com/rels/order-approval-history` clearly states that the target link is the approval history of the current order. Clients can use this relation to find the right link without parsing the `/orders/42/approval-history` path.

If that same link carried the `related` relation, the client would only know that the target is related in some way. It would not know whether it is approval history, payment history, attachments, or customer details.

A good relation helps the client answer the question: *What does the target resource mean relative to the current resource?*

### 1.1. A Relation Is Not a URL Name

Do not name a relation after the current route:

~~~text
/orders/{id}/approval-history
~~~

That is an address structure. Routes can change when the server reorganizes controllers or gateways. Relations need to describe stable semantics so clients continue recognizing the capability even after URLs change.

Also do not use Java method names like `getApprovalHistory` as relations. Method names are implementation details and can change with coding conventions.

Use a relation that expresses the relationship, such as `order-approval-history`, while `href` points to the actual URI published by the server.

### 1.2. A Relation Is Not a Media Type

A relation describes the relationship between context and target. A media type describes the representation format the client receives when dereferencing the target.

Example:

- Relation: `https://api.example.com/rels/order-approval-history`.
- Href: `/orders/42/approval-history`.
- Target media type: `application/hal+json`.

Do not create a relation such as `hal-json` just to describe the JSON format. If you need to provide a format hint, use the link's `type` attribute or content negotiation per the HTTP contract.

## 2. Why Do Ambiguous Relations Cause Problems for Clients?

Suppose a representation contains these links:

~~~json
{
  "_links": {
    "related": [
      { "href": "/orders/42/customer" },
      { "href": "/orders/42/payments" },
      { "href": "/orders/42/history" }
    ],
    "action": [
      { "href": "/orders/42/cancel" },
      { "href": "/orders/42/approve" }
    ]
  }
}
~~~

The client knows links exist, but cannot distinguish the purpose of each entry within the same relation. The client has to guess based on the URI or link position. When the server changes paths, the client can break even though the business semantics did not change.

This can be improved with distinct relations:

~~~json
{
  "_links": {
    "https://api.example.com/rels/order-customer": {
      "href": "/orders/42/customer"
    },
    "https://api.example.com/rels/order-payments": {
      "href": "/orders/42/payments"
    },
    "https://api.example.com/rels/order-history": {
      "href": "/orders/42/history"
    },
    "https://api.example.com/rels/cancel-order": {
      "href": "/orders/42/cancel"
    },
    "https://api.example.com/rels/approve-order": {
      "href": "/orders/42/approve"
    }
  }
}
~~~

Each relation describes a distinct meaning. Clients can locate the exact link by semantics rather than inspecting paths.

### 2.1. Relation Names That Need Careful Review

| Generic Relation | Problem | More Specific Expression |
|---|---|---|
| `related` | Does not indicate the type of relationship | `acme:order-customer`, `acme:order-payments`, `acme:order-history` |
| `data` | Does not say what data it is | `acme:invoice-details`, `acme:approval-history` |
| `action` | Does not say which action | `acme:cancel-order`, `acme:approve-order` |
| `info` | Target content is unclear | `acme:shipping-address`, `acme:payment-summary` |
| `details` | Could refer to any kind of details | `acme:delivery-details`, `acme:tax-breakdown` |
| `link` | Merely repeats the concept of a link | Use a relation describing the target |

Examples with the `acme:` prefix assume HAL has published the corresponding CURIE. When not using CURIEs, relations must be represented using full extension URIs.

IANA relations like `related` remain valid when the target truly is just a generally related resource and clients do not need to differentiate further. The problem arises when an application uses one broad relation for multiple targets with distinct meanings while expecting clients to tell each one apart.

### 2.2. Do Not Bundle Multiple Actions Under a Single Relation

For example, `action` could bundle cancel, approve, refund, and reopen. Clients cannot tell which action is being offered without reading the URL or separate metadata.

Choose a relation for each capability if clients need to distinguish them:

- `acme:cancel-order`: order cancellation resource or endpoint.
- `acme:approve-order`: order approval resource or endpoint.
- `acme:refund-payment`: payment refund resource or endpoint.

If an action has complex inputs or HTTP methods to describe, combine the relation with affordances. The relation names the link's semantics; the affordance describes the method and payload the client must send.

## 3. Prefer Standard IANA Relations When Semantics Match

The IANA Link Relation Registry contains relations defined so many applications can share them. Spring HATEOAS provides `IanaLinkRelations` to reference them.

Example:

~~~java
Link self = Link.of("/orders/42", IanaLinkRelations.SELF);

Link collection = Link.of(
    "/orders",
    IanaLinkRelations.COLLECTION
);

Link edit = Link.of(
    "/orders/42/edit",
    IanaLinkRelations.EDIT
);
~~~

Imports:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
~~~

Using standard relations lets clients reuse existing understanding. However, choose a relation only if its definition truly matches the relationship the API intends to expose.

Do not use a roughly similar standard relation just to avoid creating a custom relation. For instance, the `edit` relation means the target can be used to edit the context; it is not a generic label for every detail page or every write operation.

### 3.1. Checking Available IANA Relations

You can consult the registry before defining a new relation:

- [IANA Link Relation Registry](https://www.iana.org/assignments/link-relations)
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288)

If a standard relation matches the exact semantics, use the corresponding constant from `IanaLinkRelations`. If no suitable relation exists, define an extension relation type.

### 3.2. When Should a Custom Relation Be Created?

Create a custom relation when:

- The relationship only has meaning within the application's business domain.
- Clients need to distinguish a specific resource type or capability.
- No registered relation accurately describes that relationship.
- The organization can maintain a stable URI identifier for the relation.

For example, `order-approval-history` is specific to the order domain. It may not be appropriate to register as a universal Web relation, yet it can still be uniquely identified by an extension relation URI.

## 4. Rules for Extension Relation Types Under RFC 8288

RFC 8288 distinguishes two groups of relations:

1. **Registered relation type**: a registered token name, typically reused across applications.
2. **Extension relation type**: a unique URI identifying relation semantics defined by an application or organization.

An extension relation type must be a URI that uniquely identifies the relation. The URI should be controlled by or delegated to the organization defining it.

Example:

~~~text
https://api.example.com/rels/order-approval-history
https://api.example.com/rels/cancel-order
https://api.example.com/rels/refund-payment
~~~

Do not use an invented short string such as `approvalHistory` as an extension relation in a Web Linking contract. Spring HATEOAS allows creating a `LinkRelation` from any string, but being able to construct the object does not mean an arbitrary string satisfies RFC 8288's extension relation rules.

### 4.1. Choosing a URI Under Your Control

Use a namespace that the organization can maintain long-term, such as:

~~~text
https://api.example.com/rels/{relation-name}
~~~

Avoid using:

- Third-party domains that the organization does not control.
- URLs of business endpoints that may change.
- URLs containing environment IDs such as `dev`, `staging`, or internal hostnames.
- Temporary URIs that exist only in a single deployment version.

A relation URI is a semantic identifier. It does not have to be a request-handling endpoint, nor does it have to return business data when accessed by a client.

### 4.2. Using Lowercase and Keeping URIs Consistent

RFC 8288 specifies that extension relations are compared as strings and recommends lowercase URIs to avoid unnecessary differences.

Choose one canonical spelling:

~~~text
https://api.example.com/rels/order-approval-history
~~~

Avoid emitting multiple variants such as:

~~~text
https://api.example.com/rels/OrderApprovalHistory
https://api.example.com/rels/order-Approval-History
https://api.example.com/rels/order_approval_history
~~~

Even though systems may normalize certain URI components, clients and servers should use one exact canonical string for testing and communication.

### 4.3. URIs Can Point to Definition Documentation

An organization can publish documentation explaining the relation at that URI or at an associated documentation page. The documentation should describe:

- The name and purpose of the relation.
- The relationship between the link context and link target.
- The target resource type.
- Behaviors supported by the target, if any.
- Compatibility rules and how semantic changes are handled.

However, RFC 8288 recommends that clients not automatically dereference extension relation definition URIs. Understanding a relation should rely on the contract or documentation already known to the client, avoiding automatic requests to the server just to look up every encountered relation.

## 5. Creating Custom Relations with Spring HATEOAS

Spring HATEOAS provides `LinkRelation.of(String)` to create a relation from a string and `Link.of(...)` to create a link.

Example of an extension relation:

~~~java
LinkRelation approvalHistory =
    LinkRelation.of(
        "https://api.example.com/rels/order-approval-history"
    );

Link history = Link.of(
    "/orders/42/approval-history",
    approvalHistory
);
~~~

Imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
~~~

You can attach the link to a representation model:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {
    // Order properties.
}
~~~

Import:

~~~java
import org.springframework.hateoas.RepresentationModel;
~~~

~~~java
OrderModel model = new OrderModel();
model.add(history);
~~~

Spring HATEOAS holds the relation inside a `LinkRelation` object. The media type serializer decides how to represent the relation in the response. With HAL without CURIE configuration, extension relations may be emitted as full URIs.

### 5.1. Creating Links from Controller Mappings

In a Spring MVC application, you can derive `href` from a controller mapping to avoid duplicating URLs:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}/approval-history")
    CollectionModel<ApprovalEventModel> approvalHistory(
            @PathVariable UUID id) {
        // Return approval history.
        // ...
    }
}
~~~

Creating the link:

~~~java
Link history = linkTo(
    methodOn(OrderController.class).approvalHistory(orderId)
).withRel(
    LinkRelation.of(
        "https://api.example.com/rels/order-approval-history"
    )
);
~~~

Imports:

~~~java
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

`methodOn(...)` lets Spring HATEOAS inspect the mapping and `@PathVariable` values. The relation is attached explicitly to describe the business meaning of the target resource.

### 5.2. Extracting Shared Relation Constants

If a relation is used across multiple controllers or assemblers, define a shared constant:

~~~java
public final class OrderRelations {

    private OrderRelations() {}

    public static final LinkRelation APPROVAL_HISTORY =
        LinkRelation.of(
            "https://api.example.com/rels/order-approval-history"
        );
}
~~~

Import:

~~~java
import org.springframework.hateoas.LinkRelation;
~~~

Then:

~~~java
Link history = Link.of(
    "/orders/42/approval-history",
    OrderRelations.APPROVAL_HISTORY
);
~~~

Centralizing relations prevents URI discrepancies across modules, reduces typos, and clarifies the set of semantics published by the API.

There is no need to create a class for every single relation if the application is small. What matters is that places using the same relation reference the exact same canonical identifier.

## 6. Using CURIEs to Shorten Custom Relations in HAL

Extension relation URIs can be long. HAL supports CURIEs (Compact URIs) to represent relation URIs with a prefix.

Example full URI:

~~~text
https://api.example.com/rels/order-approval-history
~~~

Can be shortened to:

~~~text
acme:order-approval-history
~~~

Where the prefix `acme` maps to the URI template:

~~~text
https://api.example.com/rels/{rel}
~~~

CURIEs do not create a new relation and do not alter semantics. They are simply a shorthand form for extension relation URIs.

### 6.1. Configuring DefaultCurieProvider

Spring HATEOAS provides `DefaultCurieProvider` to declare the prefix and URI template:

~~~java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
            "acme",
            UriTemplate.of("https://api.example.com/rels/{rel}")
        );
    }
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;
~~~

When `CurieProvider` is configured, Spring HATEOAS automatically adds the `curies` link to HAL resources and shortens matching extension relations. IANA relations such as `self` remain unchanged.

### 6.2. HAL Representation with CURIEs

With the approval history link created earlier, the HAL response may resemble:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:order-approval-history": {
      "href": "/orders/42/approval-history"
    }
  }
}
~~~

Clients read the `curies` link to determine which URI template corresponds to the `acme` prefix. When the full identifier is needed, clients expand:

~~~text
acme:order-approval-history
        ↓
https://api.example.com/rels/order-approval-history
~~~

If the response does not publish a corresponding CURIE, clients should not guess the prefix's namespace.

### 6.3. One CurieProvider per Application Scope

Spring HATEOAS supports only one `CurieProvider` bean per application scope. If an API requires multiple namespaces, use the `DefaultCurieProvider` constructor accepting a map of prefixes and URI templates to declare multiple CURIEs within the same provider.

Example:

~~~java
@Bean
CurieProvider curieProvider() {
    return new DefaultCurieProvider(Map.of(
        "acme", UriTemplate.of("https://api.example.com/rels/{rel}"),
        "billing", UriTemplate.of("https://billing.example.com/rels/{rel}")
    ));
}
~~~

Additional import:

~~~java
import java.util.Map;
~~~

Add namespaces only when there are distinct vocabulary boundaries or semantic owners. Too many prefixes make representations harder to read and force clients to manage unnecessary namespaces.

## 7. Designing Relations to Avoid Ambiguity

A custom relation should have a concise, specific, and stable definition. Describe the relationship between context and target, rather than merely writing that the target is "related data".

Example:

| Component | Definition |
|---|---|
| Relation URI | `https://api.example.com/rels/order-approval-history` |
| Context | An order |
| Target | Collection of approval events for that order |
| Meaning | The target provides the approval history belonging to the current order |
| Target URL change | Does not change the relation if semantics remain unchanged |
| Incompatible semantic change | Requires defining a new relation |

### 7.1. Name by Semantics, Not by Implementation

Relation names should reflect the purpose clients need to understand.

Good examples:

With the `acme` CURIE prefix declared, relations can be written as:

- `acme:order-approval-history`
- `acme:invoice-document`
- `acme:customer-preferences`
- `acme:shipment-tracking`
- `acme:cancel-order`

Poorly defined examples:

- `getOrderHistory`
- `orderController`
- `data2`
- `relatedResource`
- `endpointA`

The first set describes relationships or capabilities; the second exposes code details, locations, or implementation specifics.

### 7.2. Relations Must Be Specific Without Being Tied to Individual Data Values

Do not create different relations for each ID or each state value.

Avoid:

~~~text
https://api.example.com/rels/order-42-approval-history
https://api.example.com/rels/order-43-approval-history
~~~

Use the same relation for the same meaning:

~~~text
https://api.example.com/rels/order-approval-history
~~~

Each link's `href` contains the corresponding order ID. The relation preserves the shared semantics of the relationship type.

### 7.3. Distinguish Resource Relations from Operation Relations

A relation can point to a related resource or indicate a capability supported by the target. Clearly define what the client needs to recognize.

Example:

- `acme:order-approval-history`: target is the approval history resource.
- `acme:cancel-order`: target is the order cancellation capability or endpoint.

If an operation has complex input payloads, methods, or affordances, publish the corresponding metadata separately. Do not expect the relation name alone to describe every detail of the request.

### 7.4. Do Not Change the Meaning of a Published Relation

Once clients depend on a relation, changing its meaning can cause clients to misinterpret links.

For example, if the `order-approval-history` relation previously pointed to approval history, do not reuse it for a combined resource containing approvals, payments, and shipments.

If semantics change incompatibly, create a new relation URI and establish a migration plan. If only URLs or internal structures change while semantics stay intact, the relation can remain unchanged.

## 8. Things Relations Should Not Carry

A relation only describes the relationship between context and target. Other parts of the contract should be expressed using the appropriate mechanism.

| Information to Describe | Appropriate Mechanism |
|---|---|
| Link meaning | Link relation |
| Target resource address | `href` |
| Representation format | Media type and `type` |
| Fillable query parameters | URI template |
| HTTP method and input/output payload | Affordances or protocol documentation |
| Data types and schema | Schema/profile or media type |
| Permission to perform the operation | Server-side authentication and authorization |
| Error states | HTTP status and Problem Details |

For example, the `acme:cancel-order` relation does not guarantee that the user is permitted to cancel the order. The server must still validate permissions and business state when the client sends a request.

Similarly, the `acme:invoice-document` relation does not state whether the target document is PDF or JSON. To provide format hints, use the `type` attribute or content negotiation.

## 9. Testing Custom Relations

Custom relations are part of the API contract and should be tested. You can test at two levels: the object model and the serialized representation.

### 9.1. Unit Testing Canonical Relations

~~~java
@Test
void createsCanonicalApprovalHistoryRelation() {

    LinkRelation relation = LinkRelation.of(
        "https://api.example.com/rels/order-approval-history"
    );

    Link link = Link.of(
        "/orders/42/approval-history",
        relation
    );

    assertThat(link.getRel().value())
        .isEqualTo("https://api.example.com/rels/order-approval-history");

    assertThat(link.hasRel(relation)).isTrue();
}
~~~

Imports:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

import static org.assertj.core.api.Assertions.assertThat;
~~~

The test verifies that the relation uses the canonical URI and the link retains the defined relation.

### 9.2. Testing Client Lookup by Relation

~~~java
@Test
void findsApprovalHistoryBySemanticRelation() {

    LinkRelation relation = OrderRelations.APPROVAL_HISTORY;

    OrderModel model = new OrderModel();
    model.add(Link.of("/orders/42/approval-history", relation));

    Link history = model.getRequiredLink(relation);

    assertThat(history.getHref())
        .isEqualTo("/orders/42/approval-history");
}
~~~

This test illustrates how a client or representation-processing code looks up a link by relation. It does not need to inspect the path to determine the link's meaning.

### 9.3. Testing CURIEs in HAL Responses

If the application configures `DefaultCurieProvider`, test both the CURIE link and the namespace mapping:

~~~java
mvc.perform(get("/orders/42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.curies.name").value("acme"))
    .andExpect(jsonPath("$._links.curies.templated").value(true))
    .andExpect(jsonPath(
        "$._links['acme:order-approval-history'].href"
    ).value("/orders/42/approval-history"));
~~~

Test imports:

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

Depending on the base URI configuration, `href` may be an absolute URI. In that case, check the path portion or use an appropriate matcher instead of a full string comparison.

### 9.4. Testing That Standard Relations Are Not Turned into Custom Relations

If the application enables CURIEs, IANA relations must still remain unchanged:

~~~java
Link self = Link.of("/orders/42", IanaLinkRelations.SELF);

assertThat(self.getRel())
    .isEqualTo(IanaLinkRelations.SELF);
~~~

Imports:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
~~~

Representation-level tests should also verify that `_links.self` remains `self`, while extension relations are serialized using the configured CURIE.

## 10. Workflow for Defining Custom Relations

When a new relation is needed, follow this sequence:

1. Identify the context and target of the link.
2. Write a single sentence describing the relationship between the two resources.
3. Check the IANA registry for a standard relation with matching semantics.
4. If none exists, create an extension relation URI controlled by your organization.
5. Use a lowercase, stable, environment-independent URI.
6. Choose a specific name that does not overlap with other relationships or implementation details.
7. Define the relation in a shared location if multiple components use it.
8. Use `LinkRelation.of(...)` to create the relation and attach it to a `Link`.
9. If using HAL, consider `DefaultCurieProvider` to shorten the URI.
10. Publish documentation describing the relation and compatibility policy.
11. Test the relation, `href`, CURIE, and how clients discover the link.
12. Preserve the published relation's semantics; create a new URI on incompatible changes.

## 11. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using `related` for every kind of link | Clients cannot distinguish purposes | Name relations according to specific semantics |
| Using method or controller names as relations | Clients become coupled to implementation | Name according to business relationships |
| Using arbitrary short strings as extension relations | Fails RFC 8288 URI identification | Use a unique URI |
| Using a domain not under your control | Cannot guarantee long-term namespace ownership | Choose an organization-managed URI |
| Changing URL and relation simultaneously when semantics stay the same | Clients must update unnecessarily | Keep relations stable across route changes |
| Reusing a relation for new semantics | Clients misinterpret the link | Define a new relation URI |
| Creating a relation duplicating an IANA relation | Clients may interpret it under a different standard meaning | Check the registry before creating |
| Treating a CURIE as a new relation | Clients do not know how to expand the prefix | Publish the `curies` link and URI template |
| Assuming clients must dereference relation URIs | Generates unnecessary requests and unwanted dependencies | Provide docs without requiring clients to auto-fetch |
| Using relations to describe media types or schemas | Mixes contract concerns | Use `type`, profiles, affordances, or schemas appropriately |

## 12. Conclusion

Ambiguous relations force clients to guess link meanings from URLs or internal conventions. Prefer standard IANA relations when their definitions already fit. When custom semantics are needed, create an extension relation type using a unique, stable URI controlled by your organization. In Spring HATEOAS, `LinkRelation.of(...)` and `Link.of(...)` help construct those links; `DefaultCurieProvider` can shorten URIs in HAL via CURIEs.

A well-designed custom relation clearly describes the relationship between the current resource and the target resource, does not depend on controller names or implementation paths, is never reused for a different meaning, and can be tested by clients using a stable identifier. When relations, `href` values, media types, URI templates, and affordances each serve their proper role, the hypermedia contract becomes more discoverable and less ambiguous.

## References

- [RFC 8288 — Web Linking, Section 2.1](https://www.rfc-editor.org/rfc/rfc8288#section-2.1): registered and extension link relation types, requirements for extension relation URIs.
- [IANA Link Relation Registry](https://www.iana.org/assignments/link-relations): registered standard relations.
- [Spring HATEOAS Reference — Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links.link-relations): `LinkRelation`, `IanaLinkRelations`, and extension relation URIs.
- [Spring HATEOAS Reference — Using the CurieProvider API](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie-provider): configuring CURIEs and `DefaultCurieProvider`.
- [Spring HATEOAS API — LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html): creating relations with `LinkRelation.of(String)`.
- [Spring HATEOAS API — DefaultCurieProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/DefaultCurieProvider.html): configuring CURIE namespaces.
