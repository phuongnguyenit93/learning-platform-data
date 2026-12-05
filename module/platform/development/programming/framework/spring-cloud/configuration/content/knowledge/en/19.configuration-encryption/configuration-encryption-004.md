# Symmetric Encryption with `encrypt.key`

Spring Cloud Config allows storing sensitive configuration values as ciphertext in a repository or remote backend. With symmetric encryption, the Config Server uses the same secret to encrypt and decrypt. The `encrypt.key` property supplies that secret; the `ENCRYPT_KEY` environment variable is a convenient way to provide the key at deployment time without writing it into configuration files.

When a repository contains a property starting with `{cipher}`, the Config Server decrypts the value by default before returning the property source to the Config Client. Thus, Git stores only ciphertext while the application receives plaintext over a protected HTTP connection. This mechanism protects data at rest in the repository; it does not replace TLS, authentication, authorization, or a dedicated secret management system.

## Learning objectives

After this lesson, you will be able to:

- Explain how symmetric encryption shares a single key in Spring Cloud Config.
- Configure `encrypt.key` or supply the key via `ENCRYPT_KEY`.
- Encrypt and decrypt values using the `/encrypt` and `/decrypt` endpoints.
- Place the `{cipher}` prefix properly in YAML and properties files.
- Understand how Config Server decrypts property sources before sending them to clients.
- Recognize responses when decryption fails and inspect fallback values.
- Protect keys, encrypt/decrypt endpoints, and key rotation workflows.

## How does symmetric encryption work?

Symmetric encryption uses the same secret for both directions:

- When encrypting, the system uses the secret key and plaintext to produce ciphertext.
- When decrypting, the system uses that exact same key and ciphertext to recover plaintext.

In Spring Cloud Config, the Config Server holds `encrypt.key`. Anyone who holds the key can decrypt data encrypted with that key, so the key must be protected like a credential with read access to all ciphertext encrypted with it.

```mermaid
flowchart TD
    P[Plaintext: sensitive configuration value] --> E[Config Server /encrypt]
    K[encrypt.key: secret key] --> E
    E --> C[Ciphertext]
    C --> R[Git or configuration repository]
    R --> S[Config Server reads {cipher}... property]
    K --> D[Config Server decrypts]
    S --> D
    D --> H[Plaintext in Config Server response]
    H --> L[Config Client over HTTPS]
```

The key must not be stored alongside ciphertext in Git. If a repository reader can also obtain `encrypt.key`, encryption at rest loses its purpose. Also do not use `encrypt.key` as a database password, service token, or TLS key; each purpose requires its own credential.

## Configuring `encrypt.key`

On the Config Server, `encrypt.key` is a secret string. It can be declared via a placeholder:

```yaml
encrypt:
  key: ${ENCRYPT_KEY}
```

At deployment time, the platform supplies `ENCRYPT_KEY` from a secret manager, a protected Kubernetes Secret, workload secret injection, or an equivalent mechanism. Do not replace the placeholder with the real key value and commit the file to Git.

Spring Boot also maps the `ENCRYPT_KEY` environment variable directly to the `encrypt.key` property; therefore, you can simply supply the environment variable without declaring the property in YAML. Example variable name:

```text
ENCRYPT_KEY=<secret provided at runtime>
```

Use a high-entropy random value generated and stored by a secret management system. Do not use predictable phrases, reused passwords, company names, or strings present in the repository. The command below is an example for generating a random value for reference only, not a key to put into documentation or commits:

```bash
openssl rand -base64 32
```

Restrict secret read access to the account running Config Server and responsible operations staff. Protect pipelines, deployment manifests, logs, and backup locations as well; using environment variables only avoids hardcoding in files and does not automatically secure everywhere at runtime.

### Legacy bootstrap case

If the Config Server enables the bootstrap context via `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`, Spring Cloud Config documentation requires placing `encrypt.key` in `bootstrap.properties` so the key is available during the bootstrap phase. If the server uses the modern Config Data API, supply the property using the corresponding startup configuration mechanism of the running version.

This applies to the Config Server application itself. Do not confuse the Config Client's bootstrap file with the place to store the server-side encryption key.

## Encrypting a value with `/encrypt`

Config Server exposes the endpoint:

```text
POST /encrypt
```

The endpoint accepts plaintext in the request body and returns ciphertext. Example with a non-sensitive dummy value:

```bash
curl --fail --silent --show-error \
  -H "Content-Type: text/plain" \
  --data-binary "sample-value-only" \
  http://localhost:8888/encrypt
```

The response is ciphertext, usually represented as a Base64 character string. The endpoint does not edit the repository, does not automatically prepend `{cipher}` in files, and does not commit the result. The configuration publisher must take the ciphertext and place it in the target property inside the configuration file.

If the plaintext contains `+`, `&`, Unicode characters, or characters with special meaning in form encoding, ensure the request body is sent as `text/plain` or use `--data-urlencode` per curl guidelines. Do not let curl mix progress statistics into the ciphertext; use `--silent` and `--show-error` so the output contains only the data to process.

Do not pass production secrets directly on the command line or into shell history on shared machines. The example above uses a dummy value. In real workflows, use access-controlled internal tooling, transmit data over protected channels, and limit where ciphertext/plaintext appears.

## Decrypting with `/decrypt`

The corresponding endpoint:

```text
POST /decrypt
```

Example with dummy ciphertext:

```bash
curl --fail --silent --show-error \
  -H "Content-Type: text/plain" \
  --data-binary "<ciphertext>" \
  http://localhost:8888/decrypt
```

If the ciphertext was created with the current key and is properly formatted, Config Server returns the plaintext. If the key does not match, the ciphertext is corrupted, or the algorithm/format is incompatible, decryption fails.

`/decrypt` is more sensitive than `/encrypt`: callers can submit ciphertext and get back plaintext. Only authorized release or operations teams should be permitted to use this endpoint. In many production environments, `/decrypt` may not need to be exposed to users at all; restrict it using Spring Security, gateways, and network policies.

## Storing ciphertext in the repository with `{cipher}`

After encrypting, prepend the `{cipher}` prefix before the ciphertext. Config Server recognizes this prefix to decrypt the property when reading configuration sources.

### In YAML

The value must be placed in quotes because `{...}` has syntactic meaning in YAML:

```yaml
spring:
  datasource:
    username: app_user
    password: '{cipher}AQB...ciphertext...'
```

### In `.properties`

Do not wrap the encrypted value in quotes. Spring Cloud Config documentation notes that quotes may prevent the property from being recognized for decryption:

```properties
spring.datasource.username=app_user
spring.datasource.password={cipher}AQB...ciphertext...
```

The ciphertext in these examples is only a placeholder. For real releases, replace it with the entire output returned by `/encrypt`; do not truncate the string, add spaces, or insert line breaks inside the ciphertext.

Then commit the file containing the ciphertext to the repository through the normal review process. Repository readers see ciphertext instead of plaintext, though the repository still needs access protection because it may contain metadata, internal endpoints, and other unencrypted settings.

## Config Server decrypts before returning to Config Client

By default, when a remote property source contains a value starting with `{cipher}`, Config Server decrypts it before sending the HTTP response. The client receives the plaintext value in `Environment` and can bind it into `@ConfigurationProperties` or use it in auto-configuration.

Default flow:

1. The release team encrypts the secret using `/encrypt`.
2. Ciphertext prefixed with `{cipher}` is committed to Git.
3. Config Server reads files by application, profile, and label.
4. Config Server decrypts properties using `encrypt.key`.
5. Config Server sends the decrypted property sources to the Config Client over an HTTP/TLS connection.
6. The application uses the plaintext at runtime without needing to know `encrypt.key`.

This centralizes decryption privileges at the Config Server and avoids distributing the same symmetric key to all clients. However, plaintext still exists in client memory and is transmitted from server to client; therefore, you must enable TLS, authenticate clients, authorize per application/profile, and avoid logging the value.

### Client-side decryption case

Spring Cloud Config can be configured so that the server keeps ciphertext when returning property sources, leaving the client to decrypt locally. When using this model, set:

```yaml
# Config Server's bootstrap.yml when using bootstrap context
spring:
  cloud:
    config:
      server:
        encrypt:
          enabled: false
```

Per current Spring Cloud Config documentation, place this property in the Config Server's `bootstrap.yml` or `bootstrap.properties`. Check the guidance for your release train if the application has migrated fully to Config Data.

