# Verifying Documentation Matches the API

API documentation is only useful when it accurately describes the behavior clients actually receive. An OpenAPI page may list the right URL and schema while omitting the next link, the approve relation, or an affordance that only appears when an order is PENDING. Conversely, the runtime response may have renamed a field, changed a status code, or altered link appearance conditions while the documentation still shows old examples.

With Spring HATEOAS, verifying documentation must cover both the HTTP contract and the hypermedia contract. The HTTP contract describes methods, URIs, requests/responses, statuses, headers, media types, and security. The hypermedia contract describes relations, link targets, embedded resources, URI templates, pagination, and actions clients can discover from representations. Both parts must be verified against real responses and the API's navigation behavior.

## How can documentation drift from the API?

Contract drift commonly appears in several ways:

- A controller changes a path or HTTP method, but the documentation page is not updated.
- A DTO adds, removes, or changes a field's type while schemas and examples remain outdated.
- The API changes status codes or media types without updating documentation.
- An assembler adds a new relation, removes an old relation, or changes an href.
- An approve link only appears for a manager role, while documentation states it is always present.
- Pagination renames query parameters or drops filters when building next.
- Error responses switch to Problem Details, while documentation still shows old error JSON.
- Security rules change, while OpenAPI still marks the endpoint as public.
- A URI template is documented as a fixed URI, causing clients to append parameters incorrectly.

Not every difference is a bug. A relation may validly be absent when state or permissions disallow the action. Documentation must explain link appearance conditions, and tests must verify both the presence and absence of that relation.

## Distinguishing HTTP contract, OpenAPI, and hypermedia contract

Three layers of information are related but do not replace one another:

| Layer | Core content | How to verify |
| --- | --- | --- |
| HTTP contract | Path, method, parameters, headers, status, media type, schema, security | OpenAPI and HTTP integration tests. |
| Hypermedia contract | _links, _embedded, relations, hrefs, URI templates, pagination, affordances | Spring REST Docs link snippets and runtime traversal tests. |
| Business behavior | Business conditions causing links/actions to appear or disappear | Tests across states, principals, tenants, and permissions. |

OpenAPI is a format for describing HTTP APIs. It describes operations, parameters, request bodies, responses, schemas, and security. OpenAPI also has a Link Object to describe relationships between operations in documentation. That Link Object is an OpenAPI contract-level link; it is not automatically equivalent to dynamic relations inside HAL _links in responses.

HAL advertises link relations directly inside runtime representations. Clients can follow self, next, collection, or extension relations to discover subsequent resources. The set of relations may depend on state and authorization, so a static OpenAPI schema is usually not enough to prove every runtime link is right.

For affordances, clearly record the media type and serialization behavior. Basic HAL defines link structure; form/action metadata may be expressed via extensions such as HAL-FORMS or ALPS depending on configuration. Do not assume every affordance in the Spring HATEOAS model automatically appears in plain HAL JSON.

## Choosing a source of truth for documentation

A project can use code-first or contract-first:

- **Code-first:** controllers, DTOs, annotations, and tests are the implementation source; OpenAPI is generated from code using springdoc-openapi or an equivalent tool.
- **Contract-first:** OpenAPI or schemas are managed upfront; controllers and tests must implement the approved contract.
- **Test-generated documentation:** Spring REST Docs generates snippets from real requests/responses in tests. Tests fail when responses no longer match declared descriptors.

These approaches can be combined. For example, OpenAPI describes general operations and schemas; Spring REST Docs verifies HAL responses and link relations; integration tests check whether links appear according to permissions and state.

What matters is designating clearly which files or artifacts are the authoritative source. Avoid letting OpenAPI YAML, READMEs, wikis, and Postman examples be edited manually and independently without cross-checks.

## Using OpenAPI to describe the HTTP contract

With Spring MVC, springdoc-openapi can read mappings and annotations to generate an OpenAPI document. Commonly used annotations include:

- @Operation: describes the operation and endpoint purpose.
- @Parameter: describes path/query/header parameters.
- @ApiResponse and @ApiResponses: describe statuses and response contents.
- @Schema: describes fields, data types, formats, and examples.
- @SecurityRequirement: attaches security requirements to an operation or controller.

Example:

~~~java
import java.util.UUID;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderRepresentationService orderRepresentationService;

    OrderController(OrderRepresentationService orderRepresentationService) {
        this.orderRepresentationService = orderRepresentationService;
    }

    @Operation(
            operationId = "getOrder",
            summary = "Get order representation",
            description = "Returns the order along with available hypermedia links.")
    @ApiResponses({
            @ApiResponse(
                    responseCode = "200",
                    description = "Order found",
                    content = @Content(
                            mediaType = "application/hal+json",
                            schema = @Schema(implementation = OrderModel.class))),
            @ApiResponse(
                    responseCode = "404",
                    description = "Order not found"),
            @ApiResponse(
                    responseCode = "500",
                    description = "Server error")
    })
    @GetMapping(
            path = "/api/orders/{id}",
            produces = "application/hal+json")
    EntityModel<OrderModel> getOrder(
            @Parameter(description = "Order identifier")
            @PathVariable UUID id) {
        return orderRepresentationService.findById(id);
    }
}
~~~

OrderModel and orderRepresentationService are application types defined by the project. The example focuses on operation metadata. With EntityModel, inspect the generated OpenAPI document: depending on the springdoc version and Spring HATEOAS configuration, inferred schemas may not accurately describe _links or _embedded. When needed, declare a dedicated wrapper schema or supply explicit schemas/examples.

springdoc's default OpenAPI endpoint is typically served at /v3/api-docs; Swagger UI is typically available at /swagger-ui.html or a configured path. These paths can change with application configuration. In CI, fetch the document from application tests or inspect the generated artifact rather than just glancing at the UI.

## Describing HAL in OpenAPI

A HAL schema can describe data fields and link structures. Simplified example:

~~~yaml
components:
  schemas:
    OrderHal:
      type: object
      required:
        - id
        - status
        - _links
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [PENDING, APPROVED, SHIPPED, CANCELLED]
        _links:
          type: object
          properties:
            self:
              $ref: '#/components/schemas/HalLink'
            collection:
              $ref: '#/components/schemas/HalLink'
            approve:
              $ref: '#/components/schemas/HalLink'
            cancel:
              $ref: '#/components/schemas/HalLink'
    HalLink:
      type: object
      required:
        - href
      properties:
        href:
          type: string
          format: uri
        templated:
          type: boolean
        type:
          type: string
        title:
          type: string
~~~

The schema above only illustrates part of a HAL structure in components.schemas of an OpenAPI document. The approve and cancel relations do not necessarily appear in every response. Do not mark them as required if the API only advertises them based on state or permissions.

If using CURIEs or extension relation URIs, documentation must explain how to expand relations and link to relation documentation URIs. For URI templates, document templated: true and template variables. Clients need to know a link is a template to expand it properly; do not treat an href containing {?page,size} as a complete URI.

## Using Spring REST Docs to generate docs from real responses

Spring REST Docs creates snippets from tests executed via MockMvc, WebTestClient, or REST Assured. When a request or response changes, tests fail if fields, links, or parameters no longer match descriptors.

With Spring HATEOAS, HypermediaDocumentation provides link extractors for HAL. Tests can document self, collection, next, and other relations from actual responses.

Example test configuration:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.restdocs.AutoConfigureRestDocs;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.boot.test.mock.mockito.MockBean;

import static org.mockito.BDDMockito.given;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.halLinks;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.linkWithRel;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.links;
import static org.springframework.restdocs.mockmvc.MockMvcRestDocumentation.document;
import static org.springframework.restdocs.payload.PayloadDocumentation.fieldWithPath;
import static org.springframework.restdocs.payload.PayloadDocumentation.responseFields;
import static org.springframework.restdocs.payload.PayloadDocumentation.subsectionWithPath;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

record OrderModel(UUID id, String status) {
}

@WebMvcTest(OrderController.class)
@AutoConfigureRestDocs
class OrderDocumentationTests {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderRepresentationService orderRepresentationService;

