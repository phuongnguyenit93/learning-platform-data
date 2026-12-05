# Documenting Hypermedia APIs

A HATEOAS API partially documents how clients discover and consume resources through links, relations, and affordances. However, a response containing links does not mean the API has complete documentation for human developers. Integration teams still need to know the meaning of each relation, conditions under which links appear, expected inputs, media types, possible errors, and security rules.

Spring HATEOAS provides abstractions for building representations and affordances; HAL advertises links in `_links`; HAL-FORMS can describe templates along with input properties; ALPS describes resource semantics and state transitions. Spring Data REST can expose profiles/ALPS automatically. Spring REST Docs complements this with human-readable documentation by generating snippets from real HTTP tests.

This lesson belongs to the **Web API design** chapter in the **SPRING_HATEOAS** module, focusing on how to design documentation for hypermedia APIs—combining runtime discoverability with developer docs, documenting relations and affordances, exposing ALPS profiles, and generating tested link documentation with Spring REST Docs.

After this lesson, you will be able to:

- Distinguish runtime hypermedia metadata from human-readable API documentation.
- Build a table describing relations and link presence conditions.
- Use `profile` links and ALPS to describe resource semantics.
- Distinguish the roles of HAL, HAL-FORMS, and ALPS.
- Document affordances, HTTP methods, inputs/outputs, and validation.
- Generate link snippets using Spring REST Docs and MockMvc.
- Use `optional()`, `ignored()`, and `relaxedLinks()` in the right contexts.
- Test that documentation stays in sync with actual responses.
- Organize documentation covering authentication, authorization, errors, and deprecation.

## 1. Hypermedia Does Not Replace Full API Documentation

A HAL response might advertise links like this:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" },
    "cancel": { "href": "/orders/42/cancellation" }
  }
}
```

Clients can discover URIs using the `self`, `customer`, and `cancel` relations. Yet looking only at this response, an integration developer still does not know:

- What kind of representation `customer` returns and what permissions it requires.
- Whether `cancel` uses `POST`, `DELETE`, or another HTTP method.
- Whether a cancellation request requires a body, media type, or `reason` field.
- Whether the `cancel` link appears only when the order is `PENDING` or in all states.
- How the server responds if the order has already shipped or the user lacks permission to cancel.
- Which status codes and business errors the client needs to handle.

Therefore, hypermedia API documentation should be viewed as two complementary layers:

| Layer | Purpose | Examples |
|---|---|---|
| Runtime hypermedia | Tells the client where it can navigate or which actions are available at the moment a response is received | `_links`, relations, URI templates, affordances, HAL-FORMS templates. |
| Human-readable documentation | Explains semantics, conditions, payloads, errors, security, examples, and integration workflows | ALPS profiles, Spring REST Docs snippets, guides, and contract tables. |

Hypermedia helps clients reduce dependence on hardcoded URLs. Human-readable documentation helps integration teams understand the contract, design clients, and handle cases that runtime responses alone cannot fully explain.

## 2. What Hypermedia Documentation Should Include

For each resource, documentation should answer the following questions:

1. **What is the resource?** State its purpose, identity, media types, and how clients discover it.
2. **What is in the representation?** Describe key fields, data types, meanings, and fields that may be absent.
3. **Which relations exist?** Record relation names, meanings, targets, presence conditions, and whether links are required.
4. **Which affordances exist?** Describe methods, targets, inputs, outputs, content types, and preconditions.
5. **What errors can occur?** Specify status codes, business error codes, and client recovery steps.
6. **What permissions are required?** Document authentication, authorization, and data-scoping restrictions.
7. **How does the contract evolve?** Record deprecations, profiles, versions, and compatibility rules.

A relation table should contain at least the following columns:

| Relation | Meaning | When it appears | Target / notes |
|---|---|---|---|
| `self` | URI of the current order | Always present on item representations | Used to reload the resource. |
| `customer` | Associated customer | When the order has a customer | GET the customer resource. |
| `cancel` | Entry point for the cancel operation | When the order is cancellable and the user is permitted to see the action | May carry a POST affordance with input `reason`. |
| `invoice` | Order invoice | After the invoice is issued | GET the invoice document; may include `type=application/pdf`. |

Relations express stable semantics; `href` is the concrete URI. Do not put full URLs in documentation as values clients are expected to assemble manually. Specify which relations clients should follow and instruct them to use `href` from responses.

## 3. Documenting Relations and Links

Relations should be documented by semantics, not by Java method names or controller structures. For example, `cancel` means the entry point to cancel an order; clients do not need to know the controller is named `OrderCancellationController`.

When documenting a relation, describe:

- The relation name and identifying URI if it is an extension relation.
- Its meaning and the resource or action it represents.
- Conditions under which the server advertises the link.
- HTTP method and media type if the link carries an affordance.
- Input data and expected outcome.
- States in which the link may be absent.
- Whether the link is deprecated and where replacement docs live.

Example documentation for the `cancel` relation:

| Attribute | Details |
|---|---|
| Relation | `https://api.example.com/rels/cancel` or CURIE `acme:cancel` in HAL. |
| Meaning | Initiates an order cancellation request. |
| Condition | Order is in `PENDING` state and caller has cancel permission. |
| Method | `POST` per advertised affordance. |
| Input | `application/json`, required field `reason`. |
| Success | Returns the order representation with its updated state. |
| Errors | `409 Conflict` if state no longer allows cancellation; `403 Forbidden` if unauthorized. |

