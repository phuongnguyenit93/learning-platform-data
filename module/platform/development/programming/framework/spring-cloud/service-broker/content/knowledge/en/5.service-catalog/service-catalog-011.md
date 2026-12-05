# Catalog caching and conditional responses with ETag by supported version

## Why cache the catalog?

In the Open Service Broker API (OSB API), the platform calls `GET /v2/catalog` to retrieve the list of service offerings and service plans provided by the broker. The platform may query the catalog periodically to refresh the marketplace or service management UI. When the catalog is large or built from a database or remote configuration system, constructing and transmitting the full JSON on every request can consume significant CPU, I/O, and bandwidth.

**Catalog caching** lets the broker reuse a precomputed snapshot, while **ETag** allows the platform to ask whether the snapshot has changed since the last fetch. If the content remains identical, the broker can return `304 Not Modified` and omit the JSON response body. If the catalog has changed, the broker returns `200 OK`, a new ETag, and the current catalog.

The `SPRING_CLOUD_SERVICE_BROKER` module uses Spring Cloud Open Service Broker to build an OSB API-compliant broker. For a broker serving multiple services, plans, or platforms, cache design must ensure the catalog stays consistent with configuration data while respecting the API version and actual client capabilities.

## Distinguishing internal caching from HTTP caching

There are two related caching layers that solve two different problems:

| Layer | Where it operates | Goal | Example |
|---|---|---|---|
| Broker internal cache | Inside the Spring application or a shared cache store. | Avoid repeatedly querying and building the catalog from databases, configs, or external APIs. | Keeping a prebuilt `CatalogSnapshot` in memory. |
| Revalidated HTTP cache | Between the platform, cache-capable proxies, and the broker. | Avoid retransmitting the body when the representation has not changed. | Platform sends `If-None-Match`; broker returns `304 Not Modified`. |

The two layers can use the same catalog version, yet they do not replace each other. Internal caching helps the broker respond faster; ETag lets both sides confirm whether data has changed. Even when a broker has an internal cache, it can still return `200` for every request. Conversely, a broker can compute an ETag from the data source without maintaining a long-lived cache.

## How do ETags and conditional responses work?

`ETag` (entity tag) is a server-generated validator representing a specific version of an HTTP representation. For the catalog, the broker returns the ETag in a `200 OK` response. The platform stores this value and sends it in the `If-None-Match` header on the next `GET /v2/catalog` call.

Basic flow:

1. The platform requests the catalog for the first time with no validator.
2. The broker retrieves the current catalog snapshot, computes an ETag, and returns `200 OK`, the `ETag` header, and the JSON body.
3. The platform stores the ETag.
4. When checking the catalog again, the platform sends `If-None-Match` with the received ETag.
5. The broker compares the request validator against the current representation. If they match, the broker returns `304 Not Modified` with no body. If they do not match, the broker returns `200 OK`, the new body, and the new ETag.

Example first query:

```http
GET /v2/catalog HTTP/1.1
X-Broker-API-Version: 2.17
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-a91c7d"
Cache-Control: private, max-age=60

{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL service",
      "bindable": true,
      "plans": [
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Standard plan"
        }
      ]
    }
  ]
}
```

Example subsequent query when the catalog has not changed:

```http
GET /v2/catalog HTTP/1.1
X-Broker-API-Version: 2.17
If-None-Match: "catalog-a91c7d"
```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-a91c7d"
Cache-Control: private, max-age=60
```

`304` merely indicates that the cached representation is still valid; the response does not resend the catalog JSON. The client continues using the body saved from the earlier `200` response. When the catalog changes, such as adding a plan or editing metadata, the ETag must change so the platform receives the new body.

## Supportability and version compatibility

This must be verified before implementation: the OSB API describes `ETag` and `If-Modified-Since` as HTTP headers that **Service Brokers and Platforms may support** (`MAY`) for catalog caching. That means the feature is optional; you cannot assume every platform, broker, or library version enables it automatically.

The `X-Broker-API-Version` header indicates the OSB API version used by the platform. The broker must verify that version against its configuration and compatibility matrix. However, merely seeing a version value in the header is not enough to conclude the client sends `If-None-Match` or handles `304`. Verify the OSB API version documentation, platform documentation, and actual client behavior.

For Spring Cloud Open Service Broker, the version 4.4.1 reference documentation provides `CatalogService.getResponseEntityCatalog(HttpHeaders)` so the broker can handle caching and ETags for the catalog endpoint. That version's documentation illustrates reading `If-None-Match` from request headers and returning `304` or `200` using `ResponseEntity`. When using a different framework version, check the Javadoc/reference for the exact version declared in your project to confirm the corresponding methods and signatures; never copy an API from a newer release into an older version without checking.

You can apply the following decision matrix:

| Broker | Platform | Handling |
|---|---|---|
| Does not support validators | Does not send conditional headers | Returns `200 OK` and the full catalog. |
| Supports ETag | Does not send `If-None-Match` | Returns `200 OK` with ETag; client still receives the full body. |
| Supports ETag | Sends `If-None-Match` | Compares validators; returns `304` on match, `200` on mismatch. |
| Supports `If-Modified-Since` | Sends matching header | Compares modification time per HTTP semantics; returns `304` if unchanged. |
| One side lacks conditional request support | Other side supports it | Protocol still operates with normal `200` responses; never force the client to use caching. |

If the implementation must rely on ETag, check all three parts together: the configured OSB API version, the Spring Cloud Open Service Broker version in use, and the platform calling the broker. Test real requests with and without conditional headers before enabling this behavior in production.

## Generating a stable ETag for the catalog

An ETag must change whenever the catalog representation changes and remain unchanged when the representation does not change. Two approaches are commonly used:

| Generation method | Idea | Advantages | Key considerations |
|---|---|---|---|
| Content hash | Deterministically serialize the catalog, then compute SHA-256 or a suitable hash over the bytes. | Validator is tied directly to the returned content. | Requires deterministic serialization; changing field order or formatting can alter the hash even when logical data is identical. |
| Catalog version | Increment a revision whenever a change alters the response. | Fast to compute, convenient when the catalog is managed via config or database. | Every catalog update path must increment the revision; missing one field causes an old ETag to be reused erroneously. |

For example, a hash-based ETag might take the form `"sha256-<digest>"`. This is an illustrative string; the broker must compute the digest from the actual representation. The ETag is an opaque value to the client: the platform only stores and returns it, without parsing its structure or constructing ETags itself.

Avoid generating an ETag from the current timestamp on each request. If the value changes on every call, the client will always receive `200` even when the catalog has not changed. Also avoid using an independent in-memory counter per replica if replicas might end up with different revisions for the same catalog.

A `CatalogSnapshot` can bundle the data and validator into one immutable unit:

```java
public record CatalogSnapshot(
        Catalog catalog,
        String etag,
        Instant generatedAt,
        long revision) {
}
```

This is an illustrative model. `Catalog` is the Spring Cloud Open Service Broker model; `etag`, `generatedAt`, and `revision` are internal application metadata. When creating a snapshot, the broker must compute the ETag from the exact catalog held inside that snapshot to avoid a header representing version A while the body is read from version B.

## Which changes must change the ETag?

The ETag must represent the entire representation returned at `/v2/catalog`. Therefore, change the validator whenever any data in the response changes, such as:

- Adding or removing a service offering.
- Adding, removing, or modifying a service plan.
- Modifying `name`, `description`, `tags`, `requires`, or `metadata`.
- Changing `bindable`, `instances_retrievable`, `bindings_retrievable`, or `plan_updateable` capabilities.
- Changing parameter schemas, maintenance info, or published extension metadata.
- Changing the representation due to platform- or tenant-specific configuration.

In particular, service offering and plan IDs must remain stable across catalog reads. The OSB API uses IDs so the platform recognizes the same resource across queries. Editing descriptions or metadata may change the ETag, but you must never change a resource's ID merely to denote a new version. When retiring a service/plan, establish a deprecation strategy because the platform may still manage previously created instances.

## Storing and refreshing the internal cache

For a static catalog, the broker can build the snapshot at application startup and reuse it across requests. For a catalog loaded from a database, configuration file, or management service, establish a controlled refresh mechanism.

A typical refresh flow:

1. Read the new catalog configuration from the data source.
2. Validate structure, ID uniqueness, and relationships between services and plans.
3. Build the complete catalog object and serialize it deterministically.
4. Compute the ETag or obtain the new revision.
5. Atomically publish the new snapshot so requests see either the complete old snapshot or the complete new snapshot.
6. Retain the old snapshot if refresh fails, while logging and alerting operators to investigate.

Example diagram:

```mermaid
flowchart TD
    SRC["Configuration source / database"] --> REFRESH["Catalog refresh service"]
    REFRESH --> VALIDATE["Validate service, plan, and IDs"]
    VALIDATE --> BUILD["Build catalog representation"]
    BUILD --> HASH["Compute ETag / revision"]
    HASH --> SNAP["Publish immutable CatalogSnapshot"]
    SNAP --> API["GET /v2/catalog"]
    API --> COMPARE["Compare If-None-Match"]
    COMPARE -->|"Matches"| NOTMOD["304 Not Modified"]
    COMPARE -->|"Mismatch or absent"| BODY["200 OK + ETag + catalog"]
