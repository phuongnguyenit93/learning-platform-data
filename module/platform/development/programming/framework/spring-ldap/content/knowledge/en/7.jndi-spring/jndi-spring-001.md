# DirContext, InitialDirContext, and the JNDI Interface

When a Java application needs to read or modify an entry in an LDAP directory, it must send operations such as *lookup*, *search*, *create*, or *modify* to the server. **JNDI** (*Java Naming and Directory Interface*) is Java's standard API for accessing naming and directory services. In applications using **Spring LDAP**, JNDI remains an important underlying layer: Spring provides `ContextSource`, `LdapTemplate`, `LdapClient`, and mapping mechanisms to reduce boilerplate code when working with LDAP.

This lesson focuses on **`DirContext`, `InitialDirContext`, and related JNDI interfaces**: where they sit in the architecture, how to use them with LDAP, resource management responsibilities, and why Spring LDAP builds abstractions on top of them. The examples use Java and a hypothetical LDAP service at `ldaps://ldap.example.org:636`; all DNs, accounts, and passwords are for illustration only.

After this lesson, you will be able to:

- Distinguish between JNDI, LDAP, `Context`, `DirContext`, `LdapContext`, and their corresponding initialization classes.
- Configure `InitialDirContext`, connect to LDAP over TLS, and manage closing the context.
- Read attributes, search entries using parameterized filters, and create or modify entries through JNDI.
- Understand the roles of `Attributes`, `Attribute`, `SearchControls`, `NamingEnumeration`, and `NamingException` exceptions.
- Explain how Spring LDAP's `ContextSource` and `LdapTemplate` build upon these concepts.

## 1. What Is JNDI and How Does It Relate to LDAP?

**JNDI** is a Java API for finding and operating on objects in a *naming service* or *directory service*. **LDAP** (*Lightweight Directory Access Protocol*) is the network protocol for accessing a directory. These two concepts operate at different layers:

| Aspect | JNDI | LDAP |
| --- | --- | --- |
| Nature | Java programming interface and service provider lookup mechanism | Protocol for communicating with a directory server |
| Scope | Naming, binding, lookup; extended for directory attributes and search | Entries, DNs, schemas, filters, bind, search, modify, add/delete |
| Usage | Interfaces such as `Context` and `DirContext` | An LDAP server supporting the protocol's operations |
| Relationship | The LDAP provider implements JNDI and maps Java calls to the LDAP protocol | Not tied specifically to Java or JNDI |

High-level processing flow:

```text
Java Application
    │
    ├── JNDI: DirContext / InitialDirContext
    │             │
    │             └── Java's LDAP service provider
    │                            │
    │                            └── LDAP server
    │
    └── Spring LDAP: LdapTemplate / LdapClient
                          │
                          └── ContextSource
                                 │
                                 └── JNDI DirContext
                                        │
                                        └── LDAP server
```

Importantly, **`DirContext` is an interface**, not the name of a specific connection. `InitialDirContext` is the class that initializes an initial context and locates the service provider based on the environment configuration. The LDAP provider is responsible for handling calls via the LDAP protocol.

Since Java 9, the JNDI APIs reside in the standard `java.naming` module; the package names remain `javax.naming.*` and `javax.naming.directory.*`. Using Jakarta EE in a project does not automatically change these JNDI imports to `jakarta.naming.*`.

## 2. Key Interfaces and Classes

### Relationships Between the APIs

```text
javax.naming.Context                       (interface)
    └── javax.naming.directory.DirContext   (interface)
            └── javax.naming.ldap.LdapContext (interface)

javax.naming.InitialContext                (class)
    └── javax.naming.directory.InitialDirContext (class)
            └── javax.naming.ldap.InitialLdapContext (class)
```

| Component | Primary Role | Example Operations |
| --- | --- | --- |
| `Context` | Naming, lookup, and binding management | `lookup`, `bind`, `rebind`, `unbind`, `rename`, `list` |
| `DirContext` | Extends `Context` for directory attribute operations and searching | `getAttributes`, `search`, `modifyAttributes`, `createSubcontext` |
| `LdapContext` | Extends `DirContext` for LDAP-specific capabilities | `extendedOperation`, `setRequestControls`, `getResponseControls` |
| `InitialContext` | Creates an initial naming context from environment configuration | `new InitialContext(env)` |
| `InitialDirContext` | Creates an initial directory context for `DirContext` operations | `new InitialDirContext(env)` |
| `InitialLdapContext` | Provides an initial context capable of handling LDAP controls/extended operations | `new InitialLdapContext(env, null)` |

