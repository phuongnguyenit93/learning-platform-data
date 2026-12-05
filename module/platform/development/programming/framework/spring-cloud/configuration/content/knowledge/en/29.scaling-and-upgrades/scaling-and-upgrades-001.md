# When a Custom EnvironmentRepository Is Needed

Spring Cloud Config Server retrieves configuration through the `EnvironmentRepository` abstraction. The Git, Native, or other backends supported by Spring Cloud Config already meet most centralized configuration storage needs. When combining standard sources is needed, a composite repository can also solve the problem without writing a new backend.

You should only implement a **custom `EnvironmentRepository`** when how configuration is accessed, resolved, or merged has requirements that existing backends cannot satisfy: for example, reading from an internal system, calling a proprietary configuration API, mapping tenants by authenticated identity, applying specialized access rules, or retrieving a configuration snapshot by business version. A custom repository becomes part of the configuration serving path for every client, so it must be carefully designed for security, precedence, versioning, latency, and resilience.

## 1. Where Does EnvironmentRepository Sit in Config Server?

Config Client sends a request containing application, profile, and label to Config Server. The server uses these selectors to ask the repository for the corresponding configuration, then returns an `Environment` containing metadata and a list of `PropertySource` entries.

Overall flow:

```mermaid
sequenceDiagram
    participant Client as Config Client
    participant API as Config Server API
    participant Repo as EnvironmentRepository
    participant Store as Config Backend
    Client->>API: GET /{application}/{profile}/{label}
    API->>Repo: findOne(application, profile, label)
    Repo->>Store: Load configuration snapshot
    Store-->>Repo: Values + version metadata
    Repo-->>API: Environment + PropertySources
    API-->>Client: Environment response
```

`EnvironmentRepository` is the boundary between Config Server's API and how configuration is retrieved from the backend. The repository is neither a client-facing HTTP controller nor a configuration bean inside the consuming application. It receives selectors from Config Server, fetches data, and returns a structure that Config Server understands.

## 2. When Built-In Backends Are Enough

Before writing code, check the capabilities of the standard backends:

| Need | Usually Sufficient Solution |
|---|---|
| Store configuration with versions, branches, tags, and PR reviews | Git backend. |
| Read files from the filesystem or classpath in simple environments | Native backend. |
| Combine configuration from multiple standard backends | Composite repository. |
| Organize files by application/profile and search paths | Configure appropriate repository/search locations. |
| Store secrets in a secret management system | Vault backend or an appropriate secret manager integration. |
| Change branch, label, or default label | Git backend configuration and client selectors. |
| Change how refreshes work or broadcast events | Spring Cloud Bus, webhook/monitor, or existing refresh mechanisms. |

Backend names and features may vary depending on the Spring Cloud Config version and included dependencies. Check the official backends of your project's release train before concluding that you need to write your own.

Composite repositories are especially useful when the requirement is simply combining standard sources. You can configure backend ordering and behavior when a source fails according to what your version supports. Writing a custom `EnvironmentRepository` to reimplement Git reading or combine Vault with Git increases maintenance cost without adding value.

## 3. Signs That You Need a Custom Repository

A custom repository may be appropriate when one or more of the following requirements appear:

1. **Internal backend without standard integration:** configuration resides in a specialized system that only has a proprietary API or SDK.
2. **Specialized selector mapping:** application/profile/label needs to be mapped to a namespace, tenant, release, or data region according to business rules.
3. **Tenant- or identity-based access policy:** the same application name may return different configuration sets depending on the authenticated caller.
4. **Custom rule-based merging:** multiple sources need to be validated, normalized, or combined using an algorithm that cannot be expressed with a composite repository.
5. **Business snapshot/version:** configuration must be returned according to an approved revision from a release/configuration catalog system.
6. **Mandatory data transformation:** the backend stores a custom schema and needs to be converted into a property map conforming to Config Server's contract.
7. **Legacy integration:** a legacy system has a proprietary API or format but still needs to supply configuration to Spring Cloud Config Client.

For example, an organization has a configuration catalog stored by `tenantId`, `service`, `environment`, and `releaseId`. Config Server needs to translate the application/profile/label request into a catalog query, check access permissions, and convert the result into an `Environment`. If there is no way to handle this mapping and policy in a standard backend, a custom repository may be a reasonable choice.

## 4. When Not to Write an EnvironmentRepository

You should not create a custom repository just because you want to:

