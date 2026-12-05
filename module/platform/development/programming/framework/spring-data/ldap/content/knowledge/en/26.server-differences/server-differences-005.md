# Binary Attributes and Mapping objectGUID to Application Requirements

A Spring Boot application using Spring Data LDAP may read users from multiple types of directories. When experimenting with OpenLDAP, developers commonly see string attributes such as `uid`, `cn`, `mail`, or `entryUUID`; however, when connecting to Microsoft Active Directory (AD), a crucial attribute—**`objectGUID`**—is returned as **16 binary bytes**. If an application calls `getStringAttribute("objectGUID")` or `new String(bytes)`, the resulting value can be corrupted, unreadable, or fail to match the GUID shown in AD administrative tools.

The challenge is not merely converting 16 bytes into a string. **`objectGUID` uses a specific byte representation**, different from sequentially reading a UUID in network byte order. An application must decide whether to store raw `byte[]`, a Java `UUID`, or a canonical GUID string, while also understanding that DNs can change even though the same object's GUID is typically preserved across an AD-supported lifecycle.

This **Server Differences** lesson in the **SPRING_DATA_LDAP** module covers how to recognize binary attributes, read them through `LdapTemplate`/JNDI, convert `objectGUID` to `UUID` accurately, construct GUID-based search filters, use them for database identity mapping, and test against directories. It complements repository usage, LDAP ODM, DN/`objectClass`/schema, CRUD, safe filters, and connection security.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish LDAP string values, binary values, and Base64 representations in LDIF.
2. Explain how Active Directory's `objectGUID` differs from `entryUUID` in RFC 4530-compliant directories.
3. Read `objectGUID` as `byte[]` via `LdapTemplate`/`DirContextOperations` and handle cases where JNDI does not automatically recognize binary types.
4. Convert **16 AD GUID bytes** to `java.util.UUID` using mixed-endian rules and convert back when querying.
5. Build binary LDAP filters with RFC 4515 octet-escaped values rather than pasting display GUID strings into `(objectGUID=...)`.
6. Design appropriate DTO projections or ODM mappings without accidentally writing to the server-managed `objectGUID` attribute.
7. Test byte ordering, DN/ACL/schema behavior, GUID lookups, and rename/delete/recreate lifecycles.

## 2. LDAP Has More Than String Attributes

An LDAP entry has a **DN** and a set of attributes defined by its schema. Each attribute has a syntax and matching rules; not all of them are ordinary UTF-8 strings.

AD example:

~~~text
DC=corp,DC=example
└── OU=People
    └── CN=Lan Nguyen
        sAMAccountName: lan
        cn: Lan Nguyen
        mail: lan@corp.example
        objectGUID: <16-byte binary assigned by AD>
~~~

| Example Attribute | Data Type Typically Read in Java | Notes |
| --- | --- | --- |
| `cn`, `mail`, `sAMAccountName` | `String` or multiple strings depending on schema. | Can change; do not use as an immutable entry identifier. |
| `objectGUID` (AD) | `byte[]` of 16 bytes. | GUID assigned by AD to the object; requires proper endian conversion for display. |
| `objectSid` (AD) | `byte[]`. | Security Identifier; **not a GUID** and does not use the `objectGUID` codec. |
| `thumbnailPhoto`/`jpegPhoto` | Binary image data. | Can be large; read only when needed, never cast to String. |
| `userCertificate` | Typically binary bytes per attribute syntax. | Handle as a certificate with an appropriate library, not decoded as text. |
| `entryUUID` (RFC 4530 servers) | Usually a UUID string matching standard syntax. | Do not assume it is a 16-byte binary like AD's `objectGUID`. |

The **server schema** and client configuration determine how an attribute is represented when passing through JNDI. Identical attribute names do not necessarily carry identical semantics across different LDAP products; verify the target directory before writing mappers.

### 2.1. `::` in LDIF Means Base64, Not a Text GUID Value

When exporting a binary attribute with `ldapsearch -LLL`, you may see:

~~~ldif
dn: CN=Lan Nguyen,OU=People,DC=corp,DC=example
cn: Lan Nguyen
objectGUID:: <Base64-value-of-16-bytes>
~~~

This snippet is **illustrative only**; placeholder text in angle brackets is not importable LDIF. In LDIF, a single colon `:` indicates a directly printable value, whereas a double colon `::` indicates a **Base64-encoded value**. Base64 is solely a text encoding of the 16 bytes and does not change the GUID endianness rules.

The proper reading pipeline is:

~~~text
LDAP attribute -> raw 16 bytes
    ├── Java JNDI: byte[]
    ├── LDIF export: Base64 of 16 bytes
    └── Display GUID: convert byte order then format as standard UUID
~~~

Do not call `Base64.getDecoder().decode(...)` on a `byte[]` that already came directly as raw bytes from JNDI. Only Base64-decode when **reading an explicit text LDIF representation**.

