# Role of service binding and bindable conditions

In the Open Service Broker API (OSB API), a **service binding** is an access-granting relationship between a provisioned service instance and a consumer such as an application or workload. The broker creates a binding so that the consumer receives the connection information, credentials, or configuration needed to use the service. The **bindable** field in the catalog tells the platform whether a service supports the binding workflow.

With the **SPRING_CLOUD_SERVICE_BROKER** module, it is necessary to clearly separate the lifecycle of a service instance from the lifecycle of a binding. Provision creates a resource such as a database or queue; bind creates access permissions for a consumer; unbind revokes that consumer's permissions; deprovision reclaims the resource. An instance can have multiple independent bindings. This allows the broker to issue and revoke credentials per application without having to recreate or delete shared resources.

## 1. What problem does service binding solve?

After the platform provisions a service instance, the resource may already exist, but the application still does not know how to access it. The application needs a set of information such as hostname, port, database name, username, password, token, or service-specific configuration.

Service binding creates a relationship between an instance and a consumer while providing the data needed for the consumer to use the resource. For example:

- A PostgreSQL instance can issue a dedicated database user for each application.
- A Redis instance can create a separate username/password or ACL for each consumer.
- A message broker can grant publish/consume permissions on a set of queues or topics.
- An object storage service can issue an access key scoped to a bucket or prefix.
- A route or logging service can return a URL or integration configuration instead of typical database credentials.

Without binding, the platform could provision resources, but it would have no standard workflow to receive connection information and manage usage permissions for applications.

Binding also helps isolate consumer permissions. Suppose a database is used by both `orders-api` and `billing-worker`. The broker can create two bindings with two different sets of credentials. When `orders-api` stops using the database, the broker only revokes the credentials of that binding; `billing-worker` continues running.

## 2. Distinguishing service, plan, instance, and binding

These four concepts are interconnected, yet each has a distinct responsibility:

| Object | Role | Example |
|---|---|---|
| Service | Type of service the broker advertises in the catalog | PostgreSQL |
| Service plan | Configuration tier or feature level of a service | Standard, Production |
| Service instance | Concrete resource created from a service and plan | Database `orders-db-prod` |
| Service binding | Access permission of a consumer for an instance | Dedicated credentials for `orders-api` |

Common relationship:

~~~mermaid
flowchart TD
    S["Service: PostgreSQL"] --> P["Plan: Production"]
    P --> I["Instance: orders-db-prod"]
    I --> B1["Binding: orders-api"]
    I --> B2["Binding: billing-worker"]
    B1 --> C1["Credential A / permission A"]
    B2 --> C2["Credential B / permission B"]
~~~

A service can have multiple plans. Each provision operation creates a concrete instance from a service and a plan. That instance may have zero bindings, one binding, or multiple bindings depending on the service's capabilities and the broker's policy.

Binding does not create a new service instance. It creates a consumption relationship and access information for an existing instance. Therefore, the number of bindings does not necessarily equal the number of instances or the number of applications that provisioned the service.

## 3. The bindable field in the OSB API catalog

In the catalog, a service definition advertises the **bindable** property to describe binding capability. This is a service-definition-level property.

Example:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "PostgreSQL database service",
      "bindable": true,
      "plans": [
        {
          "id": "plan-postgresql-standard",
          "name": "standard",
          "description": "Database for standard applications"
        }
      ]
    },
    {
      "id": "svc-static-export",
      "name": "static-export",
      "description": "Static export generation service",
      "bindable": false,
      "plans": [
        {
          "id": "plan-static-export-basic",
          "name": "basic",
          "description": "Generate exports on demand"
        }
      ]
    }
  ]
}
~~~

Meaning:

- **bindable = true:** the service supports service binding. The platform can provide a bind operation for instances of the service; the broker must implement the binding creation and deletion flows according to the OSB API.
- **bindable = false:** the service does not support binding. The platform should not display or send bind requests for instances of that service. If an invalid binding request is received for a non-bindable service, the broker must reject it per the OSB API contract, typically with HTTP 422 Unprocessable Entity.

`bindable` is capability-advertising metadata, not a security mechanism. The broker must still perform server-side checks when receiving a request. Never rely solely on the platform UI hiding the bind button to allow arbitrary requests into the backend.

### bindable is a service-level property

In the OSB API catalog, `bindable` is declared on the service definition, not as a standard property for each plan to independently advertise a bindable value. Therefore, if some plans support binding while other plans do not support it at all, the catalog design needs careful consideration.

Available options:

- Design the plans within the same service with consistent binding capability.
- If two groups have completely different binding capabilities and contracts, consider splitting them into separate service definitions.
- If the broker has a policy restricting binding by plan or tenant, clearly document that limitation in the appropriate documentation/schema and enforce it on the server; do not assume the platform understands a custom bindable flag outside the standard contract.

A service with `bindable=true` can still reject a specific request because the instance is not ready, the consumer lacks permission, quota is exhausted, or parameters are invalid. These conditions are different from the service lacking binding capability altogether.

## 4. Conditions for a valid bind request

When the platform calls bind, the broker should validate across multiple layers. A request should typically be accepted only when the following conditions are met:

1. **The platform is authenticated.** The broker identifies the platform caller through the configured security mechanism.
2. **The service supports binding.** The referenced service definition has `bindable=true`.
3. **The instance exists and belongs to the correct scope.** The instance ID must be looked up within the authenticated platform/tenant scope.
4. **The instance has been provisioned successfully.** The instance is in a ready state, not currently provisioning, deprovisioning, or in an error state that disallows binding.
5. **The service ID and plan ID match.** The IDs in the request must correspond to the service and plan stored with the instance.
6. **The consumer is valid.** The app GUID, bind resource, or consumer context must satisfy the integrated platform's rules.
7. **Policy permits it.** The tenant, plan, quota, and consumer type are allowed to use the service.
8. **Parameters are valid.** Binding parameters must conform to the broker's schema and allowlist.
9. **The binding ID is not already used for a conflicting relationship.** Duplicate requests with the same content can be handled idempotently; requests with different content must be rejected.

Conditions may vary by service type. For example, a PostgreSQL service needs to create a database user, whereas a route service may require a target route or URL. Nevertheless, platform authentication, ownership, instance state, and capability checks remain the foundational steps.

## 5. The bind endpoint in the OSB API

A binding creation request is typically sent using:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id}
~~~

Example:

~~~http
PUT /v2/service_instances/orders-db-prod/service_bindings/orders-api-binding?service_id=svc-postgresql&plan_id=plan-postgresql-production
X-Broker-API-Version: 2.17
Authorization: Bearer <broker-platform-token>
Content-Type: application/json
~~~

The request body may contain context, bind resource, and parameters:

~~~json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-commerce",
    "space_guid": "space-production"
  },
  "bind_resource": {
    "app_guid": "app-orders-api"
  },
  "parameters": {
    "access_mode": "read_write",
    "database_schema": "orders"
  }
}
~~~

Components:

| Component | Role |
|---|---|
| `instance_id` | Identifies the service instance being bound |
| `binding_id` | Identifier for the binding sent by the platform |
| `service_id` | Confirms the instance's service definition |
| `plan_id` | Confirms the provisioned plan |
| `context` | Platform or tenant metadata per the integration contract |
| `bind_resource` | Consumer/resource information to associate, if applicable |
| `parameters` | Binding options within schema limits |

In some older versions or legacy integrations, the request may use `app_guid` in a compatibility position. Follow the exact OSB API version and platform client; if legacy fields are supported, normalize them to an internal consumer model in the adapter.

## 6. What does the binding response provide?

When binding succeeds, the broker returns the information needed for the platform to pass to the consumer. Depending on the service type and binding style, the response may contain:

- **credentials:** authentication information or connection configuration such as URI, hostname, port, username, password, or token.
- **syslog_drain_url:** log destination address when the service provides a syslog drain.
- **route_service_url:** URL of a route service.
- **volume_mounts:** volume mount descriptions if the service supports this binding type.
- **endpoints:** endpoint metadata according to supported capabilities and API version.

Example credentials response for PostgreSQL:

~~~json
{
  "credentials": {
    "uri": "postgresql://orders_api:secret@db.example.internal:5432/orders",
    "hostname": "db.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "orders_api",
    "password": "<secret>"
  }
}
~~~

This is an illustrative example. The broker only returns fields appropriate for the binding type and published contract. Not every binding needs to return all fields; some service types return a route URL or other configuration instead of database credentials.

The information in the response is usually stored or injected by the platform into the application's environment, such as environment variables or a Kubernetes Secret managed by an adapter/controller. Therefore, the binding response must be treated as sensitive data. Do not log the raw response, do not include passwords in exceptions, and do not return credentials belonging to another binding.

## 7. An instance can have multiple bindings

The ability to have multiple bindings is one of the key reasons for managing bindings separately from instances.

For example, the PostgreSQL instance `orders-db-prod` is used by two consumers:

| Binding | Consumer | Permissions | Credentials |
|---|---|---|---|
| `orders-api-binding` | `orders-api` | Read/write on orders schema | User `orders_api` |
| `billing-worker-binding` | `billing-worker` | Read-only on reconciliation data | User `billing_worker` |

