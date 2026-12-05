# Keeping Decryption Keys Out of Repositories and Controlling Cryptographic Endpoints

Spring Cloud Config can store sensitive configuration values in Git as ciphertext with the `{cipher}` prefix. When Config Server reads the repository, the server uses a separately configured cryptographic key to decrypt values before returning the Environment to Config Clients. This avoids storing passwords or tokens in plaintext inside the repository, but it is secure only when decryption keys are managed separately and the `/encrypt` and `/decrypt` endpoints are properly protected.

Decryption keys must never be committed alongside the configuration repository, packaged into a JAR, or baked into container images. Users with Git read access should see only ciphertext; access to keys and decryption endpoints must be restricted exclusively to Config Server and operations personnel with appropriate duties. When ciphertext is decrypted for delivery to clients, the Config Server–Client connection must still use TLS, and the client must be protected as a workload authorized to receive secrets.

## Learning objectives

After this lesson, you will be able to:

- Explain how `{cipher}` is processed inside Config Server.
- Distinguish symmetric keys from asymmetric keystores.
- Keep decryption keys outside Git repositories and deployment artifacts.
- Configure keys using secret stores, environment variables, or securely mounted files.
- Protect `POST /encrypt` and `POST /decrypt` endpoints with authentication, authorization, and TLS.
- Distinguish data-at-rest encryption from data-in-transit protection.
- Establish key rotation, decryption error inspection, and access revocation procedures.

## 1. Spring Cloud Config's configuration encryption model

Suppose a configuration repository needs to store a database password. Instead of committing the password in plaintext, an operator sends the value to Config Server's encryption endpoint. The server returns ciphertext; the ciphertext is stored in YAML or properties with the `{cipher}` prefix.

When a Config Client requests configuration, Config Server reads the ciphertext, decrypts it using the server's own key, and returns the decrypted value in the Environment response. The client receives the needed configuration value without needing to know Config Server's decryption key.

```mermaid
flowchart TD
    A[Secret plaintext] --> B[POST /encrypt]
    B --> C[Config Server uses key material]
    C --> D[Ciphertext]
    D --> E[Git config repository with {cipher}]
    E --> F[Config Server reads repository]
    F --> G[Decrypt using key supplied outside Git]
    G --> H[Environment response over TLS]
    H --> I[Config Client]
```

Boundaries to maintain clearly:

| Component | Contains | Who needs access |
|---|---|---|
| Git repository | Ciphertext and non-sensitive configuration | Configuration management teams per repository permissions. |
| Key or private key | Decryption material | Only Config Server and authorized operations workflows. |
| `/encrypt` | Accepts plaintext and returns ciphertext | Teams/pipelines authorized to encrypt configuration. |
| `/decrypt` | Accepts ciphertext and returns plaintext | Strictly limited permissions; approved operational tooling only when truly needed. |
| Config Client | Decrypted values needed by the application | Only workloads that need to consume the secret. |

`{cipher}` encryption protects values while stored in the repository. Once Config Server decrypts them, secrets still must be protected in responses, memory, logs, traces, heap dumps, and observability systems.

## 2. Preparing dependencies and Config Server

Spring Cloud Config's encryption/decryption features rely on the Spring Security RSA library. Inspect Config Server's dependency graph and add the compatible dependency if your active version does not already include it through existing dependencies. Let the Spring Cloud BOM manage compatible versions rather than picking an arbitrary version manually.

Maven example:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-rsa</artifactId>
</dependency>
```

Config Server also requires the `spring-cloud-config-server` dependency and is enabled with `@EnableConfigServer`. Examples in this lesson assume the application already has Config Server configured with a working backend repository.

Enable encryption only after key provisioning, storage, backup, and rotation procedures have been defined. Having a working `/encrypt` endpoint does not prove the key is properly protected.

## 3. Using a symmetric key outside the repository

With a symmetric key, the same secret key is used for both encryption and decryption. Config Server receives the key via the `encrypt.key` property:

```yaml
encrypt:
  key: ${CONFIG_ENCRYPT_KEY}
