# Converting Timestamps and Schema-Aware Data Types When Mapping LDAP Results

## 1. Why can a single LDAP value require different Java types?

In **Spring Data LDAP**, repositories and `LdapTemplate` allow a Java application to read, search, and modify directory entries. Every entry has a **Distinguished Name (DN)**, `objectClass` values, and a set of attributes defined by the **LDAP schema**. When Spring LDAP maps search results to Java objects, the application must understand **attribute syntax** rather than just eyeballing text output from `ldapsearch`.

For example, suppose an entry contains:

~~~text
dn: uid=alice,ou=people,dc=example,dc=org
uid: alice
cn: Alice Nguyen
employeeNumber: 000812
modifyTimestamp: 20261126153045Z
jpegPhoto:: <BASE64_OF_SAMPLE_IMAGE>
~~~

The Java fields do not all share the same type:

| LDAP Data | Typical type received at JNDI layer | Suitable business Java type |
| --- | --- | --- |
| `uid`, `cn` | `String` | `String` |
| `employeeNumber` | `String` | **`String`**, because preserving leading zeros is meaningful |
| `modifyTimestamp` | `String` | `Instant` after parsing per LDAP syntax |
| Schema-defined integer attribute | Usually `String` | `long`/`BigInteger` after range validation |
| Schema-defined boolean attribute | Usually `String` | `boolean`/`Boolean`, strictly parsing **TRUE/FALSE** |
| `jpegPhoto` | `byte[]` if provider recognizes binary | `byte[]`, not Base64 text |
| DN-typed attribute | Usually `String` | `javax.naming.Name`/`LdapName` if needed by business logic |
| Multi-valued attribute | `Attribute` with multiple values | `List<T>` or corresponding collection |

A very common bug is assuming every digit-looking value is a `long`, every date/time is a `LocalDateTime`, or every Base64-displayed field should be stored as a `String`. **The schema and business semantics determine the right type conversion.**

This lesson guides you through **raw LDAP -> JNDI `Attributes` -> Spring LDAP ODM/Repository -> business Java types**; writing a proper timestamp converter; handling binary, numeric, boolean, and DN data; and designing tests to catch timezone errors, precision loss, and dropped multi-valued data.

## 2. Map of result mapping layers

~~~mermaid
flowchart LR
    A["LDAP server: DN, schema, attribute values"] --> B["Search/Lookup via JNDI"]
    B --> C["Attributes / Attribute"]
    C --> D{"Mapping approach?"}
    D --> E["AttributesMapper or ContextMapper"]
    D --> F["ODM: @Entry, @Attribute, @Id"]
    E --> G["Java Value Object / DTO"]
    F --> G
    G --> H["Application: business logic, API, tests"]
~~~

Each layer has a distinct responsibility:

1. **LDAP server** stores and returns values according to attribute syntax, matching rules, ACLs, schema, and `objectClass` definitions.
2. **JNDI LDAP provider** exposes attributes via `javax.naming.directory.Attributes`; each value is usually `String` or `byte[]`, not automatically `Instant` or `BigInteger`.
3. **`LdapTemplate` + `AttributesMapper`** lets the application read raw values and convert types with explicit logic.
4. **Spring LDAP ODM** maps attributes onto entity fields; a `ConversionService`/`Converter` can be configured to convert to business Java types.
5. **Service/API** defines which data is exposed, how missing values are interpreted, display timezones, and domain-specific rules.

> **Important point:** `@Attribute(name="modifyTimestamp")` specifies the LDAP attribute name; the annotation itself **does not** automatically turn every date/time string into an `Instant`. To guarantee proper typing, you need an appropriate converter or explicit conversion in the service layer.

## 3. LDAP schema: attribute names alone are not enough to infer types

An **attribute type** definition in an LDAP schema can describe:

- The **OID** and name of the attribute, such as `cn`, `uid`, `modifyTimestamp`.
- **SYNTAX OID**: representation/validation rules, e.g., Boolean, Integer, Generalized Time.
- **EQUALITY**, **ORDERING**, **SUBSTR** matching rules: how the server compares values in filters.
- Whether the attribute is **single-valued/multi-valued**, user/operational, modifiable or server-managed.
- Which `objectClass` definitions allow or require that attribute.

Common LDAP syntaxes per RFC 4517:

| LDAP syntax | Syntax OID | Example attribute/value | How to read in Java |
| --- | --- | --- | --- |
| Directory String | `1.3.6.1.4.1.1466.115.121.1.15` | `cn: Alice Nguyen` | `String` |
| IA5 String | `1.3.6.1.4.1.1466.115.121.1.26` | Certain ASCII text attributes | `String`, check schema/encoding |
| Boolean | `1.3.6.1.4.1.1466.115.121.1.7` | `TRUE`, `FALSE` | Parse with strict validation |
| Integer | `1.3.6.1.4.1.1466.115.121.1.27` | `42`, `-12` | `BigInteger` or number with overflow check |
| Generalized Time | `1.3.6.1.4.1.1466.115.121.1.24` | `20261126153045Z` | `Instant` after parsing |
| Distinguished Name | `1.3.6.1.4.1.1466.115.121.1.12` | `uid=alice,ou=people,...` | `Name`/`LdapName` |
| Octet String | `1.3.6.1.4.1.1466.115.121.1.40` | Byte data | `byte[]` |

