# String, Binary, Timestamp, and Identifier Attributes

In **SPRING_DATA_LDAP**, Java applications (examples use Java 17+) access an LDAP directory service using Spring Data LDAP repositories, Spring LDAP ODM, and `LdapTemplate`. The directory stores entries by DN (*Distinguished Name*), `objectClass`, and schema. Each LDAP attribute has a **syntax** defining value structure/format; the schema also declares matching rules, value cardinality, modifiability, and related constraints.

When mapping entries to Java, you cannot assume every value is a `String`. An attribute may hold UTF-8 strings, binary data, Generalized Time timestamps, DNs, integers, booleans, or UUIDs. Even the same business concept can be represented differently across LDAP servers. For example, RFC 4530 `entryUUID` is a standard LDAP string-formatted UUID, whereas Active Directory's `objectGUID` is transmitted as a 16-byte binary octet string.

This lesson helps you read schemas, choose Java types, configure `@Attribute`/ODM, convert Generalized Time, handle binary data, and recognize stable identifiers. The goal is **preserving data and semantics**, avoiding encoding corruption, timezone errors, byte-swapped UUIDs, or relying on mutable DNs as durable keys.

After this lesson, you will be able to:

- Distinguish LDAP syntax from Java runtime types and matching rules.
- Recognize common syntaxes: Directory String, Octet String, Generalized Time, DN, Integer, Boolean, JPEG, and UUID.
- Understand how JNDI typically returns attribute values as `String` or `byte[]` depending on syntax/provider.
- Map binary attributes with `@Attribute(type = Attribute.Type.BINARY)` and configure binary attributes in JNDI.
- Convert Generalized Time to `Instant` with converters having explicit timezone rules.
- Distinguish `entryUUID`, `objectGUID`, `uid`, and DN.
- Test single-valued/multivalued, binary, timestamp, and identifier attributes against an LDAP test directory.

## 1. LDAP Syntax Is Not a Java Type

In LDAP, an attribute type is described in the schema by its name/OID, syntax, and matching rules. **Syntax** says what shape a value has; **matching rules** say how the server compares two values.

Examples:

```text
Attribute type:  mail
Syntax:          Directory String
Matching rule:   caseIgnoreMatch
Java mapping:    String

Attribute type:  jpegPhoto
Syntax:          JPEG
Matching rule:   depends on schema/server
Java mapping:    byte[]

Attribute type:  modifyTimestamp
Syntax:          Generalized Time
Matching rule:   generalizedTimeMatch / generalizedTimeOrderingMatch
Java mapping:    Instant (via converter)
```

A Directory String value may be transmitted as UTF-8, yet JNDI does not return a special Java type for `DirectoryString`; it normally returns `String`. An Octet String value can be arbitrary bytes, and JNDI returns `byte[]` when the provider recognizes that attribute as binary. Generalized Time values still commonly arrive in Java as strings; the application must convert them into `Instant` or an appropriate temporal type.

### 1.1. Common Syntaxes

| Syntax | OID | Meaning | Common Java Mapping |
|---|---|---|---|
| Directory String | `1.3.6.1.4.1.1466.115.121.1.15` | Unicode string using LDAP UTF-8 encoding | `String` |
| Octet String | `1.3.6.1.4.1.1466.115.121.1.40` | Arbitrary byte sequence, not necessarily readable text | `byte[]` |
| Generalized Time | `1.3.6.1.4.1.1466.115.121.1.24` | Date/time with timezone | `String` in JNDI; `Instant` via converter |
| DN | `1.3.6.1.4.1.1466.115.121.1.12` | Distinguished name of an entry | `javax.naming.Name` or `String` as needed |
| Integer | `1.3.6.1.4.1.1466.115.121.1.27` | LDAP integer | `String` in JNDI; `BigInteger`/numeric type via converter |
| Boolean | `1.3.6.1.4.1.1466.115.121.1.7` | TRUE/FALSE value | `String` in JNDI; `Boolean` via converter |
| JPEG | `1.3.6.1.4.1.1466.115.121.1.28` | JPEG image content | `byte[]` |
| UUID (RFC 4530) | `1.3.6.1.1.16.1` | 128-bit UUID; LDAP encoding is canonical ASCII string | `String` parsed to `UUID` |

These OIDs are standardized syntaxes, yet **that does not mean every server implements every syntax or every attribute type**. The directory's actual schema determines which attributes are permitted, which matching rules apply, and whether an attribute is operational or read-only.

### 1.2. Syntax and Matching Rules Are Two Separate Things

RFC 4517 defines syntaxes and matching rules independently. The same data type can have different comparison rules:

| Matching Rule | Illustrative Meaning |
|---|---|
| `caseIgnoreMatch` | Case-insensitive string comparison |
| `caseExactMatch` | Case-sensitive string comparison |
| `octetStringMatch` | Byte sequence comparison |
| `generalizedTimeMatch` | Timestamp equality per Generalized Time |
| `generalizedTimeOrderingMatch` | Chronological ordering comparison |
| `distinguishedNameMatch` | DN comparison per directory semantics |
| `uuidMatch` | UUID comparison per UUID syntax |

