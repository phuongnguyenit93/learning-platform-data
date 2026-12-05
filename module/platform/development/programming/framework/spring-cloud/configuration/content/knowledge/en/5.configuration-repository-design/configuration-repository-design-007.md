# Keeping Secrets, Binary Files, and Large Data Out of the Configuration Repository

A Spring Cloud Config repository should hold small, structured text values that need to be managed by application, profile, or version. Passwords, tokens, private keys, sensitive certificates, binary files, and large datasets have different lifecycles, access permissions, and distribution mechanisms than ordinary properties. Putting all of them into Git makes protection, rotation, downloading, and repository size control difficult.

Good design separates **configuration describing how an application behaves** from **data or secrets that the application needs to consume**. Spring Cloud Config can store references, secret names, or artifact versions; applications fetch the actual content from a secret manager, object storage, volume, or artifact distribution system using appropriate identities and access permissions.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish ordinary configuration, secrets, binary files, and large data.
- Explain why secrets or large payloads should not be placed into a configuration Git repository.
- Choose appropriate storage for secrets, certificates, keystores, files, and datasets.
- Design how external resources are referenced from Spring Boot configuration.
- Control access permissions, rotation, versioning, integrity, and availability of external data.
- Respond properly when a secret has already been committed to Git.

## Classify Before Deciding Where to Store

Not all configuration values carry the same sensitivity or usage pattern. Classify data by content, size, change frequency, and security requirements:

| Data Type | Examples | Suitable Storage |
|---|---|---|
| Ordinary text configuration | Service URLs, timeouts, worker counts, feature flags | Git repository read by Config Server |
| Secrets and credentials | DB passwords, API tokens, OAuth client secrets, private keys | Secret manager or identity and secret management system |
| Sensitive binary files | PKCS12 keystores, private keys, certificates with private keys | Secret manager, certificate store, or protected volume |
| Non-sensitive binary files | ML models, maps, large templates, media files | Object storage or artifact repository |
| Large, frequently changing data | Datasets, synced catalogs, reference data | Database, data lake, object storage, or dedicated data system |

A small file can still be a secret; a large text file can still be data. Do not decide where to store something based solely on file extension or byte count.

## Why Not Put Secrets in Git?

Git is designed to preserve change history. Once a token or password is committed, deleting that line in a newer commit does not remove older revisions. The secret can remain in branch history, tags, clones, forks, CI caches, or backups. Anyone with read access to the repository can also read the committed secret content.

Disk encryption or HTTPS protects data at certain stages, but neither solves the problem of read access to Git history. Encrypting a secret and storing ciphertext in Git can reduce direct exposure risk, yet it still requires managing decryption keys, access permissions, and the secret lifecycle elsewhere.

Key risks include:

- **Broad exposure scope:** repository read access is usually granted to more people and systems than permission to use a specific secret.
- **Hard to revoke:** old commits and clones can still retain exposed values.
- **Complex rotation:** changing a password or token must be synchronized across multiple config revisions and instances.
- **Lack of fine-grained authorization:** one application might inadvertently read secrets belonging to another application or environment.
- **Leakage through logs and admin interfaces:** secret values may surface in exceptions, logs, management endpoints, or dumps if not controlled.

Therefore, the configuration repository should hold reference names and non-sensitive parameters. A secret manager holds the real values and governs who is allowed to read them.

## Storing Secrets in a Secret Manager

A secret manager specializes in storing and distributing sensitive data. Common choices include HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or your deployment platform's secret management service. With Kubernetes, Secrets can be mounted or injected into the runtime environment; enable encryption at rest in etcd, restrict RBAC, and control node access.

A suitable secret manager typically supports:

- Application authentication via workload identity, service account, certificate, or an equivalent mechanism.
- Authorization by secret path, application, environment, and read/write operations.
- Auditing access, version creation, and permission changes.
- Rotation or creating new secret versions, optionally combined with expiration and revocation.
- Encryption at rest and in transit, with key management separated from the configuration repository.

Do not issue a single shared administrative token to all Config Clients. Each application or workload group should have its own identity and read only the exact secrets it needs. For example, `order-service` in the `prod` environment should not use credentials that allow reading every secret for every service in the organization.

### How Config Clients Receive Secrets

There are several ways to deliver secrets to an application; choose one suited to your platform and operational model:

1. **Inject via environment variables:** the platform or agent fetches the secret and places it into the process environment. Spring Boot reads the value like an ordinary property.
2. **Mount as files:** the secret manager or orchestrator mounts a restricted-permission file into the container/host. The application reads the configured path.
3. **Read via SDK or dedicated client:** the application authenticates with its workload identity and queries the secret manager when needed.
4. **Use Config Server with a secret backend:** Config Server integrates a backend such as Vault to distribute permitted values by application/profile context.

Example where Config Server stores the URL and environment variable reference, while the real secret is injected into `order-service` by the deployment platform:

```yaml
# order-service-prod.yml in the config repository
payment:
  gateway:
    base-url: https://payments.example.com
    api-key: ${PAYMENT_GATEWAY_API_KEY}
    connect-timeout: 3s
```

The Spring Boot application can bind the `payment.gateway.api-key` property from the property source after placeholders are resolved against the runtime environment. The deployment system is responsible for provisioning `PAYMENT_GATEWAY_API_KEY` from the secret manager to the right workload. Never place the real value of this variable in Git files, Docker images, or committed `.env` files.

Another approach is storing the secret name instead of a placeholder:

```yaml
payment:
  gateway:
    base-url: https://payments.example.com
    credential-secret-name: prod/order-service/payment-gateway
```

The application uses an SDK or appropriate integration to read the secret under that name. `credential-secret-name` is only an illustrative reference; actual path syntax and reading mechanics depend on the chosen secret manager.

### Integrating Vault or a Secret Backend

Spring Cloud Config Server can use a Vault backend in architectures where it fits. In that setup, the server needs credentials for Vault, restricted access policies, and a context mapping by application/profile. Config Server's own authentication secret must also come from a secure source rather than being stored in the same repository the server serves.

Before choosing to have Config Server fetch secrets on behalf of clients, define the trust boundary: will the server read secrets on clients' behalf, or will clients authenticate directly with the secret manager? If the server has permission to read all secrets, it becomes a high-privilege component requiring commensurate protection, monitoring, authorization, and credential rotation workflows.

### Encrypting Values in Spring Cloud Config

Spring Cloud Config supports encrypting and decrypting configuration values—for example, values marked with the `{cipher}` prefix. This can be useful when ciphertext must live in the repository and Config Server decrypts it when serving clients. The encryption key must be stored and protected outside Git, with a rotation procedure and tight limits on who can use it.

Illustrative example of an encrypted property in the configuration repository:

```yaml
payment:
  gateway:
    api-key: "{cipher}AQB...encrypted-value..."
```

The string above is only illustrative ciphertext, not a usable secret. If you enable Config Server's encrypt/decrypt endpoints, restrict access with authentication, authorization, and trusted networks; the decrypt endpoint is especially sensitive. You can disable these endpoints if your workflow does not need them.

Encryption inside Config Server does not completely replace a secret manager. It does not by itself solve per-secret access control, token rotation on target systems, revocation of exposed versions, or certificate lifecycle management. For critical secrets, a secret manager is usually the primary store; `{cipher}` is an optional supplement depending on requirements.

## Keeping Binary Files Out of the Configuration Repository

Binary files are not processed like regular YAML or properties settings. Examples include keystores, truststores, certificates, images, machine learning models, archives, large template files, and data bundles. Putting them in the configuration repository bloats clone sizes, clutters history, and makes download access hard to control.

Choose storage based on purpose:

| Resource | Suitable Storage | How the Application Uses It |
|---|---|---|
| Keystore containing private key | Secret manager or secret volume | Mount the file into runtime; obtain password separately from secret manager |
| Truststore / public certificates | Certificate manager or controlled artifact repository | Distribute by version and update truststore |
| Models or large resource bundles | Object storage or artifact repository | Download the right version at deploy or startup time |
| Business data files | Database, data lake, or object storage | Read via API/SDK; do not bind full contents into `Environment` |

Example configuration storing only artifact location and version:

```yaml
recommendation:
  model:
    object-key: models/recommendation/model-2026-11-15.bin
    version: 7
    sha256: 9f2c...example-digest...a81d
```

The application uses an object storage SDK or an internal service to download the artifact by `object-key` and `version`, then verifies its checksum before use. The example digest is an illustrative string; in real deployments, store the full SHA-256 value generated by the release pipeline. Do not put object storage access keys in YAML; applications should use workload identity or short-lived credentials.

For a keystore, configuration can hold the mount path and the environment variable name for the password:

```yaml
server:
  ssl:
    key-store: file:/var/run/app-secrets/server-keystore.p12
    key-store-password: ${SERVER_KEYSTORE_PASSWORD}
    key-store-type: PKCS12
```

The `server-keystore.p12` file is mounted from a protected source, while the password is injected separately. If the keystore contains a private key, treat the entire file as a secret and restrict read access, copies, backups, and node access.

## Keeping Large Data Out of the Configuration Repository

Spring Cloud Config serves property sources, not datasets. Large or frequently changing data belongs in a dedicated system that supports pagination, streaming, caching, lifecycle management, and cost optimization.

For example, a product catalog with millions of rows belongs in a database or object storage; Config only stores the service URL, bucket name, prefix, or dataset version ID. The application accesses the data through an API/SDK and loads only the slices it needs.

For external data, manage at least the following details:

- **Stable identifiers:** bucket/key, artifact name, dataset ID, or API endpoint.
- **Immutable versions:** version ID, release tag, or snapshot ID; avoid referencing a mutable alias whose contents change uncontrollably.
- **Integrity:** checksum or signature to detect corrupted or tampered contents.
- **Access permissions:** workload identity and least-privilege access to the right resource.
- **Availability:** timeouts, bounded retries, caching, and handling when the data store is unreachable.
- **Lifecycle:** retention, backup, deletion, archival, and rollback procedures.

If using Git LFS for certain binary files, understand that LFS only changes how large content is stored and downloaded within Git workflows. It does not automatically provide a secret manager, per-application authorization, runtime distribution, data retention policies, or API-based partial reads. Use it only when the resource genuinely belongs to the source code lifecycle and the team accepts that operational model; do not turn the configuration repository into a dumping ground for every large file.

## Designing a Clean and Clear Configuration Repository

A configuration repository can hold descriptive values, references, and environment-specific rules:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── order-service.yml
├── order-service-prod.yml
└── inventory-service-prod.yml
```

For example, `order-service-prod.yml` might hold service URLs, timeouts, secret names, and model versions:

```yaml
payment:
  gateway:
    base-url: https://payments.example.com
    api-key: ${PAYMENT_GATEWAY_API_KEY}

recommendation:
  model:
    object-key: models/recommendation/model-2026-11-15.bin
    version: 7
```

Git holds text change history. The secret manager holds secret values. Object storage holds large files and datasets. Each store has its own access controls, auditing, backups, and release process. The configuration repository links these components using versioned references.

Do not place long-lived signed download URLs or credentials embedded inside URLs into Git. If a signed URL is needed, generate it short-lived at runtime after the application authenticates. Reference metadata in configuration must never inadvertently become credentials.

## Managing Permissions, Rotation, and Auditing

Separate secrets by application and environment. Grant read permissions by workload identity; avoid sharing credentials across `dev`, `test`, and `prod`. Developers may read test secrets, while production permissions are restricted to responsible workloads and operations teams.

Secret rotation should be planned to avoid downtime:

1. Create a new credential version in the secret manager or target system.
2. Grant the application permission to use the new version; if the target system supports it, maintain a transition window accepting both credentials.
3. Update the reference or allow the application to pick up the new version according to policy.
4. Refresh or restart appropriately and confirm instances are using the new credential.
5. Revoke the old credential once you confirm no workloads still rely on it.

Audit secret reads and modifications, but never write secret values into audit logs. Logs should capture workload identity, secret name, timestamp, action, and outcome. Restrict exposing sensitive properties via Actuator, exceptions, tracing, and diagnostic dumps.

Apply the same principle to binaries and datasets: allow only required workloads to download resources, record the version/checksum in use, and retain the previous version for the rollback window.

## If a Secret Was Already Committed to Git

Deleting the secret line from a file in a new commit is not enough. Treat the secret as compromised and respond in order:

1. **Revoke or rotate immediately:** change the password, token, certificate, or key on the target system. Do not wait to rewrite Git history before revoking.
2. **Determine scope:** check repositories, branches, tags, pull requests, forks, CI logs, artifacts, and clones that may have received the value.
3. **Clean storage if needed:** coordinate with repository administrators to rewrite history and instruct users to re-sync clones; understand that this does not guarantee every copy is erased.
4. **Move the secret to its proper store:** transition to a secret manager or runtime provisioning source, update permissions, and configure references.
5. **Investigate root cause:** review access permissions, pipelines, pre-commit hooks, and secret scanning to prevent recurrence.

Never rely on deleting a file or force-pushing as proof that a secret is safe. As long as the credential remains valid, anyone holding an existing clone or backup can still use it.

## Automated Checks in the Change Workflow

Pipelines for a configuration repository should include checks proportional to risk:

- Secret scanning on new changes and, where possible, across repository history.
- Syntax checks for YAML/properties and schema or configuration contracts.
- Verification that referenced secrets, resource names, and artifact versions exist in the target environment.
- Verification of artifact checksums/signatures upon download or before deployment.
- Mandatory review for production changes, secret permissions, and sensitive resource references.
- Rollback verification: confirming prior data versions or secrets remain available during the transition window.

Secret scanning helps spot signs of leakage, yet it does not prove a repository is completely free of secrets. When a scanner flags a real credential, treat it as an incident requiring revocation/rotation—never simply mark it as a false positive or delete the line in a follow-up commit.

## Conclusion

A Spring Cloud Config repository should store small text properties and the references needed for applications to know how to connect to resources. Secrets belong in a secret manager or protected runtime source; binary files belong in a secret/certificate store or artifact repository; large data belongs in a database, data lake, or object storage.

When resources are referenced by stable names and versions, permissions are scoped by workload, integrity is verified, and rotation/rollback workflows are in place, Git retains its role managing configuration history without becoming a repository for every piece of data an application needs.
