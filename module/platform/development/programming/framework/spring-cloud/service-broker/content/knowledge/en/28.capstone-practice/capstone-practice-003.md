# Adding Bindings with Dedicated Credentials and Verifying Access Revocation

In this comprehensive hands-on exercise, you will extend a Spring Cloud Service Broker that already has a PostgreSQL service instance to support multiple consumers sharing one instance, with each consumer receiving its own set of credentials. You will create bindings for two applications, verify that each binding grants only the required permissions, then unbind one application and prove that its credentials can no longer access the database while the other binding continues to work.

This is a capstone covering the full binding lifecycle in the Open Service Broker API (OSB API): receiving requests, validating the instance, creating a principal/credential at the provider, persisting binding state, returning connection information, revoking credentials upon unbinding, and reconciling results after failures. With `SPRING_CLOUD_SERVICE_BROKER`, the goal is not merely returning JSON with a username/password. The broker must prove that credentials are created per `binding_id`, do not grant excessive privileges, do not leak secrets, and are genuinely disabled when the binding is revoked.

## 1. Scenario and Objectives

Suppose the platform has provisioned a PostgreSQL service instance named `orders-db`. Two applications need to access this instance:

- `orders-api` needs read/write permissions for business data.
- `orders-reporting` only needs read permissions to run reports.

The broker creates two independent bindings:

| Component | Binding A | Binding B |
|---|---|---|
| Consumer | `orders-api` | `orders-reporting` |
| `binding_id` | `binding-api-001` | `binding-report-002` |
| Database role/login | `sb_ba_...` | `sb_bb_...` |
| Permissions | SELECT, INSERT, UPDATE on the application schema | SELECT on the application schema |
| Secret | Dedicated password A | Dedicated password B |
| Initial state | `ACTIVE` | `ACTIVE` |

When unbinding Binding A, the broker must disable login A and terminate active sessions according to policy. Binding B continues to have access. The service instance `orders-db` remains in the `AVAILABLE` state; data and other consumers are not deleted.

### Target Outcomes

1. Both bindings have distinct `binding_id`, principal, and secret values.
2. Each principal's permissions match its consumer policy.
3. Retrying the same binding ID does not create additional users or credentials.
4. Unbinding A revokes A's access without affecting B.
5. Tests confirm A is denied, B still has access, and the instance still exists.

## 2. Prerequisites and Scope

Before starting, you need:

- A Spring Cloud Open Service Broker server that already publishes a catalog and PostgreSQL service.
- A successfully provisioned service instance with an external database ID/endpoint and `AVAILABLE` state.
- A provider adapter capable of creating, verifying, and revoking database users or credentials.
- A test database containing an `app` schema and non-sensitive data tables.
- Broker credentials and provider credentials loaded from a secure secret store/environment.
- An isolated test environment, such as PostgreSQL Testcontainers or a staging database containing no production data.

This exercise focuses on binding credentials. Do not deprovision the instance while verifying unbinding. Do not use a database owner/superuser account as application credentials.

## 3. Architecture and Data Flow

The broker acts as an intermediary between the platform and the provider. The platform sends `PUT` to create a binding; the broker verifies the instance, creates a dedicated principal at the provider, stores the mapping, and returns credentials. When the platform sends `DELETE`, the broker revokes that principal and updates the binding state.

```mermaid
sequenceDiagram
    autonumber
    participant Platform as OSB Platform
    participant Broker as Spring Cloud Broker
    participant DB as Broker Database
    participant Provider as PostgreSQL Provider
    participant Vault as Secret Store
    participant AppA as orders-api
    participant AppB as orders-reporting

    Platform->>Broker: PUT binding-api-001
    Broker->>DB: Validate instance + reserve binding ID
    Broker->>Provider: Create login A + least-privilege grants
    Provider-->>Broker: Principal A created
    Broker->>Vault: Store secret A
    Vault-->>Broker: Secret reference A
    Broker->>DB: Save ACTIVE binding A
    Broker-->>Platform: 201 + credentials A
    Platform->>AppA: Deliver credentials A
    AppA->>Provider: Connect as A
    Provider-->>AppA: Access allowed
    Platform->>Broker: PUT binding-report-002
    Broker->>Provider: Create login B + read-only grants
    Broker-->>Platform: 201 + credentials B
    Platform->>AppB: Deliver credentials B
    AppB->>Provider: Connect as B
    Provider-->>AppB: Read allowed
    Platform->>Broker: DELETE binding-api-001
    Broker->>Provider: Disable/revoke login A
    Broker->>Provider: Terminate sessions for A
    Broker->>DB: Mark binding A REVOKED
    Broker-->>Platform: Unbind completed
    AppA->>Provider: Reconnect using A
    Provider-->>AppA: Authentication denied
    AppB->>Provider: Connect using B
    Provider-->>AppB: Read still allowed
```