Never rely solely on an attribute's **name** to assume it has the exact same syntax across every directory. Active Directory, OpenLDAP, and other directory vendors may define custom types and extended attributes. In particular, attributes containing `time`, `date`, or `expire` in their names **do not necessarily use Generalized Time**.

### 3.1. Inspecting schema and raw responses

When permitted, you can query the LDAP server for `subschemaSubentry`, read `attributeTypes` definitions, or consult the vendor's official schema documentation. Subschema visibility depends on ACLs and server settings.

Example to **observe attribute values** at a known DN:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn employeeNumber modifyTimestamp
~~~

`-W` prompts for the password interactively instead of exposing it on the command line. The LDAP server's TLS/CA/hostname must be verified before trusting results. Returned data may be filtered by ACLs or attribute selection.

**`modifyTimestamp` is an operational attribute** typically maintained by the server and may not appear when a client only requests `*`. With OpenLDAP clients, you can request `+` or name the operational attribute explicitly. If the value is not returned, you cannot immediately conclude "the entry was never modified".

## 4. Converting `GeneralizedTime` to `Instant`

### 4.1. Distinguishing an instant from local time

According to RFC 4517, LDAP **Generalized Time** syntax can include hours, minutes, seconds, fractional parts, and a timezone. Common representations:

~~~text
20261126153045Z           -> 2026-11-26 15:30:45 UTC
20261126153045.125Z       -> 2026-11-26 15:30:45.125 UTC
20261126223045+0700       -> 2026-11-26 22:30:45 UTC+07:00
~~~

Both the first and third lines represent **the exact same instant in time**.

`java.time.Instant` is a strong fit for:

- Entry creation or modification timestamps (`createTimestamp`, `modifyTimestamp`).
- Event timestamps, when the LDAP attribute truly stores **an instant**.
- Comparing absolute timestamps across servers in different timezones.

`LocalDateTime` **carries no timezone/offset information**, so it is not an appropriate canonical type for a timezone-aware LDAP timestamp. If a user needs to view Vietnam local time, convert **at display time**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant modifiedAt = Instant.parse("2026-11-26T15:30:45Z");

ZonedDateTime localDisplay =
    modifiedAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

// Output: 2026-11-26T22:30:45+07:00[Asia/Ho_Chi_Minh]
~~~

Do not use the server's default JVM timezone to guess offsets when LDAP data already includes `Z` or `+0700`. Deploying in another region must never alter the **Instant** representing the same timestamp.

### 4.2. Why not call `Instant.parse` directly?

`Instant.parse` handles ISO-8601 strings such as `2026-11-26T15:30:45Z`; it does **not** directly parse the common LDAP format `20261126153045Z`.

Incorrect:

~~~java
// Not a format that Instant.parse accepts directly.
Instant instant = Instant.parse("20261126153045Z");
~~~

The proper way is to parse with a `DateTimeFormatter` matching the source syntax, then convert to `Instant`.

### 4.3. Java converter for common Generalized Time formats

The example below accepts values with **full hours-minutes-seconds**, timezone `Z` or offset `+HHMM`/`-HHMM`, and fractional **seconds** with a dot separator. This is a **well-defined subset** of RFC 4517 suitable for many standard directories.

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.util.Locale;

public final class LdapGeneralizedTime {

    private LdapGeneralizedTime() {}

