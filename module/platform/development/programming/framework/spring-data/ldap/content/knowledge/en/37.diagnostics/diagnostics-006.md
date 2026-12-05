# Update Fails Due to objectClass, Schema, or ACL

In **Spring Data LDAP**, being able to read an entry does not mean the application can update every attribute on that entry. A call to **LdapRepository.save(...)**, **LdapTemplate.modifyAttributes(...)**, or **DirContext.modifyAttributes(...)** may fail because the **objectClass** does not allow the attribute, the **schema** requires a different value, or the **bind** account lacks write rights under the **ACL (Access Control List)**. All three causes can coexist in the same system, yet each must be diagnosed and resolved differently.

This lesson belongs to the **Diagnostics** chapter of the **SPRING_DATA_LDAP** module, where LDAP entries are organized hierarchically by **Distinguished Name (DN)**, mapped to Java objects, and accessed through **repositories/LdapTemplate**. It covers reading **LDAP result codes**, verifying **objectClass, MUST/MAY, syntax, multiplicity, and ACL permissions**, reproducing errors with **LDIF/ldapmodify**, mapping them to Java exceptions, designing safe updates, and writing **integration tests** against a suitable directory.

> **Diagnostic principle:** Start from the **LDAP error code returned for that exact Modify operation**, not by guessing from the method name `save` or from the fact that an earlier `search` succeeded. Never relax schemas, grant admin privileges, or disable validation just to silence error messages.

## 1. Path of an Update Request in Spring Data LDAP

A service may call a repository or use `LdapTemplate` directly; both paths usually dispatch operations through **Spring LDAP ContextSource** and the **JNDI LDAP provider** to the server:

~~~mermaid
flowchart TD
    A["HTTP/Job: modify entry"] --> B["Service: validate and authorize"]
    B --> C["Spring Data LDAP Repository.save"]
    B --> D["LdapTemplate.modifyAttributes"]
    C --> E["Spring LDAP / ODM"]
    D --> E
    E --> F["ContextSource -> JNDI"]
    F --> G["LDAP ModifyRequest to DN"]
    G --> H{"Directory server checks"}
    H --> I["DN and entry existence"]
    H --> J["Schema: objectClass, MUST/MAY, syntax"]
    H --> K["ACL: bind identity, attribute, operation"]
    I --> L{"LDAPResult"}
    J --> L
    K --> L
    L -->|0| M["Update succeeds"]
    L -->|65/17/21/19/69| N["Schema/objectClass error"]
    L -->|50 or server-specific error| O["Insufficient rights / policy"]
    L -->|32/34/49/...| P["Other error to classify"]
~~~

Each layer has a distinct role:

| Layer | Role | What to Confirm |
| --- | --- | --- |
| **Java ODM entity** | Defines fields and LDAP mappings via **@Entry, @Id, @Attribute** | Is a field mis-mapped? Does @Entry list all objectClasses? |
| **Repository** | Selects DN, creates/updates entry per mapping | Is this create or update? Is the current DN accurate? |
| **LdapTemplate** | Sends LDAP operations and translates JNDI exceptions | Is the actual ModificationItem ADD, REPLACE, or REMOVE? |
| **ContextSource** | Connects to host/suffix with a bind account | Right server, right base DN, right permissions, right TLS? |
| **LDAP server** | Enforces schema, ACLs, policies, and data rules | What do result code, diagnostic message, and server logs show? |

**A search returning an entry** only proves the server returned data permitted for that identity and search request. It does not guarantee that identity has **write permission** on the attributes you want to modify.

## 2. Reading LDAP Result Codes Before Choosing a Fix

An LDAPResult contains a **resultCode** and may include a **diagnosticMessage** or **matchedDN**. Exception message text in Spring/JNDI varies by provider and exception translation; the LDAP code is closer to the protocol root cause.

| LDAP code | Standard Name | When Seen on Write | What to Check |
| ---: | --- | --- | --- |
| **0** | success | Server accepted the operation | Re-read if business logic must verify state |
| **16** | noSuchAttribute | REMOVE an attribute/value that does not exist | Stale data, race condition, REMOVE operation |
| **17** | undefinedAttributeType | Attribute name unrecognized by schema | Attribute typo, schema not loaded |
| **18** | inappropriateMatching | Inappropriate matching rule used | Filter/compare/control and attribute definition |
| **19** | constraintViolation | Value violates data constraint, e.g. SINGLE-VALUE | Value count, server-specific constraints |
| **20** | attributeOrValueExists | ADD an attribute/value that already exists | Duplicate value, idempotency |
| **21** | invalidAttributeSyntax | Value violates attribute syntax | Data type, format, encoding |
| **32** | noSuchObject | Target DN does not exist or is hidden | Base DN, rename, delete, ACLs |
| **34** | invalidDNSyntax | Malformed DN syntax | RDN/DN escaping, parser |
| **49** | invalidCredentials | Bind failed | Bind DN, secret, account status |
| **50** | insufficientAccessRights | Not permitted to Modify/Add/Delete | ACL for exact bind identity, DN, and attribute |
| **53** | unwillingToPerform | Server refuses due to policy/other limits | Diagnostic message and server docs |
| **64** | namingViolation | Entry name violates naming restrictions | RDN, naming rules, schema |
| **65** | objectClassViolation | Resulting entry violates its objectClasses | MUST/MAY, structural chain, entry contents |
| **67** | notAllowedOnRDN | Attempted to delete/replace value used in RDN | DN and ModifyDN/rename operations |
| **69** | objectClassModsProhibited | Modifying objectClass is prohibited | Structural objectClass and server policy |

**65 does not cover every schema error.** For example, **17** occurs when an attribute name is undeclared; **21** is invalid syntax; **19** can involve assigning multiple values to a single-valued attribute; **69** relates specifically to prohibited objectClass changes. Servers may also return **53** or vendor-specific messages for similar rules. Always record the **actual result** on your target server.

### 2.1. When Java Surfaces Only a Generic Exception

Brief messages such as:

~~~text
org.springframework.ldap.SchemaViolationException:
  [LDAP: error code 65 - object class violation]
