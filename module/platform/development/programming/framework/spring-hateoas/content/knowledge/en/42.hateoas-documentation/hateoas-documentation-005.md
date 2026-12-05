# Response Examples in Spring HATEOAS Documentation

Response examples are the core of hypermedia API documentation. They show clients which media type the server actually returns, where the payload lives, which relations are advertised, and how the representation changes by page, state, or access permissions. A static JSON example without request context is rarely enough: readers need to know the request headers, HTTP status, Content-Type, and conditions that produced that response.

With Spring HATEOAS, representations can vary by business state, user permissions, media type, and current data. Therefore, a set of examples should cover single resources, collections, pagination, URI templates, embedded resources, action affordances, and error responses. Each example must clarify relation semantics, distinguish required links from optional links, and indicate what clients can do next. This lesson guides you through designing, annotating, organizing, and testing those response examples, while combining a relation catalog and OpenAPI to keep documentation consistent.

## 1. Selecting a representative set of response examples

Do not show a single success response and treat it as complete documentation. Choose a set of examples representing the API's important branches:

| Response example | What to illustrate |
| --- | --- |
| Entry point | Root relations for clients to begin traversal. |
| Single resource | Payload, self link, and association links. |
| Collection | Embedded relation name, item links, and collection links. |
| First/middle/last page | Page metadata and appearance conditions for next/prev. |
| Search template | URI template variables, defaults, and expansion. |
| Available/unavailable action | Affordances appearing or disappearing based on permissions and state. |
| Error response | HTTP status, Problem Details, error codes, and help links. |
| Representation by media type | Differences across HAL, HAL-FORMS, and Problem Details if supported by the API. |

For each example, clearly state the minimal request that produces it, Accept header, HTTP status, Content-Type, response body, and assumed data/conditions. If a link only appears for the owner or when an order is PENDING, state that condition right next to the example. Otherwise, readers may mistake an optional link for an always-present part of the schema.

Examples in this lesson use illustrative data to explain structure. When applying them to a real API, replace them with responses captured from integration tests or a sample environment, and strip tokens, PII, and internal details before publishing.

Good documentation also helps readers answer: where the API entry point is; which relation clients use to locate resources; whether data sits in the payload, _embedded, or a link; which method/input an action uses; and how clients handle a missing link or affordance.

## 2. Starting from the entry point and client journey

Documentation should identify a stable entry point. Clients start there, read the advertised relations, and follow the hrefs returned by the server. Example:

~~~http
GET /api
Accept: application/hal+json
~~~

Response:

~~~json
{
  "_links": {
    "self": { "href": "/api" },
    "orders": { "href": "/api/orders" },
    "profile": { "href": "/api/profile" }
  }
}
~~~

Documentation should explain that orders leads to the order collection, profile leads to the profile/contract description if supported by the API, and self points to the current entry point. Clients should take hrefs from responses rather than concatenating /api/orders themselves.

A traversal diagram helps readers visualize the journey:

~~~mermaid
flowchart TD
    A[API entry point] -->|orders| B[Order collection]
    B -->|item self| C[Order detail]
    C -->|customer| D[Customer resource]
    C -->|cancel when eligible| E[Cancel action]
    B -->|next| F[Next page]
~~~

The diagram should describe relations and meanings, not just draw URLs. If a relation is optional, note its appearance condition directly on the diagram or in the relation catalog.

## 3. Building a relation catalog

A relation catalog is the authoritative directory of relations advertised by the API. It is one of the most important parts of hypermedia documentation because relation names form the vocabulary clients use to discover capabilities.

Example catalog:

| Relation | Kind | Meaning | Appearance condition |
| --- | --- | --- | --- |
| self | IANA | Current resource or representation. | Present on resources/collections per contract. |
| orders | Extension relation | Order collection for the current user. | When the user has permission to read orders. |
| customer | Extension relation | Customer associated with the order. | When the association exists and is accessible. |
| next | IANA | Next page in the collection. | When a subsequent page exists. |
| prev | IANA | Previous page in the collection. | When not on the first page. |
| cancel | Extension relation | Action to cancel the order. | When policy and business state allow. |
| help | IANA | Help documentation for the resource or action. | When corresponding help documentation exists. |