If a relation is an extension relation, use a stable URI and document its semantics at that URI or in a profile. If using a CURIE, state clearly which URI the prefix expands to. Never rename a relation merely because a URL or Java class name changed.

## 4. HAL Advertises Links; ALPS Describes Semantics

HAL describes representation structure and navigation links. A HAL resource typically contains `_links` and may contain `_embedded`. However, a plain HAL link does not describe methods, request schemas, or validation on its own.

ALPS (*Application-Level Profile Semantics*) is a metadata format for describing resource semantics independently of the presentation media type. An ALPS profile can describe:

- Semantic properties inside representations.
- Related relations or descriptors.
- State transitions supported by the API.
- Transition types such as `SAFE`, `IDEMPOTENT`, and `UNSAFE`.
- Links between transitions and resource types via `rt`.
- Explanatory documentation via `doc` descriptors.

ALPS does not replace HAL. HAL is the representation clients parse to navigate; ALPS is the profile describing the semantics of representations and operations.

## 5. Discovering Profile Links in Spring Data REST

Spring Data REST provides ALPS documents for exported repositories. At the root resource, clients can see a `profile` link:

```json
{
  "_links": {
    "orders": { "href": "https://api.example.com/orders" },
    "customers": { "href": "https://api.example.com/customers" },
    "profile": { "href": "https://api.example.com/profile" }
  }
}
```

Clients follow `/profile` to discover profiles for individual resources:

```json
{
  "_links": {
    "self": { "href": "https://api.example.com/profile" },
    "orders": { "href": "https://api.example.com/profile/orders" },
    "customers": { "href": "https://api.example.com/profile/customers" }
  }
}
```

Clients then follow the `orders` link to retrieve ALPS metadata for the order resource. Collection resources can also advertise a `profile` link pointing to their respective profile.

Example request:

```http
GET /profile/orders HTTP/1.1
Accept: application/alps+json
```

The response uses the `application/alps+json` media type, distinct from `application/hal+json`. The root `profile` link serves as a single entry point; `/profile` provides dedicated links for each resource type.

## 6. Reading ALPS Descriptors

An ALPS document can describe representations and transitions. Abbreviated example:

```json
{
  "version": "1.0",
  "descriptor": [
    {
      "id": "order-representation",
      "descriptor": [
        { "name": "status", "type": "SEMANTIC" },
        { "name": "total", "type": "SEMANTIC" },
        { "name": "customer", "type": "SAFE", "rt": "#customer-representation" }
      ]
    },
    {
      "id": "get-order",
      "name": "order",
      "type": "SAFE",
      "rt": "#order-representation"
    },
    {
      "id": "cancel-order",
      "name": "cancel",
      "type": "UNSAFE",
      "rt": "#order-representation"
    }
  ]
}
```

