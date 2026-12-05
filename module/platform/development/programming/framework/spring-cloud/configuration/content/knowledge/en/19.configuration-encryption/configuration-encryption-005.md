# Asymmetric Encryption with Keystore, Alias, and Key Pair

Spring Cloud Config Server can decrypt encrypted configuration values before sending them to Config Clients. With asymmetric encryption, the configuration author uses a public key to encrypt; the corresponding private key is held in a keystore on the Config Server and only the server uses it to decrypt. This allows storing ciphertext in Git without storing the private key alongside the configuration repository.

This article focuses on generating an RSA key pair, packaging keys in a PKCS12 keystore, selecting an alias, configuring Config Server, using the encryption/decryption endpoints, and marking values with the `{cipher}` prefix. The final sections cover verification, key rotation, and protecting secret paths across multi-application Spring Boot systems.

## 1. Asymmetric encryption in Config Server

An asymmetric key pair consists of:

- **Public key**: can be distributed to pipelines or teams authoring configuration; used to encrypt data.
- **Private key**: must be kept secret; used to decrypt data encrypted with the corresponding public key.

Processing flow in Spring Cloud Config:

~~~mermaid
flowchart LR
    A[Secret plaintext<br/>secret provisioning workflow] --> B[Public key]
    B --> C[Encrypt]
    C --> D[Ciphertext]
    D --> E[Git repository<br/>property with {cipher} prefix]
    E --> F[Config Server]
    K[Keystore<br/>private key + alias] --> F
    F --> G[Decrypt server-side]
    G --> H[Config Environment]
    H --> I[Config Client]
~~~

When a value is encrypted, Git stores only ciphertext. Config Server reads the property source, recognizes the encryption prefix, uses the corresponding private key to decrypt, and returns the decrypted value in the Environment to the client.

Clients do not need to possess the private key. This centralizes decryption capability on the Config Server, but also makes the server an important security boundary: a caller authorized to read configuration can receive decrypted secrets belonging to any application/profile that caller is permitted to access.

Asymmetric encryption protects data while stored in the repository. It does not replace HTTPS, client authentication, Config Server access control, or protecting secrets in application memory and logs.

## 2. Keystore, alias, and key pair

A keystore is a container storing keys and certificates. For Spring Cloud Config encryption, the keystore typically holds a private key entry along with a certificate containing the corresponding public key.

Concepts to distinguish:

| Component | Meaning |
| --- | --- |
| Keystore file | File holding key entries, such as in PKCS12 format |
| Keystore password | Password to open or protect the keystore contents |
| Key password | Password protecting the private key entry |
| Alias | Identifier name of an entry in the keystore |
| Public key | Component used for encryption |
| Private key | Secret component used for decryption |

An alias is neither a password nor an application name. It is the name Config Server uses to select the right key entry in the keystore. A keystore can contain multiple entries; the alias setting identifies which entry is used for the current encryption/decryption operations.

PKCS12 keystore is a common interchange format supported by Java. When generated with keytool, the tool creates a key pair along with a self-signed certificate containing the public key. The certificate here acts as a carrier for the public key for configuration encryption; it does not automatically replace the TLS certificate used to secure HTTPS connections.

## 3. Generating an RSA keystore with keytool

You can use keytool bundled with the JDK to generate an RSA key pair:

~~~bash
keytool -genkeypair -alias config-encryption -keyalg RSA -keysize 3072 -storetype PKCS12 -keystore config-server.p12 -validity 3650
~~~

Keytool will prompt for the keystore password, certificate details, and the private key entry password. For PKCS12, some JDK/provider configurations require the key entry password to match the keystore password; using the same password is a common compatible choice. If your environment supports separate passwords, store them as two separate secrets.

Key parameters:

- -genkeypair creates a new key pair.
- -alias config-encryption names the entry.
- -keyalg RSA selects the RSA algorithm.
- -keysize 3072 selects the key size.
- -storetype PKCS12 selects the keystore format.
- -keystore config-server.p12 specifies the filename.
- -validity 3650 sets the self-signed certificate validity period in days.

