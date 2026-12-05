# Using /encrypt and /decrypt with Properly Formatted Payloads

Spring Cloud Config Server provides two HTTP endpoints to encrypt and decrypt a configuration value: <code>POST /encrypt</code> and <code>POST /decrypt</code>. Operators use <code>/encrypt</code> to turn plaintext into ciphertext before storing it in a repository; when the Config Server reads a property prefixed with <code>{cipher}</code>, the server uses the corresponding key to decrypt it before delivering the configuration to the client.

A common pitfall is the request format. These two endpoints accept the **payload to process directly in the request body**. Send a plain text string with the proper encoding—do not wrap it in a JSON object or a form field like <code>value=...</code>. For data containing spaces, plus signs, percent signs, ampersands, or Unicode characters, how you pass the body and handle quoting directly affects the data that gets encrypted.

This lesson explains how to configure the encryption key, send plaintext and ciphertext properly, read the response, store values in <code>{cipher}</code> form, understand the decryption flow when Config Server returns an Environment, and troubleshoot errors without leaking secrets.

After this lesson, you will be able to:

- Distinguish plaintext, ciphertext, and the <code>{cipher}</code> marker.
- Call <code>POST /encrypt</code> and <code>POST /decrypt</code> with a raw request body.
- Choose the appropriate <code>Content-Type</code> and data transmission method.
- Preserve special characters, UTF-8 encoding, and ciphertext bytes.
- Configure a symmetric key or keystore for Config Server.
- Store ciphertext in Git and understand when Config Server decrypts it.
- Protect endpoints, keys, and diagnostic output.
- Diagnose formatting errors, wrong keys, and incompatible ciphertext.

## 1. Both endpoints process content in the request body

Spring Cloud Config Server provides two endpoints:

| Endpoint | Method | Payload sent | Output |
|---|---|---|---|
| <code>/encrypt</code> | POST | Plaintext to encrypt | Ciphertext |
| <code>/decrypt</code> | POST | Ciphertext to decrypt | Plaintext |

Both endpoints receive data in the body. Conceptual example:

~~~http
POST /encrypt
Content-Type: text/plain

my-database-password
~~~

The server returns a ciphertext string. To decrypt, send that exact ciphertext in the body of a POST request to <code>/decrypt</code>.

Do not treat these endpoints like a REST API accepting JSON such as:

~~~json
{
  "value": "my-database-password"
}
~~~

If you send a JSON object, the server may encrypt the entire JSON string or reject the request depending on the version and message converters. That is not the simple configuration value format the endpoint is designed to handle.

Similarly, do not send a form field such as:

~~~text
value=my-database-password
~~~

The body must contain only the exact value to encrypt, without adding a field name.

## 2. Configuring a key for Config Server

Before calling the endpoints, Config Server must have an encryption mechanism configured. Two common options are a symmetric key and an asymmetric keystore.

### Symmetric key

With a symmetric key, the same secret key is used for both encryption and decryption. Illustrative configuration:

~~~yaml
encrypt:
  key: ${CONFIG_ENCRYPT_KEY}
~~~

The Config Server process receives the <code>CONFIG_ENCRYPT_KEY</code> environment variable from a secret manager or deployment platform. Do not commit the real key to Git, do not place the key in the configuration repository that Config Server itself reads, and do not write the key to logs.

The advantage of a symmetric key is simple configuration. The drawback is that the decrypting component must have access to the same secret key. If the key is compromised, anyone with both the ciphertext and the key can decrypt the data.

### Asymmetric keystore

With an asymmetric model, Config Server uses a key pair stored in a keystore. Illustrative configuration:

~~~yaml
encrypt:
  key-store:
    location: classpath:/config-server.jks
    password: ${CONFIG_KEYSTORE_PASSWORD}
    alias: config-server-key
    secret: ${CONFIG_KEYSTORE_KEY_PASSWORD}
~~~

Password values are provided from a secure environment. Paths, aliases, and property names should be verified against the specific Spring Cloud Config version in use.

A keystore helps separate public key distribution from private key protection. However, the private key and keystore password must still be strictly protected. If the private key is lost or rotated without retaining the ability to decrypt old ciphertext, stored values may become unreadable.

### Which mechanism to choose?

| Criterion | Symmetric key | Asymmetric keystore |
|---|---|---|
| Initial setup | Simple | Requires keystore/key pair management |
| Secrets to protect | One key used for both encryption and decryption | Private key and keystore passwords |
| Public key distribution | No separate public key | Public key can be distributed to encrypting parties |
| Lifecycle management | Must control shared key rotation | Can structure key pair and certificate lifecycle |
| Best suited for | Simple environments with few components | Systems needing separation of encrypt and decrypt permissions |