Common descriptor types:

| ALPS type | Meaning | Example operations |
|---|---|---|
| `SEMANTIC` | Semantic property or element in a representation | `status`, `total`, `customerId`. |
| `SAFE` | Safe transition that does not modify server state | `GET`, `HEAD`. |
| `IDEMPOTENT` | Transition that may modify state where repeating the same request has equivalent effect | `PUT`, `DELETE`. |
| `UNSAFE` | Unsafe transition that is not guaranteed idempotent | `POST` creating a cancellation request or payment. |

`id` identifies the descriptor; `name` gives the semantic or transition name; `type` describes the descriptor kind; `rt` references the resource type returned or targeted by the transition. Nested `descriptor` arrays can describe properties or options of a transition. `doc` provides explanatory text for a descriptor.

ALPS is semantic metadata, not a full validation schema. Do not infer every type constraint, length limit, or security rule from descriptors alone. Complement ALPS with payload and error documentation.

## 7. Creating ALPS Profiles with Spring HATEOAS

Spring HATEOAS provides the `Alps` type and builders for constructing ALPS documents. You do not need to enable a special hypermedia type solely to return `Alps`; MVC or WebFlux controllers can return it with the `application/alps+json` media type.

Controller skeleton example:

```java
import java.util.List;

import org.springframework.hateoas.mediatype.alps.Alps;
import org.springframework.hateoas.mediatype.alps.Descriptor;
import org.springframework.hateoas.mediatype.alps.Type;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderProfileController {

    @GetMapping(value = "/profiles/orders", produces = "application/alps+json")
    Alps orderProfile() {
        return Alps.alps()
                .descriptor(List.of(
                        Descriptor.builder()
                                .id("order-representation")
                                .descriptor(List.of(
                                        Descriptor.builder()
                                                .id("order-status")
                                                .name("status")
                                                .type(Type.SEMANTIC)
                                                .build(),
                                        Descriptor.builder()
                                                .id("total")
                                                .name("total")
                                                .type(Type.SEMANTIC)
                                                .build()))
                                .build(),
                        Descriptor.builder()
                                .id("get-order")
                                .name("order")
                                .type(Type.SAFE)
                                .rt("#order-representation")
                                .build()))
                .build();
    }
}
```

This example demonstrates composing descriptors; `Descriptor` and `Type` belong to Spring HATEOAS's ALPS API and must be imported from `org.springframework.hateoas.mediatype.alps`. For large profiles, extract descriptor factory methods and test the serialized JSON output. You can add `doc` and `ext` to link to explanatory documentation or extended semantics.

If you use Spring Data REST, the framework already generates profiles for exported repositories. Create custom profile controllers only when custom metadata is needed or when the API is not backed by repository exporters.

## 8. HAL-FORMS Describes Forms and Input Data

ALPS describes semantics and transitions at the profile level. HAL-FORMS describes how to execute a transition in greater detail using `_templates`, including:

- `title`: label for the operation.
- `method`: HTTP method.
- `target`: URI receiving the request.
- `contentType`: media type of the request body.
- `properties`: list of input fields.
- `required`, `readOnly`, `type`, `value`, `options`, and constraints.

Example:

```json
{
  "_links": {
    "self": { "href": "/orders/42" }
  },
  "_templates": {
    "cancelOrder": {
      "title": "Cancel order",
      "method": "POST",
      "target": "/orders/42/cancellation",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "prompt": "Cancellation reason",
          "type": "text",
          "required": true,
          "maxLength": 500
        }
      ]
    }
  }
}
```

Clients can build forms from templates rather than guessing methods and request bodies. Still, HAL-FORMS does not replace business documentation: docs should explain when cancellation is allowed, what `reason` means, possible errors, and the resulting state after cancellation.

## 9. Describing Affordances with Spring HATEOAS

