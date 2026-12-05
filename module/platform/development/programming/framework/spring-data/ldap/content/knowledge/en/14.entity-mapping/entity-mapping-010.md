# Mapping Multi-Valued Attributes and Binary Types

In LDAP, an attribute can hold **one or multiple values**. Values can be strings, DNs, numbers, timestamps, or binary data. When using Spring Data LDAP, the Java entity must accurately represent both the **cardinality** (number of values) and the **data type** of each attribute. If the Java model uses only `String` while the directory stores multiple values, the application may lose data on updates. If a binary attribute is read as a string, bytes may be misconverted and corrupt images or certificates.

Spring Data LDAP repositories use entities mapped with **Spring LDAP Object-Directory Mapping (ODM)**. ODM provides annotations such as `@Entry`, `@Id`, and `@Attribute`, along with converters to translate between LDAP entries and Java objects. This lesson focuses on representing multi-valued attributes with collections, mapping DN-valued attributes, reading/writing binary data with byte arrays, configuring JNDI binary attributes, and handling Active Directory's ranged retrieval for large attributes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why an LDAP attribute can hold multiple values and when a schema restricts it to a single value.
- Choose `String`, `Set<String>`, `Name`, `Set<Name>`, or `byte[]` appropriately for an attribute.
- Map multi-valued attributes using Spring LDAP ODM.
- Map DN values such as `member`/`uniqueMember` to `Name`.
- Use `@Attribute(type = Attribute.Type.BINARY)` to mark binary attributes.
- Configure the JNDI LDAP provider to return custom binary attributes as `byte[]`.
- Distinguish Base64 in LDIF from Java data types and LDAP wire data.
- Read/write binary attributes with size limits and access controls.
- Handle very large multi-valued attributes in Active Directory using incremental retrieval.
- Test mappings, single-value updates, binary data, and missing-attribute cases.

## 2. Cardinality of LDAP Attributes

An LDAP attribute is not like an SQL column that always holds a single cell. Each attribute on an entry can have:

- No values: the attribute does not appear on the entry.
- One value: for example, one `cn`, one `jpegPhoto`.
- Multiple values: for example, multiple `mail` addresses, multiple `member` entries.

The schema's attribute type definition determines whether an attribute is allowed to have multiple values. If the definition includes `SINGLE-VALUE`, the entry may hold at most one value for that attribute. Without this constraint, the attribute is generally multi-valued unless another schema/vendor rule restricts it.

Entry example:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
mail: alice@work.example.org
```

`mail` has two values. An entity with only `String mail` cannot represent both values faithfully. Use a collection matching the schema and business logic.

### 2.1. LDAP values are unordered by default

Standard LDAP attributes are unordered sets of values. Do not rely on the order returned by the server to determine the primary email, first member, preferred value, or latest value.

If business logic needs a primary value, express that rule explicitly—such as with a separate `primaryMail` attribute or a marker attribute. Do not infer semantics from an element's position in a collection.

In Java, `Set<T>` generally matches LDAP's set semantics. If ordering is needed at the application layer, convert to `List<T>` after reading and apply deterministic sorting rules; that order is an application convention, not an LDAP guarantee.

### 2.2. Do not infer cardinality from sample data

If an entry has only one `mail` value, that does not prove the schema restricts `mail` to single-valued. Inspect the schema definition:

- Is `SINGLE-VALUE` present?
- Which object class permits the attribute?
- Is the attribute inherited from a superclass?
- Does the server have custom extensions or policies?

The Java type must follow the actual schema, not the number of values currently present in a fixture.

## 3. Mapping Multi-Valued Attributes with ODM

Spring LDAP ODM maps entity fields to LDAP attributes. For multi-valued string attributes, collections like `Set<String>` can represent the value set. For attributes holding DNs, ODM supports `Set<Name>`.

### 3.1. Example of `Person` with multiple email addresses

LDIF:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
mail: alice@work.example.org
```

Entity:

```java
package com.example.directory;

import java.util.HashSet;
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private Set<String> mailAddresses = new HashSet<>();

    protected Person() {
    }

    public Name getDn() {
        return dn;
    }

    public Set<String> getMailAddresses() {
        return mailAddresses;
    }

    public void setMailAddresses(Set<String> mailAddresses) {
        this.mailAddresses = mailAddresses;
    }

    public void addMailAddress(String address) {
        this.mailAddresses.add(address);
    }

    public void removeMailAddress(String address) {
        this.mailAddresses.remove(address);
    }
}
```

