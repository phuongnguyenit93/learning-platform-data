# DirContextOperations and DirContextAdapter

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Spring LDAP's `DirContextOperations` and `DirContextAdapter` from JNDI's `javax.naming.directory.DirContext`.
- Explain why `ContextMapper` receives an object representing the entry, whereas `AttributesMapper` only receives the attribute set.
- Use `getDn()`, `getStringAttribute(...)`, `getStringAttributes(...)`, and `getAttributes()` to map directory data into DTOs.
- Perform add, replace, and remove value operations using `setAttributeValue(...)`, `setAttributeValues(...)`, `addAttributeValue(...)`, and `removeAttributeValue(...)`, while understanding that changes on the adapter are **not automatically written to the LDAP server**.
- Distinguish an adapter created to **bind a new entry** from an adapter obtained via `lookupContext(...)` to **modify an existing entry**.
- Design and test safe handling of DNs, multivalued attributes, schemas, errors, ACLs, TLS, and concurrent requests.

This lesson belongs to the **Result Mapping** chapter of the **SPRING_LDAP** module. Spring LDAP supports working with DNs, schemas, filters, searches, `LdapTemplate`, `LdapClient`, and ODM. Among these operations, `DirContextOperations` and `DirContextAdapter` are especially useful when the application needs to **both read entry data, know the DN, and modify attributes** without manually managing a JNDI `DirContext` in every service.

## 1. Context: From an LDAP Entry to a Java Object

Suppose the LDAP directory has an employee entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 28 1234 5678
~~~

The application wants to read the entry as:

~~~java
public record EmployeeView(
    String dn,
    String uid,
    String commonName,
    String email
) {}
~~~

And it wants to support updating `telephoneNumber` when an employee updates their profile.

There are two slightly different needs:

1. **Converting search results into DTOs** for the UI: reading attributes and potentially needing the DN.
2. **Editing an entry and persisting it**: fetching the current state, modifying a few attributes, and sending the appropriate modifications to the server.

`DirContextOperations` lets you write unified code for both needs; `DirContextAdapter` provides the implementation for working with the DN and attributes in memory, including tracking the changes to send to LDAP.

## 2. Three Similar-Sounding Concepts with Different Responsibilities

| Component | Package | Nature | Role |
| --- | --- | --- | --- |
| `DirContext` | `javax.naming.directory` | JNDI interface | Interacts with the directory service via a context/provider |
| `DirContextOperations` | `org.springframework.ldap.core` | Spring LDAP interface | Reads/writes entry attributes, accesses the DN and information needed for updates |
| `DirContextAdapter` | `org.springframework.ldap.core` | Class implementing `DirContextOperations` | Holds entry data in memory, provides getters/setters, supports modification tracking |
| `ContextMapper<T>` | `org.springframework.ldap.core` | Mapping callback | Converts a search-result context object into type `T` |
| `AttributesMapper<T>` | `org.springframework.ldap.core` | Mapping callback | Converts `Attributes` into type `T` without requiring direct context handling |
| `LdapTemplate` | `org.springframework.ldap.core` | LDAP access API | Search, lookup, bind, modify, rename, unbind, and context management |

**Do not equate `DirContextAdapter` with an open LDAP connection.** The adapter is an object representing the entry's data/context on the application side. It does not automatically execute a network request when you call a setter.

~~~mermaid
flowchart TD
    U["Business service"]
    T["LdapTemplate"]
    CS["ContextSource"]
    J["JNDI LDAP provider<br/>DirContext"]
    LDAP[("LDAP server")]
    M{"Result mapped with?"}
    AM["AttributesMapper<br/>Attributes → DTO"]
    CM["ContextMapper<br/>DirContextOperations → DTO"]
    A["DirContextAdapter<br/>get/set attributes, DN, modifications"]
    U --> T --> CS --> J --> LDAP
    LDAP --> J --> T --> M
    M --> AM --> U
    M --> CM --> A --> U
~~~

The diagram illustrates only the layers of responsibility. Providers and Spring LDAP may use different internal classes, caching, or callbacks depending on the operation and version.

## 3. `DirContextOperations` as the Contract for Working with an Entry

`DirContextOperations` provides convenient operations on attribute data and DNs. Common method groups include:

| Group | Representative Method | Meaning |
| --- | --- | --- |
| DN | `getDn()` | Retrieves the name (DN) the adapter represents in Spring LDAP's context |
| Read single value | `getStringAttribute("cn")` | Retrieves a string value |
| Read multiple values | `getStringAttributes("member")` | Retrieves string values as an array |
| Read raw data | `getAttributes()` | Accesses the entry's JNDI `Attributes` |
| Set value | `setAttributeValue("cn", value)` | Sets an attribute value |
| Set value collection | `setAttributeValues("member", values)` | Sets a new collection of values |
| Add a value | `addAttributeValue("member", value)` | Appends a value to the attribute |
| Remove a value | `removeAttributeValue("member", value)` | Removes one value from the attribute |
| Track updates | `getModificationItems()` | Returns `ModificationItem` entries for recorded changes |

Not every attribute is a string or single-valued. `jpegPhoto` can be binary data; a group's `member` attribute can contain multiple DNs. `DirContextOperations` makes accessing data convenient, but **the LDAP schema still dictates** syntax, `objectClass`, and allowed value counts.

