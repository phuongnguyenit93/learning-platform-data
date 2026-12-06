# Plaintext, Ciphertext, and Binary Data Representations

**Chapter:** Transit Encryption  
**Module:** SPRING_VAULT

## 1. Why Distinguish Raw Data, Encrypted Data, and Representations?

In a Java application, a value to protect might be a Unicode string (full name, identification number), a PDF document, an image, a random key, or an arbitrary sequence of bytes. With **Spring Vault**, the application can use `VaultTemplate`/`VaultOperations` to call **HashiCorp Vault Transit** to encrypt data before saving it to a database or transmitting it to another service. The application does not need to manage the Transit encryption key directly; Vault holds and uses the key according to its configuration, token permissions, and ACL policies.

To integrate properly, separate three concepts:

- **Plaintext:** the *unencrypted* input data. Despite containing the word *text*, to Transit this can be any **byte array**.
- **Ciphertext:** the output data after encrypting with a Transit key; it can only be recovered given decryption permission, the right key, and any required parameters.
- **Data representation:** how bytes are turned into strings for transport over JSON/HTTP, such as UTF-8 and Base64. This is **representation encoding**, not **security encryption**.

A typical example is a customer profile system: the application converts information from a Java `String` into UTF-8, sends bytes to Transit, and stores the `ciphertext`; when reading is needed, the application sends that exact `ciphertext` string to Vault, receives bytes back, and decodes UTF-8. The database stores only the ciphertext, while decryption authorization depends on Vault policies and workload authentication.

### Lesson Objectives

1. Distinguish plaintext, ciphertext, UTF-8, Base64, hex, and binary data.
2. Explain accurately the `plaintext`/`ciphertext` fields of the Vault Transit HTTP API.
3. Encrypt/decrypt Unicode strings and `byte[]` safely using Spring Vault.
4. Identify data corruption caused by charsets, Base64, string manipulation, or mutating ciphertext.
5. Design storage and round-trip tests without leaking sensitive data.

## 2. Data Layers in the Encryption Journey

| Layer | Example | Nature | Notes |
| --- | --- | --- | --- |
| Business value | `"hello"`, `"Vietnamese"`, PDF | Data meaning per the application | Text requires choosing a charset; PDFs must preserve raw bytes. |
| Plaintext as bytes | `68 65 6c 6c 6f` (hex of `hello`) | Original byte sequence | Transit encrypts bytes and does not require the data to be text. |
| `plaintext` in Transit JSON | `"aGVsbG8="` | **Base64 of original bytes** | Base64 does not hide content; it can be reversed immediately. |
| `ciphertext` returned by Vault | `"vault:v1:..."` | Ciphertext string with format/key-version prefix | Treat as an opaque value; keep it completely intact. |
| `plaintext` in decrypt JSON | `"aGVsbG8="` | Base64 of newly decrypted bytes | Must Base64-decode to obtain original bytes. |
| Final value | `byte[]` or `"hello"` | Recovered bytes; convertible to String only if truly text | Compare bytes to prove data preservation. |

Journey with the HTTP API:

```mermaid
flowchart TD
    A["Application value<br/>String or byte[]"] --> B["Convert to byte[]<br/>UTF-8 if text"]
    B --> C["Base64 encode<br/>plaintext field in JSON"]
    C --> D["Vault Transit /encrypt/:key<br/>encrypts with key inside Vault"]
    D --> E["Ciphertext string<br/>vault:vN:..."]
    E --> F["Store ciphertext intact<br/>DB / queue / object metadata"]
    F --> G["Vault Transit /decrypt/:key"]
    G --> H["Base64 plaintext field"]
    H --> I["Base64 decode to byte[]"]
    I --> J["Keep byte[] or decode UTF-8<br/>if original data was text"]
```

**Key point:** with the **HTTP API**, the application must Base64-encode plaintext on the client side before sending and Base64-decode the result after decryption. With Spring Vault's **`VaultTransitOperations`**, the library handles the protocol's Base64 packaging and conversion for you; overloads taking `byte[]` work directly with raw bytes.

## 3. Plaintext: Raw Data Is Bytes, Not Necessarily Text

### 3.1. Unicode Text to UTF-8 Bytes