Each relation should have a complete description:

1. Relation name and relation URI if it is an extension.
2. Resource or representation where the relation appears.
3. Business meaning of the target.
4. Whether the relation is required or optional.
5. Conditions under which it appears or disappears.
6. Media types and methods clients can use with the target.
7. Compatibility changes and deprecation policy.

Do not reuse an old relation for a different meaning. If new semantics differ from published meaning, create a new relation and provide a migration plan.

## 4. Distinguishing IANA relations and extension relations

Relations registered with IANA have shared semantics, such as self, next, prev, first, last, collection, item, help, and describedby. When a registered relation fits the purpose, use it so clients can leverage a common vocabulary.

If the API needs custom relations such as cancel-order or approval-history, use extension relations. You can use absolute URIs controlled by the API:

~~~text
https://api.example.com/rels/cancel
https://api.example.com/rels/approval-history
~~~

Relation URIs prevent naming collisions and can point to documentation pages describing semantics. Documentation should state clearly that the relation is an extension and not require clients to understand every extension the server may add.

If using CURIEs in HAL to shorten extension relations, explain the prefix and how to expand the URI. Do not assume clients understand prefixes without reading the CURIE declaration in the response.

## 5. Documenting HAL structure

When the API returns HAL JSON, describe its components:

| Component | Role |
| --- | --- |
| Payload fields | Primary data of the resource. |
| _links | Link relations and hrefs for navigation. |
| _embedded | Representations embedded under relations. |
| page | Pagination metadata when the response is a paged model. |

Single resource example:

~~~http
GET /api/orders/o-42
Accept: application/hal+json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "o-42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": { "href": "/api/orders/o-42" },
    "customer": { "href": "/api/orders/o-42/customer" },
    "cancel": { "href": "/api/orders/o-42/cancel" }
  }
}
~~~

Note right below the example that cancel only appears when policy allows. Customer is an association link; the response does not yet include customer data. If the documentation includes an example for an unauthorized caller, place it beside this example to show that the cancel relation is absent from their representation.

Collection example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": { "href": "/api/orders/o-42" },
          "customer": { "href": "/api/orders/o-42/customer" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders?page=0&size=20" },
    "next": { "href": "/api/orders?page=1&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 45,
    "totalPages": 3,
    "number": 0
  }
}
~~~

Documentation must state clearly that orders is the collection relation, customer is an association link on each item, and next is a collection-level pagination relation. If the customer association were embedded, it would appear under the item's _embedded; do not describe an association link as if the payload already contained the customer.

## 6. Describing HAL link attributes

A HAL link can contain multiple attributes besides href. Documentation should describe the attributes the API actually uses:

| Attribute | Meaning |
| --- | --- |
| href | URI or URI template of the target. |
| templated | Indicates that href is a URI template requiring expansion. |
| type | Media type hint for the target. |
| deprecation | URI explaining that the relation/link is deprecated. |
| name | Secondary name to distinguish links with the same relation when needed by the contract. |
| profile | Profile URI describing the target's semantics. |
| title | Human-readable label. |
| hreflang | Language of the target if advertised. |

Not every link needs every attribute. href is the core field; templated must be explained when the API uses URI templates. If deprecation is present, documentation should specify the replacement relation and expected removal timeline.

## 7. Documenting URI templates and parameters

A search link can advertise a URI template:

~~~json
{
  "_links": {
    "search": {
      "href": "/api/orders/search{?status,createdAfter,page,size,sort}",
      "templated": true,
      "title": "Search orders"
    }
  }
}
~~~

Documentation must explain each variable:

| Variable | Type | Default | Meaning |
| --- | --- | --- | --- |
| status | Enum | Unfiltered | Order status. |
| createdAfter | Date-time | Unfiltered | Only retrieve orders created after this timestamp. |
| page | Integer | 0 | Page index, starting from 0. |
| size | Integer | 20 | Maximum number of items per page. |
| sort | String | createdAt,desc | Sort field and direction. |

Clearly state value ranges, date-time formats, encoding rules, and behavior for invalid parameters. If the server enforces a maximum size, record the number and indicate whether the server clamps the value or returns an error.

