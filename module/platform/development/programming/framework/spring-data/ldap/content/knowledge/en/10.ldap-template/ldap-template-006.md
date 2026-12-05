# Executing Low-Level Operations via ContextExecutor

In **Spring Data LDAP**, most common tasks can be solved using **LdapRepository** or **LdapTemplate** convenience methods such as `search`, `lookup`, `bind`, `modifyAttributes`, `rename`, and `unbind`. However, occasionally an application needs to invoke a **JNDI DirContext** method directly that lacks a corresponding overload in `LdapTemplate`, or perform several related steps on **the same context**. **ContextExecutor<T>** is the extension mechanism designed for such scenarios.

This lesson in the **LdapTemplate** chapter explains when to use `ContextExecutor`, how to choose between **executeReadOnly** and **executeReadWrite**, context lifecycle, `NamingException` handling, examples with DNs/attributes, and a low-level LDAP Modify operation. It also clarifies limitations regarding **transactions**, **ACLs**, **connection pooling**, **LDAP filter injection**, consistency, and directory testing.

> **API selection rule:** Use high-level `LdapTemplate` methods or repositories whenever a suitable method already exists. `ContextExecutor` is meant for special requirements at the **DirContext** level, not as the default way to rewrite every LDAP command.

## 1. Where Does ContextExecutor Fit in the Spring LDAP Architecture?

~~~mermaid
flowchart TD
    A["Spring Boot Application"] --> B["Business Service"]
    B --> C["Spring Data LDAP / LdapRepository"]
    B --> D["LdapTemplate"]
    C --> D
    D --> E["executeReadOnly / executeReadWrite"]
    E --> F["ContextExecutor<T> callback"]
    F --> G["JNDI DirContext"]
    G --> H[("LDAP directory: DN, schema, ACL, entry")]
    I["ContextSource: endpoint, base DN, bind DN, TLS, pooling"] -. "Provides and reclaims context" .-> E
~~~

Separation of responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| **LdapRepository** | Maps an entry via **@Entry**, **@Id**, and **@Attribute** into a Java object | `findByUid("linh")` |
| **LdapTemplate** | Provides CRUD/search APIs and manages contexts for LDAP operations | `lookup(...)`, `search(...)`, `modifyAttributes(...)` |
| **ContextSource** | Creates contexts with endpoint, base DN, bind identity; may support pooling | `LdapContextSource` |
| **ContextExecutor<T>** | Receives an allocated **DirContext** to execute custom JNDI operations | `ctx.lookupLink(...)` |
| **JNDI DirContext** | Java interface for LDAP lookup, search, binding, and attribute modification | `getAttributes`, `modifyAttributes`, `rename` |
| **LDAP server** | Enforces DN, objectClass/schema, filters, ACLs, and LDAP result codes | OpenLDAP, Active Directory |

**ContextExecutor does not open sockets, bind, or close contexts itself.** It is invoked by `LdapTemplate` after the template obtains a context from **ContextSource**. Once the callback finishes, `LdapTemplate` manages closing/returning the context, even when the JNDI call throws an exception.

## 2. The API Contract of ContextExecutor<T>

Spring LDAP defines a functional interface (simplified representation):

~~~java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

@FunctionalInterface
public interface ContextExecutor<T> {
    T executeWithContext(DirContext ctx) throws NamingException;
}
~~~

The actual interface from the library is **org.springframework.ldap.core.ContextExecutor**; do not create a duplicate copy in your application. The code above only illustrates the contract so you can see the parameter and exception types clearly.

`T` is the result returned by the callback to the caller. It can be a **String**, **Boolean**, a **record/DTO**, processed **Attributes**, or **Void** if the operation only has side effects. Generics allow the following code without manual casting from Object:

~~~java
import org.springframework.ldap.core.ContextExecutor;

ContextExecutor<String> executor = ctx -> {
    return ctx.getNameInNamespace();
};

String contextBase = ldapTemplate.executeReadOnly(executor);
~~~

This code sits inside a method with an injected **ldapTemplate**. `ctx.getNameInNamespace()` is a method inherited from **Context**; depending on the provider and ContextSource, it supplies the name bound to the context, not necessarily the DN of a searched entry. To obtain a specific entry's DN, use **SearchResult** or a DN-aware mapper.

### 2.1. The Two Execute Methods on LdapTemplate

Usage signatures:

~~~java
<T> T executeReadOnly(ContextExecutor<T> executor);
<T> T executeReadWrite(ContextExecutor<T> executor);
~~~

| Method | Obtains Context From | Intended For |
| --- | --- | --- |
| **executeReadOnly(...)** | **ContextSource.getReadOnlyContext()** | Lookups, reading attributes, read-only operations lacking convenient overloads |
| **executeReadWrite(...)** | **ContextSource.getReadWriteContext()** | Operations that may write or special multi-step sequences |

**Read-only does not mean the LDAP server automatically rejects all writes just because of the method name.** Actual privileges are governed by **bind identity, ACLs, the server, and how ContextSource provides contexts**. Never rely on choosing executeReadOnly as a substitute for ACLs. For operations with side effects, explicitly choose read-write and use an account with least-privilege permissions.

