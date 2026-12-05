# Aligning LDAP Schema with the Java Model

In the **Attributes and Schema** chapter of the **SPRING_LDAP** module, learners need to translate LDAP directory *entries* into Java classes, DTOs, and operations while respecting server rules. This task goes beyond renaming `cn` to `commonName` or turning `mail` into a `String`: **the LDAP schema determines which entries are valid, which attributes are allowed, and how values are interpreted**. The Java model must reflect those constraints without losing data on reads or writes.

Spring LDAP offers several ways to interact with a directory: `LdapTemplate` for direct entry access and attribute modification, `LdapClient` with a fluent API in supported versions, and ODM (*Object-Directory Mapping*) with `@Entry`, `@Id`, and `@Attribute`. All three go through `ContextSource` to the LDAP server; the server remains the authority enforcing schema and access permissions.

**Learning Outcomes**

After this lesson, you will be able to:

1. Inspect an entry and identify the schema rules affecting the Java model.
2. Distinguish `objectClass`, `MUST`/`MAY`, `SINGLE-VALUE`, syntax, and matching rules.
3. Choose appropriate Java types for DNs, optional attributes, single/multi-valued fields, and binary data.
4. Map entries using `AttributesMapper` and understand the role of Spring LDAP ODM.
5. Design add, replace, and remove value operations safely with respect to schema and concurrency.
6. Build a test suite that verifies both Java data mapping and LDAP server validity.

## 1. Why Align the Two Models?

LDAP and Java describe data in two different ways:

| Perspective | LDAP Directory | Java Application |
| --- | --- | --- |
| Object | Entry identified by a Distinguished Name (DN) | Instance of a class, record, or DTO |
| Entry type | One or more `objectClass` values per schema | A Java class, interface, or hierarchy designed by the app |
| Data fields | Attribute types and values | Fields, properties, or record components |
| Required/optional | `MUST`/`MAY` rules of object classes | Validation, constructors, nullability, business rules |
| Single/multiple values | `SINGLE-VALUE` flag on attribute type | `String`, `List<String>`, `Set<String>`, or equivalent type |
| Value syntax | LDAP syntax, matching rules | `String`, `byte[]`, `Name`, domain types, converters |
| Identity/location | Entry DN and RDN | `dn` field, application key, stable ID if available |
| Relationships | DN references in `member`, `manager`, etc. | Reference names, IDs, or intentionally loaded associations |
| Changes | LDAP Add/Modify/Modify DN/Delete | Create/update/delete, mappers, and business services |

**There is no default one-to-one equivalence.** One Java class does not necessarily correspond to a single LDAP object class; an entry can carry a structural class, its ancestor classes, and auxiliary classes. Conversely, an object class does not automatically generate full validation, relationships, or strong typing in Java.

For example, an HR application often wants an `Employee` to have one primary email, yet the LDAP `mail` attribute may permit multiple values. Simply declaring:

```java
class Employee {
    String email;
}
```

means the application has **introduced its own rule**: picking only one email address. That rule does not necessarily reflect all values stored in the directory; if written back carelessly, the remaining emails could be lost.

## 2. Sample Entry and Related Rules

Assume the directory has branch `dc=example,dc=org` and an employee entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
cn: Lan Nguyen
sn: Nguyen
employeeNumber: E-1042
mail: lan@example.org
mail: lan.nguyen@example.org
telephoneNumber: +84 24 3555 0101
telephoneNumber: +84 28 5555 0102
```

`cn`, `mail`, and `telephoneNumber` can each hold more than one value in standard schemas. `employeeNumber` is a familiar example of an attribute with `SINGLE-VALUE` in the `inetOrgPerson` schema. Exact rules must still be verified on the target directory due to possible custom schemas or additional policies.

This entry raises several questions during Java design:

- Must the `Employee` class inherit four Java classes corresponding to the four `objectClass` values?
- Should `cn` be a `String` or a `List<String>`?
- Is `employeeNumber` required to exist, and how many values may it have?
- If `telephoneNumber` is absent, should the model receive `null` or an empty list?
- Is `uid` an immutable ID, or can the DN change when moving between OUs?
- Does the application have write permission for every attribute it can read?

To answer these, inspect the schema rather than just looking at one LDIF snapshot.

## 3. `objectClass` Does Not Map Directly to Java Inheritance

Every LDAP entry has an `objectClass` attribute, usually holding multiple values. Object classes form inheritance relationships declared via `SUP` in the schema.

In the common `inetOrgPerson` example:

```text
top
 └── person
      └── organizationalPerson
           └── inetOrgPerson
