# Updating Attributes with `modifyAttributes`

In an LDAP directory service, a user entry may hold a full name, email, phone number, groups, and many other attributes. Suppose an HR management application only needs to change employee Lan's `description`, while the entry also has `uid`, `cn`, `sn`, `mail`, and `objectClass`. If the application deletes and recreates the entry just to update one field, it can break the DN, lose attributes omitted from the new record, disrupt group memberships, or alter the entry's internal identifier.

**`modifyAttributes` is the way to update specific attributes of an existing entry.** In the **SPRING_DATA_LDAP** module, Spring Data LDAP provides repositories and maps entries to Java objects, while Spring LDAP's `LdapTemplate` provides direct control over modifications via `ModificationItem[]` or `DirContextOperations`. This lesson belongs to the **Data Writes** chapter and focuses on updating individual attributes in compliance with schema, DN, and permissions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and `REMOVE_ATTRIBUTE` in JNDI/LDAP.
2. Create a `ModificationItem` with `BasicAttribute` and call `LdapTemplate.modifyAttributes(Name, ModificationItem[])`.
3. Update one or more attributes without replacing the entire entry; understand how to handle multi-valued attributes.
4. Use `lookupContext`, `DirContextOperations`, and `modifyAttributes(DirContextOperations)` to build modifications from a retrieved context.
5. Choose a relative DN appropriate for `spring.ldap.base`; look up the actual DN via a safe filter when `uid` is not the RDN.
6. Recognize schema errors, ACL errors, duplicate values, update conflicts, and lost-response scenarios after the server has already written.
7. Test changes using `ldapsearch`, LDIF, and a test directory.

## 2. Illustrative Problem: Change Only What Is Needed

Suppose the LDAP server has an entry using the `inetOrgPerson` schema:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
description: Engineering staff
telephoneNumber: +84-28-1111-2222
~~~

Business requirement: change `description` to "Integration lead", keeping all other attributes intact. This is an attribute update, not an entry rename.

~~~mermaid
flowchart LR
    A["Existing LDAP Entry"] --> B["ModificationItem<br/>REPLACE description"]
    B --> C["LdapTemplate.modifyAttributes"]
    C --> D["LDAP server checks<br/>DN, ACL, schema"]
    D --> E["Entry keeps same DN<br/>only description changes"]
~~~

`modifyAttributes` operates on **an existing entry** at a specific DN. Do not use this method to create a new entry, change the RDN, or move an entry to another OU. Creating an entry normally uses `bind` or repository `save` in a creation flow; changing a DN uses an appropriate `rename`/Modify DN operation.

### Three components that must be right before writing

| Component | Example | Meaning during update |
| --- | --- | --- |
| **Target DN** | `uid=lan,ou=people,dc=example,dc=org` | Identifies the entry receiving the change. |
| **Schema-valid attributes** | `description`, `telephoneNumber` | The server decides whether they may be modified and how many values are valid. |
| **Authorized connection identity** | `cn=app-writer,ou=services,dc=example,dc=org` | Directory ACLs determine whether that attribute can be written. |

Reading successfully with an `app-reader` account does not prove it has write permissions. Likewise, an authenticated HTTP caller does not automatically cause `LdapTemplate` to use that caller's DN; operations typically use the account configured in `LdapContextSource`.

## 3. Three JNDI Modification Operations

The JNDI API `javax.naming.directory.DirContext` defines three modification constants. Spring LDAP accepts these constants via `ModificationItem`.

| Operation | When to use | Effect on existing values |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add a value or an attribute not yet present. | Keeps existing values; may fail if the value already exists or the attribute is single-valued. |
| `DirContext.REPLACE_ATTRIBUTE` | Set a new set of values for an attribute. | Replaces all existing values with the new set; creates the attribute if it did not exist. |
| `DirContext.REMOVE_ATTRIBUTE` | Remove specific values or remove the entire attribute. | Removes the specified value(s); if no value is specified, removes the entire attribute. |

Example on a multi-valued attribute:

~~~text
Before update:
telephoneNumber = { "+84-28-1111-2222", "+84-90-3333-4444" }