Clients should expand templates using a URI Template library or supporting API client; do not build query strings via string concatenation. Documentation should include a post-expansion example request so readers can easily verify it.

## 8. Documenting embedded resources and associations

Distinguish three ways of representing relationships:

| Representation style | Example | Meaning |
| --- | --- | --- |
| Embedded resource | _embedded.customer | Customer payload is immediately present in the response. |
| Association link | _links.customer.href | Client receives a URI to fetch the customer. |
| Nested property | customer.name | Plain nested JSON, does not inherently carry a HAL relation. |

For each embedded relation, documentation should describe:

- Relation name in _embedded.
- Payload type and available fields.
- Links on embedded items, if any.
- Whether embedding always occurs or depends on projections/parameters.
- Limits on nesting depth and item count.
- Access permissions applying to embedded data.

If the API supports expansion via query parameters, only list the relations allowed for expansion. Do not document that clients can embed every association of a domain entity.

## 9. Documenting pagination, sorting, and filtering

For paged collections, describe:

- Relations self, first, prev, next, last and their appearance conditions.
- Whether page indexing starts at 0 or 1.
- Default page size and maximum page size.
- Metadata number, size, totalElements, totalPages.
- Supported sort fields, precedence, and default direction.
- Whether filters can be combined and how invalid values are handled.
- Whether query parameters are preserved in pagination links.

Example description: next only appears when another page exists; clients must follow the returned href. When changing sort or filter criteria, clients should start from the appropriate entry/search link instead of reusing an old next link.

Provide examples for different page positions:

| Position | Typically present links | Typically absent links |
| --- | --- | --- |
| First page with more pages | self, first, next, last | prev |
| Middle page | self, first, prev, next, last | No relation is omitted merely for being in the middle. |
| Last page | self, first, prev, last | next |
| Single-page collection | self, first, last depending on serializer generation | prev and next |

These are logical condition descriptions; concrete responses depend on the model and pagination configuration. Capture real examples from the API and do not force clients to assume every relation appears on every page.

If using Slice or cursor pagination without total counts, do not document totalElements or totalPages as if the server always provides them. Documentation must accurately reflect the metadata actually present.

## 10. Documenting affordances and HAL-FORMS

An ordinary HAL link only points to a target. It does not fully describe the HTTP method, request body, or fields a client must send. If the API uses affordances or HAL-FORMS, documentation must describe action metadata separately.

Example HAL-FORMS template:

~~~json
{
  "_templates": {
    "cancel": {
      "title": "Cancel order",
      "method": "POST",
      "target": "/api/orders/o-42/cancel",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "type": "text",
          "required": true
        }
      ]
    }
  }
}
~~~

Documentation must explain:

- Template name and the relation/action it represents.
- HTTP method and target URI.
- Request content type.
- Name, type, required/optional status, and validation of each property.
- Successful responses and possible errors.
- Conditions causing the template to appear or disappear.

Do not assume _templates.cancel is always present. If an action depends on permissions or state, documentation must make clear that clients should only treat the template as available when advertised in the current representation. The server must still check authorization when the request is sent.

## 11. Documenting link appearance conditions

Optional links should be described with clear rules. For example:

| Link | Condition |
| --- | --- |
| cancel | Order is in PENDING state and the user is the order owner or holds an appropriate administrative authority. |
| pay | Order requires payment and the user has payment permission. |
| refund | Order is paid, meets refund policy criteria, and the user has permission. |
| next | Collection has a subsequent page. |
| customer | Order has a customer association and the user is allowed to read the customer. |

Documentation does not need to expose every internal security policy detail. Say enough for consumers to understand that a link may be absent and that clients should not invent fallback URLs when a link is missing.

If an action does not appear, clients should display the status or hide the corresponding action. If a client sends a request directly, the server must still enforce authorization and validation.

## 12. Combining OpenAPI with hypermedia documentation

OpenAPI is useful for describing HTTP operations, parameters, request/response schemas, security schemes, and status codes. However, OpenAPI operation links declared in documentation do not replace runtime HAL links returned by the server.

Use the two documentation layers to complement each other:

| OpenAPI | Hypermedia guide/relation catalog |
| --- | --- |
| Operations, methods, and path templates. | Entry points and how clients discover relations. |
| Request parameters and schemas. | URI templates advertised in responses and variable semantics. |
| Response schemas and status codes. | HAL examples with _links, _embedded, and page metadata. |
| Security schemes. | Link/affordance appearance conditions by permission and state. |
| Statically described operation-level links. | Actual link targets returned by the server at runtime. |

OpenAPI can describe HAL response schemas using dedicated components, but do not merely declare Map<String, Object> for _links and assume the documentation has explained the relations. A relation catalog is still needed to describe the meaning of each relation.

## 13. OpenAPI example for HAL responses

The abbreviated example below describes an operation returning a HAL collection. Schemas can be expanded according to the API's actual fields:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders:
    get:
      summary: List orders
      description: >
        Returns an order collection. Follow the orders and pagination
        relations from the response instead of constructing page URLs.
      parameters:
        - name: page
          in: query
          schema:
            type: integer
            minimum: 0
            default: 0
        - name: size
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        "200":
          description: HAL order collection
          content:
            application/hal+json:
              schema:
                $ref: "#/components/schemas/OrderCollection"
components:
  schemas:
    HalLink:
      type: object
      required: [href]
      properties:
        href:
          type: string
          format: uri-reference
        templated:
          type: boolean
        title:
          type: string
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
        _links:
          type: object
          properties:
            self:
              $ref: "#/components/schemas/HalLink"
    OrderCollection:
      type: object
      properties:
        _embedded:
          type: object
          properties:
            orders:
              type: array
              items:
                $ref: "#/components/schemas/Order"
        _links:
          type: object
          properties:
            self:
              $ref: "#/components/schemas/HalLink"
            next:
              $ref: "#/components/schemas/HalLink"
        page:
          type: object
          properties:
            size:
              type: integer
            totalElements:
              type: integer
            totalPages:
              type: integer
            number:
              type: integer
~~~

This is an illustrative schema, not a complete HAL schema for every API. In real contracts, relations may be extensible, links may include additional attributes, and _embedded may contain multiple collections. Keep schemas aligned with actual responses and describe relation semantics in descriptions or the relation catalog.

## 14. Using OpenAPI annotations in Spring MVC

If a project uses springdoc-openapi, annotations can describe operations and response media types:

~~~java
@Operation(
        summary = "List orders",
        description = "Returns a HAL collection. Follow relations in _links."
)
@ApiResponse(
        responseCode = "200",
        description = "Order collection",
        content = @Content(
                mediaType = "application/hal+json",
                schema = @Schema(implementation = OrderCollectionDoc.class)
        )
)
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
PagedModel<EntityModel<OrderSummary>> list(Pageable pageable) {
    // Load page and assemble hypermedia representation.
}
~~~

OrderCollectionDoc in the example is a schema documentation DTO created to describe the JSON structure, not necessarily the controller's return type. Generic types and HAL wrappers may not be inferred as expected via reflection, so inspect the generated OpenAPI document rather than assuming annotations described it accurately.

Do not let schema documentation DTOs become a second source of business data. Generate schemas from actual models if tooling supports it well; if a separate documentation DTO is necessary, add contract tests to catch drift.

## 15. Documenting media types and profiles

Specify the media type for each response:

| Media type | Purpose |
| --- | --- |
| application/hal+json | HAL representation with links and embedded resources. |
| application/problem+json | Problem Details per RFC 9457. |
| application/json | Plain JSON if supported by the API. |
| application/prs.hal-forms+json | HAL-FORMS representation if the API advertises templates under this media type. |

Documentation should clearly indicate which Accept header clients should send and which Content-Type the server returns. If the API supports a profile URI, describe what semantics the profile adds and to what extent clients can rely on it.

Do not claim every response is HAL simply because the application uses Spring HATEOAS. Content negotiation and converters determine the actual representation. Provide sample requests/responses for each important media type.

## 16. Documenting error representations

Error documentation should state:

- HTTP status.
- Problem type URI.
- Application error code if any.
- Meaning and trigger conditions.
- Extension fields such as errors or JSON Pointer.
- help/describedby links if present.
- Client action to take and retry eligibility.

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Link: <https://docs.example.com/problems/order-already-shipped>; rel="describedby"

