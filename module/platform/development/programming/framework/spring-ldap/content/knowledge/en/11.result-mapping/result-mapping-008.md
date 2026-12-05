# Mapping Binary Attributes and Null Values

In **Spring LDAP**, `LdapTemplate.search(...)` or `lookup(...)` typically returns entries as LDAP/JNDI attributes. Some attributes are text, such as `uid`, `cn`, and `mail`; others can carry **binary data** such as `jpegPhoto` or X.509 certificates. Meanwhile, an attribute may **not appear in the result**, even when it actually exists on the server, if it was omitted from the projection or the LDAP account lacks read permission.

When mapping to Java domain objects, two seemingly small questions carry big consequences: **"Is this value a `byte[]`?"** and **"Does `null` truly mean the attribute does not exist?"**. If handled carelessly, the application can corrupt photos/certificates, confuse missing data with empty data, hide permission errors, or return byte arrays mutable by external callers.

This lesson belongs to the **Result Mapping** chapter in the **SPRING_LDAP** module, focusing on `AttributesMapper`, `ContextMapper`, `DirContextOperations`, binary attribute mapping, missing/empty value policies, defensive copying, attribute projection in searches, and testing against a real LDAP server. These principles also help when using `LdapClient` or LDAP ODM to read entries through a `ContextSource` configured with TLS, pooling, and bind identity.

## 1. Sample Data: Text, Multivalued, and Binary

Suppose the directory has the following employee:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
mail: linh.work@example.org
~~~

This record does not yet have `jpegPhoto`. Another employee record might store a JPEG photo as octets, though **you should never write raw JPEG data as an ordinary plain-text string** in LDIF. In LDIF, binary values are typically encoded in **base64 after a double colon `::`**:

~~~ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
jpegPhoto:: /9j/4AAQSkZJRgABAQ==
~~~

The value after `::` in the example is an **illustrative base64 snippet**, not a complete production JPEG image. Upon importing LDIF, the LDAP server stores data according to **the attribute's type/syntax**, which does not mean the JNDI client receives the raw base64 string from the LDIF.

| Attribute | LDAP Data | Common Java Type | Points to Watch |
| --- | --- | --- | --- |
| `uid` | Text, single or multivalued depending on schema | `String` | Specify required attributes in the DTO |
| `cn` | Text | `String` | May be missing in response due to projection/ACL |
| `mail` | May be multivalued | `String[]` or list | Do not default to picking the first element |
| `jpegPhoto` | Binary octets | `byte[]` when provider is properly configured/aware | Never decode arbitrarily to `String` |
| `userCertificate;binary` | Binary certificate, depending on server and attribute request | `byte[]` or binary values | Names with the `;binary` option must match provider/server |
| `objectGUID` | Server-specific binary on certain LDAP servers like Active Directory | `byte[]` | Format and interpretation are product-specific |

Because schemas and JNDI providers vary, **never assert that every binary attribute on every server is always returned as `byte[]`**. Verify the actual runtime object type, provider configuration, and attribute request syntax.

## 2. Three Easily Confused States: Missing, Empty, and Populated

Distinguish the following:

| State in Mapper Object | Example | What Can Be Concluded |
| --- | --- | --- |
| **Absent from result** | `attributes.get("jpegPhoto") == null` | The response did not provide this attribute |
| **Zero-length binary value** | A `byte[]` with `length == 0`, if allowed by source/schema | An empty payload exists at the Java layer; **not the same as `null`** |
| **Non-empty binary payload** | `byte[]` with `length > 0` | Octet data present to interpret per attribute type |
| **Unexpected value type** | Reading a `String` where the mapper expects `byte[]` | Mapping, provider, or schema-contract issue |
| **LDAP operation failed** | Insufficient permissions, timeout, TLS, referral | Cannot conclude presence/absence from an invalid/failed response |

In particular, **"absent from result" does not prove "does not exist on the LDAP server"**. There are at least three causes: the entry genuinely lacks the attribute, the query did not request that field, or the bind account's read permissions forbid returning it. Some servers also apply custom policies when returning restricted attributes.