The secret store is an optional architectural component. If the broker does not need to retrieve the password again after returning the response, it can store only a secret reference and avoid storing plaintext passwords in the database. However, the broker still needs a way to handle retries with the same `binding_id` without creating a second credential or returning a secret that no longer exists.

## 4. Understanding OSB API Bind and Unbind Requests

### Creating a Binding

The platform calls an endpoint of the form:

```http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
X-Broker-API-Version: 2.14
Content-Type: application/json
```

The body can contain fields such as `service_id`, `plan_id`, `app_guid`, `bind_resource`, `parameters`, and `context`, depending on the API version and binding type. Abbreviated example:

```json
{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-standard-plan",
  "app_guid": "orders-api-guid",
  "bind_resource": {
    "app": "orders-api"
  },
  "parameters": {
    "access": "read-write"
  }
}
```

`binding_id` is in the URL and serves as the stable identifier for the binding. The broker must not generate a new ID for the same logical request merely because the platform retried. The `app_guid`/consumer context must be validated against the platform contract; never trust a client-supplied app name as proof of authorization.

### Binding Response

When binding creation succeeds, the broker returns the information needed for the consumer to connect. Example:

```json
{
  "credentials": {
    "hostname": "postgres.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "sb_ba_a1b2c3d4",
    "password": "<generated-secret>",
    "sslmode": "verify-full"
  }
}
```

Do not use the password in this example as a real credential. Do not write this response body to logs. If the broker provides a binding retrieval endpoint, it must be protected according to the capabilities and semantics of the supported OSB API version.

### Revoking a Binding

The platform calls:

```http
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}
X-Broker-API-Version: 2.14
```

The broker must revoke the exact principal/credential associated with `binding_id`. Do not delete the database or credentials belonging to other bindings. Unbind and deprovision are two separate operations; this exercise concludes once Binding A has been revoked and Binding B continues working.

## 5. Binding Data Model

The broker needs to store the mapping between binding ID, service instance, consumer, provider principal, and secret reference. Never store raw passwords in the binding table.

Conceptual schema example:

```sql
CREATE TABLE service_binding (
    binding_id VARCHAR(255) PRIMARY KEY,
    instance_id VARCHAR(255) NOT NULL,
    consumer_id VARCHAR(255) NOT NULL,
    service_id VARCHAR(255) NOT NULL,
    plan_id VARCHAR(255) NOT NULL,
    access_profile VARCHAR(40) NOT NULL,
    provider_principal_id VARCHAR(255),
    provider_username VARCHAR(128) NOT NULL,
    secret_reference VARCHAR(512),
    state VARCHAR(40) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE INDEX ix_binding_instance
    ON service_binding(instance_id);

CREATE UNIQUE INDEX uq_provider_binding_principal
    ON service_binding(provider_principal_id);
```

An actual schema must specify that `provider_principal_id` may be null during creation, the uniqueness scope per provider/account, and how fingerprints are stored. If provider usernames must be unique within a database server, create the corresponding unique constraint. Never include `password`, tokens, or full connection strings in this table.

### State Machine

```mermaid
stateDiagram-v2
    [*] --> CREATING
    CREATING --> ACTIVE: principal + secret persisted
    CREATING --> CREATE_FAILED: permanent failure
    CREATING --> RECONCILIATION_REQUIRED: provider outcome unknown
    ACTIVE --> REVOKING: unbind accepted
    REVOKING --> REVOKED: access disabled and verified
    REVOKING --> RECONCILIATION_REQUIRED: provider result unknown
    RECONCILIATION_REQUIRED --> ACTIVE: create outcome recovered
    RECONCILIATION_REQUIRED --> REVOKED: revoke outcome verified
```

Do not transition to `ACTIVE` before the provider principal and secret reference have been persisted successfully. Do not transition to `REVOKED` solely because a revoke request was sent; access state must be verified according to policy.

## 6. Generating Dedicated Credentials per Binding

Each binding needs an independent principal. Never share a single database username/password across all applications, even when they access the same service instance.

