# Registering a Broker with an OSB Platform and Running the Full Service Lifecycle

## Capstone Objectives

In this comprehensive hands-on exercise, you will build and deploy a service broker using Spring Cloud Open Service Broker, register the broker with a platform supporting the Open Service Broker API (OSB API), and then execute the full lifecycle from catalog to provisioning, binding, updating, unbinding, and deprovisioning.

Practice scenario: build a broker providing managed PostgreSQL. The broker publishes a service offering with plans such as basic and standard. A developer creates a service instance for the orders application, binds the application to receive connection info, updates the plan when demand grows, and then revokes the binding and deprovisions the instance when it is no longer needed.

The capstone combines the core capabilities of the Spring Cloud Service Broker module:

- Designing catalogs and service plans according to the OSB API.
- Building provision, update, deprovision, bind, and unbind handlers.
- Persisting instance, binding, and operation states durably.
- Handling asynchronous execution with workers, operation tokens, and polling.
- Guaranteeing idempotency when the platform retries requests.
- Authenticating the platform, checking tenant ownership, and protecting credentials.
- Integrating Cloud Foundry; understanding how to connect Kubernetes via a maintained controller or adapter.
- Testing contracts, lifecycles, provider failures, and restart recovery.

The end result is a broker that can be registered by a platform, displayed in a marketplace or catalog, create and manage service instances, issue binding credentials, and properly reclaim resources.

## 1. Scenario and Completion Criteria

### 1.1. Business Scenario

Suppose a development team has an orders-api application. The team needs a PostgreSQL database managed by the broker.

The broker advertises:

| Service | Plan | Example Capacity | Capabilities |
|---|---|---:|---|
| managed-postgresql | basic | 10 GB | Provision, bind, deprovision |
| managed-postgresql | standard | 100 GB | Provision, bind, update, deprovision |

These values are only exercise parameters. In a real deployment, plans must map to quotas and configurations actually supplied by the provider.

User flow:

1. The operator deploys the broker and registers it with the platform.
2. The platform reads the catalog and publishes the service/plans.
3. A developer creates the orders-db instance.
4. The broker instructs the provider to create a PostgreSQL database.
5. The developer binds orders-api to orders-db.
6. The broker issues dedicated credentials for the binding.
7. The application receives credentials through the platform's binding mechanism.
8. The developer upgrades the plan from basic to standard if the broker and provider support updates.
9. The developer unbinds the application and deprovisions the instance when finished.

### 1.2. Completion Criteria

The capstone is considered technically complete when:

- The catalog returns stable service IDs and plan IDs.
- The platform can register and authenticate the broker.
- Provisioning creates exactly one backend resource even if requests are resent.
- Async operations can resume after a broker restart.
- last_operation returns accurate status.
- Binding creates dedicated credentials and unbinding revokes the old access.
- Updates validate plan, parameters, quota, and instance state.
- Deprovisioning never deletes another tenant's resources by mistake.
- Logs, audits, and responses do not expose secrets.
- Tests verify both the success path and failure/recovery paths.

## 2. Overall Architecture

The broker is the orchestration layer between the platform and the provider. The platform knows only the OSB API; the broker is responsible for mapping those requests to the PostgreSQL provider API or another backend system.

~~~mermaid
flowchart TD
    U[Developer / Operator] --> P[Platform: Cloud Foundry]
    P -->|OSB API over HTTPS| API[Spring Cloud Service Broker]
    API --> SEC[Authentication and Authorization]
    SEC --> APP[Application Services]
    APP --> CAT[Catalog]
    APP --> LIFE[Instance and Binding Lifecycle]
    LIFE --> DB[(Broker Database)]
    LIFE --> OUT[Transactional Outbox]
    OUT --> Q[Worker Queue]
    Q --> W[Async Workers]
    W --> AD[Provider Adapter]
    AD --> PG[PostgreSQL Provider]
    API --> OBS[Logs, Metrics and Traces]
    W --> OBS
~~~

Components:

| Component | Responsibility |
|---|---|
| OSB API layer | Receives catalog and lifecycle requests from the platform |
| Security layer | Authenticates the platform and enforces authorization |
| Catalog service | Publishes service offerings, plans, schemas, and capabilities |
| Lifecycle services | Orchestrates provision, update, deprovision, bind, and unbind |
| Broker database | Stores instances, bindings, operations, and external resource references |
| Outbox/queue | Dispatches asynchronous work durably |
| Worker | Executes provider tasks and updates operations |
| Provider adapter | Encapsulates HTTP/SDK calls to the PostgreSQL provider |
| Observability | Logging, metrics, tracing, and auditing |

An OSB request may complete before the provider finishes its work. Therefore, the broker must persist the operation before returning an async response; it cannot rely solely on in-memory state inside a single pod.

## 3. Preparing the Project and Environment

### 3.1. Prerequisites

The hands-on environment should include:

- A JDK and Spring Boot version compatible with the chosen Spring Cloud Open Service Broker version.
- Spring Cloud Open Service Broker dependency.
- Spring WebFlux or the HTTP stack required by the framework version.
- A relational database to persist broker state.
- A queue or transactional outbox for workers.
- A real PostgreSQL provider or a provider stub in the test environment.
- A test Cloud Foundry foundation or a compatible OSB client.
- TLS certificates and a secret store for credentials.

Do not mix major versions of Spring Boot, Spring Cloud, and Spring Cloud Open Service Broker. Pick a compatible release train and pin dependencies via the project's dependency management.

### 3.2. Suggested Module Structure

~~~text
service-broker/
  src/main/java/
    config/
      BrokerSecurityConfiguration.java
      BrokerProperties.java
    catalog/
      BrokerCatalogService.java
    instance/
      ProvisionService.java
      UpdateService.java
      DeprovisionService.java
    binding/
      BindingService.java
    operation/
      OperationService.java
      OperationWorker.java
      OutboxPublisher.java
    provider/
      PostgresProviderClient.java
      PostgresProviderAdapter.java
    persistence/
      ServiceInstanceRepository.java
      ServiceBindingRepository.java
      OperationRepository.java
    security/
      PlatformAuthenticationService.java
      OwnershipPolicy.java
    observability/
      BrokerAuditService.java
  src/test/java/
    catalog/
    lifecycle/
    provider/
    security/
    support/
~~~

This is a reference structure. Follow your project conventions and the actual API of the chosen Spring Cloud Open Service Broker version.

### 3.3. Environment Configuration

Conceptual configuration example:

~~~yaml
server:
  port: 8080

broker:
  api:
    username: BROKER_API_USERNAME
    password: BROKER_API_PASSWORD
  features:
    async-provisioning: true
    binding: true
    plan-update: true

provider:
  postgres:
    base-url: https://postgres-provider.example.test
    credential-reference: postgres-provider-secret
~~~

These property names are application-defined; not all are built-in Spring properties. Real credentials must be supplied via a secret store or secure environment injection; never commit passwords, tokens, or private keys into source control.

## 4. Designing the Catalog and Plans

The catalog is the first contract the platform reads from the broker. Service IDs and plan IDs must remain stable across deployments.

Illustrative catalog:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-basic",
          "name": "basic",
          "description": "PostgreSQL with 10 GB storage"
        },
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "PostgreSQL with 100 GB storage"
        }
      ]
    }
  ]
}
~~~

The catalog must accurately reflect backend capabilities:

- bindable=true only when the broker can bind and unbind safely.
- plan_updateable=true only when the broker supports updates per contract and the provider can execute them.
- Never publish a plan without a backend mapping.
- Never generate new service/plan IDs on each application startup.
- Never include provider credentials or sensitive data in the catalog.

If a plan accepts parameters, publish schemas according to what the OSB API version and framework support. The broker must still validate parameters server-side because clients may send legacy payloads or bypass schemas.

### 4.1. Mapping Plans to Provider Configurations

