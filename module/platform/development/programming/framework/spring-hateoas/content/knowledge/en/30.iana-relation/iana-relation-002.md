# Relation self

In a representation with hypermedia, the **self** relation advertises the URI that identifies the very resource being represented. Clients use this link to determine the address of the current resource, store a reference, fetch a fresh representation, or continue navigating from that exact resource. For a REST API, the self link is an essential anchor that keeps clients from constructing URLs out of IDs or depending on the server's internal route structure.

IANA registers the **self** relation with the semantics “conveys an identifier for the link's context”: the link target provides an identifier for the link's context. In common hypermedia API usage, the self link points to the URI of the resource that the representation describes. Spring HATEOAS provides the constant IanaLinkRelations.SELF and the withSelfRel() method to create this standard relation.

This lesson focuses on the semantics of self, how to create self links with Spring HATEOAS, distinguishing the self link of a single resource from the self link of a collection and a page of results, how to handle URIs, how to combine self with affordances, and how to test the link contract in HAL JSON.

## 1. What does the self relation express?

A link has two fundamental components: a URI referencing the target and a relation describing how that target relates to the resource containing the link. With the self relation, the link target serves as the identifier for the link's own context.

Example order response:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    }
  }
}
~~~

The representation describes order ORD-42. The self link advertises the URI /orders/ORD-42 so the client can identify and access this exact resource.

A client might receive a representation from a collection, a notification, or an API entry point without knowing the detailed routes. When the representation has a self link, the client can use the href provided by the server instead of inferring the URI from the id field.

The self relation carries resource-identification semantics. It does not state that the resource can be updated, deleted, or acted upon in any other way. Those capabilities must be advertised using appropriate link relations or affordances, and must still be validated by the server when a request arrives.

## 2. Self is an IANA link relation

The IANA Link Relation Registry is the catalog of registered relations so that multiple applications can share common semantics. The self relation is registered with the description of identifying the link's context and references RFC 4287.

Spring HATEOAS provides the IanaLinkRelations class to use standard relations as LinkRelation instances. For self, there are two common forms:

~~~java
IanaLinkRelations.SELF
~~~

and:

~~~java
.withSelfRel()
~~~

Both forms represent the standard relation with the value self. Prefer constants or dedicated methods instead of scattering the string "self" throughout the application. This avoids typos and makes it clear that the relation comes from the IANA set.

Example of creating a Link directly:

~~~java
Link self = Link.of(
    "/orders/ORD-42",
    IanaLinkRelations.SELF
);
~~~

Or use the shorthand factory method. The overload taking only href defaults to the self relation:

~~~java
Link self = Link.of("/orders/ORD-42");
~~~

In a Spring MVC application, building links from controller mappings is usually preferable because the URI is derived from the declared mapping.

## 3. Distinguishing self from canonical and related

These relations can appear together in a single representation while carrying different meanings.

| Relation | Meaning | Example |
|---|---|---|
| self | Identifier for the link's context, usually the URI of the current resource | /orders/ORD-42 |
| canonical | Indicates the preferred version or URI of the resource | /orders/ORD-42 |
| alternate | Indicates an alternative representation or resource | /orders/ORD-42?format=pdf |
| related | Indicates a related resource | /customers/CUS-7 |
| collection | Indicates the collection resource containing or representing the current context | /orders |

Self and canonical may share the same href in a simple API, but they should not be treated as synonyms. Self answers the question “what is the address identifying the resource in the context of this representation?”. Canonical answers the question “which version or URI is preferred as the canonical one?”.

For example, an article may have a self link to the current representation and a canonical link to the canonical URL published for the content:

~~~json
{
  "id": "POST-19",
  "title": "Spring HATEOAS",
  "_links": {
    "self": {
      "href": "/api/posts/POST-19"
    },
    "canonical": {
      "href": "https://example.com/articles/spring-hateoas"
    }
  }
}
~~~

If the API does not have multiple URIs or alternative representations, a self link is usually sufficient. Only add canonical when the application genuinely has the concept of a preferred URI.

## 4. Creating a self link with WebMvcLinkBuilder

In Spring MVC, WebMvcLinkBuilder creates links based on controller mappings. Two commonly used helpers are linkTo(...) and methodOn(...):

- methodOn(...) creates a proxy invocation so Spring HATEOAS can read the handler method metadata.
- linkTo(...) constructs the URI from the referenced mapping.
- withSelfRel() attaches the self relation to the created link.