```

The `CONFIG_ENCRYPT_KEY` variable must be supplied from a secret manager or the deployment platform. Never hardcode real values into committed `application.yml` files, Git configuration repositories, Dockerfiles, container images, or shared scripts.

You can use the `ENCRYPT_KEY` environment variable via Spring Boot's relaxed binding rules to supply `encrypt.key`. The declaration example above uses `CONFIG_ENCRYPT_KEY` as a clear placeholder; the platform must supply this variable before Config Server starts.

### Advantages and limitations

| Aspect | Symmetric key |
|---|---|
| Usage | One key used for both encryption and decryption. |
| Deployment | Simple; suitable for small environments or controlled pipelines. |
| Key distribution | Anywhere holding the key can decrypt and typically also encrypt. |
| Risk | Key compromise impacts all ciphertext protected by that key. |
| Rotation | Requires re-encrypting ciphertext with a new key and coordinating the cutover window. |

Do not share the same symmetric key across multiple environments when environments require separate security boundaries. Separating local, test, staging, and production keys limits blast radius if one environment is compromised.

## 4. Using an asymmetric keystore

With an asymmetric mechanism, the encrypting party uses a public key while Config Server retains the private key for decryption. The public key can be distributed to pipelines or teams producing ciphertext; the private key must remain confidential on the server side.

Config Server can read a key pair from a keystore. Example using a PKCS12 keystore mounted from a secret volume:

```yaml
encrypt:
  key-store:
    location: file:/run/secrets/config-server-keystore.p12
    password: ${CONFIG_ENCRYPT_KEYSTORE_PASSWORD}
    alias: config-server
    secret: ${CONFIG_ENCRYPT_PRIVATE_KEY_PASSWORD}
```

Property meanings:

| Property | Meaning |
|---|---|
| `location` | File path or resource URL to the keystore. |
| `password` | Password to open the keystore. |
| `alias` | Alias of the key pair to use. |
| `secret` | Password protecting the private key entry. |

The `file:/run/secrets/...` path illustrates a file mounted into a container. Filesystem permissions should restrict reading strictly to the user running Config Server. Never place the keystore in a Git repository, a static directory served over HTTP, or a shared image used by multiple applications.

An asymmetric keystore separates ciphertext-creation privileges from decryption privileges: pipelines may need only the public key while the private key resides on Config Server. However, if using Config Server's own `/encrypt` endpoint, callers still need authorization to call that endpoint; a standalone public-key workflow for pipelines must be designed and tested for the encryption tooling in use.

## 5. Supplying keys from a secret store or deployment platform

There are several ways to supply key material to Config Server:

| Supply method | Best suited when | Required controls |
|---|---|---|
| Secret manager/Vault | Organization already has a centralized secret management system | Workload identity, secret read policies, auditing, and rotation. |
| Mounted secret file | Container/orchestrator platform supports secret volumes | Least-privilege file permissions; never mount into unrelated containers. |
| Environment variable | Simple deployment setup or existing platform integration | Never print environment, restrict process/container inspection, and use secure secret injection. |
| HSM/KMS via custom integration | Hardware key management or centralized key service is required | Use a supported provider/integration and verify key lifecycle. |

Spring Cloud Config does not automatically turn an `encrypt.key` string into a key residing in an HSM/KMS. If HSM/KMS is required, a compatible cryptographic integration or dedicated key management service is needed; do not simply put a KMS URL into `encrypt.key`.

With environment variables, avoid running `env`, `printenv`, dumping full configuration, or enabling debug logs containing secret values. With mounted files, verify read permissions and backups. With a secret manager, grant access by workload identity and record accesses in audit logs.

## 6. Encrypting a value via the /encrypt endpoint

Config Server provides an encryption endpoint accepting plaintext via HTTP POST. Illustrative example using a dummy value:

```bash
curl --fail-with-body -X POST \
  -H "Content-Type: text/plain" \
  --data-binary 'example-password-for-demo' \
  https://config.example.internal/encrypt
```

The response is ciphertext. When placing it into the repository, prepend the `{cipher}` prefix before the ciphertext:

```yaml
spring:
  datasource:
    password: "{cipher}AQB-example-ciphertext"
```

The ciphertext in this example is an illustrative placeholder and cannot be decrypted. When encrypting real secrets, never put plaintext directly into shell history or pipeline logs. Use secure inputs supplied from a secret manager, stdin, or a protected pipeline step.

The encryption endpoint only generates ciphertext. It does not commit values to Git, update the Config Server repository, or refresh clients. Operators must insert the ciphertext into the right configuration file, review changes, and release via configuration management workflows.

## 7. Decrypting via the /decrypt endpoint

The `POST /decrypt` endpoint accepts ciphertext and returns plaintext. This endpoint is especially sensitive because callers can recover original values if they have valid ciphertext and the server holds the key.

Illustrative example:

```bash
curl --fail-with-body -X POST \
  -H "Content-Type: text/plain" \
  --data-binary 'AQB-example-ciphertext' \
  https://config.example.internal/decrypt
