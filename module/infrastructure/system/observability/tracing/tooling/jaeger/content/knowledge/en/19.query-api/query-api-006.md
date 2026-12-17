# Distinguishing Stable, Internal, and Deprecated APIs

When integrating applications with Jaeger v2, you must know which APIs are published for long-term client consumption, which ones are purely internal to the Jaeger UI or components, and which ones are marked deprecated. An endpoint returning JSON successfully today is not enough to prove it is a public contract. Relying on an internal API means a single Jaeger upgrade can break the client even while the system itself continues running normally.

These three statuses describe an API's commitment level and lifecycle:

- **Stable:** a published interface with compatibility guarantees under the project's or release's policy.
- **Internal:** an interface serving internal operations, with no commitment to external consumers.
- **Deprecated:** an interface that may still function but is recommended to be phased out in favor of an alternative.

Do not infer status solely from the HTTP method, route name, `/api` prefix, protobuf files, or the fact that the Jaeger UI calls that endpoint. Always inspect API documentation, schemas, release notes, and the actual Jaeger v2 version deployed.

## 1. Query APIs Differ from Telemetry Ingestion APIs

Jaeger v2 has two interface groups that are often confused:

1. **Ingestion API:** accepts spans from SDKs, agents, or Collectors. With OpenTelemetry, the common protocol is OTLP over gRPC or HTTP.
2. **Query API:** searches traces, retrieves traces by ID, and queries related data for display or investigation tools.

For example, OTLP/HTTP traces commonly use the `/v1/traces` path to send data into the receiver. That is a telemetry ingestion API, not a trace search API. The Query API has a different purpose: accepting search criteria or a trace ID and returning stored data.

~~~text
Instrumented application
       |
       | OTLP Export
       v
Jaeger v2 receiver
       |
       v
Processor / storage exporter
       |
       v
Trace storage
       |
       v
Jaeger Query service
       |
       | Query API
       v
Jaeger UI / internal tools / supported clients
~~~

An endpoint belonging to the Query service does not automatically indicate whether it is stable or internal. You must verify the published contract and intended audience for that specific endpoint.

## 2. What Is a Stable API?

A stable API is an interface published by the vendor or project for external consumers, with compatibility expectations documented in an API policy or version documentation. Stability may cover:

- Paths and HTTP methods.
- Request parameters and data types.
- Response schemas and field semantics.
- Status codes and error representations.
- Pagination rules, result limits, and ordering.
- Authentication, authorization, and transport security.
- Backward-compatible behavior across supported upgrades.

Stable does not mean the API will never change. It means changes must follow the compatibility, versioning, and announcement policies published by the project. An API may add optional fields while preserving compatibility; changing field meaning, removing fields, or altering semantics can constitute a breaking change.

### Evidence to Confirm Stability

Before integrating, look for the following evidence:

1. The API is listed in official documentation for the exact product and release.
2. Public schemas or contracts exist, such as OpenAPI or protobuf definitions supported by the project.
3. Documentation specifies versioning, compatibility scope, or change policies.
4. The API includes clear request/response examples and semantics.
5. Release notes document changes affecting consumers.
6. The project does not mark the endpoint or operation as internal, experimental, or deprecated.

A schema file inside a repository is not necessarily a publicly supported API. Verify whether that file is published as a consumer contract or is purely an implementation detail.

## 3. What Is an Internal API?

An internal API is an interface used by components inside a product to coordinate with one another or by the UI to drive its own views. An endpoint might be served over HTTP and return stable-looking JSON for months, yet that creates no compatibility commitment.

Common cases include:

- Endpoints the Jaeger UI calls to load service lists, operations, or traces.
- Endpoints dedicated to a specific internal page or widget.
- Debug routes, component status endpoints, or configuration info endpoints.
- Inter-component APIs used only within the same distribution.
- Experimental endpoints not yet published for external integration.

Not every route used by the UI is automatically internal; nor is every route prefixed with `/api` automatically stable. Classification must rely on project documentation and commitments. If documentation describes an endpoint solely as a UI backend without mentioning external consumers, treat it as an internal dependency unless confirmed otherwise.

### Risks of Using Internal APIs

- Routes or response fields may change between releases.
- The UI may call multiple endpoints in an undocumented sequence.
- A field may exist solely for rendering and lack stable business semantics.
- The endpoint may require UI cookies, CSRF tokens, or sessions.
- Routes may move when the UI is refactored.
- The endpoint may lack protection or rate limiting suited for external clients.

