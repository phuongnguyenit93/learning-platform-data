# Storing Secrets in a Vault or Secret Manager

APIs often need credentials to connect to databases, call payment services, sign webhooks, verify signatures, access object storage, or communicate with partner systems. If these values live in source code, committed configuration files, container images, deployment scripts, or logs, they can be copied and persist longer than intended. When a credential is exposed, an attacker can use the service's permissions to read data, forge requests, create transactions, or access other systems.

A vault or secret manager provides a centralized place to store, issue, control, and track secrets. An application authenticates to the secret manager using its workload identity, then reads only the exact secrets it needs. This separates credentials from source code and build pipelines, enforces least-privilege access, supports rotation/revocation, and produces an audit trail.

A secret manager does not automatically make secrets safe. If every service uses a root token, policies allow reading all paths, secrets are written to logs, or applications fetch credentials and keep them indefinitely, risk remains. You must design the entire secret lifecycle: creation, storage, access control, distribution, usage, rotation, revocation, auditing, and deletion.

## 1. What Is a Secret and Why Do You Need a Secret Manager?

A secret is data capable of granting permissions, authenticating an identity, or protecting the confidentiality/integrity of a system. Examples:

- API keys or client secrets for calling partner APIs.
- Database usernames/passwords or dynamically issued credentials.
- Private keys used to sign JWTs, requests, or webhooks.
- Secrets used to verify webhook signatures from providers.
- Credentials for accessing message brokers, caches, object storage, or SMTP.
- Service tokens with permissions to access another system.
- Encryption or key-wrapping keys according to the key management architecture.

Not all configuration is a secret. Base URLs, timeouts, page sizes, or feature flag names are typically regular configuration, though they can still be sensitive in some environments. Proper classification avoids putting all config into a secret manager and reduces unnecessary access permissions.

| Data Type | Example | Appropriate Management Location |
|---|---|---|
| Regular configuration | Timeout, page size, public endpoint | Config service or deployment configuration |
| Static secret | API key, client secret, webhook signing secret | Vault/secret manager |
| Dynamic secret | Short-leased database credential | Secret engine or credential-issuing broker |
| Encryption/signing key | Private signing key, encryption key | KMS/HSM or secret manager with integrated key service |
| Public key/public certificate | JWKS public key, CA certificate | Managed config/artifact; integrity control still required |
| User credential | Personal access token/session token | Session/token store per identity design; do not arbitrarily lump into workload secret manager |

### 1.1. Risks of Storing Secrets in Code or Config

Secrets can leak through many paths:

- Git history retains values even if a newer commit deletes the secret line.
- Pull requests, code reviews, forks, or repository clones contain credentials.
- Docker images/layers and build artifacts retain old configuration files.
- Environment dumps, crash dumps, debug endpoints, or diagnostic bundles.
- Shell history, command-line arguments, and process listings.
- Logs, traces, exceptions, or HTTP client debug output.
- Backups, temporary files, CI/CD workspaces, and build caches.
- Shared credentials make it impossible to determine which service used them.

Deleting a secret from the current file is not enough if the value was ever committed or distributed. When signs of secret exposure appear, revoke/rotate the credential and investigate usage scope while cleaning up copies according to the appropriate procedure.

## 2. How Do Vaults and Secret Managers Work?

A vault/secret manager is a service that protects secrets, typically providing APIs for applications or operators to:

1. Authenticate identity.
2. Be authorized by policy to access a secret path or a type of secret engine.
3. Read static secrets or request dynamic credential issuance.
4. Receive secrets along with metadata such as version, lease, or expiration.
5. Renew or revoke leases if the secret type supports it.
6. Record audit events for critical operations.

A secret manager can be a service operated by a cloud provider, a self-managed Vault system, or an equivalent secret management platform. Regardless of the product chosen, core requirements still include identity, authorization, encryption, auditing, rotation, availability, and recovery.

### 2.1. Reference Architecture