~~~

usually tell you the server returned an objectClass error, yet you cannot infer from the Java class name alone **which attribute** or **which MUST/MAY rule** failed. Several schema errors map to different Spring LDAP subclasses; inspect the **cause chain** and safely loggable **LDAP diagnostics**.

**Never return raw diagnostic messages** to end users if they expose DNs, OU layout, or internal data. Public APIs should return safe messages, while controlled logs retain request ID, LDAP code, and root cause.

## 3. objectClass, Schema, MUST/MAY, and the Structural Chain

An LDAP entry is not a schemaless JSON document. Each entry has **objectClass** values; schema definitions govern **required attributes (MUST)**, **allowed attributes (MAY)**, data syntaxes, matching rules, and multiplicity constraints.

Example user entry following an objectClass inheritance chain:

~~~text
top (ABSTRACT)
  └── person (STRUCTURAL)
        └── organizationalPerson (STRUCTURAL)
              └── inetOrgPerson (STRUCTURAL)
~~~

Key facts:

- An **inetOrgPerson** entry belongs to the inheritance chain **person → organizationalPerson → inetOrgPerson**. The listed objectClasses must form **one valid structural superclass chain**, not three unrelated structural types.
- **person** has MUST attributes **cn** and **sn**. An inetOrgPerson entry must satisfy those inherited requirements.
- **mail** is typically permitted by inetOrgPerson; **description** is typically inherited from a parent class. Whether a specific value can be written also depends on syntax and ACLs.
- An attribute can be written validly only if permitted on the entry's schema via **MUST/MAY**, compatible auxiliary classes, or a **DIT content rule**.
- An entry cannot simultaneously be an **inetOrgPerson** and add an unrelated structural class like **groupOfNames** just to gain the **member** attribute. Structural changes must respect the structural chain rules.
- **AUXILIARY objectClasses** can add allowed attributes, but attaching them is still governed by schema/DIT content rules and server policy. Not every auxiliary class may be attached to any entry.

### 3.1. MUST and MAY Do Not Tell the Whole Permission Story

| Question | Who Decides? |
| --- | --- |
| Is **sn** mandatory for person? | Schema/objectClass **MUST** |
| Is **mail** allowed on inetOrgPerson? | Schema/objectClass **MAY**, content rule |
| Does the attribute value have valid syntax? | Attribute syntax, matching, and server constraints |
| Is user reader allowed to change mail? | Server-side ACL/security policy |
| Is the application allowed to edit this user's email? | Business-layer authorization |

**A schema-valid attribute can still be denied by ACLs.** Conversely, even a lab admin account should not be assumed able to create schema-invalid entries—admin rights do not override valid data definitions.

## 4. Preparing LDIF Data for Reproduction

In a lab directory, suppose suffix **dc=lab,dc=example** and branch **ou=people** already exist. Sample user entry:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
description: Demo record
~~~

If creating entries from scratch, **create parents before children** and verify root/OUs do not collide. Example standalone OU declaration:

~~~ldif
dn: ou=people,dc=lab,dc=example
objectClass: top
objectClass: organizationalUnit
ou: people
~~~

Do not re-import the OU if it already exists, or the server will return **entryAlreadyExists (68)**. The suffix and admin bind DN must be provisioned properly outside these illustrative commands.

When testing ACLs, prepare **two separate accounts**:

| Identity | Illustrative Permissions |
| --- | --- |
| **uid=reader,ou=services,...** | Search/read under ou=people, **cannot Modify** |
| **uid=writer,ou=services,...** | Search/read and Modify approved lab attributes |

These accounts only exist if you create them and assign matching ACLs; this lesson **does not assume the server creates them automatically**. Do not run all examples as rootDN and inadvertently skip ACL testing.

### 4.1. Setting Variables for ldapsearch/ldapmodify

Example with the OpenLDAP command-line client in Bash:

~~~bash
export LDAP_URI='ldaps://ldap.lab.example:636'
export BASE_DN='dc=lab,dc=example'
export PERSON_DN='uid=linh,ou=people,dc=lab,dc=example'
export READER_DN='uid=reader,ou=services,dc=lab,dc=example'
export WRITER_DN='uid=writer,ou=services,dc=lab,dc=example'
~~~

Use **-W** to enter passwords interactively and **LDAPS/StartTLS** with certificate validation. Never put **-w password** in shell history or disable certificate verification just because a command fails to connect.

## 5. Reproducing objectClassViolation (65): Deleting a Required Attribute

This is easy to verify because **sn** is a MUST attribute on objectClass **person**, inherited by **inetOrgPerson**.

Prepare **remove-sn.ldif**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
delete: sn
~~~

Run in the **lab directory** using a writer with modify rights:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f remove-sn.ldif
~~~

Typical output if the writer is authorized and the server enforces schema:

~~~text
ldap_modify: Object class violation (65)
additional info: ... missing required attribute sn ...
~~~

The diagnostic message on line two is only an illustration, not a guaranteed string across all OpenLDAP/AD versions. **If reader runs the same command and gets 50**, that makes sense: **ACLs can reject the request before schema checks run**. To isolate code 65, test with an authorized writer in the lab and confirm the entry still retains **sn** after rejection.

### 5.1. Why Not Fix This by Removing objectClass `person`?

**inetOrgPerson** inherits from **organizationalPerson** and **person**, so arbitrarily stripping parent objectClasses cannot validly remove MUST constraints. The server may preserve/validate the class hierarchy automatically or reject structural class edits with code **69**. The proper fix is **do not delete the last `sn`**, or if business rules require a different object type, perform provisioning/migration according to directory schema and capabilities.

### 5.2. Restoring a Required Attribute

If an entry is missing data in an environment populated inaccurately by another process, use **REPLACE sn** to restore a valid value when authorized:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: sn
sn: Nguyen
~~~

Do not fill `sn` with a dummy string just to satisfy the schema; use accurate domain data and follow identity governance policies.

## 6. Reproducing an Attribute Disallowed by objectClass

Suppose the application attempts to add the **member** attribute (typically for groups) directly onto an **inetOrgPerson** entry:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
add: member
member: uid=an,ou=people,dc=lab,dc=example
~~~

