# Reading Binary Data Without Arbitrary String Conversion

When working with **Spring Data LDAP**, developers do not only map `uid`, `cn`, or `mail` to `String`. A directory can store **JPEG photos**, **X.509 certificates**, **binary identifiers**, and attributes whose syntax is non-textual. Applying `new String(bytes)`, `toString()`, or forcing every LDAP value into a `String` can corrupt content, lose data, or introduce subtle bugs.

This topic guides you through reading and mapping binary data **with the proper type** via `LdapTemplate`, `AttributesMapper`, `ContextMapper`, and Spring LDAP ODM to support Spring Data LDAP repositories. The core principle is: **read `byte[]` intact, interpret bytes according to the known format and schema, and encode to text only at boundaries where genuinely required**.

After this lesson, you will be able to:

- Distinguish LDAP `String` and `byte[]` in JNDI; understand the role of attribute syntax and `;binary`.
- Read `jpegPhoto` with `AttributesMapper<byte[]>` or `DirContextOperations.getObjectAttribute(...)`.
- Declare an ODM field with `@Attribute(type = Attribute.Type.BINARY)` and handle custom binary attributes.
- Choose **Base64**, **hex**, **UTF-8**, or a specialized parser appropriately, without guessing string conversions.
- Handle missing attributes, multi-valued attributes, large photos, invalid data, and information leakage.
- Write read-write round-trip tests and byte-by-byte comparisons to catch data loss.

## 1. Reality: an LDAP entry contains both text and binary data

A sample entry in the Directory Information Tree (DIT) may contain:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
jpegPhoto:: /9j/4AAQSkZJRgABAQ...
```

In LDIF:

- `dn` is the entry's distinguished name, not image data.
- `cn`, `uid`, and `mail` are typically represented as text per their schemas.
- `jpegPhoto` holds image **octets** (bytes), not text characters.
- The **`::`** marker in LDIF indicates a value encoded in **Base64 per LDIF syntax**. It is **not** part of the attribute name, nor does it mean every LDIF value with `::` is semantically a photo or binary blob.

The `/9j/4AAQ...` example is an illustrative snippet, **not a complete JPEG image**. When the LDAP server returns it through JNDI, the application usually receives the `jpegPhoto` value as `byte[]`—not an LDIF Base64 string. Do not Base64-decode a `byte[]` already obtained directly from JNDI.

### 1.1. Common examples

| LDAP attribute | Data meaning | Typical Java representation |
| --- | --- | --- |
| `cn`, `sn`, `uid`, `mail` | Text and string identifiers | `String` |
| `jpegPhoto` | JPEG image | `byte[]` |
| `thumbnailPhoto` | Thumbnail image (server/schema dependent) | `byte[]` |
| `userCertificate;binary` | Certificate in ASN.1/DER format | `byte[]` |
| `cACertificate;binary` | CA certificate in DER encoding | `byte[]` |
| `objectGUID` (Active Directory) | AD-specific binary identifier | `byte[]`, then converted using AD GUID rules |
| Custom `customBlob` attribute | Octet string per custom schema | `byte[]` if JNDI is configured to recognize it |

**There is no rule that "every attribute can be read as a String".** The attribute name, syntax, matching rules, and JNDI provider representation choices determine the data type. Some fields have specialized binary encodings and cannot be understood by converting every byte into characters.

## 2. How does JNDI return `String` or `byte[]`?

Spring LDAP uses the **JNDI LDAP provider** to interact with the directory. When querying an entry, JNDI returns a `javax.naming.directory.Attributes` object; each `Attribute` contains one or more `Object` values.

```text
LDAP server (ber/LDAP octets)
             │
             ▼
JNDI LDAP provider
             ├── string-valued attributes -> String
             └── non-string attributes -> byte[]
             │
             ▼
Attributes / Attribute.get()
             │
             ▼
Spring LDAP AttributesMapper / ContextMapper / ODM
```

Per Oracle's JNDI documentation, the provider maintains an **internal list of common non-string attributes**, including `jpegPhoto`, `thumbnailPhoto`, and `userCertificate`; attribute names with the `;binary` option are also handled specially. Beyond the built-in list, an application can declare additional binary attributes via JNDI environment properties.

For instance, if you know a custom attribute truly has binary syntax:

```java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://directory.example.org:636");
source.setBase("dc=example,dc=org");
// Configure principal/password via a secret store outside this example.
source.setBaseEnvironmentProperties(
        Map.of("java.naming.ldap.attributes.binary",
               "customBlob objectGUID"));
