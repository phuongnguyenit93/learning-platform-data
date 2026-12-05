# ODM Misses Mapped Attributes or Fails to Read Binary Data

## 1. Scenario: Entry Exists but Java Object Is Missing Data

In **Spring Data LDAP**, repositories and `LdapTemplate` allow Java applications to search, read, modify, and map directory entries into Java objects. An entry is identified by a **DN** (*Distinguished Name*) and carries attributes defined by its `objectClass` and the LDAP server's schema. When using Spring LDAP **Object-Directory Mapping (ODM)**, failures are not always "entry not found": sometimes the entry is found, yet **certain fields on the object receive `null`**, or data such as `jpegPhoto` images and `userCertificate` certificates cannot be read as `byte[]`.

For example, the directory contains the entry:

~~~text
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
jpegPhoto:: <Base64 data of test JPEG image>
~~~

Yet the Java service receives:

~~~text
dn       = uid=alice,ou=people
uid      = alice
fullName = null
email    = null
photo    = null
~~~

You cannot immediately conclude that Spring LDAP has a bug, the image is corrupted, or the data was deleted. You must determine **at which layer the data disappears**:

1. **LDAP server:** do the entry and attributes actually exist, match the schema, and is the bind account permitted to read them?
2. **LDAP request:** are the base DN, scope, filter, and requested attribute list correct?
3. **JNDI LDAP provider:** is the value returned as `String`, `byte[]`, or another type?
4. **Spring LDAP ODM:** can the annotations, field names, Java types, and conversion service map the value?
5. **Application layer:** does a DTO, JSON serializer, visibility rule, or processing logic accidentally drop the field?

This lesson focuses on **evidence-based diagnostics** and fixing the exact offending layer rather than blindly disabling TLS, broadening ACLs, or altering the schema.

## 2. Distinguishing "No Entry", "Missing Attribute", and "Wrong Type"

| Symptom | Possible Evidence | Initial Interpretation |
| --- | --- | --- |
| `findByDn` cannot read entry | Wrong DN or `noSuchObject`/ACL/connection error | Check DN and read permissions first; not an attribute mapping issue yet |
| Search returns an empty list | Filter/scope/base mismatch, server forbids search | Likely no matching entry; does not prove attributes are missing |
| Raw LDAP returns entry without `mail` | Attribute absent, not requested, or hidden by ACL | Distinguish the three causes via proper requests and permissions |
| Raw LDAP has `cn`, Java object has `fullName == null` | `@Attribute` name mapping, conversion, projection | Suspect the ODM or mapping layer |
| Raw LDAP has `jpegPhoto`, Java receives `String` | JNDI treats attribute as string, or value was converted | Check binary declaration and LDAP provider |
| Raw LDAP has `byte[]`, entity `photo == null`/throws error | Incompatible field type, wrong `@Attribute`, missing converter | Check ODM mapping |
| Entity has `byte[]`, REST response omits image | DTO/serializer omits field, API intentionally hides data | Application-layer issue, not LDAP |
| One server reads it while another does not | Schema, ACL, replication, directory vendor, or different connection | Compare each endpoint and bind identity |

**Rule:** When an attribute fails to read, compare the **same DN, same server, same bind account, same point in time, and same attribute list** across each layer. Comparing an admin account against a read-only application account is only for detecting **ACL differences**, never for using admin privileges as the production operating baseline.

## 3. Preflight: Lock Down DN, Base, Schema, and Account

Suppose Spring Boot is configured as:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
~~~

With this configuration, the application usually passes a **relative** DN to `LdapTemplate`:

~~~text
uid=alice,ou=people
~~~

The full DN on the server is:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

Reading an entry with the wrong DN, or passing a full DN into an API that already appends the base, leads to searching the wrong location or `NameNotFoundException`. If a result set is missing the user, verify:

- **Base DN:** is the application looking under `ou=people` or another OU?
- **Search scope:** `ONELEVEL` includes direct children only; `SUBTREE` includes all nested levels.
- **Filter:** does `(&(objectClass=inetOrgPerson)(uid=alice))` match the actual entry?
- **`objectClass`:** does the entry include every class required by ODM's `@Entry`? Are there additional vendor classes?
- **Schema:** are attributes `mail`, `jpegPhoto`, `userCertificate` defined and permitted on that entry type?
- **ACL:** is the service account allowed to *search*, *read*, and specifically read the target attribute?
- **Replica:** after a write, is the application reading from an unsynchronized replica?

