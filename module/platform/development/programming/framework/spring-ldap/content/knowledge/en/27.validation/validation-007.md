# Validating Encoding and Binary Data

In Spring LDAP, an entry can contain Unicode text such as `cn`, `sn`, and `description`, alongside binary data such as `jpegPhoto` or certificates in `userCertificate`. These two value categories differ in representation, validation, and error handling. If an application uses `String` for image bytes, blindly converts every value to UTF-8, or confuses Base64 in LDIF with the actual attribute value, data can be corrupted before it ever reaches the LDAP server.

This lesson belongs to the **Validation** chapter of the **SPRING_LDAP** module. Its goal is to validate **text encoding and binary data before calling** `LdapTemplate`, `LdapClient`, or ODM, while explaining how the server and JNDI determine actual representations. Examples use Java 17+, a hypothetical directory with `ContextSource.base=dc=example,dc=org`, and user accounts under `ou=people`. Size limits are illustrative application policies; verify schemas, ACLs, server limits, and security requirements during deployment.

## 1. First, Determine Whether an Attribute Carries Text or Bytes

LDAP does not treat every attribute value as a string. The schema binds each **attribute type** to a **syntax** and matching rules; data on the LDAP wire is BER-encoded, and the meaning of those octets depends on the syntax. JNDI/Spring LDAP maps that data into Java types used by the application.

| Common Attribute | Business Data | Expected Java Type | Notes |
| --- | --- | --- | --- |
| `cn`, `sn`, `description` | User name and description | `String` | Validate Unicode, length, and permitted characters per API |
| `uid`, `mail` | Identifier and email | `String` | Format and bounds are application policy; distinguish from server matching rules |
| `objectClass` | Names of entry classes | `String` values | Multi-valued attribute, not image bytes |
| `jpegPhoto` | JPEG image in bytes | `byte[]` | Never decode image bytes with `new String(bytes)` |
| `userCertificate` (may use `;binary` transfer option) | X.509 DER certificate | `byte[]` | Verify certificate structure and trust semantics for the intended purpose |
| Custom binary attribute | Custom-schema blob | `byte[]`, depending on provider/config | Must verify schema syntax and how JNDI identifies binary attributes |

**Never infer data types solely from names like "file", "image", or from a Base64 value.** A Base64 string remains a `String` until the application explicitly decodes it per contract. Conversely, actual JPEG data must be kept as `byte[]` before storing it in the corresponding attribute.

### 1.1. A Multi-Layered Encoding Pipeline

```mermaid
flowchart TD
    A["HTTP JSON / file upload"] --> B["DTO: String or byte[]"]
    B --> C["Validation by attribute type"]
    C --> D["JNDI Attributes"]
    D --> E["LdapTemplate or LdapClient"]
    E --> F["LDAP protocol / BER"]
    F --> G["LDAP server and schema"]
    G --> H["Entry stored and retrieved"]
```

At the HTTP layer, multipart uploads typically carry file **bytes**; JSON may carry a **Base64 string** per the API contract. In Java, text attributes use `String`, while image/certificate values use `byte[]`. If data converts types at any step, validate that conversion and enforce size limits on both sides.

## 2. Unicode Text Encoding

### 2.1. Do Not Manually Turn a Directory String into `byte[]`

Suppose an API receives a user's name `"Nguyễn An"`. For a text-syntax attribute like `cn`, the application normally passes `String` straight to JNDI:

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

Attributes attrs = new BasicAttributes(true);
attrs.put("cn", "Nguyễn An");
attrs.put("sn", "Nguyễn");
```

Do not convert the name to `byte[]` and call `attrs.put("cn", bytes)` expecting LDAP to treat it as UTF-8 text. Doing so can cause the provider to mishandle the value type, or the server to reject it on syntax grounds. Likewise, never use `new String(photoBytes)` to store an image in a text attribute.

LDAPv3 encodes Directory String values in UTF-8 according to the corresponding syntax, yet Java applications should operate at the **logical value** level and let the LDAP provider handle wire encoding. For binary attributes, converting `byte[]` through `String` with any charset is a **potentially lossy** transformation.

### 2.2. `String.length()`, Code Points, and UTF-8 Bytes Differ

Java's `String.length()` counts **UTF-16 code units**, not bytes. Unicode characters outside the Basic Multilingual Plane take two code units. Some visually identical characters also have different Unicode representations (precomposed vs. combining characters).

```java
import java.nio.charset.StandardCharsets;

