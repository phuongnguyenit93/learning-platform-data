# Handling Object Classes When Domain Types Use Inheritance

## Learning Objectives

In **SPRING_LDAP**, Object-Directory Mapping (**ODM**) maps an LDAP entry into a Java object. When LDAP object classes have **schema-level inheritance** or **Java domain types** are organized into parent–child classes, choosing `@Entry(objectClasses = ...)` can easily cause confusion. For example, `inetOrgPerson` is a type of `person` at the LDAP layer, yet that **does not mean** Spring LDAP will automatically instantiate a corresponding Java subclass, infer all `@Entry` annotations, or discover every required attribute on `create()`.

This lesson belongs to the **ODM operations** chapter and connects to `LdapTemplate.find()`, `findByDn()`, `create()`, `update()`, `delete()`, and their relationship with `ContextSource`, DNs, schema, LDAP filters, `LdapClient`, or `DirContextAdapter`. Learners will practice modeling objects with inheritance, reading the right set of object classes, adding valid entries, avoiding writing unintended attributes, and testing safely with TLS, LDAP ACLs, and unit/integration tests.

After this lesson, you will be able to:

1. Distinguish **LDAP object class inheritance** from **Java class inheritance**.
2. Explain `@Entry(objectClasses=...)`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient` in ODM.
3. Choose the appropriate object class list when reading subclass entries and when **creating** new entries.
4. Design an entity for `inetOrgPerson` without omitting parent `MUST` attributes.
5. Identify the risks of using Java inheritance while expecting ODM to auto-select subclasses or merge annotations.
6. Distinguish **structural** and **auxiliary object classes**, and analyze servers with custom schemas.
7. Verify CRUD, filtering by object class, ACL/TLS, and update cases that could affect unrelated data.

## 1. Three Kinds of Inheritance to Distinguish

| Inheritance/Relationship | Where Does It Live? | Meaning |
| --- | --- | --- |
| **LDAP object class inheritance** | Directory server schema | A child object class inherits allowed/required attributes from its parent class (`SUP`) |
| **Java class inheritance** | Source code `extends` / `implements` | Subclasses inherit Java members/methods according to language rules |
| **ODM mapping metadata** | Spring LDAP annotations and mapper | `@Entry` declares the object classes represented by **a managed class**; fields map according to ODM rules |

These three relationships **do not correspond one-to-one**. One Java class can represent an LDAP entry belonging to multiple object classes; one LDAP entry can fit multiple Java projections; and two Java subclasses do not automatically become two LDAP structural object classes.

### 1.1. Common LDAP Schema Example

```mermaid
flowchart TB
    A["top (ABSTRACT)"] --> B["person (STRUCTURAL)"]
    B --> C["organizationalPerson (STRUCTURAL)"]
    C --> D["inetOrgPerson (STRUCTURAL)"]
    B --> E["MUST: cn, sn"]
    C --> F["Adds MAY attributes"]
    D --> G["Adds MAY attributes, e.g. uid, mail"]
```

In schemas commonly used per RFC 4519 and RFC 2798:

- `person` inherits from `top` and has **MUST `cn` and `sn`**.
- `organizationalPerson` inherits from `person` and allows additional organization-related attributes.
- `inetOrgPerson` inherits from `organizationalPerson` and allows attributes such as `uid` and `mail`.
- `uid` may be MAY in the schema, yet when an entry carries the RDN `uid=lan`, that value must also satisfy **entry naming rules**.

The object class set for a person in a test fixture might be:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

**Do not interpret "LDAP has `objectClass=inetOrgPerson`" as the server having a Java subclass named `InetOrgPerson`.** LDAP merely stores data according to its schema. Which Java class gets created is determined by **the mapping API and target type** chosen by the code.

### 1.2. Mapping Between the Two Worlds

```text
LDAP schema:
  top -> person -> organizationalPerson -> inetOrgPerson
                  (SUP + MUST/MAY)

Java domain (one design option):
  PersonView -> EmployeeView
                  (extends or composition)

Spring LDAP ODM:
  @Entry(objectClasses={"top","person",
                        "organizationalPerson","inetOrgPerson"})
  class EmployeeEntry
                  (mapping metadata, NOT Java extends)
```

A class like `EmployeeEntry` **does not need** to `extends PersonEntry` just for ODM to recognize LDAP `person` in the inheritance chain. In many projects, a **concrete entity and independent DTOs** are simpler and safer than a large Java inheritance hierarchy.

## 2. `@Entry(objectClasses)`: Declaring the Mapped Class, Not Auto-Discovering Schema

Spring LDAP requires an ODM entity to have `@Entry` at the class level and an `@Id` field of type `javax.naming.Name`. Example annotation:

```java
import org.springframework.ldap.odm.annotations.Entry;

@Entry(
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    },
    base = "ou=People"
)
public class EmployeeEntry {
    // Fields will be defined in the next section.
}
```

**This is an incomplete illustrative skeleton**: `@Id` and mapped fields must be added in the full example. `base="ou=People"` is resolved **relative to `ContextSource`'s base DN**. If `ContextSource.base=dc=example,dc=org`, the actual entry sits under `ou=People,dc=example,dc=org`. Never duplicate `dc=example,dc=org` across both configuration layers.

### 2.1. Reading an Existing Entry

According to Spring LDAP ODM documentation, if you only need to manage attributes within the scope of `person`, an `@Entry(objectClasses={"person","top"})` mapping **can be used to read an actual `inetOrgPerson` entry**. Reason: the subclass entry carries its ancestor object classes; the mapper selects attributes/classes relevant to the requested model.

However, if code needs to manage `inetOrgPerson` fields such as `mail` or `uid`, Spring LDAP documentation instructs declaring the **full chain** in `@Entry`:

```java
@Entry(objectClasses = {
    "inetOrgPerson", "organizationalPerson", "person", "top"
})
public class FullPersonEntry {
    // Fields matching schema, DN, and annotations.
}
```

**Do not assume `@Entry(objectClasses={"person","top"})` automatically "upgrades" to `inetOrgPerson` just because the server entry has that class.** Metadata is what the application declares; reading via a parent class also does not instantiate a child Java object.

### 2.2. Creating a New Entry

Spring LDAP documentation explicitly notes: **when calling `create()` on a new ODM entity, only the object classes declared in `@Entry` are used to create the entry**. Therefore:

```java
// UNSUITABLE if you want to create an inetOrgPerson entry with uid/mail:
@Entry(objectClasses = {"person", "top"})
public class PartialPersonEntry {
    // ...
}
```

This may serve as a valid **read projection** in some context, but it is not a safe choice for creating an `inetOrgPerson`. For a full write entity, declare the `top/person/organizationalPerson/inetOrgPerson` chain and set `cn`, `sn`, the RDN attribute, and valid business fields **before calling `create()`**.

There is no rule that Spring LDAP inspects `extends SomeJavaClass` and automatically injects the corresponding LDAP object classes into annotations. Object class metadata is **explicit ODM configuration**, and actual schema is enforced by the server.

### 2.3. Metadata and Search Conditions

Spring LDAP's `ObjectDirectoryMapper` is aware of declared object classes. It provides a `filterFor(Class<?>, Filter)` API to add object class conditions to the filter for a managed type. When calling `ldapTemplate.find(..., EmployeeEntry.class)`, keep in mind that results depend on:

- Object classes declared on the **specified Java type**.
- Base DN, search scope, and actual query conditions.
- Returned attribute list, LDAP ACLs, and schema.
- How `ObjectDirectoryMapper` maps the exact requested target class.

**Do not assume querying a parent type automatically instantiates every Java subclass**, or that querying a type without the right scope retrieves all fields of every subtype. Test each concrete class and filter explicitly for required object classes.

## 3. Complete ODM Entity for `inetOrgPerson`

To avoid confusing the three kinds of inheritance, start by building a **concrete Java entity** without `extends`, declaring the full LDAP object class chain.

### 3.1. Declaring the Entity

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(objectClasses = {
    "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class EmployeeEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "description")
    private String description;

    @Transient
    private String displaySummary;

    public EmployeeEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }
}
```