~~~mermaid
flowchart TD
    A[API workload] -->|Workload identity| B[Authentication]
    B --> C[Secret manager policy]
    C -->|Least privilege| D[Secret path or engine]
    D --> E[Encrypted secret storage]
    D --> F[Dynamic credential issuer]
    E --> G[Short-lived secret response]
    F --> G
    G --> H[Application memory or protected file]
    H --> I[Partner API / Database]
    J[Audit device] --> K[Protected audit sink]
    B --> J
    C --> J
    D --> J
    L[KMS / HSM] --> E
~~~

An application should only receive secrets that its identity is permitted to read. The secret manager is responsible for authenticating callers, evaluating policies, and recording audits; KMS/HSM can protect encryption keys or perform signing/encryption operations without exporting private keys.

### 2.2. A Vault Is Not a Shared Configuration Database

Do not treat a Vault as a key/value store that every service can read. A secret manager is a high-privilege security boundary. You need to:

- Separate secrets by service, environment, and purpose.
- Define policies by specific path/action.
- Separate secret read permissions from create, update, delete, and admin permissions.
- Use a dedicated identity for each workload.
- Restrict network access to the secret manager endpoint.
- Protect audit logs and backups.
- Have break-glass and administrative privilege revocation procedures.

## 3. Designing Secret Storage Structure

Before choosing paths, establish a naming and hierarchy convention. Example structure:

~~~text
secret/
  dev/
    payments-api/
      partner-client
  staging/
    payments-api/
      partner-client
  prod/
    payments-api/
      partner-client
  prod/
    notification-api/
      smtp-client
~~~

This is a logical example. With Vault KV version 2, read/write API paths have separate data/metadata components; policies must use the corresponding paths. Do not copy sample path names without confirming the deployed secret engine and mount path.

### 3.1. Separation by Environment

Development, staging, and production require separate secrets:

- Do not use production API keys on developer laptops.
- Do not share database passwords between staging and production.
- Do not allow staging workloads to read production paths.
- Do not use a single CI token that can access all environments.
- Use sandbox credentials for providers in test environments.

Separation can be implemented using separate namespaces, mounts, paths, projects/accounts, or vault instances depending on the platform. The goal is to establish real permission boundaries, not merely adding `prod` to a variable name.

### 3.2. Separation by Service and Function

Each service should only read secrets serving its own function. For example, `payments-api` may need credentials to call a payment provider and its own service database credentials. It does not need to read the identity service's signing keys or the notification service's SMTP password.

If a service has multiple integrations, consider separating identities or policies per workload/connector to limit impact if one component is compromised. Do not grant a wildcard policy like `secret/data/prod/*` just to save configuration effort.

### 3.3. Separation by Tenant When Needed

Some systems integrate using per-merchant or per-tenant credentials. Paths can be organized by tenant, but never let clients arbitrarily choose paths or tenant IDs to read secrets.

The application must:

1. Authenticate the caller and determine the tenant from the verified security context.
2. Verify the caller has permission to use the tenant's integration.
3. Resolve the secret reference from a managed internal mapping.
4. Read the secret using a suitably scoped workload identity.
5. Never return the secret to the client; use it only server-side for outbound calls.

If there is a large number of tenants, consider a dedicated secret broker/service rather than granting the API workload read access to all tenant paths. Every choice must limit the risk of an IDOR bug allowing a service to read another tenant's credentials.

## 4. Authenticating to the Secret Manager with Workload Identity

Applications must prove their own identity when calling the secret manager. Do not embed root tokens, admin tokens, or shared tokens into images/containers for all instances to use.

Common mechanisms:

| Runtime Environment | Usable Identity |
|---|---|
| Kubernetes | Kubernetes ServiceAccount token verified by Vault auth method or cloud workload identity |
| Cloud VM | Instance identity/IAM role or machine identity |
| Serverless | Platform-provided execution role or workload identity |
| CI/CD | OIDC federation or short-lived identity bound to pipeline/repository/environment |
| Traditional Datacenter/VM | AppRole with carefully distributed and protected SecretID, or machine certificate |
| Developer workstation | SSO/user identity with dedicated dev permissions and short lifetime |

### 4.1. Least Privilege for Workloads

Each workload identity needs:

- Authentication restricted to its corresponding role.
- Read access only to necessary paths/secret engines.
- No permission to list all secrets unless required.
- No write/delete/admin permissions.
- Appropriate audience, namespace, service account, or attribute bindings.
- A TTL and revocation capability.
- Separation by environment and service.

With Kubernetes auth, roles should bind to a specific service account name and namespace. Checking only a broad namespace or accepting any service account allows another pod in the same cluster to impersonate the identity to read secrets.

### 4.2. AppRole and SecretID

AppRole can be suitable for workloads without convenient identity federation. However, a SecretID is also a sensitive credential. You should:

- Use SecretID response-wrapping or single-use distribution mechanisms if supported by the platform.
- Set a TTL and maximum usage count.
- Never put SecretIDs into source code, images, or command lines.
- Restrict where bootstrap files can be read.
- Rotate/revoke upon suspected exposure.
- Never use roles with administrative policies.

Do not store static AppRole RoleID/SecretID in a repository and treat it as a replacement for workload identity.

### 4.3. Secret Manager Tokens

After authenticating, an application may receive a short-lived token to call the secret manager API. This token is also a secret:

- Do not write it to logs or traces.
- Do not return it to clients.
- Do not store it in broadly readable files.
- Use an appropriately managed token sink/agent or SDK.
- Limit TTL, policies, and renewability.
- Revoke when the workload terminates or is compromised.

Do not use root tokens for applications. Root tokens are only for controlled bootstrap/emergency procedures, not normal runtime operations.

## 5. Policies and Secret Access Permissions

Policies must explicitly define what a workload is allowed to do on a secret path or secret engine. Read, write, delete, list, and admin permissions are distinct capabilities.

Example HCL policy for Vault KV v2, allowing `payments-api` to read only one specific secret:

~~~hcl
path "secret/data/prod/payments-api/partner-client" {
  capabilities = ["read"]
}
~~~

This is a policy example for a mount named `secret` with KV v2. If the mount path, namespace, or engine differs, the path must be adjusted. An application does not need `create`, `update`, `delete`, `list`, or `sudo` permissions just to read a credential.

### 5.1. Distinguishing Read Permissions from Administrative Permissions

| Role | Appropriate Permissions |
|---|---|
| Runtime workload | Read specific secrets or obtain issued dynamic credentials |
| Secret operator | Create/update secrets within assigned scope |
| Security administrator | Manage policies/auth methods under change control |
| Auditor | Read audit metadata per permissions, without reading secret values |
| CI/CD deployer | Usually only needs to trigger workload/deployment; avoid direct production secret read access |
| Break-glass operator | Time-bounded emergency permissions, approval, and enhanced auditing |

Separate secret creators from secret users when processes require separation of duties. Anyone permitted to edit policies or issue identities can indirectly read secrets, so control-plane admin permissions must be treated as privileged.

### 5.2. Avoiding Wildcards and List Permissions

List permissions can expose secret names, service names, tenants, or system structure even if the caller cannot read values. Grant exact-path permissions rather than broad wildcards. If an application needs to know a secret reference, provide the reference through controlled configuration; do not grant permission to browse the entire store.

### 5.3. Testing Policies with Negative Tests

Do not only test that a service can read its intended secrets. Prove that it cannot:

- Read another service's secrets.
- Read production paths from a staging identity.
- List unrelated mounts or tenant paths.
- Overwrite or delete credentials.
- Read administrative secrets or root tokens.
- Use another workload's token.

## 6. Storing and Encrypting Secrets

Secret managers usually encrypt data at rest and protect transit channels with TLS. Define the key management model rather than just checking an encryption checkbox.

### 6.1. Encryption in Transit

- Applications call the secret manager over TLS.
- Verify the certificate chain and hostname.
- Do not disable certificate validation to work around environment issues.
- Use private networks, private endpoints, or network policies where appropriate.
- mTLS/workload identity can be used for service-to-service connections.
- Do not allow downgrades to HTTP.

### 6.2. Encryption at Rest and Envelope Encryption

A common pattern is encrypting data with a data encryption key (DEK), then encrypting the DEK with a key encryption key (KEK) managed by a KMS/HSM. The secret manager stores ciphertext and metadata; the KEK can be protected, rotated, or controlled by the key management service.

