# Checking the Server Schema Before Designing Java Classes

When building an application with **Spring Data LDAP**, we often start with a Java class such as `Person`, `Group`, or `Organization`, then use `@Entry`, `@Attribute`, and `LdapRepository` to map it to the directory. However, LDAP does not have a fixed table model like a relational database. Each server publishes its own **schema**, specifying which entries are allowed to exist, which attributes are required, what types values have, how many values are allowed, and how comparisons work.

Therefore, before designing an entity, you must **check the actual server schema**. A Java `String` field may be unsuitable if the LDAP attribute is a DN, binary data, or multivalued. A single-valued field can lose data if the schema permits multiple values. A filter that looks right may not behave as expected if the attribute's matching rule is not the comparison type the developer assumed.

This lesson progresses from exploring the Root DSE and subschema, reading `attributeType`/`objectClass` definitions, understanding syntaxes and matching rules, and comparing OpenLDAP with Active Directory, to mapping schemas to Java using **Spring LDAP ODM** and Spring Data LDAP repositories.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the role of the schema in governing LDAP entries.
- Discover naming contexts, server information, and subschemas via the **Root DSE**.
- Read `attributeTypes`, `objectClasses`, `matchingRules`, and `ldapSyntaxes` definitions.
- Distinguish `MUST`, `MAY`, `SUP`, `STRUCTURAL`, `AUXILIARY`, and `SINGLE-VALUE`.
- Cross-check syntax OIDs and equality/ordering/substring matching rules against Java types.
- Identify multivalued, DN-valued, binary, and operational attributes before writing entities.
- Understand schema differences among OpenLDAP, Active Directory, and other LDAP servers.
- Use `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient` for ODM mapping.
- Design repositories, filters, and CRUD operations grounded in the actual schema.
- Write integration tests to catch schema mismatches before deployment.

## 2. What Does an LDAP Schema Govern?

A schema is the set of definitions a directory uses to validate and interpret data. You can view the schema as the **LDAP server's data contract**.

| Component | Question it answers |
| --- | --- |
| **Attribute type** | What is the attribute's name, OID, syntax, matching rules, and can it hold multiple values? |
| **Object class** | What type of object is the entry, what attributes must it have, and what attributes may it have? |
| **Syntax** | What structure/data type does a value have: string, DN, integer, timestamp, octet, or something else? |
| **Matching rule** | How does the server compare two values: case-insensitive, case-sensitive, DN comparison, numeric, or substring? |
| **Content rule / name form** | Are there additional constraints on entry structure and naming attributes? |

Example of a user entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@example.org
mail: alice@work.example.org
```

This entry tells us several things:

- `dn` is the entry's distinguished identity in the directory tree.
- `objectClass` declares the classes the entry conforms to.
- `cn` and `sn` are required attributes under the `person` class in the standard schema.
- `mail` can hold multiple values if the attribute type definition permits it.
- `uid` is an attribute capable of holding multiple values per the standard definition; do not assume every directory stores only one `uid`.

Java entities should only be designed after verifying these assumptions against the **target server and naming context**.

## 3. Distinguishing Schema from Actual Data

Three concepts must be kept separate:

1. **Schema definition:** defines how an attribute type or object class may be used.
2. **Entry data:** the actual values currently stored in the directory.
3. **Application model:** how the application represents that data in Java.

Example:

| Layer | Example |
| --- | --- |
| Schema | `mail` is a string attribute that can hold multiple values. |
| Entry | Alice currently has two `mail` values. |
| Java | `Set<String> mailAddresses` can represent the existing values. |

The schema permitting multiple values **does not mean every entry must have multiple values**. An entry may have zero values for a `MAY` attribute, one value, or many values depending on definitions. Conversely, if a Java field is a single-valued `String` while the directory holds multiple values, the mapper may fail to represent the full data.

Nor is the schema a list of all values currently present in the directory. To know which attributes a specific entry currently has, read that entry; to know which attributes are permitted and what types they have, read the schema.

## 4. Discovering the Server via the Root DSE

The **Root DSE** is a special entry at the root of an LDAP server. It does not belong to an ordinary naming context and provides information about the server, naming contexts, supported capabilities, and sometimes the subschema location.

Commonly useful attributes:

| Root DSE Attribute | Meaning |
| --- | --- |
| `namingContexts` | Naming contexts served by the server. |
| `subschemaSubentry` | DN of the subschema entry used to discover schema definitions, if published by the server. |
| `supportedLDAPVersion` | LDAP versions supported by the server. |
| `supportedControl` | Controls supported by the server. |
| `supportedExtension` | Extended operations supported by the server. |
| `vendorName`, `vendorVersion` | Vendor/version info if published by the server. |
| `defaultNamingContext` | Attribute common on Active Directory indicating the domain's default naming context. |
| `schemaNamingContext` | Active Directory attribute pointing to the naming context holding schema objects. |
| `configurationNamingContext` | Active Directory's configuration naming context. |

Not every server provides all of these attributes. In particular, `defaultNamingContext` and `schemaNamingContext` are attributes commonly found in Active Directory, not portable aliases for `namingContexts`.

### 4.1. Reading the Root DSE with ldapsearch

Example using the OpenLDAP command-line client:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "" \
  -s base \
  "(objectClass=*)" \
  namingContexts subschemaSubentry supportedLDAPVersion \
  supportedControl supportedExtension vendorName vendorVersion
```