    @Test
    void documentsOrderRepresentation() throws Exception {
        UUID orderId = UUID.fromString(
                "00000000-0000-0000-0000-000000000042");
        OrderModel model = new OrderModel(orderId, "PENDING");
        given(orderRepresentationService.findById(orderId))
                .willReturn(EntityModel.of(
                        model,
                        Link.of("/api/orders/" + orderId).withSelfRel()));

        mockMvc.perform(get("/api/orders/{id}",
                        orderId)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andDo(document("orders-get",
                        responseFields(
                                fieldWithPath("id")
                                        .description("Order identifier"),
                                fieldWithPath("status")
                                        .description("Current status"),
                                subsectionWithPath("_links")
                                        .description("Hypermedia links")),
                        links(halLinks(),
                                linkWithRel("self")
                                        .description("Current representation"),
                                linkWithRel("collection").optional()
                                        .description("Order collection"))));
    }
}
~~~

The example assumes the controller has a test fixture or mock service returning a valid order. subsectionWithPath("_links") documents the links section as a subsection; links(halLinks(), ...) checks specific relations and generates a dedicated snippet. If the collection relation is always required on this endpoint, remove optional() so tests detect when the link disappears.

In the test example, OrderModel is a DTO with two fields id and status; OrderRepresentationService is a mocked bean. If the application enables Spring Security on the endpoint, add an appropriate test principal (for example @WithMockUser) or configure test security per application policy.

Spring REST Docs writes snippets to the configured output directory, typically target/generated-snippets or build/generated-snippets. Asciidoctor can assemble snippets into HTML/PDF documentation. The final documentation output should be generated in the build pipeline so readers do not accidentally consult stale copies.

## Choosing strict or relaxed descriptors

Spring REST Docs provides strict and relaxed descriptors:

- responseFields(...) requires fields in the response to be documented; an undocumented new field normally fails the test.
- relaxedResponseFields(...) allows the response to contain additional undocumented fields.
- links(...) validates the link set against declared descriptors.
- relaxedLinks(...) allows additional relations beyond the documented list.

Use strict descriptors for contracts clients must rely on. Use relaxed descriptors when an endpoint has many valid extension relations or when a test intentionally focuses on only part of a response. Do not use relaxed everywhere to keep tests green despite unintended API changes.

A practical pattern is maintaining two test groups:

1. **Strict contract tests:** verify core fields and relations, status codes, media types, and headers.
2. **Exploration tests:** allow extension links and check specific relationships clients need to follow.

If a relation is optional by state, use an optional descriptor and write separate tests proving both appearance and absence conditions. Marking something optional in documentation does not replace authorization or business rule verification.

## Verifying relations by state and permissions

An order can have different representations depending on state:

| State | Relations that may appear | Relations that must not appear |
| --- | --- | --- |
| PENDING, user has approval permission | self, collection, approve, cancel | ship |
| PENDING, user has read-only permission | self, collection | approve, cancel |
| APPROVED | self, collection, ship | approve |
| SHIPPED | self, collection, delivery | approve, ship |
| CANCELLED | self, collection | approve, cancel, ship |

Relations in the table are domain examples. Actual contracts must define semantics and conditions clearly. Tests should create separate fixtures for each state and principal:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .with(user("reviewer").roles("ORDER_REVIEWER"))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.approve.href").exists());

mockMvc.perform(get("/api/orders/{id}", orderId)
        .with(user("reader").roles("ORDER_READER"))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.approve").doesNotExist());
~~~

The example requires importing the user request post processor from SecurityMockMvcRequestPostProcessors and having Spring Security test support. Test data must ensure both requests read the same order state so they differ only in permissions. Test the approve endpoint directly in a separate authorization test; hiding a link is not an endpoint protection mechanism.

Do not document that a relation is always present merely because it appeared in one sample response. State clearly that the relation is conditional and provide examples for key roles or states.

## Testing actual link traversal

A response having syntactically valid hrefs does not guarantee links actually work. Traversal tests should follow links returned by the server instead of constructing URIs based on assumptions:

1. Call the API root.
2. Read the orders relation.
3. Follow that relation's href to retrieve the collection.
4. Read an item and follow its self link.
5. Follow action links when conditions match.
6. Follow next and verify filters/sorting are preserved.

Example checking self and collection links with MockMvc:

~~~java
import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.springframework.test.web.servlet.MvcResult;

MvcResult result = mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andReturn();

String selfHref = JsonPath.read(
        result.getResponse().getContentAsString(),
        "$._links.self.href");

mockMvc.perform(get(URI.create(selfHref).getPath())
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(orderId.toString()));
~~~

This abbreviated example assumes href shares the same origin as the MockMvc server. If href is an absolute URL, use an appropriate client test to call the full URI or extract path/query only after verifying the host is valid. Do not blindly strip hosts in tests because that can hide bugs generating absolute links with the wrong origin.

For pagination, take the href from _links.next and call that exact href. Verify the next page does not duplicate items, does not drop filters, and its prev relation points back to the previous page. Do not only check the string page=1 because the server may alter URI templates or query parameters per contract.

## Verifying URI templates and CURIEs

If a response contains a template:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.com/orders{?status,page,size}",
      "templated": true
    }
  }
}
~~~

