# Handling Corrupted Ciphertext, Missing Keys, and Invalid Decrypted Values

Spring Cloud Config can decrypt properties marked with the `{cipher}` prefix before sending the Environment to a Config Client. This lets the Git repository store ciphertext instead of plaintext. When Config Server fails to decrypt a value, it must not silently send that ciphertext as if it were a valid password. By default, the server removes the failing property from the property source and adds a property whose name starts with `invalid` and whose value is typically `<n/a>`.

An `invalid.*` entry is a signal requiring immediate investigation. The cause could be ciphertext truncated or altered during copying, a Config Server missing its decryption key, a wrong keystore alias, or a value encrypted with a different key. You must identify the root cause before fixing data, because re-encrypting with the wrong key can make recovery harder.

## 1. Understanding how Config Server processes encrypted values

In the server-side decryption model, remote configuration files store values as ciphertext with the `{cipher}` prefix. Config Server reads the file, recognizes the prefix, and decrypts using the configured key or `TextEncryptor`. On success, plaintext is placed into the Environment response returned to the client over HTTP.

```mermaid
flowchart TD
    A[Git: property with {cipher}... value] --> B[Config Server reads application/profile/label]
    B --> C[Select encryptor and key]
    C --> D{Decryption succeeded?}
    D -->|Yes| E[Property source contains plaintext]
    D -->|No| F[Remove original property from source]
    F --> G[Add invalid.property = <n/a>]
    E --> H[Environment response]
    G --> H
    H --> I[Config Client]
```

Decryption occurs on the Config Server before the client receives the configuration. Therefore, if a client receives a wrong value, inspect the response and logs on Config Server before concluding the bug lies in a bean or database connection library.

## 2. The `invalid.*` indicator in Environment responses

Suppose the repository has two configuration sources:

```yaml
# application-production.yml
spring:
  datasource:
    password: '{cipher}ENCRYPTED_VALUE_FROM_PRODUCTION'
```

```yaml
# application.yml
spring:
  datasource:
    password: 'SAFE_FALLBACK_VALUE'
```

If Config Server fails to decrypt the password in the production file, the response may contain a property source like:

```json
{
  "propertySources": [
    {
      "name": "application-production.yml",
      "source": {
        "invalid.spring.datasource.password": "<n/a>"
      }
    },
    {
      "name": "application.yml",
      "source": {
        "spring.datasource.password": "SAFE_FALLBACK_VALUE"
      }
    }
  ]
}
```

The key names in the example are simplified for illustration. The key behavior is that the original failing property is replaced by a key prefixed with `invalid`. When the client resolves `spring.datasource.password`, the value from the lower-precedence property source can become the resolved value, just like the fallback example in the Spring Cloud Config documentation.

This is an operational hazard: the application may start successfully using an old or wrong-environment fallback while the new production secret is ignored. Never treat the fact that the application still connects to a database as proof that ciphertext decrypted properly.

By default, `spring.cloud.config.server.encrypt.prefix-invalid-properties` enables adding the `invalid` prefix. Setting this property to `false` causes Config Server to retain the ciphertext under the original key name in the response. Clients may then receive the ciphertext string instead of plaintext, making it easy for ciphertext to be used mistakenly as a password. Do not disable error marking merely to make responses look like normal configuration.

## 3. Classifying root causes before fixing

Not all decryption failures share the same root cause. Classify by symptom and check each layer:

| Cause group | Example | Typical symptoms |
|---|---|---|
| Corrupted ciphertext | Truncated, missing characters, stray newlines, or extra characters | Decryption/format error, invalid Base64, or verification failure |
| Wrong symmetric key | Encrypted with a different `ENCRYPT_KEY` than Config Server currently uses | Ciphertext looks well-formed but decryption fails |
| Missing private key | Config Server only has the public key or lacks private keystore mount | Encryption works, but server cannot decrypt |
| Wrong keystore/alias | Wrong path, password, alias, or keystore type | Cannot open keystore, key not found, or encryptor lookup error |
| Wrong key alias in ciphertext | `{key:old-key}` when server lacks that alias | Cannot locate matching key for ciphertext |
| Invalid config file syntax | Missing `{cipher}`, wrong quotes in properties, YAML parse error | Server treats string as plaintext or fails to recognize encrypted value |
| Wrong source/version | Client requests wrong application, profile, or label | One profile decrypts, another produces `invalid.*` |
| Different decryption mode | Server/client-side decryption configured differently than expected | Response contains ciphertext or client receives unexpected output |