- Rename files or directories in Git; use layout/search paths and naming conventions.
- Combine two common backends; check the composite repository.
- Read a few secret values; use Vault or a secret manager.
- Refresh clients when Git changes; use webhooks, monitor, Actuator, or Bus depending on your architecture.
- Change precedence between sources; configure repository/property source ordering using the built-in mechanism.
- Add simple caching; consider backend/client caching or appropriate caching mechanisms before writing a custom adapter.
- Perform YAML validation; add validation in the pipeline or a configuration check layer before release.

If a requirement can be solved by configuring a standard backend, custom code creates an extra abstraction that must be tested, secured, observed, and upgraded alongside Spring Cloud Config. Implement it only when the benefits of the custom logic outweigh those costs.

## 5. Basic Contract of EnvironmentRepository

The `org.springframework.cloud.config.server.environment.EnvironmentRepository` interface defines the operation to look up configuration by three selectors:

```java
Environment findOne(String application, String profile, String label);
```

Where:

- `application`: the application name requested by the client, typically corresponding to `spring.application.name`.
- `profile`: one or more profiles represented according to Config Server conventions.
- `label`: backend revision/label, such as a Git branch, tag, or commit; its exact meaning depends on the backend.

The result is `org.springframework.cloud.config.environment.Environment`. This object describes the application name, profiles, label, version/state metadata if present, and the ordered list of `PropertySource` entries used by Config Server.

A custom repository must adhere to this contract: selectors must be handled consistently, data must be returned in the expected structure, and retrieval failures must be translated into diagnosable errors. Do not return an arbitrary `Map` or a custom object that Config Server does not understand.

## 6. Example Adapter for an Internal Configuration Store

Suppose an internal system has a `ConfigurationCatalog` client that returns a snapshot by application, profile, and label. The example below illustrates a basic-level adapter:

```java
@Component
public class CatalogEnvironmentRepository implements EnvironmentRepository {

    private final ConfigurationCatalog catalog;

    public CatalogEnvironmentRepository(ConfigurationCatalog catalog) {
        this.catalog = catalog;
    }

    @Override
    public Environment findOne(String application, String profile, String label) {
        String[] profiles =
            StringUtils.commaDelimitedListToStringArray(profile);

        ConfigSnapshot snapshot = catalog.load(application, profiles, label);

        Environment environment = new Environment(
            application,
            profiles,
            label,
            snapshot.version(),
            snapshot.state()
        );

        environment.add(new PropertySource(
            "configuration-catalog",
            snapshot.properties()
        ));

        return environment;
    }
}
```

`ConfigurationCatalog` and `ConfigSnapshot` are hypothetical internal APIs in this example. In a real implementation, the adapter needs to handle cases where application/profile/label is not found, empty data, connection errors, timeouts, and authorization failures. If the repository needs multiple property sources, add each `PropertySource` in the exact priority order expected by Config Server/client.

Do not use `label` as an arbitrary string concatenated directly into a backend URL/path without validation. Normalize selectors and use safe APIs/parameter binding to avoid path traversal or querying outside permitted namespaces.

## 7. Choosing and Publishing Version/State

With a Git backend, Config Server can return the revision corresponding to the commit. With a custom backend, you need to define what version means:

- Immutable revision of the snapshot.
- Approved release ID.
- Version/ETag from the configuration API.
- Sequence number or timestamp from the source system, if consistency is guaranteed.

Do not set `version` to the timestamp when the server received the request if the actual data was not snapshotted at that moment. Two clients calling the same label and receiving two different sets of values with identical metadata will make tracing difficult.

If the backend has an immutable revision, return that revision in `Environment.version`. If there is a state such as branch/release state and the contract supports it, record it clearly. When there is no reliable version, do not fabricate metadata that misleads operations into thinking the response is reproducible.

A snapshot should be read consistently: all properties in the response must belong to the same logical revision. Avoid reading individual keys from multiple points in time and assembling a half-old, half-new `Environment`.

## 8. PropertySource Ordering and Precedence

A repository can return multiple `PropertySource` entries, for example:

1. Application/profile-specific configuration.
2. Shared configuration.
3. Platform default configuration.

The order must reflect the designed precedence. If two sources both contain `app.payment.timeout`, whichever source appears first affects the value the client selects under Spring's resolution mechanism.

