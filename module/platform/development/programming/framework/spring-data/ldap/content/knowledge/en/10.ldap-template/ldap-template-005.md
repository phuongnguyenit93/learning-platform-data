# Using DirContextAdapter to Access Attributes

## Lesson Objectives

In **SPRING_DATA_LDAP**, Java applications typically access an LDAP directory in two ways: using a **Spring Data LDAP repository** to map entries to Java objects, or using **LdapTemplate** to read and write LDAP attributes directly. When working at the LdapTemplate level, the **DirContextAdapter** class makes reading, modifying attributes, and managing multi-valued attributes cleaner than working directly with **javax.naming.directory.Attributes**.

This lesson in the **LdapTemplate** chapter focuses on the question: **What does DirContextAdapter represent, how can it be used to access attributes, and why is it useful when updating an LDAP entry?**

After this lesson, you will be able to:

- Explain the roles of **DirContextAdapter**, **DirContextOperations**, **ContextMapper**, **AttributesMapper**, **LdapTemplate**, and **ContextSource**.
- Read single-valued or multi-valued attributes using **getStringAttribute**, **getStringAttributes**, **getObjectAttribute**, and **getObjectAttributes**.
- Create entries with **new DirContextAdapter(dn)**, **setAttributeValue(s)**, and **ldapTemplate.bind(ctx)**.
- Update entries with **ldapTemplate.lookupContext(dn)**, modify attributes, and call **ldapTemplate.modifyAttributes(ctx)**.
- Understand **update mode**, **getModificationItems()**, **setAttributeValues**, **addAttributeValue**, and **removeAttributeValue**.
- Handle DNs as group member values, missing attributes, binary attributes, LDAP permissions, and schemas.
- Query safely, limit scope/attributes, and test against a directory instead of only mocking Java objects.

## 1. From an LDAP Entry to a Java Object

Suppose an LDAP directory contains:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=an
└── ou=groups
    └── cn=backend
~~~

User An's entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
telephoneNumber: +84 28 1234 5678
description: Backend engineer
~~~

**DN** specifies the entry's position in the tree; **objectClass** defines the entry type and valid attribute set; attributes such as **cn**, **sn**, and **mail** hold the actual data. An attribute can have one or multiple values, and not every value is a String.

With raw JNDI, you often write:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.directory.Attribute;

Attributes attrs = /* data returned from LDAP */;
Attribute cnAttr = attrs.get("cn");
String cn = cnAttr == null ? null : (String) cnAttr.get();
~~~

When using **DirContextAdapter**, reading is usually much cleaner:

~~~java
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations ctx = /* obtained from LdapTemplate */;
String cn = ctx.getStringAttribute("cn");
String[] objectClasses = ctx.getStringAttributes("objectClass");
~~~

This is not a mechanism that creates a new schema or caches the entire directory. The adapter is **a wrapper representing a single LDAP entry**, holding the loaded attributes alongside its DN and providing convenient methods to read and modify them.

## 2. What Is DirContextAdapter?

**org.springframework.ldap.core.DirContextAdapter** is a Spring LDAP class implementing **DirContextOperations** and other relevant JNDI/LDAP interfaces. It is designed for working with **entries and attributes**, especially when creating or updating data.

When Spring LDAP uses **DefaultDirObjectFactory** (typically the default on ContextSource), entries retrieved via context-oriented APIs can be represented as a DirContextAdapter. You usually program against **DirContextOperations** rather than coupling services to the concrete implementation class.

| Component | Responsibility | Example |
| --- | --- | --- |
| **ContextSource** | Creates LDAP contexts with URL, base DN, credentials, and connection settings | **LdapContextSource** |
| **LdapTemplate** | Performs lookup/search/bind/modify and manages contexts | **lookupContext**, **modifyAttributes** |
| **DirContextAdapter** | Represents an entry, stores attributes, tracks modifications | **new DirContextAdapter(dn)** |
| **DirContextOperations** | Entry-level interface for reading/modifying attributes | **getStringAttribute**, **setAttributeValue** |
| **ContextMapper<T>** | Maps a context/adapter to a business object | Entry → **PersonView** |
| **AttributesMapper<T>** | Maps **Attributes** to a business object | Attributes → **PersonView** |
| **Spring Data LDAP ODM** | Maps using **@Entry**, **@Id**, **@Attribute** | **PersonEntry** |

**Distinguish DirContextAdapter from JNDI's DirContext:** the adapter is **not a full implementation of all DirContext operations**. Several JNDI methods do not fit this class's purpose and may throw **UnsupportedOperationException**. Use the adapter for entry data and use **LdapTemplate** for directory operations.

### 2.1. Data Flow Diagram

