# Representing Bytes, Strings, and Base64 by Endpoint

## Lesson Objectives

When a Java application communicates with HashiCorp Vault through **Spring Vault**, a value can pass through several representations: **bytes** in memory, a **string** in a charset such as UTF-8, **Base64** to carry bytes inside JSON, or **PEM** to transport certificates. Even with the same Java `String` type, the meaning of the data varies by endpoint: Transit's `plaintext` is a Base64 string, Transit's `ciphertext` is a Vault-defined opaque string, and PKI's `certificate` is typically PEM text.

Confusing these representations causes real bugs: double-encoding data, signing the wrong bytes, decoding with the host's default charset, trying to Base64-decode Transit ciphertext, or leaking private keys into logs.

This lesson belongs to the **Data Mapping** chapter of the **SPRING_VAULT** module, focusing on how Java uses `VaultTemplate`/`VaultOperations` to exchange data with Vault endpoints. After completing it, you will be able to:

1. Distinguish raw bytes, Unicode strings, UTF-8 byte representations, Base64 strings, and ciphertext.
2. Choose the right encoding/decoding approach per the contract of **KV**, **Transit**, **PKI**, and selected system endpoints.
3. Use `StandardCharsets.UTF_8`, Java's `Base64`, and input validation without relying on the machine's default charset.
4. Read `VaultResponse`/`Map<String, Object>` with type checks instead of mistakenly casting `String` to `byte[]`.
5. Understand why PEM embeds Base64 yet you should not Base64-decode the entire certificate text.
6. Design round-trip tests, invalid Unicode/binary test cases, integration tests, and rules that keep secrets out of logs.

> **Context:** The application is already configured to connect to Vault and authenticate appropriately for its workload under a Vault policy. Code examples use dummy data. Spring Vault also covers topics such as KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, observability, and integration testing; this lesson explains **data representation** across those flows. Base64 encoding does not replace TLS, policies, or secrets management.

## 1. Four Concepts That Must Stay Separate

Suppose you need to protect the message `"hello"`. In Java, strings, bytes, and Base64 are distinct things:

```text
Java String:                 "hello"
        │ getBytes(UTF_8)
        ▼
UTF-8 Bytes:                 68 65 6c 6c 6f (hex)
        │ Base64 encode
        ▼
Base64 Text:                 "aGVsbG8="
        │ put into JSON (per endpoint contract)
        ▼
JSON string:                 {"plaintext": "aGVsbG8="}
        │ Vault Transit encrypt
        ▼
Vault Ciphertext:            "vault:v1:..." (format illustration, not a real value)
```

The string `"aGVsbG8="` can be reversed back to the bytes `hello` without any key. By contrast, Transit ciphertext requires a Vault key and decryption permissions.

| Concept | Nature | Example | Inherently Secure? |
|---|---|---|---|
| `byte[]` | Binary byte sequence | `[0x68, 0x65, 0x6C, 0x6C, 0x6F]` | No |
| `String` | Sequence of characters in Java | `"hello"`, `"Xin chào"` | No |
| UTF-8 | Character-to-byte encoding rule | `"hello" → 68 65 6c 6c 6f` | No |
| Base64 | Rule representing bytes as ASCII characters | `68 65 6c 6c 6f → aGVsbG8=` | No |
| Cryptographic encryption | Transformation requiring a key and algorithm | Vault Transit ciphertext | Protects confidentiality by cryptographic design |
| PEM | Text with header/footer, typically wrapping Base64 of DER | `-----BEGIN CERTIFICATE-----` | Not inherently confidential |

**Base64 is not encryption.** Do not Base64-encode a password and treat it as protected; anyone who reads the Base64 value can decode the original bytes.

### 1.1. A `String` Type Does Not Tell You the Content Is Plain Text

An API can return a `String` containing:

- Normal UTF-8 text: hostname, username, role name.
- Base64 of bytes: `plaintext` returned by Transit decrypt.
- Opaque ciphertext: `"vault:vN:..."`.
- PEM with BEGIN/END lines and Base64 characters in between.
- Tokens or lease IDs treated as opaque strings—never Base64-decode them speculatively.

**The right rule is to read the documentation for each endpoint and field**, rather than inferring transformations from the Java `String` type alone.

### 1.2. JSON Has Strings, Not a Native Byte Array Type

JSON defines string, number, boolean, null, object, and array; it has no `binary` primitive. To transport bytes in JSON, APIs typically choose a **string** encoding such as Base64 or hex. Some mappers can auto-serialize `byte[]` to Base64, but that is converter behavior rather than a universal contract across every Vault endpoint.

## 2. Quick Endpoint Reference Table

