# Risks of Directly Depending on Internal UI JSON Endpoints

An internal application may need to retrieve a list of services, search traces, display spans, or build a custom investigation page from Jaeger. The quickest shortcut is often opening the Jaeger UI in a browser, inspecting the Network tab, copying a JSON request the UI makes, and reusing that request in a dashboard or script. That approach can work for a long time, yet it creates a dependency on UI implementation details that Jaeger does not commit to maintaining as an integration contract.

Endpoints published and supported in Jaeger documentation must be distinguished from internal endpoints used solely by the frontend. A path returning JSON or sitting under an `/api` prefix is not automatically a stable API. Conversely, an endpoint called by the UI can still be a supported Query API if documentation for that exact release publishes it and defines its contract. Integration decisions must rest on supported contracts, not on the fact that a request currently succeeds in a browser.

With Jaeger v2, the Query service provides trace and metadata querying per deployment configuration. Jaeger version, query extensions, storage backend, authentication proxy, and UI packaging can all affect actual endpoints. Therefore, engineering teams must verify APIs in the documentation of the running release, introduce a controlled integration layer, and run contract tests during upgrades.

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module. It analyzes the risks of depending directly on internal UI JSON endpoints, how to identify supported APIs, how to design adapters/facades, version change handling, security, and compatibility testing.

## 1. Internal UI Endpoints vs. Supported APIs

A web UI naturally calls a backend to load data. The frontend might call a public API, a backend-for-frontend (BFF), or an internal route serving only that specific UI version.

Endpoint categories to distinguish:

| Endpoint Type | Purpose | Suitable for Long-Term Integration? |
|---|---|---|
| Supported Query API | Documented and supported query contract | Yes, within contract limits and version policy |
| UI internal endpoint | Dedicated requests used by the frontend to render screens | Should not depend on it without a support commitment |
| Backend storage API | Direct API of Elasticsearch/OpenSearch or other storage | Use only when required by the use case and schemas are managed separately |
| Custom integration facade | API built by the organization to shield against Jaeger changes | Yes, if the organization owns the contract and operations |
| Browser-only route | Routes serving UI assets, sessions, or UI state | Not a data integration interface |

An endpoint called by the UI does not automatically belong to the UI-internal category. Inspect API documentation, OpenAPI/Swagger specs if shipped with the release, compatibility policies, and deprecation notices. If docs publish the endpoint as a Query API, it can be used per contract. If it is found only in JavaScript bundles or the Network panel without a support commitment, treat it as an implementation detail.

### 1.1. What Is an API Contract?

An API contract defines what callers can rely on:

- HTTP methods and routes.
- Query parameters and data types.
- Request/response schemas.
- Field meanings and time units.
- Error statuses and error bodies.
- Authentication, authorization, and tenant scoping.
- Pagination, sorting, and result limits.
- Versioning, deprecation, and compatibility policies.

Without a clear contract, a client cannot know which fields are required, which fields might change, how missing data is signaled, or whether results are silently capped.

### 1.2. Why Can UI Endpoints Change?

Frontends optimize for user experience. When the UI evolves, maintainers may:

- Rename routes or query parameters.
- Switch from REST to GraphQL or a BFF.
- Merge multiple requests into one.
- Alter response shapes to shrink payloads.
- Add fields strictly for UI components.
- Change pagination or data-loading behavior.
- Change session, CSRF, or authentication mechanisms.
- Move endpoints between the UI server and the Query service.

Such changes are completely reasonable for the product, yet they break external scripts or dashboards built on internal requests.

## 2. Risks of Directly Depending on Internal JSON Endpoints

### 2.1. Contract Drift and Schema Changes

A UI endpoint may return JSON with an unpublished structure. Clients assume fields like `data`, `items`, `traceID`, `spans`, or `processes` always exist. A UI upgrade can rename, nest, or remove fields without treating it as a breaking change to a public API.

Consequences:

- Dashboards render empty even though Jaeger holds traces.
- Scripts crash parsing JSON after an upgrade.
- Clients ignore new fields or misread old values.
- Integrations produce inaccurate data without clear errors.