| Plan ID | Provider Tier | Storage Quota | Features |
|---|---|---:|---|
| plan-basic | small | 10 GB | Basic backup |
| plan-standard | medium | 100 GB | Advanced backup and monitoring |

This mapping should live in managed configuration or the catalog model rather than being scattered as string literals across multiple handlers. When modifying a provider tier, assess the impact on already-provisioned instances.

## 5. Data Design and State Machines

The broker must store enough information to resume operations after restarts and recognize retry requests.

### 5.1. Core Tables

Suggested schema:

~~~sql
CREATE TABLE service_instance (
    instance_id          VARCHAR(255) PRIMARY KEY,
    platform_id          VARCHAR(255) NOT NULL,
    tenant_id            VARCHAR(255),
    service_id            VARCHAR(255) NOT NULL,
    plan_id               VARCHAR(255) NOT NULL,
    parameters_json       TEXT,
    state                 VARCHAR(32) NOT NULL,
    external_resource_id  VARCHAR(255),
    catalog_revision      VARCHAR(64),
    created_at            TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL
);

CREATE TABLE service_binding (
    binding_id            VARCHAR(255) PRIMARY KEY,
    instance_id           VARCHAR(255) NOT NULL,
    platform_id           VARCHAR(255) NOT NULL,
    consumer_id           VARCHAR(255),
    state                 VARCHAR(32) NOT NULL,
    external_binding_id   VARCHAR(255),
    credential_reference  VARCHAR(255),
    created_at            TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL
);

CREATE TABLE broker_operation (
    operation_id          VARCHAR(255) PRIMARY KEY,
    instance_id           VARCHAR(255) NOT NULL,
    operation_type        VARCHAR(32) NOT NULL,
    idempotency_key       VARCHAR(255) NOT NULL UNIQUE,
    state                 VARCHAR(32) NOT NULL,
    attempt_count         INTEGER NOT NULL,
    last_error_code       VARCHAR(128),
    last_error_message    TEXT,
    created_at            TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL
);
~~~

This is an illustrative schema. Add unique constraints, foreign keys, tenant indexes, optimistic locking, and encryption for sensitive fields as required by your system. Never store plaintext binding passwords in the table; store secret references or use appropriate encryption.

### 5.2. Service Instance States

State machine example:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> READY
    PROVISIONING --> FAILED
    READY --> UPDATING
    UPDATING --> READY
    UPDATING --> FAILED
    READY --> DEPROVISIONING
    FAILED --> DEPROVISIONING
    DEPROVISIONING --> DEPROVISIONED
    DEPROVISIONING --> FAILED
~~~

Not every transition is valid in every system. For example, updates are only accepted when the instance is READY; deprovisioning may be allowed from READY or FAILED if the broker can locate and reclaim the resource.

Every transition must check the current state inside a transaction. Never rely solely on state sent by the client.

### 5.3. Binding States

Bindings have their own lifecycle:

- CREATING: creating the backend principal/credential.
- READY: credentials issued and usable.
- REVOKING: revoking permissions.
- REVOKED: permissions revoked.
- FAILED: operation failed and requires handling/reconciliation.

Never mark a binding REVOKED simply because a Kubernetes Secret or broker metadata was deleted. You must verify that the backend principal or grant has been revoked.

## 6. Building OSB API Handlers

Spring Cloud Open Service Broker provides abstractions to implement catalog and lifecycle services. Interface names, return types, and registration APIs vary by version; use the contract of the dependency pinned in your project.

At the business level, the broker must handle the following operations:

| OSB Operation | HTTP Method and Resource | Behavior |
|---|---|---|
| Catalog | GET /v2/catalog | Return services and plans |
| Provision | PUT /v2/service_instances/{instance_id} | Create instance |
| Last operation | GET /v2/service_instances/{instance_id}/last_operation | Return async status |
| Update | PATCH /v2/service_instances/{instance_id} | Modify plan/parameters |
| Deprovision | DELETE /v2/service_instances/{instance_id} | Reclaim instance |
| Bind | PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Create binding |
| Unbind | DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Revoke binding |

