# Roles of Marketplace, Service Broker, and Service Instance in Cloud Foundry

## Context

Cloud Foundry provides a marketplace for application users to discover and consume services such as PostgreSQL, Redis, message queues, or object storage. The marketplace does not directly create databases or issue credentials. It displays the service offerings and service plans that the platform has registered from service brokers.

A service broker is an application or standalone service that implements the Open Service Broker API (OSB API) contract. When a user selects a service in the marketplace, Cloud Foundry calls the broker to fetch the catalog, provision service instances, create bindings, and reclaim resources when needed. The broker in turn interacts with backend providers, such as a managed database service, a cloud API, or a Kubernetes operator.

In this model, there are three concepts to keep distinct:

- **Marketplace:** where service offerings and the plans that an organization/space is permitted to use are published and discovered.
- **Service broker:** the component that provides the catalog and executes lifecycle operations according to the OSB API.
- **Service instance:** a specific deployment of a service created under an offering and plan, such as a database for the orders application.

Understanding the exact roles of these three components helps you design a Cloud Foundry-compatible broker, control service access permissions, manage instances and bindings, and handle asynchronous operations.

## 1. Components in the Architecture

A typical Cloud Foundry deployment includes the following components:

| Component | Role |
|---|---|
| Developer or operator | Explores the marketplace, creates service instances, binds services to applications |
| Cloud Foundry CLI | Sends administrative and service-consumption commands to the Cloud Controller API |
| Marketplace UI | Displays offerings and plans that the user is permitted to access |
| Cloud Controller (CC) | Manages service broker registration, catalog, service access, service instances, and bindings; orchestrates OSB requests |
| Service broker | Implements the OSB API, authenticates requests from the platform, manages business logic, and calls providers |
| Provider | The system that actually creates or manages databases, caches, queues, buckets, or other resources |
| Application | Consumes connection details issued via a service binding |

Cloud Controller is the orchestration point between users and brokers. A broker does not replace Cloud Controller, nor does it need to know how to render the marketplace. The broker provides the catalog and fulfills the API contract; Cloud Controller manages the platform experience, access permissions, and service instance state visible to users.

~~~mermaid
flowchart LR
    DEV[Developer / Operator] --> CLI[Cloud Foundry CLI]
    DEV --> UI[Marketplace UI]
    CLI --> CC[Cloud Controller]
    UI --> CC
    CC -->|GET catalog| BROKER[Service Broker]
    CC -->|Provision / Update / Deprovision| BROKER
    CC -->|Bind / Unbind| BROKER
    BROKER --> APP[Broker application services]
    APP --> PROVIDER[Cloud provider / Kubernetes / Database]
    PROVIDER --> RESOURCE[Database, cache, queue, storage]
    CC -->|Binding credentials| APPENV[Application environment]
    APPENV --> APPCLIENT[Application]
~~~

The diagram illustrates the conceptual flow. Specific implementations may add gateways, queues, workers, secret managers, or dedicated service managers.

## 2. Marketplace, Service Offering, and Service Plan

The marketplace is the service directory that Cloud Foundry publishes to users. An entry in the marketplace typically corresponds to a service offering provided by a broker. An offering describes the type of service; a plan describes a specific configuration or service tier.

For example:

| Offering | Plan | Meaning |
|---|---|---|
| orders-db | small | Small-capacity database for development environments |
| orders-db | standard | Production database with standard resources |
| orders-db | high-availability | Database with redundancy and high fault tolerance |
| cache | shared | Shared cache with resource limits |
| cache | dedicated | Cache dedicated to a single instance |

Users typically inspect the marketplace using:

~~~bash
cf marketplace
cf marketplace -s orders-db
~~~

The first command lists the service offerings available to the current user. The second command shows the plans of the `orders-db` offering that the user is permitted to access.

### The Catalog Comes from the Broker

The broker provides its catalog through the OSB API endpoint:

