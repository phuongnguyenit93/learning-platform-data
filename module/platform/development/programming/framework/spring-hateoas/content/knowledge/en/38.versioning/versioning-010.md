# Compatibility Testing for Spring HATEOAS APIs

Hypermedia APIs naturally evolve over time: servers add fields, change paths, introduce new relations, expand business statuses, or publish new affordances. A change might not affect clients that follow links and read only known fields, yet break clients that construct URIs manually or assume responses always have a fixed structure. Compatibility testing therefore needs to evaluate the contract clients actually consume, including data, media types, relations, URI templates, and advertised actions.

With Spring HATEOAS, the contract is more than just a JSON payload. Clients discover resources through link relations, read embedded resources, follow pagination links, and may use affordances to learn how to send requests. Compatibility testing must verify that these semantics remain stable as the server changes, while clearly identifying which changes require a new API version or a transition period.

## 1. What Does API Compatibility Mean?

Compatibility is the ability of a client version to continue working with a new server version within the committed contract. Distinguish two directions:

- Backward compatibility: older clients continue working with newer servers.
- Forward compatibility: newer clients can work with older servers within the capabilities supported by the older server.

In practice, not every client needs to support every server version. Clearly define the committed client/server matrix—for example, current clients must work with the latest server, and the server must maintain v1 endpoints during the transition period.

Whether a change is safe or breaking also depends on how clients consume the API. Adding an optional field is usually safe for clients that ignore unknown fields, but can fail for clients enforcing a strict schema. Changing a relation might not affect clients that only follow `self` links, while breaking clients looking up the legacy relation.

## 2. What Makes Up a Hypermedia Contract?

When testing a Spring HATEOAS API, treat the following components as part of the contract:

| Component | Example | What must remain compatible |
| --- | --- | --- |
| Media type | `application/hal+json` | Clients can still negotiate a supported representation. |
| Link relation | `self`, `orders`, `customer`, `next` | Semantics and relation names relied upon by clients still exist. |
| Link target | `href` of `self` or `customer` | URI points to the right resource and can be followed. |
| URI template | `{?page,size,sort}` | Variable names, value types, and parameter meanings are preserved. |
| Payload field | `id`, `status`, `total` | Names, types, nullability, and semantics do not change unexpectedly. |
| Embedded relation | `_embedded.orders` | Relation name and item structure are preserved. |
| Page metadata | `number`, `size`, `totalElements` | Meanings and page numbering do not change unexpectedly. |
| Affordance | `cancel` using `POST` | Method, inputs, and action preconditions match the contract. |
| HTTP behavior | status codes, error bodies | Clients continue handling successes and errors properly. |
| Security behavior | links appear only when authorized | Permissions and action capabilities are not expanded unintentionally. |

Do not compare entire JSON responses byte-for-byte. Host, port, property ordering, or an additional link can change without breaking the contract. Checking each key semantic expectation is far more resilient than rigid snapshots.

## 3. Classifying Safe vs. Breaking Changes

The examples below are general guidelines; always check against how clients actually use the API:

| Change | Typical assessment | Reason |
| --- | --- | --- |
| Adding a new relation | Compatible if clients ignore unknown relations | Older clients can still follow known relations. |
| Adding an optional field | Usually compatible | Older clients do not need to read the new field. |
| Adding a new embedded relation | Usually compatible for clients ignoring unknown relations | Clients still read existing relations. |
| Renaming an active relation | Breaking | Clients cannot find the old relation. |
| Removing an active relation | Breaking | Navigation capability is lost. |
| Changing a field's type | Breaking | Clients fail to deserialize or process values. |
| Making a required field nullable | Potentially breaking | Clients may assume the field is always non-null. |
| Adding an enum value | Potentially breaking | Strict clients may reject unknown values. |
| Changing an affordance's HTTP method | Breaking | Clients send requests using the old method. |
| Changing a relation's meaning | Breaking | Clients follow the link and receive a resource with different semantics. |
| Changing target URI while keeping relation | Usually compatible for hypermedia clients | Clients follow the `href` provided by the server. |

