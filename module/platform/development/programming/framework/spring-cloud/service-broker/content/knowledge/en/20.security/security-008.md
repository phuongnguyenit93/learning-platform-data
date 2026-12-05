# Storing Credentials in a Secret Store and Encrypting Sensitive Data

A service broker handles many types of sensitive data: service binding passwords, tokens the broker uses to call providers, private keys, client secrets, and platform authentication credentials. If these values are stored directly in business tables, configuration files, or logs, a database read compromise or repository leak can expose access to many resources.

In the **SPRING_CLOUD_SERVICE_BROKER** module, protecting credentials is part of designing the service instance and binding lifecycle. The Open Service Broker API (OSB API) requires the broker to return credentials to consumers on bind; some offerings also support retrieving bindings again. Spring Cloud Open Service Broker (SCOSB) provides the request/response models and service abstractions, while the broker application must safely manage generating, storing, reading, rotating, and revoking secrets.

This lesson covers data classification, using a secret manager, encrypting sensitive data with envelope encryption and KMS, restricting secret read permissions, Spring integration, protecting binding/provider credentials, handling rotation, backups, auditing, and testing.

## 1. Identifying What Data Needs Protection

Not all broker data needs the same protection mechanism. Before selecting a secret manager or encryption algorithm, classify data by the impact of exposure.

| Data Group | Example | Sensitivity Level | Appropriate Storage |
|---|---|---|---|
| Public metadata | Service ID, plan ID, catalog description | Low | Database, catalog |
| Internal metadata | Instance ID, provider resource ID, tenant reference | Medium | Access-controlled database |
| Business configuration | Region, quota, storage size, feature flags | Depends on data | Database; encrypt if it contains sensitive details |
| Binding credentials | Username, password, connection token, certificate | High | Secret manager or dedicated encrypted store |
| Provider credentials | API key, client secret, private key, refresh token | Very high | Secret manager, workload identity, or KMS |
| Encryption keys | Data encryption key, key encryption key | Very high | KMS/HSM, never stored alongside encrypted data |
| Audit metadata | Actor, secret ID, operation ID, timestamp | Medium | Audit store, without secret payloads |

For example, a PostgreSQL service instance can store non-secret fields in the broker database:

~~~text
instance_id = instance-pg-100
service_id = svc-postgresql
plan_id = plan-standard
provider_resource_id = db-9a8f
state = READY
~~~

Credentials for the application are stored separately:

~~~text
secret reference = secret://broker/bindings/binding-orders-204
secret version = 7

username = orders_app
password = <secret>
host = pg.internal.example
port = 5432
database = orders
~~~

The binding table only needs to keep the secret reference and version. Only authorized workers or services read the secret contents when genuinely required.

### Do Not Treat Everything Named Credentials as the Same Type

Distinguish clearly between:

- **Provider credential:** Used by the broker to call cloud APIs, Kubernetes APIs, or database administration APIs.
- **Binding credential:** Used by the consumer to connect to the bound service.
- **Platform credential:** Used by the platform to authenticate when calling the broker.
- **Encryption key:** Key used to encrypt or decrypt data.

These credentials have different owners, scopes, and lifecycles. Never reuse a provider credential as a binding credential; never store platform passwords in service instance records; never use an encryption key as a credential to call a provider.

## 2. What Problem Does a Secret Manager Solve?

A secret manager is a system dedicated to storing, distributing, access-controlling, versioning, and auditing secrets. Examples include HashiCorp Vault, AWS Secrets Manager, Google Secret Manager, Azure Key Vault, or an internal service with equivalent capabilities.

A secret manager helps the broker:

- Keep secrets out of source code and ordinary business tables.
- Control which service identity can read or write each secret.
- Manage versions when credentials change.
- Support rotation and revocation.
- Audit secret reads, writes, and deletions.
- Encrypt secrets at rest and in transit.
- Integrate with KMS/HSM to manage encryption keys.

