# DirContextAdapter Holds DN and Changed Attributes

## Learning Objectives

After this lesson, you will be able to:

- Explain why `DirContextAdapter` holds both the **Distinguished Name (DN)** of an entry and a set of **attributes** for reading and editing on the Java side.
- Distinguish between a **new entry** state and an **entry read from LDAP**, as well as the initial state and the modified state inside the adapter.
- Understand the mechanism for generating `ModificationItem`s for `ldapTemplate.modifyAttributes(...)` operations and the limitations of this change-tracking mechanism.
- Create an entry using `new DirContextAdapter(dn)` and `ldapTemplate.bind(...)`; update an entry using `lookupContext(...)`, setters, and then `modifyAttributes(...)`.
- Know why **modifying an attribute does not automatically change the DN**, why multi-valued attributes are not updated the same way as single-valued ones, and when direct LDAP Modify operations are needed.
- Apply knowledge of schema, matching rules, ACLs, TLS, pooling, and Spring LDAP testing to avoid data write errors in practice.

This lesson belongs to the **DirContextAdapter** chapter of the **SPRING_LDAP** module. When working with an LDAP directory service through Spring LDAP—from DNs, schemas, and filters to `LdapTemplate`, `LdapClient`, and ODM—the adapter is a key link: it helps represent **an entry with a name and attributes**, but it does not turn Java setters into automatic network write operations.

---

## 1. Problem: Updating an LDAP Profile Without Losing Other Data

Suppose the directory contains the following entry:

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
description: Member of Platform team
~~~

A feature in an HR application only wants to change `lan`'s phone number. You should not replace the entire entry just because one field changed; doing so could overwrite `mail`, `description`, or values that another task just modified.

In Spring LDAP, the common pattern is:

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(dn);

entry.setAttributeValue(
    "telephoneNumber",
    "+84 28 9999 0000"
);

ldapTemplate.modifyAttributes(entry);
~~~

This snippet has **three distinct milestones**:

1. `lookupContext` retrieves the state of the entry from LDAP and places it into an application-side object.
2. `setAttributeValue` modifies the **in-memory object**, so the adapter knows the desired value.
3. `modifyAttributes` requests the LDAP server to apply the changes described by the adapter.

**Key takeaway:** a successful setter call does not mean the LDAP server has received or accepted the update.

## 2. DN and Attributes Are Two Parts of the Same Entry

LDAP does not store data in rows with integer keys like a typical SQL table. Each entry is identified by a **Distinguished Name** and has a set of attributes conforming to a schema.

~~~text
DN:
  uid=lan,ou=people,dc=example,dc=org

Attributes:
  objectClass = top, person, organizationalPerson, inetOrgPerson
  uid = lan
  cn = Nguyen Lan
  sn = Nguyen
  mail = lan@example.org
  telephoneNumber = +84 28 1234 5678
~~~

In Spring LDAP:

- `DirContextOperations.getDn()` returns the DN attached to the adapter according to Spring LDAP's naming conventions.
- `DirContextOperations.getAttributes()` provides access to the `javax.naming.directory.Attributes` representation.
- Getters such as `getStringAttribute(...)` and `getStringAttributes(...)` make reading data convenient.
- Setters such as `setAttributeValue(...)` and `setAttributeValues(...)` help express the desired attribute state.

| Entity | Meaning | Do not confuse with |
| --- | --- | --- |
| DN | Unique name of the entry in the directory tree at a given point in time | A single `cn` or `uid` field value |
| RDN | The closest name component, e.g., `uid=lan` | All attributes of the entry |
| Attributes | The set of attributes/values of the entry | A schemaless Java bean |
| Adapter | Java-side object holding DN/attributes and change state | An open LDAP connection |
| ModificationItem | Describes an operation to add, replace, or remove an attribute/value | An automatic multi-entry transaction |
| LDAP ModifyRequest | Request to the server to update an entry | Calling a setter on the adapter |

A DN may contain RDNs with commas, plus signs, Unicode characters, or spaces that need escaping. Therefore, you should work with `javax.naming.Name` and `LdapNameBuilder`, and never concatenate DNs from uncontrolled input strings.

## 3. How Do DirContextOperations and DirContextAdapter Differ?

These are two types belonging to Spring LDAP core:

~~~java
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.DirContextAdapter;
~~~

- **`DirContextOperations`** is the interface providing operations on an LDAP entry representation.
- **`DirContextAdapter`** is the typical implementation of that interface, holding DN and attribute information along with the ability to compute diffs for the update process.

Do not confuse them with:

~~~java
import javax.naming.directory.DirContext;
~~~

**JNDI**'s `DirContext` represents the directory access API at the provider level. `DirContextAdapter` is **not** a full JNDI connection on which you can directly call search/bind against the server.

### 3.1. Typical Flow