Never assume adding a field or relation is always safe. Clients might enforce strict JSON schemas, exhaustive enum switches, or exact link count checks. Consumer contracts and real tests determine actual compatibility.

## 4. Keeping Relations Stable When URIs Change

A key benefit of hypermedia is that clients find resources by relation and use the `href` supplied by the server. The server can move mappings from `/orders/{id}` to `/api/order-records/{id}` while keeping the `self` or `orders` relations intact.

Example response before changing the route:

~~~json
{
  "_links": {
    "self": { "href": "https://api.example.test/orders/o-42" },
    "orders": { "href": "https://api.example.test/orders" }
  }
}
~~~

Response after changing the route:

~~~json
{
  "_links": {
    "self": { "href": "https://api.example.test/api/order-records/o-42" },
    "orders": { "href": "https://api.example.test/api/order-records" }
  }
}
~~~

A compliant hypermedia client keeps working if it starts at the entry point, finds the `orders` relation, and follows `self` links. A client constructing `/orders/{id}` from an ID in the payload will break because it depended on internal routing.

Compatibility tests should verify that the relation is still advertised and the new `href` actually resolves to the right resource. Do not require URIs to remain unchanged if the contract only guarantees relations and target semantics.

## 5. Testing Relations and Semantics Instead of Hard-Coded URL Strings

A provider-side test can verify that `self` and `customer` relations exist:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderCompatibilityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void keepsRequiredRelationsInOrderRepresentation() throws Exception {
        mockMvc.perform(get("/orders/{id}", "o-42")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.customer.href").exists());
    }
}
~~~

This test does not hard-code host, port, or the full path of `href`. If the contract requires the `customer` link to point to a customer resource, extract `href` from the response, follow it with an HTTP client, and verify that the target response has a `self` link and the expected customer identifier.

When a relation is an extension relation with an absolute URI or CURIE, assert the exact relation published in its actual serialized form. Do not alter the semantics of an existing relation just to pick a nicer name.

## 6. Testing That Clients Actually Follow Links

Checking that `href` exists is not enough. A link could point to a defunct route or a route returning the wrong resource. A contract test should follow links:

1. GET the entry point or parent resource.
2. Read the target relation from the HAL response.
3. Extract `href` from the link object.
4. Send a request to that `href`.
5. Assert the status, media type, and semantics of the target resource.

For example, with MockMvc you can parse the response body into a `JsonNode`, read `_links.customer.href`, convert the URI into the test app's path and query, and send the follow-up request. This verifies that clients can navigate using links provided by the server.

For absolute links, MockMvc expects local request paths; if you need to test schemes, hosts, gateways, or reverse proxies, run integration tests via an HTTP client against the application in the corresponding test environment.

## 7. Testing Tolerance for Unknown Relations and Fields

An extensible hypermedia client should ignore relations it does not understand while continuing to use known relations. Similarly, client DTOs can ignore new fields when permitted by the contract.

Example v2 response adding a `reports` relation:

~~~json
{
  "_links": {
    "self": { "href": "/api/orders" },
    "next": { "href": "/api/orders?page=1" },
    "reports": { "href": "/api/reports/orders" }
  }
}
~~~

An older client needing only `orders` and `next` should still navigate cleanly. In consumer tests, verify that the client locates required relations and does not fail merely because the response contains additional links.

For payloads, Jackson DTOs can be configured to ignore unknown fields if that matches the client's compatibility policy:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderSummary(
        String id,
        String status
) {}
~~~

Verify the application's actual Jackson configuration; annotations or `ObjectMapper` settings can vary across clients. Do not force the server to freeze every field just because one client deserializes overly strictly, unless that was explicitly promised in the contract.

## 8. Testing Fields, Data Types, and Nullability

Payload changes can break older clients even when links remain valid. Tests should verify:

- Required fields remain present.
- JSON types stay compatible, e.g., numbers are not changed to strings.
- Fields do not unexpectedly change from non-null to null.
- Units and value semantics remain unchanged, e.g., `total` remains a monetary amount in the same currency.
- New fields are optional if older clients cannot supply or understand them.
- Deprecated fields remain present during the announced transition window.