For `jpegPhoto`, a zero-length byte array is **not a valid JPEG**; an image-displaying application should treat it as invalid data or handle it per a specific policy. Depending on schema, the server may reject empty octet values upfront. Even so, **at the mapping and test layers**, distinguishing `null` from `byte[0]` remains important.

### 2.1. `null` Is Not "LDAP NULL"

Standard LDAP models **an attribute having or not having returned values**, rather than using a `NULL` marker the way a SQL column can hold `NULL`. In Java APIs, `null` usually indicates the mapper **could not obtain a value** at read time.

Example:

~~~java
Object raw = entry.getObjectAttribute("jpegPhoto");

if (raw == null) {
    // No jpegPhoto value in the result received by the mapper.
    // Cannot conclude the reason yet.
}
~~~

If business logic needs to know **why** data is missing, the mapper alone is usually not enough. You must examine the query's requested attributes, ACL permissions, schema, and actual server results. Never assume `raw == null` means "user has not uploaded a photo" and persist that permanently.

## 3. Reading Attributes from JNDI and Spring LDAP

Spring LDAP provides two key mapping callbacks:

- **`AttributesMapper<T>`** receives `javax.naming.directory.Attributes`; ideal when only attribute values are needed.
- **`ContextMapper<T>`** receives a context object (typically `DirContextOperations`), allowing you to read both attributes and the entry's name.

Minimal `ContextMapper` example:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<Object> photoMapper = context -> {
    DirContextOperations entry = (DirContextOperations) context;
    return entry.getObjectAttribute("jpegPhoto");
};
~~~

The returned value is `Object`, so **you must check its type** before treating it as a JPEG, certificate, or other binary payload. The snippet above illustrates the API only; never return raw `Object` to a controller.

Similarly, with `AttributesMapper`:

~~~java
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<Object> photoMapper = attrs -> {
    Attribute photo = attrs.get("jpegPhoto");
    return photo == null ? null : photo.get();
};
~~~

`Attribute.get()` can throw `NamingException`. `AttributesMapper.mapFromAttributes` is designed to propagate this exception, while values should normally be converted into DTOs directly inside the callback.

### 3.1. When to Choose Which Mapper?

| Need | Suitable Option |
| --- | --- |
| Read only `uid` and `jpegPhoto` | `AttributesMapper` is sufficient |
| Need the entry's DN along with the photo | `ContextMapper` and `DirContextOperations.getDn()` |
| Map directly to an ODM entity | LDAP ODM mapping mechanism if suitable |
| Need a fluent query API | `LdapClient` in supported versions, though binary/null rules still require handling |
| Read with specialized JNDI controls | Use appropriate low-level APIs/callbacks, not by default for every search |

**Do not retain `DirContextOperations` or a JNDI context inside a DTO.** The mapper should build independent Java data before `LdapTemplate` finishes the operation and releases the context.

## 4. Building DTOs Without Exposing Mutable `byte[]` Arrays

Java arrays are **mutable**. If a DTO keeps a direct `byte[]` reference and a getter returns the same array, external code can mutate the DTO's photo/certificate without going through validation.

The solution is **defensive copying** both on construction and on retrieval. Example of a domain object with an optional photo:

~~~java
import java.util.Objects;
import java.util.Optional;

public final class EmployeeAvatar {
    private final String uid;
    private final byte[] jpegPhoto; // null = absent in the result.

    public EmployeeAvatar(String uid, byte[] jpegPhoto) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("Invalid uid");
        }
        this.uid = uid;
        this.jpegPhoto = jpegPhoto == null
                ? null
                : jpegPhoto.clone();
    }

    public String uid() {
        return uid;
    }

    public Optional<byte[]> jpegPhoto() {
        return jpegPhoto == null
                ? Optional.empty()
                : Optional.of(jpegPhoto.clone());
    }

    public boolean hasPhoto() {
        return jpegPhoto != null;
    }

    public int photoSize() {
        return jpegPhoto == null ? 0 : jpegPhoto.length;
    }
}
~~~