### Generating a Stable Username

A username can be constructed from a normalized binding ID combined with a short hash to avoid invalid characters and avoid exposing consumer information:

```text
sb_{binding-prefix}_{stable-hash}
```

Example:

```text
binding-api-001     -> sb_ba_a1b2c3d4
binding-report-002  -> sb_bb_7e8f9a10
```

Do not truncate binding IDs arbitrarily because two different IDs could yield the same username. Use a hash long enough for system scale, store the full mapping in the database, and handle unique conflicts. Usernames should not contain emails, person names, or sensitive tenant data.

### Generating Random Passwords

Use a cryptographically secure random generator; never use timestamps, plain UUIDs, or binding names as passwords.

```java
public final class BindingSecretGenerator {
    private final SecureRandom secureRandom = new SecureRandom();
    private static final char[] ALPHABET =
            "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789-_".toCharArray();

    public String generate(int length) {
        if (length < 32) {
            throw new IllegalArgumentException("Secret length must be at least 32");
        }
        char[] value = new char[length];
        for (int i = 0; i < length; i++) {
            value[i] = ALPHABET[secureRandom.nextInt(ALPHABET.length)];
        }
        return new String(value);
    }
}
```

This is an illustrative example. In a real application, check provider charset requirements, store secrets via a secret manager, restrict access lifetime, and ensure returned values are never logged. If using a password generator from a vetted security library, prefer reusing it rather than writing your own algorithm.

## 7. Enforcing Least Privilege at the Provider

Two bindings do not just need different passwords; their access permissions must also match the consumer.

Example with PostgreSQL:

```sql
-- Group role containing only the read/write permissions needed by the API application.
CREATE ROLE orders_app_rw NOLOGIN;
GRANT CONNECT ON DATABASE orders TO orders_app_rw;
GRANT USAGE ON SCHEMA app TO orders_app_rw;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA app TO orders_app_rw;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app TO orders_app_rw;

-- Read-only group role for the reporting application.
CREATE ROLE orders_app_ro NOLOGIN;
GRANT CONNECT ON DATABASE orders TO orders_app_ro;
GRANT USAGE ON SCHEMA app TO orders_app_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO orders_app_ro;

-- Dedicated principal for each binding.
CREATE ROLE sb_ba_a1b2c3d4 LOGIN PASSWORD '<random-secret-A>';
GRANT orders_app_rw TO sb_ba_a1b2c3d4;

CREATE ROLE sb_bb_7e8f9a10 LOGIN PASSWORD '<random-secret-B>';
GRANT orders_app_ro TO sb_bb_7e8f9a10;
```

This example should be adapted to your actual database, schema, and policy. A binding login role should not own the database, schema, or tables. Ownership should belong to a dedicated administrative role not used for application connections. For tables created in the future, configure default privileges for the appropriate owner role; otherwise, binding permissions may apply only to existing tables.

Example of default privileges for new tables created by `orders_owner`:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE orders_owner IN SCHEMA app
    GRANT SELECT, INSERT, UPDATE ON TABLES TO orders_app_rw;

ALTER DEFAULT PRIVILEGES FOR ROLE orders_owner IN SCHEMA app
    GRANT SELECT ON TABLES TO orders_app_ro;
```

Never grant `SUPERUSER`, `CREATEDB`, `CREATEROLE`, or owner privileges to a binding login. Do not grant permissions on other schemas if the consumer does not need them. If the provider is not PostgreSQL, the adapter must map the access profile to an IAM role, API key scope, or equivalent ACL.

## 8. Designing the Provider Adapter

The application service should not assemble SQL or call provider HTTP APIs directly inside controllers. Create a port describing binding operations:

```java
public interface BindingCredentialProvider {
    CreatedBindingPrincipal createPrincipal(
            BindingPrincipalSpec spec,
            String idempotencyKey);

    RevocationResult revokePrincipal(
            String providerPrincipalId,
            String idempotencyKey);