In Java, `String` represents Unicode characters, whereas the encryption API takes bytes. Choose **explicit UTF-8** in both directions to avoid depending on the operating system's default charset:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

String text = "hello";
byte[] originalBytes = text.getBytes(StandardCharsets.UTF_8);

String transportBase64 = Base64.getEncoder()
    .encodeToString(originalBytes);

System.out.println(transportBase64);  // aGVsbG8=

byte[] decodedBytes = Base64.getDecoder()
    .decode(transportBase64);

String roundTrip = new String(decodedBytes, StandardCharsets.UTF_8);
// roundTrip.equals(text) == true
```

For `hello`, UTF-8 produces 5 bytes with hex representation `68 65 6C 6C 6F`. Base64 `aGVsbG8=` is a representation of **those exact 5 bytes**, not ciphertext. Anyone with the Base64 string can decode it back to `hello` without a key.

For Vietnamese text such as `"Dữ liệu nhạy cảm"`, the UTF-8 byte count can exceed the number of displayed characters because many characters use multiple bytes. Java `String.length()` counts UTF-16 code units; the actual byte count must be computed via `text.getBytes(StandardCharsets.UTF_8).length`. Therefore, never use character length to accurately estimate JSON payload sizes, buffers, or size limits.

### 3.2. Arbitrary Binary Data

A file, image, or randomly generated value can contain `0x00`, `0xFF` bytes and many byte sequences that are **not valid UTF-8**. Coercing them into a `String` and re-encoding can substitute bytes or corrupt the data.

```java
import java.util.Arrays;
import java.util.Base64;

byte[] binary = {
    0x00, (byte) 0xFF, 0x10, 0x7F
};

String base64 = Base64.getEncoder().encodeToString(binary);
// base64 = "AP8Qfw=="

byte[] restored = Base64.getDecoder().decode(base64);
boolean identical = Arrays.equals(binary, restored); // true
```

Do not use `new String(binary, UTF_8)` to "temporarily hold" arbitrary bytes; on invalid UTF-8 decoding, invalid bytes can turn into replacement characters ``, so converting back to bytes no longer matches the original data.

### 3.3. Base64 and Common Representations

| Representation | Example for `hello` bytes | Purpose | Does it secure content? |
| --- | --- | --- | --- |
| UTF-8 | 5 bytes with values `68 65 6C 6C 6F` | Converting text to bytes | No |
| Hex | `68656c6c6f` | Displaying individual bytes for humans/debugging | No |
| Standard Base64 | `aGVsbG8=` | Putting bytes into a JSON string field | No |
| Base64URL | `aGVsbG8=` (identical here; many inputs differ in characters) | Used in URLs/tokens when required by protocol | No |
| Vault Transit ciphertext | `vault:vN:<payload>` | Ciphertext produced by Transit, with key version | Yes, when used with the right key and policy |

Standard Base64 per RFC 4648 uses an alphabet with `+`, `/`, and padding `=`; Base64URL uses `-`, `_`. When calling the Transit HTTP API, use **standard Base64** per the API specification—do not substitute hex or Base64URL. Avoid stripping whitespace, adding line breaks, improper escaping, or double-Base64-encoding.

A standard Base64 string is roughly **4/3 the original byte size** (precisely `4 × ceil(n / 3)` characters with `=` padding), excluding JSON, ciphertext framing, and cryptographic authentication data. Base64 conversion does not compress data.

## 4. What Is Transit Ciphertext?

A typical encryption response contains a value:

```text
vault:v1:<opaque-payload>
```

Here `<opaque-payload>` is merely an **illustrative placeholder**, not a valid ciphertext for calling the API. Real values are generated by Vault. In the standard format:

- `vault:` indicates a ciphertext string in Vault Transit format.
- `v1` indicates the **key version** that encrypted that plaintext; after key rotation, you may see `v2`, `v3`, etc.
- The remainder carries encrypted data packaged in Vault's format; do not split, modify, or attempt to decrypt this portion yourself to recover plaintext.

With the common default symmetric key (`aes256-gcm96`), Vault produces authenticated encrypted data; identical plaintext can yield **different** ciphertexts across calls due to nonces/IVs. Therefore:

- Do not compare ciphertexts to determine whether two plaintexts are equal.
- Do not use ciphertext as a stable identifier, deduplication token, or content-search value.
- Do not assume the `v1` prefix means API v1, application schema v1, or token version 1. It is the **Transit key version**.
- Do not strip `vault:vN:` and store only "the Base64 part after it"; Vault needs the full string to identify the format and key version.
- Do not write ciphertext to default logs or expose it to unnecessary parties; even though it is encrypted, it remains data to be protected under system policy.

**Important difference from the KV secrets engine:** Transit performs the encryption operation and returns ciphertext; Vault **does not store application plaintext or ciphertext** for you to query back later. The application is responsible for persisting ciphertext in a DB or suitable store. Vault manages keys/versions, while **KV** serves to store secrets like API keys and does not replace Transit's role in this example.

## 5. HTTP API Contract Illustration

Assume an administrator has enabled Transit, created a key named `customer-pii`, and the Java workload has a token granted permission to call the relevant endpoints. The example uses the word `hello` to clearly show representation steps.

### 5.1. Encrypt

```http
POST /v1/transit/encrypt/customer-pii
Content-Type: application/json
X-Vault-Token: <workload-token>