ADD "+84-93-5555-6666":
telephoneNumber = { "+84-28-1111-2222", "+84-90-3333-4444",
                    "+84-93-5555-6666" }

REPLACE "+84-28-9999-0000":
telephoneNumber = { "+84-28-9999-0000" }

REMOVE "+84-90-3333-4444" (if the value currently exists):
telephoneNumber = { "+84-28-1111-2222" }  // from initial state

REMOVE without specifying a value:
telephoneNumber = (attribute removed)
~~~

**Common pitfall:** `REPLACE_ATTRIBUTE` with one new value is **not "add or edit one value in a list"**. On a multi-valued attribute, it replaces the entire value set, which can unintentionally wipe out phone numbers or group members.

For attributes that allow only a single value per the server schema, `ADD_ATTRIBUTE` may fail if the attribute already exists. For example, `telephoneNumber` can be multi-valued on some servers but configured/defined as single-valued in certain deployments—be sure to check Active Directory schemas in particular. **Do not assume an attribute is always multi-valued from its name.**

With `REMOVE_ATTRIBUTE`, the server may return an error if the value to remove does not exist; do not assume remove is idempotent across all directories. Removing a schema-required attribute, such as `sn` or `cn` on `person`, is also normally invalid if the resulting entry no longer satisfies the schema.

## 4. Configuring Spring Boot for `LdapTemplate`

Add the Spring Data LDAP starter, for example with Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

In `application.yml`:

~~~yaml
spring:
  ldap:
    urls:
      - ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Example environment variables for a **test directory**:

~~~dotenv
LDAP_URL=ldaps://ldap.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=cn=app-writer,ou=services,dc=example,dc=org
LDAP_BIND_PASSWORD=<separately-provisioned-secret>
~~~

Spring Boot automatically configures `LdapContextSource` and `LdapTemplate` when the library and configuration are present. The URLs, DNs, and passwords above are samples only. To run the examples, the server must exist, have the LDAP tree populated, and grant exact write ACLs to the bind account.

**Security note:** use properly configured LDAPS or StartTLS and verify server certificates. Plain `ldap://` does not encrypt passwords. Never commit passwords, never log credentials, and avoid using a directory administrator account for a feature that only needs to update `description`.

## 5. Updating a Single Attribute with `ModificationItem`

The fundamental `LdapTemplate` method:

~~~java
void modifyAttributes(
        javax.naming.Name dn,
        javax.naming.directory.ModificationItem[] mods);
~~~

This signature illustrates the parameters. `dn` is the DN **relative to the context source's base** in typical Spring LDAP configurations. `mods` is the array of attribute operations sent to the server.

### 5.1. Complete Java Example

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonAttributeWriter {
    private final LdapTemplate ldapTemplate;

    public PersonAttributeWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceDescription(String uid, String newDescription) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        if (newDescription == null || newDescription.isBlank()) {
            throw new IllegalArgumentException(
                    "description must have a value");
        }

        // With spring.ldap.base=dc=example,dc=org:
        // The relative DN will be uid=lan,ou=people.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem change = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", newDescription));

        ldapTemplate.modifyAttributes(
                dn, new ModificationItem[] {change});
    }
}
~~~

Explanation:

1. `LdapNameBuilder` constructs the DN with properly escaped RDNs; do not concatenate input into `"uid=" + uid + ",ou=people"`.
2. `new BasicAttribute("description", newDescription)` represents the attribute and its new value.
3. `REPLACE_ATTRIBUTE` tells the server to replace the current `description` value; if the attribute does not yet exist, the server may create it if schema and ACLs permit.
4. `modifyAttributes` sends the update request to the entry at the selected DN; the application does not need to reload and rewrite the entire entry and all its attributes.

This snippet assumes **the user entry's RDN is `uid`**. That is not true for every directory: some use `cn=...` or a custom structure. If you only know the login username, look up the actual DN before calling modify; see Section 9.

### 5.2. Using String DN or Name?