    private static final DateTimeFormatter INPUT =
        new DateTimeFormatterBuilder()
            .appendPattern("uuuuMMddHHmmss")
            .optionalStart()
            .appendFraction(ChronoField.NANO_OF_SECOND, 1, 9, true)
            .optionalEnd()
            .appendOffset("+HHMM", "Z")
            .toFormatter(Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    private static final DateTimeFormatter OUTPUT =
        new DateTimeFormatterBuilder()
            .appendPattern("uuuuMMddHHmmss")
            .appendFraction(ChronoField.NANO_OF_SECOND, 0, 9, true)
            .appendLiteral('Z')
            .toFormatter(Locale.ROOT)
            .withZone(ZoneOffset.UTC);

    public static Instant parseCommon(String ldapValue) {
        if (ldapValue == null || ldapValue.isBlank()) {
            throw new IllegalArgumentException("Missing GeneralizedTime");
        }

        return OffsetDateTime.parse(ldapValue, INPUT).toInstant();
    }

    public static String formatUtc(Instant instant) {
        if (instant == null) {
            throw new IllegalArgumentException("Missing Instant");
        }
        return OUTPUT.format(instant);
    }
}
~~~

Example:

~~~java
Instant a = LdapGeneralizedTime.parseCommon("20261126153045Z");
Instant b = LdapGeneralizedTime.parseCommon("20261126223045+0700");

assert a.equals(b);
assert "20261126153045Z".equals(
    LdapGeneralizedTime.formatUtc(a)
);
~~~

**Intentional parser limitations:**

- RFC 4517 allows several variants such as **omitting seconds**, fractions applied to the trailing time unit, commas as decimal separators, hour-only offsets, and leap seconds. The parser above **does not claim to support all of them**.
- Production test suites must inventory actual values from the target directory. If the server emits another variant, extend the parser per **specification/schema** rather than adding ambiguous string `replace` hacks.
- For timestamps with **leap second `60`**, `java.time` APIs require an explicit policy; do not silently rewrite `60` to `59`.
- When data has sub-nanosecond precision, define clear keep/truncate/round rules; the example above accepts up to 9 fractional digits.
- Prefer UTC for **written values** when the schema permits; local timezone formatting belongs in the UI.

### 4.4. Operational attributes: never write them manually

`createTimestamp` and `modifyTimestamp` belong to **server-managed** attributes in many directories. They are typically read for display, auditing, or diagnostics—**not** fields an application arbitrarily `save`s back.

If an entry does not return `modifyTimestamp`, possible causes include: the operational attribute was not requested, ACLs deny read access, the directory does not support it, or a different modeling approach is used. Never invent a timestamp and write it to LDAP just to avoid a `null` Java field.

## 5. Reading raw data with `LdapTemplate` before mapping

When a timestamp or numeric field maps incorrectly, the fastest way to isolate the issue is to use `AttributesMapper` to inspect raw values, bypassing ODM.

Assuming `ContextSource.base = dc=example,dc=org`:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;

public final class EntryTypeInspector {

    private final LdapTemplate ldapTemplate;

    public EntryTypeInspector(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record RawInfo(
        String modifiedValue,
        String numberValue,
        String photoJavaType
    ) {}

    public RawInfo inspectAlice() throws Exception {
        Name dn = new LdapName("uid=alice,ou=people");

        return ldapTemplate.lookup(
            dn,
            new String[] {
                "modifyTimestamp", "employeeNumber", "jpegPhoto"
            },
            attrs -> {
                String modified = readText(attrs.get("modifyTimestamp"));
                String number = readText(attrs.get("employeeNumber"));

                Attribute photo = attrs.get("jpegPhoto");
                Object photoValue =
                    photo == null || photo.size() == 0
                        ? null
                        : photo.get();

                String photoType =
                    photoValue == null ? null
                        : photoValue.getClass().getName();

                return new RawInfo(modified, number, photoType);
            }
        );
    }

    private static String readText(Attribute attribute)
            throws javax.naming.NamingException {

        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        if (!(value instanceof String stringValue)) {
            throw new IllegalStateException(
                "Attribute is not a String: "
                + value.getClass().getName()
            );
        }
        return stringValue;
    }
}
~~~

Sample output:

~~~text
RawInfo[
  modifiedValue=20261126153045Z,
  numberValue=000812,
  photoJavaType=[B
]
~~~

The Java runtime class name `[B` means `byte[]`. Never read or log image bytes or secret tokens when you only intend to inspect types.

**Point to note:** `attrs.get("modifyTimestamp")==null` only indicates the attribute **was absent from this response**; it is not enough to assert the entry has no modification timestamp. If the raw values are accurate while the ODM entity is wrong, inspect the ODM annotations and converters next.

### 5.1. When you need the DN context of each SearchResult

`AttributesMapper` focuses on attributes; if you need the **entry's DN** for conversion, reconciliation, or display, use an appropriate `ContextMapper` or Spring LDAP's `DirContextAdapter`.

The DN is not a regular `Attribute` like `uid` or `cn`; do not look up `attrs.get("dn")` and treat `null` as a schema bug. With ODM's `@Id`, the DN maps to a **`javax.naming.Name`** field, not an arbitrary text field.

## 6. ODM and `ConversionService`: mapping from raw LDAP to entities

### 6.1. A safe raw-typed entity mapping

In Spring LDAP ODM, an entity requires `@Entry` and `@Id` from `org.springframework.ldap.odm.annotations`.

~~~java
import java.time.Instant;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    // May contain leading zeros, so keep as String.
    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    // Operational attribute typically managed by the server.
    @Attribute(name = "modifyTimestamp", readonly = true)
    private String modifiedAtRaw;

    @Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)
    private byte[] photo;

    @Transient
    private String displayLabel;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name value) { dn = value; }

    public String getUid() { return uid; }
    public void setUid(String value) { uid = value; }

    public String getFullName() { return fullName; }
    public void setFullName(String value) { fullName = value; }

    public String getEmployeeNumber() { return employeeNumber; }
    public void setEmployeeNumber(String value) {
        employeeNumber = value;
    }

    public String getModifiedAtRaw() { return modifiedAtRaw; }
    public void setModifiedAtRaw(String value) {
        modifiedAtRaw = value;
    }