Explanation:

- `-x` uses simple authentication.
- `-H` specifies the LDAP endpoint; the example uses LDAPS to protect the connection.
- `-D` is the bind DN of an account authorized to read the necessary information.
- `-W` prompts interactively for the password.
- `-b "" -s base` queries the Root DSE itself.
- `(objectClass=*)` selects the Root DSE entry.
- The trailing list limits the attributes to read.

Permission to read the Root DSE and operational attributes depends on the server and policies. If anonymous read is disabled, use an account with minimal read privileges. Never put real passwords in shell history or command-line arguments.

### 4.2. Reading Active Directory Naming Contexts

Example:

```bash
ldapsearch -x \
  -H ldaps://dc.example.org:636 \
  -D "CN=Directory Reader,OU=Services,DC=example,DC=org" \
  -W \
  -b "" \
  -s base \
  "(objectClass=*)" \
  defaultNamingContext schemaNamingContext \
  configurationNamingContext subschemaSubentry
```

The result helps identify:

- The domain naming context holding users/groups.
- The schema naming context holding AD schema objects.
- The configuration naming context holding forest configuration.
- The subschema entry published by the server.

Do not hardcode these DNs in code shared across directories. Treat them as environment-specific configuration or metadata discovered during deployment.

## 5. Finding the Subschema Entry and Reading Schema Definitions

LDAP uses a **subschema subentry** to publish schema definitions governing a portion of the directory tree. RFC 4512 defines the `subschemaSubentry` attribute to point to the subschema entry controlling a modifiable entry.

Procedure:

1. Read the Root DSE to find `subschemaSubentry` if available.
2. To determine the schema for a specific entry, read that entry itself and explicitly request the `subschemaSubentry` attribute.
3. Use the discovered DN to query the subschema entry with base scope.
4. Read the required schema attributes such as `attributeTypes`, `objectClasses`, `matchingRules`, `matchingRuleUse`, and `ldapSyntaxes` if published by the server.

Do not assume every server uses the DN `cn=Subschema` or allows every client to read all definitions. **Use the DN published by the server** instead of guessing.

### 5.1. Reading an Entry's Subschema

Example:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=alice,ou=people,dc=example,dc=org" \
  -s base \
  "(objectClass=*)" \
  subschemaSubentry objectClass uid cn sn mail
```

If the result reports:

```text
subschemaSubentry: cn=Subschema
```

you can then read that entry:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "cn=Subschema" \
  -s base \
  "(objectClass=subschema)" \
  attributeTypes objectClasses matchingRules matchingRuleUse ldapSyntaxes
```

`cn=Subschema` here is only an **example of a discovered value**, not a mandatory standard DN for every LDAP server.

Per RFC 4512, clients read subschema entry attributes via a base-object search with filter `(objectClass=subschema)`. Some servers/proxies have custom representations or access rules; if expected attributes are missing, check vendor documentation and the relevant schema naming context.

### 5.2. Schema Attributes to Read

| Attribute on subschema entry | Contents |
| --- | --- |
| `attributeTypes` | Attribute type definitions. |
| `objectClasses` | Object class definitions. |
| `matchingRules` | Matching rule definitions. |
| `matchingRuleUse` | Shows which attribute types a matching rule can apply to. |
| `ldapSyntaxes` | Descriptions of syntaxes published by the server. |
| `dITContentRules` | Additional DIT content constraints per schema. |
| `nameForms`, `dITStructureRules` | Rules for naming and directory tree structure, if supported by server. |

These schema attributes are typically operational attributes; when using `ldapsearch`, request their names explicitly. Do not assume a default search returns them like ordinary user attributes.

## 6. Analyzing an Attribute Type Definition

An attribute type definition can look like:

```text
attributeTypes: (
  2.16.840.1.113730.3.1.3
  NAME 'employeeNumber'
  DESC 'Numerical identifier assigned to an employee'
  EQUALITY caseIgnoreMatch
  SUBSTR caseIgnoreSubstringsMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE
)
```

This is an example illustrating schema structure. Real definitions must come from the target server; never copy example OIDs or attributes into a production schema without verifying their provenance.

Important components:

| Component | Meaning |
| --- | --- |
| OID | Unique numeric identifier of the attribute type. |
| `NAME` | Descriptor used in LDAP filters/entries, e.g., `employeeNumber`. |
| `DESC` | Description for administrators and developers. |
| `SUP` | Parent attribute type from which this attribute inherits. |
| `EQUALITY` | Matching rule used for equality comparison. |
| `ORDERING` | Matching rule used for ordering comparison. |
| `SUBSTR` | Matching rule used for substring filters. |
| `SYNTAX` | Syntax OID specifying data format. |
| `SINGLE-VALUE` | Attribute type may hold at most one value per entry. |
| `NO-USER-MODIFICATION` | Prevents ordinary users from modifying the value. |
| `USAGE` | Usage classification, e.g., `userApplications` or `directoryOperation`. |

### 6.1. OIDs and Attribute Names

The name `employeeNumber` makes code readable, while the OID is the technical identifier. An attribute can have multiple descriptors/aliases referencing the same OID.