    AccessVerification verifyAccess(
            String providerPrincipalId);
}
```

These records are illustrative internal models. A PostgreSQL adapter implements them using JDBC/R2DBC or the appropriate provider API; other cloud adapters can create IAM users, scoped tokens, or role bindings. Do not let the service layer depend on vendor-specific API names.

The provider adapter must:

- Verify the instance external ID and account/region before creating a principal.
- Create the principal from a stable binding ID.
- Assign only access profiles authorized by the broker.
- Use parameterized queries for data values; identifiers must be safely validated/quoted since SQL parameters cannot substitute for identifiers.
- Never write passwords into logs or exception messages.
- Support lookup/reconciliation if the provider times out after a side effect.
- Revoke the exact binding's principal and verify access has been removed.

## 9. Application Service for Bind

The bind flow should separate validation, state persistence, provider side effects, and mapping completion. The pseudocode below illustrates orchestration; exact class/API names must match the Spring Cloud Open Service Broker version in use.

```java
public BindingResult bind(CreateBindingCommand command) {
    ServiceInstance instance = instanceRepository
            .findById(command.instanceId())
            .orElseThrow(InstanceNotFoundException::new);

    validateBindable(instance, command);
    validateConsumerScope(instance, command.consumer());

    String fingerprint = fingerprint(command);
    Optional<ServiceBinding> existing =
            bindingRepository.findById(command.bindingId());

    if (existing.isPresent()) {
        return replayOrReject(existing.get(), fingerprint);
    }

    ServiceBinding binding = bindingRepository.reserve(
            command, fingerprint, BindingState.CREATING);

    String idempotencyKey = "bind:" + command.bindingId();
    String password = secretGenerator.generate(40);
    String username = usernameFactory.forBinding(command.bindingId());

    CreatedBindingPrincipal principal = provider.createPrincipal(
            new BindingPrincipalSpec(
                    instance.externalResourceId(),
                    username,
                    password,
                    command.accessProfile()),
            idempotencyKey);

    SecretReference secretRef = secretStore.put(
            command.bindingId(), password);

    ServiceBinding active = binding.activate(
            principal.id(), username, secretRef);
    bindingRepository.save(active);

    return BindingResult.from(active, secretStore.read(secretRef));
}
```

This is pseudocode to show sequence, not production-ready copy-paste code. Transaction boundaries and race conditions must be resolved:

1. Reserve the binding ID using a unique constraint before provider side effects.
2. On a duplicate-key insert error, read the existing record and compare fingerprints.
3. Do not hold a DB transaction open while calling the provider or secret manager.
4. Use a stable idempotency key for the provider.
5. If the provider creates a principal but secret store/DB fails, transition to reconciliation; do not create a new principal on retry.
6. Only return a response after the principal, secret reference, and binding state are durably persisted for recovery.
7. If the response is lost after the binding becomes ACTIVE, retries with the same binding ID must replay the result according to the designed secret retrieval policy.

If plaintext secrets cannot be stored, the secret manager must allow retrieval by reference within a valid window or have an explicit rotation/reissue workflow. Never generate a second credential on every platform retry.

## 10. Integrating with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides an abstraction for service instance bindings and translates OSB HTTP requests into service implementation calls. Depending on the library version, request/response models and interface methods may differ. Use the exact SPI of your project's dependency; keep business logic in the application service and let the adapter translate OSB requests into internal commands.

The adapter flow should:

- Extract `instance_id` and `binding_id` from the path.
- Read service ID/plan ID/consumer/parameters from the request model.
- Validate the `bindable` capability and instance state.
- Call `BindingApplicationService.bind(...)`.
- Map credentials and binding metadata to the library's response model.
- For unbinding, call `BindingApplicationService.unbind(...)` and map the result per the OSB contract.

Do not create a duplicate controller for `/v2/service_instances/**/service_bindings/**` when using Spring Cloud's server adapter. Doing so can bypass framework validation, API version negotiation, or response mapping.

## 11. Handling Bind Retries and Idempotency

The platform may resend PUT binding if the response is lost. The broker needs to identify repeated requests by `binding_id` and a fingerprint of semantically meaningful content.

| Case | Expected Behavior |
|---|---|
| Same binding ID, same instance/consumer/access profile | Return existing binding result or resume in-progress operation; do not create a new principal. |
| Same binding ID but different instance | Conflict; do not reassign the binding to a new instance. |
| Same binding ID but different consumer | Conflict; do not return the previous consumer's credentials. |
| Same binding ID but different access profile | Treat as a different request; require an update flow or return conflict per policy. |
| Provider timeout after creating principal | Lookup by idempotency key/username/ownership tag before retrying. |
| Secret store saved but DB not committed | Reconcile secret reference with binding reservation and provider principal; do not create new credentials. |

The fingerprint should include the instance ID, service/plan, consumer identity, and normalized access profile. Do not include the password in the fingerprint. Use a unique constraint on `binding_id`; `SELECT` before `INSERT` is insufficient against two concurrent requests.

## 12. Storing and Returning Credentials Safely

Binding responses contain sensitive information. Apply these principles:

- Passwords are generated with a CSPRNG and have sufficiently high entropy.
- Only a secret manager or encrypted secret store holds recoverable secret values.
- The binding database stores only `secret_reference`, never plaintext passwords.
- Never log response JSON, request bodies, SQL containing passwords, or Authorization headers.
- TLS is enabled between platform, broker, and provider.
- Credentials have appropriate scope and lifetime; never use provider admin credentials as app credentials.
- Only authorized consumers receive binding credentials.
- A secret reference must not be treated as a secret if it can be accessed without authorization.
- Have a rotation/revocation procedure ready when credential exposure is suspected.

Even if the platform stores credentials in its own service binding objects, the broker must still manage provider-side principals and cleanup. Deleting a local Secret/credential on the platform does not automatically revoke permissions in the database provider.

## 13. Unbind: Actually Revoking Access

When receiving DELETE for Binding A, the broker must:

1. Find the binding by `binding_id` and verify it belongs to the `instance_id` in the path.
2. Check state; if already `REVOKED`, handle idempotently per the OSB contract.
3. Transition the binding to `REVOKING` and record operation/audit intent.
4. Call the provider to revoke the exact `provider_principal_id`.
5. Prevent new logins, revoke roles/tokens/ACLs, and terminate active sessions if required by policy.
6. Verify the principal no longer has access.
7. Delete/expire the secret reference or mark it unreadable.
8. Transition the binding to `REVOKED` and record the timestamp.
9. Return the unbind response per the OSB API version.

### PostgreSQL: Disabling Login and Terminating Sessions

With a dedicated login role per binding, an illustrative procedure is:

```sql
ALTER ROLE sb_ba_a1b2c3d4 NOLOGIN;

SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE usename = 'sb_ba_a1b2c3d4'
  AND pid <> pg_backend_pid();

REVOKE orders_app_rw FROM sb_ba_a1b2c3d4;
DROP ROLE sb_ba_a1b2c3d4;
```

`NOLOGIN` prevents new sessions; terminating sessions stops previously opened connections. `REVOKE` removes group role membership. `DROP ROLE` succeeds only when the role owns no objects and has no unresolved dependencies. In this design, binding logins must never own databases/schemas/tables. If the provider cannot terminate sessions or revoke immediately, explicitly document those limitations and revocation delays in the service contract.

Never execute SQL by arbitrarily concatenating usernames from requests. Role names must be generated by a factory that validates characters and quotes identifiers properly; parameter binding generally does not apply directly to SQL identifiers.

### Why Simply Deleting a Secret Is Not Enough

If the broker only deletes a Kubernetes Secret or returns a successful unbind response while the database user still exists, previously exposed credentials can still be used. Revocation must happen at the provider. Deleting the Secret on the platform is supplementary cleanup, not proof that provider access has been revoked.

## 14. Verifying Access After Unbind

This is a mandatory part of the capstone. Do not merely check that the binding record transitioned to `REVOKED`; test actual connections to the provider using the credentials before and after unbinding.

### Before Unbind

For Binding A (read-write), verify:

- Successful connection to the `orders` database.
- Can SELECT test data.
- Can INSERT/UPDATE a record in the test schema if permitted by policy.
- Cannot perform administrative actions such as creating roles or creating databases.

For Binding B (read-only), verify:

- Successful connection.
- SELECT succeeds.
- INSERT/UPDATE/DELETE are rejected.

### After Unbinding Binding A

- New connections using username/password A are rejected.
- If policy requires terminating open sessions, A's existing session has been terminated and subsequent queries fail.
- Binding B still connects and SELECT succeeds.
- Binding B is still denied when attempting writes.
- The service instance remains `AVAILABLE`.
- The database and data are not deleted.
- The broker no longer returns secret A via any retry/retrieval path.

Verification example using `psql`:

```bash
PGPASSWORD="$BINDING_A_PASSWORD" psql \
  "host=$DB_HOST port=5432 dbname=orders user=$BINDING_A_USER sslmode=verify-full" \
  -c 'SELECT 1'
```

After unbinding, the command using credentials A must fail when attempting a new connection. Use test environment variables or secret injection; never place real passwords directly in shell history, source code, or CI logs.

Verifying Binding B:

```bash
PGPASSWORD="$BINDING_B_PASSWORD" psql \
  "host=$DB_HOST port=5432 dbname=orders user=$BINDING_B_USER sslmode=verify-full" \
  -c 'SELECT count(*) FROM app.orders'
```

To verify read-only permissions, attempt a write operation on a test table and confirm the provider rejects it. Never run destructive statements against real data to test permissions.

## 15. Distinguishing Credential Revocation from Session Termination

Some providers only block new connections when credentials are revoked; previously authenticated sessions may continue running. For strict security requirements, the broker must define exact semantics:

| Mechanism | Effect | Limitation |
|---|---|---|
| Change password | Old credential cannot authenticate new sessions | Already open sessions may remain active. |
| Disable login/user | Prevents new logins | May not terminate current sessions. |
| Revoke role/ACL | Removes permissions granted via role/ACL | Current sessions and authorization caches depend on provider. |
| Terminate active session | Closes open connections | Requires appropriate admin privileges; connection pools may reconnect if credentials remain valid. |
| Delete principal | Deletes identity | May fail if the identity owns objects or has dependencies. |

Acceptance criteria must explicitly state whether "revocation" means blocking new logins only or also terminating existing sessions. For databases, test both if the service contract promises immediate revocation.

## 16. Automated Testing

### Unit Tests for the Application Service

Required tests:

1. If the instance does not exist, bind is rejected and the provider is not called.
2. If the instance is not `AVAILABLE`, bind is rejected.
3. If the service is not bindable, bind is rejected.
4. Binding A and B create two distinct provider principals.
5. Binding A receives the read-write access profile; B receives read-only.
6. Same binding ID and same fingerprint do not create a second principal.
7. Same binding ID with a different consumer causes a conflict.
8. Provider timeout after a side effect triggers reconciliation without creating duplicate principals.
9. Unbind A calls revoke with principal ID A, not B.
10. Repeated unbind does not error or delete another principal.
11. If provider revoke fails, the binding is not marked `REVOKED`.
12. Secrets do not appear in logs/error responses.

Mockito example:

```java
@Test
void unbind_revokes_only_the_requested_binding_principal() {
    ServiceBinding bindingA = activeBinding(
            "binding-api-001", "instance-123", "principal-a");
    when(bindingRepository.findById("binding-api-001"))
            .thenReturn(Optional.of(bindingA));

    bindingService.unbind("instance-123", "binding-api-001");

    verify(provider).revokePrincipal(
            eq("principal-a"), eq("unbind:binding-api-001"));
    verify(provider, never()).revokePrincipal(
            eq("principal-b"), anyString());
}
```

Method names and parameter types are illustrative; the essential part is asserting that the exact right principal is revoked.

### Integration Tests with PostgreSQL

Use PostgreSQL Testcontainers or a dedicated test database to verify actual permissions:

- Create a test database/schema and read-write/read-only group roles.
- Call the bind service to create principals A and B.
- Open connections A and B using the returned credentials.
- Verify the respective read/write permissions.
- Call unbind A.
- Attempt a new connection as A and confirm it is denied.
- If session termination is promised, hold an open session for A before unbinding and verify it is closed.
- Reconnect as B and confirm reads still succeed.
- Verify the instance still exists and its state is unchanged.
- Clean up the test database after tests finish.

Do not use a mock provider to claim that access revocation has been proven. Mocks only verify the broker calls the right port; integration tests prove the provider actually rejects the credentials.

## 17. Handling Partial Failures and Recovery

Bind/unbind spans multiple systems, so no single ACID transaction covers the broker database, secret manager, and provider. Prepare for failure windows:

| Failure Point | Possible State | Recovery Strategy |
|---|---|---|
| Provider creates principal, broker times out before saving ID | Principal exists but mapping is missing | Lookup by idempotency key/username/ownership tag and persist mapping. |
| Provider creates principal, secret store write fails | Principal exists without secret reference | Retry with the same provider key or revoke the created principal; do not create a new user. |
| Secret store write succeeds, DB commit fails | Orphaned secret or binding not ACTIVE | Reconcile secret reference with binding reservation and provider principal. |
| Provider revoke succeeds, broker fails to save state | Credentials are invalid but binding remains `REVOKING` | Verify provider state then persist `REVOKED`. |
| Provider revoke times out | Outcome unknown | Lookup/verify; do not mark succeeded or create new credentials. |
| Broker returns response but platform misses it | Platform retries with same binding ID | Replay stored binding according to secret retrieval policy. |

Use operation/audit records and stable idempotency keys. When provider state is undetermined, mark `RECONCILIATION_REQUIRED` instead of assuming success or failure. Reconciliation must verify ownership before any revoke action.

## 18. Security and Operations Checklist

- Every `binding_id` has its own provider principal and credentials.
- Credentials are generated via a CSPRNG and contain no sensitive identifying information.
- Access profiles are allowlisted per service/plan; consumers cannot request arbitrary permissions.
- Database logins do not own schemas/tables and have no administrative privileges.
- Binding records store only secret references, never plaintext passwords.
- Provider credentials used by the broker are separate from app binding credentials.
- The broker verifies instance, consumer, and tenant scope before bind/unbind.
- Retrying with the same binding ID does not create a new principal.
- Unbinding revokes only the principal of the requested binding.
- `NOLOGIN`/revoke is paired with session termination if required by the service contract.
- The broker marks `REVOKED` only after verifying provider state.
- Secret A cannot be retrieved after the binding has been revoked.
- Binding B continues working after unbinding A.
- The service instance is not deprovisioned when unbinding only one consumer.
- Logs, traces, and events contain no passwords/tokens/connection strings.
- Audit events record bind, unbind, principal ID, and actor/scope.
- Alerts fire when revoke fails or a binding stays in `REVOKING` too long.

## 19. Capstone Acceptance Criteria

The capstone is considered complete when all of the following steps can be demonstrated in a test environment:

| ID | Criterion | Required Evidence |
|---|---|---|
| AC-01 | PostgreSQL instance in ready state | Instance record and provider resource exist. |
| AC-02 | Create Binding A for `orders-api` | OSB bind response contains credentials A. |
| AC-03 | Create Binding B for `orders-reporting` | OSB bind response contains credentials B distinct from A. |
| AC-04 | Two independent principals | Provider query shows two distinct users/identities. |
| AC-05 | Correct least privilege | A reads/writes per policy; B is read-only; neither has admin rights. |
| AC-06 | Retry Binding A | Same binding ID does not create a second principal. |
| AC-07 | Unbind A | Binding A transitions to `REVOKED` after provider verification. |
| AC-08 | Credentials A rejected | New connections with A fail; old sessions are terminated if promised by policy. |
| AC-09 | Binding B unaffected | B still connects and SELECT succeeds. |
| AC-10 | Instance still active | Instance stays `AVAILABLE`; database and data remain intact. |
| AC-11 | Secrets protected | No passwords in regular databases, logs, Git, or test reports. |
| AC-12 | Partial failure recovery | Timeout after provider side effect and reconciliation tests pass. |

## 20. Practicing Results Report

Upon completion, record the following non-sensitive information:

- Broker version and OSB API version used in testing.
- Mocked service ID, plan ID, and instance ID.
- The two binding IDs and their corresponding access profiles.
- Created provider principal IDs (do not record passwords).
- Permission verification results before unbinding.
- Unbind operation ID and outcome.
- New connection attempt result using credentials A after revocation.
- Connection result using credentials B after revoking A.
- Final state of the instance and both bindings.
- Retry, timeout, and reconciliation test results.

Never attach passwords, tokens, full connection strings, or output containing secrets to the report. If you need to prove credentials differ, report only usernames/principal IDs or sanitized fingerprints; never print secrets to the screen.

## 21. Extensions Beyond the Capstone

After completing the baseline exercise, you can extend it:

- Support credential rotation for one binding without disrupting other bindings.
- Automatically detect bindings without active consumers and propose cleanup.
- Support multiple provider adapters such as PostgreSQL, Redis ACLs, or cloud IAM scoped tokens.
- Add an audit trail and approval policy for write/admin permissions.
- Execute unbinds via an internal asynchronous workflow if provider revocation takes long, while adhering to OSB endpoint/version semantics.
- Add chaos tests for post-revoke timeouts, database failover, and secret manager unavailability.
- Build a dashboard for binding counts, revoke latency, active credentials, and reconciliation backlog.

The most important takeaway of this capstone is proving that access is actually granted and revoked at the provider, not merely toggling a record inside the broker. When each binding has a dedicated principal, least-privilege policy, secure secret reference, and verified unbind workflow, the broker can revoke one consumer without disrupting remaining consumers or the shared service instance.