Example controller:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable UUID id) {
        // Find the order and create the representation
    }
}
~~~

Creating the self link:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();
~~~

If the mapping changes from /orders/{id} to /api/orders/{id}, a link built from controller metadata can reflect the new mapping without manually updating URL strings in the assembler.

Calling one(order.getId()) inside methodOn does not execute the controller logic. It records the method information and arguments to build the URI. Do not use methodOn as a way to call services or perform business logic.

Imports:

~~~java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

## 5. Creating a self link in RepresentationModelAssembler

An assembler is the right place to create the self link for a resource type because it centralizes how domain objects are converted into representations.

Example DTO:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Assembler:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<
            Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var body = new OrderRepresentation(
            order.getId(),
            order.getStatus(),
            order.getTotal()
        );

        Link self = linkTo(
            methodOn(OrderController.class).one(order.getId())
        ).withSelfRel();

        return EntityModel.of(body, self);
    }
}
~~~

EntityModel wraps the OrderRepresentation content and the list of links. When the serializer produces HAL JSON, the self link appears in the _links property.

If the representation needs additional links to the collection or other relationships, they can be added:

~~~java
return EntityModel.of(
    body,
    self,
    linkTo(methodOn(OrderController.class).all())
        .withRel("orders"),
    linkTo(methodOn(CustomerController.class).one(order.getCustomerId()))
        .withRel("customer")
);
~~~

Self still identifies the order itself. The orders and customer relations denote other resources. Do not use self for a link to the customer or the collection just because they are related to the order.

## 6. Self links for a single resource and a collection

The self link of a single resource and the self link of a collection have different contexts.

Representation of a single order:

~~~json
{
  "id": "ORD-42",
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "orders": {
      "href": "/orders"
    }
  }
}
~~~

Here, self points to order ORD-42. The orders relation points to the order collection.

Collection representation:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "_links": {
          "self": {
            "href": "/orders/ORD-42"
          }
        }
      },
      {
        "id": "ORD-43",
        "_links": {
          "self": {
            "href": "/orders/ORD-43"
          }
        }
      }
    ]
  }
}
~~~

The outer self identifies the collection resource. Each embedded item has its own self identifying the corresponding order resource.

Do not use the collection's self as the self for individual items. If a client follows the self link of item ORD-43, it must receive the ORD-43 resource, not the entire collection.

## 7. Self links in CollectionModel and PagedModel

Spring HATEOAS provides CollectionModel to represent a collection of resources. The self link of CollectionModel identifies the collection resource or collection view being returned.

Example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.CollectionModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping("/orders")
public CollectionModel<EntityModel<OrderRepresentation>> all() {
    var orders = service.findAll();

    return assembler.toCollectionModel(orders)
        .add(
            linkTo(methodOn(OrderController.class).all())
                .withSelfRel()
        );
}
~~~

If the collection is paginated or filtered, the self link should reflect the exact current view, including query parameters that are meaningful to the displayed results.

Example:

~~~text
/orders?status=PROCESSING&page=1&size=20
~~~

This is the self link of the filtered collection page, not the self link of each individual order.

With PagedModel, Spring HATEOAS and Spring Data can generate the self link along with the navigation links first, prev, next, and last. The self link identifies the current page; the remaining relations identify other pages within the same result sequence.

When building pagination links manually or using a custom base link, preserve the current filter and sort parameters in self and in the navigation links. If filters are omitted from self, the URI no longer reproduces the exact collection view described by the response.

## 8. Self links of embedded resources

A resource appearing in _embedded is still its own representation. If clients need to access that resource directly, provide a self link inside the embedded item.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/customers/CUS-7/orders"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING",
        "_links": {
          "self": {
            "href": "/orders/ORD-42"
          }
        }
      }
    ]
  }
}
~~~

The customer collection's self is /customers/CUS-7/orders. The embedded order's self is /orders/ORD-42.

In Spring HATEOAS, the assembler for collection items should generate a self link just as when the resource is returned standalone. Being inside _embedded does not change the semantics of the self relation.

If an embedded resource is only a summary without a standalone endpoint, do not fabricate a fake self link. In that case, the summary is nested data within the parent resource; use an appropriate relation or DTO structure instead of advertising a nonexistent URI.

## 9. Creating a self link with RepresentationModelAssemblerSupport

If an assembler extends RepresentationModelAssemblerSupport, you can use createModelWithId(...) to create the model and add a self link based on the controller class declared in the constructor.

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    public OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.getId(), order);

        model.setId(order.getId());
        model.setStatus(order.getStatus());
        model.setTotal(order.getTotal());

        return model;
    }
}
~~~