| Endpoint / API Group | Common Field | Wire Representation | How Java Interprets It |
|---|---|---|---|
| KV v2 `secret/data/:path` | `data.data.api_key` | Normal JSON string | `String`; do not auto-decode Base64 |
| KV v2 storing binary by app convention | `data.data.blob_base64` | Base64 JSON string **defined by the writer** | `String → Base64.getDecoder() → byte[]` |
| Transit `transit/encrypt/:key` | Request `plaintext` | **Base64 of plaintext bytes** | UTF-8 encode (if text), then Base64 encode |
| Transit `transit/encrypt/:key` | Response `ciphertext` | Vault ciphertext string, typically prefixed `vault:v...` | Keep as `String`; do not Base64-decode the whole string |
| Transit `transit/decrypt/:key` | Request `ciphertext` | Vault ciphertext string | Send back the exact string returned by encrypt |
| Transit `transit/decrypt/:key` | Response `plaintext` | **Base64 of plaintext bytes** | Base64-decode to bytes; build a `String` only if known to be text |
| Transit with derived keys | Field `context` | Base64 of context bytes | Encode the exact context bytes; requirement depends on key config |
| PKI `pki/issue/:role` | `certificate`, `issuing_ca` | Typically PEM text | Keep PEM String or parse with X.509 APIs |
| PKI issuing a private key | `private_key` (when endpoint generates/returns key) | Key text, typically PEM | Handle as highly sensitive data; never log |
| PKI response chain | `ca_chain` | JSON array of PEM certificates | `List<?>`, check each element is `String` |
| System `sys/tools/random` | `random_bytes` | String per requested `format`, e.g., Base64 or hex | Decode according to the requested format |
| Auth/Token | `client_token`, `lease_id` | Opaque string | Keep intact; never assume Base64 |

The paths above are examples using default/common mounts. Transit, PKI, or KV mounts may be named differently; Vault policies must permit the exact operation and actual path.

**Key takeaway:** `plaintext` does not share the same representation at every step, and `ciphertext` is not Base64-encoded plaintext. Follow each endpoint's field contract.

## 3. Converting Between `String` and `byte[]` Using UTF-8 in Java

When plaintext is text, explicitly pick a charset to turn characters into bytes. Always specify `UTF-8` rather than calling no-arg `getBytes()` or `new String(bytes)` without a charset:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String message = "Xin chào Vault!";
byte[] utf8Bytes = message.getBytes(StandardCharsets.UTF_8);

String roundTrip = new String(
        utf8Bytes,
        StandardCharsets.UTF_8);

System.out.println(message.equals(roundTrip)); // true

// Zero out this byte copy only after it is no longer needed.
Arrays.fill(utf8Bytes, (byte) 0);
```

With non-ASCII characters such as `"à"`, a single character can occupy multiple UTF-8 bytes. Consequently, `String.length()` does not equal the byte count received by an endpoint. When enforcing an `N bytes` limit, measure the length after UTF-8 encoding rather than counting Java characters.

### 3.1. Non-Text Bytes Should Not Be Forced into a String

A DER file, binary key, random bytes, or decrypted Transit output may contain bytes that are not valid UTF-8. If you write:

```java
String maybeText = new String(
        binaryPayload,
        StandardCharsets.UTF_8);
```

Java may replace invalid UTF-8 sequences with replacement characters. Converting back from that `String` can **fail** to recover the original bytes. Never take arbitrary bytes and "turn them into a String for convenience".

When the contract strictly requires *valid UTF-8 text*, use a reporting decoder:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

    return StandardCharsets.UTF_8
            .newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

If `decodeUtf8Strict(...)` fails, the input is rejected as non-UTF-8 text under this contract. Do not substitute the host's default charset or `ISO-8859-1` to work around errors unless the endpoint explicitly specifies that encoding.

### 3.2. Secret Strings Persist in Memory

Java `String`s are immutable; an application cannot reliably wipe their contents on demand. A `byte[]` can be overwritten with `Arrays.fill` after use, though even then there is no guarantee every internal library or heap copy was cleared. Therefore:

- Keep plaintext in memory for as short a time as possible and avoid unnecessary copies.
- Never place secret Strings or bytes into logs, exception messages, or traces.
- Avoid auto-generated `toString()` methods on DTOs/records containing passwords or API keys.
- Prefer bytes over Strings whenever the API and processing logic allow; Base64 JSON still produces a text representation at the wire boundary.

## 4. Standard Java `Base64`: Encoding and Decoding

Java provides `java.util.Base64`. For Vault Transit, representing `plaintext` as standard Base64 should use Java's **basic Base64**:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

String input = "hello";
byte[] source = input.getBytes(StandardCharsets.UTF_8);

String encoded = Base64.getEncoder().encodeToString(source);
System.out.println(encoded); // "aGVsbG8="

byte[] decoded = Base64.getDecoder().decode(encoded);
String restored = new String(decoded, StandardCharsets.UTF_8);
System.out.println(restored.equals(input)); // true
```

`Base64.getEncoder()` uses the basic Base64 alphabet; `getDecoder()` is its matching decoder. `encodeToString` yields a valid ASCII string suitable for JSON fields expected by the endpoint.

### 4.1. Basic, URL-Safe, and MIME Base64 Differ