Spring LDAP supports both `modifyAttributes(String dn, ModificationItem[] mods)` and the overload accepting `Name`. When the DN contains dynamic data, prefer `Name`/`LdapNameBuilder` because it handles escaping special characters in RDNs. Do not use **filter escaping** in place of **DN escaping**; these are two distinct syntax contexts.

## 6. Adding, Replacing, and Removing Attributes

In the `PersonAttributeWriter` class, you can add the following methods using the same `ldapTemplate`.

### 6.1. Adding one value to a multi-valued attribute

~~~java
public void addPhone(String uid, String phoneNumber) {
    if (phoneNumber == null || phoneNumber.isBlank()) {
        throw new IllegalArgumentException("Invalid phone number");
    }
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();

    ModificationItem add = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phoneNumber));

    ldapTemplate.modifyAttributes(dn, new ModificationItem[] {add});
}
~~~

This snippet is valid only if the directory permits multiple values for `telephoneNumber`, does not exceed schema rules, and the added number does not already exist under the server's matching rule. If duplicate requests must be handled, read/verify state or apply an appropriate idempotency strategy before retrying.

### 6.2. Removing exactly one value

~~~java
public void removePhone(String uid, String phoneNumber) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();

    ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phoneNumber));

    ldapTemplate.modifyAttributes(dn, new ModificationItem[] {remove});
}
~~~

Specifying a value after the attribute name means **remove only that value**. If the number does not exist, some servers return an error; if this action can be triggered repeatedly by a user, design error handling or post-operation state checks accordingly.

### 6.3. Removing an entire attribute

~~~java
public void removeDescription(String uid) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();

    // BasicAttribute with no value: removes the entire attribute.
    ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("description"));

    ldapTemplate.modifyAttributes(dn, new ModificationItem[] {remove});
}
~~~

Do not confuse `new BasicAttribute("description")` (no value) with `new BasicAttribute("description", "")` (an empty-string value). The LDAP schema or server may reject empty strings; the intent to delete the attribute must be expressed explicitly.

### 6.4. Updating multiple attributes on the same entry

~~~java
public void updateContact(String uid, String description, String mail) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", description)),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", mail))
    };

    ldapTemplate.modifyAttributes(dn, changes);
}
~~~

Here, `description` and `mail` are assumed to be **already validated and required**; a real application must add input checks. Do not call `new BasicAttribute("mail", null)` as an implicit way to delete an email: explicitly define a removal operation and the semantics of an absent value.

Under LDAPv3, **the list of modifications in a single Modify request on the same entry is applied in order and atomically**: either all changes are applied or none are. This **does not create a multi-entry transaction**, does not include business databases, and does not guarantee that a successful operation whose response is lost will be accurately detected on the client side.

## 7. Updating with `DirContextOperations`

Building an explicit `ModificationItem` array is convenient when you already know the DN and exact changes to apply. If the application wants to read the current entry and then modify values, Spring LDAP offers a more convenient approach:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void updateWithContext(
        LdapTemplate ldapTemplate,
        String uid,
        String newDescription,
        String newPhone) {

    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();

    // Read existing context; the adapter tracks modified values.
    DirContextOperations ctx = ldapTemplate.lookupContext(dn);
    ctx.setAttributeValue("description", newDescription);
    ctx.addAttributeValue("telephoneNumber", newPhone);

    // Spring LDAP builds ModificationItems from changes tracked on ctx.
    ldapTemplate.modifyAttributes(ctx);
}
~~~

`lookupContext(dn)` typically returns a `DirContextAdapter` in update mode. The adapter tracks before/after values and computes the necessary `ModificationItem` entries. `setAttributeValue` sets a single attribute value, whereas `addAttributeValue` adds a value to the attribute and avoids sending duplicate modifications when the adapter knows the value already exists.

**Do not instantiate `new DirContextAdapter(dn)` yourself and assume calling `modifyAttributes(ctx)` will behave like a looked-up context.** The context must be properly initialized and placed in *update mode*. The straightforward approach for this lesson is to use `lookupContext`; if instantiating an adapter manually for special purposes, review the `setUpdateMode`/`getModificationItems` contract of your library version.

### `DirContextOperations` and unloaded attributes

