# Decryption, Keystore, Certificate, or Secret Access Permission Failures

Spring Cloud Config can load configuration from Git, Vault, JDBC, or the filesystem and distribute it to multiple Spring Boot applications. Some values are encrypted with Spring Cloud Config's encryption mechanism; others are protected by a secret manager such as Vault. Connections to Config Server may also use TLS or mTLS. Consequently, an error that looks like “cannot read secret” can stem from the wrong encryption key, an unreadable keystore, an untrusted certificate, an expired token, or an ACL denying path reads.

Proper diagnosis begins by classifying the failure along its boundary: **value decryption**, **connection certificate verification**, **identity authentication**, or **secret read authorization**. These layers have distinct credentials, stores, and verification methods. Never resolve errors by disabling TLS verification, granting wildcard permissions, or printing secrets to logs; instead, collect non-sensitive metadata, verify the right identity, and fix the exact failing layer.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `{cipher}` decryption failures from TLS handshake failures and Vault authorization errors.
- Check symmetric keys, RSA key pairs, aliases, passwords, and keystore formats.
- Distinguish encryption keystores from TLS keystores and truststores.
- Diagnose `PKIX path building failed`, hostname mismatches, certificate expiry, and mTLS rejections.
- Distinguish authentication failures from ACL `permission denied` errors when reading Vault.
- Verify KV v1/v2 paths, namespaces, and scoped `read`/`list` capabilities.
- Troubleshoot Git credentials, SSH keys, and filesystem permissions on secret files.
- Rotate encryption keys, certificates, and secrets without losing the ability to decrypt existing data.
- Gather evidence and troubleshoot incidents without leaking passwords, tokens, or plaintext secrets.

## 2. Classify the Issue Before Fixing

Do not start by changing passwords or regenerating keystores. First, pinpoint at which step the request fails.

```mermaid
flowchart TD
    A[Config Client cannot fetch configuration] --> B{Did HTTPS connection succeed?}
    B -->|No| C[TLS: chain, SAN, expiry, mTLS]
    B -->|Yes| D{Did Config Server authenticate to backend?}
    D -->|No| E[Authentication: token, credentials, identity]
    D -->|Yes| F{Does backend allow reading the path?}
    F -->|No| G[Authorization: ACL, policy, namespace, KV path]
    F -->|Yes| H{Can encrypted value be decrypted?}
    H -->|No| I[Encryption: key, alias, password, algorithm]
    H -->|Yes| J[Check property source, profile, and binding]
```

| Error Group | Common Symptoms | Components to Check |
| --- | --- | --- |
| Encryption/decryption | `{cipher}` not decrypted, `BadPaddingException`, `InvalidKeyException`, missing alias | `encrypt.key`, encryption keystore, key alias, and key password |
| TLS server identity | `PKIX path building failed`, certificate expired, SAN mismatch | Client truststore, server certificate chain, and hostname |
| mTLS client identity | `certificate_required`, `bad_certificate`, handshake rejected | Client keystore and server truststore |
| Backend authentication | HTTP 401, Vault login failure, Git authentication failed | Token, AppRole, SSH key, workload identity |
| Backend authorization | HTTP 403, Vault `permission denied`, Git repository access denied | ACL/policy, path, namespace, repository permissions |
| File access | `AccessDeniedException`, keystore load failure, file not found | Volume mount, file path, and OS/container user |

A single request can traverse multiple layers. For example, TLS to Vault succeeds while the token lacks permission to read the secret; or Config Server reads ciphertext from Git yet lacks the private key to decrypt it. Record the request ID, service identity, backend, sanitized path, and exception class before changing configuration.

## 3. Safe Evidence Collection Procedure

When an error occurs, collect the following details:

- Timestamp and timezone of the incident.
- Application, profile, label, and Config Server instance handling the request.
- Backend type and mount/repository name without credentials.
- Error class, HTTP status, and correlation/request ID.
- Alias name, keystore/truststore type, and certificate validity dates; do not export private keys.
- Vault namespace and normalized path if policy allows logging them.
- Release/commit ID and latest deployment timestamp.
- Differences between passing instances and failing instances.

Do not collect or send in tickets/chats:

- Plaintext secrets, tokens, passwords, or private keys.
- Full `vault kv get` output containing secret values.
- URLs with embedded usernames/passwords.
- `Authorization` headers, cookies, or AppRole Secret IDs.
- Real keystore/truststore files or memory dumps.

If you need to prove two values are identical, use a non-sensitive test fixture or compare fingerprints generated through a secure procedure. Never print secrets in a terminal and send screenshots to others.

## 4. `{cipher}` Value Decryption Failures

Spring Cloud Config supports encrypting and decrypting configuration values. Ciphertext values in a repository are typically marked with the `{cipher}` prefix. Config Server uses encryption material configured on the server to decrypt values before returning configuration to the client via server-side decryption.

Example configuration file containing ciphertext:

```yaml
spring:
  datasource:
    username: app_user
    password: "{cipher}AQB...ciphertext..."
```

The placeholder string above is not usable ciphertext. Never replace `{cipher}` with plaintext in the repository just to bypass decryption failures.

Common causes:

- Config Server lacks an encryption key or keystore.
- The server is using a different key than the one that encrypted the value.
- The private key does not match the certificate/public key used for encryption.
- Wrong keystore password or private-key password.
- Configured alias does not exist or points to an entry without a private key.
- Incompatible keystore format/type.
- Keystore file is not mounted or the process lacks read permission.
- Ciphertext was truncated, re-encoded, or altered during commit/copy.
- Config Server replicas do not share the same encryption material.

### Signals to Watch For

Several Java exceptions commonly surface during decryption:

| Exception/Symptom | What to Check |
| --- | --- |
| `BadPaddingException` | Wrong key, corrupted ciphertext, or algorithm/padding mismatch |
| `IllegalBlockSizeException` | Encrypted data does not match expected block/format or was truncated |
| `InvalidKeyException` | Invalid key, unsupported key length/algorithm, or wrong key entry |
| `UnrecoverableKeyException` | Cannot unlock private key due to wrong key password or entry mismatch |
| `NoSuchAlgorithmException` | Provider/JDK does not support the configured algorithm |
| `FileNotFoundException` or `AccessDeniedException` | Wrong keystore path, unmounted volume, or insufficient file read permissions |

Exceptions may be wrapped inside Spring or HTTP errors. Locate the root cause in restricted-access server logs, redacting messages if they include sensitive paths or details.

## 5. Check the Symmetric Encryption Key

With symmetric encryption, the same secret key is used to encrypt and decrypt. Config Server can receive the key via `encrypt.key` or the corresponding environment variable.

Configuration example:

```yaml
encrypt:
  key: ${CONFIG_ENCRYPTION_KEY}
```

The `CONFIG_ENCRYPTION_KEY` variable must be supplied from a secret manager or platform secret injection. Never commit the key to Git or print environment variables to logs to inspect it.

Checklist:

1. Confirm the variable is injected into the right Config Server process/container.
2. Confirm the value is non-empty and matches the key used to encrypt current ciphertext.
3. Confirm all Config Server replicas use the same key within the same release phase.
4. Check for unintended whitespace/newlines introduced by secret files or environment injection.
5. Verify the key was not rotated on one replica while other replicas still hold the old key.
6. Confirm the algorithm and ciphertext format are compatible with the running version.

Never print key values to compare across replicas. Compare secret versions/identifiers provided by the secret manager or verify via an internal health check that does not expose the key.

## 6. Check the RSA Encryption Keystore

With RSA/asymmetric encryption, the public key is used to encrypt and the matching private key is used to decrypt. Config Server needs access to the right private-key entry.

Example encryption keystore configuration:

```yaml
encrypt:
  key-store:
    location: file:/run/secrets/config-encryption.p12
    password: ${CONFIG_ENCRYPTION_STORE_PASSWORD}
    alias: config-encryption
    secret: ${CONFIG_ENCRYPTION_KEY_PASSWORD}
```

Each property has a distinct purpose:

- `location`: keystore location.
- `password`: password to open the keystore.
- `alias`: entry containing the key pair to use.
- `secret`: password protecting the private key entry if different from the store password.

Property names and binding must match the Spring Cloud Config version in use. If using JKS instead of PKCS12, ensure the configured store type matches the actual file.

### List Aliases Without Exporting Private Keys

```bash
keytool -list -v \
  -keystore /run/secrets/config-encryption.p12 \
  -storetype PKCS12
```

The command prompts interactively for the store password. Never pass real passwords on command-line arguments. Check:

- Whether alias `config-encryption` exists.
- Whether the entry is a `PrivateKeyEntry` when Config Server needs a private key to decrypt.
- Whether the certificate chain matches the key pair used to encrypt.
- Whether certificate validity dates and algorithm/key size are appropriate.

`keytool -list` only verifies structure and entry metadata; it does not prove the private key can decrypt a specific ciphertext. Perform a decryption test using test-only ciphertext in an isolated environment.

### Do Not Confuse Encryption Keystores With TLS Keystores

Java KeyStore is a container format for keys/certificates, but the purposes differ:

| Store | Example Property | Purpose |
| --- | --- | --- |
| Config Server encryption keystore | `encrypt.key-store.*` | Holds private key to decrypt `{cipher}` configuration |
| TLS server keystore | `server.ssl.key-store` | Provides Config Server's HTTPS identity |
| TLS client keystore | `spring.cloud.config.tls.key-store` | Provides client certificate when Config Client uses mTLS |
| TLS truststore | `server.ssl.trust-store`, `spring.cloud.config.tls.trust-store` | Trusts peer CAs/certificates during TLS handshakes |

Do not change `encrypt.key-store.location` to fix an HTTPS certificate error. Likewise, do not import a config-decryption private key into a truststore. Keeping separate stores per purpose reduces permission mix-ups and simplifies rotation.

## 7. Wrong Alias, Password, or Keystore Format Errors

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| `Keystore was tampered with, or password was incorrect` | Wrong store password or file is not the expected keystore | Check secret version, file mount, store type, and password injection |
| `Alias ... does not identify a key entry` | Wrong alias or alias points to a trusted certificate rather than a private key | List aliases; select the right `PrivateKeyEntry` |
| `UnrecoverableKeyException` | Wrong private-key password | Check `encrypt.key-store.secret` and entry password |
| `Invalid keystore format` | JKS/PKCS12 file does not match configured type or file is corrupted | Confirm format with `keytool` and configure matching store type |
| File not found | Wrong classpath/file URI or secret volume not mounted | Check path inside container and mount configuration |
| Only one replica decrypts successfully | Replicas use different key versions, files, or aliases | Compare secret versions/metadata and roll out consistently |

When keystores are mounted from Kubernetes Secrets or a secret manager, check container user/group and file mode. A file existing on disk does not guarantee the Java process has read permissions.

## 8. Algorithm or Java Environment Errors

Encryption algorithms depend on the JDK, crypto providers, and security policies. Older Java runtimes may throw `Illegal key size` when using algorithms or key lengths disallowed by policy.

How to handle:

- Record Config Server's JDK vendor and version.
- Identify the actual algorithm in use, not just the key name.
- Check crypto providers and runtime security policies.
- Prefer a supported JDK and configure algorithms aligned with current security recommendations.
- Never shorten key lengths or downgrade to weak algorithms just to make tests pass.
- Test encrypt/decrypt with dummy data after upgrading JDKs or providers.