## 3. What Is `objectGUID` and How Stable Is It?

In Active Directory, `objectGUID` is a system-managed object identifier attribute. It normally remains unchanged when the object is **renamed or moved between OUs** via supported move operations, even though its DN and login name may change.

Example:

~~~text
Before rename:
DN:         CN=Lan Nguyen,OU=People,DC=corp,DC=example
objectGUID: 00112233-4455-6677-8899-aabbccddeeff

After rename:
DN:         CN=Lan N.,OU=Engineering,DC=corp,DC=example
objectGUID: 00112233-4455-6677-8899-aabbccddeeff
~~~

The GUID above is sample data. In this scenario, the application can determine it is still the same object via the GUID rather than relying on the changed DN.

**However, no identifier is immutable across every kind of system transition**:

- **Valid rename/move within the same AD environment:** `objectGUID` is normally preserved.
- **Delete followed by recreating a new object with the same DN or username:** the new object usually has a different `objectGUID`; do not automatically attach it to the previous user's data.
- **Import/migration or recreating accounts in another forest:** the GUID may change; use a reliable mapping process rather than auto-linking by email.
- **Multiple directories:** namespace by source; do not treat a bare GUID string as a globally unique system ID without tracking its origin.

In the application database, use a **`(provider_key, external_id)`** pair to link to internal IDs, e.g., `(corp-ad, 00112233-4455-6677-8899-aabbccddeeff)`. Store DN/username/email as mutable snapshots. Never try to edit `objectGUID` via `LdapTemplate.modifyAttributes` or repository `save`: it is an AD-managed attribute.

## 4. Why Do AD's GUID Bytes Differ from Standard Byte Order?

A GUID has a logical structure made up of these components:

~~~text
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
 Data1   Data2 Data3     Data4
 4 bytes 2 bytes 2 bytes 8 bytes
~~~

Example display GUID:

~~~text
00112233-4455-6677-8899-aabbccddeeff
~~~

Corresponding AD `objectGUID` bytes:

~~~text
33 22 11 00   55 44   77 66   88 99 aa bb cc dd ee ff
|  Data1    | |Data2| |Data3|  |        Data4         |
   little      little   little            in display
   endian      endian   endian            order
~~~

The first three fields (`Data1`, `Data2`, `Data3`) use **little-endian byte order** in AD's binary representation; the last eight bytes (`Data4`) preserve the order of the canonical GUID string. That is why placing the 16 AD bytes directly into a **big-endian** `ByteBuffer` and calling `getLong()` twice to construct a `UUID` produces a string that **does not match the GUID displayed by AD**.

### Comparison Example

| Representation | Value |
| --- | --- |
| Canonical GUID | `00112233-4455-6677-8899-aabbccddeeff` |
| 16 bytes returned by AD | `33 22 11 00 55 44 77 66 88 99 aa bb cc dd ee ff` |
| After reversing the first 3 groups properly | `00 11 22 33 44 55 66 77 88 99 aa bb cc dd ee ff` |

Do not reverse the entire 16-byte array. Only the first three fields are interpreted as little-endian; reversing everything corrupts `Data4`.

## 5. Converting `objectGUID` to `UUID` in Java

We isolate the conversion in a **pure Java** class with no Spring LDAP dependencies so it can be unit-tested with known byte vectors. Example targeting Java 17+:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

public final class AdObjectGuidCodec {

    private static final String HEX = "0123456789abcdef";

    private AdObjectGuidCodec() {}

    /**
     * 16 bytes returned from Active Directory's objectGUID attribute
     * -> Java UUID in standard string format.
     */
    public static UUID fromAdBytes(byte[] raw) {
        if (raw == null || raw.length != 16) {
            throw new IllegalArgumentException(
                    "objectGUID must contain exactly 16 bytes");
        }

        ByteBuffer buffer = ByteBuffer.wrap(raw)
                .order(ByteOrder.LITTLE_ENDIAN);

        long data1 = Integer.toUnsignedLong(buffer.getInt());
        long data2 = Short.toUnsignedInt(buffer.getShort());
        long data3 = Short.toUnsignedInt(buffer.getShort());

        long mostSignificantBits =
                (data1 << 32) | (data2 << 16) | data3;

        // Remaining 8 bytes keep big-endian/network order.
        long leastSignificantBits =
                buffer.order(ByteOrder.BIG_ENDIAN).getLong();

        return new UUID(mostSignificantBits, leastSignificantBits);
    }