When designing in Java:

- Use the actual attribute name accepted by the server in `@Attribute(name = "...")`.
- Do not assume an alias works on every server or in every API.
- When comparing schemas across environments, compare OIDs and key properties, not just display names.
- For custom attributes, the organization needs a properly allocated OID arc (often based on a Private Enterprise Number); never invent an arbitrary OID that could collide with another organization.

### 6.2. `SUP` and Attribute Inheritance

An attribute type can inherit from another attribute type. When reading the schema, inspect parent definitions too:

```text
customEmployeeCode
    SUP employeeNumber
        SUP name
```

Properties such as syntax and matching rules can be inherited according to schema rules. Never read only the immediate definition line and conclude an attribute lacks a syntax or equality rule.

## 7. Syntax and Matching Rules Are Not the Same

**Syntax** defines what data format a value has. **Matching rules** define how the server compares values. The two concepts are related but not interchangeable.

Examples:

| Syntax / example | OID | Java type typically considered | Notes |
| --- | --- | --- | --- |
| Directory String | `1.3.6.1.4.1.1466.115.121.1.15` | `String` | Unicode string; matching rule decides case/whitespace handling. |
| Distinguished Name (DN) | `1.3.6.1.4.1.1466.115.121.1.12` | `Name` | Parse DN structurally; do not handle as an arbitrary string. |
| Integer | `1.3.6.1.4.1.1466.115.121.1.27` | `Integer`/`Long` | Check value range and converters. |
| Generalized Time | `1.3.6.1.4.1.1466.115.121.1.24` | `String` or temporal type with converter | Must handle timezones and precision. |
| Octet String | `1.3.6.1.4.1.1466.115.121.1.40` | `byte[]` | Binary data; should not be arbitrarily converted to strings. |
| JPEG | `1.3.6.1.4.1.1466.115.121.1.28` | `byte[]` | Image example; enforce size limits and read permissions. |

### 7.1. Matching Rules Affect Queries

A string attribute may use:

- `caseIgnoreMatch`: case-insensitive comparison per normalization rules.
- `caseExactMatch`: case-sensitive comparison.
- `caseIgnoreSubstringsMatch`: case-insensitive substring comparison.
- `caseExactSubstringsMatch`: case-sensitive substring comparison.
- `distinguishedNameMatch`: DN comparison by DN structure, not just plain text.
- `integerMatch`: integer comparison per the corresponding syntax/matching rule.

For example, if `uid` uses `caseIgnoreMatch`, the filter:

```ldap
(uid=ALICE)
```

can match the value `alice` per the matching rule. Still, never write Java code assuming every string attribute is case-insensitive. Check the schema for each attribute.

### 7.2. Matching Rules Affect Both Filters and Updates

Matching rules are used in search/compare operations and can affect how the server identifies two values as equivalent when adding or deleting values. For instance, an attribute with a case-insensitive equality rule may treat `Alice` and `alice` as the same value.

Consequently, a Java `Set<String>` using case-sensitive string comparison by default can diverge from LDAP server semantics. If business logic needs exact duplicate detection, establish matching rules and normalization rules at the application layer.

## 8. Analyzing an Object Class

An object class defines an entry type and the set of required/allowed attributes. Example:

```text
objectClasses: (
  2.16.840.1.113730.3.2.2
  NAME 'inetOrgPerson'
  SUP organizationalPerson
  STRUCTURAL
  MAY ( audio $ businessCategory $ displayName $
        employeeNumber $ employeeType $ givenName $
        mail $ manager $ mobile $ uid )
)
```

This is an illustrative structure; exact attribute lists must be checked against the server schema and deployed RFC/extension version.

Components:

| Component | Meaning |
| --- | --- |
| OID | Unique numeric identifier of the object class. |
| `NAME` | Class name, e.g., `inetOrgPerson`. |
| `SUP` | Superclass from which the class inherits. |
| `ABSTRACT` | Abstract class, typically used as a parent class. |
| `STRUCTURAL` | Structural class defining the entry type in the directory tree. |
| `AUXILIARY` | Class adding attributes to an entry that has an appropriate structural class. |
| `MUST` | Attributes required to be present by the class. |
| `MAY` | Attributes allowed but not required. |

### 8.1. `MUST` Does Not Imply Single-Valued

If an object class declares:

```text
MUST ( cn $ sn )
MAY ( mail $ telephoneNumber )
```

then the entry must have `cn` and `sn`. `mail` and `telephoneNumber` are allowed but not required.

**`MUST` does not mean the attribute can only have one value.** Cardinality is determined by the attribute type definition. A required attribute can still be multivalued if its attribute type lacks `SINGLE-VALUE`.

### 8.2. Object Class Inheritance

`inetOrgPerson` inherits from `organizationalPerson`, which inherits from `person`, and `person` inherits from `top`. Therefore, required attributes can come from superclasses:

```text
top (ABSTRACT)
  └── person (STRUCTURAL; MUST cn, sn)
       └── organizationalPerson (STRUCTURAL)
            └── inetOrgPerson (STRUCTURAL)
```

When checking the schema, read the entire `SUP` chain to determine **effective MUST/MAY**, not just the final class line.

### 8.3. Structural and Auxiliary Classes

