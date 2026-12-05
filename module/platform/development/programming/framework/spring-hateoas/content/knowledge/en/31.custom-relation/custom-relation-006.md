# Action Relations

In a hypermedia-driven REST API, clients often need to know which business actions a resource can perform. For example, a pending order can be approved, cancelled, or have additional information requested. The server can publish links for these actions directly inside the order's representation.

When an action has no suitable standard link relation in the IANA registry, the API can define a custom relation. A custom relation should use a stable absolute URI to identify the action's semantics, such as https://api.example.com/rels/approve. Spring HATEOAS represents relations using LinkRelation, attaches them to Link objects, and can use CURIEs to render long relation URIs concisely in HAL.

A custom relation answers the question "which business action does this link represent?". It does not define the HTTP method, payload, or access permissions on its own. If clients need to know how to execute the operation, combine the link with affordances to describe the method and input/output metadata. This lesson covers how to design, publish, internationalize, and test custom action relations in Spring HATEOAS.

## 1. Action Links in Hypermedia

Suppose the API returns an order:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

The order has status PENDING, so a user can approve the order. The representation can publish:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "acme:approve": {
      "href": "https://api.example.com/api/orders/42/approval",
      "title": "Approve order"
    }
  }
}
~~~

Clients read the acme:approve relation to understand that this represents the order approval capability and follow href to reach the target. Clients do not have to guess the /approval path from the order's URI structure.

An action link typically has three components:

- Relation: semantic identifier of the action, such as approve.
- Target URI: where the client sends the request to perform the action.
- Optional metadata: title, media type, or affordances describing the method and input data.

An action link should only appear when the operation is meaningful in the resource's current state and appropriate for the accessing user. The server must still authenticate and authorize when receiving requests.

## 2. Check Standard Relations Before Creating Custom Relations

The IANA registry already has several relations that express editing or form-retrieval capabilities:

| Standard Relation | Meaning |
| --- | --- |
| edit | The target can be used to edit the current resource |
| edit-form | The target is where to retrieve a form for editing the resource |
| create-form | The target is where to retrieve a form for creating a resource |
| search | The target can be used for searching in the current context |

If a link's semantics match a registered relation, prefer that relation. For example, a link to an order editing form can use edit-form. If the link represents a specific business action such as approve, reject, refund, or publish, standard relations may not be specific enough.

In those cases, custom relations help the API publish its own vocabulary:

- approve: approve an order.
- reject: reject an order.
- refund: refund a transaction.
- publish: publish a draft.

Do not create custom relations merely to rename self, edit, or search. Before adding a new relation, read the IANA descriptions to avoid creating a vocabulary that duplicates existing standards.

## 3. Using Absolute URIs to Identify Custom Relations

Under RFC 8288, relation types are divided into registered relation types and extension relation types. Registered relations use names registered with IANA. Extension relations use absolute URIs to identify application-defined relationships.

Example custom relations:

~~~text
https://api.example.com/rels/approve
https://api.example.com/rels/reject
https://api.example.com/rels/refund
~~~

A relation URI is a semantic identifier, not necessarily the execution endpoint URI. Example:

| Component | URI |
| --- | --- |
| Custom relation | https://api.example.com/rels/approve |
| Action target | https://api.example.com/api/orders/42/approval |

The two URIs serve different purposes. The relation identifies the meaning "approve an order"; the target is the endpoint that receives the request to perform the approval.

Place relation URIs under a domain controlled by your organization, keep them stable, and document their semantics. When possible, the relation URI should resolve to documentation so developers or tools can discover the contract.

Do not use an unregistered word like approve as a standalone extension relation in HAL. Such a short name can collide with another API's vocabulary. With HAL, use CURIEs to represent custom relation URIs with a namespaced prefix.

## 4. Declaring Custom LinkRelations in Spring HATEOAS

Spring HATEOAS provides LinkRelation to represent relations consistently with IANA relations. Create relations for order approval actions:

~~~java
import org.springframework.hateoas.LinkRelation;

public final class OrderRelations {

    public static final LinkRelation APPROVE =
            LinkRelation.of("https://api.example.com/rels/approve");

    public static final LinkRelation REJECT =
            LinkRelation.of("https://api.example.com/rels/reject");

    private OrderRelations() {
    }
}
~~~

Extracting relations into constants helps:

- Avoid repeating relation URIs across multiple controllers.
- Reduce typos when creating or verifying links.
- Keep the vocabulary consistent across representations.
- Make controlled changes when the relation contract needs to evolve.

Do not confuse LinkRelation with IanaLinkRelations. IanaLinkRelations holds standard registered relations, whereas LinkRelation.of(...) lets the application create custom relations.

## 5. Creating Action Links with Link.of

Once a relation is defined, you can construct a link directly:

~~~java
import org.springframework.hateoas.Link;