String name = "Nguyễn";

int utf16Units = name.length();
int codePoints = name.codePointCount(0, name.length());
int utf8Bytes = name.getBytes(StandardCharsets.UTF_8).length;
```

When defining limits, specify the unit explicitly: **code units**, **code points**, **grapheme clusters**, or **bytes**. A rule like "name at most 100 characters" must be defined consistently across API and UI; a byte-size limit must measure actual bytes. These units are not interchangeable.

### 2.3. Encoding Validation Does Not Mean Arbitrary Normalization

Unicode provides normalization forms such as NFC and NFD. Depending on business needs, an application may normalize **display fields** into a canonical form before storing them. However:

- Define the policy clearly before normalizing; if normalization alters identifier names, evaluate compatibility with existing data and LDAP server matching rules.
- Do not automatically apply case folding or NFKC to all attributes: that can change data meaning.
- Do not arbitrarily normalize, trim, or re-encode **passwords/secrets**; handling rules depend on the authentication mechanism.
- Do not assume Java's `String.equals` always matches an attribute's server-side matching rule.

For example, if company policy requires `displayName` in NFC:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        displayName, Normalizer.Form.NFC);
```

That is an **application rule**, not a mandatory step for every LDAP attribute.

### 2.4. Strictly Handling Raw UTF-8 Bytes from External Sources

If an API receives raw bytes and intends to decode them as text, use a decoder that fails on invalid UTF-8 sequences rather than silently substituting replacement characters:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] raw) {
    if (raw == null) {
        throw new IllegalArgumentException("Missing text bytes");
    }
    var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    try {
        return decoder.decode(ByteBuffer.wrap(raw)).toString();
    } catch (CharacterCodingException ex) {
        throw new IllegalArgumentException(
                "Data is not valid UTF-8", ex);
    }
}
```

When input already arrives as a Java `String`, still check for malformed UTF-16 sequences (such as unpaired surrogates) if lossless conversion to UTF-8 is later required. Do not rely on encoders with default replacement mode when data integrity is mandatory.

## 3. Binary Data in LDAP and How It Differs from Base64

### 3.1. `byte[]` Is the Binary Value; Base64 Is a Representation

Example of a `jpegPhoto` value:

```java
import javax.naming.directory.BasicAttribute;

byte[] jpegBytes = readValidatedUploadBytes();
BasicAttribute jpegPhoto =
        new BasicAttribute("jpegPhoto", jpegBytes);
```

Here `jpegPhoto` holds raw bytes, not a Base64 string. When exported as **LDIF**, a binary value is commonly represented in Base64 using `::`:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
replace: jpegPhoto
jpegPhoto:: /9j/4AAQSkZJRgABAQ...
-
```

The line above shows only a Base64 prefix, **not a complete image**. The `::` is part of LDIF syntax, not two colons present inside the LDAP wire attribute value. In Java with `LdapTemplate`, do not Base64-encode `jpegBytes` before placing them into `BasicAttribute`.

If a JSON API accepts a Base64 field, the application must decode it **once** per contract, catch malformed Base64 errors, and then validate byte size and content. Never write a Base64 string directly into `jpegPhoto` assuming the server will decode it automatically.

### 3.2. The `;binary` Transfer Option and JNDI Binary Attributes

Certain attributes such as certificates can appear under an LDAP description like `userCertificate;binary`. This is a **binary transfer option** in LDAP, not a new Java data type; its applicability and wire representation follow schema/protocol/server rules.