Using `Optional.empty()` signals to callers that no value was present in the result. The `hasPhoto()` method also distinguishes `null` from a zero-length array, whereas `photoSize()` returns `0` for both and therefore **cannot be used alone to infer state**.

Example:

~~~java
byte[] bytes = {1, 2, 3};
EmployeeAvatar avatar = new EmployeeAvatar("linh", bytes);

bytes[0] = 99; // Does not mutate the array inside avatar.

byte[] copied = avatar.jpegPhoto().orElseThrow();
copied[1] = 88; // Also does not mutate the array inside avatar.
~~~

If you use a Java `record` with a `byte[]` field, you must **write defensive copies yourself** in the compact constructor and accessor; records do not make arrays immutable automatically. Similarly, `List.copyOf(...)` on a `List<byte[]>` copies only the list structure, **not each individual byte array**.

### 4.1. Do Not Return Binary Photos in Every JSON Response

For directory APIs, it is generally best to separate:

- Employee list API: returns only `uid`, `cn`, and allowed photo metadata.
- Dedicated photo endpoint: returns validated bytes with the proper content type, authorization checks, and cache policies.
- Internal certificate API: returns data only per business need and access permissions.

Sending hundreds of photos in a single JSON payload inflates bandwidth and memory; some serializers also base64-encode `byte[]`, enlarging the payload further. **Base64 is a data representation**, not security encryption, compression, or a substitute for TLS.

## 5. Writing a `ContextMapper` for an Optional Photo

Example mapper with explicit validation for data type, length, and `null`:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class EmployeeAvatarMapper
        implements ContextMapper<EmployeeAvatar> {

    private static final int MAX_PHOTO_BYTES = 1_000_000;

    @Override
    public EmployeeAvatar mapFromContext(Object context) {
        DirContextOperations entry = (DirContextOperations) context;

        String uid = entry.getStringAttribute("uid");
        if (uid == null || uid.isBlank()) {
            throw new IllegalStateException(
                    "LDAP entry is missing uid in mapping result");
        }

        Object raw = entry.getObjectAttribute("jpegPhoto");

        if (raw == null) {
            return new EmployeeAvatar(uid, null);
        }

        if (!(raw instanceof byte[] bytes)) {
            throw new IllegalStateException(
                    "jpegPhoto is not of type byte[] under the current configuration");
        }

        if (bytes.length == 0) {
            throw new IllegalStateException(
                    "jpegPhoto is empty, not valid JPEG content");
        }

        if (bytes.length > MAX_PHOTO_BYTES) {
            throw new IllegalStateException("jpegPhoto exceeds application limit");
        }

        return new EmployeeAvatar(uid, bytes);
    }
}
~~~

**The 1 MB limit is solely an illustrative policy.** It blocks the DTO from holding an oversized payload after reading, yet **does not stop the LDAP server from sending that payload over the wire before the mapper checks it**. To reduce load, control requested attributes, image-loading workflows, and server policies; standard LDAP searches have no equivalent automatic "truncate `byte[]` at 1 MB" feature.

Design choices:

1. `uid` is required for the example DTO; if missing, fail explicitly instead of creating an ambiguous `EmployeeAvatar`.
2. Absent `jpegPhoto` in the result maps to `null` inside the DTO and `Optional.empty()` when read.
3. `byte[0]` is rejected as an invalid JPEG image per business rules.
4. Non-`byte[]` types are rejected instead of calling `toString()`/`getBytes()`.
5. The array is cloned in the constructor rather than keeping a mutable reference supplied by the mapper/JNDI.

**An important limitation:** this mapper **does not validate full JPEG format compliance**. An arbitrary non-empty byte array could still be a corrupted image or non-JPEG payload. Whenever images are processed or served to users, verify the format with an image library, enforce pixel dimension limits, and handle safely.

### 5.1. Do Not Convert Binary to Text Arbitrarily