**Points to read carefully:**

1. `@Entry(objectClasses=...)` describes the **LDAP schema of the entry**, with no Java `extends` relationship.
2. `@Id` identifies the DN and must sit on a field compatible with `javax.naming.Name`, not `String uid`. `uid` may appear inside the RDN, but **does not replace the DN**.
3. `@Attribute(name="cn")` maps Java field `fullName` to LDAP attribute `cn`; similarly `surname → sn`.
4. `@Transient` keeps `displaySummary` out of ODM persistence. **Every field not marked `@Transient` may be mapped by ODM by field name**, so tightly control any fields added later.
5. `cn` and `sn` must be supplied when creating an entry because they are **MUST attributes of `person`** in the schema chain.
6. `email` and `description` are business/optional fields in common schemas; application validation may require them, but they should not be called universal LDAP MUST attributes.

In the example above, `@Entry` **omits `base`**, so the DN is explicitly set relative to `ContextSource.base`. A project may alternatively use `@Entry(base="ou=People")` and compute the DN from metadata; choose **one DN convention** verified by tests, and never attach the OU suffix twice.

### 3.2. Building a DN Relative to `ContextSource` and Creating an Entry

Assume `ContextSource.base = dc=example,dc=org`, branch `ou=People` exists, the account has Add permission, and TLS is verified.

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

final class EmployeeRepository {
    private final LdapTemplate ldapTemplate;

    EmployeeRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    EmployeeEntry create(
            String uid, String fullName, String surname,
            String email) {
        requireText(uid, "uid");
        requireText(fullName, "cn");
        requireText(surname, "sn");

        // Pass raw RDN values; the builder handles DN syntax.
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", uid)
                .build();

        EmployeeEntry person = new EmployeeEntry();
        person.setDn(relativeDn);
        person.setUid(uid);
        person.setFullName(fullName);
        person.setSurname(surname);
        person.setEmail(email);

        ldapTemplate.create(person);
        return person;
    }

    EmployeeEntry findByDn(Name relativeDn) {
        return ldapTemplate.findByDn(
                relativeDn, EmployeeEntry.class);
    }

    private static void requireText(
            String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Required field: " + field);
        }
    }
}
```

`ldapTemplate.create(person)` is **creating an LDAP entry via ODM**, not authenticating a user. It differs from the **LDAP Bind** protocol operation used to establish authentication. The normal creation path requires a non-existent entry, valid object classes, MUST attributes, and a DN whose parent already exists.

**Do not use `create()` to update an existing entry**, and do not automatically fall back to `rebind()` on duplicate DNs. On collision, return a conflict status per contract instead of overwriting existing data.

### 3.3. Reading and Updating an Existing Entity

With an entity **fully loaded within the required attribute/permission scope**, an ODM update workflow can be:

```java
EmployeeEntry person =
        ldapTemplate.findByDn(relativeDn, EmployeeEntry.class);

if (person == null) {
    throw new IllegalStateException("Person not found");
}

person.setDescription("Profile verified");
ldapTemplate.update(person);
```

**Do not assume** `update()` behaves like JPA's `EntityManager.merge()` in all cases. LDAP ODM uses mapping metadata and directory operations; it does not provide full transactions, lazy loading, optimistic locking, or ORM-style inheritance strategies.

If the Java entity is **only partially mapped** or the server hides fields due to ACLs, a full-object update flow carries risks for attributes absent from the snapshot. When only **one** field needs changing, consider an explicit write path:

```java
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations current =
        ldapTemplate.lookupContext(relativeDn);
current.setAttributeValue(
        "description", "Profile verified");
ldapTemplate.modifyAttributes(current);
```

This sends changes computed by the adapter from the snapshot and fits a **partial update** contract. Do not touch `objectClass` or `uid` just because a request changes `description`. If an RDN change is needed, use a dedicated rename/move workflow.

### 3.4. ODM CRUD Reference Table

| Goal | Common ODM API | What Must Be Checked |
| --- | --- | --- |
| Find by DN | `findByDn(dn, EmployeeEntry.class)` | Relative DN/base, class mapping, read permissions |
| Find by filter | `find(query, EmployeeEntry.class)` | Filter escaping, object class, and scope |
| Find single entry | `findOne(query, EmployeeEntry.class)` | Whether it is genuinely unique |
| Create entry | `create(person)` | ObjectClass chain, MUSTs, RDN, parent, ACL |
| Update entry | `update(person)` | Complete mapping, hidden attributes, concurrent data |
| Delete entry | `delete(person)` | Authorization, DN, and reference impacts |
| Edit only one attribute | `lookupContext()+modifyAttributes()` | Send only permitted fields |

Method names and overloads follow current Spring LDAP documentation; cross-check your project's library version. **Do not equate "ODM CRUD" with cross-entry transactions**: one Add, Modify, or Delete can succeed while an operation on another entry fails.

## 4. Java Classes with Inheritance: Does `@Entry` Follow `extends` Automatically?

**You must not assume it does.** `@Entry`'s Javadoc declares `@Target(TYPE)`, `@Retention(RUNTIME)`, and `@Documented`, but **does not declare `@Inherited`**. Under standard Java reflection, a subclass **does not automatically inherit this annotation** merely because its superclass has `@Entry`.

Example:

```java
import org.springframework.ldap.odm.annotations.Entry;

@Entry(objectClasses = {"top", "person"})
class BasePersonEntry {
    // ...
}

// No @Entry directly on this class.
class EmployeeSubclass extends BasePersonEntry {
    // ...
}
```

In standard Java reflection, `EmployeeSubclass.class.getAnnotation(Entry.class)` does not return `BasePersonEntry`'s `@Entry` annotation. A framework may implement custom annotation scanning, yet **never design around unverified assumptions** that ODM will automatically fetch or merge superclass metadata.

### 4.1. Modeling a Subclass with Explicit Annotations

If a project genuinely needs Java inheritance to reuse fields or methods, each **concrete ODM managed type** should declare `@Entry` with the **exact object classes it manages**:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

abstract class PersonFields {
    @Attribute(name = "cn")
    protected String fullName;

    @Attribute(name = "sn")
    protected String surname;
}

@Entry(objectClasses = {
    "top", "person", "organizationalPerson", "inetOrgPerson"
})
class InheritedEmployeeEntry extends PersonFields {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "mail")
    private String email;

    // Constructors/getters/setters per application needs.
}
```

**This is a class design example, not a guarantee that every ODM version maps all superclass fields accurately.** When using Java inheritance, write integration tests **on your exact Spring LDAP version** to prove:

- `cn` and `sn` fields declared in the superclass are mapped on both read and write.
- `uid` and `mail` fields in the subclass are mapped.
- Only **one valid `@Id` DN field** exists across the entire hierarchy.
- No shadowed fields, duplicate attribute mappings, or conflicting annotations exist.
- Creating a new entry populates full `objectClass`, `cn`, `sn`, and RDN values.

If anything does not behave properly, use **flat entities, composition, or explicit mappers** instead of continuing to rely on inheritance assumptions.

### 4.2. Do Not Query the Parent Type Expecting Subclass Fields

```java
// Querying BasePersonEntry will not automatically return
// InheritedEmployeeEntry instances or child-specific fields.
List<BasePersonEntry> persons = ldapTemplate.find(
        query().where("cn").is("Lan Nguyen"),
        BasePersonEntry.class);
```

This is a **conceptual warning example**, not a recommendation to use a metadata/field-incomplete `BasePersonEntry` in production. In ODM queries, the target class is explicitly passed to `find(..., clazz)`; do not expect it to dispatch each entry to a Java subclass solely from `objectClass` like JPA inheritance.

