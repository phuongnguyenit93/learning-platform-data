# Resource Documentation

In a HATEOAS API, a resource is described by its representation, data attributes, and the links that allow clients to discover related resources or perform transitions. Resource documentation should help integrators understand what the resource represents, how to find it, what the fields mean, and what clients can do with the representation they receive.

Spring HATEOAS provides `RepresentationModel`, `EntityModel`, `CollectionModel`, links, and affordances to build representations. Spring REST Docs can generate documentation from actual HTTP tests, including snippets for links, fields, parameters, headers, and requests/responses. Combining both tools helps ensure the documentation page accurately describes the contract emitted by the server.

This lesson belongs to the **HATEOAS Documentation** chapter in the **SPRING_HATEOAS** module, focusing on how to write documentation for a resource: identity and entry-point URIs, media types, representation structure, field semantics, relations, affordances, association/embedded resources, requests and responses, and how to generate snippets with Spring REST Docs.

After this lesson, you will be able to:

- Identify the information that must be present on a resource documentation page.
- Describe representations and fields by semantics rather than mere attribute names.
- Document relations, appearance conditions, and link targets.
- Distinguish association links from embedded resources.
- Describe affordances, methods, inputs, outputs, and execution conditions.
- Use Spring REST Docs to generate link and field snippets from MockMvc tests.
- Organize documentation for item resources, collection resources, and write operations.
- Keep examples, media types, status codes, and documentation synchronized with the API.

## 1. What must a resource documentation page answer?

Resource documentation should tell readers how to discover, read, and interact with a resource without guessing from URLs or Java class names.

| Section | Question to answer |
|---|---|
| Purpose | Which business concept does the resource represent? |
| Entry point | From which API root or relation does the client find the resource? |
| Media type | Does the server return HAL, HAL-FORMS, or another representation? |
| Representation | Which fields appear, and what are their data types and meanings? |
| Links | Which relations are advertised and when does each relation appear? |
| Affordances | Which actions can be performed, with which method and input? |
| Associations | Which resources does it link to; is a link or an embedded representation used? |
| HTTP contract | What are the status codes, headers, request body, and response body? |
| Security | Which authentication, authority, or resource permissions are required? |
| Evolution | Which fields/links are stable, deprecated, or described by a profile? |

For example, the `Order` documentation page should not merely state that the endpoint is `GET /orders/{id}`. Clients need to know how to find the `orders` link from the API root, follow `self` to an item, use `customer` to open the customer, and only display the `cancel` action when the server advertises that relation.

## 2. Describing the resource in business language

Open the page with the purpose and boundaries of the resource. Avoid starting with controller, repository, or entity names because those are implementation details.

Example:

> **Order** represents a purchase request accepted by the system. The resource describes processing status, total amount, and links to the customer, payment, and shipping. Clients discover the next operation via the relations advertised by the server according to the current state.

The introduction should clearly state:

- Who or which system owns the resource lifecycle.
- Whether the resource has a stable identifier or exists only within a workflow.
- Relationships with other resources.
- Important business states.
- What clients should not infer from the representation.

Do not describe semantics by copying entity comments. For example, the `status` field should explain business values and possible transitions, rather than just writing "status of the order".

## 3. Documenting how to discover the resource

A HATEOAS API should provide an entry point where clients start navigating. The documentation page may indicate the root URI used in example environments, but must emphasize that clients should follow link relations from responses.

API root example:

```http
GET /api HTTP/1.1
Accept: application/hal+json
```

```json
{
  "_links": {
    "self": { "href": "/api" },
    "orders": { "href": "/api/orders" },
    "customers": { "href": "/api/customers" }
  }
}
```

From there, the client follows the `orders` relation to fetch the collection, then follows the `self` relation of an item to get its details. In the documentation, state clearly that the base URL is only an example and clients should not assemble `/api/orders/{id}` from a guessed URL convention.

If the API has multiple entry points per tenant or version, describe how clients obtain the appropriate entry point and how to determine supported profiles or media types.

## 4. Describing media types and representations

A resource can have multiple representations. Documentation needs to clearly state which media types the endpoint supports and what content is represented in each type.

| Media type | Purpose | Notable content |
|---|---|---|
| `application/hal+json` | JSON resource with HAL links | `_links`, `_embedded`, and data fields. |
| `application/prs.hal-forms+json` | HAL with form templates | `_links` and `_templates` describing actions and inputs. |
| `application/problem+json` | Error payload per RFC 9457 | `type`, `title`, `status`, `detail`, `instance`, and extension fields. |
| `application/json` | JSON without required hypermedia structure | Only use if the API publishes this representation as part of the contract. |