### 2.2. Not SearchExecutor

Spring LDAP provides another extension point:

| Interface | What Does the Callback Do? | API to Call |
| --- | --- | --- |
| **ContextExecutor<T>** | Performs a custom operation on **DirContext**, returns **T** | `executeReadOnly` / `executeReadWrite` |
| **SearchExecutor** | Executes a custom **LDAP search**, returns **NamingEnumeration** for a handler to process | `LdapTemplate.search(SearchExecutor, NameClassPairCallbackHandler)` |
| **AttributesMapper<T>** | Maps **Attributes** of each search result to **T** | `LdapTemplate.search(..., mapper)` |
| **ContextMapper<T>** | Maps entry/context and DN to **T** | `LdapTemplate.search(..., mapper)` |

The Javadoc for `LdapTemplate.executeReadOnly` explicitly states it is **not intended for ordinary searches**; use the `search` overloads or **SearchExecutor** when customizing Search requests. This lets the library manage **NamingEnumeration**, per-entry result processing, mapper callbacks, and search policies properly.

## 3. Lifecycle: What Does LdapTemplate Do Before and After the Callback?

Processing structure (conceptual pseudocode, not a copy of the source code):

~~~java
public <T> T executeReadOnly(ContextExecutor<T> executor) {
    DirContext context = contextSource.getReadOnlyContext();
    try {
        return executor.executeWithContext(context);
    } catch (javax.naming.NamingException ex) {
        throw convertToSpringLdapException(ex);
    } finally {
        closeOrReturnToPool(context);
    }
}
~~~

The two functions **convertToSpringLdapException(...)** and **closeOrReturnToPool(...)** are **pseudocode** names only, not real APIs to call. In practice, Spring LDAP uses its exception translation mechanism and **LdapUtils.closeContext(...)**. `executeReadWrite` follows the same pattern, except it requests a read-write context.

Useful guarantees:

1. **Context acquisition:** The template uses the configured **ContextSource** with its host, port, TLS, base DN, bind DN, or pooling.
2. **Callback execution:** `executeWithContext(ctx)` runs **synchronously** on the current thread.
3. **Exception translation:** `javax.naming.NamingException` thrown from the callback is translated into Spring LDAP's runtime exception hierarchy.
4. **Context reclamation:** In **finally**, the context is closed or returned to the pool; the callback author must not close `ctx` itself.
5. **Result return:** `T` flows from the callback back to the service; the result should be a materialized Java value with no lingering dependency on the context.

**Important:** If a callback returns an open `NamingEnumeration` or child `DirContext` for the client to consume later, the parent context is already closed once the callback returns. Using **lazy** resources outside the callback can cause errors or leaks. Materialize results into a DTO inside the callback, and close any sub-enumerations or sub-contexts opened by the callback itself.

## 4. Minimal Configuration for the LDAP Examples

Suppose the lab directory has:

~~~text
dc=lab,dc=example
├── ou=people
│   ├── uid=linh
│   └── uid=an
└── ou=groups
    └── cn=developers
~~~

Sample user LDIF:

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
~~~

Group entry:

~~~ldif
dn: cn=developers,ou=groups,dc=lab,dc=example
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=lab,dc=example
~~~

These LDIFs use sample data. When importing into a lab server, create the suffix and parent OUs first; if parent entries already exist, do not import duplicates. **groupOfNames** typically requires at least one **member** attribute, so the sample includes one member.

Example Spring Boot configuration using **spring-boot-starter-data-ldap**:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.lab.example:636"
    base: "dc=lab,dc=example"
    username: "uid=reader,ou=services,dc=lab,dc=example"
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "3000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

Assume the reader account is provisioned separately, stores its password in a secure secret source, and has read permissions granted via **ACLs**. To run write examples, use a dedicated read-write account or ContextSource with appropriate lab permissions. Do not use an admin account or hardcode passwords just to make an example run.

**Base DN in ContextExecutor:** With **ContextSource base = dc=lab,dc=example**, paths passed to `ctx.getAttributes(...)`, `ctx.lookupLink(...)`, or `ctx.modifyAttributes(...)` are typically **DNs relative to the base**, such as `uid=linh,ou=people`. In **ldapsearch -b**, by contrast, you usually specify the full DN **uid=linh,ou=people,dc=lab,dc=example**.

## 5. Low-Level Read Example: Fetching Attributes by DN

This is the clearest example to see the callback receiving **DirContext**. Although `LdapTemplate` offers more convenient attribute lookup methods, this demonstrates direct control over JNDI `getAttributes`.