Therefore, do not assume Java `String.equals()` has the same semantics as an LDAP equality filter. For instance, the server may use `caseIgnoreMatch` for `uid`, whereas the Java application compares two strings case-sensitively. For timestamps with different offsets, lexicographic string comparison does not substitute for `generalizedTimeOrderingMatch`.

## 2. Strings: Directory String, IA5 String, and Unicode Data

Directory String is the common syntax for `cn`, `sn`, `description`, and many user attributes. Per RFC 4517, Directory String values are UTF-8 encoded in LDAP. The JNDI LDAP provider normally surfaces this value as `String`.

Example:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
description: Customer support representative
mail: lan@example.org
```

Basic mapping:

```java
String uid = (String) attributes.get("uid").get();
String cn = (String) attributes.get("cn").get();
String description =
        (String) attributes.get("description").get();
```

Never force all LDAP strings into ASCII. Directory String allows Unicode code points; using an incompatible charset can corrupt accented characters such as Vietnamese names.

### 2.1. IA5 String Is Not Directory String

IA5 String restricts characters to the IA5/ASCII character set. Some schemas use IA5 String for email addresses, URLs, or ASCII-restricted data. **Never assume** every text-like attribute is a Directory String.

The schema and matching rules determine permitted data. If an application accepts emails with Unicode characters or internationalized domains, establish clear rules at the business and server tiers; do not arbitrarily relax schemas or coerce every value to ASCII.

### 2.2. Reading Single-Valued and Multivalued Attributes

An LDAP attribute can hold one or multiple values. `Attribute.get()` retrieves only **one value**; if the attribute is unordered and has multiple values, the returned value could be any of them. When you need all memberships, certificates, or email addresses, iterate over `getAll()`:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.NamingException;

static List<String> readAllStrings(
        Attribute attribute) throws NamingException {
    List<String> values = new ArrayList<>();
    if (attribute == null) {
        return values;
    }

    NamingEnumeration<?> all = attribute.getAll();
    try {
        while (all.hasMore()) {
            Object value = all.next();
            if (!(value instanceof String text)) {
                throw new IllegalStateException(
                        "Attribute is not a string: "
                                + attribute.getID());
            }
            values.add(text);
        }
    } finally {
        all.close();
    }
    return List.copyOf(values);
}
```

Do not use `get(0)` to represent an unordered value set. Whether the schema specifies `SINGLE-VALUE` and the matching rule govern semantics; do not rely on arbitrary server return order.

## 3. Binary Data: Octet String, Photos, and Certificates

Binary attributes may contain:

- Profile photos such as `jpegPhoto` or `thumbnailPhoto`.
- X.509 certificates such as `userCertificate`, `cACertificate`.
- GUIDs, SIDs, or vendor-specific data.
- Application-defined binary blobs per schema.

Never convert these values to strings using a default charset. A byte sequence may contain NUL bytes, non-UTF-8 bytes, or ASN.1 structures; decoding them as text corrupts the data.

### 3.1. JNDI Returns Binary Data as byte[]

The JNDI LDAP provider typically returns attribute values as `String` or `byte[]`. The default binary list depends on the provider. Attributes carrying the `;binary` option are usually treated as binary; providers may also maintain a built-in list such as `jpegPhoto`, `userCertificate`, and related attributes.

For custom binary attributes, Oracle's JNDI provider supports an environment property:

```java
import java.util.Hashtable;

Hashtable<String, Object> environment = new Hashtable<>();
environment.put(
        "java.naming.ldap.attributes.binary",
        "objectGUID myBinaryKey");
```

The value is a space-separated list of attribute names. This is a **JNDI provider property**, not an LDAP schema OID and not a universal rule across all LDAP client libraries.

Checking a returned attribute:

```java
Object raw = attributes.get("jpegPhoto").get();
if (raw instanceof byte[] bytes) {
    // Binary data; preserve bytes as-is.
} else {
    throw new IllegalStateException(
            "Provider did not return jpegPhoto as byte[]");
}
```

### 3.2. The ;binary Option Is Not Synonymous with Syntax

An LDAP attribute description can carry an option:

```text
userCertificate;binary
```

The `;binary` option is a **transfer option** requesting binary transfer encoding when appropriate, such as ASN.1-encoded data. It does not alter the schema attribute type, nor does it mean every attribute with Octet String syntax must add this option. Follow the requirements of your server and schema.

### 3.3. Mapping Binary Attributes in Spring LDAP ODM