Documentation must state variable names, data types, allowed values, and encoding rules. Tests must verify templated is true and the template contains the exact advertised variables. Clients should use a URI Template library to expand templates rather than string concatenation.

If a response contains a CURIE:

~~~json
{
  "_links": {
    "curies": [
      {
        "name": "order",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "order:approve": {
      "href": "https://api.example.com/orders/o-42/approval"
    }
  }
}
~~~

Documentation must explain how to expand order:approve into the full relation URI, the page describing its semantics, and usage conditions. Tests must verify that the CURIE declaration and extension relation match.

## Verifying affordances and form metadata

If the API uses HAL-FORMS or an affordance-capable media type, documentation must describe:

- The relation or template representing the action.
- Advertised HTTP method.
- Request body content type.
- Required/optional properties and data types.
- Default values or valid choices, if any.
- State/authorization conditions causing the template to appear.

Tests should send requests using the actual metadata and confirm the server accepts or rejects according to the contract. Do not infer actions solely from relation names; methods and schemas must be advertised in the format clients consume.

Plain HAL does not have a standard form structure like HAL-FORMS. If an endpoint only returns application/hal+json, do not document affordances as though clients could read methods and input schemas from a template the response does not actually contain.

## Verifying error contracts and security documentation

Success responses often get more attention than error responses, yet clients rely on errors as well:

- Status codes 400, 401, 403, 404, 409, 422, 429, 500, or 503 per contract.
- Media type application/problem+json when using Problem Details.
- Stable type, title, status, detail, instance, and extension members.
- Retry-After, WWW-Authenticate, request ID, or trace correlation headers when present.
- help or documentation relation links if advertised by the API.

OpenAPI and Spring REST Docs must accurately describe security schemes, authentication requirements, and 401/403 responses. Tests should run with both valid and invalid principals. Never put stack traces, SQL, or internal URLs into documentation examples.

With CORS, if clients need to read response headers such as ETag, Link, or X-Request-Id, deployment documentation must state which headers are exposed. CORS configuration does not replace authorization and does not make links any safer.

## Verifying schema compatibility

When the API changes, classify changes before updating documentation:

| Change | Common compatibility risk |
| --- | --- |
| Adding an optional response field | Usually additive if clients ignore unknown fields. |
| Removing or renaming a response field | Breaking for clients reading the old field. |
| Changing a field type | Can be breaking even when the name stays unchanged. |
| Adding a required request field | Breaking for clients not yet sending that field. |
| Changing a response enum | Can prevent older clients from parsing new values. |
| Removing a link relation or changing semantics | Breaking for clients traversing that relation. |
| Adding an optional relation | Usually additive if clients ignore unknown relations. |
| Changing href or query semantics | Can be breaking even if the relation name stays the same. |
| Changing status/media type/security requirements | Can alter how clients process responses. |

An additive JSON change can still be breaking in hypermedia if clients depend on a removed relation or an href whose semantics changed. Conversely, adding an optional relation generally does not break clients that follow the rule of ignoring unknown relations.

With OpenAPI, diff/compatibility checker tools in CI can detect breaking schema changes. With HAL, add contract tests for relations and traversal because OpenAPI diff tools do not necessarily see all runtime assembler behavior.

## Integrating documentation checks into CI

A pipeline can execute:

~~~text
Compile
  |
  v
Unit + MVC integration tests
  |
  +--> Verify HTTP status, headers and media types
  |
  +--> Verify JSON fields and HAL relations
  |
  +--> Verify state/role-dependent links
  |
  +--> Generate Spring REST Docs snippets
  |
  v
Generate OpenAPI document
  |
  v
OpenAPI lint + compatibility diff
  |
  v
Assemble HTML documentation
  |
  v
Publish build artifact
~~~

Fail the pipeline when:

- Spring REST Docs is missing required field/link descriptors.
- Traversal tests fail to follow advertised links.
- The OpenAPI document is invalid or has unapproved breaking changes.
- Response examples no longer match runtime JSON.
- Endpoints change media types, security, or error responses without updating documentation.

Documentation generated in CI should carry a version/build identifier to show which application artifact it matches. Do not manually edit generated snippet files; update test descriptors or source documentation and re-run the pipeline.

## Example verifying documentation and runtime together

A test for a collection endpoint can verify content type, fields, and pagination relations:

~~~java
mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray());
~~~

This test verifies the basic shape of the response. An accompanying Spring REST Docs test documents fields and links. Another traversal test extracts the next href from the response and calls it, verifying that the status=PENDING filter is preserved. These three checks complement each other:

- Assertions verify specific runtime conditions.
- REST Docs records the contract observed by the test.
- Traversal confirms links are usable from a client perspective.

Do not generate documentation from a single fixture alone. Maintain fixtures for empty collections, multi-page collections, different states, and principals with different permissions. Documentation can mark a relation as optional, while tests still verify when the relation is present and when it is absent.

## Common mistakes

| Wrong approach | Consequence | Solution |
| --- | --- | --- |
| Relying solely on OpenAPI schemas | Misses dynamic relations and runtime affordances. | Combine Spring REST Docs and traversal tests. |
| Updating documentation manually after every release | Easy to forget or misdescribe real responses. | Generate snippets from tests and validate OpenAPI in CI. |
| Using relaxed descriptors in every test | Added or removed fields/links do not fail tests. | Use strict contract tests for the core contract. |
| Documenting conditional relations as required | Clients misunderstand capabilities in other states/roles. | Document conditions and test by state/principal. |
| Checking only that href exists | Links may point to wrong routes or drop queries. | Follow hrefs in traversal tests. |
| Documenting affordances while responses are plain HAL | Clients cannot find method/input metadata. | Document HAL-FORMS or actual media types accurately. |
| Ignoring error/security responses | Documentation lacks essential details when requests fail. | Verify Problem Details, 401/403, and security schemes. |
| Manually editing generated snippets | Next build overwrites them and docs lose traceability. | Edit tests/sources and regenerate. |

## Workflow for verifying documentation matches the API

1. Identify the authoritative contract source: OpenAPI, annotations, tests, or approved schemas.
2. List operations, statuses, media types, headers, request/response fields, and security.
3. List relations, URI templates, embedded resources, pagination, and affordances per resource.
4. Identify state, principal, and tenant conditions that alter relations.
5. Write integration tests observing real responses and Spring REST Docs descriptors.
6. Write traversal tests following hrefs returned by the server.
7. Generate OpenAPI and HTML documentation from the same build.
8. Run linting and compatibility diffs to catch breaking changes.
9. Attach version/build metadata to published documentation.
10. Only publish documentation after contract and runtime checks all pass.

## Design principles

- Verify both the HTTP contract and the hypermedia contract.
- Use OpenAPI for operations/schemas/security and Spring REST Docs for observed responses/links.
- Do not confuse OpenAPI Link Objects with runtime HAL _links.
- Clearly document standard relations, extension relations, URI templates, and appearance conditions.
- Test links across states, principals, tenants, and collection pagination.
- Follow hrefs returned by the server rather than assembling URIs in client tests.
- Use strict descriptors for core contracts; only use relaxed when justified.
- Verify error media types, statuses, headers, and security schemes.
- Run OpenAPI lint/compatibility diffs and contract tests in CI.
- Generate documentation from the exact build artifact being released.

Verifying that documentation matches the API is part of contract testing. OpenAPI describes the HTTP surface; Spring REST Docs records observed requests, responses, and relations; traversal tests prove clients can follow real links. Combining these three perspectives ensures Spring HATEOAS documentation reflects both the representation structures and navigation capabilities provided by the API.