Request example:

```http
GET /api/orders/42 HTTP/1.1
Accept: application/hal+json
```

Documentation should distinguish request `Accept` from response `Content-Type`. If the server supports multiple representations, specify how content negotiation works and which media type the client should send.

Do not mix error representations into successful HAL examples. When a request fails, the response may use `application/problem+json`; the client needs to select a parser based on the actual `Content-Type`.

## 5. Describing representation structure

Item resource `Order` example:

```json
{
  "id": 42,
  "orderNumber": "ORD-2026-0042",
  "status": "PENDING",
  "total": {
    "amount": 125000,
    "currency": "VND"
  },
  "createdAt": "2026-11-26T08:30:00Z",
  "_links": {
    "self": { "href": "/api/orders/42" },
    "customer": { "href": "/api/customers/7" },
    "cancel": { "href": "/api/orders/42/cancellation" }
  }
}
```

Do not just provide sample JSON. Follow the example with a field description table:

| Field | Type | Meaning | Notes |
|---|---|---|---|
| `id` | Integer | Internal identifier of the order | Only use for display or correlation if the contract allows. |
| `orderNumber` | String | Order code displayed to users | Not necessarily the resource URI. |
| `status` | String | Current business status | Example values: `PENDING`, `PAID`, `SHIPPED`, `CANCELLED`. |
| `total.amount` | Number | Monetary amount in the smallest unit or published currency convention | Specify scale rules clearly. |
| `total.currency` | String | Currency code | For example, ISO 4217 code `VND`. |
| `createdAt` | String/date-time | Timestamp when the order was created | ISO 8601, UTC in the example. |

For each field, specify type, meaning, format, nullability, requiredness, and appearance conditions. If a field can be absent, distinguish "omitted" from "sent as `null`"; the two cases can carry different semantics.

## 6. Describing mutable or read-only fields

Not every field appearing in a response can be sent in a request. For example, `id`, `createdAt`, and `status` may be read-only; clients must not update them directly via the order creation payload.

It should be explicitly stated:

- `read-only`: managed by the server; clients do not send it when creating/updating.
- `write-only`: sent by the client but not returned by the server, such as secrets or credentials if the API has a valid reason to accept them.
- `required`: mandatory in a specific request, not necessarily mandatory in every representation.
- `nullable`: the field can hold a JSON `null` value.
- `optional`: the field may be omitted.
- `deprecated`: the field is still supported during a transition period.

Request table example:

| Field | Required | Read-only | Rules |
|---|---:|---:|---|
| `customerId` | Yes | No | The customer must exist and the caller must have permission to place orders for that customer. |
| `items` | Yes | No | At least one line item; each line has a valid product and quantity. |
| `status` | Not accepted | Yes | The server initializes the status according to the workflow. |
| `createdAt` | Not accepted | Yes | The server records the creation timestamp. |

Avoid using a single shared field table for both request and response if the rules differ. Separate request fields and response fields so clients know what data can be sent and what data is read-only.

## 7. Documenting relations in `_links`

A relation is the semantic name clients use to look up a link. Documentation should explain the meaning of the relation and the condition under which the server advertises it.

Example links table for `Order`:

| Relation | Meaning | Appearance condition | Usage |
|---|---|---|---|
| `self` | URI of the current order | Present on item resource | GET the latest representation. |
| `customer` | Related customer | When the order has a customer | Follow the link to read the customer resource. |
| `cancel` | Entry point for cancellation request | Order is still cancellable and principal has sufficient permissions | Send a request according to the advertised affordance. |
| `payment` | Entry point for payment | Order is awaiting payment | Initiate the payment workflow. |
| `receipt` | Payment receipt | After payment succeeds | Follow the link to read the receipt. |

For extension relations, record the identifying URI or CURIE prefix and where semantics are described. Do not invent relations based on controller names or internal role names.

Do not only list sample `href` values. URIs can change depending on context path, gateway, or deployment. Clients must use the `href` sent by the server and locate it using the documented relation.

## 8. Documenting conditional links

A relation may appear or disappear depending on state, ownership, or permissions. The resource page should describe the conditions so clients understand why an action link is absent from a response.

