# service_id, plan_id, instance_id, and binding_id Across Request Types

## Why Distinguish the Four Identifiers?

The Open Service Broker API (OSB API) uses identifiers to link the catalog advertised by the broker with concrete resources requested and managed by the platform. Four values frequently appear in requests: `service_id`, `plan_id`, `instance_id`, and `binding_id`. They are related, yet represent different entities.

In the `SPRING_CLOUD_SERVICE_BROKER` module, these identifiers form the foundation for implementing the catalog, provisioning, updating, deprovisioning, and binding using Spring Cloud Open Service Broker. The broker must understand which identifiers come from its catalog, which are supplied by the platform, and where each identifier appears—path, query, or request body—for every endpoint.

| Identifier | Represents | Where Defined | Role in the Lifecycle |
|---|---|---|---|
| `service_id` | A type of service offered by the broker. | Published by the broker in `services[].id` of the catalog. | Indicates which service the request targets, such as PostgreSQL or Redis. |
| `plan_id` | A tier/configuration belonging to a service. | Published by the broker in `services[].plans[].id`. | Specifies the selected configuration for the service instance. |
| `instance_id` | A specific service instance requested for management by the platform. | Issued by the platform and passed in the path. | Identifies the resource across provision, retrieve, update, deprovision, and operation tracking. |
| `binding_id` | A specific binding attached to a service instance. | Issued by the platform and passed in the path. | Identifies a single grant of permissions/connection details to a consumer. |

Their relationship can be pictured like this: the broker publishes a `service_id`, the service has `plan_id` values, the platform chooses a service/plan pair to create an `instance_id`, and can then create one or more `binding_id` entries beneath that instance.

```mermaid
flowchart TD
    C["Broker catalog"] --> S["service_id: postgresql"]
    S --> P1["plan_id: small"]
    S --> P2["plan_id: standard"]
    P2 --> I["instance_id: inst-7f21"]
    I --> B1["binding_id: bind-app-a"]
    I --> B2["binding_id: bind-worker-b"]
```

The strings in the diagram are examples only. In real deployments, IDs may be UUIDs or other identifier strings per broker/platform convention. Treat them as opaque values: use the exact received value, do not infer meaning from string structure, do not substitute display names, and never regenerate IDs belonging to the other party.

## `service_id` and `plan_id` Originate from the Catalog

The broker advertises its catalog via `GET /v2/catalog`. Each element in the `services` array has an `id`; each service contains a `plans` array, where each plan also has an `id`.

Minimal catalog example:

```json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Standard plan"
        },
        {
          "id": "plan-ha",
          "name": "high-availability",
          "description": "High-availability plan"
        }
      ]
    }
  ]
}
```

In this example, `svc-postgresql` is the `service_id`; `plan-standard` and `plan-ha` are the `plan_id` values belonging to that service. `name` is the human-readable name, whereas `id` is the protocol key used by the platform in subsequent requests. Never use `name` in place of `id`.

The broker must keep catalog IDs stable across restarts and deployments. If a new release changes a service or plan ID while old instances still exist, retrieve, update, or deprovision requests may fail to map to the right resources. When retiring a plan, establish a compatibility strategy for instances already created under that plan.

`plan_id` must always be validated within the context of its corresponding service. A request can contain two IDs that both exist independently yet form an invalid combination, such as a Redis plan paired with a PostgreSQL service. The broker must verify the service-plan relationship before making infrastructure changes.

## `instance_id` and `binding_id` Are Passed In by the Platform

When the platform requests creation of a service instance, it picks a `service_id` and `plan_id` from the catalog and generates an `instance_id` for the resource to create. This ID appears in the endpoint path. The broker stores that ID as the lookup key linking its internal record to the actual resource in the backing system.

A service instance can have multiple bindings. Each bind request carries its own `binding_id`, also located in the path and issued by the platform. Accordingly, the broker should identify a binding by the `(instance_id, binding_id)` pair. Do not use `binding_id` alone as the key if the storage design does not guarantee global uniqueness.

Example:

```text
Service instance:
  instance_id = inst-7f21
  service_id  = svc-postgresql
  plan_id     = plan-standard

Bindings:
  (inst-7f21, bind-app-a)     -> web application
  (inst-7f21, bind-worker-b)  -> background worker
```

Two bindings can produce separate credentials or access permissions even though both point to the same service instance. When unbinding one binding, the broker revokes only the permissions tied to that binding; it must never accidentally delete the service instance or disrupt remaining bindings.

## Location of IDs in Each Request Type

The OSB API places IDs in the path, query string, or request body depending on the endpoint. The table below summarizes common locations across the service instance and binding lifecycle.

