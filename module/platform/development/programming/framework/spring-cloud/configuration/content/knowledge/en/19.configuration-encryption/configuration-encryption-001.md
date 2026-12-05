# Distinguishing Encryption at Rest, TLS, and Read Access Control

Spring Cloud Config distributes configuration to multiple Spring Boot applications. Certain values such as database passwords, API tokens, private keys, or external service credentials must not be exposed in Git, logs, or over the network. To protect them, it is necessary to distinguish three layers of control: **encryption at rest, TLS in transit (encryption in transit), and read access control (authorization/access control)**.

These three layers address different risks. Encryption at rest protects data when it resides in a repository, database, filesystem, or backup. TLS protects data in transit between components. Authorization determines which identities are allowed to read or modify configuration. None of these layers completely replaces the other two.

## 1. Threat model: where should data be protected?

A centralized configuration flow typically has the following storage and transport points:

```mermaid
flowchart LR
    A[Git / Secret Store] -->|TLS| B[Config Server]
    B -->|TLS| C[Config Client]
    B -->|TLS| D[Message Broker]
    A -.-> E[Backup / Snapshot]
    B -.-> F[Local clone / Cache / Logs]
```

Each point carries its own type of risk:

- Someone with Git read access can view repository history and configuration files.
- Backups or snapshots may be accessed outside normal operational procedures.
- An attacker on the network can eavesdrop on or tamper with data if connections are unprotected.
- An account or service account with overly broad permissions can read configuration belonging to other applications.
- Logs, traces, or diagnostic endpoints may inadvertently expose decrypted values.
- If the encryption key resides in the same place as the encrypted data, someone who obtains both can decrypt the secrets.

Therefore, a secure design must identify where sensitive data resides, who needs to read it, who can decrypt it, and which component is responsible for protecting each hop.

## 2. Encryption at rest

Encryption at rest protects data while it resides on a storage device or system, such as:

- Git repositories on the server, mirrors, and clones.
- Databases storing configuration.
- The Config Server's filesystem or persistent volume.
- Backups, snapshots, archives, and disaster recovery replicas.
- Secret stores or disks containing key stores.

Two layers are commonly used together:

1. **Storage-layer encryption:** encrypting volumes, disks, databases, or backups using platform/infrastructure mechanisms.
2. **Configuration value encryption:** encrypting individual sensitive values before committing them to Git; the Config Server decrypts them when serving clients.

Volume encryption helps protect against theft of physical devices or snapshots, but it does not stop users who have OS-level file read permissions. Encrypting individual values in the repository ensures that users with Git read-only access cannot read plaintext if they do not have the decryption key. These two approaches complement each other.

### Encrypting values with Spring Cloud Config

Spring Cloud Config supports encrypting and decrypting configuration values. Encrypted values in a repository are typically marked with the `{cipher}` prefix:

```yaml
spring:
  datasource:
    username: billing_app
    password: '{cipher}AQB...ciphertext...'
```

The Config Server uses the encryption key configured on the server side to decrypt values with the `{cipher}` marker when processing configuration. The client receives the decrypted value in the response, so the connection to the Config Server must still be protected with TLS and access to the server must be controlled.

Do not commit plaintext first and merely add `{cipher}` later while ignoring Git history. If a secret ever appeared in a commit, tag, fork, or backup, treat that secret as potentially compromised and rotate it. Encrypting a new commit does not automatically remove plaintext from old history.

## 3. Symmetric keys and asymmetric keys

Spring Cloud Config can use a symmetric key or an asymmetric keystore for encryption/decryption.

### Symmetric key

A single secret key is used for both encryption and decryption. Conceptual configuration example:

```yaml
encrypt:
  key: ${CONFIG_ENCRYPT_KEY}
```

The `CONFIG_ENCRYPT_KEY` variable must be supplied from a secret manager or the platform's secret management mechanism when the Config Server starts. Do not hardcode the real key into `application.yml`, Git, container images, or shared configuration files.