A concise way to remember this: **`Context` handles naming**, **`DirContext` adds attributes and directory queries**, and **`LdapContext` adds specialized LDAP capabilities**.

### Why Use `DirContext` Instead of Only `Context`?

`Context.lookup(name)` returns the object bound to a name according to provider semantics. With LDAP, applications typically want to read specific attributes of an entry and search for entries matching a condition. These operations live on `DirContext`:

```java
// Working with a directory:
Attributes attributes = dirContext.getAttributes("uid=an,ou=people");
NamingEnumeration<SearchResult> matches = dirContext.search(
        "ou=people", "(uid=an)", searchControls);
```

This snippet only illustrates the API signatures; variables are fully initialized in later examples. `getAttributes` reads an entry's attributes; `search` returns a result collection that must be iterated and closed. `lookup` and `getAttributes` should not be treated as the same operation.

### Supporting Data Types

| Type | Package | Purpose |
| --- | --- | --- |
| `Name`, `LdapName`, `Rdn` | `javax.naming`, `javax.naming.ldap` | Represent DNs/RDNs, reducing errors from string concatenation |
| `Attributes`, `Attribute` | `javax.naming.directory` | Collection of entry attributes and individual attributes |
| `BasicAttributes`, `BasicAttribute` | `javax.naming.directory` | Convenient implementations for building attribute values |
| `SearchControls` | `javax.naming.directory` | Search scope, count limit, time limit, and returning attributes |
| `SearchResult` | `javax.naming.directory` | A single search result, containing name and attributes |
| `NamingEnumeration<T>` | `javax.naming` | Iterates over JNDI results; must be closed after use |
| `ModificationItem` | `javax.naming.directory` | Describes an attribute change as ADD, REPLACE, or REMOVE |
| `NamingException` and subclasses | `javax.naming` | Naming, connection, authentication, permission, and other directory errors |

## 3. Initializing `InitialDirContext` to Connect to LDAP

The `new InitialDirContext(env)` constructor accepts a set of environment properties as a `Hashtable`. With the LDAP provider commonly included in the JDK, the key entries include:

| Environment Key | Example Value | Meaning |
| --- | --- | --- |
| `Context.INITIAL_CONTEXT_FACTORY` | `com.sun.jndi.ldap.LdapCtxFactory` | Selects the JNDI LDAP provider; this string is tied to the standard JDK provider |
| `Context.PROVIDER_URL` | `ldaps://ldap.example.org:636/dc=example,dc=org` | Server address and root DN of the naming context |
| `Context.SECURITY_AUTHENTICATION` | `simple` | Authentication mechanism; `simple` uses a bind DN and password |
| `Context.SECURITY_PRINCIPAL` | `uid=app-reader,ou=service,dc=example,dc=org` | Identity used to bind |
| `Context.SECURITY_CREDENTIALS` | Secret value provided at runtime | Corresponding password or credential |
| `com.sun.jndi.ldap.connect.timeout` | `5000` | Connection timeout in milliseconds, provider-specific |
| `com.sun.jndi.ldap.read.timeout` | `5000` | Response read timeout in milliseconds, provider-specific |

Keys starting with `com.sun.jndi.ldap.` are **options specific to the JDK's LDAP provider**, not standard JNDI constants guaranteed across all providers.

### Example: Connecting and Reading Attributes

The following complete example uses LDAPS; bind credentials are read from environment variables rather than hardcoded in source code:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