A secret manager does not automatically make a system secure. If every broker pod can read every secret of every tenant, one compromised pod can still leak all credentials. Restrict permissions by workload, provider account, tenant, or secret path.

### Recommended Storage Structure

A binding record can store:

~~~json
{
  "binding_id": "binding-orders-204",
  "instance_id": "instance-pg-100",
  "tenant_id": "org-orders",
  "state": "ACTIVE",
  "credentials_secret_ref": "secret://broker/tenants/org-orders/bindings/binding-orders-204",
  "credential_version": 7
}
~~~

Secret contents inside the secret manager:

~~~json
{
  "username": "orders_app",
  "password": "<secret-value>",
  "host": "pg.internal.example",
  "port": 5432,
  "database": "orders",
  "sslmode": "require"
}
~~~

The broker database stores only the reference, version, and queryable metadata. Never store the entire credentials JSON in a metadata or `parameters` column without encryption and access controls equivalent to a secret manager.

## 3. Designing Secret Paths by Tenant and Resource

Secret paths need a stable structure for authorization, rotation, and investigation. Example:

~~~text
broker/
  providers/
    aws-account-a/
      credential
    kubernetes-cluster-prod/
      credential
  tenants/
    org-orders/
      instances/
        instance-pg-100/
          admin-connection
      bindings/
        binding-orders-204/
          credentials
        binding-worker-205/
          credentials
~~~

Design principles:

- Use a dedicated namespace or prefix for the broker application.
- Separate provider secrets from binding secrets.
- Include the verified tenant reference in the path.
- Give each binding its own secret or secret object with its own policy.
- Avoid placing secrets directly in path names, tags, or metadata.
- Never let OSB API requests dictate arbitrary secret paths.
- Restrict permissions by prefix or secret ID if the secret manager supports it.
- Use stable IDs and never reuse a secret path for a different binding after revocation.

A secret path is an identifier, not an authorization mechanism. The broker must still check permissions on the instance, binding, and tenant before asking the secret manager to read the value.

## 4. Encryption in Transit and at Rest

There are two fundamental layers of protection:

**Encryption in transit:** Protects data while crossing the network. Use TLS for platform-to-broker, broker-to-secret-manager, broker-to-provider, and database connections. In high-assurance environments, consider mutual TLS to authenticate both sides.

**Encryption at rest:** Protects data on databases, disks, object storage, backups, and secret stores. Use cloud-provided volume/database encryption, column encryption, or envelope encryption for especially sensitive data.

| Location | Control |
|---|---|
| Platform-to-broker HTTP | TLS, certificate validation, mTLS if appropriate |
| Broker-to-provider | TLS, hostname/certificate verification, short-lived tokens |
| Broker-to-secret-manager | TLS and workload identity |
| Broker database | Storage encryption; field encryption if needed |
| Secret manager | Encryption at rest, KMS/HSM, and access policies |
| Backups/snapshots | Separate encryption, restricted restore permissions |
| Logs/traces | Strip secrets before writing; never rely on log encryption to justify logging secrets |

Encryption at rest does not replace authorization. If an attacker gains application read access or permission to call KMS to decrypt, data can still be exposed. Control database access, secret access, and key usage together.

## 5. Envelope Encryption and the Role of KMS

For sensitive data that must be encrypted inside the database, a common pattern is **envelope encryption**. The application generates a Data Encryption Key (DEK) to encrypt the payload; KMS manages a Key Encryption Key (KEK) and uses the KEK to protect the DEK.

General flow:

~~~mermaid
flowchart TD
    A["Sensitive payload"] --> B["Generate or obtain DEK"]
    B --> C["Encrypt payload with DEK"]
    B --> D["Wrap DEK using KMS KEK"]
    C --> E["Ciphertext"]
    D --> F["Wrapped DEK"]
    E --> G["Store ciphertext + wrapped DEK + metadata"]
    F --> G
    G --> H["Read with authorized workload"]
    H --> I["Ask KMS to unwrap DEK"]
    I --> J["Decrypt payload in memory"]