Spring HATEOAS lets you attach multiple affordances to a single link. For example, a self link might relate to `GET`, `PUT`, and `PATCH`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping("/orders/{id}")
EntityModel<Order> one(@PathVariable Long id) {
    Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();

    return EntityModel.of(orderService.findById(id),
            self.andAffordance(afford(methodOn(OrderController.class).update(null, id)))
                .andAffordance(afford(methodOn(OrderController.class).patch(null, id))));
}
```

This is the body of a controller method; the example assumes `orderService` is injected and `update(...)` and `patch(...)` are declared in the same controller with `@PutMapping` and `@PatchMapping`. Those methods need explicit request body and response types. Spring HATEOAS inspects controller metadata so specific media types can render the affordances.

An affordance describes a capability of a link. It does not automatically create an endpoint or guarantee that the user is authorized to execute it. Endpoints must still authenticate, authorize, and check domain state on incoming requests.

## 10. Generating Tested Link Documentation with Spring REST Docs

Spring REST Docs generates documentation snippets from actual HTTP requests and responses executed in tests. For hypermedia, `links(...)` and `linkWithRel(...)` generate a table documenting links in the response. When the response uses `application/hal+json`, REST Docs automatically recognizes the `_links` structure.

Example with MockMvc:

In your test module, add `spring-restdocs-mockmvc` with a version compatible with the Spring REST Docs release in use. If the project uses Spring Boot dependency management, let the BOM manage versions; otherwise declare consistent Spring REST Docs versions across artifacts.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.restdocs.AutoConfigureRestDocs;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.linkWithRel;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.links;
import static org.springframework.restdocs.mockmvc.MockMvcRestDocumentation.document;
import static org.springframework.restdocs.mockmvc.RestDocumentationRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@AutoConfigureRestDocs
class OrderApiDocumentationTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void documentsOrderLinks() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andDo(document("orders/get-order",
                        links(
                                linkWithRel("self").description("URI of the current order"),
                                linkWithRel("customer").description("Customer owning the order"),
                                linkWithRel("cancel").description("Entry point to request order cancellation").optional()
                        )));
    }
}
```

The test needs fixtures so the `/orders/42` response includes `self` and `customer` links; the `cancel` link may be absent, so its descriptor is marked `optional()`. The generated snippet is normally named `links.adoc` inside `orders/get-order` under the output directory.

If a link already carries a `title`, you can omit the description in the descriptor and let Spring REST Docs use the title. If both description and title are absent, snippet generation fails.

## 11. REST Docs Catches Drift Between Docs and the API

By default, `links(...)` enforces two-way checks:

- A link is present in the response without a matching descriptor: the test fails.
- A required descriptor is declared while the response lacks that link: the test fails.

This is an effective safeguard for catching relations added to or removed from the API without updating docs. For state-dependent relations, you can:

- Use `.optional()` if the link may be absent in the test scenario.
- Use `.ignored()` for common links that do not need repeating on every documentation page.
- Use `relaxedLinks(...)` if a snippet focuses on a subset of links and intentionally permits other links in the response.

Example ignoring common `self` and `curies` links:

```java
links(
        linkWithRel("self").ignored().optional(),
        linkWithRel("curies").ignored(),
        linkWithRel("customer").description("Customer for the order"),
        linkWithRel("cancel").description("Request order cancellation").optional()
)
```

Document common links once in an overview section, then ignore them in detailed snippets. Avoid using `relaxedLinks` everywhere if your goal is to detect newly added undocumented links.

## 12. Choosing the Right LinkExtractor

Spring REST Docs understands two link formats out of the box:

| Format | Link location | Extraction |
|---|---|---|
| HAL | `_links` map | Auto-detected when `Content-Type` is compatible with `application/hal+json`; can specify `halLinks()`. |
| Atom | `links` array | Auto-detected for matching content types; can specify `atomLinks()`. |

If responses use a different link structure, pass a custom `LinkExtractor` to `links(...)`. Do not assume REST Docs understands arbitrary hypermedia formats merely by field name.

Example when a response uses a custom content type with a HAL payload structure:

```java
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.halLinks;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.linkWithRel;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.links;
import static org.springframework.restdocs.mockmvc.MockMvcRestDocumentation.document;

document("orders/get-order",
        links(halLinks(),
                linkWithRel("self").description("Current order"),
                linkWithRel("customer").description("Associated customer")));
```