```

The value of `java.naming.ldap.attributes.binary` is a **space-separated list of attribute names** per Oracle's JNDI provider; it **extends** the built-in binary list. In a real bean configuration, finish configuring bind credentials, TLS/truststore, and `ContextSource` lifecycle before use.

**Important notes:**

1. Only add attribute names that **the schema or directory documentation confirms** are binary; do not mark `cn`/`mail` as binary to work around encoding issues.
2. Adding names to the JNDI environment changes **the returned Java object type when reading**—it does not alter the schema or stored data on the server.
3. `objectGUID` is an Active Directory-specific example, **not a standard attribute present on every LDAP server**.
4. `setBaseEnvironmentProperties(...)` is a `ContextSource`-level setting; verify that all `LdapTemplate`/repository beans use this same source.
5. Other servers or JNDI providers may have different defaults and rules. Never infer the data type from a Java field name without inspecting the actual returned value.

## 3. Why are `new String(bytes)` and `bytes.toString()` wrong?

The following Java code does **not** properly read image contents:

```java
byte[] jpegBytes = /* bytes returned from LDAP */;

// WRONG: interpreting image bytes as characters using the default or an arbitrary charset.
String text1 = new String(jpegBytes);
String text2 = new String(jpegBytes, java.nio.charset.StandardCharsets.UTF_8);