~~~

On write, the broker persists ciphertext, wrapped DEK, key version, and algorithm metadata. On read, an authorized workload asks KMS to unwrap the DEK, then decrypts the payload in memory.

Never store a plaintext DEK alongside ciphertext. The wrapped DEK may be stored alongside the ciphertext because only KMS or an authorized principal can unwrap it.

### Why Not Hardcode a Static AES Key in Code?

A static key in source code or container images is easily exposed through repositories, artifacts, backups, or host access. If the same key encrypts every tenant, a key compromise exposes all data.

Use KMS/HSM to manage the KEK, control key usage permissions, and audit access. DEKs can be generated per record or per group of records depending on performance requirements and the threat model. Never design custom encryption algorithms; use proven cryptographic libraries and authenticated encryption modes.

## 6. Choosing Algorithms and Storing Encryption Metadata

When the application must encrypt payloads before writing to the database, use authenticated encryption to protect both confidentiality and integrity against tampering. A common choice is AES-GCM with a unique nonce for every encryption under the same key.

Principles:

- Never reuse a nonce with the same AES-GCM key.
- Use standard platform cryptographic libraries.
- Store nonce, authentication tag, ciphertext, and key version in an explicit format.
- Version the encryption format to support algorithm changes.
- Never manually slice ciphertext improperly or ignore authentication tags.
- Never use homegrown encryption or XOR/Base64 as a security measure.
- Never use one-way hashing when the original credential must be recovered to return to the platform.

Example record storing encrypted data:

~~~json
{
  "format_version": 1,
  "algorithm": "AES-256-GCM",
  "key_reference": "kms://broker/data-key",
  "key_version": "12",
  "wrapped_dek": "<base64-ciphertext-of-dek>",
  "nonce": "<base64-nonce>",
  "ciphertext": "<base64-encrypted-payload>"
}
~~~

This is an illustrative structure. In production, standardize the format, validate inputs, bound sizes, and manage versions. Never put plaintext or DEKs into logs during error handling.

If the secret manager already encrypts and manages secrets safely, the broker typically does not need to re-encrypt secrets with an application-managed key without a clear reason. Multi-layer encryption helps only when each layer has independent permission boundaries and purposes; otherwise, it increases rotation and recovery complexity.

## 7. Storing Provider Credentials

Provider credentials allow the broker to call management APIs. These typically carry broad permissions and require strict protection.

Order of preference:

1. Workload identity or managed identity, storing no static secrets.
2. Short-lived tokens issued by an identity provider.
3. Secret manager with rotatable API keys/client secrets.
4. Mounted credential files only when required by the environment and with minimal filesystem permissions.

Provider credentials should be separated by environment and account. If the broker serves multiple cloud accounts, each account reference needs its own policy. Never use one access key with organization-wide admin rights just to reduce configuration count.

Example Spring configuration holding only metadata:

~~~yaml
broker:
  provider:
    credential-mode: workload-identity
    account-reference: cloud-account-a
    region: ap-southeast-1
~~~

For providers not yet supporting workload identity:

~~~yaml
broker:
  provider:
    credential-mode: secret-manager
    account-reference: legacy-account
    secret-reference: secret://broker/providers/legacy-account/credential
~~~

Never put access keys, secret keys, or client secrets directly in YAML. Configuration should reference only authorized secret sources.

## 8. Storing Binding Credentials and Fulfilling the OSB API

When handling a bind request, the broker typically creates a dedicated user, role, or token for the consumer and returns credentials in the OSB API response. The broker must retain the ability to manage that credential's lifecycle to support fetch/retrieval if the offering advertises that capability.

Suggested bind flow:

1. Authenticate the platform and verify bind permission on the service instance.
2. Create the binding ID and binding record in `CREATING` state.
3. Ask the provider to create a principal/credential with least privilege.
4. Store the credentials in the secret manager under the binding's path.
5. Save the secret reference and version in the binding record.
6. Transition the binding to `ACTIVE` after the required steps commit.
7. Return the binding response per the OSB API.

