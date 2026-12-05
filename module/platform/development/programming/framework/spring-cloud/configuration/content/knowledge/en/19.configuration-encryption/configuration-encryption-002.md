# The {cipher} Mechanism in Configuration Values

Spring Cloud Config allows storing sensitive values in encrypted form in configuration repositories. This mechanism uses the **`{cipher}`** prefix to mark an encrypted value, so the Config Server knows it needs to decrypt it before returning the configuration to the Config Client. This approach avoids storing passwords or tokens in plaintext in Git, but it is only secure when the encryption key is managed separately and the encrypt/decrypt endpoints are protected.

In a system with multiple Spring Boot applications, the Config Server is the central point that reads configuration from Git or another backend. When a property source contains a value starting with `{cipher}`, the server uses the configured key or keystore to decrypt that value before providing it to the client. Clients normally receive the decrypted value; the secret key does not need to be distributed to each client.

## 1. `{cipher}` marks an encrypted value

`{cipher}` is a marker placed at the beginning of a configuration value to indicate that the remainder is ciphertext. For example:

```yaml
spring:
  datasource:
    username: orders_app
    password: "{cipher}AQB7...ciphertext..."
```

In this example:

- `spring.datasource.username` is an unencrypted value.
- `spring.datasource.password` contains the `{cipher}` marker and encrypted data.
- The Config Server recognizes the marker, decrypts the ciphertext with the appropriate key, and returns the plaintext value in the property source to the client by default.

The entire value containing the marker should be placed in YAML quotes. A `{` character at the start of a scalar can be interpreted by YAML as the start of a flow mapping if unquoted, causing parsing errors or unexpected values.

`{cipher}` is not a Spring placeholder like `${DB_PASSWORD}`. A placeholder instructs Spring to look up another value in the `Environment`; the cipher marker instructs the Config Server to decrypt the marked data.

## 2. Encryption and decryption flow

A typical workflow consists of two stages:

1. An operator sends plaintext to the Config Server's encryption endpoint or a trusted encryption tool.
2. The tool returns ciphertext.
3. The operator prepends the `{cipher}` prefix to the ciphertext and stores that value in the configuration file.
4. The file is reviewed and committed to the repository.
5. The Config Server reads the property source, recognizes `{cipher}`, and decrypts it using the server's private key.
6. The Config Client receives the configuration according to the established mechanism.

```mermaid
flowchart TD
    P[Plaintext secret] --> E[Config Server /encrypt]
    E --> C[Ciphertext]
    C --> M[Add {cipher} marker]
    M --> G[(Git config repository)]
    G --> S[Config Server reads property source]
    S --> D[Decrypt with server key]
    D --> R[Return resolved Environment]
    R --> CL[Config Client]
```

The goal is to protect sensitive data while it is stored and reviewed in the repository. When the Config Server decrypts it to serve clients, plaintext still exists in memory and can appear in downstream systems if the application logs or exposes it improperly. Encrypting values in Git does not eliminate the requirement to protect secrets at runtime.

## 3. The /encrypt and /decrypt endpoints

The Config Server provides endpoints to encrypt and decrypt data. For a server running on port `8888`, the encryption endpoint can be called via HTTP POST:

```bash
curl -X POST \
  -H "Content-Type: text/plain" \
  --data-binary "example-secret" \
  http://localhost:8888/encrypt
```

The response contains the ciphertext. Put that ciphertext into the configuration file with the `{cipher}` prefix:

```yaml
app:
  integration:
    api-token: "{cipher}AQB...ciphertext-returned-by-server..."
```

The decryption endpoint accepts ciphertext via POST:

```bash
curl -X POST \
  -H "Content-Type: text/plain" \
  --data-binary "AQB...ciphertext..." \
  http://localhost:8888/decrypt
```

`/encrypt` and `/decrypt` are endpoints that handle sensitive data. Do not send real secrets to an untrusted Config Server, do not copy plaintext into tickets or public chats, and do not enable request/response body logging in production environments. These endpoints must be protected with authentication, authorization, and administrative network restrictions.

The output of `/encrypt` is typically ciphertext for storage; when placing it into a configuration file, prepend the `{cipher}` marker. When calling `/decrypt`, send the ciphertext in the format required by the endpoint without adding or altering characters that corrupt the data.

## 4. Configuring a symmetric encryption key