The advantage is simple configuration. The disadvantage is that both the encrypting and decrypting parties need the same secret; key distribution, storage, backup, and rotation must be managed carefully.

### Asymmetric keys and keystore

With RSA, the encrypting party can use the public key while the Config Server keeps the private key for decryption. The private key must be strictly protected and must not be distributed to teams that only need to encrypt configuration.

Example keystore configuration on the Config Server:

```yaml
encrypt:
  key-store:
    location: file:/run/secrets/config-server.jks
    password: ${CONFIG_KEYSTORE_PASSWORD}
    alias: config-server-key
    secret: ${CONFIG_KEY_PASSWORD}
```

Password values must be supplied via a secret manager or deployment platform. The keystore file should be mounted with minimal read permissions; do not bundle private keys into configuration Git repositories or public images.

| Criterion | Symmetric key | Asymmetric key |
| --- | --- | --- |
| Encryption/decryption key | Same shared secret | Public key encrypts, private key decrypts |
| Distribution to development teams | Must protect the shared secret | Public key can be distributed; private key stays on the server |
| Administration | Simpler, but requires secure secret sharing | Keystore and certificate/key lifecycle management is more complex |
| Suitable use case | Small environments or clear secret management model | Wanting to separate encryption permissions from decryption permissions |

Algorithm and key length choices must follow organizational cryptographic policies and the capabilities of the JDK/runtime in use. Do not invent custom algorithms or reuse a single key for unrelated purposes.

## 4. Encryption in transit (TLS)

TLS protects data while two components exchange it over the network. In a Config system, at least the following connections should be considered:

1. Config Client to Config Server.
2. Config Server to Git server over HTTPS or SSH with proper host verification.
3. Config Server to Vault or secret manager.
4. Applications to the message broker if using Spring Cloud Bus.

Example of Config Server enabling HTTPS with a server keystore:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/config-server-tls.p12
    key-store-password: ${CONFIG_TLS_KEYSTORE_PASSWORD}
    key-store-type: PKCS12
```

The Config Client needs to trust the Config Server's certificate via a truststore or a trust chain managed by the OS/JVM. If mutual TLS is used, both sides verify each other's certificates according to the infrastructure configuration.

TLS provides transport confidentiality, peer authentication, and data integrity within the connection session. TLS **does not encrypt the Git repository on disk**, does not protect backups once stored, and does not decide which users are allowed to read a property source.

Do not disable hostname verification or certificate validation to work around certificate errors. Fix the trust chain, SAN/hostname, certificate expiration, and truststore configuration instead.

## 5. Read access control (authorization/access control)

Authorization determines who is allowed to perform which actions. In a Config Server system, the following must be controlled separately:

- Who is allowed to call endpoints to fetch configuration.
- Which client is allowed to read configuration for which application.
- Who is allowed to access `/encrypt` and `/decrypt`.
- Who is allowed to modify Git repositories, branches, tags, or secret paths.
- Who is allowed to call Actuator endpoints such as `env`, `refresh`, or `busrefresh`.
- Which service account is allowed to read private keys, keystores, and backend credentials.

Spring Security can be used to require authentication and authorization for Config Server endpoints. Permissions should be scoped per application or service group if the architecture requires isolation. Do not grant a single shared account access to read all configuration for every application when each client only needs a subset.

Authorization does not encrypt data. Users with valid read permissions can still see plaintext if the Config Server has decrypted and returned the value. Conversely, data encryption does not replace authorization: if the `/decrypt` endpoint is exposed to unauthorized users, they can ask the server to decrypt ciphertext.

## 6. Comparing the three protection layers

| Layer | What does it protect? | What does it not solve? | Implementation examples |
| --- | --- | --- | --- |
| Encryption at rest | Data stored on disk, database, Git storage, or backups | Does not stop users with runtime access from reading plaintext | Volume encryption, database encryption, `{cipher}` in Git |
| TLS | Data transmitted between client/server/backend | Does not protect data already stored on disk; does not enforce read permissions | HTTPS, mTLS, TLS to broker/Vault |
| Authorization | Determines identity and permissions to read/write/call endpoints | Does not encrypt data if a user holds valid permissions | Spring Security, RBAC, Git ACL, Vault policy |

For example, a Git file containing `{cipher}...` served over plain HTTP without TLS can still leak metadata or be tampered with in transit. A Config Server using HTTPS while the repository stores plaintext passwords still leaks secrets if Git or backups are accessed. A server with both TLS and encryption at rest that allows every client to call `/decrypt` is still at risk of abuse.

## 7. Using encrypt/decrypt endpoints safely

Config Server provides encryption/decryption endpoints when the corresponding feature is configured and enabled. Typically:

- `POST /encrypt` accepts plaintext and returns ciphertext.
- `POST /decrypt` accepts ciphertext and returns plaintext.

Example of an encryption operation in a protected local environment:

```bash
curl -X POST \
  -H 'Content-Type: text/plain' \
  --data-binary 'example-secret' \
  https://config-server.internal:8443/encrypt