Query parameters and responses depend on the OSB API version. Provision/update can use accepts_incomplete=true when the platform accepts async. Deprovision may also require async depending on capabilities and contract. Binding/unbinding in the standard OSB API are synchronous operations.

### 6.1. Catalog Handler

The catalog handler returns the configured and validated catalog. It must never call the provider to create resources. The catalog may be cached if content is stable and the cache is invalidated when the catalog revision changes.

### 6.2. Provision Handler

The provision handler must:

1. Authenticate the platform.
2. Validate the service ID and plan ID.
3. Validate parameters and quota.
4. Check if the instance ID already exists.
5. Check idempotency and ownership.
6. Create the instance record along with operation/outbox if async.
7. Call the provider or dispatch the work to a worker.
8. Return the response according to the accepted sync/async mode.

If the instance ID was already provisioned by the same owner with the same request identity, retry requests must return the appropriate result per the OSB contract instead of creating a new database.

### 6.3. Update Handler

Updates must validate:

- Whether the service ID matches the instance.
- Whether the target plan ID belongs to the service.
- Whether plan updates are advertised by the catalog.
- Whether parameter changes are valid.
- Whether the provider supports the requested change.
- Whether the instance has no conflicting in-flight operation.
- Whether the caller has permissions on the instance.

If an update requires async, persist the operation and use a worker just like provisioning. Never update plan_id in the database as succeeded before the provider transition is confirmed or clearly represented via an intermediate state.

### 6.4. Deprovision Handler

Deprovisioning must locate the right instance within platform/tenant scope, resolve the external resource ID, and execute cleanup. If the instance does not exist, the response must follow OSB API idempotency semantics and broker policy.

Never delete metadata before retaining enough information to retry deprovision. A delete request may time out after the provider has deleted the resource; retries must look up or confirm absence rather than assuming the backend still exists.

## 7. Asynchronous Provisioning and Transactional Outbox

Creating a database can take several seconds or longer. If the broker cannot finish within the request, the platform must accept incomplete operations.

Flow:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Broker DB
    participant W as Worker
    participant V as Provider
    P->>B: PUT provision + accepts_incomplete=true
    B->>DB: Insert instance, operation, outbox
    B-->>P: 202 Accepted + operation token
    W->>DB: Claim outbox/operation
    W->>V: Create PostgreSQL resource
    V-->>W: External resource ID
    W->>DB: Mark instance READY and operation SUCCEEDED
    P->>B: GET last_operation
    B->>DB: Read operation state
    B-->>P: succeeded
~~~

### 7.1. Persisting the Operation Before Returning 202

Inside a single database transaction:

- Create or update the service instance to PROVISIONING.
- Create the operation with a stable token/idempotency key.
- Write the outbox event.
- Commit the transaction.

Only after committing should 202 be returned. If the broker crashes right after returning 202, the outbox publisher or worker can still resume.

### 7.2. Workers and Retries

Workers must:

- Claim operations using a lock/lease or safe concurrency mechanism.
- Read the operation and external resource reference.
- Call the provider with a stable idempotency key.
- Persist provider results before marking the operation succeeded.
- Classify permanent and transient errors.
- Retry with backoff, jitter, and a cap.
- Route overdue operations to a reconciliation/dead-letter workflow.

Never let two workers concurrently execute side effects for the same operation if the provider does not support idempotency.

### 7.3. Last Operation

The last_operation endpoint reads state from the persistent database. Responses typically contain a state such as in progress, succeeded, or failed, along with a safe description when appropriate.

Never infer state merely from whether a worker is still running. Operations must reflect committed outcomes. If the provider created a resource but the broker crashed before persisting the external ID, the operation must remain in a reconciliation/unknown state instead of reporting success or blindly recreating the resource.

## 8. Idempotency and Retry Handling

The platform may retry on network timeouts or lost responses. The broker must ensure a single logical request does not create multiple backend resources.

