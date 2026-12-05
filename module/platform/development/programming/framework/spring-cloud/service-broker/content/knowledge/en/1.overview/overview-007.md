# End-to-End Flow from Service Publication to Provisioning, Binding, and Deprovisioning

In the `SPRING_CLOUD_SERVICE_BROKER` module, we build a service broker conforming to the **Open Service Broker API (OSB API)** with Spring Cloud. The broker publishes a catalog of services and service plans so that a platform such as Cloud Foundry or an integration component on Kubernetes can automatically create, update, bind, and release resources for applications.

This flow turns a platform-level request—such as "provision a small-plan PostgreSQL database for the application"—into concrete infrastructure operations. The platform orchestrates the lifecycle and sends requests per the OSB API contract; the broker validates requests, manages state, calls the resource provider system, and returns results conforming to the contract. Spring Cloud Open Service Broker provides the HTTP integration layer and request/response models so developers can focus on provisioning business logic.

## 1. Components in the Flow

| Component | Responsibility |
|---|---|
| User or operations team | Selects a service and plan on the platform's marketplace or UI. |
| Platform | Registers the broker, reads the catalog, sends lifecycle requests, manages application attachment details, and polls asynchronous operations. |
| Service broker | Implements the OSB API, authenticates the platform, validates service/plan, manages state, and orchestrates the resource provider. |
| Resource provider (provisioner) | Creates, configures, updates, issues access details, and deletes actual resources such as databases, queues, or storage. |
| Consuming application | Receives connection details from the binding and uses the provisioned service. |
| Broker state database | Stores service instances, bindings, operations, external resource IDs, and data needed for retries or recovery. |

A **service** describes a type of service that the broker offers, such as PostgreSQL or Redis. A **plan** describes a configuration variant or service tier, such as `small`, `standard`, or `high-availability`. When the platform requests creating a service, the broker creates a **service instance**. When an application needs access to that instance, the platform requests creating a **binding**. An instance represents the shared resource; a binding represents a specific consumer's access grant.

## 2. Publishing Services: Registering the Broker and Reading the Catalog

The broker must be deployed at an address reachable by the platform. An administrator registers the broker URL along with authentication credentials on the platform. After registration, the platform calls the catalog endpoint to discover the services and plans being offered:

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

Example of part of a catalog response:

```json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "postgres-small",
          "name": "small",
          "description": "A database with basic resource limits",
          "free": false
        },
        {
          "id": "postgres-ha",
          "name": "high-availability",
          "description": "Database with high-availability configuration",
          "free": false
        }
      ]
    }
  ]
}
```

The service and plan `id` values are identifiers that the platform will send back in lifecycle requests. They must remain stable across broker deployments; changing display names generally has less impact than changing IDs. The `bindable` field indicates whether the service supports binding. `plan_updateable` indicates whether the service allows switching plans via an update operation. Depending on the OSB API version, the catalog can also describe tags, metadata, feature requirements, and parameter schemas.

The catalog only advertises **provisioning capabilities**; it does not create any resources yet. Nor does the broker push individual services into the marketplace UI on its own: the platform reads the catalog from the broker and decides how to present it to users. Therefore, the catalog must align with the provisioner's real capabilities. If the broker advertises a plan that the backend cannot create, provisioning requests will fail at a later step.

The OSB API uses the `/v2` path prefix and the `X-Broker-API-Version` header to negotiate the contract version. The broker must inspect the version sent by the platform and only advertise or process capabilities supported by that version. Requests to the broker must be protected with TLS and the authentication mechanism configured at registration.

## 3. Provisioning a Service Instance

When a user selects a service and plan, the platform generates an ID for the service instance and sends a provision request. For example:

```http
PUT /v2/service_instances/instance-abc?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Content-Type: application/json
Authorization: Basic <broker-credentials>

{
  "service_id": "postgres-service",
  "plan_id": "postgres-small",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "context": {
    "platform": "cloudfoundry"
  },
  "parameters": {
    "storage_gb": 20
  }
}
```

The broker processes the request through a controllable sequence of steps:

1. Authenticate the platform and check the OSB API version.
2. Look up the service and plan by ID; verify the plan is published and parameters are valid.
3. Check whether `instance-abc` has already been recorded to ensure retries do not create extra resources.
4. Record the request and initial state in the state store.
5. Call the provisioner to create the database or resource corresponding to the plan.
6. Persist the external resource ID, applied configuration, and processing outcome.
7. Return a synchronous result or indicate that the operation is in progress.

If the operation completes quickly, the broker returns a synchronous success response. If it must wait on infrastructure systems, the broker can return `202 Accepted` along with an `operation` identifier:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-001"
}
```

The platform uses the instance ID to poll status:

```http
GET /v2/service_instances/instance-abc/last_operation?service_id=postgres-service&plan_id=postgres-small&operation=provision-001 HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

