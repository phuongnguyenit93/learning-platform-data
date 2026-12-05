# Client Compatibility Checklist for Spring HATEOAS APIs

A HATEOAS API is compatible when existing clients can still read representations, discover relations, and complete committed business workflows after the server is updated. Keeping URLs unchanged is not enough to guarantee compatibility: changing media types, relation names, embedded resource structures, data types, affordances, or link visibility conditions can all break older clients.

Use this checklist before releasing a Spring HATEOAS change. It helps development teams identify which parts of the contract are changing, which clients might be impacted, which tests to run, and how to roll out transitions safely. The focus is on behavior observable over HTTP: statuses, headers, media types, payloads, and hypermedia controls.

## 1. Identify the Contract Clients Rely On

Before evaluating a change, list what clients actually depend on:

- Entry point and how clients obtain starting URIs.
- Media types in Accept and Content-Type.
- Payload fields, data types, and null/omitted rules.
- Relation names in _links and _embedded.
- Meaning of each relation and conditions under which it appears.
- URI templates, variables, defaults, and encoding rules.
- Pagination, sorting, and filtering.
- Affordances or form templates, if advertised by the API.
- HTTP statuses, Problem Details, and error codes.
- Authentication, authorization, and link visibility.
- Cache validators, cache directives, and other headers.

Do not conclude the contract solely by reading controller mappings. A hypermedia client may not call every endpoint directly; it may start from one link and follow multiple relations across resources. Inspect actual responses and the traversal flows consumers execute.

## 2. Classify Compatibility Levels

The following levels can be used to evaluate changes:

| Level | Meaning | Examples |
| --- | --- | --- |
| Additive compatible | Older clients continue working if they ignore unknown information. | Adding a new optional relation or new optional field. |
| Conditional | Safe if clients follow the contract and do not assume uncommitted behavior. | Adding an embedded relation or changing JSON field order. |
| Breaking | Clients relying on the old contract may stop working. | Removing a required relation, renaming a field, changing media type, or changing relation semantics. |
| Unknown | No evidence of consumer behavior yet. | Changing serializers or hypermedia libraries without contract tests. |

A change is considered additive compatible only when consumers are designed to tolerate new information. Clients using closed schemas, comparing full JSON payloads, or rejecting unknown relations can break even if the server only adds a single field.

## 3. Media Type and Content Negotiation Checklist

Media types are part of the contract. Check the following:

- [ ] Clients send the documented Accept header.
- [ ] Responses use a Content-Type matching the actual representation.
- [ ] HAL JSON is advertised as application/hal+json.
- [ ] If the API supports multiple media types, each has its own documented schema and semantics.
- [ ] Behavior for unsupported Accept headers is clear, typically 406 Not Acceptable.
- [ ] application/json behavior receiving HAL is not accidentally altered by Spring Boot configuration changes.
- [ ] Clients do not infer media type solely from the presence of a _links field in the body.
- [ ] Tests cover every media type committed by the API.

Spring Boot may configure `application/json` as a default media type returning HAL in certain Spring HATEOAS setups. If changing `use-hal-as-default-json-media-type` or `HypermediaMappingInformation`, re-evaluate negotiation and check consumers. Do not flip properties just to make tests pass without verifying before-and-after behavior.

Example test verifying HAL:

~~~java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON));
~~~

If the API supports only HAL, add a test with an unsupported media type to lock down the 406 behavior. If `application/json` remains supported, tests must record that behavior rather than assuming it is always rejected.

## 4. Payload Fields and Schema Checklist

For resource data:

- [ ] Required fields remain present.
- [ ] Fields are not unexpectedly renamed or relocated.
- [ ] Data types do not silently change, e.g., number to string.
- [ ] Units and meanings of numeric values remain unchanged.
- [ ] Null, omitted, and default rules remain stable.
- [ ] New fields are optional or have compatible defaults.
- [ ] Fields already used by clients are not removed.
- [ ] Internal fields, PII, or sensitive data are not introduced into responses.
- [ ] Fields do not change semantics while keeping the same name.

Adding a field is usually compatible with flexible clients, but can break clients using strict generated models or closed schemas. Removing a field, changing types, changing units, or altering semantics is typically a breaking change.

Do not rely on JSON examples as the sole schema. Documentation must specify types, required/optional status, possible values, and business meaning. If the API uses OpenAPI, update schemas and validate actual responses against them.

## 5. Relation Names and Semantics Checklist

Relations form the navigation vocabulary clients use to discover the API. Check:

- [ ] Required relations still appear on the right resources/collections.
- [ ] Relations keep their exact spelling and URI identity.
- [ ] Relations still point to the same target type and retain published semantics.
- [ ] Optional relations have clear appearance conditions.
- [ ] Relations do not change meaning just because endpoints are refactored.
- [ ] Extension relations use stable URIs or documented CURIEs.
- [ ] IANA relations are used according to their registered semantics.
- [ ] Clients handle unknown relations gracefully.

Renaming a relation is a breaking change for clients looking up the old relation. Adding a new relation is usually additive if clients ignore unknown relations. Reusing an old relation for a different purpose is even riskier than renaming because clients may keep following the link while executing the wrong action.

Example contract test for a relation:

~~~java
mockMvc.perform(get("/api")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.orders.href").exists());
~~~

If the API changes from `orders` to `purchases`, do not simply update the test to accept the change without a consumer migration plan.

## 6. HAL Links Checklist

For each relation in `_links`:

- [ ] href is valid and reachable in the corresponding environment.
- [ ] Target returns the documented media type.
- [ ] self points to the current resource/representation.
- [ ] Links do not depend on hard-coded development hostnames.
- [ ] Links are generated properly from request context and forwarded headers.
- [ ] Multi-link relations are handled properly by clients if permitted by the contract.
- [ ] The templated attribute accurately reflects URI templates.
- [ ] type, title, hreflang, profile, or deprecation carry accurate meaning if used.
- [ ] Links do not contain tokens, secrets, or personal data in query strings.
- [ ] Clients follow server-advertised hrefs rather than assembling URLs from internal routes.

Changing host or base path is not necessarily a breaking change if clients follow hrefs. However, links with the wrong scheme, missing context path, or pointing to old routes are runtime bugs. Tests should verify targets in an environment-appropriate way, avoiding hard-coded localhost or production hostnames.

## 7. URI Template Checklist

If the API advertises templated links:

- [ ] Link has templated = true.
- [ ] URI template syntax is valid.
- [ ] Variable names and semantics remain unchanged.
- [ ] Data types, defaults, and bounds are documented.
- [ ] Encoding rules are tested with special characters.
- [ ] Optional variables can be omitted cleanly.
- [ ] Server handles missing, malformed, and out-of-bounds values consistently.
- [ ] Clients use URI Template expansion instead of manual query string concatenation.

Renaming a template variable can prevent clients from expanding the URI. Changing defaults can also alter search results without failing the request. Therefore, defaults, sort orders, and filter semantics are all contract elements requiring versioning or migration when changed.

## 8. Embedded Resources and Collection Relations Checklist

HAL distinguishes between links and embedded resources. For each collection:

- [ ] Relation names inside _embedded are stable.
- [ ] Each item has a documented payload schema.
- [ ] Embedded items have required links if mandated by the contract.
- [ ] Relationships are embedded only when the API explicitly documents support.
- [ ] Association links are not converted to embedded payloads without evaluating payload size and privacy.
- [ ] Embedded resources actively used by clients are not removed.
- [ ] Large embedded collections have limits or dedicated pagination.
- [ ] Authorization applies to embedded data just as it does to standalone resources.

Collection relation names can be configured via `@Relation(itemRelation, collectionRelation)`. Changing `collectionRelation` can break clients reading `_embedded.orders` even if the collection URL stays unchanged.

Adding embedded data can inflate payloads and expose data consumers did not previously receive. Therefore, an additive schema change still requires security review and a payload budget check.

## 9. Pagination, Sorting, and Filtering Checklist

For paged resources:

- [ ] self, first, prev, next, and last relations appear in the right positions.
- [ ] Clients do not assume prev is always present on the first page.
- [ ] Clients do not assume next is always present on the last page.
- [ ] Page indexing and default page size remain stable.
- [ ] Maximum page size is not unexpectedly reduced.
- [ ] Sort fields and default directions are documented.
- [ ] Filter parameters are preserved in pagination links.
- [ ] totalElements and totalPages retain consistent semantics.
- [ ] If switching from Page to Slice/cursor, clients are notified of metadata changes.

Do not require every response to include all of `first`/`prev`/`next`/`last`. Navigation relations depend on page position and server capabilities. Clients should check whether a link exists before rendering or following it.

If the server changes default ordering or how totals are calculated, clients might still parse the JSON while business outcomes change. This is behavioral compatibility that must be tested with fixtures having explicit ordering and filters.

## 10. Affordances and Action Contracts Checklist

If the API advertises affordances or HAL-FORMS:

- [ ] Action relation/template names are stable.
- [ ] HTTP methods do not change unexpectedly.
- [ ] Target URIs and request Content-Type are accurate.
- [ ] Property names, types, and required flags preserve the contract.
- [ ] Validation constraints are documented.
- [ ] Action response status and body are described.
- [ ] Conditions for action appearance by state/authorization are clear.
- [ ] Clients understand actions may be absent.
- [ ] Server still checks permissions and state upon receiving requests.

A new affordance is usually additive, but if clients discover that affordance and send incompatible requests, the action contract is incomplete. Changing `POST` to `DELETE`, altering properties, or changing targets can break consumers even when the relation name stays the same.

HAL and HAL-FORMS have different media types. Do not add `_templates` to plain HAL JSON assuming every HAL client understands form metadata. Document the exact media type and structure used.

## 11. Error Representation Checklist

Errors are part of the API contract:

- [ ] HTTP status accurately reflects semantics.
- [ ] Content-Type is application/problem+json if using RFC 9457.
- [ ] type URI is stable per problem type.
- [ ] code extension keeps spelling and meaning.
- [ ] status in body matches HTTP status.
- [ ] instance distinguishes occurrences when provided.
- [ ] title/detail are not used by clients as logic keys.
- [ ] Validation errors have a stable schema and pointers.
- [ ] help/describedby links point to accurate documentation.
- [ ] No stack traces, SQL, secrets, or PII are exposed.

Changing error codes or type URIs can break clients branching on those values. Changing `title`/`detail` wording is usually less impactful if clients follow the contract and do not parse prose text.

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel a shipped order",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED",
  "detail": "The order has already been shipped."
}
~~~