{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel a shipped order",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED",
  "detail": "The order has already been shipped."
}
~~~

Documentation should emphasize that clients use type or code for classification, not parsing title/detail. If errors include relations in HTTP Link headers, describe how to read the header; if the API uses a HAL error model, document the media type and _links separately.

## 17. Documenting security and access permissions

Distinguish:

- Authentication: how the client proves identity, e.g., bearer token.
- Authorization: how the server decides which resources the client can read or which actions it can perform.
- Link visibility: which relations/affordances the server advertises in the current representation.

Example documentation for the cancel relation:

> The cancel relation only appears when the current user has permission to cancel the order and the order state allows the operation. Absence of the relation means the client should not display the cancel action in the current representation. The server still authenticates and checks permissions upon receiving a direct request to the action URI.

Do not record sensitive security details such as internal role names, rule engine expressions, or tenant identifiers. Describe public behavior that consumers need to understand.

## 18. Documenting versioning and deprecation

Relations, fields, URI templates, and affordances can all become part of the contract clients depend on. Documentation must clearly state:

- Applicable API version or profile.
- Which relations/fields/actions were newly added.
- Which elements are deprecated and their recommended replacements.
- Support window for old elements if committed.
- Which changes break compatibility.
- Link or URI to migration documentation.

If a HAL link has a deprecation attribute, explain what information that URI points to. Do not remove an old relation immediately after adding a new one if clients using the old relation are still within the support window.

## 19. End-to-end example for a use case

An end-to-end example should contain requests, responses, and how the client continues. Example:

~~~http
GET /api
Accept: application/hal+json
~~~

The server returns the root containing the orders relation. The client extracts the href and calls:

~~~http
GET /api/orders?page=0&size=20
Accept: application/hal+json
~~~

The collection response contains embedded orders and a next link. The client selects the first item, reads _links.self.href, and follows it to open details. If the detail representation has a cancel relation, the client can display the action. When the user triggers it, the client reads the method/input from the affordance or action contract documentation and sends a request to the advertised target.

Documentation must cover the case where cancel is absent: the client does not display that action. If the request is rejected because state changed after the GET, the server returns Problem Details per contract and the client handles ORDER_ALREADY_SHIPPED.

This example connects entry point, relation catalog, embedded data, action discovery, and error contract into an executable flow.

## 20. How to organize a documentation suite

A documentation suite for a Spring HATEOAS API can be divided into:

| Document | Content |
| --- | --- |
| Getting started | Base URL, authentication, entry point, and media types. |
| Hypermedia guide | Traversal, links, embedded resources, and URI templates. |
| Relation catalog | List of relations, semantics, and appearance conditions. |
| Resource reference | Payload schemas and representations of each resource. |
| Action/affordance guide | Methods, inputs, outputs, and execution conditions. |
| Pagination guide | Page metadata, sorting, filtering, and next/prev traversal. |
| Error reference | Problem types, codes, statuses, and remediation links. |
| Security guide | Authentication, authorization, and link visibility. |
| Versioning/deprecation | Compatibility policy and migration. |
| OpenAPI document | Operations, schemas, parameters, and security schemes. |

You do not need to split every section into its own page if the API is small. What matters is that readers find information by their task and relations are defined once as a single source of truth.

## 21. Generating documentation from code while preserving semantics

Spring HATEOAS can generate links dynamically from controller mappings, but generating OpenAPI from controllers does not automatically explain relation meanings fully. Auto-generated documentation should be supplemented with explicitly managed metadata or a relation catalog.

Sources you can use include:

- Controller annotations for operations, methods, parameters, and statuses.
- DTO/schema annotations for payload fields.
- @Relation to keep item/collection relation names stable.
- Constants or a registry for extension relation URIs.
- HAL test fixtures to illustrate responses.
- Contract tests to verify advertised relations and schemas.

Avoid defining the same relation name in multiple places without checks. If an assembler uses the string cancel, an OpenAPI description uses cancel-order, and the relation catalog uses cancel, they can drift. You can create a constant for the relation in code and test that responses contain the exact documented relation.

## 22. Testing that documentation does not drift from implementation

