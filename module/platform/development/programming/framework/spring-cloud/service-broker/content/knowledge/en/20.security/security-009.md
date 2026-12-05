# Credential Lifecycle: Issuance, Distribution, Rotation, and Revocation

A service broker grants applications or workloads permission to use resources managed by the broker. For a PostgreSQL service instance, the broker may create a dedicated database role per binding; for Redis, an ACL user; for object storage, an access key or policy; for an API service, a client credential or token. These items are commonly referred to collectively as credentials.

Credentials are not just a password string. They can include usernames, passwords, API keys, access tokens, client secrets, private keys, certificates, endpoints, and connection properties. The broker must manage the entire lifecycle: issuing with least privilege, distributing safely to consumers, rotating without unexpected downtime, and revoking access at the provider when a binding ends or a security incident occurs.

With `SPRING_CLOUD_SERVICE_BROKER`, the service binding is the primary boundary for issuing credentials to consumers. Each binding needs a mapping to a dedicated principal or secret at the provider so the broker can control, audit, and revoke access independently.

## 1. Where Do Credentials Fit in the Service Binding Lifecycle?

A service instance is a service resource managed by the broker, such as database `orders-db`. A service binding is the relationship between that instance and a consumer, such as application `orders-api`. When creating a binding, the broker typically creates a dedicated principal or access grant and returns credentials to the platform.

```mermaid
flowchart TD
    I[Service instance: orders-db] --> B1[Binding: orders-api]
    I --> B2[Binding: reporting-job]
    B1 --> C1[Principal orders_api]
    B2 --> C2[Principal reporting_reader]
    C1 --> S1[Credentials version 1]
    C2 --> S2[Credentials version 1]
    S1 --> A1[Consumer orders-api]
    S2 --> A2[Consumer reporting-job]
```

Each binding can have its own credentials with different scopes. For example, `orders-api` needs read/write permissions, whereas `reporting-job` needs only read permissions. When unbinding `orders-api`, the broker revokes that binding's principal without breaking `reporting-job` or deleting the database.

Never use one shared admin account for all consumers if the provider supports creating separate principals. Per-binding credentials limit the blast radius if one application is compromised and allow revoking the exact binding.

## 2. Distinguishing Connection Details from Secrets

A binding response can contain many fields, not all of which are secrets.

| Category | Example | Protection Requirement |
|---|---|---|
| Endpoint | `hostname`, `port`, `database` | May be internal info; restrict visibility by tenant and network policy |
| Identity | `username`, `client_id`, `role` | Protect per policy; usually less secret than passwords yet still sensitive |
| Auth secrets | `password`, `client_secret`, API key, token | Never log; store in secret manager or strong encryption |
| Private keys/certificates | `private_key`, client certificate | Strictly protect; manage versions, expiry, and rotation |
| Permissions/scopes | database grants, scopes, bucket policies | Grant least privilege and revoke per binding |
| Metadata | credential version, expiry, rotation time | Used for lifecycle, auditing, and alerting |

Example binding response:

```json
{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_api_v1",
    "password": "<generated-secret>",
    "sslmode": "verify-full",
    "credential_version": "1"
  }
}
```

`hostname` and `port` describe where to connect; `password` is a secret; `credential_version` is metadata supporting rotation. Never place secret values in description fields, logs, metric labels, or error messages.

## 3. Issuing New Credentials on Bind

In the OSB API, the platform calls the create service binding endpoint. Spring Cloud Open Service Broker routes the request to `createServiceInstanceBinding()` on `ServiceInstanceBindingService` or the corresponding API for your library version.

A safe issuance workflow includes:

1. Authenticate the platform and resolve tenant/consumer from trusted context.
2. Look up the service instance and verify the instance is in a state that permits binding.
3. Validate the plan, parameter schema, and permissions requested by the consumer.
4. Create a dedicated principal or policy at the provider with least privilege.
5. Generate secrets using a cryptographic random number generator or use a provider-issued credential mechanism.
6. Persist the provider principal ID and secret reference/version in a secure store.
7. Create the binding record linked to the instance, tenant, and consumer.
8. Return `credentials` in the binding response per the OSB API contract.

If the provider generates passwords itself, the broker must receive and transfer the secret securely to the secret manager. If the broker generates passwords, never use UUIDs, timestamps, application names, or predictable strings as passwords. Use `SecureRandom` or a dedicated secret management service.