~~~mermaid
flowchart TD
    App["Business service"]
    Template["LdapTemplate"]
    Context["ContextSource / JNDI DirContext"]
    LDAP[("LDAP server")]
    Loaded["DirContextOperations<br/>adapter holding DN + Attributes"]
    Change["Modify attributes on adapter"]
    Mods["ModificationItem[]<br/>add / replace / remove"]
    App -->|"lookupContext(dn)"| Template
    Template --> Context --> LDAP
    LDAP --> Loaded --> Change --> Mods
    Mods -->|"modifyAttributes(adapter)"| Template
~~~

The diagram illustrates **data and responsibilities**, not that there is a separate LDAP request for every block in the diagram. When an adapter is newly created to bind an entry, there is no step to read old data from the server.

### 3.2. When to Use the Interface vs. When to Instantiate the Class?

In a service that reads or edits an existing entry, declare the variable using the interface:

~~~java
DirContextOperations entry =
    ldapTemplate.lookupContext(dn);
~~~

When creating a new entry, you can explicitly instantiate the implementation:

~~~java
DirContextAdapter entry = new DirContextAdapter(dn);
~~~

Organizing code this way keeps the service dependent on the operation contract whenever possible, while concrete instantiation only happens when building an entry in memory.

## 4. In What Context Does the Adapter Hold the DN?

Suppose `ContextSource` is configured as:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # spring.ldap.password is retrieved from secret manager.
~~~

With the full DN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

a relative name commonly used with `LdapTemplate` is:

~~~text
uid=lan,ou=people
~~~

Example of building a `Name` from RDNs:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", "lan")
    .build();
~~~

If the adapter is initialized with `relativeDn`, `getDn()` is bound to that DN. When an adapter comes from a search or lookup, verify **the DN conventions of the API and the configured base**, and do not assume every `getDn().toString()` is a full DN from the LDAP server root.

### 4.1. DN Fields in DTOs Should Clarify Their Meaning

For a REST API, you can use:

~~~java
public record EmployeeView(
    String relativeDn,
    String uid,
    String commonName
) {}
~~~

The field name `relativeDn` is clearer than `dn` when the system stores DNs relative to `ContextSource.base`.

If you must store the full DN outside the application, compose/canonicalize the name using the appropriate DN API and ensure you do not duplicate `dc=example,dc=org`. A DN is not an immutable ID: renaming or moving to another OU will change it.

### 4.2. Modifying an Attribute Is Not Renaming

Suppose an entry has the RDN `uid=lan`. Calling:

~~~java
entry.setAttributeValue("cn", "Nguyen Lan Anh");
~~~

can change the display name `cn` if the schema/ACL allows, **without** changing the DN.

Even if you call:

~~~java
entry.setAttributeValue("uid", "lan.new");
~~~

that is still not an entry rename operation from `uid=lan,...` to `uid=lan.new,...`. To change an RDN/DN, you must use the appropriate rename operation, such as `ldapTemplate.rename(oldDn, newDn)`, while keeping in mind naming attribute rules, references, and server permissions.

## 5. Adapter State: Loaded Entry vs. New Entry

These two initialization approaches serve different purposes:

| How the adapter is obtained | Scenario | Operation sent to server |
| --- | --- | --- |
| `new DirContextAdapter(dn)` | Build an entry that does not exist yet | `ldapTemplate.bind(adapter)` |
| `ldapTemplate.lookupContext(dn)` | Read an existing entry before editing | `ldapTemplate.modifyAttributes(adapter)` |
| `ContextMapper` in `search(...)` | Map entry and DN to a DTO | Usually read-only; does not auto-write |
| `lookupContext(dn)` just to read DN/attributes | Read without editing | No need for `modifyAttributes` if nothing changed |

A **new** adapter does not mean "a new record already exists on the server." It is an in-memory object with a DN containing the attributes the application will provide for the bind operation.

An adapter **read from LDAP** holds initial data to know which parts have been modified. This is the basis for generating the appropriate `ModificationItem`s for the write request.

### 5.1. How Can the State Be Visualized?

~~~text
On lookup:
  DN: uid=lan,ou=people
  telephoneNumber (initial): +84 28 1234 5678

On setAttributeValue:
  DN: uid=lan,ou=people       (unchanged)
  telephoneNumber (desired): +84 28 9999 0000

On getModificationItems:
  Data to send to server:
  REPLACE telephoneNumber = +84 28 9999 0000

On modifyAttributes:
  Server checks ACL/schema and processes request
~~~

This is a **conceptual** model. The exact details of how the adapter computes diffs, groups operations, and compares values depend on the library version and attribute types; you should not assume a single setter always produces exactly one `REPLACE_ATTRIBUTE` in every situation.

### 5.2. Three Facts That Must Be Separated