Example response containing credentials:

~~~json
{
  "credentials": {
    "username": "orders_app",
    "password": "<binding-secret>",
    "host": "pg.internal.example",
    "port": 5432,
    "database": "orders",
    "sslmode": "require"
  }
}
~~~

This response contains only consumer-specific credentials. Never return provider API tokens, database admin passwords, or internal secret references.

### GET Binding and bindings_retrievable

If a service offering advertises **bindings_retrievable=true**, the broker must be able to return the current binding details via the GET binding endpoint. Therefore, storing only a password hash is insufficient if the response requires the original password. One-way hashes cannot recover credentials.

Credentials can be stored in the secret manager for retrieval when the platform requests them. On GET binding:

1. Authenticate the caller and verify permissions on the instance/binding.
2. Look up the binding by both instance ID and binding ID.
3. Verify the binding is `ACTIVE` and not revoked.
4. Read the exact current secret version.
5. Construct the response using only fields supported by the OSB API.
6. Never generate new credentials or re-invoke provider bind merely for a GET.

If credentials cannot be safely persisted or reconstructed, do not advertise retrieval capability for that offering.

## 9. Keeping Secrets Out of Logs, Traces, and Error Responses

A common mistake is logging full requests/responses for debugging. Bind responses can contain passwords; provider SDK exceptions can contain Authorization headers or tokenized URLs; HTTP client wiretaps can dump payloads.

Maintain a centralized redaction policy:

- Never log `Authorization` headers, Cookies, access tokens, refresh tokens, or private keys.
- Never log bind response bodies containing credentials.
- Never log objects containing secrets via `toString()`.
- Never include secrets in exception messages or `last_operation` error descriptions.
- Mask sensitive fields in tracing and telemetry.
- Never put secrets into metric labels.
- Never store raw requests in dead-letter queues if payloads contain secrets.
- Never enable HTTP wire logging in production without reliable redaction.

Logs should record enough detail for investigation without revealing secrets:

~~~text
event=provider_credential_read
tenant_ref=org-orders
binding_id=binding-orders-204
secret_version=7
result=SUCCESS
correlation_id=trace-8c12
~~~

Never log passwords, tokens, or secret contents. Secret references can also reveal tenant structure; mask them or restrict log read permissions as needed.

## 10. Controlling Secret Access Permissions

Apply least privilege at both layers: broker authorization and secret manager policy.

**Broker authorization** verifies that the caller has permissions on the tenant, instance, and binding. **Secret manager authorization** verifies that the broker's workload identity has permission to read the exact secret path.

A GET binding flow should follow this sequence:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Broker database
    participant SM as Secret manager

    P->>B: GET binding
    B->>B: Authenticate and authorize
    B->>DB: Find binding by instance + binding ID
    DB-->>B: ACTIVE + secret reference + version
    B->>SM: Read permitted secret version
    SM-->>B: Binding credentials
    B->>B: Build allowlisted response
    B-->>P: Binding response
~~~

Never read a secret before checking authorization. If the caller is unauthorized, the broker must not call the secret manager, avoiding side-channel or audit exposure.

Recommended permissions:

| Principal | Permission |
|---|---|
| OSB request handler | Read binding secret after authorization succeeds |
| Provision worker | Read provider credential and write required resource secrets |
| Binding worker | Create/write secrets for bindings owned by that worker |
| Reconciliation worker | Read metadata/secrets needed for the resource under reconciliation |
| Support/operator | Access through an approved, audited break-glass workflow |
| Consumer application | Receive its own binding credentials; no permission to read the secret manager directly |

If the secret manager supports path/version-based policies, apply narrow policies. If every broker replica can read every secret, consider separating worker roles or secret namespaces by tenant/provider account.

## 11. Rotation and Versioning