- **Structural class** describes the primary entry type, such as a person or organizational unit.
- **Auxiliary class** adds optional attributes to an entry that already has a structural class.
- **Abstract class** serves as a parent class and is not used standalone to create a concrete entry.

An entry cannot arbitrarily combine incompatible structural classes. Structural and inheritance rules must be accepted by the server. When you need to extend a user entry with custom attributes, an auxiliary object class is usually better than inventing an unrelated second structural class.

## 9. Standard Schema Examples and Consequences for Java Design

### 9.1. `person` and `inetOrgPerson`

RFC 4519 defines `person` as a structural class with required `cn` and `sn`; `organizationalPerson` adds organizational details. RFC 2798 defines `inetOrgPerson` extending `organizationalPerson` with additional user attributes such as `givenName`, `mail`, `uid`, and `employeeNumber` depending on schema.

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
givenName: Alice
mail: alice@example.org
```

Java ODM:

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
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private Set<String> mailAddresses;

    protected Person() { }
}
```

`mailAddresses` is a `Set<String>` because the attribute can be multivalued; `uid` in standard schemas can also be multivalued, so the `String uid` field in this example is appropriate only if **the organization's specific schema/profile guarantees a single uid**. If the directory permits multiple uid values, map a collection or enforce an invariant at the business layer.

### 9.2. `groupOfNames` and `groupOfUniqueNames`

Two common group classes:

| Object class | Key attributes | Meaning |
| --- | --- | --- |
| `groupOfNames` | `cn`, `member` | `cn` and at least one `member` are required per standard schema. |
| `groupOfUniqueNames` | `cn`, `uniqueMember` | `cn` and at least one `uniqueMember` are required per standard schema. |

`member` holds member DNs and is multivalued. `uniqueMember` uses the Name and Optional UID syntax and a distinct matching rule.

LDIF:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org
```

Java:

```java
package com.example.directory;

import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "member")
    private Set<Name> members;

    protected DirectoryGroup() { }
}
```

`Set<Name>` accurately represents `member` as a multivalued DN attribute. Avoid `Set<String>` when the application needs structural DN manipulation/comparison and Spring LDAP ODM supports `Name` mapping.

## 10. Cardinality: Single-Valued or Multivalued?

One of the most common mistakes is inferring cardinality from sample data:

```ldif
uid: alice
mail: alice@example.org
```

The fact that Alice's entry currently has one `uid` and one `mail` value **does not prove** the schema limits each attribute to a single value.

Look for `SINGLE-VALUE` in the attribute type definition:

```text
attributeTypes: (
  1.2.3.4.5
  NAME 'employeeNumber'
  EQUALITY caseIgnoreMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE
)
```

If `SINGLE-VALUE` is present, an entry can have at most one value for that attribute. If absent, the attribute type can be multivalued; still check the specific server schema and any additional rules.

### 10.1. Choosing Java Types

| LDAP Schema | Typically Suitable Java Type | Notes |
| --- | --- | --- |
| Directory String, single-valued per profile | `String` | Verify whether truly `SINGLE-VALUE` or an application invariant. |
| Directory String, multivalued | `Set<String>` or `List<String>` | LDAP does not guarantee value order; Set usually reflects semantics better. |
| DN, single-valued | `Name` | Use `LdapName`/`Name` for structured DN handling. |
| DN, multivalued | `Set<Name>` | E.g., group `member`. |
| Binary, single-valued | `byte[]` | May need size limits. |
| Binary, multivalued | Collection of `byte[]` or an appropriate wrapper | Verify the mapper/provider supports the chosen type. |
| Operational/read-only attribute | Appropriate type + readonly mapping | Do not write back server-managed attributes. |

If a business API requires ordering, define explicit ordering at the application layer after reading; do not rely on the return order of multivalued attributes.

## 11. Operational Attributes and Access Permissions

Not every attribute appearing on an entry is a client-writable application attribute. Some attributes are generated and managed by the directory:

- `createTimestamp`
- `modifyTimestamp`
- `creatorsName`
- `modifiersName`
- `entryUUID` (common on OpenLDAP and other servers)
- `entryCSN` (implementation-specific)
- Other server-dependent operational attributes.

In the schema, these attributes may be marked `NO-USER-MODIFICATION` and `USAGE directoryOperation`. Clients may need to request them explicitly during search and should not include them in update payloads.

Spring LDAP ODM supports `@Attribute(readonly = true)`:

```java
@Attribute(name = "createTimestamp", readonly = true)
private String createdAt;