~~~http
GET /v2/catalog HTTP/1.1
X-Broker-API-Version: 2.17
~~~

The catalog response contains the list of services and plans. Simplified example:

~~~json
{
  "services": [
    {
      "name": "orders-db",
      "id": "7a1c2d3e-4f50-4a60-8b70-123456789001",
      "description": "Managed PostgreSQL for application workloads",
      "bindable": true,
      "plans": [
        {
          "name": "small",
          "id": "8b2c3d4e-5f60-4a70-9c80-123456789002",
          "description": "Small PostgreSQL instance",
          "free": false
        },
        {
          "name": "standard",
          "id": "9c3d4e5f-6070-4a80-ad90-123456789003",
          "description": "Production PostgreSQL instance",
          "free": false
        }
      ]
    }
  ]
}
~~~

Service and plan IDs must remain stable across broker updates. Cloud Controller and already-created service instances reference these IDs; changing an ID can break the mapping between existing instances and the updated catalog. Names and descriptions can be refined, but IDs must be managed as contract identifiers.

Several important catalog attributes:

- **bindable:** whether the offering allows creating service bindings.
- **plans:** the configurations users can choose from.
- **plan_updateable:** whether the broker supports changing an instance's plan.
- **instances_retrievable** and **bindings_retrievable:** whether the broker supports fetching the corresponding state.
- **metadata:** additional display information if used by the platform and broker.

Do not declare a capability as true if the broker has not fully implemented the required endpoints and semantics.

## 3. Service Broker as an Adapter Between Cloud Foundry and the Provider

The service broker implements the OSB API contract so Cloud Controller can request:

| Operation | Typical OSB API Endpoint | Outcome |
|---|---|---|
| Read catalog | GET /v2/catalog | List of offerings and plans |
| Provision instance | PUT /v2/service_instances/{instance_id} | Create resources according to service/plan |
| Fetch instance (if supported) | GET /v2/service_instances/{instance_id} | Read instance state |
| Update instance | PATCH /v2/service_instances/{instance_id} | Change supported plan/parameters |
| Deprovision instance | DELETE /v2/service_instances/{instance_id} | Reclaim resources |
| Create binding | PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Issue connection details/access permissions |
| Delete binding | DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Revoke credentials or permissions |

Cloud Controller calls the broker over the network using the registered address and credentials. A broker should not depend on a specific UI or CLI; the same API can be used by the Cloud Foundry CLI, dashboards, and platform automation.

### A Broker Is Not a Provider

A single broker can manage multiple providers. For example, the `orders-db` offering might create databases on a cloud managed database service; the `cache` offering might create Redis on Kubernetes. The broker normalizes provider differences behind a consistent OSB contract.

In Spring Cloud, you can structure the layers as:

- OSB controller/handler receiving requests.
- Application service orchestrating provision, update, bind, and deprovision.
- Repository persisting service instances, bindings, and operations.
- Provider adapter calling cloud APIs or Kubernetes.
- Worker processing long-running operations.
- Secret manager storing credentials and returning secret references to the binding service.

Layering makes it possible to swap providers without changing how Cloud Controller uses the marketplace.

## 4. Registering a Broker with Cloud Foundry

An operator registers a service broker so Cloud Controller knows the endpoint and credentials to use when calling the API. With the Cloud Foundry CLI, the common command looks like:

~~~bash
cf create-service-broker orders-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.com
~~~

The broker name is an administrative name in Cloud Foundry. The username/password are the credentials Cloud Controller uses to authenticate with the broker; they are neither application user credentials nor provider credentials.

Once the broker is registered, the operator can control which offerings/plans are allowed in an organization:

~~~bash
cf enable-service-access orders-db --plan standard --org retail
~~~

The example above enables access to the `standard` plan of the `orders-db` offering for the `retail` org. Depending on the CLI and platform version, option syntax may differ; check the help output of the CLI you are using.

Users within the authorized scope can view the offering:

~~~bash
cf marketplace -s orders-db
~~~

### Updating the Broker and Catalog

When the broker's catalog changes, the operator updates the registered broker details:

~~~bash
cf update-service-broker orders-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.com
~~~

This command updates the broker registration and lets Cloud Controller refresh broker information according to the behavior of the Cloud Foundry distribution in use. After updating, the operator should verify the marketplace, plan access, and existing service instances.

Do not delete and re-register a broker merely to change a description or endpoint if the update command satisfies the need. Replacing the registration can disrupt catalog access and ongoing operations.

## 5. What Is a Service Instance?

A service instance is a specific instantiation of a service offering under a plan. For example, the `orders-db` offering has a `standard` plan; a user creates the `orders-production` instance for the orders application.

Command:

~~~bash
cf create-service orders-db standard orders-production
~~~

Cloud Controller records the request and calls the broker to provision the instance. The broker receives the `instance_id` used by the platform to identify the resource, along with the service ID, plan ID, parameters, and context. The broker creates the provider resource or starts an asynchronous operation.

A service instance may be used by one or multiple applications depending on binding policies and service design. An instance is not synonymous with a binding:

- An instance represents the provisioned service resource.
- A binding represents access rights or connection configuration granted to a consumer.
- One instance can have multiple bindings if the offering permits.

~~~mermaid
flowchart TD
    O[Service offering: orders-db] --> P1[Plan: small]
    O --> P2[Plan: standard]
    O --> P3[Plan: high-availability]
    P2 --> I[Service instance: orders-production]
    I --> B1[Binding: orders-api]
    I --> B2[Binding: reporting-worker]
    B1 --> C1[Credentials for orders-api]
    B2 --> C2[Credentials for reporting-worker]
~~~

### Managed Service Instance vs. User-Provided Service

Cloud Foundry distinguishes managed service instances handled by a broker from user-provided services where users declare connection details themselves.

| Type | How It Is Created | Calls OSB Broker to Provision? |
|---|---|---|
| Managed service instance | Select an offering and plan from the marketplace | Yes |
| User-provided service instance | User supplies URL/credentials or connection details | Does not provision through a service broker |

A user-provided service is typically created with a command such as `cf create-user-provided-service`. It allows applications to receive connection configuration via Cloud Foundry's binding mechanism, but it does not mean a broker created or manages the underlying resource.

When building a service broker, focus on the managed service lifecycle. Do not confuse a user-provided service with a service offering published by a broker.

## 6. Flow from Marketplace to Provision

A typical service instance creation flow:

1. The operator registers the broker with Cloud Controller.
2. Cloud Controller fetches the catalog from the broker's endpoint.
3. The operator enables offering/plan access for the appropriate org or scope.
4. The developer inspects the marketplace and chooses an offering and plan.
5. The developer runs `cf create-service`.
6. Cloud Controller verifies permissions and creates a service instance record in an in-progress state.
7. Cloud Controller sends a PUT provision request to the broker.
8. The broker authenticates the request, validates the plan/parameters/context, and persists state.
9. The broker calls the provider directly or enqueues an operation.
10. Cloud Controller receives a synchronous result or polls `last_operation` if the broker returns 202.
11. Upon completion, the service instance transitions to the ready state on the platform.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant CC as Cloud Controller
    participant B as Service Broker
    participant DB as Broker Database
    participant P as Provider

    D->>CC: cf create-service orders-db standard orders-production
    CC->>CC: Check service access and plan
    CC->>B: PUT /v2/service_instances/{instance_id}
    B->>DB: Save instance and operation state
    B->>P: Create database
    alt Synchronous completion
        P-->>B: Database ready
        B->>DB: Save provider resource ID
        B-->>CC: 201 Created
    else Asynchronous completion
        B-->>CC: 202 Accepted + operation
        loop Poll until terminal
            CC->>B: GET last_operation
            B->>DB: Read operation state
            B-->>CC: in progress / succeeded / failed
        end
        P-->>B: Database ready
        B->>DB: Mark operation succeeded
    end
    CC-->>D: Service instance status