If modeling multiple subtypes is required, a controllable strategy is querying LDAP results at the `DirContextOperations` or `AttributesMapper` level, reading `objectClass`, and **explicitly selecting a mapper/DTO** based on an allowlist and actual schema—never resolving arbitrary unknown object classes from the server into user-specified Java classes.

## 5. Structural Object Classes and Auxiliary Object Classes

An LDAP entry can belong to multiple object classes, yet those classes **need not be of the same kind**. The schema distinguishes:

| Kind | Role | Example |
| --- | --- | --- |
| **ABSTRACT** | Base definition for other classes to inherit | `top` |
| **STRUCTURAL** | Defines the primary entry type in the DIT | `person`, `organizationalPerson`, `inetOrgPerson` |
| **AUXILIARY** | Supplements an entry with extra attributes/capabilities | Schema-supported auxiliary class, potentially organization-specific |

You cannot arbitrarily pick two structural object classes from **incompatible branches** and put both into `@Entry` just because Java implements two interfaces. The LDAP server validates the structural object class chain and rejects entries violating the schema.

### 5.1. Structural Inheritance Along a Valid Chain

```text
top (ABSTRACT)
  └─ person (STRUCTURAL)
       └─ organizationalPerson (STRUCTURAL)
            └─ inetOrgPerson (STRUCTURAL)
```

An `inetOrgPerson` entry still obeys `person`'s MUST attributes. Declaring `"inetOrgPerson"` in `@Entry` **does not exempt** the application from providing `cn` and `sn`. Parent-defined attributes remain enforced even when no `PersonEntry` Java class exists.

### 5.2. Custom Auxiliary Class Cases

Suppose an organization has a **custom LDAP schema** defining a hypothetical auxiliary object class `corpEmployeeExtension` allowing `corpCostCenter`. This example **is not part of standard schemas**; it can only run if the server has been provisioned with matching schema:

```java
@Entry(objectClasses = {
    "top",
    "person",
    "organizationalPerson",
    "inetOrgPerson",
    "corpEmployeeExtension"
})
public class CorporateEmployeeEntry {
    // @Id Name dn;
    // @Attribute(name="cn") String fullName;
    // @Attribute(name="sn") String surname;
    // @Attribute(name="uid") String uid;
    // @Attribute(name="corpCostCenter") String costCenter;
    // Other fields depend on schema; this is a structural illustration.
}
```

This is **not a complete entity** ready for `create()`; the snippet illustrates the required metadata list. For a real enterprise schema:

1. Verify `corpEmployeeExtension` exists, is of kind `AUXILIARY`, and is permitted alongside the chosen structural chain.
2. Identify any new `MUST` attributes (if any) and `MAY` attributes on the extension.
3. Determine syntax/value constraints for `corpCostCenter` before mapping to Java.
4. Declare the exact auxiliary class and field on the **concrete entity**, rather than merely adding a Java field and expecting the server to auto-add the object class.
5. Test real LDAP Add/Modify operations, since server policies or DIT content rules may impose additional restrictions.

### 5.3. Adding an Auxiliary Class Is Not Changing the Structural Class

Adding a schema-permitted auxiliary class can be an **operation modifying `objectClass` and adding attributes**. By contrast, "upgrading from `person` to `inetOrgPerson`" or "downgrading from `inetOrgPerson` to `person`" can be a **structural object class change**, which servers commonly restrict or reject with schema errors/`objectClassModsProhibited`.

**Never turn a Java domain type change into an automatic LDAP `objectClass` Modify command.** If business logic genuinely needs to change an entry's type:

- Verify capabilities and policies of the specific directory server.
- Analyze resulting MUST/MAY rules and existing attributes after the change.
- Verify ACLs, schema, DN identity, group references, and business data.
- Plan a dedicated migration/provisioning workflow if the server forbids structural class changes.
- Never automatically delete-and-recreate entries to "change class", as this risks losing metadata and references.

### 5.4. Matching Java Field Names Do Not Imply Identical LDAP Schema

For example, `cn` can appear in many object classes, while `employeeNumber` or an organization-specific attribute can carry different schema/semantics. Two Java classes both having a `String id` field **does not mean** they should map to the same LDAP attribute.

Always define a **per-entry-type mapping table**:

| Java Field | LDAP Attribute | Related Class/Schema | Required? |
| --- | --- | --- | --- |
| `fullName` | `cn` | `person` | MUST |
| `surname` | `sn` | `person` | MUST |
| `uid` | `uid` | `inetOrgPerson` | MAY per schema; needed for `uid=...` RDN |
| `email` | `mail` | `inetOrgPerson` in sample schema | MAY |
| `costCenter` | `corpCostCenter` | Hypothetical custom auxiliary | Per custom schema |

Note that `uid` is not mandatory in the generic `inetOrgPerson` definition, yet **an entry with RDN `uid=lan` must supply a valid naming value**; never use the word MAY as an excuse to omit the RDN attribute.

## 6. Reading Multiple Domain Subtypes from the Same Directory

An LDAP search may return general person entries alongside entries carrying extensions. On the Java side there are two primary approaches:

**Approach A — Explicit target-class entity.** When entries are known to be `inetOrgPerson`, use `ldapTemplate.find(..., EmployeeEntry.class)` with a concrete mapping class and matching query.

**Approach B — Read neutral data then select a DTO manually.** If an API needs a mixed list, query `objectClass` plus needed attributes, then classify each entry **according to schema and application rules** in a developer-controlled mapper.

### 6.1. Example of Classifying Read Entries

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.ldap.core.DirContextOperations;

enum DirectoryPersonKind {
    BASIC_PERSON, ORGANIZATIONAL_PERSON, INTERNET_PERSON
}

final class PersonKindClassifier {
    private PersonKindClassifier() {}

    static DirectoryPersonKind classify(DirContextOperations entry) {
    String[] values = entry.getStringAttributes("objectClass");
    if (values == null || values.length == 0) {
        throw new IllegalStateException(
                "objectClass was not returned");
    }
    Set<String> names = Arrays.stream(values)
            .map(x -> x.toLowerCase(Locale.ROOT))
            .collect(Collectors.toSet());

    if (names.contains("inetorgperson")) {
        return DirectoryPersonKind.INTERNET_PERSON;
    }
    if (names.contains("organizationalperson")) {
        return DirectoryPersonKind.ORGANIZATIONAL_PERSON;
    }
    if (names.contains("person")) {
        return DirectoryPersonKind.BASIC_PERSON;
    }
    throw new IllegalStateException("Unsupported entry type");
    }
}
```

In this snippet, logic checks the **most specific kind** first, because an `inetOrgPerson` entry also contains `person` and `organizationalPerson`. Checking `"person"` first would classify every `inetOrgPerson` as `BASIC_PERSON`.

**Limitation:** This only classifies **classes recognized** by the system. Never pass LDAP `objectClass` names to `Class.forName()`, instantiate arbitrary Java classes, or grant privileges. `objectClass` data does not replace caller authorization or LDAP ACLs.

### 6.2. Classification Does Not Mean Polymorphic ODM Results

```text
LDAP SearchResult
  -> ContextMapper / DirContextOperations
  -> read objectClass against allowed name set
  -> select appropriate DTO/mapper (application code)

DO NOT assume:
  ldapTemplate.find(..., BasePerson.class)
  -> runtime auto-selects EmployeeSubclass / ContractorSubclass