| Request Type | Endpoint | Identifier Locations |
|---|---|---|
| Read catalog | `GET /v2/catalog` | Response contains `service_id` under `services[].id` and `plan_id` under `services[].plans[].id`; no `instance_id` or `binding_id` needed. |
| Provision | `PUT /v2/service_instances/{instance_id}` | `instance_id` in path; `service_id` and `plan_id` in body. |
| Retrieve service instance | `GET /v2/service_instances/{instance_id}` | `instance_id` in path; `service_id` and `plan_id` in query. Used when the broker supports instance retrieval. |
| Update | `PATCH /v2/service_instances/{instance_id}` | `instance_id` in path; `service_id` and `plan_id` in body alongside update parameters. |
| Deprovision | `DELETE /v2/service_instances/{instance_id}` | `instance_id` in path; `service_id` and `plan_id` in query. |
| Poll operation | `GET /v2/service_instances/{instance_id}/last_operation` | `instance_id` in path; `service_id`, `plan_id`, and `operation` in query when an async operation exists. |
| Bind | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `instance_id` and `binding_id` in path; `service_id` and `plan_id` in body. |
| Retrieve binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `instance_id` and `binding_id` in path; `service_id` and `plan_id` in query. This is an optional broker capability. |
| Unbind | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `instance_id` and `binding_id` in path; `service_id` and `plan_id` in query. |

Endpoint examples use the `/v2` prefix per the OSB API structure. Instance retrieval or binding retrieval capabilities are only invoked when the broker advertises support for the corresponding feature. Detailed payloads may also include `context`, `parameters`, `previous_values`, `app_guid`, `bind_resource`, or other fields depending on the request type; they do not replace the four IDs explained here.

### Provision: Selecting Service and Plan to Create an Instance

The platform sends `PUT` to the service instance endpoint. `instance_id` is in the URL; `service_id` and `plan_id` are in the body:

```http
PUT /v2/service_instances/inst-7f21?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "database_name": "orders"
  }
}
```

The broker uses `service_id` to look up the service in the catalog, verifies `plan_id` belongs to that service, and uses `instance_id` to look up or create the lifecycle record. `organization_guid`, `space_guid`, and `parameters` provide additional context or configuration; they are not replacement IDs for the service instance.

If the platform resends the same request due to a timeout, the broker must recognize that `instance_id` has already been processed. If the same ID is sent with an incompatible service, plan, or parameters compared to the stored record, the broker must respond according to the protocol's conflict rules rather than creating a second resource.

### Retrieve and Update: Continuing Operations on the Same Instance

During retrieve, `instance_id` remains in the path. `service_id` and `plan_id` are passed in the query string so the broker can identify the service context:

```http
GET /v2/service_instances/inst-7f21?service_id=svc-postgresql&plan_id=plan-standard HTTP/1.1
```

During update, the platform uses `PATCH` on the same `instance_id`; the body contains `service_id`, the target plan, and update parameters per the contract:

```http
PATCH /v2/service_instances/inst-7f21?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-ha",
  "parameters": {
    "backup_enabled": true
  },
  "previous_values": {
    "plan_id": "plan-standard"
  }
}
```

In this example, `instance_id` does not change because it is still the same service instance. `plan_id` represents the target plan of the update request; `previous_values` helps the broker understand the state prior to updating. The broker must verify whether the service supports the plan transition and configuration combination before executing.

### Deprovision: Identifying the Exact Instance to Reclaim

Deprovision requests use `DELETE`, with `instance_id` in the path and `service_id`, `plan_id` in the query string:

```http
DELETE /v2/service_instances/inst-7f21?service_id=svc-postgresql&plan_id=plan-ha&accepts_incomplete=true HTTP/1.1
```

The broker looks up the record by `instance_id`, then cross-checks service and plan against the persisted state along with the request. This verification prevents reclaiming the wrong resource if the platform sends an incorrect ID or replays a stale request. Under the normal lifecycle, associated bindings must be removed before the service instance is deprovisioned.

### Bind: Creating a Binding Under an Instance

Bind uses both `instance_id` and `binding_id` in the path. The body carries `service_id` and `plan_id`, along with consumer details or binding parameters if needed:

```http
PUT /v2/service_instances/inst-7f21/service_bindings/bind-app-a HTTP/1.1
Content-Type: application/json
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-ha",
  "app_guid": "app-789",
  "bind_resource": {
    "app": "app-789"
  },
  "parameters": {
    "role": "orders_reader"
  }
}
```

The broker verifies that the instance exists, the service/plan match, and the service allows binding. Then the broker creates access permissions or credentials for the binding identified by `(inst-7f21, bind-app-a)`. `app_guid` describes the consuming application if present; it is not `binding_id` and must not be used in place of the path ID.

One instance can have bindings for multiple applications or components. The broker must store each binding separately so it can return the exact details upon retrieval (if supported) and revoke the exact permissions upon unbind.

### Retrieve Binding and Unbind

If the broker supports binding retrieval, the platform can call:

```http
GET /v2/service_instances/inst-7f21/service_bindings/bind-app-a?service_id=svc-postgresql&plan_id=plan-ha HTTP/1.1
```

When unbinding, both instance and binding IDs remain in the path; service and plan are in the query string:

```http
DELETE /v2/service_instances/inst-7f21/service_bindings/bind-app-a?service_id=svc-postgresql&plan_id=plan-ha HTTP/1.1
```