Example response structure:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "version": "cfg-rev-1842",
  "propertySources": [
    {
      "name": "orders-service-prod",
      "source": {
        "app.payment.timeout": "3s"
      }
    },
    {
      "name": "application-prod",
      "source": {
        "app.payment.timeout": "5s"
      }
    }
  ]
}
```

This is an illustrative response to explain structure and ordering, not a fixed fixture for every version. Check the response contract of the release train in use and verify the result in the Config Client `Environment`.

Do not test only the final merged map. Tests should also verify the property source ordering, effective values, and winning source when keys overlap.

## 9. Securing Application, Profile, and Tenant

A custom repository may access a data source containing configuration for multiple applications or tenants. Therefore, do not treat selectors in the URL as proof that the caller has permission to read that data.

Principles:

- Authenticate clients at Config Server using an appropriate mechanism such as OAuth2, mTLS, or dedicated credentials.
- Authorize application/profile/label at the API/security layer before the repository returns data.
- If tenant context is needed, obtain the tenant from the authenticated identity/claims or a trusted mapping, not from a self-declared query parameter.
- Restrict repository credentials to read only the required namespaces in the backend.
- Do not include tokens, passwords, or plaintext secrets in logs, exceptions, or `Environment` metadata.
- Do not use a cache key consisting only of application if the result also depends on tenant or identity.
- Test cross-application/cross-tenant access and production profile access.

The `EnvironmentRepository.findOne` interface does not accept a principal directly in its basic signature. If the result depends on the caller, design a clear authorization/context propagation boundary at the request and repository layers; avoid relying on uncontrolled thread-locals or creating a cache that could return a previous caller's data to a subsequent caller.

## 10. Timeouts, Retries, and Backend Errors

A custom repository sits on Config Client's request path. If it calls another API or database, you need to set per-call timeouts and bound retries.

| Scenario | Recommended Handling |
|---|---|
| Backend temporarily disconnected | Bounded retries with backoff; return a clear error if budget is exceeded. |
| Backend responds slowly | Set connect/read timeouts and monitor latency. |
| Application/profile does not exist | Return result per chosen contract, usually an empty/appropriate not-found environment; do not retry indefinitely. |
| Caller lacks permission | Reject the request; do not retry using broader credentials. |
| Data violates schema | Report an error with safe context; do not return partially invalid configuration. |
| Version does not exist | Return error/empty per clear version policy; do not silently fall back to latest if the client requested a fixed revision. |

Do not let a Config Client request wait indefinitely because the backend catalog hangs. Repository timeouts must align with HTTP timeouts of Config Server, reverse proxies, and Config Client. If the repository retries for too long, Config Client may time out before receiving a useful error.

## 11. Caching and Configuration Validity

Caching can reduce backend load when multiple clients request the same application/profile/label. However, caching configuration carries the risk of serving stale data or mixing tenants if keys/invalidation are incorrect.

Cache keys typically need to include every selector that affects the output, such as:

```text
tenant + application + normalized profiles + label/revision
```

If the output depends on authorization policy, ensure callers share the same permission scope before sharing cache entries. Do not cache plaintext secrets longer than policy allows; consider caching ciphertext or letting the secret backend handle leases/rotation if appropriate.

Caching decisions should be explicitly documented:

- TTL and expiration time.
- How invalidation occurs when the source changes.
- Whether stale-if-error is allowed and for how long.
- How to handle labels pointing to moving branches.
- How to synchronize caches across multiple Config Server replicas.
- How to observe cache hits/misses and snapshot age.

Do not use stale-if-error by default for security configuration, credentials, endpoints, or high-risk feature flags. If stale config is allowed, there must be a time limit and metrics/alerts indicating that clients are using an old revision.

## 12. Concurrency and Horizontal Scaling of Config Server

In production, multiple Config Server replicas may invoke the same `EnvironmentRepository`. Therefore, the repository should be stateless or hold only reconstructible local state, be thread-safe, and never assume a request always hits the same instance.

Checklist items:

- Use a reusable connection pool/HTTP client instead of creating a new client per request.
- Do not maintain a shared mutable `Map` and mutate it in place per request.
- Return immutable snapshots or safe copies so other requests cannot alter the response.
- Limit concurrency and connection pools to the backend.
- Add bulkheads/circuit breakers if a slow backend could exhaust Config Server threads.
- Do not hold a global lock while making network calls.
- Measure throughput, p95/p99 latency, backend errors, and saturation under increasing load.

If the repository holds an in-memory cache, each replica may have different data. You must either accept that under your TTL/version policy or use a shared cache with explicit invalidation. Do not assume invalidating on node A automatically clears the cache on node B.

## 13. Combining a Custom Repository with Composite Repository

If a custom backend supplies only part of the configuration, you may need to combine it with Git or Vault. Before writing a custom merging layer, check whether Spring Cloud Config's composite repository can declare standard backends and the desired ordering.

A custom repository can serve as one source in a composite architecture if the version and configuration mechanism allow it. When doing so, define:

- Which source takes precedence when keys collide.
- Behavior when one backend fails or returns empty.
- How `PropertySource` entries and version metadata are merged.
- How to distinguish required backend errors from optional backends.
- Security rules if one source contains secrets and another contains default values.

Do not assume every composite mode merges maps in the same way or ignores all backend errors. Write tests for the exact fail/merge mode configured in the release train in use.

## 14. Testing a Custom EnvironmentRepository

A new repository requires contract tests and operational property tests before being wired into Config Server.

### Unit Tests

- Application/profile/label are mapped accurately to backend selectors.
- Profile lists are normalized properly without unintended reordering.
- `Environment` returns accurate name, profiles, label, version/state.
- Property sources are ordered according to declared precedence.
- Missing application, profile, or label behaves consistently.
- Backend errors are converted into diagnosable errors without leaking secrets.
- Response data is not mutated across requests.

### Security Tests

- Callers can only read granted applications/profiles.
- Tenant A does not receive Tenant B's configuration.
- Callers cannot manipulate label/path to escape namespaces.
- Cache does not serve data belonging to another principal/tenant.
- Secrets do not appear in logs or error messages.

### Integration/Load Tests

- Config Server invokes the repository and returns a valid `Environment` response.
- Client binds values correctly from the response.
- Two concurrent requests do not mix data.
- Backend timeout/restart does not hang Config Server indefinitely.
- Cache invalidation causes clients to receive the new revision properly.
- Multiple Config Server replicas return consistent results per the version policy.

## 15. Deploying and Upgrading a Custom Repository

A custom repository depends on Spring Cloud Config Server APIs. When upgrading Spring Boot or the Spring Cloud release train, verify compile compatibility, method contracts, auto-configuration, and repository bean registration.

An upgrade process should include:

1. Identify the currently running Spring Boot/Spring Cloud versions and target versions.
2. Read breaking changes for Config Server and the `EnvironmentRepository` API in the target release train.
3. Compile the custom module against the target BOM.
4. Run contract tests for `findOne`, property source ordering, and metadata.
5. Run security, concurrency, and integration tests.
6. Deploy a single Config Server replica/canary with the new repository.
7. Compare response versions, property sources, and latency against the old version.
8. Expand the rollout and keep the ability to roll back the artifact/server config.

Do not upgrade Config Server and change the custom backend schema in the same step without compatibility tests. Separating changes helps pinpoint the root cause when responses or precedence change.

## 16. Observability and Operations

A custom repository must be observed as a critical dependency of Config Server. Useful metrics/logs include:

- `findOne` request count by application/profile (avoid metric labels containing sensitive data or excessively high cardinality).
- Backend latency and error rate by category.
- Cache hit/miss, entry age, and invalidation count.
- Response count by version/revision.
- Fallback/stale response count if policy permits.
- Connection pool usage, active requests, and queuing/saturation.
- Authorization failures and invalid selector counts.

Logs should include correlation ID, application, profile, normalized label, backend, and version, without logging the full property map or secrets. When an error occurs, you need to know which repository failed and which selectors were requested without exposing configuration contents.

## 17. Decision Checklist

Before starting to implement a custom repository, answer:

- [ ] Have you checked Git, Native, Vault, and other applicable standard backends?
- [ ] Can a composite repository solve the requirement?
- [ ] Is the custom requirement clearly described in terms of selectors and contracts?
- [ ] Is there a stable backend source with reliable versions/snapshots?
- [ ] Is precedence across `PropertySource` entries defined?
- [ ] Where is authorization by application/profile/tenant enforced?
- [ ] Do timeouts, retries, caching, and invalidation have clear bounds?
- [ ] Is the repository thread-safe and suitable for multiple Config Server replicas?
- [ ] Are unit, security, integration, and load tests in place?
- [ ] Are there metrics/logs for operations that do not leak secrets?
- [ ] Is there an API upgrade and rollback plan?

If questions about versioning, access control, precedence, or backend errors remain unanswered, the custom repository should not be shipped to production yet.

## 18. Summary

- `EnvironmentRepository` is the abstraction Config Server uses to fetch `Environment` by application, profile, and label.
- Use standard backends or composite repositories when they already meet your needs; avoid custom code solely to change layouts or combine common sources.
- Write a custom repository when you need an internal backend, selector mapping, tenant policies, transformations, or specialized business snapshots/versions.
- The repository must return `Environment` and `PropertySource` according to the contract, with reliable version metadata and tested precedence order.
- Protect application/profile/tenant using authenticated identity; do not trust self-declared selectors and do not let caches mix data between callers.
- Design timeouts, retries, caching, snapshot consistency, and thread safety so Config Server can scale horizontally.
- Test contracts, security, concurrency, cache invalidation, and Config Client integration before production.
- Monitor latency, backend errors, versions, and cache; upgrade custom repositories with the release train using testing and rollback readiness.