```

If complex polymorphic mapping is needed, design **a unified DTO** with a type discriminator field, or an explicit rule-based mapper dispatcher. Only construct DTO types approved by the application; never expose an API allowing clients to pick arbitrary `@Entry` or Java classes to read.

### 6.3. Choosing Projections for Classification

If classification relies on `objectClass`, the query must request that field. Never infer a type from `null` because:

- The search may **not have requested** `objectClass`.
- The server/ACL may withhold the attribute.
- The entry/schema may represent an object outside the application's model set.

For a search API that only displays names/emails of a known user type, use a narrower DTO instead of sending full `objectClass` lists to the browser. **Server-side filter classification and mapping** generally belong in the repository rather than exposing LDAP structure on public APIs.

## 7. `@DnAttribute`, `@Id`, and Inheritance: Three Separate Responsibilities

In Spring LDAP:

- `@Id` holds **the entry's DN** via `javax.naming.Name`.
- `@DnAttribute` can map a DN component into a `String` field.
- `@Attribute` maps a Java field to an LDAP attribute.

Field example:

```java
@Id
private Name dn;

@Attribute(name = "uid")
@DnAttribute(value = "uid")
private String uid;
```

This snippet illustrates the DN/attribute relationship inside **an entity with proper imports and class structure**. Per Spring LDAP documentation, `@DnAttribute` **does not stop a field from being mapped to an LDAP attribute**; excluding it from attribute persistence requires `@Transient` per contract.

When `@DnAttribute` includes `index`, ODM can compute the DN from components and process DN changes during some update operations; this behavior must be **tested against real schema and server**. Never replace `@Id` solely with `@DnAttribute`, and never treat changing an RDN field in a DTO as a successful rename.

When using Java inheritance, verify that the mapper recognizes only one valid `@Id` field, avoiding duplicate `@Id` declarations in superclass and subclass. For relative vs. absolute DNs, consistency between `ContextSource.base` and `@Entry.base` is critical.

## 8. Updating Entities: Preserving Object Classes and Unrelated Attributes

When domain models span parent/child types, a common mistake is **loading with a simplified type** yet **writing the whole object back with different metadata**. For example:

```text
Actual entry:
  objectClass: top
  objectClass: person
  objectClass: organizationalPerson
  objectClass: inetOrgPerson
  cn: Lan Nguyen
  sn: Nguyen
  uid: lan
  mail: lan@example.org

Application maps only:
  @Entry(objectClasses={"top","person"})
  fullName, surname

Then application executes:
  ldapTemplate.update(partialPerson)
```

Do not assume operating on a **partially mapped entity** will preserve all extra attributes and object classes. That must be tested on your **exact Spring LDAP version, LDAP server, and ODM configuration**. A read-projection type is not automatically a safe write type.

### 8.1. Separating Read Models and Write Models

| Goal | Recommendation |
| --- | --- |
| Display name and email | Narrow DTO/`AttributesMapper` or tested ODM read model |
| Edit only `description` | `lookupContext()` then modify **only** the attribute in the command |
| Create a new `inetOrgPerson` | `@Entry` entity with full classes, MUSTs, RDN, and Add permission |
| Modify group membership | `modifyAttributes` by DN value; never blindly replace member sets |
| Change entry type/schema | Controlled separate migration; never use `update()` as a polymorphic cast |
| Change DN/RDN | Dedicated rename/move workflow, not just setting `uid` in a DTO |

Avoid generic REST endpoints like `PATCH /people/{id}` that bind **every JSON field** onto ODM entity fields. If a caller submits `objectClass`, `uid`, `dn`, or unauthorized attributes, the application must **ignore or reject them per contract**, never using reflection to write everything.

### 8.2. `@Attribute(readonly=true)` Differs from ACLs

If an attribute should only be read into an entity, `@Attribute(readonly=true)` can be used in ODM:

```java
import org.springframework.ldap.odm.annotations.Attribute;

@Attribute(name = "modifyTimestamp", readonly = true)
private String modifiedAt;
```

This is a **mapping policy**, not an LDAP server permission. Operational attributes such as `modifyTimestamp` are typically server-managed and omitted alongside regular user attributes by default; adding this annotation does not automatically request them in every search or alter server ACLs.

Conversely, setting `@Attribute(readonly=true)` on an application-managed field prevents ODM from persisting changes to that field, yet another code path using `LdapTemplate.modifyAttributes()` remains subject to real server permissions. Never treat ODM `readonly` as a substitute for server ACLs or HTTP service authorization.

### 8.3. Never Derive `objectClass` from Java Class Names

An anti-pattern:

```java
// DO NOT: derive objectClass from Java runtime class name.
String objectClass = entity.getClass().getSimpleName();
// For example, EmployeeEntry is not a valid default LDAP objectClass.
```

Similarly, **never create new objectClasses on the server** simply because a developer added `class ContractorEntry extends EmployeeEntry` in Java. Object classes belong to governed schemas with their own OIDs, syntax, MUST/MAY rules, and STRUCTURAL/AUXILIARY kinds; Java class names carry zero authority to create schema.

### 8.4. Changing `objectClass` Requires Checking Attribute Additions/Removals

Suppose the company has a custom auxiliary class `corpEmployeeExtension` with MUST `corpCostCenter`. To add that auxiliary class, account for:

1. Does the LDAP server allow attaching the auxiliary class to the current structural chain?
2. Does `corpCostCenter` have a valid value inside the expected transaction/Modify?
3. Are there existing attributes forbidden by the new class?
4. Does the account's ACL permit modifying both `objectClass` and the added attributes?
5. Do replicas, downstream integrations, and legacy mappers support the new schema?

On some servers, a single LDAP Modify can carry multiple `ModificationItem`s for the same entry; however, LDAP operations across **multiple distinct entries** do not automatically share a transaction. When schema updates require major migration, never just run `ldapTemplate.update(newJavaSubtype)` and call it done.

## 9. Schemas Differ Across Servers: Never Treat One Template as Universal

`inetOrgPerson` is widespread in LDAP, yet directory servers and organizations may use:

- Different structural object classes for user accounts.
- Auxiliary schemas for organization-specific attributes.
- Vendor-specific object class names, especially in directories like Active Directory.
- Different DIT content rules/ACLs and naming constraints.
- Operational attributes or attributes with specialized syntax/matching rules.

**Do not force** an `@Entry(objectClasses={top,person,organizationalPerson,inetOrgPerson})` entity onto every LDAP server when actual entry object classes differ. First inspect the schema and entries in an **authorized environment**, then design the mapping.

### 9.1. Three Steps to Inspect Target Schema

1. **Verify entry type**: what is the structural object class; which parent and auxiliary classes are present; what does the `objectClass` attribute actually return?
2. **Verify fields**: which class's MUST/MAY each attribute belongs to, its syntax and single-valued/multi-valued rules; which fields are server-managed?
3. **Verify behavior**: how does Spring LDAP create/read/update the entity with the exact version, schema, account, and projection?

Do not rely on a Java class named "Employee" or a sample LDIF from a blog post to conclude every directory supports `employeeNumber`, `mail`, `uid`, or custom classes identically.

### 9.2. Using `ldapsearch` to Inspect an Entry

On a test LDAP server with a read-authorized account:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=lan,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  objectClass uid cn sn mail description
```

The `-W` flag prompts for the password instead of embedding secrets in shell history. Do not disable certificate verification when using `ldaps://`. Output from an ACL-restricted account **does not guarantee all attributes are shown**, even if they exist on the server.

### 9.3. Test LDIF for Two Entity Levels

To contrast parent/child classes, prepare **two distinct entries** in a test OU:

```ldif
dn: cn=Basic Person,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
cn: Basic Person
sn: Person

dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Here, **the `person` entry's RDN uses `cn`**, while the `inetOrgPerson` entry uses `uid`. The lesson is that domain type and DN naming need not match; ODM must have matching `@Id`, and if `@DnAttribute` is used, DN rules must be tested for each type.

Do not create a `uid=basic` fixture with only object class `person` if the server does not allow the `uid` attribute under that schema. This illustrates why you **never mix a subclass's naming design with a parent class's schema**.

### 9.4. Is Searching by `objectClass` a Universal Classifier?

No. The filter `(objectClass=person)` normally matches `inetOrgPerson` too via schema ancestry, so it cannot isolate every subtype on its own. When an exact type is needed, combine conditions and inspect returned data per server capabilities/policies. `objectClass` values form **an unordered set without business priority**; never treat the first element as the "primary" entry type.

Example filter targeting a specific class:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var request = query()
        .base("ou=People")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(validatedUid);
```