~~~mermaid
flowchart TD
    A["Service / Repository"] --> B["LdapTemplate"]
    B --> C["ContextSource / JNDI"]
    C --> D["LDAP server: entry, schema, ACL"]
    D --> C
    C --> E["DirContextAdapter / DirContextOperations"]
    E --> F["ContextMapper: read required attributes"]
    F --> G["DTO or domain object"]
    E --> H["setAttributeValue(s) / add-remove"]
    H --> I["getModificationItems()"]
    I --> B
~~~

The diagram illustrates the logical flow. Not every call creates a new adapter across every box; when creating an entry, the application itself can call **new DirContextAdapter(dn)**.

## 3. Reading Attributes: Data Types and Value Cardinality

DirContextOperations provides a useful set of attribute accessor methods:

| Method | Return Value | Notes |
| --- | --- | --- |
| **getStringAttribute("cn")** | String or null | Returns only **one** value; on multi-valued attributes it will not return all values |
| **getStringAttributes("objectClass")** | String[] or null | For multiple string values; do not assume meaningful ordering |
| **getObjectAttribute("jpegPhoto")** | Object or null | May be **byte[]**; check the type |
| **getObjectAttributes("member")** | Object[] or null | Used when values are not necessarily strings |
| **attributeExists("mail")** | boolean | Checks whether the attribute exists in the data loaded into the adapter |
| **getAttributes()** | Attributes | Accesses raw JNDI attributes when needed |
| **getDn()** | Name | DN held by the adapter, typically **relative to the ContextSource base** |

**Never call getStringAttribute on a multi-valued attribute and treat it as the entire dataset.** For instance, objectClass may hold **top**, **person**, **organizationalPerson**, and **inetOrgPerson**; use **getStringAttributes** if you need all of them.

**Handle null values carefully:** an attribute missing from the adapter may mean the server does not store it, the account lacks read permission, or the query requested only a subset of attributes. Do not automatically conclude the underlying entry lacks that attribute.

### 3.1. Handling Multi-Valued Attributes

A group entry may store:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

Reading the list of member DNs:

~~~java
DirContextOperations group = ldapTemplate.lookupContext(groupDn);
String[] members = group.getStringAttributes("member");

if (members != null) {
    for (String memberDn : members) {
        System.out.println(memberDn);
    }
}
~~~

This snippet lives inside a service that already has **ldapTemplate** and **groupDn** (a **Name** relative to the ContextSource base DN). Do not rely on the returned order of **member** to determine who is the "first" member; multi-valued attributes are generally unordered.

### 3.2. Binary Attributes

An LDAP attribute such as **jpegPhoto** can contain binary data:

~~~java
Object raw = ctx.getObjectAttribute("jpegPhoto");

if (raw instanceof byte[] photoBytes) {
    if (photoBytes.length > 1_000_000) {
        throw new IllegalArgumentException("Image exceeds size limit");
    }
    // Process byte[] per application logic; do not log image data.
}
~~~

Do not call **getStringAttribute("jpegPhoto")** and try to convert it back into an image. Nor should you assume every value from the directory is trustworthy: check runtime type, length, schema, and permissions before using data in the HTTP/UI layer.

## 4. Spring Boot Configuration for the Examples

Assume the application uses Spring Boot with Spring LDAP:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-app,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The following examples assume:

1. The directory already has suffix **dc=example,dc=org**, and branches **ou=people** and **ou=groups**.
2. The LDAP server supports the **inetOrgPerson** and **groupOfNames** schemas.
3. The JVM trusts the LDAPS server's CA and verifies **hostname SAN**; never disable TLS verification.
4. The bind account has read/write permissions **only on the necessary entries**. Separate read-only and writer privileges according to real application requirements.
5. Every **Name** passed to LdapTemplate is a DN **relative to base=dc=example,dc=org**, unless an API is explicitly designed otherwise.

For example:

~~~text
LDAP base:          dc=example,dc=org
Full DN:            uid=an,ou=people,dc=example,dc=org
DN passed to lookup: uid=an,ou=people
~~~

If the configured base is already **dc=example,dc=org**, do not append it again to the relative DN passed to **lookupContext**.

## 5. Reading an Entry with lookupContext

When the entry's DN is known, use **LdapTemplate.lookupContext(Name)** to receive a **DirContextOperations**:

~~~java
package org.example.directory;

import java.util.Arrays;
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class EntryInspector {
    private final LdapTemplate ldapTemplate;

    public EntryInspector(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonView getPerson(String uid) {
        validateUid(uid);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextOperations ctx = ldapTemplate.lookupContext(dn);

        String actualUid = ctx.getStringAttribute("uid");
        String cn = ctx.getStringAttribute("cn");
        String sn = ctx.getStringAttribute("sn");
        String mail = ctx.getStringAttribute("mail");
        String[] classes = ctx.getStringAttributes("objectClass");

        if (actualUid == null || cn == null || sn == null) {
            throw new IllegalStateException(
                    "Entry is missing attributes required by application contract");
        }

        return new PersonView(
                actualUid, cn, sn, mail,
                classes == null ? new String[0] : classes.clone());
    }

    private static void validateUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }

    public record PersonView(
            String uid, String cn, String sn,
            String mail, String[] objectClasses) {}
}
~~~