If your API uses a custom media type, test the `LinkExtractor` against real responses before assuming generated snippets cover all relations.

## 13. Combining Link Snippets with Payload Documentation

API documentation covers more than links. Spring REST Docs can also generate snippets for request fields, response fields, path parameters, query parameters, request/response parts, and HTTP headers.

For an order cancellation endpoint, documentation should include:

- The order resource's link snippet explaining the `cancel` relation.
- Request fields explaining `reason` and its validation constraints.
- Response fields or response body snippet describing the updated state.
- Path/query parameter snippets if the endpoint accepts parameters.
- Header snippets explaining media types and authentication.
- Error response snippets for `400`, `403`, `404`, and `409`.

Snippets can be included into a consolidated AsciiDoc page:

```adoc
= Order API

== Reading an order

include::{snippets}/orders/get-order/http-request.adoc[]
include::{snippets}/orders/get-order/http-response.adoc[]
include::{snippets}/orders/get-order/links.adoc[]

== Cancelling an order

include::{snippets}/orders/cancel-order/http-request.adoc[]
include::{snippets}/orders/cancel-order/request-fields.adoc[]
include::{snippets}/orders/cancel-order/http-response.adoc[]
```

Snippet paths depend on the identifier passed to `document(...)` and Spring REST Docs' output directory. Include the exact snippet filenames produced by the build.

## 14. Documenting Errors and Security

Hypermedia does not replace documentation for errors or security. For every operation, document clearly:

| Topic | Content to document |
|---|---|
| Authentication | How credentials are sent, token expiration, and refresh flows if applicable. |
| Authorization | Required roles/scopes and conditions under which links may be omitted. |
| Validation | Required fields, data types, limits, and validation error formats. |
| Domain conflict | Business states that reject the operation, typically `409 Conflict`. |
| Not found | Resource does not exist or is no longer accessible. |
| Rate limiting | Request quotas and how to handle `429 Too Many Requests` if enforced. |
| Retries | Which operations are safe to retry; how to use idempotency keys if supported. |

A link only indicates that the server advertises a capability or navigation target in the current representation. It is not a guarantee that the request will succeed or that the caller is authorized to perform it. The server must enforce permissions and state checks on every request.

If a link is hidden due to permissions, documentation should explain the general rule without leaking sensitive data or policies. Never document a link as public simply because it appears in a test example.

## 15. Documenting Deprecation and Contract Evolution

A hypermedia API can change routes without breaking clients that avoid coupling directly to URLs, yet relations and semantics still require stable management.

When an old relation is being replaced:

1. Publish the new relation and document its semantics.
2. Keep the old relation during a transition window whenever possible.
3. Use link `deprecation` metadata to point to documentation explaining the change.
4. State the end-of-support timeline, replacement behavior, and what clients need to update.
5. Test both old and new representations during the compatibility window.

Deprecated link example:

```java
Link legacy = Link.of("/legacy/orders/42")
        .withRel("legacy-order")
        .withDeprecation("https://docs.example.com/deprecations/legacy-order");
```

`deprecation` is a URI pointing to explanatory documentation, not an expiration date or a boolean flag. The document at that URI should describe the reason, replacement relation, migration timeline, and client impact.

## 16. Organizing Documentation for a Large API

For an API with many resources, organize documentation by resource and workflow rather than mirroring controllers or Java packages:

```text
api-docs/
├── overview.adoc
├── concepts/
│   ├── authentication.adoc
│   ├── media-types.adoc
│   ├── link-relations.adoc
│   └── errors.adoc
├── resources/
│   ├── orders.adoc
│   ├── customers.adoc
│   └── payments.adoc
├── workflows/
│   ├── place-order.adoc
│   ├── cancel-order.adoc
│   └── pay-order.adoc
└── profiles/
    ├── orders-alps.json
    └── customers-alps.json
```

The overview introduces the base entry point, media types, authentication, and how clients discover links. Resource pages describe representations and relations. Workflow pages explain sequences of business transitions. ALPS profiles or schemas can be published separately and linked from their corresponding resources.