    /**
     * Canonical UUID -> exact 16 bytes for an objectGUID binary filter.
     */
    public static byte[] toAdBytes(UUID guid) {
        if (guid == null) {
            throw new IllegalArgumentException("GUID must not be null");
        }

        long high = guid.getMostSignificantBits();
        long low = guid.getLeastSignificantBits();

        ByteBuffer buffer = ByteBuffer.allocate(16)
                .order(ByteOrder.LITTLE_ENDIAN);

        buffer.putInt((int) (high >>> 32));  // Data1
        buffer.putShort((short) (high >>> 16)); // Data2
        buffer.putShort((short) high);         // Data3
        buffer.order(ByteOrder.BIG_ENDIAN).putLong(low); // Data4

        return buffer.array();
    }

    /**
     * Formats all 16 bytes as \hh per RFC 4515.
     * Use only for the assertion value of a fixed objectGUID filter.
     */
    public static String escapeAsFilterOctets(byte[] raw) {
        if (raw == null || raw.length != 16) {
            throw new IllegalArgumentException(
                    "Binary GUID must contain 16 bytes");
        }

        StringBuilder value = new StringBuilder(16 * 3);
        for (byte octet : raw) {
            int unsigned = octet & 0xff;
            value.append('\\');
            value.append(HEX.charAt(unsigned >>> 4));
            value.append(HEX.charAt(unsigned & 0x0f));
        }
        return value.toString();
    }
}
~~~

Detailed explanation:

1. `fromAdBytes` rejects missing data or lengths other than 16, preventing silent generation of wrong UUIDs.
2. `ByteOrder.LITTLE_ENDIAN` is applied while reading the first 4 + 2 + 2 bytes.
3. `Integer.toUnsignedLong` and `Short.toUnsignedInt` prevent Java sign extension when packing bit fields.
4. `ByteOrder.BIG_ENDIAN` reads the last eight bytes in display order.
5. `toAdBytes` performs the inverse conversion, needed when querying `objectGUID` via a binary LDAP filter.
6. `escapeAsFilterOctets` formats each byte as `\hh`. The output is derived from **validated bytes** and contains no user-supplied attribute names or filter logic.

**Do not use** `UUID.nameUUIDFromBytes(raw)`: that API hashes bytes to construct a v3 UUID rather than decoding `objectGUID`. Likewise, never call `new String(raw, UTF_8)` or `UUID.fromString(...)` directly on binary contents.

### 5.1. Validating API Input GUID Strings

If an HTTP API accepts a GUID as a string, validate its format and call `UUID.fromString(...)` after validation; this helper is strictly for **GUID strings**, not 16 LDAP bytes:

~~~java
import java.util.UUID;
import java.util.regex.Pattern;

public final class GuidInput {
    private static final Pattern CANONICAL = Pattern.compile(
        "(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
        + "[0-9a-f]{4}-[0-9a-f]{12}");

    private GuidInput() {}

    public static UUID parse(String value) {
        if (value == null || !CANONICAL.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid GUID format");
        }
        return UUID.fromString(value);
    }
}
~~~

Regex validation enforces the **exact 8-4-4-4-12 layout** rather than relying entirely on parser leniency. When persisting as a String, standardize on one canonical format, such as lowercase hyphenated `uuid.toString()`.

## 6. Reading `objectGUID` via `LdapTemplate` and `DirContextOperations`

In Spring LDAP, `ContextMapper<T>` provides access to both **the entry context and its attributes**. When you need both GUID and DN, it is cleaner than `AttributesMapper`, which only receives the attribute set.

### 6.1. Spring Boot Configuration

Example Gradle Kotlin DSL dependency:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

`application.yml` illustrating an AD LDAP endpoint:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://dc01.corp.example:636}
    base: ${LDAP_BASE_DN:DC=corp,DC=example}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      "java.naming.ldap.attributes.binary": "objectGUID"
~~~

Example technical bind DN: `CN=svc-directory-reader,OU=Service Accounts,DC=corp,DC=example`, with the password fetched from a secret manager. `java.naming.ldap.attributes.binary` is an environment property for the **JVM LDAP JNDI provider** instructing it to treat listed attribute names as binary. With providers that already treat `objectGUID` as binary, this may be redundant, but declaring it explicitly helps portability.

**This is not a universal standard setting across all LDAP clients:** behavior may vary across providers or JNDI versions; verify at runtime that the returned object is a `byte[]`. If additional binary attributes are needed, determine the list from the schema/provider—such as `objectSid` when actually used—but never reuse the GUID codec to decode SIDs.

Connections must use properly configured LDAPS or StartTLS with CA and hostname verification. Do not disable TLS checks just to read a GUID, and never commit credentials to Git.

### 6.2. DTO Read from the Directory

~~~java
import java.util.UUID;

public record AdDirectoryUser(
        UUID objectGuid,
        String relativeDn,
        String accountName,
        String displayName) {
}
~~~

`relativeDn` is only the **entry's current location** relative to the context base. `objectGuid` is the **entry identifier** returned by AD. Never store a DN in the GUID field or derive a GUID from a username.