## 12. Authorization and Link Visibility Checklist

Hypermedia helps clients know which actions are advertised, but link visibility is not the sole protection mechanism:

- [ ] Resources are visible only to principals authorized to read them.
- [ ] Action links appear only according to published policy.
- [ ] Permissions are re-verified when clients call action URIs.
- [ ] Absence of links is never relied upon to skip server-side authorization.
- [ ] Embedded resources do not leak unauthorized data.
- [ ] User-specific responses are not shared via public caches.
- [ ] Links and error responses do not leak resource existence against policy.
- [ ] Tests include different principals to verify relation visibility.

For example, user A might see a `cancel` relation for their order, while user B does not. If both responses share the same cache key, user B could receive a representation containing A's action link. Caching policy must account for authorization context.

## 13. Caching and HTTP Headers Checklist

When representations contain dynamic links, caching must be evaluated carefully:

- [ ] Vary header reflects request headers that alter the representation, e.g., Accept or Accept-Language.
- [ ] Cache-Control suits public vs. personalized data.
- [ ] ETag/Last-Modified change when the representation changes per contract.
- [ ] Permission-dependent links do not enter shared caches.
- [ ] Host/context path in links is handled properly behind proxies.
- [ ] Cache invalidation occurs when resource state or collection membership changes.
- [ ] 304 responses are still handled properly by clients per HTTP semantics.

If affordances change by state or permissions, representations can differ even when business payload fields are identical. ETags must reflect the cached variant. Never generate an ETag solely from a database row if hypermedia controls vary by principal.

## 14. Versioning and Deprecation Checklist

Before removing a relation, field, or action:

- [ ] Identify consumers using the legacy element.
- [ ] Provide a clear replacement relation/field/action.
- [ ] Announce deprecation and migration guidance.
- [ ] Allow a transition window matching client lifecycles.
- [ ] If needed, serve both old and new relations during the transition period.
- [ ] Collect telemetry or feedback to see if clients still use the old contract.
- [ ] Remove the legacy element after the committed support window expires.

Not every change requires a major version bump. However, any semantics-breaking change requires a clear versioning or migration strategy. Versions may live in URIs, media types/profiles, or other API mechanisms; what matters is that clients know which contract applies.

The `deprecation` property on a HAL link can point to documentation explaining the deprecation. It does not by itself replace a communication and migration plan.

## 15. Producer Contract Testing with MockMvc

Producer tests verify the server emits the expected contract. Example:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$.status").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists());
~~~

This test verifies required fields and relations. For optional relations, create fixtures for both link-present and link-absent cases. Do not only check that a JSON path exists; when critical, follow the href and verify the target returns the expected status/media type.

## 16. Testing Client Traversal Rather Than Only JSON Snapshots

A hypermedia consumer should be tested by journey:

1. Call the entry point.
2. Locate the orders relation.
3. Extract href from the link.
4. Call the collection using that href.
5. Locate an item in _embedded.orders.
6. Extract the item's self href.
7. Call the resource detail.
8. If cancel appears, read the action contract and execute a valid request.

Such tests prove relations and targets work together. Full JSON snapshots are easily disrupted by hosts, IDs, timestamps, or field ordering, and rarely prove that clients can navigate.