In Spring LDAP ODM, `@Attribute` has a `type` field to instruct the JNDI provider whether values should be returned as strings or binary:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        objectClasses = {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        },
        base = "ou=people"
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(
            name = "jpegPhoto",
            type = Attribute.Type.BINARY,
            syntax = "1.3.6.1.4.1.1466.115.121.1.28"
    )
    private byte[] photo;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public byte[] getPhoto() {
        return photo == null ? null : photo.clone();
    }
    public void setPhoto(byte[] photo) {
        this.photo = photo == null ? null : photo.clone();
    }
}
```

`Attribute.Type.BINARY` instructs the mapping/provider to use `byte[]`; `syntax` declares the syntax OID to provide extra context for converters. These are two related yet distinct pieces of information: **binary/string representation** does not replace schema syntax.

In this example, `jpegPhoto` is declared with JPEG syntax. If your server schema or actual attribute differs, supply the exact OID and type; never assign JPEG syntax to arbitrary blobs.

### 3.4. Size Limits and Protecting Binary Data

Binary attributes are typically larger than text attributes. When searching a directory listing, avoid fetching photos or certificates unless the UI needs them. Use projections containing only required attributes via `LdapQueryBuilder.attributes(...)` or `SearchControls.setReturningAttributes(...)` as appropriate for your API.

If reading a photo is necessary:

```java
byte[] photo = entry.getPhoto();
if (photo != null && photo.length > 2_000_000) {
    throw new IllegalArgumentException("Photo exceeds application limit");
}
```

The 2 MB limit here is only a business example. Enforce limits on upload size before sending to LDAP, response size, concurrent entry counts, and heap pressure. Never log binary content or Base64 certificates; never expose private key or secret attributes via APIs.

## 4. Timestamps: Generalized Time

LDAP Generalized Time represents a date and time with a timezone. Syntax OID:

```text
1.3.6.1.4.1.1466.115.121.1.24
```

Examples:

```text
20261126143000Z
20261126143000+0700
20261126073000-0700
```

These examples express instants in UTC or with an offset. Per RFC 4517, the timezone is a mandatory part of Generalized Time; the `Z` form is recommended. The common full format is:

```text
YYYYMMDDHH[MM[SS[.fraction]]](Z|+hh[mm]|-hh[mm])
```

Fractions can represent fractions of an hour, minute, or second depending on the precision present. An application should define an **accepted format profile** rather than writing an overly simplistic parser and claiming full Generalized Time support.

### 4.1. Do Not Map Timestamps as Free-Form Strings

If timestamps are kept as `String`:

```java
String modified = (String) attrs.get("modifyTimestamp").get();
```

different call sites may parse them differently, easily causing:

- Confusing the JVM timezone with the LDAP value's timezone.
- Comparing strings with different offsets as if they shared UTC format.
- Dropping milliseconds or fractional seconds.
- Storing local time without an offset.

For business instants, `Instant` is usually the best choice because it represents a point on the UTC timeline. For local calendars governed by timezone rules, `OffsetDateTime` or `ZonedDateTime` may be needed, with clear storage and zone interpretation contracts.

### 4.2. Converter for the UTC Full-Seconds Profile

The following example intentionally supports **a narrow profile**: `yyyyMMddHHmmssZ`, i.e., full seconds and UTC. This is the profile chosen for `modifyTimestamp` in a controlled environment; the parser does not claim to accept all valid RFC 4517 variants.

**`GeneralizedTimeToInstantConverter.java`**

```java
package com.example.ldap.convert;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class GeneralizedTimeToInstantConverter
        implements Converter<String, Instant> {

    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ofPattern(
                    "uuuuMMddHHmmss'Z'", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    @Override
    public Instant convert(String source) {
        if (source == null) {
            return null;
        }
        try {
            LocalDateTime utc = LocalDateTime.parse(source, FORMAT);
            return utc.toInstant(ZoneOffset.UTC);
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    "Generalized Time does not match the UTC full-seconds profile",
                    ex);
        }
    }
}
```

**`InstantToGeneralizedTimeConverter.java`**

```java
package com.example.ldap.convert;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class InstantToGeneralizedTimeConverter
        implements Converter<Instant, String> {

    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ofPattern(
                    "uuuuMMddHHmmss'Z'", Locale.ROOT);

    @Override
    public String convert(Instant source) {
        if (source == null) {
            return null;
        }
        LocalDateTime utc = LocalDateTime.ofInstant(
                source, ZoneOffset.UTC);
        return FORMAT.format(utc);
    }
}
```

Both converters are registered as Spring converter beans. Modern Spring LDAP ODM uses `ConversionService` to convert between Java types and LDAP values; in Spring Boot, converter beans can be picked up by ODM configuration. If configuring `ObjectDirectoryMapper`/`ConversionService` manually outside Boot, wire the converters into the exact conversion service used by the mapper.

**Precision note:** the profile above writes timestamps to second precision; nanoseconds in `Instant` are truncated during serialization. If business logic needs fractional seconds, define a fraction-enabled profile, parse and format accurately, and test server matching rules. If the directory returns `+0700` or `-0500` offsets, this converter must reject them; use an offset-aware parser rather than silently treating them as UTC.

### 4.3. Using Converters in ODM

Example of a server-managed operational attribute:

```java
import java.time.Instant;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"},
        base = "ou=people"
)
public class TimestampedPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(
            name = "modifyTimestamp",
            syntax = "1.3.6.1.4.1.1466.115.121.1.24",
            readonly = true
    )
    private Instant modifyTimestamp;

    // getters/setters
}
```

`modifyTimestamp` is typically a server-managed operational attribute. `readonly=true` tells ODM not to write that field as a normal attribute. Operational attribute availability and ACLs depend on the directory server; during manual searches, **explicitly request** the attributes to read. Never try setting `modifyTimestamp` yourself to spoof modification times.

### 4.4. Dates and Times Are Not Always Generalized Time

Directories may use:

- `Generalized Time` for standard LDAP timestamps.
- `UTC Time` in legacy schemas or specialized attributes.
- Integer epoch seconds/milliseconds for custom application schemas.
- Local date strings in organization-defined formats.

Never guess a type solely because an attribute name contains `Date` or `Time`. Check the schema, server documentation, and real data before choosing a converter.

## 5. Identifiers: uid, DN, entryUUID, and objectGUID

Identifiers are the most error-prone part of syncing between LDAP and external systems. These four types carry different meanings:

| Value | Example | Properties |
|---|---|---|
| `uid` | `lan` | Login username attribute; uniqueness depends on schema/policy and scope |
| DN | `uid=lan,ou=people,dc=example,dc=org` | Entry's address in the LDAP tree; changes on rename/move |
| `entryUUID` | `597ae2f6-16a6-1027-98f4-d28b5365dc14` | Server-assigned operational UUID per RFC 4530 if supported by server |
| `objectGUID` | Standard-formatted UUID display | Active Directory's 128-bit GUID, transmitted as 16 bytes |

### 5.1. DN Is an Address, Not a Durable Key

The DN specifies an entry's location in the current namespace. When an entry moves OUs or changes its RDN, its DN changes:

```text
Before:
  uid=lan,ou=employees,dc=example,dc=org

