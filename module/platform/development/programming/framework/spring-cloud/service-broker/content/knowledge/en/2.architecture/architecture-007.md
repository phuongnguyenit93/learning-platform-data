# Identifying Platforms Using `platformInstanceId` and Path Prefixes

A Spring Cloud Service Broker can serve multiple platform environments simultaneously, such as multiple Cloud Foundry foundations or multiple Kubernetes clusters. These environments may call the same broker service, yet each environment has its own catalog, connection configuration, resource scope, and authentication credentials. The broker needs to know which environment a request comes from before processing the operation.

A clear organizational approach is assigning each environment a stable `platformInstanceId` and placing that identifier into the broker's path prefix. The prefix helps route the request to the right platform configuration; `platformInstanceId` becomes a scoping key to verify ownership of service instances, bindings, and operations. This is an extension convention at the broker's integration layer. The Open Service Broker API (OSB API) still retains its standard endpoints and payloads.

## 1. Why Does a Broker Need to Identify Each Platform Instance?

Suppose a broker manages a database service for three environments:

- `cf-prod-01`: Cloud Foundry production.
- `cf-staging-01`: Cloud Foundry staging.
- `k8s-prod-01`: Kubernetes production cluster.

All three environments may invoke catalog, provision, update, deprovision, and binding operations. However, the same `service_id` or `plan_id` may be enabled in one environment and disabled in another. Two platforms might also send the same `service_instance_id`; that ID is meaningful only within the scope of the platform that generated it.

If the broker stores `service_instance_id` merely as a global key, data from two environments risks colliding. If the broker uses a shared connection configuration, a request from staging could accidentally affect production resources. Therefore, every request must carry an identified and authenticated platform context.

Two concepts must be distinguished:

- **Platform type** indicates the kind of platform, such as `CLOUDFOUNDRY` or `KUBERNETES`.
- **Platform instance** is a specific installation of a platform, such as a Cloud Foundry foundation or a Kubernetes cluster. `platformInstanceId` identifies that instance within the broker system.

`platformInstanceId` should be a stable, unique identifier within the broker's scope, independent of display names, mutable addresses, or secrets. A UUID or controlled slug such as `cf-prod-01` can be used. When endpoints, cluster names, or credentials change, the identifier remains intact so resource records do not lose their associations.

## 2. Placing `platformInstanceId` in the Path Prefix

The OSB API defines standard paths such as `/v2/catalog`, `/v2/service_instances/{service_instance_id}`, and `/v2/service_instances/{service_instance_id}/service_bindings/{binding_id}`. The API does not define a standard field named `platformInstanceId`. Thus, the broker can include the instance identifier in the base path of the URL the platform uses to call the broker.

For example, the broker URL configuration per environment might look like:

| Platform instance | Configured Base URL | Actual catalog endpoint |
|---|---|---|
| `cf-prod-01` | `https://broker.example.com/platforms/cf-prod-01` | `/platforms/cf-prod-01/v2/catalog` |
| `cf-staging-01` | `https://broker.example.com/platforms/cf-staging-01` | `/platforms/cf-staging-01/v2/catalog` |
| `k8s-prod-01` | `https://broker.example.com/platforms/k8s-prod-01` | `/platforms/k8s-prod-01/v2/catalog` |

The platform continues calling OSB API endpoints beneath the configured base URL. For example:

```http
GET /platforms/cf-prod-01/v2/catalog HTTP/1.1
Host: broker.example.com
X-Broker-API-Version: 2.15
Authorization: Basic <credentials>
```

Resource operations use the same prefix:

```text
GET    /platforms/{platformInstanceId}/v2/catalog
PUT    /platforms/{platformInstanceId}/v2/service_instances/{serviceInstanceId}
PATCH  /platforms/{platformInstanceId}/v2/service_instances/{serviceInstanceId}
DELETE /platforms/{platformInstanceId}/v2/service_instances/{serviceInstanceId}
PUT    /platforms/{platformInstanceId}/v2/service_instances/{serviceInstanceId}/service_bindings/{bindingId}
DELETE /platforms/{platformInstanceId}/v2/service_instances/{serviceInstanceId}/service_bindings/{bindingId}
GET    /platforms/{platformInstanceId}/v2/service_instances/{serviceInstanceId}/last_operation
```

