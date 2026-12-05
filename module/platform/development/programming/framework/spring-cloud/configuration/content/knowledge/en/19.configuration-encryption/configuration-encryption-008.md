# Key Rotation and Reading Old Configuration During the Transition Period

When Spring Cloud Config stores sensitive values as ciphertext in Git or another backend, Config Server needs the appropriate key to decrypt them before returning configuration to clients. When it comes time to replace a key, the system typically must serve two groups of data simultaneously: old ciphertext encrypted with the previous key and new ciphertext using the replacement key. If the active key is swapped too early, old configurations may fail to decrypt and applications will miss critical properties.

Spring Cloud Config supports multiple keys when using a keystore: ciphertext can carry metadata specifying the key alias via the `{key:alias}` prefix. Config Server uses `TextEncryptorLocator` to select the corresponding decryptor. The safe migration path is to keep both old and new keys available during the transition period, tag existing ciphertext with explicit aliases, gradually migrate data to the new key, and remove the old key only once every configuration version still requiring support has been handled.

## 1. Goals and scope of key rotation

Key rotation is replacing active cryptographic material with a new key under a controlled plan. Common reasons include:

- Scheduled key replacement per organizational security policy.
- Replacing a key upon signs of exposure or unauthorized access.
- Changes in ownership or trust boundaries of Config Server.
- Changing keystore format, algorithm, or key management policy.
- Separating keys by environment or application group.

Two goals must be distinguished:

1. **Continuous readability:** Config Server can still decrypt old ciphertexts while new data begins using the new key.
2. **Key revocation:** the old key is removed from the active environment once no ciphertext still needs it for decryption.

For routine rotation, two aliases can be maintained during a transition window to avoid disruption. If the old key was compromised, treat it as a security incident: prioritize rotating the actual credentials, migrating ciphertext to the new key, and revoking the old key as soon as possible. Keeping a compromised key in runtime merely to support rollback prolongs risk.

## 2. How does Config Server select the decryption key?

Encrypted values in a repository usually carry the `{cipher}` prefix. When Config Server reads the Environment, it detects this prefix and decrypts before sending property sources to the client by default.

With a keystore, key metadata can be placed right after `{cipher}`:

~~~yaml
spring:
  datasource:
    password: '{cipher}{key:config-key-v1}BASE64_CIPHERTEXT'
~~~

In this example, the alias `config-key-v1` tells Config Server to use the key with that alias in the keystore. Without key metadata, the default locator uses the currently configured alias as the default key. Therefore, old ciphertext without an explicit alias can stop decrypting after the default alias is changed.

Involved components:

| Component | Role |
|---|---|
| Keystore | Holds key entries and corresponding aliases |
| encrypt.keyStore.alias | Default alias selected for encryption operations |
| Prefix {key:alias} | Explicitly indicates the alias to use for a specific ciphertext |
| TextEncryptorLocator | Finds the encryptor/decryptor matching the ciphertext's metadata |
| Config Server | Decrypts remote properties before returning to clients in default mode |

Spring Cloud Config provides a default locator supporting keystore alias selection via the key prefix. If using another key mechanism or needing to look up keys from an external system, a custom `TextEncryptorLocator` can be implemented.

## 3. Preparing a keystore with both old and new keys

This example uses a PKCS12 keystore containing two aliases:

- config-key-v1: the key currently decrypting old data.
- config-key-v2: the new key to use for new ciphertext.

List existing aliases:

~~~bash
keytool -list -keystore config-keys.p12 -storetype PKCS12
~~~

Add a new key pair to the existing keystore:

~~~bash
keytool -genkeypair \
  -alias config-key-v2 \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore config-keys.p12
~~~

The command prompts for the keystore password and certificate details. When updating an existing keystore, use the exact managed file and password; do not create a new keystore file and accidentally drop the old alias. You can use a centralized key management tool instead of `keytool` if the organization already has a provisioning workflow.

Verify both aliases are present:

~~~bash
keytool -list -keystore config-keys.p12 -storetype PKCS12
~~~

Config Server must be able to read the keystore containing both old and new key entries. Protect the file with minimal filesystem permissions, mount it from a secret volume, or retrieve it from a key management system. Never commit keystores, private keys, or passwords to the Config Repository.

## 4. Configuring Config Server to use the keystore

Example keystore configuration:

~~~yaml
encrypt:
  keyStore:
    location: file:/run/secrets/config-keys.p12
    type: PKCS12
    alias: config-key-v1
~~~

Supply the `encrypt.keyStore.password` property via the `ENCRYPT_KEYSTORE_PASSWORD` environment variable or secret manager using Spring Boot's binding mechanism. The example above keeps the default alias as `config-key-v1` during preparation while the keystore already contains `config-key-v2`.