After move:
  uid=lan,ou=contractors,dc=example,dc=org
```

If an external system stores the DN as a long-term foreign key, renames/moves cause stale references. DNs remain essential for calling `lookup`/`modifyAttributes` against the directory, but they are not immutable identifiers across every workflow.

### 5.2. entryUUID per RFC 4530

RFC 4530 defines `entryUUID` as an operational attribute holding a server-assigned UUID for the entry. The UUID syntax has OID `1.3.6.1.1.16.1`; the `entryUUID` attribute type has OID `1.3.6.1.1.16.4`. UUID values in LDAP are encoded as **ASCII strings in canonical UUID format**, for example:

```text
597ae2f6-16a6-1027-98f4-d28b5365dc14
```

Do not confuse this UUID syntax with an arbitrary binary GUID attribute.

Reading example:

```java
import java.util.UUID;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static UUID readEntryUuid(Attributes attrs) throws Exception {
    Attribute attribute = attrs.get("entryUUID");
    if (attribute == null || attribute.size() != 1) {
        throw new IllegalStateException(
                "entryUUID is missing or not single-valued");
    }
    Object value = attribute.get();
    if (!(value instanceof String text)) {
        throw new IllegalStateException(
                "entryUUID must be transmitted as a UUID string");
    }
    return UUID.fromString(text);
}
```

`entryUUID` is an operational attribute; not every server supports RFC 4530. When searching, clients usually need to **request the attribute explicitly** rather than expecting all operational attributes by default. Read access also depends on ACLs. Never assume `entryUUID` exists in every server's schema without confirming support.

### 5.3. Active Directory's objectGUID

Active Directory provides `objectGUID`, a 128-bit GUID assigned by the server to an object. Microsoft documents that this GUID persists across renames/moves while the DN changes. The value is stored/returned as a **16-byte octet string**, not an RFC 4530 ASCII UUID string.

Reading via JNDI:

```java
Object raw = attributes.get("objectGUID").get();
if (!(raw instanceof byte[] guidBytes) || guidBytes.length != 16) {
    throw new IllegalStateException("objectGUID must be 16 bytes");
}
```

In JNDI, ensure the provider recognizes `objectGUID` as binary; you can configure `java.naming.ldap.attributes.binary` or use `@Attribute(type = Attribute.Type.BINARY)` in Spring LDAP ODM.

**Endianness note:** Active Directory's GUID byte layout uses little-endian ordering for the first three fields (`Data1`, `Data2`, `Data3`), while the last eight bytes preserve byte order. Therefore, you cannot simply call `ByteBuffer.getLong()` directly on the 16 bytes and treat the result as a canonical `UUID`.

Example conversion function:

```java
import java.util.UUID;

