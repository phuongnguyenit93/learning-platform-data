# Comparing OSB with Operators and the Kubernetes Ecosystem's Service Binding Mechanism

## Context

The Open Service Broker API (OSB API), Kubernetes Operators, and Service Binding can all appear in a platform providing services to applications, yet they solve different problems.

- The OSB API defines an HTTP contract for a platform to discover a catalog, provision service instances, update, deprovision, and create or delete bindings.
- A Kubernetes Operator is a controller extending the Kubernetes API. An Operator typically declares a CustomResourceDefinition (CRD), watches custom resources, and continuously reconciles actual state toward desired state.
- Service Binding in the Kubernetes ecosystem standardizes how to describe the link between a workload and a backing service, then injects connection details into the workload following conventions applications can read.

A Spring Cloud Service Broker can expose the OSB API for Cloud Foundry or another platform while using a Kubernetes Operator to execute backing resources. If workloads run on Kubernetes, the broker can also coordinate with Service Binding mechanisms to deliver credentials into Pods. The three components complement one another when placed within proper boundaries.

Crucially, do not equate them. An OSB service instance is not a Kubernetes `Service` object; an OSB service binding is not a `ServiceBinding` custom resource; an Operator does not automatically provide a marketplace; a Service Binding controller does not automatically provision a database simply because a workload needs to connect.

## 1. The Three Models and Their Responsibilities

| Criterion | OSB API / Service Broker | Kubernetes Operator | Service Binding |
|---|---|---|---|
| Goal | Provide services via a uniform contract for platforms | Manage resource lifecycles via reconciliation | Connect workloads with backing services |
| Interface | HTTP API and catalog | CRD, Kubernetes API, controller | `ServiceBinding` API/CRD and binding data |
| Primary objects | Service offering, plan, instance, binding, operation | Custom resource and resource status | Workload, service reference, and credentials |
| Control mechanism | Platform sends provision/update/delete requests | User or automation declares desired state; controller reconciles | User declares workload needs service; controller prepares binding projection |
| Status | OSB responses and `last_operation` | `spec`/`status`, conditions, `observedGeneration` | `ServiceBinding` conditions and workload projection status per implementation |
| Execution location | Broker can run outside or inside Kubernetes | Typically runs in the cluster managing resources | Controller runs in the cluster |
| Scope | Can span multiple platforms/providers | Typically focused on a single resource API/domain | Focused on distributing binding data to workloads |

### OSB API: contract between platform and broker

The OSB API standardizes how a platform requests a service. The platform does not need to know whether a database is created via a cloud API, Helm chart, Kubernetes CRD, or an external system. The platform only needs to know the service ID, plan ID, instance ID, and OSB endpoints.

Example endpoints:

~~~text
GET    /v2/catalog
PUT    /v2/service_instances/{instance_id}
PATCH  /v2/service_instances/{instance_id}
DELETE /v2/service_instances/{instance_id}
PUT    /v2/service_instances/{instance_id}/service_bindings/{binding_id}
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}
GET    /v2/service_instances/{instance_id}/last_operation
~~~

The broker is responsible for validating requests, enforcing idempotency, persisting state, and mapping provider results back to the OSB contract. Catalogs and plans are broker/platform concepts; Kubernetes does not automatically create an OSB marketplace just because a cluster has CRDs.

### Operator: controller for a domain API

An Operator packages operational knowledge of a specific system into a controller. For example, a Database Operator might offer a `Database` CRD whose spec describes version, storage, backups, and replication. The controller watches `Database` resources, creates a `StatefulSet` or calls a cloud database API, and then updates status.

An Operator does not necessarily have a catalog, plans, binding endpoints, or an authentication contract per the OSB API. One operator might manage only PostgreSQL; a broker can publish multiple offerings and plans and route each request to one or more operators.

### Service Binding: contract for delivering connection details to workloads

Service Binding focuses on the question: which workload needs to connect to which service, and how should connection details be delivered into the workload? This mechanism can read binding data from a Secret or a source supported by the implementation, then project the data as files or environment variables following the Service Binding Specification conventions.

Service Binding does not replace provisioning. A `Database` resource must exist and have binding details before the workload receives a hostname, port, username, or password.