The snippet below corrupts data when bytes do not represent valid text in that charset:

~~~java
// Do not use to turn photos/certificates into text content.
String wrong = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
~~~

Likewise, calling `someString.getBytes()` cannot recover the original `byte[]` once the data was wrongly converted into a string. For JPEGs, keep raw bytes; for certificates, run a certificate parser on the bytes; for **genuinely textual** data, decode only when the schema/contract specifies the charset explicitly.

## 6. What If a Binary Attribute Has Multiple Values?

Not all binary attributes are single-valued. A certificate attribute may hold multiple values; calling `getObjectAttribute(...)` or `Attribute.get()` once may return **only one value** and discard the rest.

When all values are needed, work with `Attribute.getAll()` and clone each `byte[]`:

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.DirContextOperations;

public final class BinaryAttributeValues {
    private BinaryAttributeValues() {}

    public static List<byte[]> readAll(
            DirContextOperations entry, String attributeName) {

        Attribute attribute = entry.getAttributes().get(attributeName);
        if (attribute == null) {
            return List.of();
        }

        List<byte[]> values = new ArrayList<>();
        try {
            NamingEnumeration<?> items = attribute.getAll();
            try {
                while (items.hasMore()) {
                    Object raw = items.next();
                    if (!(raw instanceof byte[] bytes)) {
                        throw new IllegalStateException(
                                "Wrong binary attribute type: " + attributeName);
                    }
                    values.add(bytes.clone());
                }
            } finally {
                items.close();
            }
        } catch (NamingException error) {
            throw new IllegalStateException(
                    "Failed to read binary attribute values", error);
        }

        return List.copyOf(values);
    }
}
~~~

Notes:

- Pass `attributeName` from an **application-controlled allowlist**; never let clients request arbitrary sensitive LDAP attributes.
- The returned list is structurally unmodifiable, yet **its `byte[]` elements remain mutable** if accessed directly. When storing `List<byte[]>` in a long-lived domain object, copy on input **and** return copies on output.
- Data may be multivalued, yet **LDAP value order should not be treated as business order** unless the schema defines it.
- JNDI `NamingEnumeration` should be closed in `finally`; `LdapTemplate` manages its own context, which does not excuse callbacks from closing auxiliary resources.

### 6.1. Certificate Attributes and Options

LDAP may require `userCertificate;binary` in the requested attribute list, depending on schema, server, and provider. Never assume requesting `userCertificate` and `userCertificate;binary` always behaves identically.

For data that is genuinely a DER-encoded X.509 certificate, a dedicated parsing step can be used:

~~~java
import java.io.ByteArrayInputStream;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

public final class CertificateParser {
    private CertificateParser() {}

    public static X509Certificate parseDer(byte[] encoded) throws Exception {
        if (encoded == null || encoded.length == 0) {
            throw new IllegalArgumentException("Missing certificate data");
        }
        CertificateFactory factory =
                CertificateFactory.getInstance("X.509");
        return (X509Certificate) factory.generateCertificate(
                new ByteArrayInputStream(encoded));
    }
}
~~~

`CertificateFactory` verifies the certificate's **syntax and parseability**, which **does not mean the certificate is trusted**. If certificates are used for authentication, verify the trust chain, validity period, key usage, revocation per policy, and user identity. Never treat "parseable" as "authorized".

## 7. Configuring JNDI Binary Attributes and Runtime Type Checks

The JNDI LDAP provider can infer binary attributes from schemas/attribute names or custom settings. In some scenarios, you must declare which attribute names the provider should return in binary form via the environment property `java.naming.ldap.attributes.binary` (specific to the JDK JNDI LDAP provider).

Illustrative configuration example:

~~~java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://directory.example.org:636");
source.setBase("dc=example,dc=org");
source.setBaseEnvironmentProperties(Map.of(
        "java.naming.ldap.attributes.binary",
        "jpegPhoto userCertificate objectGUID"
));
// Bind identity, secret, and TLS trust settings still require separate configuration.
~~~