Here **LdapNameBuilder** protects DN syntax by building a valid **uid RDN** rather than concatenating raw input strings. The code validates certain required attributes per the application contract; an LDAP server may have different schemas or ACLs that cause returned data to differ from expectations.

**Important condition:** this method only works when entries have their RDN set to **uid** directly under **ou=people**. If the directory uses **cn** as the RDN or users live in nested OUs, search with a filter to discover the real DN instead of guessing the path from uid.

### 5.1. Selective Reading via ContextMapper

LdapTemplate provides the **lookup(Name, String[], ContextMapper<T>)** overload to request only the attributes needed:

~~~java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "an")
        .build();

ContextMapper<String> mapper = rawContext -> {
    DirContextOperations ctx = (DirContextOperations) rawContext;
    return ctx.getStringAttribute("cn");
};

String cn = ldapTemplate.lookup(
        dn, new String[]{"cn"}, mapper);
~~~

With **ContextMapper**, the parameter is mapped from a context, typically a **DirContextAdapter**. When you only need attributes without the adapter's helpers, **AttributesMapper** is a simpler option:

~~~java
import org.springframework.ldap.core.AttributesMapper;

String name = ldapTemplate.lookup(
        dn,
        new String[]{"cn"},
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

Requesting only **cn** avoids fetching unnecessary attributes for display lists. When using **ContextMapper** this way, do not treat unrequested attributes as "not existing on the server".

## 6. Finding Multiple Entries with ContextMapper and LdapQueryBuilder

When the DN is unknown, search by filter. **LdapTemplate.search(LdapQuery, ContextMapper<T>)** passes each matched entry to the mapper:

~~~java
package org.example.directory;

import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonSearchService {
    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> searchByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        ContextMapper<PersonSummary> mapper = rawContext -> {
            DirContextOperations ctx =
                    (DirContextOperations) rawContext;

            return new PersonSummary(
                    ctx.getStringAttribute("uid"),
                    ctx.getStringAttribute("cn"),
                    ctx.getStringAttribute("mail"),
                    ctx.getDn().toString());
        };

        return ldapTemplate.search(
                query()
                    .base("ou=people")
                    .searchScope(SearchScope.SUBTREE)
                    .attributes("uid", "cn", "mail")
                    .countLimit(100)
                    .timeLimit(2000)
                    .where("objectClass").is("inetOrgPerson")
                    .and("uid").is(uid),
                mapper);
    }

    public record PersonSummary(
            String uid, String cn, String mail,
            String relativeDn) {}
}
~~~

Notable points:

- **ContextMapper** can read **ctx.getDn()** alongside attributes, which is useful when the application needs the actual entry name.
- **getDn()** on the adapter returns a DN relative to the configured base. Verify the ContextSource base convention and how the mapper is invoked before displaying or reusing the DN elsewhere.
- **LdapQueryBuilder** encodes filter values; never concatenate **(uid=** with user-supplied strings.
- **countLimit**, **timeLimit**, and **attributes** bound data volume/cost; they do not replace read permissions, connection timeouts, or performance testing.
- If the directory contains multiple entries with the same uid under different OUs, returning a **List** is more accurate than assuming uid is globally unique across the tree.

**ContextMapper and AttributesMapper are two distinct options**, not one universally better than the other. If you only read a few attributes to build a DTO, AttributesMapper is usually simpler; if you need the DN and DirContextOperations methods, ContextMapper is very convenient.

## 7. Creating a New Entry with DirContextAdapter

Creating an LDAP entry is more than setting a DN. The server checks **objectClass**, **MUST/MAY** attributes, schema, and ACLs. With **inetOrgPerson**, **cn** and **sn** are required through the inheritance chain **person → organizationalPerson → inetOrgPerson**.

Example using **new DirContextAdapter(dn)**:

~~~java
package org.example.directory;

import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonWriter {
    private final LdapTemplate ldapTemplate;

    public PersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(
            String uid, String commonName,
            String surname, String email) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("cn/sn are required");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter ctx = new DirContextAdapter(dn);
        ctx.setAttributeValues("objectClass", new String[]{
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        ctx.setAttributeValue("uid", uid);
        ctx.setAttributeValue("cn", commonName);
        ctx.setAttributeValue("sn", surname);

        if (email != null && !email.isBlank()) {
            ctx.setAttributeValue("mail", email);
        }

        ldapTemplate.bind(ctx);
    }
}
~~~

Here:

1. **DirContextAdapter(dn)** is created in a state for a new entry, holding the DN to bind.
2. **setAttributeValues** suits **objectClass** because objectClass is multi-valued.
3. **setAttributeValue** sets a single value for **uid/cn/sn/mail**.
4. **ldapTemplate.bind(ctx)** creates the entry on the LDAP server with the DN and attributes supplied by the adapter.

**The adapter does not create parent entries automatically:** **ou=people,dc=example,dc=org** must already exist. If the DN already exists, creation usually fails with **entryAlreadyExists**. If **sn** is missing, objectClass is wrong, or ACLs are lacking, the server rejects the operation even though the Java code compiles cleanly.

**Do not call setUpdateMode(true) on a new adapter used only for bind.** Update mode is for computing diffs when updating an existing entry.

## 8. Updating an Entry with lookupContext and modifyAttributes

**This is where DirContextAdapter shines.** Instead of manually constructing a **ModificationItem[]** array for each field, you load the existing entry's adapter, modify the necessary attributes, and let the adapter compute the changes.

Example updating telephone number and description:

~~~java
package org.example.directory;

import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonUpdater {
    private final LdapTemplate ldapTemplate;

    public PersonUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void updateContact(
            String uid, String phone, String description) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        // Read current data: adapter is in update mode.
        DirContextOperations ctx = ldapTemplate.lookupContext(dn);

        // Modify only business attributes permitted to change.
        ctx.setAttributeValue("telephoneNumber", phone);
        ctx.setAttributeValue("description", description);

        // Spring LDAP creates ModificationItems based on the changes.
        ldapTemplate.modifyAttributes(ctx);
    }
}
~~~

**lookupContext** retrieves the existing entry with change tracking enabled. When **setAttributeValue** is called, the adapter compares against the initial data and prepares modifications. **modifyAttributes(ctx)** uses **ctx.getDn()** and **ctx.getModificationItems()** to send an LDAP Modify operation.

Compared to reading and rewriting the whole entry via rebind, **modifyAttributes** restricts changes to the modified attributes, reducing the risk of unintentionally affecting other fields. However, this is not automatic optimistic locking: **two concurrent clients updating the same attribute can still overwrite each other's changes**, unless the application/server implements appropriate concurrency checks.

### 8.1. How the Adapter Computes Changes

Illustrative code:

~~~java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);

ctx.setAttributeValue("description", "Moved to platform team");
ctx.setAttributeValue("telephoneNumber", "+84 28 2222 3333");

// Can inspect for diagnostics; normally no need to build this array manually.
javax.naming.directory.ModificationItem[] changes =
        ctx.getModificationItems();

ldapTemplate.modifyAttributes(ctx);
~~~

LDAP modification types include **ADD_ATTRIBUTE**, **REPLACE_ATTRIBUTE**, and **REMOVE_ATTRIBUTE**. The adapter calculates modifications based on the loaded state and applied setters; it does not always emit **REPLACE** for the entire entry.

Distinguish clearly:

- **setAttributeValue("description", "...")**: sets an attribute value in the adapter.
- **getModificationItems()**: retrieves the pending modification list.
- **ldapTemplate.modifyAttributes(ctx)**: **actually sends the modification operation** to the server.

Calling setters on the adapter alone **does not update the LDAP server**. Nor does merely reading **getModificationItems()** apply any change.

### 8.2. Update Mode and the update() Method

**DirContextAdapter.setUpdateMode(boolean)** controls whether the adapter tracks changes relative to its original data:

| State | Meaning |
| --- | --- |
| **new DirContextAdapter(dn)** | For a new entry; sets attributes to bind |
| **lookupContext(dn)** | Existing entry; adapter is typically in **update mode** |
| **setUpdateMode(true)** | Enables modification tracking on a properly initialized adapter for updates |
| **getModificationItems()** | Returns the modifications currently tracked by the adapter |
| **update()** on the adapter | Updates internal baseline state and **clears the tracked modification list** |

Do not confuse **ctx.update()** with **ldapTemplate.modifyAttributes(ctx)**. **ctx.update() does not persist data to the LDAP server**; it refreshes/commits internal state inside the adapter and can leave the modification list empty. Therefore, never call **ctx.update()** right before **modifyAttributes(ctx)** when you intend to send the computed changes.

When manually building an adapter from Attributes for an update rather than obtaining it from lookup, you must configure **DN**, initial data, and **update mode** properly. The simpler, less error-prone pattern is **lookupContext(dn)** followed by modifying the desired fields.

## 9. Multi-Valued Attributes: set, add, and remove

For **objectClass**, **member**, **uniqueMember**, or other multi-valued attributes, choose the method matching your exact intent:

| Method | Intent |
| --- | --- |
| **setAttributeValues(name, values)** | Reset the attribute's value set |
| **addAttributeValue(name, value)** | Append a single value |
| **removeAttributeValue(name, value)** | Remove a specific value |
| **getStringAttributes(name)** | Read existing string values |
| **getObjectAttributes(name)** | Read existing object values |

Example group entry using **groupOfNames**:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

To add Chi to the group without replacing the whole list:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance("ou=groups")
        .add("cn", "backend")
        .build();

Name fullMemberDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "chi")
        .build();

DirContextOperations group = ldapTemplate.lookupContext(groupDn);
group.addAttributeValue("member", fullMemberDn);
ldapTemplate.modifyAttributes(group);
~~~

Notice the **two types of DNs** in this example:

- **groupDn** is a **relative DN** used by LdapTemplate to locate the group entry under the configured base.
- **fullMemberDn** is a **full DN** stored as a value of the **member** attribute.

Therefore, do not strip **dc=example,dc=org** from member reference DNs just because ContextSource has that base configured.

### 9.1. Why Pass Name Instead of String for DN Values?

**DirContextAdapter** understands **javax.naming.Name** values when computing changes on DN-valued attributes. Two spellings of a DN differing in casing or spacing between RDNs can represent the same LDAP name. Using **Name** allows the adapter to compare values with DN semantics where appropriate, avoiding unnecessary add/remove operations caused by plain string comparison.

For example:

~~~text
uid=an,ou=people,dc=example,dc=org
UID=an, OU=people, DC=example, DC=org
~~~

The two strings above can correspond to the same DN under LDAP syntax and matching rules. Never rely on **String.equals(...)** alone to decide whether membership changed.

This helps the adapter calculate modifications; it does **not** mean every directory allows any DN value, or that the server automatically validates that the referenced account exists.

### 9.2. Removing One Member Without Deleting the Attribute

~~~java
DirContextOperations group = ldapTemplate.lookupContext(groupDn);
group.removeAttributeValue("member", fullMemberDn);
ldapTemplate.modifyAttributes(group);
~~~

**removeAttributeValue** removes a specific value from the attribute in the adapter. It is not a request to delete the entire group entry. With **groupOfNames**, **member** is a required attribute: if you remove the **last remaining member**, the server may reject the request due to a schema violation.

When multiple clients modify membership concurrently, consider conditional LDAP Modify operations, membership preservation rules, and re-reading state. The adapter helps compare values, but does not provide transactions or concurrency control on its own.

### 9.3. Difference Between setAttributeValues and addAttributeValue

~~~java
// Replace expected value set with two DNs:
group.setAttributeValues("member", new Object[]{memberDn1, memberDn2});

// Add only one DN:
group.addAttributeValue("member", memberDn3);
~~~

**setAttributeValues** is typically used when the application manages the **entire value set**; **addAttributeValue** fits adding a single member. When update mode is active, the adapter can compute individual add/remove modifications instead of replacing the entire multi-valued attribute.

**Do not rely on multi-valued attribute ordering** if the schema does not define order. The **setAttributeValues(name, values, orderMatters)** overload lets you specify whether reordering counts as a change; set **orderMatters=true** only when both the attribute and business logic are genuinely ordered.

For attributes **without an equality matching rule**, some servers do not support per-value removal like ordinary attributes. In Spring LDAP versions that support it, you can customize the modification calculation strategy to force replacing the whole attribute; check the API for your version and target schema. Do not blindly apply the same member modification strategy to every attribute.

## 10. Choosing Between ContextMapper, AttributesMapper, and ODM

A use case that only displays names/emails generally does not need the full DirContextAdapter:

~~~java
import org.springframework.ldap.core.AttributesMapper;

List<String> names = ldapTemplate.search(
        query().base("ou=people")
               .attributes("cn")
               .where("uid").is("an"),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

When you want the DN, multi-valued reads, or change-tracked updates, **ContextMapper/DirContextOperations** is usually a better fit:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> mapper = raw -> {
    DirContextOperations ctx = (DirContextOperations) raw;
    return ctx.getDn() + " -> " + ctx.getStringAttribute("cn");
};
~~~

If the application mainly performs object CRUD against a fixed schema, **Spring Data LDAP ODM/repositories** reduce manual mapping code:

~~~java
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

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sn")
    private String sn;

    public PersonEntry() {}
    // Getters and setters appropriate for the application.
}
~~~