## 2. Related Kubernetes Primitives

To understand Operators and Service Binding, distinguish several Kubernetes resources:

| Kubernetes resource | Role |
|---|---|
| CRD | Registers a new API type for the cluster |
| Custom Resource (CR) | A concrete object of the API type defined by a CRD |
| Controller | Watches objects and reconciles state |
| Deployment/StatefulSet | Manages Pods for workloads or service components |
| Service | Provides a stable network endpoint for a set of Pods |
| Secret | Stores sensitive data such as credentials and tokens |
| ConfigMap | Stores non-sensitive configuration |
| ServiceAccount/Role/RoleBinding | Defines identities and permissions for workloads/controllers |

A Kubernetes `Service` is a cluster networking resource, such as a DNS name pointing to Pods. An OSB service is an offering published by a broker, which could represent a managed database outside the cluster. An OSB service binding is a relationship issuing credentials to a consumer. There is no mandatory one-to-one mapping between these concepts.

For instance, a broker provisions a managed database outside Kubernetes. The database has no Pod in the cluster, yet the broker can still create a Kubernetes Secret containing the endpoint and credentials for workloads to consume. In another case, an Operator creates a PostgreSQL `StatefulSet` and a Kubernetes `Service` to provide internal DNS; the broker still manages it as an OSB service instance.

## 3. Operators Work via Reconciliation

An Operator typically runs in a loop:

1. Watch custom resources or receive events to process.
2. Read the spec, status, and related dependencies.
3. Observe actual resource state.
4. Compute required changes.
5. Create, update, or delete dependent resources.
6. Update status and conditions.
7. Requeue when continuation is needed or new changes arrive.

~~~mermaid
flowchart TD
    A[Watch custom resource] --> B[Read spec and current state]
    B --> C[Compare desired and observed state]
    C --> D{Converged?}
    D -->|Yes| E[Set Ready condition]
    D -->|No| F[Apply safe changes]
    F --> G[Update status and checkpoint]
    G --> H[Requeue or wait for event]
    H --> B
~~~

A key difference is that an OSB request can finish immediately when the broker accepts the request and returns `202`, whereas the Operator keeps reconciling until the desired state is reached or a terminal error is detected. The broker can treat the CR status and dependent resources as an observation source to update the OSB operation.

### Desired state and observed state

Example `Database` custom resource:

~~~yaml
apiVersion: database.example.io/v1alpha1
kind: Database
metadata:
  name: orders-db
  namespace: retail
spec:
  engine: postgresql
  version: "16"
  storage:
    size: 50Gi
  backup:
    schedule: "0 2 * * *"
status:
  phase: Ready
  observedGeneration: 3
  conditions:
    - type: Ready
      status: "True"
      reason: DatabaseAvailable
      message: Database is accepting connections
~~~

This is an illustrative CRD, not a built-in Kubernetes API. An actual CRD installed by an Operator defines its schema, validation, defaulting, and status subresource.

The `spec` field expresses desired state; `status` reflects the state observed by the controller. The broker must not merely verify the object was created and conclude provisioning finished. It must wait for the appropriate condition, check the corresponding `observedGeneration`, and verify connection details are ready.

### Conditions and observedGeneration

Controllers can update conditions such as `Ready`, `Progressing`, `Degraded`, or `Failed` depending on API conventions. The broker must understand the Operator's specific contract to map conditions into OSB operation states.

If `spec` just changed generation from 3 to 4 while `status` still reports `observedGeneration=3`, the prior `Ready` status might not reflect the new configuration yet. The broker should wait for the controller to observe the new generation before reporting update `succeeded`.

## 4. Mapping an OSB Service Instance to a Custom Resource

A common integration pattern maps an OSB service instance to a custom resource managed by an Operator:

| OSB | Kubernetes |
|---|---|
| `service_id` | Offering type for which the broker selects the corresponding controller/API |
| `plan_id` | Desired state configuration translated into `spec` |
| `instance_id` | Business mapping key and usable in labels/annotations |
| `parameters` | `spec` values after validation and normalization |
| operation ID | Operation record in the broker; not necessarily Kubernetes `resourceVersion` |
| provider resource ID | Custom resource UID/name or external resource ID outside the cluster |