~~~

If a request requires long-running processing, the broker must only return 202 after persistently saving the operation. Workers must be able to resume after a restart and ensure retries do not create duplicate databases.

## 7. Parameters and Context from Cloud Foundry

When creating an instance, a developer can pass parameters:

~~~bash
cf create-service orders-db standard orders-production -c '{"storage_gb":50,"backup":"daily"}'
~~~

Parameters describe instance configuration permitted by the offering/plan, such as storage size or backup policy. The broker must validate them against the plan's schema and policy; never blindly trust values sent by the caller.

Cloud Foundry may also send `context` per the OSB API, containing platform details and organization/space scope. With Cloud Foundry, context typically helps the broker understand which foundation, org, or space the instance is being created from.

Context is useful for:

- Partitioning resources by tenant.
- Attaching owner metadata to provider resources.
- Enforcing quotas or policies per organization.
- Auditing the origin of requests.
- Generating resource names that avoid collisions across tenants.

Context is not an authentication credential. The broker must authenticate Cloud Controller using broker credentials and only use context after validating structure, origin, and policy. Do not use a caller-supplied context field as the sole proof for granting access to a tenant.

## 8. Binding a Service Instance to an Application

Once the instance is ready, a developer can bind it to an application:

~~~bash
cf bind-service orders-api orders-production
~~~

Cloud Controller calls the broker's create binding endpoint. The broker typically creates or issues:

- A dedicated username/password or database role.
- A token or API key.
- Endpoint/hostname and port.
- Access permissions scoped to the application.
- A secret reference so the platform can deliver credentials to the application.

The OSB API binding response can include credentials and the information required to connect. Cloud Foundry uses bindings to deliver service data to applications, commonly via the `VCAP_SERVICES` environment variable.

Illustrative example:

~~~json
{
  "VCAP_SERVICES": {
    "orders-db": [
      {
        "name": "orders-production",
        "label": "orders-db",
        "plan": "standard",
        "credentials": {
          "hostname": "db.internal.example",
          "port": 5432,
          "database": "orders",
          "username": "orders_api",
          "password": "<injected-secret>"
        }
      }
    ]
  }
}
~~~

This is an illustrative structure. Real applications should read `VCAP_SERVICES` via an appropriate library/configuration rather than hardcoding variable names or assuming only a single service exists.

### Why Should Each Binding Have Its Own Identity?

If an instance has multiple consumer applications, the broker can issue a separate principal or token for each binding. When `orders-api` is unbound, the broker revokes only that binding's credentials without disrupting `reporting-worker`.

The broker should not return the same administrative database credentials to every application. Apply least privilege, persist binding records, and support revocation.

### When Credentials Change

After binding a service to a running application, Cloud Foundry must update the application process's environment so the application reads the new binding. In the standard workflow, a developer runs:

~~~bash
cf restage orders-api
~~~

Depending on the runtime and platform binding mechanism, a restage or restart may be needed for the process to pick up the new configuration. Do not assume a running process automatically sees all changes to `VCAP_SERVICES`.

## 9. Unbind and Deprovision

Unbinding revokes access permissions created for a binding:

~~~bash
cf unbind-service orders-api orders-production
~~~

Cloud Controller calls the broker's DELETE binding endpoint. The broker revokes the token, database role, secret, or resource mapping tied to the binding. Unbinding does not necessarily delete the service instance.

Deprovisioning deletes the service instance:

~~~bash
cf delete-service orders-production
~~~

Cloud Controller calls DELETE service instance. The broker reclaims provider resources owned by the instance, handles dependencies, and updates the final state.

Distinguishing the two operations:

| Operation | Impact | Remaining Resources |
|---|---|---|
| Unbind | Revokes access for one consumer | The service instance and other bindings remain intact |
| Deprovision | Deletes the service instance | Provider resources belonging to the instance are reclaimed per policy |