1. **Java object modified:** the setter finished executing.
2. **Request sent:** `LdapTemplate` invoked the LDAP modify operation.
3. **Server confirmed and expected state reached:** the operation returned success, or was re-verified according to business requirements.

A mid-flight connection error can leave the client unsure whether the server applied the request or not. Do not "blindly retry" an add-value or overwrite operation when consistency must be guaranteed.

## 6. Reading Attributes with the Adapter

Suppose you already have:

~~~java
DirContextOperations entry =
    ldapTemplate.lookupContext(relativeDn);
~~~

Common read methods:

~~~java
String uid = entry.getStringAttribute("uid");
String fullName = entry.getStringAttribute("cn");
String email = entry.getStringAttribute("mail");
~~~

If an attribute is absent from the lookup result, hidden by an ACL, or does not exist, the getter can return `null`. Do not assume every `inetOrgPerson` entry has `mail`.

### 6.1. Required vs. Optional

~~~java
String uid = entry.getStringAttribute("uid");
if (uid == null || uid.isBlank()) {
    throw new IllegalStateException(
        "Could not read uid per business contract"
    );
}

String email = entry.getStringAttribute("mail");
// mail is optional in this example; may be null.
~~~

In practice, you need to distinguish between:

- The schema does not require the attribute.
- The server returns an attribute type different from what is requested.
- The bind account lacks read permission for the attribute.
- The query only requested a specific set of returning attributes, causing the mapped field to be missing.

Do not conclude "the entry does not exist" just because a getter returns `null`.

### 6.2. Multi-Valued Attributes

An LDAP group can have multiple `member` values:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

To read all string values:

~~~java
String[] members = entry.getStringAttributes("member");

if (members != null) {
    for (String memberDn : members) {
        System.out.println(memberDn);
    }
}
~~~

Calling only `getStringAttribute("member")` will not fully represent a multi-valued attribute. The order of values usually **carries no business meaning**; do not rely on the first value to pick a "team lead."

### 6.3. Binary Types

Not every attribute is a `String`. For example, `jpegPhoto` may be byte data; it must be read using the appropriate type:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.directory.Attribute;

Attributes attrs = entry.getAttributes();
Attribute photo = attrs.get("jpegPhoto");

if (photo != null && photo.size() > 0) {
    Object raw = photo.get();

    if (raw instanceof byte[] bytes) {
        // Process bytes per business logic; do not log binary content.
    }
}
~~~

This example only illustrates **type checking**. For large files/images, you should design size limits, caching, and avoid loading the attribute if the UI only needs `uid` and `cn`.

## 7. Changing a Single-Valued Attribute

Here is an example of updating `telephoneNumber` from a service:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class EmployeePhoneService {

    private final LdapTemplate ldapTemplate;

    public EmployeePhoneService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changePhone(String uid, String phone) {
        Name dn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", uid)
            .build();

        DirContextOperations entry =
            ldapTemplate.lookupContext(dn);

        entry.setAttributeValue("telephoneNumber", phone);

        ldapTemplate.modifyAttributes(entry);
    }
}
~~~

Assumptions:

- `ContextSource.base = dc=example,dc=org`.
- Employees reside **directly** under `ou=people`; if there are nested OUs, you cannot construct the DN from `uid` in this simple way.
- The attribute is allowed to be replaced and the phone number is valid against schema/ACL.
- The bind account has write permission on the entry.

**Client-supplied `uid` data is not sufficient to grant permission to edit any profile.** Before calling the service, the application must verify that the caller is authorized to edit that specific employee; do not rely on LDAP ACLs as the sole authorization layer.

### 7.1. When Users Reside in Nested OUs

For example:

~~~text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
~~~

If the service constructs `uid=lan,ou=people`, the lookup will target the wrong entry. You must search for the entry using an escaped `uid` filter within an appropriate search scope, retrieve the DN returned by the server via `ContextMapper`, and then perform the update using the **actual DN**.

Do not use display name `cn` to arbitrarily pick a user when multiple people share the same name.

## 8. From Setters to ModificationItem

JNDI represents a modification through:

~~~java
import javax.naming.directory.ModificationItem;
import javax.naming.directory.DirContext;
~~~

Three basic operation types:

| JNDI Constant | Meaning | Example |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add an attribute or value | Add a group member |
| `DirContext.REPLACE_ATTRIBUTE` | Replace an attribute's values per request | Change phone number |
| `DirContext.REMOVE_ATTRIBUTE` | Remove an attribute or a set of values | Remove a group member |

`DirContextAdapter` helps compute `ModificationItem[]` reflecting the changes recorded on the adapter. One way to observe this:

~~~java
import javax.naming.directory.ModificationItem;

DirContextOperations entry =
    ldapTemplate.lookupContext(dn);

entry.setAttributeValue(
    "telephoneNumber",
    "+84 28 9999 0000"
);