Whichever option you choose, record the key version and recovery procedure. Do not rotate keys arbitrarily while the repository still holds ciphertext encrypted with the old key.

## 3. Sending plaintext to /encrypt in the right format

The clearest way is to send a raw text body and declare <code>Content-Type: text/plain</code>:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "my-database-password" \
  https://config.internal/encrypt
~~~

In this example:

- The HTTP method is POST.
- The body contains the exact plaintext string.
- <code>Content-Type</code> indicates that the payload is plain text.
- <code>--data-binary</code> transmits the content without applying URL-encoding like <code>--data-urlencode</code> does.

The server returns ciphertext in the response body. Actual ciphertext depends on the algorithm, key, and library version. Do not modify, truncate, concatenate, or replace characters in the returned string.

### Why use a raw body?

Suppose the plaintext is:

~~~text
p@ss word+blue&green=42
~~~

If the data is sent as form URL-encoded, characters like <code>+</code>, <code>&</code>, and <code>=</code> can be interpreted according to form rules. If client and server do not decode forms identically, the encrypted plaintext may differ from the original string.

Using a raw body with <code>text/plain</code> makes it explicit that the entire body is the data to encrypt.

### Do not wrap the value in JSON

Do not use:

~~~bash
curl --request POST \
  --header "Content-Type: application/json" \
  --data '{"value":"my-database-password"}' \
  https://config.internal/encrypt
~~~

The request above sends a JSON object. The endpoint accepts a string body and does not automatically interpret a <code>value</code> field as the plaintext to encrypt. If the server accepts the body, it may encrypt the literal JSON rather than just the password.

### Do not send multipart or form fields

Do not use:

~~~bash
curl --request POST \
  --form "value=my-database-password" \
  https://config.internal/encrypt
~~~

A multipart form sends a multi-part structure with field names and metadata. This is not a raw text body.

## 4. Handling special characters and UTF-8 data

Formatting errors often surface only when plaintext contains special characters. For example:

~~~text
P@ss word + blue & green = 42
Test password: UTF-8 accented characters (café, naïve)
token%with?reserved#characters
~~~

Key principles:

- Use appropriate shell quoting to preserve whitespace and characters.
- Do not use <code>--data-urlencode</code> if the goal is to send the literal plaintext.
- Use UTF-8 consistently between where the data is created and where the request is sent.
- Do not perform custom Unicode normalization or change newlines before encryption.
- If using a file, ensure the file does not have an unintended trailing newline.
- Do not copy ciphertext through tools that alter plus signs, slashes, or special characters.

For plaintext stored in a UTF-8 file, you can use:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "@plaintext.txt" \
  https://config.internal/encrypt
~~~

The <code>@</code> prefix before the filename tells curl to read the file's contents as the request body. Verify that the file contains the exact bytes to encrypt; a trailing newline in the file becomes part of the plaintext.

For real secrets, avoid command-line literals because shell history or process inspection can record or expose the value. Prefer temporary files with restricted permissions, secure secret inputs, or approved internal tooling; remove temporary files according to procedure after use.

## 5. Reading the response from /encrypt

Example request:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "my-database-password" \
  https://config.internal/encrypt
~~~

The response body may be a ciphertext string, illustrative example:

~~~text
AQB3c2FtcGxlLWVuY3J5cHRlZC1ieXRlcw==
~~~

The string above is a format example only, not usable ciphertext in a live system. Real ciphertext depends on the configured key and algorithm.

When storing it in the repository, prepend the <code>{cipher}</code> marker before the ciphertext so Config Server recognizes an encrypted value:

~~~yaml
spring:
  datasource:
    password: "{cipher}AQB3c2FtcGxlLWVuY3J5cHRlZC1ieXRlcw=="
~~~

The <code>{cipher}</code> marker is an identification prefix in configuration. It is not necessarily part of the ciphertext returned by the endpoint. Therefore:

- The response from <code>/encrypt</code> is the ciphertext.
- The value stored in YAML/Properties has the form <code>{cipher}</code> + ciphertext.
- When sending ciphertext to <code>/decrypt</code>, normally send the bare ciphertext without adding the <code>{cipher}</code> marker.

Wrapping the YAML value in quotes keeps the string unambiguous, especially when ciphertext contains characters with special meaning in YAML.

## 6. Sending ciphertext to /decrypt in the right format

To decrypt, send the exact ciphertext received from <code>/encrypt</code> in a raw body:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "AQB3c2FtcGxlLWVuY3J5cHRlZC1ieXRlcw==" \
  https://config.internal/decrypt
~~~

The response body is the original plaintext if:

- The ciphertext has not been altered.
- Config Server is using the matching key or corresponding private key.
- The algorithm and format are compatible.
- The request body contains the exact ciphertext without extra quotes or markers not expected by the endpoint.

