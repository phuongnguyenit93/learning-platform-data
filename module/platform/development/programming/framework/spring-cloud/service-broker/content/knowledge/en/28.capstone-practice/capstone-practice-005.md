# Integrating a Real Database or Cache Service

A service broker only delivers real value when OSB operations modify a usable service. The catalog must accurately describe the product; provisioning must create resources at the provider; binding must issue connection information; updates must apply supported changes; and deprovisioning must reclaim resources and credentials. This capstone builds a Spring Cloud broker integrated with a real PostgreSQL instance following the model of one logical database per service instance and one dedicated database role per binding.

PostgreSQL is chosen for illustration because databases, roles, grants, transactions, and application connections can be inspected directly. The exact same architecture can swap the provider adapter to Redis to provision caches, users/ACLs, and endpoints. The exercise spans end-to-end from the Open Service Broker API to the provider, covering state, asynchronous operations, idempotency, security, testing, and operations.

## 1. Capstone Objectives and Scope

Once completed, the broker must:

- Publish a PostgreSQL service and at least two service plans.
- Accept provision requests per the Open Service Broker API and create a logical database on PostgreSQL.
- Return synchronous results when operations finish quickly, or use async operations when needed.
- Create dedicated bindings with username/password and access permissions scoped to the exact database.
- Revoke bindings by disabling the corresponding role and privileges.
- Handle updates according to plan attributes actually supported by the provider.
- Deprovision databases and release quota after verifying cleanup.
- Handle repeated requests, worker retries, and provider timeouts without creating duplicate databases or roles.
- Include integration tests running against a real PostgreSQL instance in the test environment.

The initial implementation scope uses a single operator-managed PostgreSQL cluster. Each OSB service instance corresponds to a separate logical database on that cluster. This model suits learning environments or certain multi-tenant services with appropriate security boundaries. It is not equivalent to a dedicated PostgreSQL server/cluster per customer; CPU, RAM, storage, failure domains, and certain administrative privileges remain shared at the cluster level.

If strong isolation, noisy-neighbor isolation, or dedicated SLAs are required, the provider adapter must create a dedicated managed database instance/cluster via cloud APIs. The OSB steps, operation store, and binding contract remain similar, except the provisioner calls cluster-creation APIs instead of running CREATE DATABASE on a shared cluster.

## 2. Overall Architecture

Separate the broker protocol, lifecycle business logic, and PostgreSQL integration:

~~~text
Cloud Foundry / Kubernetes platform
              |
              | Open Service Broker API
              v
     Spring Cloud OSB Controller
              |
       Catalog / Lifecycle
              |
      Application Services
       |       |        |
       |       |        +---- Quota and Policy
       |       +------------- Operation Store
       |                       + Outbox
       |
       +---- PostgreSQL Provider Adapter
                    |
              Admin Connection
                    |
             PostgreSQL Cluster
              |             |
        Database per     Role per
        instance         binding

       Secret Manager / KMS
       Metrics / Logs / Traces
~~~

| Component | Responsibility |
|---|---|
| OSB controller | Receives catalog, provision, update, deprovision, bind, and unbind requests |
| Catalog service | Publishes service definitions, plans, bindability, and schemas |
| Application service | Validates policies and orchestrates lifecycle |
| Operation store | Stores operations, states, attempts, checkpoints, and results |
| Outbox/worker | Dispatches and processes operations durably |
| Quota service | Reserves, commits, and releases quota |
| PostgreSQL provider adapter | Creates/deletes databases, creates/revokes roles, verifies actual state |
| Secret manager | Stores or encrypts administrative details and credentials that must be retained |
| Observability | Collects metrics, logs, traces, and audit events |

Never let OSB handlers execute administrative SQL or generate passwords directly. Handlers convert requests into commands; application services validate state and policies; provider adapters execute infrastructure operations.

## 3. Preparing the PostgreSQL Environment

Create a PostgreSQL instance dedicated to development and testing. The broker needs two types of connections:

- **Admin connection:** used by the provider adapter to create databases, roles, and grants. This account holds the required administrative privileges and is kept in a secret manager.
- **Application/binding connection:** information the broker returns to consumers to connect to the provisioned logical database. Never use admin credentials as binding credentials.

