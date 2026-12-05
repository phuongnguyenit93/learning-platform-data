# Provisioning dedicated accounts per binding or controlled sharing

## Context

In the Open Service Broker API (OSB API), a service instance is a resource provisioned for an application or usage scope. A binding creates the association between that instance and a consumer, usually an application needing to connect to a database, cache, message broker, or external service. The broker returns connection details and credentials in the response of the binding creation operation.

A single service instance may be used by multiple applications or multiple components of the same application. In that case, the broker must choose how to issue access identities:

- **Dedicated account per binding:** each binding has its own principal, user, or credentials, with permissions scoped to that consumer's needs.
- **Controlled sharing:** multiple bindings share a backend identity or common permission group, while the broker still manages usage scope, secrets, mappings, and revocability.

This decision directly impacts security, auditing, independent revocation, secret rotation operations, and provider adapter complexity. In a service broker implemented with Spring Cloud Open Service Broker, credential issuance logic should reside in the application service and infrastructure adapters; the OSB layer only accepts the request model and returns the response model per contract.

## 1. Binding is the consumer authorization boundary

The Platform creates a binding by sending a request to the endpoint:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

Where:

- service instance ID identifies the resource the consumer wants to use.
- binding ID identifies a specific link between the instance and consumer.
- the request may contain app GUID, `bind_resource`, `parameters`, and `context` depending on the platform.
- the response returns the connection details needed by the consumer, usually inside the `credentials` field.

Example response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "host": "db.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "orders_binding_a81f",
    "password": "<generated-secret>",
    "sslmode": "verify-full"
  }
}
~~~

The actual response depends on the service type and schema expected by the consumer. The example above illustrates a database binding; the broker returns only the attributes needed for the consumer to connect. Do not include unnecessary internal details or secrets of provider administrative accounts in the response.

A binding is an authorization unit with its own lifecycle. When the Platform requests an unbind, the broker must know precisely which credential, role, token, or mapping belongs to that binding so it can revoke the exact scope.

## 2. Dedicated account per binding model

In this model, each binding is issued its own principal at the provider. If a database instance has three bindings, the broker creates three independent users or credentials:

~~~text
Service instance: orders-db
  |
  +-- binding-api
  |     +-- database role: orders_api_a81f
  |     +-- secret: secret-api
  |
  +-- binding-worker
  |     +-- database role: orders_worker_c920
  |     +-- secret: secret-worker
  |
  +-- binding-report
        +-- database role: orders_report_4b12
        +-- secret: secret-report
~~~

The accounts can access the same database while receiving different permissions. The API may be allowed to read and write certain tables; the worker has permission to update processing states; reporting is restricted to reading published data.

### Provisioning workflow

1. Receive the binding request and identify the service instance.
2. Verify the instance is in a bindable state.
3. Verify caller, Platform scope, app identity, and bind authorization.
4. Load the permission policy matching the service/plan and consumer type.
5. Generate a new principal or credential with sufficiently strong entropy.
6. Create the account at the provider with least privilege.
7. Persist the binding record and secret in a way that supports retries safely.
8. Return credentials in `CreateServiceInstanceBindingResponse`.

If creating the provider account succeeds but writing the binding record fails, the broker must have a mechanism to reconcile or clean up orphan accounts. If the record is saved before the provider creates the account, the record must hold an intermediate state so a worker can continue or compensate on failure.

### PostgreSQL authorization example

One implementation approach is to create a shared role holding only permissions, then create a dedicated login role for each binding:

~~~sql
CREATE ROLE orders_runtime NOLOGIN;
GRANT CONNECT ON DATABASE orders TO orders_runtime;
GRANT USAGE ON SCHEMA app TO orders_runtime;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA app TO orders_runtime;

CREATE ROLE orders_api_a81f LOGIN PASSWORD '<unique-secret>' INHERIT;
GRANT orders_runtime TO orders_api_a81f;
~~~

The `orders_runtime` role groups standard permissions. Each binding has its own login so the broker can revoke one consumer without changing passwords for other consumers. In production, manage default privileges for new objects, sequence permissions, schemas, functions, and tenant-level limits. Never concatenate identifiers from untrusted input directly into SQL statements; use safe naming rules and provider quoting.