Key points:

- `@Entry` declares the object classes the entity represents.
- `@Id` maps the DN; the field must be `javax.naming.Name` or a subtype.
- `@Attribute(name = "mail")` maps the `mailAddresses` field to the `mail` attribute.
- `Set<String>` represents multiple string values.
- Initializing the collection makes adding/removing values convenient in business code. Verify how the mapper handles absent attributes in your Spring LDAP version.

Java field names can differ from LDAP attribute names when `name` is specified. If `@Attribute` is omitted, ODM maps fields by Java field name by default; therefore, use the annotation when names differ or when configuring `syntax`/`type`.

Repository using the same ODM entity:

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

The `String` field `uid` in the example assumes the application's directory profile guarantees one `uid` per entry. Some schemas permit multi-valued `uid`; if the target server permits that, map `uid` as `Set<String>` and test against real data.

### 3.2. Updating one value in a set

After reading the entity:

```java
Person person = ldapTemplate.findByDn(personDn, Person.class);

person.addMailAddress("alice.secondary@example.org");
person.removeMailAddress("alice@work.example.org");

ldapTemplate.update(person);
```

ODM computes the attribute changes when `update` is called. For string value sets, clarify the schema's equality matching rule and how the application normalizes email addresses beforehand. LDAP matching rules and Java's `String.equals()` do not necessarily match regarding case sensitivity or normalization.

If you do not want to update the entire entity, use `LdapTemplate.modifyAttributes(...)` to add/remove specific attributes. This is helpful when only a subset of data needs changing and you want to avoid overwriting other fields.

### 3.3. Do not replace the entire collection when adding a single value

```java
// Can lose other emails if the collection was not read completely.
person.setMailAddresses(Set.of("new@example.org"));
ldapTemplate.update(person);
```

If `mail` currently holds multiple values, replacing the collection with a new set can delete values that were not preserved. Before calling `setMailAddresses`, verify whether the current collection is complete and whether the service owns the entire value set.

## 4. Mapping Attributes Containing DNs

Many multi-valued attributes store DNs of other entries instead of plain descriptive strings. For example, a group's `member` attribute can hold user DNs:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org
```

Spring LDAP ODM supports `javax.naming.Name` as an attribute value. This is a better choice than `String` when the application needs structural DN comparison.

### 4.1. Using `Set<Name>` for `uniqueMember`

Example with `groupOfUniqueNames`:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: backend
uniqueMember: uid=alice,ou=people,dc=example,dc=org
uniqueMember: uid=bob,ou=people,dc=example,dc=org
```

Entity:

```java
package com.example.directory;

import java.util.HashSet;
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    objectClasses = {"top", "groupOfUniqueNames"},
    base = "ou=groups"
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    @DnAttribute("cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> members = new HashSet<>();

    protected DirectoryGroup() {
    }

    public Name getDn() {
        return dn;
    }

    public Set<Name> getMembers() {
        return members;
    }

    public void setMembers(Set<Name> members) {
        this.members = members;
    }

    public void addMember(Name member) {
        members.add(member);
    }

    public void removeMember(Name member) {
        members.remove(member);
    }
}
```

Spring LDAP ODM uses DN equality when computing diffs on the DN set in this group membership example. This prevents treating two differently formatted text representations of the exact same DN as two distinct members.

### 4.2. Building `LdapName` safely

Do not assemble DNs from user-supplied strings via manual concatenation. Use `LdapNameBuilder` or `LdapName`:

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

LdapName memberDn = LdapNameBuilder.newInstance()
        .add("dc", "example")
        .add("dc", "org")
        .add("ou", "people")
        .add("uid", "alice")
        .build();