The adapter only knows about attributes it received. For **operational attributes** (such as directory-managed identifiers) or attributes hidden by ACLs, they may be absent from the context. In that case, calling `removeAttributeValue(...)` based on a snapshot lacking that attribute may **generate no modification at all**.

If you truly need to modify an editable attribute absent from the snapshot, consider requesting that attribute explicitly during the read step or using `modifyAttributes(Name, ModificationItem[])` to specify the change directly. Either way, the server still enforces ACLs and schema; do not attempt to modify server-managed operational attributes.

### When to choose each approach?

| Need | Suitable API |
| --- | --- |
| Change a known value without reading other fields. | `modifyAttributes(Name, ModificationItem[])`. |
| Add or remove a single specific value in a multi-valued attribute. | Explicit `ModificationItem[]`. |
| Read an entry, adjust multiple fields relative to current state, and send only the diff. | `lookupContext` + `DirContextOperations` + `modifyAttributes(ctx)`. |
| Manage entities using LDAP ODM annotations and repositories. | `@Entry`, `LdapRepository`, or entity updates via Spring Data LDAP APIs. |
| Change DN/RDN or move between branches in the DIT. | `rename`/Modify DN, not `modifyAttributes`. |

## 8. Relationship with `LdapRepository` and ODM Entities

Spring Data LDAP can map hierarchical entries to Java objects:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "description")
    private String description;

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getDescription() { return description; }
    public void setDescription(String value) { this.description = value; }
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

Repositories help read entities and perform common data operations. When a requirement only changes `description` on a known DN, using `LdapTemplate.modifyAttributes` has the advantage of **specifying the exact attribute to update** without mapping an entity that may have many other fields.

Do not treat repository `save` as mechanically identical to a single `ModificationItem(REPLACE_ATTRIBUTE, ...)`. Repository/ODM CRUD flows also involve `@Entry` metadata, the DN, mapped attributes, and library-version behavior. Choose the API for the task, validate written data, and restrict which fields may be modified.

The `@Id` annotation in the example is `org.springframework.ldap.odm.annotations.Id` on a `javax.naming.Name` DN, not the JPA annotation. Actual entries must satisfy the server schema; do not assume every system uses `inetOrgPerson`.

## 9. When You Only Know the Username, Find the True DN First

The earlier examples constructed DNs using the convention `uid=lan,ou=people`. In another directory, `uid` might only be a search attribute while the entry's DN is `cn=Lan Nguyen,ou=staff,...`. If you build a DN from `uid` and call modify, the request may target the wrong entry or fail with `noSuchObject`.

Look up the DN using a safe filter:

~~~java
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public Name findUniqueDn(LdapTemplate ldapTemplate, String uid) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("uid").is(uid);

    List<Name> matches = ldapTemplate.search(
            query,
            (ContextMapper<Name>) source ->
                ((DirContextOperations) source).getDn());

    if (matches.size() != 1) {
        throw new IllegalStateException(
                "Expected exactly one entry: found " + matches.size());
    }
    return matches.get(0);
}
~~~

With `spring.ldap.base=dc=example,dc=org`, the DN returned from the context is used relative to the configured base. If the search returns 0 or more than 1 entry, **do not pick the first entry to write to**. `uid` is not guaranteed to be unique across the entire tree on every schema/server.

`where("uid").is(uid)` uses the query builder to escape the filter value. Never concatenate user input into a raw filter like `"(uid=" + uid + ")"`. If the DN changes between search and modify, the server may report it does not exist; the application must handle this safely.

## 10. Updating Multi-Valued Attributes and Groups

Some group entries store member DNs in `uniqueMember` or `member` (depending on `objectClass` and schema). Example:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: developers
uniqueMember: uid=lan,ou=people,dc=example,dc=org
~~~

When adding a member to a group, use `ADD_ATTRIBUTE` with a valid DN instead of `REPLACE_ATTRIBUTE` which would wipe out the entire list. When removing a member, use `REMOVE_ATTRIBUTE` with **the specific DN value**; removing without a value deletes the entire membership attribute and may violate schema rules if the attribute is required.