Create a dedicated administrative role for the broker rather than using a superuser. Required privileges depend on how databases, roles, ownership, and PostgreSQL versions are managed. With the logical database model, the adapter typically needs privileges to create databases and roles and grant/revoke database privileges. Check your managed PostgreSQL provider's policy, as some services disallow CREATEDB, CREATEROLE, or certain administrative statements.

Infrastructure prerequisites:

- The broker connects to PostgreSQL over a private network.
- TLS is enabled and clients verify certificates/hostnames.
- PostgreSQL exposes ports only to authorized broker and consumer networks.
- Admin secrets are supplied via a secret manager or a protected Kubernetes Secret.
- Dedicated administrative databases/roles exist for broker metadata if needed.
- Backup and restore policies exist for customer data.
- Connection limits prevent total bindings from exhausting the cluster's connection capacity.

Never place admin passwords in source code, Docker images, Git, application logs, or command lines. Use external configuration and grant secret-read permissions strictly to the appropriate workload.

## 4. Service and Plan Design

For example, the broker publishes a service with fixed ID postgres-db:

| Plan ID | Name | Illustrative Limits | Bindable |
|---|---|---|---|
| starter | PostgreSQL Starter | Up to 10 bindings, low connection budget | Yes |
| production | PostgreSQL Production | Up to 50 bindings, higher connection budget | Yes |

Plan IDs must remain stable across deployments. Display names and descriptions may change without losing the plan identifier stored by the platform.

A service definition can publish the service ID and name, description, metadata, documentation link, list of plans, bindable capability, plan update capability if genuinely supported, and provisioning/binding parameter schemas.

Example parameters a consumer can provide during provisioning:

~~~json
{
  "databaseName": "orders",
  "encoding": "UTF8",
  "connectionLimit": 30
}
~~~

Never use databaseName directly as the physical database name in the cluster. The broker generates a dedicated physical identifier from the instance ID, such as a string with a fixed prefix and a shortened hash/base32 segment. The consumer-supplied name serves only as validated display metadata, avoiding collisions and SQL injection.

Plans can determine connection budgets, feature entitlements, backup policies, or maintenance policies. Never advertise features that the provider adapter has not implemented.

### Note on PostgreSQL Storage Limits

PostgreSQL has no general hard per-database storage quota enforced solely by a database property. If the catalog advertises 100 GB storage as a hard limit, the broker must have a mechanism that genuinely enforces and measures it. Options include a managed service with native quotas, dedicated clusters/volumes, tablespaces with operational policies, or other verified mechanisms. Do not treat a capacity warning metric as a hard quota.

In this capstone, primary quotas are illustrated via instance counts, connection budgets, and binding counts. Storage is monitored as observed usage; only advertise a storage cap when the provider adapter has a concrete enforcement mechanism.

## 5. Proposed Package Structure

~~~text
broker/
  catalog/
    BrokerCatalogService
    CatalogAssembler
  lifecycle/
    ProvisionApplicationService
    UpdateApplicationService
    DeprovisionApplicationService
    BindingApplicationService
  operation/
    OperationRepository
    OperationWorker
    OutboxPublisher
  quota/
    QuotaService
    QuotaReservation
  provider/
    DatabaseProvider
    PostgreSqlDatabaseProvider
    PostgreSqlAdminClient
  security/
    CredentialGenerator
    SecretStore
  persistence/
    ServiceInstanceEntity
    BindingEntity
    OperationEntity
~~~

Class names are a reference design. Use the actual interfaces and signatures of your installed Spring Cloud Open Service Broker version. You do not need one class per name in the diagram for a small project; the crucial aspect is separating protocol mapping from provider-specific SQL.

## 6. Connection Configuration and Secret Management

Logical configuration example:

~~~yaml
broker:
  postgres:
    host: <BROKER_PG_HOST>
    port: 5432
    admin-database: postgres
    ssl-mode: verify-full
    connection-timeout: 5s
    statement-timeout: 20s
  operations:
    lease-duration: 60s
    max-attempts: 8
~~~

Admin username/password should be bound from a secret manager or external secret integration, with no default values hardcoded in YAML. Never log configuration objects as they may contain secrets.

Use a bounded connection pool for the admin client. Provision workers have bounded concurrency; never open an unbounded admin connection per request. Set connect timeouts, statement timeouts, and query timeouts. If a provider call times out, the operation must transition to a reconcile state instead of assuming the database was not created.