| Java Variant | API | When Appropriate |
|---|---|---|
| Basic | `Base64.getEncoder()/getDecoder()` | JSON fields requiring standard Base64, such as Transit `plaintext` |
| URL-safe | `Base64.getUrlEncoder()/getUrlDecoder()` | When a specific API mandates Base64URL, using `-` and `_` |
| MIME | `Base64.getMimeEncoder()/getMimeDecoder()` | MIME-formatted data that may include line breaks |

Do not swap basic for URL-safe or MIME "to look nicer in URLs": the same bytes yield different characters (`+`, `/`, `-`, `_`). Vault Transit requires standard Base64 for payloads, not arbitrary Base64URL. If an endpoint documents a custom format, match the exact documented format on both requests and responses.

**Padding:** Standard Base64 typically ends with `=` padding to a multiple of four characters, such as `"aGVsbG8="`. Some decoders accept unpadded inputs; if a protocol requires canonical padding, validate the encoded form explicitly rather than checking only that it decodes.

### 4.2. Base64 Expands Data Size

For `n` bytes, a padded Base64 string is typically `4 × ceil(n / 3)` characters long. For example:

- 3 bytes → 4 Base64 characters.
- 5 bytes (`"hello"`) → 8 characters.
- 1,024 bytes → 1,368 characters.

Base64 length is roughly one-third larger than the raw data before accounting for JSON overhead. When storing or transferring large binary blobs, consider request size limits, application limits, and appropriate storage solutions; Vault KV is not a bulk file store.

### 4.3. Do Not Echo Base64 Data on Errors

`Base64.getDecoder().decode(...)` throws `IllegalArgumentException` on malformed input. For secrets, never include the input string in error messages:

```java
import java.util.Arrays;
import java.util.Base64;

static byte[] decodeRequiredBase64(
        Object value, String field, int maxBytes) {

    if (!(value instanceof String encoded) || encoded.isBlank()) {
        throw new IllegalArgumentException(
                field + " must be a non-empty Base64 string");
    }
    if (maxBytes <= 0) {
        throw new IllegalArgumentException("Invalid byte limit");
    }

    // Early bound check to avoid allocating excessive memory for oversized input.
    if (encoded.length() > 4L * ((maxBytes + 2L) / 3L) + 4L) {
        throw new IllegalArgumentException(
                field + " exceeds size limit");
    }

    byte[] decoded;
    try {
        decoded = Base64.getDecoder().decode(encoded);
    } catch (IllegalArgumentException invalidBase64) {
        throw new IllegalArgumentException(
                field + " is not valid Base64");
    }

    if (decoded.length > maxBytes) {
        Arrays.fill(decoded, (byte) 0);
        throw new IllegalArgumentException(
                field + " exceeds decoded size limit");
    }
    return decoded;
}
```

This helper demonstrates size bounds and safe error messages; `maxBytes` should come from your system's contract and resource limits. It performs neither encryption nor authenticity verification. If canonical Base64 is required, re-encode with the corresponding encoder per your policy.

## 5. KV v2: JSON Values Are Not Automatically Base64

KV v2 stores a JSON object; a secret can hold strings, numbers, booleans, nested objects, and arrays. For example:

```json
{
  "data": {
    "api_token": "<secret-value>",
    "enabled": true,
    "retry_count": 3,
    "endpoint": "https://internal.example"
  }
}
```

This illustrates the **request body** when writing to KV v2 via the HTTP endpoint `secret/data/services/billing`. The `api_token` and `endpoint` fields are **plain text**. Transporting JSON over HTTPS does not mean individual fields are Base64-encoded.

### 5.1. Reading KV Data with Spring Vault

```java
import java.util.Map;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponse response = kv.get("services/billing");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Billing secret not found");
}

Map<String, Object> data = response.getRequiredData();
Object tokenValue = data.get("api_token");
if (!(tokenValue instanceof String token) || token.isBlank()) {
    throw new IllegalArgumentException("Invalid api_token");
}

// Use token only in components that actually need it; do not log token or data.
```

With the high-level KV API, `getData()` in this example points directly to the **business data**; when reading the raw endpoint via `vaultOperations.read("secret/data/services/billing")`, the KV v2 response wraps `data` and `metadata` inside an outer `data` object. Never confuse JSON wrapper layers with per-field Base64 rules.

**Never Base64-decode `api_token` on a hunch.** Tokens must be handled according to the issuing system's contract. A string containing valid Base64 characters does not prove it was intentionally Base64-encoded.

### 5.2. When Storing Binary Data in KV

Suppose an application decides to store a small binary blob as Base64. That is an **application-defined contract**, not an automatic property of every KV field:

```json
{
  "blob_base64": "AAECAwQ=",
  "content_type": "application/octet-stream",
  "encoding": "base64"
}
```

`"AAECAwQ="` is Base64 for the five bytes `00 01 02 03 04`, not a ciphertext. Decoding rule:

```java
Map<String, Object> data = response.getRequiredData();

if (!"base64".equals(data.get("encoding"))) {
    throw new IllegalArgumentException("Unsupported encoding");
}

byte[] blob = decodeRequiredBase64(
        data.get("blob_base64"),
        "blob_base64",
        64 * 1024);

try {
    // Pass bytes to an authorized binary consumer.
    // Do not force blob into a String without a charset contract.
} finally {
    java.util.Arrays.fill(blob, (byte) 0);
}
```