// WRONG: array toString() does not display array contents.
String text3 = jpegBytes.toString();
```

| Expression | Problem |
| --- | --- |
| `new String(bytes)` | Uses the default charset or inappropriate character decoding; invalid byte sequences may be replaced |
| `new String(bytes, UTF_8)` | Only meaningful when bytes are **known** to represent valid UTF-8 text; images and DER are not UTF-8 |
| `bytes.toString()` | Produces an object descriptor string like `[B@...`, not the data |
| `Arrays.toString(bytes)` | Only a numeric debug dump of bytes, not an image format or business-usable string |
| `(String) attribute.get()` | Throws `ClassCastException` when the actual value is `byte[]` |

Converting **bytes -> String via charset -> bytes** can corrupt data if the original bytes are invalid in that charset. To preserve binary data, keep `byte[]` or use another binary type (`ByteBuffer`, stream, file) as required by the application.

### 3.1. When is converting to a string valid?

**Only when the data format specifies text with a well-defined charset.** For example, a custom attribute whose schema specifies UTF-8 JSON transmitted as octets: the application can decode via `StandardCharsets.UTF_8` after validating the schema, size limits, and decoding errors.

Conversely, `jpegPhoto` data must be **decoded as an image** (or passed as raw bytes to a renderer), and `userCertificate;binary` must be **parsed as X.509/ASN.1** if details need to be read. Converting them to UTF-8 "for easy viewing" uses the wrong representation layer.

## 4. Reading `jpegPhoto` with `AttributesMapper<byte[]>`

### 4.1. Writing a type-checking mapper

`AttributesMapper<T>` converts the `Attributes` of **each LDAP entry** into a Java value. For binary data, the type parameter `T` can directly be `byte[]`:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public final class BinaryAttributeMapper
        implements AttributesMapper<byte[]> {

    private final String attributeName;

    public BinaryAttributeMapper(String attributeName) {
        this.attributeName = attributeName;
    }

    @Override
    public byte[] mapFromAttributes(Attributes attrs) throws NamingException {
        Attribute attr = attrs.get(attributeName);
        if (attr == null || attr.size() == 0) {
            return null;
        }

        Object raw = attr.get();
        if (!(raw instanceof byte[])) {
            throw new IllegalStateException(
                    "Expected binary LDAP attribute: " + attributeName
                    + ", actual type: " + raw.getClass().getName());
        }

        // Return a copy to avoid sharing the mutable array with the JNDI layer.
        return ((byte[]) raw).clone();
    }
}
```

This is a **single-value** mapper for the attribute. Calling `Attribute#get()` selects one value and does not imply "primary value" if the LDAP attribute is multi-valued. For `jpegPhoto`, some directories/schemas allow multiple photos; handle them per business rules.

The mapper **does not construct a DN itself**. If you need to know which entry owns the photo, read by a known DN or use `ContextMapper` to retrieve the DN alongside the bytes.

### 4.2. Using `LdapTemplate.lookup` when the DN is known

Suppose `LdapContextSource` is configured with base `dc=example,dc=org`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class UserPhotoService {
    private final LdapTemplate ldapTemplate;

    public UserPhotoService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public byte[] readPhotoByUid(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(
                dn,
                new String[] {"jpegPhoto"},
                new BinaryAttributeMapper("jpegPhoto"));
    }
}
```

In this example:

- `dn` is a **relative DN** under base `dc=example,dc=org`; if users live across different OUs, resolve the exact DN first.
- `new String[] {"jpegPhoto"}` requests only **the photo attribute**, avoiding loading `objectClass`, `mail`, and unneeded fields.
- `lookup` reads a single entry by DN, unlike `search` with a filter.
- A `null` result means the mapper did not receive the photo attribute/value; it is **not enough to prove no photo exists** if ACLs or read permissions block the attribute.
- If the JNDI provider returns a `String` for an attribute expected to be binary, the mapper **reports a configuration/type error** instead of "fixing" it with `getBytes()`.

**Never let user input dictate the entire DN or attribute name directly.** `LdapNameBuilder` escapes RDN values; the application must still enforce authentication and authorization for viewing photos.

### 4.3. Reading with `search` when only a filter is known

If you need to find an entry by `mail` or `uid` in a subtree before knowing its DN, combine `LdapQueryBuilder` with the mapper:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("jpegPhoto")
        .countLimit(5)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userSuppliedUid);

List<byte[]> photos = ldapTemplate.search(
        query, new BinaryAttributeMapper("jpegPhoto"));
```

`.is(userSuppliedUid)` builds an **equality filter** with escaped values, preventing unsafe LDAP filter injection. `.countLimit(5)` limits the number of matching entries, **not** the byte size of a photo. In a large directory, a search returning `jpegPhoto` for thousands of users can quickly exhaust memory and bandwidth; **do not include photos in searches used to list users** when only `uid`/`cn` are needed.

## 5. Reading binary data with `ContextMapper`

`ContextMapper<T>` is ideal when, alongside the bytes, the application also needs the **DN** to identify the entry or inspect other attributes in the same context. With Spring LDAP's `DirContextOperations`, **`getObjectAttribute`** reads the attribute as an `Object` without forcing string conversion.

```java
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

record LocatedPhoto(String dn, byte[] imageBytes) {}

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

LocatedPhoto photo = ldapTemplate.lookup(
        dn,
        new String[] {"jpegPhoto"},
        (ContextMapper<LocatedPhoto>) context -> {
            DirContextOperations entry = (DirContextOperations) context;
            Object raw = entry.getObjectAttribute("jpegPhoto");

            if (raw == null) {
                return new LocatedPhoto(entry.getNameInNamespace(), null);
            }
            if (!(raw instanceof byte[])) {
                throw new IllegalStateException(
                        "jpegPhoto is not returned as byte[]");
            }
            return new LocatedPhoto(
                    entry.getNameInNamespace(),
                    ((byte[]) raw).clone());
        });
```

**Key points to remember:**

- `getObjectAttribute("jpegPhoto")` preserves the value's real Java type; when JNDI is configured properly, the result is `byte[]`.
- **Never** use `getStringAttribute("jpegPhoto")`: that API is for `String` attributes and can throw `ClassCastException`.
- `getDn()` usually returns the DN **relative to the context base**, whereas `getNameInNamespace()` returns the full name in the directory.
- Under default configuration, `ContextMapper` receives a `DirContextAdapter`/`DirContextOperations`; if the project replaces `DirObjectFactory`, verify the actual context type.
- A `record` holding `byte[]` **does not automatically copy the array** in its constructor or accessor. If data is retained long-term, enforce defensive copying or a truly immutable DTO class.

When an attribute has **multiple values**, `getObjectAttribute` returns only **one**. Use `getObjectAttributes("jpegPhoto")` and iterate over `Object[]`, checking `instanceof byte[]` for each element. Never use `getStringAttributes` for binary attributes.

## 6. Mapping binary fields with Spring LDAP ODM

When representing an entry as a Java entity for a **Spring Data LDAP repository**, use the ODM annotations from `org.springframework.ldap.odm.annotations`.

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(
        name = "jpegPhoto",
        type = Attribute.Type.BINARY
    )
    private byte[] jpegPhoto;

    public Person() {}

    // Add getters/setters and defensive copying for byte[] per entity design.
}
```

Example repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

**`@Attribute(type = Attribute.Type.BINARY)`** tells ODM that the attribute must be treated as **binary (`byte[]`)** rather than a string when mapping the field. This is distinct from `@Id Name dn`, which identifies the entry. `@Entry(objectClasses=...)` must also match the directory's schema.

Do not assume that placing `@Attribute(type=BINARY)` on an ODM field automatically changes the return type of **separate raw JNDI/`AttributesMapper` calls** using a different `ContextSource`. The ODM layer and JNDI binary attribute configuration serve **different roles**; for attributes not natively recognized by the provider, verify both.

### 6.1. Be careful when using repositories for list queries

If every `Person` entity carries a large `jpegPhoto`, a repository call fetching 10,000 users can download and map huge amounts of unnecessary bytes. **Never assume the repository generates a "lightweight" projection just because your API only returns user names.**

For list views, prefer queries fetching only `uid`, `cn`, and `mail`; when a client opens details or requests an avatar, use `LdapTemplate.lookup(dn, new String[]{"jpegPhoto"}, ...)` with an appropriate caching policy.

## 7. `;binary` is an LDAP attribute option, not a Java cast

LDAP supports attribute options of the form `attributeType;option`. The **`;binary`** option is specifically used to transfer certain ASN.1-encoded data, such as certificates:

```text
userCertificate;binary
cACertificate;binary
```

For a DER certificate, read the raw `byte[]`:

```java
import java.io.ByteArrayInputStream;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

