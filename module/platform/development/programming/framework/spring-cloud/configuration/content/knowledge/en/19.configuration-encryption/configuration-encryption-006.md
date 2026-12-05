# Config Server-Side Decryption vs. Client-Side Decryption

## 1. Two places where configuration can be decrypted

Spring Cloud Config allows storing sensitive values as ciphertext in a repository, typically with the `{cipher}` prefix. When a Config Client requests configuration, the system must decrypt the value before the application uses it. There are two places where this work can happen:

1. **Config Server-side decryption**: Config Server reads ciphertext from Git or the backend, decrypts it using the server's key, and returns plaintext to the client over HTTP.
2. **Client-side decryption**: Config Server returns ciphertext to the client; each application decrypts locally using a key provisioned to it before properties are used in the Spring `Environment`.

By default, if Config Server is configured with key material and encounters a property value starting with `{cipher}`, the server decrypts it before sending the response. The client-side model requires disabling outgoing property decryption on the server and configuring decryption within each client.

Choosing where decryption occurs determines who holds keys, where plaintext appears, how deployments work, and the blast radius if a key is compromised. This is a security architecture decision, not merely a YAML syntax change.

## 2. Config Server-side decryption flow

In the default model, Config Server holds the decryption key or private key. The Git repository stores only ciphertext:

```yaml
spring:
  datasource:
    username: app_user
    password: '{cipher}ENCRYPTED_VALUE_FROM_CONFIG_SERVER'
```

When a client requests:

```text
GET /order-service/prod/main
```

Config Server performs:

1. Reads property sources matching the application, profile, and label.
2. Detects values with the `{cipher}` prefix.
3. Uses the server's key material to decrypt them.
4. Places plaintext into the `Environment` response.
5. Returns the response to the Config Client over HTTP/HTTPS.

```mermaid
flowchart LR
    G[(Git repository<br/>{cipher}...)] --> S[Config Server]
    K[Server key / private key] --> S
    S -->|decrypt| P[Plaintext property]
    P -->|HTTPS response| C[Config Client]
    C --> A[Spring Environment / beans]
```

The client does not need to hold the encryption key just to read configuration decrypted by the server. It must still be authenticated and authorized to fetch only configuration within its permitted scope.

## 3. Configuring key material for server-side decryption

Spring Cloud Config supports both symmetric and asymmetric keys.

### Symmetric key

A symmetric key is a single secret used for both encryption and decryption. It can be supplied via an environment variable:

```yaml
encrypt:
  key: ${CONFIG_ENCRYPT_KEY}
```

In this example, `CONFIG_ENCRYPT_KEY` is supplied via a secret manager or the platform's secret store. Do not commit real key values into the configuration Git repository or a shared `application.yml` file.

Symmetric keys are simple to configure, but any component holding the key can decrypt ciphertext created with it. If the same key is shared across many applications, a key compromise on one client can impact all data encrypted with that key.

### Asymmetric RSA keys

With RSA, the public key is used to encrypt and the private key is used to decrypt. Config Server can load key material from a keystore:

```yaml
encrypt:
  key-store:
    location: ${CONFIG_KEYSTORE_LOCATION}
    password: ${CONFIG_KEYSTORE_PASSWORD}
    alias: config-server-key
    type: PKCS12
```

These properties specify the keystore location, keystore password, key alias, and keystore type. In server-side decryption, the server must possess the corresponding private key to decrypt values requested by clients.

RSA is convenient when separating encryption and decryption privileges: the party generating ciphertext needs only the public key, while the private key stays where decryption happens. However, the keystore, passwords, aliases, and key rotation must be managed carefully.

## 4. Client-side decryption flow

In the client-side model, Config Server does not decrypt properties when building the response. The client receives ciphertext and decrypts it locally before the application uses the configuration.