ModificationItem[] pending =
    entry.getModificationItems();

System.out.println("Number of modifications: " + pending.length);

ldapTemplate.modifyAttributes(entry);
~~~

**Do not use `pending.length` as proof that the data was updated on the server.** It only indicates the modifications proposed by the adapter on the Java side.

### 8.1. Comparing the New Value with the Old Value

There are three useful cases to verify for yourself:

1. Setting the same value that was read: may avoid generating an unnecessary modification if the adapter detects no change.
2. Setting a different value: typically generates the appropriate modification.
3. Removing or replacing a multi-valued attribute: you must be clear whether you are removing **a single value** or replacing **the entire set of values**.

The exact comparison/diff-tracking behavior depends on the API and data type; do not assume the adapter and the LDAP server use the exact same **matching rule** to compare values in all cases. For instance, comparing DNs on the server relies on `distinguishedNameMatch`, whereas a Java object may only have internal data comparison logic.

### 8.2. Do Not Mutate Attributes Directly and Expect Tracking to Always Work

`getAttributes()` provides a JNDI `Attributes` representation. For update flows, you should use the setter/add/remove methods on `DirContextOperations`, as that is the API designed to track changes.

Do not directly mutate internal objects retrieved from `getAttributes()` and assume `getModificationItems()` will detect every change and preserve the original snapshot across all versions. If you need to work directly with `ModificationItem`, use the modify API according to the JNDI/Spring LDAP contract.

## 9. How Does Adding a Value Differ from Replacing the Whole Value Set?

Suppose a group has:

~~~text
member:
  uid=lan,ou=people,dc=example,dc=org
  uid=minh,ou=people,dc=example,dc=org
~~~

If the business logic only wants to add `uid=hoa,...`, use:

~~~java
group.addAttributeValue(
    "member",
    "uid=hoa,ou=people,dc=example,dc=org"
);
~~~

Here, the adapter expresses the **intent to add** one value. In a normal lookup/modify flow, Spring LDAP can compute the required modifications based on the data that was read.

Conversely:

~~~java
group.setAttributeValues(
    "member",
    new String[] {
        "uid=hoa,ou=people,dc=example,dc=org"
    }
);
~~~

is an operation describing **a new desired set of values**. It can cause `lan` and `minh` to be removed from the group when the changes are written. This is one of the most dangerous bugs when mapping an LDAP collection to Java.

### 9.1. Example: Adding/Removing Group Membership via Adapter

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void addMemberToDevelopers(
        LdapTemplate ldapTemplate,
        String memberFullDn) {

    Name groupRelativeDn = LdapNameBuilder
        .newInstance("ou=groups")
        .add("cn", "developers")
        .build();

    DirContextOperations group =
        ldapTemplate.lookupContext(groupRelativeDn);

    group.addAttributeValue("member", memberFullDn);

    ldapTemplate.modifyAttributes(group);
}
~~~

Checkpoints:

- `groupRelativeDn` is the DN of the **group entry** relative to the configured base.
- `memberFullDn` is the `member` attribute value containing the user's **full DN** per the group schema.
- The `member` attribute has a DN syntax and an appropriate matching rule; some servers may reject duplicate values or edits lacking permission.
- This represents **direct membership**. Nested groups and dynamic groups have their own rules.
- To remove a member, use `removeAttributeValue("member", memberFullDn)` on the adapter and then perform modify according to the contract.

### 9.2. Read-Modify-Write Flows Have Race Conditions

Two concurrent requests may read the initial group at the same time, each add a different member, and then write. If the implementation sends a **replace of the entire value set** from the old snapshot, the later write can overwrite and lose the earlier change.

Therefore, for large groups or high write frequency, consider **direct LDAP Modify ADD/REMOVE** to instruct the server to add/remove a single value without rebuilding the entire set from the client.

Corresponding example:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public void addMemberDirectly(
        LdapTemplate ldapTemplate,
        Name groupRelativeDn,
        String memberFullDn) {

    ModificationItem add = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", memberFullDn)
    );

    ldapTemplate.modifyAttributes(
        groupRelativeDn,
        new ModificationItem[] {add}
    );
}
~~~

This approach clearly expresses the **ADD value** request rather than recomputing the entire group membership on the client. The server may still reject it if the value already exists, the ACL forbids editing, or the schema disallows it.

This is not a universal solution for every race condition; for workflows that depend on preconditions, consider server-supported mechanisms such as assertion controls or an appropriate concurrency policy.

## 10. Creating a New Entry: The Adapter Holds the DN Before LDAP Has the Entry

When an entry does not exist yet, you create the adapter with the intended DN and add the required attributes.

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void createEmployee(
        LdapTemplate ldapTemplate,
        String uid,
        String name,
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
    entry.setAttributeValue("cn", name);
    entry.setAttributeValue("sn", surname);

    ldapTemplate.bind(entry);
}
~~~