### 3.1. The Interface Does Not Define a Business Entity Model

Having an LDAP entry with:

~~~text
cn = Nguyen Lan
uid = lan
mail = lan@example.org
~~~

does not mean Java automatically knows to construct `EmployeeView` or `EmployeeEntity`. `DirContextOperations` remains **an entry data-access layer**, not a business-typed DTO.

You define the DTO mapping via `ContextMapper`:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<EmployeeView> mapper = context -> {
    DirContextOperations entry = (DirContextOperations) context;
    return new EmployeeView(
        entry.getDn().toString(),
        entry.getStringAttribute("uid"),
        entry.getStringAttribute("cn"),
        entry.getStringAttribute("mail")
    );
};
~~~

This example assumes `EmployeeView` was declared as in section 1. The value returned by `getDn()` must be interpreted accurately relative to Spring LDAP's base DN, explained later.

### 3.2. `DirContextOperations` Does Not Replace LDAP Bind Authentication

Being able to read `uid` or `cn` means an entry can be queried. It does not prove the user knows their password or has permission to access the application.

When authentication is needed, use an LDAP bind through an appropriate authentication mechanism (commonly Spring Security LDAP). For authorization, map groups/authorities and check application policies. Never grant permissions merely because a `DirContextAdapter` contains a group-name attribute.

## 4. `DirContextAdapter` as a Convenient Implementation

`DirContextAdapter` is the common implementation of `DirContextOperations`. It can be used in two distinct flows:

1. **Reading an existing entry:** Spring LDAP creates or supplies an adapter when `lookupContext(...)` or `ContextMapper` runs.
2. **Creating a new entry:** the application instantiates `new DirContextAdapter(dn)`, sets the required attributes, and invokes `LdapTemplate.bind(...)`.

In both cases, calling `setAttributeValue(...)` **does not automatically send an LDAP ModifyRequest**. You must call the corresponding operation on `LdapTemplate` to actually persist data.

~~~mermaid
flowchart TD
    S{"Need?"}
    New["Create new entry"]
    Existing["Modify existing entry"]
    N["new DirContextAdapter(dn)"]
    L["ldapTemplate.lookupContext(dn)"]
    Set["Set attributes on adapter"]
    Update["Update desired attributes"]
    Bind["ldapTemplate.bind(adapter)"]
    Modify["ldapTemplate.modifyAttributes(adapter)"]
    Server[("LDAP server<br/>schema + ACL")]
    S --> New --> N --> Set --> Bind --> Server
    S --> Existing --> L --> Update --> Modify --> Server
~~~

These two states must be kept distinct: **bind** creates a new entry; **modify** updates an existing entry. Using the wrong operation can trigger entry-already-exists/not-found errors or schema violations.

### 4.1. In-Memory State Is Not Server State

Suppose you have:

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(dn);
entry.setAttributeValue("telephoneNumber", "+84 28 5555 0101");
~~~

Immediately after the setter line, the value inside the adapter has changed; **the LDAP server has not necessarily been updated yet**. You must call:

~~~java
ldapTemplate.modifyAttributes(entry);
~~~

If bind/modify fails due to insufficient permissions, schema violations, or connection loss, do not assume the data was saved on the server. For critical workflows, re-read the entry afterward to verify the outcome and handle concurrency.

## 5. Mapping Search Results with `ContextMapper`

Consider looking up employees by `uid`. We want `uid`, `cn`, `mail`, and the entry's DN to support subsequent updates.

### 5.1. Illustrative Connection Configuration

A Spring Boot application using Spring LDAP may configure:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # Obtain spring.ldap.password from a secret manager or environment.
~~~

Assume `ContextSource.base` is `dc=example,dc=org`. The search base `ou=people` below is **relative** to that base.

The reader account needs search permission and read permission for the requested attributes. LDAPS/StartTLS must verify certificates and hostnames; never disable TLS verification just to make an example work.

### 5.2. Service Finding Employees with ContextMapper

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class EmployeeResultService {

    public record EmployeeView(
        String dn,
        String uid,
        String fullName,
        String email
    ) {}

    private final LdapTemplate ldapTemplate;

    public EmployeeResultService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<EmployeeView> findByUid(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"}
        );
        controls.setCountLimit(50);
        controls.setTimeLimit(2_000);

        String filter = new EqualsFilter("uid", uid).encode();

        return ldapTemplate.search(
            "ou=people",
            filter,
            controls,
            (ContextMapper<EmployeeView>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new EmployeeView(
                    entry.getDn().toString(),
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"),
                    entry.getStringAttribute("mail")
                );
            }
        );
    }
}
~~~

In this example:

- `EqualsFilter` encodes the username as a **literal value** in the LDAP filter; a `*` character in `uid` does not automatically become a wildcard.
- `SUBTREE_SCOPE` covers users located in nested OUs under `ou=people`.
- `setReturningAttributes(...)` requests the exact fields used by the mapper.
- `DirContextOperations` provides both the DN and convenient attribute getters.
- The return type is `List`, because naming an attribute `uid` does not automatically guarantee directory-wide uniqueness.

If business logic requires exactly one user, validate uniqueness and enforce a uniqueness policy rather than blindly picking the first element in the list.

### 5.3. Which DN Is `getDn()`?

This is a critical detail when working with Spring LDAP.