The broker returns status per the contract, for example:

```json
{
  "state": "in progress",
  "description": "Creating database and configuring access permissions"
}
```

Upon completion, `state` transitions to `succeeded`; on failure, the broker returns `failed` with an appropriate description. The platform may honor a `Retry-After` header to adjust the polling interval. The `last_operation` endpoint must read the persisted state, never re-triggering resource creation work each time the platform polls.

The `accepts_incomplete=true` parameter indicates the platform accepts asynchronous processing. If an operation necessarily takes a long time yet the platform does not accept async, the broker must return an error per the contract rather than returning success before the resource is ready.

## 4. Binding: Granting Access to an Application

Once the service instance is ready, the application needs connection information. The platform sends a binding creation request with a dedicated binding ID:

```http
PUT /v2/service_instances/instance-abc/service_bindings/binding-789 HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Content-Type: application/json
Authorization: Basic <broker-credentials>

{
  "service_id": "postgres-service",
  "plan_id": "postgres-small",
  "app_guid": "app-456",
  "bind_resource": {
    "app_guid": "app-456"
  }
}
```

The broker checks that the instance exists and is in a state that allows binding, verifies the service has `bindable: true`, and then creates a dedicated access identity for the application. For PostgreSQL, the broker may create a database user, grant permissions solely on the required database, and generate a random password. For a message queue, the broker may create a user or credential with publish/consume permissions on a specific set of queues.

The binding response typically contains `credentials` for the platform to deliver to the application via the platform's configuration mechanism:

```json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/appdb",
    "username": "app_binding_789",
    "password": "<secret-value>",
    "database": "appdb"
  }
}
```

A service instance can have multiple bindings. For example, two applications can use the same database while each application receives a separate user. This approach allows the broker to revoke one application's access without deleting the entire service instance or disrupting other consumers.

Binding is a critical security boundary. Credentials should follow least-privilege scoping, be tied to the proper instance and consumer, be transmitted over TLS, never be written to logs, and be protected at rest. The broker needs a way to return consistent results when the platform resends the same binding ID, rather than creating multiple unintended users or credential sets.

## 5. Updating a Service Instance

During usage, users can change configuration or switch plans if the service supports it. The platform sends `PATCH /v2/service_instances/{instance_id}` with the service ID, new plan ID, previous values, and update parameters. The broker must verify `plan_updateable`, compatibility between the old and new plans, resource limits, and provider policies.

Some updates only change lightweight configuration and can complete synchronously. Updates such as increasing storage, changing topology, or migrating data can take time; when the platform sends `accepts_incomplete=true`, the broker can return `202 Accepted` and an operation identifier for the platform to track via the instance's `last_operation` endpoint.

The broker should record the currently active plan and configuration, the target configuration, and the update state. If the provisioner fails midway, the broker must determine what state the resource is in and whether the old configuration can be restored or the failure must be flagged for operations to handle. Never mark metadata as succeeded before the backend reaches the state the broker committed to.

## 6. Unbind and Deprovision: Revoking in the Proper Order

When an application no longer needs the service, the platform sends a binding deletion request. The broker revokes the credentials or permissions granted for that binding, then marks the binding as inactive:

```http
DELETE /v2/service_instances/instance-abc/service_bindings/binding-789?service_id=postgres-service&plan_id=postgres-small HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

Once consumers have unbound, the user or platform can delete the service instance via a deprovision request:

```http
DELETE /v2/service_instances/instance-abc?service_id=postgres-service&plan_id=postgres-small&accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

The broker confirms the matching instance and plan, checks any still-active bindings according to policy, and asks the provisioner to delete the resource. If deletion takes time, the broker returns `202 Accepted` and the platform polls `last_operation` until it receives `succeeded` or `failed`. Once the resource is deleted, the broker updates its state so retried deprovision calls do not cause errors or delete another resource by mistake.

The standard order is **unbind each consumer first, then deprovision the instance**. Unbinding only revokes one consumer's access; deprovisioning deletes the backing resource and affects all remaining consumers. The two operations must have separate controls to prevent an unbind request from accidentally deleting a database still used by another application.