### Benefits and costs

| Aspect | Dedicated account |
|---|---|
| Isolation | Permissions can be scoped per consumer or binding |
| Audit | Easy to trace activity by principal |
| Unbind | Revoke one binding without affecting other bindings |
| Rotation | Each credential can be rotated independently |
| Secret exposure incident | Blast radius is usually smaller |
| Resources | Increases the number of users, roles, tokens, or connection identities |
| Operations | Requires managing quotas, naming, cleanup, and credential lifecycle |

This model is usually suitable when a service instance is used by multiple independent applications, handles sensitive data, requires per-consumer auditing, or requires independent revocation per binding.

## 3. Controlled sharing model

Not every provider supports creating separate users at low cost. Some services limit the number of principals, have long credential creation times, or provide only a single service account per instance. In such cases, a backend identity or permission group may be shared, but three distinct designs must be differentiated.

### 3.1. Sharing a single credential across all bindings

Every binding receives the same username/password or token:

~~~text
Service instance: shared-cache
  |
  +-- binding-api ----+
  |                   |
  +-- binding-worker -+--> shared principal: cache_runtime
  |                   |      shared secret
  +-- binding-report -+
~~~

This design is simple and reduces the number of principals. However, it has major security limitations:

- The provider sees the exact same principal for all consumers.
- Audits cannot distinguish which consumer performed an action.
- Unbinding one binding cannot revoke the credential without breaking the remaining bindings.
- If the secret is leaked at one consumer, every consumer sharing the secret is impacted.
- Rotation usually requires coordinating updates across all consumers.

Therefore, use this only when consumers belong to the same trust boundary, share the same permission level, and accept simultaneous revocation/rotation impacts. Never choose it merely because it is easy to implement.

### 3.2. Shared backend permissions with per-binding credentials

This is often a more balanced choice. Bindings share a permission group or underlying service account, yet each binding receives its own credential/token that a gateway or credential broker maps back to that backend permission.

~~~text
binding-api    -> token-api    --+
binding-worker -> token-worker ---+--> credential gateway
binding-report -> token-report --+       |
                                         v
                                  shared backend identity
                                         |
                                         v
                                  service instance
~~~

The credential gateway must authenticate the token, verify the binding ID, enforce policy, and record audits before accessing the backend. On unbind, the broker revokes that binding's token or mapping. Other bindings continue working.

Note: if consumers connect directly to the database using the same username/password, storing three separate copies of the same secret does not create three identities. To enable independent revocation, the provider must support distinct tokens, proxy identities, distinct roles, or a gateway layer capable of identifying each consumer.

### 3.3. Sharing a permission role, creating separate logins

A useful variant for databases is using a non-login role as a permission group while still creating a separate login role for each binding. In terms of permissions, bindings share the policy; in terms of identity, each binding remains independent.

This model avoids repeating `GRANT` statements for every account while still preserving per-login auditing and revocation. It is generally easier to operate than using a single shared username/password.

## 4. Comparison and choosing a model

| Criterion | Fully shared credential | Shared backend permissions, per-binding token | Dedicated principal per binding |
|---|---|---|---|
| Backend principal count | One | Possibly one | Many |
| Consumer distinction | Limited | By token/mapping | By principal |
| Revoking one binding | Hard if sharing the direct secret | Can revoke individual token | Revoke dedicated principal |
| Independent rotation | No | Yes if gateway supports it | Yes |
| Audit | Usually shows only shared identity | Gateway logs by token/binding | Provider logs by principal |
| Provider cost | Low | Low to medium | Higher |
| Complexity | Low initially, hard in operations | Requires gateway and policies | Requires managing many principals |
| Secret exposure blast radius | All bindings | One token if mapping is isolated | Usually one binding |

### Decision questions

Before selecting a model, the broker should answer:

1. Does the provider support multiple users/roles/tokens per instance?
2. Is it necessary to grant different permissions per consumer?
3. On unbind, is it necessary to invalidate only that binding's credential?
4. Is auditing required per app or per binding ID?
5. Are secrets stored long-term by consumers or issued short-lived?
6. Are there limits on principals, connections, or tokens per instance?
7. If a shared credential is leaked, how many applications are affected by the rotation plan?