A request to add a member:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance("ou=groups")
        .add("cn", "developers")
        .build();

// Member DN must follow the format required by the directory schema.
String memberDn = "uid=lan,ou=people,dc=example,dc=org";
ModificationItem addMember = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("uniqueMember", memberDn));

ldapTemplate.modifyAttributes(
        groupDn, new ModificationItem[] {addMember});
~~~

This code assumes `ldapTemplate` is injected and the directory uses `groupOfUniqueNames`/`uniqueMember`. If the server uses `groupOfNames`/`member` or Active Directory conventions, adjust the attribute and group permission checks accordingly. Modifying groups can directly alter resource access; enforce administrative authorization checks, auditing, and account for cache/replication lag.

Never construct member DN strings directly from untrusted input. When building DNs dynamically, use `LdapNameBuilder`; when receiving DNs from external sources, parse and validate them against allowed identity rules.

## 11. Atomicity, Concurrency, and Retries When Writing

### 11.1. Atomicity within a single Modify request

A single `modifyAttributes(dn, changes)` call sends a list of modifications for **the same entry**. Under LDAPv3, the changes are processed in order and atomically on the directory side: a request must not be partially accepted leaving an intermediate state contrary to the full modification list.

That **does not mean**:

- There is a shared ACID transaction across LDAP and PostgreSQL or other services.
- Two consecutive `modifyAttributes` calls are combined into a single transaction.
- Conflicts between two users editing the same attribute will be detected automatically.
- A dropped connection before receiving a response proves the change was not applied.

### 11.2. Update conflicts

Suppose two admins read `description=A`. Admin 1 writes `description=B`, and then Admin 2, based on stale data, writes `description=C`. Without concurrency control, the final value may become C and update B is overwritten.

Some directories support the LDAP Assertion Control (RFC 4528) or provider-supplied conditional/version mechanisms to perform conditional checks on the server. **`LdapTemplate.modifyAttributes(...)` as shown above does not automatically become a version-checked compare-and-swap.** If preventing lost updates is required, design appropriate conditional/concurrency controls and test the chosen server, JNDI controls, or integration APIs.

A purely client-side **read → compare → write** strategy catches some issues, but **still has a race window** between the read and the write. Do not call it guaranteed optimistic locking if the server does not enforce the condition during the update.

### 11.3. Lost response after the server has already written

Suppose `ADD_ATTRIBUTE` is sent to add a phone number; the server writes it successfully, but the connection drops before the client receives the response. If automatically retried, the second request may be rejected because the value already exists.

With `REPLACE_ATTRIBUTE` setting an exact value set, repeating the request may sometimes yield the same final state, though you must still consider constraints, side effects, and concurrent updates between attempts. With `REMOVE_ATTRIBUTE`, the value may already have been removed on the first attempt, so a retry may fail.

Therefore:

1. Distinguish transient connection errors from schema/ACL/validation errors.
2. When a write outcome is **unknown**, read back the state from an authoritative server before deciding whether to re-execute.
3. Limit retries, timeouts, and connection attempts; account for replication lag if multiple LDAP URLs are configured.
4. Do not treat a connection error as a reason to blindly fail over to a second server and replay the write operation.

## 12. Schema, ACLs, and Update Safety

### Schema limits which attributes can be written

The directory may reject an update when:

- Attempting to delete `cn` or `sn` on a `person` entry where the schema still requires them.
- Writing multiple values to a single-valued attribute.
- Writing an invalid data type or format for an attribute, such as an invalid DN or binary data sent as a plain string.
- Modifying `objectClass` in a way that leaves the entry violating required attributes.
- Attempting to modify server-managed operational attributes such as `entryUUID`, `objectGUID`, or server-generated timestamps.

Do not use `modifyAttributes` to change an RDN by modifying an arbitrary attribute. Renaming an entry may require a Modify DN operation, along with updating referencing DN relationships depending on the system.

### ACLs and connection security

The bind account needs **write** permission on the specific branch and attributes. Being able to read `telephoneNumber` does not prove permission to edit it; nor should an account be granted write access to `userPassword` or admin groups just because the application updates contact info.