Do not build clients around sample responses captured from a single DevTools session. Rely on documented schemas or schemas defined by your organization's facade.

### 2.2. Coupling to Frontend Architecture

An internal request may be constructed from React/Vue state or a specific frontend layer. It may expect cookies, session tokens, CSRF headers, route prefixes, or an earlier bootstrap call. Standalone scripts will fail outside a browser context.

When the frontend alters session handling or introduces a BFF, old requests may stop working altogether. Emulating browser sessions in backend integrations also adds complexity and expands the security surface.

### 2.3. Changes in Authentication and Authorization

The UI may rely on login cookies, a reverse proxy, or SSO. Internal endpoints do not necessarily offer an authentication contract suitable for service-to-service calls. Integrating by copying browser cookies or using personal accounts introduces risks:

- Credentials expire or get revoked.
- Access permissions tie to a human login.
- Tokens leak into logs or scripts.
- No dedicated audit identity exists for the integration.
- Client permissions exceed actual query needs.

Backend integrations should use dedicated service identities, least privilege, and an authentication mechanism supported by the deployment environment.

### 2.4. Changes in Limits and Query Semantics

UIs typically load only enough data to render one view. Internal endpoints may apply default result caps, sort orders, or default time windows understood by the frontend but unknown to external callers.

For instance, a dashboard might assume a response contains every trace for a service in the last hour. The endpoint might return only the first page, cap trace counts, truncate spans, or enforce a default lookback. The dashboard then draws wrong conclusions from incomplete data.

Clarify:

- Maximum result limit.
- Whether pagination exists.
- Whether pagination uses offsets, cursors, or another mechanism.
- Which units time ranges use.
- Whether sorting is deterministic.
- Whether partial results can be returned.
- Query timeouts and load caps.

Do not invent `page=2`, `limit=1000`, or assumed cursors unless the API publishes those semantics.

### 2.5. Locking Integrations to a Specific Version

Calling an internal route accidentally creates a compatibility lock on a specific UI build. Upgrading Jaeger, swapping container images, or changing a reverse proxy can break the integration even when the official Query API stays compatible.

This forces upgrades to verify unacknowledged dependencies. A minor frontend change can turn into an outage for a business dashboard.

### 2.6. Performance and Query Load Risks

UI endpoints built for interactive human browsing may not withstand tight polling loops or parallel queries from many automated systems. A script firing every few seconds can place heavy load on the Query service and storage.

Potential issues:

- Queries fanning out across many shards.
- Large trace responses.
- Duplicate requests.
- Missing caching.
- Unclear rate limits.
- Query timeouts triggering aggressive client retries.

Do not use internal endpoints as a metrics streaming API. For continuous dashboards, consider proper metrics, caching, bounded polling, or a dedicated event pipeline.

### 2.7. Security and Data Exposure Risks

Traces can carry sensitive attributes, exception messages, URLs, transaction identifiers, or service metadata. Internal UI endpoints may return more data than the screen renders, or lack the per-service/per-tenant authorization expected by clients.

An integration must establish:

- Who is permitted to query which services?
- Does tenant/namespace isolation exist?
- Which trace attributes may be exposed?
- Is redaction needed before returning data?
- Do client logs record TraceIds or sensitive payloads?
- Are queries audited and data exports capped?

Never treat an endpoint sitting behind a UI login screen as a sufficient authorization model for service-to-service access.

## 3. How to Determine Whether an Endpoint Is Supported

Check in this order:

1. Identify the running Jaeger version and image digest.
2. Open the API documentation for that exact release.
3. Locate the Query API or corresponding API reference.
4. Cross-check HTTP method, path, query parameters, and response schema.
5. Check OpenAPI/Swagger or API specs if provided by the release.
6. Read release notes and deprecation notes.
7. Verify auth, proxy prefixes, and network exposure in the deployment.
8. Use undocumented endpoints only when risks are explicitly accepted and wrapped in an organization-managed isolation layer.

Do not infer an API contract from route names. `/api/traces` or `/api/services` may be a supported Query API in one version/configuration, whereas a similar path in another frontend may strictly be an internal endpoint. Release-specific documentation is the source of truth.

