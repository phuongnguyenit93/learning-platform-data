# Catalog Sync Flow and Lifecycle Management via an OSB Controller

Kubernetes manages workloads through API resources and controllers that continuously reconcile desired state with actual state. When integrating the Open Service Broker API (OSB API), a platform-side controller can use the same model to synchronize a service broker's catalog and manage the lifecycle of service instances and bindings. The controller reads broker configuration, calls OSB endpoints, saves results into Kubernetes resources, and continues reconciling when changes or errors occur.

In this architecture, Spring Cloud Service Broker serves the OSB API. The Kubernetes-side controller is the broker's client: it registers or configures the broker, reads the catalog, turns services/plans into selectable Kubernetes objects, and invokes provision, update, bind, unbind, and deprovision according to the resource lifecycle. The two components have distinct responsibilities: the broker manages business logic and backing resources; the controller manages Kubernetes desired state and synchronizes it with the broker.

## 1. Overall Architecture

A typical integration flow includes these components:

- **Kubernetes API server:** stores custom resources, status, and metadata.
- **OSB controller:** watches resources, syncs the catalog, and calls the broker.
- **ServiceBroker configuration resource:** describes the broker's URL, authentication credentials, and API version.
- **Catalog resources:** represent service offerings and plans published by the broker.
- **ServiceInstance resource:** describes a service instance that a user wants to create or update.
- **ServiceBinding resource:** describes a binding between a service instance and an application or consumer.
- **Spring Cloud Service Broker:** exposes OSB endpoints and orchestrates providers.
- **Provider:** a database, message broker, cloud service, or Kubernetes resource managed by the broker.

```mermaid
flowchart TD
    U[Kubernetes user / GitOps] -->|apply custom resource| API[Kubernetes API server]
    API -->|watch events| C[OSB Controller]
    C -->|GET /v2/catalog| B[Spring Cloud Service Broker]
    B -->|catalog| C
    C -->|publish service and plan resources| API
    C -->|PUT /v2/service_instances| B
    C -->|PATCH /v2/service_instances| B
    C -->|PUT /service_bindings| B
    C -->|DELETE instance or binding| B
    B --> P[Provider API / Kubernetes resources]
    P --> B
    C -->|status, conditions, Secret refs| API
```

Kubernetes does not include an OSB controller out of the box in all distributions. This model requires a separately installed extension, operator, or controller. Some earlier Service Catalog implementations used resources such as `ServiceBroker`, `ServiceClass`, `ServicePlan`, `ServiceInstance`, and `ServiceBinding`; those are extension/CRD APIs of the implementation, not core Kubernetes resources. Newer operators may use different CRD names and schemas.

## 2. Distinguishing Catalog, Service Instance, and Binding

The OSB catalog describes the services a broker can offer. Service instances and bindings are specific resources created based on that catalog.

| Object | Data source | Purpose |
|---|---|---|
| Service catalog | Broker `GET /v2/catalog` | Lists service offerings and plans |
| Service class | Created by controller from a catalog service | Represents a selectable service type |
| Service plan | Created by controller from a catalog plan | Represents a configuration/limit tier of the service |
| Service instance | Custom resource created by user | Requests a specific service resource |
| Service binding | Custom resource created by user | Requests connecting a consumer to an instance |
| Kubernetes Secret | Created by controller after binding | Stores credentials/connection details for workloads to use |

Do not confuse an OSB service definition with a Kubernetes `Service`. A Kubernetes Service is a networking object for accessing Pods; an OSB service is a type of service a broker can provision, such as PostgreSQL or Redis. An OSB service instance may be backed by an external database, an in-cluster workload, or a managed cloud service.

## 3. Configuring a Broker in Kubernetes

The controller needs to know the broker address, OSB API version, and credentials for calling the broker. This can be represented with a configuration CRD:

```yaml
apiVersion: broker.example.io/v1alpha1
kind: ServiceBroker
metadata:
  name: platform-services
spec:
  url: https://broker.example.com
  authInfo:
    basic:
      secretRef:
        name: platform-services-auth
        namespace: broker-system
  apiVersion: "2.17"
  catalogRefreshInterval: 10m
```

This is an illustrative schema, not a standard Kubernetes or OSB CRD. Field names and scope depend on the controller implementation. The referenced Secret can contain a Basic Authentication username/password; do not put passwords directly in specs, annotations, or Git manifests.

The controller must:

1. Validate the URL and TLS configuration.
2. Read the Secret via the Kubernetes API using a least-privilege service account.
3. Authenticate the broker connection and call the catalog endpoint.
4. Record status conditions such as `Ready`, `CatalogSynced`, or `AuthenticationFailed`.
5. Never log Authorization headers or secrets.
6. Watch for changes to the URL, Secret reference, and API version to re-sync when configuration changes.

When the broker resides outside the cluster, the URL must point to an HTTPS endpoint with a valid certificate. Do not disable certificate verification to bypass CA or hostname errors. If using a private CA, configure a trust bundle for the controller.

## 4. Syncing the Catalog from an OSB Broker

### 4.1. Calling the catalog endpoint

Once the broker configuration is valid, the controller calls:

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.com
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
```

The broker returns the catalog JSON. An illustrative partial response:

```json
{
  "services": [
    {
      "id": "postgresql-service-v1",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plan_updateable": true,
      "bindings_retrievable": true,
      "plans": [
        {
          "id": "postgresql-standard-v1",
          "name": "standard",
          "description": "Standard PostgreSQL plan"
        }
      ]
    }
  ]
}
```

The `service.id` and `plan.id` fields are stable identifiers that the controller must retain when constructing OSB requests. Service/plan names are for display and should not be used in place of IDs during the request lifecycle. The controller also needs to inspect capabilities such as `bindable`, `plan_updateable`, and `bindings_retrievable` to determine which operations are allowed.

### 4.2. Converting the catalog into Kubernetes resources

The controller can create one service class resource per service definition and one service plan resource per plan. Fields to retain include:

- Broker reference and broker identity.
- Service ID, name, and description.
- Binding capability and update/retrieve capabilities.
- Plan ID, name, and description.
- Metadata needed for users to select a plan.
- Sync timestamp and catalog generation/hash.

Example service class resource:

```yaml
apiVersion: catalog.example.io/v1alpha1
kind: ServiceClass
metadata:
  name: postgresql-service-v1
spec:
  brokerRef: platform-services
  serviceID: postgresql-service-v1
  serviceName: postgresql
  bindable: true
  planUpdateable: true
  plans:
    - planID: postgresql-standard-v1
      name: standard
```

This schema merely illustrates representation. A controller may model ServiceClass and ServicePlan as two separate CRDs, or store them in an internal cache. Users should only reference classes/plans verified by the controller as belonging to the corresponding broker.

### 4.3. Periodic sync and catalog changes

The catalog can change when the broker adds plans, updates descriptions, or retires a service. The controller must support:

- Initial sync when the broker is registered.
- Refresh on a configurable schedule.
- Refresh when URL, credentials, or API version change.
- Retries when the broker is temporarily unreachable.
- Recording the timestamp of the last successful sync.
- Detecting new, modified, and removed services/plans in the catalog.

Do not immediately delete a service class or plan just because it disappears from a newer catalog refresh. Existing service instances may still need the old plan ID for update, retrieve, or deprovision operations. Mark the class/plan as unavailable or deprecated for new requests while retaining metadata needed for existing instance lifecycles.

The controller must never arbitrarily alter a service ID or plan ID when a display name changes. If the broker changes an ID, that usually represents a new identifier; handle migration or retirement by policy rather than treating two IDs as the same plan.

### 4.4. Catalog refresh failures

If the broker is temporarily unavailable, the controller should keep the last successfully synced catalog snapshot and record `CatalogSynced=False` along with the failure timestamp. Do not wipe out the old catalog because of a single GET timeout. However, a stale snapshot does not guarantee the broker still supports new provisioning; the controller can block new provisions based on a freshness policy while preserving metadata to manage existing instances.

## 5. Representing a Service Instance with a Custom Resource

Users create a custom resource describing the desired service instance:

```yaml
apiVersion: services.example.io/v1alpha1
kind: ServiceInstance
metadata:
  name: orders-db
  namespace: production