### 6.3. Mapper with Type and Length Checks

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class AdDirectoryUserMapper
        implements ContextMapper<AdDirectoryUser> {

    @Override
    public AdDirectoryUser mapFromContext(Object source) {
        DirContextOperations entry = (DirContextOperations) source;

        Object rawValue = entry.getObjectAttribute("objectGUID");
        if (!(rawValue instanceof byte[] rawGuid)) {
            throw new IllegalStateException(
                    "objectGUID was not returned as byte[]");
        }

        return new AdDirectoryUser(
                AdObjectGuidCodec.fromAdBytes(rawGuid),
                entry.getDn().toString(),
                entry.getStringAttribute("sAMAccountName"),
                entry.getStringAttribute("cn"));
    }
}
~~~

The mapper intentionally **fails fast** when the server does not return the expected type. If the attribute is missing due to projection, ACLs, or JNDI configuration, never fabricate a fake GUID and never fall back to DN/email as an ID. In such cases, sync or identity lookup should surface a configuration/data error to operators.

Because the Java record returns `UUID` and `String`, callers cannot mutate the raw array. If an application retains `byte[]` in a DTO or cache, **clone on receipt and return** to prevent external mutation of the array contents.

### 6.4. Practical Query Using `LdapTemplate.search`

~~~java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class AdDirectoryReader {
    private final LdapTemplate ldapTemplate;
    private final AdDirectoryUserMapper mapper =
            new AdDirectoryUserMapper();

    public AdDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<AdDirectoryUser> byAccountName(String accountName) {
        if (accountName == null || accountName.isBlank()
                || accountName.length() > 128) {
            throw new IllegalArgumentException(
                    "Invalid account name");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("OU=People")
                .attributes("objectGUID", "sAMAccountName", "cn")
                .countLimit(20)
                .where("objectClass").is("user")
                .and("sAMAccountName").is(accountName);

        return ldapTemplate.search(query, mapper);
    }
}
~~~

Here, `.attributes(...)` explicitly requests `objectGUID` and the attributes needed by the DTO. Without requesting the GUID, the server might omit it from search results. `.where(...).is(accountName)` relies on the query builder to escape the **filter value**, avoiding direct string concatenation into LDAP syntax.

The search path `OU=People` is an example. Real AD trees may place users across multiple OUs, `CN=Users`, or other structures; adjust base/scope according to topology and ACLs. `objectClass=user` is AD-specific and **cannot** be ported verbatim to every OpenLDAP server.

`search` can return 0, 1, or multiple entries depending on the filter and search base. When business logic expects a single user, do not arbitrarily pick the first element; enforce a uniqueness policy and handle unexpected counts.

## 7. Finding an Entry by GUID Using a Binary LDAP Filter

Once you have a canonical GUID provided by a user or database, **do not** write directly:

~~~ldap
(objectGUID=00112233-4455-6677-8899-aabbccddeeff)
~~~

The `objectGUID` value in an AD filter is binary; a display UUID string like the one above is not the matching binary octet sequence. Convert the UUID to **AD-ordered byte[]** and escape each byte as `\hh` per RFC 4515.

For the sample GUID `00112233-4455-6677-8899-aabbccddeeff`, the well-formed filter is:

~~~ldap
(objectGUID=\33\22\11\00\55\44\77\66\88\99\aa\bb\cc\dd\ee\ff)
~~~

Each `\hh` represents one octet, including `00` bytes. This expresses a **binary assertion value**, not a wildcard filter. Escaping all 16 bytes ensures the value cannot break filter syntax.

### 7.1. Helper to Build a Filter with a Fixed Attribute Name

~~~java
import java.util.UUID;

public final class AdGuidFilters {
    private AdGuidFilters() {}

    public static String objectGuidEquals(UUID guid) {
        byte[] raw = AdObjectGuidCodec.toAdBytes(guid);
        return "(objectGUID="
                + AdObjectGuidCodec.escapeAsFilterOctets(raw)
                + ")";
    }
}
~~~

In this helper, **`objectGUID` is a server-chosen fixed attribute name**, and all bytes come from a parsed `UUID`. This is safe for building a templated binary filter; do not generalize it into a helper accepting arbitrary filter strings, arbitrary attribute names, or raw DNs from HTTP clients.

### 7.2. Integrating GUID Lookups into `LdapTemplate`

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public List<AdDirectoryUser> byGuid(
        LdapTemplate ldapTemplate, UUID guid) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("OU=People")
            .attributes("objectGUID", "sAMAccountName", "cn")
            .countLimit(2)
            .filter(AdGuidFilters.objectGuidEquals(guid));

    return ldapTemplate.search(query, new AdDirectoryUserMapper());
}
~~~

This example uses `OU=People` to bound the search region. If an entry can be moved to another OU, querying under the old OU will miss the entry even though its GUID did not change. Design the base to **cover the OUs within business scope**, combined with ACLs and authorization, rather than letting every HTTP request scan the whole root indiscriminately.