The JNDI LDAP provider automatically recognizes several standard attributes as binary. For custom attributes, the JNDI environment configuration sometimes needs to list binary attribute names via `java.naming.ldap.attributes.binary`. Attribute names, attribute options, and provider detection can vary across libraries or servers. When reading back values, check the returned object type rather than assuming `get()` is always `byte[]` for every attribute.

Do not append `;binary` to arbitrary attributes just to force bytes in code. Suffixes, syntax, and transfer options must align with the attribute definition and target directory.

### 3.3. Binary Data Has No Mandatory "UTF-8 Encoding"

JPEG images, DER certificates, and custom byte streams are **octet sequences**. If byte `0xFF` appears in image data, calling `new String(bytes, UTF_8)` can emit replacement characters. Re-encoding that string back to UTF-8 will not recover the original bytes.

Do not convert a binary file into a `String` for convenient logging, validation, or LDAP submission. Preserve `byte[]` or byte streams across relevant layers; use Base64 only at **contract boundaries that require it** (such as JSON/LDIF), and do not log those values.

## 4. Validating a `jpegPhoto` Image Before Writing

For user profile photos, the sample application defines these rules:

1. Only allow updating `jpegPhoto` for a valid `uid` under `ou=people`.
2. Data must be between 4 bytes and **512 KiB**; this limit is application policy, not an LDAP standard cap.
3. Must start with the JPEG file signature: `FF D8 FF`.
4. If verifying that **the image file can actually be decoded** is required, add a check using a hardened image processor before saving; magic bytes alone are **not enough** to prove a valid JPEG.
5. Requests must never specify target attribute names, DN paths, or object classes.
6. The LDAP account modifying photos must have ACL permission for the operation; directory transport must use LDAPS or StartTLS with proper certificate verification.

### 4.1. Spring LDAP Service Example

```java
import java.util.regex.Pattern;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPhotoService {
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");
    private static final int MAX_JPEG_BYTES = 512 * 1024;

    private final LdapTemplate ldapTemplate;

    public DirectoryPhotoService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replacePhoto(String uid, byte[] upload) {
        if (uid == null || !UID.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (upload == null || upload.length < 4
                || upload.length > MAX_JPEG_BYTES) {
            throw new IllegalArgumentException(
                    "Invalid image size");
        }

        // Copy before validating and sending so we do not hold a mutable caller array.
        byte[] jpeg = upload.clone();
        validateJpegSignature(jpeg);

        // ContextSource already has base=dc=example,dc=org.
        LdapName personDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        ModificationItem replace = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("jpegPhoto", jpeg)
        );
        ldapTemplate.modifyAttributes(
                personDn, new ModificationItem[] { replace });
    }

    private static void validateJpegSignature(byte[] bytes) {
        if ((bytes[0] & 0xFF) != 0xFF
                || (bytes[1] & 0xFF) != 0xD8
                || (bytes[2] & 0xFF) != 0xFF) {
            throw new IllegalArgumentException(
                    "Image does not have expected JPEG header");
        }
    }
}
```

Execution path:

```text
Multipart/JPEG upload
   -> check byte count
   -> clone bytes
   -> check file signature + business policy
   -> check advanced image content if needed
   -> determine DN from validated uid
   -> ModificationItem(REPLACE, jpegPhoto: byte[])
   -> LdapTemplate.modifyAttributes(...)
   -> server checks ACL/schema/state
```

**Scope of the example:** `FF D8 FF` is only a minimal header check. Crafted junk data can also start with those bytes. If images are rendered to users or must satisfy security requirements, validate decodability, true format, pixel dimensions, decompressed size, CPU/memory bounds, and consider re-encoding with a controlled imaging library. Never equate magic-byte checking with malware scanning. Additionally, cloning the input avoids aliasing the caller's array, though the service still needs to manage lifecycle and avoid leaking `byte[]` across other APIs.

### 4.2. Validating Base64 Before Decoding

If an endpoint accepts JSON with a `jpegBase64` field, bound the string length before decoding, then pass the decoded bytes into the byte validator above:

```java
import java.util.Base64;

static byte[] decodePhotoBase64(String encoded) {
    // Limit before decoding to prevent excessive memory consumption.
    final int maxBase64Chars = 4 * ((512 * 1024 + 2) / 3);
    if (encoded == null || encoded.isEmpty()
            || encoded.length() > maxBase64Chars) {
        throw new IllegalArgumentException(
                "Image Base64 is empty or too long");
    }
    try {
        byte[] bytes = Base64.getDecoder().decode(encoded);
        if (bytes.length < 4 || bytes.length > 512 * 1024) {
            throw new IllegalArgumentException(
                    "Invalid image size");
        }
        return bytes;
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid image Base64 or size", ex);
    }
}
```

This helper only checks Base64 syntax and length limits; **it does not validate image content**. Always follow up by calling `replacePhoto(uid, bytes)` or a dedicated image content validator. When JSON is not explicitly required, multipart byte uploads avoid Base64's transport size overhead.

### 4.3. Deleting a Photo Differs from Writing an Empty Value

When a user wants to remove a photo, do not default to sending `jpegPhoto` with `new byte[0]`. In LDAP, **removing an attribute** and **writing a zero-length binary value** are distinct operations; the server may reject an empty value under syntax/policy rules.

```java
ModificationItem removePhoto = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("jpegPhoto")
);
ldapTemplate.modifyAttributes(
        personDn, new ModificationItem[] { removePhoto });
```

Check business and schema preconditions before deleting; if the attribute is absent, the outcome of `REMOVE` can depend on directory state and server behavior.

## 5. Safely Reading Binary Attributes into Java

When looking up a photo, the mapper should verify **attribute presence, multiplicity, data type, and size**:

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

byte[] photo = ldapTemplate.lookup(
        personDn,
        (AttributesMapper<byte[]>) attrs -> {
            Attribute jpegPhoto = attrs.get("jpegPhoto");
            if (jpegPhoto == null || jpegPhoto.size() == 0) {
                return null; // No photo.
            }
            if (jpegPhoto.size() != 1) {
                throw new IllegalStateException(
                        "jpegPhoto has multiple values outside contract");
            }
            Object value = jpegPhoto.get();
            if (!(value instanceof byte[] bytes)) {
                throw new IllegalStateException(
                        "JNDI did not return jpegPhoto as byte[]");
            }
            if (bytes.length > 512 * 1024) {
                throw new IllegalStateException(
                        "Stored photo in directory exceeds API limit");
            }
            return bytes.clone();
        }
);
```

If the result is unexpectedly a `String`, **do not convert that `String` back to bytes and treat it as original binary data**. Inspect attribute syntax, JNDI binary attribute configuration, transfer options, and provider mapping behavior. A mapper serving multiple directories may need to handle multiple representations, but any conversion must rely on a verified contract.

Do not return Base64 unless the API requires it. Over HTTP, an endpoint streaming bytes with `image/jpeg` is often cleaner than JSON Base64; configure proper security and cache headers, and enforce read permissions and personal data policies.

## 6. Certificates and Special Binary Attributes

`userCertificate` commonly stores DER-encoded X.509 certificates. Checking `bytes.length > 0` is insufficient if the application uses certificates for security decisions.

```java
import java.io.ByteArrayInputStream;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