This property disables decryption of outgoing properties; it does not mean incoming encryption or the `/encrypt` and `/decrypt` endpoints are automatically disabled. Clients must have access to the key to decrypt. With symmetric encryption, that means distributing the same secret to clients, increasing the number of places with decryption capability. Only choose this model when there is a clear architectural requirement and a plan to protect keys on each workload.

## Handling decryption errors

If Config Server cannot decrypt a property, it removes the original property from the property source and adds a property whose name is prefixed with `invalid`. Its value is typically `<n/a>`. This prevents ciphertext from accidentally being used as a password or credential in the application.

Abbreviated response example:

```json
{
  "propertySources": [
    {
      "name": "order-service-prod.yml",
      "source": {
        "invalid.spring.datasource.password": "<n/a>"
      }
    },
    {
      "name": "application.yml",
      "source": {
        "spring.datasource.password": "local-placeholder"
      }
    }
  ]
}
```

If the client has a property with the same name in a lower-precedence source, the application may pick up that value instead of the failing ciphertext. Thus, an application successfully starting up does not prove the secret was decrypted properly. Inspect property sources and effective values in a staging environment.

You can disable the `invalid` prefix behavior with:

```yaml
spring:
  cloud:
    config:
      server:
        encrypt:
          prefix-invalid-properties: false
```

When disabled, Config Server may send the ciphertext under the original property name. This can easily cause the application to use the encrypted string as a real password; therefore, only change the default behavior when you fully understand the impact and have appropriate error detection in place.

### Causes of decryption failures

| Symptom | Possible cause | How to check |
|---|---|---|
| Property appears under `invalid.*` | Server key does not match ciphertext or ciphertext is corrupted | Check `ENCRYPT_KEY`, ciphertext value, and server logs |
| `/decrypt` returns an error | Sent plaintext by mistake, wrong body encoding, or wrong key | Check Content-Type, special characters, and loaded key |
| Client receives encrypted string instead of secret | Wrong prefix, quotes in `.properties` file, or server not decrypting | Check `{cipher}`, file syntax, and `server.encrypt.enabled` |
| Server starts but has no decryption capability | Key was not supplied at the right phase or bootstrap config is wrong | Check `encrypt.key` property in Config Server's startup context |
| One instance decrypts while another fails | Config Server replicas are using different keys | Synchronize secret version and restart/roll out all replicas on schedule |

## Protecting keys and endpoints

Encryption only helps when the key is protected better than the ciphertext. Apply the following principles:

- **Do not commit the key:** never store `encrypt.key`, `ENCRYPT_KEY`, or key copies in Git, images, Dockerfiles, or public manifests.
- **Supply from a secret manager:** only the Config Server workload should have permission to read the key; restrict manual access and audit secret retrieval.
- **Synchronize replicas:** every Config Server instance serving the same set of ciphertexts must use compatible keys. Manage key versions consistently across rollouts.
- **Protect `/encrypt` and `/decrypt`:** require TLS, authentication, authorization, and network restrictions. Restrict `/decrypt` especially tightly since it returns plaintext.
- **Protect the configuration API:** Config Clients should only read their required application/profile; never let every client access all production configuration.
- **Do not log plaintext:** avoid logging request bodies, response bodies, exceptions containing secrets, or `Environment` dumps.
- **Restrict repository read access:** ciphertext still requires access control and commit history review.
- **Protect backups:** backups containing keys and repositories must be protected separately, never bundling keys in the same place as ciphertext.

The `/encrypt` and `/decrypt` endpoints should not be treated as public APIs for all developers. Establish a controlled secret-publishing workflow: authorized individuals submit values, receive ciphertext, and update the repository; repository readers do not implicitly have permission to call `/decrypt`.

If a secret was ever committed in plaintext, encrypting a new commit does not remove plaintext from Git history, clones, forks, CI caches, or backups. Treat that credential as compromised: rotate the credential at the target system first, then scrub repository history if policy requires, and audit copies that may have received the content.

## One key across multiple applications and profiles

By default, Config Server's `TextEncryptorLocator` uses the same key for encryption operations. The `/encrypt` and `/decrypt` endpoints support paths with application and profile to design context-based encryption, but using different encryptors per application/profile requires providing a custom `TextEncryptorLocator` bean.

Examples of context-aware endpoints:

```text
POST /encrypt/{application}/{profiles}
POST /decrypt/{application}/{profiles}
```