Before changing keys or re-encrypting, verify the exact application, profile, label, and property source Config Server is returning. The client might be reading a different file or tag than the one the operations team just edited.

## 4. Checking ciphertext syntax in YAML and properties

Encrypted values require the `{cipher}` prefix immediately before the ciphertext. In YAML, wrap the entire value in quotes so `{` is not parsed as a flow mapping structure:

```yaml
spring:
  datasource:
    username: app_user
    password: '{cipher}BASE64_CIPHERTEXT'
```

In `application.properties`, encrypted values must not be wrapped in quotes:

```properties
spring.datasource.username=app_user
spring.datasource.password={cipher}BASE64_CIPHERTEXT
```

Spring Cloud Config documentation explicitly states that encrypted values in `.properties` files must not be wrapped in quotes; if quotes are present, the server may fail to decrypt the value. For YAML, documentation examples place the `{cipher}...` string inside quotes.

Formatting mistakes to check:

- Missing `{cipher}` prefix or typos.
- Whitespace before the prefix or trailing characters after the ciphertext.
- Truncated end of the string during copy-paste or accidental quotes included in the value.
- Unintended line breaks inside the ciphertext.
- Value wrapped in quotes inside a properties file.
- Ciphertext copied from terminal output mixed with progress stats or messages.

Never manually trim, concatenate, or alter Base64 characters to "make the string valid." Ciphertext must be regenerated from the source plaintext using the established process and verified key.

## 5. Checking the symmetric key

With symmetric encryption, Config Server uses the same secret key for encryption and decryption. Typical configuration:

```yaml
encrypt:
  key: ${ENCRYPT_KEY}
```

`ENCRYPT_KEY` must be supplied from a secret manager or secure deployment environment. Never commit the key to the Git configuration repository, log it, or share it over tickets/chat.

If the application includes `spring-cloud-starter-bootstrap` or enables legacy bootstrap via `spring.cloud.bootstrap.enabled=true`, Spring Cloud Config documentation requires placing `encrypt.key` in `bootstrap.properties`/`bootstrap.yml` for that bootstrap model. With modern Config Data, clearly verify where the key configuration is loaded before encryption/decryption and follow the active Spring Cloud version's conventions.

Questions to verify:

1. Is the running Config Server receiving the right `ENCRYPT_KEY`?
2. Was the value originally encrypted with the current key or an older key?
3. Are there differences in secret injection across local, staging, and production?
4. Do all Config Server replicas have the same required key set?
5. Are there unintended trailing newlines or spaces in the injected secret?

Do not print key values to compare them. Verify the secret source, secret version, or fingerprint managed by the secret manager per internal procedures. If the old key cannot be determined, recover it from a controlled secret store or rotate the underlying secret per business procedure; never test random keys in production.

## 6. Checking the RSA keystore and private key

With asymmetric encryption, Config Server can use a keystore holding an RSA key pair. Data is encrypted with the public key; the matching private key is required to decrypt.

Example YAML configuration:

```yaml
encrypt:
  key-store:
    location: file:/run/secrets/config-server.p12
    password: ${CONFIG_KEYSTORE_PASSWORD}
    alias: config-server
    type: PKCS12
```

Properties to inspect:

| Property | Diagnostic question |
|---|---|
| `encrypt.key-store.location` | Does the file exist in Config Server's filesystem/container? |
| `encrypt.key-store.password` | Does the secret unlock the keystore? |
| `encrypt.key-store.alias` | Does the alias exist and point to the right key entry? |
| `encrypt.key-store.type` | Does the keystore type match the actual file, e.g., JKS or PKCS12? |

Note: if the server holds only the public key, it can encrypt but cannot decrypt ciphertext requiring the private key. For server-side decryption, ensure the matching private key is present and accessible.