spec:
  brokerRef: platform-services
  serviceClassRef: postgresql-service-v1
  planRef: postgresql-standard-v1
  parameters:
    storage_gb: 100
    backup_retention_days: 14
```

The controller reads the spec and calls OSB provision. It can derive a stable OSB service instance ID from the Kubernetes object UID or store the assigned ID in a managed status/annotation. Do not use the resource name alone as a global ID, because two namespaces can share the same name.

An illustrative status:

```yaml
status:
  observedGeneration: 1
  phase: Provisioning
  serviceInstanceID: 7f8b...stable-id
  operationID: provision-2026-000891
  conditions:
    - type: Ready
      status: "False"
      reason: OperationInProgress
      message: Provider is provisioning the service.
```

`status` is data written by the controller, not where users declare desired state. `observedGeneration` indicates which spec generation the controller has processed. Exact phase and condition names vary by CRD implementation.

## 6. Provision: From ServiceInstance to OSB PUT

When the controller detects a new ServiceInstance, it:

1. Checks the broker reference and catalog entry.
2. Checks the service ID, plan ID, and capabilities.
3. Validates parameters against the broker-published schema if the controller holds the schema.
4. Generates or retrieves a stable OSB instance ID.
5. Calls the provision endpoint.
6. Saves the synchronous result or operation ID to status.
7. Continues reconciling until the instance is ready or fails.

Illustrative OSB request:

```http
PUT /v2/service_instances/7f8b...stable-id?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-standard-v1",
  "context": {
    "platform": "kubernetes",
    "namespace": "production"
  },
  "parameters": {
    "storage_gb": 100,
    "backup_retention_days": 14
  }
}
```

The controller can send `accepts_incomplete=true` if the implementation supports asynchronous provisioning. If the broker returns `201 Created`, the controller records the instance as provisioned successfully. If the broker returns `202 Accepted`, the controller saves `operation` and polls `last_operation`.

The broker must guarantee idempotency for the same service instance ID. If the controller restarts after the broker created the resource but before status was updated, the controller resends the same instance ID and identical business payload; the broker must recognize the repeated request per the OSB contract instead of creating a new resource. If a request uses the same ID with conflicting service/plan/parameters, the controller must handle the conflict error rather than generating a new ID to mask the error.

## 7. Tracking Asynchronous Operations

OSB provision, update, and deprovision can run asynchronously when the platform accepts incomplete operations. The controller stores the operation ID and queries:

```http
GET /v2/service_instances/{instance_id}/last_operation?service_id={service_id}&plan_id={plan_id}&operation={operation_id}
```

The response contains a state:

- `in progress`: the broker is still executing or waiting to retry.
- `succeeded`: the operation completed.
- `failed`: the operation terminated in failure.

When receiving `in progress`, the controller must not poll in a tight loop. It requeues the resource after a delay, with backoff and jitter. On `succeeded`, it updates the phase and condition `Ready=True`. On `failed`, it records an error condition with a safe message and retains sufficient metadata for operators to investigate.

```mermaid
sequenceDiagram
    participant U as User
    participant K as Kubernetes API
    participant C as OSB Controller
    participant B as Spring Broker
    participant P as Provider

    U->>K: Create ServiceInstance
    K->>C: Watch event
    C->>B: PUT service instance (accepts_incomplete=true)
    B->>P: Provision resource
    B-->>C: 202 + operation ID
    C->>K: Update status: Provisioning
    loop Reconcile with backoff
        C->>B: GET last_operation
        B-->>C: in progress
    end
    P-->>B: Resource ready
    C->>B: GET last_operation
    B-->>C: succeeded
    C->>K: Update status: Ready