The broker must store a stable mapping between platform scope, instance ID, CR namespace/name/UID, and provider resource reference. Do not rely solely on a CR name guessed from the instance ID, because Kubernetes names have character limits, are scoped by namespace, and can collide.

Example mapping:

~~~text
Platform: cf-prod
OSB instance_id: 2e3a...f91
Service: managed-postgresql
Plan: standard
Kubernetes namespace: broker-retail
Custom resource: databases/db-2e3af91
Custom resource UID: 8c7b...d21
Provider resource: cloud-db-88421
~~~

The values above are illustrative. In production, the broker should store the complete mapping in its database while attaching owner labels/annotations to the CR so reconciliation and cleanup can verify ownership.

### Do not use Kubernetes UID as the OSB instance_id

A Kubernetes UID is assigned by the API server to a specific object. When a CR is deleted and recreated, the UID changes. The OSB instance ID is used by the Platform to reference the service instance across its entire business lifecycle. The broker must keep the OSB ID stable and update the mapping to the new UID if an allowed recreation flow occurs.

`ResourceVersion` is not an operation ID either. `ResourceVersion` serves Kubernetes API concurrency and watch semantics; an operation ID serves Platform polling of OSB `last_operation`.

## 5. Provisioning Flow: Broker Creates Custom Resource, Operator Executes

A provisioning flow can proceed as follows:

1. Platform sends PUT provision with instance ID, service ID, plan ID, parameters, and context.
2. Spring Cloud broker authenticates the request, checks the plan, and verifies idempotency.
3. Broker creates an operation record and instance mapping in its database.
4. Broker creates a `Database` custom resource with desired state matching the plan/parameters.
5. Operator watches the CR, creates the database, or calls the provider.
6. Operator updates status/conditions and `observedGeneration`.
7. Broker worker observes CR status or receives an event.
8. Once target state is ready, broker marks the operation `succeeded`.
9. Cloud Controller/platform polling `last_operation` receives the final outcome.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Spring Cloud Broker
    participant DB as Broker DB
    participant K as Kubernetes API
    participant O as Database Operator
    participant D as Database Provider

    P->>B: PUT provision instance
    B->>DB: Save instance and operation
    B-->>P: 202 Accepted + operation ID
    B->>K: Create Database custom resource
    K-->>O: Watch event
    O->>K: Read desired spec
    O->>D: Create database
    D-->>O: Database ready
    O->>K: Update status Ready
    B->>K: Read CR status
    B->>DB: Mark operation succeeded
    P->>B: GET last_operation
    B->>DB: Read operation
    B-->>P: succeeded
~~~

The broker does not need to hold the HTTP request open throughout Operator reconciliation. The OSB operation and Kubernetes resource have independent lifecycles, yet must be linked through a durable mapping.

### Why is a separate operation database needed?

CR status reflects the state of the resource managed by the Operator. An OSB operation reflects a specific request from the Platform. One instance can undergo multiple operations: provision, update, then deprovision. Storing only a single phase in CR status is insufficient to trace individual requests, handle Platform retries, or return the right operation ID.

## 6. Update and Deprovision via an Operator

### Update

When the Platform sends PATCH update, the broker verifies updatability of the offering/plan and validity of the changes. The broker then updates the CR's `spec`. The Operator reconciles the new generation and updates status once the change completes.

The workflow must:

- Store the target plan and target parameters in the operation.
- Compare current spec against target state.
- Avoid overwriting fields managed by the Operator.
- Wait for `observedGeneration` matching the new spec.
- Check `Ready`/`Progressing`/`Degraded` conditions per contract.
- Handle partial update failures via retry, rollback, or forward recovery.

Do not treat a successful PATCH at the Kubernetes API as indicating the service update has finished. PATCH only means the API server accepted the change; the Operator may still be upgrading a StatefulSet, migrating schemas, or waiting on the provider.

### Deprovision

Upon receiving DELETE, the broker must verify the instance belongs to the right platform/tenant and then delete the CR or transition the spec to a deleting state per the Operator's design. The Operator can use finalizers to clean up external resources before the object is fully deleted.