If the issue affects only one field while other fields on the same entry map correctly, prioritize checking **returned attributes and mapping** rather than changing connection pools or modifying DNs broadly.

## 4. Layer 1: Proving What the LDAP Server Returns

### 4.1. `ldapsearch` with the Exact DN and Account

Use a tool capable of sending a real LDAP Search, such as OpenLDAP `ldapsearch`:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  dn objectClass uid cn sn mail jpegPhoto userCertificate
~~~

This command uses `-W` to prompt for the password and **LDAPS** with server certificate verification enabled. Do not put passwords inline with `-w` or in commands saved to CI logs. `ldapsearch` output may contain personal data and images/certificates; run only with an authorized test identity and never post raw output to public issue trackers.

Distinguish the outcomes:

- Entry returned with `mail: alice@example.org`: the server returns a text value.
- Entry returned with `jpegPhoto:: /9j/...`: LDIF encodes binary data in **Base64**; the double colon `::` is LDIF syntax, not a Java JPEG string.
- No `jpegPhoto` shown: the entry may have no photo, ACLs may withhold it, the attribute name may differ, or it was not requested.
- Server returns an error: record the **result code** and connection/bind details to continue diagnosis; do not interpret it as "no photo".

**Reminder:** `jpegPhoto:: ...` is how LDIF *displays* bytes; it does not prove JNDI converted the bytes into a `String`.

### 4.2. `*`, `+`, and Explicit Attribute Lists

LDAP Search can request attributes in different ways:

| Request | Practical Meaning |
| --- | --- |
| `cn mail jpegPhoto` | Return exactly these attributes, if present and permitted by ACLs |
| `*` | Request standard **user attributes** |
| `+` | Request **operational attributes** (LDAPv3) such as `modifyTimestamp`, server-dependent |
| `1.1` | Request **no attributes**; typically used only to check whether matching entries exist |
| `dn` in `ldapsearch` | Displays the entry's DN; DN is outside normal mapped attributes |

If a Search uses `setReturningAttributes(new String[]{"uid","cn"})`, the server **is never asked to return `mail` or `jpegPhoto`**. Entities constructed from that result only contain data the Search provided to the mapper; do not claim unrequested attributes were "lost by the LDAP server".

Operational attributes such as `modifyTimestamp` do not usually appear in default results and may be read-only. When needed for diagnostics, request them explicitly and verify ACLs; do not assume timestamps are always present or usable as optimistic locking versions on every server.

### 4.3. Verifying Across Accounts Without Violating Least Privilege

When the service account cannot read `jpegPhoto` while an admin account can:

1. Record the identical DN, endpoint, and filter.
2. Run `ldapsearch` under both identities in an **authorized environment**; avoid printing raw binary payloads.
3. Compare ACLs on the **target attribute**, not just search rights on the OU.
4. If the business logic truly needs the photo, request **minimal** read permission on that exact branch/attribute.
5. Never switch the application to bind as admin just to "fix" a `null` field.

Conversely, if even the admin does not see the attribute, verify **whether the value exists**, whether it was imported onto the right entry, whether replication lags, and whether the server schema allows it.

## 5. Layer 2: Inspecting the Data Type Received by JNDI

Spring LDAP builds on the **JNDI LDAP provider**. At this layer, values inside `javax.naming.directory.Attributes` can be `String` or `byte[]`, depending on **schema/encoding and how the provider classifies the attribute**.

This matters especially for:

- `jpegPhoto`: typically JPEG bytes.
- `userCertificate` or `userCertificate;binary`: DER-encoded certificate bytes; representation and options depend on schema/server/provider.
- Custom binary attributes (`customBinaryData`, `employeeBlob`, ...) defined in internal schemas.
- Multi-valued attributes holding multiple binary items; you cannot assume every attribute has a single value.

### 5.1. Reading a Raw Entry with `LdapTemplate.lookup`

Java 17+ example using an `LdapTemplate` whose `ContextSource` has base `dc=example,dc=org`:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;

public final class RawAttributeDiagnostics {

    private final LdapTemplate ldapTemplate;