Example:

| Status | Relations that may appear |
|---|---|
| `PENDING` | `self`, `customer`, `cancel`, `payment` |
| `PAID` | `self`, `customer`, `receipt` |
| `SHIPPED` | `self`, `customer`, `tracking` |
| `CANCELLED` | `self`, `customer` |

Permission conditions can change links even when the state is identical. For instance, `cancel` only appears when the principal has the authority and permission on the order. State clearly that an absent link may be due to state, permissions, associations, or other policies.

A link is not a guarantee that the operation will succeed. The resource may change between the time the client reads the link and sends the request; the endpoint must still re-validate state and permissions.

## 9. Documenting affordances and actions

A basic HAL link provides the relation and target URI. Affordances add operation descriptions, such as the HTTP method, input, and output. If the API uses HAL-FORMS, form templates can be represented inside `_templates`.

For each action, documentation should specify:

- Relation or template name.
- HTTP method and target advertised by the server.
- Request media type and input schema.
- Required and optional fields and validation constraints.
- Response media type, status, and post-operation representation.
- Conditions for the action to appear.
- Business errors and how clients handle them.

Example `cancel` action:

```json
{
  "_templates": {
    "cancel": {
      "title": "Cancel order",
      "method": "POST",
      "target": "/api/orders/42/cancellation",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "type": "text",
          "required": true,
          "maxLength": 500
        }
      ]
    }
  }
}
```

Documentation should explain what `reason` means and why it is required. Do not require clients to assemble targets themselves or infer methods from relation names if affordances already advertise the method.

## 10. Association links and embedded resources

An association can be represented by a link or an embedded representation. These two approaches have different meanings:

| Representation style | Meaning | When appropriate |
|---|---|---|
| Link relation | Gives the client a URI to discover the related resource when needed | Resource is large, independent, can be fetched separately, or requires separate permissions. |
| Embedded resource | Includes the related resource's representation in the current response | Small data, frequently needed together, and beneficial to reduce round trips. |

Link association example:

```json
{
  "id": 42,
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" }
  }
}
```

Embedded association example:

```json
{
  "id": 42,
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "Lan Nguyen",
      "_links": {
        "self": { "href": "/customers/7" }
      }
    }
  },
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" }
  }
}
```

Documentation must clarify whether an association can be embedded, the relation name in `_embedded`, which fields are abridged, and whether the embedded resource's `self` link is advertised. Do not assume every association is always embedded; the server may vary the representation based on media type, projection, or configuration.

## 11. Documenting collection resources

A collection resource usually has `_embedded` containing items, along with navigation links such as `self`, `next`, `prev`, `first`, `last`, or search links. Collection documentation should explain:

- The relation used to find the collection from the API root.
- Which item type the relation inside `_embedded` represents.
- Filter, sort, and page/size query parameters.
- Which pagination links may appear or be absent.
- Whether each embedded item's representation matches the standalone item resource.
- Total element count and page metadata if published by the API.

Example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "_links": {
          "self": { "href": "/api/orders/42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders?page=0&size=20" },
    "next": { "href": "/api/orders?page=1&size=20" },
    "profile": { "href": "/profiles/orders" }
  },
  "page": {
    "size": 20,
    "totalElements": 57,
    "totalPages": 3,
    "number": 0
  }
}
```

Describe that `next` only appears when there is a next page; `prev` may be absent on the first page. Clients should follow pagination links rather than incrementing page numbers manually if the API already advertises those links.

## 12. Documenting requests and responses per operation

Each operation of a resource should have its own dedicated section:

| Operation | Required documentation |
|---|---|
| Read item | Path parameters, Accept, status, Content-Type, response fields, and links. |
| Read collection | Query parameters, filter/sort, pagination links, embedded item fields. |
| Create resource | Request fields, validation, status `201`, `Location` or `self` link, returned representation. |
| Update | Method, request fields, concurrency headers if any, response or `204`. |
| Delete/transition | Conditions, affordance, request body, status, and new state. |

Order creation example:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": 7,
  "items": [
    { "productId": 15, "quantity": 2 }
  ]
}
```

Successful response:

```http
HTTP/1.1 201 Created
Location: /api/orders/42
Content-Type: application/hal+json
```

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "/api/orders/42" },
    "customer": { "href": "/api/customers/7" },
    "cancel": { "href": "/api/orders/42/cancellation" }
  }
}
```

State clearly that `Location` and the `self` relation both point to the newly created resource per the contract. If the server does not return a body or does not support `Location`, documentation must describe actual behavior instead of making assumptions.

## 13. Using Spring REST Docs to build resource pages

Spring REST Docs generates snippets from real executed tests. With MockMvc, you can combine:

- `pathParameters(...)` for URI template variables.
- `queryParameters(...)` for query strings.
- `requestFields(...)` for JSON request bodies.
- `responseFields(...)` for response bodies.
- `links(...)` for relations in hypermedia responses.
- `requestHeaders(...)` and `responseHeaders(...)` for headers.
- `document(...)` to name the snippet directory.

In the test module, add `spring-restdocs-mockmvc` with a version aligned with the project's Spring REST Docs version. With Spring Boot dependency management, let the BOM manage the version if the starter/dependency management already includes it.

## 14. Generating link and response field snippets

Example test documenting an item resource:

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
import static org.springframework.restdocs.payload.PayloadDocumentation.responseFields;
import static org.springframework.restdocs.payload.PayloadDocumentation.fieldWithPath;
import static org.springframework.restdocs.payload.PayloadDocumentation.subsectionWithPath;
import static org.springframework.restdocs.mockmvc.MockMvcRestDocumentation.document;
import static org.springframework.restdocs.mockmvc.RestDocumentationRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@AutoConfigureRestDocs
class OrderResourceDocumentationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void documentsOrderResource() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", 42)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andDo(document("orders/get-order",
                        links(
                                linkWithRel("self").description("Current order"),
                                linkWithRel("customer").description("Customer of the order"),
                                linkWithRel("cancel").description("Order cancellation request").optional()
                        ),
                        responseFields(
                                fieldWithPath("id").description("Order identifier"),
                                fieldWithPath("orderNumber").description("Display order code"),
                                fieldWithPath("status").description("Business status"),
                                fieldWithPath("total.amount").description("Order monetary amount"),
                                fieldWithPath("total.currency").description("ISO 4217 currency code"),
                                fieldWithPath("createdAt").description("Order creation timestamp in ISO 8601"),
                                subsectionWithPath("_links").ignored()
                        )));
    }
}
```

`links(...)` is strict by default: relations in the response must be documented, and required descriptors must also appear. `cancel` is marked `.optional()` because the link depends on state or permissions. `_links` is excluded from `responseFields` because relations already have a dedicated `links.adoc` snippet.

The test assumes the actual response has the fields shown in the example and link relations matching the fixture. If the response adds a field, strict `responseFields(...)` will report a missing descriptor; document the new field or deliberately use `relaxedResponseFields(...)` when you only want to describe a subset.

## 15. Strict and relaxed field descriptors

Spring REST Docs offers two commonly used approaches:

| API | Behavior | Appropriate when |
|---|---|---|
| `responseFields(...)` | Verifies descriptors cover fields in the payload and required fields exist | You want documentation to reflect the complete response contract. |
| `relaxedResponseFields(...)` | Allows undocumented fields to appear in the payload | The snippet intentionally focuses on only part of the response. |
| `requestFields(...)` | Documents and validates the request payload | You want to detect new request fields or missing descriptors. |
| `relaxedRequestFields(...)` | Allows the request payload to contain fields outside the snippet | Documenting a partial payload or abbreviated example. |

Do not use relaxed descriptors everywhere just to avoid test failures. If the API adds a public field, strict tests force maintainers to decide whether that field needs documentation.

If `_embedded` contains multiple resource types, document the embedded section separately instead of ignoring the entire body. You can use `subsectionWithPath(...)` to describe top-level structure and `beneathPath(...).withSubsectionId(...)` to generate a dedicated field snippet for a portion of the payload.

## 16. Documenting embedded resources separately

When a collection response contains embedded items, the `_embedded` section can be large. Splitting snippets prevents the collection page from mixing pagination metadata with item fields.

Example of extracting a subsection:

```java
import static org.springframework.restdocs.payload.PayloadDocumentation.beneathPath;
import static org.springframework.restdocs.payload.PayloadDocumentation.responseFields;
import static org.springframework.restdocs.payload.PayloadDocumentation.fieldWithPath;

responseFields(
        beneathPath("_embedded.orders").withSubsectionId("orders"),
        fieldWithPath("[].id").description("Order identifier"),
        fieldWithPath("[].status").description("Order status")
)
```

