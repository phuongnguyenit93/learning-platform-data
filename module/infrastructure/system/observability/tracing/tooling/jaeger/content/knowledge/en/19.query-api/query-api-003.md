# JSON/HTTP v3 API and Versioned OpenAPI Contracts

Jaeger v2 provides a query API for applications, dashboards, and operational tools to read stored traces. When integrating via JSON/HTTP v3, clients must understand API paths, request/response structures, trace data representations, error rules, and server version compatibility. OpenAPI is the machine-readable contract describing these details; it allows teams to inspect endpoints, generate clients, and detect breaking changes before upgrading.

Three versioning concepts must be kept distinct:

- **Jaeger release version:** the server software version, such as a Jaeger v2.x release.
- **HTTP API version:** the version of the interface called by clients, such as paths namespaced under `/api/v3`.
- **OpenAPI specification version:** the format version used to author the OpenAPI document, such as `3.0.x` or `3.1.x`.

API v3 does not imply the server must be release version 3, and OpenAPI 3.1 does not mean the HTTP API is v3. Clients must pin against the actual API contract published by the server rather than inferring from product names.

Jaeger v2 is built on the OpenTelemetry Collector component model. The Query Service provides the API to read data from storage; the UI typically calls this API. Endpoints, schemas, OpenAPI artifacts, and compatibility levels may change depending on the Jaeger release, distribution, or packaging. Consequently, the OpenAPI specification shipped with the exact deployment is the authoritative source for concrete requests and responses.

## 1. Where Does API v3 Sit in the Architecture?

A query flow typically looks like this:

~~~text
Client / Jaeger UI / Dashboard
          |
          | HTTP + JSON
          v
Ingress / Gateway / Authentication
          |
          v
Jaeger Query Service
          |
          | storage query
          v
Trace storage
          |
          v
Trace / Resource / Span data
~~~

The Query Service receives HTTP requests, authenticates and validates parameters according to configuration, queries storage, and returns responses. The ingest path and query path are separate flows: the collector/ingester writes traces, while the Query Service reads stored traces.

The query API can serve multiple needs:

- Retrieve a trace given a known trace ID.
- Search traces by service, operation, and time range.
- Filter by duration or attributes if supported by the endpoint.
- List services and operations that have data.
- Retrieve service dependency data if supported by the backend and enabled features.

Not every Jaeger v2 distribution enables every endpoint or feature. Use the OpenAPI contract of the running server to determine what is available.

## 2. JSON/HTTP v3 and the Trace Data Model

A trace is a collection of spans linked by trace context. Each span describes an operation, carrying identifiers, timing, kind, status, attributes, events, and links. In the OpenTelemetry ecosystem, spans belong to a resource and a scope; the resource describes the service/process/deployment producing telemetry, while the instrumentation scope describes the library or instrumentation generating the span.

API v3 targets the OpenTelemetry/OTLP data model. This matters when clients migrate from an older Jaeger-specific JSON model to an OTLP-based structure. Concepts such as resource spans, scope spans, trace ID, span ID, parent span ID, status, and attributes must be read according to the API's actual schema.

A conceptual structure:

~~~text
Trace
  ResourceSpans
    Resource
      service.name
      service.version
      deployment.environment.name
    ScopeSpans
      InstrumentationScope
      Span
        trace_id
        span_id
        parent_span_id
        name
        kind
        start_time
        end_time
        attributes
        events
        links
        status
~~~

This is a conceptual diagram, not a complete JSON schema. The OpenAPI contract and OTLP schema used by the deployment govern exact field names, data types, required fields, and value representations.

### Differences When Migrating from the Older Jaeger Model

Legacy clients may expect a trace object containing a list of processes and spans in Jaeger's older structure. API v3 can return data in an OTLP structure with resource/scope grouping. Do not reuse the same parser for both models merely because both are JSON.

When migrating:

- Identify which API the client is currently calling.
- Record the legacy response schema the client depends on.
- Inspect the v3 response schema in OpenAPI.
- Map services/resources, spans, events, links, and statuses.
- Test traces that contain multiple resources or instrumentation scopes.
- Update parsers and contract tests before switching the production endpoint.

## 3. Three Version Layers to Document Explicitly