If independent revocation or per-consumer auditing is needed, fully shared credentials usually do not meet requirements. Prefer dedicated principals or dedicated tokens with controlled mappings.

## 5. Managing binding records and secrets

The broker must store binding state to support retries, retrieval (if implemented), unbind, rotation, and incident investigation.

A reference data model:

~~~text
ServiceBinding
  platformId
  instanceId
  bindingId
  appGuid
  bindResource
  credentialMode
  providerPrincipalId
  secretReference
  permissionsProfile
  state
  createdAt
  rotatedAt
  revokedAt
  requestFingerprint
~~~

`credentialMode` can be `DEDICATED_PRINCIPAL`, `SHARED_TOKEN`, or `SHARED_CREDENTIAL`. Do not store plaintext passwords in an ordinary database. Secrets can be stored in a secret manager while keeping only the secret reference; if the broker must return the exact credentials when handling retries, store the secret encrypted so an authorized service can decrypt it. A one-way hash works for password verification, yet is insufficient for returning the original password to the Platform on retry.

Protection principles:

- Encrypt secrets at rest using KMS or a secret manager.
- Restrict which service accounts can read secrets and audit access.
- Do not write credentials, authorization headers, or full binding responses to logs.
- Do not include secrets in metric labels, trace attributes, or exception messages.
- Never return another binding's credentials when looking up by binding ID.
- Partition data by Platform/tenant if the broker serves multiple platforms.
- Set retention for revoked secrets and purge them per policy.

## 6. Credential generation and least privilege

Credentials for each binding must be generated using a cryptographically secure random number generator. Do not use timestamps, instance IDs, binding IDs, or ordinary random strings as passwords. Principal names can be built from a prefix and a random identifier suffix, but the secret must be independent of the name.

Java example:

~~~java
private static final SecureRandom RANDOM = new SecureRandom();
private static final char[] ALPHABET =
        "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789-_".toCharArray();

static String newSecret(int length) {
    char[] value = new char[length];
    for (int i = 0; i < length; i++) {
        value[i] = ALPHABET[RANDOM.nextInt(ALPHABET.length)];
    }
    return new String(value);
}
~~~

This example illustrates using `SecureRandom`; production should use standardized libraries or a secret manager with length and alphabet compatible with provider constraints. Avoid modulo bias when writing custom generators if security requirements are high; prefer dedicated password/token generation APIs.

Least privilege means each binding receives only the permissions needed for the consumer's function:

| Consumer | Example permissions |
|---|---|
| API backend | `SELECT`/`INSERT`/`UPDATE` on permitted business tables |
| Background worker | Read jobs and update processing status |
| Reporting | `SELECT` on reporting views or schemas |
| Migration job | Temporary DDL privileges during migration window, not permanent |
| Monitoring | Read metrics or health metadata, no access to business data |

Do not grant superuser or instance admin permissions to applications merely for convenience. If the provider can only grant a fixed permission group, the broker must clearly document that limitation in the catalog/service documentation.

## 7. Idempotency when creating bindings

The Platform may retry `PUT` binding on response timeout or connection loss. The broker must ensure a single binding ID does not spawn multiple unintended principals or credentials.

The business key typically includes Platform ID, service instance ID, and binding ID. The request fingerprint can include app GUID, `bind_resource`, `parameters`, and policies affecting the outcome.

Rules:

- If the binding ID does not exist, create the binding per policy.
- If the binding ID already exists and the request fingerprint matches, return the existing binding's result per contract.
- If the binding ID exists but the request differs in consumer or permissions, return an appropriate conflict error.
- If the provider created the principal but the broker has not saved the result yet, look up the principal by binding tag/operation ID and reconcile before creating a new one.
- If two requests with the same binding ID run concurrently, unique constraints and transactions must protect binding creation.

Pseudocode example:

~~~java
BindingResult bind(BindCommand command) {
    var existing = bindings.find(
            command.platformId(),
            command.instanceId(),
            command.bindingId());

    if (existing != null) {
        if (!existing.requestFingerprint().equals(command.fingerprint())) {
            throw new BindingConflictException(command.bindingId());
        }
        return credentialStore.loadForResponse(existing.secretReference());
    }

    return bindingProvisioner.createAndPersist(command);
}
~~~

This is pseudocode illustrating the rules, not an API class from Spring Cloud Open Service Broker. Creating the provider principal and saving the binding record may not sit inside the same transaction. Use intermediate states, provider-side idempotency keys if available, identifying tags, and reconciliation to handle failures between the two steps.

## 8. Unbind and revoking permissions

The Platform requests binding deletion through the corresponding `DELETE` endpoint. Upon receiving unbind, the broker must revoke the exact account, token, or mapping belonging to that binding.

### With dedicated principals

1. Load the binding by Platform ID, instance ID, and binding ID.
2. Verify permissions and state.
3. Disable login/token first or follow the provider's safe ordering.
4. Drop the role/user or revoke credentials.
5. Verify the principal can no longer access the service.
6. Mark the binding `REVOKED`/`DELETED` and clean up secrets per retention policy.

If deleting a user fails due to active sessions or object ownership, the broker may need to terminate sessions, reassign ownership, or revoke login before dropping the principal. Never ignore provider errors and mark a binding deleted while credentials remain active.

### With fully shared credentials

Do not delete the shared principal when only one binding is unbound, because other bindings still depend on it. The broker can only remove an internal mapping if that mapping has independent enforcement; if all consumers use the exact same password directly, invalidating the password affects everyone.

This exposes the core limitation of shared credentials: an individual binding cannot be revoked independently if the provider lacks a per-consumer identity layer. If individual revocation becomes necessary, migrate to per-binding tokens/principals or perform full rotation and coordinate updates across all consumers.

### With shared backend and dedicated tokens

Unbind only needs to revoke that binding's token/mapping at the gateway, then confirm the token is no longer accepted. The shared backend identity stays intact for remaining bindings. The gateway must check token status on every authentication or use a cache with a short enough TTL so revocation takes effect as required.

## 9. Credential rotation

Credentials may need rotation upon expiration, suspected compromise, policy changes, or a periodic schedule. Rotation must avoid downtime where consumers cannot connect.

A safe rotation workflow:

1. Create a new credential or token for the binding.
2. Save the new secret into the secret manager in `PENDING` state.
3. Update binding state to track the new credential generation.
4. Distribute the new secret through the supported binding/Platform mechanism.
5. Confirm consumers are using the new credential or complete the transition window.
6. Revoke the old credential.
7. Mark the new generation `ACTIVE` and record an audit entry.

If the Platform does not automatically update secrets in applications, the broker must define the corresponding operator/rebind/redeploy procedure. Do not revoke the old credential before consumers can switch to the new one, unless a security incident demands emergency lockout.

With dedicated accounts, rotation can happen per binding. With fully shared credentials, rotation typically impacts all bindings at once. With dedicated tokens mapped to a shared backend, a single binding's token can be rotated independently if the gateway supports it.

## 10. Integration with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for the binding lifecycle. Applications implement `ServiceInstanceBindingService` to handle binding creation and deletion; the request model provides service instance ID, binding ID, app/resource context, and parameters per the library version.

A clean architecture separates responsibilities:

| Component | Responsibility |
|---|---|
| Binding service implementation | Receive OSB requests and return response models |
| Binding policy | Choose dedicated principal, shared token, or shared model |
| Credential provisioner | Generate principals/tokens and apply permissions |
| Secret store | Store secrets securely and re-supply on valid retries |
| Binding repository | Persist binding ID, owner, credential mode, and state |
| Provider adapter | Call database, cache, gateway, or Kubernetes/cloud APIs |
| Unbind service | Revoke the exact credential or mapping |

Illustrative Java example:

~~~java
@Service
class DatabaseBindingService implements ServiceInstanceBindingService {

    private final BindingApplicationService bindingService;

    DatabaseBindingService(BindingApplicationService bindingService) {
        this.bindingService = bindingService;
    }