## 7. End-to-End Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Platform as Platform
    participant Broker as Spring Cloud Service Broker
    participant State as State Store
    participant Provider as Resource Provider
    participant App as Application

    User->>Platform: Register broker and select service
    Platform->>Broker: GET /v2/catalog
    Broker-->>Platform: List of services and plans
    User->>Platform: Create service instance
    Platform->>Broker: PUT /v2/service_instances/{id}
    Broker->>State: Record operation and state
    Broker->>Provider: Create resource
    Broker-->>Platform: 202 Accepted + operation
    loop Until completed
        Platform->>Broker: GET .../last_operation
        Broker->>State: Read operation state
        State-->>Broker: in progress / succeeded / failed
        Broker-->>Platform: Current state
    end
    Platform->>Broker: PUT .../service_bindings/{binding_id}
    Broker->>Provider: Create scoped credentials
    Broker-->>Platform: 201 Created + credentials
    Platform-->>App: Deliver connection details
    App->>Provider: Use service
    User->>Platform: Detach application from service
    Platform->>Broker: DELETE .../service_bindings/{binding_id}
    Broker->>Provider: Revoke credentials
    Broker-->>Platform: 200 OK
    User->>Platform: Delete service instance
    Platform->>Broker: DELETE /v2/service_instances/{id}
    Broker->>Provider: Delete resource
    Broker-->>Platform: 200 OK or 202 Accepted
```

## 8. Synchronous vs. Asynchronous in the OSB API

Not every operation needs to be asynchronous. Catalog calls typically return quickly. Bindings typically need to return credentials immediately so the platform can pass them to the application. Provision, update, or deprovision may take longer because they must create servers, configure networking, initialize databases, run backups, or delete large datasets.

| Operation | Main Endpoint | Typical Result | When Async Is Needed |
|---|---|---|---|
| Read catalog | `GET /v2/catalog` | `200 OK` | No lifecycle polling needed. |
| Provision | `PUT /v2/service_instances/{id}` | `201 Created` or `202 Accepted` | Platform polls `last_operation`. |
| Update | `PATCH /v2/service_instances/{id}` | `200 OK` or `202 Accepted` | Platform polls `last_operation`. |
| Deprovision | `DELETE /v2/service_instances/{id}` | `200 OK` or `202 Accepted` | Platform polls `last_operation`. |
| Bind | `PUT /v2/service_instances/{id}/service_bindings/{binding_id}` | `201 Created` | Usually must return credentials in the response. |
| Unbind | `DELETE /v2/service_instances/{id}/service_bindings/{binding_id}` | `200 OK` | Revokes permissions and confirms completion. |

For asynchronous operations, the broker must persist the operation before returning `202`, return a stable operation identifier, and provide readable status. Background workers execute tasks with timeouts, bounded retries, and recovery capability after the broker process restarts. Do not hold an HTTP connection open for minutes waiting for infrastructure to finish.

Internal states can be more granular than OSB API states. For example:

```text
PROVISIONING -> AVAILABLE
             -> PROVISION_FAILED

AVAILABLE -> UPDATING -> AVAILABLE
                      -> UPDATE_FAILED

AVAILABLE -> DEPROVISIONING -> DEPROVISIONED
                            -> DEPROVISION_FAILED