    public byte[] getPhoto() { return photo; }
    public void setPhoto(byte[] value) { photo = value; }

    public Instant getModifiedAtForDisplay() {
        return modifiedAtRaw == null
            ? null
            : LdapGeneralizedTime.parseCommon(modifiedAtRaw);
    }
}
~~~

In this example, `getModifiedAtForDisplay()` computes an `Instant` from the raw string on read; it has no separate ODM field to write back to the directory.

Meaning of annotations:

- `@Entry` maps entries by `objectClass` and base.
- `@Id Name dn` holds the DN (usually relative to the configured base).
- `@Attribute(name="cn")` maps the Java `fullName` property from LDAP `cn`.
- `@Attribute(name="modifyTimestamp", readonly=true)` marks that the field must not be written back during ODM updates.
- `@Attribute(type=Attribute.Type.BINARY)` indicates `jpegPhoto` is binary, not `String`.
- `@Transient` excludes UI-only `displayLabel` so it is never persisted to the directory.

**Never design `modifiedAtForDisplay` as a persisted ODM field**, since local timezone presentation is not a new directory attribute.

**Warning:** Operational attributes may not be returned by some ODM query paths even when `@Attribute` is properly declared. When timestamps are needed for reconciliation, explicitly request `modifyTimestamp` via `LdapTemplate.lookup` or `SearchControls` and verify ACLs.

### 6.2. Converter to map `String` directly to `Instant`

Spring LDAP ODM supports Spring's **`ConversionService`**. In Spring Boot versions that integrate `ObjectDirectoryMapper`, `Converter` beans registered in the ApplicationContext can be applied during mapping.

Example converter for fields whose schema actually uses **common GeneralizedTime**:

~~~java
import java.time.Instant;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public final class GeneralizedTimeToInstant
        implements Converter<String, Instant> {

    @Override
    public Instant convert(String source) {
        return LdapGeneralizedTime.parseCommon(source);
    }
}
~~~

The entity can then declare:

~~~java
@Attribute(name = "whenCreated", readonly = true)
private Instant createdAt;
~~~

**Conditions for safe usage:**

1. Verified that `whenCreated` uses **GeneralizedTime** per the directory schema (or vendor equivalent).
2. `ObjectDirectoryMapper` actually uses the `ConversionService` containing this converter; verify Spring Boot / custom `LdapTemplate` wiring with an integration test.
3. The query genuinely **requests and receives** the attribute; a converter cannot fabricate values for an attribute hidden by ACLs.
4. `Converter<String, Instant>` typically applies to every `String -> Instant` mapping in that conversion service. If the same application reads Active Directory's `accountExpires` in FILETIME format, **you cannot share** this single parser across both.

For applications that need to write an **application-owned** GeneralizedTime attribute (not a server-managed operational timestamp), a reverse converter may be needed:

~~~java
import java.time.Instant;

import org.springframework.core.convert.converter.Converter;

public final class InstantToGeneralizedTime
        implements Converter<Instant, String> {

    @Override
    public String convert(Instant source) {
        return LdapGeneralizedTime.formatUtc(source);
    }
}
~~~

Register the write direction only when business rules and schema permit updating that attribute. Accidentally registering a converter does not make `modifyTimestamp` writable.

### 6.3. Without Spring Boot auto-configuration

You can configure an `ObjectDirectoryMapper` wired with a conversion service and attach it to `LdapTemplate` via `setObjectDirectoryMapper(...)`. Spring LDAP provides related configuration helpers such as `ObjectDirectoryMapperConfiguration`; exact bean details depend on the version.

Pitfall to avoid: merely creating a `ConversionService` bean **does not guarantee** that a **manually constructed** `LdapTemplate` (`new LdapTemplate(contextSource)`) uses it. Explicitly wire the mapper and test with a real attribute entry.

**Simpler alternative:** store the raw value as a `String` on the entity and parse it to `Instant` in the service layer. This reduces risk when the same directory contains **multiple timestamp formats** or vendor-specific values.

## 7. Integer, Boolean, and digit strings: do not convert by guesswork

### 7.1. Distinguishing true integers from business codes

Suppose:

~~~text
employeeNumber: 000812
loginFailureCount: 12
~~~

- `employeeNumber` may be an **employee code**. Converting it to `int` strips leading zeros and can break identification.
- `loginFailureCount`, if defined as Integer by the schema, can be parsed to a numeric type, while still accounting for bounds and the meaning of `null` vs. `0`.

Parsing a raw LDAP integer string:

~~~java
import java.math.BigInteger;

public final class LdapNumbers {
    public static BigInteger integerValue(String raw) {
        if (raw == null || !raw.matches("-?(0|[1-9][0-9]*)")) {
            throw new IllegalArgumentException("Invalid LDAP integer");
        }
        return new BigInteger(raw);
    }

    public static long longValueExact(String raw) {
        return integerValue(raw).longValueExact();
    }
}
~~~