```

Do not use this endpoint as a general lookup tool for all developers. If inspection is needed, use an approved break-glass procedure that logs the caller and limits access duration and scope. In normal operations, Config Server decrypts automatically when building the Environment for clients, so users do not need to call `/decrypt` manually.

## 8. Placing cryptographic endpoints in an administrative zone

The `/encrypt` and especially `/decrypt` endpoints should never be publicly exposed. Enforce all of the following together:

- HTTPS/TLS from caller to Config Server.
- Caller authentication via OAuth2/JWT, mTLS, or an appropriate enterprise mechanism.
- Separate authorization for encryption and decryption; do not grant decrypt privileges to pipelines that only need encrypt.
- Network policies or a management gateway restricting access sources.
- Rate limits and audit logging for sensitive operations.
- Never log request bodies or plaintext responses in access logs, traces, or error logs.
- Do not enable permissive CORS or expose endpoints directly to user browsers.

Example Spring Security 6 authorization rules for both endpoints:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class CryptoEndpointSecurity {

    @Bean
    SecurityFilterChain configServerSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.POST, "/encrypt")
                    .hasAuthority("SCOPE_config:encrypt")
                .requestMatchers(HttpMethod.POST, "/decrypt")
                    .hasAuthority("SCOPE_config:decrypt")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .csrf(csrf -> csrf.ignoringRequestMatchers("/encrypt", "/decrypt"))
            .build();
    }
}
```

This example illustrates scope-based authorization; the application must configure issuer/JWK or a JWT decoder and any other security chains. This chain uses stateless bearer tokens sent explicitly in the Authorization header, so only the two cryptographic endpoints are excluded from CSRF protection. Apply this only when cookies/automatic sessions are not used. If browsers send credentials via cookies, retain CSRF protection and require CSRF tokens. Never disable CSRF application-wide.

If the organization does not need direct decryption endpoints, block access to that endpoint at the security layer or gateway. Verify which endpoints are actually registered in the running Spring Cloud Config version.

## 9. Config Server decrypts `{cipher}` before returning to clients

Example configuration repository:

```yaml
spring:
  datasource:
    username: catalog_app
    password: "{cipher}AQB-example-ciphertext"
```

When a Config Client requests the Environment, Config Server recognizes the `{cipher}` prefix, uses the server's key material to decrypt it, and returns the decrypted value in the property source to the client. Config Clients normally do not need to hold Config Server's decryption key.

This establishes a clear boundary: Git holds only ciphertext, Config Server holds decryption privilege, and Config Clients receive the secrets needed for their workloads. Because clients receive plaintext, protect transport with TLS and restrict response access by application identity.

If the server lacks the matching key or ciphertext is invalid, decryption may fail. When that happens, never assume the returned value is valid plaintext. Inspect Config Server logs, key version, ciphertext format, and Environment responses; avoid printing sensitive content in diagnostic logs.

## 10. Do not confuse encryption with TLS or masking

The mechanisms below address different risks:

| Mechanism | What it protects | What it does not solve |
|---|---|---|
| `{cipher}` in Git | Configuration values while stored in the repository | Does not protect plaintext after Config Server decrypts it. |
| HTTPS/TLS | Data in transit between callers, Config Server, and Config Clients | Does not protect secrets stored in plaintext in Git or logs. |
| Secret masking in CI | Reduces risk of leaking values in pipeline logs | Does not encrypt data in Git or brokers. |
| Actuator sanitization | Limits value exposure via diagnostic endpoints | Does not replace authorization and key material protection. |
| Git access control | Restricts who reads/writes the repository | Does not replace encryption and key management. |

A secure configuration combines all of these layers. Ciphertext may be readable by multiple users with Git access, but only Config Server is permitted to decrypt; decrypted responses are sent only over TLS to authorized clients.

## 11. Handling encryption and decryption errors

Common errors:

| Symptom | Possible cause | How to check |
|---|---|---|
| `/encrypt` returns an error | Missing key material, missing dependency, or endpoint blocked by security | Check dependencies, key injection, and `config:encrypt` permission. |
| `/decrypt` returns an error | Wrong ciphertext, wrong key used, or mismatched private key/alias | Check key version, alias, and ciphertext format in a secure environment. |
| Client receives an unusable value | Server failed to decrypt or property lacks the proper prefix | Inspect Environment response and server logs without logging plaintext. |
| Server starts but cannot read keystore | Wrong path, file permissions, or keystore/private key password | Check mounts, file permissions, and secret injection. |
| Some Config Server replicas decrypt while others fail | Replicas are using different key versions | Compare deployed key versions/aliases and roll out consistently. |
| New secret leaked in logs | HTTP body, exception, or debug logging recorded plaintext | Disable body logging, mask data, and control tracing. |

In multi-replica Config Server deployments, every instance serving the same ciphertext must have compatible key material. If one replica uses an old key and another uses a new key, identical requests may succeed or fail depending on which instance handles the request.

## 12. Rotating encryption keys

Encryption keys must have a lifecycle: creation, provisioning, usage, backup, rotation, and revocation. Never keep one key fixed indefinitely or swap keys abruptly without re-encrypting ciphertext.

With a Config Server configured with a single active key, the rotation plan must coordinate ciphertext and key deployment. Without a tested dual-key mechanism, perform rotation during a maintenance window so clients do not request configuration while the server and repository are transitioning:

1. Determine the scope of ciphertext encrypted with the old key; list all affected properties and repositories.
2. Generate a new key in the secret manager or generate a new key pair in a controlled workflow.
3. Use a secure process to decrypt old values and re-encrypt them with the new key. Never store plaintext in unprotected temporary files or logs.
4. Commit the new ciphertext to a reviewed separate revision/label; keep the old revision intact for rollback per policy.
5. Pause client refreshes/bootstraps and place Config Server into a maintenance window if the server supports only one active key.
6. Update key material on all Config Server replicas, confirm identical key versions, and test decrypting the new ciphertext.
7. Point clients to the revision containing the new ciphertext, restore traffic, and verify Environment responses before ending maintenance.
8. Revoke the old key after confirming no revisions or backups still require it for decryption, per organizational retention policy.

If both old and new ciphertext must be served concurrently during transition without a maintenance window, a multi-key design or tested compatible decryption layer must be implemented. Do not assume a single `encrypt.key` or single keystore alias automatically supports a multi-version key ring. In standard rollouts, a new server using a new key may fail to decrypt old ciphertext, so do not allow requests to keep hitting servers undergoing key changes while the repository still serves old ciphertext.

With an asymmetric keystore, the new public key can be distributed to encrypting parties beforehand, but Config Server must retain the private key matching ciphertext currently being served. Plan so the server never receives new ciphertext before it has the corresponding private key.

## 13. Backing up and revoking key material

Backups of keystores or symmetric keys are just as sensitive as active copies. If backups are stored in the same place as the Git repository or share access permissions with ciphertext, an attacker can obtain both data and keys.

- Encrypt backups with an independent protection key and store them in a backup vault with separate ACLs.
- Restrict who can export private keys or symmetric secrets.
- Test restoration in an isolated environment; never use production secrets on personal machines.
- Record key identifier/version, creation time, purpose, and revocation time; never record the key value itself.
- When key compromise is suspected, immediately assess ciphertext scope, rotate the key, and rotate underlying secrets if necessary.
- Delete or revoke copies no longer permitted for use per organizational retention and legal policies.

For private keys, prefer minimizing export permissions. If infrastructure supports an HSM or dedicated key service via a verified integration, consider using it to avoid storing private keys as plain files.

## 14. Testing and safe operations

Before deploying, test encryption, decryption, and authorization paths together:

1. Confirm Config Server loads key material from a source outside the repository.
2. Call `/encrypt` with a non-sensitive test value and verify the response is ciphertext.
3. Store the ciphertext with the `{cipher}` prefix in a test repository.
4. Call the Environment API and verify the server decrypts the expected value for an authorized client.
5. Confirm the client does not need to receive Config Server's decryption key.
6. Verify callers lacking the decrypt scope are denied when calling `/decrypt`.
7. Verify endpoints are unreachable from public networks or unauthorized identities.
8. Rehearse key rotation in a test environment and confirm old/new ciphertext are handled as planned.
9. Verify logs, traces, Actuator, and pipelines do not record plaintext or key material.

A single successful test with `/encrypt` does not prove a production setup is safe. Verify key read permissions, endpoint permissions, TLS, Config Server behavior when decryption fails, and rollback readiness.

## 15. Key takeaways

- Sensitive values in Git are stored as `{cipher}...`; Config Server decrypts them before returning the Environment to clients.
- Symmetric keys use one key for encryption/decryption; asymmetric keystores keep the private key on Config Server.
- `encrypt.key`, keystore passwords, and private keys must be supplied outside repositories and deployment artifacts.
- Secret stores, file mounts, and environment injection are ways to supply keys; HSM/KMS requires a compatible integration rather than just specifying a URL.
- `/encrypt` accepts plaintext and returns ciphertext; `/decrypt` returns plaintext and requires tightly restricted permissions.
- Protect endpoints with TLS, authentication, separate authorization, network restrictions, and auditing; never log sensitive requests/responses.
- Encryption at rest in Git does not replace TLS when Config Server sends decrypted values to clients.
- Key rotation requires re-encrypting ciphertext and coordinating key versions across all Config Server replicas.
- Key material backups must be protected independently; revoke keys at end-of-life or upon suspected compromise.

Keeping decryption keys outside repositories separates configuration read access from secret decryption privilege. Combining key management, endpoint security, TLS, auditing, and rotation procedures enables Spring Cloud Config to distribute sensitive configuration while maintaining clear access boundaries across Git, Config Server, Config Clients, and operations teams.

## References

- [Spring Cloud Config – Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html)
- [Spring Cloud Config – Security](https://docs.spring.io/spring-cloud-config/reference/server/security.html)
- [Spring Security RSA](https://github.com/spring-cloud/spring-security-rsa)