Suppose the full entry DN is:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

And `ContextSource` uses base:

~~~text
dc=example,dc=org
~~~

In Spring LDAP operations working with relative DNs, `entry.getDn()` typically represents the DN relative to the base/context Spring LDAP is using, for example:

~~~text
uid=lan,ou=people
~~~

**Do not assume `getDn().toString()` is a full DN from the LDAP server root** across all APIs and configurations. If you need to export a DN as an external identifier:

1. Determine the `ContextSource` base DN or the full name provided by the API.
2. Clarify in the DTO whether the `dn` field is a relative DN or an absolute/full DN.
3. Use `Name`/`LdapName` APIs to preserve DN structure and escaping.
4. Test with nested OUs, multiple bases, and special characters in RDNs.

A DN can change when an entry is renamed/moved. Do not treat a DN as an immutable key if business rules allow changing RDNs or moving between OUs.

## 6. How Do `AttributesMapper` and `ContextMapper` Differ?

Spring LDAP provides two common mappers when searching:

| Criterion | `AttributesMapper<T>` | `ContextMapper<T>` |
| --- | --- | --- |
| Callback input | `javax.naming.directory.Attributes` | A context object, typically cast to `DirContextOperations` |
| Reading standard values | `attrs.get("cn").get()` | `entry.getStringAttribute("cn")` |
| Reading multiple values | `Attribute.getAll()` or inspecting `Attribute` | `getStringAttributes("member")` and convenience APIs |
| Retrieving DN in callback | No DN directly in `Attributes` | Can use `getDn()` |
| Best suited for | Small DTOs needing only attributes | Mappings needing DN/context or adapter getters |
| Writing data | Mapping only, no persistence | Can track changes via adapter; still requires write call |

### 6.1. If You Only Need Attributes, Keep It Simple

Example of reading names:

~~~java
List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (AttributesMapper<String>) attrs -> {
        var cn = attrs.get("cn");
        return cn == null ? null : (String) cn.get();
    }
);
~~~

Here `AttributesMapper` is simple and sufficient. Using `ContextMapper` is **not inherently faster** or safer; it is useful when you additionally need DN/context manipulation.

If a mapper can return `null`, the caller must have a handling policy: skip, represent an absent field, or fail. Never assume every entry always has every optional attribute.

### 6.2. If You Need the DN, ContextMapper Is Clearer

~~~java
(ContextMapper<String>) ctx -> {
    DirContextOperations entry = (DirContextOperations) ctx;
    return entry.getDn().toString();
}
~~~

Do not try to fetch the DN by looking up `"dn"` in `Attributes` and casting to a string if the server does not return such an attribute. **The DN is the entry's name**, not a universal user attribute named `dn`.

## 7. Reading Attributes Safely: Missing, Single-Valued, and Multi-Valued

The LDAP schema distinguishes **attribute types**, syntaxes, single-valued/multi-valued rules, operational attributes, and matching rules. The adapter offers convenient APIs, but does not remove these rules.

### 7.1. Reading Potentially Absent Attributes

~~~java
String email = entry.getStringAttribute("mail");
~~~

`mail` may be absent, hidden by ACLs, or omitted from returning attributes. Therefore, define whether this field is **required or optional** for the DTO.

Example:

~~~java
String uid = entry.getStringAttribute("uid");
if (uid == null || uid.isBlank()) {
    throw new IllegalStateException(
        "LDAP entry is missing uid per the application contract"
    );
}

String mail = entry.getStringAttribute("mail"); // May be null.
~~~

Do not "fabricate" an email or UID from the DN unless the business layer explicitly defines that conversion rule.

### 7.2. Reading Multi-Valued Attributes

A group entry may contain:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=engineering,ou=people,dc=example,dc=org
~~~

To read the values:

~~~java
import java.util.Arrays;
import java.util.List;

String[] members = entry.getStringAttributes("member");

List<String> memberDns = members == null
    ? List.of()
    : Arrays.asList(members);
~~~

Reading a single value with `getStringAttribute("member")` can drop other members. The ordering of a multi-valued attribute **does not inherently carry business meaning**; do not rely on the first element being the "admin" or "group owner" unless guaranteed by schema.

Furthermore, DN-based membership should be compared using DN semantics/matching rules rather than plain `String.equalsIgnoreCase(...)`.

### 7.3. Do Not Force Every Attribute to String

Some attributes can hold `byte[]`, such as photos or certificate data. `getStringAttribute(...)` fits when the schema and provider return string values. If binary data is needed, read from `Attributes`/`Attribute` with the proper type and check the type before casting.

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

Attributes attrs = entry.getAttributes();
Attribute jpeg = attrs.get("jpegPhoto");

if (jpeg != null && jpeg.size() > 0) {
    Object raw = jpeg.get();
    if (raw instanceof byte[] bytes) {
        // Use bytes per the business contract.
    } else {
        throw new IllegalStateException(
            "jpegPhoto value does not have expected type"
        );
    }
}
~~~

In production, limit image/binary sizes and avoid pulling large binary payloads in ordinary list queries. The snippet above illustrates value-type checking, not complete image processing.

### 7.4. Attribute Options and Operational Attributes

In LDAP, attribute names can carry options, such as `cn;lang-vi` and `cn;lang-en`. Do not strip the option and treat them as completely equivalent.