~~~java
import java.util.Optional;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.ContextExecutor;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonAttributeReader {
    private final LdapTemplate ldapTemplate;

    public PersonAttributeReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonSummary(
        String uid,
        String commonName,
        String email
    ) {}

    public PersonSummary readPerson(String relativeDn) {
        ContextExecutor<PersonSummary> executor = ctx -> {
            Attributes attributes = ctx.getAttributes(
                relativeDn,
                new String[]{"uid", "cn", "mail"}
            );

            return new PersonSummary(
                requiredString(attributes, "uid"),
                requiredString(attributes, "cn"),
                optionalString(attributes, "mail").orElse(null)
            );
        };
        return ldapTemplate.executeReadOnly(executor);
    }

    private static String requiredString(
            Attributes attrs, String id) throws NamingException {
        Attribute attr = attrs.get(id);
        if (attr == null || attr.size() != 1) {
            throw new IllegalStateException(
                "Expected one visible LDAP attribute: " + id);
        }
        Object raw = attr.get();
        if (!(raw instanceof String text)) {
            throw new IllegalStateException(
                "LDAP attribute must be textual: " + id);
        }
        return text;
    }

    private static Optional<String> optionalString(
            Attributes attrs, String id) throws NamingException {
        Attribute attr = attrs.get(id);
        if (attr == null || attr.size() == 0) {
            return Optional.empty();
        }
        Object raw = attr.get();
        if (!(raw instanceof String text)) {
            throw new IllegalStateException(
                "LDAP attribute must be textual: " + id);
        }
        return Optional.of(text);
    }
}
~~~

Example invocation:

~~~java
PersonAttributeReader.PersonSummary data =
    reader.readPerson("uid=linh,ou=people");
~~~

**Technical explanation:**

- **ContextExecutor<PersonSummary>** declares the return type to avoid manual casting.
- **ctx.getAttributes(relativeDn, ids)** requests three specific attributes. Requesting only needed fields reduces network traffic.
- **requiredString(...)** intentionally verifies that **uid** and **cn** have exactly one visible value in the result. If the schema/ACL differs, the application must adjust its contract.
- **optionalString("mail")** prevents a missing attribute from throwing a JNDI error. However, missing mail could result from **no data**, **ACLs**, or server omission.
- The returned value is a **record** holding copied data; no context object or open enumeration is returned.

**Limitation:** LDAP attributes can be multi-valued. If **mail** contains multiple addresses, **optionalString(...)** returns only one value with no priority guarantee. When business logic requires all emails, use **Attribute.getAll()** or a **Set/List**-mapped model instead of treating the first value as primary.

### 5.1. Constructing DNs Properly from Input

The method above accepts a relative DN to keep focus on ContextExecutor. In an application where **uid** arrives from an HTTP request, never concatenate strings:

~~~java
// Wrong: input can alter the DN structure.
String dn = "uid=" + userInput + ",ou=people";
~~~

Instead, build the **RDN** via JNDI:

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName relativeDn = new LdapName("ou=people");
relativeDn.add(new Rdn("uid", userInput));

PersonAttributeReader.PersonSummary person =
    reader.readPerson(relativeDn.toString());
~~~

**Rdn** handles DN value escaping. **DN** escape characters differ from **LDAP filter** escaping; never share a homegrown escaping function across both contexts.

## 6. Intended Use Case: Calling DirContext.lookupLink

In the official Spring LDAP documentation, the classic example for **ContextExecutor** is **lookupLink(...)** — a JNDI **Context/DirContext** method that has no corresponding overload on **LdapTemplate**.

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

public final class LinkLookupService {
    private final LdapTemplate ldapTemplate;

    public LinkLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Object lookupLink(Name relativeName) {
        return ldapTemplate.executeReadOnly(
            ctx -> ctx.lookupLink(relativeName)
        );
    }
}
~~~

In JNDI semantics, **lookupLink** returns the binding/link for the given name without resolving the terminal link in certain naming systems. However, **LDAP aliases/referrals are not strictly equivalent to JNDI LinkRefs**; specific LDAP providers/servers may support this differently or throw **OperationNotSupportedException**. Do not take this example as a guarantee that every OpenLDAP or AD server returns a LinkRef for an LDAP alias.

**Lesson point:** This shows how to use `executeReadOnly(ctx -> ctx.someJndiMethod(...))` to invoke a low-level method while still benefiting from the template's context acquisition, exception translation, and cleanup.

### 6.1. When Is ContextExecutor Unnecessary?

If the goal is simply looking up a known entry:

~~~java
// Simple approach when LdapTemplate already provides a suitable method:
Object entry = ldapTemplate.lookup("uid=linh,ou=people");
~~~

If the goal is finding multiple entries by filter:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<String> names = ldapTemplate.search(
    query().base("ou=people")
           .where("uid").is(uid),
    (org.springframework.ldap.core.AttributesMapper<String>)
        attrs -> (String) attrs.get("cn").get()
);
~~~

The `List` example lives inside a method with **java.util.List** imported, variable **uid**, and bean **ldapTemplate**. This is preferred over calling `ctx.search(...)` inside `ContextExecutor`, because `LdapTemplate.search` handles per-result callbacks and cleans up **NamingEnumeration** properly.

## 7. Special Write Operations with executeReadWrite

For ordinary CRUD, prefer:

~~~java
ldapTemplate.bind(relativeDn, null, attributes);
ldapTemplate.modifyAttributes(relativeDn, modificationItems);
ldapTemplate.rename(oldRelativeDn, newRelativeDn);
ldapTemplate.unbind(relativeDn);
~~~