    public RawAttributeDiagnostics(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record Snapshot(
        boolean mailReturned,
        boolean photoReturned,
        String rawType,
        Integer photoBytes
    ) {}

    public Snapshot inspectAlice() throws Exception {
        Name dn = new LdapName("uid=alice,ou=people");

        return ldapTemplate.lookup(
            dn,
            new String[] {"objectClass", "cn", "mail", "jpegPhoto"},
            attrs -> {
                Attribute mail = attrs.get("mail");
                Attribute photo = attrs.get("jpegPhoto");

                if (photo == null || photo.size() == 0) {
                    return new Snapshot(mail != null, false, null, null);
                }

                Object raw = photo.get();
                String type = raw == null
                    ? "null"
                    : raw.getClass().getName();

                Integer length = raw instanceof byte[] bytes
                    ? bytes.length
                    : null;

                // Return metadata only: do not log image, sensitive DN, or Base64.
                return new Snapshot(
                    mail != null, true, type, length
                );
            }
        );
    }
}
~~~

Example observation (not a guaranteed output):

~~~text
Snapshot[mailReturned=true, photoReturned=true,
         rawType=[B, photoBytes=18422]
~~~

`[B` is the JVM runtime class name for **`byte[]`**. If `rawType=java.lang.String`, investigate whether the provider received the attribute as text or if configuration/response format differs from expectations.

**Never call** `(byte[]) photo.get()` before checking its type, as it can throw `ClassCastException`. Furthermore, `photo == null` only means **the attribute is absent from this lookup result**; it does not prove the attribute is absent on the server.

`AttributesMapper` lets you inspect the raw type **without going through ODM**. If the raw value is already `byte[]`, any remaining conversion failure likely sits in annotations, Java field types, or converters. If the raw value is `String`, inspect the JNDI/provider layer first.

### 5.2. Inspecting Multi-Valued Attributes

For attributes that can hold multiple values, `attribute.get()` retrieves only **one** value. To inspect the item count:

~~~java
Attribute value = attrs.get("customBinaryData");
if (value != null) {
    int count = value.size();
    for (int i = 0; i < count; i++) {
        Object item = value.get(i);
        // Log count and item.getClass() metadata only, not the contents.
    }
}
~~~

This snippet illustrates logic **inside an `AttributesMapper`**, where `attrs` is provided. Do not choose a single-valued `String`/`byte[]` field if the schema returns multiple values that business logic must preserve; a collection and matching converter may be required.

## 6. Layer 3: Fixing Spring LDAP ODM Mapping

### 6.1. Correct Annotation Package and LDAP Attribute Names

Spring LDAP ODM uses annotations from `org.springframework.ldap.odm.annotations`:

- `@Entry`: declares `objectClass` values and base for the entity.
- `@Id`: points to the DN; the field must be `javax.naming.Name` or an implementation type.
- `@Attribute`: maps a Java field to an LDAP attribute.
- `@DnAttribute`: binds a DN component value; it does not imply skipping attribute mapping.
- `@Transient`: excludes a field during ODM mapping/persistence.

**Important:** Import `org.springframework.ldap.odm.annotations.Id`, **not** `org.springframework.data.annotation.Id` or `jakarta.persistence.Id`, for ODM entities.

By default, a Java field not marked `@Transient` may be mapped by ODM using the **exact field name**. Therefore `private String fullName;` will not automatically know to read from LDAP `cn`. To map a different name, use:

~~~java
@Attribute(name = "cn")
private String fullName;
~~~

`@Entry(objectClasses=...)` should match the classes present on the entry and managed attributes. For `inetOrgPerson`, inspect the real entry's class chain `top`, `person`, `organizationalPerson`, `inetOrgPerson`; if the server uses additional vendor/auxiliary classes, check their effect on ODM and schema rather than weakening filters blindly.

### 6.2. Entity with Text and Binary Attributes

~~~java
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

    @Attribute(name = "mail")
    private String email;

    @Attribute(
        name = "jpegPhoto",
        type = Attribute.Type.BINARY
    )
    private byte[] photo;

    @Attribute(name = "modifyTimestamp", readonly = true)
    private String modifyTimestamp;

    @Transient
    private String displayLabel;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name value) { dn = value; }

    public String getUid() { return uid; }
    public void setUid(String value) { uid = value; }

    public String getFullName() { return fullName; }
    public void setFullName(String value) { fullName = value; }