Use `longValueExact()` to throw when a value exceeds `long` range; never call `longValue()` unchecked, as it silently **overflows/truncates**.

**Note:** The regex above intentionally accepts canonical decimal integer representations. If a directory/vendor permits other syntax variants, validate against the attribute's schema. `BigInteger` merely prevents overflow when holding large numbers; it does not prove a value makes business sense.

### 7.2. Parsing booleans per LDAP syntax

Standard LDAP Boolean uses the literal strings **`TRUE`** or **`FALSE`** (per schema/matching rules). Avoid `Boolean.parseBoolean(raw)` when invalid values must be caught, because Java returns `false` for any unrecognized string, blurring **FALSE** with **corrupted/unexpected data**.

~~~java
public static boolean ldapBoolean(String raw) {
    if ("TRUE".equals(raw)) {
        return true;
    }
    if ("FALSE".equals(raw)) {
        return false;
    }
    throw new IllegalArgumentException(
        "Invalid LDAP Boolean value: " + raw
    );
}
~~~

If a vendor encodes a flag as `0/1`, a bitmask, or a custom string, **that is not automatically LDAP Boolean syntax**. Read the specific attribute definition before writing a converter.

### 7.3. Missing values do not mean default values

When `attrs.get("loginFailureCount") == null`, the application should not default to `0` if business logic distinguishes **lacking read permission**, **attribute absent**, and **value is 0**.

Depending on your API, you can use:

~~~java
import java.math.BigInteger;
import java.util.Optional;

public static Optional<BigInteger> optionalInteger(String raw) {
    return raw == null
        ? Optional.empty()
        : Optional.of(LdapNumbers.integerValue(raw));
}
~~~

If the value was withheld by ACLs, `Optional.empty()` only expresses **absent from received data**, not that the attribute does not exist on the server.

## 8. DN types and multi-valued data

### 8.1. A DN is hierarchical, not an arbitrary string

Attributes like `member` or `uniqueMember` in a group can hold full DNs:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=alice,ou=people,dc=example,dc=org
uniqueMember: uid=bob,ou=people,dc=example,dc=org
~~~

When manipulating DN structure, parse with `LdapName`:

~~~java
import javax.naming.InvalidNameException;
import javax.naming.Name;
import javax.naming.ldap.LdapName;

public static Name parseDn(String raw)
        throws InvalidNameException {

    return new LdapName(raw);
}
~~~

DNs have special characters and escaping rules under RFC 4514. Never use `split(",")` to extract DN components or compare two DNs as unnormalized strings.

**Distinguish** DNs inside the `uniqueMember` attribute from `@Id Name dn` on the group entry itself. `@Id` identifies **the entry being read**, whereas `uniqueMember` is an **attribute holding referenced DNs**.

### 8.2. Multi-valued attributes must read all values

JNDI `Attribute.get()` returns only **one** value. If an attribute has multiple values, iterate over all of them:

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.ldap.LdapName;
import javax.naming.Name;

public static List<Name> readMemberDns(Attribute attr)
        throws Exception {

    List<Name> result = new ArrayList<>();
    if (attr == null) {
        return result;
    }

    for (int i = 0; i < attr.size(); i++) {
        Object raw = attr.get(i);
        if (!(raw instanceof String dn)) {
            throw new IllegalStateException("Member DN is not a String");
        }
        result.add(new LdapName(dn));
    }
    return result;
}
~~~

LDAP does not guarantee that the values of a **multi-valued attribute** have a meaningful business order. If the application needs alphabetical display, sort explicitly in the service/UI layer. Never treat `attr.get(0)` as "the highest-priority first member".

If the schema defines an attribute as **single-valued**, do not map it as an arbitrary collection and write multiple values; the server will reject it with a schema violation.

## 9. Binary data and custom attributes

Some attributes, such as `jpegPhoto`, `userCertificate`, or enterprise blob attributes, are not text. `ldapsearch` typically renders binary values in LDIF Base64 using `::`:

~~~ldif
jpegPhoto:: <BASE64_OF_SYNTHETIC_TEST_IMAGE>
~~~

That is **LDIF's text representation**, not an indication that JNDI should return a Base64 `String`.

In Spring LDAP ODM, you can use:

~~~java
@Attribute(
    name = "jpegPhoto",
    type = Attribute.Type.BINARY
)
private byte[] photo;
~~~

The JNDI LDAP provider has a dedicated binary attribute property if it does not automatically recognize a custom attribute:

~~~text
java.naming.ldap.attributes.binary
~~~

Depending on the `ContextSource` and JDK/Spring LDAP version, register the attribute in the provider's environment properties, then verify `attrs.get("...").get().getClass()` returns `byte[]`.

Some servers return attribute names with an **option**, such as `userCertificate;binary`. If `attrs.get("userCertificate")` returns `null`, inspect the actual returned attribute IDs before concluding data is missing.

