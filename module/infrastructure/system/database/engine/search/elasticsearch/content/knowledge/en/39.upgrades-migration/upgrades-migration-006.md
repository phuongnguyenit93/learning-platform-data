# API Compatibility Checking and Client Migration Planning

When upgrading Elasticsearch or swapping client libraries, an application may still connect while behaving incorrectly on certain APIs. Old requests may call removed endpoints, responses may change structure, data types may no longer deserialize as before, or a new feature may not yet be supported by the current client. Therefore, compatibility checking must examine the entire path from application, client library, transport, and REST API to the cluster and indexed data.

This lesson focuses on two tasks: accurately identifying what is compatible between server and client, and creating a controlled client migration plan. The main examples use Java and the migration from REST High Level Client (HLRC) to Elasticsearch Java API Client; the same verification principles apply to clients in other languages.

A solid migration plan must answer:

- What are the current and target Elasticsearch versions?
- Which clients, transports, APIs, and features does the application use?
- Which endpoints, parameters, data types, or behaviors may change?
- Can REST API compatibility mode be used during the transition phase?
- Which tests prove the new client works correctly?
- How can rollout happen incrementally, be monitored, and roll back to the previous application version?

## 1. Distinguishing Compatibility Layers

The word "compatibility" has multiple meanings. An application can be compatible at the connection layer while incompatible at the API or data layer. Separate these layers when evaluating.

| Layer | What to Check | Example Failure |
|---|---|---|
| Connection and transport | HTTP/HTTPS, TLS, authentication, proxy, timeouts, connection pool | Client does not trust CA or fails authentication |
| REST API | Endpoints, HTTP methods, paths, query parameters, headers, requests/responses | Endpoint was removed or parameter renamed |
| Client library | Library version, methods, request/response types, serializers | Legacy code fails to compile or deserializes wrongly |
| API behavior | Defaults, semantics, errors, timeouts, partial results, refresh | Request succeeds but returns different results |
| Mapping and data | Field types, analyzers, mappings, index templates, document shape | Queries or aggregations no longer run properly |
| Extended features | Plugins, ingest processors, security, vector search, CCS | Client cannot express plugin or new feature APIs |

Distinguish REST API compatibility from internal node-to-node protocol compatibility. Application clients typically talk to Elasticsearch over the HTTP REST API. Elasticsearch nodes follow separate compatibility rules during rolling upgrades. An HTTP client connecting to a cluster does not prove nodes can be upgraded in any arbitrary order.

Similarly, a new client may compile successfully while its requests still fail against the server version. Compilation only proves the code matches the library's API; integration tests confirm the target server understands requests and returns expected responses.

## 2. Building a Version Matrix Before Changing Code

Before modifying code, record the version of every component along the Elasticsearch access path.

### 2.1. Collecting Server Versions

Call the root endpoint:

~~~http
GET /
~~~

The response provides node, cluster, and Elasticsearch version details. In multi-node environments, check every node rather than relying on a single load balancer endpoint. Example:

~~~http
GET /_nodes?filter_path=nodes.*.name,nodes.*.version,nodes.*.roles
~~~

Record:

- Cluster version and individual node versions.
- Current version, target version, and supported upgrade path.
- Cluster, shard, and replica health.
- Installed plugins and their versions.
- Features used by applications such as security, ingest, vector search, or cross-cluster search.

Do not pick a target version solely because the newest client library was released. Check Elasticsearch upgrade paths, plugin requirements, Java versions, and deployment platforms.

### 2.2. Inventorying Clients in Applications

A single application may contain multiple clients because modules evolved at different times. Inventory at a minimum:

| Component | Information to Record |
|---|---|
| Java runtime | JDK version and TLS configuration |
| Elasticsearch client | HLRC, Java API Client, or low-level REST Client |
| Client version | Major, minor, patch, and actual resolved dependency |
| Spring Data | Spring Data Elasticsearch and Spring Boot versions |
| Transport | Apache HTTP client, REST transport, or custom transport |
| Serializer | Jackson, JSON-P mapper, or custom serializer |
| APIs called | Search, Bulk, Index, Update, Delete, Scroll, PIT, Aggregation, Cluster API |
| Authentication method | Basic authentication, API key, TLS certificate, or other mechanism |
| Runtime settings | Timeouts, retries, connection pool, sniffing, proxy, and node list |