The snippets reuse the `response` variable name to illustrate the reading pattern; in real applications, read from the **path containing the blob**, not `services/billing` if its schema lacks `blob_base64`. Each path requires its own explicit schema and size limits.

If a DTO declares a `byte[]` property, some JSON converters (such as Jackson in many default setups) map a Base64 string to a byte array automatically. However, that behavior **depends on the configured converter**—it does not turn every `String` in KV into a `byte[]` and does not replace encoding or size validation.

## 6. Transit Encrypt: Request `plaintext` Is Base64, Response `ciphertext` Is Opaque

The Transit secrets engine lets applications ask Vault to encrypt data using Vault-managed keys instead of downloading encryption keys to the application. For the HTTP endpoint:

```text
POST /v1/transit/encrypt/:name
```

The `plaintext` field in the request is **Base64 of the plaintext bytes**. For example, encrypting the five bytes `hello`:

```json
{
  "plaintext": "aGVsbG8="
}
```

Abbreviated response:

```json
{
  "data": {
    "ciphertext": "vault:v1:..."
  }
}
```

`vault:v1:...` only illustrates the **Vault-generated ciphertext** format, not a real decryptable ciphertext. The `v1` prefix inside the ciphertext denotes Transit's key/format version—**not** a KV v2 storage version and **not** a JSON schema version.

### 6.1. Step-by-Step Flow

```text
Java Application
    │
    ├─ String content (if genuinely text)
    │      └─ getBytes(UTF_8)
    │              ▼
    │           byte[]
    │              └─ Base64.getEncoder().encodeToString(...)
    │                      ▼
    └──── request {"plaintext":"...base64..."}
                             │
                             ▼
                    Vault Transit encrypt
                             │
                             ▼
                    {"ciphertext":"vault:vN:..."}
                             │
                             ▼
                       Opaque String
```

Never run `Base64.getDecoder().decode(ciphertext)`. To decrypt, send **that exact string** to the Transit decrypt endpoint with the right key and context (if applicable).

### 6.2. Java Example Calling Transit via `VaultOperations.write(...)`

This snippet calls the HTTP endpoint through `VaultOperations` to make Transit's JSON contract explicit. Assume Transit is mounted at `transit`, key `orders-key` exists, and the workload has encrypt permission:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

static String encryptText(
        VaultOperations vault,
        String text) {

    byte[] clearBytes = text.getBytes(StandardCharsets.UTF_8);
    String plaintextBase64 =
            Base64.getEncoder().encodeToString(clearBytes);

    VaultResponse response = vault.write(
            "transit/encrypt/orders-key",
            Map.of("plaintext", plaintextBase64));

    return requireStringData(response, "ciphertext");
}

static String requireStringData(
        VaultResponse response, String field) {
    if (response == null || response.getData() == null) {
        throw new IllegalStateException("Vault returned no data");
    }
    Object value = response.getRequiredData().get(field);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalStateException(
                "Vault did not return a valid " + field + " field");
    }
    return text;
}
```

This example is educational; if `text` contains a secret, creating `String` and Base64 copies can leave artifacts in memory. In applications with strict secret-handling requirements, design byte-oriented APIs and memory lifecycles deliberately. Never log `text`, `plaintextBase64`, responses, or payloads.

Spring Vault also offers a high-level Transit API via `VaultOperations.opsForTransit()`; available overloads and data representations depend on the Spring Vault version. This lesson uses `VaultOperations.write` to make the Vault HTTP API's field requirements explicit rather than assuming every high-level overload takes plaintext/Base64 identically.

### 6.3. Note on `context`

Some Transit keys are configured for key derivation using a context. When the endpoint expects a `context` field, that value is likewise **Base64 of the context bytes**:

```java
String contextBase64 = Base64.getEncoder().encodeToString(
        "tenant-example".getBytes(StandardCharsets.UTF_8));

Map<String, Object> body = Map.of(
        "plaintext", plaintextBase64,
        "context", contextBase64);
```

This snippet merely shows how to construct the two string values and assumes `plaintextBase64` has already been created. **Do not treat context as a password replacing the key**, or supply arbitrary random contexts assuming decryption will still work. Encrypt and decrypt operations must satisfy the configured key's exact context rules.

## 7. Transit Decrypt: Returning Original Bytes via a Base64 Field

To decrypt, the application sends the **Vault ciphertext string** to:

```text
POST /v1/transit/decrypt/:name
```

Request:

```json
{
  "ciphertext": "vault:v1:..."
}
```

Upon successful decryption, the response's `plaintext` field is **Base64 of the original bytes**:

```json
{
  "data": {
    "plaintext": "aGVsbG8="
  }
}
```

Therefore, the correct Java flow is:

```text
Opaque Vault ciphertext
        │ send exact String to Transit decrypt
        ▼