```

For multi-replica brokers, all replicas must observe the same revision for the same catalog representation. You can use a shared configuration/version source, a distributed cache, or invalidation events to synchronize. If each replica increments its own independent counter, the same catalog can produce different ETags, causing requests routed across replicas to repeatedly receive unnecessary `200` responses.

TTL limits how long a cache is retained, but TTL does not replace invalidation. When an administrator updates a plan, the broker may need to refresh immediately instead of waiting for TTL expiration. Conversely, with a stable configuration source, a longer TTL reduces read overhead. The choice must balance data freshness against load on the configuration source.

## Implementing ETag with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker lets you supply the catalog through a `Catalog` bean or a `CatalogService` implementation. When you need control over response headers and status codes on the catalog endpoint, supporting framework versions allow overriding `getResponseEntityCatalog(HttpHeaders)`.

The following example illustrates wiring an internal snapshot to conditional requests. The `etagMatches` method is an application helper that must properly handle ETag lists, the `*` wildcard, and HTTP validator comparison rules; that detail is omitted from the example to focus on the response flow.

```java
@Service
public class CachedCatalogService implements CatalogService {

    private final CatalogSnapshotProvider snapshots;

    public CachedCatalogService(CatalogSnapshotProvider snapshots) {
        this.snapshots = snapshots;
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return snapshots.current()
                .map(CatalogSnapshot::catalog);
    }

    @Override
    public Mono<ServiceDefinition> getServiceDefinition(String serviceId) {
        return snapshots.current()
                .flatMap(snapshot -> catalogLookup.findService(
                        snapshot.catalog(), serviceId));
    }

    @Override
    public Mono<ResponseEntity<Catalog>> getResponseEntityCatalog(
            HttpHeaders requestHeaders) {
        return snapshots.current().map(snapshot -> {
            String etag = snapshot.etag();
            CacheControl cachePolicy = CacheControl
                    .maxAge(Duration.ofSeconds(60))
                    .cachePrivate();

            if (etagMatches(requestHeaders.getIfNoneMatch(), etag)) {
                return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                        .eTag(etag)
                        .cacheControl(cachePolicy)
                        .<Catalog>build();
            }

            return ResponseEntity.ok()
                    .eTag(etag)
                    .cacheControl(cachePolicy)
                    .body(snapshot.catalog());
        });
    }

