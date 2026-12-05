# Configuring Type Conversion Based on Your Version's ODM Capabilities

> **Chapter:** Entity Mapping  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP using the repository model and mapping hierarchical entries to Java objects. Learners work with DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

An LDAP entry stores data using attributes and syntaxes defined by the schema. Meanwhile, a Java application often wants enums, value objects, date/time types, or domain-meaningful binary types. For example, the directory stores `employeeStatus` as the string `active`, while the domain model expects `EmploymentStatus.ACTIVE`.

ODM (Object-Directory Mapping) converts data between both sides when reading and writing entries. How converters are configured depends on the Spring LDAP version that Spring Data LDAP uses under the hood. Some legacy APIs like `ConverterManager` are deprecated; newer versions use Spring's standard `ConversionService` and `Converter`.

This lesson guides you through identifying the right mapping layer, selecting APIs by version, registering bidirectional converters, configuring `ObjectDirectoryMapper`, handling string/binary/temporal data, and testing round-trips so data is never unintentionally altered.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the conversion flow from an LDAP attribute to a Java field and back.
2. Distinguish Spring LDAP ODM from Spring Data Commons' general conversion infrastructure.
3. Identify the conversion API matching their Spring LDAP version.
4. Use `@Attribute` to declare name, syntax, string/binary type, and read-only attributes.
5. Write a converter from an LDAP string to an enum/value object and a reverse converter for writing data.
6. Configure `ConversionService` for `DefaultObjectDirectoryMapper`.
7. Wire the configured mapper to `LdapTemplate` and Spring Data LDAP repositories.
8. Distinguish conversion from validation, escaping, DN mapping, and schema enforcement.
9. Test reads/writes, invalid values, missing attributes, multi-valued attributes, and binary data.
10. Avoid legacy APIs once the library version has migrated to `ConversionService`.

## 2. Conversion Flow in ODM

Spring Data LDAP repositories use Spring LDAP ODM annotations to map entities. Repositories require a DN as the ID and rely on `LdapTemplate`/the mapping layer to read or write entries.

~~~mermaid
flowchart LR
    LDAP["LDAP entry"]
    ATTR["LDAP attributes<br/>String / byte[] / values"]
    ODM["Spring LDAP ODM<br/>ObjectDirectoryMapper"]
    CS["ConversionService<br/>registered Converter"]
    JAVA["Java entity<br/>enum / value object / time"]
    REPO["LdapRepository / LdapTemplate"]

    LDAP --> ATTR
    ATTR --> ODM
    ODM <--> CS
    CS <--> JAVA
    JAVA <--> ODM
    ODM <--> REPO
~~~

On read:

1. The LDAP server returns the entry and attribute values.
2. The JNDI provider represents values, typically as `String` or `byte[]` depending on attribute and configuration.
3. ODM reads entity metadata, including `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`.
4. The mapping layer invokes an appropriate converter to convert the source type to the Java field type.
5. The entity is returned to the service/repository.

On write:

1. The application modifies fields on the entity.
2. ODM reads metadata and extracts Java values.
3. `ConversionService` selects a converter from the Java type to a type LDAP/JNDI can write.
4. The mapper builds attribute values and executes the LDAP operation.
5. The directory server enforces schema, ACLs, and entry rules.

**Converters only handle data representation.** They do not create missing `objectClass` values, grant permissions, fix schemas, enforce directory-wide uniqueness, or replace DN rules.

## 3. Identifying the Right Conversion Layer

Several similarly named APIs serve different mapping layers.

| Component | Role | Used in This Lesson? |
|---|---|---|
| Spring LDAP ODM | Maps annotated entities to LDAP entries | **Yes** |
| `ObjectDirectoryMapper` | Maps objects and LDAP entries inside Spring LDAP | **Yes** |
| Spring `ConversionService` | Selects and runs converters by source/target type pair | **Yes** |
| Spring `Converter<S,T>` | Conversion logic for one type pair | **Yes** |
| Spring Data Commons `CustomConversions` | Conversion infrastructure for stores/mapping modules that use it | Does not automatically replace Spring LDAP ODM converters |
| `AttributesMapper` | Manually maps results of a custom query | Used for manual mapping, not ODM converters |
| `PropertyEditor` | Legacy type-conversion mechanism in older frameworks | Should not be chosen for new ODM setups |

Spring Data LDAP requires repository entities to use Spring LDAP ODM annotations. Therefore, when entities are managed via `LdapRepository`, configure converters in the `ObjectDirectoryMapper` used by `LdapTemplate`.

Do not assume that declaring a `CustomConversions` bean or adding Spring Data Commons' `@ReadingConverter` annotation will automatically be picked up by Spring LDAP ODM. The two mechanisms only integrate when a specific mapping module explicitly bridges them.

## 4. Choosing APIs by Spring LDAP Version

Converter configuration capabilities have evolved across versions. Check the **actual Spring LDAP version** in your application's dependency graph/BOM, not just the Spring Boot or Spring Data LDAP version.