If the schema defines **member** yet the entry's objectClasses forbid it, the server typically returns:

~~~text
ldap_modify: Object class violation (65)
additional info: attribute 'member' not allowed
~~~

**Never attach groupOfNames to person to dodge the error**, since they are unrelated structural classes. Instead:

1. To add a **group member**, update the **groupOfNames** entry under **ou=groups** via its **member** attribute.
2. To store a **business relationship on a person**, pick an already-permitted attribute or follow schema governance to extend with a suitable auxiliary class if supported by the server.
3. If Java mapping accidentally emits an attribute outside the schema, **fix the mapping/DTO/update request**—do not extend the schema just to absorb every Java field.

### 6.1. Semantically Valid Group Entry Example

~~~ldif
dn: cn=developers,ou=groups,dc=lab,dc=example
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=lab,dc=example
~~~

For `groupOfNames`, **cn** and **member** are typically MUST attributes. Consequently, deleting the last member without supplying a replacement can also trigger **objectClassViolation (65)**. If empty groups are required, choose a matching group objectClass/schema supported by the directory rather than violating groupOfNames MUST rules.

## 7. Invalid Schema: Codes 17, 19, and 21

The schema errors below differ from an attribute that is defined yet **not included in the objectClass MAY/MUST list**.

### 7.1. undefinedAttributeType (17): Attribute Name Does Not Exist

Example misspelled attribute name:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
add: mailll
mailll: linh.work@lab.example
~~~

If the server has no schema definition for **mailll**, it returns **undefinedAttributeType (17)**. Fix the typo to **mail** rather than adding write permissions or registering schema for a typo.

### 7.2. constraintViolation (19): SINGLE-VALUE / Constraint Violation

Some attributes are defined as **SINGLE-VALUE**. Attempting to add a second value or REPLACE with multiple values causes the server to return **constraintViolation (19)**.

General example:

~~~text
AttributeType x-demo-single-value (SINGLE-VALUE)
Current value: alpha
Request: ADD beta
Typical expectation: constraintViolation (19)
~~~

**x-demo-single-value** is purely illustrative, not a standard attribute present in every directory. In a real lab, pick a single-valued attribute **already permitted by the entry's schema** that the user can write, and verify on your server. If an identical value already exists, the server may return **attributeOrValueExists (20)** instead of code 19.

### 7.3. invalidAttributeSyntax (21): Value Violates Syntax

For example, a schema attribute typed as **Generalized Time** or **Integer** expects strings conforming to that syntax. Passing wrong type/syntax returns **invalidAttributeSyntax (21)**.

~~~text
Attribute declared with Generalized Time syntax:
  20261126123000Z       -> valid timestamp representation example
  tomorrow              -> not a valid Generalized Time

Attribute with Integer syntax:
  120                   -> valid integer example
  one hundred twenty    -> invalid
~~~

**Never assume every timestamp-named attribute is directly writable.** Operational attributes like **createTimestamp/modifyTimestamp** are usually server-managed and rejected as non-user-modifiable, even if the string matches syntax.

### 7.4. Distinguishing Schema Types from Java Types

A Java **String** field does not make every string valid in LDAP. Conversely, binary attributes such as Active Directory's **objectGUID** must be handled as **byte[]** and cannot be assigned arbitrary strings. When errors occur, inspect **schema attributeTypes**, **ODM converters**, multiplicity, and encoding—not just the Java entity field types.

## 8. objectClassModsProhibited (69): Do Not Alter Structural Classes Like Ordinary Attributes

Under the LDAP model (RFC 4512), an entry's structural object class is established through a superclass chain and **cannot be changed** like editing mail or description. Thus, a request attempting to turn an **inetOrgPerson** entry directly into a **groupOfNames** via LDAP Modify is rejected with **objectClassModsProhibited (69)** or a related schema error.

Example illustrating what not to do:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: objectClass
objectClass: top
objectClass: groupOfNames
~~~

This is an **anti-pattern example**—do not run it against production data. It also omits groupOfNames MUST attributes and violates structural entry type semantics. The right approach is **creating a separate group entry** with proper DN, objectClass, MUST attributes, and permissions—not mutating a person into a group.

**Adding a valid auxiliary class** is different from changing a structural class. Attaching auxiliary classes depends on **DIT content rules/schema** and server policy; verify server capabilities and update validly step by step.

## 9. ACLs: Read Access Does Not Imply Update Access

**Access Control Lists (ACLs)** govern permissions on LDAP entries and attributes based on the **bound** identity. A service account may be permitted to **search/read** users under **ou=people** while being denied all Modify operations.

~~~mermaid
sequenceDiagram
    participant App as Spring / reader bind
    participant LDAP as LDAP server
    App->>LDAP: Bind as uid=reader,...
    LDAP-->>App: Bind success
    App->>LDAP: Search (uid=linh)
    LDAP-->>App: Entry cn,mail
    App->>LDAP: Modify REPLACE mail=...
    LDAP-->>App: insufficientAccessRights (50)
    Note over App,LDAP: Successful Search does not prove Modify rights
~~~

### 9.1. Testing the Same Bind DN with Two Different Operations

Read the entry as reader:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$PERSON_DN" -s base \
  '(objectClass=*)' dn objectClass uid cn sn mail
~~~

File **change-mail.ldif** to modify a **schema-permitted attribute**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: mail
mail: linh.new@lab.example
~~~

Try with reader:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -f change-mail.ldif
~~~

If the lab grants reader read/search but not write, the typical result is:

~~~text
ldap_modify: Insufficient access (50)
~~~

Next, in the lab only and when authorized, test the **same file on the same endpoint** with writer:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f change-mail.ldif
~~~

If writer has Modify rights on mail and the data is valid, the request succeeds. This comparison proves the issue lies in **identity/ACLs** rather than repeatedly altering schema or adding objectClasses.

### 9.2. ACLs Can Also Hide Entries or Attributes

Depending on server and policy, lacking **search/read** rights causes the client **not to see the entry** or attribute at all rather than always returning code 50. Therefore:

- **An empty Search** does not prove the entry does not exist.
- **A Search returning an entry without mail** does not prove mail was never populated.
- **Modify returning 50** indicates insufficient privileges for the operation, though some LDAP products emit product-specific messages/policies.
- **A successful Bind** only verifies authentication; it grants no default Modify rights.

To analyze, compare **the exact same host, base DN, filter, scope, and attribute list** between reader and an authorized diagnostic account in the lab. Never drop admin credentials into production apps just to make errors disappear.

### 9.3. OpenLDAP ACLs and Active Directory Differ

In OpenLDAP, ACLs are usually defined with **access to ... by ...** rules and access levels like **read/write**, where rule ordering and attribute scope matter significantly. A directory can set ACLs on the **ou=people** subtree, specific attributes, or specific identities.

In **Active Directory Domain Services**, permissions involve **security descriptors**, inheritance, and extended rights per object/attribute class. An object in AD also has **system-managed/systemOnly** attributes that the server rejects even when an account can edit other attributes. Never copy OpenLDAP ACL assumptions verbatim onto AD expecting identical behavior.

The crucial questions are: **Who is binding? Which DN is being written? Which attribute is changing? Which server enforces the rule?**

## 10. Inspecting the Real Schema Before Changing objectClass

Never infer schema solely from Java field names or an architecture diagram. The same objectClass name can behave differently across directories with different **schema extensions**, **DIT content rules**, policies, and schema read permissions.

### 10.1. Finding the `subschemaSubentry` of the Failing Entry

On LDAP servers supporting LDAPv3 subschema discovery, query the entry itself for the **operational attribute subschemaSubentry**:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$PERSON_DN" -s base \
  '(objectClass=*)' dn objectClass subschemaSubentry
~~~

For example, a server might return:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
subschemaSubentry: cn=Subschema
~~~

**cn=Subschema is only an example**; do not hardcode this DN for all servers. If **subschemaSubentry** is not returned, check server support/ACLs and the schema location provided by your administrator. Some AD servers store schema in a separate naming context.

Assuming the actual response returns **cn=Subschema**, read it:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b 'cn=Subschema' -s base \
  '(objectClass=*)' objectClasses attributeTypes
~~~

Schema output can be huge. Do not dump the entire output into application logs; extract definitions for **inetOrgPerson**, **person**, **mail**, **sn**, **member**, or whichever attribute was rejected.

### 10.2. Reading an `objectClass` Definition

Example **illustrating schema structure**, not verbatim output from a specific LDAP server:

~~~text
objectClasses: (
  class-OID
  NAME 'person'
  SUP top
  STRUCTURAL
  MUST ( cn $ sn )
  MAY ( userPassword $ telephoneNumber $ description $ seeAlso )
)
~~~

| Component | What to Understand |
| --- | --- |
| **NAME / OID** | Standard name and identifier of the class |
| **SUP** | Superclass; constraints are inherited |
| **STRUCTURAL** | Class defining entry type, part of the structural superclass chain |
| **AUXILIARY** | Class adding extra attributes, subject to content rules |
| **MUST** | Mandatory attributes that must be present |
| **MAY** | Permitted but optional attributes |
| **attributeTypes** | Syntax, matching rules, single/multi-value, and other attribute traits |

An attribute may be defined on the server yet **absent from the entry's valid MUST/MAY set**. Seeing its name in **attributeTypes** alone is not enough to conclude updates are allowed.

### 10.3. Active Directory Has Its Own Schema and Rights

With AD DS, fetch **schemaNamingContext** from Root DSE:

~~~bash
ldapsearch -LLL -x -H 'ldaps://dc1.corp.example.com:636' \
  -D 'CN=LDAP Reader,OU=Service Accounts,DC=corp,DC=example,DC=com' -W \
  -b '' -s base '(objectClass=*)' schemaNamingContext defaultNamingContext
~~~

This only shows **how to discover naming context DNs**; it does not guarantee reader can inspect the full schema or alter ACLs. In AD, attributes like **objectGUID**, **whenCreated**, or system-managed attributes cannot be modified directly by clients; the server may return **53**, **50**, or related codes depending on operation and policy.

## 11. Spring Data LDAP: `@Entry` and Field Mappings That Cause Errors

Spring Data LDAP uses **Spring LDAP ODM**. Entities are annotated with **@Entry** to declare objectClasses, **@Id** to map the **DN**, **@Attribute** for attribute names, and **@Transient** to skip non-persisted fields.

Example mapping matching an inetOrgPerson user:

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
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Transient
    private String displayLabelForUi;

    // No-arg constructor and getters/setters omitted.
}
~~~

With Spring Boot configuration:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.lab.example:636"
    base: "dc=lab,dc=example"
    username: "uid=reader,ou=services,dc=lab,dc=example"
    password: "${LDAP_BIND_PASSWORD}"
~~~

**@Entry(base = "ou=people")** is a DN relative to **spring.ldap.base**. **@Id Name dn** represents the entry's DN; it is **not** a JPA auto-incrementing numeric key. **@Transient** is critical when a field exists only for display or computation rather than as an LDAP attribute.

### 11.1. Wrong Attribute Name Even When Java Compiles

Mapping error example:

~~~java
// Wrong: server schema has 'mail', not 'mailll'.
@Attribute(name = "mailll")
private String email;
~~~

When ODM tries to write **mailll**, the server returns **undefinedAttributeType (17)**. Clean Java compilation does not validate LDAP schemas. Fix the annotation to **mail**; do not add permissions or register a new attribute for a typo.

### 11.2. Missing objectClass in Mapping

A real entry has:

~~~text
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
~~~

Yet the Java class only declares:

~~~java
@Entry(objectClasses = {"top", "person"}, base = "ou=people")
~~~

This affects more than writes: under ODM matching rules, the declared classes control how entries are recognized and mapped. When creating a new entry, ODM writes the declared objectClasses and may **fail to create the intended inetOrgPerson type** needed by the application. Declare objectClasses matching the mapped attributes and real entry type. Never guess class names if the actual schema differs.

### 11.3. `Repository.save` Does Not Bypass Schema or ACLs

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