Path extractors and field paths depend on the serialized JSON shape. With an actual collection response, inspect the generated snippet to confirm the array path; if the extractor returns a single sample item instead of an array, use descriptors matching the extracted subsection. Do not write documentation based on an assumed JSONPath without running tests.

Another option is to describe `_embedded.orders` as a subsection and write a separate test for the standalone item resource. In that case, clearly state how the embedded representation's fields/links differ from the full item resource.

## 17. Documenting request fields and query parameters

For resource creation operations, use `requestFields(...)` to document input fields, required/optional status, and validation:

```java
import static org.springframework.restdocs.payload.PayloadDocumentation.fieldWithPath;
import static org.springframework.restdocs.payload.PayloadDocumentation.requestFields;

requestFields(
        fieldWithPath("customerId").description("Identifier of the customer placing the order"),
        fieldWithPath("items[].productId").description("Product identifier"),
        fieldWithPath("items[].quantity").description("Quantity, minimum is 1")
)
```

If the endpoint supports filtering or pagination, document the query parameters:

```java
import static org.springframework.restdocs.request.RequestDocumentation.parameterWithName;
import static org.springframework.restdocs.request.RequestDocumentation.queryParameters;

queryParameters(
        parameterWithName("status").optional().description("Filter by order status"),
        parameterWithName("page").optional().description("Page number, starting from 0"),
        parameterWithName("size").optional().description("Maximum number of items per page")
)
```

With nested request fields, descriptor paths must match the actual JSON payload. If a field may be absent, mark it `.optional()`; if a field is always present but may be `null`, explicitly describe nullability in the documentation text because optional and nullable are not synonymous.

## 18. Documenting headers and status codes

Headers can be an important part of the resource contract:

- `Accept`: representation the client wishes to receive.
- `Content-Type`: media type of the request body.
- `Location`: URI of the newly created resource.
- `ETag` and `Last-Modified`: validators for caching or concurrency.
- `If-Match`/`If-None-Match`: conditional requests.
- `Cache-Control`: caching policy.

Spring REST Docs supports snippets for request/response headers and status codes. For example, a resource creation response should record `201 Created`, `Location`, and `Content-Type`; an update operation may return `200`, `204`, or a new representation depending on the contract.

Do not document status codes based on generic conventions if the actual endpoint returns a different status. Use tests to capture the real response, then explain why that status was chosen.

## 19. Documenting resource errors

The resource page should link to the error contract section relevant to each operation. For example:

| Status | Scenario | Problem type or error code |
|---|---|---|
| `400` | Invalid request body or field | `validation-error` |
| `401` | Unauthenticated | `authentication-required` |
| `403` | Insufficient permissions to read or perform action | `access-denied` |
| `404` | Resource does not exist or cannot be disclosed | `order-not-found` |
| `409` | Current state does not allow transition | `order-cannot-be-cancelled` |
| `412` | Conditional request not satisfied | `precondition-failed` |

If the API uses RFC 9457, record the `application/problem+json` media type, `type` URI, and extension fields that clients can use. Do not mix error fields into the response fields table of the HAL success representation.

## 20. Documenting resource security and permissions

Resource documentation should describe access requirements at a level useful to clients:

- Whether the resource is public or requires authentication.
- Roles/authorities required for operations if the API publishes that policy.
- Which links may be absent based on permissions or ownership.
- Status returned when a direct request is denied.
- Whether the resource is hidden with `404` in certain contexts.

Do not treat an absent link as an authorization mechanism. Clients can call known URIs; the server must still check permissions at the endpoint. Documentation should clarify that links only reflect affordances advertised in the current representation.

## 21. Organizing resource documentation pages with AsciiDoc

Spring REST Docs generates snippets, while AsciiDoc can assemble them into a complete documentation page. Example:

```adoc
= Order resource

== Purpose

Order represents an accepted purchase request.

== Representation

include::{snippets}/orders/get-order/http-request.adoc[]
include::{snippets}/orders/get-order/http-response.adoc[]
include::{snippets}/orders/get-order/response-fields.adoc[]
include::{snippets}/orders/get-order/links.adoc[]

== Reading the collection

include::{snippets}/orders/list/http-request.adoc[]
include::{snippets}/orders/list/query-parameters.adoc[]
include::{snippets}/orders/list/links.adoc[]

== Creating an order

include::{snippets}/orders/create/http-request.adoc[]
include::{snippets}/orders/create/request-fields.adoc[]
include::{snippets}/orders/create/http-response.adoc[]
```