```

When the controller cannot reach the broker during polling, it retains the operation ID and retries. Do not clear the operation ID or send a new provision with a different ID just because a single GET timed out.

## 8. Updating a Service Instance

Users can change the plan or parameters in the ServiceInstance spec if supported by the broker and plan. The controller compares the new spec against the observed state and issues an OSB PATCH:

```http
PATCH /v2/service_instances/{instance_id}?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-high-availability-v1",
  "parameters": {
    "storage_gb": 200
  },
  "previous_values": {
    "service_id": "postgresql-service-v1",
    "plan_id": "postgresql-standard-v1"
  }
}
```

Before sending PATCH, the controller checks:

- The broker catalog advertises plan updatability if the plan changed.
- The target plan is still available for new requests.
- Parameters are valid for the target plan.
- The instance has no other mutation operation currently running.
- The new spec generation has not already been processed.

If the broker returns `202`, the controller saves the operation ID and tracks it like a provision. Only update the applied plan in status after the operation succeeds. If PATCH returns a conflict because another operation is running, the controller requeues after the current operation completes; do not issue competing concurrent mutations.

The controller should clearly define parameter semantics. If omitted fields mean "keep unchanged", do not automatically send an empty object as if the user requested resetting the entire configuration. For fields that cannot be updated after provisioning, CRD validation or the controller must surface a clear condition instead of looping PATCH requests infinitely.

## 9. Binding and Kubernetes Secrets

Once the service instance is ready, users can create a ServiceBinding custom resource referencing the instance and consumer:

```yaml
apiVersion: services.example.io/v1alpha1
kind: ServiceBinding
metadata:
  name: orders-api-db
  namespace: production
spec:
  instanceRef: orders-db
  application:
    appGUID: orders-api
  secretName: orders-db-credentials
```

The controller verifies the instance is Ready and the service is bindable, then calls the OSB binding endpoint:

```http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-standard-v1",
  "bind_resource": {
    "app_guid": "orders-api"
  }
}
```

For application bindings, the broker may return `credentials` containing hostname, port, database, username, and password. The controller creates a Kubernetes Secret for the workload to mount or read via environment/configuration. Secret data must be written as bytes/base64 per the Kubernetes API; Base64 in a Secret manifest is not encryption. Encryption at rest in etcd and strict RBAC must be enabled.

For route bindings, the request may include `bind_resource.route` and the response may include `route_service_url`. The controller should only support binding types actually advertised by the platform integration and broker.

Do not place credentials into `ServiceBinding.status`, event messages, logs, or annotations. Status should only contain the Secret name and conditions. When a Secret already exists, the controller must avoid overwriting user-managed Secrets if the CRD allows specifying a Secret name; owner references and ownership labels can distinguish controller-created Secrets.

OSB bindings are typically handled synchronously according to the broker's published contract; do not assume async polling applies by default to all binding requests. The controller must adhere to the actual capabilities and responses of the API version/implementation.

## 10. Unbind and Deprovision When Kubernetes Resources Are Deleted

When a ServiceBinding is deleted, the controller must call OSB DELETE binding to revoke principals or route registrations. When a service instance is deleted, the controller must ensure dependent bindings have been removed according to lifecycle policy before calling instance deprovision.

Kubernetes finalizers help the controller finish cleanup before the API server completely removes the custom resource:

1. The controller adds a finalizer when it begins managing the resource.
2. The user deletes the object; the API server sets `deletionTimestamp` but keeps the object because the finalizer is still present.
3. The controller detects deletion and calls OSB DELETE.
4. If the broker processes asynchronously, the controller saves the operation ID and polls until `succeeded`.
5. The controller deletes the Secret managed by the binding after unbind completes.
6. Once cleanup is confirmed, the controller removes the finalizer.
7. Only then does Kubernetes delete the object completely.

```mermaid
flowchart TD
    A[User deletes ServiceInstance] --> B[API sets deletionTimestamp]
    B --> C[Finalizer keeps object]
    C --> D[Controller checks dependent bindings]
    D --> E{Bindings remain?}
    E -- Yes --> F[Unbind each binding]
    F --> G[Wait for binding cleanup]
    G --> D
    E -- No --> H[OSB DELETE service instance]
    H --> I{Async accepted?}
    I -- Yes --> J[Poll last_operation]
    J --> K{Succeeded?}
    K -- No --> J
    K -- Yes --> L[Remove finalizer]
    I -- No --> L