static UUID fromActiveDirectoryObjectGuid(byte[] bytes) {
    if (bytes == null || bytes.length != 16) {
        throw new IllegalArgumentException(
                "objectGUID must be exactly 16 bytes");
    }

    long mostSignificantBits =
            ((long) (bytes[3] & 0xff) << 56)
          | ((long) (bytes[2] & 0xff) << 48)
          | ((long) (bytes[1] & 0xff) << 40)
          | ((long) (bytes[0] & 0xff) << 32)
          | ((long) (bytes[5] & 0xff) << 24)
          | ((long) (bytes[4] & 0xff) << 16)
          | ((long) (bytes[7] & 0xff) << 8)
          |  (long) (bytes[6] & 0xff);

    long leastSignificantBits = 0L;
    for (int i = 8; i < 16; i++) {
        leastSignificantBits =
                (leastSignificantBits << 8) | (bytes[i] & 0xffL);
    }

    return new UUID(mostSignificantBits, leastSignificantBits);
}
```

Byte order verification example:

```java
byte[] adBytes = new byte[] {
        0x33, 0x22, 0x11, 0x00,
        0x55, 0x44,
        0x77, 0x66,
        (byte) 0x88, (byte) 0x99, (byte) 0xaa, (byte) 0xbb,
        (byte) 0xcc, (byte) 0xdd, (byte) 0xee, (byte) 0xff
};

UUID id = fromActiveDirectoryObjectGuid(adBytes);
// 00112233-4455-6677-8899-aabbccddeeff
```

This conversion is **AD-specific**. Do not apply it to arbitrary binary UUID attributes. For RFC 4530, the LDAP wire representation is a canonical UUID string and `UUID.fromString` can be used directly. For other vendors, follow the schema/backend documentation.

### 5.4. Which Identifier Should External Systems Store?

| Purpose | Suitable Choice |
|---|---|
| Login display | `uid` or `userPrincipalName` per policy |
| Performing current LDAP operations | Verified DN in the right directory/base |
| Long-term link to an OpenLDAP entry with RFC 4530 | `entryUUID` if supported by server |
| Long-term link to an AD object | `objectGUID` |
| Consolidating multiple directories/tenants | Composite `directoryId + stableEntryId` |

Never assume `uid` is unique across an entire forest or across tenants. Also never use a UUID alone to identify an LDAP endpoint; the same value could theoretically exist in two independent directories without a source boundary.

## 6. ODM: Mapping Strings, Binary Data, Timestamps, and Identity

Spring LDAP Object-Directory Mapping (ODM) provides:

- `@Entry`: declares the entity's objectClasses.
- `@Id`: holds the DN as `javax.naming.Name`.
- `@Attribute`: maps a Java property to an LDAP attribute, optionally specifying name, syntax, type, and readonly.
- `@Transient`: ignores a property not stored in LDAP.
- `@DnAttribute`: maps an RDN component into a String property.

Example entity:

**`EmployeeEntry.java`**

```java
package com.example.ldap;

import java.time.Instant;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=employees",
        objectClasses = {
                "top",
                "person",
                "organizationalPerson",
                "inetOrgPerson"
        }
)
public class EmployeeEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String displayName;

    @Attribute(name = "modifyTimestamp", readonly = true,
            syntax = "1.3.6.1.4.1.1466.115.121.1.24")
    private Instant modifyTimestamp;

    @Attribute(name = "jpegPhoto",
            type = Attribute.Type.BINARY,
            syntax = "1.3.6.1.4.1.1466.115.121.1.28")
    private byte[] photo;

    // If the directory supports RFC 4530:
    @Attribute(name = "entryUUID", readonly = true,
            syntax = "1.3.6.1.1.16.1")
    private String entryUuid;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
    public Instant getModifyTimestamp() { return modifyTimestamp; }
    public void setModifyTimestamp(Instant modifyTimestamp) {
        this.modifyTimestamp = modifyTimestamp;
    }
    public byte[] getPhoto() {
        return photo == null ? null : photo.clone();
    }
    public void setPhoto(byte[] photo) {
        this.photo = photo == null ? null : photo.clone();
    }
    public String getEntryUuid() { return entryUuid; }
    public void setEntryUuid(String entryUuid) {
        this.entryUuid = entryUuid;
    }
}
```

`modifyTimestamp` and `entryUUID` are examples of directory-managed attributes; their availability and read permissions depend on the server. `jpegPhoto` is only valid if the directory's objectClass/schema permits it. When ODM creates a new entry, the objectClasses declared in `@Entry` and the server schema must be compatible.

### 6.1. Converters Are Part of the Mapping Contract

ODM uses converters/conversion services to translate between LDAP data types and Java properties. Without an appropriate converter, mapping to `Instant` or custom types may fail.

With Spring Boot, register converters as beans according to the Spring ConversionService mechanism used by ODM. If not using Boot auto-configuration, configure `ObjectDirectoryMapper`/`ObjectDirectoryMapperConfiguration` and `ConversionService` explicitly, and attach the mapper to `LdapTemplate`.

Do not write a `Converter<String, Instant>` simply because timestamps are strings and expect every bean in the application to pick it up automatically. Verify that **ObjectDirectoryMapper actually receives the converter**, and test both read and write directions.

### 6.2. Operational Attributes Should Be Marked readonly

Attributes like `entryUUID`, `createTimestamp`, and `modifyTimestamp` are server-managed. If ODM tries to write them during `update`, the server may reject the request due to `NO-USER-MODIFICATION` or ACLs.

When mapping, consider `@Attribute(readonly = true)`. For manual read operations, request the attributes only when needed; operational attributes are not automatically returned alongside default user attributes. Never treat a non-null Java property value as permission to write back to the directory.

## 7. JNDI: Reading Runtime Types and Handling Values Properly

`Attributes` is a collection of attributes; each `Attribute` holds one or more `Object` values. Oracle's JNDI LDAP provider typically returns `String` or `byte[]`; it does not create `Instant` or `UUID` automatically.

A helper to read a single validated string value:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static String requiredString(Attributes attrs, String name)
        throws NamingException {
    Attribute attr = attrs.get(name);
    if (attr == null || attr.size() != 1) {
        throw new IllegalStateException(
                name + " must exist and be single-valued");
    }
    Object value = attr.get();
    if (!(value instanceof String text)) {
        throw new IllegalStateException(
                name + " was not returned as String by the provider");
    }
    return text;
}
```

