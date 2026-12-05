# Next Steps in Learning

Completing Spring HATEOAS equips you to design REST APIs that clients can discover and navigate via hypermedia. You have learned how to represent resources, build links, organize collections and pagination, use HAL, advertise affordances, integrate controllers/assemblers, and test link contracts. The next step is bringing those skills into an API with security, governed contracts, runtime observability, and reliable operations.

Spring HATEOAS is one piece of API design. It helps the server describe discoverable resources and actions; it does not by itself replace authentication, authorization, validation, versioning, error handling, caching, or operations. Continue learning these topics in an order driven by your API's risks and practical needs.

## Capabilities You Have Built

In the Spring HATEOAS module, you have covered the following skill groups:

| Skill group | What you learned | Outcomes you can deliver |
| --- | --- | --- |
| REST and hypermedia fundamentals | Resources, representations, uniform interface, and the role of links | APIs that let clients discover next paths |
| Representation models | RepresentationModel, EntityModel, CollectionModel, and PagedModel | Responses with body and navigation metadata |
| Link relationships | Relations, self links, URI templates, controller links, and custom relations | Links with stable semantics and minimal hard-coded URIs |
| Assembly | RepresentationModelAssembler, model processors, and entity links | Reusable representation-building logic |
| HAL and media types | _links, _embedded, CURIE, HAL-FORMS, and content negotiation | Hypermedia responses in published formats |
| Collections and search | Pagination, sorting, filtering, and search links | Controlled client browsing over large datasets |
| Spring integration | Spring MVC, WebFlux, and Spring Data REST | Hypermedia working across different endpoint styles |
| Contracts and quality | Link tests, security links, caching, performance, and error documentation | APIs that can be verified and explained to clients |
| Practical design | Bounded embeds, anti-patterns, and an API root project | Ability to choose links/embeds based on usage needs |

Use these capabilities as your foundation. There is no need to memorize every framework class; what matters is choosing the right model, finding the right API docs, and proving responses work through tests.

## Next Learning Roadmap

The sequence below progresses from securing actions to contract governance and operations. You can adjust depth based on a backend, platform, or API integration role.

### 1. Spring Security and Action-Level Authorization

This is a high-value next step because hypermedia often advertises actions clients can perform.

Study:

- Authentication, principals, authorities, scopes, and role mapping.
- Method security with authorization rules in services/controllers.
- Authorization by resource, tenant, and ownership.
- How responses vary links or affordances by principal.
- The difference between omitting an action link and rejecting a request at the endpoint.
- Re-checking permissions when receiving requests because links may be stale or cached.

Practice with the order workflow:

| State / permission | Expected representation |
| --- | --- |
| PENDING and caller has cancel permission | Cancel action link is present |
| PENDING but caller lacks cancel permission | Cancel is not advertised |
| SHIPPED | Cancel is not advertised |
| Caller not allowed to read order | Endpoint returns status per security policy; no order data leaked |

Do not treat hiding links as a security mechanism. Clients can construct URIs themselves or replay previously received links; the server must verify principal, permissions, tenant, and business state on every request.

**Deliverable to complete:** an endpoint whose action links vary by permissions and state, with tests for both allowed and denied cases.

### 2. API Contract Management and Compatibility

Hypermedia reduces coupling to specific URIs, yet clients still depend on relation semantics, representation schemas, media types, and business rules.

Study:

- Designing OpenAPI specs to describe requests, responses, media types, and error schemas.
- Relation naming conventions and relation URI management.
- Profile links and documentation describing representation semantics.
- Rules for adding, removing, or changing fields in responses.
- Backwards-compatibility and deprecation policies.
- Distinguishing internal URI changes from contract changes observable by clients.

A controller mapping change can usually be reflected automatically by link builders. However, renaming a relation from `cancel` to `revoke` or changing what `status` means is a contract change; clients may have to adapt.

When reviewing an API change, ask:

1. Can older clients still read the representation?
2. Do existing relations still carry the same semantics?
3. Have advertised actions changed their execution preconditions?
4. Are media types and profiles still accurate?
5. Do error responses and HTTP statuses alter how clients recover?

**Deliverable to complete:** an OpenAPI document with matching HAL/Problem Details schemas, a relation catalog, and deprecation rules for at least one endpoint.

### 3. Contract Testing and Client Navigation Testing

Assembler unit tests only prove a model is constructed properly in isolation. Integration tests must prove the server serializes the right media type, emits expected relations, and produces callable hrefs.

Study:

- MockMvc or WebTestClient for HTTP endpoints.
- Discovery-flow tests: extracting hrefs from responses and calling those hrefs.
- Verifying relations, embedded relations, media types, and pagination links.
- Consumer-driven contract testing when multiple clients integrate with an API.
- Testing compatibility across server and client versions.
- Security testing across principals, tenants, and resource states.

Prefer testing semantics over locking down full URLs. If mappings change while relations stay accurate and new hrefs work, hypermedia clients should continue functioning.

**Deliverable to complete:** an integration test suite traversing from the API root to collections, items, related resources, and action endpoints without assembling child URIs manually.

### 4. Error Handling and Resilience

Clients need to know why an action failed and what to do next. Explore further:

- RFC 9457 Problem Details and application/problem+json.
- Distinguishing 400, 401, 403, 404, 409, 412, 422, 429, 500, and 503.
- Stable error type URIs and schema-defined extension members.
- Retries, backoff, jitter, Retry-After, and idempotency.
- Trace IDs linking error responses to logs.
- How clients refresh resources and re-discover action links after 409 or 412.

A `cancel` link might appear while an order is `PENDING`. Before the client sends the request, another process might transition the order to `SHIPPED`. The server must return a clear conflict error; the client reloads the resource and reads the updated action links.

**Deliverable to complete:** an error catalog with type URIs, statuses, codes, example responses, retry semantics, and tests for core business errors.

### 5. Observability and API Operations

Once an API is deployed, you need visibility into where requests flow, which links are used, which step errors occur at, and which layer causes slow responses.

Study:

- Structured logging and correlation/trace IDs.
- Metrics for request count, latency, error rate, and saturation.
- Distributed tracing across gateways, controllers, services, and databases.
- Spring Boot Actuator and Micrometer.
- OpenTelemetry and trace context propagation.
- Dashboards, alerts, and API SLOs.

Do not put high-cardinality order IDs, user IDs, or tenant IDs into metric tags. Use controlled logs/tracing to investigate specific requests; metrics should use bounded-cardinality dimensions.

For HATEOAS APIs, you can also observe invoked relation/action types and action outcomes, while avoiding logging sensitive payloads or tokens.

**Deliverable to complete:** a dashboard showing p50/p95/p99 latency, throughput, error rates, and traces of a request spanning multiple components.

### 6. Caching, Performance, and Scalability

Links and embedded data are part of the representation. Consequently, caching and performance must account for both data and hypermedia.

Reinforce:

- Cache-Control, ETag, Last-Modified, and conditional GETs.
- Vary and content negotiation.
- Cache keys for responses depending on principal, tenant, or query parameters.
- Invalidation when related resources change.
- DTO projections, batch fetching, and avoiding N+1 queries.
- Bounded pagination, payload size, and link counts.
- Profiling CPU, allocations, serialization, and database queries.

If a response contains permission-dependent action links, do not share cached representations across principals. If a response embeds a customer preview, validators must reflect changes to that preview rather than only the order version.

**Deliverable to complete:** a paginated collection endpoint with query counts bounded per page size, accurate ETags for the representation, and a cache policy that never leaks personalized links.

### 7. Media Types and Client Interaction Experience

When clients need to know how to submit data to execute actions, dive deeper into:

- HAL-FORMS and affordance metadata.
- Form templates, methods, content types, and input properties.
- Content negotiation across multiple media types.
- Profiles and semantic documentation.
- When to use plain HAL links versus affordances or forms.

HAL links tell clients they can navigate to a URI. HAL-FORMS can additionally describe how to submit data for an operation. You do not need form metadata on every endpoint; choose based on how much input contract discovery clients require.

**Deliverable to complete:** an action with form metadata telling clients the method, target, and input fields to send, along with serialization and content negotiation tests.

### 8. Deploying Behind Reverse Proxies and API Gateways

Absolute links are generated from request context. In production, gateways or reverse proxies can alter host, scheme, port, and context path.

Study:

- Forwarded and X-Forwarded-* headers.
- Configuring trusted proxies and avoiding trusting headers from untrusted sources.
- Context paths and base paths when deploying multiple services.
- API gateway routing and authentication propagation.
- CORS, TLS termination, and public URLs.
- Testing links when the application runs under a different prefix or host.

An API that works on localhost but emits internal hrefs behind a gateway is not ready for external clients. Test public URLs in a production-like environment.

**Deliverable to complete:** run the API behind a gateway or reverse proxy and verify all hrefs use the accurate public scheme, host, and base path.