~~~mermaid
flowchart TD
    S[Secret plaintext] --> D[Encrypt with DEK]
    D --> C[Ciphertext]
    K[KEK in KMS/HSM] --> W[Wrap DEK]
    W --> E[Encrypted DEK]
    C --> R[Stored record]
    E --> R
    R --> U[Authorized read]
    U --> X[Unwrap DEK through KMS]
    X --> P[Decrypt in trusted service]
~~~

This is a conceptual model. Exact implementation depends on the secret manager and KMS. Do not write your own encryption algorithms or store the KEK alongside ciphertext. KMS call permissions, decryption permissions, and secret read permissions must be separated as required.

### 6.3. Separating Secret Storage from Cryptographic Key Management

API keys or client secrets typically need to be read by applications to place into outbound requests. Private signing keys might not need to leave the KMS/HSM; the application sends data to be signed to a signing service and receives the signature. The latter reduces the number of places where private keys can be extracted.

Vault can provide a transit engine or KMS/HSM integration to execute cryptographic operations. Choose the mechanism based on requirements:

- If the application needs a text/credential secret, use the appropriate secret engine.
- If the application needs signing/encryption without needing the key bytes, prefer a cryptographic service.
- If a key requires compliance/HSM, verify the location, permissions, and audit of key operations.
- If key export is mandatory, restrict workloads, memory exposure, and rotation.

### 6.4. Backups Also Contain Secrets

Backups, snapshots, and replicas of the secret manager must be encrypted, access-controlled, and have retention policies. Do not store backups in public buckets or broadly accessible cloud accounts. Restore testing must be controlled so revoked secrets are not accidentally restored into an active environment.

## 7. Static Secrets and Dynamic Secrets

Secret managers typically support two ways of issuing secrets.

### 7.1. Static Secrets

Static secrets are created externally or managed by operators and stored in the secret store. Examples include payment-provider-issued API keys or webhook signing secrets.

Characteristics:

- Values typically persist until rotated/revoked.
- Applications need to read the active version.
- Overlap planning is required to transition credentials.
- Metadata such as owner, provider, environment, and expiration date can be stored.

Static secrets are easy to deploy, but if they live long, attackers have more time to use them after exposure. Rotate periodically or event-driven, within the provider's capabilities.

### 7.2. Dynamic Secrets

Dynamic secrets are issued on demand by a secret manager or secret engine when a workload requests them, typically with a lease/TTL. For example, a database engine generates unique usernames/passwords per service or per instance.

Advantages:

- Credentials are short-lived.
- Can be revoked by lease.
- Reduces sharing of long-lived passwords.
- Ties identity and auditing to issuance requests.

Applications must handle lease expiry, renewal, and revocation. Do not assume every dynamic credential is automatically renewed or properly revoked upon process crash. Monitor leases and clean up expired credentials on the target system.

### 7.3. Choosing Static vs. Dynamic Secrets

| Need | Appropriate Approach |
|---|---|
| Provider only issues a single long-lived API key | Static secret in manager, rotated per provider |
| Database supports short-lived users/credentials | Dynamic secret engine |
| Signing JWTs with a high-protection private key | KMS/HSM or signing service |
| Webhook provider with fixed secret | Static secret with versioning and overlap rotation |
| Service-to-service in cloud supporting identity federation | Workload identity may eliminate storing static passwords |

Prefer eliminating long-lived credentials when the target system supports workload identity or secure short-lived tokens. A secret manager should not become an excuse to keep using long-lived passwords when better identity mechanisms exist.

## 8. Distributing Secrets to Applications

There are multiple ways for workloads to retrieve secrets. Choose one suited to the runtime, reload capabilities, and threat model.

### 8.1. Runtime API Retrieval

The application authenticates to the secret manager and reads secrets via SDK/API at startup or when needed. The advantage is that policies are checked at read time and new versions can be fetched. The downside is that the application depends on secret manager availability and must manage tokens/caching.

Best practices:

- Read only configured paths; never accept paths from clients.
- Limit secrets in memory and do not log response objects.
- Cache with an appropriate TTL; never cache indefinitely.
- Use reasonable timeouts/retries for the secret manager.
- Track versions and refresh timestamps.
- Avoid calling the secret manager on every API request if safe caching can be used.

### 8.2. Agent or Sidecar Writing Files

Vault Agent or a secret manager agent can authenticate the workload, retrieve secrets, and render them into files with restricted permissions. The application reads the files at runtime.

Controls:

- Files reside on a dedicated filesystem or memory-backed volume where appropriate.
- Owner/group and permissions allow only the reading process.
- Do not mount files into unrelated containers.
- Do not place secrets into image layers.
- File updates must be atomic so the application never reads a half-written file.
- Monitor template/render errors and refresh times.
- Remove temporary files when the workload terminates if supported by the platform.

File injection can relieve the application from managing secret manager tokens directly. However, any process with read permission on the file can still obtain the secret; restrict privileges inside the container/pod.

### 8.3. Environment Variables

Passing secrets via environment variables is convenient but carries risks:

- Can appear in process inspection or diagnostic output.
- Can be written to crash dumps or configuration logs.
- Usually difficult to update while a process is running.
- Can be inherited by subprocesses.
- Many platforms display env vars in admin or debug interfaces.

Use only when the platform provides adequate protection and the threat model has been evaluated. Do not assume env vars are safe simply because they are injected at deploy time. For secrets needing runtime rotation, file/agent or API retrieval may be more suitable.

### 8.4. Never Pass Secrets via Command Line

Avoid placing secrets in command arguments, shell commands, or URLs. These values can appear in shell history, process lists, CI/CD audits, or proxy logs. Use SDKs, protected files, controlled standard input, or platform identity mechanisms.

## 9. Applications Using Secrets to Call Partner APIs

Secret managers often supply API keys or client secrets for outbound integrations. Applications still need to protect credentials during use:

1. Authenticate callers of internal APIs.
2. Perform function/object authorization before executing business logic.
3. Determine the provider/account from trusted configuration.
4. Fetch credentials using workload identity and least-privilege policy.
5. Send credentials in headers per provider contract over TLS.
6. Never include credentials in URLs or responses returned to clients.
7. Redact Authorization headers and sensitive payloads from logs/traces.
8. Monitor versions, expiry, and upstream authentication errors.

A secret manager only solves storing and issuing credentials. It does not validate provider responses, prevent SSRF, or replace internal API validation and authorization.

### 9.1. Separating Credentials by Provider and Operation

If a provider offers a read-only API key and a refund-privileged key, do not use one broadly privileged credential for all requests. Create separate credentials per environment and function if the provider supports it. Restrict source IP, audience, scope, or endpoints on the provider side whenever possible.

### 9.2. Webhook Signing Secrets

Webhook secrets used to verify inbound signatures should be read only by the appropriate verification component. Do not distribute this secret to every worker if workers only need a verified event envelope. Retain raw payload/hash and verification metadata per design; minimize how many workloads can read the raw secret.

## 10. Rotation and Versioning

Rotation replaces the current credential with a new one to reduce exposure time and limit impact if an old secret leaks. Rotation must coordinate across the secret manager, application, and credential issuer.

Reference procedure for a provider API key:

1. Create a new credential at the provider while the old credential remains active.
2. Store the new version in the secret manager with metadata and owner.
3. Grant read access to the new version for the appropriate workloads.
4. Update the application or agent to load the new version.
5. Verify outbound calls succeed with the new credential.
6. Monitor authentication errors and ensure all instances have switched over.
7. Revoke the old credential at the provider.
8. Record audits and confirm the old version is no longer in use.

If the provider allows only one active key at a time, a maintenance window or alternative cutover mechanism is needed. Do not assume every provider supports overlap.

### 10.1. Zero-Downtime Rotation

With overlapping credentials:

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant P as Provider
    participant V as Secret Manager
    participant A as API Workload
    O->>P: Create new credential
    P-->>O: New credential
    O->>V: Store new secret version
    A->>V: Read current approved version
    V-->>A: New credential
    A->>P: Test outbound request
    P-->>A: Success
    O->>P: Revoke old credential
    O->>V: Retire old version per policy