| Version Layer | Example | Meaning | Do Not Confuse With |
|---|---|---|---|
| Jaeger release | `v2.x.y` | Server and packaged components | HTTP API version |
| HTTP API | `v3` in `/api/v3` | Endpoint contract called by clients | Jaeger release major |
| OpenAPI format | `3.0.3`, `3.1.0` | Syntax of the contract document | HTTP API v3 |
| OTLP/protobuf schema | Corresponding schema version | Telemetry structure exchanged | OpenAPI format version |

A Jaeger v2 release can expose API v3. An OpenAPI 3.0 document can describe the `/api/v3` API paths. When writing integration documentation, always record the Jaeger release, API version, and OpenAPI format version together.

## 4. OpenAPI as the Client Contract

OpenAPI describes an API in a structured document. Depending on the OpenAPI version, the document typically includes:

- `openapi`: the OpenAPI format version.
- `info`: published API title, description, and version.
- `servers`: base URLs or server variables.
- `paths`: endpoints, HTTP methods, and operations.
- `parameters`: path, query, header, or cookie parameters.
- `requestBody`: schema of the request body.
- `responses`: status codes, headers, and response schemas.
- `components`: reusable schemas, parameters, responses, and security schemes.
- `security`: authentication requirements at the API or operation level.

Client generators read the contract to produce methods, data types, and error models. Reviewers can also diff two OpenAPI specs to spot removed endpoints, changed field types, or altered responses.

### OpenAPI Is Not the Implementation

The document describes the published contract, whereas server code implements that contract. If an OpenAPI artifact is stale or does not match the running binary, generated clients may call wrong endpoints or misdecode responses.

Identify the artifact source:

1. Documentation/API specification published alongside the Jaeger release.
2. Artifacts produced by the distribution or image build.
3. A runtime endpoint serving OpenAPI if the deployment exposes one.
4. An OpenAPI copy stored by the platform team alongside deployment configuration.

Do not assume every Query Service exposes an OpenAPI file at a fixed URL. Locate it in the release/distribution documentation or inspect packaged artifacts. If a gateway rewrites paths, server URLs in OpenAPI may also need adjustment for clients.

## 5. Identifying the Correct Base URL and API Path

A request typically combines base URL, API path, query parameters, and headers:

~~~text
https://tracing.example.internal
  + /api/v3
  + /traces/{trace_id}
~~~

Where:

- **Base URL:** address of the Query Service or gateway accessed by the client.
- **API path:** namespace and resource path defined in OpenAPI.
- **Path parameter:** identifier embedded in the URL.
- **Query parameter:** filter criteria, pagination, or result limits.
- **Header:** content negotiation, authentication, request correlation, and required metadata.

The example path `GET /api/v3/traces/{trace_id}` only illustrates retrieving a single trace. Verify exact operations, parameter names, trace ID formats, and response schemas in the server's OpenAPI artifact. If a reverse proxy mounts the API under an additional prefix, configure the corresponding base path.

### Do Not Concatenate URLs with Arbitrary Strings

Clients should use a URL builder to encode path and query values properly. Tag values containing spaces, Unicode characters, `&`, `=`, or JSON must be URL-encoded. Concatenating strings directly can turn a value with special characters into an unintended query parameter or a malformed request.

Never put secrets, tokens, or personal data in query strings. URLs routinely appear in proxy logs, browser histories, and gateway telemetry.

## 6. Content Negotiation and JSON Encoding

HTTP clients typically use `Accept` to specify the response format and `Content-Type` to describe the request body. For JSON APIs, common headers look like:

~~~http
Accept: application/json
Content-Type: application/json
~~~

Only send `Content-Type` when the request includes a body. Some operations may not accept a JSON body or may use a different encoding; the OpenAPI operation is the authoritative source.

If the JSON schema is mapped from Protocol Buffers, JSON representation may follow ProtoJSON rules:

- Field names may use lowerCamelCase.
- Enums may be represented by enum names.
- Bytes fields are typically represented as base64.
- Certain 64-bit integer fields may be represented as decimal strings.
- Default or unset fields may follow different rules depending on the schema/runtime.

Do not convert trace IDs or span IDs between hex and base64 without verifying which field is being handled. An identifier in a URL may use hex, whereas a bytes field in a JSON body follows protobuf JSON mapping rules. Two representations may look different while encoding the same binary data.