**Never decode DER/certificate bytes into a `String` using UTF-8.** If business logic needs an `X509Certificate`, use the X.509 APIs after obtaining raw `byte[]`; successfully parsing a certificate **does not prove** the certificate is trusted.

## 10. Active Directory: `accountExpires` is not GeneralizedTime

This is one of the most common conversion traps when one application integrates with multiple directories.

In **Microsoft Active Directory**, `accountExpires` is typically a 64-bit Windows FILETIME integer: **the count of 100-nanosecond intervals since `1601-01-01T00:00:00Z`**, not a `yyyyMMddHHmmssZ` string.

Per Microsoft documentation, two **never-expires** sentinel values for `accountExpires` can be:

~~~text
0
9223372036854775807
~~~

Passing these values to `LdapGeneralizedTime.parseCommon(...)` fails with a format error. Treating `0` as `Instant.EPOCH` would mistakenly classify a "never expires" account as expired since 1970.

### 10.1. Converter handling sentinels

~~~java
import java.math.BigInteger;
import java.time.Instant;
import java.util.Optional;

public final class ActiveDirectoryTimes {

    private static final BigInteger TICKS_PER_SECOND =
        BigInteger.valueOf(10_000_000L);

    private static final BigInteger UNIX_EPOCH_OFFSET_SECONDS =
        BigInteger.valueOf(11_644_473_600L);

    private static final BigInteger NEVER_EXPIRES =
        BigInteger.valueOf(Long.MAX_VALUE);

    private ActiveDirectoryTimes() {}

    public static Optional<Instant> accountExpires(String raw) {
        BigInteger fileTimeTicks = new BigInteger(raw);

        if (fileTimeTicks.signum() == 0
                || fileTimeTicks.equals(NEVER_EXPIRES)) {
            return Optional.empty(); // No expiration date
        }
        if (fileTimeTicks.signum() < 0) {
            throw new IllegalArgumentException(
                "Negative accountExpires, inspect directory"
            );
        }

        BigInteger[] split =
            fileTimeTicks.divideAndRemainder(TICKS_PER_SECOND);

        long unixSeconds = split[0]
            .subtract(UNIX_EPOCH_OFFSET_SECONDS)
            .longValueExact();

        long nanos = split[1].longValueExact() * 100L;

        return Optional.of(
            Instant.ofEpochSecond(unixSeconds, nanos)
        );
    }
}
~~~

Explanation:

- One second contains **10,000,000** 100-ns ticks.
- The offset between the 1601 epoch and the 1970 Unix epoch is **11,644,473,600 seconds**.
- `BigInteger` preserves full precision for large 64-bit numbers during parsing.
- `divideAndRemainder` retains sub-second precision, avoiding `double` rounding errors.
- `Optional.empty()` here means **no expiration timestamp** for this attribute, not a "read error".

**Do not mechanically apply these two sentinels to all AD timestamp attributes.** Attributes like `pwdLastSet`, `lastLogonTimestamp`, and `lockoutTime` have **distinct** business meanings, replication behavior, and special sentinel rules. They may share the FILETIME unit, yet their state semantics differ from `accountExpires`.

### 10.2. Modeling account expiration state

For an account management system, separate the concepts clearly:

~~~java
import java.time.Instant;
import java.util.Optional;

public record AccountExpiry(
    boolean neverExpires,
    Optional<Instant> expiresAt
) {}
~~~

Never use a magic date like `LocalDateTime.MIN` or `1970-01-01` to represent "never expires" when your API can express it directly. *Disabled*, *locked*, and *expired* are distinct states and cannot be inferred from `accountExpires` alone.

## 11. Building reusable converters without mixing up schemas

A clean design separates responsibilities:

~~~text
Directory adapter
  |-- raw LDAP reading: AttributesMapper / ODM entity
  |-- syntax-aware converters:
  |     |-- GeneralizedTime -> Instant
  |     |-- LDAP Integer -> BigInteger
  |     |-- LDAP Boolean -> boolean
  |     |-- DN syntax -> Name
  |     |-- Binary syntax -> byte[]
  |     +-- AD accountExpires -> Optional<Instant>
  +-- application DTO: normalized data with clear policies
~~~

Converter selection table:

| Scenario | Recommended choice | Avoid |
| --- | --- | --- |
| `modifyTimestamp` in LDAP GeneralizedTime | Parse explicitly to `Instant` | Direct `Instant.parse(raw)`; relying on JVM timezone |
| `employeeNumber` | Keep as `String` when it is an ID code | Stripping leading zeros via `parseInt` |
| Large LDAP Integer | `BigInteger`, then range-checked `longValueExact` | `double` or unchecked casts |
| LDAP Boolean | Strictly parse `TRUE`/`FALSE` | `Boolean.parseBoolean("INVALID")` yielding false |
| DNs in `member` | `LdapName` after validation | `split(",")` or manual DN string concatenation |
| `jpegPhoto`/certificates | `byte[]` with specialized handling | `new String(bytes)` |
| AD `accountExpires` value | Dedicated FILETIME + sentinel converter | Confusing with GeneralizedTime |
| Multi-valued attributes | Iterate over all `Attribute` values | Calling only `Attribute.get()` |
| Attribute absent from response | Record absence / not returned | Assuming `false`, `0`, or empty string |