~~~

In practice, canary deployments, waiting out cache TTLs, verifying all regions, and maintaining a rollback window may be needed. Do not delete the old version from the secret manager before confirming every instance has transitioned, nor retain it indefinitely.

### 10.2. Versioning and Rollback

Versioning helps traceability and recovery when a new secret is misconfigured. However, rolling back to an old secret is safe only if that credential is still valid and was not revoked due to compromise. If the old secret was exposed, do not roll back just to restore availability; issue a new credential or enter degraded mode.

Never log secret values when recording versions. Audits should record path, version, actor, timestamp, and change reference.

## 11. Leases, Renewal, and Revocation

Dynamic secrets usually come with a lease. A lease has an expiration and can be renewed or revoked.

Applications must:

- Track TTL and expiration timestamps.
- Renew before expiry with jitter to prevent multiple instances calling simultaneously.
- Handle renewal failures and expired credentials.
- Stop using credentials when a lease is revoked.
- Revoke leases when workloads terminate if possible.
- Not assume process restarts automatically revoke old credentials.
- Run reconciliation to detect orphaned credentials/leases.

### 11.1. Handling Renewal Failures

If the current credential is still valid, the application may continue using it for a bounded period per policy while retrying renewal. Once the credential expires or is revoked, new requests depending on that credential must fail safely. Never fall back to hard-coded passwords or credentials from another environment.

For financial operations or permission changes, it may be necessary to reject actions when credential validity cannot be confirmed. For low-risk read operations, continuing briefly may be acceptable if the current secret is verified as still valid. Decisions must be per integration.

### 11.2. Revocation on Compromise

When a secret is exposed:

1. Identify the secret path, version, provider, and authorized workloads.
2. Revoke the credential at the target system first or concurrently per plan.
3. Revoke related secret manager tokens/leases.
4. Issue a new credential and update workloads.
5. Search logs/audits for suspicious reads and usage.
6. Check Git history, images, artifacts, CI/CD, backups, and logs to determine scope.
7. Verify the old credential no longer works.
8. Record the incident and adjust policies/rotation.

Simply deleting a secret from Vault does not invalidate the old credential at the provider. Revoking at the target system is the critical step.

## 12. Availability, HA, and Disaster Recovery of the Secret Manager

If the secret manager goes down, new workloads may fail to fetch credentials and running workloads may fail to renew leases. The secret manager is therefore a critical API dependency.

Design considerations:

- HA cluster or managed service with an appropriate SLA.
- Redundant TLS certificates and DNS endpoints.
- Quorum/seal/unseal or key recovery mechanisms per product.
- Encrypted backups, access controls, and retention.
- Snapshots/replication and consistency of secret versions.
- Independent audit sink or durable buffering.
- Recovery plan for KMS/HSM and decryption permissions.
- Periodic restore testing.

### 12.1. Caching and Degraded Mode

Applications can retain active credentials in memory or protected files to avoid calling the secret manager on every request. However, caching needs:

- Explicit TTL and maximum staleness.
- No writing secrets to disk/logs outside design.
- Tracking of version and expiry.
- A mechanism to detect revoked secrets.
- No sharing caches across different environments or tenants.
- No indefinite continuation when the secret manager is unavailable.

For static secrets not yet expired or revoked, workloads may be allowed to continue for a defined short period. For dynamic secrets whose lease has expired, stop using them. For secrets suspected of compromise, caches must not hold onto old credentials just to maintain availability.

### 12.2. Seal/Unseal and Recovery Keys

Some Vault deployments use seal/unseal and recovery keys. These keys carry immense privilege and must be stored separately, with split responsibilities, and protected offline or in a KMS/HSM per architecture. Never store recovery keys inside the same cluster or repository they can unlock.

Recovery runbooks must define who participates, how operators are verified, the restoration order for KMS/Vault, how audits are checked, and how to confirm secrets are not rolled back to revoked versions.

## 13. Auditing, Monitoring, and Anomaly Detection

Secret managers should audit authentication, read, create, update, delete, policy changes, lease renewals/revocations, and administrative actions. Audit logs must be protected against modification/deletion by regular workloads.