```

The `last_operation` endpoint maps internal states to the contract values `in progress`, `succeeded`, or `failed`. Each operation should record operation type, instance ID, operation identifier, start/end timestamps, attempt count, and an error description stripped of sensitive data.

## 9. Idempotency and State Management

Platforms may resend requests on timeouts or dropped connections, even when the broker has already completed the operation but the response never arrived. If the broker created a new resource on every incoming request, one service instance could accidentally create multiple databases or multiple credential sets. Therefore, the broker must design operations to be **idempotent**.

- Use the platform-supplied `service_instance_id` as the stable key for the instance lifecycle; use `binding_id` as the stable key for bindings.
- Place unique constraints in the state store so two concurrent requests cannot create two records or two resources for the same ID.
- For repeated requests with the same intent, return the result or status of the recorded operation. If the same ID is sent with conflicting service, plan, or parameters, treat it as a conflict rather than silently mutating the resource.
- Persist the operation and work item durably before acknowledging receipt of the operation. A transactional outbox can ensure state persistence and worker job dispatch stay in sync.
- When calling the provisioner, pass an idempotency key or external resource ID if that system supports it. Persist the external resource ID to retry, reconcile, and deprovision the right object.
- For deprovision and unbind, handle cases where the resource or binding was already revoked according to OSB API semantics; do not treat a valid retry as a command to delete a different resource.

An instance record typically needs instance ID, service ID, plan ID, tenant context, state, external resource ID, applied configuration, and update timestamp. A binding record needs binding ID, instance ID, consumer ID, state, and a reference to credentials. Credentials should be encrypted at rest or regenerated securely; never store plaintext passwords in logs or operational records.

The broker also needs to handle inconsistencies between internal state and infrastructure. For example, the provisioner succeeds in creating a database, but the broker process stops before saving the result. A reconciliation job can match external resource IDs or management tags to detect the already-existing resource and update state instead of creating another database. If the outcome cannot be determined safely, the broker keeps a state requiring attention and raises an alert for operations.

## 10. Security Across the Entire Lifecycle

The broker is a control gateway capable of creating and deleting resources as well as issuing credentials. Security must be enforced at every endpoint and every processing step:

1. **Platform authentication:** accept requests only from authorized platforms or clients. Protect broker credentials, restrict network access, and use TLS.
2. **Tenant and context validation:** validate `organization_guid`, `space_guid`, `context`, or consumer details against the authenticated platform identity. Do not treat fields in JSON as standalone proof of authentication.
3. **Parameter validation:** accept only parameters supported by the service/plan; validate data types, capacity limits, resource names, and values that could cause injection.
4. **Least privilege:** binding credentials should have only the permissions needed by the corresponding application and resource. Do not share a single administrative account across all applications.
5. **Secret protection:** return credentials to the platform only over secure connections; encrypt at rest, restrict read access, and strip secrets from logs, traces, exceptions, and error messages.
6. **Revocation and auditing:** unbind must revoke granted permissions; deprovision must delete or disable resources per policy. Record audit events for significant changes without logging secret values.

Catalog-reading endpoints also require access control according to broker configuration. The `last_operation` endpoint must not leak infrastructure details or errors containing credentials. When returning errors, provide codes and descriptions sufficient for the platform to handle, while keeping internal details in controlled observability systems.

## 11. Integration with Cloud Foundry and Kubernetes

**Cloud Foundry** has a built-in service broker and marketplace model integrated with the OSB API. An administrator registers the broker, the platform reads the catalog, users create service instances in an organization/space, and request binding instances to applications. The platform passes organization and space context in requests; after binding succeeds, connection details are supplied to the application via Cloud Foundry's mechanism. The broker remains responsible for creating actual resources and managing credentials.

**Kubernetes** does not automatically provide a default OSB broker client in every cluster. To use an OSB API broker, the cluster needs a compatible integration component, such as a service catalog/controller or an organization-built controller. That component reads the catalog, forwards instance and binding creation/deletion requests to the broker, and places connection details into a Kubernetes Secret or appropriate service binding mechanism. Always verify which OSB API version and operations the chosen integration component supports; do not assume every platform feature matches Cloud Foundry.

On both platforms, the broker should rely on the OSB API contract and verified context data while keeping infrastructure implementation in dedicated provisioners. This layering lets the same provisioning logic serve multiple platforms without coupling all business logic to one specific platform.

## 12. End-to-End Example: Provisioning PostgreSQL for an Application

Suppose the broker publishes a `managed-postgresql` service with two plans, `small` and `high-availability`:

1. The platform reads the catalog and displays the two plans to users.
2. A user selects `small`; the platform sends a provision request with instance ID `instance-abc`.
3. The broker persists the request, calls the provider to create the database, and returns `202` if waiting is required. The platform polls until the instance is ready.
4. The platform sends a bind request with binding ID `binding-789` and app ID `app-456`.
5. The broker creates a dedicated PostgreSQL user for the application, restricts permissions to the database, and returns the URI, username, and password.
6. The platform supplies the credentials to the application. The application connects to the database using the binding details.
7. When the application no longer uses the service, the platform requests an unbind. The broker revokes the user or permissions of `binding-789`.
8. When no consumers need the instance anymore, the platform requests deprovisioning. The broker deletes the database and marks the instance as deprovisioned.

If the platform resends the provision step due to a timeout, the broker recognizes `instance-abc` and resumes or returns the status of the existing operation. If two applications bind to the same instance, each binding gets its own credentials. If unbinding one application fails, the broker retains the error state for retry or reconciliation; it does not delete the database serving the remaining application.

## 13. Controls to Verify During Implementation

- The catalog advertises only services and plans that the provisioner genuinely supports; IDs must be stable.
- Every instance and binding has an identifier, durably persisted state, and clear retry rules.
- Provision, update, and deprovision support async when processing time exceeds reasonable request timeouts; `last_operation` accurately reflects real state.
- Bindings return least-privilege credentials; unbind revokes those exact credentials or permissions.
- Retries with the same ID do not create extra resources; requests with the same ID but differing payloads are handled as conflicts.
- Provisioner failures, timeouts, mid-flight process crashes, and orphaned resources all have recovery or reconciliation paths.
- Tenant info, parameters, credentials, and management endpoints are protected end-to-end; logs contain no secrets.
- Cloud Foundry or Kubernetes integration explicitly confirms the OSB API version and capabilities of the platform client component.

When these steps are implemented consistently, the service broker becomes a predictable orchestration layer: the platform only needs to know the catalog and OSB API contract, while the broker takes responsibility for turning provisioning requests into real resources, tracking state, and revoking both permissions and resources according to the lifecycle.