Documentation should be tested as part of the contract:

1. Call endpoints in tests and verify media types.
2. Verify required relations appear.
3. Verify optional relations appear under the right conditions.
4. Follow key links to ensure targets work.
5. Compare payloads against OpenAPI schemas.
6. Verify relation names in _embedded do not change unexpectedly.
7. Verify URI template variables and pagination links.
8. Verify affordance methods/inputs if advertised by the API.
9. Verify Problem Details and help/describedby links.
10. Verify documentation examples still parse and do not contain outdated placeholder URLs.

Do not snapshot entire responses without normalizing hosts, IDs, or timestamps. Prefer semantic assertions: which relations are present, where hrefs point, which fields payloads contain, and what conditions govern actions.

## 23. Example testing the relation catalog with MockMvc

Suppose the API commits that collections always have self, have next when more pages exist, and items always have self. Tests can verify:

~~~java
mockMvc.perform(get("/api/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
~~~

For fixtures with more than one page, add an assertion for _links.next.href. For the last page, verify next does not exist. If the collection relation is part of the contract, the test must lock _embedded.orders specifically rather than just checking that _embedded exists.

## 24. Testing OpenAPI examples and schemas

A CI pipeline can:

- Parse OpenAPI YAML to catch syntax errors.
- Validate the document against the chosen OpenAPI version.
- Compare actual responses against schemas using an appropriate validator.
- Verify JSON examples are parseable.
- Run contract tests to verify relations and media types.

HAL schemas may use additional properties or extension relations because the relation set is extensible. Balance between a schema strict enough to catch payload bugs and flexible enough to allow new relations that clients do not understand.

If the schema declares a closed list of allowed relations, adding a new relation may be flagged as an error by validators even though hypermedia clients should ignore unknown relations. Explicitly decide whether the schema is strict or extensible and document that decision.

## 25. Common mistakes when writing HATEOAS documentation

**Listing only endpoints and paths.** Add entry points, a relation catalog, and traversal examples.

**Listing relations without describing semantics.** State what the target is, where it appears, and when it is present.

**Treating every link as required.** Distinguish required and optional relations, especially permission/state-dependent links.

**Confusing embedded resources with association links.** Describe the positions of _embedded and _links accurately.

**Documenting URI templates without variables or encoding.** List types, defaults, limits, and expansion examples.

**Using OpenAPI instead of a relation catalog.** OpenAPI describes operations/schemas; a relation catalog explains the runtime hypermedia vocabulary.

**Assuming affordances are always present.** Clearly state conditions and how clients handle missing actions.

**Not describing media types and Accept headers.** Provide sample requests/responses for HAL, Problem Details, and HAL-FORMS if supported.

**Hard-coding sample URLs as the contract.** Only use sample URLs for illustration; emphasize that clients follow actual hrefs from responses.

**Not testing documentation.** Include relations, schemas, and examples in CI to catch drift.

## 26. Hands-on exercise and completion criteria

Build documentation for an order management API:

1. Write Getting Started covering base URL, authentication, entry point, and media types.
2. Create a relation catalog for orders, self, customer, next, prev, cancel, and help.
3. Describe the HAL collection, item representation, and association links.
4. Write a URI template for search, explaining status/page/size/sort.
5. Describe page metadata and how to follow pagination links.
6. Document appearance conditions for cancel by permission and state.
7. If affordances/HAL-FORMS are present, describe method, target, content type, and properties.
8. Create an OpenAPI document for operations, request/response schemas, media types, and security.
9. Add Problem Details for ORDER_NOT_FOUND, ORDER_ALREADY_SHIPPED, and VALIDATION_FAILED errors.
10. Write at least one end-to-end traversal flow from entry point to action.
11. Write MockMvc contract tests for relations, embedded structure, and pagination.
12. Add OpenAPI/YAML example checks to CI and a deprecation review process.

You have mastered designing hypermedia API documentation when readers can start from the entry point, discover resources via relations, understand HAL structures and URI templates, know when affordances appear, handle errors per contract, and verify examples with tests. Good documentation describes stable API semantics and helps clients navigate via actual responses instead of depending on internal URL structures.

## Official references

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [IANA Link Relation Types](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
