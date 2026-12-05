# `bind_resource`, `app_guid`, `route`, and platform-specific data

When an application or workload needs to use a service instance, the platform sends a service binding creation request to the broker. This request can contain `bind_resource` to describe the consuming resource being bound, such as a Cloud Foundry application with an `app_guid` or a route to be attached to a route service. The request can also contain `context` to provide platform environment details and `parameters` to specify binding-specific options.

These fields serve different purposes. `bind_resource` describes the target receiving the binding; `app_guid` identifies an application on platforms that have the concept of an application GUID; `route` describes a route associated with the binding; `context` supplies deployment context such as organization, space, namespace, or platform metadata. The broker must read the exact data supported by the platform, verify resource ownership, and translate the data into an internal business model. Do not assume every platform sends the same structure or includes the same fields as Cloud Foundry.

With `SPRING_CLOUD_SERVICE_BROKER`, the goal is to create a binding tailored to the workload using the service, issue least-privilege credentials or connection information, persist the mapping for revocation, and handle duplicate requests safely.

## 1. A binding links a service instance to a consumer

A service instance represents a service resource managed by the broker, such as a PostgreSQL database, a Redis deployment, or an object storage bucket. A service binding represents the permissions or connection information granted to a specific consumer.

One instance can have multiple bindings. For example, the `orders-db` database can issue one account for the backend API, a read-only account for reporting, and a migration account for a deployment pipeline. Each binding has its own identifier and a lifecycle independent of the instance.

```mermaid
flowchart TD
    I[Service instance: orders-db] --> B1[Binding: backend-api]
    I --> B2[Binding: reporting-job]
    I --> B3[Binding: migration-task]
    B1 --> C1[Read/write credentials]
    B2 --> C2[Read-only credentials]
    B3 --> C3[Time-limited migration credentials]
    B1 --> W1[Consumer workload A]
    B2 --> W2[Consumer workload B]
    B3 --> W3[Consumer workload C]
```

The broker must manage both instances and bindings. When unbinding a consumer, the broker revokes that binding's credentials/permissions without deleting the shared database. When deprovisioning an instance, the broker must handle remaining bindings according to OSB API rules and service policy.

## 2. Create binding request per OSB API

The platform calls the binding creation endpoint with `instance_id` and `binding_id` in the path. The request body contains the service identifier, plan, and additional information appropriate for the operation.

Illustrative request example for a Cloud Foundry application:

```http
PUT /v2/service_instances/instance-42/service_bindings/binding-9a?service_id=postgres-service&plan_id=standard HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
```

```json
{
  "service_id": "postgres-service",
  "plan_id": "standard",
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-42",
    "space_guid": "space-17"
  },
  "bind_resource": {
    "app_guid": "app-81f2",
    "route": "orders.example.com"
  },
  "parameters": {
    "database": "orders",
    "role": "read-write"
  }
}
```

This example shows application `app-81f2` requesting a binding to the `orders` database while also providing an associated route if the integration flow requires route details. This is resource/context metadata; the broker must still verify that the application belongs to the proper organization/space and is authorized to use the service instance.

`bind_resource` is an optional object in the OSB API contract. Not every binding is attached to an application or route. For example, an administrative job, a pipeline, or a consumer without a route might not send `app_guid` or `route`. The broker must handle both an absent object and an object containing only a subset of properties.

## 3. Distinguishing `bind_resource` and `context`

These two fields often carry platform-related data, but they are not interchangeable.

| Component | Purpose | Example |
|---|---|---|
| `bind_resource` | Describes the resource receiving the binding or resource info attached to the binding | `app_guid`, `route` |
| `context` | Provides platform/tenant context where the request originated | platform, organization, space, namespace, or environment metadata |
| `parameters` | Business options sent by the user or platform for the binding | database name, role, scope, or feature flag |
| `binding_id` | Binding identifier within the broker | `binding-9a` in URL |
| `service_instance_id` | Identifier of the instance being bound | `instance-42` in URL |