`where(...).is(...)` passes values via the filter builder rather than concatenating raw input into an LDAP filter string. Even so, if an API should only look up privileged UIDs, still enforce actor/tenant authorization; filter escaping **does not** replace permission checks.

## 10. Security and Operations When ODM Manages Multiple Classes

### 10.1. Authorization by Operation and Schema

| Task | Server Permissions to Consider | Application Permissions to Check |
| --- | --- | --- |
| `find()` users | Read branch/related attributes | Which entries/fields the caller may view |
| `create()` `inetOrgPerson` | Add entry to parent OU, valid schema | Who may create new employees, under which OU |
| `update()` | Modify entry and individual attributes | Who may change which fields |
| Edit `objectClass` | Permission to Modify `objectClass` and related attributes | Whether schema/type changes are approved |
| `delete()` | Permission to delete entry | Whether authorized and references checked |
| Rename DN | Server rename/move permissions | Which RDN/OU changes the actor may perform |

`@Entry` only declares schema **for the mapper**. It grants zero permissions. Even an entity with exact classes and all MUST attributes can still be rejected by the LDAP server due to ACLs.

### 10.2. Separating Reader and Writer Roles

One design uses two separate accounts:

```text
readContextSource:
  svc-reader -> read-only access to permitted entries/attributes

writeContextSource:
  svc-editor -> Add/Modify within permitted branches and attributes
                NOT full schema administration privileges
```

This **does not automatically create ACLs** on the directory server; administrators must grant proper permissions. The application service must also authorize the actor before invoking the writer `LdapTemplate`. Different permissions across parent/child classes never justify using an overly broad account to bypass child-class ACLs.

### 10.3. TLS, Pooling, Timeouts, and Public DTOs

- Connect to LDAP using **LDAPS** or StartTLS with certificate/hostname verification; never disable TLS checks to debug ODM mapping errors.
- Load bind credentials via a secret manager or protected configuration source, never committing them to source control or logs.
- When using connection pooling, verify compatibility with TLS, bind identity, and context lifecycle; never reuse a connection authenticated as one principal for another principal.
- Set connect/read timeouts and classify actual directory errors; a schema error **differs** from a TLS failure or network timeout.
- Never serialize ODM entities containing internal fields directly into HTTP responses. Map to **narrow DTOs** after authorization and attribute projection.
- Restrict returned attributes, base, scope, and filters per requirements; do not read the entire schema or `userPassword` just because ORM/ODM can map all fields.
- Cap entry counts, apply paging/sorting per server capabilities, and test with large result sets.

### 10.4. Java Inheritance Is Not an Authorization Model

Never use `person instanceof AdminEmployee` as proof that an actor holds LDAP privileges or an HTTP role. Domain type classifications are application data; permissions must rely on verified policies and server ACLs, not subclass names.

**Never let HTTP clients supply `@Entry.objectClasses` or Java class names to execute CRUD.** That metadata must come from trusted code/configuration, while input may only serve as validated data properly escaped for DNs/filters.

## 11. Common Errors When Object Class and Domain Type Mismatch

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `create()` fails with `objectClassViolation` (LDAP 65) | Missing MUST, invalid structural class chain, disallowed attribute | Review schema `SUP/MUST/MAY` and `@Entry` set |
| `create()` fails with `entryAlreadyExists` (68) | DN already has an entry | Report conflict; do not `rebind` to overwrite |
| `create()` fails with `noSuchObject` (32) | Parent DN missing or wrong base | Verify `@Entry.base`/`ContextSource.base` |
| `create()` fails with `undefinedAttributeType` (17) | Custom class/attribute not provisioned in schema | Check schema registration on server |
| `create()/update()` fails with `invalidAttributeSyntax` (21) | Java field converted to invalid syntax value | Check LDAP syntax and converters |
| `create()/update()` fails with `constraintViolation` (19) | Violated single-valued/constraint or other policy | Check attribute rules and server policy |
| `update()` fails with `objectClassModsProhibited` (69) | Attempted disallowed structural object class change | Do not use update to "cast" entry type; use approved migration |
| `mail` field `null` after `find()` | Target type maps parent only, missing projection, or ACL hides it | Pick right class, check projection/ACL |
| Subclass fields `null` when querying parent class | Mapper received parent target type, does not auto-instantiate subclass | Query concrete type or use explicit dispatcher |
| `@Id` not found / duplicate IDs | Java inheritance has duplicate metadata/fields | Keep single DN field; verify mapper behavior for your version |
| Mapping succeeds but custom field not persisted | `@Transient`, `@Attribute(readonly=true)`, or schema/ACL | Cross-check annotations, attributes, and server |
| Changing `uid` breaks old DN lookup | RDN changed or object holds stale DN metadata | Use rename workflow, stable ID, and reconciliation |
| Service account can read but cannot edit | Different LDAP ACLs for search vs. modify | Separate permissions; do not escalate privileges arbitrarily |
| TLS failure reported as "entry not found" | Exception caught and turned into `null` | Distinguish infrastructure failures from empty search results |

### 11.1. Do Not Hack `objectClass` When Mapper Fails

Sometimes a developer sees `find(..., EmployeeEntry.class)` return nothing and tries to "fix the match" by adding `objectClass: inetOrgPerson` to a real entry. This is risky:

- The entry may belong to a different structural type that cannot validly change via Modify.
- The entry may lack attributes or have syntax incompatible with the new class.
- Altering real data can affect authorization, indexing, integrations, and other applications.

First check whether **the mapping type is right**, whether filters force an object class condition, and whether base DN and ACLs match. Only migrate schema/objectClass when there is a real business need approved by administrators.

### 11.2. A Missing Attribute Does Not Mean Schema Forbids It

An `inetOrgPerson` entry may have `mail` while the `ContextSource` account lacks read access. Or a search only requests `uid, cn`, causing the mapper to receive `mail=null`. Never write `mail=""` or delete `mail` just to "sync" an object with an incomplete snapshot.

If a business-required field is missing on read, report a meaningful mapping/configuration error; if updating another field, use an explicit Modify path without touching unrelated fields.

### 11.3. `objectClass` Values Have No Priority Order

Do not write:

```java
// DO NOT: multi-valued attribute order is not a discriminator.
String role = entry.getStringAttributes("objectClass")[0];
```

An entry with `person` and `inetOrgPerson` can return values in varying order. If code needs to determine a specific kind, check the **set of names** against an allowlist as shown in section 6, never treating index zero as the type or role.

### 11.4. Conversion Exceptions Are Not Always Schema Errors

A binary `jpegPhoto` mapped to `String jpegPhoto` can throw conversion errors; a DN-valued `member` attribute arbitrarily mapped to `String` can also fail or compare inaccurately. Inspect `@Attribute` annotations, LDAP syntax, the conversion service, and Spring LDAP version. Do not lump every `NamingException`/mapping exception into "undeclared objectClass".

## 12. Unit Testing: Verifying the Metadata Contract

Unit tests without an LDAP server can verify **Java annotations and DN building rules**, catching mistakes early before running real CRUD operations.

### 12.1. Checking the Declared Object Class Chain on an Entity

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import java.lang.annotation.Inherited;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.odm.annotations.Entry;

class EmployeeEntryMetadataTest {

    @Test
    void concreteTypeDeclaresFullObjectClassChain() {
        Entry metadata = EmployeeEntry.class.getAnnotation(Entry.class);
        assertNotNull(metadata);
        assertEquals(
                Set.of(
                        "top", "person",
                        "organizationalPerson", "inetOrgPerson"),
                Set.of(metadata.objectClasses())
        );
    }