    public String getEmail() { return email; }
    public void setEmail(String value) { email = value; }

    public byte[] getPhoto() { return photo; }
    public void setPhoto(byte[] value) { photo = value; }

    public String getModifyTimestamp() { return modifyTimestamp; }
    public void setModifyTimestamp(String value) {
        modifyTimestamp = value;
    }
}
~~~

Key details to remember:

- `@Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)` tells ODM the field should be treated as **binary**. `Attribute.Type.BINARY` refers to a JNDI `byte[]` value, not a Base64 string.
- `private byte[] photo` holds the raw bytes. **Do not** declare `String photo` simply because `ldapsearch` displays `jpegPhoto:: ...`.
- `@Attribute(name = "modifyTimestamp", readonly = true)` prevents writing back a read-only attribute when updating the entity; the annotation itself neither grants read permission nor forces the server to return timestamps.
- `@Transient` prevents an application-only field absent from the directory from being treated as an LDAP attribute by ODM.
- Field `sn` is omitted in this example because the lesson focuses on reading; **when creating** a new `inetOrgPerson`, the standard schema still requires `sn` and `cn`, so required fields must be added if using this entity for creation.
- If the application uses repository `save`/`update`, review all mapped fields carefully so a partially loaded entity does not inadvertently clear or overwrite existing data.

**To read binary data**, you do not need a separate entity per image value; however, if a person has multiple photos (when schema allows) or an attribute uses a custom type, mapping and conversion must support **multi-valued structures**.

### 6.3. Comparing Both Reads on the Same DN

Example with `LdapTemplate`:

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.core.LdapTemplate;

public class PersonOdmDiagnostics {

    private final LdapTemplate ldapTemplate;

    public PersonOdmDiagnostics(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonEntry loadAlice() throws Exception {
        Name dn = new LdapName("uid=alice,ou=people");
        return ldapTemplate.findByDn(dn, PersonEntry.class);
    }
}
~~~

State comparison:

| Raw `lookup` Result | ODM `findByDn` Result | Area to Investigate |
| --- | --- | --- |
| Has `mail`, has `cn` | `email` and `fullName` populated | Text mapping works |
| Has `cn` | `fullName == null` | Field name, `@Attribute(name="cn")`, converter, entity class |
| Has `jpegPhoto` as `byte[]` | `photo == null` | `@Attribute(type=BINARY)`, attribute name, field type, converter |
| Has `jpegPhoto` as `String` | `photo` errors or `null` | JNDI binary classification, attribute option, schema |
| Raw lacks `jpegPhoto` | ODM lacks `photo` | Cannot blame ODM yet; revisit request/server/ACL |
| Raw reads server A, ODM hits server B | Divergent results | Endpoint, replica, bind account, base DN must align |

Do not swallow all exceptions and return `null`: `ClassCastException`, converter errors, `NameNotFoundException`, permission denials, and TLS errors mean very different things.

## 7. Why `Attribute.Type.BINARY` Is Not Always Enough

According to Spring LDAP, `@Attribute(type = BINARY)` marks a field as binary during mapping. However, **the JNDI LDAP provider must recognize the attribute as binary** in order to return `byte[]`. For well-known standard attributes, the provider already knows; for custom attributes, classification may require extra configuration.

The JDK JNDI LDAP provider supports the environment property:

~~~text
java.naming.ldap.attributes.binary
~~~

Its value is a space-delimited list of attribute names the provider should treat as binary. How it is applied depends on the **actual provider and `ContextSource` configuration**.

Illustrative sketch where the application **manually configures** `LdapContextSource`:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ldap.core.support.LdapContextSource;

// Binary configuration portion only of a ContextSource being constructed.
// url/base/bind DN/password and bean lifecycle must be configured separately.
LdapContextSource contextSource = new LdapContextSource();

Map<String, Object> jndiProperties = new HashMap<>();
jndiProperties.put(
    "java.naming.ldap.attributes.binary",
    "customBinaryData"
);

contextSource.setBaseEnvironmentProperties(jndiProperties);
~~~

**Note:** This is an **illustrative snippet**, not a complete bean definition. When Spring Boot auto-configures `ContextSource`, creating a separate instance in a test will not affect the bean used by the application. Apply the property on the active `ContextSource` and verify after startup against your real dependency/version. Avoid overwriting existing environment properties.

In some directories, returned attribute names carry an **option** such as `userCertificate;binary`. Whether the server returns the optioned name and JNDI recognizes it depends on schema/provider. When raw `attrs.get("userCertificate")` returns `null`, **inspect the actual returned attribute IDs** instead of blindly appending `;binary` to every attribute:

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;

NamingEnumeration<? extends Attribute> all = attrs.getAll();
while (all.hasMore()) {
    Attribute attribute = all.next();
    String id = attribute.getID();
    // Log only the attribute name and data type, not the contents.
}
~~~

This snippet runs inside an `AttributesMapper` or logic holding `Attributes attrs`. To map a DER certificate, test the LDAP attribute name, option, syntax, and Java `byte[]` field or converter directly against the server.

**Never modify the schema** or convert binary data into text just because a client misinterprets the returned value. Identify the **actual data type** and follow the corresponding LDAP standard.

## 8. When Is a Custom Conversion Service Needed?

Not every attribute is a simple `String` or `byte[]` in the domain model. Examples:

- Converting a DER attribute into an `X509Certificate`.
- Decoding a binary attribute holding a proprietary enterprise payload into a Java structure.
- Mapping a multi-valued binary attribute into `List<byte[]>` or a custom object collection.

Spring LDAP ODM can use a `ConversionService` with application-supplied `Converter` implementations (registration mechanics depend on the Spring Boot/Spring LDAP version). Before writing a converter, **verify the raw type** and check annotations/field types; if the raw value is already `byte[]` and the field is `byte[]`, no extra business-layer conversion is usually needed.

Example converting **DER certificate bytes** into an X.509 object in the service layer, **not** automatically inside every LDAP mapping:

~~~java
import java.io.ByteArrayInputStream;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

public final class CertificateParser {