There is no need to duplicate common relations on every page. Define `self`, `profile`, and `curies` once in the overview, then use shared snippets or ignore them in individual endpoint docs.

## 17. Workflow for Documenting a Hypermedia Flow

Example order payment workflow:

1. The client follows `orders` from the API root and retrieves the collection.
2. The client follows `self` on an order item.
3. The representation advertises the `payment` relation when the order requires payment.
4. An affordance or HAL-FORMS template describes `POST`, target, content type, and inputs.
5. The client submits the request and receives an updated representation.
6. The new representation may advertise `receipt` and omit `payment`.

Workflow documentation should spell out each step, the relation to follow, pre/post states, inputs, and potential errors. REST Docs tests each step to ensure actual links and payloads match the snippets.

Example workflow table:

| Step | Resource / Relation | Condition | Outcome |
|---|---|---|---|
| 1 | API root → `orders` | Client is authenticated | Orders collection URI. |
| 2 | Order item → `payment` | Order is in `AWAITING_PAYMENT` state | Payment entry point. |
| 3 | `POST` affordance | Client has payment permission | Request creating a transaction. |
| 4 | Payment response → `receipt` | Payment succeeded | Link to the receipt. |

Clients do not need to rely on fixed paths for each step. Documentation uses relations and semantics to explain the flow, while runtime responses provide actual `href` values and affordances.

## 18. Common Mistakes When Documenting Hypermedia

| Mistake | Consequence | Fix |
|---|---|---|
| Publishing only JSON samples without explaining relations | Clients see URLs but do not know semantics. | Document each relation and its presence conditions. |
| Treating `_links` as complete human documentation | Missing methods, payloads, errors, and security rules. | Combine ALPS, HAL-FORMS, and developer guides. |
| Treating ALPS as JSON Schema | Clients expect validation rules profiles do not provide. | Use ALPS for semantics; document schemas/constraints separately. |
| Assuming links are always present | Clients fail when state or permissions change. | Document conditions clearly and test each state. |
| Using `relaxedLinks` for every snippet | New links slip through undocumented. | Prefer strict `links()` for core contracts. |
| Failing to mark optional links | Tests fail when links are legitimately absent by state. | Use `.optional()` and test distinct states separately. |
| Documenting hardcoded URLs | Clients couple to internal routes. | Document relations and instruct clients to follow `href`. |
| Not testing actual links | Documentation drifts out of sync with responses. | Generate snippets from HTTP tests. |
| Confusing affordances with authorization | Clients assume having a link guarantees permission. | Always enforce permissions on the server per request. |
| Failing to document deprecation | Clients have no migration path. | Provide a deprecation URI and migration guide. |

## 19. Workflow for Building Hypermedia API Documentation

1. Identify the resources, representations, and media types exposed by the API.
2. List standard and extension relations; define stable semantics for each.
3. Record presence conditions for every link by state and permission.
4. Use HAL for links, ALPS for profile semantics, and HAL-FORMS/affordances where operations need descriptions.
5. Write human-focused guides covering inputs, outputs, errors, authentication, and retries.
6. Use Spring REST Docs to document links and payloads from HTTP tests.
7. Use strict link snippets to catch undocumented or missing relations.
8. Test multiple resource states, including optional links and rejected operations.
9. Include generated snippets into consolidated docs and verify the build produces them.
10. Maintain profiles, deprecation notices, and migration guides as the contract evolves.

Good hypermedia API documentation pairs the runtime discoverability of responses with clear explanations for developers. Relations tell clients where to go, affordances tell them what they can do, profiles describe semantics, and test-generated documentation keeps explanations aligned with the live API.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – ALPS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.alps)
- [Spring Data REST – Metadata and ALPS](https://docs.spring.io/spring-data/rest/reference/metadata.html)
- [Spring REST Docs – Hypermedia](https://docs.spring.io/spring-restdocs/reference/documenting-your-api/hypermedia.html)
- [Spring REST Docs – API documentation](https://docs.spring.io/spring-restdocs/reference/)
- [RFC 6906 – The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906)
- [ALPS – Application-Level Profile Semantics](https://alps.io/)