`countLimit(2)` detects unexpected duplicate matches when the application expects a unique GUID, though it does not replace proper error and invariant checks. In AD, `objectGUID` is designed to uniquely identify an object; if a query fails to return the expected entry, inspect the provider, byte conversion, base/scope, ACLs, replication, and entry lifecycle before concluding the object was deleted.

**Beware of double escaping:** the `\33...` string produced per RFC 4515 is an *already-escaped filter assertion value*. If you pass it as a **plain text value** to another filter builder that escapes backslashes again, the filter will no longer match the raw bytes. Pick **one** binary filter construction strategy and inspect the actual expression sent to the directory.

## 8. How Do `AttributesMapper`, `ContextMapper`, and ODM Differ?

You can read a GUID through several Spring LDAP layers, and the mapper choice affects DN access and type control.

| Mechanism | Data Passed to Mapper | Strengths | What to Watch with `objectGUID` |
| --- | --- | --- | --- |
| `AttributesMapper<T>` | `javax.naming.directory.Attributes`. | Simple when only attributes are needed. | Read `Attribute.get()` as `byte[]`, never force to String. |
| `ContextMapper<T>` | Context adapter, typically `DirContextOperations`. | Provides both DN and attributes, convenient for DTOs. | Call `getObjectAttribute("objectGUID")`, check `instanceof byte[]`. |
| `AbstractContextMapper<T>` | `DirContextOperations` in `doMapFromContext`. | Reusable mapper class without casting every time. | Apply codec and missing-field policy just like ContextMapper. |
| LDAP ODM `@Entry`/`@Attribute` | Entity via annotations. | Great for entries needing repositories and CRUD. | If mapping binary fields, handle types properly and **never accidentally write** AD-managed attributes. |

### 8.1. Minimal `AttributesMapper` Example

~~~java
import java.util.UUID;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public final class GuidOnlyMapper implements AttributesMapper<UUID> {

    @Override
    public UUID mapFromAttributes(Attributes attributes)
            throws NamingException {
        Attribute attribute = attributes.get("objectGUID");
        if (attribute == null) {
            throw new IllegalStateException("Missing objectGUID");
        }
        Object value = attribute.get();
        if (!(value instanceof byte[] raw)) {
            throw new IllegalStateException(
                    "objectGUID is not a byte[]");
        }
        return AdObjectGuidCodec.fromAdBytes(raw);
    }
}
~~~

`AttributesMapper` has no `getDn()` method. If you also need the DN, use `ContextMapper` or `AbstractContextMapper` as shown in section 6.

### 8.2. ODM Entities and Read-Only Attributes

A Spring Data LDAP entity for an AD user can be declared as:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "OU=People", objectClasses = {"top", "person",
        "organizationalPerson", "user"})
public class AdPersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "sAMAccountName")
    private String accountName;

    @Attribute(name = "cn")
    private String commonName;

    // Getters/setters, constructors, and other mappings depend on the project.
}
~~~

This sample entity **does not map `objectGUID` to a writable field**. For DTO queries needing a stable ID, use `AdDirectoryUserMapper` to read `objectGUID` separately. The reason is that `objectGUID` is managed by AD and must not be treated as an application attribute modifiable via `save`/`modifyAttributes`.

If a project wants ODM to map `objectGUID` bytes onto a read entity, verify binary mapping capabilities (such as library-supported BINARY attribute types), field loading, and **how to exclude the attribute from write operations** in your specific Spring LDAP version. Do not assume adding `@Attribute(name = "objectGUID")` is safe for repository `save` calls.

### 8.3. Separating Read DTOs from Write Entities

Separating **read DTOs** from **write entities** is especially useful when a directory contains server-managed attributes or sensitive data. If you only need to return name and GUID:

~~~java
public record DirectoryIdentityView(
        String guid,
        String displayName) {
}
~~~

A service can construct it from `AdDirectoryUser`:

~~~java
DirectoryIdentityView view = new DirectoryIdentityView(
        user.objectGuid().toString(),
        user.displayName());
~~~

Never return raw `byte[]` or full `DirContextOperations` objects to HTTP clients merely because the application could read them.

## 9. Designing `objectGUID` Storage in the Application Database

If using AD as an identity source and PostgreSQL for business data, link internal IDs to GUIDs using a **directory namespace**:

~~~text
Active Directory:
  provider_key:  corp-ad
  objectGUID:    00112233-4455-6677-8899-aabbccddeeff
  current DN:    CN=Lan Nguyen,OU=People,DC=corp,DC=example
                         |
                         v
directory_identity_link:
  provider_key:  corp-ad
  external_id:   00112233-4455-6677-8899-aabbccddeeff
  app_user_id:   10f4c8df-4c56-45f8-9b3c-a87875e3a3a3
                         |
                         v
app_user.id:      10f4c8df-4c56-45f8-9b3c-a87875e3a3a3
                         ^
                         |
