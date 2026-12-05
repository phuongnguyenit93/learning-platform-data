# Service Catalog Architecture in Legacy Kubernetes Systems Using OSB

## 1. What Problem Does Service Catalog Solve?

Kubernetes provides APIs to manage Pods, Deployments, Services, ConfigMaps, and resources running inside the cluster. However, applications in a cluster often also depend on external services such as managed databases, caches, message brokers, email services, or SaaS platforms. If each application team calls every provider's API directly, they must manage credentials, resource creation/deletion workflows, and how connection details are injected into Pods on their own.

Kubernetes Service Catalog was developed to standardize this process. It allowed users to register service brokers, discover services/plans, request provisioning of a service instance, and create bindings so applications could receive credentials. Service Catalog acted as an Open Service Broker API (OSB API) client, translating Kubernetes API resources into OSB requests sent to the broker.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker helps build a broker server implementing the OSB API. When integrating with a legacy Kubernetes Service Catalog, the broker server is the system providing the services; Service Catalog is the orchestration component inside the cluster; the Kubernetes API stores desired state and operation results.

```mermaid
flowchart LR
    User[Cluster user / operator]
    KAPI[Kubernetes API]
    SC[Service Catalog controllers]
    Broker[Spring Cloud Service Broker]
    Provider[(Database / Cache / Messaging)]
    App[Application Pods]
    Secret[Kubernetes Secret]
    User -->|kubectl apply| KAPI
    KAPI <--> SC
    SC <-->|Open Service Broker API| Broker
    Broker <--> Provider
    SC -->|Binding credentials| Secret
    Secret --> App
    App --> Provider
```

Service Catalog is not a core component always present in every Kubernetes cluster. It is a historical extension project that requires installing separate APIs and controllers. When studying this architecture, distinguish it from the Kubernetes `Service` resource used for internal service discovery and load balancing.

## 2. Main Architectural Components

A legacy Kubernetes system using Service Catalog and OSB typically consists of the following components:

| Component | Role |
|---|---|
| Kubernetes API Server | Receives resource management requests, performs authentication and authorization, and stores API state. |
| Service Catalog API | Provides the `servicecatalog.k8s.io` API group and the broker, class, plan, instance, and binding resources. |
| Service Catalog Controller Manager | Watches resources, calls the broker via the OSB API, and reconciles actual state with desired state. |
| Admission Webhook Server | Validates or mutates certain Service Catalog resources in the CRD-based architecture. |
| Service Broker | An OSB API-compatible server that provides the catalog and performs provisioning, binding, update, and deprovision. |
| Infrastructure Provider | The actual system creating databases, caches, message queues, or SaaS services. |
| Kubernetes Secret | Stores credentials and connection details returned by the broker upon binding. |
| Application Pod | Reads the Secret to connect to the provisioned service. |

Service Catalog orchestrates the lifecycle; the broker decides how resources are created; the provider executes infrastructure operations. Because roles are separated, the same Kubernetes resource model can work with many different brokers.

## 3. Two Generations of Service Catalog Implementation

When reading documentation or operating legacy clusters, it is important to recognize that Service Catalog underwent architectural changes over time.

### 3.1. Early API Server extension architecture

Early versions deployed Service Catalog as an extension API server and controller manager. Kubernetes' API aggregation layer allowed registering an extension API server providing a dedicated API group for Service Catalog. This version had its own etcd datastore for the extension API server.

Main building blocks:

- Kubernetes API Server receives requests from `kubectl` and forwards requests belonging to the Service Catalog API group to the aggregated API server.
- Service Catalog API Server serves the dedicated resource API.
- etcd stores objects of the extension API server.
- Controller Manager watches objects and calls the OSB broker to execute business operations.

```mermaid
flowchart TB
    Kubectl[kubectl / client]
    MainAPI[Kubernetes API Server]
    Aggregation[API Aggregation Layer]
    CatalogAPI[Service Catalog API Server]
    CatalogEtcd[(Service Catalog etcd)]
    Controller[Service Catalog Controller Manager]
    Broker[OSB Service Broker]
    Kubectl --> MainAPI
    MainAPI --> Aggregation --> CatalogAPI
    CatalogAPI <--> CatalogEtcd
    Controller <--> CatalogAPI
    Controller <-->|OSB API| Broker
```

