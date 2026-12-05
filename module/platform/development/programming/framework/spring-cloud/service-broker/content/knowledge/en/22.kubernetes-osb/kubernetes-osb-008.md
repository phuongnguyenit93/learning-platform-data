# Retired Service Catalog and Limits When Operating Legacy Systems

## Goal and Context

Kubernetes Service Catalog previously provided an API layer for applications and operators in Kubernetes to consume external services through the Open Service Broker API (OSB API). Users could register brokers, inspect service offerings and plans, create service instances, bind workloads to receive credentials, and revoke bindings or instances using Kubernetes objects.

The legacy Kubernetes Service Catalog project is now legacy technology and is no longer actively developed as a modern platform component. This introduces risks when operating on newer Kubernetes versions: compatibility, security patches, dependencies, API aggregation, and community support may no longer meet production requirements.

Two concepts must be clearly distinguished:

- **Kubernetes Service Catalog:** a project integrating Kubernetes with brokers via the OSB API, now no longer actively maintained.
- **Open Service Broker API:** an HTTP protocol standardizing how platforms interact with service brokers. The fact that Kubernetes Service Catalog is unmaintained does not mean the OSB API is automatically retired or that all OSB-based brokers must stop operating.

This lesson helps evaluate legacy systems, understand Service Catalog's architecture and limitations, operate temporarily in a controlled manner, and select appropriate alternatives such as Crossplane, the Service Binding Specification, or dedicated Kubernetes Operators.

After this lesson, you will be able to:

- Identify the components and objects of legacy Kubernetes Service Catalog.
- Describe the flow of broker registration, catalog sync, provisioning, and binding.
- Assess compatibility, security, and operational risks when continuing to run legacy systems.
- Inventory and protect instances, bindings, secrets, and backend resources before migration.
- Distinguish provisioning functionality from workload binding functionality.
- Choose alternatives without assuming newer technologies are directly compatible with the OSB API.
- Plan a controlled migration and avoid accidentally deleting resources currently in use.

## 1. Scope of Kubernetes Service Catalog

Kubernetes Service Catalog is a Kubernetes extension project for consuming services provided by a service broker. It maps the OSB API model into Kubernetes objects and controller workflows.

A legacy Service Catalog system typically includes:

- An extension API server providing Service Catalog APIs to Kubernetes.
- A controller manager watching objects and orchestrating lifecycle operations.
- Service brokers registered with URLs and credentials.
- Objects describing brokers, service classes, and plans.
- Service instances and service bindings representing provisioned resources and issued credentials.
- CLI tools such as `svcat` formerly used to interact with these objects.

Service Catalog is not a default part of Kubernetes core. Installing it adds separate API and controller components to the cluster. Therefore, its lifecycle also depends on installation method, Kubernetes version, API extension version, and accompanying components.

### 1.1. Distinguishing Service Catalog from a catalog in the OSB API

The OSB API defines the broker's catalog endpoint. The broker returns the list of service offerings and plans it supports.

Kubernetes Service Catalog consumes that catalog and represents the matching entries as Kubernetes resources so users can select them and create instances.

High-level flow:

~~~mermaid
flowchart TD
    U[Developer / Operator] --> K[Kubernetes API]
    K --> SC[Service Catalog API]
    SC --> C[Service Catalog Controller]
    C --> B[Open Service Broker API]
    B --> CAT[Service offerings and plans]
    C --> I[ServiceInstance]
    C --> BD[ServiceBinding]
    B --> R[External resources]
    BD --> S[Kubernetes Secret]
    W[Workload] --> S
~~~

A catalog in the OSB API is the contract published by a broker. Kubernetes Service Catalog is a legacy integration layer that uses that catalog to manage resources inside the cluster. Do not use these two terms as if they were the same product.

## 2. Architecture and Objects of Legacy Service Catalog

Service Catalog translates broker concepts into resources that the Kubernetes API can store and controllers can reconcile.

Common objects:

| Object | Role |
|---|---|
| `ServiceBroker` | Registers a broker at namespace scope according to the Service Catalog version's model |
| `ClusterServiceBroker` | Registers a broker at cluster scope |
| `ServiceClass` / `ClusterServiceClass` | Represents a service offering synced from the catalog |
| `ServicePlan` / `ClusterServicePlan` | Represents a plan belonging to a service class |
| `ServiceInstance` | Requests creating and managing a service instance |
| `ServiceBinding` | Requests issuing credentials or access permissions for a workload |

Exact names and scopes may vary by installed version. Inspect the actual API resources of the legacy cluster before writing automation or migration scripts.

### 2.1. ServiceBroker and ClusterServiceBroker

`ServiceBroker` registers a broker scoped to a namespace according to the system's model. `ClusterServiceBroker` publishes a broker cluster-wide and can make its offerings visible to multiple namespaces per policy.

Broker registrations typically store:

- The OSB API URL.
- Credentials for the controller to authenticate when calling the broker.
- Catalog sync status.
- Scope information and access configuration.

Cluster-scoped brokers expand the trust boundary. If the broker can provision resources in a shared cloud account, cluster-wide registration can affect multiple tenants. Restrict RBAC, network access, and backend permissions to least privilege.

### 2.2. ServiceClass and ServicePlan

The controller reads the broker's catalog and creates objects representing services and plans. Users select a class and plan to create a `ServiceInstance`.

Service and plan identifiers have long-term significance. Do not generate new IDs for the same offering on every broker deployment. If IDs change, existing instances may lose their clear linkage to the new catalog.

### 2.3. ServiceInstance and ServiceBinding

`ServiceInstance` represents a service resource requested through a broker, such as a database or message queue. The controller orchestrates provisioning and tracks state.

`ServiceBinding` represents the relationship between an instance and a consumer. Once the broker completes the bind, credentials or binding data can be stored in a Kubernetes Secret for workload consumption.

Do not equate `ServiceBinding` with a Secret. A Secret stores sensitive data for workloads; a binding is also a lifecycle object telling the controller and broker which permissions must be created or revoked.

## 3. Operational Flow of the Legacy System

A typical flow consists of registering the broker, syncing the catalog, creating an instance, and creating a binding.

~~~mermaid
sequenceDiagram
    participant U as Operator
    participant K as Kubernetes API
    participant C as Service Catalog Controller
    participant B as OSB Broker
    participant P as Provider Backend
    participant S as Kubernetes Secret
    U->>K: Create ServiceBroker
    K->>C: Notify new object
    C->>B: GET /v2/catalog
    B-->>C: Services and plans
    C->>K: Update ServiceClass / ServicePlan
    U->>K: Create ServiceInstance
    K->>C: Reconcile instance
    C->>B: PUT provision
    B->>P: Create resources
    P-->>B: Resource result
    B-->>C: Provision response
    U->>K: Create ServiceBinding
    K->>C: Reconcile binding
    C->>B: PUT bind
    B-->>C: Credentials
    C->>S: Store binding data
~~~

### 3.1. Broker registration and catalog sync

The operator creates a broker object containing the endpoint and authentication details. The controller reads the configuration, calls the broker's catalog endpoint, and syncs services and plans.

If the broker is unreachable, credentials are invalid, or the catalog is malformed, the broker status may become unready. In that case, users should not continue creating instances based on an old catalog without confirming whether that catalog is still valid.

### 3.2. Provisioning a service instance

The user creates a `ServiceInstance` referencing a service class and plan. The controller calls the broker's provision endpoint with an instance ID and parameters.

If the broker supports asynchronous provisioning and the request is accepted asynchronously, the controller tracks the operation via the `last_operation` endpoint. Kubernetes status must reflect the outcome returned by the broker, not merely that the API object was created.

### 3.3. Binding a workload

The user creates a `ServiceBinding` referencing a `ServiceInstance` and consumer. The controller calls the broker's bind endpoint. On success, credentials or binding data are saved as a Secret for the workload to mount or read via the configured mechanism.