byte[] derBytes = /* byte[] read from userCertificate;binary */;
CertificateFactory factory = CertificateFactory.getInstance("X.509");
X509Certificate certificate = (X509Certificate)
        factory.generateCertificate(new ByteArrayInputStream(derBytes));
```

After parsing, the application can inspect `subject`, `issuer`, validity dates, or the public key per business requirements. **Parsing successfully does not mean the certificate is trusted**: verifying trust requires validating the certificate chain, signatures, policies, revocation status, and hostname/identity when applicable.

In some directories, clients must request the attribute name **with the `;binary` option** for the server to return the expected encoding. The name/ID returned by JNDI may include the option; use the exact name required by the schema and server, inspect `Attribute.getID()` when diagnosing, and **never print certificate values** to logs.

For data like Active Directory's `objectGUID`, the bytes encode a specialized identifier format; **do not** pass them directly to `new UUID(ByteBuffer.getLong(), ...)` without accounting for AD GUID byte-ordering rules. Use a verified converter tailored to the server's format.

## 8. Base64, hex, and UTF-8: use the right boundary

### 8.1. Base64 for reversible byte-to-text transport

A JSON payload cannot carry a raw `byte[]` as an unencoded string. When an API contract requires an image as a Base64 string:

```java
import java.util.Base64;

byte[] imageBytes = /* read from LDAP */;
String base64 = Base64.getEncoder().encodeToString(imageBytes);

// When the recipient needs to decode:
byte[] restored = Base64.getDecoder().decode(base64);
```

Base64 **is a representation encoding, not encryption**. It does not conceal content. Base64 output is roughly **4/3** the size of the original bytes (before JSON and other framing overhead), making it suboptimal for transferring large photos everywhere.

If an API can serve the image directly under its security policy, use a binary response with `Content-Type: image/jpeg`; then **Base64 is unnecessary**. Only declare a MIME type after verifying the actual format and data. Never label an arbitrary blob as `image/jpeg` if the server/schema does not guarantee valid JPEG content.

### 8.2. Hex for inspecting technical metadata

Hex helps inspect leading magic bytes or compare checksums in tests:

```java
import java.util.HexFormat;

byte[] raw = new byte[] {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF};
String prefix = HexFormat.of().formatHex(raw); // "ffd8ff"
```

`HexFormat` was introduced in Java 17; on older Java versions, use a suitable library or utility. Never log entire blobs as hex in production: the original data remains recoverable and logs will bloat rapidly.

### 8.3. UTF-8 only for bytes defined as text

```java
import java.nio.charset.StandardCharsets;