```

An entry belonging to `inetOrgPerson` also satisfies its relevant ancestor classes. Each object class can contribute rules about required and permitted attributes. Beyond classes in that chain, an entry can carry **auxiliary object classes** if permitted by the schema and server.

| Object Class Kind | Main Role | Java Mapping Relationship |
| --- | --- | --- |
| `STRUCTURAL` | Defines the structural type of the entry in the directory. | Usually guides the choice of representative Java domain type. |
| `ABSTRACT` | Provides shared base rules, such as `top`. | Does not require creating a matching abstract Java class. |
| `AUXILIARY` | Adds extra attributes and rules to an entry. | Can map to extra fields, dedicated components, or capabilities. |

**A single Java class can represent an entire LDAP object class hierarchy.** Splitting Java classes should follow domain structure, reuse, and business needs; there is no need to mirror the LDAP hierarchy as a Java inheritance tree.

When using Spring LDAP ODM, the `@Entry` annotation declares the base and object classes for the entity, yet **annotations do not create schemas on the server**. Developers must still ensure the object classes match the DN, entry kind, and attributes being written.

## 4. `MUST`, `MAY`, and `SINGLE-VALUE` Solve Three Different Problems

### 4.1. `MUST`: Required Attributes

In an LDAP schema, an object class can declare required attributes using `MUST`. For `person` in standard schemas, `cn` and `sn` are required attributes.

If an `inetOrgPerson` entry inherits from `person`, omitting `sn` or `cn` completely can make the entry invalid. A Java field annotated with `@NotNull` helps validate in the application, yet **does not automatically replicate all LDAP schema validation**.

### 4.2. `MAY`: Allowed Attributes

`MAY` indicates that an attribute may appear on entries of that type, including via inherited object classes or auxiliary classes. It does not guarantee the attribute will always be returned in searches.

For example, `employeeNumber` may appear on `inetOrgPerson`, yet is not required on every entry by default. A missing value can be completely valid.

### 4.3. `SINGLE-VALUE`: Attribute Type Cardinality

`SINGLE-VALUE` belongs to the **attribute type definition**, not to `MUST`/`MAY`. It restricts an entry to at most **one value** for that attribute.

| State | Meaning in Schema | Suggested Java Type |
| --- | --- | --- |
| Required and single-valued | Must have one valid value. | `String`/value object, validated on write. |
| Optional and single-valued | Absent or has one value. | Nullable `String`, or `Optional` at API boundaries. |
| Required and multi-valued | Must have at least one value; may have more. | `Set<T>`/`List<T>` with non-empty check on write. |
| Optional and multi-valued | May be absent or have multiple values. | Collection; often mapped to an empty list when reading DTOs. |

**Note:** this table is a design guideline, not a schema generation formula. In practice, MUST/MAY rules are affected by applied object classes, subtypes, and custom constraints. A multi-valued attribute that currently happens to hold one value **does not become single-valued**.

## 5. Syntax and Matching Rules: Same `String` Type, Not Necessarily Same Semantics

The simplest way to hold an LDAP attribute in Java is `String`, but not every attribute shares the same syntax or comparison behavior.

| Sample Attribute | Data Meaning | Java Type at LDAP Boundary | Considerations |
| --- | --- | --- | --- |
| `cn` | Display or common name | `List<String>`/`Set<String>` | Can be multi-valued; no guaranteed "first value". |
| `sn` | Surname / family name | String collection if preserving all values | Required by `person`; do not assume schema permits only one value. |
| `employeeNumber` | Employee ID | `String` or `EmployeeCode` | Typically single-valued; may be absent; directory-wide uniqueness is separate. |
| `mail` | Email address | `Set<String>` or `List<String>` | Can be multi-valued; primary email is a separate business rule. |
| `telephoneNumber` | Phone number | String collection | Typically multi-valued; matching is not raw string comparison. |
| `member` | Group member DNs | `List<Name>` after conversion, or raw `List<String>` | Must parse DNs; do not assume auto-loaded Java object relations. |
| `jpegPhoto` | Binary image | `byte[]` or binary collection per cardinality | Never cast to `String`; consider size, array copying, and privacy. |
| `createTimestamp` | Server-managed creation time | Raw string or explicitly parsed temporal type | Usually operational; applications should not overwrite arbitrarily. |

**LDAP syntax** defines value format and encoding/decoding rules. **Matching rules** define how the server compares values in filters and checks for duplicate/equivalent values. For instance, a case-insensitive equality rule differs from raw byte comparison or Java's `String.equals()`.

Consequences for model design:

1. Choose Java types based on both the schema **and** business intent.
2. Do not use `Set<String>` and assume Java's `String.equals()` matches LDAP matching rules. Java sets deduplicate using Java rules; the server may have different equivalence rules.
3. For binary data, read the proper byte type; when exporting to JSON or storing in another database, define explicit conversions and data protections.
4. For temporal attributes, verify syntax, timezone, precision, and parsing logic before converting to `Instant`.
5. If using domain types like `EmployeeCode`, write explicit adapters/converters at the LDAP boundary instead of assuming ODM understands arbitrary custom types.

## 6. Multi-Valued Data Is a Set of Values, Not an Ordered List

Values of a multi-valued LDAP attribute have no protocol-guaranteed stable order. For example:

```ldif
mail: lan@example.org
mail: lan.nguyen@example.org
```

You cannot conclude the first listed address is the primary email. If business logic needs `primaryEmail`, the application must define an explicit rule, such as reading a dedicated attribute, separate configuration, or authoritative source.

Common Java type choices:

| Java Type | Pros | Risks or Limitations |
| --- | --- | --- |
| `String` | Simple for truly single-valued attributes. | Drops remaining values if applied to multi-valued attributes. |
| `List<String>` | Retains all returned values; easy to serialize to DTO/JSON. | List order carries no default LDAP semantics. |
| `Set<String>` | Expresses no-duplicate intent under Java semantics. | Set equality rules may differ from LDAP matching rules. |
| `byte[]` | Suitable for a single binary value. | Mutable array, reference-based `equals()`, does not handle multi-valued attributes. |
| `List<byte[]>` | Can hold multiple binary values. | Must copy arrays for immutability; array `equals()` does not compare contents. |

**Single-valued/optional** must also be distinguished from **attribute absence**. In an LDAP entry, an optional attribute with no values is normally represented by the attribute being **absent**, rather than present with an empty collection. On a read DTO, the application may convert absence to `List.of()` for convenience, provided it recognizes that representation choice.

## 7. DN and RDN: Entry Location Differs from Business Identity

Entry `uid=lan,ou=people,dc=example,dc=org` has a DN composed of multiple components. The DN identifies position in the Directory Information Tree; `uid` is an attribute commonly used as the RDN. Your Java model should distinguish:

- `Name dn` or `LdapName dn`: entry location in LDAP.
- `String uid`: an attribute value used for business logic or searches.
- A **stable ID** (if provided by the server and needed by the app): an identifier independent of renames/OU moves.

Changing `uid` in the DN or moving the entry to another OU changes the DN. Java objects storing `String id = "uid=lan,ou=people,..."` must handle such renames. Never assume a DN is an immutable key across all integrated systems.

With Spring LDAP configured with a base DN:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

`LdapTemplate` normally uses **DNs relative to the configured base**. To access user Lan:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people
```