`context` usually has a platform-dependent structure and may be passed by the platform across multiple OSB operations. `bind_resource` describes the specific target receiving the binding. `parameters` is business input data that the broker must validate against the plan's schema and service policy.

Do not copy the entire context into the binding record without filtering. Persist only the attributes needed to identify the tenant, verify permissions, audit, or support lifecycle operations. Context may contain volatile data, sensitive metadata, or platform-specific fields.

## 4. `app_guid` in `bind_resource`

`app_guid` is the application identifier on platforms that use GUIDs to manage applications. With Cloud Foundry, this field helps the broker understand which application will consume the credentials or service binding.

The broker can use the app GUID to:

- Associate the binding record with the consuming application.
- Verify that the application and service instance belong to the same organization/space or permitted scope.
- Record an audit trail of the consumer receiving the credentials.
- Apply specific policies, such as limiting the number of bindings or assigning roles by workload type.
- Support traceability during unbind or access permission incident investigations.

`app_guid` is neither a credential nor proof that the caller has permissions on the application. The broker must not treat a syntactically valid GUID string as proof of authentication. Rely on platform authentication, trusted context, and/or platform API calls to verify the resource when required by policy.

### Compatibility with the legacy `app_guid` field

Some older versions or legacy integrations may pass `app_guid` at the top level of the binding request. The OSB API moved resource information into `bind_resource`; when supporting older platforms, the adapter can normalize the legacy value into the internal model. Clearly identify the API version and target platform behavior, avoiding reading both locations and silently picking one if they conflict.

If both the legacy compatibility field and `bind_resource.app_guid` appear, the broker should apply an explicit rule: verify whether they match; if they differ, reject the request or handle according to a published compatibility policy. Do not use a client-supplied value to override an identity verified by the platform.

## 5. `route` and route service scenarios

`route` inside `bind_resource` applies when a binding is attached to a route, such as route service integration on a supporting platform. It tells the broker which route is associated with the consumer or needs to be configured so traffic flows through the intermediary service.

For example, a route service can perform security checks, logging, request filtering, or policy enforcement before requests reach the application. When the platform requests a route binding, the broker must determine whether the submitted route belongs to the tenant's scope and is supported by the service.

Do not confuse `bind_resource.route` with `route_service_url` in the binding response. `route` is input data describing the route associated with the resource; `route_service_url` is response data that the broker can provide to the platform when the service acts as a route service. The two fields sit on opposite sides of the protocol.

An example response for a route service may include:

```json
{
  "route_service_url": "https://route-proxy.example.net"
}
```

This is only an example value. The URL must point to an actual endpoint with TLS and authentication according to the service design. The broker should not return a URL derived directly from an untrusted route string.

Not every service binding has a route. For standard database credential bindings or object storage bindings, `route` may be absent and the broker does not need to produce route service behavior.

## 6. Platform-specific data: Cloud Foundry and Kubernetes

The OSB API aims to provide a common contract, but some `context` and `bind_resource` data is platform-specific. The broker should build a translation layer from platform payloads to a platform-neutral domain model.

### Cloud Foundry

In Cloud Foundry, `context` can contain the platform identifier along with organization and space GUIDs. `bind_resource.app_guid` can identify the bound application; `bind_resource.route` can appear in flows involving route services.

The broker can use this data to determine ownership scope and consumer identity. However, organization/space/app GUIDs are only identifiers. To verify authorization, trust the request source and verify mappings with the platform according to deployment policy.

### Kubernetes

Kubernetes does not have a single standard `app_guid` or route concept equivalent across all workloads. A Kubernetes integration may pass namespace, cluster, workload name, service account, or workload identifiers in a platform/adapter-specific context. Not all of these fields are standard `bind_resource` fields in the OSB API.

Example custom context from a Kubernetes integration:

```json
{
  "platform": "kubernetes",
  "cluster_id": "cluster-prod-01",
  "namespace": "orders",
  "workload": {
    "kind": "Deployment",
    "name": "orders-api",
    "service_account": "orders-runtime"
  }
}
```