Key size must comply with organizational cryptographic policy. RSA 2048-bit is a common minimum in many environments; 3072-bit can be chosen when policy requires a higher security margin and performance permits. Do not arbitrarily lower key size to work around compatibility issues.

Inspect the newly created entry:

~~~bash
keytool -list -v -keystore config-server.p12 -alias config-encryption
~~~

Confirm the alias exists, the entry type is a private key entry, and the keystore opens with the chosen password. Protect the keystore file as a confidential asset because it contains the private key. Never place this file into Git, shared artifacts, or public Docker images.

## 4. Configuring Config Server to use a keystore

Config Server requires Spring Cloud Config encryption support and Spring Security RSA dependencies compatible with the active release train. Dependency management should be handled via the Spring Cloud BOM rather than picking disparate library versions manually.

Example Maven dependencies:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-rsa</artifactId>
</dependency>
~~~

Config Server configuration:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main

encrypt:
  key-store:
    location: file:/etc/config-server/keys/config-server.p12
    password: ${CONFIG_KEYSTORE_PASSWORD}
    alias: config-encryption
    secret: ${CONFIG_KEY_PASSWORD}
~~~

Property meanings:

- encrypt.key-store.location is the keystore location. It can be a classpath location or a file URI; in container deployments, use an absolute path mounted from secret storage.
- encrypt.key-store.password is the keystore password.
- encrypt.key-store.alias is the alias of the selected key entry.
- encrypt.key-store.secret is the password of the private key entry.

If PKCS12 was created with the same password for both store and key entry, the same secret can be supplied to both environment variables. If separate passwords are used, provide each exact value. Environment variable names are examples only; use your platform's secret injection and never hardcode real values into committed configuration files.

The startup class still enables Config Server:

~~~java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

The keystore only needs to exist on the Config Server. Do not mount the private key into Config Clients. If Config Server runs multiple replicas, the replicas must use the same active key set or a unified key management mechanism; if each replica uses a different key, a client may receive different results depending on which replica handles the request.

## 5. Placing the keystore securely in a container

With Docker, mount the keystore from a separately managed secret directory:

~~~yaml
services:
  config-server:
    image: example/config-server:1.0
    environment:
      ENCRYPT_KEY_STORE_LOCATION: file:/run/config-keys/config-server.p12
      ENCRYPT_KEY_STORE_PASSWORD: ${CONFIG_KEYSTORE_PASSWORD}
      ENCRYPT_KEY_STORE_ALIAS: config-encryption
      ENCRYPT_KEY_STORE_SECRET: ${CONFIG_KEY_PASSWORD}
    volumes:
      - ./secure-keys/config-server.p12:/run/config-keys/config-server.p12:ro
    ports:
      - "127.0.0.1:8888:8888"
~~~

The path on the left is the file on the host; the path on the right is the file inside the container. Mount read-only so Config Server can only read the keystore. In production, use Docker secrets, encrypted-at-rest Kubernetes Secrets, an external secret operator, or your platform's secret manager instead of local directories.

Restrict file read permissions to the user running Config Server. Never copy the keystore into an image via a Dockerfile, as the private key can remain in image layers and registry history even if deleted in a later layer. Never print environment variables containing passwords in logs or diagnostic commands.

## 6. Encrypting values with the /encrypt endpoint

Config Server provides the POST /encrypt endpoint to encrypt plaintext using the active encryptor configuration. Example:

~~~bash
curl --fail --silent --show-error -X POST -H "Content-Type: text/plain" --data-binary "replace-with-a-test-secret" https://config.example.internal/encrypt
~~~

The response is ciphertext. With RSA, the content is encrypted with the public key of the active key entry; the corresponding private key is used during decryption.

Do not send production secrets to an unprotected endpoint. The /encrypt endpoint accepts plaintext, so it requires HTTPS, authentication, authorization, and auditing. If a pipeline calls this endpoint, restrict the pipeline's permissions and avoid storing request bodies or responses containing sensitive data in CI logs.