Do not inspect only versions declared in build files. Dependencies can be overridden by BOMs, dependency management, or transitive libraries. Inspect the application's dependency tree to know the exact version loaded at runtime.

### 2.3. Creating a Compatibility Matrix

The matrix records which version pairs have been verified. Example:

| Component | Current | Target | Status to Verify |
|---|---|---|---|
| Elasticsearch server | 8.x | 9.x | Upgrade path, breaking changes |
| Java runtime | JDK 17 | JDK 21 | Runtime and TLS |
| Java client | HLRC 7.17 | Java API Client 9.x | APIs, transport, compatibility mode |
| Spring Data Elasticsearch | Current line | Target supported line | Release train and underlying client |
| Mapping/index | products-v3 | products-v4 | Field types, analyzers, templates |
| Plugin | Running version | Target-supported version | APIs and plugin compatibility |

Versions in the table only illustrate a project moving from Elasticsearch 8 to 9. Do not treat this table as confirmation that every client/server pair is supported. Populate statuses using one of these values:

- **SUPPORTED:** version pair is vendor-supported and tested.
- **COMPATIBILITY MODE:** works only within documented REST compatibility mode limits.
- **TESTED:** contract/integration tests have passed with a defined configuration.
- **UNSUPPORTED:** outside the support matrix or uses removed APIs.
- **UNKNOWN:** no evidence yet; requires verification.

A version pair should enter production only when backed by the official support matrix and application test evidence.

## 3. Detecting Deprecated or Changed APIs

One way to reduce risk in major upgrades is discovering deprecated APIs before migrating.

### 3.1. Running the Migration Deprecations API

When your Elasticsearch version supports the Migration API, query:

~~~http
GET /_migration/deprecations
~~~

This API identifies deprecation issues across cluster, index, and node levels. Its output highlights settings, configurations, or usages that need attention before upgrading.

Not all Elasticsearch versions provide the same payload structure or detail level in this report. Read documentation for the running version and verify API availability in your environment.

### 3.2. Collecting Deprecation Warnings and Logs

While running the application, observe:

- HTTP `Warning` headers returned by the server.
- Elasticsearch deprecation logs.
- Client-side logs when hitting unsupported endpoints.
- Request or response parsing errors.
- Mapping, field type, or query validation errors.

A request may still succeed in the current version while emitting a warning. Ignoring warnings can lead to immediate failures once upgraded.

You can inspect response headers on a sample request:

~~~http
GET /products-v1/_search
Accept: application/json
~~~

When a response includes a `Warning` header, record the endpoint, parameters, server version, and corresponding call site in the application. Do not save only the warning message; trace which module or method generated that request.

### 3.3. Prioritizing API Checks by Risk

Prioritize reviewing these groups:

| API Group | What to Check |
|---|---|
| Document CRUD | Index, create, update, delete, and bulk semantics |
| Search | Query DSL, sorting, pagination, scroll, PIT, and timeouts |
| Aggregation | Bucket limits, field types, composite pagination, and approximate values |
| Mapping | Dynamic mappings, field types, analyzers, and multi-fields |
| Index lifecycle | Templates, rollover, aliases, data streams, and reindex |
| Cluster administration | Settings, allocation, health, and node APIs |
| Security | Users, roles, API keys, TLS, and index privileges |
| Plugin | Endpoints, requests/responses, and plugin versions |

Pay special attention to internal APIs or endpoints rarely called in primary flows. A monthly administrative job might not appear in daily smoke tests yet still break after an upgrade.

### 3.4. Distinguishing Deprecations from Breaking Changes

- **Deprecated:** API still works, though replacement is recommended and it may be removed in a later major version.
- **Breaking change:** behavior or structure already changed, potentially breaking the application immediately upon upgrade.
- **Behavioral change:** request remains valid, yet defaults or results change.
- **New API:** exists only on the newer version; older clients may lack matching request/response types.

An endpoint that emits no warning can still be affected by changed defaults or semantics. Cross-check major-version breaking changes alongside running deprecation scans.

## 4. REST API Compatibility Mode

Elasticsearch provides REST API compatibility mode for certain transitions between two adjacent major versions. This mechanism lets requests and responses use formats compatible with the previous major version within supported bounds.

### 4.1. How It Works

Compatibility mode uses versioned media types. For example, a client compatible with Elasticsearch 8's REST API format connecting to an Elasticsearch 9 server can send:

~~~http
GET /products-v1/_search
Accept: application/vnd.elasticsearch+json;compatible-with=8
Content-Type: application/vnd.elasticsearch+json;compatible-with=8
~~~

The `Accept` header specifies the response format the client expects. `Content-Type` specifies the request body format. For requests without a body, `Content-Type` may be unnecessary; clients should handle headers according to their documentation.

The `compatible-with` parameter specifies the major version of the API format the client wants. Use only values supported by both server and client per documentation for your deployed versions.

### 4.2. Limitations of Compatibility Mode

Compatibility mode reduces how many changes must happen simultaneously, but it does not make two major versions identical.

It does not:

- Restore endpoints removed from the compatibility scope.
- Bring new server features to older servers.
- Guarantee identical semantics for plugins or custom APIs.
- Replace checking mappings, analyzers, index templates, and data.
- Guarantee every old client version can talk to every new server version.
- Replace request/response and error-behavior testing.

Compatibility mode should only be a time-boxed bridge. The migration plan must include an end date, criteria for removing compatibility headers, and a target client version.

### 4.3. Client-Layer Configuration

If your client library supports compatibility mode, use the library's official configuration. If the client does not configure it automatically, headers can be injected at the HTTP transport layer within documented limits.

Do not blindly inject compatibility headers on all requests without checking:
- Whether the request sends a body.
- Whether Bulk API content type must remain NDJSON.
- Whether the API endpoint falls within compatibility scope.
- Whether the client already sets conflicting headers.

For the Bulk API, the body uses NDJSON and must retain its proper content type, trailing newline, and action/source format. Do not replace the Bulk body content type with plain JSON just because compatibility mode is active.

### 4.4. Ending the Compatibility Phase

Once clients are upgraded:

1. Disable compatibility mode in a test environment.
2. Rerun all contract and integration tests.
3. Compare responses, errors, latency, and search results.
4. Inspect any remaining deprecation warnings.
5. Remove compatibility headers in production only after the new client is verified.

Do not leave compatibility mode enabled indefinitely, as it masks unmigrated call sites.

## 5. Choosing a Java Client for the Target Version

For Java applications, distinguish between low-level REST Client, REST High Level Client, and Java API Client.

| Client | Role | Usage Guidance |
|---|---|---|
| Low-level REST Client | Sends HTTP requests and manages connections | Use when needing APIs not yet modeled by high-level clients or direct REST control |
| REST High Level Client (HLRC) | Legacy high-level Java API based on request/response classes | Present in legacy apps; plan migration off it |
| Elasticsearch Java API Client | Modern Java client with typed APIs generated from API specs | Choice for new development and replacement path for HLRC |

HLRC has been deprecated and replaced by Java API Client. For existing systems, identify which HLRC version is used, how compatibility mode is configured, and when the legacy library can be retired.

Do not simply swap dependencies and expect all code to stay identical. The two clients have different API models, data types, and request builders. Migrate intentionally by business domain group.

### 5.1. Choosing the Client Version

Selection rules:

- Pick the client major version matching the target server major version and official compatibility matrix.
- Prefer a client version supported for your target server.
- Document Java runtime and transport dependency versions.
- Avoid mixing multiple major versions of Elasticsearch libraries on the same classpath.
- With Spring Data, follow the release train compatibility matrix rather than bumping a single child dependency manually.
- Pin dependency versions for reproducible builds.

Do not assume client patch version must match server patch version. What matters is that the version pair sits within the supported range and the APIs your application calls are tested.

### 5.2. Maven Dependencies for Java API Client

Example centralized version declaration:

~~~xml
<project>
<properties>
    <elasticsearch.client.version>9.x.y</elasticsearch.client.version>
</properties>

<dependencies>
    <dependency>
        <groupId>co.elastic.clients</groupId>
        <artifactId>elasticsearch-java</artifactId>
        <version>${elasticsearch.client.version}</version>
    </dependency>

    <dependency>
        <groupId>org.elasticsearch.client</groupId>
        <artifactId>elasticsearch-rest-client</artifactId>
        <version>${elasticsearch.client.version}</version>
    </dependency>
</dependencies>
</project>
~~~

The string `9.x.y` is an illustrative placeholder. Replace it with a concrete version approved in your project's compatibility matrix. If dependency management already manages the low-level REST Client, avoid declaring a conflicting version.