Operational attributes such as `entryUUID` or server-managed timestamps may **not appear in the default returned attribute set**. If you need them, request the exact attribute, verify permissions, and check server support. Never modify server-managed operational attributes as if they were arbitrary DTO fields.

## 8. Creating a New Entry with DirContextAdapter

When you want to **create** an entry, create an empty adapter bound to the new DN, then set the required attributes.

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void createPerson(
        LdapTemplate ldapTemplate,
        String uid,
        String fullName,
        String surname) {

    Name dn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", uid)
        .build();

    DirContextAdapter entry = new DirContextAdapter(dn);

    entry.setAttributeValues(
        "objectClass",
        new String[] {
            "top",
            "person",
            "organizationalPerson",
            "inetOrgPerson"
        }
    );
    entry.setAttributeValue("uid", uid);
    entry.setAttributeValue("cn", fullName);
    entry.setAttributeValue("sn", surname);

    ldapTemplate.bind(entry);
}
~~~

What the code does:

1. Uses `LdapNameBuilder` to construct a structured DN, avoiding `"uid=" + uid + ",ou=people"`.
2. Creates a `DirContextAdapter` representing a **not-yet-existing** entry.
3. Sets `objectClass` and valid attributes per the illustrative schema.
4. Calls `ldapTemplate.bind(entry)` to send the entry creation operation to the LDAP server.

Do not call `ldapTemplate.modifyAttributes(entry)` if the entry does not exist yet, and do not call `bind(...)` with an existing DN expecting it to act as an update.

**Schema remains mandatory:** with standard `inetOrgPerson`, `cn` and `sn` are critical fields in the associated objectClass chain. A specific directory may require additional attributes, restrict where entries may be created, or enforce different naming rules.

### 8.1. An Adapter Is Not a Transaction

Suppose after creating an employee, the application proceeds to add their DN to a group. These are two separate LDAP operations that can fail independently. `DirContextAdapter` does not provide multi-entry ACID transactions. Design pre-checks, partial-failure handling, and compensating/idempotent actions appropriate to your business logic.

## 9. Updating an Existing Entry with lookupContext and modifyAttributes

This scenario clearly demonstrates the benefit of `DirContextOperations`/`DirContextAdapter`: fetch the current entry, modify a few attributes, and ask the template to send the changes.

### 9.1. Example: Updating a Phone Number

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void updatePhone(
        LdapTemplate ldapTemplate,
        String uid,
        String newPhone) {

    Name dn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", uid)
        .build();

    DirContextOperations entry = ldapTemplate.lookupContext(dn);

    entry.setAttributeValue("telephoneNumber", newPhone);

    ldapTemplate.modifyAttributes(entry);
}
~~~

The steps executed:

- `lookupContext(dn)` reads the entry and returns a `DirContextOperations` instance to work with.
- The setter updates **data inside the adapter**.
- `modifyAttributes(entry)` executes the LDAP update based on the modifications tracked by the adapter.
- The server accepts or rejects the operation according to schema, ACLs, connection state, and policies.

If `uid` does not actually reside directly under `ou=people`, the code-constructed DN will be wrong. When employees are organized across OUs, **search for the actual DN** first, then use that DN for the update; never guess an entry's location from an arbitrary username.

### 9.2. Read First, Modify After: Avoid Overwriting the Whole Entry

Do not read a DTO containing only `cn` and `mail`, construct a fresh adapter with **only those two attributes**, and expect it to update just those two fields on an existing entry. Other data (such as `member` or server-managed attributes) must remain intact.

The `lookupContext → setAttributeValue → modifyAttributes` flow expresses selective updates. However, this is **not** an automatic versioning/concurrency mechanism; if two concurrent requests read the same entry and edit the same field, the later write can overwrite the earlier one.

### 9.3. When a Value Has Not Changed

The adapter tracks differences between the initial state and desired state during the update flow. If you set the exact same value already present, a new modification may not need to be sent, depending on value type and how the adapter detects changes.

Do not use `String.equals(...)` or arbitrary byte comparisons as a universal rule to decide whether two LDAP values are equivalent. The server's equality matching rule depends on schema; especially for DNs and Unicode strings, Java-side equality and server-side matching may differ.

## 10. Tracking Changes and `getModificationItems()`

JNDI represents attribute modifications with `javax.naming.directory.ModificationItem` using operations such as:

- `DirContext.ADD_ATTRIBUTE`
- `DirContext.REPLACE_ATTRIBUTE`
- `DirContext.REMOVE_ATTRIBUTE`

`DirContextAdapter` can collect changes made through getter/setter APIs into `ModificationItem` entries that `LdapTemplate` uses when modifying.

### 10.1. Example: Inspecting Modification Semantics

~~~java
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

DirContextOperations entry = ldapTemplate.lookupContext(dn);

entry.setAttributeValue(
    "telephoneNumber", "+84 28 5555 0101"
);

ModificationItem[] changes = entry.getModificationItems();

for (ModificationItem change : changes) {
    int operation = change.getModificationOp();

    if (operation == DirContext.REPLACE_ATTRIBUTE) {
        // Replace attribute value.
    } else if (operation == DirContext.ADD_ATTRIBUTE) {
        // Add value/attribute.
    } else if (operation == DirContext.REMOVE_ATTRIBUTE) {
        // Remove value/attribute.
    }
}
~~~