When the binding is deleted, the controller asks the broker to unbind. The broker must revoke backend permissions for that specific binding. Deleting the Secret in Kubernetes does not automatically invalidate credentials that the workload has already read.

### 3.4. Deprovisioning an instance

When a `ServiceInstance` is no longer needed, the controller asks the broker to deprovision. Deleting the Kubernetes object and reclaiming backend resources are two related but non-identical steps. Confirm deprovision completed or have retry workflows before deleting orchestration data needed for cleanup.

## 4. Why Legacy Service Catalog Became Legacy Technology

The Kubernetes Service Catalog project ceased active development and is no longer the default choice for modern Kubernetes architectures. When a project deeply integrated with the Kubernetes API stops being maintained, operational costs rise over time.

Common limitations:

1. **Kubernetes compatibility:** API aggregation, dependencies, and older controllers may be incompatible with newer Kubernetes versions or current security policies.
2. **Security patches:** receiving patches for the API server, controller, and dependencies is no longer guaranteed like an actively developed project.
3. **Operational overhead:** the cluster must maintain an additional API service, controller manager, RBAC, certificates, monitoring, and separate upgrade procedures.
4. **Reliance on legacy controllers:** reconcile bugs or controller downtime can leave instances and bindings stuck in intermediate states.
5. **Extensibility and observability:** status tracking, events, retries, and troubleshooting mechanisms may not fit modern operational standards.
6. **Security boundaries:** cluster-scoped brokers may hold credentials and privileges to create resources outside the cluster; misconfiguration can impact multiple tenants.
7. **Difficulty integrating modern Kubernetes models:** newer workloads and operators typically use dedicated CRDs, controllers, and binding mechanisms instead of the legacy Service Catalog API.

Do not interpret an unmaintained project as meaning every cluster running it will immediately stop working. A legacy system can continue operating in a compatible environment. The risk lies in handling new bugs, patching vulnerabilities, upgrading Kubernetes, and maintaining long-term integrations.

## 5. Limits When Operating Legacy Systems

### 5.1. API aggregation and dependencies

Service Catalog is installed as an API extension, not merely an application library. When the extension API server is unavailable, Kubernetes API discovery or operations on Service Catalog resources can be disrupted.

Before upgrading a cluster, identify:

- Which `APIService` or API registrations were installed by Service Catalog.
- Which API group versions and resources are actively used.
- Which namespaces run the controller manager and extension API server.
- Related certificates, service accounts, and RBAC.
- Dependencies such as storage, webhooks, or auxiliary components required by the installation.

Do not delete legacy `APIService` objects or deployments just because they are not part of Kubernetes core. Workloads may still depend on that API.

### 5.2. Controller lifecycle and stuck states

The controller operates via reconciliation: reading desired state from the Kubernetes API, comparing against known state, and calling the broker to drive the system to the right state.

If the controller stops or a broker request fails, objects can get stuck in provisioning, binding, or deprovisioning states. When the controller restarts, recovery depends on persisted state, retry logic, and broker idempotency.

For legacy systems, establish manual inspection procedures:

- Which objects have been waiting too long?
- Does the broker have a corresponding operation?
- Was the backend resource actually created?
- Does the binding Secret exist and remain valid?
- Are there orphaned resources or unrevoked credentials?

Do not manually edit object status to make the interface look complete without verifying the backend.

### 5.3. Secret management and credential lifecycle

Binding credentials are usually sensitive. Secrets can be copied into Pods or deployment systems. Deleting a Secret does not revoke credentials already read and held in memory by a consumer.

When unbinding:

1. Identify the backend principal tied to the binding.
2. Ask the broker to revoke credentials or grants.
3. Confirm old permissions are no longer valid.
4. Clean up the Secret and associated metadata.
5. Record an audit entry and handle remaining cleanup.