orders.owner_id / audit.actor_id / permissions.subject_id
~~~

An example schema:

~~~sql
CREATE TABLE directory_identity_link (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    app_user_id        UUID NOT NULL REFERENCES app_user(id),
    provider_key       VARCHAR(100) NOT NULL,
    external_id        UUID NOT NULL,
    relative_dn        TEXT,
    account_snapshot   VARCHAR(200),
    last_seen_at       TIMESTAMPTZ,
    CONSTRAINT uq_directory_identity UNIQUE (provider_key, external_id)
);
~~~

In this example, `external_id` is a canonical UUID properly converted from the raw AD GUID; do not store mixed-endian byte strings as another ID format. If the same table links multiple providers whose external IDs are not UUIDs, use an appropriate text/discriminator column rather than forcing every source into `UUID`.

Synchronization rules:

1. Identify each entry via `(provider_key, external_id)`, not by DN or email.
2. When a rename/move preserves the GUID, update `relative_dn`/`account_snapshot` while preserving `app_user_id`.
3. When deleted and recreated with a new GUID, never automatically link the new person to the old user just because the login name matches.
4. If migrating to another directory changes GUIDs, follow an audited linking procedure with verification evidence.
5. Use unique constraints, transactions, and idempotent upserts to handle concurrent runs; do not assume LDAP and the database share a single transaction.

**Limitation:** `objectGUID` identifies a directory object—it does not state whether that user is allowed to log in or what roles they hold. Authentication and authorization remain the responsibility of Spring Security or your IdP and application policies.

## 10. Schema Notes and Differences Between LDAP Servers

| Issue | Active Directory | Directory Supporting `entryUUID` per RFC 4530 | Impact on Code |
| --- | --- | --- | --- |
| Entry identifier attribute | `objectGUID`. | `entryUUID` if server implements standard. | Requires provider adapter; do not hardcode one attribute for all servers. |
| Typical value format | 16-byte binary. | UUID string per RFC syntax. | AD needs endian codec; `entryUUID` does not use AD's `byte[]` codec by default. |
| Login name | Often `sAMAccountName`/`userPrincipalName`. | Often `uid`. | User lookup filters depend on schema, not just swapping URLs. |
| DN/RDN | Users may use `CN=...`, varied OUs. | Often `uid=...` per organization. | Do not guess DNs from usernames unless guaranteed by the directory. |
| Groups | `member`, `memberOf` per AD model. | May use `uniqueMember`, `member`, or another schema. | Configure group search/role resolution separately. |
| Server permissions | AD security descriptors/ACLs. | Vendor-specific ACL mechanisms. | Test with real bind accounts. |
| Replication | Follows domain controller topology. | Depends on server/architecture. | Data/attributes may not sync immediately across endpoints. |

If an application uses Spring Data LDAP against multiple directory products, define a provider-specific `DirectoryIdentityAdapter` that returns a **normalized external ID**, then share the downstream sync flow:

~~~java
public interface DirectoryIdentityAdapter {
    String providerKey();
    String externalIdOf(Object ldapEntry);
}
~~~

This interface illustrates the design boundary. In production code, prefer typed `DirContextOperations`/domain parameters over `Object` where appropriate, and test AD binary GUIDs, `entryUUID`, and different schemas separately. In particular, **never treat `objectSid` as a GUID** or pass binary SID data into `UUID.fromString(...)`.

## 11. Testing the Converter Without an LDAP Server

Because the codec consists of pure Java methods, you can unit test it with a known GUID and byte sequence.

### 11.1. JUnit 5: Decode and Encode Directions

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HexFormat;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class AdObjectGuidCodecTest {

    private static final UUID GUID = UUID.fromString(
            "00112233-4455-6677-8899-aabbccddeeff");
    private static final byte[] RAW = HexFormat.of().parseHex(
            "33221100554477668899aabbccddeeff");

    @Test
    void convertsRawAdBytesToCanonicalGuid() {
        assertEquals(GUID, AdObjectGuidCodec.fromAdBytes(RAW));
    }

    @Test
    void convertsGuidBackToAdBytes() {
        assertArrayEquals(RAW, AdObjectGuidCodec.toAdBytes(GUID));
    }

    @Test
    void createsBinaryFilterAssertionValue() {
        assertEquals(
                "\\33\\22\\11\\00\\55\\44\\77\\66"
                + "\\88\\99\\aa\\bb\\cc\\dd\\ee\\ff",
                AdObjectGuidCodec.escapeAsFilterOctets(RAW));
    }

    @Test
    void rejectsInvalidLength() {
        assertThrows(IllegalArgumentException.class,
                () -> AdObjectGuidCodec.fromAdBytes(new byte[15]));
        assertThrows(IllegalArgumentException.class,
                () -> AdObjectGuidCodec.fromAdBytes(null));
    }

    @Test
    void validatesInputGuidText() {
        assertEquals(GUID, GuidInput.parse(GUID.toString()));
        assertThrows(IllegalArgumentException.class,
                () -> GuidInput.parse("00112233"));
    }
}
~~~