A simple approach is to use a symmetric key provided to the Config Server via the `encrypt.key` property:

```yaml
encrypt:
  key: ${CONFIG_ENCRYPT_KEY}
```

The `CONFIG_ENCRYPT_KEY` variable must be supplied from a secret manager or the platform's secret management mechanism when the process starts. Do not hardcode the real key value into `application.yml`, Docker images, or configuration repositories.

With a symmetric key, the same key is used for both encryption and decryption. This is simple when a single Config Server manages configuration, but the key must be tightly protected because anyone who possesses the key can decrypt existing ciphertext and generate new ciphertext.

In an environment with multiple Config Server instances, the instances must use compatible keys to decrypt the stored values consistently. If different instances use different keys, a client may receive configuration successfully from one instance but fail when routed to another.

## 5. Using a keystore and asymmetric keys

Spring Cloud Config also supports keystore configuration for managing asymmetric keys. For example:

```yaml
encrypt:
  keyStore:
    location: file:/run/secrets/config-server-keystore.jks
    password: ${CONFIG_KEYSTORE_PASSWORD}
    alias: config-encryption
    secret: ${CONFIG_KEY_PASSWORD}
```

Property meanings:

| Property | Role |
|---|---|
| `location` | Path to the keystore containing the key pair. Can be a classpath resource or a mounted file. |
| `password` | Password protecting the keystore. |
| `alias` | Name of the entry in the keystore used for encryption/decryption operations. |
| `secret` | Password protecting the private key entry if different from the keystore password. |

With asymmetric encryption, data can be encrypted with the public key and decrypted with the corresponding private key. The private key must be protected inside the Config Server or a key management system; do not place the private key into Git or distribute it to clients.

The keystore must exist in the Config Server's runtime and the process must have read permissions. A `file:` path inside a container must be mounted accurately; paths on the host machine do not automatically appear inside the container. For production, it is generally best to mount the keystore as a read-only secret.

## 6. Config Server-side decryption and data received by clients

In typical usage, the Config Server decrypts `{cipher}` values when preparing the Environment response. The client receives the decrypted value as a regular property and can bind it into `@Value` or `@ConfigurationProperties`.

For example, the repository stores:

```yaml
app:
  payment:
    endpoint: https://payments.internal.example.com
    api-key: "{cipher}AQB...encrypted-value..."
```

The client application can bind it:

```java
@ConfigurationProperties(prefix = "app.payment")
public class PaymentProperties {

    private String endpoint;
    private String apiKey;

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }
}
```

The client does not need to know the ciphertext or the encryption key if the server has already decrypted it before returning the response. Because plaintext is transmitted over the internal network, TLS between the client and Config Server, client authentication, and per-application configuration read restrictions are still required.

Do not log the `apiKey` value or include it in exception messages, actuator endpoints, or metric labels. Encryption in the repository does not protect plaintext after the application has received it.

## 7. When decryption fails

Decryption can fail if:

- The Config Server does not have the appropriate key or keystore.
- The key was changed, but the ciphertext was not re-encrypted.
- The keystore path, password, alias, or private key password is incorrect.
- The ciphertext was truncated, had whitespace added, or had characters altered when copied into YAML.
- The ciphertext was generated with a different key than the one the server is using.
- The algorithm or key format is incompatible with the current configuration.

When decryption fails, the Config Server cannot provide the intended plaintext. Depending on the version and processing context, the response may mark the failing property with an `invalid.` prefix or a fallback/placeholder value instead of returning a valid secret. Check Config Server logs and the Environment response to identify the error, while avoiding leaking ciphertext or key details in logs.

Do not remove the `{cipher}` prefix to "temporarily fix" a decryption error in production. Doing so may pass the raw ciphertext straight to the application as if it were the real password. Verify the key, keystore, alias, and ciphertext integrity first.

## 8. Encryption does not replace TLS and access control

`{cipher}` protects values while stored in the repository, but it does not replace other security layers:

- **TLS:** protects data in transit between clients and Config Server, and between Config Server and brokers/backends where supported.
- **Authentication:** identifies which application or operator is calling the Config Server.
- **Authorization:** restricts clients to reading only the configuration they need; restricts operators allowed to call `/encrypt` and `/decrypt`.
- **Secret management:** protects symmetric keys, keystores, passphrases, and runtime secrets.
- **Logging hygiene:** prevents plaintext, sensitive ciphertext, and credentials from appearing in logs or telemetry.