After updating, inspect the dependency tree to ensure multiple client versions or incompatible HTTP libraries are not pulled in together.

## 6. Initializing Java API Client and Managing Transport

Java API Client uses a transport to send REST requests and a mapper to convert JSON to Java types.

### 6.1. Minimal Client Creation

Example building a client using low-level REST Client and Jackson JSON-P mapper:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

public final class ElasticsearchClientFactory {

    public static ElasticsearchClient create(String endpoint) {
        RestClient restClient = RestClient.builder(
            HttpHost.create(endpoint)
        ).build();

        ElasticsearchTransport transport =
            new RestClientTransport(
                restClient,
                new JacksonJsonpMapper()
            );

        return new ElasticsearchClient(transport);
    }
}
~~~

This snippet illustrates wiring client, transport, and JSON mapper. In real applications, never instantiate a new client per request. Share a client across the application lifecycle, close the transport cleanly on shutdown, and configure authentication/TLS appropriately.

### 6.2. Lifecycle Management in Spring

Register the low-level REST Client as a bean so Spring closes connections when the context stops:

~~~java
@Configuration
public class ElasticsearchConfiguration {

    @Bean(destroyMethod = "close")
    RestClient restClient() {
        return RestClient.builder(
            HttpHost.create("https://localhost:9200")
        ).build();
    }

    @Bean
    ElasticsearchTransport elasticsearchTransport(
        RestClient restClient
    ) {
        return new RestClientTransport(
            restClient,
            new JacksonJsonpMapper()
        );
    }

    @Bean
    ElasticsearchClient elasticsearchClient(
        ElasticsearchTransport transport
    ) {
        return new ElasticsearchClient(transport);
    }
}
~~~

This is a minimal configuration for illustration. Production environments must configure CA certificates, authentication, connection timeouts, socket timeouts, connection pools, proxies if any, and secret management. Never hardcode passwords or API keys in source code.

If Spring Boot or Spring Data already auto-configures a client, inspect existing beans before registering another standalone transport. Two clients connecting to the same cluster may have differing connection pools and timeouts, complicating observability.

### 6.3. Configuring TLS and Authentication

Verify these conditions:

- HTTPS is enabled and the client trusts Elasticsearch's CA.
- Hostname verification is not disabled arbitrarily.
- Basic authentication or API keys are injected via secret configuration.
- API keys hold the right cluster/index privileges for the workload.
- Certificates rotate without causing prolonged application disconnects.
- Timeouts and retries do not generate duplicate requests or load spikes.
- Connection pools are sized for actual concurrency.

Simple settings may work in development, but never ship trust-all certificates or disabled hostname verification to production.

## 7. Migrating Requests and Responses from HLRC to Java API Client

The hardest part of migration usually lies in API call sites, query representation, and response handling.

### 7.1. Comparing Search Request Construction

Example with HLRC:

~~~java
SearchRequest request = new SearchRequest("products");

SearchSourceBuilder source = new SearchSourceBuilder()
    .query(QueryBuilders.matchQuery("name", "headphones"));

request.source(source);

SearchResponse response = oldClient.search(
    request,
    RequestOptions.DEFAULT
);
~~~

Equivalent with Java API Client:

~~~java
SearchResponse<Product> response = client.search(
    search -> search
        .index("products")
        .query(query -> query
            .match(match -> match
                .field("name")
                .query("headphones")
            )
        ),
    Product.class
);
~~~

Java API Client uses builder lambdas and typed requests generated from the API specification. Responses can map directly into domain classes like `Product` through the JSON mapper.

HLRC and Java API Client `SearchResponse` classes live in different packages. During migration, remove old imports and check colliding class names to avoid mixing types accidentally.

### 7.2. Reading Hits and Metadata

Example reading results:

~~~java
for (Hit<Product> hit : response.hits().hits()) {
    String documentId = hit.id();
    Double score = hit.score();
    Product product = hit.source();

    // Process document and metadata per application contract
}
~~~

Verify:

- Whether `_id` and `_index` are preserved when the application needs tracing.
- Whether `_score` can be null for certain query/sort types.
- Whether `_source` can be missing or omitted.
- Whether total hits relation is `eq` or `gte`.
- Whether the response reports `timed_out` or shard failures.
- Whether deserialized fields match domain types accurately.