```

The resulting ciphertext is placed into the repository with the `{cipher}` marker:

```yaml
spring:
  datasource:
    password: '{cipher}AQB...ciphertext...'
```

The decrypt endpoint can return plaintext, so it must be protected more strictly than regular configuration-reading endpoints. Only authorized operations teams or pipelines should have permission to call this endpoint. If direct HTTP encryption/decryption is not needed in production, consider disabling or restricting these endpoints according to the configuration capabilities of the version in use.

Do not pass plaintext secrets through shell history, tickets, chat, or CI logs. If a pipeline calls `/encrypt`, pass data via protected secret inputs and ensure outputs/logs do not print plaintext. Do not save `/decrypt` responses as unencrypted artifacts.

## 8. Protecting the encryption key matters more than ciphertext

Ciphertext is only secure when the decryption key is protected independently. If an attacker obtains both the repository and the key, they can decrypt the data. Key principles:

1. Store symmetric keys or private keys in a secret manager, KMS, HSM, or a protected keystore.
2. Do not commit keys in the same repository that holds ciphertext.
3. Restrict which service accounts can read the key; do not grant access to every Config Client.
4. Separate encryption and decryption permissions when using a public/private key model.
5. Back up keys under a controlled recovery process; losing a key can render encrypted configuration undecryptable.
6. Audit key reads, usage, changes, and rotations.
7. Do not print keys, plaintext, or secrets in exceptions, debug logs, or telemetry.

The Config Server is what needs decryption permission if the server performs `{cipher}` decryption before returning configuration. Therefore, runtime access to the server itself and the host/container running the server must be tightly protected.

## 9. Key rotation and handling suspected exposure

Encryption keys have a lifecycle: creation, distribution, usage, backup, rotation, and revocation. When rotating keys, ensure that values in the repository can be decrypted by the key material currently used by the Config Server.

General rotation procedure:

1. Generate a new key in the KMS/keystore according to organizational policy.
2. Determine how the current Spring Cloud Config version selects keys and whether it supports a multi-key transition period; do not assume it automatically tries every old key.
3. Re-encrypt configuration values with the new key in a secure environment.
4. Deploy the Config Server with the new key or a tested transition configuration.
5. Call a test configuration endpoint and verify that values are decrypted properly.
6. Roll out consistently across all Config Server instances to avoid instances using different keys.
7. After confirming no ciphertext depends on the old key, revoke the old key according to procedure.

If a key or plaintext secret is suspected of being exposed, do not merely re-encrypt the same secret. Revoke/rotate the credential itself on the target system, update the new ciphertext, inspect Git history and backups, and review audit logs to determine the scope of impact. Re-encrypting an exposed password does not invalidate the old password.

## 10. Example architecture for protecting a credential

Suppose `billing-api` needs a password to connect to a database:

1. The development team creates the credential in a secret manager or database provisioning system.
2. The credential is encrypted using the Config Server `/encrypt` endpoint or an approved tool using the corresponding public key.
3. The Git repository stores only the ciphertext with the `{cipher}` marker.
4. The Config Server fetches the repository over an authenticated, TLS-protected connection; the server keeps the decryption key in a secret store/keystore.
5. The Config Server decrypts the value when building the response for `billing-api`.
6. The Config Client authenticates with the Config Server over HTTPS and receives the required configuration.
7. The application binds the password into its runtime configuration; logs, Actuator, and dumps must be protected so the value is not exposed.

In this architecture, a Git reader without the key sees only ciphertext; a network eavesdropper cannot read the response thanks to TLS; an unauthorized client cannot retrieve the configuration due to authorization. Even so, an authorized client that receives plaintext must still be protected as a place that holds secrets.

## 11. Common mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Enabling only HTTPS | Git, backups, or disks may still contain plaintext | Add encryption at rest and secret-value encryption |
| Encrypting only with `{cipher}` | Plaintext can leak in transit or via the decrypt endpoint | Use TLS and protect endpoints |
| Using one shared account to read all apps | A compromised client can read unrelated configuration | Apply least-privilege permissions per application/group |
| Putting `encrypt.key` in Git | Anyone who can read the repository has both ciphertext and key | Fetch the key from a secret manager/KMS |
| Allowing everyone to call `/decrypt` | The endpoint becomes a secret-decryption oracle | Enforce authentication, authorization, and network restrictions; disable if unneeded |
| Committing plaintext then deleting it in a later commit | Git history and backups still retain the secret | Rotate the credential and handle history per policy |
| Rotating keys without re-encrypting ciphertext | The new Config Server may fail to decrypt old configuration | Plan a transition and test key compatibility |
| Logging the entire Environment | Plaintext may appear in logs/traces | Mask data and log only safe metadata |

## 12. Checklist for securing Spring Cloud Config configuration

- [ ] Classify which properties are secrets and disallow committing plaintext.
- [ ] Enable encryption at rest for Git storage, databases, volumes, and backups per infrastructure policy.
- [ ] Encrypt sensitive values in the repository using an approved mechanism, such as `{cipher}`.
- [ ] Store symmetric keys/private keys outside Git and outside container images.
- [ ] Use TLS for Client–Config Server, Config Server–Git/Vault, and broker connections.
- [ ] Authenticate and authorize configuration-reading endpoints, `/encrypt`, `/decrypt`, and Actuator.
- [ ] Grant least-privilege read access per application/service account.
- [ ] Maintain procedures for key backup, rotation, revocation, and recovery.
- [ ] Check Git history, backups, and logs whenever a secret was ever committed in plaintext.
- [ ] Verify Config Server responses, client binding, and masking before release.

## 13. Combining all three layers in practice

A sound design typically uses all three layers:

1. **At rest:** encrypt disks, databases, backups, and secret values in Git; store keys in a KMS/secret manager.
2. **In transit:** use TLS between components and verify certificates/hostnames; use mTLS if mutual authentication is required.
3. **Access control:** authenticate clients, authorize by application, restrict administrative endpoints, and audit activity.

When Vault or a secret manager is also involved, clearly define which system is the source of truth for credentials, how long the Config Server retains plaintext, and which clients are allowed to receive it. Avoid duplicating secrets across too many repositories or caches without a clear need.

Encryption at rest, TLS, and read access control are three complementary layers. Encryption at rest protects stored copies; TLS protects data in transit; authorization limits who can access data. Combining them with independent key management, rotation, and auditing keeps centralized configuration across multiple Spring Boot applications secure throughout its entire lifecycle from Git to runtime.