Finalizers ensure cleanup can run when the database lives outside the cluster or credentials must be revoked. The broker should track cleanup outcomes and report OSB deprovision `succeeded` only once resources belonging to the instance are handled per policy.

If the CR disappears while the provider database still exists, the broker must not conclude deprovision succeeded solely based on an HTTP 404 from the Kubernetes API. Reconcile using provider resource IDs/owner metadata and clean up orphaned resources.

## 7. OSB Service Binding and Kubernetes ServiceBinding

This is the easiest place to get confused because both use the term "binding".

### OSB service binding

The OSB API defines create/delete binding endpoints attached to a service instance and binding ID. The broker grants access, generates credentials, or creates a mapping for a consumer. The Platform receives the credentials response per contract and manages the binding relationship.

An OSB binding can represent a database user, token, role, endpoint, or dedicated set of access permissions.

### Kubernetes ServiceBinding

Service Binding in the Kubernetes ecosystem is an API/controller aimed at linking a backing service with a workload. A `ServiceBinding` resource references a service and a workload. The controller locates binding data—typically stored in a Secret or provided per implementation conventions—and projects that data into the workload according to the Service Binding Specification.

An implementation can expose data as files in a binding directory and set the `SERVICE_BINDING_ROOT` environment variable so applications locate bindings. Exact schemas, API groups, conditions, and projection mechanics depend on the installed Service Binding Specification version and controller.

Kubernetes `ServiceBinding` does not automatically mean calling OSB PUT binding. It typically consumes pre-existing connection details and delivers them into the workload. An integration layer can call an OSB broker to create credentials first, then create Secret/`ServiceBinding` resources to distribute data to Pods.

### Direct comparison

| Aspect | OSB binding | Kubernetes ServiceBinding |
|---|---|---|
| Subject | Consumer binding to a service instance | Relationship between a workload and a backing service |
| Inputs | instance ID, binding ID, service/plan, and context | Service reference and workload reference |
| Primary task | Issue or revoke credentials/access permissions | Locate binding data and inject it into the workload |
| Result | OSB binding record and credentials | Files/environment/volume projection depending on implementation |
| Lifecycle owner | Broker and OSB platform | Service Binding controller and Kubernetes API |
| Does it provision services? | No; binding endpoint is separate from provision | No; usually consumes an already provisioned service |

## 8. Combining OSB Binding with Service Binding

An integration architecture can have the broker create credentials, a Secret store connection details, and the Service Binding controller inject data into workloads:

1. The database instance is provisioned and ready.
2. The workload declares it needs the database service.
3. An integration controller or automation calls OSB create binding using a stable binding ID.
4. The broker creates a dedicated database principal/token and saves the binding record.
5. The broker or integration layer stores credentials in a Kubernetes Secret in the target namespace.
6. Create a `ServiceBinding` resource referencing the service and workload.
7. The Service Binding controller checks references, reads binding data, and updates workload projections.
8. New Pods receive connection details following conventions supported by the application.
9. When `ServiceBinding` is deleted, the integration layer must execute OSB unbind if the goal is revoking credentials; deleting only the projection does not necessarily revoke permissions at the provider.

~~~mermaid
sequenceDiagram
    participant W as Workload owner
    participant I as Integration controller
    participant B as OSB Broker
    participant DB as Database
    participant K as Kubernetes API
    participant S as Service Binding controller
    participant Pod as Application Pod

    W->>I: Request binding for workload
    I->>B: PUT OSB service binding
    B->>DB: Create principal and grants
    DB-->>B: Credentials created
    B-->>I: Binding credentials
    I->>K: Store Secret and ServiceBinding resource
    K-->>S: Watch ServiceBinding
    S->>K: Read service Secret and workload
    S->>K: Project binding data into workload
    K-->>Pod: Updated environment/files
    Pod->>DB: Connect with binding credentials
~~~

This is an integration pattern; not every Service Binding controller calls the OSB API itself. If the implementation has no OSB adapter, a separate integration component must be responsible for creating/deleting OSB bindings and managing Secrets.

### Properly revoking bindings

When a workload no longer needs a service:

- Stop or update the workload so it no longer uses the credentials.
- Delete the `ServiceBinding` resource or binding projection per controller rules.
- Call OSB DELETE binding to revoke the principal/token/permissions at the provider.
- Verify the credentials are no longer valid.
- Delete the old Secret according to retention policy.

The order can vary depending on zero-downtime requirements and rotation capabilities. What matters is that deleting a `ServiceBinding` object does not automatically guarantee the database user or token has been revoked.

## 9. Secrets, Workloads, and the Service Binding Specification

Binding data can contain:

- host, port, and database name.
- username/password.
- URI or token.
- CA certificate or TLS settings.
- schema name, role, or other configuration details.

Never hardcode credentials in Deployment YAML or Git repositories. Sensitive data must be stored in a Kubernetes Secret or integrated secret manager, with proper RBAC and encryption at rest. A default Secret is not a complete encrypted vault merely because values are Base64-encoded.

The Service Binding controller needs permissions to read binding data sources and update workload projections within authorized scopes. Never grant `cluster-admin` solely to read Secrets. Separate namespaces, service accounts, and Roles/RoleBindings by tenant or workload boundary.

### Files and environment

The Service Binding Specification establishes a convention for applications to read binding data without depending on specific Secret names. An implementation can mount data as a directory tree and provide `SERVICE_BINDING_ROOT` pointing to the root directory.

Illustrative conceptual layout:

~~~text
/bindings/
  orders-db/
    type
    provider
    host
    port
    username
    password
    uri
~~~

This is an illustrative example; which files appear depends on the service data and implementation. Applications must handle missing fields, secret rotation, and errors when bindings are not ready yet. Do not assume every service provides all of `host`, `port`, `username`, and `password`.

Example workload reading the binding root:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: retail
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
          image: example/orders-api:1.0
          env:
            - name: SERVICE_BINDING_ROOT
              value: /bindings
~~~

This YAML snippet illustrates the conventional environment variable; mounting binding files and updating Pods is performed by the Service Binding controller according to the API/implementation in use.

## 10. Designing CRDs for Broker and Operator

If the broker uses an Operator to manage providers, design custom resources that accurately express desired state and ownership.

Example provision CR:

~~~yaml
apiVersion: broker.example.io/v1alpha1
kind: ManagedDatabase
metadata:
  name: db-2e3af91
  namespace: broker-retail
  labels:
    broker.example.io/instance-hash: 2e3af91
  annotations:
    broker.example.io/platform-id: cf-prod
    broker.example.io/osb-instance-id: 2e3a-example-f91
spec:
  plan: standard
  engine: postgresql
  storage: 50Gi
  backup:
    enabled: true
status:
  conditions:
    - type: Ready
      status: "False"
      reason: Provisioning
      message: Waiting for database provider
~~~

Do not store passwords in annotations or labels. Labels suit short, non-sensitive selector values; annotations store necessary non-sensitive metadata. Complete mappings and secret references belong in the database/secret store.

### Schema design

CRDs should:

- Use OpenAPI schema validation for `spec`.
- Constrain enums, min/max, and quantities.
- Define clear defaults.
- Separate broker-managed `spec` from Operator-managed `status`.
- Enable the `status` subresource.
- Have versioning and conversion strategies when the API evolves.
- Prevent users from arbitrarily modifying ownership or provider identity fields.

The broker updates only `spec` fields under its authority. The Operator updates only `status` and fields specified in the contract. If both write to the same object without ownership conventions, updates can overwrite one another.

### Owner references and finalizers

`OwnerReference` suits dependent resources within the same scope when Kubernetes garbage collection can manage them. Out-of-cluster resources or those needing business cleanup usually require finalizers and durably persisted state. Never use an owner reference as sole proof that a provider resource was reclaimed.

When deleting a custom resource, a finalizer can hold the object in `Terminating` until the Operator finishes cleanup. The broker must have timeouts, reconciliation, and alerts if a finalizer gets stuck.

## 11. Idempotency and Concurrency Between Broker and Operator

OSB requests can retry due to Platform timeouts. Kubernetes watch events can also be redelivered; a controller reconciling the same resource multiple times is normal behavior. Hence, both broker and Operator must be idempotent.

### Broker responsibilities