This helper suits business attributes defined as single-valued in the schema. If an attribute is validly multivalued, use a list-reading helper like the one in Section 2.2.

### 7.1. Strict Integer and Boolean Parsing

LDAP Integer syntax represents whole numbers; JNDI usually returns `String`. Use `BigInteger` if the schema does not bound the value range:

```java
import java.math.BigInteger;

BigInteger employeeNumber =
        new BigInteger(requiredString(attrs, "employeeNumber"));
```

Boolean:

```java
static boolean parseLdapBoolean(String value) {
    if ("TRUE".equalsIgnoreCase(value)) {
        return true;
    }
    if ("FALSE".equalsIgnoreCase(value)) {
        return false;
    }
    throw new IllegalArgumentException(
            "Invalid LDAP boolean: " + value);
}
```

Never use `Boolean.parseBoolean(value)` when you need to catch invalid data: that method returns `false` for any string other than `true`, silently turning malformed values into valid booleans.

### 7.2. Reading byte[] Without Data Loss

```java
static byte[] requiredBinary(Attributes attrs, String name)
        throws Exception {
    Attribute attr = attrs.get(name);
    if (attr == null || attr.size() != 1) {
        throw new IllegalStateException(
                name + " must exist and be single-valued");
    }
    Object value = attr.get();
    if (!(value instanceof byte[] bytes)) {
        throw new IllegalStateException(
                name + " was not returned as byte[] by the provider");
    }
    return bytes.clone();
}
```

Never write:

```java
String corrupted = new String(binaryValue);
```

because the constructor without a charset uses the default charset and can corrupt bytes. If the schema is actually text yet the provider returns `byte[]`, choose the charset according to the attribute's syntax/contract and test the encoding. If the schema is Octet String/Certificate/JPEG/GUID, preserve the byte sequence and parse according to its format.

## 8. Checking the Schema Before Mapping

Before designing an entity, verify:

- Does the attribute type exist in the schema?
- What is the syntax OID?
- What are the equality/ordering/substring matching rules?
- Is the attribute single-valued or multivalued?
- Is it a user attribute or an operational attribute?
- Does it carry `NO-USER-MODIFICATION`/read-only restrictions?
- Which objectClass permits the attribute?
- Does the bind account have read/write permissions?
- Does the directory require the `;binary` option or a JNDI binary provider property?

A schema inspection command on an OpenLDAP-compatible server:

```bash
ldapsearch -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=schema-reader,ou=service,dc=example,dc=org" -W \
  -b "" -s base subschemaSubentry
```

Then use the returned schema DN to read `attributeTypes`/`objectClasses` definitions if the account is authorized:

```bash
ldapsearch -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=schema-reader,ou=service,dc=example,dc=org" -W \
  -b "<DN-returned-by-subschemaSubentry>" -s base attributeTypes objectClasses
```

`<DN-returned-by-subschemaSubentry>` is a placeholder to replace with the `subschemaSubentry` value from the previous command; `cn=Subschema` is merely a common name in some directories, not a fixed schema DN across all servers. Schema lookup syntax, access permissions, and whether the server exposes schema definitions to clients vary by product.

**Never guess OIDs from attribute names.** For example, `objectGUID` is an Active Directory attribute; RFC 4530 `entryUUID` has its own syntax. Both names relate to identity, yet their schemas and wire representations differ.

## 9. LDIF for Strings, Timestamps, and Binary Data

Text entry example:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

A custom schema can declare a business timestamp attribute `employeeStartTime` with Generalized Time syntax. Example value:

```ldif
employeeStartTime: 20250308143000Z
```