If the broker deletes the database when only one application unbinds, other applications using the instance can lose data. Conversely, if deprovision fails to reclaim provider resources, the broker leaves orphaned resources and continues incurring cost.

## 10. Updating a Service Instance

Some offerings allow changing the plan or parameters after provisioning. Cloud Foundry can send an update request to the broker when a developer runs:

~~~bash
cf update-service orders-production -p high-availability -c '{"backup":"hourly"}'
~~~

The broker must advertise update capability in the catalog, validate the target plan and parameters, verify whether the transition is valid, and handle migration. Not every plan can be switched bidirectionally; for instance, upgrading from `standard` to `high-availability` may be supported while downgrading back might be unsafe.

Checklist of aspects to verify:

- Does the new plan belong to the same service offering and allow updates?
- Which parameters can be modified after creation?
- Does the update cause data loss or change endpoints?
- Is a backup/snapshot required before applying the change?
- Does the provider support asynchronous updates?
- Does the broker need to serialize updates with binding/deprovision operations?
- If an update fails mid-way, does the broker roll back or perform forward-recovery?

For long-running updates, the broker returns 202 and Cloud Controller polls `last_operation`. The broker must persist the target plan/parameters, operation ID, and checkpoints so it can resume after a restart.

## 11. Service Access and Organization/Space Scope

The fact that an offering appears in the catalog does not mean every developer is allowed to use it. A Cloud Foundry operator can control service access by org and plan.

For example:

~~~bash
cf enable-service-access orders-db --plan standard --org retail
cf disable-service-access orders-db --plan standard --org retail
~~~

Service access controls who can create instances from an offering/plan. This is Cloud Foundry's authorization layer. The broker still needs to protect tenant data and provider resources on its own.

The broker should store the associations among:

- Platform/foundation identity.
- Organization ID.
- Space ID if present.
- Service instance ID.
- Service offering ID and plan ID.
- Provider resource ID.
- Binding IDs and issued principals/tokens.

When receiving an update/deprovision request, the broker must verify that the instance belongs to the right scope and prevent requests from one platform or tenant from affecting another tenant's resources. Do not rely solely on the developer-visible instance name; use the stable identifier provided in the OSB request along with the authenticated platform scope.

## 12. Asynchronous Processing in Cloud Foundry

Provision, update, or deprovision operations can take significant time. The broker can return 202 Accepted if the request supports asynchronous operations and the broker has durably persisted the work.

Flow:

1. Cloud Controller sends the request with `accepts_incomplete=true` when asynchronous operations are supported.
2. The broker validates the request and checks for conflicts.
3. The broker saves the operation along with the instance state in the database.
4. The broker returns 202 and an operation reference.
5. A worker calls the provider or polls the provider operation.
6. Cloud Controller calls `last_operation` to check progress.
7. The broker returns `in progress`, `succeeded`, or `failed` according to the persisted state.

The broker must not return 202 before the operation is committed. If a worker crashes or the broker restarts, the operation must be recoverable. If a provider request times out after possibly having created the resource, the broker must reconcile before calling create again.

### States Requiring Synchronization

Cloud Controller maintains service instance state on the platform side. The broker maintains business state and provider mappings on the broker side. Both sides must converge on a consistent result:

| Broker State | Meaning to Cloud Foundry |
|---|---|
| ACCEPTED / RUNNING | The instance is being created/updated/deleted |
| RETRY_WAIT / RECONCILING | Operation is still processing; the platform continues polling |
| SUCCEEDED | Operation reached the target state |
| FAILED | Broker confirmed the operation failed |

Do not mark `succeeded` merely because the provider accepted the request. Verify that the resource has reached the desired state.

## 13. Spring Cloud Open Service Broker Integration