response.data.plaintext (Base64 String)
        │ Base64.getDecoder().decode(...)
        ▼
byte[] clearBytes
        ├── If bytes are UTF-8 text → strict decode → String
        └── If bytes are binary     → keep byte[], do not auto-convert to String
```

### 7.1. Java Example Receiving Decrypted Data

```java
import java.util.Base64;
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

static byte[] decryptBytes(
        VaultOperations vault,
        String ciphertext) {

    if (ciphertext == null || ciphertext.isBlank()) {
        throw new IllegalArgumentException(
                "Missing ciphertext");
    }

    VaultResponse response = vault.write(
            "transit/decrypt/orders-key",
            Map.of("ciphertext", ciphertext));

    String encodedPlaintext =
            requireStringData(response, "plaintext");

    return decodeRequiredBase64(
            encodedPlaintext,
            "plaintext",
            64 * 1024);
}
```

`requireStringData` and `decodeRequiredBase64` are the helpers introduced earlier. For keys requiring a context, the decrypt request must pass the exact matching context (and related parameters) used during encryption; otherwise, Vault rejects decryption or reports an authentication failure per key settings.

Practice usage example:

```java
String ciphertext = encryptText(vaultOperations, "hello");
byte[] clear = decryptBytes(vaultOperations, ciphertext);

try {
    String restored = decodeUtf8Strict(clear);
    System.out.println("Restored accurately: " + restored.equals("hello"));
} finally {
    java.util.Arrays.fill(clear, (byte) 0);
}
```

**Only use dummy data like `"hello"` in logs/tests.** For real plaintext, never print decrypted strings. `decodeUtf8Strict` in the example can throw `CharacterCodingException`; callers must declare or handle this checked exception.

### 7.2. Other Easily Confused Transit Fields

| Transit Field / Endpoint | Common Representation | Mistake to Avoid |
|---|---|---|
| `plaintext` in encrypt | Base64 bytes | Sending `"hello"` directly without Base64 encoding |
| `ciphertext` in encrypt/decrypt | Opaque `vault:vN:...` string | Trying to decode the whole string as Base64 |
| `plaintext` returned by decrypt | Base64 bytes | Treating `"aGVsbG8="` directly as user text |
| `context` | Base64 bytes | Passing raw text or changing context between calls |
| `transit/rewrap/:name` request `ciphertext` | Opaque Vault ciphertext | Decrypting plaintext back to the app unnecessarily before rewrapping |
| `transit/sign/:name` request `input` | Base64 bytes per endpoint contract | Confusing "bytes to sign" with a re-encoded String representation |
| `transit/verify/:name` | Input/signature per verify's contract | Treating `vault:vN:...` signatures like Base64 plaintext |

For sign, verify, HMAC, or key derivation, also check `hash_algorithm`, `prehashed`, `context`, and key-specific options; do not apply one blanket rule to every field just because it belongs to Transit. The flow here focuses on encrypt/decrypt.

## 8. PKI: PEM Certificates Are Text Containing Base64 Inside

The PKI secrets engine issues and manages certificates. When calling an issuance endpoint, such as:

```text
POST /v1/pki/issue/:role
```

the response commonly includes fields like `certificate`, `issuing_ca`, `ca_chain`, `serial_number`, and—when Vault generates the key—`private_key`.

A PEM string looks like:

```text
-----BEGIN CERTIFICATE-----
MIIB... (illustrative Base64 content, not a valid certificate)
-----END CERTIFICATE-----
```

**PEM is not a raw Base64 string.** It has headers/footers, line breaks, and Base64 encoding of **DER bytes** in the middle. Therefore, do not write:

```java
// WRONG: the full PEM is not valid input for the basic Base64 decoder.
// byte[] certificate = Base64.getDecoder().decode(pemText);
```

Two common ways to handle it:

1. Keep the **PEM String** intact when the consumer natively expects PEM, such as parts of TLS configuration.
2. Parse the PEM using Java's X.509 APIs or a suitable PKI library to obtain an `X509Certificate` and inspect its attributes.

### 8.1. Reading a PEM Certificate in Java

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.security.cert.Certificate;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

static X509Certificate parseCertificatePem(String pem)
        throws CertificateException {

    if (pem == null || pem.isBlank()) {
        throw new IllegalArgumentException(
                "certificate must be a non-empty PEM");
    }

    byte[] encodedText = pem.getBytes(StandardCharsets.US_ASCII);
    ByteArrayInputStream input =
            new ByteArrayInputStream(encodedText);

    Certificate certificate = CertificateFactory
            .getInstance("X.509")
            .generateCertificate(input);

    return (X509Certificate) certificate;
}
```

`CertificateFactory` with `X.509` parses certificates in supported X.509 encodings; it does not establish trust or verify that the certificate is trusted by your target CA. Validate the chain, hostname/SAN, validity period, EKU/key usage, revocation, and trust anchors according to your TLS scenario. For multi-certificate PEM payloads, parse the entire sequence rather than reading only the first certificate and assuming you have the full chain.