**Never copy the list above mechanically.** Attribute sets and `;binary` option naming vary by directory server, schema, and JNDI provider. Some attributes are already recognized as binary by the provider without extra configuration. Verify the exact attributes needed, how the server returns them, and the version in use.

In the application, include checks or integration tests to confirm:

~~~java
Object value = entry.getObjectAttribute("jpegPhoto");
if (value != null && !(value instanceof byte[])) {
    throw new IllegalStateException("Binary attribute was not mapped to byte[]");
}
~~~

Never use `String.valueOf(value)` to "patch over" a binary type mismatch. If the server returns a `String` for an attribute that should be binary, fix the configuration/attribute request and re-test instead of guessing string encodings.

When using **LDAP ODM** or `LdapClient`, verify the binary conversion support of your library version; the framework cannot automatically know whether a custom attribute should be handled as an image, certificate, or binary identifier unless schema and mapping specify it clearly.

## 8. `LdapTemplate` Queries Must Request the Right Attributes

A mapper can only read values returned by the search or lookup. With an `LdapContextSource` whose base is `dc=example,dc=org`, a dedicated photo-loading query can be written as:

~~~java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeAvatarRepository {
    private final LdapTemplate template;
    private final EmployeeAvatarMapper mapper = new EmployeeAvatarMapper();

    public EmployeeAvatarRepository(LdapTemplate template) {
        this.template = template;
    }

    public List<EmployeeAvatar> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(10)
                .timeLimit(2000)
                .attributes("uid", "jpegPhoto")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return template.search(query, mapper);
    }
}
~~~

**Four things to understand:**

1. **Base DN:** `ou=people` is interpreted relative to `ContextSource` base `dc=example,dc=org`. If the source base changes to `ou=people`, adjust the query accordingly.
2. **Filter:** `.is(uid)` expresses equality with escaped input values, preventing unescaped string concatenation that causes LDAP injection.
3. **Projection:** `attributes("uid", "jpegPhoto")` requests all fields needed by the mapper; if `jpegPhoto` is omitted, the mapper will see a missing value even when the entry has a photo.
4. **Limit/timeout:** entry count and search time limits are requested by the client. The server also enforces its own limits; truncated results must never be treated as complete data.

**Important for large payloads:** The query above can download photos for every matching entry. When building a directory listing page, a **two-step** approach is usually better: search minimal metadata to list employees, then fetch a single user's photo after checking authorization. This avoids transferring unnecessary binary payloads.

### 8.1. `lookup` vs `search`

If the DN is already known from a reliable naming rule, `LdapTemplate.lookup` reads a single specific entry instead of searching multiple entries by filter. For example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

EmployeeAvatar avatar = template.lookup(relativeDn, mapper);
~~~

In configurations with a base, pass the appropriate **relative DN** to avoid duplicating the suffix. Depending on the `lookup` overload and Spring LDAP version, you can specify the attribute set to return; prefer a small projection when only the photo is needed.

`lookup` returns the entry or throws an exception; it does not authenticate the user. When a DN does not exist, distinguish `NameNotFoundException` from insufficient permissions, invalid TLS, bind failure, or timeout.

## 9. Null-Value Policies for Domains and APIs

Not every application wants to represent "no photo" as `null`. You can choose a more expressive model:

| Domain/API | Representation | When Suitable |
| --- | --- | --- |
| `Optional<byte[]>` | Absent or data present | Service reading optional data; remember defensive copy |
| Nullable `byte[]` | Distinguished via clear contract | Simple internal DTO, while avoiding mutable getters |
| Status `enum` + payload | `NOT_RETURNED`, `PRESENT`, `INVALID` | Need to distinguish projection/policy from data |
| `List<byte[]>` | Multiple binary values | Multivalued certificate attributes |
| Metadata DTO + photo URL | Returns only authorized references | Directory APIs and separate file-serving systems |