Never build DNs by concatenating raw input strings. `LdapNameBuilder` handles escaping special characters in RDN values; note that DN escaping differs from escaping values in **LDAP search filters**.

## 8. Explicit Mapping with `LdapTemplate` and `AttributesMapper`

Manual mapping gives precise control over which attributes are read, which may be missing, and how multi-valued fields are represented. For the sample user entry, we can define a read-only DTO:

```java
import java.util.List;

public record PersonSnapshot(
        String employeeNumber,
        List<String> commonNames,
        List<String> surnames,
        List<String> emails
) {}
```

`employeeNumber` is `String` assuming the server schema confirms it is single-valued. `cn`, `sn`, and `mail` are stored as `List<String>` because the DTO intends to preserve **all values**, even if the UI displays only one name.

### Reading Entries and Converting Values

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
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectoryReader {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonSnapshot find(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(
                dn,
                (AttributesMapper<PersonSnapshot>) attrs ->
                        new PersonSnapshot(
                                optionalSingleString(attrs, "employeeNumber"),
                                allStrings(attrs, "cn"),
                                allStrings(attrs, "sn"),
                                allStrings(attrs, "mail")));
    }

    private static String optionalSingleString(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);

        if (attribute == null) {
            return null; // Optional attribute is absent.
        }
        if (attribute.size() != 1) {
            throw new IllegalStateException(
                    key + " does not have exactly one value as expected by schema");
        }

        Object value = attribute.get();
        if (!(value instanceof String text)) {
            throw new IllegalStateException(key + " is not a string");
        }
        return text;
    }

    private static List<String> allStrings(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);
        if (attribute == null) {
            return List.of();
        }

        List<String> result = new ArrayList<>();
        NamingEnumeration<?> values = attribute.getAll();

        try {
            while (values.hasMore()) {
                Object value = values.next();
                if (!(value instanceof String text)) {
                    throw new IllegalStateException(
                            key + " contains a non-string value");
                }
                result.add(text);
            }
        } finally {
            values.close();
        }
        return List.copyOf(result);
    }
}
```

**Intentional design choices in this example:**

- `optionalSingleString()` returns `null` when an optional attribute is absent, yet **throws an error** if multiple values are returned for an attribute expected by schema to be single-valued; this avoids silently picking the first value.
- `allStrings()` iterates through the entire `NamingEnumeration`, closes the enumeration, and returns an immutable collection to the DTO layer.
- The DTO keeps `cn`/`sn`/`mail` as collections to avoid losing valid values.
- The helper only handles string-typed attributes; binary syntaxes need dedicated mappers.
- `lookup` uses a DN relative to `ContextSource`'s base DN. A non-existent DN must be translated into an appropriate business result or error, such as HTTP 404 at the API layer.
- Element order in the `List` **must not be used to infer priority**; for stable UI display, the application can sort a copy according to an explicit rule.

When an application needs only a few fields, request only those needed attributes from the server via search/lookup APIs that support returning attribute lists. Avoid fetching sensitive or operational attributes unrelated to business needs.

## 9. ODM: Binding Java Annotations to the LDAP Schema

Spring LDAP ODM lets you declare how a Java class maps to an entry via annotations. Example model shape:

```java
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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    @Attribute(name = "cn")
    private Set<String> commonNames;

    @Attribute(name = "sn")
    private Set<String> surnames;

    @Attribute(name = "mail")
    private Set<String> emails;

    public PersonEntry() {
    }

    // Getters/setters or accessors per the framework in use.
}
```

At the model level, these choices express:

| Annotation/Field | Meaning |
| --- | --- |
| `@Entry(base = "ou=people", …)` | Describes the entry under a specific LDAP branch and its object classes. |
| `@Id Name dn` | Stores the DN per ODM conventions without treating the DN as an ad-hoc concatenated string. |
| `@Attribute(name = "employeeNumber") String` | Single-valued and optional attribute per the sample schema assumptions. |
| `@Attribute(name = "cn") Set<String>` | An attribute can hold multiple names; do not force picking only one. |
| `@Attribute(name = "sn") Set<String>` | Attribute required by `person`, still requiring cardinality checks on write. |
| `@Attribute(name = "mail") Set<String>` | Stores multiple emails without imposing primary/secondary order. |

This is a **representative template**; complete accessors, DN assignment rules, constructors, and converter/collection compatibility according to your Spring LDAP version. Not every Java type is automatically converted by ODM into the corresponding LDAP syntax. Custom domain types, binary data, or specialized object classes may require dedicated converters or mappers.

**Important ODM limitations:**

1. Annotations do not guarantee the server defines those object classes or attribute types.
2. Nullable Java fields or empty collections do not replace `MUST` validation when saving.
3. Mapping `Set<String>` does not automatically apply server matching rules for duplicate checks.
4. A real entry may contain attributes outside the mapped fields. Understand your API's save/update semantics before using a partially mapped object to write back full entry data.
5. Entries and classes can evolve independently across schema or application versions. Test mappings against a real directory or a test environment with an equivalent schema.

When schemas are highly dynamic or contain many custom attributes, `LdapTemplate` with explicit mappers can be easier to control than ODM. ODM shines when entry models are stable and object-centric operations are clear.

## 10. When Writing Data, Understand the LDAP Modification Operation

Java typically updates a field via assignment:

```java
person.setEmails(Set.of("new@example.org"));
```

In LDAP, however, that action can imply **replacing the entire** `mail` value set. For multi-valued attributes, clarify whether business logic intends to **add**, **remove one value**, or **replace all**.

JNDI provides `ModificationItem` and three modification operations:

| Modification Type | Meaning | When Appropriate |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Adds an attribute or specific value. | Appending an email/phone/group member while keeping existing values. |
| `DirContext.REPLACE_ATTRIBUTE` | Replaces the stored value set. | Authoritative system wants to overwrite the full list or change a single-valued attribute. |
| `DirContext.REMOVE_ATTRIBUTE` | Removes an attribute or specified value. | Removing one member/phone number without deleting the remaining values. |

Example of intentional modifications with `LdapTemplate`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectoryWriter {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private Name dnFor(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    // Add email; existing emails are preserved.
    public void addEmail(String uid, String email) {
        ModificationItem change = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("mail", email));

        ldapTemplate.modifyAttributes(
                dnFor(uid), new ModificationItem[] {change});
    }

    // Replace employee number (single-valued attribute per sample schema).
    public void replaceEmployeeNumber(String uid, String number) {
        ModificationItem change = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("employeeNumber", number));

        ldapTemplate.modifyAttributes(
                dnFor(uid), new ModificationItem[] {change});
    }

    // Remove only one email, not the entire mail attribute.
    public void removeEmail(String uid, String email) {
        ModificationItem change = new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("mail", email));

        ldapTemplate.modifyAttributes(
                dnFor(uid), new ModificationItem[] {change});
    }
}
```