Key point to remember: an API Server extension is not an ordinary controller. It directly serves API endpoints and storage for the extended resource group; the controller manager is the component that orchestrates operations with the broker.

### 3.2. CRD-based architecture

Service Catalog later migrated to an architecture based on CustomResourceDefinitions (CRDs). API resources are declared as CRDs inside the main Kubernetes API Server. The Controller Manager watches CRD objects and performs reconciliation. The Admission Webhook Server handles validation or mutation according to the project's configuration.

In this model, Service Catalog objects are stored in the main Kubernetes API Server's storage system, instead of requiring a separate extension API server with its own etcd for Service Catalog.

```mermaid
flowchart TB
    Client[kubectl / client]
    API[Kubernetes API Server]
    CRD[Service Catalog CRDs]
    Webhook[Admission Webhook]
    Store[(Kubernetes etcd)]
    Controller[Service Catalog Controller Manager]
    Broker[OSB Broker]
    Client --> API
    API <--> CRD
    API --> Webhook
    CRD <--> Store
    Controller <--> API
    Controller <-->|OSB API| Broker
```

Both architectures share the same goals and core business model, but differ in how they expose the API and store data. When operating a legacy cluster, inspect the actual Service Catalog version and installation before applying guidance about the API server, CRDs, webhooks, or storage.

## 4. Service Catalog Resource Model

Service Catalog represents brokers and the services they offer as Kubernetes API resources. Key resources include:

| Resource | Scope | Meaning |
|---|---|---|
| `ClusterServiceBroker` | Cluster | Registers a broker and publishes its catalog cluster-wide. |
| `ServiceBroker` | Namespace | Registers a broker scoped to a single namespace. |
| `ClusterServiceClass` | Cluster | A service offering synced from a cluster-scoped broker. |
| `ServiceClass` | Namespace | A service offering synced from a namespaced broker. |
| `ClusterServicePlan` | Cluster | A plan belonging to a cluster-scoped service class. |
| `ServicePlan` | Namespace | A plan belonging to a namespaced service class. |
| `ServiceInstance` | Namespace | A request to provision an instance of a service/plan. |
| `ServiceBinding` | Namespace | A request to bind an application to a service instance. |

Class and plan resources are created by Service Catalog when syncing the catalog from the broker. Users typically create `ServiceInstance` and `ServiceBinding` to request services.

### 4.1. Cluster-scoped and namespace-scoped brokers

`ClusterServiceBroker` registers a broker so allowed namespaces can use the broker's catalog according to cluster policy. `ServiceBroker` limits registration to a single namespace. Correspondingly, catalog entries are created as `ClusterServiceClass`/`ClusterServicePlan` or `ServiceClass`/`ServicePlan`.

`ServiceInstance` and `ServiceBinding` are always namespaced. When using namespaced `ServiceClass` and `ServicePlan`, related resources must reside in the same namespace according to the Service Catalog model.

### 4.2. Do not confuse ServiceClass with Kubernetes Service

`ServiceClass` in Service Catalog is a type of service offered by a broker, such as a PostgreSQL managed database or Redis cache. A Kubernetes `Service` is a networking resource representing a set of endpoints/Pods in the cluster. The two concepts have similar names but differ in API group, purpose, and lifecycle.

## 5. Broker Registration and Catalog Sync

A cluster operator creates a `ClusterServiceBroker` or `ServiceBroker` resource so Service Catalog knows the broker's URL and authentication details. The controller reads the resource, calls the broker's catalog endpoint, and creates the corresponding classes/plans.

Example registering a cluster-scoped broker:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ClusterServiceBroker
metadata:
  name: spring-cloud-broker
spec:
  url: https://broker.example.com
  authInfo:
    basic:
      secretRef:
        namespace: service-catalog
        name: spring-cloud-broker-auth
```

The Secret `spring-cloud-broker-auth` holds credentials that Service Catalog uses when calling the broker. The exact structure of the Secret and `authInfo` must match the installed Service Catalog version; the example above illustrates Basic Authentication.

Once the broker is registered, the controller calls `GET /v2/catalog` and translates service offerings/plans into catalog resources. Syncing enables users to look them up with `kubectl` or the `svcat` tool.

```mermaid
sequenceDiagram
    participant O as Operator
    participant K as Kubernetes API
    participant C as Catalog Controller
    participant B as Service Broker
    O->>K: Create ClusterServiceBroker
    K-->>C: Broker resource event
    C->>B: GET /v2/catalog
    B-->>C: Services and plans
    C->>K: Create ClusterServiceClass/Plan
    K-->>O: Catalog resources available