## 7. Designing the Provider Adapter

Create an abstraction so the application service does not depend on PostgreSQL:

~~~java
public interface DatabaseProvider {
    Mono<DatabaseResource> provision(ProvisionSpec spec);
    Mono<BindingCredentials> bind(BindingSpec spec);
    Mono<Void> unbind(UnbindSpec spec);
    Mono<DatabaseResource> update(UpdateSpec spec);
    Mono<Void> deprovision(DeprovisionSpec spec);
    Mono<ProviderResourceState> describe(String externalId);
}
~~~

This is an illustrative interface. You can replace Mono with the reactive type used in your project, or wrap a blocking adapter on a bounded-elastic scheduler if the JDBC driver is blocking. Never run blocking JDBC directly on the Reactor event-loop.

The provider adapter must:

- Accept authenticated internal IDs and validated specs.
- Generate physical database/role identifiers using safe rules.
- Never concatenate raw user input into SQL.
- Enforce idempotency by instance ID, binding ID, and operation ID.
- Check whether resources already exist before recreating after a timeout.
- Store external resource IDs and ownership metadata.
- Normalize provider errors into retryable or terminal domain errors.
- Enforce timeouts, retry policies, and secret-free logging.

## 8. Safety When Creating Databases and Roles

SQL values such as database names and role names are identifiers, not parameter values. Prepared statements cannot bind identifiers in the database name or role name position. Therefore:

1. Generate identifiers from internal IDs using a fixed alphabet.
2. Enforce length limits according to PostgreSQL identifier constraints.
3. Quote identifiers using a vetted library/utility.
4. Never use consumer-supplied databaseName as a SQL identifier.
5. Use bind parameters for values such as passwords, timeouts, or metadata when supported by the driver/statement.
6. Never concatenate untrusted input into SQL strings.

Example internal names:

~~~java
String databaseName =
        "svc_" + base32(sha256(instanceId)).substring(0, 20);

String roleName =
        "bind_" + base32(sha256(bindingId)).substring(0, 20);
~~~

This is pseudocode; handle collisions and validate actual identifier length limits. Store the mapping between OSB IDs and physical identifiers in the broker database. Do not decode physical names to infer tenants or instances.

An important PostgreSQL detail: CREATE DATABASE cannot run inside a standard transaction block. The provider adapter must use appropriate connection/transaction boundaries and test against the actual driver. Never wrap the entire provisioning flow in a single transaction assuming it can roll back CREATE DATABASE. Provisioning is a multi-step workflow; if a later step fails, use compensation/reconciliation.

## 9. End-to-End Provision Flow

When the platform sends a provision request:

1. The OSB handler parses the request, API version, instance ID, service ID, plan ID, and parameters.
2. The application service verifies that the service/plan exists and the caller is authorized.
3. Validate parameters against the schema and server-side policies.
4. Check if the instance ID already exists and compare request fingerprints to handle retries.
5. Reserve instance/connection quota in a transaction.
6. Create the service instance record, operation record, and outbox event in the same transaction.
7. If the request disallows async while the operation requires async, return AsyncRequired before accepting side effects.
8. If async is accepted, return 202 with an operation key; workers continue provisioning.
9. A worker claims the operation, invokes the PostgreSQL provider adapter, and persists checkpoints.
10. Once the database is verified to exist, save the external ID, convert the reservation to committed usage, and mark the operation succeeded.

For operations that finish quickly, the broker may return synchronously. If provider calls take long or the workflow has multiple steps, use async operations per the OSB contract. Never return 202 before the operation/outbox is durably persisted.

~~~text
REQUESTED
    |
    v
VALIDATED
    |
    v
QUOTA_RESERVED
    |
    v
PROVISIONING
    |
    +---- provider failure ----> RETRY_WAIT / FAILED
    |
    v
DATABASE_VERIFIED
    |
    v
ACTIVE
~~~

If the provider times out after CREATE DATABASE, the next worker must describe or look up the physical identifier before rerunning creation. If the database already exists and ownership mapping matches, continue the workflow; if a resource with the same name exists without identifiable ownership, stop and report a conflict to avoid claiming the wrong data.