group.addMember(memberDn);
```

`Name` represents a structured DN, not an arbitrary string. When displaying/logging, `toString()` can be called, though formatted strings should not replace LDAP-semantic DN comparison.

### 4.3. `@DnAttribute` vs. attribute-valued DNs

Three different cases:

- `@Id Name dn`: the DN of the current entry itself.
- `@Attribute(name = "uniqueMember") Set<Name> members`: DNs of other entries stored inside an attribute.
- `@DnAttribute("cn") String name`: extracts an RDN component from the current entry's DN.

`@DnAttribute` only supports `String` fields. It is not an annotation for mapping `Set<Name>` or full DNs. If a field comes solely from the DN rather than a separate LDAP attribute, combine it with `@Transient` per ODM guidance.

## 5. Mapping Binary Attributes

Some attributes hold octets or ASN.1/binary data, such as:

- `jpegPhoto`: JPEG image.
- `userCertificate`: X.509 certificate.
- `cACertificate`: CA certificate.
- `userSMIMECertificate`: S/MIME certificate.
- `photo`, `personalSignature`, or custom attributes with binary syntax.

The JNDI LDAP provider can return attributes as `String` or `byte[]`. Spring LDAP ODM lets you specify how the provider should return a field using `@Attribute(type = Attribute.Type.BINARY)`.

### 5.1. Entity with a JPEG photo

```java
package com.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonPhoto {
    @Id
    private Name dn;

    @Attribute(
        name = "jpegPhoto",
        type = Attribute.Type.BINARY
    )
    private byte[] photo;

    protected PersonPhoto() {
    }

    public byte[] getPhoto() {
        return photo;
    }

    public void setPhoto(byte[] photo) {
        this.photo = photo;
    }
}
```

`Attribute.Type.BINARY` means the JNDI provider returns the field's value as `byte[]`. It does not verify that the content is genuinely a JPEG, nor does it replace application-layer image format validation.

If the schema attribute has a specific syntax OID, you can declare `syntax` in `@Attribute`. `syntax` helps ODM select an appropriate converter and improves conversion accuracy.

### 5.2. Certificate attribute example

```java
@Attribute(
    name = "userCertificate",
    type = Attribute.Type.BINARY
)
private byte[] userCertificate;
```

This is a single-valued example. If the directory stores multiple certificates in the same attribute, verify supported collection types and converters in your ODM version. For multiple binary values or when per-array control is needed, you can read `javax.naming.directory.Attributes` directly via an `AttributesMapper` and convert explicitly instead of assuming all binary collections map identically to string collections.

### 5.3. Distinguishing Base64 in LDIF from `byte[]`

LDIF uses Base64 to represent values containing bytes that cannot be written safely as plain text. Example:

```ldif
jpegPhoto:: /9j/4AAQSkZJRgABAQ...
```

The double colon (`::`) indicates that the LDIF value is Base64-encoded. When read via JNDI/ODM, the application receives the raw bytes as `byte[]` if the provider is configured properly. Do not Base64-decode it again if JNDI has already returned the raw bytes.

Do not convert `byte[]` via `new String(bytes)` to store images/certificates. Charset decoding can alter bytes and corrupt data. Base64 should only be used at boundaries requiring a text representation of binary data, such as JSON or LDIF.

## 6. Configuring JNDI for Custom Binary Attributes

The JNDI LDAP provider has a default list of binary attributes. If the application uses a custom attribute with a non-string syntax, you can declare that attribute via the environment property:

`java.naming.ldap.attributes.binary`

The value is a space-separated list of attribute names. Example:

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {
    @Bean
    public LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=app-reader,ou=services,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));

        source.setBaseEnvironmentProperties(Map.of(
                "java.naming.ldap.attributes.binary",
                "jpegPhoto appBinaryData appSigningKey"
        ));

        source.afterPropertiesSet();
        return source;
    }
}
```

This example illustrates an `LdapContextSource` bean; in real applications, manage URLs, bind DNs, and passwords through external configuration/secret stores. Never hardcode credentials in source code.

Notes:

- This property is specific to the JNDI LDAP provider; other providers may have different configuration mechanisms.
- It extends the list of attributes the provider treats as binary; it does not turn all attributes into binary.
- Attribute names must match the names returned by the server.
- `@Attribute(type = BINARY)` and provider configuration must agree: ODM expects `byte[]`, and JNDI must actually return `byte[]`.
- After configuring, verify values with integration tests on the same JDK/provider type used in deployment.

### 6.1. `;binary` is an attribute option, not Base64

LDAP has a `;binary` attribute option used in certain binary data transfer scenarios, especially ASN.1-encoded data like certificates. This is an option on the attribute name requested over the protocol, not LDIF's Base64 notation.

