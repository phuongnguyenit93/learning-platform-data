# DirContext, LdapContext, and Attribute Objects

## 1. Objectives and Position in the Spring Data LDAP Architecture

When accessing an LDAP directory service from Java, **JNDI** (*Java Naming and Directory Interface*) is the foundational API layer: it represents paths in the directory tree using names, operates on entries through `DirContext`, and represents entry data via `Attributes`/`Attribute`. `LdapContext` is a form of `DirContext` that adds capabilities specific to the LDAP protocol, such as **LDAP controls** and **extended operations**.

In a **Spring Data LDAP** application, developers typically interact with repositories, ODM entities, or `LdapTemplate`. Understanding the underlying JNDI APIs helps explain how DNs, `objectClass`, schemas, queries, CRUD operations, connection security, and exceptions actually operate.

After this lesson, you will be able to:

- Distinguish between `Context`, `DirContext`, `LdapContext`, `LdapContextSource`, and `DirContextOperations`.
- Read, create, modify, and search entries using `Attributes`, `Attribute`, `SearchResult`, `ModificationItem`, and `SearchControls`.
- Explain the resource management and data mapping responsibilities of `LdapTemplate` compared to raw JNDI.
- Use APIs to construct DNs and build filters properly to avoid syntax errors and LDAP injection.
- Choose the appropriate abstraction when performing repository operations, reading attributes, or using LDAP-specific capabilities.

## 2. The LDAP Directory Tree and the Context Concept

An LDAP directory is a hierarchical namespace. Each entry has a **distinguished name (DN)** and a set of attributes; `objectClass` values determine the entry type along with the required or allowed attributes according to the schema.

Illustrative directory example:

```text
dc=example,dc=org                     <- base DN
|
+-- ou=people                          <- organizational unit
|   +-- uid=alice                      <- user entry
|   +-- uid=bob
|
+-- ou=groups                          <- groups branch
    +-- cn=developers

Full DN of Alice:
uid=alice,ou=people,dc=example,dc=org
```

LDAP DNs and Java packages are two different concepts. `ou=people` is a **relative name in the directory**; `com.example.identity.ldap` is a package containing Java classes. If Spring LDAP's `ContextSource` already has base DN `dc=example,dc=org`, the DNs passed into many `LdapTemplate` operations are typically **relative to that base**; for example, `uid=alice,ou=people`.

In JNDI, a **context** is a point of view into a namespace. It provides name lookup and navigation operations; a **directory context** adds the ability to query entries by attributes. Not every context object is a Java entry with all fields pre-mapped.

```text
Spring Service
   |
   +-- Spring Data LDAP Repository  ---> ODM entity (@Entry / @Attribute)
   |                                      |
   +-- LdapTemplate ----------------------+  (Spring LDAP API level)
           |
           v
     ContextSource / LdapContextSource
           |
           v
     JNDI DirContext  --(can be)--> LdapContext
           |
           +-- lookup / search / bind / modify / delete
           |
           v
     LDAP provider -> LDAP/LDAPS server -> entry/attributes
```

The name `LdapContextSource` is easy to confuse: this is a **Spring LDAP class for creating JNDI contexts**, not the `javax.naming.ldap.LdapContext` interface.

## 3. The Context → DirContext → LdapContext Hierarchy

The key interfaces reside in the Java SE standard library:

```java
javax.naming.Context
    ^
    |
javax.naming.directory.DirContext
    ^
    |
javax.naming.ldap.LdapContext
```

`DirContext` **extends** `Context`; `LdapContext` **extends** `DirContext`. Therefore, an `LdapContext` has all the operations of `DirContext`, while a `DirContext` does not necessarily expose LDAP-specific control APIs.

