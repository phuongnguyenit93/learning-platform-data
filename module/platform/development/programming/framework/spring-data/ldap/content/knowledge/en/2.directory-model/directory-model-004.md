# The role of dc, ou, cn, uid and how to avoid treating them as fixed keywords

## Lesson objectives

When looking at a distinguished name (DN) like **uid=an,ou=people,dc=example,dc=org**, LDAP beginners often think **dc**, **ou**, **cn**, and **uid** are four special keywords that must appear in a fixed order. That misconception easily leads to flawed data modeling, string-concatenated DNs, wrong search bases, and schema-violating entries.

In reality, **dc**, **ou**, **cn**, and **uid** are **names of attribute types (LDAP attribute types)** defined in the schema. They are commonly chosen as entry naming components because they fit a convenient directory organization convention. A common convention does not mean every LDAP directory must use those exact names or follow one fixed tree shape.

In the **SPRING_DATA_LDAP** module, understanding the true nature of these naming components helps you map hierarchical entries to Java objects, construct valid DNs with Spring LDAP, search via repositories or **LdapTemplate**, perform safe CRUD operations, and test against an LDAP directory.

After this lesson, you will be able to:

- Explain the common meanings of **dc**, **ou**, **cn**, and **uid** and distinguish them from **objectClass**.
- Correctly read **attribute=value**, **RDN**, **DN**, **base DN**, and **relative DN**.
- Understand why the attribute name chosen to name an entry does not by itself determine the entry type or parent position.
- Design a consistent LDAP tree without assuming **ou=people** or **uid=...** is a protocol rule.
- Use **LdapNameBuilder**, **LdapQueryBuilder**, **LdapTemplate**, and Spring Data LDAP mapping appropriately.
- Spot naming, schema, search, and security issues before putting data into production.

## 1. Looking at the tree: a DN is a structured name

Example directory of an organization:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
└── ou=groups
    └── cn=reviewers
~~~

The full DN of user An is:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

LDAP writes a DN from the **most specific entry on the left** to the **parent entries on the right**:

| Component in DN | Reading in the example context | Relationship |
| --- | --- | --- |
| **uid=an** | Relative name of An's user entry | Target entry |
| **ou=people** | Name of the parent entry grouping user profiles | Direct parent |
| **dc=example** | Component chosen for a domain branch | One level higher |
| **dc=org** | Top-level naming component in the example suffix | Root level of the active suffix |

In the example, **uid=an** is a **relative distinguished name (RDN)**; the whole **uid=an,ou=people,dc=example,dc=org** is a **DN**. The DN identifies **the unique position of the entry in the tree** managed by the directory. The RDN only identifies the entry's name **within its parent entry**.

Do not confuse a "DNS-like name" with a "network path": **dc=example,dc=org** is just a common representation of a naming context. It **does not automatically create DNS records**, does not specify the LDAP server's IP address, and does not imply the application must connect to the hostname **example.org**.

### 1.1. Why are they called attribute types?

An RDN component has the form **attribute type = value**, for example **uid=an**:

- **uid** is an **attribute type** recognized by the directory schema.
- **an** is the **attribute value** used as the entry's naming component.
- The equals sign **=** is part of DN syntax, not a Java variable assignment.

The attribute used in the RDN also appears inside the entry according to the corresponding naming rules and schema. However, an entry also holds many other attributes that are not in the DN, such as **mail**, **sn**, and **description**.

An RDN can consist of **multiple attribute components** (a multi-valued RDN), written with a **+** sign, although introductory examples usually use a single component. Thus even the statement "an RDN always has only one attribute=value" is not strictly accurate.

~~~text
uid=an,ou=people,dc=example,dc=org        # Single-valued RDN
cn=An Tran+uid=an,ou=people,dc=example,dc=org  # Multi-valued RDN (syntax illustration)
~~~

A multi-valued RDN is only valid when the schema, naming rules, and LDAP server support that combination. Do not arbitrarily switch user DNs to multi-valued RDNs just because the protocol allows the syntax.