The variables above represent `Name` or appropriate parameter types along with prepared **Attributes**/**ModificationItem[]**. Because these APIs already exist, there is no need to rewrite them all using ContextExecutor.

When you need to coordinate multiple steps on the same context, you can use `executeReadWrite`. For instance, **adding a member** to a group and immediately reading back the resulting member set from the server:

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class GroupMemberWriter {
    private final LdapTemplate ldapTemplate;

    public GroupMemberWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> addMemberAndReadBack(
            String relativeGroupDn, String fullMemberDn) {
        return ldapTemplate.executeReadWrite(ctx -> {
            ModificationItem item = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullMemberDn)
            );
            ctx.modifyAttributes(
                relativeGroupDn, new ModificationItem[]{item});

            Attributes after = ctx.getAttributes(
                relativeGroupDn, new String[]{"member"});
            Attribute members = after.get("member");
            if (members == null) {
                return List.of();
            }

            List<String> result = new ArrayList<>();
            NamingEnumeration<?> values = members.getAll();
            try {
                while (values.hasMore()) {
                    Object raw = values.next();
                    if (!(raw instanceof String dn)) {
                        throw new IllegalStateException(
                            "member must contain DN text");
                    }
                    result.add(dn);
                }
            } finally {
                values.close();
            }
            return List.copyOf(result);
        });
    }
}
~~~

Example usage:

~~~java
List<String> members = writer.addMemberAndReadBack(
    "cn=developers,ou=groups",
    "uid=an,ou=people,dc=lab,dc=example"
);
~~~

**Key distinctions:**

1. **Group DN passed to the context** is **relative** to the ContextSource base **dc=lab,dc=example**.
2. **member** in **groupOfNames** stores the **full DN of the member entry**. Never substitute a bare uid.
3. **ADD_ATTRIBUTE** adds only one value instead of sending REPLACE for the entire member set from an old snapshot. If the value already exists, the server may return **attributeOrValueExists (20)**.
4. `ctx.modifyAttributes(...)` requires a bind identity with **write permission** and an entry valid under schema/ACLs.
5. The returned result is a materialized **List<String>**; no **NamingEnumeration** escapes the callback.
6. Reading back on the same context is useful for feedback, but does not create a multi-operation transaction; another writer can still modify the entry between the Modify and read steps.

**Input warning:** `fullMemberDn` in the example must be built/verified from an **LdapName/Rdn** or a validated DN, never taken verbatim from unchecked user input to let users add arbitrary members. Business checks and authorization must happen before invoking the callback.

## 8. ExecuteReadWrite Does Not Turn Multiple Operations into a Transaction

A callback can contain multiple JNDI commands:

~~~text
executeReadWrite(ctx -> {
    Modify A
    Modify B
    Read A
    return result
})
~~~

All run over **the same DirContext**, yet **they are not implicitly inside an ACID transaction**. Under LDAPv3, a single **ModifyRequest** on **one entry** has atomic semantics for the changes inside that request; that does not cause two separate ModifyRequests to roll back together.

Suppose:

~~~text
Modify member of group A: succeeds
Modify description of group B: fails due to ACL

Result: group A may have changed,
        group B remains unchanged.
~~~

A **NamingException** on the second operation does not automatically revert the first. If business logic requires coordinating changes across multiple entries, design **compensation**, intermediate states, idempotent operations, or server-supported transaction extensions. Never treat ContextExecutor as a transaction boundary merely because it is a single Java callback.

### 8.1. Avoid Blind Read-Modify-REPLACE

Two requests could read the **member** set concurrently and replace the whole attribute:

~~~text
Initially: member = {Linh}
Request A reads {Linh}, adds An, and sends REPLACE {Linh, An}
Request B reads {Linh}, adds Binh, and sends REPLACE {Linh, Binh}
Outcome: An may be lost
~~~

This is a **lost update**, and running the steps inside a single `executeReadWrite` does not prevent it. To add a single value, use **ADD_ATTRIBUTE**; when replacing an entire set, consider version checks/Assertion Control if supported by the directory server and required by the business logic.

## 9. What a Callback Must and Must Not Do

**Do inside a callback:**

- Call a JNDI method that lacks an equivalent template API.
- Execute operations against the right **relative DN** and LDAP endpoint.
- Check whether **attributes** exist and have the expected type, handle single/multi-valued data, and return immutable DTOs.
- Close any **NamingEnumeration** or child context opened by the callback itself.
- Preserve original error information for Spring translation and service-layer handling.

**Do not do inside a callback:**

- Call `ctx.close()` on the context **provided by the template**; LdapTemplate manages it.
- Store `ctx` in a singleton field, cache, or return it to reuse in another request.
- Return an unconsumed `NamingEnumeration` to a controller or service.
- Perform long HTTP network calls or `Thread.sleep` while holding an LDAP context.
- Log passwords, personal data, or full entries for debugging.
- Concatenate LDAP filter strings from unescaped input.
- Group unrelated writes into one callback and assume transactionality.

### 9.1. Why Avoid Holding a Context for Long?

A borrowed context is a finite resource. With Spring LDAP pooling, holding a context longer increases **active** count, forcing other threads to wait up to **maxWait** or fail. The callback should execute only the necessary LDAP commands and return a **materialized result** immediately.

### 9.2. Keep Using Specialized Overloads for Search

If you need **SearchControls**, parameterized filters, and per-entry callbacks, use LdapTemplate's `search(...)` APIs or **SearchExecutor**. Implementing search manually with JNDI inside a general callback forces you to handle **NamingEnumeration**, partial results, referrals, size/time limits, and exceptions yourself—no good reason to bypass existing APIs.

## 10. Exception Handling Between JNDI and Spring LDAP

**DirContext** methods can throw checked exceptions in the **javax.naming.NamingException** hierarchy. When running a callback via `LdapTemplate.executeReadOnly` or `executeReadWrite`, the template catches **NamingException** from the callback and translates it into Spring LDAP's runtime exception hierarchy.

| JNDI / LDAP Layer | Symptom | Common Spring LDAP Type | Diagnostic Meaning |
| --- | --- | --- | --- |
| **javax.naming.NameNotFoundException** / LDAP 32 | Lookup DN or search base does not exist | **org.springframework.ldap.NameNotFoundException** | Wrong DN, moved branch, or hidden by ACL |
| **javax.naming.AuthenticationException** / LDAP 49 | Invalid bind credentials | **org.springframework.ldap.AuthenticationException** | Check bind DN/password/auth mechanism |
| **javax.naming.NoPermissionException** / LDAP 50 | Access denied | **org.springframework.ldap.NoPermissionException** | Inspect ACLs, do not enlarge pool |
| **javax.naming.directory.AttributeInUseException** / LDAP 20 | Adding an already existing attribute value | Translated LDAP exception | e.g., duplicate ADD member |
| **javax.naming.CommunicationException** | Connection, TLS, or response failure | **org.springframework.ldap.CommunicationException** | Check network, timeouts, SSL, and root cause |
| **javax.naming.TimeLimitExceededException** / LDAP 3 | Search time limit exceeded | **org.springframework.ldap.TimeLimitExceededException** | Tune filter, indexes, and search limits |
| **javax.naming.directory.SchemaViolationException** / LDAP 65 (typical) | objectClass/schema violation | Corresponding schema exception | Check MUST/MAY, syntax, and ACLs |

Exact class names and cause chains depend on the operation, provider, and version; **do not assume every error maps to a single class**. Raw LDAP/JNDI messages sometimes include DNs, hosts, attributes, or sensitive details, so expose only an appropriate sanitized summary in HTTP responses.

### 10.1. Catch Exceptions in the Service, Never Swallow Them in the Callback

Example service checking whether an entry exists:

~~~java
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;

public final class EntryExistenceService {
    private final LdapTemplate ldapTemplate;

    public EntryExistenceService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean exists(String relativeDn) {
        try {
            return ldapTemplate.executeReadOnly(ctx -> {
                ctx.getAttributes(
                    relativeDn, new String[]{"objectClass"});
                return true;
            });
        } catch (NameNotFoundException ex) {
            // The directly queried DN does not exist or is not visible.
            // Treat as false only if contract and ACLs allow that interpretation.
            return false;
        }
    }
}
~~~

This demonstrates catching **org.springframework.ldap.NameNotFoundException** on the `LdapTemplate` caller side, not `javax.naming.NameNotFoundException`. **Do not unconditionally return false** in systems where ACLs hide entries or when **relativeDn** is a hardcoded entry that must exist: there, a NameNotFound may indicate a system error that requires alerting.

If you only need an existence check using built-in APIs, **LdapTemplate.lookup** or an appropriate lookup/exists method is usually cleaner; the `ContextExecutor` example above shows where the catch belongs in the extension flow.

### 10.2. Runtime Exceptions and Cleanup

Spring LDAP translates **NamingException** thrown inside the callback. If the callback itself throws **IllegalArgumentException** or **IllegalStateException** for invalid data, those unchecked exceptions are not converted to NamingException; they propagate to the service. Even so, the template's cleanup block still closes or returns the context.

Never catch `Exception` and `return List.of()` for every error; that turns network, permission, or schema failures into a misleading "user does not exist" signal.

## 11. ContextExecutor for Lower-Level Operations: Limits and Alternatives

When a JNDI method lacks an overload on `LdapTemplate`, the callback can invoke it directly:

~~~java
// Inside a ContextExecutor lambda, depending on context:
ctx.lookupLink(relativeName);
ctx.getAttributes(relativeName, attributeIds);
ctx.getSchema(relativeName);
ctx.getSchemaClassDefinition(relativeName);
~~~

These are **methods on DirContext/Context**, which does not guarantee every LDAP provider implements all schema/alias features identically. In particular, `getSchema` and `getSchemaClassDefinition` can return **another DirContext**; if the callback opens such a child context, it must manage and close it itself rather than returning an open context.

Example reading schema info while closing the child context resource:

~~~java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.LdapTemplate;

public final class SchemaProbe {
    private final LdapTemplate ldapTemplate;

    public SchemaProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean schemaContextAvailable(String relativeDn) {
        return ldapTemplate.executeReadOnly(ctx -> {
            DirContext schema = ctx.getSchema(relativeDn);
            if (schema == null) {
                return false;
            }
            try {
                return true;
            } finally {
                schema.close();
            }
        });
    }
}
~~~

**Warning:** Some JNDI LDAP providers or directory servers do not support schema access this way, or reject it via ACLs. Test against your target server; when you only need to confirm an entry's objectClass, **getAttributes(..., "objectClass")** is usually simpler.

### 11.1. Do Not Confuse Multi-Step Synchronous Calls on One Context with Data Consistency

Running sequential JNDI calls inside one callback avoids acquiring multiple contexts unnecessarily. However:

- It **does not lock the entry** against edits from other LDAP clients.
- It **does not guarantee** other replicas have seen the change yet.
- It **does not create** a distributed multi-entry transaction.
- If an error occurs after a successful write, earlier writes may remain applied.
- When a read timeout occurs after Modify, the server may have persisted the write even though the client never received the response.

Therefore, address consistency in business design and server capabilities, not in the name `executeReadWrite`.

### 11.2. Should You Use ContextExecutor to Start StartTLS?

**Do not treat an ordinary ContextExecutor callback as the place to establish long-lived TLS.** StartTLS must follow proper connection ordering, certificate validation, and socket state management. When the template finishes the callback, the context is returned or closed; altering TLS state on a pooled context can be unsafe.

Configure **LDAPS** or **StartTLS** through **ContextSource/LDAP client** mechanisms and lifecycles supported by the library documentation. If your current setup lacks support, use a dedicated client/context configuration built for StartTLS. Never skip TLS checks or perform simple binds over unprotected connections just because a JNDI callback feels more flexible.

## 12. Securing DNs, Filters, and Permissions in Low-Level JNDI Calls

`ContextExecutor` puts direct JNDI API access in the application's hands. This expands capability while increasing responsibility:

### 12.1. Escape DNs and LDAP Filters Using Separate Rules

For dynamic DNs, use **LdapName/Rdn**:

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName relativePersonDn = new LdapName("ou=people");
relativePersonDn.add(new Rdn("uid", userSuppliedUid));
~~~

For search filters, use `LdapQueryBuilder`:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var search = query().base("ou=people")
    .where("uid").is(userSuppliedUid);
~~~

Or use JNDI `DirContext.search` with filter arguments **`(uid={0})`**, never concatenating raw input into the filter. **DN escaping** and **filter escaping** follow different rules; mixing them causes broken queries, LDAP injection, or unintended branch access.

### 12.2. Restrict Access Scope

Never let an HTTP request supply an arbitrary **relative DN** directly into `ctx.modifyAttributes` or `ctx.unbind`:

- Permit only valid branches such as **ou=people** or **ou=groups** per feature.
- Verify caller identity and business policy before Modify/Delete/Rename.
- Bind the application's LDAP account with **least privilege**; do not use rootDN to "simplify" examples.
- When accepting reference DNs, parse with JNDI and verify they reside in an allowed subtree; avoid plain string suffix checks that break on escaping or casing.
- For multi-valued attributes, choose **ADD/REMOVE** when updating a single value, avoiding full REPLACE from stale reads without concurrency controls.

### 12.3. Secrets and TLS

- Use **LDAPS or StartTLS** with proper certificate chain and hostname verification.
- Load bind passwords from environment variables or a secret manager; never log `Context.SECURITY_CREDENTIALS`.
- Never print the full `ctx.getEnvironment()` map, as it may contain bind credentials.
- Never return raw LDAP exceptions or stack traces with internal DNs in public APIs.
- Set JNDI **connect/read timeouts** and time/size limits on potentially expensive queries.

Being able to read a DN or objectClass does not grant the caller permission to run LDAP Modify on that entry. **Server-side ACLs** must still be enforced.

## 13. Performance, Pooling, and Callback Scope

### 13.1. Borrow Contexts Only as Long as Necessary

A call to `executeReadOnly` or `executeReadWrite` acquires a context and holds it for the duration of the callback. With **PooledContextSource**, that context stays marked **active** until the template returns it. If the callback makes unrelated remote calls, sleeps, or runs long CPU tasks, other threads can starve for connections.

Best practice:

1. Prepare data and validate input **before** the callback.
2. Inside the callback, run only the LDAP commands that need the same context.
3. Convert **Attributes** into compact DTOs; close sub-enumerations and child contexts.
4. Return immediately so `LdapTemplate` releases the context.
5. Run non-LDAP business logic after the callback finishes.

### 13.2. Same-Context Callback Does Not Mean the Same Socket Forever

**ContextSource** and the provider govern how connections are opened, borrowed, and closed/reused. A `DirContext` may be wrapped by Spring LDAP pooling or backed by provider connection logic. Never rely on "this is a single callback" to assume a fixed physical socket ID or cross-replica consistency.

### 13.3. Slow Operations and Timeouts

You can configure the JNDI environment:

~~~yaml
spring:
  ldap:
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "3000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

**Connect timeout** limits TCP connection establishment time; **read timeout** limits waiting for an LDAP response. These thresholds do not automatically form a total callback deadline if the callback runs multiple operations. Also account for **pool borrow wait time**, TLS, DNS, LDAP referrals, multiple endpoints, and retries.

If the LDAP provider throws CommunicationException due to a timeout, the callback should not hold the context to retry indefinitely. Let the template release/invalidate the context properly and place retry decisions at the service layer. For write operations, check state before retrying to avoid double application.

## 14. Testing ContextExecutor Against a Directory

A **unit test that only mocks ContextExecutor/DirContext** verifies Java branching, but does not test base DN concatenation, LDAP result codes, ACLs, or real provider behavior. Add **integration tests with an embedded LDAP or lab server** matching your target schema.

### 14.1. Test LDIF Data

The test directory needs:

- Suffix **dc=lab,dc=example**, branches **ou=people** and **ou=groups**.
- User entry **uid=linh** with **cn**, **sn**, and **uid**.
- Group entry **cn=developers** with **member=uid=linh,...**.
- A **reader** account permitted only to search/read.
- A **writer** account permitted to Modify group membership in the lab.

Two sample entries were shown in section 4; import **parent entries first, child entries second**. If an embedded directory grants permissive defaults, do not assume OpenLDAP/AD ACLs behave identically. Custom ACLs and schemas should also be tested against the real target server type.

### 14.2. Read Integration Test Using Callbacks

Example using JUnit 5 and Spring Boot test:

~~~java
import javax.naming.directory.Attributes;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
class ContextExecutorIntegrationTest {
    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void readsAttributeThroughReadOnlyContext() {
        String name = ldapTemplate.executeReadOnly(ctx -> {
            Attributes attributes = ctx.getAttributes(
                "uid=linh,ou=people", new String[]{"cn"});
            return (String) attributes.get("cn").get();
        });

        assertEquals("Linh Nguyen", name);
    }

    @Test
    void missingDnIsNotAnEmptySearchResult() {
        assertThrows(NameNotFoundException.class, () ->
            ldapTemplate.executeReadOnly(ctx ->
                ctx.getAttributes(
                    "uid=missing,ou=people", new String[]{"uid"})));
    }
}
~~~

This is an **integration test template**, requiring a test Spring Boot configuration, `LdapTemplate` bean, a running LDAP directory, and sample data. You cannot run it simply by copying the class without providing the directory datasource, bind DN, truststore, and test dependencies.

Second check: reading a nonexistent DN directly usually throws **NameNotFoundException**, unlike a valid **Search** under an existing base whose filter matches nothing (which returns an empty list).

### 14.3. Write Integration Test with Cleanup

Write tests should run against a lab directory with an authorized bind identity, never production. Steps:

1. Create a test group with one valid member.
2. Call `executeReadWrite` to ADD a second member.
3. Re-read **member** and assert as a **set of DNs**, ignoring LDAP order.
4. Attempt to ADD the same member again; verify the error code/exception per server schema.
5. Ensure cleanup: remove the added member or delete the test group properly.
6. Test permission errors/nonexistent branches to verify the callback throws and the context is released.

If groupOfNames requires at least one member, do not remove the last member and expect the entry to stay valid. To test concurrent writes, test lost updates explicitly rather than assuming ContextExecutor locks entries.

### 14.4. Lifecycle/Pooling Tests

With Spring LDAP Pool2, you can observe `getNumActive()` before and after multiple successful callbacks and exception-throwing callbacks. After all callbacks complete, active contexts must return to the pool, provided no other requests are using the same bean.

When testing in multi-threaded environments, do not assert absolute active counts if another request may be running; use a dedicated test pool for deterministic results. Never call `ctx.close()` inside a callback "just to avoid leaks", because that conflicts with the template's context reclamation mechanism.

## 15. API Selection Table by Scenario

| Need | Preferred API | Why? |
| --- | --- | --- |
| Find people by uid/mail/objectClass | **LdapTemplate.search(LdapQuery, mapper)** or repository | Query builder, mapping, resource cleanup |
| Search with highly specialized SearchControls | **LdapTemplate.search(SearchExecutor, handler)** | Proper search enumeration and callback management |
| Read an entry with a known DN | **LdapTemplate.lookup(...)** | Built-in overload, concise |
| Call `lookupLink` or a JNDI method lacking an overload | **executeReadOnly(ContextExecutor<T>)** | Direct DirContext access without manual context acquisition/closing |
| Combine a few read/write calls on the same context | **executeReadWrite(ContextExecutor<T>)** when genuinely needed | Low-level control over operation order |
| Add a single member value | **LdapTemplate.modifyAttributes(...)** with ADD | Avoids replacing the whole set and simple lost updates |
| Create an entry per objectClass/schema | **LdapRepository.save(...)** or **LdapTemplate.bind(...)** | Dedicated ODM/API, easier to maintain |
| Rename DN / move entry | **LdapTemplate.rename(...)** | Dedicated, explicit operation |
| Handle user authentication | Appropriate **Spring Security LDAP** flow | Keeps service context pools separate from user binds |
| Multi-entry transactional operations | Custom design per server capabilities and business logic | ContextExecutor is not implicitly transactional |

## 16. Common Errors

| Symptom | Common Cause | How to Resolve |
| --- | --- | --- |
| Wrong **ContextExecutor** imported | Created custom interface or imported wrong package | Use **org.springframework.ldap.core.ContextExecutor** |
| Code uses `executeReadOnly` to write | Confused READ/WRITE intent, different bind DN config | Use executeReadWrite and appropriate permissions |
| Query returns empty when full DN is passed | ContextSource already sets base; suffix duplicated | Pass a **relative DN** matching the API |
| Callback returns NamingEnumeration and fails later | Template already closed the context | Materialize and close the enumeration inside the callback |
| Pool active count keeps growing | Borrowed context manually without closing or slow callbacks | Use LdapTemplate; close manually borrowed contexts |
| Group member disappears after two updates | Two requests sent REPLACE from stale snapshots | Use ADD/REMOVE deltas or concurrency controls |
| LDAP code 32 | Target DN/search base missing or hidden by ACL | Verify DN, base, permissions, and endpoint |
| LDAP code 20 on ADD member | Value already exists on the entry | Define duplicate/idempotency rules |
| LDAP code 50 on Modify | Bind identity lacks permission | Check ACLs; do not use admin as a workaround |
| LDAP code 65 on update | objectClass/schema violation | Check MUST/MAY and attribute syntax |
| Slow callback despite healthy server | Holding context during non-LDAP work | Move non-LDAP work outside the callback |
| Retrying Modify produces unexpected state | Server may have persisted before read timeout | Verify state before retrying |
| `lookupLink` fails with OperationNotSupported | Directory/provider does not support this lookup | Test on target server; pick compatible API |
| Mock tests PASS but integration tests FAIL | Mocks do not simulate ACLs/schema/LDAP result codes | Use embedded directory or suitable test server |

## 17. Practice Exercise and Review Questions

**Practice Exercise:** Set up the lab directory from section 4, then implement three methods:

1. `readPerson(relativeDn)` using `executeReadOnly` to fetch **uid/cn/mail** and return a DTO.
2. `lookupLink(relativeDn)` using `executeReadOnly` to observe actual LDAP provider behavior on normal and alias entries.
3. `addMemberAndReadBack(groupDn, memberDn)` using `executeReadWrite` to ADD a member and read back the list.

For each method, write both a success test and an exception test. Intentionally trigger **noSuchObject (32)** or **insufficientAccessRights (50)** in the lab; confirm that the exception translates to Spring LDAP and the context is released. Compare against using `LdapTemplate.lookup`/`modifyAttributes` and explain which API is easier to maintain.

**Review Questions:**

1. How does `ContextExecutor<T>` differ from `AttributesMapper<T>` and `SearchExecutor`?
2. Where do `executeReadOnly` and `executeReadWrite` obtain contexts from?
3. Why must you never call `ctx.close()` on the context provided by `LdapTemplate` inside a callback?
4. Can a callback return a **NamingEnumeration** to the calling service? Why or why not?
5. When JNDI throws `javax.naming.NameNotFoundException`, what exception type does code calling LdapTemplate normally receive?
6. Why does running two Modify calls inside the same `executeReadWrite` not automatically create a transaction?
7. How do you build a relative DN containing a dynamic uid without unsafe string concatenation?
8. When adding just one group member, should you use ADD_ATTRIBUTE or REPLACE_ATTRIBUTE? Why?
9. With PooledContextSource, how can long callbacks affect active counts and waiting threads?
10. Why are tests against a real/embedded directory still necessary even when unit tests can mock DirContext?

**Remember:** `ContextExecutor<T>` is a controlled escape hatch from **LdapTemplate** down to **JNDI DirContext**. Use **executeReadOnly** for special reads and **executeReadWrite** for write-capable operations; let the template acquire contexts, translate `NamingException`, and close/return contexts. **Do not overuse it for searches or CRUD that already have dedicated APIs**, never leak lazy JNDI resources outside, never assume a callback is a transaction, and always enforce safe DN/filter handling, TLS, ACLs, and integration testing.

## References

- [Spring LDAP — Adding Missing Overloaded API Methods](https://docs.spring.io/spring-ldap/reference/adding-missing-overloaded-api-methods.html): official `ContextExecutor`, `lookupLink`, and `SearchExecutor` distinction.
- [Spring LDAP — ContextExecutor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextExecutor.html): `executeWithContext(DirContext)`.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `executeReadOnly`, `executeReadWrite`, lookup/search/modify, and context handling.
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html): choosing high-level LDAP operations.
- [Spring LDAP — Exception Handling](https://docs.spring.io/spring-ldap/reference/exception-handling.html): translating JNDI exceptions to runtime LDAP exceptions.
- [Oracle JNDI — DirContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): getAttributes, modifyAttributes, schema, and search.
- [Oracle JNDI — Context](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/Context.html): lookupLink and context lifecycle.
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Modify, Search, DN, and LDAP result codes.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter value escaping.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and object-directory mapping.