| Notation | Meaning |
| --- | --- |
| `jpegPhoto:: ...` in LDIF | LDIF value represented in Base64. |
| `userCertificate;binary` | Attribute description with the binary option when accessed over the protocol. |
| `Attribute.Type.BINARY` | ODM instruction expecting the JNDI provider to return `byte[]`. |
| `java.naming.ldap.attributes.binary` | JNDI provider property specifying additional attributes to return as `byte[]`. |

Do not blindly append `;binary` to every attribute holding byte data. Follow the schema, the attribute's rules, and the LDAP server's requirements.

## 7. Reading Multiple Binary Values with `AttributesMapper`

When a binary attribute has multiple values or needs direct per-value handling, you can use `LdapTemplate.lookup(...)` with `AttributesMapper`.

Example:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class CertificateReader {
    private final LdapTemplate ldapTemplate;

    public CertificateReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<byte[]> readCertificates(Name dn) {
        return ldapTemplate.lookup(
                dn,
                new String[]{"userCertificate"},
                (AttributesMapper<List<byte[]>>) attrs ->
                        extractBinaryValues(attrs, "userCertificate"));
    }

    private List<byte[]> extractBinaryValues(
            Attributes attrs, String attributeName)
            throws NamingException {

        Attribute attribute = attrs.get(attributeName);
        if (attribute == null) {
            return List.of();
        }

        List<byte[]> values = new ArrayList<>();
        NamingEnumeration<?> all = attribute.getAll();
        try {
            while (all.hasMore()) {
                Object value = all.next();
                if (!(value instanceof byte[] bytes)) {
                    throw new IllegalStateException(
                            "Expected binary value for " + attributeName);
                }
                values.add(bytes);
            }
        } finally {
            all.close();
        }
        return List.copyOf(values);
    }
}
```

This code assumes the JNDI provider is configured to return `userCertificate` as `byte[]`. `NamingEnumeration` is closed in `finally` even if conversion fails.

This example loads all values into memory; do not use it for very large binary payloads without size limits.

## 8. Understanding Converters and `syntax`

`@Attribute` has four elements to note:

| Element | Meaning |
| --- | --- |
| `name` | Name of the LDAP attribute the field represents. |
| `type` | Selects whether JNDI returns data as `String` or `byte[]`. |
| `syntax` | Syntax OID of the attribute, which can help converters pick a more accurate conversion. |
| `readonly` | Allows reading while preventing persisting the field back to LDAP. |

Spring LDAP ODM uses a converter manager to convert values between LDAP and Java. If no matching converter exists, mapping may throw `ConverterException`.

### 8.1. When is a custom converter needed?

Converters are helpful when:

- The LDAP attribute is Generalized Time while the Java model wants `Instant`.
- The LDAP value is a string formatted per business rules.
- A binary attribute contains an ASN.1 structure that should convert to `X509Certificate`.
- A custom syntax requires a Java value object.
- The application wants to normalize data before saving.

With Spring Boot, you can register a `Converter` as a bean for `ObjectDirectoryMapper` to use via `ConversionService` under the current configuration. Without Boot, configure `ObjectDirectoryMapper`/`ConversionService` explicitly. Check the converter API for your exact Spring LDAP version before implementing.

### 8.2. Do not confuse `syntax` with `Attribute.Type`

`syntax` describes the data type in the LDAP schema. `Attribute.Type` determines whether the JNDI provider returns the Java value as `String` or `byte[]`.

For example:

- An attribute with Directory String syntax is normally read as `String`.
- An attribute with Octet String syntax normally requires binary data.
- `Attribute.Type.BINARY` does not validate that the schema is Octet String; it only controls how the JNDI provider returns the value for the field.

Both settings must align with the actual schema and provider.

## 9. Size Limits and Very Large Multi-Valued Attributes

Multi-valued attributes can hold a huge number of values. A classic example is group membership in Active Directory.

Active Directory typically does not return all values of a very large multi-valued attribute in a single response. For attributes exceeding roughly **1,500 values**, the server may return values via an incremental retrieval/ranged retrieval mechanism. The client must request subsequent ranges to retrieve all data.

This differs from LDAP paged results:

| Mechanism | Problem Solved |
| --- | --- |
| Paged results control | Splits the set of **search result entries** across multiple pages. |
| AD ranged retrieval | Splits the **values of a single attribute on one entry** across multiple ranges. |

A search returning one group can still contain only a subset of `member` values, even when the search itself does not use paging.

### 9.1. Using `DefaultIncrementalAttributesMapper`

Spring LDAP provides `DefaultIncrementalAttributesMapper` to read all attribute values under Active Directory's ranged retrieval mechanism.

Example looking up a group by DN:

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.DefaultIncrementalAttributesMapper;

public Attributes readAllMembers(
        LdapTemplate ldapTemplate, Name groupDn) {

    return DefaultIncrementalAttributesMapper.lookupAttributes(
            ldapTemplate,
            groupDn,
            new String[]{"member"});
}
```