// ONLY valid if the schema/data contract confirms rawUtf8 is UTF-8 text.
String actualText = new String(rawUtf8, StandardCharsets.UTF_8);
```

For external data not guaranteed to be valid, `new String(bytes, UTF_8)` replaces malformed byte sequences with replacement characters. When strict fidelity is required, use `CharsetDecoder` with `CodingErrorAction.REPORT` to catch invalid bytes rather than silently substituting them.

**Decision table:**

| Input data | Goal | Appropriate method |
| --- | --- | --- |
| `byte[]` JPEG | Render image | Keep bytes and decode with an imaging library |
| `byte[]` JPEG | Embed in a JSON text field with Base64 contract | `Base64.encodeToString` |
| `byte[]` DER certificate | Read certificate fields | `CertificateFactory` or ASN.1/X.509 parser |
| `byte[]` custom UTF-8 text with clear schema | Read text | Error-reporting `UTF-8 decoder` |
| `byte[]` AD objectGUID | Display GUID | AD-compliant GUID formatter/converter |
| `String` `cn` | Display name | Keep `String`, do not encode as Base64 |

## 9. Large payloads: size limits, memory, and responses

A `search` returning thousands of `jpegPhoto` entries can consume vast memory even if the filter is fast. Hypothetical example:

- 1 photo: 150 KiB.
- 1,000 photos: roughly 146 MiB of raw image bytes, before counting result overhead, `List` structures, and JVM allocations.
- If Base64-encoded into JSON, the text payload grows even larger.

These numbers **only illustrate size multiplication**, not a Spring LDAP benchmark.

Design principles:

1. **Fetch only needed attributes:** user listings request only `uid`/`cn`; photos load via a separate request when authorized.
2. **Bound entry counts:** use appropriate search bases/scopes, selective filters, and business-driven count limits.
3. **Validate blob sizes:** after receiving `byte[]`, reject oversized payloads per application quotas. Note that post-download validation **does not prevent** initial transfer/memory costs; enforce limits at the directory/server, API gateway, or storage architecture level.
4. **Avoid unnecessary array cloning:** defensive copying is good at ownership boundaries, but repeated copies increase peak heap usage.
5. **Choose the right response type:** serve binary HTTP responses instead of Base64 JSON for images where appropriate, while still enforcing authorization and cache controls for sensitive content.
6. **Do not retain data longer than needed:** manage TTL/caching per policy and keep sensitive blobs out of logs and traces.

Example size check:

```java
private static final int MAX_PHOTO_BYTES = 2 * 1024 * 1024;