### 8.2. Extracting a Certificate from a PKI Response

Example using `VaultOperations.write`, assuming role `service-cert` and matching policy:

```java
import java.util.Map;
import org.springframework.vault.support.VaultResponse;

VaultResponse issued = vaultOperations.write(
        "pki/issue/service-cert",
        Map.of(
                "common_name", "billing.internal.example",
                "ttl", "1h"));

String pem = requireStringData(issued, "certificate");
X509Certificate certificate = parseCertificatePem(pem);

// You can read certificate.getNotAfter() to inspect expiration.
// Do not log the full response; it may contain a sensitive private_key.
```

This illustrates the low-level API; Spring Vault also provides high-level PKI APIs for some workflows. The issue endpoint may return a private key if generated server-side; response contents vary depending on issuance/CSR mode. **Never treat `private_key` as safe metadata to log** and never place it into a DTO logged in general traces.

### 8.3. DER, PEM, and Private Keys

| Form | Representation | Correct Handling |
|---|---|---|
| DER certificate | Binary bytes per ASN.1 DER | Pass bytes to `CertificateFactory` or an appropriate library |
| PEM certificate | BEGIN/END text + Base64 DER | Keep PEM intact or use a PEM-aware parser |
| PEM private key | BEGIN/END key text, potentially varying formats | Parse only with the proper key tool/format and restrict access |
| `ca_chain` in PKI JSON | Typically an array of PEM certificates | Validate `List<?>` and each `String`; do not treat as a single Base64 blob |
| `serial_number` | API-formatted serial identifier string | Do not Base64-decode |

Some PKI endpoints return a **raw PEM body** instead of JSON, such as URLs ending in `/pem` per the specific API. `VaultOperations.read(...)`, designed for JSON response models, is not always suited for reading a plain PEM body. Select the HTTP client/response body type matching that endpoint; never assume every URL under a `pki` mount returns a `VaultResponse` with a `data` map.

## 9. Other Endpoints: Follow the Request Format, Not Guesswork

Vault offers system endpoints for generating random bytes or encoding operations using a format declared in the request. For example, `sys/tools/random` can return `random_bytes` in formats such as Base64 or hex.

Suppose the API response returns:

```json
{
  "data": {
    "random_bytes": "AAECAwQ="
  }
}
```

If **Base64 was requested**, decode with `Base64.getDecoder()`. If the format is hex, decode as **hex**, not Base64. If an endpoint returns a raw body, read the body as bytes or text according to its content type.

Never call `Base64.getDecoder()` just because a response contains a `String` that "looks like Base64". For tokens and lease IDs, values may be opaque tokens or identifiers; attempting an undocumented decode corrupts the data.

## 10. When to Use `String`, `byte[]`, DTO, or Map

| Case | Recommended Java Type | Notes |
|---|---|---|
| KV hostname field | `String` | Do not Base64-decode |
| KV binary field by convention `blob_base64` | `String` on wire DTO; `byte[]` after decoding | Validate size and format before use |
| Plaintext before Transit encrypt | `byte[]` if binary; `String` if text | If text, specify UTF-8 explicitly before Base64 |
| Transit ciphertext | `String` | Opaque string; do not Base64-decode the whole string |
| Transit decrypt plaintext response | Base64 `String` at wire boundary → `byte[]` | Convert to text only when guaranteed to be UTF-8 |
| PKI PEM certificate | `String` or `X509Certificate` | Parse PEM; do not treat the whole string as Base64 |
| PKI private key | Dedicated key type or library secure container | Restrict access, never log, manage lifecycle |
| Fixed-schema fields in a response | Typed DTO | Still requires validation beyond JSON mapping |
| Dynamic fields with unknown schema | `Map<String, Object>` | Runtime checks via `instanceof` |

### 10.1. Do Not Cast `String` Directly to `byte[]`

In an untyped `VaultResponse`, a JSON string deserializes to a Java `String`. The following is wrong:

```java
// Wrong: String and byte[] are two different Java types.
// byte[] value = (byte[]) data.get("blob_base64");
```

Determine whether the field is plain text or encoded binary:

```java
Object raw = data.get("blob_base64");
byte[] bytes = decodeRequiredBase64(
        raw,
        "blob_base64",
        64 * 1024);
```

And never confuse **Base64 decoding** with **UTF-8 decoding**: Base64 produces bytes from ASCII text, whereas a UTF-8 decoder produces characters from bytes.

### 10.2. Avoid Accidental Double-Encoding or Double-Decoding

Suppose a source `String` already holds Base64 of bytes:

```java
String alreadyEncoded = "aGVsbG8=";
String wrong = Base64.getEncoder().encodeToString(
        alreadyEncoded.getBytes(StandardCharsets.UTF_8));
```

`wrong` is Base64 of the literal characters `"aGVsbG8="`, **not** Base64 of the bytes `hello`. Transit-decrypting a double-encoded value returns the bytes of the intermediate Base64 string, resulting in corrupted data.