Each binding has its own ID, state, consumer, and credentials. If `orders-api` is deleted, the broker unbinds that application's binding and revokes the `orders_api` user, while `billing-worker` can continue using the instance.

Do not assume every service allows an unlimited number of bindings. The broker can apply quotas or policies on the number of consumers, number of credentials, consumer types, or granted permissions. Those limits must be checked when creating a binding and persisted for unbind, audit, and retry handling.

## 8. Binding lifecycle: bind and unbind

Typical lifecycle:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant R as Backend
    participant A as Application

    P->>B: PUT service_bindings/{binding_id}
    B->>B: Validate bindable, instance, consumer, policy
    B->>R: Create user / token / permission
    R-->>B: Credential and access reference
    B->>B: Persist binding record
    B-->>P: Binding response
    P-->>A: Deliver connection data
    A->>R: Use service
    P->>B: DELETE service_bindings/{binding_id}
    B->>R: Revoke credential / permission
    R-->>B: Revocation result
    B->>B: Mark binding removed
    B-->>P: Unbind response
~~~

### Bind

The broker creates permissions or configuration for the consumer. The flow typically includes:

1. Verify that the service is bindable and the instance is active.
2. Verify ownership and consumer context.
3. Validate the binding ID, quota, and parameters.
4. Create scoped credentials or policies in the backend.
5. Persist the binding record and secret reference.
6. Return the binding response to the platform.

The broker should persist the binding record first or coordinate an appropriate transaction/outbox to avoid creating a backend user while losing track of it in the broker. If the backend and database cannot participate in the same transaction, an idempotency key or reconciliation/compensation process is required.

### Unbind

The platform sends:

~~~http
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id}
~~~

The broker locates the exact binding, revokes the credentials or permissions in the backend, updates the state, and returns a response per the OSB API contract. Unbind does not deprovision the instance and must not revoke credentials of other bindings.

If the backend times out, the broker needs to reconcile before recreating or marking it as failed. Repeated unbind requests must be handled safely: if the credentials have already been revoked, subsequent attempts must not recreate permissions or delete the wrong resources.

## 9. bindable does not replace authorization

A service having `bindable=true` only means the broker advertises support for binding. It does not mean every caller is authorized to bind every instance.

For example:

- Tenant A has a PostgreSQL instance in the production namespace.
- An application belonging to tenant B sends a bind request with a guessable instance ID.
- The service definition has `bindable=true`.

The broker must still reject the request because the consumer is outside the permitted scope. The `bindable` field is not an ACL, not a credential, and not proof of ownership.

Security checks should include:

- Authenticating the platform and checking the principal.
- Mapping the instance to the stored tenant/platform scope.
- Verifying that the consumer belongs to an authorized scope or has sharing permissions.
- Granting least-privilege permissions on the backend.
- Using distinct credentials per binding whenever possible.
- Storing secrets in a secret manager or encrypted store.
- Revoking permissions for the exact binding on unbind.
- Auditing binding/unbinding without logging secrets.

Do not use `app_guid`, namespace, or consumer ID sent by the caller as independent proof of authentication. These values must be cross-checked against the platform identity and a trusted mapping.

## 10. Bindability by service type

Not all services provide the same type of binding.

| Service type | What a binding can create | Typical response data |
|---|---|---|
| Relational database | Database user, role, schema grant | URI, host, port, database, username, password |
| Cache | ACL user or token | Host, port, username, password, TLS settings |
| Message broker | User and permissions on queues/topics | Broker URL, credentials, topic/queue metadata |
| Object storage | Access key or bucket-scoped policy | Endpoint, bucket, access key, secret |
| Syslog service | Log destination registration | Syslog drain URL |
| Route service | Route and target registration | Route service URL |
| Volume service | Mount permission or volume attachment metadata | Volume mount metadata |

A service can be bindable even if the response is not a traditional username/password pair. The concept of binding is the relationship and workflow for granting permissions/configuration to a consumer; the returned data depends on the service type.

A non-bindable service can still create useful instances. For example, a broker creates a data export or runs an on-demand processing job whose results are retrieved through another defined workflow. If the consumer needs access information after provisioning, the broker must provide an appropriate mechanism and clearly state whether it is represented as an OSB binding.

## 11. Implementing bindable conditions in Spring Cloud Service Broker

In Spring Cloud Service Broker, the catalog provider must advertise the correct `bindable` value for the service definition. The exact configuration depends on the library version and how the application builds the catalog.

At the business layer, there should be a centralized policy service:

~~~java
public void assertBindingAllowed(
        ServiceInstance instance,
        ServiceDefinition service,
        AuthenticatedPlatform platform,
        ConsumerReference consumer) {

    if (!service.isBindable()) {
        throw new ServiceNotBindableException();
    }

    if (!instance.isActive()) {
        throw new ServiceInstanceNotReadyException();
    }

    ownershipPolicy.assertConsumerCanAccess(
        platform,
        instance,
        consumer
    );

    bindingQuota.assertAvailable(instance.tenantId());
}
~~~

This is illustrative pseudocode; getter names and model types must be adjusted to match your Spring Cloud Service Broker version. The idea is not to rely solely on the catalog, but to re-check capability and policy right before creating a binding.

A service handling bindings can implement the framework's corresponding abstraction, typically `ServiceInstanceBindingService`, with methods for creating and deleting bindings. The request adapter converts the request into an internal command, the domain service performs validation and calls the backend adapter, and then the framework response is constructed from the result.

Reference package structure:

~~~text
broker/
  catalog/
    ServiceCatalogConfiguration
  binding/
    ServiceInstanceBindingServiceImpl
    BindingCommand
    BindingPolicyService
    BindingCredentialService
    BindingRepository
  instance/
    ServiceInstanceRepository
  backend/
    DatabaseBindingAdapter
    CacheBindingAdapter
    MessagingBindingAdapter
  security/
    OwnershipPolicy
    SecretStore
~~~

Do not place user/role provisioning logic, tenant checks, and credential storage directly inside controllers. Using a domain service ensures synchronous, asynchronous, and retry flows enforce the same policy.

## 12. Binding storage model

A binding record can store:

| Field | Purpose |
|---|---|
| internal_binding_id | Broker's internal key |
| platform_id | Platform that created the binding |
| binding_id | Binding identifier from the OSB request |
| instance_id | Associated instance |
| tenant_id | Verified ownership |
| consumer_id | Application/workload using the service |
| binding_state | Creating, active, unbinding, or revoked state |
| backend_principal_id | User/role/token reference in the backend |
| secret_reference | Reference to the secret store |
| request_fingerprint | Detects duplicate bind requests |
| created_at / updated_at | Auditing and lifecycle management |

Do not store plaintext passwords/tokens in the binding table if secrets can be stored in a secret manager. The binding record only needs to keep the secret reference and non-sensitive metadata required for revocation.

The unique key should reflect the platform's ID scope, for example `(platform_id, instance_id, binding_id)` if the contract allows duplicate binding IDs across platforms. Use foreign keys or business invariants to ensure a binding always references a valid instance.

## 13. Idempotency during bind

The platform may retry bind when a response is lost. The broker needs to distinguish duplicate requests with the same content from conflicting requests.

| Binding state | New request | Behavior |
|---|---|---|
| Does not exist | Valid binding | Create binding and credentials |
| Creating | Same ID and fingerprint | Return in-progress operation/result |
| Active | Same ID and fingerprint | Return stored result per contract |
| ID exists | Different consumer or parameters | Report conflict, do not overwrite |
| Unbinding/revoked | Stale duplicate bind request | Apply generation/lifecycle policy; do not auto-resurrect credentials |

If the backend creates credentials successfully but the response is lost, the broker should use an idempotency key or look up the principal by binding ID/tag before creating new credentials. If the backend does not support idempotency, store a correlation ID and run a reconciliation process to avoid creating multiple users for a single binding.

The fingerprint should be computed from a normalized request, including platform scope, instance, binding ID, consumer identity, and parameters affecting permissions. Do not include raw secrets in logs or in observable fingerprints.

## 14. Handling bindability errors and binding errors

Common cases:

| Scenario | Handling |
|---|---|
| Service has `bindable=false` | Reject bind per OSB API, typically 422 |
| Instance has not finished provisioning | Reject or ask the platform to retry per contract |
| Service/plan ID mismatch | Reject, do not issue credentials |
| Caller lacks ownership | Reject without exposing another tenant's instance |
| Invalid consumer context | Reject request |
| Binding parameters fail schema | Return validation error |
| Binding quota exhausted | Reject per policy/quota |
| Backend credential creation fails | Do not return binding success; persist state and clean up partial creation |
| Duplicate bind request | Replay stored result or current operation |
| Backend timeout after credential creation | Reconcile before recreating |

A `bindable=false` error is a service capability error. Unauthorized tenant, unready instance, or invalid parameters are distinct errors. Do not collapse all of them into a generic message that makes it hard for the platform and operators to diagnose the cause.

## 15. When should bindable not be advertised?