What this snippet illustrates:

1. `LdapNameBuilder` safely builds the DN from RDN parts.
2. `DirContextAdapter` holds the **intended DN** and the set of attributes to write.
3. `bind(adapter)` is the step that asks the LDAP server to **create the entry**.
4. The server's schema and ACLs determine whether the entry is created.

Assuming `uid=lan` already exists at that exact DN, the bind operation may fail due to a duplicate entry; the template does not automatically perform an "upsert."

### 10.1. Entry Name and Naming Attribute

In the DN `uid=lan,ou=people,...`, `uid` is the **naming attribute** in the RDN. When creating an entry, supply the attribute and value matching both the DN and the schema.

Do not set one value in the DN and a different value in the `uid` attribute hoping the server will auto-correct it. On strict servers, a missing or mismatched naming attribute can cause the operation to be rejected.

### 10.2. Schema of inetOrgPerson

The `objectClass` chain in the example illustrates a common model. A specific server may require additional attributes, enforce structural `objectClass` rules, or restrict which entry names/OUs are allowed to be created.

The adapter itself does not perform full LDAP schema validation; it does not automatically guarantee that `objectClass` and `sn` are valid on the server.

## 11. Reading an Existing Entry Before Modifying

Example workflow for updating a profile:

~~~text
(1) Determine valid DN
     ↓
(2) lookupContext(dn)
     ↓
(3) Inspect existing attributes
     ↓
(4) setAttributeValue / addAttributeValue / removeAttributeValue
     ↓
(5) getModificationItems (if observation is needed)
     ↓
(6) modifyAttributes(adapter)
     ↓
(7) Re-read if business logic requires state verification
~~~

At step (2), let `LdapTemplate` build the adapter from the real entry. Do not take a DTO with only two fields and create `new DirContextAdapter(dn)` to update an existing entry in a "save whole object" style: a new adapter lacks the initial snapshot of the entry read from the server.

### 11.1. When Should You Re-Read?

After `modifyAttributes(...)` returns success, depending on business requirements you can:

- Trust the LDAP ModifyResponse result in a normal consistent flow.
- Re-read to verify sensitive fields.
- If running multiple LDAP replicas, recognize that reading from another replica may see updates with a delay due to replication lag.
- Handle the case where a request times out after the server already accepted the change; do not treat a timeout as an automatic rollback.

Do not re-read **every field of every request** just to "be extra sure": that adds another network round trip. Decide based on criticality and cost.

## 12. Data in the Adapter May Be Incomplete or Just a Snapshot

An adapter may reflect **only the attributes the server returned**, not necessarily all actual data present in the entry.

For example, a search may only return:

~~~java
controls.setReturningAttributes(
    new String[] {"uid", "cn"}
);
~~~

In that case, you cannot expect the mapper/adapter to automatically contain `mail`, `telephoneNumber`, `memberOf`, or operational attributes. ACLs may also hide certain attributes.

### 12.1. Impact on Updates

If you plan to edit a multi-valued attribute when the snapshot lacks the full initial value set, inferring "current values" can be wrong.

Therefore:

- During **read-modify-write**, ensure the lookup operation supplies the attributes needed for editing.
- If you only want to **ADD/REMOVE a single value**, consider sending a `ModificationItem` directly to avoid having to read/replace the whole set.
- Do not infer that an unreturned attribute does not exist on the server.
- For server-managed operational attributes, do not use setters to modify them if the server does not allow it.

### 12.2. Do Not Keep an Adapter as a Long-Lived Cache Without a Plan

An adapter read at time T0 is a snapshot. The directory can change at T1 due to another worker or administrative task. If you keep an adapter inside a long-lived singleton and write at T2, you may send updates based on stale data.

`DirContextAdapter` is not an automatic synchronization engine with the LDAP server. To cache, you need a TTL, a refresh strategy, and proper conflict handling.

## 13. Multi-Valued Attributes and Data Types: Not a Typical Java List

From a schema perspective, LDAP multi-valued attributes are typically treated as **an unordered set of values with no business ordering**. From the application's perspective:

| Task | Correct perspective | Common mistake |
| --- | --- | --- |
| Read `member` | Read all values | Only calling `getStringAttribute` |
| Add a member | Add one DN value | Replacing the whole array with one DN |
| Remove a member | Remove the exact DN to delete | Deleting the entire `member` attribute |
| Compare two DNs | Use DN/schema semantics | `equalsIgnoreCase` on raw strings |
| Write `jpegPhoto` | Binary data | Casting every value to `String` |
| Write a `SINGLE-VALUE` attribute | Only one value is valid | Setting an array with multiple values |