Do not compare only the list of source objects. An application may depend on scores, sort values, highlights, aggregations, inner hits, or shard metadata; those fields must be migrated too.

### 7.3. Migrating Query DSL and Dynamic JSON Types

Java API Client provides typed builders for common queries such as `match`, `term`, `bool`, `range`, and `nested`. For flexible JSON structures, `JsonData` or corresponding JSON types can be used.

Example `bool` query:

~~~java
SearchResponse<Product> response = client.search(
    search -> search
        .index("products")
        .query(query -> query
            .bool(bool -> bool
                .filter(filter -> filter
                    .term(term -> term
                        .field("tenant_id")
                        .value(value -> value.stringValue("tenant-a"))
                    )
                )
                .must(must -> must
                    .match(match -> match
                        .field("name")
                        .query("wireless headphones")
                    )
                )
            )
        ),
    Product.class
);
~~~

When translating query builders, keep business logic identical: filters must stay in filter context, relevance clauses in their proper places, `nested` queries must retain paths and relationships, and sorts must preserve tie-breakers for pagination.

Do not rewrite query logic merely to make the new code look shorter. Separating API migration from ranking adjustments makes it clear why results might differ.

### 7.4. Migrating Bulk and Handling Partial Failures

The Bulk API can return an overall successful response while individual items fail. Processing logic must inspect each item:

~~~java
BulkResponse response = client.bulk(
    bulk -> bulk
        .operations(operation -> operation
            .index(index -> index
                .index("products")
                .id("P100")
                .document(product)
            )
        )
);

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            // Record failed item and classify root cause
        }
    }
}
~~~

This illustrates a single index operation. During migration, preserve existing rules for:

- Batch sizes and payload limits.
- External versioning or optimistic concurrency.
- Targeted retries for transient errors.
- Not blindly retrying mapping or bad-data errors.
- Dead-letter queues for unprocessable items.
- Inspecting per-item results before committing consumer offsets.

Do not treat HTTP 200 or `response.errors() == false` as sole proof for the entire ingest pipeline. Verify final documents in the index and searchable freshness against application criteria.

### 7.5. Standardizing Errors and Timeouts

When switching clients, exception classes and error detail accessors may differ. Build an adapter translating client exceptions into stable domain error categories, for example:

| Error Type | Application Behavior |
|---|---|
| Authentication or permission error | Stop retrying, alert on configuration |
| Invalid request | Return input error or implementation bug |
| Version conflict | Handle conflict or re-read state |
| 429 / overload | Retry with backoff and cap |
| Timeout / connection drop | Distinguish unknown outcome from confirmed failure |
| Bulk item failure | Classify per item and route to DLQ if needed |
| Shard failure / partial result | Apply strict or partial endpoint policy |

A client-side timeout does not prove the server failed to execute the operation. On writes, the client may lose the response after the server succeeded. Therefore, retries must rely on stable IDs, versioning, and idempotency.

## 8. Migrating Spring Data Elasticsearch

Applications using Spring Data add another compatibility layer across Spring Data, Spring Boot, and the Elasticsearch client.

### 8.1. Checking the Release Train

Before upgrading Spring Data Elasticsearch, determine:

- Spring Boot version.
- Spring Data Elasticsearch version.
- Elasticsearch server version.
- Underlying client used by Spring Data in that release train.
- Java runtime version.
- Custom converters, repository methods, and query annotations.

Never bump `elasticsearch-java` independently to a new major version expecting older Spring Data to work automatically. Spring Data is built and tested against a specific client line.

### 8.2. Auditing Active Abstractions

Review:

- `ElasticsearchRepository` and derived query methods.
- `ElasticsearchOperations` or `ElasticsearchTemplate`.
- Mapping annotations such as `Document`, `Field`, and `Id`.
- Custom conversions and entity callbacks.
- `NativeQuery`, `CriteriaQuery`, and query builders.
- Bulk operations and refresh policies.
- Custom client configurations and transport beans.

After upgrading Spring Data, run integration tests for repositories and templates. A repository method that compiles cleanly does not guarantee the generated query keeps old-version semantics.

### 8.3. Avoiding Two Uncontrolled Access Paths

If an application uses both Spring Data and direct Java API Client calls, define clear responsibilities per layer. For example:

- Repositories handle standard CRUD and business queries.
- Direct Java API Client handles newer APIs lacking an abstraction.
- A shared adapter governs timeouts, errors, tracing, and authentication.