Invocation:

~~~java
DirectoryPerson person =
    personRepository.findByUid("linh").orElseThrow();
person.setEmail("linh.new@lab.example");
personRepository.save(person);
~~~

Assuming matching setters and configured repository: the read may succeed with reader, yet **save** still fails with **insufficientAccessRights (50)** if the same ContextSource binds as a read-only account. It can also trigger schema errors if mapping sends invalid attributes or clears/deletes a required field.

Never assume **save()** "safely overwrites the whole entry" or prevents lost updates. When updating a single attribute, using **LdapTemplate.modifyAttributes** with a clean delta makes the operation sent to the server explicit.

## 12. LdapTemplate: Isolating a Failing `ModificationItem`

**LdapTemplate.modifyAttributes(Name/String, ModificationItem[])** submits a list of changes for a DN; specify **ADD_ATTRIBUTE**, **REPLACE_ATTRIBUTE**, or **REMOVE_ATTRIBUTE** to control the exact modification.

Example updating just the schema-allowed **mail** attribute:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonMailWriter {
    private final LdapTemplate ldapTemplate;

    public PersonMailWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeMail(String newMail) {
        ModificationItem replace = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", newMail)
        );

        // ContextSource base = dc=lab,dc=example.
        ldapTemplate.modifyAttributes(
            "uid=linh,ou=people",
            new ModificationItem[]{replace}
        );
    }
}
~~~

Preconditions for success: **newMail** obeys server-accepted format/policy, the entry exists, the bind identity has write permission on mail, and no other server constraints forbid it. Before calling, the service must **authorize the caller**, validate business input, and bound permitted changes.

### 12.1. Reading, Changing a Value, and Sending the Diff via `DirContextOperations`

Another approach:

~~~java
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonDescriptionUpdater {
    private final LdapTemplate ldapTemplate;

    public PersonDescriptionUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeDescription(String newDescription) {
        DirContextOperations context =
            ldapTemplate.lookupContext("uid=linh,ou=people");
        context.setAttributeValue("description", newDescription);
        ldapTemplate.modifyAttributes(context);
    }
}
~~~

This assumes the LDAP account has read permission on **description** and write permission on the entry. **lookupContext** captures initial attribute state so Spring LDAP computes the **ModificationItem** diff. Avoid accidentally adding a UI-only field in ODM or altering unrelated attributes when you only mean to update description.

### 12.2. An LDAP Modify Must Remain Valid After Applying All Changes

Under LDAPv3, **a single ModifyRequest on one entry** is processed atomically by the server: either every modification in the request succeeds, or none are applied.

Example:

~~~java
ModificationItem[] modifications = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "linh.new@lab.example")
    ),
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("sn")
    )
};
ldapTemplate.modifyAttributes(
    "uid=linh,ou=people",
    modifications
);
~~~

This is an **intentionally failing snippet** inside a method that has `ldapTemplate` and imports **BasicAttribute/DirContext/ModificationItem**. Even though mail is valid, removing the last **sn** causes the entire ModifyRequest to be rejected with **65**. **Never assume mail was updated simply because the first modification in the array was valid**.

Conversely, if the application issues **two separate ModifyRequests**, the first may succeed while the second fails; they do not form a single transaction.

### 12.3. Avoid REPLACE on All Multi-Valued Entries When Changing One Item

To add a single DN to **groupOfNames.member**:

~~~java
ModificationItem addOne = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute(
        "member",
        "uid=an,ou=people,dc=lab,dc=example"
    )
);
ldapTemplate.modifyAttributes(
    "cn=developers,ou=groups",
    new ModificationItem[]{addOne}
);
~~~

This is an ADD delta, avoiding reading a stale snapshot and REPLACE-ing the whole member set under concurrent writers. It remains subject to **schema/ACLs** and may return **20** if the member is already present.

## 13. How JNDI and Spring LDAP Translate Errors

At the Java JNDI layer, **DirContext.modifyAttributes(...)** throws **javax.naming.NamingException** and its subclasses. **LdapTemplate** translates these into the **org.springframework.ldap** runtime exception hierarchy, while preserving the underlying cause and LDAP codes as vital diagnostic clues.

| Common JNDI Exception | Common Spring LDAP Exception | Notes |
| --- | --- | --- |
| **javax.naming.directory.SchemaViolationException** | **org.springframework.ldap.SchemaViolationException** | Usually code 65 or schema restriction |
| **javax.naming.NoPermissionException** | **org.springframework.ldap.NoPermissionException** | Permission failure, usually code 50 |
| **javax.naming.NameNotFoundException** | **org.springframework.ldap.NameNotFoundException** | DN/base does not exist or is hidden |
| **javax.naming.AuthenticationException** | **org.springframework.ldap.AuthenticationException** | Bind credentials |
| **javax.naming.directory.InvalidAttributeIdentifierException** | **org.springframework.ldap.InvalidAttributeIdentifierException** | Invalid/unrecognized attribute name |
| **javax.naming.directory.InvalidAttributeValueException** | **org.springframework.ldap.InvalidAttributeValueException** | Invalid attribute value |
| **javax.naming.directory.AttributeInUseException** | **org.springframework.ldap.AttributeInUseException** | Attribute/value already present on ADD |
| **javax.naming.CommunicationException** | **org.springframework.ldap.CommunicationException** | Network, TLS, timeout, or connection error |

**Do not treat this table as a strict 1-to-1 result code mapping across every JNDI provider/server.** For instance, a server may use code 53 for vendor-specific policies, and translation may fall back to a broader exception type. For exact classification, inspect the **diagnostic message/cause chain** or low-level SDK result code, and verify on your target directory.

### 13.1. Catching Schema and ACL Categories Separately

~~~java
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.LdapTemplate;

public final class SafeMailUpdateService {
    private final LdapTemplate ldapTemplate;