| Type | Package | Primary role | Selected operations |
| --- | --- | --- | --- |
| `Context` | `javax.naming` | Look up and manage names in a namespace. | `lookup`, `bind`, `rebind`, `unbind`, `list`, `close`. |
| `DirContext` | `javax.naming.directory` | Operate on entries and attribute sets in a directory service. | `getAttributes`, `modifyAttributes`, `search`, `createSubcontext`. |
| `LdapContext` | `javax.naming.ldap` | LDAPv3-specific capabilities, especially controls/extended operations. | `setRequestControls`, `getResponseControls`, `extendedOperation`, `reconnect`. |
| `ContextSource` | `org.springframework.ldap.core` | Spring interface providing JNDI contexts for operations. | `getReadOnlyContext`, `getReadWriteContext`. |
| `LdapContextSource` | `org.springframework.ldap.core.support` | Configures server address, base DN, and bind credentials to provide contexts. | Configures URL, base DN, bind credentials. |
| `DirContextOperations` | `org.springframework.ldap.core` | Spring interface representing an entry and attribute changes at a convenient level. | `getStringAttribute`, `setAttributeValue`, `getDn`. |

### 3.1. What can DirContext do?

`DirContext` operations have two forms of names: a `String` or a `javax.naming.Name`. Using `Name`/`LdapName` represents each RDN component accurately and avoids manually concatenating special characters.

| JNDI Operation | Meaning | LDAP Equivalent |
| --- | --- | --- |
| `getAttributes(dn)` | Read all or selected attributes of an entry. | LDAP search/read entry. |
| `search(base, filter, controls)` | Find entries matching a filter within the specified scope. | LDAP Search. |
| `createSubcontext(dn, attributes)` | Create a new entry with an initial attribute set. | LDAP Add. |
| `modifyAttributes(dn, changes)` | Add, replace, or remove attribute values. | LDAP Modify. |
| `destroySubcontext(dn)` | Delete a child entry (subject to server constraints). | LDAP Delete. |
| `rename(oldDn, newDn)` | Rename an RDN or move an entry if allowed by the server. | LDAP Modify DN. |
| `getSchema(...)` | Access schema provided by the provider/server. | LDAP schema-related operations. |

Some `Context` methods like `bind`/`unbind` can also be used with the LDAP provider, but when adding an entry with attributes, `createSubcontext(dn, attributes)` expresses the intent more directly.

### 3.2. What does LdapContext add?

`LdapContext` is used when an application needs LDAPv3 features beyond basic search/attribute modification operations:

- `setRequestControls(Control[] controls)`: sends **request controls** along with an LDAP operation, such as paged results.
- `getRequestControls()`: reads the controls currently configured on the context.
- `getResponseControls()`: reads **response controls** attached to the most recent operation, if returned by the server.
- `extendedOperation(ExtendedRequest request)`: sends an LDAP extended operation. StartTLS is one case, though the TLS negotiation and certificate verification flow must be implemented properly.
- `newInstance(Control[] controls)`: creates a new context with the same environment and a distinct set of request controls.
- `reconnect(Control[] controls)`: re-establishes the connection/authentication according to the provider contract.

Example reading response controls in **raw JNDI**, when the provider actually returns an `LdapContext`:

```java
import javax.naming.directory.DirContext;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;

void inspectResponseControls(DirContext context) throws Exception {
    if (context instanceof LdapContext ldapContext) {
        Control[] controls = ldapContext.getResponseControls();
        if (controls != null) {
            for (Control control : controls) {
                System.out.println("Control OID: " + control.getID());
            }
        }
    }
}
```

Do not unconditionally cast from `DirContext` to `LdapContext`: the `DirContext` contract does not guarantee this extended interface. Some request/response controls depend on the LDAP server, the LDAP provider, and the individual operation; having no response controls is a valid situation.

> `LdapContext` in JNDI **does not automatically make a connection secure**. Security comes from properly configuring LDAPS or StartTLS, verifying certificates, and enforcing server authentication/authorization policies.

## 4. Objects Representing Entry Data

An LDAP entry is not like an SQL record with fixed scalar columns. An entry has a set of attributes, can have **multiple values for the same attribute name**, and some operational attributes are only returned when explicitly requested.

### 4.1. Attributes — a collection of Attribute objects

`javax.naming.directory.Attributes` is a collection holding the `Attribute` objects of an entry. `get(String attrID)` returns an `Attribute` or `null` if that attribute is absent. A common implementation is `BasicAttributes`.

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

Attributes person = new BasicAttributes(true); // true: attribute names are case-insensitive