If only the Secret is deleted, old workloads can continue connecting with still-valid credentials. This is a severe security risk when operating legacy Service Catalog.

### 5.4. Cluster and namespace scope

Namespaced `ServiceBroker` and cluster-scoped `ClusterServiceBroker` have different permission boundaries. Registering a broker at cluster scope makes sharing offerings convenient, yet increases blast radius if broker credentials or backend permissions are compromised.

Verify:

- Who is allowed to create or modify broker registrations?
- Which namespaces are allowed to create instances?
- In which namespaces are binding Secrets created?
- In which namespaces does the controller have permission to read Secrets?
- Are backend credentials isolated per tenant or shared?
- Are policies in place preventing unauthorized namespaces from accessing offerings?

Do not infer from an object residing in a namespace that the backend resource is isolated per namespace.

## 6. Risks When Upgrading Kubernetes

Before upgrading Kubernetes, evaluate Service Catalog separately instead of assuming it is a built-in component that stays compatible automatically.

Evaluation steps:

1. Identify the exact Service Catalog version and running images.
2. Review API groups, `APIService` objects, admission webhooks, and dependencies.
3. Check compatibility with the target Kubernetes version.
4. Check for deprecated or removed APIs.
5. Test upgrading on a staging cluster containing sample data and resources.
6. Verify the controller can reconcile `ServiceBroker`, `ServiceInstance`, and `ServiceBinding`.
7. Test provision, bind, unbind, and deprovision end-to-end.
8. Confirm rollbacks can restore the API extension and persisted state.

If no release supports the target Kubernetes version, do not assume changing an image tag will fix it. Plan to migrate off Service Catalog before or alongside the cluster upgrade.

## 7. Controlled Interim Operation

A legacy system sometimes cannot be replaced immediately because many service instances are running or applications depend on active bindings. You can continue operating during a transition period if risks are explicitly controlled.

### 7.1. Freeze unnecessary changes

- Avoid adding new brokers or service plans.
- Avoid changing service IDs and plan IDs.
- Avoid upgrading the controller without a verified compatible release.
- Keep the catalog and broker endpoints stable.
- Allow only authorized operators to modify configuration.

### 7.2. Protect the broker connection path

- Use TLS with valid certificates.
- Restrict network paths from the controller to the broker.
- Rotate broker credentials using a tested procedure.
- Limit backend service account permissions.
- Keep credentials out of manifests and logs.
- Monitor for anomalous catalog, provision, bind, and delete requests.

### 7.3. Monitor state and reconcile against the backend

Maintain a periodic inventory comparing:

- `ServiceInstance` objects in Kubernetes.
- `ServiceBinding` objects and Secrets.
- Operation records at the broker.
- External resource references at the backend.
- Actual principals and access permissions.

Reconciliation detects cases where an instance was deleted in Kubernetes while cloud resources still exist, a binding object is gone while a backend user remains active, or a Secret is missing while credentials were never revoked.

### 7.4. Back up before any change

Backups should include:

- Service Catalog Kubernetes API objects.
- Secrets and sensitive data using appropriate encryption.
- Broker database and operation records.
- Broker registration and controller configuration.
- External resource identifiers and metadata required for recovery.

A backup containing only YAML is insufficient if it lacks secrets, database state, or mappings to backend resources. Test restore capability in a staging environment.

## 8. Alternatives

No single replacement fits every system. Choose technologies based on whether your system needs resource provisioning, workload binding, lifecycle management, or simply credential distribution.

| Approach | Primary role | Best fit when |
|---|---|---|
| Crossplane | Manages out-of-cluster infrastructure resources via Kubernetes API, providers, and compositions | You want declarative infrastructure management and reconciliation |
| Service Binding Specification for Kubernetes | Standardizes how bindings between workloads and services are described | Services are already managed by another controller/operator and you need to deliver connection info to workloads |
| Dedicated Kubernetes Operator | Manages the lifecycle of a specific service type via CRDs and controllers | The service has a distinct domain model requiring deep state and reconciliation |
| Controller calling OSB broker directly | Creates a custom Kubernetes integration layer for existing brokers | You want to keep the OSB API without depending on legacy Service Catalog |
| External Secrets Operator or secret manager integration | Syncs secrets into Kubernetes | You only need secret distribution and rotation, not service provisioning |