## 2. Common roles of dc, ou, cn, and uid

| Attribute type | Full name | Commonly represents | Commonly seen in |
| --- | --- | --- | --- |
| **dc** | **domainComponent** | A domain-style naming component | Suffixes like **dc=example,dc=org** |
| **ou** | **organizationalUnit** | An organizational unit or data categorization branch | **ou=people**, **ou=groups**, **ou=Engineering** |
| **cn** | **commonName** | Common/display name of a person, group, or object | **cn=An Tran**, **cn=reviewers** |
| **uid** | **userId** | User identifier per directory convention | **uid=an**, **uid=account123** |

These are the common meanings of **attribute types** in LDAP schemas, not a list of "reserved keywords" in a programming language. The example choices of placement and naming are purely **design conventions**.

### 2.1. dc: domain component

An organization with the DNS domain **example.org** often chooses the directory suffix:

~~~text
dc=example,dc=org
~~~

The entry at the root of the suffix may use the **domain** object class:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example
~~~

Here, **dc** acts as an **attribute**, and a value **dc=example** is chosen as the entry's RDN. The suffix **dc=example,dc=org** is a complete DN for the directory serving that branch, even though it has the **dc=org** component on the right.

Not every LDAP server is required to have a **dc=...** suffix. A directory can use a suffix like **o=Example Corporation** or another naming context if the server/schema allows it. In particular, an application must never infer a suffix from an email domain while ignoring the directory's actual configuration.

### 2.2. ou: organizational unit or categorization branch

The **organizationalUnit** object class is commonly used to represent a unit or logical container. Example:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
~~~

**ou=people** here is an entry whose RDN uses the **ou** attribute. You may also see **ou=Finance**, **ou=Operations**, or **ou=Applications** when an organization groups entries by unit or function.

However, the LDAP protocol **does not mandate having ou=people** in order to store users; nor is there any rule saying every group must sit under **ou=groups**. Those are design choices that make permission management, subtree searches, and data synchronization more convenient.

An entry with the **organizationalUnit** object class may still need to satisfy schema-required attributes; having **ou** in the DN alone does not replace those rules. Conversely, an **ou** attribute inside a user entry can describe that person's department **without** turning the entry into an organizational unit.

### 2.3. cn: common name

**cn (commonName)** is typically a person's display name, a group's name, or the name of an object that needs one. Example:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=an,ou=people,dc=example,dc=org
~~~

On the group entry, **cn** is the group name attribute and is chosen as the RDN. For users conforming to the **person** or **inetOrgPerson** schema, **cn** is also a required attribute inherited from the **person** class.

This does **not** mean a user entry must use **cn** as its RDN. A user can use **uid** as the RDN while still holding **cn** in the entry's attributes:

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
~~~

Conversely, some directories choose to form user DNs with **cn=An Tran,ou=people,...**, while **uid=an** appears only as an attribute. That can also be a valid model if the schema, naming rules, and identity policy fit.

### 2.4. uid: user identifier

**uid** is commonly used for user IDs: **an**, **an.tran**, **user-1042**. On an **inetOrgPerson** entry, it is a suitable attribute for storing a login ID by application convention.

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

However:

- **uid is not necessarily the actual login key** in every LDAP product.
- **uid is not automatically guaranteed unique across the entire directory** unless the design, naming rules, or uniqueness-enforcement configuration mandates it.
- **uid does not always appear in the DN**; the DN may use **cn** or another attribute type.
- **uid is not synonymous with RDN, DN, LDAP bind DN, UUID**, or a relational database primary key.

In Active Directory, applications frequently encounter **sAMAccountName**, **userPrincipalName**, and **objectGUID**. These attributes have different purposes and rules from **uid**, so you cannot assume OpenLDAP's **uid**-based naming conventions apply identically to every Active Directory deployment.

## 3. Do not confuse attribute names with entry type (objectClass)