static X509Certificate parseX509(byte[] der) {
    if (der == null || der.length == 0 || der.length > 64 * 1024) {
        throw new IllegalArgumentException(
                "Invalid certificate size");
    }
    try {
        CertificateFactory factory =
                CertificateFactory.getInstance("X.509");
        var certificate = (X509Certificate) factory
                .generateCertificate(new ByteArrayInputStream(der));
        return certificate;
    } catch (CertificateException ex) {
        throw new IllegalArgumentException(
                "Unable to parse X.509 certificate", ex);
    }
}
```

**Successful parsing does not prove a certificate is trusted.** If used for authentication/authorization, implement full verification of trust chains, signatures, validity periods, key usage, subject identity, and revocation under your security model. Uploading a certificate to LDAP does not automatically make it trusted.

For custom binary attributes, the schema may restrict syntax and multiplicity; some directories enforce separate entry or attribute size caps. Verify those constraints in a test environment rather than extrapolating from `jpegPhoto` or `userCertificate`.

## 7. Encoding in DNs, Search Filters, and LDIF Are Three Separate Concerns

When working with LDAP, three kinds of transformations are easily confused:

| Context | Example | Proper Handling |
| --- | --- | --- |
| DN/RDN | `uid=an,ou=people` | Build from components via `LdapNameBuilder`/`Rdn`; escape DN per DN syntax |
| Search filter | `(cn=Nguyễn An)` | Use `LdapQueryBuilder`, escape **assertion values** per filter syntax |
| LDIF | `jpegPhoto:: /9j/...` | Recognize Base64 as an LDIF representation; Java binary value is bytes |
| Text in attribute | `attrs.put("cn", "Nguyễn An")` | Keep `String` matching text syntax and let the LDAP provider encode it |
| Bytes in attribute | `attrs.put("jpegPhoto", bytes)` | Keep `byte[]`; do not force through UTF-8/`String` |

For example, if the input is `cn=An (QA)*`: when passed to an equality search filter, `(`, `)`, and `*` must be treated as literal data; yet length policies and query permissions still apply. DN escaping differs from filter escaping, and neither is an image encoding validator.

Do not confuse Base64 for binary values with Base64 used by LDIF to represent **a text value containing special characters**. The `::` syntax can also appear on text values requiring Base64 encoding in LDIF; it does not by itself prove an attribute is binary.

## 8. Common Errors and How to Classify Them

| Scenario | Where Detected | Appropriate Response |
| --- | --- | --- |
| JSON contains malformed Base64 | Adapter/API | Report invalid input before LDAP |
| Image file exceeds 512 KiB policy | Service validation | Block before I/O; state limit clearly |
| Byte array starts with wrong header | Service validation | Block early; do not treat format as JPEG |
| Valid header but corrupted image body | Content decoder or rendering tier | Add full-image validation; do not rely solely on header |
| `jpegPhoto` unexpectedly returns `String` | JNDI mapper/configuration | Investigate syntax/provider; do not blindly coerce bytes |
| Attribute fails syntax or server constraint | LDAP schema/server | Inspect schema and payload; may see `invalidAttributeSyntax` (21) or `constraintViolation` (19) |
| Binary attribute disallowed by object class | LDAP schema/server | May see `objectClassViolation` (65) |
| Service account lacks permission to edit photo | LDAP ACL | May see `insufficientAccessRights` (50) |
| LDAPS/StartTLS connection fails | Transport layer | Check truststore, certificate, hostname, and configuration |
| Update succeeds but response times out | Network/concurrency | Verify actual state; avoid blind write retries |

Do not turn every directory error into an "invalid encoding" message. Schema, ACL, timeout, and input errors have distinct root causes and owners. When logging, include operation, error code, data size, attribute type, and correlation ID; **never log raw images, certificates, Base64 payloads, passwords, or unnecessary personal data**.

## 9. Testing Before I/O and Against a Real Directory

### 9.1. Unit Test: Invalid Binary Data Never Touches LDAP

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryPhotoServiceTest {
    @Test
    void oversizedImageStopsBeforeLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new DirectoryPhotoService(template);

        byte[] tooLarge = new byte[512 * 1024 + 1];
        assertThrows(IllegalArgumentException.class,
                () -> service.replacePhoto("alice", tooLarge));

        verifyNoInteractions(template);
    }

    @Test
    void wrongHeaderStopsBeforeLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new DirectoryPhotoService(template);

        byte[] notJpeg = new byte[] { 0x00, 0x01, 0x02, 0x03 };
        assertThrows(IllegalArgumentException.class,
                () -> service.replacePhoto("alice", notJpeg));

        verifyNoInteractions(template);
    }
}
```