If you send `ADD_ATTRIBUTE` with a second `employeeNumber` when one already exists, the server can reject it due to `SINGLE-VALUE`. If you remove the last value of `cn` or `sn`, the server can reject it for violating `person`'s `MUST` requirement.

**Do not read the email set, append one element, and `REPLACE_ATTRIBUTE` the entire set just to perform an add.** That read-modify-write pattern can lose updates made by another process in between. Value-specific add/remove operations are usually safer; when full replacement is required, handle conflicts according to server capabilities and business rules.

### Updating via `DirContextOperations`

`LdapTemplate.lookupContext(dn)` returns a `DirContextOperations` object that can be modified and passed to `modifyAttributes()`. APIs like `setAttributeValue()` and `setAttributeValues()` are convenient, provided developers understand they affect the **entire value set** of the attribute. For multi-valued attributes not exclusively owned by the application, setting a single value and saving can wipe out existing data.

With `LdapClient` or ODM, save syntax varies by version, yet the server still executes LDAP operations and enforces the same schema, ACL, and matching rules.

## 11. Comparing Java Validation and Server Validation

The server schema is the **final arbiter** of whether an entry can be written. Java validation should enforce business rules, improve error quality, and reduce invalid requests, yet cannot replace server-side LDAP checks.

| Rule | What Java Validation Can Check | What the LDAP Server Still Enforces |
| --- | --- | --- |
| Required `cn`/`sn` | Reject empty fields on creation DTOs. | Whether object classes require MUST and data fits schema. |
| Single-valued `employeeNumber` | DTO uses a single `String`; rejects multi-value collections. | Whether attribute type has `SINGLE-VALUE` and value is valid. |
| Valid email | Check length/format per product rules. | Syntax, matching rules, and server policies. |
| Multi-valued `mail` | Preserve full collection; deduplicate per app rules. | LDAP-level duplicates/equivalence and add/modify rights. |
| Valid DN structure | Build with `LdapNameBuilder`; restrict allowed OUs. | Whether parent entry exists, naming rules, and ACLs permit. |
| Directory-wide unique employee ID | Business checks and race-condition handling. | Guaranteed only if server enforces uniqueness constraints or strict workflows. |
| Server-managed attributes | Mark read-only in update DTOs. | Server decides whether an attribute is modifiable. |