Spring Cloud Open Service Broker provides abstractions for building an OSB API-compliant broker. An application can implement the service instance service and binding service, then wire them to dedicated application services.

One way to organize layers:

~~~text
cloudfoundry-broker/
  osb/
    CatalogService
    ServiceInstanceService
    ServiceInstanceBindingService
  application/
    ProvisioningService
    UpdatingService
    DeprovisioningService
    BindingService
  domain/
    ServiceInstance
    ServiceBinding
    ServiceOperation
  persistence/
    ServiceInstanceRepository
    BindingRepository
    OperationRepository
  provider/
    DatabaseProviderAdapter
    KubernetesProviderAdapter
~~~

Package/class names are suggested source organization, not mandatory framework names.

### Catalog Service

The catalog service publishes stable offerings and plans. Service definitions can be configured in code or built from a managed registry/configuration. Do not generate new IDs every time the application starts.

### Service Instance Service

Provision, update, and deprovision handlers translate framework request models into business commands. Application services validate plans, context, parameters, idempotency, and operation state.

### Binding Service

The binding service issues credentials or access rights per binding ID. Secrets should be generated securely, stored in a secret manager or encrypted store, and returned only to authorized consumers.

### Provider Adapter

The provider adapter hides differences among cloud APIs, database APIs, or Kubernetes. Do not let OSB controllers invoke provider SDKs directly; keeping them separate simplifies testing, retries, reconciliation, and swapping providers.

## 14. Security When Operating a Broker on Cloud Foundry

Cloud Foundry and the broker involve two security boundaries:

**Platform calling the broker**

- Use TLS for broker endpoints.
- Configure strong broker username/password and manage them via a secret store.
- Allow only Cloud Controller or authorized components to invoke OSB endpoints.
- Rotate broker credentials through a controlled process.
- Never log the `Authorization` header.

**Broker calling the provider**

- Use a service account or workload identity with least privilege.
- Do not use provider admin credentials for all bindings.
- Scope permissions by tenant/instance when the provider supports it.
- Tag resources with owner metadata for safe reconciliation and cleanup.
- Revoke credentials upon unbind or deprovision.

**Application receiving a binding**

- Supply only the credentials needed by the application.
- Separate credentials per binding whenever possible.
- Never log `VCAP_SERVICES` verbatim as it may contain passwords/tokens.
- Never commit binding credentials to source control.
- When rotating secrets, coordinate binding updates and application restage/restart according to platform capabilities.

## 15. Observability and Troubleshooting

When a developer does not see an offering in the marketplace, check in this order:

1. Has the broker been registered with Cloud Controller?
2. Is the catalog endpoint reachable and authenticating successfully?
3. Does the catalog contain valid service offerings and plans?
4. Has the operator enabled service access for the org/plan?
5. Was the catalog refreshed after the broker changed?
6. Is the user targeting the right org/space?

When `create-service` fails:

- Check the service instance status with `cf service orders-production`.
- Inspect Cloud Controller and broker logs around the request timestamp.
- Determine whether the provision request returned synchronously or 202.
- If 202, inspect the operation and provider state.
- Check the plan ID, parameters, context, and provider quotas/permissions.
- Verify whether the provider resource might have been created despite a broker timeout.

When `bind` fails:

- Check whether the offering is `bindable`.
- Check the binding ID and instance ID.
- Check whether the provider created the principal/token.
- Check the secret manager and write permissions for the binding record.
- Do not recreate credentials if a retry request references an existing binding.

Metrics to include:

- Catalog request success/error.
- Provision/update/deprovision duration.
- Binding/unbinding success/error.
- Async operation age and retry count.
- Provider latency, 429/5xx responses, and reconciliation backlog.
- Count of orphaned resources or unrevoked binding credentials.

## 16. End-to-End Lifecycle Example

Suppose the `retail` team needs a database for the `orders` application:

~~~bash
# Operator registers the broker and enables the plan
cf create-service-broker orders-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.com
cf enable-service-access orders-db --plan standard --org retail