An idempotency key can be derived from:

- Platform identity.
- Operation type.
- Instance ID or binding ID.
- Request identity/fingerprint.
- Operation generation if the same instance undergoes multiple valid updates.

Logic example:

~~~java
public Mono<ProvisionResult> provision(ProvisionCommand command) {
    return operationRepository
            .findByIdempotencyKey(command.idempotencyKey())
            .flatMap(existing -> resultFrom(existing))
            .switchIfEmpty(
                    createOperationAndProvision(command)
            );
}
~~~

This is pseudocode. Ensure inserts and unique constraints are atomic; a naive find-then-insert pattern can race when two requests arrive simultaneously.

### 8.1. Same ID with Different Payload

If the platform resends the same instance ID with different parameters or plan, the broker must not treat it as an identical retry. Compare request identities and return a conflict per contract/policy if the instance was created with a different request.

### 8.2. Timeout After Side Effect

The provider may create a database while the response is lost. The broker must look up by idempotency key, deterministic resource name, or metadata tags before sending create again.

If the provider supports neither idempotency nor lookup, the broker requires a reliable reconciliation workflow. Exactly-once cannot be guaranteed solely by HTTP client retries.

## 9. Bindings and Credentials for Workloads

When an application binds to the orders-db instance, the broker creates a dedicated principal or credential for that binding. This enables revoking individual consumers without disrupting other consumers.

Illustrative binding response:

~~~json
{
  "credentials": {
    "uri": "jdbc:postgresql://db.example.test:5432/orders",
    "username": "orders_api_binding",
    "password": "REDACTED_TEST_SECRET"
  }
}
~~~

In a real environment, credentials must be generated by the provider or secret manager and returned per the response contract. Never hardcode secrets in source code.

### 9.1. Bind

- Authenticate the platform and verify instance ownership.
- Verify the instance is READY and the plan permits binding.
- Check whether the binding ID already exists.
- Create a dedicated principal/credential at the provider.
- Save the external binding ID and secret reference.
- Return binding credentials per the OSB API.

### 9.2. Unbind

- Verify the binding belongs to the right instance and platform.
- Transition the binding to REVOKING.
- Call the provider to revoke the user/grants.
- Confirm the old access is no longer valid.
- Mark REVOKED and clean up the secret reference per policy.

If provider revocation times out, do not delete metadata needed for retries. An unrevoked credential can still access the backend even after the platform removes the binding.

## 10. Security and Multi-Tenancy

The broker is an intermediary empowered to create and destroy resources. Both platform-to-broker and broker-to-provider paths must be protected.

### 10.1. Platform Authentication

- Enforce HTTPS.
- Authenticate credentials used by the platform when calling the broker.
- Never write Authorization headers to logs.
- Rotate credentials with overlap and verification.
- Restrict management endpoints by network and role.

### 10.2. Authorization and Ownership

Every instance and binding must store its platform/tenant owner. Before updating, binding, unbinding, or deprovisioning, verify the caller has permissions on that resource.

Never use the request's instance ID or tenant ID as proof of ownership. You may return 404 instead of 403 if policy requires hiding the existence of another tenant's resources, while internal audits still distinguish the two cases.

### 10.3. Provider Credentials and Binding Secrets

- Store provider API tokens in a secret store.
- Broker databases store only secret references or encrypted data.
- Never share binding credentials if individual revocation is required.
- Error responses must not contain provider tokens or stack traces.
- Logs and traces must mask sensitive parameters.
- Backend service accounts follow least privilege.

## 11. Registering the Broker with Cloud Foundry

Cloud Foundry is the primary hands-on platform for the OSB flow in this capstone. The broker must be deployed with an HTTPS route reachable by the Cloud Controller.

### 11.1. Verifying the Catalog Before Registration

Call GET /v2/catalog with test credentials and a compatible version header. Verify service/plan IDs, bindable, plan_updateable, and schemas.

### 11.2. Logging In and Registering