Never treat requests copied from browser Developer Tools as a production integration contract without verifying that the API is supported.

## 4. What Is a Deprecated API?

A deprecated API is an interface the project has announced should no longer be used. It may continue working to support legacy systems during a transition window, yet new consumers must not start depending on it.

Deprecated does not mean removed. The lifecycle typically follows these stages:

~~~text
Stable / supported
        |
        | deprecation notice
        v
Deprecated
        |
        | transition period
        v
Removed / unsupported
~~~

The interval between deprecated and removed depends on project policy and release cadence. Do not assume a fixed number of releases for migration. Read deprecation notices, release notes, and migration guides.

An API may be deprecated because:

- A newer replacement API offers a better contract.
- The old API no longer fits the architecture or data model.
- The old API hinders security or scalability.
- The project aims to standardize protocols and reduce maintenance surface.
- The API exists solely for backward compatibility with an earlier version.

## 5. Comparing the Three Statuses

| Criterion | Stable | Internal | Deprecated |
|---|---|---|---|
| Purpose | Supported consumer usage | Internal coordination or serving UI | Temporary maintenance for legacy consumers |
| Compatibility commitment | Yes, per published policy | None by default | May remain during transition, per notice |
| Use for new integrations | Yes, after verifying version | Avoid | Should not use |
| Breaking changes | Governed by versioning/policy | May occur unannounced | Subject to scheduled removal |
| Documentation | Public contract | Possibly implementation docs only | Notice and replacement if provided |
| Operational action | Pin version and test contract | Replace with a supported API | Plan migration |

When status information cannot be found, do not mark it stable by default. Record it as **unverified** and consult project owners or inspect exact release documentation before moving into production.

## 6. Evaluating Common Query Routes

In many Jaeger deployments, you may encounter routes such as:

~~~text
GET /api/services
GET /api/operations?service=<service-name>
GET /api/traces?service=<service-name>
GET /api/traces/<trace-id>
GET /api/dependencies
~~~

These routes are examples of query operations commonly seen in Jaeger Query/UI. Do not treat this list as an assertion that every route shares the same stability level across all Jaeger v2 releases. Route names, parameters, response schemas, and supported capabilities must be verified against the documentation or schemas of the exact deployment.

When evaluating a route, answer:

- Is the route documented publicly for external consumers, or only called by the UI?
- Do request parameters have a clear contract and bounds?
- Is the response schema versioned or published?
- Has the API changed across release notes?
- Is there a replacement route or deprecation notice?
- Is the endpoint protected by appropriate authentication and authorization?

Specifically, do not infer API stability merely because a path has existed for a long time or been called by the Jaeger UI across many releases.

## 7. Reading OpenAPI, Protobuf, and Release Documentation

Contract specifications can help clarify API scope:

### OpenAPI

OpenAPI can describe HTTP paths, methods, parameters, response schemas, and security schemes. When an official OpenAPI spec exists, inspect:

- Specific paths and operations.
- Parameters, requestBody, and responses.
- Response schemas and data types.
- Security requirements.
- Versions or server URLs.
- The `deprecated: true` flag if an operation is marked deprecated.

Not every internal endpoint has an OpenAPI spec. Conversely, an OpenAPI file auto-generated from code is not necessarily a public support commitment; inspect release docs and ownership.

### Protobuf

Protobuf definitions describe messages and RPC services. Inspect:

- Package and service names.
- Published RPC methods.
- Field numbers and field types.
- Comments regarding stability or experimental status.
- Deprecation annotations if present.
- Schema compatibility rules across releases.

Do not modify or reuse removed field numbers in schemas managed by the project. Consumers must use compatible client stubs and verify RPC semantics, not rely solely on compilation succeeding.

### Release Notes and Migration Guides

Release notes highlight actual per-version changes; migration guides explain how to move off legacy APIs. When evaluating an endpoint, check the running release, the planned target release, and every intermediate release for relevant changes.

## 8. Distinguishing Deprecated APIs from Removed Endpoints

These statuses are not identical:

- Deprecated: the API still exists, yet should not be used for new integrations.
- Removed: the API is no longer provided or supported in the current release.
- Unsupported: the endpoint might still happen to respond, yet the project commits to neither bug fixes nor compatibility.