    public static X509Certificate fromDer(byte[] der) throws Exception {
        if (der == null || der.length == 0) {
            throw new IllegalArgumentException("Missing certificate data");
        }

        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        return (X509Certificate) factory.generateCertificate(
            new ByteArrayInputStream(der)
        );
    }
}
~~~

Important distinction:

- **A certificate in the `userCertificate` attribute** is directory data the application is permitted to read.
- **The JVM truststore used to verify TLS against the LDAP server** is a separate security configuration. Being able to read a `userCertificate` **does not** mean Java automatically trusts that certificate.
- A parseable DER value does not prove it is trustworthy; PKIX/CA/hostname validation is a separate process when a certificate is used as security evidence.

For JPEG images, `byte[]` is the raw payload; if the application needs format validation, use an image-reading library at the service layer with strict bounds on **size, format, processing time, and memory**. Never render unvalidated directory data directly into HTML.

## 9. Other Mapping Mistakes That Leave Fields `null`

### 9.1. Java Field and LDAP Attribute Have Different Names

~~~java
// Wrong when the directory only has attribute cn:
private String fullName;

// Correct mapping:
@Attribute(name = "cn")
private String fullName;
~~~

LDAP attribute names are typically case-insensitive per schema rules; **Java field names must still map accurately**. Never assume `displayName`, `fullName`, or `commonName` are aliases of `cn` unless the schema defines them.

### 9.2. Mismatched `@Entry.objectClasses` or `base`

If an entry has `inetOrgPerson`, `organizationalPerson`, `person`, `top`, while `@Entry` declares wrong classes or maps an incompatible attribute set, ODM may fail to match or map the entry as expected. Inspect the entry's **raw `objectClass` values**, not just the Java class name.

If the entity base is `ou=people` and `ContextSource` has base `dc=example,dc=org`, verify how the library combines them. Do not repeat `dc=example,dc=org` in APIs expecting relative DNs.

### 9.3. `@DnAttribute`, `@Transient`, and ID

`@DnAttribute` can populate data from the RDN, such as `uid=alice`, even when standard attribute reads differ. It **does not automatically exclude the field from LDAP attribute mapping**. If a field should remain purely computed or non-persistent, consider `@Transient` as appropriate.

`@Id` must store a DN of type `javax.naming.Name` and use the Spring LDAP ODM annotation. Confusing it with JPA or Spring Data Commons `@Id` prevents the LDAP entity from mapping identity properly.

### 9.4. Result Set Truncated by Projection/Attribute Selection

When using `lookup(..., String[] attrs, mapper)` or `SearchControls.setReturningAttributes(...)`, a mapper only sees **the fields returned by the server for that request**. If the list only includes `uid` and `cn`, missing `jpegPhoto` on the object does not prove ODM is broken.

For repository/ODM queries, check whether attribute projection is active on the query path and compare with raw `LdapTemplate.lookup`. Avoid calling `save/update` with a **partially loaded** entity when there is a risk of overwriting attributes that were never fetched.

### 9.5. Multi-Valued Data, Numbers/Dates, and Converters

Never assume an LDAP value can be cast directly to every Java type. For instance, the server may return a `String` for a Generalized Time timestamp; a converter is needed before assigning to `Instant`. For multi-valued attributes such as `member`/`uniqueMember`, use an appropriate collection rather than grabbing only the first element and treating it as the whole dataset.

## 10. Repeatable Diagnostic Workflow

Apply the following workflow to **any field that is `null` or has the wrong type**:

~~~mermaid
flowchart TD
    A["Error: ODM field null / binary read failure"] --> B["Lock down DN, server, bind identity"]
    B --> C["ldapsearch at exact DN and attributes"]
    C --> D{"Does raw LDAP have attribute?"}
    D -->|No| E["Check entry, schema, ACL, replication, search attrs"]
    D -->|Yes| F["LdapTemplate.lookup gets value and raw type"]
    F --> G{"Is raw JNDI byte[] as expected?"}
    G -->|No| H["Check JNDI binary config, attribute option, provider"]
    G -->|Yes| I["Read via ODM findByDn / repository"]
    I --> J{"Does entity have data?"}
    J -->|No| K["Check @Entry, @Attribute, @Id, field type, converter"]
    J -->|Yes| L["Check DTO, serializer, display permissions"]
~~~

### Diagnostic Checklist

1. Record **error name, environment, Spring LDAP/JDK versions, and LDAP endpoint**, without secrets.
2. Verify **full DN**, configured base, and exact `objectClass` values.
3. Run `ldapsearch -s base` with the **same bind identity** to read the exact attributes.
4. Check **attribute selection**; `*` for user attrs, `+` for operational attrs; respect server permissions.
5. Use raw `LdapTemplate.lookup` to inspect **presence, runtime class, and byte length**.
6. If raw binary has the wrong type, check `Attribute.Type.BINARY`, JNDI binary properties if needed, and optioned attribute names.
7. If raw is correct but ODM fails, fix `@Entry`, `@Attribute`, `@Id`, `@Transient`, field types, and converters.
8. If ODM succeeds but API output fails, inspect DTO mapping, JSON serializers, response policies, and sensitive-data redaction.
9. Re-test against a **test directory with matching schema and ACLs**.
10. Deploy changes only after proving the root cause is fixed; monitor other attributes for regressions.

### Quick Error and Resolution Reference

| Symptom | Likely Cause | Correct Verification Step |
| --- | --- | --- |
| `mail == null` while `uid` works | No `mail`, ACL, missing `@Attribute`, or request omits `mail` | Read `mail` with raw `ldapsearch` and `lookup` |
| `fullName == null` while raw has `cn` | Java field name differs from LDAP attribute | `@Attribute(name="cn")` |
| `ClassCastException: String cannot be cast to byte[]` | JNDI returns text or unsafe cast | Log raw class, check `Type.BINARY` and provider config |
| Conversion exception | Converter does not support raw Java type → field | Inspect `raw.getClass()`, `ConversionService`, field type |
| `jpegPhoto` in LDIF but absent in LDAP | Import failed, schema rejected, or reading wrong server | Check import result and query exact DN/endpoint |
| Readable raw as admin but not service account | Attribute/entry ACL | Check least-privilege rights and bind identity |
| `modifyTimestamp` missing | Operational attribute not requested/ACL | Request `+` or explicit attribute name |
| `userCertificate` raw null, `userCertificate;binary` present | Different attribute option | List actual returned attribute IDs |
| Entity has `byte[]`, REST response omits photo | Field omitted in DTO/serializer | Inspect API layer; do not touch LDAP |
| Maps on embedded, fails in production | Different schema, ACL, provider, or attribute options | Test against container/directory matching production |
| Oversized photo causes slowness/OOM | Loading binaries in list queries | Fetch photos separately by DN; enforce size limits |
| New data missing right after write | Replication lag/reading different replica | Read from the write server; check lag and topology |

## 11. Regression Testing Before Finalizing a Fix

A meaningful test must prove **raw LDAP** and **ODM** agree. Use an embedded or containerized LDAP server configured with schema and permissions close to production.

### 11.1. Seeding Valid Test Photos and Certificates

In LDIF, binary data is Base64-encoded:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
jpegPhoto:: <BASE64_OF_DUMMY_TEST_JPEG_IMAGE>
~~~

The snippet above is a **syntax illustration**, not a verbatim importable LDIF fixture: replace the placeholder with Base64 generated from a **valid test JPEG file** and follow RFC 2849 line folding. Never put real user photos into test source code.

Example generating Base64 in Java:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;

byte[] jpegBytes = Files.readAllBytes(Path.of("src/test/resources/sample.jpg"));
String base64 = Base64.getEncoder().encodeToString(jpegBytes);

// When generating a real LDIF, fold lines according to RFC 2849 syntax.
String attributeLine = "jpegPhoto:: " + base64;
~~~

This is illustrative code for **the learner's example project**, not a command to create files in this repository. Test with small, valid, non-sensitive images. Avoid embedding real certificates or private keys in LDIF fixtures.

### 11.2. Test Raw First, Then ODM

~~~java
import java.util.List;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class BinaryOdmIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void rawAndOdmHaveSamePhotoBytes() throws Exception {
        LdapName dn = new LdapName("uid=alice,ou=people");

        byte[] fromRaw = ldapTemplate.lookup(
            dn,
            new String[] {"jpegPhoto"},
            attrs -> {
                var photo = attrs.get("jpegPhoto");
                assertThat(photo).isNotNull();
                Object value = photo.get();
                assertThat(value).isInstanceOf(byte[].class);
                return (byte[]) value;
            }
        );

        PersonEntry entity = ldapTemplate.findByDn(dn, PersonEntry.class);

        assertThat(entity).isNotNull();
        assertThat(entity.getPhoto()).isNotNull();
        assertThat(entity.getPhoto()).isEqualTo(fromRaw);
        assertThat(entity.getPhoto()).hasSize(fromRaw.length);
    }