If an HTTP endpoint permits editing LDAP, enforce both **authentication/authorization at the API/service layer using Spring Security or an equivalent mechanism**, validate editable fields, and apply **least-privilege ACLs in the directory**. Avoid generic endpoints that accept arbitrary attribute names from the client and pass them straight into `BasicAttribute`; instead, build an allowlist of editable business fields.

Connect using LDAPS or StartTLS and verify hostname/CA. Store bind passwords via a secret manager, never in logs or source code. Consider auditing changes at both the application and server levels, while redacting/masking sensitive values such as personal phone numbers, tokens, and security attributes.

## 13. Verifying with LDIF and LDAP CLI Tools

Changing `description` and adding a phone number can be represented in LDIF as follows:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: description
description: Integration lead
-
add: telephoneNumber
telephoneNumber: +84-90-3333-4444
~~~

This LDIF **illustrates the same semantics** as a `ModificationItem[]` array containing `REPLACE_ATTRIBUTE` and `ADD_ATTRIBUTE`. The `-` line separates modification specs. This is change data for a single entry, not a Spring API call.

Against a **test directory with write permissions**, you can run `ldapmodify` with a practitioner-prepared LDIF file; never apply changes directly to a production directory without a review process.

Verify before and after with `ldapsearch`:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-writer,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn sn mail description telephoneNumber
~~~

`-W` prompts for the password interactively so it is not exposed on the command line. After invoking `replaceDescription`, re-run the query and compare: `description` reflects the new value, `cn`/`sn`/`mail` remain intact, and the DN has not changed.

If the command-line tool queries successfully while the Java application hits a TLS error, inspect the JVM truststore, since `ldapsearch` and Java do not necessarily share the same CA store.

### Checklist for testing write operations

| Scenario | Expected Result |
| --- | --- |
| Update a valid `description`. | Only the target attribute changes; DN and other fields remain unchanged. |
| `REPLACE_ATTRIBUTE` on a non-existent attribute. | Server creates the attribute if schema and ACLs permit. |
| `ADD_ATTRIBUTE` with a new number on a multi-valued attribute. | New value is added; existing values remain. |
| `ADD_ATTRIBUTE` with an already present value. | Server may reject; application reports error or handles per idempotency policy. |
| `REPLACE_ATTRIBUTE` with one number on a multi-valued attribute. | Old numbers are replaced by the new one; verify this matches requirements. |
| `REMOVE_ATTRIBUTE` with one specific value. | Only that value disappears; remaining values are preserved. |
| `REMOVE_ATTRIBUTE` without specifying a value. | Attribute is removed if schema/ACLs permit. |
| Attempt to remove required `sn`. | Server rejects due to schema violation. |
| Read-only account executes modify. | Server rejects due to missing write ACL. |
| Target DN does not exist or was renamed. | Corresponding error occurs; does not write to another entry. |
| Connection drops immediately after sending modify. | Response treated as unknown; reconcile before retrying, do not retry blindly. |
| Two users edit the same field concurrently. | Verify conflict control policy and risk of lost updates. |

## 14. Diagnosing Errors When Calling `modifyAttributes`

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| LDAP result code **32** (`noSuchObject`) | Wrong DN, wrong base DN, or entry was just renamed/deleted. | Check DN with `ldapsearch -s base`; find actual DN via safe filter. |
| LDAP result code **50** (`insufficientAccessRights`) | Bind account lacks write permission on attribute or branch. | Check server ACLs and service account permissions. |
| LDAP result code **65** (`objectClassViolation`) | Add/remove causes entry to violate `objectClass` constraints. | Check against schema and required attributes. |
| LDAP result code **19** (`constraintViolation`) | Value or constraint invalid according to server. | Check syntax, matching rule, value count, and directory policy. |
| LDAP result code **20** (`attributeOrValueExists`) | Adding an attribute or value that already exists. | Use ADD/REPLACE properly; consider idempotent handling. |
| LDAP result code **16** (`noSuchAttribute`) | Removing an absent attribute/value, depending on server semantics. | Check before/after state and missing-value policy. |
| `SSLHandshakeException` or timeout | TLS, network, hostname, or truststore error. | Verify secure connection; write outcome may be unknown if failure occurred after send. |
| No changes seen when using context adapter. | No modification generated because value was unchanged or attribute was not loaded. | Inspect how `lookupContext`, projections, and `getModificationItems` work. |
| Unintended changes on multi-valued attribute. | Used REPLACE when ADD/REMOVE of a single value was intended. | Select the exact operation; test that existing values are preserved. |