**objectClass** describes what kinds of data an entry is allowed to hold according to the schema. Attribute types such as **dc**, **ou**, **cn**, and **uid** are the data fields that the objectClass allows or requires.

| Object class | Typical object kind | Example required attributes |
| --- | --- | --- |
| **domain** | Entry representing a domain component | **dc** |
| **organizationalUnit** | Organizational unit | **ou** |
| **person** | Person | **cn**, **sn** |
| **organizationalPerson** | Extension of person in an organization | Inherits requirements from **person** |
| **inetOrgPerson** | Internet-style user profile | Inherits **cn**, **sn**; may use **uid**, **mail** per schema |
| **groupOfNames** | Group containing member DNs | **cn**, **member** |

The object classes above are **STRUCTURAL** (except the base class **top**, which is ABSTRACT), and they cannot be substituted for one another arbitrarily. For instance, a groupOfNames entry **does not become a user** merely because it has a **uid**-like attribute or RDN.

**The RDN does not determine the objectClass.** To determine whether an entry is a person, group, or organizational unit, inspect **objectClass** and the schema. The RDN only describes how the entry is named in the tree.

Example:

~~~text
dn: uid=an,ou=people,dc=example,dc=org
RDN: uid=an
objectClass: inetOrgPerson
cn: An Tran
sn: Tran
~~~

If you omit **cn** or **sn** from this entry when creating it, the server may reject it because the **person/inetOrgPerson** schema requires them, even though **uid=an** in the DN is completely valid syntactically.

## 4. DN, RDN, base DN, and relative DN

One common source of errors in Spring LDAP is confusing an entry's DN parts with the **base DN** configured on the ContextSource.

Suppose the application connects to LDAP with:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-app,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Then:

| Concept | Example |
| --- | --- |
| LDAP base DN of ContextSource | **dc=example,dc=org** |
| Full DN of An | **uid=an,ou=people,dc=example,dc=org** |
| DN relative to base | **uid=an,ou=people** |
| Search branch DN | **ou=people** |
| RDN of An's entry | **uid=an** |
| Bind DN of the service account | **uid=svc-app,ou=service-accounts,dc=example,dc=org** |

The **bind DN** authenticates the application's account; the **base DN** defines the naming scope that ContextSource generally uses when executing LDAP commands. These two settings do not serve the same role and do not have to share the same parent branch.

For example, calling **LdapTemplate.lookup** with a relative DN:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "an")
    .build();
// relativeDn: uid=an,ou=people
~~~

LdapTemplate applies the ContextSource's configured base to access the entry corresponding to the full DN. If you also include **dc=example,dc=org** inside the relative DN while keeping the same base, you risk **appending the base twice**.

Conversely, DN reference values in attributes like a group's **member** are typically **full DNs**:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=an,ou=people,dc=example,dc=org
~~~

That means **the DN of the entry being operated on** by LdapTemplate and **an attribute value of type DN** have different semantics. Do not strip the base from **member** just because ContextSource has a base configured.

### 4.1. An RDN only needs to be unique within its parent

Two entries with the same **uid=an** can exist simultaneously in two branches:

~~~text
uid=an,ou=employees,dc=example,dc=org
uid=an,ou=contractors,dc=example,dc=org
~~~

These are **two distinct DNs**. If business logic requires **uid** to be unique across the whole organization, you must design additional safeguards: ID allocation rules, application-level uniqueness checks, directory overlays/constraints if supported, and concurrency testing on writes.

A DN can also change when moving an entry to another branch or changing its RDN. Changing **uid**, **cn**, or whichever attribute is used as the RDN is not simply equivalent to updating a Java field; you generally have to consider **rename/modDN** operations, naming rules, and DN references from other groups or services.

## 5. How to choose RDN names when designing a directory

There is no single right choice for every system. Ask: **what kind of entry is this, who manages its name, is the name stable, will it be used as a business key, and does data move across branches?**

### 5.1. Users: use cn or uid?

Both options can be valid for user entries:

~~~text
# Option A: RDN based on user ID
uid=an,ou=people,dc=example,dc=org