| Criterion | AttributesMapper | ContextMapper + DirContextAdapter | ODM / LdapRepository |
| --- | --- | --- | --- |
| Simple data reads | Good | Good | Good |
| Getting entry DN in mapper | Not directly from Attributes | **ctx.getDn()** | **@Id** |
| Multi-valued attributes | Manual Attributes/Attribute handling | **getStringAttributes/getObjectAttributes** | Property-based mapping |
| Change tracking for modify | Not primary purpose | **getModificationItems** | Handled by ODM/repository infrastructure |
| Fine-grained per-attribute control | Typically separate LdapTemplate calls | **set/add/remove attribute** | Less explicit |
| Entity class coupling | ODM not required | ODM not required | Requires ODM metadata |

All three approaches can coexist in one application. For example: repositories for everyday profile reads, LdapTemplate + ContextMapper for inspecting DNs or uncommon attributes, and DirContextAdapter for explicitly updating group attributes.

## 11. Important Limitations of DirContextAdapter

### 11.1. The Adapter Only Knows Loaded Attributes

LDAP servers maintain **operational attributes** such as createTimestamp, modifyTimestamp, or vendor-specific metadata. Many operational attributes are not returned in normal searches unless explicitly requested by the client.

If an attribute was not loaded into the adapter, **attributeExists** or **removeAttributeValue** may behave unexpectedly because to the adapter the attribute appears "absent". To read operational attributes properly, use a lookup/search overload with an explicit attribute list, and verify that the server returns them and the account has permission.

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> mapper = raw -> {
    DirContextOperations ctx = (DirContextOperations) raw;
    return ctx.getStringAttribute("modifyTimestamp");
};

String modifiedAt = ldapTemplate.lookup(
        personDn, new String[]{"modifyTimestamp"}, mapper);
~~~

This snippet sits in a service that already has **personDn** and ldapTemplate. **modifyTimestamp** is usually server-managed; do not write logic attempting to update or delete it as a business attribute. If the server does not support, return, or allow reading it, the result may be null.

### 11.2. Changing objectClass and RDN Attributes Is Not Trivial

For example, once you create an **inetOrgPerson**, you cannot turn that entry into an **organizationalUnit** simply by swapping objectClass values while ignoring STRUCTURAL schema constraints.

Similarly, **ctx.setAttributeValue("uid", "an2")** does not automatically execute an **LDAP Modify DN** to rename the RDN from **uid=an** to **uid=an2**. Renaming/moving an entry requires a proper rename/modify DN workflow, which may entail updating group references and ACL rules.

### 11.3. It Does Not Solve Concurrency Automatically

Suppose:

1. Client A reads **telephoneNumber=111**.
2. Client B reads **telephoneNumber=111**, then changes it to **222**.
3. Client A changes it to **333** and writes afterward.

The adapter computes modifications from the snapshot A read, but **does not detect** that B just updated the entry. For data with strict concurrency requirements, use server-supported version/assertion checks or business-level reconciliation.

### 11.4. The Adapter Does Not Replace Server-Side Validation

DirContextAdapter does not verify whether the LDAP server has the **inetOrgPerson** schema, whether **mail** has valid syntax, whether the account has permission to modify **member**, or whether the target DN already exists. Those checks happen on the LDAP server or in the application before sending the request.

### 11.5. Do Not Use the Adapter as a Full JNDI Context

Some methods of the JNDI **Context/DirContext** interfaces exist on the class for type compatibility, but are not necessarily fully supported. The reliable choice for searching, reading, and writing is the set of operations exposed by Spring LDAP on **LdapTemplate/LdapOperations**.

## 12. Safety When Reading and Modifying Attributes

Security principles still apply when using the adapter:

- **Restrict endpoints:** configure LDAP URLs and base DNs from trusted configuration; never connect to arbitrary user-supplied URLs.
- **Protect connections:** use LDAPS or StartTLS with CA and hostname verification; never disable certificate validation.
- **Least privilege:** read-only accounts should have no modify permissions, and writers should only modify allowed OUs and attributes.
- **Safe DNs:** use **LdapNameBuilder** and Name/Rdn; never concatenate DNs from request parameters.
- **Safe filters:** use **LdapQueryBuilder** or the Filter API; never concatenate filter strings manually.
- **Allowlist editable fields:** clients must never supply arbitrary attribute names passed directly into **setAttributeValue(userAttributeName, rawValue)**.
- **Untrusted data:** validate types, lengths, counts, and syntax before use; never use class names/metadata read from LDAP to instantiate arbitrary Java objects.
- **Selective logging:** avoid logging passwords, binary attributes, PII, and entire LDAP entries.
- **Query limits:** cap base/scope/attributes/count/time on broad searches.

**Note on JNDI object reconstruction:** DirContextAdapter is a Spring LDAP wrapper designed for working with attributes. It is not a license to call arbitrary JNDI **Context.lookup(...)** variants on untrusted data. For business flows that only need data, use fixed mappers and read only approved fields.

## 13. Testing Against an LDAP Directory