JSONPath example:

~~~java
mockMvc.perform(get("/orders/{id}", "o-42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").isString())
    .andExpect(jsonPath("$.status").isString())
    .andExpect(jsonPath("$.total").isNumber())
    .andExpect(jsonPath("$.currency").isString());
~~~

If the contract guarantees `total` always has a value, assert that it is non-null and within valid bounds. Do not check only for field existence, because JSON `null` still passes `exists()` under some assertion styles.

## 9. Testing Enums and New Statuses

Adding enum values can break clients using exhaustive switches or strict enum deserialization. For example, the server adds `ON_HOLD` to `OrderStatus`. Older clients may not know how to display that status.

Define a clear policy:

- Clients must ignore or display a fallback for unknown statuses.
- The server must preserve existing values during the compatibility window.
- If clients cannot handle new values, the server may need a new representation version or a more stable classification field.

Consumer tests should feed a payload containing a new enum value into the client decoder and verify contract-compliant fallback behavior. Provider tests should verify that existing statuses have not changed meaning.

Do not replace an old status with a new one solely for naming clarity if clients rely on the old semantics. Use controlled migration/versioning instead.

## 10. Testing Embedded Relations and Collection Naming

Embedded resource relation names are also part of the contract. If clients read `_embedded.orders`, renaming the collection relation to `orderRecords` can break clients even though item fields look identical.

Assertion example:

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
~~~

When renaming DTOs or entities, use `@Relation` to keep `itemRelation` and `collectionRelation` stable. When a relation change is unavoidable, provide a window advertising the new relation while keeping the old one if serializer and semantics allow, then remove the old one per a deprecation schedule.

Tests should distinguish embedded data from association links. Changing an association from embedded to link-only deprives older clients of inline data in the response, even though the target URI still exists.

## 11. Testing Pagination Semantics

Paginated clients can depend on several semantics beyond the `next` relation:

- Whether page numbers start at 0 or 1.
- Whether `size` is the maximum number of items per page.
- Whether default sorting is stable.
- Whether filters and sorts are preserved in `next`/`prev` links.
- What `totalElements` and `totalPages` mean.
- How the last page or an empty collection is represented.

If the server switches page indexing from 0 to 1 without versioning, clients can skip or duplicate pages. If default sorting changes, items can shift order across requests.

Contract tests should verify page metadata and follow `next` links from responses. Do not construct next-page URLs manually in test clients; use the `next` relation and verify query context is preserved.

## 12. Testing URI Templates and Parameter Names

URI templates can change path structure without breaking clients as long as the relation and template variables retain their semantics. However, renaming a variable from `name` to `familyName` can break clients that pass `name`.

Contract example:

~~~json
{
  "_links": {
    "search": {
      "href": "/people/search{?name,page,size}",
      "templated": true
    }
  }
}
~~~

Tests should verify:

- The `search` relation remains present.
- The link remains `templated` when the contract requires a template.
- The `name`, `page`, and `size` variables remain supported.
- Values with special characters are properly encoded when expanding the template.
- New parameters are added without altering old semantics.

If a parameter must be renamed, retain the old variable during a transition period or introduce a new relation/search template. Never rename silently.

## 13. Testing Affordances and Actions

Affordances describe available operations, HTTP methods, and input/output metadata. They are an essential part of the contract when clients rely on affordances to build requests.

For example, a `cancel` action might be advertised with method `POST`. The following changes can break clients:

- Changing `POST` to `DELETE`.
- Making a new template input required.
- Changing property names or data types.
- Renaming or removing the `cancel` relation.
- Advertising the action when resource state disallows it.

Tests should verify that relations and methods remain valid, required properties have matching names/types, and affordances appear only when policy allows. For HAL-FORMS, inspect `_templates` under the API's actual template names; for affordances serialized in other media types, use assertions matching that media type.

Adding a new affordance is usually compatible with clients that ignore unknown operations. Changing the semantics of an existing affordance requires versioning or a transition window.

## 14. Testing Content Negotiation and Media Types