Never let individual modules create their own `RestClient`, pick arbitrary timeouts, or configure credentials independently. That makes certificate rotation, connection limiting, and error observability difficult.

## 9. Building a Compatibility Test Suite

Compatibility tests must run against the exact target server version, target client, mappings, and plugins planned for deployment.

### 9.1. REST API Contract Tests

For each API called by the application, capture:

- HTTP method and path.
- Query parameters and headers.
- Normalized request body.
- Response body and required metadata.
- Expected error responses.
- Server and client versions.
- Initial data preconditions.

Contract tests can compare responses on key business fields. Avoid exact raw JSON byte comparison when field order or non-contract metadata can vary.

### 9.2. Integration Tests Against the Target Server

Spin up a test cluster or environment matching the target version. Exercise these cases:

| Category | Test Cases |
|---|---|
| Connectivity | HTTPS, CA, authentication, timeouts, and connection pool |
| CRUD | Index, get, update, and delete |
| Search | `match`, `term`, `bool`, `range`, `nested`, and sort |
| Pagination | PIT, `search_after`, and PIT expiration |
| Aggregation | Terms, metrics, composite, and `after_key` |
| Bulk | Successful batches, partial failures, retries, and version conflicts |
| Mapping | `text`, `keyword`, numeric, `date`, `nested`, and multi-fields |
| Errors | 400, 401, 403, 404, 409, 429, 5xx, and timeouts |
| Security | API keys, roles, tenant filters, and field restrictions |
| Observability | Logs, metrics, traces, and deprecation warnings |

Use fixed data fixtures so outputs can be compared between old and new clients.

### 9.3. Testing Compatibility Mode

If using compatibility mode, test two configurations separately:

1. Old client with compatibility mode headers against the target server.
2. New client using native APIs of the target major version.

Compare correctness, error handling, and metadata. Do not verify only HTTP 200.

### 9.4. Regression Tests

Critical tests to keep in CI pipelines:

- Business queries with deterministic expected answers.
- Tenant filters and isolation.
- Pagination without duplicates or gaps.
- Aggregations with independently verified results.
- Bulk partial failures and retries.
- Mapping/analyzer contracts.
- Post-ingest freshness.
- Response metadata relied upon by the application.
- No unexpected growth in deprecation warnings beyond approved exceptions.

Performance benchmarks belong in a dedicated stable environment. Standard CI can run lightweight smoke/sanity performance checks; never treat shared CI runner latency as a production SLO.

## 10. Phased Client Migration Plan

Client migration and server upgrade can be coordinated, yet should not be bundled into one giant change without evidence. Separating phases clarifies whether errors come from server version, client version, or code migration.

### 10.1. Phase 1 — Inventory and Baseline

- List all modules calling Elasticsearch.
- Record client versions and API call sites.
- Collect deprecation warnings and migration reports.
- Save sample requests/responses for critical workflows.
- Record baseline latency, throughput, error rate, and freshness.
- Lock the target server/client version pair.

Outputs: compatibility matrix, list of APIs needing updates, and baseline test suite.

### 10.2. Phase 2 — Build a Client Adapter

Route Elasticsearch calls through an application-owned interface. Example:

~~~java
public interface ProductSearchGateway {
    List<Product> search(String tenantId, String text);
    void index(Product product);
    void delete(String productId, long sourceVersion);
}
~~~

The existing implementation can use HLRC, while the new implementation uses Java API Client. Business services depend only on the interface. This lets you migrate use case by use case without rewriting the whole application in one release.

Do not leak HLRC-specific request/response types outside the adapter. If business services consume HLRC's `SearchResponse`, client replacement ripples across the entire codebase.

### 10.3. Phase 3 — Migrate by API Group

A sensible order is:

1. Search and query builders.
2. Index/get/update/delete.
3. Bulk ingest and per-item error handling.
4. Aggregations and pagination.
5. Cluster/admin APIs.
6. Plugins or specialized features.

Each group gets its own contract and regression tests. After migrating, compare old and new client outputs on the same dataset.

If an API is not yet represented in Java API Client, keep a low-level REST escape hatch encapsulated inside the adapter. Document the endpoint, request body, and reason for direct REST usage so the adapter does not devolve into ad-hoc HTTP calls.

### 10.4. Phase 4 — Controlled Parallel Execution