## 10. Idempotency for Provisioning

The platform may retry the exact same request when a response is lost. The broker must distinguish an identical-intent retry from a new request with a different payload.

A request fingerprint can be computed from the instance ID, service ID, plan ID, canonicalized parameters, and required context per the OSB contract.

Rules:

- Same instance ID and same fingerprint: return existing state/result per contract.
- Same instance ID but different fingerprint while an operation is running: return appropriate conflict.
- Instance already ACTIVE with matching plan/request semantics: do not create a second database.
- Provider created the database but broker has not saved external ID: reconcile using deterministic physical name and ownership metadata.

Never include passwords or raw secrets in fingerprints/logs. For sensitive parameters, fingerprints must use HMAC or an appropriate protective mechanism rather than a plain hash that could be brute-forced from low-entropy values.

## 11. Creating Bindings and Issuing Credentials

Binding creates a dedicated principal per binding ID:

1. Verify the instance is ACTIVE and the service/plan is bindable.
2. Verify the binding ID has not been used for a different request.
3. Create a dedicated login role with a sufficiently strong random password.
4. Grant CONNECT on the exact database.
5. Grant USAGE/CREATE or required schema privileges per the service contract.
6. Grant privileges on existing tables/sequences and default privileges for future objects if needed.
7. Cap connections and role privileges according to the plan.
8. Store the binding record and secret reference securely.
9. Return credentials in the binding response per the OSB contract.

Example credentials response:

~~~json
{
  "hostname": "postgres.internal.example",
  "port": 5432,
  "database": "svc_4h6k...",
  "username": "bind_8m2p...",
  "password": "<generated-secret>",
  "sslmode": "verify-full"
}
~~~

This is an illustrative shape; the actual response model must match Spring Cloud Open Service Broker and the platform contract. Never return admin credentials, internal management URLs, or superuser privileges.

Never write passwords to logs, traces, exceptions, metrics, provider tags, or audit events. If needed to return credentials on repeated bind requests, encrypt with KMS/secret manager and store only the reference; read the secret only in authorized flows. If the contract and platform allow issuing fresh credentials, design an explicit rotation workflow instead of storing plaintext.

### PostgreSQL Privileges to Grant

Never grant SUPERUSER, CREATEDB, or CREATEROLE to binding roles. Grant least privilege per use case:

- CONNECT to the corresponding database.
- USAGE on required schemas.
- SELECT/INSERT/UPDATE/DELETE on appropriate tables.
- USAGE/SELECT/UPDATE on sequences if required by the application.
- Default privileges for new objects if needed, managed by a dedicated owner role.

CREATE privilege on a schema allows consumers to create objects; grant it only if required by the service contract. Separate the schema owner/migration role from the runtime binding role so consumers cannot alter permissions or drop objects outside their scope.

## 12. Unbinding and Revoking Access

Unbinding must revoke access for the exact binding:

1. Locate the binding record and physical role.
2. Block issuing new credentials for a binding that is unbinding.
3. Revoke granted database/schema/table/sequence privileges.
4. Revoke CONNECT or update policies so the role cannot open new connections.
5. Terminate active sessions of the role if policy requires immediate revocation.
6. Remove remaining grants/ownership within the exact database scope.
7. Drop the role once no dependencies remain.
8. Mark the binding unbound and release binding quota.

PostgreSQL roles are cluster-wide objects, whereas grants/schema objects belong to a specific database. The adapter must revoke privileges in the right database and verify the role owns no objects before running DROP ROLE. Do not run DROP OWNED BY broadly across a cluster, as it may affect objects outside the binding's scope.

Unbinding must be idempotent. If the role has already been dropped, retries can complete successfully based on verified state. If the provider times out after revoking, query roles/grants/sessions to determine the outcome before retrying.

## 13. Updating a Service Instance

Advertise plan update capability only when the broker can execute updates and enforce compatibility constraints. For a PostgreSQL logical database, updatable attributes may include:

- Connection budget/connection limit per instance or plan.
- Statement timeout or runtime policies if managed by the broker.
- Feature flags such as backup schedules or maintenance windows if supported by the provider.
- Metadata and configuration stored in the broker.