public class JndiReadExample {
    public static void main(String[] args) throws NamingException {
        String bindDn = System.getenv("LDAP_BIND_DN");
        String password = System.getenv("LDAP_BIND_PASSWORD");

        if (bindDn == null || bindDn.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalStateException(
                    "LDAP_BIND_DN and LDAP_BIND_PASSWORD must be configured");
        }

        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
                "ldaps://ldap.example.org:636/dc=example,dc=org");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL, bindDn);
        env.put(Context.SECURITY_CREDENTIALS, password);

        // The following two options belong to the common JDK LDAP provider.
        env.put("com.sun.jndi.ldap.connect.timeout", "5000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");

        DirContext ctx = null;
        try {
            ctx = new InitialDirContext(env);

            // Name relative to base dc=example,dc=org in PROVIDER_URL.
            String relativeDn = "uid=an,ou=people";
            Attributes attrs = ctx.getAttributes(
                    relativeDn, new String[] { "cn", "mail" });

            Attribute cn = attrs.get("cn");
            Attribute mail = attrs.get("mail");

            System.out.println("cn: "
                    + (cn == null ? "(not returned)" : cn.get()));
            System.out.println("mail: "
                    + (mail == null ? "(not returned)" : mail.get()));
        } finally {
            if (ctx != null) {
                ctx.close();
            }
        }
    }
}
```

**Step-by-step explanation:**

1. `INITIAL_CONTEXT_FACTORY` helps JNDI locate the appropriate provider.
2. `PROVIDER_URL` uses `ldaps://` to access LDAP over TLS immediately upon connecting. The trailing part of the URL in this example sets the *base DN* to `dc=example,dc=org`.
3. `SECURITY_PRINCIPAL` and `SECURITY_CREDENTIALS` are sent when performing the bind under the selected authentication mechanism.
4. `new InitialDirContext(env)` creates the context that the application uses to operate on the directory.
5. `getAttributes(name, ids)` reads the requested attributes; attributes that are absent or unreadable due to permissions may not appear in the result.
6. `ctx.close()` releases resources upon completion.

**Do not use `try (DirContext ctx = ...)`:** the JNDI `DirContext` interface **does not implement `AutoCloseable`**, so it must be closed in a `finally` block or via a framework resource-management utility.

Using `ldaps://` alone does not guarantee a secure connection. The application must still configure a trusted trust store and verify the server's certificate and hostname; never install a trust manager that accepts all certificates. Do not send bind passwords over an unprotected LDAP connection.

### Distinguishing Base DN from Entry DN

In the example above:

```text
PROVIDER_URL = ldaps://ldap.example.org:636/dc=example,dc=org
Base DN      = dc=example,dc=org
Relative name= uid=an,ou=people
Full DN      = uid=an,ou=people,dc=example,dc=org
```

If the provider URL only contains the host and port, such as `ldaps://ldap.example.org:636`, the passed names and root context must be adjusted accordingly. **Do not prepend or append the base DN twice**. For DN values containing commas or special characters, use `LdapName` or `Rdn` rather than concatenating strings from external input.

## 4. Reading and Representing Attributes with `Attributes`

`DirContext.getAttributes(...)` returns `Attributes`: a collection of `Attribute` objects. Each `Attribute` has an ID (such as `cn`) and can hold multiple values if the schema allows it.

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

// Assume ctx is a connected and unclosed DirContext.
Attributes attrs = ctx.getAttributes(
        "uid=an,ou=people", new String[] { "cn", "mail" });