The broker can map this context to an internal consumer identity such as `cluster-prod-01/orders/Deployment/orders-api`. Verification must rely on the identity calling the broker, Kubernetes API access rights, or an established trust mechanism. Do not treat a namespace or service account submitted in the request as proof of ownership if it has not been verified.

### Designing a platform-neutral layer

An internal model can contain optional fields:

```java
public record BindingConsumer(
        String platform,
        String tenantId,
        String applicationId,
        String route,
        String namespace,
        String workloadName,
        String workloadKind) {
}
```

The Cloud Foundry adapter can map `bind_resource.app_guid` to `applicationId` and `bind_resource.route` to `route`. The Kubernetes adapter can map namespace/workload from the verified context. The binding domain uses `BindingConsumer` without directly depending on each platform's field names.

Do not invent a fake `app_guid` field for Kubernetes merely to force both platforms into the same structure. Keep separate attributes when they carry different meanings, and use an internal consumer identifier when a unified key or audit field is needed.

## 7. Binding flow inside the broker

A binding creation flow can be broken down into steps:

1. Receive `service_instance_id` and `binding_id` from the path, along with service ID, plan ID, context, bind resource, and parameters.
2. Authenticate the caller/platform and determine the tenant from a trusted source.
3. Locate the service instance; verify the instance is ready and belongs to a tenant permitted to use it.
4. Check that the service/plan supports binding; validate `bind_resource` against the consumer type and service capabilities.
5. Validate parameters, apply defaults, and verify consumer permissions.
6. Create credentials or access grants on the provider with minimum scope.
7. Persist the binding record linked to the instance, consumer, provider credential reference, and state.
8. Return the binding response per OSB API so the platform delivers credentials or endpoints to the consumer.

Sequence diagram:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant D as Binding Store
    participant X as Provider
    P->>B: Create binding (instance_id, binding_id, bind_resource)
    B->>B: Authenticate tenant, consumer, and parameters
    B->>D: Check binding/idempotency
    B->>X: Create credentials/access permissions
    X-->>B: Credentials or provider reference
    B->>D: Save binding and ACTIVE state
    B-->>P: Binding response
```

If credential creation can take significant time, check the synchronous requirements of the binding endpoint in the OSB API and supported version. Do not apply provision/update async mechanisms to bind unless the protocol allows that operation.

## 8. Request model in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker maps the HTTP request to a model such as `CreateServiceInstanceBindingRequest`. Depending on the library version, the model may expose accessors for service instance ID, binding ID, service definition ID, plan ID, context, bind resource, and parameters.

An adapter should convert this request into a business command:

```java
public record CreateBindingCommand(
        String instanceId,
        String bindingId,
        String serviceId,
        String planId,
        BindingConsumer consumer,
        Map<String, Object> parameters) {
}
```

The conversion must handle optional fields and legacy data explicitly. For example, if `bind_resource` is absent, the consumer may be a workload not attached to a specific application. Do not synthesize a fake `applicationId` or substitute `bindingId` for the consumer identity.

Illustrative adapter example for the reactive API style:

```java
@Service
public class BrokerBindingService implements ServiceInstanceBindingService {

    private final CreateBindingUseCase createBinding;

    public BrokerBindingService(CreateBindingUseCase createBinding) {
        this.createBinding = createBinding;
    }

    @Override
    public Mono<CreateServiceInstanceBindingResponse>
            createServiceInstanceBinding(CreateServiceInstanceBindingRequest request) {
        CreateBindingCommand command = mapper.toCommand(request);
        return createBinding.execute(command)
                .map(result -> CreateServiceInstanceBindingResponse.builder()
                        .credentials(result.credentials())
                        .build());
    }