# Option B: RDN based on display name
cn=An Tran,ou=people,dc=example,dc=org
~~~

**Using uid as the RDN** is often convenient when `uid` rarely changes and has a clear provisioning policy. **Using cn as the RDN** can suit directories that prefer displaying people's names in the tree, though names are more likely to change, collide, or contain characters requiring escaping. **Both approaches require managing RDN uniqueness under the same parent**.

| Criterion | uid as RDN | cn as RDN |
| --- | --- | --- |
| Typical usage | User identifier | Common/display name |
| Impact of name changes | Lower if uid is stable | May require changing the DN if cn in the RDN changes |
| Collision risk | Depends on uid policy | Personal names are more prone to collisions |
| Required by LDAP? | No | No |
| Are cn/sn attributes on inetOrgPerson still required? | Yes | Yes |

Do not pick **uid** merely because it has the word **user** in its name. A system might use a UUID or another stable ID for identity synchronization, depending on the schema and directory type. Never allow end users to choose arbitrary RDNs or parent DNs without business constraints.

### 5.2. Units and groups: do not equate ou with a "folder"

An **ou=groups** branch can hold group **cn=reviewers**; an **ou=people** branch can hold user **uid=an**. This is a sensible convention, but **ou** is not a "create folder" keyword like a filesystem path.

An entry classified as an organizational unit has the **organizationalUnit** schema and attributes, while a **groupOfNames** group entry has the **cn/member** schema. An LDAP tree is a structure of **schema-governed entries**, not a collection of arbitrary folders.

Users can also reside directly under a suffix or under a branch with a different RDN, provided the server permits it and the structure fits business needs.

### 5.3. Names in a DN must obey server rules

LDAP syntax allows various RDN types, but a real directory may also enforce:

- **Schema**: attributes in the entry must be valid for its objectClass.
- **Name forms / DIT structure rules** if implemented by the directory.
- **ACLs**: the account must have permission to create/move/rename under the parent.
- **Uniqueness rules** and organizational ID-provisioning workflows.
- **Product rules**: Active Directory, OpenLDAP, and other LDAP servers do not necessarily accept identical data or identity structures.

That is why you cannot deduce syntax and validity solely from whether a DN "looks like" **uid=...** or **cn=...**.

## 6. DN formatting and escaping: do not concatenate strings manually

LDAP DNs under RFC 4514 have strict syntax. Values containing commas, plus signs, equals signs, backslashes, leading `#`, or spaces in special positions must be handled properly.

Example of a full name containing a comma:

~~~text
cn=Tran\, An,ou=people,dc=example,dc=org
~~~

In the DN, the comma **after the escape character** belongs to the **cn** value; the remaining commas separate RDNs. If code is written as:

~~~java
String dn = "cn=" + nameFromRequest + ",ou=people,dc=example,dc=org";
~~~

then **nameFromRequest** can alter the DN structure, resolve to the wrong entry, or become an LDAP injection vector.

In Spring LDAP, prefer structured APIs:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String nameFromRequest = "Tran, An";

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("cn", nameFromRequest)
        .build();
// Built with an RDN and escaped according to DN syntax.
~~~

Keep two concepts separate:

1. **DN escaping** is used when building DNs/RDNs.
2. **LDAP filter escaping** is used when placing values inside search conditions.

These two syntaxes are **different**. When searching by `cn`, let **LdapQueryBuilder** handle filter value escaping instead of escaping with DN rules and inserting into a filter.

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// cn is a fixed attribute type chosen by the application.
// The value may contain special characters, which are handled by the query builder.
ldapTemplate.search(
        query().base("ou=people").where("cn").is(nameFromRequest),
        (org.springframework.ldap.core.AttributesMapper<String>)
                attrs -> (String) attrs.get("cn").get()
);
~~~

**Never accept raw attribute names or filter operators from a request**. Escaping values does not make an arbitrary attribute type safe or authorized. Applications should allowlist queryable attributes such as **uid**, **cn**, and **mail**, and restrict search base and scope as needed.