NamingEnumeration<? extends Attribute> all = attrs.getAll();
try {
    while (all.hasMore()) {
        Attribute attribute = all.next();
        System.out.println("Attribute: " + attribute.getID());

        NamingEnumeration<?> values = attribute.getAll();
        try {
            while (values.hasMore()) {
                Object value = values.next();
                System.out.println("  Value: " + value);
            }
        } finally {
            values.close();
        }
    }
} finally {
    all.close();
}
```

When working with real data, keep the following in mind:

- `Attribute.get()` returns only a single value. For multi-valued attributes, iterate over `getAll()`.
- The returned value type may be `String`, `byte[]`, or another type depending on the provider and attribute type. Do not blindly cast every value to a string.
- The LDAP schema governs required attributes, optional attributes, syntax, and multiplicity. `BasicAttributes` does not validate the schema on behalf of the server.
- ACLs and requested returning attributes can affect what data a caller sees; do not conclude that an attribute definitely does not exist simply because the result omits it.
- Never log sensitive data such as `userPassword` or tokens just to inspect `Attributes`.

## 5. Searching with `DirContext.search(...)`

An LDAP search consists of a **base DN**, **scope**, **filter**, and list of attributes to retrieve. `DirContext.search(...)` directly reflects this model.

### Search Scopes in `SearchControls`

| Constant | Scope | Example with Base `ou=people` |
| --- | --- | --- |
| `SearchControls.OBJECT_SCOPE` | Only the base entry | Only the `ou=people` entry itself |
| `SearchControls.ONELEVEL_SCOPE` | Direct child entries | Users directly under `ou=people` |
| `SearchControls.SUBTREE_SCOPE` | The base entry and all descendant entries | `ou=people` and the entire subtree beneath it |

### Example: Searching for a User by `uid`

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public class PersonSearch {
    public static void printMatches(
            DirContext ctx, String inputUid) throws Exception {

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {
                "uid", "cn", "mail"
        });
        controls.setCountLimit(100);
        controls.setTimeLimit(5000); // milliseconds; client-side limit

        // {0} is a placeholder for the uid value, handled by JNDI in the filter.
        String filter = "(&(objectClass=inetOrgPerson)(uid={0}))";

        NamingEnumeration<SearchResult> results = ctx.search(
                "ou=people", filter, new Object[] { inputUid }, controls);

        try {
            while (results.hasMore()) {
                SearchResult result = results.next();
                Attributes attrs = result.getAttributes();
                Attribute cn = attrs.get("cn");

                System.out.println("Relative name: " + result.getName());
                System.out.println("CN: " +
                        (cn == null ? "(missing)" : cn.get()));
            }
        } finally {
            results.close();
        }
    }
}
```

This example uses a context whose base is `dc=example,dc=org`, so `"ou=people"` is a relative name. The `printMatches` examples assume `ctx` has already been opened using the connection code from Section 3.

**Why use `{0}`?** `DirContext.search(name, filterExpr, filterArgs, controls)` substitutes parameters into the filter with proper escaping. Never concatenate `inputUid` directly into a string such as `"(uid=" + inputUid + ")"`, because characters like `*`, `(`, `)`, `\`, and NUL carry special meaning in LDAP filter syntax.

`NamingEnumeration` may fetch data in batches and throw `NamingException` during iteration. Therefore, always **close the enumeration in a `finally` block**, even when no entries are found or an error occurs mid-iteration.

**Interpreting search results:** `SearchResult.getName()` is usually a name relative to the search base, not necessarily the full DN. Some providers support `getNameInNamespace()` to return the full DN; when building name-handling logic, make sure you understand the semantics of the result and the current base.

## 6. Creating, Modifying, and Deleting Entries via `DirContext`

JNDI provides operations for entries and attributes, but **the schema, access permissions, and operation rules** are still enforced by the LDAP server.

### Creating an Entry with `createSubcontext`

`DirContext.createSubcontext(name, attrs)` creates a new entry with an initial set of attributes. The following example assumes `ou=people,dc=example,dc=org` already exists and the bind account has write permission.

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;

// Assume ctx is an open DirContext with base dc=example,dc=org.
Attributes attrs = new BasicAttributes(true);

Attribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("person");
classes.add("organizationalPerson");
classes.add("inetOrgPerson");
attrs.put(classes);

attrs.put("uid", "mai.nguyen");
attrs.put("cn", "Mai Nguyen");
attrs.put("sn", "Nguyen");

DirContext created = null;
try {
    created = ctx.createSubcontext("uid=mai.nguyen,ou=people", attrs);
} finally {
    if (created != null) {
        created.close();
    }
}
```

`new BasicAttributes(true)` configures case-insensitive attribute ID lookup on the Java object side. It **does not alter the schema**, LDAP permissions, or how the server matches values. The `objectClass` values in the example form a valid inheritance chain; `person` requires `cn` and `sn`. The DN of the new entry must also match its naming attribute, which here is `uid`.

You can pass `Name` or `LdapName` instead of a DN string when RDN values contain special characters. Do not concatenate user-supplied values directly into a DN.

### Modifying Attributes with `modifyAttributes`

`ModificationItem` represents the type of attribute modification:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