For example, **a single-valued attribute is not synonymous with directory-wide uniqueness**: two entries can both have `employeeNumber=E-1042` unless an extra uniqueness constraint is configured. `SINGLE-VALUE` only limits the **number of values of that attribute per entry**.

Bean Validation annotations like `@NotBlank`, `@Size`, or custom validators are useful at the API layer; they do not automatically know `objectClass` inheritance, custom attributes, bind permissions, subtypes, or newly deployed server schema constraints.

## 12. Real Schemas Can Differ from Sample Docs

When integrating with OpenLDAP, Active Directory, or another LDAP server, never treat a sample entry as a universal model.

Differences to investigate:

- **Object classes:** organizations may have custom structural/auxiliary object classes or custom required attributes.
- **Attribute names:** aliases, subtypes, or system-specific names may exist, such as how accounts, groups, and identifiers are modeled.
- **Syntax and matching:** identical display content can use different encoding or matching rules.
- **Cardinality:** custom attributes may declare `SINGLE-VALUE` where similarly named attributes elsewhere allow multiple values.
- **Operational attributes:** creation/modification timestamps, special DNs, or internal IDs may be server-managed and omitted from default searches.
- **Authorization:** schema allowance does not guarantee the application account's ACL permits writes.
- **API/protocol support:** paging, StartTLS, authentication bind mechanisms, and rename/move capabilities vary.