### 9.2. Unit Test: Binary Data Preserves Its `byte[]` Type

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import javax.naming.Name;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.LdapTemplate;

class PhotoPayloadTest {
    @Test
    void passesByteArrayToJndiAttribute() throws Exception {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new DirectoryPhotoService(template);

        // Minimal valid header for testing byte[] passing;
        // do not use as a complete JPEG file in production.
        byte[] sample = {
                (byte) 0xFF, (byte) 0xD8, (byte) 0xFF, 0x00
        };
        service.replacePhoto("alice", sample);

        ArgumentCaptor<ModificationItem[]> changes =
                ArgumentCaptor.forClass(ModificationItem[].class);
        verify(template).modifyAttributes(
                any(Name.class), changes.capture());

        Object stored = changes.getValue()[0]
                .getAttribute().get();
        assertArrayEquals(sample, (byte[]) stored);
    }
}
```

This unit test confirms the service does not accidentally turn the image into a `String` or Base64. It does not prove the server will accept the image, schema, or ACLs; integration tests are needed for that.

### 9.3. Recommended Test Matrix

| Case | Expected Outcome |
| --- | --- |
| Unicode name `Nguyễn An` stored in text attribute | Reads back with exact logical content; no diacritic loss |
| Malformed UTF-8 byte input | Strict decoder rejects rather than silently substituting characters |
| `null`, empty, or > 512 KiB image | Rejected before I/O |
| Image without JPEG header | Rejected before I/O |
| Valid JPEG header but corrupted file content | Advanced content validator catches it if required |
| Valid image passed as `byte[]` | Mapper/JNDI receives exact type, value unchanged |
| LDIF export then import of JPEG image | Round-trip bytes match when tools support binary properly |
| Reading `jpegPhoto` when attribute is absent | Mapper returns appropriate missing-photo state |
| Custom binary attribute unrecognized by provider | Test reveals JNDI/schema config adjustment needed |
| Deleting photo with REMOVE vs. writing `byte[0]` | Both semantics clearly distinguished |
| Schema/ACL rejects photo write | Application classifies directory error accurately |
| TLS connection fails | Not misclassified as `jpegPhoto` encoding error |

Integration tests require a dedicated directory whose schema, provider, `ContextSource`, TLS, and ACLs represent the target environment. Never use production LDAP or administrative accounts for intentionally faulty data tests.

## 10. Implementation Checklist

- [ ] Identified **each attribute's syntax** in the schema before choosing Java data types.
- [ ] Kept text attributes as `String`; never coerced text to bytes just to call LDAP.
- [ ] Kept image/certificate data as `byte[]`; never converted binary data to a UTF-8 `String`.
- [ ] Distinguished Base64 required by JSON/LDIF contracts from raw byte values.
- [ ] Validated Unicode, normalization (if applicable), disallowed characters, and length limit units.
- [ ] Used strict UTF-8 decoding when external sources provide text as raw bytes.
- [ ] Validated `null`, byte size, and true format of binary payloads before storing.
- [ ] Bounded payload size before Base64 decoding or parsing large files.
- [ ] Never treated image magic bytes as sufficient proof of file validity or safety.
- [ ] Checked binary attribute multiplicity and how the JNDI provider maps results.
- [ ] Used `LdapNameBuilder` for DNs and proper LDAP filter builders; never mixed DN/filter escaping with data encoding.
- [ ] Enforced LDAPS/StartTLS with certificate verification; controlled ACLs for sensitive attributes.
- [ ] Avoided logging binary contents, Base64, passwords, or unnecessary private data.
- [ ] Tested invalid inputs blocking before I/O; tested round-trip and schema/ACL errors on a test directory.

**Key takeaway:** Proper encoding starts with understanding **whether an attribute carries text or bytes**. Spring LDAP/JNDI handles data transport between Java and LDAP, but does not automatically verify sizes, image formats, validity of external UTF-8, or business policies. Pre-I/O checks catch mistakes early; schema, ACLs, and live state remain enforced by the LDAP server.