Note: **`NOT_RETURNED` cannot identify the cause** if the mapper inspects only the entry without knowing the query. To distinguish "not requested" from "requested but not returned", the repository layer must supply projection/query metadata. Even when requested, never guess whether it was hidden by ACLs or missing on the entry unless the server provides enough information to tell.

Example of a dedicated status enum:

~~~java
public enum PhotoMappingStatus {
    NOT_RETURNED,   // No value in response; cause undetermined.
    PRESENT,        // byte[] present conforming to policy.
    INVALID         // Value present but wrong type/invalid.
}
~~~

In the `EmployeeAvatarMapper` example from section 5, the policy is **fail-fast for empty or wrongly typed photos** instead of passing `INVALID` down to the API. Both approaches can be valid; what matters is **a consistent contract** without hiding corrupt data.

### 9.1. Null, Empty, and Default Values

Error-prone patterns:

~~~java
// Do not replace every missing attribute with empty byte data.
byte[] photo = raw == null ? new byte[0] : (byte[]) raw;

// Do not turn byte[] into String for comparison or DB storage.
String photoText = String.valueOf(raw);
~~~

In the first line, the application loses the ability to tell "no photo" apart from "empty array". The second line produces an object descriptor string such as `[B@...` rather than image content.

If the system genuinely wants a **default avatar**, decide that at the presentation layer or image-serving API rather than injecting fake bytes in the domain mapper and misleading consumers into thinking the LDAP entry holds an image.

## 10. Testing the Mapper with `DirContextAdapter`

`DirContextAdapter` can simulate `DirContextOperations` at the Java layer, enabling mapping tests without calling an LDAP server.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

class EmployeeAvatarMapperTest {
    private final EmployeeAvatarMapper mapper = new EmployeeAvatarMapper();

    private DirContextAdapter entry() {
        DirContextAdapter entry = new DirContextAdapter(
                LdapNameBuilder.newInstance("uid=linh,ou=people").build());
        entry.setAttributeValue("uid", "linh");
        return entry;
    }

    @Test
    void missingPhotoBecomesEmptyOptional() {
        EmployeeAvatar avatar = mapper.mapFromContext(entry());
        assertTrue(avatar.jpegPhoto().isEmpty());
        assertFalse(avatar.hasPhoto());
    }

    @Test
    void mapsBytesAndProtectsAgainstMutation() {
        DirContextAdapter entry = entry();
        byte[] original = {1, 2, 3};
        entry.setAttributeValue("jpegPhoto", original);

        EmployeeAvatar avatar = mapper.mapFromContext(entry);
        original[0] = 99;

        assertArrayEquals(
                new byte[] {1, 2, 3},
                avatar.jpegPhoto().orElseThrow());

        byte[] clientCopy = avatar.jpegPhoto().orElseThrow();
        clientCopy[1] = 88;

        assertArrayEquals(
                new byte[] {1, 2, 3},
                avatar.jpegPhoto().orElseThrow());
    }

    @Test
    void emptyBinaryPayloadIsRejectedByPhotoPolicy() {
        DirContextAdapter entry = entry();
        entry.setAttributeValue("jpegPhoto", new byte[0]);

        assertThrows(IllegalStateException.class,
                () -> mapper.mapFromContext(entry));
    }

    @Test
    void textInsteadOfBinaryIsRejected() {
        DirContextAdapter entry = entry();
        entry.setAttributeValue("jpegPhoto", "not really an image");

        assertThrows(IllegalStateException.class,
                () -> mapper.mapFromContext(entry));
    }

    @Test
    void requiredUidMustBeAvailable() {
        DirContextAdapter entry = new DirContextAdapter(
                LdapNameBuilder.newInstance("uid=unknown,ou=people").build());

        assertThrows(IllegalStateException.class,
                () -> mapper.mapFromContext(entry));
    }
}
~~~

This suite tests the differences between **missing**, **zero-length**, **wrong type**, and **valid binary `byte[]`**, while also confirming the DTO does not expose mutable arrays. The bytes `{1,2,3}` are strictly a payload for **mapping unit tests**, not real JPEG data. To test image-processing steps, supply a valid JPEG fixture.