An endpoint may not be removed yet while already being unsupported. Therefore, observing a successful response does not prove continued supportability.

If the API emits HTTP `Deprecation` or `Sunset` headers, record that information. However, not all projects emit these headers. Absence of such headers does not prove an API is not deprecated; release notes and documentation remain essential sources to check.

## 9. Designing Clients to Depend Only on Required Contracts

When writing a Jaeger query client:

- Create a dedicated adapter for Jaeger Query to isolate endpoint changes.
- Call only APIs whose status and supported version are verified.
- Use explicit data types for requests/responses.
- Do not depend on internal fields used solely for UI rendering.
- Enforce timeouts, response limits, and controlled retries.
- Handle HTTP statuses, gRPC errors, and empty responses per contract.
- Encode trace IDs and query parameters properly.
- Never log tokens, sensitive headers, or full trace payloads.
- Pin server/client versions in deployment environments.

Example of a simple application-layer adapter:

~~~text
Business service
      |
      v
TraceQueryAdapter
      |
      +-- JaegerQueryClient
      |       |
      |       +-- documented query operation
      |
      +-- response mapping
      |
      v
Application DTO
~~~

Business services should not scatter Jaeger URLs and JSON fields across the codebase. An adapter centralizes API changes or backend migrations in one place while keeping domain models independent of Jaeger's specific schema.

## 10. API Call Example and Contract Verification

A `curl` command can verify a query operation in a test environment:

~~~bash
curl --fail-with-body \
  --get "https://jaeger.example.internal/api/traces" \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "limit=20"
~~~

The path and parameters in this example merely illustrate a common query pattern. Replace them with routes confirmed in the exact release's documentation. If the endpoint requires authentication, supply credentials via a secret manager or environment mechanism; never put tokens directly into shell history.

When verifying responses:

1. Confirm HTTP status and content type.
2. Confirm the response matches the expected schema.
3. Check behavior when no results exist.
4. Check behavior when the service or trace ID does not exist.
5. Check query limits and pagination.
6. Check authentication, authorization, and rate-limit errors.
7. Save contract tests as evidence for the running server version.

Do not treat one successful `curl` call as full proof of API stability. It only proves the endpoint works in the current environment and version.

## 11. Contract Testing and Compatibility Verification

Contract tests verify that client and server still agree on requests/responses. A test suite should cover:

| Case | What to Verify |
|---|---|
| Service query | Response schema and service names |
| Operation query | Parameters and behavior when service does not exist |
| Trace search | Time range, limit, duration, and tag filters |
| Get trace by ID | Trace ID, span hierarchy, timestamps, and status |
| No results | Empty response per contract, not confused with server error |
| Invalid input | Error codes and error details |
| Unauthorized | Authentication/authorization behavior |
| Large results | Pagination, limits, and timeouts |
| Jaeger upgrade | Whether old client works with new release within support window |

If an API lacks an official contract, internal contract tests can lower risk yet do not turn an internal API into a stable one. Document clearly that those tests depend on implementation details and must be re-run during upgrades.

## 12. Planning When an API Is Deprecated

When discovering that an API in use is deprecated:

1. Locate all consumers calling the API.
2. Record the current Jaeger version and planned upgrade version.
3. Read the notice to identify the reason, deadline, and replacement API.
4. Compare request/response semantics between the old and new APIs.
5. Build a new adapter or client version to isolate the migration.
6. Write contract tests for both old and new paths during transition if both still work.
7. Run parallel or shadow queries when needed to compare results.
8. Shift traffic gradually and monitor errors.
9. Remove legacy code after confirming zero remaining consumers.
10. Update documentation, dashboards, and runbooks.

Do not swap only the URL. A newer API may alter pagination, duration semantics, time ranges, statuses, or response structures. Compare data and behavior rather than checking only for HTTP 200.

## 13. Handling Clients Dependent on Internal APIs

If a client currently calls an internal Jaeger UI endpoint:

- Look for a supported public API that fulfills the same goal.
- If no replacement API exists yet, evaluate maintaining an adapter compatible with a pinned Jaeger version.
- Do not expose internal endpoints to the Internet or user networks merely for integration convenience.
- Restrict access and configure timeouts/rate limits at the gateway.
- Write contract tests against the relied-upon behavior.
- Review release notes prior to every upgrade.
- Prepare a rollback plan if routes or responses change.