Credentials must be rotated on expiration, on schedule, or when compromise is suspected. Rotation must be coordinated across the provider, secret manager, database reference, and consumer.

A safe rotation workflow when the provider supports two concurrent credentials:

1. Create a new credential at the provider with the same permissions as the active credential.
2. Write the new credential as a new version in the secret manager.
3. Verify the new credential using a safe authentication check.
4. Update the binding record to the new secret version or active alias.
5. Ensure the consumer/platform receives the new credential per the offering's mechanism.
6. Monitor connections and authentication errors.
7. Revoke the old credential once no consumers rely on it.
8. Record an audit entry capturing version, actor, and timestamp.

If the provider allows only a single credential, schedule a cutover window or use a replacement principal mechanism. Never overwrite the old secret before having a rollback plan and confirming the new credential works.

### Versions and Aliases

Secret managers usually provide immutable versions and aliases such as `current`/`latest`. For in-flight operations, store the exact version used so execution can be reproduced or investigated. Aliases are convenient for fresh reads, but should not be the sole record of which version was used.

During rotation, a binding record can store:

~~~json
{
  "credentials_secret_ref": "secret://broker/tenants/org-orders/bindings/binding-orders-204",
  "credential_version": 8,
  "credential_state": "ACTIVE"
}
~~~

Do not delete the old version immediately if operations are still in flight or rollback may be needed. After the retention period, revoke or delete old versions per policy.

## 12. Revoking Secrets on Unbind or Deprovision

When the platform calls unbind, the broker must revoke the consumer's access at the provider. Deleting the secret from the vault alone is insufficient if the user or token on the provider remains active.

Suggested sequence:

1. Mark the binding `REVOKING` to block new GET binding calls.
2. Call the provider to disable/revoke the principal or token.
3. Confirm access is no longer valid.
4. Delete, disable, or mark the secret expired per policy.
5. Mark the binding `REVOKED`.
6. Retain minimal metadata for auditing and retries.

When deprovisioning a service instance, identify any still-active bindings and handle them per the OSB API contract and provider policies. Never delete secrets and records prematurely, which would strip the broker of data needed to retry revocation.

If provider revocation succeeds but the broker fails to update the database, reconciliation must detect and complete the state transition. If the secret manager is unreachable, keep the operation in a retryable state; never mark unbind successful merely because the database removed the secret reference.

## 13. Backup, Restore, and Disaster Recovery

The secret manager and broker database may have separate backup lifecycles. Ensure backups are encrypted and restore permissions are tightly controlled.

- Encrypt database backups and snapshots with managed keys.
- Ensure the secret manager has versioning, replication, and backups matching the SLA.
- Preserve key metadata and KMS configuration required to decrypt backups.
- Restrict restore permissions because restoring can resurrect revoked secrets.
- Test recovery in an isolated environment.
- After a restore, reconcile secret versions against provider state before opening traffic.
- Never place secret backups in artifacts or public buckets.
- Maintain a runbook for when a KMS key is disabled, scheduled for deletion, or loses access permissions.

### Avoiding Resurrection of Revoked Credentials

Suppose last week's database backup holds secret reference version 4, while the credential was rotated to version 6 and version 4 was revoked. After a restore, the broker must not return version 4 as the active credential.

Reconcile binding state and versions against the secret manager/provider. If the old credential is no longer valid, the broker must retrieve the verified current version or mark the binding for reconciliation. A backup must never override current revocation state.

## 14. Integrating a Secret Manager with Spring

Place an abstraction between broker business logic and the secret provider. That keeps service instance/binding services decoupled from the specific API of Vault or a cloud secret manager.

Example reactive interface:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;

public interface SecretStore {

    Mono<SecretVersion> write(
            String secretReference,
            Map<String, Object> value);

    Mono<Map<String, Object>> read(
            String secretReference,
            String version);

    Mono<Void> revoke(
            String secretReference,
            String version);
}

public record SecretVersion(
        String reference,
        String version
) {
}
~~~