## 7. Working with dc, ou, cn, uid in Spring LDAP

### 7.1. Sample data

Assume the entries below exist on an LDAP server with the corresponding standard schema:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org

dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=an,ou=people,dc=example,dc=org
~~~

The LDIF shows parent entries before child entries for clarity. On a real server, the **dc=example,dc=org** suffix may already exist or be managed via a bootstrap process; avoid importing duplicate entries that already exist.

### 7.2. Service for reading and searching users

Use Spring Boot with **spring-boot-starter-data-ldap** or an equivalent Spring LDAP configuration. Below is a service using Java 17+ and LdapTemplate:

~~~java
package org.example.directory;

import java.util.List;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonView(String uid, String commonName, String mail) {}

@Service
public class PersonDirectoryReader {
    private static final String PEOPLE_BASE = "ou=people";

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // When the uid RDN is known, build a safe relative DN.
    public PersonView lookupByUid(String uid) {
        validateUid(uid);
        Name relativeDn = LdapNameBuilder.newInstance(PEOPLE_BASE)
                .add("uid", uid).build();
        return ldapTemplate.lookup(relativeDn, PERSON_MAPPER);
    }

    // When the DN is not yet known, search by attribute value.
    public List<PersonView> searchByUid(String uid) {
        validateUid(uid);
        return ldapTemplate.search(
                query().base(PEOPLE_BASE)
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid),
                PERSON_MAPPER);
    }

    // Common name cn is not guaranteed unique: return List.
    public List<PersonView> searchByCommonName(String cn) {
        if (cn == null || cn.isBlank() || cn.length() > 256) {
            throw new IllegalArgumentException("Invalid cn");
        }
        return ldapTemplate.search(
                query().base(PEOPLE_BASE)
                        .where("objectClass").is("inetOrgPerson")
                        .and("cn").is(cn),
                PERSON_MAPPER);
    }

    private static final AttributesMapper<PersonView> PERSON_MAPPER =
            attrs -> new PersonView(
                    required(attrs, "uid"),
                    required(attrs, "cn"),
                    optional(attrs, "mail"));

    private static String required(Attributes attrs, String name)
            throws NamingException {
        String value = optional(attrs, name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing attribute: " + name);
        }
        return value;
    }

    private static String optional(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object raw = attribute.get();
        if (!(raw instanceof String value)) {
            throw new IllegalArgumentException("Invalid type: " + name);
        }
        return value;
    }

    private static void validateUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

Key takeaways:

- **lookupByUid** assumes a model where user RDNs use **uid** inside **ou=people**. If the actual directory uses **cn** as the RDN, such a prebuilt UID lookup will not reach the right entry; instead, **search by uid to obtain the real DN**.
- **searchByUid** queries the **uid** attribute in entries via a filter; it does not require the RDN to use `uid`.
- **searchByCommonName** returns a **List**, because **cn** is not a unique key.
- **LdapQueryBuilder** handles filter value escaping and **LdapNameBuilder** handles DN syntax.
- **AttributesMapper** maps only the attributes used in the Java model. Never infer entry type from a DN prefix.

**Technical note:** this snippet assumes the attributes being read hold a single string value. LDAP attributes can be multi-valued or binary; in a real application, check value counts/types and validate data against the schema.

### 7.3. Creating an entry requires valid objectClass and attributes

When creating an **inetOrgPerson** entry with LdapTemplate, in addition to the **uid** RDN, you must include `objectClass` and the required attributes **cn** and **sn**:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "binh";
Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid).build();

Attributes attrs = new BasicAttributes(true);
BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("person");
classes.add("organizationalPerson");
classes.add("inetOrgPerson");
attrs.put(classes);
attrs.put("uid", uid);
attrs.put("cn", "Binh Le");
attrs.put("sn", "Le");
attrs.put("mail", "binh@example.org");

ldapTemplate.bind(relativeDn, null, attrs);
~~~