The list above illustrates how a prefix is added to the base path; HTTP methods and OSB API endpoint paths still follow the specification version supported by the broker. When configuring the URL on a specific platform, check whether that platform appends `/v2/...` to the base URL or requires the full URL, avoiding duplicate `/v2/v2` configuration.

The prefix should follow a consistent structure, such as `/platforms/{platformInstanceId}`. Do not use display names as identifiers because names can change or collide. Also never put passwords, tokens, or secrets in the path: URLs routinely appear in access logs, traces, and proxy histories.

## 3. Request Identification and Routing Flow

The broker should resolve `platformInstanceId` at the start of the processing flow, then pass the resolved context down to business layers. The overall flow:

```mermaid
flowchart TD
    A[Platform sends OSB API request] --> B[Gateway receives prefixed URL]
    B --> C[Extract platformInstanceId]
    C --> D[Look up Platform Registry]
    D --> E{Instance exists and is active?}
    E -- No --> F[Return appropriate error]
    E -- Yes --> G[Authenticate caller and verify against instance]
    G --> H{Authorized to call this instance?}
    H -- No --> I[Return 401 or 403]
    H -- Yes --> J[Create PlatformContext]
    J --> K[OSB Controller and Service]
    K --> L[Read or update resources within the right scope]
```

The steps have the following meanings:

1. **Receive path:** the gateway or application receives a request of the form `/platforms/{platformInstanceId}/v2/...`.
2. **Validate identifier:** validate the format and look up the identifier in the Platform Registry. Never automatically create a new instance simply because an unknown ID was received.
3. **Authenticate:** verify the caller using the configured mechanism, such as HTTP Basic, bearer token, or mutual TLS. Then check that the authenticated identity is permitted to call the exact `platformInstanceId` in the URL.
4. **Build context:** create an immutable `PlatformContext` containing the details needed for the request, such as instance ID, platform type, and tenant or organization scope.
5. **Execute business logic:** catalog, provision, update, deprovision, binding, and status queries all receive this context to scope data and operations.

Separating identification from business logic ensures all endpoints apply the same rules. If each controller parses URLs or looks up platform configuration independently, endpoints easily diverge in behavior and may omit authorization checks.

## 4. Organizing Implementation in Spring

### 4.1. Platform Context Model

Create a data type containing only the identification and scoping details needed for the request:

```java
public record PlatformContext(
        String platformInstanceId,
        PlatformType platformType,
        String tenantId
) {}
```

`PlatformType` can be an internal enum:

```java
public enum PlatformType {
    CLOUDFOUNDRY,
    KUBERNETES
}
```

Do not put secrets into `PlatformContext`, because this object may pass through many layers or appear in logs during debugging. Components needing to connect to a control plane should retrieve credentials from a secret store with appropriate permissions.

### 4.2. Looking Up the Platform Registry

The Platform Registry stores the mapping from `platformInstanceId` to instance configuration. A record can contain platform type, tenant or organization scope, active status, management endpoint, and secret reference. Actual secrets should be stored in a secret manager or equivalent secure store.

Example lookup class:

```java
@Service
public class PlatformRegistry {

    private final PlatformInstanceRepository repository;

    public PlatformRegistry(PlatformInstanceRepository repository) {
        this.repository = repository;
    }

    public PlatformContext requireActive(String rawId) {
        if (rawId == null || !rawId.matches("[a-z0-9][a-z0-9-]{0,62}")) {
            throw new PlatformNotFoundException();
        }

        PlatformInstance instance = repository.findByPlatformInstanceId(rawId)
                .filter(PlatformInstance::isActive)
                .orElseThrow(PlatformNotFoundException::new);

        return new PlatformContext(
                instance.getPlatformInstanceId(),
                instance.getPlatformType(),
                instance.getTenantId()
        );
    }
}
```

This snippet illustrates a convention of lowercase letters, digits, and hyphens for slugs. If the system uses UUIDs or another format, replace the validator accordingly. Invalid, non-existent, or inactive IDs must be rejected before running business logic.

### 4.3. Mapping OSB API Endpoints

With Spring MVC, a common prefix can be declared on the controller. Each request extracts `platformInstanceId` from the path variable and resolves it into a `PlatformContext`:

```java
@RestController
@RequestMapping("/platforms/{platformInstanceId}/v2")
public class OsbCatalogController {

    private final PlatformRegistry platformRegistry;
    private final CatalogService catalogService;

    public OsbCatalogController(
            PlatformRegistry platformRegistry,
            CatalogService catalogService
    ) {
        this.platformRegistry = platformRegistry;
        this.catalogService = catalogService;
    }

    @GetMapping("/catalog")
    public CatalogResponse catalog(@PathVariable String platformInstanceId) {
        PlatformContext platform = platformRegistry.requireActive(platformInstanceId);
        return catalogService.getCatalog(platform);
    }
}
```

Controllers for provision, update, deprovision, and binding apply the same approach to obtain context. Pass `PlatformContext` explicitly into business services so readers can clearly see which scope the operation executes within:

```java
@PutMapping("/service_instances/{serviceInstanceId}")
public ProvisionResponse provision(
        @PathVariable String platformInstanceId,
        @PathVariable String serviceInstanceId,
        @RequestBody ProvisionRequest request
) {
    PlatformContext platform = platformRegistry.requireActive(platformInstanceId);
    return provisioningService.provision(platform, serviceInstanceId, request);
}
```

This illustrates routing and context propagation; actual controllers must still comply fully with OSB API request/response models, API version headers, and error rules.

### 4.4. Spring Cloud Gateway Integration

If the broker sits behind Spring Cloud Gateway, the gateway can route all requests with the `/platforms/*/v2/**` prefix to the broker application:

```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: service-broker
          uri: lb://service-broker
          predicates:
            - Path=/platforms/*/v2/**
```

This example preserves the prefix in forwarded requests so the broker application can read `platformInstanceId`. If the gateway uses `StripPrefix` or rewrites paths to drop the prefix, the downstream application will no longer have the identifier in the URL. In that case, the gateway must pass the instance ID via a metadata header set by the gateway itself after authentication, while stripping any header of the same name sent by the client. Never trust an arbitrary header from the Internet as if it were verified by the gateway.

## 5. Combining Identification with Security

`platformInstanceId` is routing information, not proof of authentication. A caller could try altering the ID in the URL; if the broker merely looks up the ID and executes the request, a caller holding valid credentials for staging could attempt to access production.

The broker must bind the authenticated identity to the instance in the URL. For example, each platform instance has its own credential or certificate; after authentication, the broker verifies which `platformInstanceId` that credential is authorized to use. If multiple instances share one credential, the ID in the URL only partitions data rather than proving the request truly originated from the corresponding instance.

Several principles to maintain:

- Do not treat `platformInstanceId` as a password or token. This identifier may appear in URLs and logs.
- Accept only IDs that exist in the registry and are active; never infer configuration from an unfamiliar ID.
- Enforce authorization on every endpoint, including catalog and `last_operation`, not only the provision endpoint.
- Restrict ID format, rejecting `/`, `.` or `..` segments, and anomalous path encodings. Do not perform multiple URL decoding passes.
- Trust `Forwarded` or `X-Forwarded-*` headers only when requests arrive from a configured trusted proxy. Do not use a client-supplied `X-Forwarded-Prefix` to identify an instance.
- Never write `Authorization` headers, tokens, or secrets into logs.

The OSB API includes the `X-Broker-API-Originating-Identity` header to pass originating identity details according to platform conventions. When this header is supported and the caller is authenticated, the broker can use it for auditing or per-user policies. However, originating user identity is not synonymous with `platformInstanceId`; this header should not be the sole source for selecting platform configuration.

## 6. Maintaining Data Scoping and Handling Asynchronous Processing

Platform identification is only valuable when preserved throughout the resource lifecycle. In the database, store `platform_instance_id` alongside the IDs sent by the platform. For example:

| Record | Recommended scoping key | Purpose |
|---|---|---|
| Service instance | `(platform_instance_id, service_instance_id)` | Allows two platforms to have the same service instance ID without collision |
| Service binding | `(platform_instance_id, binding_id)` or foreign key linked to service instance | Isolates bindings by platform |
| Operation | `platform_instance_id` along with service instance and operation key | Ensures status queries belong to the right platform |