| Spring LDAP Version Line | How ODM Operates | Conversion Configuration Approach |
|---|---|---|
| 1.x | ODM uses a separate `OdmManager` | `ConverterManager`, `ConverterManagerFactoryBean`, and legacy converter configuration |
| 2.0 to 3.2.x | ODM functionality is integrated into `LdapTemplate` via `ObjectDirectoryMapper` | You may see `ConverterManager`/`ConversionServiceConverterManager` APIs in docs of that era |
| 3.3.x and later | `DefaultObjectDirectoryMapper` directly supports Spring `ConversionService` | Use `DefaultObjectDirectoryMapper.setConversionService(...)` and `ConverterUtils.addDefaultConverters(...)` |
| 4.x | Continues using `ConversionService` directly | Prefer new APIs; avoid deprecated legacy APIs |

Key milestones:

- Since **Spring LDAP 2.0**, ODM functionality has been built into `LdapTemplate`; there is no need to create `OdmManagerImplFactoryBean` as in 1.x examples.
- Since **Spring LDAP 3.3**, APIs such as `ConverterManager`, `ConverterManagerImpl`, `ConversionServiceConverterManager`, and `ConverterManagerFactoryBean` are deprecated; documentation recommends using `ConversionService` directly.
- `ConverterUtils.addDefaultConverters(...)` was introduced in 3.3 to register default Spring LDAP converters.
- With Spring Boot, current Spring LDAP docs describe publishing standard `Converter` beans so Boot's configured `ObjectDirectoryMapper` picks them up. Without Boot, configure the mapper and `ConversionService` explicitly.

**Practical rule:** configuration code in subsequent sections uses Spring LDAP **3.3+** APIs. If your project runs 1.x, 2.x, or 3.2.x, consult the Javadoc/reference for your exact version before copying; do not introduce newer APIs on an older classpath.

## 5. What Does ODM Support Before Needing Custom Converters?

Not every field requires a custom converter.

| Data Type | Common Mapping Direction | Notes |
|---|---|---|
| `String` | LDAP Directory String ↔ Java `String` | Must match the attribute's syntax and matching rule |
| `Name` | DN string ↔ Java `Name` | Spring LDAP includes converters supporting `Name`/`String` |
| `byte[]` | Binary LDAP attribute ↔ `byte[]` | Declare `BINARY` type when needed |
| `Integer`/`Long`/`Boolean` | Can use standard conversions if `ConversionService` supports them | Must match server representation and syntax |
| Custom enum/value object | Needs converters when no built-in conversion exists | Explicitly define both read and write rules |
| `Instant`/`LocalDate`/`OffsetDateTime` | Depends on format, converter, and timezone | Never assume all LDAP time syntaxes match ISO-8601 |
| `Collection` | One field can represent a multi-valued attribute | Verify cardinality and per-element types |
| Operational/read-only attribute | Readable, should not be written | Use `@Attribute(readonly = true)` where appropriate |

Spring LDAP provides its own converters such as `StringToNameConverter` and `NameToStringConverter`. `ConverterUtils.addDefaultConverters(...)` registers Spring LDAP's default converters into a `ConverterRegistry`.

Spring's `DefaultConversionService` also offers many common conversions. However, capabilities can vary across Spring Framework and dependency versions; **do not infer support solely from Java type names**. Check with `conversionService.canConvert(sourceType, targetType)` and confirm with real tests.

## 6. Role of `@Attribute`

`@Attribute` maps a Java field to an LDAP attribute. Important elements:

| Annotation Property | Meaning |
|---|---|
| `name` | LDAP attribute name; defaults to the field name if omitted |
| `syntax` | LDAP syntax OID of the attribute; useful when exact syntax disambiguation is needed |
| `type` | Tells JNDI whether the attribute is treated as `STRING` or `BINARY` |
| `readonly` | Allows reading while preventing persisting the field back to LDAP |

Example:

~~~java
@Attribute(
    name = "employeeStatus",
    syntax = "1.3.6.1.4.1.1466.115.121.1.15",
    type = Attribute.Type.STRING
)
private EmploymentStatus status;

@Attribute(
    name = "jpegPhoto",
    type = Attribute.Type.BINARY
)
private byte[] photo;

@Attribute(
    name = "modifyTimestamp",
    readonly = true
)
private String modifyTimestamp;
~~~

OID `1.3.6.1.4.1.1466.115.121.1.15` is the Directory String syntax. Use the exact syntax from your real schema; for example, you cannot take the Directory String OID to describe a binary attribute.

`type = Attribute.Type.BINARY` means the JNDI provider returns the value as `byte[]`. It does **not** automatically decode images, certificates, SIDs, or custom binary structures. If the Java field is a value object, you need converters to/from byte arrays or manual mapping.

`syntax` describes LDAP syntax, not a replacement for converters. Distinguish three questions:

1. Which syntax does the directory permit for the attribute's data?
2. Does JNDI deliver the value into Java as `String` or `byte[]`?
3. Which Java type does the domain model expect, and which converter performs the translation?