With `getStringAttributes("member")`, do not use element order to decide who has the highest privilege. Attribute names like `cn` are case-insensitive, while value comparison depends on that attribute type's `EQUALITY` matching rule.

## 14. Controlling DN Changes and RDN Changes

If an employee transfers departments:

~~~text
From:
uid=lan,ou=people,dc=example,dc=org

To:
uid=lan,ou=engineering,ou=people,dc=example,dc=org
~~~

this is a change in **DN/entry location**, not just adding `department=Engineering`.

In Spring LDAP, you may need a `rename(...)` operation or a move flow depending on server capabilities. Renaming/moving may be restricted by the server, ACLs, or affect references stored in group entries.

`setAttributeValue("department", "...")` does not make the adapter automatically update `getDn()`. You must proactively define the DN change policy, the new name, and how references are updated.

### 14.1. Do Not Use DN as a Durable Identifier If the DN Can Change

If your system stores DNs in a database to reference users, a rename will make that stored value stale. When a stable identifier is needed, check your LDAP server's support for operational identifiers such as `entryUUID` or `objectGUID` and the policies around using them. Do not assume those attributes are available on every server.

## 15. How Do ContextMapper and AttributesMapper Relate?

In a search operation, you usually choose a mapper to convert an entry into a DTO.

### 15.1. Only Attributes Needed: AttributesMapper

~~~java
import org.springframework.ldap.core.AttributesMapper;

List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
~~~

`AttributesMapper<T>` receives `javax.naming.directory.Attributes`; it is suitable when the DN is not needed.

### 15.2. DN Needed: ContextMapper

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

record EmployeeIdentity(
    String relativeDn,
    String uid,
    String commonName
) {}

List<EmployeeIdentity> people = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (ContextMapper<EmployeeIdentity>) ctx -> {
        DirContextOperations entry =
            (DirContextOperations) ctx;

        return new EmployeeIdentity(
            entry.getDn().toString(),
            entry.getStringAttribute("uid"),
            entry.getStringAttribute("cn")
        );
    }
);
~~~

`ContextMapper<T>` provides a context suitable for reading the DN and using `DirContextOperations` utilities. It does **not** mean the callback will automatically persist changes if you call setters inside it. For display-oriented searches, treat the mapper as a **read-only data transformation**, not a server mutation.

**Remember:** The DN is not a mandatory user attribute named `dn`. Do not expect `attrs.get("dn")` to return the entry's name in every directory.

## 16. Unit of Change and Atomicity

An LDAP ModifyRequest for a single entry can contain multiple related modifications. How the server applies those modifications follows the LDAP contract and server constraints.

This is different from a workflow involving **two entries**:

1. Create employee.
2. Add employee to group.

Those two steps do not become a multi-entry transaction simply because they both use `LdapTemplate` or `DirContextAdapter`. If step 2 fails, the entry from step 1 may still exist.

### 16.1. Avoiding Lost Updates

For example, two requests both edit `telephoneNumber`:

~~~text
T0: Request A reads phone = 100
T1: Request B reads phone = 100
T2: A sets phone = 200, modify succeeds
T3: B sets phone = 300, modify succeeds
Illustrated result: 300
~~~

The adapter does not automatically perform optimistic locking on the same entry. For business logic that must prevent overwrites, you need a mechanism to verify preconditions before writing based on LDAP server capabilities, or an application-level concurrency policy. You can explore the LDAP assertion control if the server/client supports it; do not assume the default Spring LDAP API implements all such mechanisms out of the box.

### 16.2. When ADD/REMOVE Operations Are Better Than Replace

If a group has thousands of members and the application only adds one person, loading the whole group, rebuilding the list, and calling REPLACE on everything easily causes contention and wastes resources.

A targeted LDAP Modify ADD/REMOVE clearly expresses the exact intent. However, you still have to handle duplicates, non-existent values, ACLs, and group `objectClass` rules.

## 17. Security: The Adapter Does Not Perform Authorization Checks Automatically

### 17.1. Two Different Permission Layers

- **Application authorization:** is the API caller allowed to edit `telephoneNumber` on this entry?
- **LDAP ACL:** is the connected bind account allowed to execute a ModifyRequest for this entry and attribute?

Both are required. A service account with broad write permissions does not mean every logged-in user should be allowed to use those permissions on any DN.

Example of a proper design:

~~~text
HTTP request -> Spring Security authorization
             -> verify target DN is within the caller's authorized scope
             -> validate newPhone
             -> lookupContext / modifyAttributes
             -> LDAP server checks ACL + schema
~~~

Do not expose an endpoint like:

~~~text
POST /ldap/edit?dn=<any>&attribute=<any>&value=<any>
~~~

and then call `entry.setAttributeValue(attribute, value)` from unwhitelisted input. You must restrict allowed attributes and entries at the application layer.

### 17.2. Protecting Credentials and Connections

