# Spring HATEOAS Testing Checklist

## Objectives

This checklist helps you verify a REST API built with Spring HATEOAS, from HTTP responses to client navigability. It can be used when writing new tests, reviewing existing endpoints, or preparing an API release.

A thoroughly tested HATEOAS endpoint must satisfy three requirements:

1. Returned data and business rules are accurate.
2. Representations advertise the right relations, hrefs, URI templates, and affordances per the contract.
3. Links point to reachable endpoints that enforce authentication and authorization policies.

Tests that only assert `200 OK` are not sufficient to protect the hypermedia contract.

## 1. Define Scope Before Writing Tests

First, list the endpoints and navigation capabilities each endpoint must advertise. Not every endpoint needs every type of link.

| Endpoint type | What to verify |
|---|---|
| Resource detail | Data, self, relations to related resources, action links if any |
| Collection | Elements, per-element relations, collection links |
| Paginated collection | Page metadata, state-dependent first, prev, self, next, last links |
| Search | URI template, supported search variables, filters, and sorting |
| Search suggestion | Suggestion links, result limits, search link on each suggestion |
| Business action | Affordances or action links per state, permissions, and business conditions |

For each endpoint, record the media type, required relations, URI template variables, expected HTTP statuses, and conditions causing links to appear or disappear. This forms the basis for consistent testing across controllers, assemblers, and clients.

## 2. Verify HTTP and Media Types

Start with basic response properties:

- [ ] Endpoint returns the right HTTP status for success cases.
- [ ] Content-Type is compatible with the advertised media type, e.g., application/hal+json.
- [ ] Requests with a matching Accept header receive the expected representation.
- [ ] Requests with an unsupported media type receive a response per API policy, typically 406 Not Acceptable.
- [ ] Validation errors, resource-not-found, and business errors return consistent statuses and error structures.
- [ ] Responses do not accidentally leak stack traces, internal details, or non-contract data.

Example verifying a HAL response with MockMvc:

~~~java
mockMvc.perform(
        get("/api/orders/{id}", orderId)
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

This test checks the media type and presence of the self link. Add assertions for business data and required relations of the endpoint.

## 3. Verify Representation Structure

Choose the representation type matching the returned data and verify the serialized JSON structure.

- [ ] Single resources are properly represented, typically via EntityModel.
- [ ] Collections are properly represented, typically via CollectionModel or PagedModel.
- [ ] Business data has the required fields and correct data types.
- [ ] Links are located inside _links.
- [ ] Embedded resources, if present, are inside _embedded and use the right relations.
- [ ] Empty collections have valid structure and do not cause serialization errors.
- [ ] No internal fields, sensitive data, or disallowed properties appear in the response.
- [ ] Relation names for embedded items are stable according to the API configuration.

Key names inside `_embedded` may depend on the relation provider or application configuration. Tests should verify the relation names actually advertised by the API rather than assuming every collection uses the same key.

## 4. Verify Relations and Hrefs

For each required link, check both the relation and the target URI.

- [ ] Self link points accurately to the current resource.
- [ ] Links to related resources contain the accurate identifiers.
- [ ] Standard relations use the exact contract names, such as self, search, or pagination relations.
- [ ] Extension relations use the exact published URIs.
- [ ] Relations do not change meaning across endpoints.
- [ ] Hrefs do not contain empty IDs, IDs of other resources, or wrong query parameters.
- [ ] Links are not unintentionally duplicated.
- [ ] Hrefs reflect the right context path, scheme, and host for the deployment configuration.
- [ ] No links point to removed or unimplemented routes.

For extension relations using URIs, read the JSON using `JsonNode` to access the full relation key. This avoids mistaking a relation URI for a regular JSON property.

~~~java
MvcResult result = mockMvc.perform(
        get("/api/orders/{id}", orderId)
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andReturn();

JsonNode root = objectMapper.readTree(
    result.getResponse().getContentAsString()
);
JsonNode links = root.path("_links");

String customerRelation =
    "https://api.example.com/rels/customer";

assertThat(links.has(customerRelation)).isTrue();

String customerHref = links.path(customerRelation)
    .path("href")
    .asText();

assertThat(customerHref).isNotBlank();
assertThat(customerHref).contains("/api/customers/");
~~~

The example above verifies the customer relation and href. Replace the relation URI with the identifier published by your API.

Do not hard-code absolute hosts or ports in assertions if they vary by test environment. Check paths, query parameters, and relations; in integration tests, use the href obtained from the response to perform the next navigation step.

## 5. Verify URI Templates

Links with parameters not known ahead of time must be marked as templated. Confirm that advertised variables match parameters actually supported by the endpoint.

- [ ] Templated links have templated: true.
- [ ] Href contains the exact variable names, e.g., q, page, size, sort, or category.
- [ ] Do not advertise variables that the endpoint does not process.
- [ ] Parameter defaults and bounds are properly enforced.
- [ ] Values containing spaces, Unicode, &, +, or special characters are properly encoded when expanding templates.
- [ ] Clients can expand templates using a compliant URI template library.
- [ ] Renaming query parameters is treated as a contract change with protective tests.

Example verifying a search link:

~~~java
mockMvc.perform(
        get("/api/products")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(containsString("{?q")));
~~~

If the endpoint also supports category, page, and size, confirm those variables appear in the template as well. Whenever possible, test URI expansion with a real URI template processor and call the endpoint using the expanded URI.

## 6. Verify Collections and Pagination

For paginated collections, navigation links depend on the current page's position.

| Case | What to verify |
|---|---|
| First page, more pages exist | Has self, first, next, last; no prev |
| Middle page | Has self, first, prev, next, last |
| Last page | Has self, first, prev, last; no next |
| Single page only | Navigation links reflect the exact API rules |
| Empty collection | Page metadata and links are consistently represented |
| Changed page size | Metadata and href reflect the requested page size |

Additional checkpoints:

- [ ] page.number, page.size, page.totalElements, and page.totalPages match the data.
- [ ] Next and prev links change accurately with the current page.
- [ ] Links preserve active filters and sorting.
- [ ] Page size is capped according to policy.
- [ ] Out-of-range pages are handled per contract, e.g., returning an empty collection or a defined error.
- [ ] Items in _embedded have their own relations and links as required.

Do not assert that `next` always exists. Link presence must reflect actual navigability at the current page.

## 7. Verify Sorting, Filtering, and Search Suggestions

For search and filter endpoints:

- [ ] Templates only advertise supported parameters.
- [ ] Valid sort values produce the expected result ordering.
- [ ] Invalid sort fields are rejected or normalized per contract.
- [ ] Filters are preserved when moving between pages.
- [ ] Search results match the keyword and access scope.
- [ ] Zero results still return a valid collection.
- [ ] Suggestion results are capped at the required limit.
- [ ] Each suggestion has a search link pre-filled with the exact keyword.
- [ ] Special characters in keywords do not break hrefs.
- [ ] Too-short, empty, or overly long keywords are handled per API policy.

Search and suggestions are two distinct capabilities. Test their corresponding relations separately, and confirm that the search link on a suggestion leads to a query with the selected value.

## 8. Verify Affordances and Action Links

Affordances can describe the HTTP method and input data for an action. Tests must align with business state and the media type used by the API.

- [ ] Action only appears when the resource qualifies.
- [ ] Action disappears when state no longer permits it.
- [ ] Metadata accurately describes the HTTP method.
- [ ] Input data types and fields reflect the actual endpoint.
- [ ] The media type used to represent affordances matches configuration, e.g., HAL-FORMS when the API uses that format.
- [ ] Action execution requests still verify permissions and state on the server.
- [ ] Clients cannot perform unauthorized actions simply by crafting requests to the href.

For example, a `PENDING` order may advertise a cancel capability. A `SHIPPED` or `CANCELLED` order should not advertise a cancel affordance if business rules forbid it. Even when the link is hidden, the endpoint must still verify conditions upon receiving a request.

With HAL-FORMS, verify the template structure according to the chosen media type. Do not apply assertions about `_templates` to plain HAL JSON responses if the API does not advertise affordances in that format.

## 9. Verify Following Links to Target Endpoints

A syntactically valid href can still point to a broken endpoint. Verify navigation at the integration test level:

- [ ] Self link opens the right resource.
- [ ] Relationship links open the right related resources.
- [ ] Collection link opens the collection.
- [ ] Search link after template expansion returns accurate results.
- [ ] Action links lead to the right endpoint and produce the expected business outcome.
- [ ] Links do not lead to unexpected redirects or error routes.
- [ ] Target endpoints enforce proper authentication, authorization, and validation.

A good testing practice is extracting the href directly from the response and using it for the next request in the test. This verifies the exact navigation flow a client executes rather than constructing URLs from an external convention.

## 10. Verify Security and Access Control

- [ ] Unauthenticated users cannot access protected resources.
- [ ] Unauthorized users do not see or cannot execute forbidden actions per API policy.
- [ ] Hrefs do not leak sensitive data via query parameters.
- [ ] Tenant- or user-scoped links reflect the proper data boundary.
- [ ] Caches do not serve private representations to other users.
- [ ] Target endpoints enforce authorization independently of whether links appear.
- [ ] Error messages do not expose unnecessary internal data or details.

Write tests for at least one authorized user and one unauthorized user on critical endpoints. If the API hides relations based on permissions, test both `_links` contents and the response when a user calls the target endpoint directly.

## 11. Verify Contract Evolution

Relations and URI templates are part of the contract clients may depend on. When changing the API:

- [ ] Existing relations keep the same meaning.
- [ ] Extension relations keep their identifying URIs.
- [ ] New relations are added in a way older clients can ignore.
- [ ] Relations actively used by clients are not removed without a migration path.
- [ ] Path mapping changes do not break hrefs.
- [ ] Query parameter renames have updated tests and documentation.
- [ ] Media type or embedded structure changes have matching contract tests.
- [ ] Clients can still follow critical relations after upgrading the server.

A contract test can capture required relations and key response structures. When deploying changes, the test detects removed, renamed, or misdirected links.

## 12. Choose Testing Levels

No single test type needs to cover every concern. Distribute tests by goal:

| Level | Appropriate scope | Example |
|---|---|---|
| Assembler unit test | Representation building rules and conditional link logic | self, customer, cancel |
| Web layer test | Mappings, status, media type, and hypermedia JSON | @WebMvcTest with MockMvc |
| Integration test | Services, repositories, serializers, and target endpoints | @SpringBootTest and MockMvc |
| Contract test | Relationships and structures clients rely on | Relations, templates, HAL shape |
| Security test | Permissions to view resources and execute actions | Authorized/unauthorized users |

Assembler unit tests are helpful when link-building logic has many branches. However, links that depend on Spring MVC mappings need at least one web layer test to verify actual hrefs. Integration tests are needed to prove a client can traverse a full flow from one link to the next.

## 13. Pre-Release Checklist

Use this list as a final review gate. Only check off items verified by tests or actual response inspection.

- [ ] HTTP status and media type are accurate.
- [ ] Representation data is accurate and exposes no non-contract fields.
- [ ] Self link points to the right resource.
- [ ] All required relations appear with exact names.
- [ ] Extension relations use stable URIs.
- [ ] Hrefs have accurate IDs, paths, and query parameters.
- [ ] URI templates have templated: true and complete variables.
- [ ] Collections and pagination have navigation links matching page state.
- [ ] Search, filtering, sorting, and suggestions are tested with boundary inputs.
- [ ] Affordances appear only when actions are available.
- [ ] Target endpoints of links are reachable.
- [ ] Authentication and authorization are enforced at target endpoints.
- [ ] Caching and private data are handled properly.
- [ ] Relation and media type contracts are protected by tests.
- [ ] Critical tests pass in the release pipeline.

## 14. Self-Assessment Exercise

An endpoint `GET /api/orders/{id}` returns an order with `self`, `customer`, `items`, and `cancel` links. The `cancel` link is only present when the order is in the `PENDING` state. The list endpoint supports pagination and a URI-templated `search` link.

Design a test suite covering:

1. Verifying the status and HAL media type of the detail endpoint.
2. Verifying the relations and hrefs for `self`, `customer`, and `items`.
3. Verifying `cancel` appears for `PENDING` orders and disappears when state forbids it.
4. Verifying the cancel endpoint still rejects requests lacking permissions or preconditions.
5. Verifying `next` and `prev` links on the first, middle, and last pages.
6. Verifying the `search` URI template has all required variables and expands properly with keywords containing special characters.
7. Extracting hrefs from responses and following links to confirm target endpoints work.

Your solution meets the standard when tests protect both business data and the hypermedia contract, while proving that advertised links can be safely traversed.

## Conclusion

Spring HATEOAS testing must verify that responses are accurate in data, media type, and navigability. Relations must carry stable meaning, hrefs must point to valid endpoints, URI templates must advertise accurate variables, pagination must reflect page position, and affordances must match business conditions.

Combine assembler unit tests, MockMvc, integration tests, contract tests, and security tests proportional to each endpoint's risk. When these checks are maintained in the pipeline, the development team can refactor controllers and deployment structures while preserving the hypermedia contract clients rely on.