    @Test
    void entryAnnotationIsNotJavaInherited() {
        assertFalse(Entry.class.isAnnotationPresent(Inherited.class));
        // This check tests Java's @Inherited annotation only;
        // it does not replace testing Spring LDAP's actual metadata mapper.
    }
}
```

This test serves two purposes:

1. Does **the concrete entity's metadata** contain the exact class set required by the defined model?
2. `@Entry` is not a Java `@Inherited` annotation; if subclasses must be managed by ODM, verify how the framework processes subclass metadata.

Because the object class set **has no semantic ordering**, the test compares `Set`s rather than assuming order in an array or LDAP response. If the server has custom auxiliary classes, this test must reflect the **approved schema**.

### 12.2. Checking `@Id` and Field Mapping Names

```java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.Field;
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

class EmployeeEntryFieldMetadataTest {

    @Test
    void dnIsNameAndHasIdAnnotation() throws Exception {
        Field dn = EmployeeEntry.class.getDeclaredField("dn");
        assertTrue(Name.class.isAssignableFrom(dn.getType()));
        assertNotNull(dn.getAnnotation(Id.class));
    }

    @Test
    void commonNameIsExplicitlyMappedToCn() throws Exception {
        Field name = EmployeeEntry.class.getDeclaredField("fullName");
        Attribute meta = name.getAnnotation(Attribute.class);
        assertNotNull(meta);
        assertEquals("cn", meta.name());
    }

    @Test
    void displaySummaryIsNotPersisted() throws Exception {
        Field summary =
                EmployeeEntry.class.getDeclaredField("displaySummary");
        assertNotNull(summary.getAnnotation(Transient.class));
    }
}
```

This only tests **Java class reflection**. It does not prove how your runtime version's `ObjectDirectoryMapper` scans superclass fields or whether the LDAP server permits writing entries. When using Java inheritance, add **integration tests** verifying reads and writes for fields in both parent and child classes.

### 12.3. Testing the DN Builder Does Not Create Unintended Branches

```java
import static org.junit.jupiter.api.Assertions.*;
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class EmployeeDnTest {
    @Test
    void commaInUidIsEscapedAsOneRdnValue() throws Exception {
        Name dn = LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", "lan,dev")
                .build();

        LdapName parsed = new LdapName(dn.toString());
        assertEquals(2, parsed.size());
        assertEquals("lan,dev", parsed.getRdn(1).getValue());
    }
}
```

`LdapName.getRdn(index)` indexes RDNs from root toward leaf. The test compares **the parsed RDN value**, not guessed raw escaped strings. Business validation may forbid commas in UIDs even though the DN builder can represent them validly.

### 12.4. Unit Testing Entry Classification from `objectClass` Set

```java
import static org.junit.jupiter.api.Assertions.*;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class DirectoryPersonKindTest {
    @Test
    void choosesMostSpecificRecognizedClass() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attrs.put(objectClasses);

        DirContextAdapter ctx = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));
        assertEquals(
                DirectoryPersonKind.INTERNET_PERSON,
                PersonKindClassifier.classify(ctx));
    }
}
```

In this example, `classify()` is the static helper on `PersonKindClassifier` from section 6. The test verifies classification by **set** of object classes, independent of server return order.

### 12.5. What Can Unit Tests Not Conclude?

They cannot prove:

- That the server already has the `inetOrgPerson` and custom class schemas.
- That the parent OU exists, LDAP ACLs allow Add/Modify, or TLS certificates are trusted.
- That ODM actually reads/writes Java superclass fields as expected.
- That `ldapTemplate.update()` leaves out-of-request attributes untouched.
- That an automatic concurrency/transaction mechanism exists.

These conclusions must rely on integration tests against an authorized LDAP server on the exact Spring LDAP version.

## 13. Integration Testing: Proving Behavior on a Real LDAP Server

Prepare a test server with base `dc=example,dc=org`, `ou=People`, a read-only identity, and a least-privilege write identity. Test against the **actual Spring LDAP version and directory server type**, as mapping/inheritance behavior and schema support can vary.

### 13.1. Scenario-Based Test Matrix

| Case ID | Scenario | Expected Verification |
| --- | --- | --- |
| **ODM-OC-01** | Read `inetOrgPerson` entry into `EmployeeEntry` | All requested fields hold accurate values |
| **ODM-OC-02** | Read `inetOrgPerson` entry using read model declaring only `top/person` | Relies only on model-managed fields; does not auto-create subclass |
| **ODM-OC-03** | Query `find(..., EmployeeEntry.class)` with valid filter | Object class condition and base/scope are accurate |
| **ODM-OC-04** | Create `EmployeeEntry` with full `cn/sn/uid` | Entry is added with full objectClass and required attributes |
| **ODM-OC-05** | Create entry missing `sn` (test only) | Server rejects schema; no broken entry created |
| **ODM-OC-06** | Create entry missing `cn` (test only) | Server rejects schema |
| **ODM-OC-07** | Declare only `top/person` when attempting to create `inetOrgPerson` | Do not assume ODM auto-adds child classes; verify behavior/error |
| **ODM-OC-08** | Use DN `uid=lan` in schema with only `person` | Server enforces naming/attributes per schema, not bypassed by Java type |
| **ODM-OC-09** | `@Entry.base` and `ContextSource.base` | Does not duplicate DN suffix; reads right entry |
| **ODM-OC-10** | Concrete entity has fields from Java superclass | Verify both parent and child fields map accurately |
| **ODM-OC-11** | `@Entry` placed only on Java superclass | Observe lack of Java annotation inheritance and actual mapper behavior |
| **ODM-OC-12** | Query parent class then inspect subclass | Does not instantiate Java subclass by default |
| **ODM-OC-13** | Create entry with provisioned custom auxiliary class | Exact class set and MUSTs per custom schema |
| **ODM-OC-14** | Custom auxiliary not yet installed on server | Server rejects per schema; does not silently ignore |
| **ODM-OC-15** | Attempt adding two incompatible structural object classes | Server rejects |
| **ODM-OC-16** | Attempt changing structural object class via `update()` | Never treat automatic migration as success; observe error and intact data |
| **ODM-OC-17** | Update `description` after full read | Value changes while other objectClasses/attributes remain intact |
| **ODM-OC-18** | Update from model containing only a few fields | Detect risk of missing fields/ACLs/projection |
| **ODM-OC-19** | Direct `modifyAttributes()` editing only description | Unrequested attributes remain unchanged |
| **ODM-OC-20** | `mail` hidden by ACL | Do not confuse null with "server has no mail" |
| **ODM-OC-21** | `@Attribute(readonly=true)` | Does not persist back via ODM; server policy remains independent |
| **ODM-OC-22** | Internal `@Transient` field | Field creates no LDAP attribute during CRUD |
| **ODM-OC-23** | DN containing comma in UID value | Builder creates valid structure; policy still enforced |
| **ODM-OC-24** | Writer account lacks permission to modify `objectClass` | LDAP ACL denies; no privilege escalation |
| **ODM-OC-25** | Untrusted TLS certificate | Connection rejected; no downgrade |
| **ODM-OC-26** | Connection lost after `create()/update()` | Do not retry blindly; read and reconcile state |
| **ODM-OC-27** | Two writers update same attribute concurrently | Observe lost update and application handling |
| **ODM-OC-28** | Upgrading Spring LDAP version | Verify metadata/constructor/field inheritance does not change unexpectedly |

**Note:** Some error test cases may alter directory state, so run only inside an **isolated test OU**. If the target LDAP server does not support a custom object class, do not treat that as an ODM bug. Tests must separate **schema/feature availability** from **implementation correctness**.

### 13.2. An Integration Test to Read, Create, and Verify

With a dedicated fixture, JUnit 5 and Spring Test context can be used. Pseudocode describing the scenario:

```java
// Integration test pseudocode on an isolated LDAP fixture:
// 1. Provision OU + required schema.
// 2. Create an EmployeeEntry with a unique DN in the test OU.
EmployeeEntry created = repo.create(
        "lan-test", "Lan Test", "Test", "lan-test@example.org");