```

When the broker's catalog changes, the controller can re-sync classes/plans. If the broker is unreachable or returns an invalid response, the broker resource may show an error status and the catalog will not update as expected. Do not manually create classes/plans if the controller manages them from the broker.

## 6. Provisioning a ServiceInstance

Users create a `ServiceInstance` to request a specific service/plan. The controller watches new objects, looks up the class/plan, and sends a provisioning request to the broker via the OSB API.

Example:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ServiceInstance
metadata:
  name: orders-database
  namespace: production
spec:
  clusterServiceClassExternalName: postgresql
  clusterServicePlanExternalName: standard
  parameters:
    storage_gb: 50
    backup_enabled: true
```

Class/plan field names depend on the resource scope and API version. For a cluster-scoped catalog, the example uses `clusterServiceClassExternalName` and `clusterServicePlanExternalName`. For a namespaced catalog, the resource uses the corresponding `serviceClassExternalName` and `servicePlanExternalName` fields.

The controller maps the object to an OSB request:

```http
PUT /v2/service_instances/{instance_id}?accepts_incomplete=true
Content-Type: application/json

{
  "service_id": "<service-id-from-catalog>",
  "plan_id": "<plan-id-from-catalog>",
  "parameters": {
    "storage_gb": 50,
    "backup_enabled": true
  }
}
```

External IDs from the catalog are used to identify the exact service and plan. The controller stores external IDs and operation state to track outcomes. If the broker processes asynchronously, Service Catalog polls `last_operation` until the operation succeeds or fails and updates the `ServiceInstance` status.

Do not assume the Kubernetes object name is the provider resource ID. The broker can generate its own ID and store the mapping between the OSB client-supplied `instance_id` and the actual resource ID at the provider.

## 7. ServiceBinding and Kubernetes Secrets

After the instance is provisioned successfully, the application creates a `ServiceBinding` to request credentials from the broker. Service Catalog sends a bind request to the broker; the broker returns connection details; the controller writes the data into a Kubernetes Secret.

Example:

```yaml
apiVersion: servicecatalog.k8s.io/v1beta1
kind: ServiceBinding
metadata:
  name: orders-api-database
  namespace: production
spec:
  instanceRef:
    name: orders-database
  secretName: orders-database-credentials
```

The controller sends the corresponding request:

```http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}?accepts_incomplete=true
Content-Type: application/json

{
  "service_id": "<service-id-from-catalog>",
  "plan_id": "<plan-id-from-catalog>",
  "bind_resource": {
    "app_guid": "<application-guid>"
  }
}
```

When the broker returns binding credentials, Service Catalog creates the Secret `orders-database-credentials` in the `production` namespace. Applications can mount the Secret as files or inject keys as environment variables.

Example Deployment consuming the Secret as environment variables:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: example.com/orders-api:1.0
          envFrom:
            - secretRef:
                name: orders-database-credentials
```

The key names inside the Secret depend on the credentials payload returned by the broker. The application must know the broker's credential schema, such as `host`, `port`, `database`, `username`, `password`, or `uri`.

## 8. Controller Manager and the Reconciliation Loop

The Controller Manager is the orchestration hub of Service Catalog. It watches API resources and takes action to drive actual state toward desired state.

Examples:

- When `ClusterServiceBroker` is created, the controller fetches the catalog and syncs classes/plans.
- When `ServiceInstance` is created, the controller sends a provision request.
- When `ServiceBinding` is created, the controller sends a bind request and writes the Secret.
- When `ServiceBinding` is deleted, the controller sends an unbind request and cleans up the binding/Secret per lifecycle rules.
- When `ServiceInstance` is deleted, the controller sends a deprovision request.
- When the broker returns an async operation, the controller polls `last_operation` and updates status.

Controllers usually rely on watch events, but should not process an event once and forget it. A Kubernetes controller needs reconciliation: periodically or upon events, re-read the object, compare the desired `spec` with `status` and external state, and continue any missing steps.

```mermaid
flowchart TD
    Watch[Watch Service Catalog resources]
    Queue[Work queue]
    Reconcile[Reconcile object]
    Compare[Compare spec, status and broker state]
    Action[Call OSB API or update Kubernetes status]
    Retry[Retry with backoff]
    Done[Desired state reached]
    Watch --> Queue --> Reconcile --> Compare
    Compare -->|Needs action| Action
    Action -->|Temporary error| Retry --> Queue
    Action -->|Success| Done
    Compare -->|Already consistent| Done