For application/profile-scoped endpoints to actually select separate encryptors, provide a custom `TextEncryptorLocator` bean. The default locator still uses the same key for all applications/profiles. If you need separate keys per environment or application, implement a locator with explicit rules, manage each key in a secret manager, and test key selection before release.

Separating keys limits the blast radius if a key is compromised, but increases operational complexity: you must manage versions, access permissions, application/profile mappings, backups, and rotation for each key.

## Rotating symmetric keys

With a simple `encrypt.key` setup, Config Server has one active symmetric key. Replacing the key immediately while the repository still holds ciphertext encrypted with the old key prevents the server from decrypting those values. Do not change `ENCRYPT_KEY` arbitrarily and expect the system to convert automatically.

A controlled rotation procedure can include:

1. **Prepare the new key:** generate a new random secret in the secret manager, set permissions, and record its version; do not put the key in Git.
2. **Inventory ciphertexts:** identify every property containing `{cipher}` across repositories, branches, tags, and profiles served by Config Server.
3. **Generate new ciphertexts:** use a protected migration tool to decrypt with the old key in memory and encrypt with the new key. Do not write plaintext to temporary files or logs.
4. **Test before rollout:** verify the new ciphertexts decrypt with the new key, confirm no application/profile was missed, and ensure appropriate repository backups exist.
5. **Switch over synchronously:** coordinate the timing of repository updates and secret versions across all Config Server replicas so no instance uses the new key while old properties remain.
6. **Verify:** call the configuration API in a test environment, confirm no `invalid.*` properties appear, and verify applications receive the right values.
7. **Revoke the old key:** revoke only after confirming all ciphertexts have been migrated and no workload still needs the old key.

If a zero-downtime transition is needed, you may need a custom `TextEncryptorLocator` supporting multiple keys during the transition window or another designed and tested versioned-key mechanism. Do not assume a single `encrypt.key` automatically supports decrypting both old and new ciphertexts concurrently.

If a key is compromised, rotating the encryption key alone is not enough. Assume the ciphertext may have been decrypted and rotate the actual protected credentials as well, such as database passwords, API tokens, or private keys. Also audit repository read permissions, logs, backups, and clones that may have received the ciphertext.

## Testing the encryption workflow

Before putting the mechanism into production, verify the following steps in a test environment:

1. Supply `ENCRYPT_KEY` from the secret manager and verify Config Server picks up the property without printing the key value.
2. Send a dummy string through `/encrypt`, save the ciphertext, and verify the output does not contain plaintext.
3. Send the ciphertext through `/decrypt` and verify the exact dummy string is returned.
4. Place `{cipher}` before the ciphertext in YAML with single quotes and in `.properties` without quotes.
5. Call Config Server's Environment API and confirm the property source is decrypted and contains no ciphertext.
6. Start the Config Client, verify the application binds the expected value, and verify no secret is written to logs.
7. Test with a wrong key or corrupted ciphertext, verify `invalid.*` appears by default, and confirm alerts detect it.
8. Verify `/encrypt` and `/decrypt` are blocked for unauthorized identities.
9. With multiple Config Server replicas, verify all replicas use the same key version.
10. Practice rotation in a test environment and verify rollback if a migration step fails.

Do not use production secrets for round-trip testing. Do not place plaintext or real keys into issues, chats, documentation, test fixtures, or pipeline logs.

## Conclusion

`encrypt.key` configures a symmetric secret for Spring Cloud Config to encrypt and decrypt configuration values. Supply the key via `ENCRYPT_KEY` or a secret manager, encrypt plaintext via `/encrypt`, prepend the `{cipher}` prefix to ciphertext, and store it in the repository. By default, Config Server decrypts before returning configuration to Config Clients; clients do not need to know the symmetric key.

This encryption protects secrets at rest in the repository, but it does not replace TLS, authentication, or authorization. Protecting `/decrypt`, keeping keys out of Git, synchronizing keys across replicas, detecting `invalid.*`, and performing planned key rotation are mandatory operational practices. If keys must be separated by application/profile, design an appropriate `TextEncryptorLocator` rather than assuming context endpoints automatically create separate keys.

## References

- [Spring Cloud Config – Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html)
- [Spring Cloud Config – Key Management](https://docs.spring.io/spring-cloud-config/reference/server/key-management.html)
- [Spring Cloud Config – Serving Encrypted Properties](https://docs.spring.io/spring-cloud-config/reference/server/serving-encrypted-properties.html)