### 3.1. Inspecting via Jaeger UI and Browser Network

DevTools is helpful for exploring requests sent by the UI, but should only be used to understand data flows:

- Open the Jaeger UI and perform a trace search.
- Observe requests, response statuses, and payloads.
- Note endpoints, headers, and query parameters for analysis.
- Compare them against the release's API reference.
- Classify each request as either a documented API or a UI implementation detail.

Never copy cookies, bearer tokens, or session headers into scripts. Never paste authentication material into issues, logs, or documentation.

### 3.2. Inspecting Deployment Configuration

Verify:

- Jaeger Query service and port.
- Ingress/reverse proxy path prefix.
- TLS termination.
- Authentication proxy or OIDC gateway.
- NetworkPolicy and service accounts.
- Query extension configuration.
- Jaeger version and storage backend.

A supported API may still be unreachable from a client due to network/auth policies. Never work around that by calling internal routes from a browser when service-to-service access has not been designed.

## 4. Choosing the Right Integration Interface

Not every requirement needs raw trace querying via the Jaeger API.

| Need | Suitable Option | Reason |
|---|---|---|
| Open a specific trace to investigate | Jaeger UI with TraceId or supported Query API | Preserves Jaeger's semantics and experience |
| Search traces by service/time range | Release-supported Query API | Uses published query contract |
| Request rate, error rate, latency dashboards | Prometheus/Grafana or metrics backend | Metrics fit aggregation and polling |
| Service-to-service relationships | Servicegraph metrics or supported dependency source | Avoids repeatedly querying many traces to draw graphs |
| Business analytics by events | Separate event/log/analytics pipeline | Trace backends are not general business data warehouses |
| Multi-version Jaeger integration | Organization-managed adapter/facade | Isolates version differences |
| Deep storage and search | Supported API/storage contract | Avoids coupling to internal index schemas |

For example, a dashboard displaying per-service error rates every 30 seconds should not fetch thousands of traces and count them manually. Use metrics generated by instrumentation or the Collector. The Jaeger Query API is better suited when engineers need to open a concrete trace for investigation.

## 5. Designing an Adapter/Facade Between Applications and Jaeger

If multiple internal systems need trace access, build an internal adapter layer to centralize authentication, query validation, load caps, and response normalization. The adapter calls Jaeger's supported Query API, while internal clients depend only on an organization-defined contract.

~~~mermaid
flowchart LR
    A["Dashboard / Automation / Internal tools"] --> B["Observability API facade"]
    B --> C["AuthN / AuthZ"]
    C --> D["Query validation and limits"]
    D --> E["Jaeger supported Query API"]
    E --> F["Jaeger Query service"]
    F --> G[("Trace storage")]
    B --> H["Audit / Metrics / Logs"]
~~~

Benefits:

- UIs and business clients do not need to know internal endpoints.
- Jaeger versions can change behind an adapter boundary.
- Consistent authentication and rate limiting can be applied.
- Responses are normalized to an internal contract.
- Infrequently changing metadata queries can be cached.
- Easier testing and error tracking.

An adapter does not turn an internal endpoint into a supported API. It only isolates dependencies; the Jaeger-facing side should still call an official contract or accept a formally managed risk.

### 5.1. Defining the Internal Contract

A clean internal contract should specify:

- Facade version.
- Endpoints and HTTP methods.
- Request schemas.
- Response schemas.
- Timestamp meanings and timezone rules.
- Time range and result count caps.
- Pagination if supported.
- Error codes.
- Authentication and authorization.
- Cache behavior and freshness.
- Deprecation policy.

Example organization-defined contract:

~~~http
GET /observability/v1/services/{service}/traces?start=<timestamp>&end=<timestamp>&limit=<bounded-limit>
Authorization: Bearer <service-token>
~~~

Illustrative response:

~~~json
{
  "items": [
    {
      "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
      "startTimeUnixNano": "1733659200000000000",
      "durationMs": 125,
      "rootService": "checkout-api"
    }
  ],
  "nextCursor": null
}
~~~

This is an example of a facade contract, not a claim that the Jaeger Query API exposes this exact route or response shape. The organization must version, document, and test its own API.