This snippet lives inside a service that already has **ldapTemplate**, and assumes the **ou=people** branch already exists. The **bind** operation here creates the entry; it does not automatically create missing parent entries. The server still validates the schema, ACLs, attribute syntax, and DN validity.

If **uid=binh,ou=people** already exists, creating the same DN again will generally be rejected. Do not rely on a prior **search** result as an absolute guarantee against duplicates under concurrency; handle errors from the write operation itself.

### 7.4. Spring Data LDAP repositories and annotations

When using the repository model, you can map an entry with a dedicated Java class:

~~~java
package org.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=people",
        objectClasses = {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        })
public class PersonEntry {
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

    public PersonEntry() {}
    // Add appropriate getters/setters or field accessors.
}
~~~

~~~java
package org.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
~~~

**@Entry** specifies the object classes used for mapping; **@Id** holds the DN; **@Attribute** connects the Java field to the LDAP attribute. Spring Data LDAP **does not create dc/ou/cn/uid as Java keywords** and does not define schemas on the directory. If the Java class is named **PersonEntry** but the LDAP entry lacks **sn**, the server can still reject the save operation.

For a directory that uses **cn** instead of **uid** for user RDNs, design how the corresponding DN is resolved in **@Id**, mappers, or read workflows. Do not reuse the `uid`-RDN lookup code from the earlier example while assuming every repository will fix the DN automatically.

## 8. Searching: attribute names are not fixed paths

LDAP filters can directly reference any attributes supported by the server/schema:

~~~ldap
(uid=an)
(cn=An Tran)
(&(objectClass=inetOrgPerson)(mail=an@example.org))
~~~

Each expression tests an **attribute value**; the attribute does not need to be a component of the DN.

For example, the following user:

~~~text
DN: cn=An Tran,ou=employees,dc=example,dc=org
uid: an
cn: An Tran
sn: Tran
~~~

can still match **(uid=an)** even though the DN starts with **cn=...**, as long as the entry has the **uid** attribute and the query scope covers that entry.

**Search base** determines which subtree is searched. If you only search under **ou=people**, a user in **ou=employees** is outside the search scope. This does not depend on whether the filter uses **cn** or **uid**.

The **object**, **one-level**, and **subtree** choices also affect result scope; maximum result counts, timeouts, paging, and ACLs depend on the server and its configuration. Do not assume a query by **uid** implicitly returns a single entry across the entire organization.

### 8.1. Values and attribute names follow different rules

Values such as **an** or **An Tran** may come from users, whereas attribute names like **uid**, **cn**, and **mail** must come from trusted code or configuration. Safe querying must:

1. Fix or allowlist permitted attribute types.
2. Escape filter values via a builder.
3. Fix/constrain the search base and scope.
4. Limit returned data, enforce authorization checks, and handle multi-valued data.

Never construct filters by string concatenation such as **"(cn=" + requestValue + ")"**, and never let requests arbitrarily choose **attributeType**, **baseDn**, and **searchScope** that could read any branch.

## 9. Characteristics of different LDAP directory types

**dc**, **ou**, **cn**, and **uid** are common names in LDAP schemas, but exact rules depend on the directory:

| Aspect | What to verify |
| --- | --- |
| **Suffix / base DN** | Does the server use **dc=...**, **o=...**, or another naming context? |
| **User RDN attribute** | **uid**, **cn**, or another attribute? |
| **Actual objectClass** | **inetOrgPerson**, a vendor-specific class, or an extended class? |
| **Login identifier attribute** | **uid**, **userPrincipalName**, **sAMAccountName**, or a custom rule? |
| **Uniqueness** | Only DN uniqueness under one parent, or an attribute uniqueness constraint? |
| **OU organization** | Are there **ou=people**, **ou=groups** branches, or a multi-level hierarchy? |
| **Schema and ACLs** | Which attribute types exist, what are MUST/MAY rules, and where can the account read/write? |

For example, **Active Directory** commonly uses its own attributes and object classes. Practicing with OpenLDAP or an embedded LDAP server does not mean every entry-creation command will work unchanged on AD DS. DN patterns and bases must come from the real directory's configuration, not be guessed from Java package names.