**Why is testing with a fixed byte sequence important?** If you only test `fromAdBytes(toAdBytes(uuid)) == uuid`, both functions could share the exact same inverse bug and still pass. The fixed vector `00112233-...` ↔ `33 22 11 00 ...` catches endianness bugs in every field group.

### 11.2. Testing the Mapper When Attributes Have the Wrong Type

Add cases for:

- `objectGUID` omitted (excluded from projection or blocked by ACL).
- JNDI returning a `String` or unexpected object type instead of `byte[]`.
- Byte arrays with 0, 15, or 17 elements.
- GUIDs containing `00`, `ff`, and high-bit-set bytes to verify unsigned integer conversion.
- Mapper extracting the correct relative DN and login name even when the user's RDN is `CN`.

With `DirContextAdapter`, you can construct a mock context with a binary `objectGUID` attribute, though creation/return behavior should be verified against your library version. Unit-testing mappers does not replace JNDI integration testing against a real domain controller or AD-compatible test environment.

## 12. Integration Testing Against a Directory

### 12.1. Verifying Attributes Returned by AD

In an authorized environment, run `ldapsearch` with a read-only service account:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://dc01.corp.example:636" \
  -D "CN=svc-directory-reader,OU=Service Accounts,DC=corp,DC=example" -W \
  -b "OU=People,DC=corp,DC=example" -s sub \
  "(sAMAccountName=lan)" dn objectGUID sAMAccountName cn
~~~

`-W` prompts interactively for the password; keep passwords off the command line and out of logs. If `objectGUID` prints as `objectGUID:: ...`, that is Base64 of the binary bytes. You can cross-check the canonical GUID using organization-approved AD admin tools. Note that `ldapsearch` and the JVM may use different TLS truststores.

If the search does not return `objectGUID`:

1. Verify the entry, base/scope, and AD-appropriate filter.
2. Confirm `objectGUID` was explicitly requested.
3. Check the bind account's read permissions and server policies.
4. Verify JNDI binary settings if Java receives the wrong type.
5. Never fall back to `sAMAccountName`/DN as a substitute stable ID.

### 12.2. Entry Lifecycle Integration Matrix

| Scenario | Action in Test Environment | Expectation |
| --- | --- | --- |
| Read user's GUID. | Search by `sAMAccountName`, request `objectGUID`. | Java receives 16 bytes; codec converts to canonical GUID. |
| Re-query by GUID. | Use binary filter `(objectGUID=\hh...)`. | Returns original entry under appropriate base/scope. |
| Rename CN or move OU. | Validly change test entry's DN. | GUID still represents the same entry; GUID search finds it in the new scope. |
| Delete and recreate with same username. | Use authorized test data. | New GUID typically differs; system does not auto-merge with old link. |
| JNDI binary setting misconfigured. | Inspect actual attribute runtime type. | Clear warning/exception; never silently convert to String. |
| Search returns `cn` without `objectGUID`. | Restrict attribute projection. | Mapper reports missing GUID without fabricating a fake ID. |
| Bind account loses read rights. | Tighten ACLs in test environment. | Query fails or omits attribute; never treated as a new identity. |
| Second server not yet synced. | Read same user from another replica. | Do not conclude entry was deleted from one empty/stale result. |
| Read-only account tries to edit `objectGUID`. | Only in a controlled test environment. | Server rejects write; app has no GUID-write flow. |
| GUID input missing hyphens or wrong length. | Call API accepting string GUID. | Validation rejects input before sending any LDAP filter. |