```

Reconciliation helps handle controller restarts, network timeouts, and request retries. Consequently, the broker must support idempotency: the same instance/binding ID must not create duplicate resources when the controller resends a request.

## 9. End-to-End Flow: From Catalog to Application

A common flow consists of four stages:

1. The operator registers the broker.
2. Service Catalog syncs services and plans.
3. The developer creates a `ServiceInstance` to provision a service.
4. The developer creates a `ServiceBinding` to receive a Secret and configure the Pod to use the service.

```mermaid
sequenceDiagram
    participant U as Developer / Operator
    participant K as Kubernetes API
    participant C as Service Catalog Controller
    participant B as OSB Broker
    participant P as Provider
    participant S as Kubernetes Secret
    participant A as Application Pod
    U->>K: Create ClusterServiceBroker
    C->>B: GET /v2/catalog
    B-->>C: Catalog and plans
    C->>K: Create ServiceClass / Plan
    U->>K: Create ServiceInstance
    C->>B: PUT /v2/service_instances/{id}
    B->>P: Provision database/cache/queue
    P-->>B: Resource ready
    B-->>C: Provision succeeded
    U->>K: Create ServiceBinding
    C->>B: PUT /v2/service_instances/{id}/service_bindings/{binding_id}
    B-->>C: Credentials
    C->>S: Create Secret
    A->>S: Read Secret via Pod configuration
    A->>P: Connect to managed service
```

The application does not need to call the provider's management API directly. It only needs to read the connection details delivered by the binding and follow Secret security rules.

## 10. Handling Asynchronous Operations

Creating a managed database, cache cluster, or messaging service can take several minutes. The OSB API supports asynchronous provisioning and binding when the client sends `accepts_incomplete=true`.

Basic flow:

1. The controller sends PUT with `accepts_incomplete=true`.
2. The broker accepts the request, saves the operation, and returns `202 Accepted` with an optional operation ID.
3. The controller stores the operation state in the Kubernetes resource status.
4. The controller calls the `last_operation` endpoint to poll.
5. When the state is `succeeded`, the controller updates the resource to ready.
6. If the state is `failed`, the controller records an error condition for operators/developers to handle.

Example response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-orders-database"
}
```

The broker should persist operations durably, not merely keep them in the memory of a single replica. The controller may restart or polling requests may be handled later; the operation ID must remain queryable.

If an operation partially fails, the broker needs compensation or cleanup workflows. Service Catalog cannot know how to delete partially created databases, users, or provider network policies on its own; that is the broker's responsibility.

## 11. Authentication, Secrets, and Authorization

Service Catalog needs credentials to call the broker. This information is configured on the broker resource, typically referencing a Kubernetes Secret. The broker needs to authenticate the client and restrict operation permissions based on platform context.

Upon binding, the broker returns credentials for the application and Service Catalog stores them in a Secret. Because Kubernetes Secrets are typically stored in etcd and data is represented in base64 by default, base64 is not encryption. Cluster operators must configure encryption at rest for Secrets in etcd, RBAC restricting Secret read access, and TLS for API communication.

Principles:

- Only the Service Catalog controller or required identities may read the broker-auth Secret.
- Only authorized namespaces/applications may read binding Secrets.
- Do not put broker passwords or binding credentials into ConfigMaps, images, or source control.
- Do not mount Secrets into containers that do not use the service.
- Revoke credentials when deleting a binding and update Secrets according to the binding lifecycle.
- Use TLS to protect Service Catalog–broker and application–provider communication.
- Use Kubernetes RBAC to restrict who can create `ServiceInstance`, `ServiceBinding`, and read Secrets.
- The broker must still authenticate and authorize requests; do not assume all intra-cluster requests are trusted.

## 12. Binding and Instance Deletion Lifecycle

When an application no longer needs a service, bindings should be deleted first, and only then should the instance be deprovisioned if no consumers remain.