LDAP error codes and how Spring translates them into specific exceptions may vary by version, server, and context. Never return raw full DNs, credentials, or stack traces from server errors to HTTP clients; normalize error responses at the service/controller layer.

## 15. Practice Exercises

A test directory has base `dc=company,dc=internal`. Employee entry:

~~~ldif
dn: uid=mai,ou=employees,dc=company,dc=internal
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Le
sn: Le
description: Staff
telephoneNumber: +84-28-1111-2222
telephoneNumber: +84-90-3333-4444
~~~

Tasks:

1. Write a `Name` relative to `spring.ldap.base=dc=company,dc=internal` pointing to `mai`'s entry, using `LdapNameBuilder`.
2. Create a `ModificationItem(REPLACE_ATTRIBUTE, ...)` setting `description` to "Team lead".
3. Create a `ModificationItem(ADD_ATTRIBUTE, ...)` adding `+84-93-8888-9999` while keeping both existing numbers.
4. Create a `ModificationItem(REMOVE_ATTRIBUTE, ...)` to remove **only** `+84-90-3333-4444`.
5. Explain what happens if the phone number is updated using `REPLACE_ATTRIBUTE` with only the new number.
6. Explain why you must not delete `sn`, change the DN via `REPLACE_ATTRIBUTE` on `uid`, or immediately retry a timed-out write without reconciling.
7. If the real directory uses DN `cn=Mai Le,ou=employees,...` while having `uid=mai`, revise how the DN is determined before updating.

**Answer hints:**

- Relative DN: `uid=mai,ou=employees`. Build it with `LdapNameBuilder.newInstance("ou=employees").add("uid", "mai").build()`.
- Replace description: `new ModificationItem(DirContext.REPLACE_ATTRIBUTE, new BasicAttribute("description", "Team lead"))`.
- Add number: `new ModificationItem(DirContext.ADD_ATTRIBUTE, new BasicAttribute("telephoneNumber", "+84-93-8888-9999"))`.
- Remove one number: `new ModificationItem(DirContext.REMOVE_ATTRIBUTE, new BasicAttribute("telephoneNumber", "+84-90-3333-4444"))`.
- REPLACE with one number replaces the entire previous value set. Deleting `sn` violates the `person` schema. Changing an RDN requires Modify DN; when only `uid` is known, search for the actual DN. A timeout can occur after the server has written successfully, so check state before retrying.

## 16. Key Takeaways

`LdapTemplate.modifyAttributes` enables a Spring Data LDAP application to **write only the attributes that need to change on an LDAP entry**. With `ModificationItem[]`, you explicitly specify **ADD**, **REPLACE**, or **REMOVE**; with `DirContextOperations`, Spring LDAP can compute diffs from a retrieved context. Especially for multi-valued attributes, always distinguish "add a value" from "replace all values".

A sound modification operation requires: **the right DN**, **schema allowance**, **appropriate write ACLs**, **safely constructed filters/DNs**, **trusted TLS**, **conflict handling**, and **before/after verification**. LDAP Modify on a single entry is atomic at the protocol level, but does not replace cross-system transactions or reconciliation strategies when write responses are ambiguous.

### References

- [Spring LDAP Reference — Basic Usage / Updating by Using modifyAttributes](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html)
- [Spring LDAP Reference — DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Java SE 17 API — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [Java JNDI Tutorial — Modify Attributes](https://docs.oracle.com/javase/tutorial/jndi/ops/modattrs.html)
- [RFC 4511 — LDAPv3 Modify Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.6)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