The snippet above illustrates Java-side **inspection** only. In production, avoid logging entire `ModificationItem` instances if they contain sensitive data. Also note that results depend on the adapter's state/update mode, prior changes, and internal library rules.

### 10.2. Do Not Assume Memory Matches the Server

Calling `setAttributeValue(...)` and inspecting `getModificationItems()` still operates strictly on the in-memory object. You must call `ldapTemplate.modifyAttributes(entry)` to persist changes.

If the write operation fails, **never** claim the entry on the server has changed. When certainty is required, handle the exception and re-read according to business needs, keeping replication lag and replica routing in mind.

### 10.3. Avoid Confusing Update Mode and New-Entry Mode

A newly created adapter for `bind` and an adapter just read from LDAP for updating have **different internal contexts**. For updates, prefer obtaining the adapter via `lookupContext(...)` so it has the initial state required for diff tracking.

Do not take entry-creation code and pass it straight into `modifyAttributes(...)` without understanding how modifications will be generated. Change-tracking mechanisms and internal modes can affect the outcome.

## 11. Modifying Multi-Valued Attributes Without Accidentally Deleting Members

A group entry may contain:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

If you only want to add one member `uid=hoa,...`, do not replace the entire `member` attribute with an array containing only the new element:

~~~java
// Do not use if you only want to add a single member:
entry.setAttributeValues(
    "member",
    new String[] {newMemberDn}
);
~~~

This specifies a **new value set**, which can cause previous values to be removed upon writing.

Use the method matching the intent of the change:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void addDirectMember(
        LdapTemplate ldapTemplate,
        String memberFullDn) {

    Name groupDn = LdapNameBuilder
        .newInstance("ou=groups")
        .add("cn", "developers")
        .build();

    DirContextOperations group =
        ldapTemplate.lookupContext(groupDn);

    group.addAttributeValue("member", memberFullDn);

    ldapTemplate.modifyAttributes(group);
}
~~~

Key points:

- `memberFullDn` here is the **full DN** per the group's DN-valued attribute schema, not the employee's display name.
- `groupDn` is the group's DN **relative to the configured base** in the example.
- `addAttributeValue(...)` expresses the intent to append a value; the server may still reject it due to ACLs, unsupported attribute, duplicate per matching rule, or other constraints.
- This represents **direct membership** of a single group. Nested groups, dynamic groups, and authorization policies are not resolved automatically.
- If you need to remove a member, use `removeAttributeValue("member", memberFullDn)` followed by `modifyAttributes(...)` according to business policy.

### 11.1. Value Cardinality and objectClass

Some group schemas such as `groupOfNames` impose specific constraints, for instance requiring at least one `member` value under standard schemas. Consequently, removing the last member can be rejected by the server. Never create an "empty group" or delete the entire attribute without checking the target directory's schema.

### 11.2. Ordering and DN Comparison

Standard LDAP multi-valued attributes are not business-ordered lists. If you receive two DNs that differ in casing, escaping, or attribute order within a multi-valued RDN, never use `String.equalsIgnoreCase` to decide they refer to the same entry. DN equivalence must follow DN semantics and the server's matching rules.

## 12. Changing a DN Differs from Changing an Attribute

An entry is identified by its DN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

If the application changes `uid` or moves the entry to `ou=engineering`, that can be an **RDN/DN change**, not merely changing an attribute value.

- `setAttributeValue("cn", "...")` updates `cn` (if permitted), without automatically renaming the entry.
- `setAttributeValue("uid", "...")` does not automatically change the RDN used to name the entry.
- `ldapTemplate.rename(oldDn, newDn)` expresses a rename/move operation within server and API support.
- Changing a DN can affect `member` references, business links, or application caches.

When using `DirContextAdapter`, always distinguish **the object's DN** from **the attributes inside the object**. Never treat updating a Java `uid` field as changing the entire LDAP path.

## 13. Schema, ACL, and Matching Rule Constraints

The adapter may let you call a setter in Java, but the **server** decides whether the modification is valid.

| Scenario | Why Can the Server Reject It? |
| --- | --- |
| Setting an `objectClass` or attribute type disallowed by schema | Violates schema or objectClass rules |
| Deleting mandatory `sn` of `person` | Violates required attribute constraint |
| Adding a second value to a `SINGLE-VALUE` attribute | Violates single-value cardinality constraint |
| Modifying `entryUUID` or server-managed timestamps | Operational attributes have special policies |
| Modifying an entry using a read-only service account | ACL denies modify |
| Adding an invalid `member` value | DN syntax or membership schema mismatch |
| Creating an entry with a duplicate DN | Entry already exists |
| Changing DN when server disallows move/rename | Violates server policy or capability |

### 13.1. Attribute Names and Values Have Different Matching Rules

Attribute type names such as `cn` and `CN` are recognized case-insensitively. However, whether an attribute's *values* are matched case-sensitively depends on `EQUALITY`/`SUBSTR` matching rules.

For `member` with DN syntax, value comparison differs from ordinary strings. Avoid logic that lower-cases/trims all data before writing or detecting changes; doing so can corrupt valid information.

### 13.2. ACLs Are Not Client-Side Validation