    // Remaining methods are implemented according to the library's exact interface.
}
```

This is an example adapter structure; packages, accessors, and signatures may vary by Spring Cloud Open Service Broker version. Compile against your actual dependencies and implement all interface methods. Consumer validation, credential creation, and binding persistence logic should reside in a separate use case.

## 9. Building the binding response and information returned to the consumer

After binding creation succeeds, the broker returns a response containing the information for the platform to supply to the consumer. The most common field is `credentials`; additionally, the response may contain specialized fields such as `syslog_drain_url`, `route_service_url`, `volume_mounts`, or `endpoints` when supported by the service and platform accordingly.

Database binding example:

```json
{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_app_81f2",
    "password": "<generated-secret>",
    "sslmode": "verify-full"
  }
}
```

The broker must create least-privilege credentials tied to the exact binding. Do not share a single administrative account across all consumers when separate accounts can be issued. Secrets must be generated using a secure random source, transmitted over protected channels, and excluded from logs.

If the platform supports service binding lifecycle and persists credentials, the broker must understand that the platform may retain the response. If the broker needs to re-provide credentials in retry scenarios, it must have a secure storage or regeneration design. Do not store plaintext passwords in the binding record without proper justification and protection measures.

## 10. Validating and authorizing platform-specific data

Fields such as `app_guid`, `route`, namespace, or workload name do not by themselves prove that the caller is authorized to create a binding. The broker must verify:

- The caller is authenticated via the platform's mechanism.
- The service instance belongs to the tenant/organization identified from a trusted source.
- The consumer resource belongs to a tenant or scope permitted to use the instance.
- The route, if present, falls within managed scope and is permitted to attach to the route service.
- The plan supports the requested binding type and parameters.
- The created credentials have minimum permissions matching the role/scope.

Do not merely validate GUID syntax or namespace format. A well-formed `app_guid` belonging to another organization must still be rejected. Similarly, do not treat client-supplied `context.organization_guid` as an authoritative identity unless it has been verified.

When calling platform APIs to verify an app or route, enforce timeouts, retry limits, and clear error handling. If the platform is temporarily unreachable, the broker must not issue credentials under the assumption that permissions are valid.

## 11. Idempotency and binding lifecycle

The platform may resend a binding creation request when a response is lost. The broker must process duplicate requests based on `binding_id` and normalized content.

- If the binding ID already exists and belongs to the same instance/consumer with the same request semantics, return the corresponding result per retry policy.
- If the same binding ID is attached to a different instance or consumer, reject the conflict.
- If the provider already created credentials but the broker failed to save the binding due to a crash, reconcile via provider reference or idempotency key so a second credential is not created.
- If the response contains a non-retrievable secret, decide the retry strategy: store an encrypted secret under controlled access, safely regenerate credentials, or return an error with actionable guidance.

The binding record should store `binding_id`, `instance_id`, tenant, consumer identity, provider credential/resource reference, state, and creation/revocation timestamps. During unbind, the broker uses this mapping to revoke the exact credentials or permissions rather than relying on the `app_guid`/route resent by the platform.

Unbind must be idempotent per policy. If credentials have already been revoked at the provider, repeated calls must not cause unrecoverable errors or accidentally delete another binding's resources.

## 12. Handling the absence of `bind_resource`

Not every consumer is an application or route. For example, an operational task, a CI job, an integration service, or an external system outside the platform may request a binding without an app GUID.

The broker must define per service:

- Is a binding required to be tied to an application/workload?
- If `bind_resource` is absent, can the consumer be determined from `context` or authenticated identity?
- Are bindings without a specific consumer allowed, such as administrative credentials for a controlled workflow?
- Is it necessary to limit the number of bindings or require additional metadata?
- If the service is a route service or volume service, which resource fields are mandatory per the platform contract?

Do not assume `bind_resource` is always present. If the service requires an app GUID to create per-application credentials, enforce that condition in the use case and return a clear error when missing. If the service does not need an app GUID, allow bindings without this field.

## 13. Differences between application, route, and volume bindings

The OSB API can be used for many different service types. The broker must understand the exact consumer type and response supported by the platform.

| Binding type | Potentially relevant input data | Potentially used response data |
|---|---|---|
| Application binding | `bind_resource.app_guid`, organization/space context | `credentials` |
| Route service binding | `bind_resource.route`, platform context | `route_service_url` and related API fields |
| Volume service binding | Integration-specific volume/workload context and metadata | `volume_mounts` if supported by platform and service |
| Non-application consumer | Integration context/identity and parameters | `credentials` or appropriate endpoint |

Not every platform supports every binding type. `volume_mounts` has its own structure and lifecycle; `route_service_url` cannot replace standard credentials either. Advertise capabilities and design responses according to the actual service type.

## 14. Common mistakes

**Treating `app_guid` as an authenticated identity:** A GUID only identifies a resource; it does not prove the caller has permissions. Verify tenant and ownership.

**Requiring `bind_resource` for every service:** Consumers that are neither applications nor routes may omit this object. Require the field only when the business logic genuinely needs it.

**Confusing `route` with `route_service_url`:** One field is input data describing the route; the other is the URL returned by the broker for the route service. Do not use them interchangeably.

**Equating Cloud Foundry and Kubernetes:** Kubernetes does not have a universal app GUID/route for all workloads. Use adapters and a neutral consumer model, keeping platform-specific fields separate.

**Trusting request-supplied context:** Organization, space, namespace, or cluster IDs must be verified across the platform's trust boundary.

**Issuing admin credentials for every binding:** Every consumer should receive least-privilege permissions and dedicated credentials when the provider supports it.

**Not storing the binding mapping:** During unbind, the broker will not know which credentials or permissions to revoke. Store the provider reference and consumer mapping immediately upon creation.

**Not handling retries:** Duplicate requests can create multiple users or credentials. Use binding ID, fingerprinting, and provider idempotency.

## 15. Testing bind_resource and platform data

The following cases should be tested:

| Case | Outcome to verify |
|---|---|
| Valid `bind_resource.app_guid` | Consumer is mapped accurately and ownership is verified |
| `bind_resource.route` present | Route is validated and processed only if the service supports it |
| `bind_resource` absent | Behavior complies with service policy |
| Only `app_guid` or only `route` present | Broker handles optional fields independently |
| `app_guid` outside tenant | Rejected and no credentials created |
| Valid Cloud Foundry context | Organization/space mapping is verified |
| Kubernetes context | Namespace/workload is mapped by its dedicated adapter |
| Legacy data in legacy `app_guid` position | Normalized compatibly or conflict explicitly rejected |
| Duplicate request with same binding ID | No duplicate credentials or permissions created |
| Unbind after successful binding | Exact credentials revoked and state updated |
| Response | Returns only credentials/route/volume fields appropriate for the service |

Beyond mapper unit tests, add integration tests sending requests through the OSB API endpoint to verify that the framework deserializes `bind_resource`, `context`, and `parameters` as expected. Tests should also cover absent fields, empty objects, unknown fields, and invalid data.

## 16. Implementation sequence for a service broker

When implementing bindings with platform-specific data, follow this sequence:

1. Determine the consumer types supported by the service: application, route, volume, or external consumer.
2. Determine which fields belong in `bind_resource` and which belong in `context`.
3. Define a dedicated parameter schema for binding and check the `bindable` capability.
4. Write adapters translating Cloud Foundry/Kubernetes data into an internal consumer identity.
5. Verify tenant, application, route, or workload across the appropriate trust boundary.
6. Build a use case creating credentials/access permissions with least privilege.
7. Persist the binding mapping, provider reference, and state keyed by `binding_id`.
8. Return the appropriate binding response, protect secrets, and avoid advertising unsupported fields.
9. Implement unbind to revoke exact permissions and handle duplicate requests.
10. Test missing fields, conflicting fields, wrong tenants, retries, restarts, and platform integration.

By clearly distinguishing `bind_resource`, `app_guid`, `route`, `context`, and `parameters`, the broker can support multiple consumer types without coupling business logic to a specific platform. Verifying resources, persisting binding mappings, and issuing least-privilege credentials keep the bind/unbind lifecycle secure and operable over the long term.