// 3. Read via concrete ODM type.
EmployeeEntry loaded = repo.findByDn(created.getDn());
assertNotNull(loaded);
assertEquals("Lan Test", loaded.getFullName());
assertEquals("Test", loaded.getSurname());
assertEquals("lan-test", loaded.getUid());

// 4. Read entry back as Attributes/DirContextOperations
//    and compare the real objectClass set on the server:
//    top, person, organizationalPerson, inetOrgPerson.
//
// 5. Clean up using the exact created fixture DN/ID,
//    never deleting another entry just because it shares uid.
```

This is an **illustrative test snippet**, not a complete JUnit class: `repo`, assertions, imports, and test setup must fit your project's test fixture. Never create/delete entries in production branches or use DNs that could collide with real accounts.

### 13.3. Inspecting `objectClass` with `ldapsearch`

With an authorized server and tools, read the entry back after `create()`:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=lan-test,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  objectClass uid cn sn mail description
```

Expected output in the fixture:

```ldif
dn: uid=lan-test,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan-test
cn: Lan Test
sn: Test
mail: lan-test@example.org
```

The order of `objectClass` values **is not a priority order**. Compare sets of names rather than line order. LDAP servers may also display operational attributes or formatting variations; do not assume the response matches the sample LDIF line-for-line.

**Reading with a different account may yield different results** due to ACLs. To prove an attribute survived an update, use an account granted appropriate read permissions in the test environment; never treat a hidden field as evidence that the field was lost.

### 13.4. PASS Criteria for Inheritance Handling

To conclude that mapping with inheritance works properly, all of the following must hold:

1. The concrete type's `@Entry` metadata matches the object classes in the target directory.
2. `@Id` and DN are accurate, without duplicated base/OU suffixes.
3. Fields from Java superclass and subclass (if `extends` is used) map properly in both read and write directions.
4. Created entries carry full classes, MUST attributes, RDN, and no schema-violating attributes.
5. Read-model entities do not inadvertently drop attributes when updating.
6. Application authorization, LDAP ACLs, and TLS are correct; connection/schema errors are reported clearly.
7. Tests do not depend on `objectClass` ordering and do not confuse polymorphic mapping with Java inheritance.

A passing unit test on `getAnnotation(Entry.class)` alone is **not sufficient** to prove the server accepts the entry or that ODM automatically maps superclass fields.

## 14. Deployment Checklist When Domain Types Use Inheritance

Before deploying mappings to production, review each category in turn:

| Check Group | Questions to Answer |
| --- | --- |
| **Schema** | What is the exact structural chain? Which classes are ABSTRACT/STRUCTURAL/AUXILIARY? |
| **MUST/MAY** | Are attributes from parent and auxiliary classes complete? |
| **Entity type** | Does the concrete Java class have `@Entry` matching the object classes to manage? |
| **Java inheritance** | Are superclass fields actually read/written by the ODM mapper in your version? |
| **DN** | Is there exactly one `@Id Name`, consistent base DN, and valid RDN attribute? |
| **Projection** | Does ODM read full data before writing, or is it using an incomplete read model? |
| **Create** | Does `create()` use declared object classes only; are MUSTs and parent ready? |
| **Update** | Is there any risk of altering `objectClass` or wiping attributes unintentionally? |
| **Polymorphism** | Is anything mistakenly expecting `find(Base.class)` to auto-select a Java subclass? |
| **Custom schema** | Is the auxiliary class installed on the server and allowed in combination? |
| **Security** | Which fields/entries may callers edit; what ACLs does the LDAP service identity have? |
| **Transport** | Are TLS/certificates/hostnames and timeouts verified? |
| **Concurrency** | Are lost updates, duplicate DNs, and retries after timeout handled? |
| **Testing** | Are metadata unit tests and real-version Add/Read/Modify/ACL integration tests complete? |

### 14.1. Decision Flow for How Many `objectClass` Values an Entity Should Have

```mermaid
flowchart TD
    A["Start: actual entry type"] --> B["Read authorized LDAP server schema"]
    B --> C["Identify structural class + ancestors"]
    C --> D{"Auxiliary class present?"}
    D -->|Yes| E["Identify AUXILIARY + extra MUST/MAY"]
    D -->|No| F["Valid class list"]
    E --> F
    F --> G["Declare @Entry on concrete managed type"]
    G --> H["@Id Name, @Attribute, @Transient"]
    H --> I{"Read-only or create/write?"}
    I -->|Read-only| J["Map projection + read permissions"]
    I -->|Write| K["Confirm MUST, RDN, ACL, full mapping"]
    J --> L["Test against real server"]
    K --> L
    L --> M{"PASS?"}
    M -->|No| N["Fix schema/mapping or pick adapter/DTO"]
    M -->|Yes| O["Deploy with audit and monitoring"]
```

If a Java domain type has complex inheritance relationships, first ask: **do ODM entities genuinely need Java inheritance?** If you only want to reuse display logic, domain services, or DTOs, use composition/helpers/mappers and keep **ODM entities flat**. That is usually easier to verify, especially when the LDAP server has auxiliary classes and custom schema rules.

## 15. Comprehensive Exercise: Modeling `person` and `inetOrgPerson`

**Context:** An HR system uses Spring LDAP to read and create users. The test directory contains two entry types:

```text
dc=example,dc=org
└── ou=People
    ├── cn=Basic Person     (top + person)
    └── uid=lan             (top + person +
                            organizationalPerson + inetOrgPerson)
```

Business requirements: the UI has a shared directory page showing names; the detail page for `inetOrgPerson` also displays UID and email. An admin function creates new `inetOrgPerson` entries, while a description-editing task may only update `description`. Later, some entries may be extended with a **custom auxiliary class** per policy.

### Part A — Schema Analysis

1. Draw the `top → person → organizationalPerson → inetOrgPerson` chain and label ABSTRACT/STRUCTURAL kinds.
2. List `person`'s MUST attributes, distinguishing them from `inetOrgPerson`'s MAY attributes.
3. Explain why entry `uid=lan` should carry a matching `uid` even though `uid` is not a universal MUST on `inetOrgPerson`.
4. Build a mapping table of Java fields ↔ LDAP attributes, object class origin, and application required policy.
5. Inspect a real server schema; note differences if `inetOrgPerson` is not used.

### Part B — Entity Design

6. Create an `EmployeeEntry` with `@Entry(objectClasses={top,person,organizationalPerson,inetOrgPerson})`, `@Id Name dn`, and fields `cn`, `sn`, `uid`, `mail`.
7. Use `@Attribute(name=...)` where Java names differ from LDAP names; use `@Transient` for UI-only fields.
8. Write a read model for `person` needing only `cn/sn`, distinguishing it from an entity **complete enough to create** `inetOrgPerson`.
9. Try having a concrete Java class `extends` a base class containing `cn/sn`. Declare `@Entry` on the concrete class; write an **integration test** to verify whether the mapper reads/writes inherited fields.
10. Write unit tests checking `@Entry` metadata and ensuring only one valid `@Id` exists in the hierarchy.

### Part C — ODM Operations

11. Use `LdapNameBuilder` to construct a DN relative to `ContextSource.base`; never concatenate input strings.
12. Call `LdapTemplate.create()` to add a new entry on the test server; read it back via `findByDn()` and `ldapsearch`.
13. Deliberately try creating an entry missing `sn` in a test; record the schema error and confirm no entry was created.
14. Test `find(..., EmployeeEntry.class)` and cross-check filters/objectClass/ACLs and returned fields.
15. Use `lookupContext()`/`modifyAttributes()` to update only `description`, then verify `objectClass`, `uid`, `cn`, and `sn` stay unchanged.
16. Evaluate a read model missing fields and assess the risk if passed to `update()`. Do not run destructive experiments on real entries.