Some changes, such as storage capacity, may belong to underlying volumes/clusters and cannot be performed with a simple ALTER DATABASE statement. Changing a plan does not automatically increase disk quotas. The broker must clearly define which attributes can be updated synchronously, which require async, and which are unsupported.

Update workflow:

1. Read instance version and current plan.
2. Validate target plan and parameters.
3. Check compatibility, quota, and active bindings.
4. Create an update operation with expected version.
5. Call the provider adapter.
6. Verify actual settings.
7. Commit the new plan/configuration and quota adjustment.
8. Complete the operation.

If two concurrent updates use the same version, only one commits; the other receives a conflict or is queued per policy. Never persist the new plan before the provider confirms the required changes.

## 14. Safe Deprovisioning and Database Deletion

Deprovisioning must verify instance ownership and state before deleting:

1. Verify the instance belongs to the broker and the right provider account/cluster.
2. Check active bindings; per policy, require unbinding first.
3. Transition the instance to DEPROVISIONING and create a durable operation.
4. Block new binds/updates on the instance.
5. Check backup/retention policies and data retention requirements if applicable.
6. Terminate connections if required by policy.
7. Drop the database using the stored physical identifier.
8. Verify the database no longer exists.
9. Revoke related mappings/secrets.
10. Release committed quota and mark DEPROVISIONED.

Never drop a database based solely on a caller-supplied name. Use the external resource ID/physical identifier in broker state and check ownership metadata. If the database is not found, verify the right cluster and region before concluding it is already deleted.

If deprovisioning times out after DROP DATABASE, the retry worker must check whether the database is already gone. If gone and the mapping confirms the right instance, proceed to finalize state; do not treat NOT_FOUND as a terminal error during a repeated cleanup operation.

## 15. State Model and Data to Persist

A minimal data model:

| Entity | Key Fields |
|---|---|
| ServiceInstance | instance_id, tenant_ref, service_id, plan_id, status, external_database_id, version |
| Binding | binding_id, instance_id, role_name, secret_ref, status |
| Operation | operation_id, instance_id, type, status, attempt, lease, checkpoint, last_error |
| QuotaReservation | operation_id, tenant_ref, resource_type, amount, status |
| ProviderMapping | provider_account, cluster_ref, database_name, broker_instance_id |
| OutboxEvent | event_id, operation_id, event_type, publish_status |

State transitions must be guarded:

- PROVISIONING -> ACTIVE or FAILED.
- ACTIVE -> UPDATING -> ACTIVE or FAILED per compensation policy.
- ACTIVE -> DEPROVISIONING -> DEPROVISIONED.
- ACTIVE -> BINDING -> ACTIVE; bindings have their own lifecycle.
- DEPROVISIONING blocks new binds/updates.

Never store plaintext passwords in the Binding entity. Store secret references or ciphertext protected by envelope encryption. Enforce retention policies for operation/audit records and tombstones to recognize repeated requests after deprovisioning.

## 16. Error Handling and Retries

Classify provider errors to decide retry behavior:

| Error | Behavior |
|---|---|
| Connection timeout before sending SQL | Retry with backoff |
| Timeout after CREATE DATABASE | Describe database before retrying |
| Database already exists and ownership matches | Continue idempotent workflow |
| Database exists with unknown owner | Conflict/manual investigation |
| Permission denied | Do not retry indefinitely; check admin role/config |
| Too many connections | Backoff and throttle worker concurrency |
| Invalid plan/parameters | Terminal validation error |
| Deadlock/serialization failure | Retry short transaction per policy |
| Cluster unavailable | Bounded retries, retain operation/reservation |

Use exponential backoff with jitter and an attempt limit. For operations that may have produced side effects, retries must begin with reconciliation. Never hold a broker database transaction open while waiting on a PostgreSQL provider call.

## 17. Testing Against Real PostgreSQL

A mock provider adapter is useful for application service unit tests, but it does not prove SQL, role grants, or database behavior are correct. Use PostgreSQL Testcontainers or an isolated test database for integration testing.