Write both **unit tests** for mapping logic and **integration tests** against an LDAP directory with a schema matching the target environment. A manually constructed DirContextAdapter in a unit test cannot verify that bind/modify operations are actually accepted by the server.

### 13.1. Unit Testing Attribute Access

~~~java
package org.example.directory;

import javax.naming.Name;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

class DirContextAdapterTest {

    @Test
    void readsSingleAndMultiValueAttributes() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an").build();

        DirContextAdapter ctx = new DirContextAdapter(dn);
        ctx.setAttributeValue("cn", "An Tran");
        ctx.setAttributeValues("objectClass",
                new String[]{"top", "person", "inetOrgPerson"});
        // Apply changes to adapter's internal state so they can be read back.
        ctx.update();

        assertEquals("An Tran", ctx.getStringAttribute("cn"));
        assertNull(ctx.getStringAttribute("mail"));
        assertEquals(
                Set.of("top", "person", "inetOrgPerson"),
                Set.of(ctx.getStringAttributes("objectClass")));
    }

    @Test
    void computesModificationsForExistingAttributes() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an").build();

        DirContextAdapter ctx = new DirContextAdapter(dn);
        ctx.setAttributeValue("description", "Old");

        // Record current values as loaded baseline data.
        ctx.update();
        ctx.setUpdateMode(true);

        ctx.setAttributeValue("description", "New");
        assertTrue(ctx.getModificationItems().length > 0);
        // Tests adapter only; no LDAP network I/O here.
    }
}
~~~

In the first test, **objectClass** is multi-valued. When order does not matter, compare **sets of values** rather than relying on the array order returned by getStringAttributes; real directory environments may return different orders. The second test shows the adapter recording changes, yet **no LDAP Modify is sent**.

### 13.2. Integration Test: Create, Read, Update, and Re-read

Prepare a test directory with:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
~~~

Then execute the steps in order:

~~~text
1. PersonWriter.createPerson("test-an", "Test An", "An", "test@example.org")
2. EntryInspector.getPerson("test-an")  -> cn=Test An, sn=An
3. PersonUpdater.updateContact("test-an", "0123456789", "Updated")
4. ldapTemplate.lookupContext(...) -> new telephoneNumber, description
5. Clean up test entry with ldapTemplate.unbind(dn) if permitted
~~~

This is a test workflow, not an automated script command. When cleaning up data, restrict unbind DNs to the **test OU**; never run unbind on arbitrary client-supplied DNs.

### 13.3. Test Matrix

| Test Case | Action | Expected Verification |
| --- | --- | --- |
| **Single-valued attribute** | Read **cn** with getStringAttribute | Returns expected String or null if absent |
| **Multi-valued attribute** | Read **objectClass/member** | Receives all values without losing elements |
| **Binary attribute** | Read **jpegPhoto** | Checks **byte[]** type and size limit |
| **Create entry** | new adapter → bind(ctx) | Real entry created with valid DN/schema |
| **Modify one attribute** | lookupContext → setAttributeValue → modifyAttributes | Only target field changes |
| **No changes** | Re-set identical value | Unnecessary modifications minimized if comparison supports it |
| **Add member** | addAttributeValue with Name | New member added properly without overwriting existing values |
| **Remove member** | removeAttributeValue with Name | Only target value removed |
| **Remove last member** | GroupOfNames with one remaining member | LDAP server rejects if MUST is violated |
| **Special DN** | Username or name with characters needing escaping | Builder constructs valid DN; scope does not widen |
| **Missing attribute** | Read absent or unrequested field | Mapper handles null explicitly |
| **Invalid schema** | Add inetOrgPerson missing sn | Server returns schema error |
| **ACL** | Use read-only account to modify | Server rejects; data remains unchanged |
| **TLS** | Use certificate with wrong CA/hostname | Connection rejected safely |
| **Concurrent update** | Two clients edit same field | Potential overwrite detected and business policy applied |

When running integration tests, log the **DN and LDAP result code** together; avoid logging passwords or secret attributes. Tests against an embedded directory must be verified against the real schema/ACLs before assuming parity with OpenLDAP or Active Directory.

## 14. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **ClassCastException** casting Context | ContextSource does not use DefaultDirObjectFactory or API returns another type | Check ContextSource/mapper and lookup API |
| **NullPointerException** from getStringAttributes | Attribute not returned or does not exist | Check for null; request required attributes |
| **Only one objectClass/member read** | Used getStringAttribute on a multi-valued attribute | Use getStringAttributes/getObjectAttributes |
| **Setter ran, but LDAP did not change** | Forgot to call modifyAttributes(ctx) | Send LDAP Modify via LdapTemplate |
| **getModificationItems unexpectedly empty** | Adapter not in update mode, baseline not loaded, or update() called too early | Prefer lookupContext then edit |
| **entryAlreadyExists (68)** | Duplicate DN creation | Detect and handle bind conflict |
| **objectClassViolation (65)** | Missing cn/sn, member, or invalid schema | Check MUST/MAY and objectClass |
| **noSuchObject (32)** | Wrong DN/base or missing parent | Compare relative and full DNs |
| **insufficientAccessRights (50)** | Bind account lacks permission | Check ACLs, separate read/write accounts |
| **invalidAttributeSyntax (21)** | Value type/syntax incompatible with schema | Check attribute type and value |
| **TLS/PKIX/hostname error** | Misconfigured CA/truststore/SAN | Fix certificate/connection; do not disable verification |
| **Lost update with concurrent editors** | Race condition between lookup and modify | Use concurrency/reconciliation controls |