## 7. Business Example: Employee Status Enum

The directory stores status as a string:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: appPersonAux
uid: lan
cn: Tran Thi Lan
sn: Tran
employeeStatus: active
~~~

The application wants an enum instead of scattered string comparisons:

**Schema note:** `employeeStatus` is an illustrative application-defined attribute; it is not a default `inetOrgPerson` attribute in the standard schema. A test directory must define this attribute with Directory String syntax and permit it via an auxiliary `objectClass`, such as `appPersonAux`. Actual OIDs and schema definitions must be allocated/managed by the directory administration team; never copy an illustrative OID into production.

~~~java
public enum EmploymentStatus {

    ACTIVE("active"),
    SUSPENDED("suspended"),
    LEFT("left");

    private final String directoryValue;

    EmploymentStatus(String directoryValue) {
        this.directoryValue = directoryValue;
    }

    public String directoryValue() {
        return directoryValue;
    }

    public static EmploymentStatus fromDirectoryValue(String value) {
        if (value == null) {
            throw new IllegalArgumentException(
                    "employeeStatus must not be null");
        }

        for (EmploymentStatus status : values()) {
            if (status.directoryValue.equalsIgnoreCase(value.trim())) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unsupported employeeStatus value");
    }
}
~~~

Here the string in LDAP is the storage contract. Java enum constant names can differ from directory strings—for example, Java uses `SUSPENDED` while LDAP stores `suspended`.

Do not use `Enum.valueOf(source)` if directory formatting differs from enum constant names or has inconsistent casing.

## 8. Writing Bidirectional Converters

Use Spring Framework's `org.springframework.core.convert.converter.Converter<S,T>` interface:

~~~java
import org.springframework.core.convert.converter.Converter;

public final class StringToEmploymentStatus
        implements Converter<String, EmploymentStatus> {

    @Override
    public EmploymentStatus convert(String source) {
        return EmploymentStatus.fromDirectoryValue(source);
    }
}
~~~

Reverse converter:

~~~java
import org.springframework.core.convert.converter.Converter;

public final class EmploymentStatusToString
        implements Converter<EmploymentStatus, String> {

    @Override
    public String convert(EmploymentStatus source) {
        if (source == null) {
            throw new IllegalArgumentException(
                    "EmploymentStatus must not be null");
        }
        return source.directoryValue();
    }
}
~~~

Two separate converters:

| Direction | Source | Target | When Used |
|---|---|---|---|
| Read LDAP | `String` | `EmploymentStatus` | ODM constructs entity from entry |
| Write LDAP | `EmploymentStatus` | `String` | ODM writes entity into LDAP attribute |

Having both directions makes round-trip mapping explicit. If only the read converter exists, write operations can fail because ODM does not know how to turn the enum back into an LDAP string.

Never silently map an unrecognized value to `ACTIVE` or a default state. When the directory holds an unexpected value, fail with a contextual error so incompatible data is caught. If business logic genuinely has an `UNKNOWN` state, define it explicitly in the schema/domain contract.

## 9. Configuring `ConversionService` Without Spring Boot

With Spring LDAP 3.3+, you can create a `DefaultConversionService`, add Spring LDAP's default converters, and register business converters:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.ConversionService;
import org.springframework.core.convert.support.DefaultConversionService;
import org.springframework.ldap.convert.ConverterUtils;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.odm.core.ObjectDirectoryMapper;
import org.springframework.ldap.odm.core.impl.DefaultObjectDirectoryMapper;

@Configuration
public class LdapOdmConversionConfiguration {

    @Bean
    public ConversionService ldapOdmConversionService() {
        DefaultConversionService conversionService =
                new DefaultConversionService();

        ConverterUtils.addDefaultConverters(conversionService);

        conversionService.addConverter(
                new StringToEmploymentStatus());
        conversionService.addConverter(
                new EmploymentStatusToString());

        return conversionService;
    }

    @Bean
    public ObjectDirectoryMapper objectDirectoryMapper(
            ConversionService ldapOdmConversionService) {

        DefaultObjectDirectoryMapper mapper =
                new DefaultObjectDirectoryMapper();

        mapper.setConversionService(ldapOdmConversionService);
        return mapper;
    }