A helpful design habit: name variables by **content + representation**, such as `plaintextBytes`, `plaintextBase64`, `vaultCiphertext`, `certificatePem`, `derBytes`. Avoid vague names like `data`, `value`, or `encoded` in cryptographic code.

## 11. Error Handling: Distinguishing Encoding Errors from Vault Errors

| Error Category | Example | Recommended Handling |
|---|---|---|
| UTF-8 text input | Binary data is not valid UTF-8 | Report malformed data; never guess a charset |
| Base64 | String has invalid characters or padding | Catch decode failure, report field name; never echo input |
| JSON mapping | Expected string, received object/list/null | Validate type; reject or apply explicit rules |
| KV path/schema | Missing path or `blob_base64` field | Distinguish nonexistent path from missing field |
| Transit permissions/key | Missing key, policy denial, wrong context | Handle per endpoint error; never substitute empty Base64 bytes |
| PKI response/PEM | Unparseable certificate or missing `certificate` field | Separate parser failure from issuance/permission error |
| Connectivity/TLS/Vault error | HTTP/network exception | Do not treat as malformed Base64 data |
| Size limit exceeded | Blob with millions of characters | Reject early under resource policy |

Never write:

```java
try {
    return Base64.getDecoder().decode(encoded);
} catch (Exception ignored) {
    return new byte[0]; // Unsafe: hides data errors.
}
```

An invalid secret field should normally cause dependent operations to fail cleanly rather than substituting an empty byte array. Avoid unbounded automatic retries on data errors; retries only make sense for selected transient failures under application policy.

### 11.1. Safe Logging and Observability

- Never log plaintext, Base64 plaintext, sensitive ciphertext, `private_key`, raw KV/Transit/PKI responses, or DTOs containing tokens.
- Never put payloads into exception messages or metric labels; log only field/endpoint category names and general reasons.
- Never assume ciphertext or Base64 is "safe to log"; ciphertext can still expose context, key/version metadata, call frequency, or sensitive data under operational policies.
- For Transit, you may track success/failure, latency, and error categories while controlling paths, key names, and request IDs under observability permissions.
- For PKI, certificate expiration and serials may need monitoring while avoiding unnecessary broadcast into public logs.
- Encoding conversions in Java do not renew Vault tokens, extend dynamic credential leases, or perform rotation.

## 12. Testing: Round-Trips and Per-Endpoint Contracts

### 12.1. UTF-8 and Base64 Unit Tests

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class BinaryEncodingTest {

    @Test
    void base64RoundTripsUtf8Vietnamese() throws Exception {
        String text = "Xin chào Vault!";
        byte[] source = text.getBytes(StandardCharsets.UTF_8);
        String encoded = Base64.getEncoder().encodeToString(source);
        byte[] restoredBytes = Base64.getDecoder().decode(encoded);

        assertArrayEquals(source, restoredBytes);
        assertEquals(text, decodeUtf8Strict(restoredBytes));
    }

    @Test
    void base64RoundTripsNonTextBytes() {
        byte[] source = new byte[] {0, 1, 2, (byte) 0xFF};
        String encoded = Base64.getEncoder().encodeToString(source);

        assertArrayEquals(source,
                Base64.getDecoder().decode(encoded));
    }

    @Test
    void rejectsInvalidBase64() {
        assertThrows(IllegalArgumentException.class,
                () -> decodeRequiredBase64(
                        "%invalid%",
                        "blob_base64",
                        1024));
    }

    @Test
    void rejectsWrongJsonFieldType() {
        assertThrows(IllegalArgumentException.class,
                () -> decodeRequiredBase64(
                        12345,
                        "blob_base64",
                        1024));
    }
}
```

These illustrative tests assume `decodeUtf8Strict` and `decodeRequiredBase64` reside in a utility accessible from the test class (or invoked via class name). Never use real secrets in test fixtures. Never assert or log real plaintext strings in production tests.

### 12.2. Contract Test Matrix

| Read/Write Path | Test Input | Expectation |
|---|---|---|
| UTF-8 | Accented Vietnamese string | Encode and strict decode return original string |
| Base64 | Bytes containing `0x00` and `0xFF` | Round-trip preserves exact bytes |
| Base64 | Invalid alphabet or oversized data | Rejected without printing input |
| KV v2 | JSON string holding a token | Read as `String`; not auto-Base64-decoded |
| KV v2 `blob_base64` | Base64 of binary bytes | Read String then decode per schema |
| Transit encrypt | Base64-encoded UTF-8 plaintext bytes | Vault returns opaque `ciphertext` |
| Transit decrypt | Previously encrypted ciphertext | Vault returns Base64 plaintext; decodes to original bytes |
| Transit decrypt | Fake ciphertext or wrong context | Endpoint error; never returns empty bytes |
| PKI issue | Valid cert-issuing role with matching permissions | `certificate` is parseable PEM; response not logged |
| PKI issue | Wrong type for certificate field or corrupted PEM | Mapping/parser error reported |
| Auth/Lease | Opaque token or lease ID | Format not guessed; not decoded |

### 12.3. Integration Testing Against an Isolated Vault

Java unit tests only verify encoding/decoding; they do not prove Vault endpoints accept payloads or that policies are configured properly. Against a test Vault environment:

1. Configure/mount KV v2 and needed Transit/PKI engines, granting minimal policies for the test workload.
2. Write/read a KV secret with a `blob_base64` field using dummy bytes and confirm accurate recovery.
3. Create a test Transit key, encrypt Unicode and binary bytes, decrypt them, and verify `byte[]` with `assertArrayEquals`; never put production data in tests.
4. Verify ciphertext passes straight back to decrypt without being treated as Base64.
5. Test errors from missing permissions, missing keys, wrong context, or invalid Transit configuration; distinguish them from Base64 `IllegalArgumentException`.
6. If a PKI test role exists, issue a test certificate, parse the PEM, and inspect validity/issuer per test policy.
7. Verify logs, traces, and CI output contain no Base64 plaintext, API keys, private keys, tokens, or full responses.

If your environment lacks a PKI role or Transit key, never create overly broad permissions or real secrets just to run exercises. Use mocks/unit tests for the Java layer and run integration tests only on approved test infrastructure.

## 13. Practice Exercises

### Exercise 1 — Finding the Bug in a Transit Call

A snippet sends:

```java
vaultOperations.write(
        "transit/encrypt/orders-key",
        Map.of("plaintext", "Xin chào"));