@Attribute(name = "modifyTimestamp", readonly = true)
private String modifiedAt;
```

Generalized Time formatting may require a converter if the Java model uses `Instant` or another temporal type. Using `String` in the example avoids assuming a provider's formatting/precision; verify the syntax and converter before switching types.

**Read permissions and schema are two different concerns:** the schema says how an attribute exists and is permitted structurally; ACLs determine whether the current account may read or modify it.

## 12. Comparing Schemas Between OpenLDAP and Active Directory

Do not assume every LDAP server shares the same default schema, schema storage mechanism, or naming contexts.

| Topic | OpenLDAP | Active Directory Domain Services |
| --- | --- | --- |
| Root DSE | Has naming contexts and server info per configuration. | Has attributes such as `defaultNamingContext`, `schemaNamingContext`, and `configurationNamingContext`. |
| Schema discovery | Typically reads the subschema entry, e.g., a server-published DN like `cn=Subschema`. | Root DSE points to subSchema; schema is also represented by `classSchema` and `attributeSchema` objects in the schema naming context. |
| Schema deployment | Can use schema files or config database depending on setup. | Schema is managed in the AD schema partition; changes require AD administrative privileges and workflows. |
| Attribute/class extensions | Typically adds definitions via schema configuration. | Adds schema objects via AD mechanisms; attributes/classes carry AD-specific metadata. |
| Specific attributes | May have `entryUUID`, `entryCSN`, and custom schemas/modules. | Has `objectGUID`, `objectSid`, `sAMAccountName`, `userPrincipalName`, `userAccountControl`, and AD-specific attributes. |

### 12.1. OpenLDAP

OpenLDAP can load common schemas such as:

```text
core
cosine
inetorgperson
nis
```

File names and loading mechanisms depend on the deployment:

- With legacy file-based configuration, schemas may be declared via `include` directives.
- With dynamic `cn=config`, schemas are managed as entries inside the configuration DIT.
- Enabling schema checking and overlays/modules can affect actual runtime rules.

Do not assume schema file names on servers are identical across distributions. Inspect the subschema published by the running server rather than merely reading a local config file the application cannot access.

### 12.2. Active Directory

Active Directory has a dedicated naming context for its schema, typically published in `schemaNamingContext`. The schema is represented by objects of type:

- `classSchema`: object class definitions.
- `attributeSchema`: attribute type definitions.

Common AD attributes when reading schema objects:

| Attribute | Purpose |
| --- | --- |
| `lDAPDisplayName` | LDAP name used in queries. |
| `governsID` | OID of the class schema. |
| `attributeID` | OID of the attribute schema. |
| `subClassOf` | Parent class. |
| `attributeSyntax`, `oMSyntax` | Syntax description under the AD model. |
| `isSingleValued` | Indicates whether the attribute is single-valued. |
| `mustContain`, `mayContain` | Required/allowed attributes on the class. |
| `systemMustContain`, `systemMayContain` | System-level required/allowed attributes. |

Active Directory does not present schema objects in the exact same manner an OpenLDAP subschema entry is usually read. Although a subSchema entry and `attributeTypes`/`objectClasses` attributes exist, the AD schema is also managed via dedicated schema objects. When building applications running on AD, consult AD schema documentation and the exact domain/forest functional level.

### 12.3. Do Not Apply OpenLDAP Assumptions to Active Directory

Common differences you will encounter:

- Logins typically use `sAMAccountName` or `userPrincipalName` instead of `uid`.
- Passwords may be managed via `unicodePwd` and AD policies; do not read or write them as plain strings.
- Group membership typically uses `member` and the `memberOf` backlink, with specific semantics for primary groups.
- `objectGUID` and `objectSid` are key identifiers, unlike DN or `uid`.
- Attributes can have individual read/write permissions and rules governed by security descriptors.

An entity built for OpenLDAP should never be assumed compatible with AD simply by changing the URL and base DN.

## 13. Mapping Schema to Spring LDAP ODM

Spring LDAP provides **Object-Directory Mapping (ODM)** with these annotations:

| Annotation | Role |
| --- | --- |
| `@Entry` | Declares the object classes represented by the Java class and optionally specifies the base DN. |
| `@Id` | Maps the entry's DN; field must be `Name` or a subclass. |
| `@Attribute` | Maps a Java field to an LDAP attribute; can specify name, syntax, binary/string type, and readonly. |
| `@DnAttribute` | Extracts a component from the DN into a String field. |
| `@Transient` | Excludes a field from mapping to an LDAP attribute. |

### 13.1. `@Entry` Must Match Actual objectClass Values

Suppose a user entry contains:

```ldif
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
```

ODM entity:

```java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class Person {
    @Id
    private Name dn;
}
```

Per ODM rules, object classes declared on the entry should be reflected in `@Entry` so the entity is matched appropriately. To map fields belonging to `inetOrgPerson`, you must declare that class and its required superclass chain matching the real entry.

When creating an entry with ODM, Spring LDAP uses the object classes declared in `@Entry`. Therefore, never omit superclasses or required classes expected by the directory.

### 13.2. `@Attribute`: Name and Syntax

Example:

```java
@Attribute(name = "mail")
private Set<String> mailAddresses;