| Category | Checks |
|---|---|
| Catalog contract | Service/plan IDs, bindable, schemas, and metadata |
| Provision | Database created with correct internal name and encoding |
| Idempotency | Provision retry does not create a second database |
| Binding | Dedicated role created, credentials can connect |
| Least privilege | Binding role lacks superuser/CREATEROLE/CREATEDB |
| Isolation | Instance A's binding cannot access database B |
| Unbind | Role revoked and new connections fail |
| Update | Only supported attributes are modified |
| Deprovision | Database deleted, retries complete safely |
| Timeout recovery | Provider side effect occurred before broker checkpointed |
| Quota | Concurrent provisions do not exceed limits |
| Security | SQL identifier injection, secret logging, and TLS validation |
| OSB HTTP | Status/body for sync, async, conflicts, and errors |

Conceptual integration test example:

~~~java
@Test
void provisionCreatesDatabaseAndRetryIsIdempotent() {
    ProvisionSpec spec = provisionSpec("instance-42");

    StepVerifier.create(provider.provision(spec))
            .assertNext(resource ->
                    assertThat(resource.databaseName())
                            .startsWith("svc_"))
            .verifyComplete();

    StepVerifier.create(provider.provision(spec))
            .assertNext(resource ->
                    assertThat(resource.databaseName())
                            .isEqualTo(expectedDatabaseName(spec)))
            .verifyComplete();

    assertThat(countDatabase(expectedDatabaseName(spec)))
            .isEqualTo(1);
}
~~~

This is pseudocode; helpers and record accessors depend on your implementation. Tests must verify both provider results and the actual database count.

Binding tests must connect with the returned credentials, execute a valid SELECT query, and then attempt to access another database or run administrative commands and confirm they are denied. Do not merely check that the JSON response has a password field.

## 18. Testing the OSB Contract over HTTP

In addition to provider integration tests, call broker endpoints just like a real platform:

- GET /v2/catalog returns the right service and plans.
- PUT /v2/service_instances/{instance_id} provisions sync/async per capability.
- GET /v2/service_instances/{instance_id}/last_operation returns the appropriate state.
- PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} returns credentials.
- DELETE binding revokes the role.
- PATCH instance is supported only if permitted by the API version and framework contract.
- DELETE instance deprovisions per OSB semantics.

Use WebTestClient for the reactive web stack or an HTTP test client matching your Spring setup. Verify API version headers, status codes, JSON bodies, operation keys, and error codes. Do not assume the PATCH/update endpoint exists in every OSB API version; verify what your framework version and broker contract support.

## 19. Running Locally with Containers

A local environment can include:

- A PostgreSQL container acting as the provider cluster.
- A separate PostgreSQL database for broker metadata if needed.
- The Spring Boot broker application.
- Secrets/configuration for the admin connection.
- Test runner using Testcontainers.

Steps to run:

1. Start the PostgreSQL test cluster.
2. Create a least-privilege admin role for the adapter.
3. Configure the broker to connect over a private Docker network.
4. Run migrations for the broker state store.
5. Start the broker and verify health/readiness.
6. Call GET catalog.
7. Send provision and wait for the operation to complete.
8. Use psql or a client to inspect the physical database.
9. Send bind, connect using the credentials, and verify permissions.
10. Send unbind/deprovision and verify the role/database have been reclaimed.

Never expose the PostgreSQL admin port to a public network. If you must publish a port for local development, bind to loopback and use dedicated local-only secrets.

## 20. Deploying on Kubernetes

When deploying:

- Run the HTTP broker and workers separately if independent scaling is needed.
- Store admin credentials in a secret manager or an encrypted, RBAC-restricted Kubernetes Secret.
- Use NetworkPolicies allowing only the broker/workers to connect to the PostgreSQL provider.
- Configure TLS verify-full and proper CA trust.
- Set resource requests/limits and bounded connection pools.
- Configure appropriate readiness/liveness probes.
- Have workers stop claiming new operations on graceful shutdown.
- Persist operations/outbox durably so Pod restarts lose no work.
- Use expand-and-contract database migrations if old/new workers run concurrently.
- Maintain backup/restore drills and rotation procedures for admin/binding credentials.

If the PostgreSQL provider is external to the cluster, use private endpoints/VPN/peering and egress policies. Never widen network access just to work around a transient connectivity issue.

## 21. Observability and Operations

Track the following metrics:

- Provision/update/deprovision duration and success rate.
- Number of PENDING/RUNNING/RETRY_WAIT operations and oldest operation age.
- Number of databases/roles created and reclaimed.
- Number of active bindings by plan/tenant scope.
- PostgreSQL connection count, pool saturation, query latency, and error rate.
- Committed/reserved quota and quota rejections.
- Provider timeouts, permission denied errors, deadlocks, and too-many-connections errors.
- Number of orphaned databases/roles detected by reconciliation.

Logs should include correlation ID, instance ID, binding ID, operation ID, and provider request reference. Never log passwords, full connection URIs with secrets, or raw admin configuration. Metric labels must not include high-cardinality instance IDs/tenant IDs.

Periodic reconciliation compares broker mappings against PostgreSQL database/role inventory. Never automatically drop a database/role solely because a mapping was missing in one scan; verify ownership, grace periods, and operation history before cleanup.

## 22. Extending the Provider Adapter to Redis

If choosing Redis cache instead of PostgreSQL, keep the OSB lifecycle/application services unchanged and swap the provider adapter:

| PostgreSQL | Redis |
|---|---|
| Database per instance | Key namespace or Redis database/cluster per isolation policy |
| Role per binding | ACL user per binding |
| GRANT privileges | ACL command/key patterns |
| Database connection credentials | Redis endpoint, username, password, TLS |
| Database size/connection policy | Memory, eviction, connection, and throughput policies |
| DROP DATABASE | Delete namespace or reclaim dedicated cache resource |
| PostgreSQL inventory | Redis keyspace, ACL users, and cluster inventory |

Redis logical database indexes do not by themselves provide strong security boundaries between tenants. For strict isolation, consider ACL key patterns, dedicated instances/clusters, or appropriate managed Redis databases. Never return admin/default user credentials for a binding.

A Redis provider adapter still requires idempotency, secret rotation, ACL user revocation, quota, operation state, and reconciliation. The OSB protocol, catalog, plan validation, operation store, outbox, and observability layers can all be reused.

## 23. Capstone Acceptance Criteria

The capstone is considered complete when you can demonstrate:

- The platform fetches the catalog with stable service and plans.
- Provisioning creates exactly one logical database per instance ID.
- Retrying the same request does not create a second database.
- Async operations are durably persisted and last_operation reflects progress.
- Binding creates a dedicated role and credentials connect to the exact database.
- Binding A cannot access database B.
- Unbinding revokes privileges and credentials stop working per policy.
- Updates apply only attributes genuinely supported by the provider.
- Deprovisioning deletes the owner-verified database and releases quota after verification.
- Worker restarts/timeouts do not lose operations or create duplicate resources.
- Admin credentials never appear in logs or responses.
- The test suite includes unit, provider integration, and OSB HTTP contract tests.
- Basic documentation covers deployment, backups, secret rotation, and troubleshooting.

## 24. Common Mistakes When Integrating a Real Provider

- Using PostgreSQL superuser credentials for all bindings.
- Using request databaseName to concatenate SQL identifiers.
- Assuming CREATE DATABASE can roll back inside a standard transaction.
- Creating roles without designing grant and session revocation workflows.
- Omitting default privileges so existing bindings cannot access tables created later.
- Granting overly broad CREATE/owner permissions to runtime users.
- Assuming separate logical databases equal cluster isolation.
- Advertising hard storage quotas without an enforcement mechanism.
- Retrying CREATE DATABASE after a timeout without describing the resource.
- Returning 202 before the operation/outbox is committed.
- Storing plaintext passwords or logging credentials.
- Dropping databases by display name instead of a verified external mapping.
- Testing only with mock providers and missing SQL/grant bugs.
- Treating Redis logical DB indexes as a substitute for ACL/isolation policies.

## Conclusion

The PostgreSQL integration capstone validates the full service broker lifecycle: the catalog publishes plans, provisioning creates databases, binding issues dedicated roles, unbinding revokes privileges, updates modify supported configurations, and deprovisioning deletes owner-verified resources. The design requires a dedicated provider adapter, durable operations/outbox, quota reservations, idempotency, secret management, and reconciliation to handle timeouts or worker restarts safely. One PostgreSQL logical database per instance is a practical implementation for learning the end-to-end flow, though it does not replace cluster isolation and hard storage quotas if a product requires those guarantees. When switching to Redis, keep the OSB application flow intact and replace the provider adapter with an ACL/keyspace lifecycle meeting the same isolation, credential, and reconciliation requirements.