### Practical Schema Inspection Workflow

1. **Identify naming contexts and target entry types.** Read `objectClass` on sample entries using a read-only account.
2. **Locate active schema metadata.** The server may publish `subschemaSubentry` and define `attributeTypes`/`objectClasses` on the schema entry; access depends on permissions and implementation.
3. **Document per-attribute constraints:** MUST/MAY, syntax, SINGLE-VALUE, matching rules, operational/read-only status, and custom policy defaults.
4. **Reconcile the Java model:** types, collections, nullability, converters, writable fields, and read-only fields.
5. **Test against an LDAP test server with matching schema.** Never declare correctness based solely on a mapper unit test with mock data.

If the server restricts reading the full schema, obtain schema specifications from administrators or official deployment configurations. Never infer from a handful of existing entries that an attribute is definitely single-valued or always required.

## 13. Designing Java Classes by Purpose: Read DTOs and Write Commands

A maintainable design separates the **shape of data read from LDAP** from **commands that modify LDAP**:

```java
import java.util.List;

// Read-only application data; never written directly back to LDAP.
public record PersonView(
        String uid,
        List<String> commonNames,
        List<String> emails,
        String employeeNumber
) {}
```

```java
// Commands clearly expressing update intent.
public record AddPersonEmail(String uid, String email) {}
public record ReplaceEmployeeNumber(String uid, String newNumber) {}
```

*These `public` declarations belong in separate Java source files when compiled.*

Separating read models from write commands prevents a common bug: an HTTP request sends only `employeeNumber`, yet a framework turns omitted fields into `null` or empty collections and writes them back, wiping out existing data in LDAP.

For ODM models, you can use an appropriate aggregate while still clarifying which boundaries allow full updates and which perform single-value `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` operations. Using DTOs does not replace ACLs, authentication, or attribute ownership checks.

### Ask Four Questions When Designing APIs

1. **Which application owns which attribute?** For instance, HR owns `employeeNumber`; a directory service may own `telephoneNumber`; IAM manages group memberships.
2. **Is this operation an add, replace, or remove?** Never use replace when business intent is merely adding one value.
3. **If a field is omitted from a request, does it mean no-change or delete?** Establish clear conventions between omitted, null, empty collection, and explicit removal requests.
4. **If two actors update concurrently, what is the desired outcome?** Especially critical for multi-valued attributes and data synced from multiple sources.

## 14. Security and Error Handling When Mapping

Because LDAP data frequently contains account details and personal identifiers, a mapper that is type-safe yet leaks sensitive data is still a flawed design.