Link approveLink = Link.of(
        "/api/orders/42/approval",
        OrderRelations.APPROVE
);
~~~

Link is an immutable value object. The withRel(...) method creates a new link with the specified relation:

~~~java
Link approveLink = Link.of("/api/orders/42/approval")
        .withRel(OrderRelations.APPROVE)
        .withTitle("Approve order");
~~~

Link.of(href) defaults to the self relation, so if the link points to an action rather than the current resource itself, specify the relation explicitly using Link.of(href, relation) or withRel(relation).

## 6. Building Action Links from Controller Mappings

In Spring MVC, WebMvcLinkBuilder helps generate target URIs from controller mappings. As a result, controllers do not have to repeat path strings:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @PostMapping("/api/orders/{id}/approval")
    public void approve(@PathVariable Long id) {
        // Handle order approval business logic.
    }

    Link approveLink(Long id) {
        return linkTo(methodOn(OrderController.class)
                .approve(id))
                .withRel(OrderRelations.APPROVE);
    }
}
~~~

methodOn(...) creates a proxy invocation so Spring HATEOAS can inspect the handler method's mapping. It does not execute the approve method or trigger the order approval logic.

If the controller mapping changes from /api/orders/{id}/approval to another URI, links generated from the mapping update automatically. This reduces the risk of controllers and links drifting out of sync.

## 7. Publishing Actions Based on Resource State

Not every order can be approved. For example, only a PENDING order has the approve action. The representation can publish links conditionally based on state:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

public EntityModel<OrderDto> toModel(Order order) {
    OrderDto dto = OrderDto.from(order);

    Link self = linkTo(methodOn(OrderController.class)
            .one(order.getId()))
            .withSelfRel();

    EntityModel<OrderDto> model = EntityModel.of(dto, self);

    if (orderActionPolicy.canApprove(order)) {
        Link approve = linkTo(methodOn(OrderController.class)
                .approve(order.getId()))
                .withRel(OrderRelations.APPROVE)
                .withTitle("Approve order");

        model.add(approve);
    }

    if (orderActionPolicy.canReject(order)) {
        Link reject = linkTo(methodOn(OrderController.class)
                .reject(order.getId()))
                .withRel(OrderRelations.REJECT)
                .withTitle("Reject order");

        model.add(reject);
    }

    return model;
}
~~~

In this example, OrderActionPolicy decides whether an action is valid for the current business state and current user. OrderDto.from(...), Order getters, the one/reject controller mappings, and the policy are application components.

The policy can declare a small contract like this:

~~~java
public interface OrderActionPolicy {
    boolean canApprove(Order order);
    boolean canReject(Order order);
}
~~~

The toModel(...) method above typically lives in an OrderModelAssembler implementing RepresentationModelAssembler<Order, EntityModel<OrderDto>>.

Once an order is approved, the approve link can disappear. Clients can use the presence or absence of the link to update the UI without inferring business state from multiple fields.

This is a capability-advertising mechanism, not a security mechanism. Clients can still submit a stale URI or craft requests manually. The approve and reject endpoints must still check permissions, state, and invariants at execution time.

## 8. Relations and Affordances Describe Two Different Aspects

A custom relation tells the client the business meaning of the link. An affordance describes how to interact with the target, such as the HTTP method, input model, and output model.

| Component | Question |
| --- | --- |
| Custom relation approve | Which business capability does this link represent? |
| Target URI | Where does the client send the request? |
| HTTP method in affordance | Does the client use POST, PUT, or PATCH? |
| Input metadata | What data does the client need to send? |
| Authorization | Is the current user permitted to execute this? |

For example, the custom relation approve does not by itself tell the client that the server uses POST. The controller mapping defines the HTTP method:

This is a variation of the approve handler from earlier, illustrating when a controller returns a response entity to specify the status code:

~~~java
@PostMapping("/api/orders/{id}/approval")
public ResponseEntity<Void> approve(@PathVariable Long id) {
    orderService.approve(id);
    return ResponseEntity.noContent().build();
}
~~~

If clients only need to follow the link and already know the HTTP contract from API documentation, an action link may suffice. If clients need to discover the method and input/output directly from the representation, attach an affordance to the link:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

Link self = linkTo(methodOn(OrderController.class)
        .one(id))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class)
                .approve(id)));
~~~

Spring HATEOAS inspects the referenced handler method to collect its mapping, request body, and response type. Media types that support affordances can transform this metadata into their own format. For example, HAL-FORMS can generate templates describing the POST operation.

You can publish both a custom action link and an affordance when clients need both a stable business relation name and operation metadata. Avoid publishing two redundant representations if they do not offer clear benefits to clients.

## 9. Using CURIEs to Represent Custom Relations in HAL

HAL supports CURIEs (Compact URIs) to represent extension relation URIs as short prefixed names. Example:

~~~text
Full URI: https://api.example.com/rels/approve
CURIE:    acme:approve
~~~

Declaring a CurieProvider:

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
                "acme",
                UriTemplate.of("https://api.example.com/rels/{rel}")
        );
    }
}
~~~

Once CurieProvider is registered, Spring HATEOAS can serialize custom relations as acme:approve and automatically add the curies link to the representation:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approve": {
      "href": "https://api.example.com/api/orders/42/approval",
      "title": "Approve order"
    }
  }
}
~~~

Clients use the curies declaration to expand acme:approve into the full relation URI. The prefix is the vocabulary namespace; the approve part is the relation name within that namespace.

An application scope should have only one CurieProvider bean. The provider applies to extension relations serialized within the HAL scope, so choose a stable prefix and avoid colliding with other namespaces.

## 10. Relation Names Are Not Java Method Names

Java method names describe how the server is implemented. Relations are part of the public contract for clients. The two names may coincide, but they do not have to match:

| Java Method | Custom Relation |
| --- | --- |
| approveOrder | acme:approve |
| rejectOrder | acme:reject |
| refundPayment | acme:refund |
| publishDraft | acme:publish |

Keep relations short, clear, and stable. Avoid leaking implementation details such as service names, class names, or package structures into relations. If you refactor a Java method without changing business semantics, clients should not have to change.

For actions with different contexts, avoid overly generic relations. For example, approve may be unclear if an API handles order approvals, refund approvals, and account approvals. You can define approve-order, approve-refund, or a more clearly structured vocabulary.

## 11. Internationalizing Action Link Titles

A relation is a machine-readable identifier and should remain stable across languages. Human-facing display text should be provided through title.

Spring HATEOAS supports a resource bundle named rest-messages to resolve link titles. For the relation acme:approve, you can declare:

~~~properties
# src/main/resources/rest-messages.properties
_links.acme\:approve.title=Approve order
_links.acme\:reject.title=Reject order
~~~

Vietnamese bundle:

~~~properties
# src/main/resources/rest-messages_vi.properties
_links.acme\:approve.title=Duyệt đơn hàng
_links.acme\:reject.title=Từ chối đơn hàng
~~~

A client sending Accept-Language: vi can receive a locale-resolved title if the application configures the corresponding message source. If setting an explicit title with withTitle(...), check precedence and resource bundle configuration in your application to avoid unintended overrides.

Do not use title as a relation. Titles can be reworded or translated; relations must remain unchanged so clients can identify the action.

## 12. Distinguishing Custom Action Relations from @Relation

Spring HATEOAS provides the @Relation annotation to configure item and collection relations when creating embedded resources. Example:

~~~java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(
        itemRelation = "order",
        collectionRelation = "orders"
)
public class OrderRepresentation
        extends RepresentationModel<OrderRepresentation> {
    // Representation properties.
}
~~~

@Relation helps LinkRelationProvider determine the relation for a single resource type or collection. It is not an annotation for declaring action links like approve or refund.

Distinction:

- LinkRelation.of(...): creates a relation for a specific link, including custom action relations.
- IanaLinkRelations: references standard IANA relations.
- @Relation: customizes relations for resource types and collections when the framework builds embedded representations.
- CurieProvider: maps extension relation URIs to CURIE prefixes in HAL.

Do not build a custom LinkRelationProvider just to name an action link. Using LinkRelation directly is sufficient. Customize the provider only when relation naming rules across many resource types need centralized management.

## 13. Unit Testing Custom Relations

You can verify the relation and target of an action link prior to serialization:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

class OrderActionRelationTest {

    @Test
    void createsApproveLinkWithStableExtensionRelation() {
        LinkRelation approve = LinkRelation.of(
                "https://api.example.com/rels/approve"
        );

        Link link = Link.of(
                "/api/orders/42/approval",
                approve
        );

        assertThat(link.getRel().value())
                .isEqualTo("https://api.example.com/rels/approve");
        assertThat(link.getHref())
                .isEqualTo("/api/orders/42/approval");
    }
}
~~~

This unit test confirms that the custom relation is not replaced by the target URI or a method name. If the application centralizes relations in OrderRelations, assert against that constant instead of duplicating strings in every test.

## 14. Testing Action Links in HAL with MockMvc

HTTP tests should verify that the custom relation is serialized correctly and the target points to the action endpoint:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(HalConfiguration.class)
class OrderActionLinkMvcTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @MockBean
    OrderActionPolicy orderActionPolicy;

    @Test
    void exposesApproveActionWhenOrderCanBeApproved() throws Exception {
        Order order = Order.pending(42L);
        when(orderService.getRequired(42L)).thenReturn(order);
        when(orderActionPolicy.canApprove(order)).thenReturn(true);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links['acme:approve'].href")
                        .value(org.hamcrest.Matchers.endsWith(
                                "/api/orders/42/approval"
                        )));
    }

    @Test
    void hidesApproveActionWhenOrderCannotBeApproved() throws Exception {
        Order order = Order.pending(42L);
        when(orderService.getRequired(42L)).thenReturn(order);
        when(orderActionPolicy.canApprove(order)).thenReturn(false);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links['acme:approve']").doesNotExist());
    }
}
~~~