You can retrieve the public key via the GET /key endpoint:

~~~bash
curl --fail --silent --show-error https://config.example.internal/key
~~~

The endpoint returns the public key corresponding to the active asymmetric encryption configuration. The public key is not a secret and can be distributed to teams or pipelines that need to encrypt data. Even so, verify the public key comes from a trusted source and control the endpoint according to organizational policy.

If you want to encrypt offline, the tool used must employ the exact public key, algorithm, and ciphertext format compatible with Spring Cloud Config. Do not assume every OpenSSL tool or every RSA padding produces ciphertext decryptable by the server; test with a dummy value before integrating into a pipeline.

## 7. Storing ciphertext in Git with the {cipher} prefix

After receiving ciphertext from the /encrypt endpoint, place it into the corresponding property and prepend the {cipher} prefix. YAML example:

~~~yaml
spring:
  datasource:
    username: orders_app
    password: "{cipher}AQB-example-ciphertext-from-encrypt-endpoint"
~~~

Properties example:

~~~properties
spring.datasource.username=orders_app
spring.datasource.password={cipher}AQB-example-ciphertext-from-encrypt-endpoint
~~~

In YAML, wrap values with the {cipher} prefix in quotes so the parser treats the entire content as a single string. Replace the illustrative string with actual ciphertext produced by Config Server or a compatible tool.

Commit the encrypted configuration file to the repository through the standard review process. Reviewers can see which keys are encrypted and that ciphertext changed, without needing to see plaintext. You must still restrict repository read access and control commit history; ciphertext is not a reason to make a repository public.

Do not encrypt entire files indiscriminately. Encrypt only genuinely sensitive values such as passwords, API tokens, or credentials. Non-sensitive properties like timeouts, pool sizes, and endpoints should stay in plaintext for easy review, diffing, and operations.

## 8. Config Server decrypts before returning Environment

When a Config Client requests configuration by application, profile, and label, Config Server reads property sources from the backend. If a value has the {cipher} prefix, the server uses the private key from the keystore to decrypt it before returning the Environment.

Example file in Git:

~~~yaml
spring:
  datasource:
    username: orders_app
    password: "{cipher}AQB-example-ciphertext"
~~~

The Config Client receives the decrypted property in its Environment, logically equivalent to:

~~~yaml
spring:
  datasource:
    username: orders_app
    password: plaintext-value-delivered-to-client
~~~

The second example only illustrates the post-decryption state; never write real plaintext into the repository. Config Server does not send the private key to the client. However, plaintext is still transmitted to the client after decryption, so the Config Server connection must be protected with TLS and clients must be authenticated/authorized.

If decryption fails, Spring Cloud Config may mark the property invalid, such as creating a key with an .invalid suffix or invalid prefix and an invalid value in the Environment. Inspect Config Server logs and the Environment response to detect errors; never allow an application to continue with default credentials or an undecrypted ciphertext string.

Clients should not call /decrypt themselves to decrypt secrets. The standard flow is for Config Server to decrypt when building the Environment and for the client to receive the needed value. Giving private keys to individual clients breaks the centralized model and vastly expands key-leakage surface area.

## 9. Verifying encryption and decryption

You can test the full cycle in a development environment using a dummy secret:

1. Start Config Server with the configured keystore and alias.
2. Send a test plaintext to POST /encrypt.
3. Temporarily store the ciphertext in a test configuration file with the {cipher} prefix.
4. Call POST /decrypt with the ciphertext to confirm the original value.
5. Call the Environment endpoint for the application/profile/label containing the encrypted property.
6. Confirm Config Server returns the decrypted value to an authorized client.
7. Verify logs and artifacts contain no unintended plaintext.

Example calling /decrypt:

~~~bash
curl --fail --silent --show-error -X POST -H "Content-Type: text/plain" --data-binary "AQB-example-ciphertext" https://config.example.internal/decrypt
~~~