These are **pure Java** tests. They do not prove the JNDI provider actually returns `jpegPhoto` as `byte[]`, that the schema allows storing photos, or that the server enforces ACLs properly. Integration tests must complement them.

## 11. Integration Testing and Error Handling When Reading Binary Data

### 11.1. Integration Matrix

Prepare a test LDAP server, a read account with least-privilege ACLs, base `dc=example,dc=org`, and test employee entries. Never use real user photos or sensitive certificates for test data.

| Case | Setup | Expectation |
| --- | --- | --- |
| A | Query requests `uid` and `jpegPhoto`; entry has a valid photo | Mapper receives `byte[]` and creates DTO properly |
| B | Entry lacks `jpegPhoto` | Mapper returns missing status per contract |
| C | Query returns only `uid`, omitting `jpegPhoto` | Mapper also sees it missing; do not conclude entry lacks a photo |
| D | Bind account cannot read `jpegPhoto` | Result constrained by ACL; app does not fabricate a reason |
| E | JNDI returns binary attribute as an unexpected type | Test catches type mismatch; inspect provider config |
| F | Binary payload exceeds application limit | Mapper rejects after receiving; records non-sensitive metric |
| G | Certificate attribute is multivalued | Mapper reads all values without relying on order |
| H | Wrong DN/OU base | Lookup/search errors classified separately |
| I | LDAP TLS or bind account fails | Returns infrastructure/authentication error, not "no photo" |
| J | Search hits size/time limit or referral | Partial results are not treated as complete data |
| K | Photo contains invalid bytes | Dedicated image validation catches corrupt payload |
| L | DTO byte array accessed across multiple threads | No mutation leakage through domain APIs |

Use only a **test server** to create/delete fixtures or adjust ACLs. Disruptive tests simulating connection/configuration failures must never run against a production directory.

### 11.2. Errors Must Not Be Collapsed into `null`

| Scenario | Expected Behavior |
| --- | --- |
| `jpegPhoto` absent in a successful result | Return `Optional.empty()` or status per contract |
| Required `uid` missing | Report mapping error; investigate projection/schema/ACL |
| `String` returned instead of `byte[]` | Report mapping/provider error; do not guess charset conversion |
| LDAP reports `NameNotFoundException` | Distinguish non-existent DN from missing attribute |
| LDAP reports insufficient permissions | Report appropriate authorization/ACL error |
| Server unreachable or TLS mismatch | Report infrastructure error; do not pretend entry lacks photo |
| Search truncated by size/time limit | Record incompleteness; do not use for negative conclusions |
| JPEG bytes fail decoding | Handle as invalid image data; do not serve corrupted images publicly |

In Spring LDAP, `LdapTemplate` typically translates JNDI failures into Spring's LDAP data access exception hierarchy. Never catch every `RuntimeException` and return `null`, because doing so erases the difference between **optional data** and **failed access**.

## 12. Security and Operations When Handling Photos/Certificates

Binary attributes can contain personal data or security-critical material, so reading pipelines should follow these rules:

- **Least privilege:** service accounts read only required attributes/OUs. Never grant read permission on certificates, photos, or sensitive attributes if features do not need them.
- **Verified TLS:** use LDAPS/StartTLS per policy; verify CA and hostname. Never drop down to unencrypted channels just for debugging.
- **Never log binary contents:** never put base64 photos, certificates, tokens, passwords, or full entries into logs, exception messages, or metric labels.
- **Limit payload sizes:** avoid loading unnecessary media; separate image endpoints, cap entry counts, and enforce request/memory limits.
- **Defensive copying:** prevent photo/certificate byte arrays from unintended mutation after mapping.
- **Format validation:** a matching `byte[]` type does not prove a JPEG is safe or a certificate is trusted.
- **Appropriate caching:** image data can be updated or revoked; apply caching rules aligned with authorization and privacy.
- **Distinguish authentication:** looking up a binary attribute does not authenticate the caller; permission to view photos is decided independently by the application and LDAP server.