// Assume ctx is a DirContext with write permission.
ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", "mai.new@example.org"))
};

ctx.modifyAttributes("uid=mai.nguyen,ou=people", changes);
```

Three common constants:

| Constant | Meaning | Notes |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Adds value(s) to an attribute | Can fail if the attribute is `SINGLE-VALUE` or the value already exists |
| `DirContext.REPLACE_ATTRIBUTE` | Replaces the attribute's value set | Be careful with multi-valued attributes and schema constraints |
| `DirContext.REMOVE_ATTRIBUTE` | Removes specific values or the entire attribute as requested | Must not remove a `MUST` attribute from the entry |

For operations on names and entries:

- `ctx.rename(oldName, newName)` renames or moves an entry, depending on server capabilities and rules.
- `ctx.destroySubcontext(name)` deletes the corresponding subcontext/entry; behavior for entries with children depends on the provider and server, which typically forbid deleting a parent that still has children.
- `ctx.bind(...)` and `ctx.rebind(...)` come from the `Context` interface and are meant for binding objects to names. When creating an **LDAP entry with attributes**, `createSubcontext(name, attrs)` expresses the intent more clearly and avoids ambiguity about how the provider converts a Java object into a binding.

Data-modifying operations require appropriate permissions. A syntactically valid DN does not guarantee that the server allows writing.

## 7. `LdapContext` and LDAP-Specific Features

`DirContext` is sufficient for most basic entry reads, searches, and updates. More specialized LDAP mechanisms require **`LdapContext`**, such as server/client controls or extended operations.

```java
import javax.naming.Context;
import javax.naming.ldap.InitialLdapContext;
import javax.naming.ldap.LdapContext;
import java.util.Hashtable;

Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");
// Add authentication configuration appropriate for the target environment.

LdapContext ldapCtx = null;
try {
    ldapCtx = new InitialLdapContext(env, null);
    // Here you can call getRequestControls(), setRequestControls(...),
    // or extendedOperation(...) when supported by the server.
} finally {
    if (ldapCtx != null) {
        ldapCtx.close();
    }
}
```

**Examples of capabilities requiring `LdapContext`:**

- **Paged Results Control**: retrieves large result sets page by page when supported by the server and properly configured.
- **LDAP request/response controls**: attaches request controls to operations and reads returned controls.
- **StartTLS**: uses an extended operation to upgrade an `ldap://` connection to TLS **before sending credentials or sensitive data**. This workflow must handle the TLS session, trust store, authentication, and connection lifecycle in the right order.

**LDAPS and StartTLS differ:** `ldaps://` establishes TLS from the start of the connection; StartTLS begins on a plain LDAP connection and then requests an upgrade to TLS. Both require proper certificate verification. Do not enable connection pooling blindly on connections whose security state changes (such as StartTLS) without understanding the provider's lifecycle policies and limitations.

## 8. `NamingException` and Resource Lifecycle

### Common Errors

JNDI operations can throw `javax.naming.NamingException` or its subclasses. These are the key cases to distinguish:

| JNDI Exception | Illustrative Scenario | Diagnostic Direction |
| --- | --- | --- |
| `AuthenticationException` | Invalid bind DN or credentials | Verify the bind mechanism, account, and password |
| `CommunicationException` | Unable to connect or connection lost to the server | Check DNS, port, TLS, timeouts, and network |
| `NameNotFoundException` | Looked-up DN does not exist | Check the relative/base DN and entry location |
| `InvalidNameException` | Supplied name has invalid DN syntax | Build DNs using `LdapName`/`Rdn` or a builder |
| `NoPermissionException` | Insufficient permissions for the operation | Check ACLs and bind account privileges |
| `SchemaViolationException` | Entry or modification violates the schema | Check `objectClass`, `MUST`/`MAY`, and attribute types |
| `SizeLimitExceededException` | Result size limit exceeded | Narrow the search base/filter, use paging when appropriate |
| `TimeLimitExceededException` | Query exceeded the time limit | Check filters, server indexes, and timeouts |

How LDAP result codes map to exceptions can vary by provider and error type. When diagnosing issues, inspect the **actual exception, root cause, and error details from the LDAP server**; do not assume every failed operation is a `NameNotFoundException`.