`lookupAttributes` performs subsequent lookups when the server returns range markers. You can use `lookupAttributeValues(...)` if you only need the value list of a single attribute.

Important notes:

- This mapper is designed for **DN lookups**, not direct searches.
- Mapper instances are stateful; never share one instance across threads.
- If you need page-size control or step-by-step iteration, create a separate instance per operation and keep calling with `getAttributesForLookup()` while `hasMore()` is true.
- Do not assume all LDAP servers use Active Directory's range mechanism.
- Test against your actual AD/domain controller version and attribute read permissions.

### 9.2. Do not load entire memberships into entities unconditionally

A group with tens of thousands of members can inflate heap memory, bind/mapping time, network payload, and entity update time.

If you only need to check a single member, use an appropriate filter/operation instead of reading all members. If you need the full list, use incremental retrieval and process in batches. Consider application-layer pagination or a separate membership model for very large groups.

## 10. Updating Collections and Per-Attribute Operations

When updating multiple values, choose the right operation:

| LDAP Modification | Effect | Scenario |
| --- | --- | --- |
| `ADD_ATTRIBUTE` | Adds one or more values. | Adding a new email or member. |
| `REMOVE_ATTRIBUTE` | Removes the attribute or specified values per request. | Removing a member or deleting the whole attribute. |
| `REPLACE_ATTRIBUTE` | Replaces the current value set. | Replacing the entire list when the application owns the dataset. |

Example adding a member:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public void addGroupMember(
        LdapTemplate ldapTemplate,
        Name groupDn,
        Name memberDn) {

    BasicAttribute member = new BasicAttribute("uniqueMember");
    member.add(memberDn);

    ldapTemplate.modifyAttributes(
            groupDn,
            new ModificationItem[]{
                new ModificationItem(
                        DirContext.ADD_ATTRIBUTE, member)
            });
}
```

Example removing exactly one member:

```java
public void removeGroupMember(
        LdapTemplate ldapTemplate,
        Name groupDn,
        Name memberDn) {

    BasicAttribute member = new BasicAttribute("uniqueMember");
    member.add(memberDn);

    ldapTemplate.modifyAttributes(
            groupDn,
            new ModificationItem[]{
                new ModificationItem(
                        DirContext.REMOVE_ATTRIBUTE, member)
            });
}
```

These examples assume the schema and ACLs permit modifying `uniqueMember`. For `groupOfUniqueNames`, the standard schema requires at least one `uniqueMember`; removing the last member may be rejected by the server as a schema violation. Handle empty-group states according to a data model permitted by your directory.

### 10.1. Avoid overwriting unread values

If the server returns partial values (such as AD range retrieval) while the entity holds only that subset, calling `update(entity)` may drop the remaining values depending on mapping/update behavior. For very large attributes:

- Do not treat a partial ODM entity as holding the full set.
- Use incremental retrieval to read all values if reconciliation is needed.
- Use `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` to change a single value cleanly.
- Avoid `REPLACE_ATTRIBUTE` unless you hold the complete desired set.

## 11. Optimizing Queries and Binary Handling

Binary attributes can be much larger than ordinary strings. A query returning many photos or certificates at once can significantly increase bandwidth and heap usage.

Best practices:

- Request binary attributes only when genuinely needed.
- When listing users, return only `uid`, `cn`, `mail`; do not load `jpegPhoto` in every search.
- Use a DN lookup when fetching a specific entry's photo/certificate.
- Enforce file size limits at the application layer before writing.
- Validate content (magic bytes, image/certificate parser) rather than trusting client-supplied extensions or MIME types.
- Check read/write permissions; binary attributes may contain sensitive data.
- Never log byte arrays, certificate private material, or image contents.
- For large payloads, consider storing files in object storage and keeping only metadata/references in LDAP.

`byte[]` holds the entire payload in heap. An 8 MB image loaded across hundreds of concurrent requests can create severe memory pressure even when each individual request looks small. Set size limits, concurrent binary read limits, timeouts, and response limits at the API layer.

## 12. Testing Multi-Valued and Binary Mappings

Service unit tests are insufficient to prove the JNDI provider returns the right data types. Integration tests against a test directory with matching binary attribute configuration are required.

### 12.1. LDIF fixture

Example user with multiple emails and a photo:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
mail: alice@work.example.org
jpegPhoto:: AQIDBA==
```