Use shadow requests to send identical read queries through old and new clients and compare outputs. Only one result is returned to the caller; shadow requests must be rate-limited and side-effect-free.

When comparing:

- Compare document ID sets and total hits.
- Compare sort order against the contract.
- Compare aggregation keys/counts.
- Compare metadata and partial results.
- Log score differences while applying appropriate tolerance or relevance metrics.
- Track latency and errors separately per client.

Never shadow writes without explicit idempotency and versioning design. Two clients indexing the same document concurrently can cause overwrites or conflicts.

### 10.5. Phase 5 — Canary and Expansion

Roll out the new client to a subset of traffic or instances:

1. Start in staging with an equivalent dataset.
2. Canary in production at a small percentage.
3. Monitor errors, timeouts, 429s, latency, connection pools, and freshness.
4. Compare correctness and search results against baseline.
5. Ramp traffic gradually as thresholds pass.
6. Halt rollout if critical criteria are violated.

Canaries must emit metrics tagged by client version. Otherwise, errors from the new client blend into old-client traffic and go unnoticed.

### 10.6. Phase 6 — Remove the Legacy Client

Remove HLRC only after:

- All modules have migrated.
- No call sites or runtime dependencies use HLRC.
- Compatibility and regression tests pass.
- Logs show zero requests originating from the old client.
- The system has been observed across key load cycles.
- Runbooks and deployment docs are updated.

Then drop the old dependency, old configurations, and old adapter implementation. Re-run the dependency tree check to verify no transitive dependency pulls HLRC back in.

## 11. Deployment and Rollback Plan

Migration requires a concrete deployment and rollback plan before expanding traffic.

### 11.1. Pre-Rollout Prerequisites

- Snapshots and data recovery procedures are verified per system standards.
- Target cluster has reached expected health and shard allocation.
- Mappings, templates, analyzers, and plugins are compatible.
- New client connects using production TLS and credentials.
- Smoke, contract, and regression tests pass.
- Dashboards differentiate client versions.
- Rollout stop thresholds and responsible owners are assigned.

If changing server major versions, follow Elasticsearch's dedicated supported upgrade path. Never use REST compatibility mode as a substitute for proper cluster upgrade procedures.

### 11.2. Application Rollback

If the new client causes errors, roll the application back to a known-good artifact, previous client config, and prior traffic split. Confirm the old client remains in the compatibility matrix for the running server.

If the new client wrote data with altered mappings or semantics, code rollback alone may be insufficient. Evaluate readability, versioning, and schema compatibility of written data before reverting.

Application rollback does not mean downgrading the Elasticsearch server. Server downgrade may be unsupported or require snapshot restore via a dedicated procedure. Never attempt an ad-hoc server downgrade.

### 11.3. Rollout Stop Criteria

Examples:

- Error rate exceeds approved threshold across two consecutive observation windows.
- Sustained p95 or p99 SLO breach.
- Any tenant isolation violation.
- Bulk failures or DLQ rates exceed threshold.
- Freshness lag grows without recovering.
- Correctness or relevance drops below threshold.

Concrete thresholds must come from project SLOs. For authorization bugs or data leaks, halt rollout immediately upon confirmed evidence.

## 12. Example Plan for Migrating HLRC to Java API Client

Suppose an application uses HLRC to search and index products, targeting Java API Client on a new Elasticsearch major version.

| Week/Phase | Work | Deliverable | Exit Criteria |
|---|---|---|---|
| 1. Inventory | Find clients, dependencies, and API call sites | Compatibility matrix | No uninventoried modules remain |
| 2. Deprecation scan | Run Migration API and collect warnings | List of APIs to fix | Owners and plans assigned |
| 3. Adapter | Build interface and new implementation | Gateway using Java API Client | Unit/contract tests pass |
| 4. API migration | Migrate Search, CRUD, Bulk, Aggregations | Updated code | Regression tests pass |
| 5. Integration | Run against target server | Compatibility report | Zero blocker issues |
| 6. Shadow/canary | Compare outputs and ramp traffic | Production report | SLO and correctness met |
| 7. Cleanup | Remove HLRC and old configs | Clean dependencies | Zero legacy call sites remain |

Example migration checklist for one search endpoint:

~~~text
[ ] Capture current HLRC request and response
[ ] Translate query builder to Java API Client
[ ] Preserve tenant filters and business filters
[ ] Preserve sort, pagination, and total-hit semantics
[ ] Verify highlights, aggregations, and required metadata
[ ] Compare ID sets on the same dataset
[ ] Verify timeouts, shard failures, and error mapping
[ ] Measure latency and throughput
[ ] Run canary and monitor metrics by client version
[ ] Remove old code after rollout stabilizes
~~~

A migration report can be stored in this format:

~~~json
{
  "migration_id": "products-client-migration-01",
  "server": {
    "from": "8.x",
    "to": "9.x"
  },
  "client": {
    "from": "RestHighLevelClient 7.17",
    "to": "elasticsearch-java 9.x"
  },
  "compatibility": {
    "matrix_reviewed": true,
    "deprecation_scan_completed": true,
    "contract_tests_passed": true,
    "integration_tests_passed": true
  },
  "rollout": {
    "canary_percent": 10,
    "error_rate": 0.0002,
    "p95_ms": 190,
    "decision": "CONTINUE"
  }
}
~~~

Values are illustrative only. Real reports must record concrete versions, acceptance thresholds, measurement windows, and evidence.

## 13. Common Errors During Migration

| Symptom | Possible Cause | Remediation |
|---|---|---|
| 406 Not Acceptable | Incompatible media type or compatibility header | Check `Accept` and `Content-Type` |
| 400 Bad Request | Invalid endpoint, query, or parameter | Compare request against target API spec |
| 401 Unauthorized | Wrong or expired credentials or API key | Check secrets and auth permissions |
| 403 Forbidden | Role lacks index/cluster privileges | Check privileges against actual APIs |
| 404 Not Found | Endpoint or resource does not exist | Check changed APIs or wrong index/alias |
| 409 Conflict | Version conflict or optimistic concurrency | Re-read version and handle conflict |
| 429 Too Many Requests | Overload or resource throttling | Backoff, cap concurrency and batch sizes |
| Deserialize error | Changed response fields or JSON shape | Inspect mapper and Java types |
| Query returns different results | Changed mappings, analyzers, defaults, or semantics | Run query regressions and check data |
| Increased latency | Connection pool, timeouts, retries, or query plan differences | Measure transport, query, and cluster separately |
| Client leaks connections | Unmanaged transport lifecycle | Share client instance and close on shutdown |

Do not handle every error by raising timeouts or adding retries. 400, 401, 403, and 404 errors usually require fixing the request or configuration; endless retries just amplify load and hide root causes.

## 14. Client Migration Completion Checklist

**Before making changes**

- [ ] Record Elasticsearch server and individual node versions.
- [ ] Inventory all clients, transports, and dependencies.
- [ ] List endpoints and API call sites.
- [ ] Run migration/deprecation scans if supported by the version.
- [ ] Cross-check breaking changes and compatibility matrix.
- [ ] Save correctness, relevance, latency, and freshness baselines.

**During migration**

- [ ] Use an adapter to isolate client details from business logic.
- [ ] Configure REST API compatibility mode properly if needed.
- [ ] Migrate Search, CRUD, Bulk, and Aggregations incrementally.
- [ ] Preserve tenant filters, versioning, and idempotency.
- [ ] Standardize exceptions, timeouts, and retries.
- [ ] Manage TLS, credentials, and transport lifecycle.
- [ ] Check dependency tree and avoid mixing major versions.

**Before rollout**

- [ ] Contract and integration tests pass against target server.
- [ ] Mappings, analyzers, plugins, and index templates are compatible.
- [ ] Bulk partial failures and pagination verified.
- [ ] Shadow/canary emits metrics segmented by client version.
- [ ] Stop thresholds and application rollback plan exist.
- [ ] Runbooks and configuration documentation updated.

**After rollout**

- [ ] Monitor errors, p95/p99, 429s, freshness, and shard failures.
- [ ] No unresolved deprecation warnings remain.
- [ ] No call sites still use the legacy client.
- [ ] Legacy dependencies and configurations removed.
- [ ] Confirmed rollback path does not rely on server downgrade.
- [ ] Final report and compatibility matrix archived.

Safe client migration starts by knowing precisely which APIs your application calls, verifying server/client version pairs, and transitioning functional groups behind an adapter. REST API compatibility mode supports transitional phases within documented bounds; contract tests, integration tests, canaries, and production monitoring are what prove the application is ready to run on the new client long-term.