### 8.1. Crossplane

Crossplane extends Kubernetes to manage external resources through providers and managed resource objects. Users declare desired state; controllers reconcile the corresponding cloud or service resources.

Advantages:

- Declarative model closely aligned with how Kubernetes manages workloads.
- Provides providers and compositions to standardize many resource types.
- Exposes status, conditions, and dependency relationships in the API.
- Supports building custom platform APIs via compositions.

Limits to understand:

- Crossplane is not a direct drop-in replacement for Kubernetes Service Catalog.
- Crossplane does not automatically turn an OSB broker into a provider.
- You must verify whether a provider supports your backend or build a custom provider.
- Ownership models, importing existing resources, secrets, and deletion policies must be designed.

If you want to keep an existing OSB broker, you can build an appropriate provider or adapter to call the broker, but that is integration engineering requiring design and testing—not an out-of-the-box feature for arbitrary brokers.

### 8.2. Service Binding Specification for Kubernetes

The Service Binding Specification focuses on connecting connection details from a service to a workload. It enables workloads to receive binding data through a convention supported by controllers or runtimes.

Distinguish clearly:

- Provisioning creates or manages service instances.
- Binding establishes the relationship and connection info between a service and a workload.
- The Service Binding Specification describes how binding data reaches workloads; the specification itself is not a provisioning system for databases, queues, or cloud resources.

Therefore, Service Binding can be paired with Crossplane, operators, or another controller responsible for creating services. Using Service Binding does not automatically replace the provision/deprovision endpoints of the OSB API.

### 8.3. Dedicated Kubernetes Operator

An operator can provide custom CRDs such as `ManagedDatabase`, `ManagedQueue`, or `ManagedCache`. The controller watches the spec, calls provider APIs, updates status, and reconciles drift.

Illustrative organization-defined CRD example:

~~~yaml
apiVersion: platform.example.io/v1alpha1
kind: ManagedDatabase
metadata:
  name: orders-db
  namespace: orders
spec:
  engine: postgresql
  plan: standard
  storageGB: 100
  backup:
    enabled: true
status:
  conditions:
    - type: Ready
      status: "False"
      reason: Provisioning
~~~

This is an illustrative API, not a built-in Kubernetes resource. A well-designed operator must clearly define:

- Spec schema and validation.
- Conditions and observed generation in status.
- Permissions the controller is allowed to use.
- Reconciliation, retries, and idempotency.
- Finalizers and deletion policies.
- How credentials are issued, rotated, and revoked.
- Importing or adopting pre-existing resources.

### 8.4. Controller calling an OSB broker directly

If an organization operates multiple stable OSB brokers, you can build a small Kubernetes controller mapping custom resources to the OSB API. This preserves existing brokers and backend adapters without relying on the legacy Service Catalog API.

The controller must handle:

- Authentication and TLS when calling the broker.
- Resource identity and tenant mapping.
- Provision, update, bind, unbind, and deprovision.
- Polling `last_operation` for async operations supported by OSB.
- Retries, backoff, idempotency, and reconciliation.
- Storing operation tokens, external resource references, and state.
- Secret management and credential revocation.

Never build a controller that only fires HTTP requests without persisting state. The controller must survive restarts, duplicate events, and backend timeouts just like any distributed orchestration system.

## 9. Choosing an Alternative Based on Needs

Start by identifying what the system actually needs:

| Need | Suitable direction to evaluate |
|---|---|
| Managing cloud databases, networks, storage via a declarative API | Crossplane or a dedicated operator/provider |
| Delivering credentials to workloads from existing services | Service Binding Specification paired with a secret manager/controller |
| Managing a specific database product in Kubernetes | Vendor operator or organization-built operator |
| Keeping existing OSB brokers and integrating with Kubernetes | Custom OSB controller/adapter |
| Broker primarily serves Cloud Foundry | Continue using OSB API with Cloud Foundry; keep legacy Service Catalog out of the path |
| Only syncing secrets from an external system | External Secrets Operator or secret manager integration |

These approaches can be combined. For example, Crossplane manages the database, Service Binding delivers connection details to workloads, and a secret manager governs credential lifecycles. You do not need to force one technology to perform every function.

## 10. Planning a Migration Off Legacy Service Catalog

Migration must preserve backend state and access permissions. Never start by uninstalling the controller or deleting the API extension.

### Step 1: Inventory

List all:

- `ServiceBroker` and `ClusterServiceBroker` objects.
- `ServiceClass`, `ServicePlan`, and catalog IDs.
- `ServiceInstance` objects, namespaces, and tenant owners.
- `ServiceBinding` objects and consumer workloads.
- Associated Secrets and backend permissions.
- Broker URLs, credentials, and API versions.
- In-flight operations and actual backend resources.

### Step 2: Establish the source of truth

Reconcile Kubernetes objects against the broker database and backend providers. An object showing `READY` is not enough to prove the resource still exists and credentials remain valid.

Record external resource IDs, backend owner tags, plans, parameters, and binding principals. Resolve orphaned objects or inconsistent states before migrating.

### Step 3: Design the target model

Choose Crossplane, Service Binding, a custom operator, or an OSB adapter based on requirements. Define resource identity, tenant boundaries, lifecycle, status conditions, secret delivery, and deletion policies.

Maintain an explicit mapping from old IDs to new resources. Avoid creating a new backend resource simply because the Kubernetes object name changed.

### Step 4: Test import/adoption

In a staging environment:

- Create target resources referencing existing backend resources.
- Verify the controller recognizes the resources without duplicate provisioning.
- Verify owner, plan, parameters, and status.
- Test bindings and workload access.
- Test deletion policies to ensure resources are not accidentally deleted.

Not every provider or operator supports import/adoption. If unsupported, design a separate ownership-transfer or data migration workflow.

### Step 5: Cut over in batches

Migrate one service group or namespace at a time. For each group:

1. Pause new lifecycle changes during an agreed cutover window.
2. Reconcile instance and binding state.
3. Transfer control to the new controller.
4. Verify workloads continue accessing services with valid credentials.
5. Test update, unbind, and deprovision on test resources.
6. Monitor drift, retries, and errors during a stabilization period.

Never let two controllers simultaneously own and reconcile the same backend resource without an explicit ownership handoff mechanism.

### Step 6: Retire and remove legacy components

Only after confirming no resources remain managed by Service Catalog:

- Clean up old broker registrations.
- Revoke unused credentials.
- Take a final backup.
- Remove the controller and API extension following the installed version's instructions.
- Verify API discovery and confirm workloads have no remaining dependencies.
- Monitor backend resources and secrets after removal.

Deleting the Service Catalog API before migration finishes can strip operators of visibility or control over remaining instances.

## 11. Security While Maintaining or Migrating Systems

Legacy Service Catalog may store broker credentials, binding metadata, and Secrets in the cluster. Audit the entire path of sensitive data.

Principles:

- Restrict RBAC for broker registrations and service instances.
- Restrict Secret read permissions in unrelated namespaces.
- Use TLS between the controller and broker.
- Rotate broker credentials if compromise is suspected or management is lost.
- Revoke backend principals when bindings are revoked.
- Never copy plaintext secrets through logs, manifests, or migration files.
- Bind backend resources to verified tenants and owners.
- Check finalizers and deletion policies before deleting objects.
- Audit changes to brokers, plans, instances, and bindings.

When migrating bindings, avoid merely copying old Secrets to a new namespace or controller and calling migration complete. Verify backend principals, actual permissions, credential expirations, and rotation/revocation capability.