If ciphertext was produced by an older version, check compatibility before changing algorithms. Never rotate keys/algorithms in production without safe backups and a plan to re-encrypt existing data.

## 9. `/encrypt` and `/decrypt` Endpoints Not Working

Spring Cloud Config Server exposes encryption/decryption endpoints when features and security settings allow. These endpoints can accept plaintext in request bodies; therefore, they must be guarded as a sensitive surface.

Questions to check:

- Is encryption support enabled and configured on Config Server?
- Do requests reach the intended Config Server instance?
- Are HTTP method and `Content-Type` right?
- Is a proxy, gateway, or shell altering the request body?
- Does the server have access to the encryption key/keystore?
- Do authentication/authorization allow the caller to invoke the endpoint?
- Is the endpoint exposed to untrusted networks?

Never test with real passwords on shared terminals or inside CI logs. Use a test-only string and send bodies in ways that do not persist in shell command history. Never log plaintext responses or save them in artifacts.

If an endpoint returns 401/403, fix HTTP endpoint authentication/authorization. If the request is accepted yet decryption fails, inspect the key/keystore/ciphertext. Those are two separate layers.

Do not expose the decrypt endpoint publicly just to aid operations. Permit only authorized groups or pipelines, over TLS and network policies, while auditing requests without logging plaintext.

## 10. Certificate Trust and `PKIX path building failed`

A PKIX error usually means the JVM cannot build a certificate chain from the peer's certificate to a trust anchor trusted by the truststore.

Common causes:

- Client truststore lacks the root or intermediate CA.
- Server does not send the full intermediate certificate chain.
- Client is using a different truststore than expected.
- Certificate is expired or not yet valid.
- A TLS proxy presents a different certificate from the Config Server backend.
- Container failed to mount the truststore or mounted an old file.

### Check Server Certificate Chain

```bash
openssl s_client \
  -connect config.example.internal:8888 \
  -servername config.example.internal \
  -CAfile company-root-ca.pem \
  -showcerts \
  -verify_return_error
```

Inspect the chain sent by the server and the verification result. `-servername` sends SNI for the hostname. `-CAfile` specifies the CA used for verification. Never use `-verify 0` or `-noverify` to treat a connection as valid.

### Check Certificate SAN and Expiry

```bash
openssl x509 -in config-server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

The hostname in the Config Client URI must match the certificate's SAN. If the client calls `config.internal.example`, the certificate needs a matching DNS SAN. A certificate signed by a trusted CA whose SAN does not match must still be rejected.

### Check the Truststore

```bash
keytool -list -v \
  -keystore /run/secrets/config-server-truststore.p12 \
  -storetype PKCS12