Validation annotations on a Java DTO do not replace LDAP schemas and server permissions. Even if mapper/setter code accepts a new `telephoneNumber`, the LDAP server can reject the modification due to ACLs. The application must surface an appropriate error rather than pretending the operation succeeded because the in-memory object changed.

## 14. Consistency and Concurrent Updates

`DirContextAdapter` retains the state needed to describe client-side changes, but **does not provide optimistic locking, multi-entry transactions, or automatic resolution of all race conditions**.

Consider two requests:

~~~text
T0: Request A looks up entry, telephoneNumber = 100
T1: Request B looks up the same entry, telephoneNumber = 100
T2: Request A sets telephoneNumber = 200; modify succeeds
T3: Request B sets telephoneNumber = 300; modify succeeds
Final result: 300 (in illustrative execution order)
~~~

Starting from adapters with identical initial state does **not** cause LDAP to detect that "A changed before B". On the same attribute, the later write can overwrite the earlier value.

If business requirements must prevent lost updates, consider:

- Designing updates at the **attribute/value level** instead of always replacing the entire entry.
- Re-reading after update, recognizing that readback alone does not eliminate all races.
- Exploring LDAP assertion controls, pre-read/post-read controls, or concurrency mechanisms **supported by both server and client**.
- If using `modifyTimestamp`/`entryUUID`, recognizing they are operational attributes; never assume all servers behave identically or treat them directly as version numbers.
- Designing idempotency and conflict handling at the business layer.

In multi-server/replicated topologies, an immediate read after write may also experience replication lag if the request hits another replica.

## 15. Combining with LdapTemplate, LdapClient, ODM, and Spring Security

| Tool | Role | When to Use |
| --- | --- | --- |
| `LdapTemplate` | Executes search, lookupContext, bind, modify, rename, unbind | Need direct directory operations with callbacks and adapters |
| `DirContextOperations` | Interface for reading/modifying entry data in Java | Need getters/setters, DN, and modification state |
| `DirContextAdapter` | Implementation of `DirContextOperations` | Want to construct a new entry or work with template-created adapters |
| `AttributesMapper` | Maps `Attributes` to DTO | Only need attribute data, no DN |
| `ContextMapper` | Maps context to DTO | Need DN or `DirContextOperations` utilities |
| `LdapClient` | Fluent API for selected LDAP operations | Want an alternative query/operation syntax; still requires understanding mapping/LDAP |
| Spring LDAP ODM | Maps entities via `@Entry`, `@Attribute`, `@Id` | Stable, repeatedly reused entry models |
| Spring Data LDAP | ODM-based repositories | Accessing entries via the repository pattern |
| Spring Security LDAP | Bind authentication, group/authority lookup | Application authentication and authorization |

Never implement authentication by reading `userPassword` via `getStringAttribute("userPassword")` and comparing passwords yourself. Use an LDAP bind or Spring Security LDAP properly; mapping an entry never proves identity.

### 15.1. Why Is the Adapter Needed Even When ODM Exists?

ODM fits when one `objectClass` maps cleanly to a stable Java entity. `DirContextAdapter`/`DirContextOperations` fits when:

- You work with heterogeneous attributes across multiple `objectClass` types.
- You need control over DN/context or want to update a subset of attributes.
- You handle multi-valued attributes and modify them directly via LDAP operations.
- You need a custom mapper producing a DTO for a specific API.

The two options are not mutually exclusive; however, avoid excessive mapping layers if you only read a few attributes.

## 16. Performance: A Mapper Cannot Fix an Overly Broad Query

Using `ContextMapper` or `DirContextAdapter` does not guarantee fast searches. Cost typically depends on:

1. **Search base and scope:** search under `ou=people` instead of the whole directory if you only need employees.
2. **Filters and indexes:** equality on `uid` behaves very differently from substring `(cn=*an*)`; indexing is the server's responsibility.
3. **Returned attributes:** avoid fetching photos or certificates if the UI only displays `cn`/`mail`.
4. **Entry count:** thousands of adapters/DTOs consume memory and mapping CPU.
5. **Connections:** TLS, network, pooling, and concurrent requests affect latency.
6. **Updates:** read-modify-write adds network round trips and should be designed around write frequency.

Use `SearchControls` to constrain scope, returning attributes, count limit, and time limit. Note that limiting the number of returned results does **not** guarantee the server only had to inspect that many entries.

For large lists, consider paging if supported by server and client. Paging does not replace selective filters and proper indexes.

## 17. Security When Reading/Modifying with Adapters

### 17.1. Principle of Least Privilege

A service that only displays profiles should use a read-only bind account. A service modifying phone numbers or group memberships needs write permission for **only the required attributes and OUs**.

Never let HTTP clients send arbitrary attribute names and pass them straight to `setAttributeValue(inputName, inputValue)`: that becomes a mechanism for modifying unauthorized fields, even if server ACLs have configuration gaps.

**Allowlist** editable business fields, validate values, enforce caller authorization, and only then invoke the template. LDAP ACLs are another layer of defense, not a replacement for application authorization.

### 17.2. DNs and Filters Must Be Constructed Safely

- Use `LdapNameBuilder` when constructing a DN/RDN from input values.
- Use `EqualsFilter` or `LdapQueryBuilder` to encode filter values.
- Never concatenate raw usernames as `"(uid=" + username + ")"`.
- Never treat DN escaping as equivalent to LDAP filter escaping.
- Never trust an arbitrary DN in a request unless business logic verifies the caller is authorized to modify that entry.