If using the legacy bootstrap context, encryption properties must be placed in a source available during Config Server initialization per your version's guidance. With modern configuration, ensure keystore location, password, and alias are loaded before encrypt/decrypt endpoints process requests.

Key properties:

- encrypt.keyStore.location: resource location of the keystore.
- encrypt.keyStore.password: password to open the keystore.
- encrypt.keyStore.alias: default alias for the active key.
- encrypt.keyStore.type: keystore type, such as PKCS12 or JKS.

For asymmetric keystores, encryption uses the public key and decryption requires the corresponding private key. Keep the private key within Config Server and controlled key management systems. Clients normally do not need private keys if Config Server decrypts before distributing configuration over HTTPS.

## 5. Understanding old ciphertext without an alias

Before rotation, configuration may contain ciphertext in the form:

~~~yaml
spring:
  datasource:
    password: '{cipher}OLD_CIPHERTEXT'
~~~

This value depends on Config Server's default alias at decryption time. If you switch the default alias from `config-key-v1` to `config-key-v2` while ciphertext still lacks `{key:...}`, the locator may try the new key and fail to decrypt data originally encrypted with the old key.

Before switching the default alias, explicitly attach the old metadata:

~~~yaml
spring:
  datasource:
    password: '{cipher}{key:config-key-v1}OLD_CIPHERTEXT'
~~~

Adding the alias prefix does not re-encrypt the data. It only specifies which key Config Server must use to decrypt the existing ciphertext. Perform this only after verifying that the ciphertext was indeed created with `config-key-v1`.

Do not bulk-replace prefixes with one alias based on assumptions. If the repository previously used multiple keys, trace the origin of each ciphertext before adding aliases; attaching the wrong alias can render configuration undecryptable.

## 6. Two-key transition strategy

A rotation with a transition period can be divided into phases:

~~~mermaid
flowchart TD
    A[Currently using key-v1] --> B[Add key-v2 to keystore]
    B --> C[Keep default alias v1]
    C --> D[Tag old ciphertext with key-v1]
    D --> E[Verify both v1 and v2 decrypt]
    E --> F[Switch default alias to v2]
    F --> G[Encrypt new values with v2]
    G --> H[Re-encrypt old data]
    H --> I[Scan all refs and environments]
    I --> J[No v1 dependencies left]
    J --> K[Revoke alias v1 per policy]
~~~

### Phase A: add the new key without changing the default

1. Back up the keystore following key-protection procedures.
2. Add the `config-key-v2` alias to the keystore containing `config-key-v1`.
3. Keep `encrypt.keyStore.alias` set to `config-key-v1`.
4. Start or reload Config Server according to deployment procedure.
5. Verify the server reads the keystore and decrypts a test ciphertext using v1.
6. Generate a test ciphertext explicitly specifying the v2 alias and confirm the server decrypts it.

During this phase, existing data continues using default alias v1. New ciphertext can be explicitly created with v2 via key metadata. This lets the system verify both keys before switching the default.

### Phase B: tag all existing ciphertext with its alias

Locate properties starting with `{cipher}` that lack key metadata. For values confirmed to use v1, update them to:

~~~yaml
database:
  password: '{cipher}{key:config-key-v1}OLD_CIPHERTEXT'
~~~

Keep the ciphertext portion after the prefix unchanged. Commit the metadata updates and confirm Config Server still returns decrypted values. This decouples old configuration versions from depending on the default alias.

### Phase C: switch the default alias to the new key

Once existing ciphertexts are tagged with aliases, update the configuration:

~~~yaml
encrypt:
  keyStore:
    location: file:/run/secrets/config-keys.p12
    type: PKCS12
    alias: config-key-v2
~~~

Passwords remain supplied from the secret manager or environment variables. After Config Server starts with the new alias, verify:

- Ciphertexts with `key-v1` still decrypt using the old alias.
- Ciphertexts with `key-v2` decrypt using the new alias.
- Values without key metadata encrypted newly use the default alias v2.
- The Environment endpoint does not return raw ciphertext instead of the intended property.

From this point onward, all new values should be created with explicit alias v2 to simplify future traceability and rotation.

### Phase D: re-encrypt old data

For each property still using v1:

1. Obtain plaintext through an authorized, protected decryption workflow.
2. Encrypt plaintext using `config-key-v2`.
3. Replace the old ciphertext in the right repository and label.
4. Keep the `{key:config-key-v2}` metadata in the new value.
5. Verify Config Server decrypts the new value.
6. Never write plaintext to logs, terminal history, pull requests, or unprotected temporary files.