Example:

~~~bash
cf api https://api.example-cf.test
cf login
cf target -o platform-ops -s broker-test

cf create-service-broker spring-cloud-broker broker-cf-user "<broker-password>" https://broker.example-cf.test
cf service-brokers
~~~

The CLI account requires appropriate foundation admin permissions. cf create-service-broker saves the broker registration so the Cloud Controller can call the broker. This registration name differs from the service offering name in the catalog.

### 11.3. Enabling Service Access and Checking the Marketplace

~~~bash
cf enable-service-access managed-postgresql --org product-team
cf marketplace
~~~

Option syntax may vary by CF CLI version; check cf help enable-service-access in your target environment.

If the broker is registered but the service does not appear in the marketplace, check the catalog and service access before modifying lifecycle handlers.

### 11.4. Running the Lifecycle from the Cloud Foundry CLI

~~~bash
cf create-service managed-postgresql basic orders-db
cf service orders-db

cf bind-service orders-api orders-db
cf env orders-api

cf update-service orders-db -p standard

cf unbind-service orders-api orders-db
cf delete-service orders-db
~~~

The illustrative update command requires the platform and service plan to support plan updates; verify the CF CLI syntax for your version. Never run destructive commands against production data.

Monitor operations with cf service and broker logs. While an async operation is still running, do not re-send create or delete simply because the CLI has not yet displayed the final status.

## 12. Kubernetes Integration

Core Kubernetes does not ship with an OSB marketplace equivalent to Cloud Foundry. The old Kubernetes Service Catalog project is legacy and should not be chosen by default for new clusters.

If integrating an OSB broker with Kubernetes, you can build a maintained controller/operator:

- CRDs representing service instances and bindings.
- Controller calling the OSB API.
- Status conditions reflecting operations.
- Secrets created in authorized namespaces.
- Finalizers ensuring unbind/deprovision before deleting objects.
- Retries, idempotency, and reconciliation persisted durably.

Example organization-defined CRD:

~~~yaml
apiVersion: platform.example.io/v1alpha1
kind: BrokerServiceInstance
metadata:
  name: orders-db
  namespace: product-team
spec:
  brokerRef: postgres-broker
  serviceId: service-postgresql
  planId: plan-basic
  parameters:
    storageGb: 10
status:
  phase: Provisioning
  operationId: provision-001
~~~

This is an illustrative API, not a built-in Kubernetes resource. The controller must protect broker credentials, verify tenant scope, persist operation IDs, and resume reconciliation after restarts.

Another option is using Crossplane/providers or specialized operators if they fit the backend. The Service Binding Specification can help project binding data into workloads, though by itself it does not replace provisioning/deprovisioning. Clearly distinguish which controller owns lifecycle and which only distributes credentials.

## 13. Testing the Entire Capstone

### 13.1. Unit and Contract Tests

- Catalog has stable IDs and accurate metadata.
- Plan validation rejects plans not belonging to the service.
- Parameter validation rejects invalid data.
- Version negotiation rejects unsupported OSB versions.
- Security returns 401 on invalid credentials.
- Authorization rejects tenants that do not own the instance.
- Provider adapter serializes/deserializes per contract.

### 13.2. Lifecycle Integration Tests

| Test | Outcome to Verify |
|---|---|
| Provision succeeds | One instance and one provider resource |
| Resent identical provision | No second resource created |
| Same instance ID with different payload | Conflict per policy |
| Provider timeout before sending request | Bounded operation retries |
| Provider creates resource but response lost | Lookup/reconciliation creates no duplicate |
| Async provision | 202, durable operation, and accurate last_operation |
| Worker restart | Operation resumes after restart |
| Binding succeeds | Dedicated credentials issued |
| Resent bind | No duplicate principal created |
| Unbind | Old credentials revoked |
| Plan update | Plan and backend configuration stay consistent |
| Deprovision | Resource reclaimed exactly once |
| Wrong-tenant caller | Zero provider side effects |