The constructor passes OrderController.class to provide the controller mapping and OrderModel.class to specify the representation type. createModelWithId(...) instantiates the model and adds a self link from the mapping and ID.

Once createModelWithId(...) has been used, do not add another identical self link in the same assembler. Check whether the model already has a self link before adding other links.

This helper suits item URI structures formed from the resource mapping and ID. If the endpoint has a custom URI, extra path variables, or does not follow the collection/id pattern, inspect the resulting link or build the self link directly from the corresponding handler method.

## 10. A self link can carry affordances

The self link identifies the current resource. Spring HATEOAS also lets you attach affordances to a link to describe operations that can be performed on the resource.

Example:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

Link self = linkTo(
        methodOn(OrderController.class).one(order.getId())
    )
    .withSelfRel()
    .andAffordance(afford(
        methodOn(OrderController.class).update(null, order.getId())
    ));
~~~

The self link still has the self relation. The affordance adds metadata about the update handler, such as the HTTP method, request body type, and constraints inferred from the mapping or input type.

Key distinction:

- The self relation identifies the resource.
- An affordance describes an operation related to the resource.
- The endpoint must still authenticate, authorize, and validate state when the request is actually sent.

A client should not infer that having a self link means the resource can be updated. Only advertise an affordance when the operation is actually supported in that representation's context.

## 11. Self links and absolute or relative URIs

The href in a link can be an absolute URI or a relative URI reference. Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    }
  }
}
~~~

or:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/ORD-42"
    }
  }
}
~~~

Relative URIs are resolved by the client against the representation's base URI according to URI resolution rules. Absolute URIs include the scheme and authority, which is convenient when clients store or share links outside the response context.

When using WebMvcLinkBuilder, Spring HATEOAS builds URIs based on the current request and web configuration. If the application runs behind a reverse proxy or API gateway, configure forwarded headers properly so the public scheme, host, and prefix are recognized accurately.

Do not hard-code domain, port, or context path in an assembler. Doing so easily causes self links to point to an internal hostname or a different environment when running behind a proxy.

If the API intentionally exposes relative URIs, ensure clients can resolve them from the response URL. If the API exposes absolute URIs, test the proxy configuration in the deployment environment.

## 12. Self links and query parameters

For a single resource, self usually identifies the resource URI, such as /orders/ORD-42. For a collection or search results, query parameters can be an important part of the view's URI.

Examples:

- /orders: default collection.
- /orders?status=PROCESSING: collection filtered by status.
- /orders?status=PROCESSING&page=1&size=20: second page of the filtered collection.

The self link of a search result page should reflect parameters that alter the page's content or presentation. Tracking parameters or parameters that do not affect the representation generally do not belong in the self link.

Clients may save the self link to reload the same view. If the server drops important query parameters, the self link no longer describes the current response accurately.

Do not confuse a URI template with an expanded self URI. A search link may be a template such as /orders{?status,page,size}; the self link of the current results should be a concrete URI containing the applied filter and page values.

## 13. Do not use self in place of business identifiers

The id field in JSON and the self link can appear together while serving different needs.

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    }
  }
}
~~~

id is representation data defined by the application contract. The self link is a hypermedia relation advertising the URI to access the resource.

The client can display id to the user or use it in business logic. However, when navigating, the client should follow the href in self instead of concatenating id onto /orders/{id}.

If the API changes the URI structure while keeping the self relation and providing the new href, hypermedia clients can continue working without knowing the new route. This reduces coupling between the client and the server's URL layout.

A URI is not required to contain an internal database ID. An API can use a public code, slug, or opaque identifier as long as the URI remains stable per the contract and the server can resolve it.

## 14. Handling nonexistent resources

A self link should only be created when the server has a valid resource to represent. If a request looks up an ID that does not exist, the service or controller should return an appropriate error, typically 404 Not Found, rather than creating an empty EntityModel with a self link pointing to a nonexistent resource.

Example:

~~~java
@GetMapping("/{id}")
public EntityModel<OrderRepresentation> one(
        @PathVariable UUID id) {

    Order order = service.findById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));

    return assembler.toModel(order);
}
~~~

The assembler receives a valid Order and creates the self link. Looking up the resource and deciding on 404 belongs in the service or controller.

If a resource has been deleted and the API still supports a tombstone or history URI, express those semantics through an explicit contract. Do not use an empty representation to mask the fact that the resource no longer exists.