# Developer explores and creates a service instance
cf marketplace -s orders-db
cf create-service orders-db standard orders-production -c '{"storage_gb":50}'

# Bind the instance to the application
cf bind-service orders-api orders-production
cf restage orders-api

# Inspect application configuration
cf env orders-api

# Revoke the binding when the application no longer uses it
cf unbind-service orders-api orders-production

# Delete the service instance when no consumers remain
cf delete-service orders-production
~~~

On the broker side, the corresponding steps are catalog, provision, create binding, delete binding, and deprovision. The provider adapter performs the actual resource operations; Cloud Controller manages state and usage permissions on the platform.

Do not run the delete commands in the example above in a production environment without confirming the exact service instance and data retention policies. This is an educational example illustrating the lifecycle.

## 17. Common Design Mistakes

### Treating the Marketplace as the Provider

The marketplace only displays services. The broker is what receives OSB commands and orchestrates the provider. Do not put database creation logic into the UI or CLI.

### Treating a Service Instance as an Application Binding

An instance is the service resource; a binding is a consumer's access grant. One instance can have many bindings, and each binding may need its own credentials.

### Changing Service/Plan IDs After Release

Cloud Controller and existing instances reference stable IDs. Arbitrarily changing IDs breaks mappings and causes issues during updates/deprovisioning.

### Overlooking Service Access

A catalog may be valid while users cannot see a plan because the operator has not enabled access for the org. Check service access before investigating the provider.

### Returning 202 Without Persisting the Operation

Cloud Controller may poll an operation that does not exist after a broker restart. Persist the operation before returning 202 and provide worker recovery.

### Deleting an Instance When Only One Application Unbinds

Unbind must revoke the binding's access. Deprovision is the lifecycle operation that reclaims the service instance.

### Issuing Shared Admin Credentials

A compromised credential in one application can impact the entire instance. Issue dedicated principals/tokens, restrict permissions, and support revocation.

## 18. Implementation Checklist

- [ ] Broker is registered with Cloud Controller using a TLS endpoint and dedicated credentials.
- [ ] Catalog returns service offerings and plans with stable IDs.
- [ ] Offering enables `bindable` only when the binding flow is implemented.
- [ ] Operator controls service access per org/plan.
- [ ] Service instances are stored with platform scope, instance ID, service ID, and plan ID.
- [ ] Parameters and Cloud Foundry context are validated.
- [ ] Provision/update/deprovision follow the OSB API.
- [ ] Operations are persisted before returning 202 and are recoverable after restart.
- [ ] Bindings have distinct identities and least-privilege credentials.
- [ ] Unbind only revokes the binding; deprovision reclaims the instance.
- [ ] Credentials are delivered to apps safely via the binding/`VCAP_SERVICES` mechanism.
- [ ] Applications are restaged/restarted when needed to pick up new binding environments.
- [ ] Retries and reconciliation do not create duplicate provider resources.
- [ ] Logs/metrics do not expose secrets.
- [ ] Catalog, service access, provision, bind, unbind, and deprovision are tested.

## Conclusion

In Cloud Foundry, the marketplace is where service offerings and plans are discovered; the service broker provides the catalog and implements the OSB API; a service instance is a concrete resource provisioned under a plan. Cloud Controller connects these three components, manages access control by org/space, stores instance state, and orchestrates bindings. The broker translates platform requests into provider operations, issues per-binding credentials, and reclaims resources along the proper lifecycle. By combining stable catalog IDs, explicit service access, durable operations, isolated bindings, and credential security, a Spring Cloud service broker integrates consistently with Cloud Foundry and operates reliably in multi-tenant environments.

## References

- [Cloud Foundry Documentation — Services](https://docs.cloudfoundry.org/devguide/services/)
- [Cloud Foundry CLI Reference — create-service-broker](https://cli.cloudfoundry.org/en-US/v8/create-service-broker.html)
- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