    @Test
    void absentOptionalPhotoDoesNotBreakTextFields() throws Exception {
        LdapName dn = new LdapName("uid=bob,ou=people");
        PersonEntry entity = ldapTemplate.findByDn(dn, PersonEntry.class);

        assertThat(entity).isNotNull();
        assertThat(entity.getUid()).isEqualTo("bob");
        assertThat(entity.getPhoto()).isNull();
    }
}
~~~

Before running, the fixture needs `uid=alice` with a valid `jpegPhoto`, `uid=bob` **without a photo**, and `ContextSource.base=dc=example,dc=org`. Tests must run with LDAP permissions allowing photo reads. If the schema/vendor does not use `jpegPhoto`, adjust the fixture and mapping to an authorized attribute.

For large images, do not fetch all photos in `findAll()` when only a user list is needed. Query text fields first, then fetch photos by **authorized DN** when actually requested.

### 11.3. Recommended CI Test Cases

| Test Case | Expectation |
| --- | --- |
| Entry with text + photo | Reads `cn`, `mail`, and `byte[]` matching raw |
| Entry without `mail`/`jpegPhoto` | Mapper does not throw NPE; absent optional fields handled cleanly |
| Bind user lacks photo read permission | Photo is not exposed; app honors ACLs and does not fake data |
| Multi-valued attribute | No elements dropped; converter/collection handles them properly |
| `userCertificate;binary` when server supports it | Verifies attribute name + returned DER bytes |
| Entity read via `findByDn` and `repository.findById` | Consistent DN conventions and ODM mapping |
| Wrong `objectClass` / schema | Test fails or mismatches clearly |
| Test account updates `mail` | Does not accidentally overwrite or delete `jpegPhoto` |
| Switching server/JDK | Binary mapping does not rely on environment-specific assumptions |
| Untrusted CA TLS or wrong hostname | Rejected; never disable verification to make tests green |