### 13.3. End-to-End Platform Testing

In a test foundation:

1. Register the broker.
2. Check the catalog and marketplace.
3. Create an instance.
4. Monitor the operation.
5. Bind an application.
6. Verify the application receives credentials.
7. Test a plan update.
8. Unbind and verify old credentials no longer work.
9. Deprovision and verify the provider resource was deleted.
10. Inspect audits, logs, and metrics.

End-to-end tests must use isolated resources and data. Use a provider sandbox or stateful fake provider so real services remain untouched.

## 14. Observability and Operations

A broker can return valid HTTP responses while still leaving stuck operations or orphaned backend resources. Monitor both the API and the lifecycle.

Suggested metrics:

| Metric | Meaning |
|---|---|
| broker_osb_requests_total | OSB requests by endpoint/status |
| broker_provision_duration_seconds | Provision duration |
| broker_operation_age_seconds | Age of incomplete operations |
| broker_operation_failed_total | Failed operations |
| broker_provider_requests_total | Provider requests by status |
| broker_provider_timeout_total | Provider timeouts |
| broker_binding_revoke_failure_total | Binding revocation failures |
| broker_orphan_resource_total | Backend resources lacking valid mappings |

Logs should contain correlation ID, operation ID, controlled instance ID, platform ID, and error category. Never use credentials, passwords, or unbounded tenant IDs as metric labels.

Set up alerts for overdue operations, rising provider timeout rates, anomalous 401/403/412 errors, and binding revocation failures.

## 15. Safe Deployment and Upgrades

When releasing a new broker version:

- Keep service IDs and plan IDs stable.
- Do not break schema compatibility for older requests without migrations.
- Ensure workers and API servers understand the same operation record version.
- Roll out code and capability configuration consistently across replicas.
- Keep deprovision/unbind handlers working for resources created by earlier releases.
- Never turn off an old provider adapter while instances still depend on it.
- Maintain database backups and restore procedures.
- Verify the catalog from the platform after rollout.

If a new feature is not yet ready across all replicas, keep its feature flag disabled until handlers, providers, and workers are all deployed. Never let one replica advertise a capability that another replica rejects.

## 16. Acceptance Checklist

- [ ] Broker boots and health checks pass.
- [ ] TLS and platform authentication are configured.
- [ ] Catalog returns stable service/plan IDs.
- [ ] Catalog metadata reflects actual capabilities.
- [ ] Cloud Foundry can register the broker.
- [ ] Service access and marketplace work.
- [ ] Provisioning creates exactly one backend resource.
- [ ] Async operations are durably persisted.
- [ ] Workers resume operations after restarts.
- [ ] Last operation returns accurate status.
- [ ] Idempotency prevents duplicates on retries.
- [ ] Binding creates dedicated credentials.
- [ ] Unbinding revokes old credentials.
- [ ] Updates validate plans and quotas.
- [ ] Deprovisioning reclaims owner-verified resources.
- [ ] Unauthorized requests trigger zero side effects.
- [ ] Error responses leak no secrets.
- [ ] Logs, metrics, and audits support investigations.
- [ ] Tests cover provider timeouts, 429/5xx, connection resets, and unknown outcomes.
- [ ] Backup, rollback, and upgrade procedures exist.

## Conclusion

This capstone brings all Spring Cloud Service Broker knowledge into a deployable workflow: designing a catalog, registering the broker with a platform, provisioning service instances, tracking async operations, binding workloads, updating plans, unbinding, and deprovisioning. The broker must persist state durably, use idempotency to withstand retries, verify platform/tenant ownership, and protect credentials across both platform-to-broker and broker-to-provider paths.

Cloud Foundry provides a natural registration and marketplace flow for testing the OSB API end-to-end. For Kubernetes, use a maintained controller/operator or provider integration to manage lifecycles and bindings rather than defaulting to the legacy Kubernetes Service Catalog. Only when every operation has explicit state, recoverable side effects, and lifecycle testing on a real platform is a service broker ready for operations.