{
  "plaintext": "aGVsbG8="
}
```

Vault Base64-decodes `plaintext` into the bytes of `hello` before encrypting. Condensed response:

```json
{
  "data": {
    "ciphertext": "vault:v1:<opaque-payload>"
  }
}
```

The value `<opaque-payload>` is a placeholder. In real systems, store the exact string Vault returns in `data.ciphertext`. **Do not Base64-encode the entire `vault:v1:...` string again when passing it back to `decrypt`**, because the API accepts this ciphertext format directly.

### 5.2. Decrypt

```http
POST /v1/transit/decrypt/customer-pii
Content-Type: application/json
X-Vault-Token: <workload-token>

{
  "ciphertext": "vault:v1:<opaque-payload>"
}
```

Condensed response when successfully decrypting a real ciphertext:

```json
{
  "data": {
    "plaintext": "aGVsbG8="
  }
}
```

You must Base64-decode `data.plaintext` to recover the bytes of `hello`. If the original plaintext was image/PDF bytes, the output is also image/PDF bytes: **do not** force the output into a UTF-8 string.

Both directions use the same Transit key name and, if the key is configured as **derived**, must use the exact derivation `context` used during encryption. Similarly, any additional algorithm/mode parameters must be supplied according to endpoint requirements. Transit's `context` is also Base64-encoded in the HTTP API; it is parameter data, not ciphertext.

## 6. Spring Vault: Working with byte[] Without Manual Base64 Wrapping

Once the Vault endpoint, workload authentication method (e.g., Kubernetes or AppRole), token policies, and `VaultOperations` bean are configured for the application, you can use `VaultTransitOperations`. The class below explicitly separates binary bytes and UTF-8 text:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.VaultTransitContext;

@Service
public class TransitPayloadService {

    private static final String KEY_NAME = "customer-pii";

    private final VaultTransitOperations transit;

    public TransitPayloadService(VaultOperations vaultOperations) {
        this.transit = vaultOperations.opsForTransit();
    }

    // Encrypts the exact byte sequence received; the library handles Base64 at the HTTP layer.
    public String encryptBytes(byte[] plaintext) {
        return transit.encrypt(
            KEY_NAME, plaintext, VaultTransitContext.empty());
    }

    // Returns the exact original bytes without coercing to String.
    public byte[] decryptBytes(String vaultCiphertext) {
        return transit.decrypt(
            KEY_NAME, vaultCiphertext, VaultTransitContext.empty());
    }

    public String encryptUtf8(String value) {
        return encryptBytes(value.getBytes(StandardCharsets.UTF_8));
    }

    // Rejects invalid UTF-8 bytes to avoid silent replacement.
    public String decryptUtf8(String vaultCiphertext)
            throws CharacterCodingException {

        byte[] bytes = decryptBytes(vaultCiphertext);
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }
}
```

Example at the business calling layer:

```java
String encryptedName = transitService.encryptUtf8("Nguyễn An");
// Store encryptedName in a sufficiently long TEXT/VARCHAR column.

String originalName = transitService.decryptUtf8(encryptedName);
// originalName.equals("Nguyễn An") is true.

byte[] signature = { 0x00, (byte) 0xFF, 0x10, 0x7F };
String encryptedBinary = transitService.encryptBytes(signature);
byte[] restoredSignature = transitService.decryptBytes(encryptedBinary);
// java.util.Arrays.equals(signature, restoredSignature) is true.
```

In the example, `transitService` is an injected instance of `TransitPayloadService`; the `customer-pii` key already exists and the workload account is allowed to call `encrypt`/`decrypt`. For a mount other than `transit`, initialize using `vaultOperations.opsForTransit("mount-name")`.

**Why choose the `byte[]` API?** The convenience overloads `encrypt(String keyName, String plaintext)` and `decrypt(String keyName, String ciphertext)` use the Java environment's **default charset** to convert `String` ↔ bytes. Business code requires a consistent UTF-8 convention, so use the byte overload above or the `Plaintext.of(text, StandardCharsets.UTF_8)`/`Ciphertext.of(ciphertext)` value objects when appropriate. Spring Vault accepts and returns **ciphertext in Vault's formatted string**; you do not need to Base64-encode/decode manually around `VaultTransitOperations` calls.

## 7. Preserving Data Across Storage, Transport, and Key Rotation

### 7.1. Storing Ciphertext as an Opaque Value

Vault ciphertext can be stored in a `TEXT` or `VARCHAR` column sized appropriately for the data. Do not assume a fixed length for ciphertext: size varies with input data, algorithm, and metadata. If storing in JSON or a message queue, transmit the full `vault:vN:...` string in standard string format; avoid operations like `trim()`, splitting on `:`, case conversion, or Base64-decoding on the **entire ciphertext string**.

If the payload is a large file, consider designing **envelope encryption** using a Transit data key and encrypting data in the application/storage layer instead of sending the whole file through Transit. Vault's HTTP API has a request size limit (documented default is 32 MB, depending on listener configuration), plus Base64 adds overhead. Do not split plaintext into blocks and concatenate ciphertexts yourself without a clearly defined security model.

### 7.2. Distinguishing Key Versions and Rewrap

After rotating a Transit key, old ciphertexts with `vault:v1:...` can still be decrypted as long as Vault allows decryption with that key version. New encryptions normally use the new key version, such as `vault:v2:...`. The **rewrap** operation transitions ciphertext to the new key version without returning plaintext to the application; that is a cryptographic action distinct from Base64 encoding or string reformatting.

Rotation, `rewrap` access, and `min_decryption_version` must be operated under key management policies; the key version prefix itself only provides metadata, not proof that data has been successfully decrypted or re-encrypted.

### 7.3. Workload Authentication and Action-Level Authorization

Depending on the business flow, a workload's token might only need `update` permission at `transit/encrypt/customer-pii`; only services that must read back original data need `update` on `transit/decrypt/customer-pii`. Avoid granting key create/delete/export, rotate, or decrypt permissions to all workloads by default. Example minimal policy for a service that **only writes encrypted data**:

```hcl
path "transit/encrypt/customer-pii" {
  capabilities = ["update"]
}
```

The application uses Spring Vault's own workload authentication and token/session lifecycle management; never embed secret tokens in source code, tests, logs, or committed examples. Transit ciphertext is not a Vault lease and does not expire just because the encryption session's token expires. A valid token and appropriate ACLs are the conditions for calling Vault operations in the future.

## 8. Common Errors and How to Recognize Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Transit returns input error on REST encrypt | `plaintext` is raw text, hex, or invalid Base64 | Convert original bytes to **standard Base64** before sending; in Spring Vault use byte overloads. |
| Vietnamese data is garbled after decrypt | Different charsets used for encode and decode | Enforce UTF-8 in both directions; consider rejecting invalid UTF-8 bytes. |
| Recovered image/PDF is corrupted | Arbitrary bytes converted to String or newlines altered | Keep `byte[]` end-to-end; verify with `Arrays.equals` or checksums. |
| Decrypt reports invalid ciphertext | Stripped `vault:vN:` prefix, modified string, double-Base64-encoded ciphertext, or corrupted data | Store/transmit exact original ciphertext; do not parse payload yourself. |
| Decrypt fails after rotation | Old key version disabled for decrypt or ciphertext sent to wrong key | Check key name, policy, `min_decryption_version`, and rotate/rewrap workflow. |
| Encrypt succeeds but decrypt is forbidden | Workload only granted encrypt permission | Clarify roles and grant `decrypt` to the proper service; inspect Vault audit logs under access control. |
| Two encryptions of same plaintext yield different outputs | Randomized encryption / nonce per algorithm | Expected behavior; verify via decrypt and byte comparison. |
| Payload exceeds HTTP/request limit | Large file plus Base64/JSON overhead | Enforce input size limits; consider envelope encryption for large data. |