- Map the same platform scope + instance ID to the same logical service instance.
- Use unique constraints or locks to avoid creating two CRs for the same instance.
- Persist the operation and mapping before returning `202`.
- If a CR already exists, verify owner metadata and desired spec before treating a request as a retry.
- Do not create a new operation for the same request intent on retries.
- Reconcile provider outcomes if a timeout occurs after a side effect.

### Operator responsibilities

- Reconcile toward desired state, not based on how many events arrived.
- Use `resourceVersion`/optimistic concurrency when updating objects.
- Avoid creating duplicate dependent resources if reconcile runs again.
- Attach owner identity and labels to locate resources.
- Update conditions and `observedGeneration` consistently.
- Handle retryable finalizers/cleanup.

### Do not rely on event delivery for exactly-once guarantees

Kubernetes watches, queues, or event buses can redeliver notifications. The practical goal is safe at-least-once processing using idempotency, compare-and-set, and reconciliation. Never assume each OSB request or each event is processed strictly once.

## 12. Multi-Tenant Security

A broker can serve multiple Cloud Foundry foundations, Kubernetes namespaces, or tenants. Security boundaries must be preserved across OSB, CRDs, Secrets, and workloads.

- Authenticate Platforms calling the broker using the configured broker registration mechanism.
- Determine platform scope from the authenticated caller; never trust arbitrary namespaces supplied in requests.
- Map tenants to namespaces via server-side policies.
- Grant the broker service account CRUD permissions only on required CRDs in authorized namespaces.
- Grant the Operator properly scoped permissions to manage provider resources.
- Allow the Service Binding controller to read only binding data and modify workloads allowed by policy.
- Secrets must have clear owners/namespaces, restricted RBAC, and encryption at rest.
- Never log Secret objects or credentials responses.
- Use NetworkPolicies, egress controls, and workload identity where appropriate.
- Verify owner metadata before updating or deleting CRs.

Never allow an OSB binding in namespace A to reference a Secret in namespace B merely by changing a name in a custom resource. Cross-namespace references must be strictly controlled by controllers and policies.

## 13. When to Use OSB, Operator, or Service Binding?

| Need | Suitable mechanism | Reason |
|---|---|---|
| Cloud Foundry needs a marketplace and plans | OSB API broker | Cloud Controller integrates directly with the OSB contract |
| Managing databases/queues on Kubernetes via desired state | Operator | CRDs and reconciliation fit resource lifecycles |
| Delivering backing service credentials into Pods | Service Binding | Standardizes how workloads receive binding data |
| One broker must serve both Cloud Foundry and Kubernetes | OSB API + Kubernetes/Operator adapter | OSB serves as the platform contract; Operator executes resources |
| Kubernetes workload needs an externally provisioned service | Service Binding + Secret/integration | The service does not need Pods inside the cluster |
| Just need an internal Service pointing to Pods | Kubernetes Service | That is discovery/networking, not a service broker |

### Recommended combined architecture

With Spring Cloud Service Broker, a design can be layered:

1. OSB API layer: provides catalog, provision, update, deprovision, bind, and unbind.
2. Application/domain layer: manages instances, plans, bindings, operations, idempotency, and tenant scopes.
3. Kubernetes adapter: creates/reads/updates/deletes custom resources via the Kubernetes API.
4. Operator: performs reconciliation and controls provider resources.
5. Binding integration: creates Secrets and `ServiceBinding` resources or calls the corresponding controller to distribute credentials.
6. Secret manager: manages secret material, rotation, and auditing.

Cloud Foundry can continue calling the OSB broker without knowing the broker uses a Kubernetes Operator behind the scenes. Kubernetes workloads can use Service Binding to receive credentials without understanding OSB endpoints. The broker and integration controller bridge the two contracts.

## 14. Integrating with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions to implement the OSB API. Kubernetes integration should sit behind application services—never place a Kubernetes client directly inside HTTP controllers.

A reference package layout:

~~~text
service-broker/
  osb/
    CatalogService
    ServiceInstanceService
    ServiceInstanceBindingService
  application/
    ProvisioningService
    UpdatingService
    DeprovisioningService
    BindingService
    OperationCoordinator
  domain/
    ServiceInstance
    ServiceBinding
    ServiceOperation
    PlanDefinition
  persistence/
    InstanceRepository
    BindingRepository
    OperationRepository
  kubernetes/
    CustomResourceGateway
    OperatorStatusReader
    SecretBindingGateway
  provider/
    DatabaseProviderAdapter
~~~

### Provision service

Pseudocode:

~~~java
ProvisionResult provision(ProvisionCommand command) {
    var instance = instanceRepository.find(
            command.platformId(), command.instanceId());

    if (instance != null) {
        return idempotencyService.resolveProvisionRetry(
                instance, command);
    }

    var operation = operationService.accept(command);
    var resourceName = resourceNameFactory.forInstance(
            command.platformId(), command.instanceId());

    customResourceGateway.createManagedDatabase(
            command.namespace(),
            resourceName,
            command.plan(),
            command.parameters(),
            operation.id());

    return ProvisionResult.accepted(operation.id());
}
~~~

This is pseudocode illustrating responsibilities, not exact API signatures of Spring Cloud Open Service Broker or the Kubernetes Java client. Real transactions must ensure operations, instance mappings, and CR creation intent are stored consistently; a transactional outbox can prevent lost work between the database and Kubernetes API.

### Tracking Operator status

~~~java
void reconcileOperation(ServiceOperation operation) {
    var resource = customResourceGateway.get(
            operation.namespace(), operation.resourceName());

    if (resource == null) {
        operationService.markForReconciliation(operation.id());
        return;
    }

    if (!resource.belongsTo(operation.platformId(),
            operation.instanceId())) {
        operationService.markFailed(
                operation.id(), "Resource ownership mismatch");
        return;
    }

    var status = operatorStatusReader.read(resource);
    if (status.observedGeneration() < resource.generation()) {
        operationService.keepInProgress(operation.id());
        return;
    }

    if (status.ready()) {
        operationService.markSucceeded(operation.id());
    } else if (status.terminalFailure()) {
        operationService.markFailed(
                operation.id(), status.safeDescription());
    } else {
        operationService.keepInProgress(operation.id());
    }
}
~~~

Workers must validate operation versions/fencing tokens and owner metadata before recording results. Do not transition an operation to `succeeded` merely because the custom resource was created or PATCH succeeded.

### Binding service

The binding flow can:

- Create an OSB binding record with the binding ID.
- Ask the provider/operator to issue a principal or token.
- Store secret material in the secret manager.
- Create a Kubernetes Secret in the workload's namespace or a controlled binding namespace.
- Create a `ServiceBinding` resource if the controller is installed and the schema matches.
- Return credentials in the OSB response for Cloud Foundry callers if this is an OSB binding.

Not every binding needs a `ServiceBinding` resource. If the consumer is a Cloud Foundry application, Cloud Controller manages bindings per the OSB contract. If the consumer is a Kubernetes workload, a Service Binding controller can help project data into Pods.

## 15. Integration Testing

Tests must cover all three layers and ownership boundaries.

| Test case | Expected result |
|---|---|
| Broker catalog | Returns stable offerings/plans, independent of CRD names |
| Duplicate provision request | Only one logical instance and one broker-owned CR |
| Operator has not reconciled yet | OSB operation remains `in progress` |
| Stale `observedGeneration` | Broker does not report update `succeeded` yet |
| Operator `Ready` condition | Operation completes after verifying target state |
| Operator terminal failure | OSB `last_operation` returns `failed` with safe description |
| Broker restarts after creating CR | Worker locates CR via mapping/owner metadata |
| CR deleted accidentally | Broker reconciles or errors per policy without blindly creating duplicates |
| CR ownership mismatch | Never updates/deletes resources belonging to another tenant |
| Deprovision with finalizer | Broker waits for cleanup and handles timeouts/stuck finalizers |
| Secret created | Secret resides in right namespace and is readable only by required principals |
| `ServiceBinding` projection | Workload receives binding data per controller conventions |
| `ServiceBinding` deleted | Projection removed; OSB unbind called if credentials must be revoked |
| Secret rotation | Workload receives new data per policy and old credentials are revoked |
| Namespace isolation | Another tenant's workload cannot read the Secret |
| Operator events redelivered | Reconciliation does not create duplicate resources |