### Resource Management Principles

1. **Close `DirContext`/`LdapContext`** when no longer needed to release network resources.
2. **Close `NamingEnumeration`** returned from searches, context listings, or attribute value enumerations after iterating.
3. Place close calls in `finally`; if multiple resources are open, structure `finally` blocks so that no resource is skipped.
4. Use appropriate timeouts and result limits; overly broad filters and scopes can increase server load.
5. Avoid sharing a mutable context object carelessly across multiple threads. Context creation/management and pooling should be delegated to an appropriate mechanism rather than ad-hoc reuse.

In Spring LDAP, `LdapTemplate` generally handles acquiring/creating contexts from `ContextSource` and closing/returning them per operation lifecycle. This is one reason to use the template instead of writing `try/finally` boilerplate in every service.

## 9. From JNDI to Spring LDAP

To clarify the role of each layer, compare two implementations of the same requirement: finding a user with a specific `uid`.

| Concern | Direct JNDI | Spring LDAP |
| --- | --- | --- |
| Context creation | Manually construct `InitialDirContext` with environment | `ContextSource` provides contexts according to configuration |
| Running searches | `DirContext.search(...)` | `LdapTemplate.search(...)` or appropriate client API |
| Building filters | Parameterized filter strings in `search` | `LdapQueryBuilder` or filter builders |
| Iterating results | Manually manage `NamingEnumeration<SearchResult>` | Mappers convert results into Java objects |
| Resource cleanup | Manually close context and enumeration | Template manages resources for standard calls |
| Exception handling | `javax.naming.NamingException` | Spring LDAP translates JNDI exceptions into its exception hierarchy |
| Provider control level | Low-level, close to JNDI/LDAP | Consistent structure, easier service integration and testing |

### Configuring `ContextSource` and `LdapTemplate`