### 17.3. TLS, Secrets, and Pooling

Use LDAPS or StartTLS with verified certificate chains and hostnames. Protect service bind passwords in a secret manager or external configuration; never commit them to Git or print them in logs.

If connection pooling is enabled, ensure contexts are never reused under the wrong identity across requests; be especially careful when the same application both searches using a service account and binds to authenticate users.

### 17.4. Never Log the Entire Adapter

`DirContextOperations` can hold many attributes, including personal data, memberships, or sensitive fields that do not belong in logs. When troubleshooting incidents, log operation names, timing, status, and error codes, minimize DNs/emails, and never log passwords or credentials.

## 18. Error Handling and Verifying Real State

| Scenario | Symptom | Handling |
| --- | --- | --- |
| Lookup DN does not exist | No entry to map/modify | Report "not found" per policy |
| Search returns multiple entries when one is expected | Cannot uniquely identify object | Check uniqueness/base/filter |
| Missing attribute due to ACL | Getter returns null/incomplete data | Do not infer the entry does not exist |
| Creating entry with duplicate DN | Bind rejected | Classify duplicate error; do not overwrite |
| Modifying attribute forbidden by schema | Modify fails | Check objectClass/syntax/single-value |
| Account lacks write permission | Modify rejected | Check ACLs and bind identity |
| DN changed after lookup | Update targets stale name | Handle rename/concurrency |
| TLS/connection timeout | Operation fails mid-flight | Do not assume write succeeded; verify if needed |
| Binary attribute cast to String | Type/decoding error | Map properly per schema |
| Multi-valued set replaced wholesale | Previous values lost | Use add/remove matching intent |

Spring LDAP translates many JNDI `NamingException` instances into corresponding exceptions so service code can handle them cleanly. Even so, never swallow all exceptions and return "user not found" or "saved successfully". Connection errors during `modify` require extra care: it may be uncertain whether the server applied the modification.

### 18.1. Do Not Assume Immediate Readback Means Every Replica Updated

With multiple LDAP servers or replication, a read hitting another replica may not yet reflect the change. If business logic demands strong consistency, understand the directory topology and read/write routing policies; the adapter cannot enforce that by itself.

## 19. Testing: From Pure Adapters to an LDAP Server

### 19.1. Unit Testing New Entry Construction

No server is needed to verify that Java code sets attributes on an adapter:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", "lan")
    .build();

DirContextAdapter adapter = new DirContextAdapter(dn);
adapter.setAttributeValues(
    "objectClass",
    new String[] {"top", "person", "inetOrgPerson"}
);
adapter.setAttributeValue("cn", "Nguyen Lan");
adapter.setAttributeValue("sn", "Nguyen");

String name = adapter.getStringAttribute("cn");
if (!"Nguyen Lan".equals(name)) {
    throw new AssertionError("Incorrect cn mapping");
}
~~~

This is only a **unit test of adapter behavior**. It does not prove the LDAP server permits binding the entry, that the `objectClass` list is valid in every deployment, or that ACLs are configured properly.

If a test must reflect the `inetOrgPerson` hierarchy, include the complete `objectClass` chain required by your test server's schema, such as `organizationalPerson`.

### 19.2. Unit Testing Mappers with Mock Data

For `AttributesMapper`, JNDI's `BasicAttributes` helps construct test data:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

Attributes attrs = new BasicAttributes(true);
attrs.put("uid", "lan");
attrs.put("cn", "Nguyen Lan");

String uid = (String) attrs.get("UID").get();
System.out.println(uid); // lan
~~~

`BasicAttributes(true)` only controls case-insensitive attribute ID lookup in the Java collection. It does not change server-side LDAP equality matching rules.

### 19.3. Mandatory Integration Tests for Write Flows

Use an LDAP test server (embedded or isolated staging) with matching schema and ACLs. A solid test suite covers:

| Test Case | Goal |
| --- | --- |
| Create entry with `DirContextAdapter` + `bind` | Server stores expected DN/objectClass/attributes |
| `lookupContext` + `setAttributeValue` + `modifyAttributes` | Updates only the edited field without clobbering others |
| Call setter only without calling modify | Confirm data is **not yet saved** |
| `addAttributeValue("member", ...)` | Adds member without removing existing members |
| `removeAttributeValue("member", ...)` | Removes one value per server semantics |
| `setAttributeValues("member", ...)` | Verifies full-set replacement behavior |
| Missing or binary attributes | Mapping handles null/types properly |
| Entry in nested OU | Relative DN/base and search scope are correct |
| Username with comma/plus/backslash | DN builder escapes properly |
| Read-only account attempts modify | Server rejects and app reports error cleanly |
| Editing `sn`/objectClass against schema | Does not ignore schema errors |
| Two concurrent updates | Verifies lost-update behavior and concurrency solution if needed |
| Invalid LDAPS/StartTLS/truststore | Never falls back to plaintext |
| Server timeout/connection loss | Never makes unfounded assumptions about data state |

### 19.4. Functional Testing and Performance Testing Are Distinct Scopes

- Mapper unit tests verify Java conversion, **not** server schema/ACLs.
- LDAP integration tests verify real operations, DNs, permissions, and results.
- Performance tests must use representative data and load; operation latency depends on indexes, network, TLS, entry count, and the server.