@Attribute(
    name = "manager",
    syntax = "1.3.6.1.4.1.1466.115.121.1.12"
)
private Name managerDn;
```

`name` maps the field to the exact LDAP attribute name. `syntax` helps Spring LDAP's converters pick the right conversion, especially when the Java type depends on syntax. Do not guess syntax OIDs; obtain them from the schema.

### 13.3. Binary Attributes

For example, `jpegPhoto` can be mapped to `byte[]`:

```java
@Attribute(
    name = "jpegPhoto",
    type = Attribute.Type.BINARY,
    syntax = "1.3.6.1.4.1.1466.115.121.1.28"
)
private byte[] photo;
```

`Attribute.Type.BINARY` instructs the JNDI provider to return the data as `byte[]`. If the schema or provider treats the attribute as a string, binary mapping may behave incorrectly. Verify both the syntax and how the provider returns values.

### 13.4. Read-Only Operational Attributes

```java
@Attribute(name = "createTimestamp", readonly = true)
private String createdAt;
```

`readonly = true` allows reading the field without persisting it back to the directory when updating the entity. This is useful for server-managed attributes that clients are not allowed to modify.

### 13.5. `@DnAttribute` and `@Transient`

DN:

```text
uid=alice,ou=people,dc=example,dc=org
```

Field derived from the RDN component:

```java
@DnAttribute(value = "uid")
@Transient
private String uidFromDn;
```

`@DnAttribute` extracts the `uid` value from the DN. By default, a field can also be mapped as an LDAP attribute; if you only want to read it from the DN without persisting it as a separate attribute, add `@Transient`.

If one field needs to represent both the `uid` attribute value and the `uid` RDN component, you can combine `@Attribute` with `@DnAttribute` appropriately. Only use `@DnAttribute` on `String` fields; never use it to map the full DN.

## 14. Complete Entity Example Grounded in the Schema

Assume the server confirms:

- `inetOrgPerson` is the structural class in the `organizationalPerson`/`person`/`top` inheritance chain.
- `cn` and `sn` are required attributes per superclasses.
- `mail` can be multivalued.
- `manager` has DN syntax.
- `jpegPhoto` is binary data and readable.
- `createTimestamp` is operational/read-only.

Entity:

```java
package com.example.directory;

import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Attribute.Type;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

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

    @DnAttribute(value = "uid")
    @Transient
    private String uidFromDn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private Set<String> mailAddresses;

    @Attribute(
        name = "manager",
        syntax = "1.3.6.1.4.1.1466.115.121.1.12"
    )
    private Name managerDn;

    @Attribute(
        name = "jpegPhoto",
        type = Type.BINARY,
        syntax = "1.3.6.1.4.1.1466.115.121.1.28"
    )
    private byte[] photo;

    @Attribute(name = "createTimestamp", readonly = true)
    private String createdAt;

    protected Person() { }

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
    public String getGivenName() { return givenName; }
    public Set<String> getMailAddresses() { return mailAddresses; }
    public Name getManagerDn() { return managerDn; }
    public byte[] getPhoto() { return photo; }
    public String getCreatedAt() { return createdAt; }
}
```

**Important note:** `uid` is a `String` field only when the environment guarantees a single uid per entry. Standard schemas can allow multiple `uid` values. If no such invariant is confirmed, change the field to a collection and test mapping. This entity is only an example for an inspected directory profile, not a universal model for every server.

## 15. Using the Entity with Repository and LdapTemplate

Repository:

```java
package com.example.directory;

import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    Optional<Person> findByUid(String uid);
    List<Person> findBySurname(String surname);
}
```

`LdapRepository` uses the ODM entity to query and manipulate entries. When using repositories, the schema still determines whether object classes and attributes are valid; repositories do not create a new schema on the server.

With `LdapTemplate`:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Person> findPeople() {
        return ldapTemplate.findAll(Person.class);
    }

    public Person findByDn(javax.naming.Name dn) {
        return ldapTemplate.findByDn(dn, Person.class);
    }
}
```

`LdapTemplate`'s ODM methods rely on annotations and converters to map entries. If the actual schema diverges from annotations, errors can occur when reading, creating, or updating entities. Never assume compilation success means the mapping is valid.

## 16. Checking the Schema Before Creating or Updating Entries

A successful read query does not prove a write operation will succeed. When adding or modifying an entry, the server also checks:

- All `MUST` attributes are present.
- Attribute types exist and are permitted by the object classes.
- Each value's syntax is valid.
- Single-valued attributes do not receive multiple values.
- The structural object class and inheritance chain are compatible.
- The naming attribute is present and its value matches the DN's RDN.
- ACLs allow the bind account to perform the operation.

### 16.1. Error Example: Missing MUST