### Least Privilege per Consumer

The broker should map application roles to explicit provider permissions. Example:

| Consumer | Required Permissions | Permissions Not Granted by Default |
|---|---|---|
| Backend API | `SELECT`, `INSERT`, `UPDATE`, `DELETE` on application schema | `SUPERUSER`, `CREATE ROLE`, cluster admin privileges |
| Reporting job | `SELECT` on reporting views or schema | `INSERT`, `UPDATE`, `DELETE` |
| Migration job | DDL within the managed schema | Admin privileges across the entire database server |
| Object storage worker | Read/write on a specific bucket or prefix | Access to every bucket in the account |

Never trust `role=admin` in request parameters if that value comes directly from the consumer. The broker must enforce service/plan and tenant policies.

## 4. Generating Secrets with a Secure Random Source

If the broker generates secrets itself, use a cryptographic random generator. Java example:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SecretGenerator {
    private final SecureRandom secureRandom = new SecureRandom();

    public String generate(int bytes) {
        if (bytes < 32) {
            throw new IllegalArgumentException("Use at least 32 random bytes");
        }

        byte[] value = new byte[bytes];
        secureRandom.nextBytes(value);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value);
    }
}
```

With 32 random bytes, input entropy is 256 bits. URL-safe Base64 encoding only converts bytes into a convenient string; it is not secret encryption. The secret must still be protected in storage and transit.

If the provider enforces custom password rules, the broker must generate secrets meeting the policy while preserving high entropy. Avoid writing custom randomness with `Math.random()`, `Random`, system time, or hashes of public data.

In many cases, letting the provider generate credentials is preferable because the provider manages password policies, token formats, and principal lifecycles. The broker must still track that credential, store secrets safely if responses must be retrievable, and know how to revoke the principal.

## 5. Storing Credentials and Secret References

The broker must distinguish data that needs to be read back from data that only needs verification. If the broker only verifies a client-sent token, hashing may suffice. However, when the broker must return credentials again on binding fetch or contract retries, storing only a hash prevents recovering the secret.

Common options:

- **Secret manager:** Store secrets in Vault or a cloud secret management service; the broker database stores only `secret_ref` and version.
- **Envelope encryption:** If database storage is unavoidable, encrypt with a data encryption key protected by KMS/HSM; never store decryption keys alongside the data.
- **Provider-managed secret:** Store the principal ID and provider-managed reference; fetch secrets via controlled APIs only when needed.
- **Do not retain secret:** Suitable only when the broker can regenerate or rotate safely and never needs to re-fetch old credentials.

Example binding record:

```json
{
  "binding_id": "binding-9a",
  "instance_id": "instance-42",
  "tenant_id": "tenant-7",
  "provider_principal_id": "db-user-881",
  "secret_ref": "kv/brokers/instance-42/bindings/binding-9a",
  "secret_version": "3",
  "credential_status": "ACTIVE"
}
```

Never store plaintext passwords in the binding table. If the secret manager supports versioning, store the exact version so responses and rotations reproduce consistent state.

## 6. Distributing Credentials to Consumers

After creating a binding, the broker returns credentials to the platform. The platform is responsible for distributing connection details to the consumer via its integration mechanism.

### Cloud Foundry

In Cloud Foundry, service binding credentials are usually delivered to applications via `VCAP_SERVICES` or an equivalent binding mechanism. The application reads binding config from the runtime environment. The broker should not push credentials directly to application processes; the broker returns the response to the platform per the OSB API.

Applications must avoid printing the entire `VCAP_SERVICES` to logs, as it may contain passwords and tokens. When credentials are updated, consumers receiving new values may require restage/restart or a binding update flow depending on the platform and app type.

### Kubernetes

A platform integrating service bindings on Kubernetes may store credentials in a Kubernetes Secret and mount it into Pods as files or environment variables. The broker typically returns the response to a control plane or binding controller; the controller creates the Secret in the workload's namespace.

Kubernetes Secrets are Base64-encoded by default in manifests/APIs, which does not automatically ensure encryption in etcd. Configure encryption at rest, RBAC limiting Secret reads, TLS, namespace isolation, and service account permission controls. Never place secrets in a ConfigMap or container image layers.

### General Distribution Rules

- Transmit credentials only over TLS and authenticated endpoints.
- Never send secrets in query strings, URLs, or logs.
- Restrict consumers allowed to read bindings by tenant/namespace.
- Prefer mounting secrets as files when supported by the application to reduce exposure via process environments.
- Support controlled reload/restart when credentials rotate.
- Never allow secrets to appear in CI output, crash dumps, or diagnostic bundles.

## 7. `bindings_retrievable` and Returning Credentials Again

The OSB API allows brokers to advertise the `bindings_retrievable` capability in the catalog. If a broker declares binding fetch support, the platform may call the GET binding endpoint to retrieve binding info per contract.

This directly affects secret storage. If the broker cannot return credentials after binding succeeds, it must not advertise retrievable capability for that binding. If fetch must be supported, the broker must retain the secret in a secret manager or maintain an equivalent safe reconstruction mechanism.

When handling GET binding:

1. Authenticate the caller and verify the binding belongs to the instance/tenant.
2. Read the binding record and check that status is `ACTIVE`.
3. Fetch the exact secret version from the secret manager.
4. Build the response containing only fields allowed for the binding.
5. Never return another binding's secret or a revoked version.

Never treat GET binding as an arbitrary endpoint to inspect any consumer's secrets. Enforce permissions and advertised capabilities.

## 8. What Is Credential Rotation?

Rotation replaces the current credential with a new credential to shorten secret lifetimes, respond to leaks, or satisfy security compliance. Rotation can replace passwords, API keys, certificates, tokens, or principals.

Common drivers:

- Credentials are nearing expiration or past their lifetime limit.
- Personnel or workloads with access have changed.
- Suspected credential exposure in logs, repositories, or devices.
- Provider policies mandate key replacement.
- The organization wants shorter secret lifetimes to limit impact if stolen.

Rotation requires coordination between the provider and the consumer. If the broker changes the password immediately while the application still uses the old password, connections will fail. If the broker distributes the new secret before the provider accepts it, the consumer also cannot connect. Thus, a controlled transition workflow is required.

## 9. Does the OSB API Have a Dedicated Credential Rotation Endpoint?

The OSB API defines lifecycle operations such as provision, update, bind, unbind, and deprovision. The protocol does not define a dedicated standard endpoint specifically to "rotate credentials" on an existing service binding.

Therefore, the broker must select a rotation strategy suited to the provider and platform:

- Use a dedicated management API or product-specific extension to rotate secrets, if supported by both platform and broker.
- Create a new credential in parallel for the same consumer, update secret distribution, confirm the consumer switched to the new credential, and then revoke the old credential.
- Create a replacement binding with a new binding ID, roll out the consumer onto the new binding, and then unbind the old binding.
- For providers supporting multiple keys on one principal, create a new key, transition the consumer, and then disable the old key.

Do not assume `PATCH service instance` automatically rotates credentials for all bindings. Instance updates and binding rotation are two distinct operations. Document the rotation mechanism clearly in service documentation and ensure it does not break the OSB API contract.

## 10. Zero-Downtime Rotation Workflow with Two Concurrent Valid Credentials

If the provider allows two credentials or two principals to remain active during a transition window, an overlap workflow can be used:

1. Create a new credential at the provider while keeping the old credential active.
2. Store the new secret in the secret manager under a new version.
3. Update the binding response or Secret on the platform.
4. Trigger consumer reload/restart or deploy a new version.
5. Verify the consumer connects successfully with the new credential.
6. Monitor an overlap window long enough for all replicas/workloads to switch over.
7. Revoke the old credential at the provider.
8. Mark the old version `REVOKED`, write an audit record, and complete rotation.

```mermaid
sequenceDiagram
    participant B as Broker
    participant P as Provider
    participant V as Secret Manager
    participant C as Consumer
    B->>P: Create credential v2
    P-->>B: Principal/key v2
    B->>V: Store secret version v2
    B->>C: Platform distributes version v2
    C->>P: Connect with v2
    P-->>C: Connection succeeds
    C-->>B: Confirmation/health signal
    B->>P: Revoke credential v1
    B->>V: Mark version v1 revoked