Clients can request HAL using `Accept: application/hal+json`. If the server changes the media type or stops returning HAL, clients may fail to read links even if the JSON payload looks similar.

Test:

- Requests with supported media types return the expected `Content-Type`.
- Requests with unsupported media types return an appropriate status such as `406 Not Acceptable`.
- HAL responses still contain `_links` and `_embedded` per contract.
- When multiple representations are returned based on `Accept`, the `Vary: Accept` cache header is set appropriately.
- Vendor-specific media types or profiles are documented and tested explicitly.

Media type versioning can use custom vendor media types, though Spring HATEOAS does not automatically define a versioning strategy for the application. Configure message converters/content negotiation and test that each `Accept` header resolves to the right representation.

## 15. Choosing a Versioning Strategy

No single versioning approach suits every API. Common options:

| Strategy | Example | Advantages | Things to test |
| --- | --- | --- | --- |
| URI versioning | `/v1/orders`, `/v2/orders` | Visible and easy to route. | Links in each version stay in the matching namespace; v1 remains live for the committed window. |
| Media type versioning | `Accept: application/vnd.example.orders-v2+json` | Separates version from resource URI. | Content negotiation, `Vary`, and converters. |
| Header versioning | `X-API-Version: 2` | URIs stay unchanged. | Header must be sent on every request and caches must vary by version. |
| Profile | profile URI describing semantics | Describes representation profile. | Profile must be published and understood; profiles do not route versions automatically. |

With hypermedia, the entry point can be versioned, and returned links must obey the same version policy. Never let a v1 response unexpectedly lead to a v2 endpoint with different semantics without explicit announcement.

## 16. Parallel Testing for v1 and v2

When breaking changes occur, two contracts can be maintained during transition. For example, v1 uses the old `status` field while v2 introduces a new representation. Provider tests should verify each version separately:

~~~java
@Test
void v1KeepsLegacyOrderContract() throws Exception {
    mockMvc.perform(get("/v1/orders/{id}", "o-42")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("PENDING"))
        .andExpect(jsonPath("$._links.self.href").exists());
}