Implementations can use Spring Cloud Vault, a cloud secret manager SDK, or an HTTP client to an internal secret service. Library choice depends on deployment platform and Spring version.

Example application service persisting binding credentials:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;

public class BindingCredentialService {

    private final SecretStore secretStore;
    private final BindingRepository bindingRepository;

    public BindingCredentialService(
            SecretStore secretStore,
            BindingRepository bindingRepository) {
        this.secretStore = secretStore;
        this.bindingRepository = bindingRepository;
    }

    public Mono<BindingRecord> persistCredentials(
            BindingRecord binding,
            Map<String, Object> credentials) {

        String reference = secretReferenceFor(
                binding.tenantId(), binding.bindingId());

        return secretStore.write(reference, credentials)
                .flatMap(secretVersion ->
                        bindingRepository.activate(
                                binding.bindingId(),
                                reference,
                                secretVersion.version()));
    }

    private String secretReferenceFor(
            String tenantId,
            String bindingId) {
        return "secret://broker/tenants/" + tenantId
                + "/bindings/" + bindingId;
    }
}
~~~

This is illustrative pseudocode. In real implementations, verify that `tenantId` is broker-authenticated and normalized before placing it in a path. If secret write succeeds but the database update fails, run cleanup or reconciliation to handle orphaned secrets. If the database update succeeds while the secret write has not completed, the binding must not transition to `ACTIVE`.

### Do Not Block the Reactive Request Path

If the secret SDK offers only a blocking API, never call it directly on the WebFlux event loop. Wrap it with `Mono.fromCallable` on `boundedElastic`, or use an appropriate reactive client. Bound concurrency and timeouts so a slow secret manager cannot exhaust broker threads or queues.

Never call fire-and-forget `subscribe()` to write secrets. Return the publisher to the caller so the transaction/workflow can track success, errors, and retries.

## 15. Error Handling When Reading and Writing Secrets

The secret manager is an external dependency and can time out, throttle, or deny access.

| Situation | Handling Approach |
|---|---|
| Secret does not exist | Return an appropriate internal error; never fabricate dummy credentials |
| Workload lacks permission | Stop operation, raise policy alert, and audit |
| Secret manager timeout | Bounded retries with backoff and jitter |
| Provider created credential but secret write failed | Keep operation incomplete; retry or revoke orphaned credential |
| Secret write succeeded but DB commit failed | Reconcile/clean up secret by binding ID |
| KMS key disabled | Halt decryption, alert on key state; never bypass encryption |
| Secret version revoked | Do not return old version; verify active version |
| Payload fails decryption | Log error code and correlation ID; never log plaintext |
| Rotation fails mid-way | Keep valid old version per policy, roll back or continue reconciliation |

Never retry infinitely. If the error is permission denied or key disabled, continuous retries will not resolve the root cause. If a timeout occurs after the secret manager may already have succeeded, look up by reference/version or idempotency token before writing again.

## 16. Auditing and Monitoring Secret Access

Audits must record who accessed which secret, when, for which operation, and with what result. Secret contents do not belong in audit records.

Suggested audit event:

| Field | Purpose |
|---|---|
| actor/workload identity | Principal performing the access |
| tenant reference | Verified tenant |
| secret reference | Masked ID or log-safe identifier |
| secret version | Version read/written |
| action | `READ`, `WRITE`, `ROTATE`, `REVOKE` |
| binding/instance ID | Related business object |
| operation ID | Operation triggering the access |
| result | `SUCCESS` or `DENIED`/`FAILED` |
| timestamp | Event timestamp |
| correlation ID | Links to traces/logs |

Metrics to track:

- Secret reads by workload and tenant.
- Denied access counts.
- Secrets nearing expiration or overdue for rotation.
- Failed rotations.
- Secret references without matching bindings.
- `ACTIVE` bindings missing a secret version.
- Secret manager latency and error rates.
- KMS decrypt/unwrap counts by workload.