### Decrypting from a file

If ciphertext is stored in a file:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "@ciphertext.txt" \
  https://config.internal/decrypt
~~~

The file should contain only the ciphertext. Do not include the <code>{cipher}</code> prefix when calling the decryption endpoint directly, and avoid a trailing newline in the file if that newline does not belong to the ciphertext.

### Testing the encrypt/decrypt round-trip

A safe test using a dummy value:

1. Choose a test string that is not a production secret.
2. Send the string to <code>/encrypt</code> using a raw body.
3. Save the ciphertext response into a variable or temporary file.
4. Send the ciphertext to <code>/decrypt</code> using a raw body.
5. Compare the returned plaintext against the original string with matching encoding.
6. Delete temporary test data and do not log real secrets.

The expected outcome is that the decrypted plaintext matches the original plaintext exactly. Do not compare ciphertexts between two encryptions if the algorithm uses a random salt/IV; the same plaintext can produce different ciphertexts.

## 7. When does Config Server decrypt {cipher} properties?

Once the ciphertext is stored in the repository:

~~~yaml
spring:
  datasource:
    username: orders_app
    password: "{cipher}AQB3c2FtcGxlLWVuY3J5cHRlZC1ieXRlcw=="
~~~

Config Server reads the repository and processes properties carrying the <code>{cipher}</code> marker using the configured decryption mechanism. When a client requests the Environment, the server decrypts the value before returning the configuration per Config Server's default behavior.

Overall flow:

~~~mermaid
flowchart TD
    A["Plaintext secret"] --> B["POST /encrypt"]
    B --> C["Ciphertext"]
    C --> D["Add {cipher} marker"]
    D --> E["Store in config repository"]
    E --> F["Config Server reads property source"]
    F --> G["Decrypt with key/private key"]
    G --> H["Return Environment to Config Client"]
    H --> I["Application binds property"]
~~~

Config Clients normally do not need to know the Config Server's encryption key when the server performs decryption before returning the Environment. Therefore, the decryption key must be protected on the Config Server.

If the system is configured not to decrypt server-side or uses a different encryption workflow, the returned behavior may differ. Verify the server version and configuration rather than assuming the client decrypts the marker itself.

### Decrypted values are no longer encrypted when sent to the client

Encrypting ciphertext in Git protects stored values when someone with read-only repository access lacks the decryption key. Once Config Server decrypts and returns the value to the client, plaintext travels over the network and resides in application memory.

Therefore, you still need:

- HTTPS between Config Server and Config Client.
- Authentication and authorization for configuration endpoints.
- Read permissions scoped by application/profile.
- No logging of Environment or secrets.
- Protection for heap dumps, diagnostic endpoints, and process memory.
- A secret manager when dedicated policies, auditing, and rotation are needed.

Encrypting configuration in Git does not replace TLS or secret management.

## 8. Endpoint configuration and authentication

The <code>/encrypt</code> and <code>/decrypt</code> endpoints can create or expose confidential data. They should not be left publicly exposed.

Deployment principles:

1. Expose endpoints only over an internal administrative network or secure gateway.
2. Require strong authentication for operators permitted to encrypt/decrypt.
3. Separate authorization for encrypt and decrypt operations if the architecture supports it.
4. Use HTTPS and verify certificates.
5. Rate-limit or audit requests if endpoints are used by automation.
6. Never log request bodies, response bodies, or encryption keys.
7. Restrict shell access, process environment access, and keystore file access on Config Server hosts.

The <code>/encrypt</code> endpoint typically requires permission to use the key to generate ciphertext. The <code>/decrypt</code> endpoint is even more sensitive because it returns plaintext; grant it only to operations teams that truly need it. An exposed decrypt endpoint turns Config Server into a secret-extraction oracle.

If the application uses Spring Security, inspect existing rules to ensure these POST endpoints are not inadvertently left open to anonymous access. Do not rely solely on the fact that an endpoint is not listed in public documentation.

## 9. Common errors caused by malformed payloads

| Symptom | Possible cause | How to check |
|---|---|---|
| Server encrypts the entire JSON string | Request sent a JSON object instead of raw text | Inspect <code>Content-Type</code> and actual body |
| Decrypted plaintext differs from original string | Shell altered characters, encoding, or newlines | Use a UTF-8 file and <code>--data-binary</code> |
| Data containing <code>+</code> or <code>&</code> is corrupted | Sent as form URL-encoded or improper shell quoting | Send a raw body with <code>text/plain</code> |
| Endpoint reports parse/decrypt error | Body contains <code>{cipher}</code> marker, quotes, or extra fields | Send bare ciphertext |
| Encrypt returns an error | Config Server lacks a key/keystore or key is misconfigured | Check <code>encrypt</code> config and masked startup logs |
| Decrypt reports padding or bad ciphertext error | Ciphertext was truncated, altered, or created with another key | Re-obtain exact ciphertext and verify key version |
| Config Server does not decrypt property | Missing marker, wrong prefix, or missing matching key | Check property value and backend key |
| Client receives an error value | Server failed to decrypt or property source has issues | Inspect server response and <code>invalid.*</code> if generated |
| HTTP 401/403 | Missing authentication or insufficient permissions | Check security policy |
| HTTP 404 | Endpoint absent in server build or wrong base path | Check version and route |
| HTTP 5xx | Unreadable keystore, algorithm, or provider error | Check server logs without sensitive data |