```

Never revoke the old credential merely because the new secret was written to Vault. Obtain evidence that consumers received and are using the new secret, or have a policy decision explicitly accepting downtime.

## 11. Rotation When the Provider Supports Only One Credential at a Time

Some providers allow only one password per principal. Changing the password immediately invalidates the old credential. Options to consider:

- Create a second principal with the same scope, switch the consumer to the new principal, and then delete the old principal.
- Create a replacement binding and roll out the consumer in parallel.
- Schedule an announced maintenance window if zero-downtime cutover is impossible.
- For API keys, create a new client/key if multiple keys are supported; otherwise, coordinate key swap and consumer restart within one operational transaction.

If the provider permits only one credential and there is no way to verify consumer cutover, the broker must clearly document the downtime/risk and follow a controlled procedure. Zero-downtime rotation cannot be guaranteed when neither provider nor consumer supports overlap or reload.

## 12. Credential and Binding States

Credentials have their own lifecycle, which does not necessarily match the service instance state. An internal model might look like:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: provider created and secret stored
    ACTIVE --> ROTATING: rotation started
    ROTATING --> ACTIVE: new version active, old version revoked
    ROTATING --> ROTATION_FAILED: unable to complete
    ROTATION_FAILED --> ROTATING: retry or intervention
    ACTIVE --> REVOKING: unbind or security incident
    ROTATING --> REVOKING: emergency revoke
    REVOKING --> REVOKED: provider confirmed
    REVOKING --> REVOCATION_FAILED: provider has not revoked yet
    REVOCATION_FAILED --> REVOKING: retry/reconciliation
```