Monitor:

- Which identity/workload reads which path.
- Accessed secret paths/versions and timestamps.
- Policy-denied requests.
- Unusual read volumes or reading many paths.
- Token issuance, renewal, revocation, and expiry.
- Secret version changes outside change windows.
- Policy/auth method/role changes.
- Leases persisting after workload termination.
- Audit sink write failures or log interruptions.
- Secret manager latency, availability, and KMS/HSM errors.

Never write secret values into audit logs. Audits must record enough metadata for investigation without exposing credentials.

### 13.1. Useful Alerts

- A service reading another service's secret path.
- A staging workload attempting to read production secrets.
- A new identity suddenly reading many secrets.
- Root/admin token used at runtime.
- A new wildcard policy added.
- Secrets read from an unusual region or network.
- Credentials nearing expiration or incomplete rotations.
- Abnormal growth in dynamic leases or unrevoked leases.
- Audit logging disabled or failing to write.

### 13.2. Correlation with API Requests

When an API request calls a provider, record trace/correlation IDs alongside the provider name, workload identity, and secret version reference (not the secret value). This helps investigate which request used which version without revealing credentials. Avoid putting secret paths containing tenant PII or credentials into high-cardinality metric labels.

## 14. Integrating a Secret Manager into Java/Spring Applications

Applications should depend on a secret-retrieval abstraction rather than scattering Vault calls across services. This aids testing, swapping providers, and centralizing cache/rotation control.

### 14.1. Secret Retrieval Interface

~~~java
public interface SecretProvider {
    SecretValue read(String secretReference);
}

public record SecretValue(
    String value,
    String version,
    Instant expiresAt
) {
    @Override
    public String toString() {
        return "SecretValue[version=" + version
            + ", expiresAt=" + expiresAt + "]";
    }
}
~~~

In production, the implementation uses an SDK/agent configured with workload identity. In tests, a mock implementation with test secrets can be used. The example overrides `toString` to prevent the record from auto-generating a string containing the secret value; never include `value` in exception messages, logs, or traces. Strings in Java are immutable and cannot be reliably cleared from the heap, so minimize copies and the duration secrets stay in memory.

### 14.2. Using Secrets in Outbound Clients

~~~java
public PartnerClient createPartnerClient(
        SecretProvider secretProvider,
        PartnerConfig config) {

    SecretValue apiKey = secretProvider.read(
        config.apiKeyReference());

    return PartnerClient.builder()
        .baseUrl(config.baseUrl())
        .apiKey(apiKey.value())
        .connectTimeout(config.connectTimeout())
        .build();
}
~~~

This is a simplified example. In a real application, avoid creating a new client on every request, implement client refresh when the secret version changes, and never log configurations containing `apiKey`. Base URLs must come from managed/allowlisted configuration; the secret manager is not a place to fetch arbitrary client-supplied URLs.

### 14.3. Conceptual Spring Cloud Vault Configuration

A configuration can declare the Vault URI, auth method, role, and secret backend using Config Data or the integration corresponding to the Spring Cloud Vault version in use. Illustrative example:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example
      authentication: KUBERNETES
      kubernetes:
        role: payments-api
      kv:
        enabled: true
        backend: secret
        default-context: prod/payments-api
~~~

This is solely an illustrative configuration; property names and how Config Data is enabled depend on the Spring Boot/Spring Cloud Vault version. In production, the URI must use TLS and hostname verification; never put Vault tokens or secret values in YAML files. The Kubernetes role must bind the exact service account and namespace. Never use dev token/root token configurations in production.

### 14.4. Application Testing

Test that:

- Missing secret references cause startup failure or disable the integration per defined policy.
- Secret manager timeouts do not cause the application to fall back to hard-coded credentials.
- Workload identities cannot read paths outside their policy.
- Secret rotations are picked up and clients transition versions properly.
- Expired/revoked secrets cause outbound requests to fail safely.
- Exceptions/logs do not contain secret values or tokens.
- Tests use dummy secrets and never call production providers.

## 15. Secret Management in CI/CD and Developer Workflows