`AQIDBA==` is only sample bytes to verify the binary pipeline, not a valid JPEG image. Tests handling real images need valid JPEG fixtures and magic-byte/decoder validation.

### 12.2. Integration test for multi-valued attributes

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("integration-test")
class MultiValuedAttributeIT {
    @Autowired PersonRepository repository;

    @Test
    void mapsAllMailValues() {
        Person person = repository.findByUid("alice")
                .stream()
                .findFirst()
                .orElseThrow();

        assertEquals(
                Set.of("alice@example.org", "alice@work.example.org"),
                person.getMailAddresses());
    }
}
```

The test assumes the repository has `findByUid` and the test directory has seeded the fixture. Never run data-seeding fixtures against production LDAP.

### 12.3. Integration test for binary attributes

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.ldap.core.LdapTemplate;

@SpringBootTest
@ActiveProfiles("integration-test")
class BinaryAttributeIT {
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void readsBinaryAttributeWithoutCharsetConversion() throws Exception {
        PersonPhoto person = ldapTemplate.findByDn(
                new LdapName("uid=alice,ou=people"),
                PersonPhoto.class);

        assertNotNull(person.getPhoto());
        assertArrayEquals(
                new byte[]{1, 2, 3, 4},
                person.getPhoto());
    }
}
```

The test assumes the `integration-test` profile connects to the test directory, base DN is `dc=example,dc=org`, the JNDI provider recognizes `jpegPhoto` as binary, and the fixture uses `AQIDBA==`. If the environment uses full base DNs in `LdapName`, adjust the DN to match the configuration.

### 12.4. Cases that should be in the test suite

| Case | Expected Result |
| --- | --- |
| Multi-valued attribute with two values | ODM maps both values completely. |
| Missing attribute | Java field reflects absence per mapping/configuration. |
| Adding one value | Existing values remain intact. |
| Removing one value | Only the selected value is removed. |
| Replacing entire set | Used only when the input set is complete and intentional. |
| DN-valued attribute | Maps to `Set<Name>` with DN equality. |
| Binary attribute | JNDI returns `byte[]`; bytes are not passed through a charset. |
| Custom binary attribute | JNDI property configured and test confirms byte array. |
| Empty/missing binary | Null/empty handled per contract. |
| Oversized binary | Application rejects or handles per policy. |
| AD group with over 1,500 members | Incremental retrieval fetches all values on lookup. |
| Attribute restricted by ACL | Permission error distinguished from mapping error. |

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Only one value seen in Java | Scalar field used for a multi-valued LDAP attribute. | Use an appropriate collection and verify schema/cardinality. |
| Old values lost after update | Replaced collection with an incomplete set. | Read full data or use `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE`. |
| Group values compare incorrectly | DNs stored as strings and compared as text. | Use `Name`/`Set<Name>` when supported by ODM. |
| `ConverterException` | Missing converter for Java type/syntax. | Check syntax OID, `Attribute.Type`, converters, and Java field. |
| Binary fails or is not `byte[]` | JNDI provider treats custom attribute as string. | Configure `java.naming.ldap.attributes.binary` and `type = BINARY`. |
| Image/certificate corrupted after round trip | Converted `byte[]` via charset or Base64 wrong number of times. | Keep raw `byte[]`, use Base64 only at text boundaries. |
| ODM fails to read attribute | Wrong name, missing permissions, or projection omitted field. | Check schema, ACLs, attribute name, and requested attribute list. |
| Active Directory returns only partial members | Attribute uses ranged retrieval. | Use `DefaultIncrementalAttributesMapper` for DN lookups. |
| Incremental mapper returns incomplete data on search | Mapper only supports lookup, not search. | Look up each DN or design appropriate range handling. |
| Updating group to empty is rejected | `groupOfNames`/`groupOfUniqueNames` schema requires at least one member. | Model empty-group state per schema and business rules. |
| Heap grows when reading photos | Fetching many binary attributes at once or missing size limits. | Use projection, concurrency limits, payload limits, or external binary storage. |