    public SafeMailUpdateService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeMail(String newMail) {
        try {
            // Create mail ModificationItem as in section 12.
            var change = new javax.naming.directory.ModificationItem(
                javax.naming.directory.DirContext.REPLACE_ATTRIBUTE,
                new javax.naming.directory.BasicAttribute("mail", newMail)
            );
            ldapTemplate.modifyAttributes(
                "uid=linh,ou=people",
                new javax.naming.directory.ModificationItem[]{change}
            );
        } catch (SchemaViolationException ex) {
            throw new DirectoryDataRejectedException(
                "LDAP rejected update against the directory schema", ex);
        } catch (NoPermissionException ex) {
            throw new DirectoryWriteForbiddenException(
                "LDAP writer lacks permission for the target entry", ex);
        }
    }

    public static final class DirectoryDataRejectedException
            extends RuntimeException {
        public DirectoryDataRejectedException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static final class DirectoryWriteForbiddenException
            extends RuntimeException {
        public DirectoryWriteForbiddenException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

These two domain exceptions only illustrate **error categorization**. If the server returns **invalidAttributeSyntax (21)** via another subclass, the service must handle that too. Never catch generic **Exception** and return **false** or an empty list, which disguises schema/ACL failures as normal "no data" outcomes.

### 13.2. What Should and Should Not Be Logged

| Safe for Controlled Internal Logs | Never Log |
| --- | --- |
| Request/trace ID, operation type (MODIFY/ADD/DELETE) | Passwords, tokens, SECURITY_CREDENTIALS |
| Approved logical endpoint and environment | Unnecessary personal user data |
| Masked target DN when sensitive | Full entries or confidential attributes |
| Modified attribute name, delta type ADD/REPLACE/REMOVE | Raw LDIF containing secrets or sensitive identifiers |
| LDAP result code, exception class, relevant cause | Raw stack traces/internal DNs in HTTP responses |
| Latency and retry count | Full JNDI environment dumps |

With Spring Boot, you can narrowly raise log levels in the lab:

~~~yaml
logging:
  level:
    org.springframework.ldap: DEBUG
    org.springframework.data.ldap: DEBUG
~~~

This does **not guarantee every version logs detailed LDAP ModifyRequests**; some operations omit attributes/values intentionally. Never enable debug/trace logging that risks leaking sensitive data in production, or capture decrypted TLS packets just to inspect an error code.

## 14. Step-by-Step Diagnostic Workflow to Avoid Wrong Fixes

~~~mermaid
flowchart TD
    A["Update from repository/LdapTemplate fails"] --> B["Capture LDAP result code, operation, DN, bind identity"]
    B --> C{"Code 65/17/19/21/69?"}
    C -->|Yes| D["Read current entry + objectClass + subschema"]
    D --> E["Check MUST/MAY, syntax, SINGLE-VALUE, structural class"]
    C -->|No| F{"Code 50 or suspected ACL?"}
    F -->|Yes| G["Run identical Modify with service bind and approved writer"]
    G --> H["Compare ACLs on DN/attribute/operation"]
    F -->|No| I["Check codes 32/34/49/53, endpoint, and cause"]
    E --> J["Fix mapping/value/provisioning properly"]
    H --> K["Adjust least-privilege permissions if approved"]
    I --> L["Resolve code-specific root cause"]
    J --> M["Integration test + readback verification"]
    K --> M
    L --> M
~~~

**Recommended workflow:**

1. **Identify the failing operation:** repository `save`, `update`, `bind`, `rebind`, or `modifyAttributes`? Is it accidentally creating a new entry instead of updating an existing one?
2. **Verify endpoint and bind DN:** right environment, server node, suffix, and TLS. Check which account type (reader/writer) ContextSource actually uses.
3. **Record LDAP code and exception type:** separate **65**, **17**, **21**, **19**, **50**, **69** from **32**, **34**, **49**.
4. **Verify final DN:** ContextSource base may be appended to relative DNs in LdapTemplate; do not pass a full DN and duplicate the suffix.
5. **Read the current entry:** request **dn, objectClass**, and relevant attributes using the exact bind identity; verify entry visibility.
6. **Inspect the real schema:** examine **subschemaSubentry**, objectClass definitions, inherited MUST/MAY, attributeTypes, SINGLE-VALUE, and syntax.
7. **Isolate ModificationItems:** test one valid modification at a time in the lab to pinpoint the offending attribute; never experiment on real data.
8. **Compare ACLs:** if reader is denied on the same DN and valid mail change that succeeds for an authorized writer, inspect permission policies.
9. **Fix the true root cause:** mapping typo, syntax error, missing MUST, structural chain, ACL, or endpoint. Do not default to escalating privileges endlessly.
10. **Write a regression test** against a suitable directory; verify both rejected errors and valid updates.

### 14.1. Separating Schema Errors from Permission Errors via Controlled Comparison

If **remove-sn.ldif** returns code 50 for reader, that **does not prove `sn` is not a MUST attribute**. To observe code 65, run the same request with an authorized writer in the lab. Conversely, if **change-mail.ldif** returns 50 for reader and succeeds for writer, evidence points to ACLs rather than schema.

**Never change the LDIF file, bind account, endpoint, and server version all at once** during comparison, or you will not know which variable changed the outcome.

## 15. Scenario Reference: From Symptom to Resolution

| Scenario | Typical Symptom | Resolution Path |
| --- | --- | --- |
| Mapper writes **mailll** instead of mail | 17, invalid attribute identifier | Fix `@Attribute(name="mail")` |
| Deleting last **sn** of inetOrgPerson | 65 | Keep a valid sn; never delete MUST attributes |
| Writing **member** to inetOrgPerson entry | 65 | Write to groupOfNames or use appropriate schema |
| Adding **groupOfNames** onto structural person class | 65/69 or server-specific error | Do not arbitrarily alter structural chain; create proper entry type |
| Assigning multiple values to SINGLE-VALUE attribute | 19 | Provide a single value or follow workflow/schema change process |
| Invalid integer/time syntax | 21 | Validate type/format and converter |
| ADDing a value already present | 20 | Handle idempotency or apply proper duplicate policy |
| REMOVing a value already absent | 16 | Re-read and handle race/state preconditions |
| Reader search succeeds, Modify fails | 50 | Request targeted attribute write rights; never escalate to admin |
| Updating **objectGUID/modifyTimestamp** in AD | Likely 53/50 or policy code | Never write system-managed attributes |
| **NameNotFoundException** on DN change | 32 | Check relative base, move/rename, ACLs |
| LDAP returns success, app reads stale data | Stale replica, wrong endpoint, or ACL hides attribute | Check read/write paths and replication |
| Single Modify has one valid and one schema-invalid change | Entire Modify rejected | Fix the invalid modification; do not assume partial commit |

## 16. Integration Testing Schema and ACLs

**Mocking repositories or DirContext** verifies Java branching but never reproduces **MUST/MAY, schema, result code 65, ACLs, or replication**. Use an embedded directory where appropriate for lightweight unit/integration checks, and add tests against **real OpenLDAP or AD DS in a lab** when server-specific behavior matters.

### 16.1. Required Test Matrix

| Case | Operation | Expected Outcome |
| --- | --- | --- |
| Write valid mail as writer | REPLACE mail | Success |
| Write mail as read-only reader | REPLACE mail | 50 or equivalent authorization denial |
| Delete last sn as writer | REMOVE sn | 65 when schema is enforced |
| Add member onto person | ADD member | 65 when member is disallowed by entry schema |
| Use non-schema attribute name | ADD mailll | 17 |
| Violate syntax | Write invalid format to allowed attribute | 21 or matching policy code |
| Add duplicate value | ADD existing member/email | 20 depending on schema/matching |
| Attempt structural objectClass change | REPLACE objectClass | 69/65 or server-specific code |
| Wrong DN | Modify targets missing entry | 32, not a schema error |
| Read-only due to replication/policy | Modify via read-only endpoint | Behavior depends on topology/server |
| One request with two ModificationItems | Valid mail edit + delete sn | No partial application |
| After fixing mapping | Use proper mail/sn/objectClass | Update succeeds, readback matches |

### 16.2. JUnit Example for a MUST Violation

The illustrative code below assumes a **Spring Boot test** initialized with a lab LDAP directory enforcing person/inetOrgPerson schema, an **LdapTemplate** bean, and a bind identity authorized to Modify. It intentionally removes **sn** and asserts server rejection:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.LdapTemplate;

import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
class SchemaValidationIntegrationTest {
    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void removingRequiredSurnameIsRejected() {
        ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("sn")
        );

        assertThrows(SchemaViolationException.class, () ->
            ldapTemplate.modifyAttributes(
                "uid=linh,ou=people",
                new ModificationItem[]{remove}
            )
        );
    }
}
~~~

If the test throws **NoPermissionException** instead of SchemaViolationException, first verify **the test writer has write permission**. If an embedded directory does not enforce schema strictly enough, the test may not reproduce code 65 like OpenLDAP does. Never relax the assertion to "any exception passes", as that hides unrelated failures.

### 16.3. Testing Authorization Independently

Do not reuse writer as reader in the same test and conclude ACLs work. Configure two separate **ContextSource** or **LdapTemplate** beans using their respective provisioned bind DNs and secrets. Idea:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ldap.NoPermissionException;

import static org.junit.jupiter.api.Assertions.assertThrows;

// In the test, bean ldapTemplateReader is bound as the real reader.
@Test
void readOnlyAccountCannotChangeMail() {
    assertThrows(NoPermissionException.class, () ->
        ldapTemplateReader.modifyAttributes(
            "uid=linh,ou=people",
            new javax.naming.directory.ModificationItem[]{
                new javax.naming.directory.ModificationItem(
                    javax.naming.directory.DirContext.REPLACE_ATTRIBUTE,
                    new javax.naming.directory.BasicAttribute(
                        "mail", "blocked@lab.example")
                )
            }
        )
    );
}
~~~

This snippet is a **test method body requiring an injected `ldapTemplateReader` bean** and a dedicated ACL environment; it is not a standalone compilable Java file. Expecting **NoPermissionException** applies when a real OpenLDAP lab returns code 50 and Spring LDAP translates it as expected; on other servers, check the result code and policy before locking in the assertion.

### 16.4. Ensuring Tests Leave No Corrupt Data

- Run against a **lab directory**; never intentionally delete `sn` or change objectClasses in production.
- Seed fixtures in **parent-before-child DN order**, and clean up test data afterward if the server persists state.
- Target **a single explicit endpoint** in schema/ACL tests to avoid replica divergence.
- Configure timeouts, enable TLS, and validate certificates for the environment.
- After a rejected Modify, re-read the entry to confirm existing attributes remain intact.
- For multi-writer flows, test **lost update** risks separately; schema/ACLs do not replace optimistic concurrency.

## 17. Differences Between OpenLDAP and Active Directory During Diagnostics

LDAPv3 principles are fairly uniform, yet **schemas, ACLs, and certain policies** differ considerably across servers:

| Aspect | OpenLDAP | Active Directory DS |
| --- | --- | --- |
| **Schema** | objectClasses/attributeTypes in subschema and admin config | Schema naming context, classSchema/attributeSchema |
| **Permissions** | ACLs via `access to` / `olcAccess`, read/write/entry/children levels | Security descriptors, inherited ACEs, per-object/attribute rights |
| **Operational attributes** | e.g., entryUUID, createTimestamp, modifyTimestamp | objectGUID, whenCreated, uSNChanged, and system-managed attributes |
| **Error reporting** | Usually RFC resultCode and slapd diagnostic text | Often includes Microsoft-specific subcodes/diagnostics |
| **Changing objectClass** | Structural chain per LDAP schema; often code 69 | System/schema policy specific; many structural edits disallowed |
| **Replication** | Depends on OpenLDAP topology and sync provider | Multi-domain-controller replication and domain-scoped rights |

Never take an **inetOrgPerson** test LDIF from OpenLDAP into AD assuming OU layout, bind DN, ACLs, and objectClasses match identically. With AD, identify **defaultNamingContext**, actually supported classes/attributes, and service account privileges. An AD policy error can resemble a schema violation while returning **unwillingToPerform (53)**, so read diagnostics rather than relying on a naive mapping table.

## 18. Common Anti-Patterns to Avoid

1. **Switching to an admin account to bypass code 50:** breaks least privilege and hides ACL bugs. Only use elevated rights in authorized labs for diagnostics.
2. **Disabling schema checking:** puts the directory in an invalid state and breaks other LDAP clients.
3. **Adding every objectClass to the entity:** does not guarantee validity; creates invalid structural chains or references unsupported classes.
4. **Attaching arbitrary auxiliary classes:** DIT content rules may forbid them, and schema extensions require governance.
5. **Putting dummy values into `sn`/`cn`:** satisfies MUST at the cost of corrupting identity data quality.
6. **Changing schema just for a Java attribute typo:** check typos and mappings first.
7. **REPLACE-ing all attributes just to edit `mail`:** increases concurrent lost-update risk or accidentally deletes MUST attributes.
8. **Returning empty lists on all errors:** schema violations and ACL denials are not empty search results.
9. **Retrying indefinitely on codes 65/50:** these are persistent errors that will not self-heal on identical retries.
10. **Assuming a read timeout means Modify did not apply:** the server may have applied the update before the response was lost.

### 18.1. What to Do When a Modify Request Times Out

After sending Modify, a connection drop can happen **after the server has written** but before the client receives the response. Therefore, never blindly resend an **ADD/REPLACE/DELETE** without verifying server state first, especially when multiple writers touch the same entry.

Re-read from a reliable source, inspect current data, and apply appropriate idempotency or conditional update rules. When old values must be protected, use **LDAP Assertion Control** on servers that support it; it is distinct from schema validation and ACLs.

## 19. Practice Lab and Review Questions

### 19.1. Ordered Hands-On Lab

1. Create a suffix and **ou=people**, import an inetOrgPerson entry for Linh satisfying MUST `cn`/`sn` on a lab LDAP server.
2. Create reader/writer accounts with ACLs separating read and write privileges.
3. Run **ldapsearch** to confirm the entry exists and record its objectClass/attribute list.
4. Submit **remove-sn.ldif** as writer. Record the resultCode and entry state after rejection.
5. Submit LDIF adding **member** to the person entry. Observe the objectClass error when the schema defines member but the entry forbids it.
6. Submit LDIF adding undeclared **mailll**. Contrast code 17 with code 65.
7. Submit **change-mail.ldif** as reader, then writer; compare code 50 and success.
8. Query **subschemaSubentry** and locate definitions for person/inetOrgPerson and relevant attributeTypes.
9. Fix entity `@Entry/@Attribute` mappings to match the directory; implement an update via LdapTemplate.
10. Write integration tests for code 65, code 50, and valid mail updates. Re-read data after each case.
11. Test a wrong-DN case returning 32 so schema violations are never confused with NameNotFoundException.
12. Summarize findings in a table: **request → bind identity → code → root cause → fix**.

### 19.2. Review Questions

1. How does **objectClass** differ from **attributeType** and **ACL**?
2. Why must an inetOrgPerson entry normally contain **cn** and **sn**?
3. If adding **member** onto a person returns code 65, should you add **groupOfNames** to objectClass? Why or why not?
4. How does **undefinedAttributeType (17)** differ from **objectClassViolation (65)**?
5. When do you receive **constraintViolation (19)** or **invalidAttributeSyntax (21)**?
6. Why does a successful **ldapsearch** not prove the bind account has Modify permissions?
7. Why might deleting `sn` return 50 for reader yet 65 for writer?
8. What are **subschemaSubentry** and the **objectClasses/attributeTypes** attributes used for?
9. What purposes do **@Entry**, **@Attribute**, **@Id**, and **@Transient** serve in Spring LDAP ODM?
10. When an LDAP ModifyRequest contains two ModificationItems—one valid and one schema-invalid—can the server commit half of it?
11. How should schema/ACL errors be caught so neither DNs nor secrets leak into HTTP responses?
12. Why must you not assume an update never occurred after a Modify read timeout?

## 20. Summary

**Failed LDAP updates** are not always caused by calling `save` improperly. **objectClass** governs entry type and **MUST/MAY** attribute sets; **schema** defines syntax, multiplicity, and additional constraints; **ACLs** decide which identity may read or write specific entries and attributes. Before fixing anything, retrieve the **actual LDAP result code** and separate the main categories:

- **65 / 69**: invalid entry structure or prohibited objectClass modification.
- **17 / 19 / 21**: undefined attribute, constraint violation, or invalid syntax.
- **50**: insufficient write permissions; never solved by increasing timeouts, changing objectClasses, or casually switching to admin.
- **32 / 34 / 49**: DN or authentication issues requiring separate investigation.

In Spring Data LDAP, **repositories and ODM never override directory server rules**. Inspect mappings, use **LdapTemplate.modifyAttributes** to isolate deltas when needed, cross-check with **ldapmodify** on the exact endpoint/bind DN, inspect the real schema, and test against a directory with realistic ACLs. Keep **TLS** enabled, protect secrets, and follow a verifiable diagnostic process rather than hiding result codes.

## References

- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): ModifyRequest, LDAPResult, and result codes 17/19/21/50/65/69.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): structural/auxiliary object classes, MUST/MAY, attribute descriptions, and subschema.
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html): LDAP attribute syntaxes and matching rules.
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html): person/organizationalPerson class examples and core attributes.
- [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html): common person extension for directory users.
- [OpenLDAP Administrator's Guide — Schema](https://www.openldap.org/doc/admin25/schema.html): schema definitions and MUST/MAY.
- [OpenLDAP Administrator's Guide — Access Control](https://openldap.org/doc/admin25/access-control.html): `access to` rules, read/write rights, entry/children, and ACL ordering.
- [OpenLDAP Administrator's Guide — Result Codes](https://openldap.org/doc/admin25/appendix-ldap-result-codes.html): meanings of common error codes.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `@Transient`, and mapping.
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): repositories and `javax.naming.Name` DNs.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `lookupContext`, `modifyAttributes`, ODM update.
- [Spring LDAP — Exception Package](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/package-summary.html): Spring LDAP runtime exceptions translated from JNDI.
- [Oracle JNDI — DirContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): Modify attributes and Search.