- Use LDAPS/StartTLS with verified certificate chains and hostnames.
- Do not store service bind passwords in Git or logs.
- Do not enable "trust all certificates" to bypass TLS errors.
- If pooling is used, verify that contexts are reused with the right identity; in particular, do not mix user binds and service binds carelessly.
- Do not read/write `userPassword` via the adapter to build your own login mechanism; use LDAP bind / Spring Security LDAP appropriately.

### 17.3. Do Not Log the Entire Adapter

`DirContextAdapter` may contain emails, phone numbers, memberships, or other sensitive data. Logging the entire entry or `getModificationItems()` can expose those values.

Instead, log the **operation type**, timestamp, duration, outcome, and error code per security policy, recording the DN or attribute names only when operationally necessary and properly authorized.

## 18. Common Pitfalls

| Situation | Cause | Solution |
| --- | --- | --- |
| Attribute edited but server unchanged | Only called setter on the adapter | Call `modifyAttributes(adapter)` |
| Used a new adapter to update an existing entry | Missing initial state, wrong purpose | `lookupContext` then modify |
| Used `bind` on an existing DN | Bind is not an upsert | Choose update or handle duplicate DN |
| Edited `uid` expecting DN to change automatically | Attribute is distinct from entry name | Use rename/move operation when needed |
| `getDn()` mistaken for full DN | Ignored `ContextSource.base` | Verify relative vs. full DN |
| Added a member but lost old members | `setAttributeValues` replaces the whole set | Use add/remove per business logic |
| `getStringAttribute("member")` returns only one person | `member` is multi-valued | Read with `getStringAttributes` |
| Wrote binary as String | Wrong syntax/data type | Check schema and use `byte[]` |
| Modified server-managed attributes | Operational attributes cannot be edited | Read with the right API, do not modify |
| Update fails with insufficient access error | Service bind ACL is restricted | Check permissions and principal |
| Search returned entry but DN update failed | Stale DN, rename, entry moved | Use actual DN, handle race conditions |
| Setter test passes but LDAP test fails | Adapter does not replace schema/server | Integration test against LDAP |
| Timeout treated as rollback | Unclear whether server applied change | Verify state, retry with control |
| Treating adapter as multi-entry transaction | LDAP does not automatically span entries | Design idempotency and compensation |

## 19. Testing DirContextAdapter

### 19.1. Unit Testing by Building an Entry in Memory

You can test getters/setters without an LDAP connection:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", "lan")
    .build();

DirContextAdapter adapter = new DirContextAdapter(dn);
adapter.setAttributeValue("uid", "lan");
adapter.setAttributeValue("cn", "Nguyen Lan");

if (!"Nguyen Lan".equals(
        adapter.getStringAttribute("cn"))) {
    throw new AssertionError("Incorrect mapping");
}
~~~

This test proves **Java data is placed correctly on the adapter**. It does not verify schema, ACLs, or whether the entry exists on the LDAP server.

### 19.2. Integration Testing with an LDAP Test Server

Prepare a test directory (e.g., embedded LDAP or isolated staging) with base `dc=example,dc=org`, OU `ou=people`, and `ou=groups`. Test both success and failure cases:

| Test case | Expectation |
| --- | --- |
| `new DirContextAdapter` + `bind` | Server creates entry with expected DN/attributes |
| Only setter on adapter | Server remains unchanged |
| `lookupContext` + setter + `modifyAttributes` | Target field changes |
| Set phone number to its existing value | Ensure no unintended side effects |
| Read `getModificationItems()` | Reflects modification state per library API |
| `addAttributeValue("member", ...)` | Does not lose unrelated members |
| `setAttributeValues("member", ...)` | Properly reflects replacing the entire value set |
| Entry with DN containing special characters | DN is built/looked up accurately |
| User located under nested OU | Does not wrongly infer DN from username |
| Missing `mail` | Mapper handles optional field |
| `jpegPhoto` is binary | Does not cast to wrong type |
| Read-only service account attempts modify | Server rejects |
| Edit required attribute violating schema | Server rejects |
| Create entry with duplicate DN | Does not silently overwrite |
| Two requests edit same attribute concurrently | Detect lost update risk |
| LDAP disconnects after sending | Application does not report false success |
| TLS wrong certificate | Does not fall back to plaintext LDAP |

### 19.3. Testing Multi-Valued Modifications

An important test case:

1. Create a group with `member=Lan` and `member=Minh`.
2. Add `Hoa`.
3. Re-read the group.
4. Confirm Lan, Minh, and Hoa are all present in membership.
5. Remove Minh.
6. Re-read and confirm Lan/Hoa remain.
7. Try adding Hoa again; observe the server's duplicate-handling policy.

When comparing DNs in test assertions, use representations and semantics appropriate for LDAP/JNDI, rather than relying on the order of returned values.