```mermaid
flowchart LR
    G[(Git repository<br/>{cipher}...)] --> S[Config Server]
    S -->|ciphertext over HTTPS| C[Config Client]
    K[Client key / private key] --> C
    C -->|local decrypt| P[Plaintext property]
    P --> A[Spring Environment / beans]
```

To keep Config Server returning ciphertext, set the following property in Config Server's bootstrap configuration:

```yaml
spring:
  cloud:
    config:
      server:
        encrypt:
          enabled: false
```

Per Spring Cloud Config guidance, place this property in the server's `bootstrap.yml` or `bootstrap.properties`. If the server still needs to provide `/encrypt` and `/decrypt` endpoints, you can configure `encrypt.*` to locate key material while disabling outgoing decryption as shown above. If encryption/decryption endpoints are not needed on the server, you can omit key configuration or the enabled flag as supported by the documentation model.

The Config Client needs a local decryption mechanism. Spring Cloud Commons provides an Environment pre-processor for `{cipher}...` properties; the application needs the `spring-security-rsa` dependency on its classpath to use this feature. Key material configuration must be available to the client early enough to decrypt before properties are bound into beans.

Example with a symmetric key on the client:

```yaml
encrypt:
  key: ${CONFIG_DECRYPT_KEY}
```

With RSA, the client needs a keystore containing the corresponding private key. Supply the private key and passwords via a secret store; do not put them into the shared repository that Config Server serves to all applications.

## 5. Comparing the two models

| Criterion | Config Server-side decryption | Client-side decryption |
|---|---|---|
| Where decryption keys live | Config Server holds the symmetric key or private key. | Each client holds its provisioned key; with RSA, clients hold the private key. |
| HTTP response | Contains decrypted plaintext. | Contains `{cipher}...` ciphertext. |
| Client decryption dependency | Not required merely to receive server-decrypted values. | Requires local decryption support, including `spring-security-rsa`. |
| Key management | Centralized on the server; easier to limit where private keys reside. | Distributed keys across clients; more complex with many services. |
| Risk if server is compromised | Attacker can access the keys and plaintext processed by the server. | Server may hold only the public key; leaked ciphertext cannot be decrypted without the private key. |
| Risk if client is compromised | Client can obtain plaintext configuration it is authorized to read. | Client can expose its own key and any plaintext that key decrypts. |
| Best suited when | You want centralized key management and can trust Config Server. | You want to minimize plaintext on the server or restrict secret reading to clients holding a private key. |

Neither model eliminates the need for TLS. With server-side decryption, plaintext travels in the response, making HTTPS critical. With client-side decryption, ciphertext still needs protection in transit and requests still require authentication; TLS also protects integrity, server identity, and other metadata.

## 6. Choosing a model based on trust boundaries

### When to decrypt on Config Server

The server-side model is usually suitable when:

- Config Server is a tightly protected infrastructure component trusted to handle plaintext.
- You want centralized key management without distributing private keys to every client.
- You have many clients and need a unified encryption, decryption, and key rotation policy.
- Clients only need final property values without managing cryptographic material themselves.

In return, Config Server becomes the place that handles plaintext and holds decryption keys. You must restrict access to the server, protect responses with TLS, never log secret values, and enforce per-application authorization.

### When to decrypt on the client

The client-side model can be suitable when:

- You do not want Config Server to hold decryption private keys.
- Only a small group of clients needs to read a specific set of secrets.
- You have the capability to provision and protect dedicated private keys per workload.
- You want ciphertext to remain intact in responses from server to client.

In return, key management is distributed. You must ensure each client receives only ciphertexts it is authorized to decrypt, private keys are never baked into images or Git, and one client's key cannot unlock another service's secrets.

If all clients share the same symmetric key, isolation benefits shrink significantly: one compromised client can decrypt every value sharing that key. For per-service isolation requirements, consider per-application/profile RSA key pairs or separate keys with an appropriate `TextEncryptorLocator`.

## 7. Using /encrypt and /decrypt to generate ciphertext

Config Server exposes `POST /encrypt` and `POST /decrypt` endpoints when appropriate key material is configured. Example of encrypting a value in a test environment:

```bash
curl -s -X POST \
  -H "Content-Type: text/plain" \
  --data-binary "sample-value" \
  http://localhost:8888/encrypt
```

The endpoint returns ciphertext. Prepend the `{cipher}` prefix to the value before storing it in a YAML file:

```yaml
spring:
  datasource:
    password: '{cipher}ENCRYPTED_VALUE_FROM_ENDPOINT'
```

For `.properties` files, the value should look like:

```properties
spring.datasource.password={cipher}ENCRYPTED_VALUE_FROM_ENDPOINT
```

Spring Cloud Config documentation notes that `{cipher}` values in `.properties` files should not be wrapped in quotes, as that may prevent the server from recognizing them for decryption. In YAML, quote strings starting with `{cipher}` so the YAML parser treats them as scalar strings.

The `/decrypt` endpoint performs the reverse operation when the caller is authorized and the server has the matching key:

```bash
curl -s -X POST \
  -H "Content-Type: text/plain" \
  --data-binary "ENCRYPTED_VALUE_FROM_ENDPOINT" \
  http://localhost:8888/decrypt
```

Never pass production secrets directly on the command line of a shared machine where shell history, process lists, or logs could record them. Use secret management tools and controlled internal encryption workflows. Never log plaintext or `/decrypt` responses.

## 8. Configuring the server for client-side decryption

If choosing client-side decryption, configure the server to keep ciphertext intact in responses:

```yaml
# Config Server's bootstrap.yml
spring:
  cloud:
    config:
      server:
        encrypt:
          enabled: false
```

With RSA, you can configure only the public key on the server for encrypting new data, while provisioning the private key to the specific clients that need to decrypt. Spring Cloud Config documentation notes this can be useful when Config Server is not trusted to hold private keys and only a few clients need secrets.

If the server still holds the private key, it technically retains the ability to decrypt even when outgoing decryption is disabled. Disabling outgoing processing does not remove the private key from the server. If the goal is that the server cannot decrypt, design key material so the server holds only the public key and verify no private key is mounted or injected at runtime.

## 9. Configuring the client for local decryption

The client needs decryption support dependencies and its own key material.

Example Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-rsa</artifactId>
</dependency>
```

Example client configuration using a symmetric key:

```yaml
encrypt:
  key: ${CONFIG_DECRYPT_KEY}
```

With RSA, configure the client's keystore to point to the keystore holding the private key:

```yaml
encrypt:
  key-store:
    location: ${CLIENT_KEYSTORE_LOCATION}
    password: ${CLIENT_KEYSTORE_PASSWORD}
    alias: payment-service-private
    type: PKCS12
```

These values must be supplied from a secret store or appropriate workload identity. Verify your Spring Cloud Commons version, Spring Security RSA version, and how the application loads bootstrap/config data so the key is available when the Environment pre-processor decrypts.

Never place `CONFIG_DECRYPT_KEY`, private keystores, or passwords in the shared Config Server repository. If a client fetches its own key from the same remote repository it needs to decrypt, a circular dependency arises: the client needs the key to read config, yet the key lives inside the config to be decrypted.

## 10. Managing separate keys by application and profile

If multiple applications share a single key, the blast radius of a key compromise is wide. Spring Cloud Config supports application/profile-scoped encryption endpoints and the `TextEncryptorLocator` mechanism to choose different encryptors.

Endpoint paths can include application and profile, for example:

```text
POST /encrypt/{application}/{profiles}
```

To actually select different keys per application/profile, provide a `TextEncryptorLocator` bean implementing the encryptor lookup logic. The default locator does not automatically create a separate key per application/profile; without customization, operations may still use the same key.

With RSA and a multi-alias keystore, ciphertext can include key alias metadata:

```yaml
payment:
  password: '{cipher}{key:payment-2026}ENCRYPTED_VALUE'