Entry missing `sn`:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
```

With the standard `person` schema requiring `cn` and `sn`, the server may reject the entry due to an object class violation.

### 16.2. Error Example: SINGLE-VALUE

If `employeeNumber` is defined as `SINGLE-VALUE`, the following request is invalid:

```ldif
employeeNumber: E-100
employeeNumber: E-101
```

A Java `List<String>` field will not make the server accept multiple values if the schema forbids it.

### 16.3. Error Example: Naming Attribute Mismatch

DN:

```text
uid=alice,ou=people,dc=example,dc=org
```

Yet the entry contains:

```ldif
uid: bob
```

Some servers check naming attribute/value consistency and reject the operation because the RDN requires `uid=alice` while the entry holds `uid=bob`. This is a separate check from merely having all MUST attributes.

## 17. Schema Migration and Managing Environment Differences

A schema change is a data contract change between applications and the directory. Manage it like a migration:

1. **Read the current schema** across all relevant environments.
2. Specify new attributes/object classes with clear OIDs, syntaxes, matching rules, and cardinality.
3. Evaluate backward compatibility: can older application versions ignore the new attribute?
4. Deploy the schema to the directory following vendor administrative procedures.
5. Verify permissions, replication, and schema readability across nodes serving the application.
6. Run add/modify/search integration tests against the new schema.
7. Deploy application versions using the new fields.
8. Only enforce the new data as required after all writers/consumers are compatible.

### 17.1. Do Not Alter Production Schema from the Application

A typical Spring Data LDAP application should **consume the schema**, not modify the server schema in request flows. Schemas usually require directory admin privileges, valid OIDs, approval workflows, and synchronization across replicas.

With OpenLDAP, schema deployment depends on configuration files or `cn=config`. With AD, schema changes belong to forest/schema master administration workflows. Never treat an OpenLDAP schema script as directly applicable to AD.

### 17.2. Avoiding Drift Between Dev, Test, and Production

If a test directory has a broader schema than production, tests may pass while the application fails upon deployment. You should:

- Keep the test schema aligned with the expected production version.
- Verify critical schema versions/OIDs in integration test pipelines.
- Never use custom attributes that exist in only one environment without a migration.
- Record the server vendor/version and naming context when saving schema inspection results.
- If targeting multiple directory vendors, use separate profiles/entity mappings when semantics genuinely differ rather than forcing a single shared entity.

## 18. Schema-First Testing

Maintain an integration test covering both reads and writes against a test directory whose schema closely matches production.

### 18.1. Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Read Root DSE | Retrieves accurate naming contexts and schema entry if published by server. |
| Read subschema | Retrieves required attribute type/object class definitions. |
| Read user entry | ODM maps DN and attributes with proper types. |
| Multivalued attribute | Java collection receives all values without data loss. |
| DN attribute | Maps validly to `Name` and compares properly. |
| Binary attribute | `byte[]` receives intact data without being decoded as text. |
| Operational attribute | Readable if ACLs permit and never written back. |
| Missing MUST | Server rejects entry; application handles error appropriately. |
| Unknown attribute | Server rejects or handles per policy; never assume custom attrs exist automatically. |
| `SINGLE-VALUE` violation | Server rejects multiple values. |
| Wrong syntax | Server rejects values violating syntax. |
| Naming mismatch | Server validates DN/RDN against naming attribute value. |
| Matching rule | Equality/substring filters follow server semantics. |
| ACLs | Test account has only necessary permissions; permission errors are not mistaken for schema errors. |

### 18.2. JUnit 5 Mapping Verification Example

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("integration-test")
class PersonSchemaMappingIT {
    @Autowired PersonRepository repository;

    @Test
    void mapsEntryAccordingToDirectorySchema() throws Exception {
        Person person = repository.findByUid("alice")
                .orElseThrow();

        assertNotNull(person.getDn());
        assertEquals("Alice Nguyen", person.getCommonName());
        assertEquals("Nguyen", person.getSurname());
        assertEquals(
                Set.of("alice@example.org", "alice@work.example.org"),
                person.getMailAddresses());
    }
}
```

This is an illustrative example; the repository must declare `findByUid` and fixtures must have matching values. If the method returns `Optional<Person>`, the signature must match a return type supported by Spring Data LDAP in your project's version. Tests must run against the prepared test naming context and schema.

### 18.3. Testing Schema-Rejected Write Operations

Create a test entry missing a required attribute or supplying two values for a single-valued attribute, invoke `ldapTemplate.create(...)`/`update(...)`, and verify that Spring LDAP translates the directory error into an appropriate exception. Do not assert a single vendor-specific code across differing servers/providers without normalizing the contract; you may observe LDAP result codes such as `objectClassViolation (65)`, `constraintViolation (19)`, or `invalidAttributeSyntax (21)` depending on the case.

Never run these negative write tests on production. Use a dedicated suffix/OU in a test directory and clean up fixtures afterward.

## 19. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `objectClassViolation (65)` | Missing MUST, incompatible object classes, or missing valid structural class. | Read `objectClasses` and `SUP` chain; check effective MUST/MAY. |
| `undefinedAttributeType (17)` | Attribute does not exist in schema or misspelled name. | Read `attributeTypes`/schema objects and verify descriptor/OID. |
| `invalidAttributeSyntax (21)` | Value does not fit syntax. | Check syntax OID and Java converter/format. |
| `constraintViolation (19)` | Violated `SINGLE-VALUE` or another constraint. | Check cardinality and content rules. |
| `namingViolation (64)` | RDN inconsistent with naming attribute or violates DN rules. | Cross-check DN, RDN value, and naming attribute. |
| ODM fails to map field | Wrong attribute name, syntax, binary/string type, or converter. | Check `@Attribute`, `Attribute.Type`, syntax OID, and converters. |
| ODM does not recognize entry | `@Entry.objectClasses` does not cover actual objectClasses or wrong base. | Compare all entry objectClasses and base DN. |
| Java field receives only one value | Single-valued model while schema/entry is multivalued. | Use an appropriate collection and test with full data. |
| DN treated as String | Missing `Name` type/converter. | Map DN-valued attributes to `Name` where appropriate. |
| Corrupted image/certificate data | JNDI/provider returns binary while mapping defaults to String. | Use `Attribute.Type.BINARY` and verify syntax. |
| Unable to read operational attribute | Not explicitly requested or missing ACL. | Request the attribute explicitly and check read permissions. |
| Tests pass but production fails | Differing schemas, versions, or server vendors. | Align test schema with production and run integration tests on the target server type. |

## 20. Practice Exercises