    @Bean
    public LdapTemplate ldapTemplate(
            ContextSource contextSource,
            ObjectDirectoryMapper objectDirectoryMapper) {

        LdapTemplate template = new LdapTemplate(contextSource);
        template.setObjectDirectoryMapper(objectDirectoryMapper);
        return template;
    }
}
~~~

Key points:

- `ConverterUtils.addDefaultConverters(...)` adds Spring LDAP-specific converters, such as converting between `Name` and `String`.
- Business converters are added to the same registry.
- `DefaultObjectDirectoryMapper.setConversionService(...)` attaches `ConversionService` to ODM.
- `LdapTemplate.setObjectDirectoryMapper(...)` ensures ODM operations use the configured mapper.
- Spring Data LDAP repositories look up an `LdapTemplate` bean named `ldapTemplate` by default; if the application has multiple templates, wire repositories to the right template explicitly.

### Note when declaring a custom `ConversionService`

Spring LDAP uses `ConversionServiceBeanFactoryPostProcessor` to add default converters to the default `ConversionService`. The API documentation notes that this post-processor **skips** a user-declared `ConversionService` bean named `conversionService`. When creating your own `ConversionService`, call `ConverterUtils.addDefaultConverters(...)` as shown in the example so default LDAP converters are not lost.

Do not create multiple `ConversionService` beans with ambiguous names/roles and let mappers and services pick arbitrarily. Name beans clearly and inject the exact bean intended.

## 10. Registering Converters When Using Spring Boot

Current Spring LDAP documentation describes a simpler approach with Spring Boot: publish Spring `Converter` beans so Boot's configured `ObjectDirectoryMapper` picks them up.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;

@Configuration
public class EmploymentStatusConverters {

    @Bean
    Converter<String, EmploymentStatus> employmentStatusReader() {
        return new StringToEmploymentStatus();
    }

    @Bean
    Converter<EmploymentStatus, String> employmentStatusWriter() {
        return new EmploymentStatusToString();
    }
}
~~~

Before applying, verify:

1. The application's Spring Boot/Spring LDAP version supports ODM converter integration per the corresponding documentation.
2. `LdapTemplate` and `ObjectDirectoryMapper` are actually auto-configured by Boot as expected.
3. No custom-declared mapper is overriding the default mapper.
4. If the application declares its own `ConversionService`, Spring LDAP's default converters are still registered.
5. Repositories use the exact `LdapTemplate` bean holding that mapper.

If you have multiple LDAP templates for different directories with different formats, configure separate mappers/`ConversionService` instances per template. Avoid registering global converters that could unintentionally transform data from another directory.

## 11. Mapping the Entity with ODM

Example entity with an enum and a binary field:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson",
        "appPersonAux"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(
        name = "employeeStatus",
        syntax = "1.3.6.1.4.1.1466.115.121.1.15",
        type = Attribute.Type.STRING
    )
    private EmploymentStatus employmentStatus;

    @Attribute(
        name = "jpegPhoto",
        type = Attribute.Type.BINARY
    )
    private byte[] photo;

    @Attribute(
        name = "modifyTimestamp",
        readonly = true
    )
    private String modifyTimestamp;

    public DirectoryPerson() {
    }

    // Getters and setters for the fields.
}
~~~

In this example:

- `dn` has type `Name` and serves as the entry ID.
- `employmentStatus` uses the registered bidirectional converters.
- `photo` is binary data; JNDI returns `byte[]`.
- `modifyTimestamp` is a read-only field; not persisted back to the directory.
- `objectClass` values must match the real schema. Converters do not make an attribute valid if the schema forbids it.

Do not use Spring Data Commons' `@Id` annotation in place of `org.springframework.ldap.odm.annotations.Id`. Spring Data LDAP repositories require Spring LDAP ODM annotations and an ID of type `javax.naming.Name`.

## 12. Using the Entity with `LdapTemplate` and `LdapRepository`

With the mapper attached to the template, ODM methods can read/write the entity:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

DirectoryPerson person = ldapTemplate.findOne(
        query()
                .base("ou=people")
                .where("uid").is("lan"),
        DirectoryPerson.class);

EmploymentStatus status = person.getEmploymentStatus();

person.setEmploymentStatus(EmploymentStatus.SUSPENDED);
ldapTemplate.update(person);
~~~

On read, the `employeeStatus: active` attribute is converted to `EmploymentStatus.ACTIVE`. On update, the enum is converted back to the string `suspended` before writing.

A repository can use the same `LdapTemplate`:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

Example:

~~~java
DirectoryPerson person = repository.findById(personDn)
        .orElseThrow();

person.setEmploymentStatus(EmploymentStatus.SUSPENDED);
repository.save(person);
~~~

The repository does not have a separate enum converter of its own in this example. It relies on Spring LDAP's mapping layer through the configured template. If the `LdapTemplate` used by the repository differs from the template with the configured mapper, mapping behavior may not match expectations.

## 13. Value Objects: Converter for Employee Code

A value object can encapsulate validation and semantics:

~~~java
public record EmployeeCode(String value) {

    public EmployeeCode {
        if (value == null || !value.matches("EMP-[0-9]{6}")) {
            throw new IllegalArgumentException(
                    "Invalid employee code");
        }
    }
}
~~~

Read converter:

~~~java
import org.springframework.core.convert.converter.Converter;

public final class StringToEmployeeCode
        implements Converter<String, EmployeeCode> {

    @Override
    public EmployeeCode convert(String source) {
        return new EmployeeCode(source);
    }
}
~~~

Write converter:

~~~java
import org.springframework.core.convert.converter.Converter;