Do not cite fabricated benchmarks like "using `DirContextAdapter` is twice as fast as `AttributesMapper`". Choose the abstraction first based on **actual DN, attribute, and update requirements**; measure real performance if optimization is needed.

## 20. Applied Exercises

**Context:** An HR system has entries under `ou=people,dc=example,dc=org`, with some people in `ou=engineering`. There is a group `cn=developers,ou=groups,dc=example,dc=org`. The app needs to display profiles, update phone numbers, and add employees to the group.

Answer the following:

1. Why is `AttributesMapper` sufficient for a DTO with only `uid` and `cn`, whereas `ContextMapper` is helpful if the DN is needed?
2. Can you call `entry.setAttributeValue("telephoneNumber", value)` and return HTTP 200 without calling `modifyAttributes`?
3. With `ContextSource.base = dc=example,dc=org`, what is the relative DN of `uid=lan,ou=people,dc=example,dc=org`?
4. Why can calling `getStringAttribute("member")` to read group membership be wrong?
5. When you only need to add one member, why is `setAttributeValues("member", new String[]{newDn})` dangerous?
6. How do you add a new entry using an adapter? How does it differ from modifying an existing entry?
7. If two requests update `telephoneNumber` simultaneously, does the adapter automatically detect a lost update?
8. When a setter succeeds but the LDAP server rejects `modify`, which state changed and which state might not have changed?
9. Why must you not take a client-supplied DN and allow modifying arbitrary attributes?
10. Is `DirContextAdapter` a JNDI `DirContext` holding an open socket?
11. If you need to authenticate username/password, should you read `userPassword` through an adapter and compare it yourself?
12. How do you test mapping results on a real server when the bind account lacks permission to read `mail`?

**Answer Hints:**

1. `AttributesMapper` receives attributes; `ContextMapper` receives `DirContextOperations` and can call `getDn()`.
2. No; setters only modify the in-memory object, so a write operation must be invoked.
3. `uid=lan,ou=people` (in the relative Spring LDAP context described).
4. The `member` attribute can have multiple values.
5. It specifies a new set of values and can replace previous members.
6. Create `new DirContextAdapter(dn)`, set `objectClass`/attributes, and call `ldapTemplate.bind(adapter)`; modifying an existing entry requires `lookupContext` followed by `modifyAttributes`.
7. No; concurrency handling must be designed explicitly.
8. The adapter changed; the server may not have changed, or its state must be verified after a network error.
9. You need authorization, attribute allowlisting, and DN validation alongside server ACLs.
10. No; it is a Java-side object representing entry data.
11. No; use LDAP bind or Spring Security LDAP.
12. Use integration tests with matching ACLs, verifying optional fields and getter outputs without assuming missing data means the entry lacks the field.

## 21. Implementation Checklist

- [ ] Choose `AttributesMapper` when only attributes are needed; choose `ContextMapper` when DN/context is needed.
- [ ] Clearly distinguish `DirContextOperations`, `DirContextAdapter`, and JNDI `DirContext`.
- [ ] Determine full DNs and relative DNs according to `ContextSource.base`.
- [ ] Use `LdapNameBuilder` for DNs and filter builders for filter values.
- [ ] Never assume every attribute is single-valued or of type `String`.
- [ ] Check optional attributes, ACLs, and returning attributes.
- [ ] When creating an entry, use a new adapter and `bind`; when modifying, use lookup + set + modify.
- [ ] Remember that setters on an adapter **do not automatically send changes** to the server.
- [ ] Use add/remove for single-value changes in multi-valued sets when appropriate.
- [ ] Avoid accidentally overwriting the entire group membership.
- [ ] Check schemas and matching rules before modifying attributes or comparing values.
- [ ] Have a strategy for concurrency, retry/idempotency, and uncertain write errors.
- [ ] Limit bind privileges, verify TLS, and protect secrets.
- [ ] Never log the entire adapter or credentials.
- [ ] Write unit tests for mappers/adapters and integration tests against an LDAP server with realistic schemas, ACLs, and DNs.

## 22. Summary

**`DirContextOperations` is the Spring LDAP interface for working with an entry's data, including its DN, attribute getters/setters, and change tracking. `DirContextAdapter` is the common implementation created by Spring during searches/lookups or instantiated by the application to add new entries.**

If you only need data for display, `AttributesMapper` may suffice. If you need the DN or adapter convenience methods, use `ContextMapper`. When **updating**, obtain `DirContextOperations` from `lookupContext(...)`, modify the desired attributes, and call `ldapTemplate.modifyAttributes(entry)`; when **creating an entry**, create `DirContextAdapter(dn)`, set `objectClass`/attributes, and call `ldapTemplate.bind(entry)`.

The adapter helps code express changes cleanly, but it does not replace schemas, LDAP ACLs, matching rules, TLS connections, authentication, or concurrent update handling. Those constraints still need to be designed and tested across every layer of the system.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP — Updating](https://docs.spring.io/spring-ldap/reference/using.html)
- [Spring LDAP Javadoc — DirContextOperations](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html)
- [Spring LDAP Javadoc — DirContextAdapter](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Java SE — javax.naming.directory.DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [Java SE — ModificationItem](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html)
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