## 14. Practice Exercises

**Exercise 1.** An LDAP entry has two `mail` values. Should the Java field use `String` or `Set<String>`?

**Answer:** Use `Set<String>` if the attribute is allowed multiple values by the schema and the application must retain all values. `String` is only appropriate when the schema/profile guarantees a single value.

**Exercise 2.** Why is `uniqueMember` better suited to `Set<Name>` than `Set<String>`?

**Answer:** Each value is a structured DN. `Name` enables structural DN handling and equality rather than comparing raw string representations.

**Exercise 3.** Does `@Attribute(type = Attribute.Type.BINARY)` turn a Base64 string into a valid JPEG image?

**Answer:** No. The annotation only specifies that the JNDI provider returns data as `byte[]`. It does not validate contents or arbitrarily decode Base64.

**Exercise 4.** Why should `new String(photoBytes)` not be used to store images?

**Answer:** Charset decoding can alter bytes. Binary data must remain `byte[]`; Base64 is only used when binary data must be represented as text.

**Exercise 5.** A custom binary attribute is not recognized by JNDI by default. What needs to be configured?

**Answer:** Add the attribute name to `java.naming.ldap.attributes.binary` via `ContextSource`'s base environment properties, and declare `Attribute.Type.BINARY` in ODM where appropriate.

**Exercise 6.** An Active Directory group has over 1,500 members, yet a lookup only returns part of them. Why?

**Answer:** AD can use ranged retrieval for large multi-valued attributes. Use `DefaultIncrementalAttributesMapper` to fetch subsequent ranges when looking up by DN.

**Exercise 7.** Can `DefaultIncrementalAttributesMapper` be used directly for a search returning multiple groups?

**Answer:** No. This utility supports DN lookups, not searches. Retrieve each group's DN first and then look up attributes or implement appropriate range handling.

**Exercise 8.** When removing the last member from `groupOfUniqueNames`, why might the server reject it?

**Answer:** The standard schema requires `uniqueMember` to be present. An entry with zero members violates the object class; model empty-group states in a schema-compliant way.

## 15. Key Takeaways

- LDAP attributes can hold multiple values; only `SINGLE-VALUE` schemas cap them at one value.
- For multi-valued string attributes, use collections like `Set<String>`; for DN-valued attributes, ODM supports `Set<Name>`.
- LDAP values are unordered by default. Never use collection position to represent business priority.
- `@Attribute(type = Attribute.Type.BINARY)` tells the JNDI provider to return `byte[]`; `syntax` helps converters understand data format.
- For custom binary attributes, configure `java.naming.ldap.attributes.binary` via `ContextSource.setBaseEnvironmentProperties(...)`.
- Base64 in LDIF is only a text representation; never convert binary data to `String` for storage.
- When updating value sets, distinguish `ADD_ATTRIBUTE`, `REMOVE_ATTRIBUTE`, and `REPLACE_ATTRIBUTE`; replace can delete unpreserved values.
- Active Directory can return large multi-valued attributes in ranges; Spring LDAP's `DefaultIncrementalAttributesMapper` supports incremental retrieval for DN lookups.
- Avoid loading large binaries or memberships unnecessarily; enforce size limits, concurrency caps, and access controls.
- Test on the exact JNDI provider and directory server used in deployment, covering multi-value, binary, and ranged retrieval cases.

## References

- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `Set<Name>` mapping, and `LdapTemplate`.
- [Spring LDAP API — Attribute](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/odm/annotations/Attribute.html): `type`, `syntax`, `readonly`, and binary/string mapping.
- [Spring LDAP API — DefaultIncrementalAttributesMapper](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/DefaultIncrementalAttributesMapper.html): incremental retrieval for Active Directory multi-valued properties.
- [Spring LDAP — Utilities](https://docs.spring.io/spring-ldap/reference/utilities.html): handling large multi-valued attributes in Active Directory.
- [Oracle — JNDI/LDAP Supplement: LDAP-specific Properties](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap-gl.html): `java.naming.ldap.attributes.binary`.
- [Oracle — JNDI LDAP Attributes](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/attrs.html): binary attributes, attribute options, and how JNDI returns byte arrays.
- [Spring LDAP — Spring LDAP Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): repositories using ODM entities and LDAP repository-specific limitations.