Example once complete:

~~~yaml
database:
  password: '{cipher}{key:config-key-v2}NEW_CIPHERTEXT'
~~~

If there are multiple repositories, branches, tags, or production labels, process all versions still eligible for deployment or rollback. Updating only the main branch while missing older tags can cause a future rollback to require alias v1.

## 7. Generating ciphertext with an explicit alias

Config Server exposes `POST /encrypt` and `POST /decrypt` endpoints when keys are configured. The `/encrypt` endpoint can accept `{key:alias}` metadata alongside plaintext to choose the encryption key:

~~~bash
curl -X POST \
  -H 'Content-Type: text/plain' \
  --data-urlencode '={key:config-key-v2}VALUE_TO_ENCRYPT' \
  https://config-server.internal/encrypt
~~~

Replace `VALUE_TO_ENCRYPT` with a value retrieved from a secret manager or secure tool. Never place real secrets directly into shell history, CI logs, or tickets. Save the resulting ciphertext and preserve any key prefix returned by the endpoint if present.

The `/decrypt` endpoint can be used to test whether a ciphertext was encrypted with the old or new alias. This endpoint is highly sensitive because it returns plaintext. Call it only from an administrative network with a dedicated authorized identity; never expose it publicly or log responses.

If you want to generate ciphertext per application/profile, Spring Cloud Config supports application- and profile-scoped encrypt/decrypt paths when paired with an appropriate custom `TextEncryptorLocator`. The default locator does not automatically create separate keys per application/profile; never assume changing the URL alone provides key isolation.

## 8. The symmetric `encrypt.key` case

Some Config Servers use a symmetric key via `encrypt.key` or the `ENCRYPT_KEY` environment variable. This is simple, but provides only a single default key in standard configuration. The `{key:...}` alias selection mechanism of the default locator is documented for keystores and does not automatically turn a single `encrypt.key` into a multi-key store.

When rotating a symmetric key, there are two options:

- Implement a custom `TextEncryptorLocator` to read version metadata and choose the right `TextEncryptor` for old/new ciphertext during the transition period.
- Use a controlled maintenance window: decrypt and re-encrypt all ciphertext with the new key, verify no old data remains, then swap `encrypt.key` and restart Config Server.

Do not change `ENCRYPT_KEY` before handling all old ciphertext if the server lacks a locator supporting both keys concurrently. With multiple Config Server instances, roll out keys and configuration consistently across every instance; avoid a state where one node decrypts while another errors out.

## 9. Verifying the server still reads both old and new configuration

Testing should cover both direct decryption operations and the Environment endpoint:

1. Create test ciphertexts using alias v1 and alias v2 without using production secrets.
2. Call `/decrypt` over an administrative channel to verify each alias is recognized.
3. Call the Environment endpoint for applications/profiles/labels containing old and new properties.
4. Confirm responses contain decrypted values in the corresponding property sources.
5. Start a test Config Client and confirm properties bind successfully.
6. Check Config Server logs for decrypt errors or invalid properties.
7. Repeat checks across all Config Server instances after rollout.

Example Environment endpoint call:

~~~bash
curl --fail \
  https://config-server.internal/order-service/prod/release-2026.11
~~~

During testing, verify only that the property exists and binds properly; do not print passwords, tokens, or private keys to output. If plaintext comparison is needed, use a non-sensitive test value or a safe programmatic comparison.

When Config Server fails to decrypt ciphertext, the property may be omitted from the returned source and replaced with an `invalid` marker to prevent clients from accidentally treating ciphertext as a password. Thus, a successful HTTP response alone does not prove every secret decrypted. Check mandatory keys and client startup behavior.

## 10. Managing rollbacks during the transition period

Configuration rollbacks typically revert an application to a previous Git tag or label. If that version contains v1 ciphertext, Config Server must remain able to decrypt v1 for as long as that version is supported.

Before removing the old alias, check:

- Whether active deployment branches still contain v1 ciphertext.
- Whether tags/releases used for rollback still contain v1 ciphertext.
- Whether repository backups or configuration snapshots might need restoration.
- Whether all Config Server instances have alias v2 and verified decryption.
- Whether an approved keystore or key material recovery procedure exists.

For routine rotation, v1 can remain in the runtime keystore through the end of the rollback window, then be moved to controlled archival storage or destroyed per policy. For a compromised key, do not keep it active merely for rollback convenience; re-encrypt supported configuration versions and adopt new secrets before revoking it.

Rolling back an application does not mean rolling back the key. If the default alias was already switched to v2, older configuration versions must carry explicit v1 metadata or be re-encrypted with v2 to stay readable.

## 11. Handling exposure of an old key