This is an illustrative internal state machine. A binding may hold multiple credential versions during an overlap period. Persist the active version, transitioning version, provider principal status, and expiration timestamps.

Never mark a binding `REVOKED` merely because the secret reference was deleted from Vault. Provider access must actually be revoked or disabled. Conversely, if the provider already revoked access but the broker crashed before updating its database, reconciliation must finish the state transition.

## 13. Revoking Credentials on Unbind

When the platform sends `DELETE` binding, the broker must revoke the principal or permissions granted during bind. Workflow:

1. Authenticate the request and locate the binding by `binding_id`, `instance_id`, and tenant.
2. Claim the binding to prevent two workers/requests from revoking concurrently.
3. Retrieve the persisted provider principal ID and credential references.
4. Disable keys/tokens, revoke grants, or delete the principal at the provider.
5. If needed, terminate active sessions as supported by the provider.
6. Confirm the old credential can no longer access the resource.
7. Mark the credential version `REVOKED`, mark the binding `REVOKED`, and write an audit log.
8. Delete or expire secret material per retention policy.

Unbinding must not delete shared service instances. For example, revoking user `orders_api` must not delete database `orders-db` or user `reporting_reader`.

If the provider times out, do not delete the binding mapping. Keep `REVOKING` state for retries or reconciliation. If the provider confirms the principal no longer exists, the broker can complete revocation idempotently.

## 14. Emergency Revocation When Credentials Are Compromised

During a leak incident, stopping unauthorized access takes priority over keeping consumers running. An emergency runbook might:

1. Mark the suspected compromised credential version as `COMPROMISED`.
2. Identify the affected binding, instance, tenant, and provider principal.
3. Disable the credential at the provider as soon as possible.
4. Terminate active sessions/tokens if supported by the provider.
5. Alert service owners and operations teams.
6. Issue a replacement credential and distribute it via the secret manager.
7. Restore consumer connectivity after verifying the new credential.
8. Inspect audit/provider logs for anomalous activity.
9. Purge the old secret from caches, deployment manifests, or broker-managed stores.
10. Document the incident report and root cause.

Do not delay revocation waiting for every consumer to confirm if a credential has been compromised. In this scenario, downtime may be an acceptable trade-off to halt unauthorized access.

## 15. Idempotency and Error Handling for Issuance, Rotation, and Revocation

Provider operations can time out or be retried. The broker must design every step to be safely repeatable.

| Scenario | Required Behavior |
|---|---|
| Bind request resent with same binding ID | Locate existing binding and return matching result without creating a duplicate principal |
| Provider created principal but broker crashed before saving | Locate principal by idempotency key/tag or provider request reference |
| Vault stored secret but database has not updated | Re-link mapping using secret version/idempotency key |
| Rotation retried | Resume the same rotation operation/version without creating multiple new credentials |
| Consumer not yet using new credential | Keep old credential valid if overlap policy allows |
| Provider revoke times out | Retain `REVOKING` state, reconcile before retrying |
| Provider reports principal does not exist | Verify actual state then complete revocation idempotently |
| Two rotations run concurrently | Use optimistic locking/leases so only one rotation executes |