If multiple directories share an attribute name with **different schemas**, define separate adapters per directory type rather than a single global converter unaware of the data source.

## 12. Testing conversions against directories and boundary inputs

### 12.1. Unit testing the timestamp parser

JUnit 5 and AssertJ example:

~~~java
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class LdapGeneralizedTimeTest {

    @Test
    void parsesUtcAndOffsetToSameInstant() {
        Instant utc =
            LdapGeneralizedTime.parseCommon("20261126153045Z");
        Instant plusSeven =
            LdapGeneralizedTime.parseCommon("20261126223045+0700");

        assertThat(utc).isEqualTo(plusSeven);
        assertThat(utc)
            .isEqualTo(Instant.parse("2026-11-26T15:30:45Z"));
    }

    @Test
    void keepsFractionalSeconds() {
        Instant instant = LdapGeneralizedTime.parseCommon(
            "20261126153045.125Z"
        );

        assertThat(instant)
            .isEqualTo(Instant.parse("2026-11-26T15:30:45.125Z"));
    }

    @Test
    void rejectsInvalidCalendarDate() {
        assertThatThrownBy(
            () -> LdapGeneralizedTime.parseCommon(
                "20260230153045Z"
            )
        ).isInstanceOf(RuntimeException.class);
    }

    @Test
    void formatsUtcWithoutUsingMachineTimezone() {
        Instant at = Instant.parse("2026-11-26T15:30:45Z");

        assertThat(LdapGeneralizedTime.formatUtc(at))
            .isEqualTo("20261126153045Z");
    }
}
~~~

Your test suite should add cases from the real directory covering RFC 4517 variants outside the supported subset: hour-only offsets, sub-minute fractions, commas, and leap seconds. **A parser intentionally rejecting unsupported formats** is far better than silently misinterpreting timestamps.

### 12.2. Unit testing AD FILETIME

~~~java
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ActiveDirectoryTimesTest {

    @Test
    void recognizesNeverExpires() {
        assertThat(ActiveDirectoryTimes.accountExpires("0"))
            .isEmpty();

        assertThat(ActiveDirectoryTimes.accountExpires(
            "9223372036854775807"
        )).isEmpty();
    }

    @Test
    void convertsFileTimeEpochToUnixEpoch() {
        assertThat(ActiveDirectoryTimes.accountExpires(
            "116444736000000000"
        )).contains(Instant.EPOCH);
    }
}
~~~

This test verifies **the epoch conversion formula**; it does not prove read permissions for `accountExpires`, actual account state, or production AD policies.

### 12.3. Integration testing raw and mapped entities

When testing against an embedded/container LDAP server with the appropriate schema:

1. Create an `inetOrgPerson` entry with valid attributes.
2. Read raw `uid`, `cn`, `employeeNumber`, `modifyTimestamp`, and a binary attribute if available.
3. Verify the runtime classes of the raw values (`String`, `byte[]`).
4. Read through ODM/repository and compare mapped fields; if using a converter, confirm `Instant` matches UTC.
5. Verify `employeeNumber="000812"` preserves leading zeros.
6. Add multiple values to a multi-valued attribute and verify none are dropped.
7. Test an entry without `mail` or where operational attributes are not returned; the mapper must handle absence cleanly.
8. Test against a server with restricted ACLs; distinguish "not returned" from "does not exist".
9. Verify malformed values and overflows fail loudly rather than silently substituting defaults.
10. Verify that only business-writable attributes are modified on `save`.

Do not seed an arbitrary `modifyTimestamp` in an LDIF fixture to fake an operational attribute on a server that manages it; let the server generate the value or use a dedicated schema-compliant test timestamp attribute.

### 12.4. Common error matrix

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `DateTimeParseException` on `20261126153045Z` | Using `Instant.parse` instead of an LDAP formatter | Parse GeneralizedTime with the right format |
| Timestamp off by exactly 7 hours | Interpreting UTC as local time or vice versa | Store `Instant`, apply `ZoneId` only on display |
| `modifyTimestamp == null` | Operational attribute not requested or hidden by ACL | Explicitly request attribute and inspect LDAP response |
| `000812` turns into `812` | Casting a business code to an integer | Keep as `String` |
| `Boolean.parseBoolean("foo")` returns false | Overly permissive parser | Accept only schema-approved syntax |
| `ClassCastException` on photo/certificate | JNDI returns `String` while code casts `byte[]` or vice versa | Inspect raw runtime class, check `Attribute.Type.BINARY` |
| Overflow on LDAP integer/FILETIME | Unchecked `int`/`long` conversion | Parse `BigInteger`, use `longValueExact` |
| `accountExpires=0` displays year 1601 | Missing AD sentinel handling | Check `0` and `Long.MAX_VALUE` first |
| `UniqueMember` contains only one DN | Called `Attribute.get()` | Iterate over all values |
| DN split wrongly on escaped commas | Used `split(",")` | Use `LdapName` |
| ODM converter works locally but fails in tests | Bean/ConversionService not wired into mapper | Inspect Spring Boot configuration and actual `LdapTemplate` |
| Replicas return different timestamps | Replication lag or unsynchronized writes | Check nodes, clocks, and consistency policy |