```

Confirm the expected CA alias exists. Private keys do not belong in a truststore. When adding a CA, verify the certificate source through a trusted channel before importing it.

## 11. Hostname, Expiry, and mTLS Errors

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `No subject alternative DNS name matching ...` | URL hostname missing from SAN | Use the matching hostname or issue a certificate with the right SAN |
| `certificate has expired` | Certificate expired | Issue and deploy a new certificate; check expiry alerting |
| `NotBefore` in the future | Certificate not yet valid or clock skew | Check system clock and issuance time |
| `certificate_required` | Server requires a client certificate but client sent none | Configure client keystore and mTLS properly |
| `bad_certificate` | Client certificate has wrong chain, EKU, or was rejected | Check client certificate and server truststore |
| TLS handshake failure | Incompatible protocol/cipher/certificate | Compare TLS logs on both sides and protocol policies |

With mTLS, distinguish the two directions clearly:

- Config Client uses its truststore to verify Config Server.
- Config Client uses its keystore to present its client certificate/private key.
- Config Server uses its keystore to present its server certificate/private key.
- Config Server uses its truststore to verify the client certificate.

If `server.ssl.client-auth=need`, clients without a valid certificate will not complete the TLS handshake. If client certificates are terminated at a proxy, ensure the backend trusts identity headers only from the authenticated proxy and cannot be reached directly to spoof headers.

Never fix errors by disabling hostname verification or using a trust-all certificate manager. Doing so strips away a critical layer of TLS protection.

## 12. Distinguish Authentication From Authorization When Accessing Vault

Vault enforces two separate checks:

1. **Authentication:** which identity is making the request? E.g., token, AppRole, Kubernetes auth, or cloud IAM.
2. **Authorization:** which operations is that identity allowed to perform on which paths? ACL policies determine capabilities.

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Login fails or 400/401 | Wrong credentials, expired token, mismatched role binding | Auth method, token TTL, AppRole Secret ID, service account/audience |
| `permission denied` or 403 | Identity authenticated, but lacks required capability | Policy attached to token and actual API path |
| Secret not found or 404 | Wrong mount, path, namespace, or KV version | Mount path, KV v2 `/data/`, and namespace header |
| Only one Pod fails | Different secret injection, identity binding, or token renewal | Service account, token sink, secret mount, and Pod clock |

Never grant a root token just to “test if it can read.” A root token bypasses the boundaries runtime must obey and does not identify the minimal policy needed.

## 13. Check KV v1/v2 Paths and ACLs

Suppose the mount is named `kv` and the logical secret is `orders/prod`.

| Component | KV v1 | KV v2 |
| --- | --- | --- |
| ACL/API path to read data | `kv/orders/prod` | `kv/data/orders/prod` |
| Metadata path | No KV v2 layer | `kv/metadata/orders/prod` |
| Read capability | `read` on secret path | `read` on `/data/` path |
| List capability if needed | `list` on matching path | `list` on `/metadata/` path |

Example checking capabilities of the current token:

```bash
vault token capabilities kv/data/orders/prod
```

Run in the exact Vault namespace using Config Server's runtime identity or a test token with an equivalent policy. The expected output allows `read` on the required path. With an orders-only policy, reading `kv/data/payments/prod` must be denied.

If the backend needs to list keys, grant `list` only on the narrow metadata path. Never grant wildcard `list` or `read` across the entire mount just to make an error go away.

## 14. Check Vault Namespace and Identity

Vault Enterprise namespaces are isolated administrative contexts. A `kv` mount in namespace `platform/orders` can be completely separate from a `kv` mount in `platform/payments`.

When Config Server reports secret not found or `permission denied`, verify:

- Which namespace the token was issued in.
- Whether Config Server sends the right `X-Vault-Namespace`.
- Mount path and KV version in that namespace.
- Whether the policy is attached to the active token/role.
- Whether Config Server is running with an old token or the new token.
- Whether the token expired or renewal failed.

With Kubernetes auth, check the role binding for namespace and service account, audience, and service account token lifetime. With AppRole, verify Role ID/Secret ID via secret manager and check TTL/wrapping policies; never print Secret IDs to debug.

If Vault Agent delivers tokens via a file sink, check file read permissions for the Config Server process and auto-auth/renewal status. A file existing on disk that the process cannot read still results in authentication failure.

## 15. Git or Filesystem Access Permission Failures

Not every secret-loading error comes from Vault. Config Server may read ciphertext or secret files from a separate repository.

### Git Over HTTPS

- HTTP 401 usually indicates invalid or missing credentials.
- HTTP 403 usually indicates the identity was recognized, but lacks required repository/branch permissions.
- Check token scopes, expiry, repository permissions, and secret injection.
- Never embed tokens in URLs or log remote URLs containing credentials.

### Git Over SSH

- `Permission denied (publickey)` usually relates to the SSH private key or repository permissions.
- `Host key verification failed` relates to `known_hosts`/server host keys, not the TLS truststore.
- Check mounted SSH keys, file modes, the user running Config Server, and verified host key fingerprints.
- Never disable host key checking in production to bypass errors.

### Keystore Files or Secret Volumes

- Check paths inside the container, not just host paths.
- Check owner, group, and file permissions for the user running Java.
- Verify secret volumes are mounted before the process starts.
- Check whether symlinks or file rotation left the path pointing to an old file.
- Never print keystore or secret file contents to verify them.

## 16. Compare State Across Config Server Replicas

In HA deployments, replicas need compatible encryption material and backend identities. If one replica uses the new key while another uses the old key, the same request may succeed or fail depending on which instance the load balancer picks.

Non-sensitive checks across replicas:

| Attribute | Must Be Consistent? | Safe Comparison Method |
| --- | --- | --- |
| Encryption key version/secret version | Yes, for ciphertext to decrypt | Secret manager version ID or release metadata |
| Keystore alias | Yes | Alias and entry type, without exporting private keys |
| Keystore file version | Yes | Managed artifact/version ID or checksum |
| TLS server certificate | Per endpoint and hostname | Serial, issuer, SAN, and expiry |
| Truststore CA set | Per connection policy | Verified CA alias/fingerprint |
| Vault namespace/mount/KV version | Yes | Config metadata without tokens |
| Vault runtime identity/policy | Per service boundary | Role/policy name and audit identity |
| Git revision/label | Consistent within the same release | Non-sensitive commit SHA/label |

Do not use private keys or token hashes as everyday diagnostic info. Rely on version IDs, certificate fingerprints, and metadata provided by management systems.

## 17. Rotate Encryption Keys Safely

Changing the encryption key before re-encrypting all ciphertext can leave Config Server unable to decrypt existing values. Plan rotation around the data lifecycle.

High-level procedure:

1. Inventory all `{cipher}` ciphertexts stored in repositories or backends.
2. Identify the current key/version and where it is securely stored.
3. Generate a new key following your organization's key management procedure.
4. Use a controlled process to decrypt old data with the old key and re-encrypt with the new key.
5. Review changes, verify ciphertext counts, and test decryption using test-only data.
6. Deploy Config Server capable of decrypting the new ciphertext across all replicas.
7. Verify clients receive the right values and decryption errors disappear.
8. Retain the old key for an approved rollback window in separate secure storage.
9. Once no ciphertext depends on the old key, retire/revoke the old key per policy.

Do not assume Spring Cloud Config automatically manages a key ring or re-encrypts an entire repository when `encrypt.key` changes. Design transition mechanics around the actual capabilities of your version and key management tooling.

If key compromise is suspected, prioritize revoking/rotating per incident procedures and assess every ciphertext that may have been exposed. Removing a commit from the current branch does not erase copies in Git history, clones, caches, or backups.

## 18. Rotate TLS Certificates and Vault Secrets

### TLS Certificates

- Issue new certificates with proper SAN, EKU, and chains.
- If the CA changes, add the new CA to peer truststores before switching certificates.
- During transition, trust both old and new CAs concurrently per policy.
- Deploy the new certificate and verify every Config Server/Client replica.
- After all connections use the new chain, remove the old CA from truststores.
- Monitor expiry and maintain a rollback plan.

### Vault Tokens/Secrets

- Provision a new identity/token with minimal policy.
- Verify the new token reads required paths and cannot read out-of-scope paths.
- Update workloads/secret injection via a controlled rollout.
- Verify renewal and audit logs under the new identity.
- Revoke the old token after all replicas have switched over.
- If a business secret is compromised, rotate the secret on the target system; changing the value in Vault alone does not automatically invalidate the old credential on the database/API.

Do not rotate encryption keys, TLS certificates, and Vault tokens simultaneously unless necessary. Changing one layer at a time makes it clear which step failed if something breaks.

## 19. Handling Suspected Secret Exposure

If a secret is discovered in Git, logs, CI artifacts, or tickets:

1. Identify credential type, target system, and potential exposure window.
2. Revoke or rotate the credential on the target system as soon as possible per incident process.
3. Inspect audit logs and anomalous access using metadata, without copying plaintext secrets.
4. Delete or restrict access to artifacts or logs containing the value per retention procedures.
5. If the secret entered Git history, treat it as compromised even after removing the file in a newer commit; assess clones, forks, caches, and backups.
6. Re-encrypt data if an encryption key was affected.
7. Audit all Config Server replicas, CI runners, and client instances.
8. Document root cause and preventive controls.

Rewriting Git history may reduce casual visibility, but it never replaces credential rotation. Never paste real secrets into chats, issues, or logs during investigation.

## 20. Quick Diagnostic Matrix

| Symptom | Check First | How to Handle |
| --- | --- | --- |
| Ciphertext still reaches client | Whether Config Server decrypts; whether key is loaded | Check server encryption configuration and response for that version |
| `BadPaddingException` | Whether key/alias and ciphertext match | Use the right key, verify ciphertext was not altered; test decrypt with fixture |
| `UnrecoverableKeyException` | Store password and key-entry password | Check secret injection and private-key alias |
| `Invalid keystore format` | Configured store type vs. actual file | Select JKS/PKCS12 properly and check mounted file |
| `PKIX path building failed` | Client truststore and server chain | Add verified CA/intermediate certificates |
| SAN/hostname mismatch | URL hostname vs. certificate SAN | Fix DNS/URI or issue certificate with matching hostname |
| Certificate expired | Validity dates and rollout | Renew, deploy new certificate, and check replicas |
| `certificate_required` | Whether client sends a certificate | Configure client keystore and mTLS |
| Vault 401/login failure | Token/auth method | Re-issue credentials/workload identity and check TTL/renewal |
| Vault `permission denied` | KV path, namespace, and policy | Fix minimal policy on exact API path |
| Vault secret not found | Mount, KV version, and namespace | Check v1/v2 path and namespace context |
| Git `Permission denied (publickey)` | SSH key and repository permissions | Supply right key, check file mode, and verify repo access |
| File access denied | Container user and mount permissions | Fix owner/group/mode or secret volume |
| Only one replica fails | Key/certificate/identity version drift | Compare version metadata and roll out consistently |

## 21. Safe Operations Checklist

- [ ] Classified the error as decryption, TLS, authentication, authorization, or filesystem.
- [ ] Logs and tickets contain no plaintext secrets, tokens, passwords, or private keys.
- [ ] `{cipher}` is decrypted using the exact key/version used to encrypt it.
- [ ] Encryption keystore is kept separate from TLS keystores and truststores.
- [ ] Alias points to the right private-key entry; store/key passwords are checked separately.
- [ ] Keystore format, path, mount, and OS permissions are verified.
- [ ] JDK/provider/algorithm are compatible with existing ciphertext.
- [ ] TLS chain, SAN, expiry, and hostname verification are all valid.
- [ ] mTLS has client keystore and server truststore configured in the right direction.
- [ ] Vault authentication identity and ACL authorization are verified separately.
- [ ] KV v1/v2 API paths and namespaces are exact.
- [ ] No root token or wildcard ACL is granted to bypass errors.
- [ ] Git credentials/SSH keys and `known_hosts` are verified at the right layer.
- [ ] All Config Server replicas have consistent encryption material and backend identities.
- [ ] Separate rotation procedures exist for encryption keys, certificates, and secrets.
- [ ] If a secret leaked, it was rotated on the target system and Git history/logs/artifacts were assessed.
- [ ] `/encrypt` and `/decrypt` endpoints are protected and not exposed publicly.
- [ ] Auditing, expiry alerts, and post-rotation recovery testing are in place.

## 22. References

- [Spring Cloud Config — Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html)
- [Spring Cloud Config — Security](https://docs.spring.io/spring-cloud-config/reference/server/security.html)
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — KV Secrets Engine Version 2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — Authentication](https://developer.hashicorp.com/vault/docs/auth)