Use dedicated internal operations/fingerprints for rotation. Because the OSB API does not define a standard rotation endpoint, this operation may belong to an admin workflow or broker extension; never disguise it as a standard operation of another endpoint.

## 16. Designing Credential Metadata Storage

The broker database can persist metadata without storing plaintext secrets:

| Field | Meaning |
|---|---|
| `binding_id` | Binding owning the credential |
| `provider_principal_id` | User/client/key identity at the provider |
| `secret_ref` | Path/ID in the secret manager |
| `secret_version` | Distributed secret version |
| `credential_type` | Password, API key, certificate, token |
| `status` | Pending, active, rotating, revoked, compromised |
| `created_at`, `expires_at` | Creation and expiration timestamps |
| `rotated_at`, `revoked_at` | Rotation/revocation timestamps |
| `rotation_id` | Active rotation workflow ID, if any |
| `last_verified_at` | Most recent verification timestamp |

Never store plaintext passwords in a `secret_value` column. If ciphertext is needed, store it separately and protect it with envelope encryption. Database backups must also be treated as sensitive data because metadata can reveal secret paths, accounts, and principals.

## 17. Spring Use Case Example for Issuing Binding Credentials

Separate principal creation, secret storage, and binding record persistence from the OSB adapter:

```java
public Mono<BindingResult> createBinding(CreateBindingCommand command) {
    return bindingRepository.find(command.instanceId(), command.bindingId())
            .flatMap(existing -> bindingResult(existing))
            .switchIfEmpty(Mono.defer(() ->
                    providerCredentialClient.createPrincipal(
                                    command.providerResourceId(),
                                    command.bindingId(),
                                    command.grants())
                            .flatMap(created -> secretStore.put(
                                    secretPath(command), created.secret())
                                    .flatMap(secretRef -> bindingRepository.save(
                                            BindingRecord.active(
                                                    command, created.principalId(), secretRef)))
                                    .map(saved -> BindingResult.created(
                                            saved, created.publicCredentials())))));
}
```

This is illustrative pseudocode; adapt transactions and reactive APIs to the actual implementation. Never retain secrets in logs or Reactor Context. If the provider created a principal but saving the secret/database fails, run compensation or reconciliation to revoke the orphaned principal.

In the `ServiceInstanceBindingService` handler, the adapter maps the result into `CreateServiceInstanceBindingResponse` with credentials following the response contract. Never couple domain use cases directly to Spring Cloud Open Service Broker response models.

## 18. Versioned Rotation Workflow Example

An internal rotation workflow might execute:

```java
public RotationResult rotate(RotationCommand command) {
    BindingRecord binding = bindings.requireActive(command.bindingId());
    binding.assertNoRotationInProgress();

    Rotation rotation = rotations.start(binding.id(), binding.activeVersion());
    ProviderCredential next = provider.rotateOrCreateNext(
            binding.providerPrincipalId(), rotation.idempotencyKey());
    SecretReference nextSecret = secretStore.storeVersion(
            binding.secretRef(), next.secret(), rotation.targetVersion());

    bindings.markRotationPending(
            binding.id(), rotation.id(), nextSecret.version());
    return RotationResult.awaitingConsumerRollout(rotation.id());
}
```

The pseudocode above covers only creating the new version. A real workflow needs distribution, consumer verification, revoking the old version, and rollback handling. Never mark rotation complete immediately when the provider generates a new secret.

If consumers lack a confirmation callback, use health checks or platform-managed rollout procedures. If verification is impossible, require a clear overlap window and operational sign-off before revoking the old version.

## 19. Auditing, Logging, and Observability

The credential lifecycle needs sufficient auditing to answer who issued, rotated, or revoked access, while ensuring logs never contain secrets.

Recommended fields to record:

- `tenant_id`, `instance_id`, `binding_id`.
- Actor/service account requesting the action.
- Controlled provider and principal references.
- Credential version, credential type, and state.
- Rotation/revocation operation ID.
- Start time, completion time, and normalized error codes.
- Reason for rotation or emergency revocation, if applicable.