## 12. Testing Legacy Systems and Replacement Solutions

Test suites should cover both the Kubernetes API and backend services.

| Scenario | Expected outcome |
|---|---|
| Controller cannot reach broker | Object is not falsely marked Ready; error state and retries recorded |
| Catalog unexpectedly changes IDs | Mismatch detected; no duplicate offerings created automatically |
| Provision times out after backend created resource | Reconcile/lookup occurs before retrying |
| `ServiceInstance` deleted while backend still exists | Orphan detected and deletion policy enforced |
| Binding deleted | Backend credentials revoked before completion |
| Secret deleted while old credentials remain valid | Detected and backend principal revoked |
| Controller restarts during active operation | Recovers from durable state |
| Two controllers process the same resource | Ownership/lease prevents duplicate side effects |
| Migration adopts existing resource | No new resource provisioned |
| API extension removed | Workloads and target controllers have no legacy API dependencies |

For replacement solutions, additionally test:

- Schema validation and status conditions.
- Reconciliation after drift.
- RBAC and namespace isolation.
- Secret rotation.
- Import/adoption and deletion policies.
- Controller upgrades/rollbacks.
- Resilience when provider APIs or brokers are temporarily unavailable.

## 13. Common Mistakes When Continuing with Legacy Service Catalog

- **Treating Service Catalog as a core Kubernetes component:** leads to upgrading clusters without checking the API extension.
- **Confusing the legacy project with the OSB API:** retiring Service Catalog does not require abandoning all OSB brokers.
- **Removing the controller before inventorying:** loses management over active instances and bindings.
- **Backing up only YAML:** misses Secrets, the broker database, and backend references.
- **Trusting `Ready` status blindly:** fails to verify actual provider state.
- **Deleting Secrets instead of revoking:** old credentials can still access the backend.
- **Using `ClusterServiceBroker` without tight RBAC:** overextends the trust boundary.
- **Letting two controllers own the same resource:** triggers competing provisions, updates, or deletes.
- **Choosing Crossplane as a drop-in replacement:** overlooks differences in APIs, providers, ownership, and migration.
- **Using Service Binding to replace provisioning:** confuses binding data distribution with service creation.
- **Skipping import/adoption tests:** risks creating duplicate resources or deleting existing ones accidentally.

## 14. Assessment and Transition Workflow

When taking over a cluster running Kubernetes Service Catalog, proceed in order:

1. Identify the running Service Catalog version, API group, `APIService`, and controller.
2. Inventory broker registrations, classes, plans, instances, bindings, and Secrets.
3. Reconcile objects against the operation database and backend resources.
4. Identify which workloads still depend on active bindings.
5. Evaluate compatibility, security patches, and Kubernetes upgrade feasibility.
6. Select a target solution based on provisioning, binding, and secret delivery needs.
7. Test import/adoption in staging with existing resources.
8. Build a migration mapping and rollback plan.
9. Cut over workload groups incrementally, verifying access and lifecycle.
10. Revoke old credentials and remove Service Catalog only when zero dependencies remain.
11. Continue monitoring for orphaned resources, drift, and secrets post-migration.

## Conclusion

Kubernetes Service Catalog is an OSB API integration layer for Kubernetes that has become legacy technology and is no longer actively developed. Legacy systems can continue running in compatible environments, yet long-term maintenance carries risks around security patches, API aggregation, dependencies, controller reconciliation, and Kubernetes upgrades.

When operating or migrating, inventory `ServiceBroker`, `ServiceClass`, `ServicePlan`, `ServiceInstance`, `ServiceBinding`, Secrets, and backend resources before making changes. Crossplane suits declarative infrastructure provisioning; the Service Binding Specification focuses on delivering binding data to workloads; dedicated operators or controllers calling OSB directly can address custom lifecycles. None of these options are drop-in replacements for Service Catalog. Choose based on the capabilities you must preserve, protect resource identities and access permissions, validate adoption in staging, and only then cut over and retire legacy components.