The `/encrypt` endpoint can be used to produce ciphertext for the repository; the `/decrypt` endpoint can return plaintext. If these endpoints are left broadly accessible, callers can use them as a decryption oracle or abuse resources. Only allow authorized administrative groups to access them and prefer restricting them to internal networks.

## 9. Key rotation procedure

When an encryption key is compromised, nearing end-of-life, or due for rotation per security policy, you cannot simply swap `encrypt.key` and assume old ciphertext will still decrypt. Ciphertext created with the old key must be handled according to a migration plan.

Controlled rotation procedure:

1. Inventory the repositories, applications, profiles, and properties that store `{cipher}` values.
2. Identify the current key, the scope of Config Server instances using it, and protected backups.
3. Generate a new key or keystore in the secret management system.
4. Decrypt the old values in a controlled environment and re-encrypt them with the new key.
5. Review the ciphertext changes, ensuring no plaintext enters commits, diffs, or logs.
6. Deploy the new key consistently across Config Server instances.
7. Verify that each application/profile can fetch configuration and decrypt successfully.
8. Revoke the old key after confirming no ciphertext still requires it for decryption and completing retention/recovery requirements per policy.

If a transition period is needed where the system must read both old and new ciphertext concurrently, design multi-key support or a tested batched migration procedure. Do not assume a simple `encrypt.key` configuration automatically manages a key ring or tries all old keys.

## 10. Verifying encryption configuration

Before placing an encrypted secret into a repository, verify:

1. The Config Server is using the right key or keystore at runtime.
2. The `/encrypt` endpoint returns valid ciphertext.
3. The value is stored with the `{cipher}` marker and properly quoted in YAML.
4. The Config Server reads the file and decrypts it successfully.
5. The Environment API returns the expected property for the target application/profile/label.
6. The client can bind the value without writing secrets to logs.
7. Other Config Server instances can also decrypt the same value.

You can test the encryption endpoint in a staging/test environment:

```bash
curl -X POST \
  -H "Content-Type: text/plain" \
  --data-binary "test-value" \
  http://localhost:8888/encrypt
```

Then verify decrypting the ciphertext using `/decrypt` in a protected environment. Do not use real production secrets for testing on personal machines or in environments not authorized to handle such data.

## 11. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Client receives `{cipher}...` string instead of plaintext | Server does not perform decryption, marker is malformed, or encryption processing is disabled by configuration. | Check Config Server, version, and value formatting. |
| Environment contains `invalid...` property or error value | Decryption failed. | Check key, keystore, alias, passphrase, and ciphertext. |
| `/encrypt` returns an error | Encryption key not configured or endpoint blocked/requires auth. | Check `encrypt.key`/keystore and endpoint permissions. |
| `/decrypt` does not return the expected value | Ciphertext was altered or generated with a different key. | Use the matching key and intact ciphertext data. |
| Only one Config Server instance can decrypt | Instances use different keys/keystores or inconsistent secret mounts. | Synchronize key versions and verify each runtime. |
| YAML fails to parse after adding `{cipher}` | Value is unquoted or ciphertext contains syntax-breaking characters. | Wrap the entire value in quotes and validate YAML. |
| Secret leaked despite being encrypted in Git | Plaintext appeared in logs, endpoints, diffs, or client telemetry. | Audit runtime flows, log redaction, Actuator, and access controls. |

## 12. Summary

- `{cipher}` marks encrypted configuration values for the Config Server to decrypt when serving clients.
- Use `/encrypt` to produce ciphertext and store it with the `{cipher}` prefix; protect `/decrypt` because it returns plaintext.
- `encrypt.key` configures a symmetric key; `encrypt.keyStore.*` configures a keystore and asymmetric keys.
- Encryption keys must be managed outside Git and supplied securely to every Config Server instance that needs to decrypt.
- Clients normally receive plaintext from the Config Server; TLS, authentication, authorization, and runtime secret protection are still required.
- Decryption failures usually stem from wrong keys, keystores, aliases, passphrases, or corrupted ciphertext.
- Key rotation requires re-encrypting ciphertext and synchronized rollout; do not assume changing the key alone is enough.
- Repository encryption is one layer of defense, not a replacement for secret managers, endpoint security, TLS, and log controls.