### Timestamps and Durations

Telemetry timestamps often have higher precision than milliseconds. Clients should not parse them into standard JavaScript numbers if the schema requires preserving 64-bit values or nanosecond precision. Use appropriate types such as 64-bit integers, decimal strings, or a time library with the required precision.

Durations may be represented as nanoseconds or a schema-specific duration format. Do not assume every API returns durations in milliseconds. Check `type`, `format`, descriptions, and examples in OpenAPI before converting.

## 7. Common Operation Groups

Exact operation names and routes must be taken from your deployment's OpenAPI specification. Functionally, the query API can generally be grouped into:

| Group | Purpose | Data Client Must Handle |
|---|---|---|
| Trace retrieval | Fetch a trace by identifier | Trace ID, resource, scope, and spans |
| Trace search | Search traces by service, time, or criteria | Multi-trace results, limits, and pagination if available |
| Service listing | Retrieve list of services with data | Service names and metadata if present |
| Operation listing | List operations for a service | Operation names and filters |
| Dependency query | Inspect service-to-service relationships | Edges, time ranges, and dependency metrics if supported |
| Health/readiness | Check endpoint status | Health status per deployment contract |

Do not assume every operation exists in every storage backend. Some queries depend on indexes, dependency data, or enabled features. OpenAPI describes the exposed endpoints, while storage/backend documentation explains operational limits.

## 8. Querying a Trace by ID

A trace ID is usually the starting point when an application log or error already provides the trace ID. The client should:

1. Validate that the trace ID has the correct length and encoding per the API.
2. Encode the value safely into the URL path.
3. Send the request to the trace-retrieval operation.
4. Handle status codes per contract.
5. Parse the response according to the v3 schema.
6. Verify the trace contains expected resources and spans.

Illustrative request example:

~~~bash
curl --fail-with-body \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  'https://tracing.example.internal/api/v3/traces/<TRACE_ID>'
~~~

The path, authentication scheme, and whether the endpoint requires a gateway prefix must be adapted to OpenAPI and deployment configuration. Never put real tokens in shell history or shared documentation.

A trace can contain multiple resource groups or scope groups. Clients should not assume a trace has only one service or a flat list of spans. When rendering timelines, preserve parent span relationships, links, events, and resource attributes if the UI needs full analysis.

## 9. Searching Traces by Criteria

Search APIs typically require scoping to prevent overly broad queries. Criteria that may appear in the contract include:

- Service or resource identity.
- Operation name.
- Start/end time or time range.
- Minimum/maximum duration.
- Span status or error attributes.
- Tags/attributes searchable in the backend.
- Trace count limit or pagination token.

These are conceptual query categories, not a list of required parameters. Field names, data types, time units, tag encodings, and pagination rules must be read from OpenAPI.

### Time Range

Clients must standardize timezones and timestamp units. Send absolute timestamps in the format required by the contract rather than relying on the client machine's local timezone. If the API uses Unix timestamps, clarify whether units are seconds, milliseconds, or nanoseconds.

### Duration Filter

Durations are commonly used to locate slow traces. Check whether the schema accepts a duration string, an integer, or a min/max pair. Do not assume `1s` equals an integer `1` if OpenAPI specifies nanoseconds.

### Tag/Attribute Filter

Attributes may be string, boolean, integer, double, or complex types depending on the OTLP schema. Clients must preserve data types and escape JSON properly. A backend may only support searching on a fixed set of fields or indexes; a valid API call does not guarantee every attribute is searchable.

## 10. Pagination, Result Limits, and Timeouts

Search queries can return many traces. If the API supports pagination, the client must follow the exact mechanism defined in OpenAPI: page token, cursor, offset/limit, or another continuation mechanism.

Principles:

- Set reasonable result limits.
- Do not assume a response contains all results if a continuation token is present.
- Pass the token unchanged when fetching the next page.
- Stop when no token remains or the goal is reached.
- Avoid raising limits excessively as a substitute for pagination.
- Set timeouts appropriate to query type and response size.

If the API does not support pagination for the operation being used, the client must bound the time range and filter criteria to avoid pulling huge responses. Do not invent `page` or `offset` parameters if the contract does not define them.