public final class EmployeeCodeToString
        implements Converter<EmployeeCode, String> {

    @Override
    public String convert(EmployeeCode source) {
        return source.value();
    }
}
~~~

Add both converters to `ConversionService` the same way as the enum. Then the domain model can use:

~~~java
@Attribute(name = "employeeNumber")
private EmployeeCode employeeCode;
~~~

The read converter invokes the value object's constructor and validation. If legacy LDAP data has an invalid format, entity construction fails early instead of propagating an invalid code deep into business logic.

Never use converters to mask bad data. If the directory has multiple valid historical formats, design an intentionally compatible parser, test against legacy data, and plan data migration.

## 14. Multi-Valued Attributes and Collections

An LDAP attribute can have multiple values. ODM supports mapping those values into appropriate Java collections; for example, Spring LDAP illustrates groups having a `Set<Name>` field for the `uniqueMember` attribute.

~~~java
@Entry(
    objectClasses = {"top", "groupOfUniqueNames"},
    base = "ou=groups"
)
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> members;
}
~~~

Spring LDAP includes converters for `Name`/`String`, so DN values can be represented as `Name` inside the entity.

When a collection holds a custom type, verify that your ODM version applies the converter to each element as expected. Test with multiple values, a single value, zero values, and mismatched types. Do not assume all collection types or nested generics are supported identically.

Notes:

- LDAP attribute values have no default business ordering; if order matters, store ordering as separate data.
- `Set` fits when only a unique set of values is needed.
- `List` does not create an ordering guarantee in the directory.
- Do not rewrite the entire collection just to add one member when a targeted `ModifyRequest` `ADD_ATTRIBUTE` can be used.
- The schema may require at least one value, such as `groupOfNames.member`; converters cannot bypass that constraint.

## 15. Binary Attributes: Distinguishing `byte[]` from Value Objects

For binary attributes such as `jpegPhoto` or certificates, JNDI can return `byte[]`. Declare:

~~~java
@Attribute(
    name = "userCertificate",
    type = Attribute.Type.BINARY
)
private byte[] certificate;
~~~

If the Java field is `byte[]`, a custom converter is usually unnecessary. Annotation `type = BINARY` instructs ODM/JNDI to handle binary data.

If the domain wants a dedicated type:

~~~java
public record CertificateBytes(byte[] value) {
}
~~~

you can write a `byte[] -> CertificateBytes` converter and a `CertificateBytes -> byte[]` write converter. The converters must preserve bytes verbatim; do not convert to Base64 unless the schema/application genuinely stores Base64 as a string.

| Storage Representation | Source Java Value | Annotation |
|---|---|---|
| Binary LDAP attribute | `byte[]` | `Attribute.Type.BINARY` |
| Base64 string in Directory String | `String` | `Attribute.Type.STRING` |
| Value object wrapping binary | `CertificateBytes` | `BINARY` plus bidirectional converters |

Never log certificate/photo bytes or include them in exception messages. Use safe fingerprints/hashes when comparison is needed in tests.

## 16. Date/Time Conversion and LDAP Syntax

Temporal data requires explicit conventions. LDAP has syntaxes such as `GeneralizedTime` and `UTCTime`; they are not synonymous with every ISO-8601 string.

Before writing a converter, determine:

1. Which syntax OID the attribute schema uses.
2. Whether the directory returns UTC or offsets.
3. Whether fractional seconds are present.
4. Whether sub-second precision must be preserved.
5. Whether the Java domain expects `Instant`, `OffsetDateTime`, `LocalDate`, or another type.
6. Which timezone/format the application normalizes to when writing.

For example, a simple `GeneralizedTime` string may look like:

~~~text
20261126153045Z
~~~

The `Z` denotes UTC. If the application only supports UTC to second precision, the converter must reject strings with offsets or fractional seconds outside that contract. Do not use a simplified `DateTimeFormatter` and claim full `GeneralizedTime` grammar support.

Do not assume Spring LDAP or Spring Data Commons automatically supplies the right converter for every `java.time` type and every LDAP syntax. Inspect `ConversionService` and test both read and write paths. In particular, converting `LocalDateTime` to an instant using the system default timezone can produce different results across machines; choose an explicit timezone.

## 17. Syntax OIDs Do Not Replace Converters

`@Attribute(syntax = "...")` can declare an attribute's LDAP syntax and help ODM distinguish data types more accurately. However, it does not automatically turn an arbitrary string into a domain object.

For example:

- An attribute with Directory String syntax is normally represented by JNDI as `String`.
- A binary attribute is read as `byte[]` when configured as `BINARY`.
- An integer attribute still needs syntax-valid values; making the Java field `Integer` does not cause the server to fix invalid string data.
- A `GeneralizedTime` attribute requires a parser/formatter matching the time convention.

If two attributes are both returned by JNDI as `String` yet have different business formats, a converter keyed only on `String -> TargetType` might lack enough context to differentiate by attribute name. In that case, consider:

- Creating distinct value objects for each format.
- Using dedicated converters per source/target type.
- Using manual mapping for special fields.
- Checking how `syntax` metadata is propagated in your ODM version.

Do not infer syntax from attribute names. The directory schema is the authoritative definition of attribute types and syntaxes.

## 18. Handling Missing, Empty, and Invalid Values

The following scenarios are distinct:

| LDAP State | Possible Meaning | How to Handle |
|---|---|---|
| Attribute does not exist | No value stored | Use nullable/`Optional` per domain contract |
| Attribute exists with empty string | Empty value present if schema/server permits | Validate separately; do not treat as absent |
| Attribute has valid value | Readable data | Convert normally |
| Attribute has value outside enum | Incompatible data or newer version | Fail clearly or support `UNKNOWN` intentionally |
| Binary attribute while mapper expects `String` | Misconfigured `type`/mapping | Fix `@Attribute.type` |
| Multi-valued while Java field is scalar | Cardinality mismatch | Change field to collection or define selection rule |
| One unparseable value in collection | Heterogeneous entry data | Fail with attribute context; do not drop silently |

Converters should not return `null` for every parse error. Doing so turns corrupt data into "missing data", delaying failures until downstream business logic.

For enums, explicitly decide whether unrecognized values are data errors or future states to support. For optional attributes, allow nullable fields and test ODM behavior when the attribute is absent.

## 19. What Converters Do Not Do

| Requirement | Solved by Converter? | Appropriate Mechanism |
|---|---|---|
| `String` to enum | Yes | `ConversionService` converter |
| `byte[]` to value object | Yes | Bidirectional binary converters |
| DN string to `Name` | Built-in default LDAP converter | Spring LDAP default converters |
| Renaming an entry when RDN changes | Not by converter alone | ODM DN mapping / ModifyDN |
| Escaping LDAP filters | No | `LdapQueryBuilder` / Filter API |
| Escaping DN input | No | `LdapNameBuilder` / context-appropriate `LdapEncoder` |
| Validating `objectClass`/schema | No | Directory schema/server |
| Enforcing read/write permissions | No | LDAP ACLs and bind identity |
| Guaranteeing unique values | No | Schema constraints or application logic |
| Synchronizing multiple entries | No | Business workflow / LDAP operations |
| Encrypting passwords | Should not be stuffed into general converters | Dedicated password/credential mechanism and security policy |

In particular, never write a `String -> String` converter to escape all LDAP values. Escaping is context-dependent: DNs, search filters, LDIF, and attribute data follow different rules. ODM converters only convert attribute data types; filters and DNs are constructed with their respective APIs.

## 20. Testing Converters Before Attaching to ODM

Converters can be unit-tested independently:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class EmploymentStatusConverterTest {

    private final StringToEmploymentStatus reader =
            new StringToEmploymentStatus();

    private final EmploymentStatusToString writer =
            new EmploymentStatusToString();

    @Test
    void readsDirectoryValue() {
        assertEquals(
                EmploymentStatus.ACTIVE,
                reader.convert("active"));
    }

    @Test
    void writesDirectoryValue() {
        assertEquals(
                "suspended",
                writer.convert(EmploymentStatus.SUSPENDED));
    }

    @Test
    void rejectsUnknownDirectoryValue() {
        assertThrows(
                IllegalArgumentException.class,
                () -> reader.convert("pending-review"));
    }

    @Test
    void rejectsNullDirectoryValue() {
        assertThrows(
                IllegalArgumentException.class,
                () -> reader.convert(null));
    }
}
~~~

This test verifies converter logic, but does not prove ODM actually invokes that converter. Test `ConversionService` additionally:

~~~java
DefaultConversionService conversionService =
        new DefaultConversionService();

ConverterUtils.addDefaultConverters(conversionService);
conversionService.addConverter(new StringToEmploymentStatus());
conversionService.addConverter(new EmploymentStatusToString());

assertTrue(conversionService.canConvert(
        String.class, EmploymentStatus.class));

assertTrue(conversionService.canConvert(
        EmploymentStatus.class, String.class));

assertEquals(
        EmploymentStatus.ACTIVE,
        conversionService.convert("active", EmploymentStatus.class));

assertEquals(
        "left",
        conversionService.convert(EmploymentStatus.LEFT, String.class));
~~~

In real tests, import `assertTrue` from JUnit and configure `ConversionService` and converters identically to the application configuration. Check both `canConvert` and converted values; merely having a bean exist does not prove the mapper uses it.

## 21. Round-Trip Integration Testing Through LDAP

Use an isolated test LDAP server with a schema supporting `inetOrgPerson` and an extended schema for `employeeStatus` via `appPersonAux`. Never test custom-defined schema data on production.

Workflow:

1. Create `DirectoryPerson` with `employmentStatus = ACTIVE`.
2. Call `ldapTemplate.create(person)`.
3. Read the raw LDAP attribute and confirm the stored value is `active`.
4. Call `findOne(...)` or the repository to read the entry back.
5. Verify the Java field becomes `EmploymentStatus.ACTIVE`.
6. Change status to `SUSPENDED` and call update/save.
7. Read the raw attribute to confirm `suspended`.
8. Test an LDAP value outside the enum and confirm the error is reported properly.
9. Test missing, binary, multi-valued, and read-only attributes per their mappings.
10. Verify converters do not affect unrelated entities/attributes.

Illustrative test example:

~~~java
@Test
void convertsStatusWhenCreatingAndReadingEntry() {
    DirectoryPerson person = new DirectoryPerson();
    person.setDn(LdapNameBuilder.newInstance("ou=people")
            .add("uid", "lan-converter-test")
            .build());
    person.setUid("lan-converter-test");
    person.setCommonName("Lan Converter Test");
    person.setSurname("Test");
    person.setEmploymentStatus(EmploymentStatus.ACTIVE);

    ldapTemplate.create(person);

    DirectoryPerson loaded = ldapTemplate.findOne(
            query()
                    .base("ou=people")
                    .where("uid").is("lan-converter-test"),
            DirectoryPerson.class);

    assertEquals(
            EmploymentStatus.ACTIVE,
            loaded.getEmploymentStatus());
}
~~~

This is a skeleton example; fixtures, getters/setters, base DN, and configuration beans must match your test project. Include a separate raw attribute read step to prove the write path stored the right string, not just that the Java object holds the expected state after reading.

## 22. Verifying Real Schema, Version, and Configuration

Before concluding that converters are working, verify:

- The actual resolved Spring LDAP version.
- Dependencies do not pull in multiple Spring LDAP versions simultaneously.
- ODM uses the right `ObjectDirectoryMapper`.
- The `LdapTemplate` used by repositories is the same template configured with the mapper.
- Converters are registered in the `ConversionService` passed to the mapper.
- Spring LDAP default converters were not dropped when configuring a custom `ConversionService`.
- Entities use annotations from `org.springframework.ldap.odm.annotations`.
- `@Id` has type `Name`.
- `@Attribute.syntax` and `@Attribute.type` match the schema/provider.
- Directory schema permits the corresponding attributes and `objectClass`.
- Bind identity has read/write permissions on the attributes.
- Tests cover representative data: absent, valid, invalid, multi-valued, and binary.

A common symptom is unit tests for converters passing while repositories still throw conversion errors. The usual cause is that the converter was created but is not inside the `ConversionService` used by ODM, or the repository is receiving a different `LdapTemplate`.

## 23. Migrating from Legacy `ConverterManager` to `ConversionService`

If an application still uses legacy APIs, plan a step-by-step migration:

| Legacy API | Replacement from Spring LDAP 3.3+ |
|---|---|
| `ConverterManager` | Spring `ConversionService` |
| `ConverterManagerImpl` | `DefaultConversionService` or appropriate `ConversionService` |
| `ConversionServiceConverterManager` | Use `ConversionService` directly |
| `ConverterManagerFactoryBean` | Register converters directly in `ConversionService` |
| `org.springframework.ldap.odm.typeconversion.impl.Converter` | `org.springframework.core.convert.converter.Converter<S,T>` |
| `DefaultObjectDirectoryMapper.setConverterManager(...)` | `DefaultObjectDirectoryMapper.setConversionService(...)` |
| Legacy manually configured default converters | `ConverterUtils.addDefaultConverters(...)` |

Migration checklist:

1. Record the current Spring LDAP version and deprecated APIs in use.
2. List legacy converters, source/target types, and associated LDAP syntaxes.
3. Convert each converter to Spring `Converter<S,T>`.
4. Create `ConversionService` and register Spring LDAP's default converters.
5. Attach `ConversionService` to `DefaultObjectDirectoryMapper`.
6. Attach the mapper to the `LdapTemplate` used by repositories.
7. Run converter unit tests and round-trip integration tests.
8. Verify binary, temporal, and collection fields.
9. Remove legacy configuration only after all mappings are verified.

Do not change dependency versions merely to use a newer API if your Spring Boot BOM or other modules are not yet compatible. Upgrade versions through project dependency management and run the appropriate integration test suite.

## 24. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Cannot convert `String` to enum | Read converter not registered | Add `Converter<String, Enum>` to `ConversionService` |
| Read works but write fails | Missing Java-to-LDAP converter | Register `Converter<Enum, String>` |
| Converter is never called | Mapper is using a different `ConversionService` | Check `LdapTemplate` bean wiring |
| Lost `Name`/`String` conversion after customization | Custom `ConversionService` missing default LDAP converters | Call `ConverterUtils.addDefaultConverters` |
| Legacy code warns deprecated | Using `ConverterManager` or `ConverterManagerFactoryBean` on 3.3+ | Migrate to `ConversionService` |
| Repository does not use expected ODM | Wrong `LdapTemplate` or wrong bean name | Check repository template wiring |
| Binary type error | Mismatched field/annotation type | Use `byte[]` and `Attribute.Type.BINARY` |
| Date timezone drift | Inconsistent timezone/format | Choose UTC/offset and explicit converters |
| Unknown value turns into `null` | Converter swallows parse errors | Throw error or explicitly define `UNKNOWN` |
| Multi-valued attribute loses elements | Field/cardinality mismatch or wrong collection mapping | Test `Set`/`List` and schema |
| LDAP rejects attribute | Disallowed by schema or missing ACL | Check `objectClass`, syntax, ACLs |
| Updating read-only field fails | Operational attribute written back | Use `readonly=true` or exclude from write mapping |
| Custom `String -> String` converter applies too broadly | Converter cannot distinguish specific attributes | Use distinct value objects/types or manual mapping |
| `@DnAttribute` rejects custom type | Annotation only supports `String` | Convert DN components separately; do not rely on arbitrary converters on `@DnAttribute` |