When decryption fails, some Config Server versions remove the original value from the property source and add a property prefixed with <code>invalid.</code>, such as <code>invalid.spring.datasource.password</code>, to signal the decryption failure. Exact behavior and details depend on the version; inspect the Environment response without exposing ciphertext or secrets.

## 10. Key operations and ciphertext updates

Ciphertext depends on the encryption key. When a key is changed, old ciphertext may no longer decrypt with the new key.

A key-change procedure should include:

1. Identify the current key version and the properties encrypted with that key.
2. Back up or ensure recoverability of the old keystore/key per security policy.
3. Generate a new key and provision it to the appropriate encryption/decryption environments.
4. Re-encrypt values with the new key according to plan.
5. Test decryption with Config Server in a staging environment.
6. Release the updated repository and confirm clients receive the required values.
7. Revoke the old key only after confirming no ciphertext still requires it for decryption.

Do not store the key version or key material alongside ciphertext in a way that undermines protection. Non-sensitive key version metadata may be recorded for auditing and migration.

If a key is compromised, handle it as a security incident: revoke or replace the key, assess which ciphertexts were accessed, rotate the underlying secrets, and review audit logs. Re-encrypting ciphertext alone is insufficient if plaintext passwords or tokens were exposed elsewhere.

## 11. Complete example with database configuration

Suppose Config Server is deployed with an encryption key environment variable:

~~~yaml
encrypt:
  key: ${CONFIG_ENCRYPT_KEY}
~~~

The operator has a test plaintext:

~~~text
orders-db-password-test
~~~

Send the request:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "orders-db-password-test" \
  https://config.internal/encrypt
~~~

Assume the response is the illustrative ciphertext:

~~~text
AQB...ciphertext...
~~~

Store it in <code>orders-service-prod.yml</code>:

~~~yaml
spring:
  datasource:
    username: orders_app
    password: "{cipher}AQB...ciphertext..."
~~~

After committing and having Config Server read the corresponding label, the client requests:

~~~http
GET /orders-service/prod/release-2026.11
~~~

Config Server decrypts the password property before returning the Environment. The Config Client binds the value into its datasource configuration. No plaintext password needs to be placed in Git.

To test the ciphertext individually, send the bare ciphertext to:

~~~bash
curl --request POST \
  --header "Content-Type: text/plain; charset=UTF-8" \
  --data-binary "AQB...ciphertext..." \
  https://config.internal/decrypt
~~~

The decrypted result must match the test plaintext. For production secrets, verify only in a protected environment and never place plaintext responses into terminal logs or shared tickets.

## 12. Checklist before using /encrypt and /decrypt

- [ ] Config Server has a valid symmetric key or keystore.
- [ ] The key is supplied from a secret manager or secure environment, not committed to Git.
- [ ] Requests use POST with a raw body containing the exact value to process.
- [ ] <code>Content-Type: text/plain</code> and an agreed encoding are used.
- [ ] No JSON objects, multipart payloads, or form fields are sent.
- [ ] <code>--data-binary</code> is used when bytes and characters must be preserved.
- [ ] Spaces, plus signs, percent signs, Unicode, and newlines have been verified.
- [ ] Ciphertext is kept intact; the <code>{cipher}</code> marker is added only when storing the property in the repository.
- [ ] Decrypt requests send bare ciphertext without accidentally including markers or extra fields.
- [ ] Config Server can decrypt using the same key used for encryption.
- [ ] Encrypt/decrypt endpoints are protected with HTTPS, authentication, and authorization.
- [ ] Plaintext, sensitive ciphertext, keys, or decryption responses are never logged.
- [ ] A key versioning, backup, and rotation plan is in place.
- [ ] The encrypt/decrypt round-trip has been tested with dummy data before using real secrets.

<code>/encrypt</code> and <code>/decrypt</code> operate directly on the string in the request body. Send exact raw text, preserve encoding and ciphertext, configure keys securely, and prepend the <code>{cipher}</code> marker when storing values in the repository. When Config Server decrypts to return an Environment, plaintext must still be protected in transit and inside the application runtime.