**Distinguish Java-side errors from LDAP server errors:** for example, **ClassCastException** can occur inside the mapper before sending Modify, whereas **objectClassViolation** comes from the directory when the server validates data. Diagnosis must examine the root cause and which step actually executed.

## 15. Misconceptions to Avoid

**"DirContextAdapter is a full ORM for LDAP."** No. It is an entry/attribute-level adapter; **Spring Data LDAP ODM** is the declarative mapping model using @Entry/@Attribute and repositories.

**"Calling setAttributeValue immediately updates the server."** No. Setters change the adapter's state; you must call **LdapTemplate.modifyAttributes** or the appropriate write operation.

**"ctx.update() sends changes to LDAP."** No. It updates the adapter's internal state and can clear the pending modifications list.

**"getStringAttribute retrieves all values of an attribute."** No. For multi-valued attributes, use **getStringAttributes**.

**"getDn always returns the full directory DN."** No. Check the base DN/ContextSource; in Spring LDAP, the adapter's DN is typically relative to the configured base.

**"Having a Name means no schema checks are needed."** No. Name helps build/compare DNs; objectClass, syntax, ACLs, and directory constraints must still be respected.

**"The adapter automatically prevents concurrent overwrites."** No. It computes diffs against the snapshot it read and does not lock entries on the server.

**"Reading Attributes through the adapter makes LDAP data automatically trustworthy."** No. Directory values can still originate from less trusted sources; mappers must validate fields and types used.

## 16. Summary and Exercises

**DirContextAdapter** simplifies accessing and modifying LDAP attributes with **LdapTemplate**. Instead of iterating over JNDI Attributes/NamingEnumerations and building every ModificationItem by hand, you can use **getStringAttribute(s)**, **setAttributeValue(s)**, **addAttributeValue**, and **removeAttributeValue**, then let the adapter compute changes and call **ldapTemplate.modifyAttributes(ctx)**.

When reading data, choose **ContextMapper** if you need the DN and **DirContextOperations** helpers, or **AttributesMapper** if you only need fields from Attributes. For CRUD operations on fixed Java classes, **Spring Data LDAP repositories/ODM** remain a strong choice; these approaches can coexist in the same application.

In all cases, distinguish **relative operation DNs** from **full reference attribute DNs**, use **LdapNameBuilder/LdapQueryBuilder** to prevent injection, validate **objectClass/schema**, enforce ACLs and secure LDAPS/StartTLS connections, and verify behavior against a real directory.

**Exercises:**

1. Write a ContextMapper that reads **uid**, **cn**, **sn**, and **getDn()** for a user. Explain how the information available differs from AttributesMapper.
2. Use **new DirContextAdapter(dn)** to create an inetOrgPerson entry. List the required attributes and explain why omitting **sn** fails.
3. Read an entry, call **setAttributeValue("description", "...")**, and inspect **getModificationItems()**. What happens if you have not called modifyAttributes yet?
4. Read **objectClass** and **member** with getStringAttributes. Why should you not rely on element ordering?
5. Write a function to add a groupOfNames member using **Name** and **addAttributeValue**. Why must you distinguish the member's full DN from the group's relative DN?
6. Predict what happens when calling **ctx.update()** before **ldapTemplate.modifyAttributes(ctx)**. Why is this a mistake when trying to save changes?
7. Use ContextMapper to read **modifyTimestamp** when supported by the server; why must operational attributes be requested explicitly?
8. Design an integration test with two clients concurrently editing **telephoneNumber**. Does the adapter detect lost updates on its own? What mechanism would you add if the data requires strong consistency?

### References

- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html) — lookup/search examples, ContextMapper, and modification calculation.
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html) — get/set/add/remove attributes, update mode, and DN.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — lookupContext, bind, modifyAttributes, lookup/search.
- [Spring LDAP — FAQ](https://docs.spring.io/spring-ldap/reference/faq.html) — operational attributes and attribute limitations in the adapter.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — DN, attributes, schema, and objectClasses.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — DN/filter escaping.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — ODM and repositories alongside LdapTemplate.