When a private key or symmetric key is suspected of exposure, ciphertext in Git can be decrypted if an attacker obtains both ciphertext and key. Re-encrypting the same plaintext with a new key does not replace the actual credential.

An incident response workflow should include:

1. Restrict access to Config Server, keystores, and repositories; preserve necessary evidence.
2. Determine the scope of potentially affected ciphertexts and secrets.
3. Generate a new key in a controlled key management system.
4. Rotate actual credentials on target systems: database passwords, API tokens, signing secrets, or certificates.
5. Encrypt the new credentials with the new key and update configuration.
6. Deploy Config Server with the new key and verify clients connect successfully.
7. Revoke old credentials on target systems.
8. Remove the old key from runtime once supported configuration versions have migrated.
9. Audit access logs, audit trails, and replicas that may still hold old ciphertext.

If there are signs of unauthorized key usage, coordinate rotation with the organization's incident response team. Leaving an old key active too long extends the window of exposure.

## 12. Protecting key material and encryption endpoints

- Store keystores and passwords in a secret manager, HSM, or least-privilege secret volume.
- Never commit keystores, private keys, keystore passwords, or symmetric keys to Git.
- Separate keys across dev, staging, and production; avoid reusing the same key material across environments.
- Protect `/encrypt` and especially `/decrypt` with authentication, authorization, HTTPS, and administrative networks.
- Restrict who can call `/decrypt`; audit identity, timestamp, and purpose without logging plaintext.
- Never put plaintext into application logs, exception messages, CI artifacts, or shell history.
- Encrypt keystore backups and test recovery per procedure.
- Limit keystore file read permissions to the Config Server process.
- Monitor certificate expiration, access permissions, and alias changes.

In default mode, Config Server decrypts properties before returning them to Config Clients. Consequently, ciphertext is protected at rest in Git, yet clients authorized to read configuration receive plaintext over HTTP. Protect Config Server endpoints with HTTPS and per-application/service-group authorization. Encryption at rest does not replace access control.

## 13. Common errors during rotation

| Symptom | Possible cause | How to check |
|---|---|---|
| Old ciphertext fails to decrypt after changing default alias | Old value lacks key prefix and still relied on old alias | Prepend {key:old-alias} before changing default |
| New alias not found | Deployed keystore lacks new key entry or alias name is misspelled | Run keytool -list on the exact keystore mounted by Config Server |
| One Config Server decrypts, another node fails | Instances use different keystores or alias settings | Compare keystore versions, aliases, secrets, and per-node rollout |
| Property returns invalid marker | Wrong alias, wrong key material, or corrupted ciphertext | Check key metadata, decrypt logs, and source ciphertext |
| /encrypt produces unreadable ciphertext | Request used missing alias or mismatched encryptor config | Test /decrypt immediately on Config Server with the same alias |
| Rollback to old release fails | Old release uses a deleted key | Keep old alias during rollback window or re-encrypt supported releases |
| New symmetric key fails to read old data | encrypt.key was changed while old ciphertext remained | Use a multi-key locator or finish migration before swapping key |
| Client starts but lacks password | Property decryption failed or key omitted from Environment | Check mandatory keys, Environment response, and startup validation |
| Plaintext appears in logs | Scripts calling /decrypt or CI printing responses to output | Audit pipelines, masking, log access, and purge sensitive artifacts per incident procedure |

## 14. Rotation completion checklist

- [ ] Identified key type: asymmetric keystore or symmetric encrypt.key.
- [ ] Keystore contains both old and new aliases during the transition period.
- [ ] Config Server can read key entries and the keystore password secret.
- [ ] Old ciphertext has been tagged with explicit aliases if it previously relied on the default alias.
- [ ] New ciphertext is generated with the new alias.
- [ ] All Config Server instances have been tested for decryption.
- [ ] The Environment endpoint returns decrypted properties for required applications/profiles/labels.
- [ ] A test client binds mandatory properties properly.
- [ ] Branches, tags, labels, and backups within the rollback window have been reviewed.
- [ ] No ciphertext still uses the old alias before revoking the alias, except archived versions with separate plans.
- [ ] Actual credentials have been rotated if rotation followed a key compromise.
- [ ] /encrypt and /decrypt endpoints are protected and audited.
- [ ] Records exist for alias switch time, data scope, and approver.

Key rotation succeeds when Config Server keeps reading old data during the transition period, all new ciphertext uses the new key, and no supported configuration version depends on the revoked key. With keystores, the `{key:alias}` prefix enables per-ciphertext key selection; with a single symmetric key, a custom locator or coordinated migration is required. Always verify both Config Server and Config Clients and account for configuration versions needed for rollback.