When handling a request, the broker must verify that the accessed service instance belongs to the exact `platformInstanceId` in the URL. Never look up a resource solely by `service_instance_id` and return a result without checking ownership. The same rule applies to binding IDs and operation keys.

Provisioning can run asynchronously. In that case, the broker stores `platformInstanceId` in the operation record before pushing work to the queue. Background workers read the context back from this record to select connection configuration and resource scope. Do not rely on the request thread or `ThreadLocal` to carry platform context to another thread; context can be lost when tasks are executed by an executor or message consumer.

Idempotency must also be platform-scoped. When receiving a repeated provision or deprovision request, the broker must look up the operation and service instance within the exact identified platform instance. A repeated request from `cf-prod-01` must not collide with a request carrying the same ID from `cf-staging-01`. A unique key combining `platform_instance_id` with `service_instance_id` and appropriate operation fields can be used according to the data model.

The catalog can be filtered by platform context. For instance, a plan supporting only Cloud Foundry might not appear in the Kubernetes catalog. Filtering should rely on registered instance configuration and capabilities rather than guessing from path names.

## 7. Lifecycle of `platformInstanceId`

The Platform Registry needs clear registration, update, and decommissioning workflows:

1. **Registration:** generate a unique ID, attach platform type, tenant scope, and secret reference. Issue the correspondingly prefixed URL for configuration on the platform.
2. **Update:** update endpoints, certificates, or secrets while preserving the ID if it remains the same platform instance.
3. **Suspension:** transition the instance state to inactive so the broker rejects new requests per the chosen policy.
4. **Decommissioning:** settle remaining resources and operations before closing the instance record. Never reuse an old ID for a different environment.

Do not delete a platform record immediately when an endpoint is disconnected. Historical service instances and operations may still reference that ID. Keeping a tombstone or deactivated record supports auditing and prevents an old ID from accidentally pointing to a new environment.

## 8. Common Pitfalls and Testing Approaches

| Scenario | Consequence | How to handle it |
|---|---|---|
| Using display names as IDs | Renaming breaks links or causes collisions | Use stable IDs independent of display names |
| Checking only whether the ID exists | Callers can probe IDs of other instances | Bind credentials or certificates to the ID |
| Gateway strips prefix before the broker reads the ID | Broker cannot tell which instance owns the request | Preserve the path or pass metadata over a trusted channel |
| Storing service instances by global ID | Platforms can collide on IDs | Use keys scoped with `platform_instance_id` |
| Background worker does not persist platform context | Async tasks may use the wrong configuration | Persist the ID in the operation and pass it explicitly |
| Trusting client-supplied headers | Callers can spoof instances | Accept metadata only from trusted proxies or authentication mechanisms |

Key integration tests include:

- Call the catalog using each prefix and confirm the catalog returns the exact configuration for that instance.
- Send non-existent IDs, malformed IDs, or inactive instance IDs and confirm the broker rejects the request.
- Use `cf-staging-01` credentials with the `cf-prod-01` path and confirm production instances cannot be accessed.
- Create two service instances with the same `service_instance_id` on two different platforms and confirm data remains isolated.
- Send a `last_operation` request using the wrong prefix and confirm another platform's operation status cannot be read.
- Verify the gateway preserves the exact path prefix while ignoring identity headers injected by clients.
- Execute an asynchronous operation, restart or run background workers, and confirm workers use the persisted `platformInstanceId`.

Logs and metrics should include `platformInstanceId` to analyze errors by environment. You can also record `platformType`, request ID, and operation key. Never put credentials, tokens, or sensitive data into metric labels or logs. For high-cardinality metrics, consider using `platformType` as a general label while keeping `platformInstanceId` in logs or traces.

## 9. Conclusion

The `/platforms/{platformInstanceId}` prefix provides a consistent identification point ahead of OSB API `/v2` endpoints. The Platform Registry resolves this identifier into concrete configuration and operational scope; `PlatformContext` carries that context to controllers, services, and background workers. When combined with caller authentication, resource ownership checks, and platform-scoped data keys, a broker can serve multiple Cloud Foundry foundations or Kubernetes clusters on a single system while keeping catalogs, service instances, bindings, and operations isolated.