Never log passwords, access tokens, private keys, secret response bodies, or entire `VCAP_SERVICES`/Kubernetes Secrets. For request tracing, use correlation IDs and mask sensitive fields across all logging layers.

Useful metrics:

- Credentials nearing expiration.
- Rotations awaiting consumer rollout.
- Rotation duration from new version creation to old version revocation.
- Failed revocations or credentials in `COMPROMISED` state.
- Bindings lacking a provider principal mapping.
- Provider errors when creating/revoking principals.

## 20. Testing the Credential Lifecycle

Testing must cover the broker, secret manager, provider, and platform secret distribution mechanisms.

| Case | What to Verify |
|---|---|
| New bind | Dedicated principal created with least privilege |
| Secret generation | Uses secure random source; non-repeating and unpredictable |
| Secret storage | Database stores only reference/version or secure ciphertext |
| Binding response | Returns only credentials for the current binding over TLS |
| Fetch binding | Succeeds only when capability is advertised and secret version is valid |
| Cloud Foundry distribution | Consumer receives credentials via binding mechanism without leaking to logs |
| Kubernetes distribution | Secret has appropriate RBAC and encryption at rest |
| Rotation overlap | Consumer switches to new version before old version is revoked |
| Mid-rotation failure | Safely retryable/reconcilable without creating unbounded credentials |
| Emergency revoke | Old provider credential is disabled and audited |
| Unbind | Only that binding's principal is revoked; instance and other bindings remain intact |
| Provider timeout | Mapping retained for retry; never prematurely marked revoked |
| Concurrent rotation | Only one workflow executes per binding |
| Secret rotation in Vault | Version reference updated and consumer receives the right version |

In addition to unit tests, run integration tests with a simulated provider and a secret manager test instance. Verify that old credentials truly lose access after revocation—do not just check that the database shows `REVOKED`.

## 21. Common Implementation Mistakes

**Sharing administrative credentials:** One compromised binding can impact the entire instance. Create dedicated principals with least privilege.

**Using `Random` or timestamps to generate passwords:** Secrets become predictable. Use `SecureRandom` or the provider/secret manager.

**Storing plaintext passwords in the database:** Backups, queries, or logs can leak secrets. Use a secret manager or envelope encryption.

**Updating only Vault without updating the provider:** Consumers receive new passwords that the provider rejects. Coordinate provider and secret versions in one workflow.

**Revoking old credentials immediately upon creating new ones:** Consumers that have not reloaded lose connectivity. Use overlap when supported by the provider and verify rollout.

**Assuming OSB has a standard rotation endpoint:** Easily yields non-compliant APIs. Design rotation as an internal workflow or replacement binding.

**Deleting only the secret on unbind:** The principal at the provider may remain active. Revoke actual access before deleting secret material.

**Marking revoked on provider timeout:** Broker state no longer matches reality. Keep `REVOKING` and reconcile.

**Not verifying consumers after rotation:** The new secret may not have been distributed yet. Use health checks, rollout signals, or an overlap window.

## 22. Implementation Sequence for a Service Broker

When building a credential lifecycle for `SPRING_CLOUD_SERVICE_BROKER`, follow this sequence:

1. Identify the credential and principal types required by each plan/service.
2. Design least-privilege permissions per consumer and tenant.
3. Select a secret generation mechanism or provider-managed credentials.
4. Integrate a secret manager, store references/versions, and enforce read permissions.
5. Implement `createServiceInstanceBinding()` to create principals, persist mappings, and return credentials.
6. Advertise `bindings_retrievable` only when bindings can be safely retrieved per contract.
7. Design secret distribution across Cloud Foundry/Kubernetes and document consumer reload behavior.
8. Build a rotation workflow with versioning, overlap, verification, and rollback.
9. Implement unbind to revoke provider principals, disable secrets, and write audit records.
10. Handle idempotency, provider timeouts, partial failures, and reconciliation.
11. Set up alerts for expiration, rotation backlogs, revocation failures, and credential compromise.
12. Test end-to-end from issuance through distribution, rotation, and revocation.

The credential lifecycle is complete only when permissions are issued to the right consumer, secrets are distributed safely, new versions are verified before replacing old ones, and old permissions genuinely stop working after revocation. Rigorous management of every step helps the service broker protect service instance data, minimize rotation disruption, and contain the impact of leaked credentials.