CI/CD often requires credentials to deploy or run integration tests. This is a common leak vector because pipelines may run code supplied by pull requests or untrusted dependencies.

Principles:

- Use OIDC/workload federation to exchange pipeline identity for short-lived tokens.
- Separate build, test, and production deployment pipeline permissions.
- Never grant production secrets to jobs running from forks or untrusted pull requests.
- Mask secrets in logs, but do not treat masking as complete protection.
- Never pass secrets via command lines or artifacts.
- Limit secret exposure strictly to the job steps that need them.
- Revoke identities/credentials after the job or per TTL.
- Audit who/which commit/workflow/environment requested secrets.

Developer workstations should use SSO and dedicated dev permissions. Do not download production secrets to laptops just to debug without approval and proper data protection controls.

## 16. Common Mistakes

- **Using root tokens in applications:** a single application vulnerability can compromise the entire secret manager.
- **Sharing one token across multiple services:** makes limiting and tracing compromises difficult.
- **Wildcard policies:** allows one service to read secrets outside its scope.
- **Storing secrets in Git and deleting them in a later commit:** Git history and artifacts can still retain the credentials.
- **Putting secrets into image/container layers:** secrets persist across every copy of the image.
- **Passing secrets via command lines/URLs:** easily exposed via history, process lists, or logs.
- **Using environment variables without risk assessment:** secrets can appear in dumps and subprocesses.
- **No rotation:** long-lived credentials remain valid indefinitely after exposure.
- **Deleting secrets from Vault without revoking at the provider:** old credentials continue to work.
- **Not managing leases:** dynamic credentials outlive their intended life or get orphaned.
- **Infinite caching:** workloads keep using old secrets after revocation.
- **Using one secret across all tenants:** one tenant incident impacts all other tenants.
- **Allowing applications to pick secret paths dynamically:** can create cross-tenant credential read paths.
- **Logging secret manager responses:** tokens or secret values get written to logs.
- **Not protecting backups/audits:** copies and evidence become leak vectors.
- **Not testing restore/rotation:** issues are discovered only during real incidents.

## 17. Pre-Release Checklist

- [ ] Secrets are classified separately from regular configuration and user data.
- [ ] Secrets are absent from source code, Git history, images, artifacts, and public config files.
- [ ] An inventory exists for secrets: owner, service, environment, provider, purpose, and expiry.
- [ ] Each workload has its own identity; no root/admin tokens are used at runtime.
- [ ] Auth methods bind the exact workload, namespace, audience, or environment.
- [ ] Policies grant only necessary permissions on specific paths/engines.
- [ ] Read/write/delete/list/admin permissions are separated.
- [ ] Production secrets cannot be read by staging/dev workloads.
- [ ] Tenant mappings are verified before resolving secret references.
- [ ] Secret manager connections use TLS, hostname verification, and appropriate network policies.
- [ ] Encryption at rest, KMS/HSM, and backups are protected per threat model.
- [ ] Static secrets have versioning and rotation plans; dynamic secrets have lease/renew/revoke.
- [ ] Applications never put secrets into URLs, command lines, logs, or client responses.
- [ ] Injection/runtime retrieval methods are chosen with controlled permissions/caching.
- [ ] Rotations include overlap, rollout, verification, and revocation of old credentials.
- [ ] Incident runbooks revoke at both the secret manager and target systems.
- [ ] HA, degraded mode, backup/restore, and recovery keys have been tested.
- [ ] Audits record identity/path/version/action without recording secret values.
- [ ] Alerts exist for abnormal reads, policy drift, root token usage, and abnormal leases.
- [ ] CI/CD uses short-lived identities; untrusted pull requests cannot read production secrets.
- [ ] Negative tests prove workloads cannot read out-of-scope secrets.
- [ ] Tests cover rotation, expiry, revocation, manager outage, and log redaction.

Storing secrets in a Vault or secret manager is part of API security design, because credentials determine what a service can do in other systems. When workloads use distinct identities, policies restrict by service/environment, secrets are encrypted and distributed in a controlled way, and rotation/revocation/auditing are fully operated, the system significantly reduces the blast radius when an API or credential is compromised.