Custom attributes are valid only after the server schema declares them and an objectClass permits them. Never add an arbitrary attribute to a production entry expecting the directory to infer its syntax.

Binary values in LDIF use Base64 format with a double colon:

```text
jpegPhoto:: /9j/4AAQSkZJRgABAQ...
```

The Base64 string here merely illustrates representation; to import, replace it with the complete Base64 encoding of a valid JPEG file. Never truncate the string, and never treat Base64 as the actual LDAP content after import: the server stores the decoded byte sequence.

Operational attributes such as `createTimestamp`, `modifyTimestamp`, or `entryUUID` are usually server-managed. Do not attempt to load them from ordinary user LDIFs if the server prohibits modification.

## 10. Testing Converters and Mapping

### 10.1. Unit Testing Generalized Time

**`GeneralizedTimeToInstantConverterTest.java`**

```java
package com.example.ldap.convert;

import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class GeneralizedTimeToInstantConverterTest {

    private final GeneralizedTimeToInstantConverter converter =
            new GeneralizedTimeToInstantConverter();

    @Test
    void parsesUtcFullSeconds() {
        Instant result = converter.convert("20261126143000Z");
        assertEquals(
                Instant.parse("2026-11-26T14:30:00Z"),
                result);
    }

    @Test
    void rejectsOffsetWhenOnlyUtcProfileIsConfigured() {
        assertThrows(IllegalArgumentException.class,
                () -> converter.convert("20261126143000+0700"));
    }

    @Test
    void rejectsInvalidCalendarDate() {
        assertThrows(IllegalArgumentException.class,
                () -> converter.convert("20260230143000Z"));
    }
}
```

This test covers the example's **UTC full seconds profile**. If the requirement calls for accepting all RFC Generalized Time forms, extend the converter and add tests for offsets, fractions, leap seconds, and other precisions.

### 10.2. Unit Testing AD objectGUID Conversion

```java
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ActiveDirectoryGuidTest {
    @Test
    void convertsMixedEndianGuidBytes() {
        byte[] bytes = {
                0x33, 0x22, 0x11, 0x00,
                0x55, 0x44, 0x77, 0x66,
                (byte) 0x88, (byte) 0x99,
                (byte) 0xaa, (byte) 0xbb,
                (byte) 0xcc, (byte) 0xdd,
                (byte) 0xee, (byte) 0xff
        };

        assertEquals(
                UUID.fromString("00112233-4455-6677-8899-aabbccddeeff"),
                fromActiveDirectoryObjectGuid(bytes));
    }
}
```

This test uses a known GUID to catch byte-ordering bugs. Do not replace it with just checking `byte[]` length == 16; correct length does not prove correct byte order.

### 10.3. Integration Testing Against an LDAP Directory

Prepare a test LDAP directory with a real schema and an entry containing:

- `uid`/`cn` as Directory String.
- Server-generated `modifyTimestamp`, if supported and readable.
- `jpegPhoto` with a small, valid JPEG payload.
- `entryUUID` if the server implements RFC 4530; or `objectGUID` if testing against Active Directory.

Assertions should include:

| Test | Expectation |
|---|---|
| Read `cn` with Vietnamese accents | No Unicode characters lost |
| Read `jpegPhoto` | JNDI/ODM returns `byte[]` with expected byte length |
| Write/read back image | Byte sequence matches; schema/server accepts JPEG |
| Read `modifyTimestamp` | Converter returns accurate UTC `Instant` |
| Timestamp with unsupported offset | Converter fails explicitly without silent timezone drift |
| Read `entryUUID` | String parses into canonical UUID when supported by server |
| Read `objectGUID` | 16 bytes convert accurately per AD layout |
| Request operational attr without permission | Test handles permission/error properly, not treating it as valid null |
| Multivalued attribute | All values are read, not an arbitrary single value |
| ODM entity update | Does not write back readonly operational attributes |

Integration tests must run against a server compatible with the target environment's schema and ACLs. A minimal embedded LDAP server may not implement `entryUUID`, `objectGUID`, custom schemas, Generalized Time matching rules, or binary behavior identically to production.

## 11. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| Casting `(String) attr.get()` throws ClassCastException | Provider returned `byte[]` for binary syntax | Check schema and `Attribute.Type.BINARY`/JNDI binary property |
| Corrupted image/certificate | Decoded bytes with charset or wrong Base64 handling | Preserve raw bytes; use Base64 only at text/LDIF/API boundaries |
| ODM fails to map `byte[]` properly | `@Attribute` left at default STRING | Set `type=Attribute.Type.BINARY` and proper syntax |
| Timestamp timezone drift | Parsed as local time or relied on JVM default timezone | Parse offset explicitly; normalize to `Instant`/UTC |
| Timestamp rejected | Converter supports only UTC full seconds while server returns offset/fraction | Extend parser to match real profile; never drop timezone |
| Timestamp string comparison fails | Differing offsets or precisions | Use LDAP matching rules and proper temporal types |
| `UUID.fromString` fails | Value is not a canonical UUID string | Check syntax/wire format and server |
| AD objectGUID yields wrong UUID | Wrong endianness or treated bytes as RFC 4530 UUID | Use AD-specific conversion and test byte order |
| Missing `entryUUID` | Server lacks support, ACLs, or operational attr wasn't requested | Check RFC 4530 support, projection, and read permissions |
| Entity update rejected | Attempted to write operational attribute | Use `readonly=true` or separate read/write models |
| `Attribute.get()` returns unexpected value | Attribute is multivalued and unordered | Iterate `getAll()` and handle as collection |
| Equality filter differs from Java equals | LDAP matching rule behaves differently | Check schema/matching rule; never infer from Java |
| Oversized binary response | Broad projection or unbounded payload | Request only needed attributes; enforce size limits |