Attribute objectClasses = new BasicAttribute("objectClass");
objectClasses.add("top");
objectClasses.add("person");
objectClasses.add("organizationalPerson");
objectClasses.add("inetOrgPerson");

person.put(objectClasses);
person.put("uid", "alice");
person.put("cn", "Alice Nguyen");
person.put("sn", "Nguyen");
person.put("mail", "alice@example.org");

Attribute cn = person.get("cn");
String fullName = cn == null ? null : (String) cn.get();
```

`new BasicAttributes(true)` selects case-insensitive **attribute name** comparison inside the Java object. It does not alter the LDAP schema, does not make attribute values case-insensitive, and does not determine the server's matching rules.

### 4.2. Attribute — one name, potentially multiple values

`javax.naming.directory.Attribute` describes an attribute name and its set of values. Some methods:

| Method | Meaning | Notes |
| --- | --- | --- |
| `getID()` | Gets the attribute name, e.g. `member`. | Casing is not necessarily identical to the source. |
| `size()` | Number of values. | Can be 0. |
| `get()` | Gets a value. | Can throw `NamingException` if there is no value. |
| `get(int index)` | Gets the value at the specified index. | Do not infer meaningful LDAP ordering if the attribute is unordered. |
| `getAll()` | Returns a `NamingEnumeration<?>` of the values. | Read with proper type checks and close the enumeration. |
| `add(Object value)` | Adds a value to the attribute in Java. | Does not mean it has been written to the LDAP server. |
| `remove(Object value)` | Removes a value from the Java object. | Must call a modify operation to persist to the directory. |

Example of a multi-valued attribute such as group `member` or `telephoneNumber`:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import java.util.ArrayList;
import java.util.List;

static List<String> readValues(Attribute attribute) throws Exception {
    List<String> values = new ArrayList<>();
    if (attribute == null) {
        return values;
    }

    NamingEnumeration<?> items = attribute.getAll();
    try {
        while (items.hasMore()) {
            Object value = items.next();
            if (value instanceof String text) {
                values.add(text);
            }
        }
    } finally {
        items.close();
    }
    return values;
}
```

In LDAP, attributes can hold binary values like `byte[]` (for instance photos or certificates), or other types provided by the provider. Therefore, casting every value to `String` is unsafe. If an attribute is **unordered**, `get(0)` does not mean "the primary value".

### 4.3. SearchResult, SearchControls, and ModificationItem

Three objects commonly paired with `DirContext`:

- `SearchResult` (`javax.naming.directory`): a single search result containing the relative name, object information (if returned), and the entry's `getAttributes()`.
- `SearchControls`: describes how to search: `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE`; attributes to return, result count limit, and search time limit.
- `ModificationItem`: describes **a single change** consisting of an operation (`ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, or `REMOVE_ATTRIBUTE`) and an `Attribute` object.

Example of scope selection:

```text
searchBase = "ou=people"

OBJECT_SCOPE    -> only the ou=people entry
ONELEVEL_SCOPE  -> immediate child entries of ou=people
SUBTREE_SCOPE   -> ou=people and all descendant entries at any depth below
```

Do not confuse `SearchControls.SUBTREE_SCOPE` with specifying a base DN: one value is the **scope**, while the other is the **starting location** of the search.

## 5. Raw JNDI Examples: Reading, Searching, Creating, and Updating Entries

The code snippets below demonstrate the JNDI objects directly. Assume `DirContext context` has been created, bound to a test LDAP server, and has base DN `dc=example,dc=org`. Paths in the examples are DNs relative to the base. In real applications, you typically use `LdapTemplate` to avoid managing contexts in every method.

### 5.1. Reading attributes of a DN

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

static String readCommonName(DirContext context) throws Exception {
    Attributes attributes = context.getAttributes(
        "uid=alice,ou=people",
        new String[] { "cn", "mail" }
    );

    Attribute cn = attributes.get("cn");
    return cn == null ? null : (String) cn.get();
}
```

To optimize data transfer, request only the attributes actually needed. When an entry does not exist, the provider typically throws `javax.naming.NameNotFoundException`; when only a particular attribute is missing, `Attributes.get("attribute")` returns `null`.

### 5.2. Searching with SearchControls

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import java.util.ArrayList;
import java.util.List;

static List<String> searchCommonNames(DirContext context, String surname)
        throws Exception {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(new String[] { "cn" });
    controls.setCountLimit(100);
    controls.setTimeLimit(5000); // JNDI-side search processing limit, in ms

    NamingEnumeration<SearchResult> matches = context.search(
        "ou=people",
        "(sn={0})",
        new Object[] { surname },
        controls
    );

    List<String> names = new ArrayList<>();
    try {
        while (matches.hasMore()) {
            SearchResult result = matches.next();
            Attributes attributes = result.getAttributes();
            if (attributes.get("cn") != null) {
                names.add((String) attributes.get("cn").get());
            }
        }
    } finally {
        matches.close();
    }
    return names;
}
```

Here `"(sn={0})"` is paired with a parameter array so the provider encodes the value inside the **LDAP search filter**. Never concatenate `"(sn=" + surname + ")"` directly from untrusted data. `setCountLimit(100)` is a client-side request limit; the server's own limit may still be stricter. `setTimeLimit` does not replace **network timeouts** or connection timeout settings.

### 5.3. Creating an entry and modifying attributes

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

static void addPerson(DirContext context) throws Exception {
    Attributes attrs = new BasicAttributes(true);
    Attribute classes = new BasicAttribute("objectClass");
    classes.add("top");
    classes.add("person");
    classes.add("organizationalPerson");
    classes.add("inetOrgPerson");

    attrs.put(classes);
    attrs.put("uid", "carol");
    attrs.put("cn", "Carol Nguyen");
    attrs.put("sn", "Nguyen"); // required by objectClass person
    attrs.put("mail", "carol@example.org");

    DirContext created = context.createSubcontext(
        "uid=carol,ou=people", attrs
    );
    try {
        // Entry has been created. No additional save() call is needed.
    } finally {
        created.close();
    }
}

static void changeMail(DirContext context) throws Exception {
    ModificationItem[] modifications = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "carol.new@example.org")
        )
    };
    context.modifyAttributes("uid=carol,ou=people", modifications);
}
```

`DirContext.ADD_ATTRIBUTE` adds values/attributes, `REPLACE_ATTRIBUTE` replaces, and `REMOVE_ATTRIBUTE` removes according to LDAP Modify semantics. These operations are governed by schema, objectClass, and ACL constraints: creating an entry missing `cn`/`sn` or modifying a disallowed attribute will be rejected by the server.

**JNDI resource management:** the example receives an existing `DirContext` to stay focused on the API. Whatever code **creates a context** must close it via `close()` in `finally`; `DirContext` is not by default an `AutoCloseable` resource for use in `try-with-resources`. The `NamingEnumeration` from a search operation should also be closed after iteration.

## 6. How Does Spring LDAP Wrap JNDI Operations?

In Spring, `ContextSource` creates a `DirContext` with the configured URL, base DN, and bind identity. `LdapTemplate` obtains a context for an operation, executes the JNDI operation, translates most JNDI exceptions into Spring LDAP unchecked exceptions, and manages closing/releasing the context according to the framework's lifecycle.

```text
Repository / Service
       |
       +--> LdapTemplate.search / lookup / bind / modify
                |
                +--> ContextSource.getReadOnlyContext()
                |           or getReadWriteContext()
                |
                +--> JNDI DirContext
                |
                +--> AttributesMapper / ContextMapper
                |
                +--> Release context; translate NamingException
```

`getReadOnlyContext()` and `getReadWriteContext()` describe **access intent** on the Spring side. Actual read/write permissions are determined by the bind account and the LDAP server's ACLs; calling `getReadWriteContext()` does not elevate privileges on its own.

### 6.1. Reading with AttributesMapper

`AttributesMapper<T>` receives `javax.naming.directory.Attributes` and turns it into a plain Java object. Example with Spring Boot auto-configured `LdapTemplate`, with base DN `dc=example,dc=org`:

```java
package com.example.identity;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PeopleSearchService {

    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> bySurname(String surname) {
        return ldapTemplate.search(
            LdapQueryBuilder.query()
                .base("ou=people")
                .where("sn").is(surname),
            (AttributesMapper<PersonSummary>) attrs -> {
                String cn = (String) attrs.get("cn").get();
                var mail = attrs.get("mail");
                String email = mail == null ? null : (String) mail.get();
                return new PersonSummary(cn, email);
            }
        );
    }

    public record PersonSummary(String commonName, String email) {}
}
```

Inside the lambda, `AttributesMapper` only needs to read the required attributes; an ODM entity is not required yet. The example assumes valid person entries have `cn`, and `mail`, if present, is a single value readable as a string. When working with multi-valued or binary attributes, read via enumeration and handle types appropriately.

`LdapQueryBuilder` constructs search conditions and encodes filter parameters, avoiding direct insertion of input into query syntax. `LdapTemplate.search(...)` returns a list: no entries matching the filter usually results in an empty list, not an error. If the query's base DN does not exist, an exception can still be thrown.

### 6.2. When DN and metadata are needed: ContextMapper

`ContextMapper<T>` receives an entry's context object (which Spring LDAP typically represents as `DirContextOperations`/`DirContextAdapter`). It is suitable when you need the DN, contextual information, or attribute change-tracking support.

Comparison:

| Criterion | `AttributesMapper<T>` | `ContextMapper<T>` |
| --- | --- | --- |
| Input data | `Attributes` of the entry. | Context of the entry, providing access to both DN and attributes. |
| Common use case | Lightweight DTO retrieving only a few attributes. | Needs DN and entry-level information. |
| Complexity | Low, focused on data. | More flexible, requires understanding how Spring creates context adapters. |
| Modifying entries | Not the primary mechanism for persisting changes. | Can be combined with `DirContextOperations` and `LdapTemplate.modifyAttributes`. |

Example of retrieving a DN and updating `mail` via `DirContextOperations`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

static void updateMail(LdapTemplate template, String uid, String newMail) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();

    DirContextOperations entry = template.lookupContext(dn);
    entry.setAttributeValue("mail", newMail);
    template.modifyAttributes(entry);
}
```

Here `DirContextOperations` is **not** `javax.naming.directory.DirContext`. It is Spring's abstraction for entry data, supporting attribute reading and tracking modifications relative to loaded data; `LdapTemplate.modifyAttributes(entry)` sends the necessary changes back to the directory. When changing a DN/RDN, an appropriate rename operation must be considered; you cannot simply edit the DN string as an ordinary attribute.

### 6.3. Relationship with Spring Data LDAP Repository and ODM

At the higher layer, entities typically declare `@Entry`, `@Id`, and `@Attribute`:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class LdapPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public LdapPerson() {}
    // Add getters/setters for the fields in a real project.
}
```