This is an illustrative slice test. OrderController, OrderService, OrderActionPolicy, Order.pending(...), and the DTO/assembler must be defined in the application. If the controller uses other dependencies, mock them or import the corresponding configuration.

When CURIEs are not used, JSONPath assertions should check the key using the full relation URI if the media type and serializer emit that representation. With HAL and CURIEs, verify both the curies declaration and the shortened key to ensure clients can resolve the relation.

## 15. Testing Action Affordances

If the API publishes affordances, test both the HTTP method and input metadata in a media type that supports affordances. Example with HAL-FORMS:

~~~java
mockMvc.perform(get("/api/orders/42")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates").exists());
~~~

Specific assertions for template names and methods depend on the handler method name, how the affordance is attached, and application configuration. With a controller having:

~~~java
@PostMapping("/api/orders/{id}/approval")
public ResponseEntity<Void> approve(@PathVariable Long id) {
    // ...
}
~~~

the affordance inferred from this method describes a POST operation with no request body. If the action accepts a payload, use an explicit input DTO and verify the properties published in the template.

Do not infer the HTTP method from the relation name. Verify that the method in the affordance matches the actual controller mapping.

## 16. Designing a Stable Action Vocabulary

Custom relations are part of the public contract. Before releasing, agree on:

- Namespace prefix, e.g. acme.
- Base URI, e.g. https://api.example.com/rels/{rel}.
- Relation names, e.g. approve, reject, refund.
- Business meaning and publishing conditions.
- Target URI and supported HTTP method.
- Input/output metadata if using affordances.
- How to handle cases where the action is no longer available.

If the target endpoint changes while the action's meaning remains unchanged, you can keep the relation URI and update href. If the action's semantics change incompatibly, define a new relation or establish a clear transition strategy.

Clients should depend on the published relations and metadata, not on Java method names or current path structures.

## 17. Security and Correctness of Action Links

An action link does not grant authorization. The server must re-verify:

- Whether the user is authenticated.
- Whether the user has permission to perform the action on this resource.
- Whether the current state permits the action.
- Whether business rules and related data remain valid.
- Whether the request is a duplicate submission or subject to concurrent modification.

For example, an order might be PENDING when the GET response was created, yet another user may approve it before the client sends POST. The endpoint must check the latest state and return an appropriate response, such as 409 Conflict.

Do not embed sensitive information in relation URIs or titles. Relations should describe business capabilities, not contain tokens, secret IDs, or authorization details.

## 18. Common Mistakes

**Using unregistered short names as custom relations.** Use absolute URIs as extension relations and CURIEs for concise representation in HAL.

**Confusing the relation URI with the action target.** The relation URI identifies semantics; the target URI is the endpoint receiving the request.

**Treating the relation as an HTTP method.** approve does not tell the client whether to use POST or PUT. Use controller mappings or affordances to describe the method.

**Using a custom relation when a standard relation already fits.** Check the IANA registry before extending the vocabulary.

**Using @Relation to name action links.** @Relation is for item/collection resource type relations. Use LinkRelation for action links.

**Coupling relation names to Java methods.** Refactoring a method should not alter the public contract. Declare relations as stable constants.

**Publishing actions invalid for the current state.** Add links only when the action is available per policy; the endpoint must still re-validate on request.

**Treating the absence of a link as security.** Clients can craft requests directly. Authorization must always be enforced on the server.

**Changing a relation without preserving compatibility.** Relations are the vocabulary clients rely on. Keep URIs stable or publish a new relation with a migration plan.

## 19. Key Takeaways

Custom action relations enable an API to advertise business capabilities such as approve, reject, refund, or publish when IANA does not have a fitting standard relation. An extension relation should be a stable absolute URI, such as https://api.example.com/rels/approve. Spring HATEOAS represents it with LinkRelation.of(...) and attaches it to links via Link.of(...) or withRel(...).

In HAL, use CurieProvider to render long relation URIs with a prefix like acme:approve. The custom relation identifies the action's meaning; the target URI identifies where to send requests; affordances describe the HTTP method and input/output metadata. @Relation serves item and collection resource type relations, not action relations.

Publish actions only when appropriate for the current state and policy. Links do not replace authentication or authorization. Test relations, targets, CURIEs, affordances, and state-based action visibility to keep the hypermedia contract reliable.

## References

- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [Spring HATEOAS Reference – Link Relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS Reference – CurieProvider](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie-provider)
- [Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