The snippet directory name comes from the identifier passed to `document(...)`. Maintain a stable naming convention so documentation pages remain easy to maintain as endpoints grow.

## 22. Structuring resource pages consistently

For APIs with many resources, each page should follow the same section order:

1. Purpose and resource lifecycle.
2. Entry point and discovery method.
3. Media types and sample representations.
4. Response fields table.
5. Relations and appearance conditions.
6. Embedded/association behavior.
7. Affordances and operations.
8. Request fields, query parameters, and headers.
9. Status codes and error types.
10. Authentication, authorization, and caching.
11. Version/profile and deprecations if applicable.

You do not need to repeat all shared documentation on every page. You can create an overview page for media types, relation conventions, error formats, and authentication; resource pages simply link to the shared sections and describe resource-specific details.

## 23. Controlling documentation changes with strict snippets

Spring REST Docs strict descriptors help detect when a response or request changes:

- A new field appears without a descriptor.
- A documented field no longer appears.
- A new relation is not yet documented.
- A required relation is missing in a test scenario.
- Query parameters or request fields change.

For links that only appear in certain states, use `.optional()` and write separate tests for each state. For optional fields, descriptors also need `.optional()`. Only use relaxed snippets when intentionally documenting a subset of the contract.

Include the documentation build step in CI so snippet generation tests fail if the contract drifts. After snippets are generated successfully, assemble AsciiDoc and publish the artifact per project workflow. Building snippets alone does not guarantee the final page includes everything properly; verify the aggregated documentation build.

## 24. Common mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Only listing endpoint URLs | Clients depend on routes and struggle to discover resources. | Document entry points and relations to follow. |
| Only listing field names | Readers do not understand semantics, formats, or nullability. | Describe types, meanings, required/optional status, and examples. |
| Using one table for both request and response | Clients may send read-only fields or omit required fields. | Separate request fields and response fields. |
| Not documenting relation conditions | Clients do not understand why an action link is absent. | Document state, role, ownership, and association conditions. |
| Confusing association links with embedded resources | Clients expect data to always be inline in the body. | Clearly describe links, `_embedded`, and the representation of each type. |
| Ignoring `_links` in field docs without a link snippet | Relations remain unexplained. | Use `links(...)` to generate `links.adoc`. |
| Using relaxed descriptors for every test | New fields/links can slip through undocumented. | Prefer strict descriptors for the main contract. |
| Writing examples that do not match real responses | Integrators use incorrect payloads. | Generate snippets from HTTP tests and review examples. |
| Not documenting media types | Clients choose the wrong parser. | Document Accept and Content-Type. |
| Treating affordances as guarantees of success | Clients fail to handle state races or authorization failures. | Document conditions and errors; the server re-checks at execution time. |

## 25. Workflow for documenting a resource

1. Identify business purpose, identity, and resource lifecycle.
2. Identify entry points, media types, and how clients discover the resource.
3. Capture real representations via HTTP tests.
4. Describe each field: type, semantics, format, required, nullable, read-only, and deprecated.
5. List relations, URI semantics, and appearance conditions.
6. Describe associations as links or embedded resources.
7. List affordances, methods, inputs, outputs, and execution conditions.
8. Document request/response fields, query parameters, headers, and status codes.
9. Generate snippets with Spring REST Docs from MockMvc/WebTestClient tests.
10. Use strict descriptors to detect undocumented contract changes.
11. Assemble snippets into resource pages and verify the documentation builds successfully.
12. Update profiles, error docs, and migration notes when semantics change.

Good resource documentation gives clients a map for discovering and using the resource: fields explain the data, relations point to resources or actions, affordances describe how to interact, and the HTTP contract specifies actual requests and responses. When documentation is generated and verified from tests, it can evolve alongside the API while preserving clear semantics for integrators.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring REST Docs – Documenting Your API](https://docs.spring.io/spring-restdocs/reference/)
- [Spring REST Docs – Hypermedia](https://docs.spring.io/spring-restdocs/reference/documenting-your-api/hypermedia.html)
- [Spring REST Docs – Request and Response Fields](https://docs.spring.io/spring-restdocs/reference/documenting-your-api/request-response-payloads.html)
- [HAL – JSON Hypertext Application Language](https://stateless.group/hal_specification.html)