## 15. Testing self links with unit tests

You can test the assembler directly to verify that the relation and href are generated correctly. With WebMvcLinkBuilder, a unit test needs a request context if it builds full URIs.

The test snippet below assumes the fixture has initialized a valid Order and the assembler has been injected or instantiated in the test.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void createsSelfLinkForOrder() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders");

    request.setScheme("https");
    request.setServerName("api.example.test");
    request.setServerPort(443);

    RequestContextHolder.setRequestAttributes(
        new ServletRequestAttributes(request)
    );

    try {
        EntityModel<OrderRepresentation> model =
            assembler.toModel(order);

        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();

        assertThat(
            model.getRequiredLink(IanaLinkRelations.SELF).getHref()
        ).endsWith("/orders/" + order.getId());
    } finally {
        RequestContextHolder.resetRequestAttributes();
    }
}
~~~

The test verifies two separate things:

1. The model has the self relation.
2. The href identifies the exact resource with the order's ID.

Always reset RequestContextHolder in finally to avoid leaking the request context to other tests. When using MockMvc, prefer testing over HTTP because Spring MVC sets up the request context automatically.

## 16. Testing self links in HAL JSON

Integration tests verify that the serializer places the self link at the right location in the HAL response:

The test snippet assumes MockMvc is injected and the orderId data exists in the fixture.

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.endsWith("/orders/" + orderId)));
~~~

For collections, assert self at the outer level and self on each item:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
~~~

The relation name orders in _embedded depends on the application's relation configuration. If using @Relation, verify that itemRelation and collectionRelation match the JSON contract under test.

If the API exposes absolute URIs, verify scheme and host according to the test configuration. If URIs vary across environments, assert the path portion or use an appropriate matcher instead of hard-coding the entire host.

## 17. Common mistakes with the self relation

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting the self link from an independently addressable resource | Clients struggle to obtain the resource's own URI from the representation | Add self using withSelfRel() |
| Using self for a related resource | Clients misinterpret the target as the current resource | Use customer, orders, or the appropriate relation |
| Using the collection's self for each item | Clients follow an item link and receive the collection | Create a separate self link for each item |
| Constructing URLs manually from IDs | Clients become coupled to route structure | Use the href advertised by the server |
| Hard-coding host and port | Links break behind proxies or across environments | Use WebMvcLinkBuilder and forwarded headers |
| Adding self twice | HAL may output multiple unexpected links for the same relation | Check if the link already exists, especially with AssemblerSupport |
| Assuming self implies PUT or DELETE permission | Clients draw false conclusions about supported operations | Advertise affordances or separate action relations |
| Confusing self with canonical | Assigns wrong preferred-URI semantics | Only use canonical when a canonical version exists |
| Creating self for a nonexistent resource | Response contradicts the HTTP status | Handle 404 before assembling |
| Using an unexpanded URI template as an item's self | Clients lack a concrete address for the resource | Use a concrete URI; reserve templates for search or collection actions |

## 18. Workflow for consistent self link creation

When building a representation for a resource with Spring HATEOAS, follow these steps in order:

1. Identify the resource that the representation describes.
2. Identify the controller handler that returns that exact resource.
3. Build the URI from the mapping using linkTo(methodOn(...)).
4. Attach the standard relation with withSelfRel() or IanaLinkRelations.SELF.
5. Place the self link into EntityModel or RepresentationModel.
6. For collections, create a self link for the collection view and a separate self link for each independently addressable item.
7. For PagedModel, preserve the current filter, sort, and page in the self link.
8. If operations need to be described, attach affordances to the link without confusing affordances with the self relation.
9. Verify URIs behind a reverse proxy or gateway.
10. Test the relation, href, and HAL JSON structure with unit tests or MockMvc.

The self relation is a small but critical part of the hypermedia contract. It tells clients the URI that identifies the resource being represented, allowing them to navigate without building URLs manually. By deriving self from controller mappings, distinguishing item and collection self links, preserving query context, and testing the href, a Spring HATEOAS API can advertise consistent resource addresses even when internal routing changes.

## References

- [IANA Link Relation Registry – self](https://www.iana.org/assignments/link-relations/)
- [RFC 4287 – The Atom Syndication Format, Link Relation self](https://www.rfc-editor.org/rfc/rfc4287)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [Spring HATEOAS Reference Documentation – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [LinkBuilderSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/LinkBuilderSupport.html)
- [EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