## 12. Security and Operations

Binary, timestamp, and identifier attributes can contain sensitive data:

1. **Never log binary data** or certificate contents; log size/type and a correlation ID if needed.
2. Do not expose `userCertificate`, `jpegPhoto`, or internal GUIDs/SIDs in public APIs without a clear need.
3. Apply least-privilege ACLs for operational attributes; not every bind account needs to read `entryUUID`/`objectGUID`.
4. Do not treat UUIDs as secrets or credentials; they are identifiers, yet can still be sensitive when correlating profiles.
5. Limit binary sizes on upload and download to prevent memory exhaustion.
6. Never use the JVM default timezone as the LDAP timezone; store UTC timestamps or explicit offsets.
7. When syncing identifiers, store source/directory IDs alongside stable IDs to avoid collisions across independent directories.
8. When a DN changes, update the current locator while keeping the backend's stable ID if business logic requires long-term linking.
9. Never alter production schemas or converters just to suppress mapping errors; schema changes require versioning and compatibility workflows.

**Do not confuse a stable ID with access permissions.** Knowing an `entryUUID` or `objectGUID` does not mean a user has permission to read or edit the entry. The LDAP server still enforces authentication, ACLs, and schema validation on every operation.

## 13. Self-Assessment Questions

1. How do LDAP syntax and matching rules differ?
2. Why does JNDI typically return `String` or `byte[]` instead of `Instant`/`UUID` automatically?
3. How is Directory String encoded in LDAP? Why should you not force all text into ASCII?
4. How does Octet String differ from the `;binary` option?
5. When is `@Attribute(type = Attribute.Type.BINARY)` needed?
6. How does Generalized Time handle timezones? Why should timestamps be normalized to `Instant`?
7. Why does the UTC full-seconds converter in this lesson reject `+0700` values?
8. Why is `Attribute.get()` insufficient for unordered multivalued attributes?
9. In what format is RFC 4530 `entryUUID` transmitted, and what does being an operational attribute imply?
10. Why does Active Directory's `objectGUID` require special endianness handling?
11. How do DN, `uid`, `entryUUID`, and `objectGUID` differ in stability?
12. Why must operational attributes be explicitly requested and ACLs checked?
13. What effect does `@Attribute(readonly=true)` have when mapping server-managed timestamps/UUIDs?
14. Is an identical UUID across two independent directories sufficient as a system-wide key?
15. Which tests should run before changing a converter or production schema?

**Takeaway:** LDAP schemas govern **syntax, matching rules, and cardinality**; Java mappings must honor that contract. Strings are normally `String`, binary data is `byte[]`, Generalized Time requires converters with explicit timezone and precision rules, and UUIDs must distinguish **string-based RFC 4530 entryUUID** from **16-byte AD objectGUID**. DNs are mutable locators; stable IDs are meaningful only within supporting directories/backends. Declare `@Attribute` with the right type, syntax, and `readonly` setting, read all values of multivalued attributes, bound binary payloads, and test against a real LDAP server before releasing.

### References

- IETF [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): Directory String, Octet String, Generalized Time, syntax OIDs, and matching rules.
- IETF [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530): UUID syntax, `entryUUID`, `uuidMatch`, and identity across renames.
- IETF [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, attribute types, object classes, and operational attributes.
- Spring LDAP Reference — [Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, binary types, and custom converters.
- Spring LDAP API — [`Attribute`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Attribute.html) and [`Attribute.Type`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Attribute.Type.html): STRING/BINARY, syntax, and readonly.
- Oracle Java — [`javax.naming.directory.Attribute`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attribute.html): single/multivalued values, syntax, and schema.
- Oracle JNDI Tutorial — [Attributes](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/attrs.html): binary attributes, `;binary`, and `java.naming.ldap.attributes.binary`.
- Microsoft Learn — [Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities): DNs can change on rename/move while `objectGUID` remains stable across the object's lifetime.
- Microsoft Learn — [Reading an Object's objectGUID](https://learn.microsoft.com/en-us/windows/win32/ad/reading-an-objectampaposs-objectguid-and-creating-a-string-representation-of-the-guid): `objectGUID` stored as an octet string and building a GUID string representation.