```

If the broker is unavailable, the finalizer remains and the controller retries with backoff. This means the object stays in `Terminating` longer, but prevents deleting the Kubernetes record while provider resources still exist. Do not automatically remove the finalizer just to make the object disappear without verifying cleanup; force-finalizing can leave orphaned resources and requires an audited operational procedure.

## 11. Reconciliation Loop and Idempotency

Kubernetes controllers follow level-based reconciliation: each reconcile reads the current state of the object, compares desired spec against status and external state, and performs the next step. Events are only signals to reconcile; each event should not be treated as an independent OSB command.

A reconcile function for a service instance can follow this logic:

    reconcile(instance):
      if instance is deleting:
        ensure bindings are removed
        ensure OSB deprovision is complete
        remove finalizer
        return

      ensure finalizer exists
      load broker and catalog references
      if no OSB instance ID exists:
        derive or persist stable instance ID
        submit provision once
      else if operation ID exists:
        poll last_operation
      else if desired spec differs from applied spec:
        submit update once
      else:
        verify or refresh observed status

This is pseudocode describing responsibilities, not a specific controller framework API. Every side effect must carry a stable key and be recorded before or immediately after sending the request under a clear recovery procedure.

Principles:

- The same object UID must use the same OSB instance ID across retries and restarts.
- The same binding UID must use the same OSB binding ID.
- Persist the operation ID before moving to the next step.
- If a response is lost, look up broker state or resend with the same business request identity under idempotency semantics.
- Do not create a new resource merely because a status update conflicted.
- Use `resourceVersion`, optimistic concurrency, or conditional status patches.
- Use a rate-limited work queue to avoid overly aggressive retries.
- Use leader election or claim/lease if the controller runs multiple replicas; idempotency must still be enforced because events can be delivered multiple times.

The OSB broker must also support idempotency. Both controller and broker must guard side effects: the controller keeps IDs stable, and the broker checks existing instances/bindings and returns consistent results for repeated requests.

## 12. Status, Conditions, and Operational Observability

Do not represent the entire lifecycle solely with a single phase string. Conditions help operators understand the reason:

| Condition | Meaning |
|---|---|
| `CatalogSynced` | Catalog was fetched and converted successfully |
| `Ready` | Service instance or binding is ready |
| `Provisioning` | Provision operation is in progress |
| `Updating` | Update operation is in progress |
| `Deprovisioning` | Instance cleanup is in progress |
| `CredentialsAvailable` | Secret was created and is ready for use |
| `BrokerReachable` | Controller successfully reached the broker |

Condition types may differ across implementations. Record `reason`, a safe message, `lastTransitionTime`, and `observedGeneration`. Messages must not contain passwords, tokens, raw provider responses, or sensitive internal endpoints.

Operational metrics to monitor:

- Catalog sync duration and timestamp of the last successful sync.
- Count of ServiceInstances in Provisioning, Updating, Deprovisioning, or Failed states.
- Age of non-terminal operations.
- Retry counts and broker/provider errors by category.
- Number of objects stuck in Terminating due to finalizers.
- Count of binding Secrets created or cleaned up.
- Queue depth and reconcile duration.

Do not use instance or binding names as high-cardinality metric labels. Use logs and events for detailed inspection, and aggregate metrics by broker, operation type, and error category.

## 13. Security and Authorization

Because the controller has permissions to call brokers and create Secrets, it must operate with least privilege:

- RBAC should only grant read access to broker/catalog CRDs and management of status/finalizers on required resources.
- Only allow reading Secrets containing broker credentials and writing binding Secrets in managed namespaces.
- Do not grant cluster-wide Secret read permissions if unnecessary.
- Use HTTPS and verify the broker's certificate.
- Restrict broker URLs by policy to prevent the controller from being abused to call arbitrary endpoints (SSRF).
- Never log `Authorization` headers, credentials, raw binding responses, or Secret data.
- Constrain and validate parameters before sending them to the broker.
- Enforce namespace/tenant scope so one namespace cannot reference another namespace's service instances unless permitted.
- Protect CRD specs/status with Kubernetes RBAC and admission policies.

If broker credentials are stored in a Secret, establish a rotation process. The controller must detect Secret version/`resourceVersion` changes, refresh its client, and re-verify connectivity without exposing credentials. If new credentials are invalid, preserve the last catalog snapshot and report `BrokerReachable=False`; do not delete existing service instances.

## 14. Error Handling and Recovery

| Scenario | Controller behavior |
|---|---|
| Broker returns 401/403 | Check Secret credentials and permissions; do not retry rapidly forever |
| Broker times out on GET catalog | Keep last catalog snapshot, mark sync failed, and retry |
| Broker returns malformed catalog schema | Do not publish partial catalog; record error condition |
| Provision returns 202 | Save operation ID and poll `last_operation` |
| Provision response lost | Reuse stable instance ID, check broker state before recreating |
| Update returns 409 ConcurrencyError | Wait for current operation and reconcile again |
| Provider fails after broker accepted async | Broker manages retries; controller continues polling |
| Binding Secret write fails | Keep binding not ready, retry creating Secret from securely held data |
| Unbind/deprovision broker unavailable | Retain finalizer, backoff, and report condition |
| Controller restarts | Read current spec/status and resume from stored operation ID |
| Catalog drops a plan still in use | Retain metadata needed for existing instances; block new provisions per policy |

Do not mark `Ready=True` just because the broker returned HTTP 202. 202 means the broker accepted the operation; the controller marks Ready only when `last_operation` returns `succeeded` and all other required conditions are confirmed.

## 15. Testing Catalog Sync and the Lifecycle Controller

Key tests:

1. New broker configured; controller calls GET catalog and creates corresponding service/plan resources.
2. Catalog has multiple services and plans; IDs are preserved, names are used only for display.
3. Catalog refresh adds a new plan; controller publishes the plan without disrupting running instances.
4. Plan is retired; existing instances can still deprovision using their stored plan ID.
5. Broker GET catalog times out; old snapshot is not deleted.
6. New ServiceInstance created; controller sends OSB PUT with exact service ID, plan ID, context, and parameters.
7. Broker returns 201; instance status transitions to Ready.
8. Broker returns 202; controller saves operation ID, polls with backoff, and transitions to Ready only after `succeeded`.
9. Controller restarts between provision and status update; the same instance ID is reused and no duplicate resource is created.
10. Spec changes plan/parameters; controller sends PATCH if capability allows.
11. Update while another operation is running; controller handles `ConcurrencyError` and avoids concurrent mutations.
12. ServiceBinding succeeds; credentials are written to a Secret and do not appear in status/logs.
13. Delete ServiceBinding; controller unbinds before deleting the Secret and removing the finalizer.
14. Delete ServiceInstance while bindings remain; controller handles dependencies in order.
15. Async deprovision; finalizer is retained until the operation `succeeded`.
16. Broker outage during delete; object stays in Terminating and retries once broker recovers.
17. Two controller replicas receive the same event; only one business side effect is produced.
18. RBAC prevents unauthorized namespaces from reading Secrets or managing other instances.
19. Invalid broker certificate; controller reports a TLS error instead of disabling verification.
20. Invalid catalog schema; controller does not publish a partial catalog.

Combine unit tests for catalog mappers/state machines, fake Kubernetes clients for reconcile logic, and contract/integration tests with a mock broker. The mock broker should simulate `201`, `202`, `409`, `4xx`/`5xx`, timeouts, and varied `last_operation` states.

## 16. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating an OSB service as a Kubernetes Service | Confuses service offerings with network Services | Separate catalog services from core Service objects |
| Assuming Kubernetes includes a built-in OSB controller | Manifests lack CRDs or a controller to process them | Install and verify a suitable extension/operator |
| Using service/plan names instead of IDs | Lifecycle requests break when names change | Store service ID and plan ID from the catalog |
| Deleting a plan immediately when missing from catalog | Existing instances cannot update/deprovision | Retire metadata while preserving references for existing instances |
| Generating a new OSB instance ID on each retry | Creates duplicate resources | Use a stable ID derived from Kubernetes object UID |
| Treating 202 as Ready | Workloads consume the service before provisioning finishes | Poll `last_operation` until `succeeded` |
| Deleting CR before calling deprovision | Orphaned provider resources | Use finalizers and cleanup with retries |
| Deleting Secret before unbind finishes | Loses data needed for cleanup or active apps | Revoke binding first, then clean up Secret per policy |
| Polling `last_operation` continuously | Overloads the broker | Requeue with backoff and jitter |
| Writing credentials into status or logs | Secret leakage | Store only in Secrets and restrict RBAC |
| Treating events as non-idempotent OSB commands | Duplicate events cause duplicate side effects | Reconcile by level-based state and stable identities |
| Force-removing finalizers on broker errors | Leaves unmanaged provider resources | Only force-finalize through a verified, audited procedure |

## 17. End-to-End Implementation Workflow

An implementation workflow can follow these steps in order:

1. Install CRDs and an OSB controller compatible with your Kubernetes cluster.
2. Create a Secret containing broker credentials in an administrative namespace.
3. Create the ServiceBroker resource with an HTTPS URL, Secret reference, and API version.
4. Wait for the catalog sync condition to succeed.
5. Verify the service classes and plans created from the catalog.
6. Create a ServiceInstance resource referencing the exact service/plan IDs.
7. Monitor status and operations until the instance is Ready.
8. Create a ServiceBinding resource for the workload.
9. Verify the Kubernetes Secret contains credentials and mount it into the application.
10. Modify the spec to update plan/parameters if capabilities permit.
11. Delete the binding to unbind and verify the Secret is cleaned up.
12. Delete the instance; the controller deprovisions the provider resource before removing the finalizer.

With Spring Cloud Service Broker, the broker side implements the catalog and service lifecycle endpoints while ensuring durable operations, idempotency, authorization, and provider adapters. The Kubernetes controller manages catalog snapshots, custom resources, status, Secrets, and finalizers. Both sides adhering to the OSB API enable users to manage services through a Kubernetes declarative workflow without needing to know provider details.

## 18. Conclusion

An OSB controller bridges Kubernetes' declarative model with a broker's service catalog and lifecycle API. The controller syncs the catalog via `GET /v2/catalog`, turns services/plans into selectable resources, and reconciles `ServiceInstance` and `ServiceBinding` against OSB endpoints. Provision, update, and deprovision can be asynchronous, so the controller must persist operation IDs, poll `last_operation` with backoff, and update status based on confirmed outcomes. Finalizers guarantee unbind/deprovision completes before Kubernetes removes objects; stable IDs, idempotency, and concurrency control enable recovery across restarts or duplicate events. When broker credentials, binding Secrets, and RBAC are properly secured, this model makes managing services via Kubernetes observable, repeatable, and safe.