### 19.4. Distinguishing Testing Levels

- **Unit test:** in-memory objects, mapping, and validations.
- **Integration test:** LDAP server, schema, DN, ACL, TLS, and ModifyRequest.
- **Performance/concurrency test:** load levels, entry/attribute counts, race conditions, and index/pool performance in a representative environment.

Do not claim the adapter "automatically optimizes request count" unless you have measured it or verified the exact implementation.

## 20. Hands-on Exercises

**Context:** An employee management system uses `ContextSource.base = dc=example,dc=org`. Employee `lan` is under `ou=people`, and group `developers` is under `ou=groups`. Complete the tasks below using `LdapTemplate` and `DirContextAdapter`.

1. Build the relative DN for `uid=lan,ou=people` using `LdapNameBuilder`.
2. Use `lookupContext` to fetch the entry and print `getDn()` with the exact meaning of a relative DN.
3. Read `cn` and `mail`; what should you do if `mail` is not returned?
4. Set a new `telephoneNumber`. Which line of code actually sends the update to the server?
5. Inspect `getModificationItems()` before modifying. Can the data be considered saved yet?
6. Add the DN of `uid=hoa` to the group's `member` attribute. Why shouldn't you pass an array containing only Hoa to `setAttributeValues`?
7. When a member already exists, how might the server respond to an LDAP Modify ADD?
8. If you want to move Lan to `ou=engineering`, is editing `department` alone enough?
9. When two requests edit the phone simultaneously, does the adapter protect against lost updates?
10. If the service account only has read access on the group, does `addAttributeValue` succeeding in Java guarantee `modifyAttributes` will succeed?
11. Why can't you assume `getStringAttribute("member")` returns all members?
12. For the `jpegPhoto` attribute, why must you check the type before casting to `String`?

**Suggested Answers:**

1. `LdapNameBuilder.newInstance("ou=people").add("uid", "lan").build()`.
2. `DirContextOperations entry = ldapTemplate.lookupContext(dn)` then `entry.getDn()`; verify the base.
3. Choose an optional/null policy and check ACLs/returning attributes.
4. `ldapTemplate.modifyAttributes(entry)`, not the setter.
5. No; those are only intended modifications on the client side.
6. Replacing the entire array can delete existing members; use `addAttributeValue` or direct Modify ADD.
7. It may reject the duplicate value according to schema/matching rules.
8. No; you need to change the DN/move the entry using the appropriate operation.
9. No; a separate concurrency policy is required.
10. No; the server will enforce ACLs on write.
11. Because the `member` attribute can contain multiple DNs.
12. Because LDAP has binary attributes, so mapping must follow the schema.

## 21. Pre-Deployment Checklist

- [ ] Distinguish `DirContextAdapter` from JNDI `DirContext`.
- [ ] Know clearly whether the adapter was **newly created** or **read from the server**.
- [ ] Clarify whether `getDn()` is a relative or full DN.
- [ ] Use `LdapNameBuilder` instead of manually concatenating RDNs from input.
- [ ] Do not treat setters as network write operations.
- [ ] Use `bind` for new entries and `modifyAttributes` for existing entries.
- [ ] Understand that `getModificationItems()` only reflects planned changes on the Java side.
- [ ] Do not use a snapshot missing attributes to infer full server state.
- [ ] Distinguish between setting the entire value set and adding/removing a single value.
- [ ] Verify schema, single-value/multi-value, binary, and operational attributes.
- [ ] Enforce authorization in the application and ACLs on the LDAP server.
- [ ] Protect credentials and TLS; do not log the entire adapter.
- [ ] Handle disconnects/timeouts without falsely assuming writes succeeded.
- [ ] Design concurrency handling when multiple tasks modify the same entry.
- [ ] Have adapter unit tests and integration tests against a representative LDAP directory.

## 22. Summary

**`DirContextAdapter` holds the DN and attributes of an LDAP entry in memory, while tracking changes made by the application so `LdapTemplate` can send the appropriate operations.** `DirContextOperations` is the interface used to operate on this representation.

Two workflows must always be distinguished:

- **Create new:** build `new DirContextAdapter(dn)`, set `objectClass` and required attributes, then call `ldapTemplate.bind(adapter)`.
- **Update:** call `ldapTemplate.lookupContext(dn)`, modify on the adapter, then call `ldapTemplate.modifyAttributes(adapter)`.

The DN does not automatically change when an attribute field changes. Setters do not automatically save to the server. A set of members must not be treated like a single-valued field. And the adapter is no substitute for schema, ACLs, authentication, TLS, concurrency control, or LDAP testing in a representative environment.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP Javadoc — DirContextAdapter](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html)
- [Spring LDAP Javadoc — DirContextOperations](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Java SE — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [Java SE — ModificationItem](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html)
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