Alert when a workload reads secrets abnormally, a tenant experiences a sudden fetch spike, or a secret is accessed by an unexpected principal. Avoid using high-cardinality secret IDs or tenant IDs as metric labels if that creates excessive cardinality.

## 17. Testing Credential Protection

Tests must prove secrets are stored, read, and revoked with proper permissions, and never leak through inappropriate responses, logs, or exceptions.

| Test Case | Expected Result |
|---|---|
| Successful bind | Secret written and binding stores matching reference/version |
| Secret write failure | Binding does not transition to `ACTIVE` |
| Database commit failure after secret write | Orphaned secret cleaned up or queued for reconciliation |
| Valid GET binding | Returns credentials only for that exact binding |
| Unauthorized caller | Rejected before reading the secret |
| `REVOKED` binding | Does not return old secret |
| Revoked secret version | Does not use the revoked version |
| Expired provider credential | Refreshed per policy, token never logged |
| KMS decrypt denied | Never returns plaintext or falls back to a weak key |
| Modified ciphertext | Authenticated decryption fails |
| Rotation | New version verified before revoking old version |
| Backup restore | Does not resurrect revoked credentials as active |
| Logs/traces/exceptions | Contain no passwords, tokens, private keys, or plaintext |
| Multi-tenant | Tenant A cannot read Tenant B's secrets |
| Secret manager timeout | Bounded retries and operation retains accurate state |

Include integration tests against a secret manager sandbox or test container if supported by the platform. Mocking `SecretStore` fits unit testing business flows, but does not verify IAM policies, KMS permissions, TLS, or real auditing.

## 18. Pre-Production Checklist

- Classify provider, binding, platform credentials, and encryption keys.
- Use a secret manager or workload identity for provider credentials.
- Store only secret references/versions in the business database.
- Enable TLS on every connection carrying secrets.
- Encrypt databases, secret stores, and backups appropriately.
- Manage keys with KMS/HSM; never place keys alongside ciphertext.
- Use authenticated encryption and unique nonces properly in envelope encryption.
- Separate secret paths by tenant, provider, and binding.
- Enforce authorization before reading secrets.
- Apply least privilege to secret manager permissions.
- Never log secrets, tokens, `Authorization` headers, or bind responses.
- Implement rotation with versioning, verification, rollback, and revocation.
- Revoke both provider principals and secrets on unbind/deprovision.
- Ensure restores cannot revive revoked credentials.
- Enforce auditing and alerts for anomalous access.
- Test allow/deny, rotation, KMS failures, timeouts, and data leakage.

## Conclusion

Service broker credentials must be managed as security assets with distinct lifecycles. Store provider and binding secrets in a secret manager, keep only references/versions in the business database, encrypt data in transit and at rest, use KMS/HSM for keys, restrict reads by workload and tenant, and design for rotation, revocation, backup, auditing, and recovery. In Spring Cloud Service Broker, an abstraction such as **SecretStore** lets application services handle secrets consistently without coupling to a single vendor. Combined with pre-read authorization, response allowlists, and controlled bind/unbind workflows, the broker can deliver required credentials to OSB platforms while curbing leaks and out-of-scope access.

## References

- [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/) — Integrating Spring applications with HashiCorp Vault.
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — Managing configuration from external sources.
- [HashiCorp Vault Documentation](https://developer.hashicorp.com/vault/docs) — Secret engines, policies, leases, auditing, and rotation.
- [AWS Secrets Manager Documentation](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html) — Storing, retrieving, and rotating secrets.
- [Google Secret Manager Documentation](https://cloud.google.com/secret-manager/docs) — Secret versions, IAM, and auditing.
- [Azure Key Vault Documentation](https://learn.microsoft.com/en-us/azure/key-vault/general/overview) — Secret, key, and certificate management.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — Principles for secret lifecycle management.
- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — Recommendations for cryptographic key management.
- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — Service bindings, credentials, and `bindings_retrievable`.