In container environments, host paths are not necessarily the paths seen by the process. Verify mounts, read permissions, UID/GID, secret volumes, and whether the file is mounted across every replica. Never copy keystores/private keys into repositories or public images.

## 7. Checking key aliases in ciphertext

When using multiple keys, ciphertext can contain a metadata prefix to select an alias:

```yaml
service:
  api-token: '{cipher}{key:config-key-2026}BASE64_CIPHERTEXT'
```

Config Server uses `{key:...}` to look up the corresponding alias in the keystore via `TextEncryptorLocator`. If the alias does not exist, is misspelled, or does not point to a suitable key, decryption fails.

Checklist:

- The alias in `{key:...}` matches the keystore alias exactly.
- That alias exists across all Config Server replicas.
- The key entry includes the private key if the server must decrypt.
- The ciphertext was generated using the declared key alias.
- If using a custom `TextEncryptorLocator`, the key selection logic matches the metadata in the ciphertext.

Do not delete an old alias immediately after creating a new alias. Existing ciphertexts still need the old key until every property has been re-encrypted and all relevant clients/labels have transitioned to the new version.

## 8. Safely testing with `/decrypt`

Config Server provides the `/decrypt` endpoint to verify ciphertext if the server holds the matching key or key pair. This is a sensitive endpoint because its response contains plaintext. Only authorized operators may use it; protect it with TLS, authentication, authorization, and an administrative network.

When verifying:

1. Extract the exact ciphertext from the file/label currently served by Config Server.
2. Strip the `{cipher}` prefix when sending the ciphertext portion to `/decrypt` as expected by the endpoint.
3. Send the body as plain text to avoid mangling `+` or special characters.
4. Write the plaintext response to a temporary location with restricted permissions.
5. Never print plaintext into terminal output, CI logs, chat, or tickets.
6. Delete temporary files per retention policy immediately after verification.

The example below uses temporary files; files must be created in a protected area and never uploaded as artifacts:

```bash
umask 077
curl --fail --silent --show-error \
  --request POST \
  --header 'Content-Type: text/plain' \
  --data-binary @ciphertext.txt \
  --output decrypted-check.txt \
  https://config-server.internal/decrypt
```

`ciphertext.txt` contains only the exact ciphertext, without `{cipher}` when calling the endpoint as in the documentation example. `decrypted-check.txt` contains plaintext; do not run `cat` on it or attach this file to a ticket. If sending data with special characters via form encoding, Spring documentation recommends using `--data-urlencode` properly or setting `Content-Type: text/plain` to prevent `+` from being interpreted as a space.

If `/decrypt` fails, cross-check key type, alias, keystore configuration, and ciphertext source. If `/decrypt` succeeds while the Environment response still shows `invalid.*`, inspect other Config Server replicas, labels, property sources, or the `TextEncryptorLocator` configuration actually used by the Environment request.

## 9. Using `/encrypt` to regenerate ciphertext

After verifying the key and source plaintext, you can use Config Server's `/encrypt` endpoint to produce fresh ciphertext. This endpoint is also sensitive because the request contains plaintext and the response contains ciphertext; invoke it only over a protected administrative channel.

A safer example reads plaintext from a permission-restricted temporary file and writes ciphertext to a separate file:

```bash
umask 077
curl --fail --silent --show-error \
  --request POST \
  --header 'Content-Type: text/plain' \
  --data-binary @plaintext-secret.txt \
  --output ciphertext-new.txt \
  https://config-server.internal/encrypt
```

`plaintext-secret.txt` must never be stored in the repository, shell history, shared folders, or CI artifacts. `ciphertext-new.txt` is the output to insert into the configuration file after verifying format; prepend the `{cipher}` prefix before committing. Never copy output containing curl progress/statistics into the repository.

If plaintext contains special characters, especially `+`, use a plain text body or proper encoding per guidance to avoid encrypting altered content. Never use real passwords in displayed example commands or public documentation.

## 10. Distinguishing server-side and client-side decryption

The default model is typically Config Server decrypting values before sending the Environment to clients. In some architectures, organizations want clients to decrypt themselves. In that case, Config Server can retain ciphertext in responses by disabling outgoing property decryption with:

```yaml
spring:
  cloud:
    config:
      server:
        encrypt:
          enabled: false
```

This is a separate architectural choice requiring key and decryption privilege design for clients. Do not confuse this property with `prefix-invalid-properties=false`:

| Property | Purpose |
|---|---|
| `spring.cloud.config.server.encrypt.enabled=false` | Disables outgoing property decryption on the server so clients receive ciphertext in a client-side decryption architecture |
| `spring.cloud.config.server.encrypt.prefix-invalid-properties=false` | When server decryption fails, skips renaming the property to `invalid.*`; ciphertext may remain under the original key |

Never disable `prefix-invalid-properties` just to hide error indicators. If designing client-side decryption, explicitly configure how clients obtain keys, decrypt, protect keys, and handle failures. Distributing private keys to many clients increases the blast radius if one client is compromised.

## 11. Handling fallbacks and preventing applications from using wrong values

When a property is renamed to `invalid.<key>`, the original property in the failing source is no longer provided under its original name. A lower-precedence source may supply the same key, causing the client to fall back to it.

For critical secrets such as database passwords, API tokens, or signing keys, do not leave plaintext fallbacks or weak defaults that could be silently adopted. Explicitly verify:

- The response contains no `invalid.<secret-key>`.
- Mandatory secret keys exist in the final Environment.
- Values originate from an approved property source/label.
- The application refuses to start or accept traffic if a mandatory secret is missing or invalid.
- Secret values are never logged for verification.

You can add startup validation requiring mandatory properties to be present and properly formatted. Validation should only check presence/format or test connectivity safely; never print secrets in exceptions or logs.

## 12. Recovery procedures by scenario

| Scenario | Recovery action |
|---|---|
| Ciphertext truncated or altered | Retrieve plaintext from an authoritative secret source, re-encrypt with the active key, update the file, and review |
| Config Server missing symmetric key | Restore the right secret from the secret manager or redeploy the right secret version; then verify all replicas |
| Wrong symmetric key | Identify which key encrypted the ciphertext; restore the matching key or re-encrypt all values under the standard key |
| Missing private key/keystore | Restore the proper keystore, mount it into runtime, and verify password and alias; do not substitute a lone public key for decryption |
| Wrong `{key:alias}` | Fix the alias after confirming the corresponding key, or re-encrypt with the standard alias |
| Invalid YAML/properties syntax | Fix quoting/prefix per file type, validate with a parser, and have Config Server reload |
| Client receives unwanted fallback | Remove weak fallbacks, add mandatory validation, and release verified configuration |
| Old key no longer available | Locate a controlled backup copy of the key; if unrecoverable, retrieve original secrets from authoritative sources and re-encrypt with a new key |

Do not overwrite corrupted ciphertext with a manually edited string. Keep the faulty commit for auditing, create a fix commit linked to the incident, and verify in staging before releasing to production.

## 13. Rotating keys without disrupting configuration

When an old key must be replaced—for example due to exposure or security policy—plan so Config Server can still decrypt old ciphertext during the transition window.

A general procedure:

1. Create a new key/alias and store it in a secret manager or protected keystore.
2. Deploy the new key to all Config Server replicas while keeping the old key available to decrypt existing data.
3. Verify the new alias exists and can be selected by `TextEncryptorLocator`.
4. Re-encrypt each secret with the new key; update metadata prefixes such as `{key:new-alias}` if using multiple keys.
5. Commit changes, test in staging, and confirm responses contain no `invalid.*`.
6. Promote the same configuration version to production and verify applications use the right secrets.
7. Remove the old key only after confirming no ciphertext still needs it across any active branches, tags, profiles, or labels.

If the old key was exposed, coordinate rotation of business secrets at databases/API providers as well. Changing the ciphertext encryption key does not change database passwords or revoke leaked tokens. Rotate the underlying credentials via the target systems' procedures too.

## 14. Protecting decryption endpoints and logs

`/encrypt` and especially `/decrypt` can accept or return plaintext. You must:

- Allow only designated operational identities to call the endpoints.
- Enforce HTTPS, authentication, and authorization.
- Restrict endpoints to an administrative network or internal gateway.
- Never log request bodies, response bodies, plaintext, private keys, or keystore passwords.
- Prevent reverse proxies/APMs from capturing sensitive payloads.
- Limit request sizes and monitor for anomalous access.
- Audit who performed operations, when, and for which application/profile without recording secret contents.
- Keep keys and keystores outside Git; grant least-privilege permissions to the Config Server process.

If remote encrypt/decrypt APIs are unnecessary, consider not exposing them over general-access networks. Never rely on obscure URLs as a security measure.

## 15. Diagnostic matrix

| Observation | Next check | Possible conclusion |
|---|---|---|
| Config Server response has `invalid.db.password` | Check ciphertext, key, alias, and server decrypt logs | Server failed to decrypt that property in that source |
| `/decrypt` also fails with exact ciphertext | Check key type, key version, alias, and format | Ciphertext is incompatible with active key/encryptor or corrupted |
| `/decrypt` succeeds but Environment has `invalid.*` | Check replicas, labels, profiles, property sources, and locator | Environment request may be hitting a different config/replica |
| Environment lacks `invalid.*` yet app still uses old secret | Check property source precedence, fallbacks, and client refresh | Client may be reading from another source or hasn't refreshed |
| Environment contains ciphertext string under original key | Check `prefix-invalid-properties`, `encrypt.enabled`, and client-side mode | Distinguish intentional ciphertext-passthrough mode from masked decrypt failures |
| Only production fails, staging succeeds | Compare profile/label, key injection, and keystore alias in production | Production has a different key configuration or source |
| One replica fails, another succeeds | Compare secret versions, mounts, aliases, and runtime config | Config Server replicas are inconsistent |

## 16. Pre-closure incident checklist

- [ ] Identified exact application, profile, label, and property source.
- [ ] Checked responses for `invalid.*` without printing sensitive plaintext/ciphertext.
- [ ] Verified `{cipher}` prefix and YAML/properties syntax.
- [ ] Verified symmetric key or keystore/private key is present and the right version.
- [ ] Checked that the alias in ciphertext matches the alias in the keystore.
- [ ] Verified all Config Server replicas use the same required key set.
- [ ] Used `/decrypt` in a secure administrative environment if ciphertext verification was needed.
- [ ] Removed weak fallbacks or added validation so missing secrets cannot be ignored.
- [ ] Re-encrypted with the right key and updated Git via pull request.
- [ ] Tested in staging and confirmed no `invalid.*` remains before production rollout.
- [ ] Secured endpoints, logs, secret manager, and temporary files containing plaintext.
- [ ] If rotating due to key exposure, evaluated rotating underlying credentials too.

## 17. Learning outcomes after this lesson

After this lesson, you should be able to:

- Explain why Config Server creates `invalid.<property>` when decryption fails.
- Distinguish corrupted ciphertext, missing/wrong symmetric keys, keystore/private key errors, and missing aliases.
- Verify proper `{cipher}` syntax in YAML and properties files.
- Use `/decrypt` and `/encrypt` safely to verify or regenerate ciphertext.
- Recognize fallback risks when a property is removed from a failing source.
- Distinguish `prefix-invalid-properties` from client-side decryption mode.
- Recover ciphertext and keys under a controlled procedure.
- Plan key rotation and verify all Config Server replicas.

**Self-check:** Config Server returns `invalid.spring.datasource.password` in the production profile, while `application.yml` contains a default password. Outline the steps to inspect the ciphertext and symmetric key/keystore alias, explain which value the client might receive, how to use `/decrypt` safely, and how to release a fix without letting a weak fallback be used silently.

## References

- [Spring Cloud Config — Encryption and Decryption](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html)
- [Spring Cloud Config — Key Management](https://docs.spring.io/spring-cloud-config/reference/server/key-management.html)
- [Spring Cloud Config — Using Multiple Keys and Key Rotation](https://docs.spring.io/spring-cloud-config/reference/server/using-multiple-keys-and-key-rotation.html)
- [Spring Cloud Config — Serving Encrypted Properties](https://docs.spring.io/spring-cloud-config/reference/server/serving-encrypted-properties.html)