HTTP `403` errors usually indicate missing permissions or an invalid token; `400` errors usually relate to payload/format/parameters. Inspect actual status codes and error details instead of inferring from a single symptom. Do not print plaintext requests, full ciphertexts, tokens, or keys to logs while debugging; prefer error codes, operation type, publicly safe key aliases, correlation IDs, and payload lengths. Monitor latency, error rates, and Vault audits per data security policy.

## 9. Round-Trip Testing and Edge Cases

When you have a test Vault environment with the `customer-pii` key and appropriate policies, test data integrity by comparing **bytes before and after decryption**. Do not assert that ciphertext must match a fixed string or that two encryptions of the same input return the same ciphertext.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

// Example integration test idea, assuming transitService is injected.
@Test
void transitPreservesVietnameseUtf8() throws Exception {
    String source = "Dữ liệu 🔐 có dấu\nvà xuống dòng";
    String ciphertext = transitService.encryptUtf8(source);
    assertTrue(ciphertext.startsWith("vault:v"));
    assertEquals(source, transitService.decryptUtf8(ciphertext));
}

@Test
void transitPreservesArbitraryBinaryBytes() {
    byte[] source = {
        0x00, (byte) 0xFF, 0x10, 0x7F,
        (byte) 0x80, 0x0A
    };
    String ciphertext = transitService.encryptBytes(source);
    assertArrayEquals(source, transitService.decryptBytes(ciphertext));
}
```

Additional edge cases to cover: inputs containing `0x00` bytes, `\r\n`/`\n` line endings, Unicode combining characters, multi-byte UTF-8, payloads near application size limits, corrupted ciphertext, wrong key name, missing `decrypt` permission, rotated keys, and missing/wrong context on derived keys. For text, Unicode normalization can produce two different byte sequences that look identical; normalize only when there is an **explicit business convention** and apply it consistently before encryption.

Charset/Base64 logic can be tested in pure Java unit tests without Vault. Real testing of `VaultTransitOperations` should run against an isolated Vault environment (e.g., Dev/Testcontainers or an organization-managed test Vault) to verify auth, ACLs, keys, and HTTP responses. Never use production keys and real customer data as test fixtures.

## 10. Knowledge Self-Check

1. Why is the string `aGVsbG8=` not considered securely encrypted?
2. When the Vault HTTP API returns `data.plaintext` after decrypt, what does that value represent?
3. What can happen if you use `new String(bytes, UTF_8)` with image bytes or a random key?
4. Why should you not strip `vault:v2:` to store only the Base64 segment behind it?
5. If a service only has `transit/encrypt/...` permission, why can it not read back plaintext from stored ciphertext?
6. What conditions should be tested to prove a correct round-trip for Vietnamese text and binary data?

**Answer hints:** (1) Base64 is reversible without any key; (2) Base64 of the original bytes; (3) invalid charset bytes may be replaced and corrupt the data; (4) loses format/key-version info Vault needs to decrypt; (5) encrypt permission does not implicitly grant decrypt permission; (6) compare content and byte arrays after decryption, including Unicode, non-UTF-8 bytes, and control characters.

## References

- [HashiCorp Vault — Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit): encrypt/decrypt flows, `vault:vN:...` format, rotate/rewrap, and ciphertext storage responsibility.
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit): Base64 `plaintext`, `ciphertext`, `context` format, and request limits.
- [Spring Vault — Transit backend](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): Transit operations via Spring Vault.
- [Spring Vault — VaultTransitOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html): overloads accepting `String`, `byte[]`, and value objects.
- [Spring Vault — Plaintext API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Plaintext.html): binary-safe plaintext representation using `byte[]`.