```

The server uses the alias in the prefix to locate the appropriate encryptor via the key locator mechanism. When rotating keys, ensure the new alias is present at the decryption site before committing ciphertext that uses it.

Never embed secrets or private keys inside `{key:...}`. This prefix only identifies the key/alias; it is not a place to store key material.

## 11. Decryption errors and how to detect them

### Server-side decryption failure

If Config Server cannot decrypt a property, by default it removes that value from the property source and adds a property prefixed with `invalid`, for example:

```json
{
  "source": {
    "invalid.spring.datasource.password": "<n/a>"
  }
}
```

This prevents ciphertext from being mistakenly used as a password. If the same key has a value in a lower-precedence property source, the application may receive that fallback value instead. Therefore, inspect `invalid.*` in responses and server logs rather than assuming startup success means secrets decrypted properly.

You can set `spring.cloud.config.server.encrypt.prefix-invalid-properties=false` to skip renaming properties that fail decryption. However, doing so causes responses to contain ciphertext under the original key name; clients risk using ciphertext as plaintext if not handled properly. Only change this behavior when clear error detection is in place.

### Client-side decryption failure

In the client-side model, check:

- Whether the client has the compatible `spring-security-rsa` dependency.
- Whether the key or keystore was loaded early enough.
- Whether the symmetric key matches the key used to encrypt.
- Whether the RSA private key corresponds to the public key used to encrypt.
- Whether the ciphertext was truncated, altered, or missing the `{cipher}` prefix.
- Whether the key alias in the prefix exists and is permitted for use.

Never log ciphertext alongside plaintext, keys, or exception contexts containing secrets. When decryption fails, fail startup or mark configuration invalid according to service policy; never fall back to using a ciphertext string as a password.

## 12. Securing encrypt/decrypt endpoints

`/encrypt` and `/decrypt` are sensitive endpoints. Anyone permitted to call `/decrypt` with valid ciphertext can obtain plaintext. Therefore:

- Protect the endpoints with strict authentication and authorization.
- Allow access only to service accounts or operations teams tasked with secret management.
- Use HTTPS and restrict endpoints to administrative networks.
- Do not expose `/encrypt` or `/decrypt` publicly just for developer convenience.
- Never log request bodies, plaintext responses, symmetric keys, private keys, or keystore passwords.
- Track audits: who encrypted/decrypted, when, and which application/profile scope—without recording secret contents.
- Maintain a credential revocation and key rotation procedure for key compromise events.

Encrypting values in Git only protects data at rest against users who lack the key. It does not replace TLS, authorization, secret managers, or protecting plaintext in memory, Actuator endpoints, heap dumps, and application logs.

## 13. Key rotation procedure

When a key is compromised or due for periodic replacement, do not abruptly swap keys while the repository still contains ciphertext decryptable only with the old key.

Reference procedure:

1. Generate a new key and store it in a secure secret manager/keystore.
2. Provision the new key to the right decryption site: Config Server for server-side, or target clients for client-side.
3. Confirm all instances can load the new key and corresponding alias.
4. Re-encrypt target values with the new key; for multi-alias keystores, add the `{key:new-alias}` prefix per the configured mechanism.
5. Review and commit the new ciphertext to the repository.
6. Verify Config Server endpoints return the expected ciphertext/plaintext form for the chosen model.
7. Refresh or restart clients as required, then test live connections using the new secret.
8. After the transition window and confirming no ciphertext still needs the old key, revoke the old key.

In a key compromise incident, shorten the transition window according to incident response procedures. Do not delete the old key before knowing all active ciphertexts have been re-encrypted.

## 14. Choosing a model by scenario

| Scenario | Suitable option to evaluate | Reason |
|---|---|---|
| Many clients, centralized key management desired | Server-side decryption | Only the server holds the decryption key; clients receive plaintext over TLS. |
| Server should not hold private keys | Client-side with RSA | Server can hold only the public key; private keys reside on clients. |
| A small group of clients needs a dedicated secret | Client-side with per-application/profile keys | Limits which clients possess the matching private key. |
| Organization lacks workload key-provisioning pipelines | Tightly controlled server-side | Avoids spreading keys to many apps, while securing the server and responses. |
| All clients share a single symmetric key | Re-evaluate blast radius | One compromised client can decrypt every ciphertext sharing that key. |

In many systems, a secret manager or Vault may fit better than managing ciphertext in Git. Compare audit, rotation, access policy, and operational requirements before deciding to use Config Server's encryption feature.

## 15. Hands-on lab

### Step 1: Encrypt a property

Set up Config Server locally with a test key. Call `POST /encrypt`, add the `{cipher}` prefix, and save the ciphertext in `application.yml` in a test repository.

**Expected result:** confirm the repository stores ciphertext, not plaintext.

### Step 2: Test server-side decryption

Keep outgoing decryption at its default setting, call `/{application}/{profile}/{label}`, and observe the property response. Confirm the returned value is plaintext in a protected test environment.

**Expected result:** understand that Config Server holds the key and decrypts before returning to clients.

### Step 3: Test client-side decryption

Set `spring.cloud.config.server.encrypt.enabled=false` in the server's bootstrap config. Add `spring-security-rsa` and the test key to the client. Call the server endpoint to confirm the response still holds ciphertext, then inspect the locally decrypted Environment.

**Expected result:** distinguish between the HTTP response and the effective value used by the application.

### Step 4: Test key errors

Use a wrong key or alias in the test environment. Observe logs, `invalid.*` if server-side decryption fails, or local decryption errors on the client. Restore the right key and verify the application works.

**Expected result:** prevent ciphertext from being mistakenly used as plaintext.

### Step 5: Verify security boundaries

Attempt to call `/decrypt` with an unauthorized identity, and inspect HTTPS, logs, and Actuator. Confirm a client without the key cannot decrypt ciphertext in the client-side RSA model.

**Expected result:** understand that Config Server read permission and secret decryption permission are two separate privileges to manage when choosing client-side decryption.

### Step 6: Rehearse key rotation

Create a new key/alias, re-encrypt the property, deploy the new key to the decryption site, update the ciphertext, refresh the client, and revoke the old key only after verification.

**Expected result:** rotate keys without disrupting the application or rendering ciphertext undecryptable.

## 16. Self-check

1. By default, how does Config Server handle `{cipher}` values before sending them to clients?
2. What is the key difference between server-side and client-side decryption?
3. Why does server-side decryption require protecting plaintext responses with TLS?
4. For client-side decryption, which property disables outgoing decryption on Config Server?
5. Which dependency does a client need to decrypt properties locally?
6. How do symmetric keys and RSA differ in separating encryption and decryption privileges?
7. Why does sharing one symmetric key across many clients increase the blast radius?
8. Can the server hold only the public key in the client-side RSA model?
9. When the server fails to decrypt a property, what does `invalid.*` mean?
10. Why must `/encrypt` and `/decrypt` be protected?
11. How does `TextEncryptorLocator` help when using separate keys per application/profile?
12. What is the safe sequence of steps for rotating a key?

Upon completing this lab, you can select a decryption placement aligned with trust boundaries, configure keys for server or client, detect decryption failures, and manage key lifecycles without exposing plaintext or disrupting services.

## References

- [Spring Cloud Config – Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html): `{cipher}`, `/encrypt`, `/decrypt`, and decryption error handling.
- [Spring Cloud Config – Serving Encrypted Properties](https://docs.spring.io/spring-cloud-config/reference/server/serving-encrypted-properties.html): disabling outgoing decryption for client-side local decryption.
- [Spring Cloud Config – Key Management](https://docs.spring.io/spring-cloud-config/reference/server/key-management.html): symmetric keys, RSA keystores, and public/private key separation.
- [Spring Cloud Commons – Encryption and Decryption](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#encryption-and-decryption): Environment pre-processor and client-side decryption dependencies.