```

Explain why `plaintext` does not satisfy the endpoint's expected representation. Rewrite it as UTF-8 → Base64 and list the steps needed to recover the original content during decryption.

**Hint:** `String.getBytes(StandardCharsets.UTF_8)` before `Base64.getEncoder().encodeToString(...)`. The decrypt response returns Base64 plaintext; decode back to bytes and construct a String only when plaintext is UTF-8 text.

### Exercise 2 — Non-Text Binary Data

Given bytes:

```java
byte[] content = {0, 1, 2, (byte) 0xFF};
```

Write Java to Base64-encode and decode them, verifying with `Arrays.equals(...)` or `assertArrayEquals(...)`. Why should you not build `new String(content, UTF_8)` for temporary storage? Test whether a strict UTF-8 decoder accepts the trailing `0xFF`.

### Exercise 3 — Distinguishing KV, Transit, and PKI

Examine three hypothetical values:

```text
KV field api_token:        "aGVsbG8="
Transit ciphertext:       "vault:v1:..."
PKI certificate:          "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----"
```

Which value **may** be Base64-decoded under its contract? For `api_token`, why is looking like Base64 insufficient to decide to decode it? For PEM, which Java parser should be used?

**Guidance:** KV tokens are opaque strings unless the schema specifies otherwise; Transit ciphertext is passed verbatim to Vault decrypt; PEM is passed to an X.509 parser or a PEM-capable consumer rather than decoded as one Base64 block.

### Exercise 4 — Code Review Against Secret Exposure

A service logs `VaultResponse` after Transit decrypt and logs `PKI private_key` for debugging. Propose changes: what can be logged instead, how to diagnose Base64/PEM errors without exposing payloads, and how to test against log leaks.

## 14. Key Takeaways

- `String`, UTF-8 bytes, and Base64 are separate representation layers; Base64 **is not encryption**.
- Choose `StandardCharsets.UTF_8` explicitly when converting between text and bytes; binary data must not be silently turned into text.
- In KV v2, ordinary JSON fields do not automatically mean Base64. Decode only when the field schema or endpoint contract dictates.
- Transit `encrypt.plaintext` and `decrypt.plaintext` carry Base64 bytes; Transit `ciphertext` is an **opaque Vault string**—do not Base64-decode the full string.
- PKI `certificate` is typically PEM: text wrapping Base64-encoded DER inside, requiring proper format parsing; never log private keys.
- Tokens, lease IDs, and version/key identifiers have their own semantics; never infer they are Base64 from characters alone.
- Whether using `VaultTemplate`, DTOs, or raw `VaultOperations.write`, always validate types, sizes, encodings, endpoint errors, and policies. Never log plaintext, Base64 secrets, ciphertext, or PEM private keys.

## References

- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV, Transit, and secrets engine APIs.
- [Spring Vault — VaultOperations](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultOperations.html): read/write operations via `VaultTemplate`.
- [HashiCorp Vault — Transit Secrets Engine API](https://developer.hashicorp.com/vault/api-docs/secret/transit): `plaintext`, `ciphertext`, `context`, and encrypt/decrypt.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): JSON representation and `data`/`metadata` layers.
- [HashiCorp Vault — PKI Secrets Engine API](https://developer.hashicorp.com/vault/api-docs/secret/pki): `certificate`, `ca_chain`, `private_key`, and certificate issuance.
- [HashiCorp Vault — System Tools API](https://developer.hashicorp.com/vault/api-docs/system/tools): data formats for system tools.
- [Java SE — `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): basic, URL-safe, and MIME encoders/decoders.
- [Java SE — `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): explicit UTF-8 usage.