### Failure injection testing

Simulate scenarios:

- Broker times out after the Kubernetes API accepted CR creation.
- Operator crashes after the provider created the database but before updating status.
- Kubernetes API returns `409` `resourceVersion` conflict.
- Finalizer cleanup hits a provider timeout.
- Secret was created but the `ServiceBinding` resource has not been committed yet.
- Workload rollout fails after binding data changes.

After each scenario, verify the broker and Operator reconcile to the final state without duplicating resources, exposing credentials, or reporting `succeeded` while the workload/provider is not ready.

## 16. Common Design Mistakes

### Treating an Operator as an OSB broker

An Operator typically manages domain custom resources. It does not natively provide a catalog, plans, service access, or OSB endpoints. If the platform requires OSB, a broker or adapter implementing that contract is needed.

### Treating ServiceBinding as provisioning

`ServiceBinding` connects a workload to binding data. It does not by default create databases or grant permissions at the provider. Provisioning and binding must be handled by the corresponding broker/provider workflows.

### Treating a Kubernetes Service as an OSB service

A Kubernetes `Service` provides a network endpoint for Pods. An OSB service is a catalog offering; a service instance may be a managed database outside the cluster with no Kubernetes `Service` object.

### Marking succeeded immediately upon CR creation

The Kubernetes API accepting an object only confirms desired state was written. The Operator may not have created actual resources yet. Wait for status/conditions and `observedGeneration`.

### Using CR status as the operation repository

A single CR can undergo multiple OSB operations. Relying solely on one `phase` field fails to capture full request history, operation IDs, and retry identities.

### Deleting Secrets while forgetting to revoke provider credentials

The workload no longer sees the Secret, yet old credentials may still connect. Unbind must revoke permissions at the provider and verify the result.

### Granting overly broad cluster-wide permissions

The broker or binding controller could read another tenant's Secrets. Design namespace boundaries, RBAC, and reference policies from the beginning.

## 17. Implementation Checklist

- [ ] Define the OSB API as the platform-facing contract and Operators as implementation-facing.
- [ ] Keep catalog service/plan IDs stable and independent of CRD names/versions.
- [ ] Durably persist mappings from platform scope + instance ID to CR namespace/name/UID.
- [ ] CRD schemas include validation, a status subresource, and versioning.
- [ ] Broker does not overwrite status managed by the Operator.
- [ ] Operations are persisted before returning `202` and can be recovered.
- [ ] Broker reports `succeeded` only when `observedGeneration`/conditions confirm target state.
- [ ] Operator reconciliation is idempotent and handles duplicate events safely.
- [ ] Update/deprovision enforce concurrency, finalizers, and cleanup policies.
- [ ] OSB binding and Kubernetes `ServiceBinding` are modeled separately.
- [ ] Binding data is stored in Secrets/secret managers with least-privilege RBAC.
- [ ] `ServiceBinding` projection is not mistaken for credential revocation.
- [ ] Unbind revokes principals/tokens at the provider and verifies effectiveness.
- [ ] Tenant namespaces, owner metadata, and cross-namespace references are enforced.
- [ ] Tests cover restarts, timeouts, duplicate events, stale generations, and secret rotation.
- [ ] Logs, status messages, and metrics never leak secrets.

## Conclusion

OSB API, Kubernetes Operators, and Service Binding address three distinct layers. OSB provides the marketplace and service instance/binding lifecycle contract for platforms; Operators manage desired resource state via CRDs and reconciliation; Service Binding standardizes how workloads receive connection details for backing services. A Spring Cloud Service Broker can expose OSB externally, create custom resources for an Operator to execute provision/update/deprovision, and coordinate Secrets and `ServiceBinding` resources to deliver connection data to Kubernetes workloads. By keeping operation IDs, instance IDs, CR identities, and binding identities separate—and properly managing ownership, status, finalizers, and Secrets—an architecture can serve both Cloud Foundry and Kubernetes without blurring responsibilities across ecosystems.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
- [Kubernetes Documentation — Operator pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Kubernetes Documentation — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes Documentation — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Service Binding Specification](https://servicebinding.io/)