Pooling on `ContextSource` enables connection reuse but does not replace protecting **bind identities** and lifecycles. Mappers must not retain `DirContextOperations` or connections. When referrals occur, never automatically forward credentials to untrusted servers merely to fetch missing binary data.

## 13. Hands-On Exercise

**Scenario:** An employee directory API needs to display names and an icon showing whether an employee has a photo. Users are allowed to open the photo when viewing a profile, yet the listing page displays hundreds of people and must not load full photos.

**Requirements:**

1. Create a metadata query returning only `uid`, `cn`, and fields needed for the listing screen. Never load `jpegPhoto` for every employee just to build the list.
2. Design a photo download API for a single `uid`, enforcing authorization before reading the binary attribute.
3. Implement `EmployeeAvatarMapper` per section 5, keeping `null` distinct from empty arrays and rejecting wrong types.
4. Add unit tests for `null`, `byte[0]`, valid `byte[]`, and post-construction DTO mutation attempts.
5. Use a test LDAP server with one employee having a photo and one without; verify projections and ACLs.
6. Simulate TLS or bind failure and verify the service returns a dependency error instead of an unexplained default image.
7. If a multivalued certificate attribute exists, extend the mapper to read all values and test the parser on a test certificate fixture.

**Expected result:** The API never equates LDAP errors with "no photo", avoids unnecessary media transfers, and avoids corrupting bytes via bad type conversions. Domain objects remain decoupled from JNDI and protected against external array mutation.

## 14. Self-Check Questions

**Question 1.** Does `getObjectAttribute("jpegPhoto") == null` prove the entry has no photo on the LDAP server?

**Answer:** No. The query may not have requested the attribute, ACLs may deny returning it, or the entry may actually lack a value. The mapper only knows the value did not appear in the received result.

**Question 2.** Is `byte[0]` the same as `null`?

**Answer:** No. `null` represents an absent value at the Java layer; `byte[0]` is a zero-length array. For `jpegPhoto`, a 0-byte array is not a valid image and should normally be rejected per policy.

**Question 3.** Why is `byte[].clone()` needed in both the constructor and the getter?

**Answer:** Because `byte[]` is mutable. Cloning on input avoids retaining a reference that could be mutated; cloning on output prevents callers from mutating data inside the domain object.

**Question 4.** Can a multivalued binary attribute be mapped completely with a single `getObjectAttribute(...)` call?

**Answer:** Do not assume so. Use APIs that read all values, such as `Attribute.getAll()`, and define how ordering and types of each value are handled.

**Question 5.** Can `new String(bytes, UTF_8)` be used to turn a certificate or JPEG into text for storage?

**Answer:** No. Binary payloads are not necessarily valid UTF-8 text; such conversions can corrupt data. Use an appropriate parser or preserve the raw bytes.

**Question 6.** Is a successful `CertificateFactory.generateCertificate(...)` call enough to prove a certificate is trusted?

**Answer:** No. Parsing only verifies the payload is readable according to certificate format rules. Verification also requires trust-chain validation and security policy checks.

**Question 7.** Do `DirContextAdapter` unit tests confirm that every LDAP server returns `jpegPhoto` as `byte[]`?

**Answer:** No. Unit tests verify Java logic; integration tests are required alongside the real server's provider, schema, projection, and ACLs.

**Question 8.** If a mapper hits a timeout and returns `Optional.empty()` to keep the API running, what is wrong?

**Answer:** The application disguises an infrastructure failure as missing data, misleading callers into believing the employee has no photo. Timeouts must be classified and handled separately.

**Key takeaway:** **Binary mapping** must preserve octets verbatim, validate data types, copy `byte[]` across domain boundaries, and handle multivalued attributes properly. A **`null` value** indicates only that the mapper received no value, not its root cause. Combine accurate projections, validation, TLS, ACLs, distinct error handling, and real LDAP testing to map results safely.