When reading stack traces, locate the root cause: missing converter, converter threw a parse error, JNDI returned an unexpected type, schema rejected the write, or ACL denied the operation. Do not attribute every error to "ODM doesn't support this type".

## 25. Practice Exercise

**Scenario:** an HR system stores `employeeStatus` as a Directory String with values `active`, `suspended`, `left`. The Java application wants to use the `EmploymentStatus` enum. Some entries have binary `jpegPhoto` and read-only `modifyTimestamp`.

Execute against a test LDAP server:

1. Determine the exact Spring LDAP and Spring Data LDAP versions from the application's dependency graph.
2. Draft a converter API decision table matching that version.
3. Create the `EmploymentStatus` enum with explicit directory values.
4. Write a read converter (`String` to enum) and a write converter (enum to `String`).
5. Register both converters in `ConversionService`.
6. With Spring LDAP 3.3+, call `ConverterUtils.addDefaultConverters(...)` before adding business converters.
7. Attach `ConversionService` to `DefaultObjectDirectoryMapper`, then attach the mapper to `LdapTemplate`.
8. If using Spring Boot, try registering converters as beans and verify Boot's auto-configured mapper picks them up.
9. Create an entity with `@Id Name`, `@Attribute` `employeeStatus`, binary `jpegPhoto`, and read-only `modifyTimestamp`.
10. Use `LdapTemplate` or `LdapRepository` to create an entry and read it back; inspect both the raw LDAP value and Java enum.
11. Test an out-of-enum value `pending-review`; observe the error and compatibility policy.
12. Write converters for the `EmployeeCode` value object and verify validation.
13. Test a multi-valued attribute mapped to `Set<Name>` or an appropriate collection.
14. Test absent and empty attribute cases.
15. Write integration tests verifying schema/ACLs and round-trips against the test directory.
16. If the project still uses `ConverterManager`, prepare a migration checklist to `ConversionService` without altering data semantics.

**Completion criteria:** the learner selects the right API for their Spring LDAP version, registers bidirectional converters, proves `LdapTemplate`/repositories use the configured mapper, preserves LDAP data across round-trips, and distinguishes conversion errors from schema/ACL errors.

## 26. Summary and References

Configuring type conversion in Spring Data LDAP must follow Spring LDAP ODM's mapping layer. Repositories use Spring LDAP ODM annotations and rely on `LdapTemplate`/`ObjectDirectoryMapper` to read and write entities.

Key points to remember:

- Determine your Spring LDAP version before choosing an API.
- From 3.3+, use Spring `ConversionService` directly; legacy `ConverterManager` APIs are deprecated.
- Register converters for both read and write directions if entities need round-trips.
- Call `ConverterUtils.addDefaultConverters(...)` when creating a custom `ConversionService` to retain Spring LDAP's default converters.
- Use `@Attribute(type = BINARY)` for binary data and the exact syntax OID matching the schema.
- Control timezone/format explicitly when converting temporal data.
- Ensure repositories and `LdapTemplate` share the same configured mapper.
- Verify raw LDAP values as well as Java entities after re-reading.
- Converters do not replace validation, DN/filter escaping, schemas, or ACLs.

References:

- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): ODM configuration, converters with Spring Boot and non-Boot applications, annotations, and mapping methods.
- [Spring LDAP — DefaultObjectDirectoryMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/core/impl/DefaultObjectDirectoryMapper.html): `setConversionService` and deprecated `setConverterManager`.
- [Spring LDAP — ConverterUtils API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/convert/ConverterUtils.html): registering default converters, available since 3.3.
- [Spring LDAP — Attribute annotation API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Attribute.html): `name`, `syntax`, `type`, and `readonly`.
- [Spring LDAP — Deprecated API list](https://docs.spring.io/spring-ldap/reference/api/java/deprecated-list.html): legacy conversion APIs and replacements.
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): repositories requiring ODM annotations and `javax.naming.Name` IDs.
- [Spring LDAP 3.2 API — ConverterManager](https://docs.spring.io/spring-ldap/docs/3.2.x/api/org/springframework/ldap/odm/typeconversion/ConverterManager.html): reference for applications not yet upgraded to 3.3.