@Test
void v2PublishesNewOrderContract() throws Exception {
    mockMvc.perform(get("/v2/orders/{id}", "o-42")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.state").value("PENDING"))
        .andExpect(jsonPath("$._links.self.href").exists());
}
~~~

This example illustrates two separate versioned URIs. In real applications, v2 might retain `status` during a transition window or use separate DTOs/assemblers. Do not assume two versions differ only by field names; specify the semantics and link relations of each version clearly.

Tests must confirm that v1 remains unchanged when deploying v2, v2 matches the new contract, and root/version entry points direct clients to the right version.

## 17. Consumer-Driven Contract Testing

Provider tests verify that the server returns responses matching its defined contract. However, the provider only knows what the server intends to publish; it does not know every assumption clients make. Consumer-driven contract testing lets clients express the relations, fields, media types, and statuses they actually rely on.

General workflow:

1. Consumer tests describe requests and the parts of responses the client depends on.
2. Contracts are saved or published to the provider build.
3. Provider verification runs those contracts against the server implementation.
4. The build fails if the provider no longer satisfies consumer contracts.
5. Contract changes are reviewed before release.

Tools like Spring Cloud Contract or Pact can be used depending on the ecosystem. These are complementary tools, not automatic Spring HATEOAS features. When writing hypermedia contracts, verify relations and `href` semantics instead of forcing every host/path to match a static fixture literally.

## 18. Using Fixtures and Snapshots Selectively

Saving sample HAL responses can help catch unintended changes. However, full-response snapshots are noisy whenever hosts, ports, timestamps, link order, or additive fields change.

When using fixtures:

- Normalize dynamic values such as hosts, random IDs, and timestamps.
- Assert required relations rather than comparing every byte.
- Preserve important fields, types, and semantics.
- Include traversal tests to verify links actually work.
- Review fixture diffs as contract changes rather than blindly approving new snapshots.

Snapshots work best as supporting evidence; JSONPath assertions and consumer contracts usually express compatibility requirements much more clearly.

## 19. Deprecation and Transition Windows

When removing a relation, field, or endpoint, follow a deprecation workflow:

1. Announce the element slated for removal and the replacement relation/field/endpoint.
2. Keep the old element operational for the committed duration.
3. Add telemetry to identify which clients still use the old element where possible.
4. Update clients and contract tests to use the new element.
5. After the window expires, remove the old element in the announced version or release.

Links can carry deprecation metadata or point to documentation explaining the change. If the API uses link deprecation metadata, test that it is present and points to the right document. Do not remove the old link immediately upon adding the new one; older clients may not be updated yet.

## 20. Compatibility Testing Matrix

A practical test suite should cover the following dimensions:

| Test dimension | Old client with new server | New client with old server |
| --- | --- | --- |
| Known relations | Old relation still exists or has migration path. | Client handles absence of new relations. |
| Payload fields | Old fields preserve name, type, and semantics. | New fields have fallbacks or are optional. |
| Embedded relations | Old relation and item structure preserved. | Client tolerates missing new relations. |
| URIs | Client follows new `href` returned by server. | Client does not assume new routes exist. |
| Templates | Old variables continue working. | Client uses only variables published by server. |
| Pagination | `next`/`prev` preserve filters and sorts. | Client handles missing `next` or new metadata. |
| Affordances | Old methods and inputs remain valid. | Client does not invoke unsupported affordances. |
| Media types | Server continues returning committed media types. | Client negotiates appropriate fallbacks. |
| Error contracts | Old statuses and error shapes stay within contract. | Client handles new statuses or unknown errors. |

Not every project needs to test every cell. Prioritize critical flows, actively supported clients, and high-risk breaking changes.

## 21. Common Pitfalls

**Snapshotting only full JSON payloads.** Snapshots are overly sensitive to unrelated changes. Assert relation semantics, payload constraints, and traversal.

**Asserting fixed href strings instead of following links.** Hypermedia clients should use server-published `href` values. Test target URIs via traversal.

**Changing relations when refactoring class names.** Keep public relations stable through explicit configuration and contract tests.

**Assuming adding enum values is always safe.** Strict clients may fail on new values. Test fallbacks or version appropriately.

**Overlooking URI template variables.** Renaming a template variable can prevent clients from expanding links. Verify variables and encoding.

**Changing media types without verifying converters.** Content negotiation may return 406 or JSON missing hypermedia links.

**Changing affordance methods or inputs without versioning.** Clients may send invalid requests. Test methods and template properties.

**Maintaining v1 while letting v1 links point to incompatible v2 routes.** Test the full traversal chain within each version.

**Removing deprecated elements too early.** Respect transition periods and confirm clients have migrated.

**Running only provider tests.** Add consumer-driven contracts to uncover real client assumptions.

## 22. Practical Exercise and Completion Criteria

Build a compatibility test suite for the orders API:

1. Document the v1 contract including media types, relations, fields, embedded collections, pagination, and affordances.
2. Write MockMvc provider tests for required relations and fields.
3. Change a URI mapping while keeping the relation; verify clients following the new `href` still reach the resource.
4. Add a new relation and field; verify older clients still read all known elements.
5. Test data types, nullability, and new enum values according to client policy.
6. Test embedded relations and each item's `self` link.
7. Test pagination metadata, sort/filter preservation, and URI template variables.
8. Test affordance/HAL-FORMS methods and inputs.
9. Where breaking changes exist, deploy v1/v2 in parallel and test both contracts.
10. Add consumer-driven contract verification with Spring Cloud Contract or Pact if the system serves multiple independent clients.
11. Write deprecation tests verifying old relations/fields remain available during the transition window.

You have mastered compatibility testing when you can fully specify a hypermedia contract, distinguish additive changes from breaking changes, verify clients follow relations instead of constructing URIs, test payloads and affordances, maintain legacy versions during transitions, and verify contracts from both provider and consumer perspectives. These tests allow servers and clients to evolve independently while honoring committed integration flows.

## Official References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – Links and link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links)
- [Spring Framework – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Cloud Contract Reference](https://docs.spring.io/spring-cloud-contract/reference/)
- [Pact Documentation](https://docs.pact.io/)