**Security:**

- Use LDAPS or StartTLS with certificate verification; do not treat simply configuring `ContextSource` as proof that TLS is verified properly.
- Use a least-privilege bind account. Reading `mail` does not justify permission to modify `member` or security attributes.
- Never place passwords/hashes, tokens, secrets, or sensitive photos into logs or returned DTOs unnecessarily.
- Construct DNs using RDN-aware APIs and build filters with appropriate builders/escaping; DN escaping and filter escaping follow different rules.
- If pooling is enabled, verify authentication settings and connection lifecycle to avoid reusing contexts across improper security contexts.

**Error Handling:**

| Symptom | Likely Schema/Mapping Cause | Required Action |
| --- | --- | --- |
| `objectClassViolation` (LDAP 65) | Missing MUST, disallowed attribute, or invalid object class. | Inspect object class definitions and submitted values. |
| `constraintViolation` (code 19) | Violated attribute constraint or server policy. | Check cardinality, syntax, and custom schema rules. |
| `attributeOrValueExists` (code 20) | Adding a value considered a duplicate. | Check matching rules and current state before idempotent handling. |
| `noSuchAttribute` (code 16) | Removing an absent attribute or value. | Verify removal intent and actual entry data. |
| `undefinedAttributeType` (code 17) | Attribute type undefined on the server. | Do not invent custom fields; coordinate with schema admins. |
| `insufficientAccessRights` (code 50) | Bind account lacks modify/read permissions. | Check ACLs and service account scope. |
| `invalidAttributeSyntax` (code 21) | Value violates declared syntax. | Check converters, encoding, and validation. |
| Cast/serialization errors in Java | DTO/ODM assumed wrong type or cardinality. | Fix the mapper; never silently drop data to mask errors. |

Spring LDAP translates JNDI/LDAP errors into its exception hierarchy; do not rely on a single exception class name across every server without testing real responses. For write failures, log enough technical context to diagnose without leaking secrets or private values.

## 15. Testing Mappings and Schema Changes

Unit tests can confirm that a mapper converts mock `Attributes` into a DTO accurately. However, only **integration tests** against an LDAP server with a matching schema reveal how real constraints behave.

Suggested test matrix:

| Test Case | Data/Operation | Expected Result |
| --- | --- | --- |
| Valid required fields | Create `inetOrgPerson` with `cn`, `sn`, and proper object classes. | Entry accepted if other constraints pass. |
| Missing MUST attribute | Create entry without `sn`. | Server rejects per active schema. |
| Valid single-valued | Add one `employeeNumber`. | Succeeds if authorized and value is valid. |
| Violated single-valued | Use ADD to append a second `employeeNumber`. | Server rejects. |
| Full multi-valued | Entry with two `mail` values; read through mapper. | DTO retains both values. |
| Absent multi-valued | Entry lacks `telephoneNumber`. | DTO returns empty collection or chosen absence representation. |
| Add value | Append a third email with ADD. | The two previous emails remain intact. |
| Remove single value | REMOVE one specified email. | Other emails remain untouched. |
| Duplicate per matching rule | Attempt to ADD a value the server treats as equivalent. | Server enforces duplicate rules properly. |
| Insufficient rights | Read-only account attempts to modify `mail`. | Operation rejected. |
| Wrong DN access | DN with characters needing escaping or DN in another OU. | Builder builds proper DN and queries stay within permitted branch. |
| Schema evolution | Add/modify a custom attribute in the test environment. | Mapper and write commands handle missing data or new rules. |

Place test data in a dedicated OU, use narrowly scoped accounts, and avoid colliding with real entries. When testing searches, bound the search base/scope, size, and time limits; for large datasets, consider LDAP paged results as supported by the server. After write operations, **read back** using an appropriate connection to verify final state and confirm no other values were lost.

### When Schemas Evolve Over Time

For example, when a system introduces an `employeeType` attribute or a custom auxiliary object class:

1. Verify the new schema is active in the target environment.
2. Update mappers and handling for older entries that do not yet carry that attribute.
3. Separate potentially absent legacy data from newly required fields; avoid turning a schema rollout into mass read failures on existing entries.
4. If updating via ODM, verify save behavior does not overwrite attributes unknown to the Java model.
5. Run integration tests across legacy entries, new entries, and constraint-violation cases.