## 10. Common errors and how to diagnose them

| Symptom | Common cause | How to resolve |
| --- | --- | --- |
| **No such object (32)** on lookup | Wrong DN construction or base appended twice; parent does not exist | Check full DN, base DN, and naming context |
| Searching by **uid** returns nothing | `uid` exists as an attribute, but search base does not cover it, or value does not exist | Expand to the proper subtree; verify entry attributes and filter |
| Searching by **cn** returns multiple results | `cn` is not a unique key | Return a list; use a stable DN/ID to disambiguate |
| **Object class violation (65)** when adding a person | Missing **cn/sn**, or invalid class/attribute combination per schema | Check **MUST/MAY** on the objectClass |
| **Undefined attribute type (17)** | Application uses an attribute name absent from the server schema | Inspect actual attributeTypes/schema |
| **Invalid DN syntax (34)** | Value has special characters, and DN was concatenated incorrectly | Use LdapNameBuilder/JNDI Rdn |
| **Entry already exists (68)** | Duplicate DN under the same parent | Handle write conflicts; do not rely solely on a prior search |
| **Insufficient access rights (50)** | Bind account lacks permission | Check ACLs on the branch and attributes |
| User name change breaks references | RDN contains `cn`, DN was renamed, but references were not updated | Define a rename workflow and synchronize memberships |
| Results differ between two LDAP servers | Different schemas, ACLs, naming contexts, replication, or product policies | Inspect each server and reduce hardcoded assumptions |

When the same input has multiple issues, the server may fail on the very first check. Therefore, reading the LDAP result alongside the submitted DN, base, objectClass, and attributes (without logging passwords or sensitive attributes) aids diagnosis far better than looking solely at the Spring exception class name.

## 11. Practice testing against a directory

Prepare a test directory with suffix **dc=example,dc=org**, branches **ou=people** and **ou=groups**, and a test account with read/write permissions. Seed data using the LDIF from section 7 with an appropriate tool; never run create/delete test cases against a production directory.

### 11.1. Observing DNs and attribute types

Example using an LDAP client:

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-app,ou=service-accounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s sub \
  "(objectClass=inetOrgPerson)" dn objectClass uid cn sn mail
~~~

Here:

- **-b** is the search base, **not a uid value**.
- **objectClass** specifies the kind of entry being searched.
- **uid/cn/sn/mail** are the attributes requested from the server.
- **dn** shows the full path to the entry, letting you see whether the RDN actually uses **uid** or **cn**.

The client must verify the server certificate/hostname per TLS configuration; **-W** prompts interactively for the password. Never place real passwords on the command line or disable certificate verification just to get a test running.

### 11.2. Test matrix

| Case | Action | Expected result |
| --- | --- | --- |
| **Read person by DN** | Lookup **uid=an,ou=people** | Succeeds if the entry uses `uid` as RDN and base is right |
| **Search by attribute** | Search **(uid=an)** under **ou=people** | Returns the matching entry regardless of RDN attribute |
| **Change RDN convention** | Create a test entry with RDN **cn=...** and attribute **uid** (if server allows) | `uid` search still finds it; prebuilt `uid`-RDN lookup may fail |
| **Same uid in two branches** | Create the same `uid` under two different parents | Two distinct DNs; a broad search may return both entries |
| **Missing MUST attribute** | Create an `inetOrgPerson` without `sn` | Directory rejects it |
| **Name with comma** | Build DN with `LdapNameBuilder` | Syntactically valid DN without splitting RDNs |
| **Wrong base DN** | Query outside the configured subtree | Not found or `noSuchObject` depending on operation |
| **Group referencing users** | Create `groupOfNames` with `member` set to full DNs | `member` holds exact full DNs without stripped base |
| **Business-invalid UID/cn** | Submit overly long or malformed data | Validation rejects before writing |
| **Missing write permission** | Create entry with a read-only bind account | LDAP rejects the write |
| **Special filter characters** | Search with input containing asterisks or parentheses | Builder escapes the value without broadening the filter |