A broad search request can consume substantial CPU, memory, and storage I/O. Gateways or the Query Service may enforce timeouts, rate limits, or concurrency limits. Clients must treat timeouts as a distinct outcome and avoid unthrottled bursts of retries.

## 11. HTTP Status Codes and Error Structures

Clients must handle both HTTP status codes and error bodies. Common HTTP API status codes:

| Status | General Meaning | Handling |
|---|---|---|
| 200 | Request succeeded | Parse response per schema |
| 400 | Invalid request | Fix path/query/body per contract |
| 401 | Unauthenticated or invalid credentials | Acquire/refresh credentials |
| 403 | Authenticated but unauthorized | Check authorization |
| 404 | Resource/route does not exist or not found per endpoint semantics | Distinguish wrong route from missing trace data |
| 405 | HTTP method not supported | Use the method defined in OpenAPI |
| 406 | No matching response representation | Check `Accept` header |
| 429 | Rate limit/quota exceeded | Back off and honor retry guidance if provided |
| 5xx | Server or dependency error | Retry with limits if transient |

This is a general HTTP guidance table. The API may use other specific status codes or custom error bodies. OpenAPI operation and response definitions are the authoritative source.

### Do Not Treat Every 404 as "Trace Does Not Exist"

A 404 may mean the route does not exist, the API version is disabled, the gateway rewrite is wrong, or the trace is absent from storage, depending on the endpoint. Clients should log the sanitized request path, server version, and response body to tell these cases apart.

### Retry by Error Category

- Do not infinitely retry 400, 401, 403, or 404 errors.
- For 429, use backoff and respect retry headers if provided by the server.
- For timeouts or transient 5xx responses, use bounded retries with exponential backoff and jitter.
- Do not continuously retry expensive search requests while the Query Service is overloaded.
- For non-idempotent requests, verify semantics before retrying.

## 12. Authentication, Authorization, and Data Protection

The Query API can return sensitive data: internal service names, URLs, exceptions, SQL metadata, tenant attributes, or business data. Protect the API at both the gateway and backend.

Questions to answer:

- Does the API require bearer tokens, basic auth, mTLS, or another mechanism?
- Is TLS terminated at the ingress or at the Query Service?
- Is authorization scoped by tenant, project, namespace, or environment?
- Which least-privilege read credentials does the Query Service use against storage?
- Are per-user/per-client rate limits configured?
- Do access logs scrub tokens and sensitive query strings?

OpenAPI can describe `securitySchemes` and security requirements. However, a contract specifying bearer authentication does not fully define RBAC or tenant isolation; those policies usually require gateway and identity system deployment documentation.

Never place tokens in URLs, query parameters, or source code. Use a secret manager, short-lived tokens when possible, TLS, and rotation. CORS only governs browser cross-origin requests; it does not replace authentication or authorization.

## 13. Reading OpenAPI Before Writing a Client

Contract reading workflow:

1. Obtain the OpenAPI artifact matching the Jaeger release/distribution.
2. Check `openapi` for the format version.
3. Check `info.version` and published API description.
4. Inspect `servers` and base URLs.
5. Locate operations under `paths`.
6. Read HTTP methods, operation IDs, parameters, and request bodies.
7. Read all response statuses and content schemas.
8. Follow `$ref` pointers into `components.schemas`.
9. Check security schemes and security requirements.
10. Document the subset of operations the client actually uses.

### Fields to Inspect Carefully

| OpenAPI Section | What to Verify |
|---|---|
| `servers` | Whether the base URL already includes the API prefix |
| `paths` | Exact routes and HTTP methods |
| `operationId` | Stable name used for code generation if present |
| `parameters` | Required flag, location, type, format, default, and enum |
| `requestBody` | Required flag, content type, and schema |
| `responses` | Status codes, content types, and error schemas |
| `schemas` | Required fields, nullable, enum, arrays, and nested objects |
| `securitySchemes` | Bearer, basic, API key, or mTLS via gateway |
| `deprecated` | Whether an operation/field is marked for removal |

Do not read examples alone. An example may illustrate only a simple case; schemas and required fields define the contract.

## 14. Generating Clients from OpenAPI