Clients should ignore unknown relations and extension fields. A consumer test can inject an unfamiliar relation into a fixture and verify the client still reads `orders` and `self`. This checks the extensibility of the hypermedia parser.

## 17. Compatibility Matrix for Common Changes

| Change | Default risk | Pre-release action |
| --- | --- | --- |
| Add optional field | Low to medium | Verify clients tolerate unknown fields and schemas are not closed. |
| Remove/rename field | High | Version or migrate; identify affected consumers. |
| Change field type/unit | High | Introduce a new field or version the contract. |
| Add optional relation | Low | Verify clients ignore unknown relations. |
| Remove actively used relation | High | Add replacement and deprecation window. |
| Change relation semantics | Very high | Create a new relation; do not reuse the old name. |
| Change host/base path | Medium | Check hrefs and forwarded headers; clients must follow links. |
| Change URI template variable | High | Keep old variables or version/migrate template. |
| Replace Page with Slice | High if clients need totals | Announce page metadata and navigation changes. |
| Add embedded resource | Medium | Check payload size, authorization, and schema. |
| Change action method/input | High | Version action contract and test consumers. |
| Change error code/type | High | Keep legacy mapping or announce migration. |
| Change Content-Type | Very high | Verify Accept negotiation and client parsers. |
| Change link appearance condition | Medium to high | Evaluate client workflows and policies; test by state. |

Risk levels are defaults only. A specific consumer can be far more sensitive if it assumes a field, relation, or link is always present. Use telemetry and contract tests to assess real risk.

## 18. Pre-Release Review Workflow

The following sequence can be applied:

1. Describe changes at contract level: fields, relations, media types, actions, errors, or headers.
2. Compare before/after responses using representative fixtures.
3. Classify changes as additive, conditional, breaking, or unknown.
4. Identify affected consumers and traversal flows.
5. Update relation catalogs, OpenAPI specs, and response examples.
6. Run producer contract tests and consumer traversal tests.
7. Check authorization, caching, payload size, and error handling.
8. Prepare migration/deprecation if breaking changes exist.
9. Release using an appropriate rollout strategy.
10. Monitor client errors and legacy relation usage rates post-release.

Reviews do not end just because JSON still parses. Confirm that clients still discover the right capabilities and complete committed use cases.

## 19. Short Release Checklist

### Contract

- [ ] Entry points and media types have not changed unexpectedly.
- [ ] Required payload fields retain names, types, and semantics.
- [ ] Relation names and URI identities are stable.
- [ ] URI templates, pagination, and affordances preserve the contract.
- [ ] Error types/codes and status mappings are verified.

### Runtime

- [ ] Link hrefs work in the deployment environment.
- [ ] Link visibility matches state and authorization.
- [ ] Embedded resources do not bypass authorization or payload budgets.
- [ ] Cache/ETag/Vary match actual representations.
- [ ] Clients do not need to hard-code internal routes for traversal.

### Verification

- [ ] MockMvc producer tests pass.
- [ ] Consumer traversal tests pass.
- [ ] Schema/OpenAPI validation passes.
- [ ] Unknown relations/fields do not break older clients.
- [ ] Migration/deprecation has been announced if needed.

## 20. Summary Exercise

Suppose a release changes the order API as follows: adds an `invoice` relation, renames the embedded relation `orders` to `purchases`, drops the `total` field from collection summaries, adds a `refund` action, and changes the error code `ORDER_ALREADY_SHIPPED` to `ORDER_CANNOT_CANCEL`.

Tasks:

1. Classify each change by compatibility level.
2. Identify which clients could be affected.
3. Propose additive changes or migrations to keep legacy consumers working.
4. Write producer tests for the invoice relation, collection relation, and error code.
5. Write a consumer traversal test ensuring older clients ignore invoice if not yet supported.
6. Verify refund appears only when policy and order state allow it.
7. Update the relation catalog, OpenAPI, and response examples.
8. Propose a timeline to deprecate old relations/fields/error codes.

## Completion Criteria

You are ready to review client compatibility when you can identify the runtime contract clients depend on; distinguish additive from breaking changes; verify media types, payloads, relations, URI templates, pagination, affordances, and error contracts; confirm authorization/caching do not leak links; and run both producer and consumer tests across real traversal flows.

A compatible HATEOAS API does not require clients to know all URLs upfront. It requires the server to preserve published semantics, provide consistent relations, and allow clients to discover new capabilities without breaking on unfamiliar information.

## Official References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring Boot – Spring HATEOAS support](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [IANA – Link Relation Types](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