**Do not** simply mock `LdapTemplate` and assert fields are populated: mocking never proves JNDI binary classification, server attribute formatting, ACLs, or schema behavior.

## 12. Security, Operations, and Optimization

- **Data protection:** `jpegPhoto`, certificates, and personal attributes can be sensitive. Never log raw bytes, Base64, full `Attributes`, or private keys. Only log presence, runtime class, byte size, and required error codes in authorized diagnostic environments.
- **TLS enforcement:** use LDAPS or StartTLS, verify certificates and hostnames, and never enable a trust-all `TrustManager` just to read photos.
- **Query bounds:** search with narrow base DN/scope, count/time limits, and explicit attribute lists. Never request `jpegPhoto` in list pages when photos are not displayed.
- **Do not alter schema hastily:** mismatches between Java fields and attributes belong in the mapper/provider if the schema is already valid; adding objectClasses/attributes to production requires approval.
- **Do not bypass ACLs:** if the application account is not permitted to read photos, an empty photo field may be **by policy**; do not substitute an admin account.
- **Be careful calling `save` on partial entities:** partial mapping is not a safe default single-field update. Load the full entry or use `LdapTemplate.modifyAttributes` with `ModificationItem` targeting only the modified attribute.
- **Monitor performance:** measure latency and payload sizes for binary queries; for large datasets, split photo/certificate retrieval into a separate DN-based endpoint with appropriate authorization, size limits, and caching policies.
- **Do not infer failure from a single `null`:** include DN, endpoint, LDAP code, operation type, and ACL status in diagnostics to avoid fixing the wrong layer.