## 16. Practice Exercises: From Schema to Java

Suppose you are building an employee directory service on LDAP using a standard `inetOrgPerson` schema, confirmed as follows:

- `cn` and `sn` are required via `person` and may contain multiple values.
- `employeeNumber` is permitted and single-valued.
- `mail` is permitted and may be multi-valued.
- `telephoneNumber` is optional and may be multi-valued.
- `uid` serves as the RDN in the employee OU; the application enforces its own rule ensuring UIDs do not collide in that branch.

### Exercise 1 — Design a DTO

Design `PersonView` so that it preserves all `cn`, `sn`, `mail`, and `telephoneNumber` values plus one `employeeNumber`. Indicate which fields may be absent and how absence is represented at the DTO layer.

### Exercise 2 — Distinguish Schema from Business Rules

Answer:

1. If two entries share `employeeNumber=E-1042`, does that necessarily violate `SINGLE-VALUE`?
2. If `mail` on an entry currently has one value, is that enough justification to declare `String email` as a faithful mirror?
3. If `cn` is `MUST`, must it be single-valued?
4. If an entry has `objectClass: inetOrgPerson`, does the application need four Java classes matching the four LDAP classes?

### Exercise 3 — Choose the Right LDAP Operation

An entry contains:

```ldif
mail: lan@example.org
mail: lan.nguyen@example.org
```

Choose the appropriate operation for these three requests:

1. Add `lan.work@example.org` while keeping the previous two emails.
2. Remove only `lan.nguyen@example.org`.
3. Replace the entire email set with just `lan.work@example.org` when the application owns the list.

Explain the outcome if `REPLACE_ATTRIBUTE` were used for request 1.

### Exercise 4 — Fix a Data-Losing Model

A Java class has field `String mail` and its mapper only reads `attrs.get("mail").get()`. Identify the problem; rewrite the field type and reading logic so no emails are lost.

### Reference Answers

1. **Exercise 1:** `List<String>` or `Set<String>` for `cn`, `sn`, `mail`, and `telephoneNumber`; nullable `String` for `employeeNumber`. `cn`/`sn` are required by the server, so validate non-empty on writes. Optional collections can return `List.of()` on reads as a DTO convention.
2. **Exercise 2:** (1) No: `SINGLE-VALUE` is a constraint **within a single entry**, not directory-wide uniqueness. (2) No: the schema can allow multiple emails. (3) No: `MUST` only requires the attribute to be present. (4) No: a single Java class can represent the object class hierarchy.
3. **Exercise 3:** (1) `ADD_ATTRIBUTE` with the new email. (2) `REMOVE_ATTRIBUTE` specifying the value to remove. (3) `REPLACE_ATTRIBUTE` with a set containing only the new email. Using replace for (1) wipes out the two older emails.
4. **Exercise 4:** The mapper reads only one value and can lose data; use a collection and `Attribute.getAll()`, iterate through all values, check types, and close `NamingEnumeration`.

## 17. Summary

Aligning **LDAP schema with the Java model** requires clarifying four groups of facts before writing code: **entry type and object classes**, **required/allowed attributes**, **value types and cardinality**, and **read/write intent along with access rights**. A Java class and an LDAP entry can both describe an employee without sharing identical semantics on every attribute.

When using **Spring LDAP**, choose `LdapTemplate`/`AttributesMapper` when explicit control is needed, or ODM when schemas and models are sufficiently stable. Always preserve multi-valued data, understand DNs, select add/replace/remove properly, secure connections with TLS, apply least privilege to bind accounts, and test against a real schema. Accurate mapping is the foundation for safe directory searching, authentication, entry updates, and data integration.

**References for further lookup:** RFC 4512 (*LDAP: Directory Information Models*), RFC 4517 (*LDAP: Syntaxes and Matching Rules*), RFC 4519 (*LDAP: Schema for User Applications*), RFC 2798 (*Definition of the inetOrgPerson LDAP Object Class*), and Spring LDAP documentation on `LdapTemplate`, `LdapClient`, `LdapQueryBuilder`, `DirContextOperations`, and ODM.