The broker looks up the exact binding record by the ID pair, verifies it belongs to the specified service instance, and revokes the corresponding credentials or access permissions. If the unbind request is resent, the broker must handle retries safely so an already-revoked binding is not recreated or other bindings affected.

## `operation` Is Not One of the Four IDs

When provision, update, or deprovision is processed asynchronously, the broker may return an `operation` value identifying the running execution. The platform uses that value when polling `last_operation`:

```http
GET /v2/service_instances/inst-7f21/last_operation?service_id=svc-postgresql&plan_id=plan-ha&operation=op-2025-04 HTTP/1.1
```

Here:

- `instance_id` identifies the service instance being tracked.
- `service_id` and `plan_id` identify the service/plan associated with the operation.
- `operation` identifies the specific asynchronous execution.

`operation` does not replace `instance_id` and is not `binding_id`. The broker must persist the relationship between operation, instance, and operation status so it can return consistent results across application restarts or repeated platform polls.

## How to Organize Lookups and Storage in the Broker

A manageable way to organize data is separating catalog definitions from lifecycle data:

| Record | Suggested Lookup Key | Data to Associate |
|---|---|---|
| Service definition | `service_id` | Name, description, provisioning status, and plan list. |
| Plan definition | `plan_id` scoped to its service | Configuration, limits, update/bind capabilities. |
| Service instance | `instance_id` | `service_id`, current `plan_id`, backing resource ID, status, and necessary parameters. |
| Binding | `(instance_id, binding_id)` | Parent service instance, consumer, access info, and binding status. |
| Operation | `operation` scoped to `instance_id` | Operation type, status, update timestamp, and safe error outcome. |

The keys above are data modeling suggestions; exact table or document schemas depend on your storage engine. What matters is being able to trace from the IDs in a request to the exact record and backing resource, even when the broker runs multiple replicas.

Request processing should follow this order:

1. Read IDs from the proper endpoint locations: path, query, or body.
2. Verify required IDs are present and validly formatted per application constraints.
3. Look up service/plan in the catalog or persisted instance state.
4. Verify relationships among service, plan, instance, and binding before calling infrastructure.
5. Execute the operation with idempotency control, then persist state durably.
6. Return responses per the OSB API contract, preserving IDs so the platform can continue the lifecycle.

Conceptual validation logic example:

```java
// Pseudocode: illustrates validation order, not a specific framework API.
ServiceDefinition service = catalog.findService(request.serviceId());
PlanDefinition plan = service.findPlan(request.planId());

ServiceInstance instance = instances.findById(path.instanceId());
if (instance != null) {
    verifySameServiceAndCompatiblePlan(instance, service, plan);
    return continueIdempotently(instance, request);
}

return createAndPersistInstance(path.instanceId(), service, plan, request);
```

In a Spring Cloud Open Service Broker application, request handling is mapped to the framework's corresponding services/handlers. You can separate `CatalogService`, `ServiceInstanceService`, `ServiceBindingService`, and repositories so each part owns the right entity types. Exact class names and method signatures depend on the library version used by the project.

## Common Mistakes When Handling IDs

- **Using name instead of ID:** `postgresql` is a display name; the broker must process the `service_id` published in the catalog.
- **Regenerating catalog IDs on every startup:** platforms may send legacy IDs for existing instances. Service and plan IDs must remain stable.
- **Confusing `instance_id` with internal database IDs:** store a mapping between the two values; never assume they are identical.
- **Looking up only by `binding_id`:** include `instance_id` to verify which instance the binding belongs to.
- **Not cross-checking service and plan:** two individually valid IDs can still form an invalid pair.
- **Confusing `app_guid` with `binding_id`:** one ID describes the consuming application, while the other identifies the binding in the OSB API.
- **Confusing `operation` with `instance_id`:** operation identifies only an asynchronous execution, not the resource itself.
- **Not persisting state across retries:** repeated requests can create duplicate resources or credentials.
- **Logging IDs alongside secrets:** IDs are often needed for tracing, but credentials and sensitive binding data must be masked or excluded from logs.

## Combined Flow

The sequence below shows how the four IDs appear throughout a typical lifecycle:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant H as Backing System
    P->>B: GET /v2/catalog
    B-->>P: service_id and plan_id values
    P->>B: PUT service_instances/{instance_id}\nbody: service_id, plan_id
    B->>H: Create resource per service/plan
    H-->>B: Backing resource ID
    B-->>P: Provision completed or operation
    P->>B: PUT .../{instance_id}/service_bindings/{binding_id}\nbody: service_id, plan_id
    B->>H: Create access permissions for binding
    H-->>B: Connection info
    B-->>P: Binding credentials
    P->>B: DELETE .../{instance_id}/service_bindings/{binding_id}
    B->>H: Revoke binding permissions
    P->>B: DELETE service_instances/{instance_id}
    B->>H: Reclaim resource
```

When reading or implementing an OSB API endpoint, first identify which entity the endpoint acts on, then check which IDs belong in the path, query, and body. Preserving the exact origin and relationships of each ID ensures the broker handles the right resources, supports safe retries, and maintains a consistent lifecycle across the platform, Spring application, and backing infrastructure.