A Spring Data LDAP repository operates on `LdapPerson` instead of handling `Attributes` manually in each method. Underneath, however, the framework still converts entries/attributes through the LDAP APIs to read, search, and update. When schemas or value types mismatch, the issue may originate from ODM mapping **or** the directory response; understanding `Attribute` and `DN` helps pinpoint bugs at the right layer.

## 7. DN, Filter, and Schema: Three Different Sets of Rules

### 7.1. A DN is not a filter

A DN contains an ordered sequence of **relative distinguished names** (RDNs) indicating an entry's path; an LDAP filter expresses a **search condition**:

```text
Full DN:
uid=alice,ou=people,dc=example,dc=org

Relative DN with respect to dc=example,dc=org:
uid=alice,ou=people

LDAP search filter:
(&(objectClass=inetOrgPerson)(uid=alice))
```

With untrusted input, build DNs using `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", userInput)
    .build();
```

For filters, use `LdapQueryBuilder` or JNDI parameter placeholders:

```java
// Spring LDAP:
var filterQuery = org.springframework.ldap.query.LdapQueryBuilder
    .query()
    .base("ou=people")
    .where("uid").is(userInput);

// Direct JNDI: use "(uid={0})" and Object[] parameters.
```

**DN escaping** and **filter escaping** follow different rules; a string escaped for a filter is not automatically safe to embed in a DN. Never manually split/join DNs by commas because RDN values may contain characters that require escaping.

### 7.2. objectClass and schema govern valid data