Code generators can produce clients for Go, Java, TypeScript, Python, or other languages depending on the tooling. Generating clients reduces typos in field names and serialization bugs, yet it does not guarantee full compatibility with the server.

Before generating:

- Choose a generator version approved by your organization.
- Pin the OpenAPI artifact by release/tag or checksum.
- Check whether `operationId` and schema names are stable.
- Check how the generator handles `oneOf`, `anyOf`, `allOf`, nullable, and enums.
- Check protobuf JSON mapping if the schema was generated from protobuf.
- Determine how the client configures TLS, proxies, timeouts, and auth.

After generating:

- Compile the client in your project.
- Write contract tests for critical operations.
- Test responses with multiple resource/scope groups.
- Test unknown fields and new enum values.
- Handle statuses/errors according to the schema.
- Verify generated code does not log tokens or sensitive trace data.

Do not edit generated client code manually if the next generation run will overwrite it. If custom behavior is required, place a wrapper/adapter around it.

## 15. Versioning and Compatibility Rules

One API version may be maintained across multiple Jaeger releases. Newer server releases may add optional operations or fields without changing the API URL. Changes that break clients must follow the project's versioning/deprecation policy.

Classifying changes:

| Change | Possible Impact | Action Needed |
|---|---|---|
| Adding a new endpoint | Older clients are usually unaffected | Check auth and gateway routes |
| Adding an optional response field | Strict parsers may fail | Allow unknown fields where appropriate |
| Adding an enum value | Exhaustive switches in clients may fail | Include an unknown/default branch |
| Changing a field type | Usually breaking | Perform version/contract migration |
| Removing a field or endpoint | Breaking | Deprecation and migration |
| Changing filter semantics | May change results even if schema stays unchanged | Contract/behavior tests |
| Changing error status/body | May break retry logic | Update error handling |
| Changing auth requirements | Clients may lose access | Test identity and rollout |

Not every schema change is breaking under the same rules. Adding a response field is typically compatible for clients that ignore unknown fields, yet it can break clients using strict deserialization. Adding an enum value can also break code generators that emit closed types.

### Pinning Server and Contract

In production environments, record:

- Jaeger image tag/digest.
- HTTP API version.
- OpenAPI artifact version or checksum.
- Client generator version.
- Date the contract was verified.
- Operations used by the client.

Do not use a `latest` specification as the contract for a server pinned to an older release. When upgrading the server, pull the new artifact and run contract tests before rollout.

## 16. Comparing OpenAPI Specs Between Two Releases

OpenAPI diff tools can be used to detect changes:

~~~bash
# Conceptual example; requires an organization-approved diff tool.
oasdiff breaking openapi-old.yaml openapi-new.yaml
~~~

Diff output must be reviewed manually. Tools can flag schema-level breaking changes, yet they cannot catch every semantic, performance, or authorization change.

Review checklist:

- Paths or methods removed/changed.
- New required parameters.
- Parameters changing type/format/default.
- Request body schema changes.
- Response status or content type changes.
- Fields removed, changing type, or becoming required.
- Enum values removed or added.
- Security requirement changes.
- Operations marked deprecated.
- Server/base path changes.

After diffing, test against both old and new servers if possible. A contract diff is an investigation signal, not a replacement for runtime testing.

## 17. Writing Contract Tests for the Query API

Contract tests verify that client and server agree on the same contract. Tests should focus on the operations the client actually calls, rather than repeating the entire schema in every test.

A baseline test suite:

1. Health/readiness endpoint responds per contract if provided by the deployment.
2. Retrieving a trace with a known ID returns the expected content type and schema.
3. Non-existent trace IDs are handled according to published response semantics.
4. Search with valid filters returns responses with the expected structure.
5. Queries with wrong types or missing required parameters are rejected per contract.
6. Missing/invalid authentication is handled properly.
7. Principals lacking authorization are denied.
8. Large responses or multiple resource groups are parsed completely.
9. Clients handle unknown fields and enums per policy.
10. Timeouts/429/5xx responses trigger bounded retries.

Use synthetic trace fixtures for tests. Never commit production traces containing sensitive data to test repositories.

### Contract Tests vs. Integration Tests

Contract tests verify formats, status codes, and schemas. Integration tests verify the Query Service actually reads data from storage and returns accurate results. Both are needed:

- A valid OpenAPI spec does not prove storage contains data.
- One successful trace query does not prove every response conforms to schema.
- A gateway may modify paths/headers/statuses before requests reach the Query Service.

## 18. Gateways and Reverse Proxies

In production, clients typically reach the Query Service via an ingress or API gateway. Gateways may:

- Add URL prefixes.
- Terminate TLS.
- Validate tokens.
- Enforce authorization/rate limits.
- Rewrite paths.
- Modify response headers.
- Enforce request/response size limits and timeouts.

The OpenAPI `servers` block may describe the Query Service's internal URL while clients access a public URL through a gateway. Provide the right base URL to clients without arbitrarily modifying operation paths.

When debugging:

1. Call through the gateway using client credentials.
2. Call the Query Service directly in an authorized environment.
3. Compare status codes, paths, headers, and sanitized response bodies.
4. Inspect rewrite rules and forwarded headers.
5. Verify CORS if the client runs inside a browser.

Do not expose the Query Service directly to the Internet just to bypass gateway errors. Fix routing/auth at the gateway in accordance with security architecture.

## 19. Query Limits and Protecting the Query Service

Search APIs can place significant load on storage. A client sending an overly wide time range, omitting service filters, or requesting too many traces can spike CPU, disk I/O, and memory.

Controls:

- Cap the maximum number of traces per request.
- Set timeouts at both the gateway and Query Service.
- Apply rate limits per client/user/tenant.
- Limit concurrency for expensive queries.
- Use narrow time ranges and appropriate filters.
- Monitor query latency, timeouts, and storage load.
- Return 429 or an appropriate contract error when quotas are exceeded.
- Avoid unlimited search retries when the server is overloaded.

Clients should maintain separate timeouts for trace ID lookups and broad searches. Never set infinite timeouts. On 429/503, use exponential backoff and jitter while honoring `Retry-After` if provided by the server and permitted by the contract/gateway.

## 20. Diagnosing API v3 Integration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| 404 on every request | Wrong API version, base path, or gateway rewrite | Compare `servers`, `paths`, and actual routing |
| 404 on a single trace ID | Trace not in storage or retention expired | Verify trace ID and backend data |
| 400 | Invalid query parameter, encoding, or body | Read schema and error response |
| 401/403 | Invalid credentials or missing authorization | Check security scheme and role |
| 406 | Unsupported `Accept` header | Send content type matching contract |
| 429 | Rate limit or quota | Back off and inspect quotas |
| 5xx | Query Service or storage error | Inspect server logs, storage health, and timeouts |
| JSON parse error | Client using legacy model or wrong ProtoJSON mapping | Compare response against v3 schema |
| Trace missing resources/spans | Parser skips nested groups or response was limited | Inspect raw response and pagination |
| Timestamp offset/mismatch | Confused seconds/milliseconds/nanoseconds | Check schema type/format |
| Client compiles but fails at runtime | Generated client incompatible with live contract | Pin OpenAPI artifact and run contract tests |

### Investigation Steps

1. Record Jaeger release, API version, client version, and OpenAPI checksum.
2. Record method, base URL, and path after stripping tokens/sensitive query parameters.
3. Inspect the gateway response first.
4. Compare the request against OpenAPI parameters/body.
5. Read the status and error body per contract.
6. If the server returns 2xx, save a sanitized response fixture and validate it against the schema.
7. Check Query Service logs and storage health when queries return no data.
8. Re-run contract tests with the exact artifact and server release.

Do not alter endpoints or response parsers based on guesswork from a single 404 or parse error. First verify which component actually received the request and which contract is deployed.

## 21. Plan for Migrating Clients from Legacy APIs to v3

A safe migration requires step-by-step execution:

1. **Inventory:** list applications, dashboards, scripts, and integrations calling the legacy API.
2. **Capture contract:** save sanitized request/response fixtures and used operations.
3. **Read v3 OpenAPI:** obtain the artifact for the exact server release and build an endpoint/schema mapping table.
4. **Update client model:** switch parsers to the v3 response structure, especially resource/scope grouping.
5. **Compatibility tests:** verify trace lookup, search, errors, auth, and pagination.
6. **Parallel validation:** if architecture permits, compare legacy and v3 API results over the same trace set.
7. **Canary:** migrate one client or a small user group first.
8. **Observe:** monitor error rates, latency, query volume, and response sizes.
9. **Rollout:** migrate remaining clients once criteria are met.
10. **Retire old path:** deprecate/remove the legacy API only after policy compliance and all consumers are verified.