    @Override
    public CreateServiceInstanceBindingResponse createServiceInstanceBinding(
            CreateServiceInstanceBindingRequest request) {

        var result = bindingService.create(
                request.getServiceInstanceId(),
                request.getBindingId(),
                request.getAppGuid(),
                request.getBindResource(),
                request.getParameters());

        return CreateServiceInstanceBindingResponse.builder()
                .credentials(result.credentials())
                .build();
    }
}
~~~

This is a directional example; method signatures and accessors may differ by dependency version. Use the interfaces and response builders matching your installed Spring Cloud Open Service Broker version. The application service is responsible for selecting the credential model, creating principals, saving secrets, and checking idempotency. The binding service merely translates requests/responses across the OSB boundary.

### Do not let the provider adapter decide security policy

The adapter may know how many users, roles, or tokens the provider supports, yet consumer permission policy belongs in the application/domain layer. For example, a PostgreSQL adapter creates roles; a Redis adapter creates ACL users; an API gateway adapter issues tokens. All three receive a policy-normalized command and never grant broader permissions simply because a provider API makes it convenient.

## 11. Testing

Testing must verify credential responses, provider state, and revocation capability.

| Scenario | What to verify |
|---|---|
| Create dedicated binding | New principal/secret belongs only to that binding |
| Two bindings on same instance | No shared credentials when policy requires dedicated |
| Bindings sharing a permission role | Consistent permissions yet distinct login principals |
| Shared token | Token has its own mapping and revokes independently |
| Direct shared credential | Documented that unbind cannot revoke individually |
| Retry same binding ID | Returns existing credentials, does not create a second principal |
| Same binding ID with different app/parameters | Conflict per policy |
| Provider create succeeds, DB save fails | Reconcile or clean up orphan principal |
| Unbind dedicated principal | Credential disabled and principal revoked |
| Unbind one shared token | That token is revoked; other tokens keep working |
| Rotation | New credential works before old credential is revoked per policy |
| Secret handling | No passwords/tokens in logs, traces, or exceptions |
| Cross-tenant access | Cannot read or revoke another tenant's binding |

Include integration tests through the framework's actual HTTP endpoints to verify `credentials` responses per OSB API. Unit tests focus on credential mode selection policy, permissions, and fingerprints. Adapter tests verify principal or token creation/revocation commands. For shared credentials, explicitly test rotation and unbind impacts to avoid mistakenly assuming each binding can be revoked independently.

## 12. Production deployment checklist

- [ ] Every binding has its own binding ID and record scoped by Platform/instance.
- [ ] Policy clearly defines dedicated principal, shared token, or shared credential.
- [ ] Dedicated credentials are preferred when auditing or independent revocation is required.
- [ ] If fully shared, trust boundary and simultaneous rotation/revocation impact are clearly defined.
- [ ] If sharing a backend, each binding's token/mapping can be revoked independently.
- [ ] Permissions are granted following least privilege and matching consumer type.
- [ ] Credentials are generated with a secure random source and not derived from IDs.
- [ ] Secrets are stored in a secret manager or encrypted via KMS.
- [ ] Retries with the same binding ID do not create duplicate principals or tokens.
- [ ] Unbind revokes the exact scope and confirms the credentials are no longer valid.
- [ ] Rotation includes generations, a transition phase, and old credential revocation timing.
- [ ] Secrets are never written to logs, traces, metrics, or error descriptions.
- [ ] Auditing tracks binding ID, principal/token, and grant/revoke actions.
- [ ] Reconciliation handles orphan principals and partial provider failures.

## Conclusion

Provisioning dedicated accounts per binding establishes a clear security boundary: each consumer has its own principal or credentials that can be audited, rotated, and revoked independently. Sharing can reduce cost and limit principal counts, yet is safe only when the broker controls consumer scope and revocability. If all bindings receive the exact same username/password directly, unbinding one binding cannot invalidate that credential individually. A balanced option is sharing a backend permission group while issuing separate login roles or tokens per binding. In Spring Cloud Open Service Broker, place policy in the application service, persist binding state and secrets durably, handle retries idempotently, and revoke the exact credentials on unbind to protect service instances across Cloud Foundry, Kubernetes, and other OSB API platforms.