### 5.2. Keeping Jaeger Logic in One Module

Do not let every client assemble Jaeger URLs or parse raw responses directly. Place the logic in a single module:

- Query client: talks to the supported API.
- Mapper: converts Jaeger responses into internal models.
- Validator: bounds services, time ranges, and filters.
- Auth provider: supplies service-to-service credentials.
- Error mapper: translates Jaeger errors into facade errors.
- Telemetry: metrics/logs for requests, latency, and failures.

If Jaeger changes a response during an upgrade, only the adapter needs updating once contract tests confirm the change.

## 6. Rules When Calling the Query API

### 6.1. Validating Query Parameters

Clients must validate inputs before sending requests:

- Is the service name within the allowed scope?
- Are start/end timestamps valid and is start less than end?
- Does the time range stay within limits?
- Are operation/tag filters reasonably sized?
- Does the limit stay within quota?
- Is the TraceId properly formatted?
- Are arbitrary user-supplied URLs or query strings blocked from passing straight to the backend?

Validation prevents overly broad queries and lowers abuse risks.

### 6.2. Timestamps and Timezones

APIs may use Unix seconds, milliseconds, microseconds, or nanoseconds depending on endpoint/schema. Do not guess units from digit counts and pass them blindly. Read the API spec and keep conversions in one place.

For traces, timestamps are often represented at high precision. Converting to JavaScript `Date` or millisecond-only types can lose precision. Keep raw timestamps or integer/string types per contract when exact span alignment matters.

Always state timezones explicitly when displaying times. Avoid comparing local timestamps with UTC without conversion.

### 6.3. Result Limits and Pagination

A query can return many traces and large responses. Use bounded limits if supported by the API. When cursor/token pagination exists, forward cursors exactly per contract without fabricating offsets.

Do not assume all Jaeger endpoints paginate identically. Some queries may expose only result caps or custom semantics. Without stable pagination, split time ranges or service scopes in ways supported by the API; do not unleash hundreds of concurrent queries.

### 6.4. Query Timeouts and Retries

Configure both connect timeouts and total request timeouts. Retry only appropriate transient errors using exponential backoff and jitter. Never infinitely retry 400, 401, or 403 responses.

For 429 or 503, honor `Retry-After` if supplied by the backend/proxy. Cap retry attempts and total elapsed time. A timed-out query might still be executing on the backend; aggressive retries compound load.

### 6.5. Caching

Metadata such as service or operation lists can be cached briefly if freshness requirements permit. Trace searches are generally time-sensitive and freshness-sensitive, requiring conservative cache TTLs.

Cache keys must include every parameter affecting output, such as tenant, service, time range, filters, and query API version. Never share caches across tenants or principals with different permissions.

### 6.6. Flexible Yet Controlled Response Handling

Clients should:

- Validate required fields.
- Allow ignoring extra fields if the contract permits.
- Never treat missing fields as valid defaults when semantics matter.
- Distinguish empty responses from query errors.
- Verify Content-Type and response size.
- Avoid loading unbounded payloads into memory.

Being a tolerant reader does not mean accepting any response blindly. When required fields vanish or types change, fail loudly and alert on contract mismatch.

## 7. Calling APIs via Supported Contracts: Example

Before implementing, replace base URLs and paths with endpoints published by your current Jaeger release. The example below illustrates a generic HTTP call; placeholders are not internal routes or concrete Jaeger endpoints.

~~~bash
curl --fail-with-body \
  --connect-timeout 3 \
  --max-time 10 \
  -H "Accept: application/json" \
  -H "Authorization: Bearer $JAEGER_QUERY_TOKEN" \
  "$JAEGER_QUERY_BASE/<documented-query-route>?<documented-parameters>"
~~~

Notes:

- Use HTTPS and verify certificates in production.
- Supply tokens via a secret manager or workload identity.
- Never print tokens into terminal logs.
- Never hardcode UI cookies.
- Use routes/parameters verified in release documentation.
- Cap response size and timeouts at the client/proxy.

### 7.1. TypeScript Client Example with Timeout

~~~typescript
type QueryResult<T> = {
  items: T[];
};

class QueryApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

async function getJson<T>(
  baseUrl: string,
  documentedPath: string,
  token: string,
): Promise<T> {
  const url = new URL(documentedPath, baseUrl);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8_000);

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`,
      },
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new QueryApiError(
        `Jaeger Query API returned HTTP ${response.status}`,
        response.status,
      );
    }

    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.includes("application/json")) {
      throw new QueryApiError("Unexpected response content type");
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof QueryApiError) {
      throw error;
    }

    if (controller.signal.aborted) {
      throw new QueryApiError("Jaeger Query API request timed out");
    }

    throw new QueryApiError("Jaeger Query API request failed");
  } finally {
    clearTimeout(timeout);
  }
}
~~~

This snippet illustrates timeout and HTTP error handling. In production applications, add schema validation via an appropriate library, URL/path allowlist checks, bounded retry policies, and logging free of tokens or sensitive payloads. `QueryResult<T>` is solely an internal contract example; actual Jaeger responses must be mapped per the release's API spec.

## 8. Version Management and Compatibility

### 8.1. Recording Running Versions

Record:

- Jaeger image tag and digest.
- Jaeger version.
- Query service endpoint and path prefix.
- Storage backend/version.
- Ingress/reverse proxy version/config.
- Authentication proxy or identity provider.
- API spec/OpenAPI revision if available.
- Adapter version and contract version.

Do not record only `latest`. You must know which exact binary was running when an integration starts failing.

### 8.2. Compatibility Matrix

Maintain a compatibility table:

| Jaeger Release | API Contract | Adapter Version | Testing |
|---|---|---|---|
| Current release | Pinned Query API spec | v1 | PASS/FAIL per pipeline |
| Target upgrade release | Target spec | v2 or compatible | Run staging before rollout |
| Legacy release requiring support | Documented legacy spec | Matching adapter mapping | Maintain only for defined window |

Do not assume minor/patch releases preserve every internal UI endpoint. Even for supported APIs, read release notes and deprecation policies, and always run integration tests before upgrading.

### 8.3. Upgrade Procedure

1. Select the target Jaeger release.
2. Read API documentation and release notes.
3. Compare routes, query parameters, and response schemas.
4. Update API specs or adapter mappings.
5. Run contract tests against the target version.
6. Run staging end-to-end tests with representative trace data.
7. Canary the adapter or Query service if architecture allows.
8. Monitor error rates, latency, and response validation.
9. Roll back if contracts or query behaviors regress.
10. Remove legacy compatibility code after the approved transition window.

If an integration currently relies on an undocumented endpoint, treat any Jaeger/UI upgrade as a high-risk change until that dependency is replaced or isolated.

## 9. Contract Testing for Integrations

Contract tests check whether client and server still agree on requests/responses. For Jaeger integrations, test both schemas and semantics.

Test groups:

- Routes and HTTP methods exist.
- Query parameters are accepted.
- Timestamps use the expected units and timezones.
- Response Content-Type is right.
- Required fields are present with the expected types.
- TraceId and span fields map cleanly.
- Empty responses are handled validly.
- HTTP 400/401/403/404/429/5xx map properly.
- Timeouts and unavailable backends do not hang the client.
- Query limits and pagination follow the contract.
- Authorization prevents out-of-scope queries.
- Jaeger upgrades do not break the adapter.

### 9.1. Response Fixtures

Store sanitized sample responses tagged with a specific API version. Fixtures should include:

- Multi-span trace.
- Trace with errors.
- Trace without child spans.
- Empty response.
- Missing attribute or differing attribute type.
- Error response.
- Response with additional unknown fields.

Do not treat fixtures captured from undocumented UI endpoints as official contracts. If kept temporarily, label such fixtures as compatibility snapshots for a specific Jaeger build with an expiration date.

### 9.2. Consumer-Driven Contracts

If multiple clients consume the facade, clients can specify the fields and semantics they require. The facade verifies changes do not break those contracts prior to release.

Do not expose Jaeger's entire raw response to downstream clients. Expose only fields with clear use cases and owners. This limits blast radius when Jaeger adds or modifies unrelated fields.

## 10. Error Handling and Integration Observability

A solid integration must be observable itself. Emit dedicated metrics for:

- Request count by operation and status class.
- Request latency.
- Timeout count.
- Response validation failures.
- Jaeger upstream 4xx/5xx counts.
- Rate limit responses.
- Cache hit/miss counts.
- Payload sizes.
- Query volume per client/service.
- Authentication/authorization denials.

Never place TraceIds, user IDs, full URLs, or tokens in metric labels. High-cardinality values belong in controlled logs or trace attributes, not metric dimensions.

### 10.1. HTTP Error Matrix

| HTTP Status | Common Interpretation | Handling |
|---|---|---|
| 400 | Invalid query parameter or request | Do not retry; fix request |
| 401 | Missing or invalid token | Check identity/token |
| 403 | Identity lacks permission | Check policy and scope |
| 404 | Route or resource does not exist | Verify API version/path |
| 408 | Proxy/server request timeout | Bound retries, inspect query/backend |
| 429 | Rate limit | Honor `Retry-After` and reduce concurrency |
| 500 | Server-side error | Log safe request context, bounded retry if appropriate |
| 502/503/504 | Upstream unavailable/overloaded/timeout | Check Query service, proxy, and storage |

Never map every error to an empty response. If the API returns 403 while the facade returns `items: []`, users mistakenly assume the service has no traces. Keep a clear boundary between "no data" and "unable to query".

### 10.2. Structured Logging

Logs should include:

- Facade request correlation ID.
- Client identity.
- Jaeger release/API contract version.
- Operation name.
- HTTP status.
- Duration.
- Retry count.
- Schema validation outcome.

Never log bearer tokens, session cookies, full trace payloads, or sensitive data. TraceId may be logged if policy permits and log access is controlled.

## 11. Migrating Away from Internal UI Endpoints

If clients already depend on internal UI endpoints, plan a phased migration.

### Step 1: Inventory Dependencies

Locate applications, scripts, dashboards, and cron jobs calling the endpoint. Record routes, methods, parameters, headers, response fields, and call frequencies. Do not record credentials.

### Step 2: Classify Contracts

For each endpoint, determine:

- Is it in the release's API documentation?
- Is there an OpenAPI spec?
- Is there a deprecation policy?
- Is service identity/auth supported?
- Are pagination/limit semantics clear?
- Is it compatible with the target version?

### Step 3: Clarify Use Cases

If a client needs only request rates or latencies, move to metrics. If it needs trace details, use the supported Query API. If multiple clients need a unified schema, build a facade.

### Step 4: Build Adapter and Contract

Create a versioned internal endpoint with request/response schemas, validation, auth, and rate limits. The adapter calls the supported Query API and maps data.

### Step 5: Run in Parallel

Over a validation period, compare results between the legacy client and the new adapter for identical time ranges/filters. Verify trace counts, TraceIds, span counts, and error handling. Account for sampling and result limits to compare fairly.

### Step 6: Migrate Clients

Switch consumers one by one to the supported facade/API. Monitor errors, latency, and Query service load.

### Step 7: Remove Legacy Dependencies

Once all consumers have migrated and stabilized, remove legacy routes/client code. Update ownership documentation and the compatibility matrix.

Do not delete endpoints or change the UI before inventory confirms zero remaining dependent consumers.

## 12. Common Failure Scenarios

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Integration breaks after Jaeger upgrade | UI route or response schema changed | Check API docs, release notes, and contract tests |
| Browser works but script gets 401 | Endpoint relies on cookies/sessions/CSRF | Switch to service identity and supported auth contract |
| UI shows traces but dashboard does not | Client uses wrong time unit, filter, or pagination | Check request semantics and response mapping |
| Dashboard shows only partial traces | Endpoint caps results or truncates responses | Check documented limits/pagination |
| Request returns 200 but data is missing | Response shape or query semantics changed | Validate schema and compare with sample trace |
| Query service overloaded | Tight polling, broad queries, huge responses | Add rate limits, caching, and time range caps |
| Client gets route not found | Proxy prefix or endpoint changed | Check deployment config and API version |
| Another tenant's data appears | Auth/cache keys do not isolate tenants | Inspect auth scoping and cache isolation |
| Cannot tell empty apart from errors | Client maps all failures to an empty list | Separate empty responses from upstream failures |
| Client fails parsing new fields | Parser assumes a closed schema | Use schema validation and controlled tolerant readers |

## 13. Practice: Building a Safe Jaeger Integration

The goal is building a client that searches traces over a supported contract and allows upgrading Jaeger without coupling business applications to UI internals.

### Step 1: Record Versions

Record Jaeger v2 release, image digest, query endpoint, storage backend, and reverse proxy path.

### Step 2: Locate the API Contract

Open docs for that exact release. Identify service/trace query endpoints, parameters, response schemas, auth, and limits. If no contract exists for a request the UI makes, flag that request as internal.

### Step 3: Define Client Requirements

Specify whether the client needs trace details, service metadata, or aggregated metrics. Do not pull entire traces if a single metric already exists in the metrics backend.

### Step 4: Design the Facade

Define versioned routes, schemas, auth, time range caps, rate limits, and error mappings. Expose only required fields.

### Step 5: Write the Client

Have the client call the documented Query API with timeouts, validation, response size limits, conditional retries, and safe logging. Do not rely on Jaeger UI cookies.

### Step 6: Write Contract Tests

Use sanitized fixtures and test against staging Jaeger. Verify schemas, error statuses, timestamps, filters, and pagination per documentation.

### Step 7: Test Upgrades

Deploy the target Jaeger release in staging. Re-run contract tests and verify live data. Confirm UI changes do not break the facade when the Query API contract holds steady.

### Step 8: Monitor Production

Track latency, upstream errors, request volume, timeouts, cache behavior, and schema validation. Alert on error spikes or unexpected responses.

## 14. Operational Principles

- Treat an endpoint as supported only when release docs publish its contract or the vendor confirms support.
- Never infer API stability because the UI currently calls a JSON route.
- Record Jaeger version, image digest, and API contract version.
- Use service identities rather than personal cookies/sessions.
- Place an adapter/facade to isolate version differences when multiple consumers exist.
- Choose metrics for aggregations; use the Query API for trace investigations.
- Validate inputs, time ranges, filters, response sizes, and result limits.
- Never assume pagination or timestamp units unless stated in the spec.
- Enforce timeouts, bounded retries, backoff, and rate limiting.
- Distinguish empty responses from upstream errors.
- Never log tokens, cookies, or sensitive trace payloads.
- Run contract tests on every Jaeger or proxy upgrade.
- Maintain a migration plan for clients still calling undocumented endpoints.
- Monitor query latency, error rates, rate limits, and schema mismatches.
- Never query storage schemas directly when the Query API meets the use case.

## 15. Completion Checklist

- [ ] Supported Query APIs are distinguished from internal UI endpoints.
- [ ] Endpoints are verified against Jaeger docs for the exact release.
- [ ] Not all `/api` routes are assumed to be stable contracts.
- [ ] Risks of schema drift, auth, pagination, and query semantics are understood.
- [ ] Right signals are chosen: metrics for aggregations, Query API for trace details.
- [ ] Jaeger version, image digest, and API spec are documented.
- [ ] Service identity and least-privilege permissions are in place.
- [ ] Adapter/facade exists if multiple clients need a stable schema.
- [ ] Request validation, time range caps, and result limits are enforced.
- [ ] Timestamp units and timezones follow the spec.
- [ ] Timeouts, retry policies, backoff, and rate limits are configured.
- [ ] Empty results are distinguished from 4xx/5xx errors.
- [ ] Contract tests and sanitized fixtures are implemented.
- [ ] Compatibility is tested before Jaeger upgrades.
- [ ] Latency, errors, payload sizes, and schema mismatches are monitored.
- [ ] Internal endpoints in use are inventoried with a replacement roadmap.

## References

- [Jaeger documentation — versions and API reference](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger project source and release history](https://github.com/jaegertracing/jaeger)
- [OpenTelemetry — Trace API and SDK](https://opentelemetry.io/docs/specs/otel/trace/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)