`objectClass` is itself an `Attribute` that can have multiple values. When creating an `inetOrgPerson` entry, the LDAP schema typically requires inherited attributes, such as `cn` and `sn` from `person`. The server may reject an entry missing required fields, using disallowed attributes, or assigning syntactically invalid values with a schema error.

Not all directories share the same schema. In particular, Active Directory and OpenLDAP can differ in supported classes and attributes. Inspect your actual server schema rather than assuming the `inetOrgPerson` example applies everywhere.

## 8. Resource, Connection, and Error Management

### 8.1. Who is responsible for closing the context?

With **raw JNDI**:

```java
import javax.naming.Context;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import java.util.Hashtable;

static void demoConnection(String bindDn, String password) throws Exception {
    Hashtable<String, Object> env = new Hashtable<>();
    env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
    env.put(Context.PROVIDER_URL,
            "ldaps://ldap.example.org:636/dc=example,dc=org");
    env.put(Context.SECURITY_AUTHENTICATION, "simple");
    env.put(Context.SECURITY_PRINCIPAL, bindDn);
    env.put(Context.SECURITY_CREDENTIALS, password);

    // The timeout properties below are specific to the JDK's JNDI LDAP provider.
    env.put("com.sun.jndi.ldap.connect.timeout", "3000");
    env.put("com.sun.jndi.ldap.read.timeout", "5000");

    DirContext context = new InitialDirContext(env);
    try {
        context.getAttributes("uid=alice,ou=people",
            new String[] { "cn" });
    } finally {
        context.close();
    }
}
```

This is a mechanics example using hypothetical endpoints and data. Do not record real passwords in source code or logs; use a secret manager or environment variables and configure truststore/certificate validation for LDAPS. If initializing `InitialDirContext` fails, there is no context to close; the exception must be handled by the caller.

With **Spring LDAP**, let `LdapTemplate` acquire and release contexts through `ContextSource`. Avoid storing a long-lived `DirContext` in a singleton field or sharing it across multiple threads: it holds session state and should not be assumed thread-safe. Typically only Spring-managed configuration/template beans are shared, not contexts obtained directly from the provider.

### 8.2. Which layer do exceptions belong to?

| Situation | JNDI typically throws | Spring LDAP typically throws | Diagnostic direction |
| --- | --- | --- | --- |
| Lookup DN does not exist | `javax.naming.NameNotFoundException` | `org.springframework.ldap.NameNotFoundException` | Relative DN/base DN and whether the entry exists. |
| Duplicate DN on creation | `javax.naming.NameAlreadyBoundException` | `org.springframework.ldap.NameAlreadyBoundException` | Entry already exists, uniqueness rules. |
| Invalid bind credentials | `javax.naming.AuthenticationException` | `org.springframework.ldap.AuthenticationException` | Bind DN, secret, authentication policy. |
| Insufficient write permission | `javax.naming.NoPermissionException` | `org.springframework.ldap.NoPermissionException` | Directory ACLs. |
| Network/TLS issue | `javax.naming.CommunicationException` | `org.springframework.ldap.CommunicationException` | URL, port, timeout, truststore. |
| Invalid LDAP filter | `javax.naming.directory.InvalidSearchFilterException` | `org.springframework.ldap.InvalidSearchFilterException` | Filter syntax and escaping. |
| Schema mismatch | `javax.naming.directory.SchemaViolationException` | `org.springframework.ldap.SchemaViolationException` | `objectClass`, required attributes, syntax. |

The pairs above are typical mappings, with no guarantee that all LDAP providers report the exact same exception class for every error code. `LdapTemplate` usually translates checked `javax.naming.NamingException` instances into runtime exceptions under `org.springframework.ldap`; bean configuration or entity mapping errors may also surface under other exception classes.

### 8.3. Security and performance

- Prefer **LDAPS or StartTLS**, verify certificates, and use bind accounts following the principle of least privilege.
- Limit search scope, return only needed attributes, apply result count limits and reasonable timeouts; avoid scanning the entire directory when only a single OU is needed.
- For very large searches, consider pagination via LDAP controls and check server support. LDAP pagination is not synonymous with SQL-style pagination; server-side paging may require `LdapContext`/controls or corresponding Spring LDAP utilities.
- Avoid logging sensitive data: bind credentials, raw filters containing personal data, full DNs, and confidential attributes.
- Distinguish between **no search results** (usually returning an empty list) and a **nonexistent DN lookup** or service failure. Do not catch all exceptions and return `null`.