Tests that rename, delete, or create entries must only run against a **test directory** within authorized permissions. Never run them directly against production data or real user accounts.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ClassCastException` casting `objectGUID` to `String`. | Attribute is binary. | Read `byte[]` via `getObjectAttribute`/JNDI and pass to codec. |
| Printed UUID differs from GUID shown in AD. | Reading 16 bytes as two big-endian longs or swapping bytes wrongly. | Verify Data1/Data2/Data3 little-endian and Data4 big-endian rules. |
| `UUID.fromString(...)` fails reading `objectGUID`. | Passing raw binary bytes or Base64 into string UUID parser. | Convert raw 16 bytes using `AdObjectGuidCodec.fromAdBytes`. |
| GUID filter returns no entry. | Passing display UUID string instead of binary filter, or wrong base. | Convert UUID → AD bytes → `\hh`; verify scope and permissions. |
| Mapper reports missing `objectGUID`. | Query omitted attribute, insufficient ACLs, or JNDI misconfigured. | Check projection/bind permissions and server schema. |
| GUID unexpectedly "changes" after recreating account. | Likely a brand-new entry despite matching DN/email/username. | Use verified provisioning/linking workflows; do not conflate two identities. |
| Repository `save` tries to modify `objectGUID`. | Entity mapped operational/server-managed attribute as writable field. | Separate read DTO and write entity; never let app write GUIDs. |
| TLS/bind error despite correct codec code. | JVM truststore, certificate, account secret, or ACLs. | Fix connection/permissions first; codec cannot fix bind failures. |
| Data from two servers disagrees. | Different directory/forest or replication lag. | Tag with `provider_key`, monitor replication, and query authoritative source. |

Also note that `objectGUID` differs in structure from other binary attributes such as `objectSid`. Do not try to write one generic `byte[] -> UUID` converter for all binary attributes; select codecs based on each attribute's **schema and semantics**.

## 14. Practice Exercise

A Spring Boot application reads users from AD with base `DC=company,DC=internal`, a read-only service account, and the following entry:

~~~text
DN:               CN=Mai Le,OU=Employees,DC=company,DC=internal
sAMAccountName:   mai
cn:               Mai Le
objectGUID text:  00112233-4455-6677-8899-aabbccddeeff
objectGUID bytes: 33 22 11 00 55 44 77 66 88 99 aa bb cc dd ee ff
~~~

**Tasks:**

1. Explain why you should not use `getStringAttribute("objectGUID")` or `new String(rawBytes)` to obtain the canonical GUID.
2. Use `ByteBuffer` or byte-group manipulation to convert the data above into the right UUID; specify which groups are little-endian.
3. Write a unit test verifying that `UUID.fromString("00112233-4455-6677-8899-aabbccddeeff")` corresponds to the given 16 bytes.
4. Construct a binary LDAP filter for the GUID; explain how it differs from `(objectGUID=00112233-...)`.
5. Write an `LdapQueryBuilder` requesting `objectGUID`, `sAMAccountName`, and `cn` under `OU=Employees`.
6. If the user moves from `OU=Employees` to `OU=Alumni` while keeping the same GUID, which key should the application use to preserve the database link, and how should the search base be adjusted?
7. If a user with `sAMAccountName=mai` is deleted and recreated with a different GUID, may the application auto-link it to the old record solely because username/email match?
8. Explain the differences between `objectGUID` and `entryUUID` or `objectSid`; why are different adapters required?
9. If the bind account can read `cn` but cannot see `objectGUID`, list three things to check before changing the mapping.

**Answer Hints:**

- AD GUIDs are 16 bytes with mixed byte order; the first three groups (`4+2+2` bytes) are interpreted as little-endian, and the last eight bytes preserve order.
- Tests must verify the known byte vector `33221100554477668899aabbccddeeff` → `00112233-4455-6677-8899-aabbccddeeff`, not just round-trip equality.
- Binary filter: `(objectGUID=\33\22\11\00\55\44\77\66\88\99\aa\bb\cc\dd\ee\ff)`.
- Query uses `.base("OU=Employees").attributes("objectGUID","sAMAccountName","cn")` and safely filters by username or GUID.
- Store `(provider_key, objectGUID)` as the external link key to `app_user.id`; DN is only a snapshot. If the user moves OUs, broaden to an authorized search region or query by GUID against an authoritative source.
- Delete/recreate starts a new entry lifecycle; do not auto-merge into the old user by username/email.
- `entryUUID` is normally an RFC 4530 string UUID; `objectSid` is a binary SID with a different structure from a GUID.
- Check that the projection requested the attribute, check ACLs/server permissions, and verify JNDI binary settings before inventing any fallback ID.

## 15. Takeaways

**`objectGUID` in Active Directory is 16-byte binary data, not a direct UUID string.** To display or store it as `java.util.UUID`, read the first three fields as **little-endian** (4 + 2 + 2 bytes) and the last eight bytes as **big-endian**. To re-query an entry by GUID, convert the UUID back into the exact 16 AD bytes and escape each octet as `\hh` in the LDAP filter.

In Spring Data LDAP, `LdapTemplate` and `ContextMapper`/`AttributesMapper` give you explicit control over binary attributes. ODM/repositories work well for CRUD entries, but require caution around server-managed attributes like `objectGUID`. When linking data to an application database, combine **provider key + GUID**, treating DN and username as mutable snapshots. Finally, verify with fixed test vectors, real LDAP queries, least-privilege ACLs, TLS, and rename/delete/recreate scenarios.

### References

- [Microsoft — objectGUID Attribute](https://learn.microsoft.com/en-us/windows/win32/adschema/a-objectguid)
- [Microsoft — Using objectGUID to Bind to an Object](https://learn.microsoft.com/en-us/windows/win32/ad/using-objectguid-to-bind-to-an-object)
- [Microsoft — GUID Structure](https://learn.microsoft.com/en-us/windows/win32/api/guiddef/ns-guiddef-guid)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530)
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Java SE 17 — ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html)