In JUnit, write integration tests against a real directory or an embedded LDAP server with an appropriate schema, seed/clean up data independently, and assert against **full DN**, **RDN**, **objectClass**, and **uid/cn/sn**. Mocking LdapTemplate cannot prove the server actually accepts your schema, DNs, or ACLs.

## 12. Common misconceptions

**"dc, ou, cn, uid are fixed LDAP folders/keywords."** No. They are **attribute types** belonging to the LDAP schema; using them as RDNs or tree structure is a convention that must match the server and application.

**"An entry with ou in its DN must be an organizationalUnit."** No. A DN can contain the **ou** RDN of a parent entry; a child entry's type must be read from the child's own `objectClass`.

**"Every user has a DN starting with uid."** No. A user can use **cn** or another suitable name as the RDN. The **uid** attribute can exist in the entry without appearing in the DN.

**"cn is only for users."** No. **cn** is also used for groups and many other entry types.

**"uid is a unique ID in every LDAP system."** No. The DN identifies an entry in the tree; the uniqueness scope of **uid** depends on policy/schema and directory enforcement mechanisms.

**"Setting a base DN in Spring LDAP means all member values must be written relatively."** No. DN-typed attribute references normally store **full DNs**; the base DN primarily governs how search/lookup operations address entries.

**"If an entry has a valid RDN, its internal data is valid."** No. The LDAP server also checks **objectClass**, MUST/MAY attributes, syntax, ACLs, and naming constraints.

## 13. Summary and practice exercises

**dc**, **ou**, **cn**, and **uid** are all **attribute names defined in the LDAP schema**. Directory administrators often choose them to name entries via RDNs, but LDAP does not enforce a single fixed tree like **uid → ou → dc** and does not assign a fixed "folder" role to each name. To understand an entry, combine **DN/RDN**, **objectClass**, **actual attributes**, **schema**, **base DN**, **ACLs**, and server configuration.

In **Spring Data LDAP**, choosing **safe DNs**, searching **by attributes instead of guessing RDNs**, and mapping entities according to the schema keep applications flexible across directories. For CRUD, build DNs with **LdapNameBuilder**, build filters with **LdapQueryBuilder**, verify TLS connections, and test behavior against the target directory.

**Exercises:**

1. In the DN **uid=an,ou=people,dc=example,dc=org**, what are the RDN, parent DN, and base DN if Spring LDAP configures **base=dc=example,dc=org**?
2. Why can **(uid=an)** still match an entry whose DN begins with **cn=An Tran**? State the conditions on search base and attributes.
3. Design two trees: one with users under **ou=people**, and one under **ou=employees** using **cn** as the RDN. Compare `lookupByUid` with `searchByUid`.
4. An organization has two people with the same **cn**. Explain why searching by **cn** must check for multiple results, and when **uid** can also collide.
5. Create an **inetOrgPerson** entry with a **uid** RDN while intentionally omitting **sn**. Explain why the schema error does not originate from **uid**.
6. Why must you construct full DNs when writing **member** on `groupOfNames`, even though LdapTemplate uses a base DN?
7. Show how to handle the name **Tran, An** when used as the **cn** RDN, and explain the difference between DN escaping and filter escaping.
8. Inspect a real directory's schema to verify what attribute types **dc**, **ou**, **cn**, and **uid** are; confirm user `objectClass` and naming conventions before writing a repository.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — entries, naming, attribute types, objectClasses, and schema.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) — DN, RDN, and escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — search filter syntax and escaping.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519) — common attributes and classes such as **cn**, **uid**, **organizationalUnit**, and **person**.
- [RFC 2247 — Using Domains in LDAP/X.500 Distinguished Names](https://www.rfc-editor.org/rfc/rfc2247) — convention for modeling domain components with **dc**.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) and [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — DN builders, LdapTemplate, ODM, and repositories.