**Exercise 1.** An entry has `mail: alice@example.org` and `mail: alice@work.example.org`. Based solely on this data, can you conclude the `mail` schema is multivalued?

**Answer:** You can confirm the entry currently holds multiple values, but to confirm the schema contract you must read the attribute type definition. A schema may allow multiple values; a single entry does not represent every server constraint.

**Exercise 2.** `person` requires `cn` and `sn`. If a Java class has those two fields, is the entry guaranteed to be valid?

**Answer:** Not yet. You must still verify the object class chain, inherited required attributes, naming attributes, syntax, ACLs, and other server constraints.

**Exercise 3.** An attribute has `SINGLE-VALUE`, while the Java field is `List<String>`. Does the Java collection make the directory accept multiple values?

**Answer:** No. The server schema still restricts it to one value; Java types cannot relax directory constraints.

**Exercise 4.** Why should `member` of `groupOfNames` not be mapped to `String`?

**Answer:** `member` holds member DNs and is typically multivalued. Using `Set<Name>` properly models DN structure and multiple members.

**Exercise 5.** Does `@DnAttribute(value="uid")` replace `@Attribute(name="uid")`?

**Answer:** Not entirely. `@DnAttribute` extracts the RDN component from the DN; it does not automatically treat the field identically to an independent LDAP attribute. If you do not want the field persisted as an attribute, use `@Transient`; if both meanings are needed, declare the appropriate mapping.

**Exercise 6.** A JPEG photo field is mapped to `String`, yet the directory returns octets. What must be checked?

**Answer:** Check the syntax OID and the type returned by the JNDI provider; use `byte[]` with `@Attribute(type = Attribute.Type.BINARY)` when appropriate.

**Exercise 7.** AD's Root DSE returns `schemaNamingContext`. Can that DN be used just like OpenLDAP's `cn=Subschema`?

**Answer:** No. AD represents schemas via `classSchema`/`attributeSchema` objects in the schema naming context and has its own subSchema object. Follow the AD mechanism.

**Exercise 8.** Can `@Entry(objectClasses={"person","top"})` map an `inetOrgPerson` entry if the entity wants to use a `mail` field?

**Answer:** Do not assume so. ODM expects the relevant object classes present on the entry to be declared; to map attributes belonging to `inetOrgPerson`, declare that class along with the appropriate inheritance chain classes.

## 21. Pre-Design Checklist for Java Entities

- [ ] Identify the exact directory vendor/version and naming contexts.
- [ ] Read the Root DSE and identify `subschemaSubentry`/schema naming context if published.
- [ ] Read the attribute type and object class definitions you plan to use.
- [ ] Follow the full `SUP` chain to identify inherited attributes.
- [ ] Verify `MUST`/`MAY`, structural/auxiliary kind, and `SINGLE-VALUE`.
- [ ] Verify syntax OIDs and equality/ordering/substring matching rules.
- [ ] Classify string, DN, binary, multivalued, and operational attributes.
- [ ] Cross-check read/write ACLs for the application account.
- [ ] Choose matching Java types: `String`, collections, `Name`, `byte[]`, or converter-backed types.
- [ ] Declare `@Entry` with object classes matching actual entries.
- [ ] Use `@Attribute`/`@DnAttribute`/`@Transient` for their intended roles.
- [ ] Run integration tests on a server/schema equivalent to production before deployment.

## 22. Takeaways

- **The schema is the LDAP server's data contract**; read it before designing Java entities.
- The Root DSE provides naming contexts and may point to the subschema; use the DN published by the server instead of guessing `cn=Subschema`.
- `attributeType` governs syntax, matching rules, and cardinality; `objectClass` governs MUST/MAY and entry structure.
- `MUST` does not mean single-valued. Only `SINGLE-VALUE` limits an attribute to at most one value.
- Syntax and matching rules differ: syntax describes data format, while matching rules describe comparison semantics.
- `member` is DN-valued and multivalued; `uid` can also be multivalued under standard schemas. Never pick a Java scalar merely because a fixture currently has one value.
- Spring LDAP ODM uses `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`; mappings must match real objectClasses, syntaxes, and data types.
- OpenLDAP and Active Directory manage schemas differently; never assume one vendor's schema applies to another.
- Test both reads and writes against a test directory with a production-equivalent schema to catch MUST, syntax, cardinality, naming, and ACL errors.

## References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): attribute types, object classes, subschema subentries, and schema models.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html): syntax OIDs and matching rules.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html): common attributes/object classes such as `person`, `organizationalPerson`, `groupOfNames`, `member`, and `uid`.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798.html): `inetOrgPerson` schema and entry examples.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/3.3/odm.html): ODM annotations, conversion, and DN/attribute mapping.
- [Spring LDAP API — Attribute](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Attribute.html): `name`, `syntax`, `readonly`, and binary/string type.
- [OpenLDAP Administrator's Guide — Schema](https://www.openldap.org/doc/admin26/schema.html): defining and managing schemas in OpenLDAP.
- [Microsoft Learn — Active Directory Schema](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/5859bab0-f545-4db6-80c6-9798b484b3d8): schema objects and extending the AD schema.
- [Microsoft Learn — RootDSE](https://learn.microsoft.com/en-us/windows/win32/adschema/rootdse): Active Directory Root DSE attributes.