## Capstone: Upgrading the Order Management API

Use the API root project you built as a foundation. Expand along a complete business workflow rather than adding disconnected links.

Target flow:

1. Client calls the API root and discovers orders, customers, and search.
2. Client follows the link to the collection, using pagination and filters.
3. Client opens an order and reads status, customer link, and action links.
4. Action links vary by order status and principal permissions.
5. Client submits action requests following affordance or form contracts.
6. Server re-verifies permissions and state; returns success or Problem Details.
7. Client refreshes the resource after conflicts and discovers updated action links.
8. Metrics, traces, cache validators, and contract tests safeguard operations.

### Functional Requirements

| Area | Requirement |
| --- | --- |
| API root | Has self, orders, customers, and search |
| Collection | Has pagination, sorting/filter links, and up |
| Order | Has self, customer, and relation to items |
| Action | cancel appears only when state and permissions allow |
| Security | Authorization by principal and tenant |
| Error | Uses Problem Details with stable type URIs and codes |
| Documentation | OpenAPI describes media types, relations, and errors |
| Testing | Tests follow hrefs, security, action, and error contracts |
| Operations | Has traces, metrics, cache policies, and query-count guards |

### Implementation Order

1. Keep the API root and collection links working.
2. Add authentication and authorization for resources.
3. Add action links matching the order state machine.
4. Build action endpoints and Problem Details.
5. Add pagination, search, and payload bounds.
6. Describe the contract with OpenAPI and relation docs.
7. Write integration/contract tests following client flows.
8. Add metrics, tracing, caching, and test behind a gateway.

Each step should include one small change, one test proving behavior, and one updated response example. This approach helps catch inconsistencies in relations, permissions, or state early.

## Choosing Next Topics by Career Goal

| Goal | What to study next |
| --- | --- |
| Backend API developer | Spring Security, Spring Data JPA, validation, transactions, and contract testing |
| API/platform engineer | OpenAPI governance, gateways, observability, caching, and SLOs |
| Integration engineer | HAL/HAL-FORMS, client navigation, media type negotiation, and consumer contracts |
| Technical lead/architect | API evolution, relation semantics, security models, compatibility, and architecture decision records |
| Performance engineer | Query planning, batch fetching, profiling, serialization, and load testing |

You do not need to learn every track at once. Pick a real API or capstone as the centerpiece, then add topics that address its highest risks.

## Self-Assessing Readiness

Answer the following questions by pointing to proving code, responses, or tests:

1. Can clients start from a single URI and discover collections without hard-coding child URIs?
2. Are relation names stable and clearly documented?
3. Are assemblers decoupled from database queries and business logic?
4. Do embedded resources bound size, depth, and access permissions?
5. Do action links reflect current permissions and state?
6. Do endpoints re-check permissions upon receiving requests?
7. Can clients classify errors by type/code rather than parsing detail text?
8. Do tests follow actual hrefs and verify media types?
9. Does caching account for principal, tenant, embedded data, and links?
10. Are metrics and traces sufficient to diagnose slow or failed requests?
11. Can the API change mappings while clients still navigate?
12. Do OpenAPI and relation docs accurately reflect running responses?

If you cannot answer a question with evidence yet, turn it into a small task in the capstone.

## Signs You Are Ready to Use Spring HATEOAS in Production Projects

You are ready to apply these skills in a project when:

- You can explain why a resource needs a link or an embedded preview.
- You build links from controller mappings or appropriate URI templates.
- You organize representations and collections using appropriate models/assemblers.
- You do not treat links as an authorization mechanism.
- You can verify relations and navigation with integration tests.
- You know how to handle errors, caching, content negotiation, and URLs behind gateways.
- You can explain trade-offs among HAL, HAL-FORMS, and plain JSON responses.

A good API does not need many links. It needs to advertise the right relationships helping clients complete tasks, keep contracts evolvable, and protect every action on the server side.

## Recommended Resources for Further Study

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/)
- [Spring Boot Reference](https://docs.spring.io/spring-boot/reference/)
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/)
- [Spring Framework Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/)

## Conclusion

Spring HATEOAS provides tools to represent resources and navigability via hypermedia. After this module, the natural progression is combining hypermedia with authorization, contract management, client testing, error handling, observability, caching, and production deployment. Continue with a stateful business API involving multiple user roles; use the capstone to validate every decision with responses, tests, and operational metrics. When clients can discover the right actions, the server protects those actions, and the team can observe, test, and evolve the contract, you have turned Spring HATEOAS knowledge into operational API design capability.