## 9. Testing via LdapTemplate and Comparing with JNDI

A valuable integration test must interact with a test directory that has a known structure, such as `dc=example,dc=org`, `ou=people`, and an entry `uid=alice` with `cn=Alice Nguyen`. Then verify that `LdapTemplate` reads attributes just like JNDI.

```java
import static org.assertj.core.api.Assertions.assertThat;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class LdapAttributeIT {

    @Autowired
    private LdapTemplate template;

    @Test
    void readsCommonNameFromEntry() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "alice")
            .build();

        String cn = template.lookup(dn,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );

        assertThat(cn).isEqualTo("Alice Nguyen");
    }
}
```

The test depends on a pre-created and seeded LDAP server/embedded directory; simply starting the Spring context is not enough to prove mappings work. Add test cases for: nonexistent entry, missing optional attribute, multi-valued attribute, binary data, filter with special characters, insufficient write permission, and schema rejection.

When testing `LdapContext`/controls, use an LDAP server that supports the corresponding feature; mere mocking cannot verify that the server returns properly formatted response controls.

## 10. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `LdapContextSource` is `javax.naming.ldap.LdapContext`. | `LdapContextSource` is a Spring bean that creates contexts; `LdapContext` is a JNDI interface supporting LDAP controls. |
| `Attributes` is a `Map<String, String>`. | Each `Attribute` can have multiple values and can hold binary types. |
| Calling `attribute.add(value)` immediately updates LDAP. | It only modifies the Java object; `modifyAttributes` or the corresponding Spring API is required. |
| `get(0)` is always the primary value. | Many LDAP attributes have no meaningful value ordering. |
| `DirContextOperations` is a JNDI socket/connection. | It is Spring's abstraction for entry data and modifications. |
| `setSearchScope(SUBTREE_SCOPE)` sets the base DN. | It sets the search scope beneath a separate base DN. |
| `getReadWriteContext()` automatically grants write permissions. | Actual permissions depend on the bind account and server ACLs. |
| As long as the Spring context starts up, LDAP is connected properly. | Connecting/binding may actually occur only on the first LDAP operation. |
| The same escaping applies to both DN and filter. | DNs and LDAP filters follow two different sets of escaping rules. |

## 11. Practice Exercises

1. Draw a relationship diagram among `Context`, `DirContext`, `LdapContext`, and `ContextSource`. Clearly indicate which classes belong to JNDI and which belong to Spring LDAP.
2. Write `Attributes` describing entry `uid=linh,ou=people` with object classes `top`, `person`, `organizationalPerson`, `inetOrgPerson`, along with attributes `uid`, `cn`, `sn`, `mail`. Explain the schema conditions for creating the entry successfully.
3. Given a `member` attribute with three DNs, write a function to read all values using `NamingEnumeration`. Explain why `get(0)` may not be the right choice.
4. Write a JNDI search using `SearchControls.ONELEVEL_SCOPE` and placeholder `(uid={0})`; compare the results with `LdapTemplate.search(LdapQuery, AttributesMapper)`.
5. Try updating `mail` using `DirContext.modifyAttributes` and `LdapTemplate.modifyAttributes(DirContextOperations)` against a test directory. Compare context management, exceptions, and the code required.
6. Explain how to prepare a test LDAP server to verify a paging operation via LDAP controls, and why paging support cannot be concluded from mock results alone.

## 12. References

- [Java SE — Context API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html): JNDI's foundational namespace interface.
- [Java SE — DirContext API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): attributes, search, and modify.
- [Java SE — LdapContext API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapContext.html): LDAP controls and extended operations.
- [Java SE — Attributes and Attribute API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attributes.html): the attribute model in JNDI.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, mapping, DNs, and searching.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): directory searching and operations at the protocol level.
- [RFC 4514 — DN String Representation](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515): differences between DN and filter representations.