### Part D — Java Inheritance and Auxiliary Schemas

17. Compare querying the parent class vs. querying the subclass, noting which Java type Spring LDAP actually instantiates.
18. Explain why `@Entry` on a superclass is insufficient to assume a subclass automatically carries the metadata.
19. Design a custom auxiliary class **on paper** with one custom field; only provision and test on a server where admins permit it.
20. Describe why two incompatible structural classes cannot be swapped automatically via `update()`.
21. Design a common DTO for the directory screen and an `objectClass`-allowlist dispatcher for advanced details, never accepting class names from input.

### Part E — Safety and Testing

22. Use least-privilege reader and writer accounts. Confirm the reader lacks Add/Modify rights and the writer cannot edit outside its granted branch.
23. Verify TLS, truststore, and hostname verification; connections with invalid certificates must fail.
24. When `create()` or `update()` times out, reconcile using DN and appropriate identity rather than blindly retrying or overwriting another entry.
25. Complete the applicable cases in matrix `ODM-OC-01` through `ODM-OC-28` in an authorized environment.

### Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| **Distinguish inheritance** | Accurately explains that LDAP SUP and Java extends are not the same relationship |
| **Valid metadata** | Concrete `@Entry` declares classes needed for creation/writes |
| **Schema compliance** | MUST, MAY, RDN, and auxiliary classes (if used) match server |
| **Proper ODM** | `findByDn/find/create/update` align with target class and DN |
| **Data preservation** | Updating one field does not lose other attributes or objectClasses |
| **No false polymorphism** | Does not assume `find(Base.class)` instantiates subclasses |
| **Security** | Application authorization + LDAP ACLs + TLS are all verified |
| **Testing** | Annotation unit tests and real-version LDAP integration tests |
| **No data corruption** | Uses test fixtures only; handles conflicts and timeouts explicitly |

## 16. Self-Check Questions

**1. Does `inetOrgPerson` inheriting from `person` in LDAP mean `class InetOrgPerson extends Person` in Java?**

No. These are two separate mechanisms. LDAP `SUP` defines schema/attributes; Java `extends` defines class relationships in source code.

**2. Why can `@Entry(objectClasses={"top","person"})` sometimes read an entry that also has `inetOrgPerson`?**

Because child entries contain ancestor object classes. Spring LDAP documents that a `person/top` projection works when managing only attributes belonging to those classes. Do not infer that this mapping suffices to create an `inetOrgPerson`.

**3. When calling `create()` on an ODM entity, does Spring LDAP automatically add undeclared child classes?**

Do not expect that. Documentation states that when creating a new entry, **only the object classes declared in `@Entry` are used**.

**4. What are `person`'s MUST attributes in standard schemas?**

`cn` and `sn`. `inetOrgPerson` inherits those requirements.

**5. Does Spring LDAP's `@Entry` carry `@Inherited` under standard Java reflection?**

No. Do not leave a subclass without its own metadata expecting superclass annotations to be inherited automatically; verify how ODM handles class hierarchies.

**6. Does `find(..., BasePersonEntry.class)` automatically instantiate `EmployeeSubclass` if the LDAP entry has `inetOrgPerson`?**

Never assume so. The target class is specified by code; if polymorphic DTOs are needed, design and test an explicit mapper/dispatcher.

**7. When editing only `description`, why should you avoid calling `update()` on an ODM entity missing other fields?**

Because the snapshot/mapping may omit existing attributes; behavior must be verified to avoid unintended changes. For partial updates, `lookupContext()` and modifying only the requested field is usually clearer.

**8. Is adding an auxiliary class the same as changing a structural object class?**

No. An auxiliary class adds schema-permitted attributes; changing a structural class may be forbidden by the server and require a dedicated migration.

**9. Why not read `objectClass[0]` as the user type?**

Because `objectClass` is a multi-valued attribute with no guaranteed priority order. Check the set of values and apply rules picking the most specific type.

**10. If a Java field sits in a superclass, will ODM definitely persist it when writing a subclass?**

Do not conclude this without testing your Spring LDAP version/mapper. When using Java inheritance, verify inherited fields, annotations, and `@Id` in both directions.

**11. Does `@Attribute(readonly=true)` replace LDAP ACL permissions?**

No. It limits persistence through ODM mapping; the LDAP server still governs operations by schema and ACLs.

**12. Why must `@Id` be a `Name` rather than just `String uid`?**

Because an entry is identified by its DN, consisting of the RDN and parent components. A standalone UID can repeat across different branches.

**13. When the server rejects `objectClassModsProhibited`, should you fix it by automatically deleting and recreating the entry?**

No. Delete-and-recreate can lose metadata, ACLs, group references, and identity. A controlled migration strategy is required.

**14. If `mail` is `null` in the Java entity, is it certain the entry has no mail?**

No. It could be due to projection, ACLs, schema, converters, or a target mapping missing the field. Check the LDAP server and query before concluding.

**15. Is a unit test checking `@Entry` enough to prove `create()` will succeed?**

No. The server also checks DN/parent, schema, MUST/MAY, ACLs, syntax, and connection; integration tests are required.

## Summary

**Handling object classes when domain types use inheritance** comes down to separating three layers properly: LDAP schema with `SUP/MUST/MAY`, Java inheritance with `extends`, and Spring LDAP ODM metadata with `@Entry`, `@Id`, and `@Attribute`. An `inetOrgPerson` entity does not need a corresponding Java superclass, yet it must satisfy `person`'s required attributes and declare needed object classes when creating/writing.

**The most important rule:** On a concrete ODM entity, declare `@Entry(objectClasses=...)` explicitly according to the real schema; on `create()`, never expect Spring LDAP to auto-add undeclared child object classes. If using Java inheritance, verify parent/child field mapping and metadata with version-accurate integration tests, and never treat `find(Base.class)` as a polymorphic query.

When reading only a subset, use an appropriate read model/DTO. When writing, enforce full mappings and use explicit Modify for partial updates. All operations must still respect **LDAP schema, DNs, application authorization, server ACLs, TLS, timeouts, concurrency handling, and real-data testing**.

### References

- **Spring LDAP Reference — Object-Directory Mapping (ODM)**, annotations, objectClass, and `LdapTemplate.find/create/update/delete`: https://docs.spring.io/spring-ldap/reference/odm.html.
- **Spring LDAP Javadoc — @Entry**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Entry.html.
- **Spring LDAP Javadoc — @Id**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Id.html.
- **Spring LDAP Javadoc — ObjectDirectoryMapper**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/core/ObjectDirectoryMapper.html.
- **Spring LDAP Reference — DirContextAdapter**: https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html.
- **Spring LDAP Reference — LDAP Query Builder**: https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html.
- **RFC 4512 — LDAP: Directory Information Models**, structural/auxiliary object classes and schema: https://www.rfc-editor.org/rfc/rfc4512.
- **RFC 4519 — LDAP: Schema for User Applications**, `person` and `organizationalPerson`: https://www.rfc-editor.org/rfc/rfc4519.
- **RFC 2798 — Definition of the inetOrgPerson LDAP Object Class**: https://www.rfc-editor.org/rfc/rfc2798.
- **RFC 4511 — LDAP: The Protocol**, Add, Modify, and result codes: https://www.rfc-editor.org/rfc/rfc4511.
- **RFC 4514 — String Representation of Distinguished Names**: https://www.rfc-editor.org/rfc/rfc4514.
- **RFC 4515 — String Representation of Search Filters**: https://www.rfc-editor.org/rfc/rfc4515.