If the integration only needs to look up traces, identify the exact minimal operations required instead of mimicking every endpoint the UI calls. Fetching a trace by ID or searching by service and time range may suffice. A smaller scope reduces reliance on internal details.

## 14. Securing the Query API

Traces often carry sensitive operational data: URLs, exceptions, database attributes, user identifiers, or internal metadata. Query APIs must be protected commensurately with data sensitivity.

- Enable TLS between clients, ingress, and the Query service.
- Use authentication suited to the environment.
- Enforce authorization per service, tenant, or user group if supported by the system.
- Never expose debug/internal endpoints publicly.
- Cap time ranges, result counts, and request rates.
- Control CORS if browser clients access the API directly.
- Avoid logging full trace responses.
- Record audit logs for sensitive queries when required by governance.

An API being stable does not imply the endpoint includes authentication or authorization out of the box. Contract stability and security are separate concerns.

## 15. Diagnosing Integration Failures

| Symptom | Possible Cause | How to Check |
|---|---|---|
| 404 after upgrade | Route changed or was removed | Compare release notes and API contract |
| 200 but client fails to parse | Response schema changed | Inspect content type and schema |
| UI works while custom client fails | Client calls internal endpoint or lacks session/headers | Identify contract and authentication |
| Valid Trace ID returns not found | Trace expired retention, wrong backend queried, or wrong ID encoding | Check storage, time range, and request |
| Query returns incomplete results | Limit/pagination, sampling, or incomplete trace data | Check parameters and trace completeness |
| Legacy API works with warnings | Endpoint is deprecated | Find migration guide and plan replacement |
| Client breaks after server version change | Breaking change or client/server mismatch | Run contract tests and diff schemas |
| Query is slow or times out | Wide time range, large results, or overloaded backend | Bound query and check Query/storage metrics |
| 401/403 | Missing, invalid, or under-privileged credentials | Check identity and policies |

During investigation, capture request method/path, status, server version, and correlation ID if present. Never store tokens or sensitive trace payloads in tickets or logs.

## 16. API Triage Workflow Before Production

For each endpoint a client intends to use:

1. Record the business purpose of the operation.
2. Record method, path/RPC, and request/response schemas.
3. Identify the documentation source and applicable release.
4. Check status: stable, internal, experimental, or deprecated.
5. Check versioning and compatibility policy.
6. Identify authentication, authorization, and query limits.
7. Run contract tests against the running server version.
8. Test against the planned target server version.
9. Document replacement options and rollback plan.
10. Store findings in the client's integration documentation.

An inventory table can be used:

| Field | Contents |
|---|---|
| API operation | Business name, e.g., search traces |
| Endpoint | HTTP method/path or RPC method |
| Jaeger version | Verified version |
| Status | Stable / Internal / Deprecated / Unverified |
| Evidence | Links to docs, schemas, or release notes |
| Consumer | Calling service or tool |
| Replacement | Alternative API if deprecated |
| Test | Contract tests and tested versions |

## 17. Pre-Release Client Checklist

- OTLP ingestion and the Query API are clearly distinguished.
- Every endpoint has documentation or contract evidence for the exact release.
- Internal routes are not used merely because the Jaeger UI calls them.
- Deprecated APIs have a migration plan.
- Request/response schemas are verified with contract tests.
- Clients handle timeouts, errors, empty responses, and pagination.
- Server versions are pinned or have a verified compatibility range.
- Authentication, authorization, and TLS are configured.
- Query time ranges and result limits are bounded.
- Logs do not contain credentials or sensitive trace payloads.
- Testing is performed prior to Jaeger upgrades.
- Adapters and rollback plans exist if contracts change.

## 18. Conclusion

Stable, internal, and deprecated describe three distinct levels of commitment. Stable APIs are published for consumers under a compatibility policy; internal APIs serve internal operations and can change without commitment; deprecated APIs may still function yet should be replaced according to the project's roadmap.

In Jaeger v2, cleanly separate OTLP ingestion from the Query API, verify each route or RPC against documentation for the running release, and run contract tests before integrating. Never treat an `/api` prefix, an HTTP 200 response, or the Jaeger UI calling a route as proof of API stability. Clients should rely on supported contracts, isolate access behind adapters, and prepare migration plans ahead of Jaeger upgrades.