Legacy and v3 API results may differ in structure or semantics even for the same trace data. When comparing, normalize corresponding fields rather than comparing raw JSON. Document any legacy fields without a direct mapping.

## 22. Client Wrapper Example

Applications should centralize base URL, authentication, timeouts, and version paths into one client module. External methods use the application's internal model, while the adapter handles mapping API v3 responses.

~~~typescript
type JaegerQueryConfig = {
  baseUrl: string;
  accessToken: string;
  timeoutMs: number;
};

class JaegerQueryClient {
  constructor(private readonly config: JaegerQueryConfig) {}

  async getTrace(traceId: string): Promise<unknown> {
    const url = new URL(
      "/api/v3/traces/" + encodeURIComponent(traceId),
      this.config.baseUrl
    );

    const response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: "Bearer " + this.config.accessToken,
      },
      signal: AbortSignal.timeout(this.config.timeoutMs),
    });

    if (!response.ok) {
      throw new Error("Jaeger Query API returned HTTP " + response.status);
    }

    return response.json();
  }
}
~~~

This wrapper example illustrates centralizing base URL, encoding, auth, and timeout; the `unknown` return type is intentional because the response type must be generated or defined from the version-matched OpenAPI artifact. The illustrative path must be verified in `paths` before use.

In a real application:

- Replace `unknown` with generated types after pinning OpenAPI.
- Never include access tokens in error messages.
- Add runtime-appropriate timeouts/cancellation.
- Normalize HTTP errors into internal error types.
- Test URL encoding and base paths with gateway prefixes.
- Do not retry unrecoverable 4xx errors.

## 23. Checklist for Deploying a v3 Client

Before releasing an integration, confirm:

- Exact Jaeger release and API version are recorded.
- OpenAPI artifact was obtained from the exact distribution/build.
- OpenAPI format version is distinguished from HTTP API version.
- `servers`, base URL, and gateway prefix are verified.
- Endpoints and HTTP methods match `paths`.
- Parameters, request bodies, and response schemas have been read thoroughly.
- Content-Type/Accept headers match.
- Trace IDs, span IDs, timestamps, and durations are parsed using the right representations.
- Clients handle resource/scope grouping and unknown fields per policy.
- Authentication, authorization, and tenant scoping have been tested.
- Pagination, timeouts, rate limits, and retries are bounded.
- Generated clients are pinned by artifact and generator version.
- Contract tests run against the target server release.
- Integration tests verify Query Service reads storage properly.
- Migration includes canarying, observability, and rollback.

## 24. Key Principles to Remember

- Jaeger release, HTTP API version, and OpenAPI specification version are three independent layers.
- Jaeger v2's API v3 must be read from the contract shipped with the running distribution/version.
- API v3 builds on the OpenTelemetry/OTLP model; clients must handle resources, scopes, spans, events, links, and status per schema.
- OpenAPI defines paths, methods, parameters, requests/responses, security, and schemas; the artifact must match the running binary.
- Do not assume every server exposes OpenAPI at the same runtime URL or enables every operation.
- JSON mapped from protobuf may have specific rules for bytes, enums, and 64-bit integers.
- Do not confuse trace IDs in URLs with bytes representations inside JSON bodies.
- Searches must bound time ranges, result counts, concurrency, and timeouts.
- Handle statuses/errors per operation; use bounded retries and distinguish transient errors from configuration errors.
- Generated clients need contract tests, integration tests, and version pinning.
- Migrating legacy APIs to v3 requires checking schemas, semantics, auth, and response grouping prior to rollout.

The JSON/HTTP v3 API is the integration contract between clients and the Jaeger Query Service. Pin the OpenAPI artifact to the exact Jaeger distribution, verify base URLs and operations, understand how OTLP data is represented in JSON, and test requests, responses, errors, and access controls. When versioning is documented clearly and clients are verified with contract tests, upgrading Jaeger or switching APIs can be executed cleanly without relying on guesswork about endpoints or schemas.