## 13. Self-Check Questions

1. An entry is returned by `findByDn` with the right `uid`, yet `fullName == null`. Why should you inspect raw `cn` before editing the Java class?
2. How do `@Attribute(name="cn")` and `@DnAttribute("uid")` solve two different needs?
3. Why does `ldapsearch` printing `jpegPhoto:: <Base64>` not mean you should declare `String photo`?
4. When raw `attrs.get("jpegPhoto").get()` returns `java.lang.String`, which causes should you investigate before casting to `byte[]`?
5. What is `@Attribute(type = Attribute.Type.BINARY)` used for? When is `java.naming.ldap.attributes.binary` needed on the JNDI provider?
6. How do you distinguish **attribute does not exist** from **attribute not returned** due to projection or ACLs?
7. Why should you inspect actual IDs in `Attributes` when handling `userCertificate;binary`?
8. When raw JNDI already returns `byte[]` properly yet the ODM entity field remains `null`, where should you check?
9. Why does `@Attribute(readonly = true)` not grant read permission for `modifyTimestamp`?
10. If the entity has the photo but the REST API JSON omits the photo field, why should you not change the LDAP server?
11. Why should you avoid calling `save(...)` on an entity loaded with only two attributes when the entry has many other attributes?
12. Describe an integration test that catches binary data changing type when upgrading the JDK or switching LDAP servers.

## 14. Summary

When **ODM misses mapped attributes or fails to read binary data**, the most reliable approach is **layer-by-layer verification**: does the directory return the attribute → did the request ask for the right attribute → does JNDI return `String` or `byte[]` → does ODM use the right annotations, field names, and converters → does the application layer preserve the data.

For text fields, `@Attribute(name=...)` and `@Entry` are usually the first places to inspect; for binary data such as `jpegPhoto`, use `@Attribute(type=Attribute.Type.BINARY)` with a `byte[]` field while verifying that the JNDI provider recognizes the binary attribute. Never treat `ldapsearch` Base64 output as the default Java type, and never broaden ACLs without an approved business requirement.

Validate fixes with a **raw-vs-ODM integration test on an LDAP server with matching schema and ACLs** before deploying changes. This approach pinpoints root causes accurately, prevents data loss, and keeps repository queries, `LdapTemplate`, and Spring Data LDAP CRUD operations safe.

### References

- [Spring LDAP Reference — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP API — `@Attribute` and `Attribute.Type.BINARY`](https://docs.spring.io/spring-ldap/reference/4.2-SNAPSHOT/api/java/org/springframework/ldap/odm/annotations/Attribute.html).
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
- [Oracle JNDI/LDAP Service Provider — `java.naming.ldap.attributes.binary`](https://docs.oracle.com/javase/7/docs/technotes/guides/jndi/jndi-ldap.html).
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 2849 — LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849).