## 13. Performance, security, and correctness

- **Fetch only needed attributes.** When listing users, avoid fetching `jpegPhoto`, `userCertificate`, or large binary payloads.
- **Keep timestamps in UTC** using `Instant` in business logic; the UI handles local timezone display.
- **Never modify server-managed attributes** such as `modifyTimestamp`. For partially loaded ODM entities, consider targeted `LdapTemplate.modifyAttributes` instead of saving the entire entity.
- **Use TLS** (LDAPS/StartTLS) with verified certificates, protecting bind credentials and user data.
- **Build filter queries safely** with `LdapQueryBuilder` or encoders; user-supplied timestamp/string values must never be concatenated directly into LDAP filters.
- **Distinguish missing data from invalid data.** Never turn parse errors into `Instant.EPOCH`, `0`, or `false` without an approved policy.
- **Monitor conversion errors** with attribute names, policy-compliant DN redaction, and error codes; never log full binary payloads or sensitive info.
- **Never treat operational timestamps as distributed transaction locks.** `modifyTimestamp` is useful for auditing/reconciliation, not as reliable optimistic locking across all replicas and directories.
- **Test against the real target schema.** Embedded LDAP can differ from Active Directory or OpenLDAP in operational attributes, INTEGER/FILETIME handling, or binary encoding; test adapters against the target server.

## 14. Self-check questions

1. Why should `employeeNumber="000812"` usually remain a `String` instead of an `int`?
2. How does LDAP `GeneralizedTime` differ in syntax from what `Instant.parse` expects?
3. Why do the two strings `20261126153045Z` and `20261126223045+0700` represent the exact same instant?
4. When should you use `Instant`, `OffsetDateTime`, or `LocalDateTime` in an LDAP pipeline?
5. `modifyTimestamp` is an operational attribute: how does that affect reading and updating?
6. How do you verify that `jpegPhoto` arrives as `byte[]` at the JNDI layer before changing ODM mappings?
7. When should you register a `Converter<String, Instant>` for Spring LDAP ODM? What is the risk if the same directory has multiple timestamp formats?
8. Why can `Boolean.parseBoolean(raw)` mask invalid LDAP values?
9. For an LDAP Integer exceeding `long` range, which API prevents silent data truncation?
10. Why can't `LdapGeneralizedTime` directly parse Active Directory's `accountExpires`?
11. Which two `accountExpires` values are defined by Microsoft as "never expires"?
12. When reading `uniqueMember`, why must you not call only `attribute.get()`?
13. How should a DN containing an escaped comma in an RDN component be parsed?
14. If `attrs.get("modifyTimestamp")==null`, can you conclude the entry was never modified? Why or why not?
15. Design a test comparing raw JNDI values with an ODM entity to catch timezone or converter bugs.

## 15. Summary

**Accurate LDAP result mapping requires more than setting the right name in `@Attribute`.** Applications must understand **schema syntax, matching rules, raw JNDI types, attribute semantics, and timezone conventions**. For standard LDAP timestamps, use a `GeneralizedTime -> Instant` parser, keep UTC internally, and convert timezones only for display. For numeric fields, determine whether the value is a *quantity* or an *identifier*; for Booleans, DNs, binary payloads, and multi-valued attributes, apply dedicated conversion rules instead of guessing casts.

Spring LDAP provides `AttributesMapper` for transparent Search/Lookup mapping and ODM `ConversionService` for entity mapping once converters are thoroughly tested. Specialized attributes like **Active Directory FILETIME** need dedicated adapters and sentinel handling rather than sharing a generic date/time parser.

When troubleshooting errors, trace systematically through **schema/server -> LDAP response -> JNDI raw type -> ODM converter -> business DTO**, verifying against an appropriate test directory. This safeguards data integrity, avoids timezone drift, and keeps repository/`LdapTemplate` behavior predictable in Spring Data LDAP applications.

### References

- [RFC 4517 — LDAP: Syntaxes and Matching Rules (Generalized Time, Boolean, Integer, DN)](https://www.rfc-editor.org/rfc/rfc4517).
- [RFC 4512 — LDAP Directory Information Models (attribute types, operational attributes)](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514).
- [RFC 2849 — LDAP Data Interchange Format](https://www.rfc-editor.org/rfc/rfc2849).
- [Spring LDAP Reference — Object-Directory Mapping and Converters](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP Reference — Basic Usage and AttributesMapper](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Microsoft Learn — Account-Expires attribute](https://learn.microsoft.com/en-us/windows/win32/adschema/a-accountexpires).