A service should have `bindable=false` when the product workflow does not involve linking a consumer under the OSB binding model. For example, the service only produces an artifact or runs an on-demand job whose output is retrieved through another defined API or workflow.

Do not set `bindable=false` merely because:

- The broker has not finished implementing binding code even though the product truly needs binding.
- Credential generation is hard to implement.
- There is currently only one consumer.
- You want to skip access permission management.
- You want to avoid writing the unbind operation.

If a service requires applications to access a resource via credentials or requires registering consumers, implement binding and unbinding according to the contract. If the service genuinely has no concept of consumer binding, advertise `false` and provide another clear usage mechanism.

For services with `bindable=true`, the broker must maintain binding capability consistently throughout the lifecycle of created instances. Catalog metadata changes must be evaluated against existing instances and previously persisted platform selections.

## 16. Testing bindable and service binding

Tests should verify both catalog metadata and server behavior:

| Case | Input | Expected result |
|---|---|---|
| Bindable catalog | Service supports binding | Catalog returns `bindable=true` |
| Non-bindable catalog | Service does not support binding | Catalog returns `bindable=false` |
| Bind non-bindable service | PUT binding request | Returns 422 per contract, no backend call |
| Bind active instance | Bindable service, valid consumer | Creates binding and returns response |
| Bind provisioning instance | Instance not ready | Rejected per state policy |
| Bind wrong service/plan | ID does not match instance | Rejected, no credentials created |
| Bind wrong tenant | Caller lacks permission | Rejected, no data leaked |
| Invalid bind parameters | Unknown field or wrong type | Validation error, no backend call |
| Multiple consumers | Two different binding IDs | Two independent bindings, separate credentials |
| Bind retry | Same ID and content | No duplicate credentials created |
| Binding ID conflict | Same ID but different consumer | Conflict |
| Unbind one consumer | Two active bindings | Only revokes the specified binding |
| Unbind retry | Credentials already revoked | Completes idempotently, does not affect other bindings |
| Backend timeout | Credentials may have been created | Reconcile before recreating |
| Secret handling | Response contains password/token | Secret not logged, secret reference stored properly |

Include unit tests for `BindingPolicyService`, integration tests for OSB endpoints and repositories, and backend adapter tests to confirm credentials are created/revoked for the exact binding. Test the catalog separately to prevent situations where the server supports binding while the catalog advertises `false`, or the catalog advertises `true` while the handler does not work.

## 17. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating bindable as authorization | Invalid callers can access instances | Authenticate and check ownership on the server |
| Merging binding with instance | Unbinding one app can break another app | Store bindings separately per consumer |
| Service declares bindable without a handler | Platform sends requests that broker cannot handle | Implement both bind and unbind |
| Only hiding bind button in UI | Direct requests can still reach the broker | Check bindable server-side |
| Sharing credentials across all apps | Cannot revoke permissions individually | Per-binding credentials |
| Deleting only the binding record | Backend user/token remains active | Revoke permissions before marking revoked |
| Trusting caller-supplied app_guid | May bind to the wrong consumer | Verify context against platform identity |
| Not handling duplicate requests | Creates multiple users/credentials | Fingerprinting and idempotency |
| Advertising different bindable values per plan without a clear contract | Platform misunderstands service capability | Keep service-level capability consistent or split services |
| Logging binding responses | Leaks credentials | Redaction and secret store |

## 18. Key principles to remember

A service binding is a relationship between a service instance and a consumer that needs to use that instance. The `bindable` field in the catalog tells the platform whether the service supports the OSB API binding workflow. When true, the broker must be able to create and revoke bindings; when false, the broker must reject bind requests per the contract.

When implementing in Spring Cloud Service Broker, keep these principles in mind:

- Service and plan describe the service offering; instance is the provisioned resource; binding is the consumer's access permission.
- `bindable` is advertised at the service definition level.
- `bindable=true` does not replace authentication, authorization, ownership, or instance state checks.
- Bind is executed only when the instance is ready, service/plan match, and the consumer is permitted.
- Each binding has its own ID, consumer, state, and credential/secret reference.
- The binding response returns only connection information appropriate for the service type.
- Unbind revokes only that binding's permissions; deprovision reclaims the instance.
- Duplicate requests must be handled idempotently; duplicate IDs with different content must be rejected.
- Secrets must not be written to logs or stored unnecessarily in plaintext.
- Catalog, binding handler, and unbind handler must advertise and enforce the same capability.

By clearly separating bindability, access permissions, and resource lifecycle, the broker can serve multiple consumers on the same instance, revoke each permission independently, and integrate consistently with Cloud Foundry or Kubernetes adapters.