    private boolean etagMatches(List<String> candidates, String currentEtag) {
        // Implement according to HTTP If-None-Match rules.
        // Do not rely on simple string equality if the header contains multiple validators.
        throw new UnsupportedOperationException("Implement HTTP ETag matching");
    }
}
```

This snippet illustrates the integration structure; `CatalogSnapshotProvider`, `CatalogSnapshot`, `catalogLookup`, and the ETag matching function are application-built components. Ensure `catalogLookup` reads from the exact snapshot selected for the request. Depending on the library version, model API signatures may differ; check the Javadoc of your dependency before turning the example into runnable code. Never leave `UnsupportedOperationException` in production implementations.

If the broker only needs a static catalog without HTTP response control, providing a `Catalog` bean or `getCatalog()` may suffice. Implement the response hook only when you need to handle validators/cache headers and the framework version in use supports that hook.

## `If-Modified-Since` and `Last-Modified`

The OSB API also allows brokers and platforms to support `If-Modified-Since`. This mechanism relies on the timestamp when the representation was modified:

- The broker returns `Last-Modified` with the catalog response.
- The platform stores that timestamp and sends `If-Modified-Since` in subsequent requests.
- If the catalog has not changed since the indicated time, the broker can return `304 Not Modified`.
- If it has changed, the broker returns `200 OK` with the new catalog.

Example:

```http
GET /v2/catalog HTTP/1.1
X-Broker-API-Version: 2.17
If-Modified-Since: Tue, 24 Nov 2026 10:00:00 GMT
```

ETag is generally more accurate for validating representations because it does not depend on the time resolution of date headers. `Last-Modified` can be helpful for systems that already have trusted timestamps or clients that only support this mechanism. If a request sends both `If-None-Match` and `If-Modified-Since`, the broker must follow HTTP conditional request precedence rules; do not evaluate the two headers as independent OR conditions.

## Cache-Control, access rights, and catalog variants

ETag answers the question "has the representation changed?", whereas `Cache-Control` governs how long caches may retain the response and who is allowed to store it. The two headers serve different roles.

| Policy | Practical meaning | When to consider |
|---|---|---|
| `Cache-Control: private, max-age=60` | Client private cache stays fresh for up to 60 seconds; shared caches must not store this response. | Non-sensitive catalog where caching should be restricted to a specific client. |
| `Cache-Control: private, no-cache` | Client may store a private copy but must revalidate before using it. | Frequent ETag checks needed to reduce body transfers. |
| `Cache-Control: no-store` | Caches must not store the representation. | Catalog contains data not permitted to be stored or security policy forbids caching. With this policy, HTTP caching benefits drop significantly. |

Avoid defaulting to `public` for the catalog if responses can vary by platform, tenant, access rights, or broker registration configuration. If two clients are allowed to see different catalogs, ETags must also be computed separately per representation. You may need to partition caches by `platformInstanceId`/tenant and use `Vary` when the response actually depends on corresponding headers. Avoid shared caches unless you have proven the representation can be shared safely.

The catalog should contain only metadata published for the platform. Never include service instance passwords, tokens, or credentials in the catalog. Those secrets belong to the binding flow and must be protected under separate security policies.

## Common mistakes and how to test

| Mistake | Consequence | Resolution |
|---|---|---|
| Generating a new ETag on every request | Always returns `200`, rendering caching useless. | Derive validators from a stable snapshot or revision. |
| Content changes while ETag stays the same | Platform receives `304` and keeps using the stale catalog. | Cover every response field in hash/revision calculation and invalidation. |
| ETag computed from snapshot A while body comes from snapshot B | Header and body represent different versions. | Read one single immutable snapshot per request. |
| Comparing `If-None-Match` as a single string | Misses tag lists, wildcards, or weak validators. | Use an HTTP-compliant parser and semantics. |
| Replicas generate independent revisions | Same catalog yields different ETags across replicas. | Use a shared revision or deterministic representation hash. |
| Caching per-tenant catalogs without partitioning | Risk of returning another tenant's metadata. | Partition caches and validators per representation, and enforce access control. |
| Using an overly long `max-age` | Platform continues using a stale catalog for too long. | Pick a TTL matching update requirements and combine with invalidation. |
| Assuming OSB clients always support ETag | Broker expects `304`, yet client still fetches full catalog. | Verify actual platform and version; always keep the `200` path working. |

Minimum checks for the catalog endpoint:

1. Requests without conditional headers return `200`, valid JSON body, and an ETag.
2. Requests sending the exact current ETag return `304` with no body.
3. Requests sending an old ETag after changing a plan return `200`, the new body, and a different ETag.
4. Changes to metadata or capabilities in the catalog also change the validator.
5. Headers containing multiple ETags or `*` are handled properly per HTTP semantics.
6. Two replicas serving the same snapshot produce the exact same ETag.
7. Requests for two platforms/tenants with different catalogs do not share validators or wrongly scoped caches.
8. Clients not sending conditional headers still receive the full catalog.

## Conclusion

Internal caching helps the broker reduce the cost of constructing the catalog; ETags help clients avoid re-downloading unchanged representations. For both mechanisms to work together cleanly, the broker needs consistent snapshots, stable validators, thorough invalidation, and cache policies aligned with data scope. Before enabling conditional responses, verify support across the OSB API version, platform, and Spring Cloud Open Service Broker version in use.

## References

- [Open Service Broker API Specification – Catalog Management](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#catalog-management): specifies the catalog endpoint, ID stability, and optional `ETag`/`If-Modified-Since` support.
- [Spring Cloud Open Service Broker 4.4.1 – Implementing a Catalog Service](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#implementing-a-catalog-service): guides `CatalogService` and the `getResponseEntityCatalog(HttpHeaders)` hook for ETag/caching.
- [RFC 7232 – HTTP Conditional Requests](https://www.rfc-editor.org/rfc/rfc7232): validator and conditional request semantics referenced by the OSB documentation.