static byte[] validatePhoto(byte[] bytes) {
    if (bytes == null) {
        return null;
    }
    if (bytes.length == 0 || bytes.length > MAX_PHOTO_BYTES) {
        throw new IllegalArgumentException("Invalid photo size");
    }
    return bytes;
}
```

The 2 MiB threshold here is an **example application policy**; adjust it to your data and environment. To validate a genuine JPEG image, do not rely solely on length or the first three magic bytes: use an image decoder/parsing library configured with resource limits and safe handling for untrusted inputs.

## 10. Security when reading photos, certificates, and sensitive values

Never assume a binary attribute is harmless simply because it is not human-readable text. Some binary attributes are identifiers, certificates, public keys, or authentication material; their contents can be sensitive or carry compliance obligations.

| Risk | Mitigation |
| --- | --- |
| API returns another user's photo | Enforce authorization by **principal/entry DN** before reading or returning bytes |
| Fetching binary data over unencrypted LDAP | Use LDAPS/StartTLS with certificate and hostname verification |
| Logging blobs or Base64 | Log attribute type, bucketed size, or error code; **never log contents** |
| Mistaking Base64 encoding for security | Independently protect transport, storage, access control, and retention |
| Spoofed image/certificate files | Validate the actual format before rendering or parsing |
| Oversized blobs exhausting heap | Cap result counts, payload sizes, request rates, and optimize streaming |
| Binary contents leaking into tracing tags | Use only low-cardinality tags; never attach bytes, Base64, or arbitrary DNs |
| Reading `userPassword` like a photo or text | Avoid querying/displaying it; handle credentials with dedicated APIs and privileges |

Never use `Arrays.toString(bytes)`, `Base64.encodeToString(bytes)`, or `HexFormat.of().formatHex(bytes)` in production logs for personal data just because it "looks readable". All of them **leak the recoverable contents**.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ClassCastException: String cannot be cast to byte[]` | JNDI does not recognize custom binary attribute or query requested a different name | Verify schema/provider, configure `java.naming.ldap.attributes.binary` |
| `ClassCastException: byte[] cannot be cast to String` | Calling `getStringAttribute` or casting `Attribute.get()` on binary data | Use `getObjectAttribute` / `byte[]` |
| Image displays garbled replacement characters | Using `new String(bytes)` with a charset | Keep raw bytes and pass to an image decoder |
| Image corrupted after encode/decode round-trip | Bytes were converted to String before Base64 or charset changed | Base64-encode **directly from original bytes** |
| `byte[].toString()` outputs `[B@...` | Printing Java's array descriptor instead of data | Use a proper parser/encoder |
| `jpegPhoto` returns `null` | Attribute absent, not requested, hidden by ACL, or wrong entry | Verify DN, returned attributes, permissions, and schema |
| Photo swapped with another photo | Multi-valued attribute read via single value assuming order | Read all values or define explicit business rules |
| `@Attribute(type=BINARY)` set, yet custom mapper still returns String | ODM annotation does not alter separate JNDI read paths | Inspect ODM layer and JNDI environment configuration separately |
| Huge JSON responses and heap spikes | Fetching `jpegPhoto` for user lists plus Base64 overhead | Separate image and list endpoints; limit results |
| Certificate parse error | Bytes are not valid DER/X.509 | Check `;binary` name, schema, and parser |
| `objectGUID` displays incorrectly | Incorrect AD byte ordering | Use a dedicated GUID converter |
| Attribute readable by admin but not by service account | Different ACL/operational attribute policies | Test permissions and responses with the actual principal |

## 12. Testing to detect binary data loss

Combine **unit tests** for mappers with **integration tests** against a real or embedded directory supporting the proper schema.

### 12.1. Unit test: bytes remain intact after mapping

```java
import java.util.Arrays;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

byte[] expected = {
    (byte) 0xFF, (byte) 0xD8, (byte) 0xFF,
    (byte) 0xE0, (byte) 0x00, (byte) 0x10
};
Attributes attrs = new BasicAttributes(true);
attrs.put("jpegPhoto", expected);

byte[] actual =
        new BinaryAttributeMapper("jpegPhoto").mapFromAttributes(attrs);

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("Binary LDAP mapping modified the bytes");
}
if (expected == actual) {
    throw new AssertionError("Expected defensive copy, got same array");
}
```

This byte sample **is not a complete valid JPEG file**; it only tests **byte-for-byte mapping**, not image decoding.

### 12.2. Unit test: handling missing and mismatched types

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

Attributes missing = new BasicAttributes(true);
if (new BinaryAttributeMapper("jpegPhoto")
        .mapFromAttributes(missing) != null) {
    throw new AssertionError("Expected missing photo to be null");
}

Attributes wrongType = new BasicAttributes(true);
wrongType.put("jpegPhoto", "not binary");