In a Spring application, you can define the following two beans (illustrative environment values drawn from application configuration):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {
    @Bean
    LdapContextSource contextSource(
            @Value("ldaps://ldap.example.org:636") String url,
            @Value("dc=example,dc=org") String baseDn,
            @Value("#{systemEnvironment['LDAP_BIND_DN']}") String bindDn,
            @Value("#{systemEnvironment['LDAP_BIND_PASSWORD']}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(baseDn);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

In Spring Boot, you can rely on Spring Boot's auto-configuration when the appropriate LDAP dependency is present; in that case, you do not necessarily have to declare both beans manually. Regardless of how configuration is set up, secrets must go through secure configuration management, minimal logging, and full TLS verification.

### Searching with `LdapTemplate`

```java
import java.util.List;
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PersonDirectoryService {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        return ldapTemplate.search(
                LdapQueryBuilder.query()
                        .base("ou=people")
                        .where("uid").is(uid),
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? null : (String) cn.get();
                });
    }
}
```

With the base DN in `LdapContextSource` set to `dc=example,dc=org`, `.base("ou=people")` specifies a relative branch. `LdapQueryBuilder` constructs the filter from the `uid` value, and `AttributesMapper` transforms attributes into the value the application needs. `LdapTemplate` manages context lifecycles and standard exception translation, allowing the service to focus on business logic.

However, Spring LDAP **does not eliminate** JNDI concepts: the data still consists of entries, DNs, `Attributes`, and search results; the server still enforces schemas, access permissions, TLS, and query limits. `DirContextAdapter` in Spring LDAP is an adapter that assists with handling entries/attributes, and is **distinct from JNDI's `DirContext` interface**, despite the similar name.

For advanced operations requiring LDAP controls or extended operations, you can use the appropriate Spring LDAP APIs or work with `LdapContext` through the framework's supported mechanisms. Do not assume `LdapTemplate` automatically handles every server-specific feature.

## 10. Common Mistakes

**Confusing `DirContext` with `InitialDirContext`.** The former is an interface describing directory operations; the latter is a class that creates an initial context based on an environment and provider. In variable declarations, prefer the `DirContext` interface type unless implementation-specific features are required.

**Treating JNDI as LDAP.** JNDI is a generic API; LDAP is a protocol. With the LDAP provider, not every `Context` behavior maps one-to-one to a single standalone LDAP operation across all servers.

**Concatenating DNs and filters from input.** DN escaping and LDAP filter escaping differ. Use `LdapName`/`Rdn` for DNs; use parameterized filters or `LdapQueryBuilder` for search conditions.

**Assuming search results return absolute DNs.** `SearchResult.getName()` is typically relative to the search base; you must understand the origin and semantics of the name before using it in subsequent queries.

**Forgetting to close resources.** `DirContext` is not `AutoCloseable`; JNDI's `NamingEnumeration` also needs to be closed after use. Neglecting to close them can exhaust connections in long-running applications.

**Sending bind credentials over LDAP without TLS.** With simple bind, passwords must be protected in transit. Use LDAPS/StartTLS together with certificate verification and your environment's security policies.

**Assuming successful name parsing implies access permission.** `LdapName` only parses syntax; permissions, schemas, and entry existence are determined by the LDAP server.

## 11. Guided Practice

Suppose a directory service has:

```text
Base DN: dc=example,dc=org
People branch: ou=people,dc=example,dc=org
Entry: uid=an,ou=people,dc=example,dc=org
Attributes: uid=an, cn=An Nguyen, sn=Nguyen, mail=an@example.org
```

Perform the following steps in an authorized test LDAP environment:

1. Initialize an `InitialDirContext` with `ldaps://`, taking the bind DN and credentials from configuration outside the source code. Verify the trust store and hostname before testing.
2. Call `getAttributes("uid=an,ou=people", new String[]{"cn","mail"})` to read both attributes. Observe the case where one attribute does not appear in the result.
3. Run `search("ou=people", "(uid={0})", new Object[]{"an"}, controls)` with `ONELEVEL_SCOPE`. Compare the result with `SUBTREE_SCOPE` when the directory contains child branches.
4. Test the input value `a*)(uid=*)` with the parameterized `search` overload; observe that the value is treated as search data rather than altering the filter structure as string concatenation would.
5. Only if you have write permissions in the test directory, create the entry `uid=demo,ou=people` using `createSubcontext`, update its `mail` attribute with `modifyAttributes`, and read it back to verify.
6. Close all `NamingEnumeration` and `DirContext` instances after the operations; observe the JNDI exception thrown when looking up a nonexistent entry.

### Self-Check

**Question 1.** How do `DirContext` and `InitialDirContext` differ?

**Answer:** `DirContext` is an interface declaring operations on a directory service; `InitialDirContext` is a class that initializes an initial directory context using a JNDI environment and provider.

**Question 2.** Why is `Context.lookup(...)` not the most direct choice if the goal is to read `cn` and `mail` of an LDAP entry?

**Answer:** `lookup` has semantics for finding an object bound to a name. `DirContext.getAttributes(...)` is specifically designed to read an entry's attributes and lets you request the exact attribute IDs needed.

**Question 3.** Why must `NamingEnumeration` be closed even if `ctx.close()` is called?

**Answer:** An enumeration may hold its own resources or search state while iterating. Closing the enumeration in `finally` releases resources according to its lifecycle, even if iteration is interrupted partway through.

**Question 4.** When handling a user-supplied `uid` value, should you build `"(uid=" + uid + ")"` via string concatenation?

**Answer:** No. Values containing characters meaningful in LDAP filters can corrupt the query condition. Use the `search` overload with `filterArgs` or Spring LDAP's filter builder.

**Question 5.** Is `InitialLdapContext` required for every LDAP query?

**Answer:** No. `InitialDirContext` and `DirContext` already cover many basic operations. `InitialLdapContext` / `LdapContext` are useful when LDAP controls or extended operations are needed.

## Key Takeaways

**JNDI provides the Java programming interface for working with directory services; the LDAP provider translates those operations into communication with an LDAP server.** `Context` manages naming, `DirContext` adds attributes and searching, and `LdapContext` adds LDAP-specific capabilities; `InitialDirContext` is a concrete initialization entry point. In Spring LDAP, `ContextSource` manages acquiring contexts and `LdapTemplate` reduces boilerplate when querying or modifying entries, though understanding DNs, schemas, filters, TLS security, and JNDI resources remains foundational for correct implementation.