Use only actual ciphertext obtained from the /encrypt call. The /decrypt endpoint can return plaintext directly; do not save responses into logs or tickets. Conduct tests using dummy secrets and delete test data once finished.

Inspecting the Environment from Config Server:

~~~bash
curl --fail --silent --show-error https://config.example.internal/orders-service/prod/main
~~~

The JSON response may contain decrypted values. When inspecting production, verify only the property source or presence of keys; avoid printing or saving secret values. The Environment endpoint also requires authentication and authorization because it can serve sensitive data.

## 10. Managing aliases and multiple key pairs

The alias identifies which key entry Config Server uses. For example, a keystore might contain aliases such as:

~~~text
config-encryption-2025
config-encryption-2026
config-encryption-staging
~~~

Separating aliases can support different environments or release phases, but a standard Config Server configuration selects one active alias via encrypt.key-store.alias. Do not assume that merely adding multiple aliases to a keystore automatically causes the server to try every private key sequentially during decryption.

Using separate keystores per environment helps reduce blast radius. For example, staging and production should not share a private key; an incident in a test environment will not expose the ability to decrypt production ciphertext. If multiple Config Server replicas serve the same environment, they must use identical aliases and private keys for consistent decryption.

Do not reuse a shared alias for multiple purposes if policy requires separation of duties. An alias is not an authorization mechanism; keystore file permissions, passwords, and workload identities are what determine who can use a private key.

## 11. Key rotation and data re-encryption

A private key needs a lifecycle, an owner, backup storage, and a replacement plan. When generating a new key pair, old ciphertexts remain encrypted with the old public key. If Config Server is configured only with the new private key, the server cannot decrypt old ciphertexts.

A rotation procedure must preserve decryption capability throughout the transition window:

1. Generate a new key pair and store the new keystore in secret storage.
2. Back up the old keystore in an encrypted, access-restricted, and recoverable location.
3. Identify all {cipher}-prefixed properties, applications/profiles/labels, and revisions containing them.
4. Use a controlled migration workflow to decrypt old ciphertext with the old private key and re-encrypt with the new public key.
5. Write only new ciphertext into Git; do not write plaintext to temporary files, logs, or artifacts.
6. Test decryption of the new ciphertext on a Config Server configured with the new key.
7. Roll out the new keystore consistently to all Config Server replicas.
8. Refresh or roll out clients according to procedure.
9. Confirm no ciphertext still requires the old private key.
10. Revoke or destroy the old key only after the rollback window ends and migration completion is verified.

A single alias configuration does not automatically provide dual-key rotation. If you need to decrypt both old and new ciphertexts concurrently during a transition window, you must design a controlled migration service or custom key locator mechanism, or execute a phased transition workflow. Do not change the alias in production before having a plan to handle all existing ciphertexts encrypted under the old key.

Record the key ID or alias version in release metadata for traceability. Do not record private keys, passwords, or plaintext secrets in metadata. Keep backups of old private keys long enough for rollback, while restricting which people and workloads can access them.

## 12. Limitations and algorithm selection

RSA is suited for short secret values such as passwords, tokens, or credentials. RSA encryption has a plaintext size limit depending on key size and padding; do not use it to encrypt large files or entire lengthy configurations. If large amounts of data need protection, use symmetric encryption or a suitable secret manager with dedicated key management processes.

Key size, padding, provider, and ciphertext format choices must be compatible between the encrypting party and Config Server. Ciphertext produced by another tool may fail to decrypt if padding or encoding differs from the implementation Spring Cloud Config uses. Test interoperability on the exact target version before releasing.

Asymmetric encryption also does not prove that the creator of a ciphertext is authorized to modify configuration. Anyone with the public key can encrypt new data; permissions to modify the Git repository, review pull requests, and call Config Server must still be controlled separately.

## 13. Securing endpoints and decrypted data

Encryption and decryption endpoints carry different levels of sensitivity:

| Endpoint | Role | Controls |
| --- | --- | --- |
| GET /key | Serves the public key | Can be distributed more broadly, but authenticity of key source must be assured |
| POST /encrypt | Accepts plaintext and returns ciphertext | Authentication, authorization, TLS, auditing, and suppressing body logs |
| POST /decrypt | Accepts ciphertext and returns plaintext | Strictly restricted permissions, approved operations tooling only |
| GET /{application}/{profile}/{label} | Returns decrypted Environment | Per-application/environment authorization and TLS protection |

Do not expose /encrypt or /decrypt publicly. If a pipeline needs to call /encrypt, use a dedicated least-privilege identity and allow access only from controlled CI networks. The /decrypt endpoint must be restricted even more strictly since its response is plaintext.

Additional measures:

- Store the keystore and passwords in a secret manager or secret volume.
- Restrict keystore read permissions to the user running Config Server.
- Protect the Git repository and review all ciphertext changes.
- Use TLS between Config Client and Config Server.
- Authenticate clients and scope application/profile read permissions.
- Do not expose Actuator env/configprops or unnecessary configuration endpoints.
- Never log request bodies, plaintext, private keys, or keystore passwords.
- Control keystore backup and recovery procedures.
- Monitor endpoint access and anomalous decryption behavior.

When Config Server returns an Environment, plaintext may appear in client memory, configuration beans, or connection libraries. Logs, heap dumps, diagnostic endpoints, and access to the application process must all be protected.

## 14. Common errors and diagnostics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Config Server fails to start | Wrong location, password, or alias | Verify keystore exists, opens cleanly, and contains the alias entry |
| /encrypt returns an error | Missing encryption dependency, unloadable keystore, or malformed request | Check dependencies and server logs |
| /decrypt does not recover plaintext | Ciphertext created with another key, different padding, or truncated | Test with fresh ciphertext from the same server |
| Client receives invalid value | Config Server failed to decrypt the {cipher} value | Check alias, private key, ciphertext, and server logs |
| One replica decrypts, another fails | Replicas use different keystores or aliases | Compare key versions and runtime configuration |
| Changing alias breaks old config | Old ciphertext still uses the previous public key | Restore decryption capability for old key or finish migration |
| Secret appears in logs | Debugging responses or printing entire Environment | Remove body logging and review Actuator permissions |
| Keystore unreadable in container | Wrong mount path or file permissions | Check volume, file URI, and server runtime user |

When diagnosing, check in order: whether Config Server can read the keystore; whether the alias is correct; whether /encrypt produces ciphertext; whether /decrypt recovers the test secret; whether the property in Git has the prefix and complete ciphertext; and whether the client fetches the Environment from the right server/profile/label.

Do not attempt to fix issues by distributing the private key to clients or committing keystore passwords to the repository. If a private key is suspected of being exposed, treat it as a key incident, execute rotation per procedure, and evaluate all secrets previously encrypted with that key.

## 15. Guidelines for multi-application systems

- Use the public key to encrypt; keep the private key in a protected keystore on the Config Server.
- Use aliases to select key entries explicitly with a versioning convention.
- Supply keystore passwords and key passwords via a secret manager.
- Store encrypted values in Git with the {cipher} prefix; keep non-sensitive properties in plaintext.
- Let Config Server decrypt before returning the Environment; never distribute private keys to Config Clients.
- Keep keystores and aliases identical across replicas in the same environment.
- Test encryption/decryption with dummy secrets before release.
- Plan to re-encrypt ciphertext during key rotation; do not delete old keys too early.
- Protect /encrypt, /decrypt, the Config Server API, and logs.
- Use Vault or a secret manager when dedicated policy, versioning, and rotation for secrets are needed.

Asymmetric encryption separates encryption permissions from decryption permissions: the public key can be used in configuration authoring workflows while the private key stays on the Config Server. The keystore holds the key pair, the alias selects the entry, and passwords guard access. When ciphertext is stored in Git with the {cipher} prefix, Config Server decrypts it before distributing the Environment. The workflow is secure only when the private key is protected, endpoints are controlled, replicas use consistent keys, and rotation plans re-encrypt all affected data.