try {
    new BinaryAttributeMapper("jpegPhoto")
            .mapFromAttributes(wrongType);
    throw new AssertionError("Expected type mismatch");
} catch (IllegalStateException expected) {
    // Mismatched JNDI/schema configuration must be detected.
}
```

Do not write mappers that automatically call `((String) value).getBytes(...)` just to make type-mismatch tests pass, as that masks underlying data errors.

### 12.3. Integration testing with a directory

In a test directory, carry out these steps:

1. **Create a valid entry:** with DN and required `inetOrgPerson` attributes; attach `jpegPhoto` using synthetic image bytes valid for the schema/server.
2. **Read by DN:** use `LdapTemplate.lookup` with returned attributes containing only `jpegPhoto`; assert `byte[]` matches the original bytes.
3. **Read via search:** query by `uid` and map `jpegPhoto` with `AttributesMapper`, confirming the right entry is returned.
4. **Read via ContextMapper:** use `getObjectAttribute` and retrieve the DN; verify no cast to String occurs.
5. **Read via ODM:** verify `@Attribute(type=BINARY) byte[]` maps properly against the real schema.
6. **Missing photo/ACL:** create an entry without `jpegPhoto` and test with a restricted principal; verify code neither throws NPE nor leaks photos.
7. **Custom attribute type mismatch:** test a custom binary attribute without JNDI configuration, then add `java.naming.ldap.attributes.binary` and verify the received object type.
8. **Multi-valued:** if the schema allows, store two binary values and verify code does not assume order.
9. **Malformed/oversized data:** test invalid format, empty bytes, and oversized payloads; confirm error messages omit blob data.
10. **Read-write round-trip comparison:** when authorized and required to write back, use `Arrays.equals(original, reread)` to ensure zero byte corruption.

Use least-privilege test accounts, valid LDAPS/TLS, and synthetic data; never fetch or log real users' photos or certificates purely for testing.

## 13. Self-practice

**Question 1.** Why is reading `jpegPhoto` via `new String((byte[]) attr.get(), UTF_8)` incorrect?

*Hint:* JPEG is binary data, not UTF-8 text. Charset decoding can corrupt bytes and never produces a usable image object.

**Question 2.** `Attribute.get()` returns a `String` for a `customBlob` attribute confirmed to be binary. Should you fix the mapper with `getBytes()`?

*Hint:* No. Check the JNDI binary attribute configuration and server schema; never pretend to recover exact bytes from a misinterpreted String.

**Question 3.** A JSON API needs to send an image to a web client. When is Base64 appropriate? Does it protect the contents?

*Hint:* Base64 fits when the JSON contract requires representing bytes as a reversible String. It is **not encryption**; authorization and secure transport are still required.

**Question 4.** Why is `getStringAttribute("jpegPhoto")` the wrong choice while `getObjectAttribute("jpegPhoto")` is better?

*Hint:* The String helper assumes the value is a `String`. The Object helper preserves the `byte[]` returned by JNDI.

**Question 5.** A repository returns 5,000 `Person` entities, each carrying `jpegPhoto`. How would you redesign the query?

*Hint:* Read listings with only the required attributes; split photo retrieval into a dedicated lookup by DN with size limits and proper authorization.

**Question 6.** `userCertificate;binary` returns `byte[]`. Can those bytes immediately be trusted as a valid certificate?

*Hint:* No. You must parse them as X.509 and perform trust chain and policy validation.

**Question 7.** In LDIF, does `jpegPhoto:: ...` mean you need to call `Base64.decode(...)` again after `Attribute.get()`?

*Hint:* No. `::` is LDIF's Base64 representation syntax; JNDI already returns the decoded raw binary `byte[]`.

## 14. Summary

- **Binary data must be handled as bytes**, never blindly converted to `String` or read via `getStringAttribute`.
- **JNDI** decides whether many values arrive as `String` or `byte[]` based on its binary attribute list/syntax; `java.naming.ldap.attributes.binary` registers custom binary names.
- **`AttributesMapper<byte[]>`** and **`ContextMapper` with `getObjectAttribute`** read binary types safely; check for nulls, multi-valued entries, and access permissions.
- **ODM** uses `@Attribute(type = Attribute.Type.BINARY)` for `byte[]` fields; configure JNDI separately when reading through non-ODM APIs.
- **Base64 and hex are byte representations**, not security encryption; UTF-8 applies only to data truly defined as text with a known charset.
- For photos and certificates, validate formats, sizes, and authorization, and keep sensitive data out of logs. **Byte-for-byte unit tests** directly catch conversion bugs.

**References:**

- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Attribute`, binary fields, and type conversion.
- [Spring LDAP API — Attribute annotation](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Attribute.html): `type = Attribute.Type.BINARY`.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `lookup` with returned attributes and `AttributesMapper`/`ContextMapper`.
- [Spring LDAP API — DirContextAdapter](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): `getObjectAttribute`, `getObjectAttributes`.
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setBaseEnvironmentProperties`.
- [Oracle JNDI LDAP Provider — Binary Attribute Handling](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/attrs.html): default binary names, `;binary`, and `java.naming.ldap.attributes.binary`.
- [Oracle JNDI LDAP Provider Guidelines](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap-gl.html): LDAP-specific environment properties.
- [RFC 2849 — LDAP Data Interchange Format](https://www.rfc-editor.org/rfc/rfc2849): LDIF `::` representation.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attribute syntax, schema, and DIT.