- Deleting `ServiceBinding`: the controller calls OSB unbind, the broker revokes binding-specific credentials and permissions, and then Service Catalog cleans up the corresponding Secret upon completion.
- Deleting `ServiceInstance`: the controller calls OSB deprovision; the broker reclaims instance resources such as databases, cache allocations, or queues/vhosts.

Do not delete the database or shared cluster simply because a single binding was deleted. A binding owns a consumer's credentials and access permissions; the instance owns the underlying service resource.

If unbind/deprovision is asynchronous, the controller must poll `last_operation` before completing resource deletion. Finalizers or lifecycle protection mechanisms in the Service Catalog version may hold the object until the broker operation finishes; exact behavior should be verified against the running version.

If the broker cannot deprovision because bindings still exist or the provider encounters an error, the resource status may remain in an error or pending state. Do not manually remove the object from storage to force completion, as this can leave orphaned resources and credentials at the provider.

## 13. Role of Spring Cloud Service Broker

In this architecture, Spring Cloud Service Broker is the OSB server sitting behind Service Catalog. Main interfaces typically include:

| Operation | OSB endpoint | Spring Cloud service |
|---|---|---|
| Catalog | `GET /v2/catalog` | `CatalogService` |
| Provision instance | `PUT /v2/service_instances/{id}` | `ServiceInstanceService` |
| Retrieve instance if supported | `GET /v2/service_instances/{id}` | `ServiceInstanceService` |
| Update instance if supported | `PATCH /v2/service_instances/{id}` | `ServiceInstanceService` |
| Deprovision instance | `DELETE /v2/service_instances/{id}` | `ServiceInstanceService` |
| Create binding | `PUT /v2/service_instances/{id}/service_bindings/{binding_id}` | `ServiceInstanceBindingService` |
| Delete binding | `DELETE /v2/service_instances/{id}/service_bindings/{binding_id}` | `ServiceInstanceBindingService` |
| Poll operation | `GET .../last_operation` | Corresponding service for the instance or binding operation |

Service Catalog only understands the OSB API contract and resource model. It does not need to know whether the broker uses PostgreSQL, Redis, RabbitMQ, Kafka, or any cloud provider. The broker maps `service_id`, `plan_id`, `instance_id`, `binding_id`, and parameters to a provider adapter while persisting operations and resource mappings.

## 14. Limits and Considerations When Operating Legacy Systems

Service Catalog is a historical project, not a core feature installed by default in modern Kubernetes. The project repository was moved to the `kubernetes-retired` organization and archived in 2022. Therefore, systems using Service Catalog should be treated as legacy integrations; do not assume ongoing security patches, compatibility with newer Kubernetes versions, or upstream support.

Key points to evaluate:

- Which Service Catalog and Kubernetes API versions the cluster is running.
- Whether the architecture in use is the early API Server extension or CRD-based.
- Whether the `servicecatalog.k8s.io/v1beta1` API group is still served and the controller is still running.
- Whether admission webhook certificates, service accounts, RBAC, and CRDs are still valid.
- Which OSB API versions and authentication methods the broker supports.
- Compatibility of the controller with the current Kubernetes API server, etcd, and runtime.
- Secret storage status, encryption at rest, and Secret read policies.
- Backup/restore capability for `ServiceInstance`, `ServiceBinding`, Secrets, and operation state.

Do not install an old chart or binary into a new cluster just because the manifests still apply. Test in an isolated environment, conduct security reviews, and plan a migration. When building a new platform, evaluate modern models such as Kubernetes Operators or Crossplane according to resource management requirements; they are not direct 1-to-1 replacements for every OSB behavior.

## 15. Observability and Troubleshooting

When a `ServiceInstance` fails to transition to a ready state, determine which layer failed:

1. Did the Kubernetes API store the object?
2. Is the Controller Manager watching and reconciling the object?
3. Is the broker registration in a valid state and is its URL reachable?
4. Did the broker receive the OSB request; did authentication succeed?
5. Did the provider create the resource; did the operation time out or fail?
6. Was the Secret created after the binding succeeded?
7. Does the Pod have permission to read the Secret and reach the endpoint?

Basic inspection commands:

```bash
kubectl get clusterservicebrokers
kubectl get clusterserviceclasses
kubectl get clusterserviceplans
kubectl get serviceinstances -n production
kubectl get servicebindings -n production
kubectl get secrets -n production
```

You can use `kubectl describe` on the broker, instance, or binding to inspect conditions and events:

```bash
kubectl describe clusterservicebroker spring-cloud-broker
kubectl describe serviceinstance orders-database -n production
kubectl describe servicebinding orders-api-database -n production
```

Plural resource names and command availability depend on the installed CRD/API version. For namespace-scoped brokers, use `kubectl get servicebrokers -n <namespace>` and the corresponding namespaced class/plan resources.

Inspect logs from the controller manager, webhook server, broker, and provider adapter. When a request fails, correlate logs using `instance_id`, `binding_id`, operation ID, and timestamp; do not log broker credentials or binding secrets.

## 16. Integration Testing Service Catalog with the Broker

Testing should span from catalog to deprovision, not just verify the catalog endpoint.

| Stage | What to verify |
|---|---|
| Broker registration | Service Catalog connects to the URL and authenticates with the broker. |
| Catalog sync | Service classes and plans are created accurately from the broker catalog. |
| Provision | Creating `ServiceInstance` leads to the expected OSB provision request and provider resource. |
| Async operation | The controller polls `last_operation` and updates the final status. |
| Binding | Creating `ServiceBinding` leads to an OSB bind and a Kubernetes Secret. |
| Application consumption | The Pod reads the Secret and connects to the service. |
| Unbind | Credentials are revoked and the Secret is handled properly per lifecycle. |
| Deprovision | Instance resources are reclaimed while shared infrastructure remains intact. |
| Retry | Controller restarts or retries do not create duplicate resources. |
| Failure recovery | Provider timeouts, partial failures, and pending operations are reconciled. |
| Authorization | RBAC prevents other namespaces from reading Secrets or creating unauthorized resources. |

A useful integration test scenario:

1. Register a test broker with `ClusterServiceBroker`.
2. Wait for catalog sync and verify classes/plans.
3. Create a `ServiceInstance` for a test database.
4. Wait for the controller to finish provisioning.
5. Create a `ServiceBinding` and verify the Secret is created.
6. Run a test Pod reading the Secret and connecting to the database.
7. Delete the binding and verify credentials are revoked.
8. Delete the instance and verify the database is reclaimed.
9. Re-send operations or restart the controller to verify idempotency and reconciliation.

## 17. Key Principles to Remember

- Service Catalog is a historical integration layer enabling Kubernetes to consume external services via the OSB API.
- Service Catalog consists of an API resource model, a controller manager, and API/webhook components depending on the deployment generation.
- `ClusterServiceBroker`/`ServiceBroker` registers brokers; classes/plans reflect the catalog; `ServiceInstance` provisions; `ServiceBinding` issues credentials.
- Controller Manager watches resources and reconciles Kubernetes state with the broker/provider.
- A broker server like Spring Cloud Open Service Broker handles provisioning, binding, updating, and deprovisioning per the OSB API.
- Binding credentials are written to a Kubernetes Secret for applications to mount or inject into containers.
- Async operations, idempotency, retries, and reconciliation are critical requirements because controllers can restart or resend requests.
- Distinguish Service Catalog `ServiceClass` from the Kubernetes `Service` resource.
- Service Catalog has been retired/archived; this architecture primarily serves for understanding and operating legacy systems.

## References

- [Kubernetes Service Catalog – Design of the Service Catalog](https://github.com/kubernetes-retired/service-catalog/blob/master/docs/design.md): architecture, API resources, webhook server, and controller.
- [Kubernetes Service Catalog – Concepts](https://github.com/kubernetes-retired/service-catalog/blob/master/docs/concepts.md): definitions of broker, class, plan, instance, and binding.
- [Kubernetes Service Catalog – Resources](https://github.com/kubernetes-retired/service-catalog/blob/master/docs/resources.md): scope and structure of Service Catalog resources.
- [Kubernetes Service Catalog – Walkthrough](https://github.com/kubernetes-retired/service-catalog/blob/master/docs/walkthrough.md): flow for registering a broker, provisioning an instance, and creating a binding.
- [Kubernetes 1.8 – Service Catalog](https://docs.huihoo.com/kubernetes/1.8/docs/concepts/service-catalog/index.html): first-generation API aggregation, extension API server, and etcd architecture.
- [Kubernetes Retired – Service Catalog repository](https://github.com/kubernetes-retired/service-catalog): project history, transition to CRD-based architecture, and archived status.
- [Open Service Broker API v2.17](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md): contract for catalog, provision, binding, update, and deprovision.
