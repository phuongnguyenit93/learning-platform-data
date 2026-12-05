# ObjectFactory and Directory Object Conversion

## Learning Objectives

After this lesson, you will be able to:

- Explain why an **LDAP directory entry** differs from a **Java object**, and distinguish reading attributes from restoring an object.
- Understand the roles of `javax.naming.spi.ObjectFactory`, `DirObjectFactory`, `NamingManager`, and `DirectoryManager` in the Java Naming and Directory Interface (JNDI).
- Distinguish automatic object conversion by a JNDI provider from active entry mapping in **Spring LDAP** using `AttributesMapper`, `ContextMapper`, `DirContextOperations`, and Object-Directory Mapping (ODM).
- Choose an appropriate conversion strategy when using `ContextSource`, `LdapTemplate`, or repositories; recognize limitations regarding DNs, schemas, multi-valued attributes, and mapping errors.
- Avoid risks associated with automatic object decoding, factories, or deserializing data received from untrusted LDAP servers.

This lesson belongs to the **JNDI and Spring** chapter in the **SPRING_LDAP** module. Common search, entry-reading, and data-conversion operations in Spring LDAP rely on understanding LDAP as a **directory service organized by DNs and attributes**; it does not automatically turn every entry into a matching Java bean.

## 1. LDAP Entries and Java Objects Are Two Different Models

An LDAP entry consists of a **Distinguished Name (DN)**, a set of **attributes**, and attribute values constrained by a schema:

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
~~~

A Java application might want to represent this entry as:

~~~java
public record EmployeeProfile(
        String uid,
        String commonName,
        String email
) {}
~~~

To convert from the entry to `EmployeeProfile`, the application must answer:

1. Where do the values for `uid`, `cn`, and `mail` come from?
2. Does each attribute have **one or multiple values**? Can it be absent?
3. Is the returned value a `String`, `byte[]`, or another type?
4. Should the DN be kept as a `javax.naming.Name`, a string, or omitted from the DTO?
5. Who is responsible for performing the conversion and handling schema violations or unreadable data?

JNDI and Spring LDAP offer several answers, but they operate at different layers.

~~~mermaid
flowchart TB
    LDAP[("LDAP directory<br/>DN + Attributes + schema")]
    JNDI["JNDI LDAP provider<br/>DirContext / Attributes / SearchResult"]
    SPI["JNDI ObjectFactory / DirObjectFactory<br/>converts objects when requested by provider"]
    Spring["Spring LDAP LdapTemplate<br/>AttributesMapper / ContextMapper"]
    ODM["Spring LDAP ODM<br/>@Entry / @Attribute / @Id"]
    App["Java DTO / domain object"]
    LDAP --> JNDI
    JNDI -. "Depends on provider & config" .-> SPI
    JNDI --> Spring
    Spring --> App
    Spring --> ODM --> App
    SPI -. "Object created by factory" .-> App
~~~

**Key point:** `ObjectFactory` is a **JNDI SPI** extension mechanism. It is not synonymous with standard mappers in `LdapTemplate`, does not run automatically for every entry, and is not the only way to map directory data.

## 2. Basic JNDI Flow: Context, Attributes, SearchResult

JNDI is the Java API for naming and directory services. LDAP is one of the providers that JNDI can use.

| JNDI Concept | Role | Example in LDAP |
| --- | --- | --- |
| `Context` | Naming and object lookup | Looking up by name |
| `DirContext` | Extends `Context` to work with attributes and searches | `getAttributes`, `search`, `modifyAttributes` |
| `Attributes` | Collection of attributes belonging to an entry | `uid`, `cn`, `mail` |
| `Attribute` | Attribute ID and one or more values | `cn: Nguyen Lan` |
| `SearchResult` | A single search result with name, object (if requested/provided), and attributes | An entry under the search base |
| `NamingEnumeration<SearchResult>` | Iterates over search results | Multiple entries matching a filter |

A JNDI query typically needs a `DirContext`, search base, filter, and `SearchControls`:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

Hashtable<String, String> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL,
        "ldaps://ldap.example.org:636/dc=example,dc=org");
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(Context.SECURITY_PRINCIPAL,
        "uid=directory-reader,ou=services,dc=example,dc=org");
env.put(Context.SECURITY_CREDENTIALS,
        System.getenv("LDAP_READER_PASSWORD"));

DirContext context = new InitialDirContext(env);
try {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"});

    NamingEnumeration<SearchResult> found = context.search(
            "ou=people",
            "(uid=lan)",
            controls
    );
    try {
        while (found.hasMore()) {
            SearchResult result = found.next();
            Attributes attributes = result.getAttributes();

            System.out.println(
                    attributes.get("cn").get()
            );
        }
    } finally {
        found.close();
    }
} finally {
    context.close();
}
~~~

This is a **plain JNDI example** illustrating the API boundary. In Spring LDAP, `ContextSource` and `LdapTemplate` handle context management and resource closing for you. The JNDI example assumes the environment variable contains the proper password, LDAPS is configured with a **trusted certificate**, the service account has search permission, and matching entries contain `cn`.

Inside the loop, `result.getAttributes()` returns **attribute data**. It does not mean an `EmployeeProfile` instance has been created.

### 2.1. Why `SearchResult.getObject()` Is Not an Application DTO

`SearchResult` inherits binding concepts in JNDI and exposes `getObject()`. That object **depends on the provider, how the lookup/search was performed, and JNDI options**, particularly whether returning objects was requested. For attribute-only searches, the default generally does not request a corresponding Java object.

Do not assume:

~~~java
EmployeeProfile p = (EmployeeProfile) result.getObject();
~~~

will work across all LDAP servers or every entry having `uid`/`cn`/`mail`. A standard directory entry does not inherently carry the Java class `EmployeeProfile`; to produce that DTO, the application must perform explicit mapping.

If you only want to read attributes, use `Attributes` or Spring LDAP mappers; there is no need to trigger JNDI's Java object restoration mechanism.

## 3. What Is `ObjectFactory` in JNDI?

`javax.naming.spi.ObjectFactory` is a **Service Provider Interface (SPI)**: a factory capable of creating a Java object from information supplied by the naming/directory system.

Core signature:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.Name;

public interface ObjectFactory {
    Object getObjectInstance(
        Object obj,
        Name name,
        Context nameCtx,
        Hashtable<?, ?> environment
    ) throws Exception;
}
~~~

Meaning of the parameters:

| Parameter | Content | Notes |
| --- | --- | --- |
| `obj` | Information/object passed by the provider for conversion | May be a direct object, a `Reference`, or another form; not guaranteed to be `Attributes` |
| `name` | Name associated with the object in the naming context | May be relative to `nameCtx` or absent |
| `nameCtx` | Context associated with the name | May be `null`, depending on the call |
| `environment` | JNDI environment | Use only trusted information; avoid logging secrets |

The factory returns an object if it knows how to handle the input; when it **cannot** handle it, it conventionally returns `null` so JNDI can try other factories/mechanisms or retain the original data according to its pipeline.

### 3.1. `Reference` and `Referenceable` Differ from Ordinary LDAP Entries

JNDI defines a `Reference` model describing metadata to reconstruct an object, such as class name, reference addresses, and factory information. `Referenceable` is an interface for objects capable of supplying their own reference.

This differs from an LDAP entry that simply has:

~~~text
uid = lan
cn = Nguyen Lan
mail = lan@example.org
~~~

The entry above is directory data. Merely seeing `cn` or `objectClass=inetOrgPerson` is **insufficient** for JNDI to know which Java class `EmployeeProfile` to instantiate or which constructor to call.

Some JNDI LDAP providers support storing Java references/objects in LDAP using provider-specific metadata. Such mechanisms carry compatibility constraints, configuration overhead, and especially **security risks**. Do not use them as the default way to model employee profiles.

### 3.2. `NamingManager` Coordinates Object Conversion

JNDI provides `javax.naming.spi.NamingManager` to coordinate obtaining an object instance from reference info, object factories, and the current environment. A provider may invoke this mechanism during certain lookup/bind/search operations.

There are thus two separate responsibilities:

- **The provider** accesses the naming/directory service and understands protocol-level responses.
- **The object factory** converts that information into an object the application understands.

A call to `getObjectInstance(...)` **does not automatically happen every time** you call `DirContext.getAttributes(...)`. Whether a factory runs depends on the provider, the operation, and object-returning configuration.

## 4. `DirObjectFactory`: The Variant for Directory Services

LDAP has not only names but also **attributes**. JNDI adds `javax.naming.spi.DirObjectFactory`, extending `ObjectFactory` with an overload accepting `Attributes`:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.spi.DirObjectFactory;

public interface DirObjectFactory extends ObjectFactory {
    Object getObjectInstance(
        Object obj,
        Name name,
        Context nameCtx,
        Hashtable<?, ?> environment,
        Attributes attrs
    ) throws Exception;
}
~~~

`DirectoryManager` is JNDI's mechanism for directory providers performing object conversion that includes attributes. When the provider and configuration follow that path, `DirObjectFactory` can read `uid`/`cn` data rather than receiving only an object/reference.

### 4.1. Example Factory Mapping Attributes to a DTO

This is an **illustrative SPI factory**, not a required Spring LDAP configuration:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.spi.DirObjectFactory;

public final class EmployeeDirObjectFactory
        implements DirObjectFactory {

    public record EmployeeSummary(
        String uid,
        String commonName
    ) {}

    @Override
    public Object getObjectInstance(
            Object obj,
            Name name,
            Context nameCtx,
            Hashtable<?, ?> environment,
            Attributes attrs
    ) throws Exception {

        if (attrs == null) {
            return null;
        }

        Attribute uidAttr = attrs.get("uid");
        Attribute cnAttr = attrs.get("cn");

        if (uidAttr == null || cnAttr == null) {
            return null; // This factory ignores entries missing required data.
        }

        Object uidValue = uidAttr.get();
        Object cnValue = cnAttr.get();
        if (!(uidValue instanceof String)
                || !(cnValue instanceof String)) {
            return null;
        }

        return new EmployeeSummary(
                (String) uidValue,
                (String) cnValue
        );
    }

    @Override
    public Object getObjectInstance(
            Object obj,
            Name name,
            Context nameCtx,
            Hashtable<?, ?> environment
    ) {
        return null; // Without Attributes, the factory will not guess.
    }
}
~~~

The factory above:

- Only constructs an object when attributes are present and `uid`, `cn` are strings.
- Does not deserialize binary payloads or load classes from LDAP.
- Does not silently turn arbitrary objects/references into `EmployeeSummary`.
- Does not guarantee on its own that `uid` is unique or that the entry has been authenticated.

The example omits DN from the DTO because `name` may be relative depending on provider/context. If business logic needs the entry's identity, design DN retrieval explicitly and align it with `ContextSource`'s base DN.

### 4.2. How Can a Factory Be Registered?

JNDI defines the environment property `Context.OBJECT_FACTORIES` (property key `java.naming.factory.object`) to supply factory classes for object conversion:

~~~java
import javax.naming.Context;
import java.util.Hashtable;

Hashtable<String, Object> environment = new Hashtable<>();
environment.put(
    Context.OBJECT_FACTORIES,
    "com.example.ldap.EmployeeDirObjectFactory"
);
~~~

This snippet illustrates **declaring a factory class** in the JNDI environment. For the factory to actually run, the provider/operation must go through the corresponding object-conversion path and the class must exist on a trusted classpath. Do not treat the setting above as a guarantee that `DirContext.search(...)` will automatically return `EmployeeSummary` for every entry.

In a Spring LDAP application, configuring this SPI just to read `uid`/`cn` adds unnecessary complexity. `AttributesMapper` or ODM serves business data needs more directly and is easier to test.

## 5. Why Does Spring LDAP Prefer Mappers?

Spring LDAP wraps JNDI with directory-access APIs that applications can easily control. When calling `LdapTemplate.search(...)`, you **explicitly pass a mapper** that decides how an entry becomes a DTO.

| Conversion Approach | Where It Runs | Data Provided | Best Suited When |
| --- | --- | --- | --- |
| JNDI `ObjectFactory` | Naming provider SPI | Object/reference and naming metadata | Integrating with JNDI/provider-specific object conversion |
| JNDI `DirObjectFactory` | Directory provider SPI | Also passes `Attributes` when supported by provider path | Required to use JNDI's object factory model |
| Spring LDAP `AttributesMapper<T>` | Application with `LdapTemplate` | Entry's `Attributes` | DTO only needs attribute values |
| Spring LDAP `ContextMapper<T>` | Application with `LdapTemplate` | Context for the entry, typically `DirContextOperations` | DTO needs the DN or context-reading helpers |
| Spring LDAP ODM | Spring entry-object mapping layer | Entities annotated with `@Entry`, `@Id`, `@Attribute` | Stable entry model with repeated mapping needs |
| Spring Data LDAP repository | Built atop ODM/Spring LDAP | Entities and repository methods | Repository-style entry access |

Note especially that `ObjectFactory` here is the interface in `javax.naming.spi`, **not** Spring IoC's `org.springframework.beans.factory.ObjectFactory<T>`. Both share the same name, but their purposes and API contracts are completely different.

## 6. `AttributesMapper`: Reading and Converting Attributes Explicitly

Suppose a Spring Boot application has configured an LDAP connection:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # Supply spring.ldap.password from a secret manager or environment variable.
~~~

Create the DTO and service:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

record EmployeeProfile(
    String uid,
    String commonName,
    String email
) {}

@Service
public class EmployeeDirectoryService {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<EmployeeProfile> findByUid(String uid) {
        String filter = new EqualsFilter("uid", uid).encode();

        return ldapTemplate.search(
            "ou=people",
            filter,
            (AttributesMapper<EmployeeProfile>) attrs ->
                new EmployeeProfile(
                    requiredString(attrs, "uid"),
                    requiredString(attrs, "cn"),
                    optionalString(attrs, "mail")
                )
        );
    }

    private static String requiredString(
            Attributes attrs, String id) throws javax.naming.NamingException {
        Attribute attr = attrs.get(id);
        if (attr == null || attr.size() == 0) {
            throw new IllegalArgumentException(
                "Missing required LDAP attribute: " + id
            );
        }
        return (String) attr.get();
    }

    private static String optionalString(
            Attributes attrs, String id) throws javax.naming.NamingException {
        Attribute attr = attrs.get(id);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        return (String) attr.get();
    }
}
~~~

Here:

- `EqualsFilter` encodes the input `uid` value according to **LDAP filter syntax**, avoiding issues with `*`, parentheses, or escape characters.
- `"ou=people"` is a search base **relative** to `dc=example,dc=org` in the configured `ContextSource`.
- `AttributesMapper` receives `Attributes` and builds `EmployeeProfile`; no JNDI object factory is needed.
- Helper methods handle **missing attributes** differently based on the business contract. The example assumes the read values are `String`.
- `List<EmployeeProfile>` is appropriate because you should not assume an attribute like `uid` is globally unique across the directory unless the server enforces that constraint.

In real applications, check the attribute's size and runtime type instead of blindly casting `(String)` across every schema. Attributes like photos, certificates, or binary UUIDs may be represented by JNDI as `byte[]`.

### 6.1. Multi-Valued Attributes

LDAP allows certain attributes to hold **multiple values**. For example, a user may have two phone numbers or a group may have many `member` entries. `Attribute.get()` retrieves only a single value and does not preserve all multi-valued data.

Example reading every `member`:

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> readMembers(Attributes attrs)
        throws javax.naming.NamingException {

    Attribute member = attrs.get("member");
    if (member == null) {
        return List.of();
    }

    List<String> values = new ArrayList<>();
    NamingEnumeration<?> en = member.getAll();
    try {
        while (en.hasMore()) {
            values.add((String) en.next());
        }
    } finally {
        en.close();
    }
    return values;
}
~~~

Never assume the **order** of LDAP values reflects business ordering unless the server/schema guarantees it. For DN-typed attributes like `member`, handle them according to DN rules rather than comparing with whole-string lowercasing.

## 7. `ContextMapper`: When You Need the DN and Context Info

`AttributesMapper` receives only the attribute set. If the application also needs the **DN** or convenient context-reading methods, `ContextMapper<T>` is a better fit.

~~~java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

record EmployeeIdentity(
    String relativeDn,
    String uid,
    String commonName
) {}

public List<EmployeeIdentity> findEmployeeIdentities(
        LdapTemplate ldapTemplate, String uid) {

    return ldapTemplate.search(
        "ou=people",
        new EqualsFilter("uid", uid).encode(),
        (ContextMapper<EmployeeIdentity>) ctx -> {
            DirContextOperations entry = (DirContextOperations) ctx;

            return new EmployeeIdentity(
                entry.getDn().toString(),
                entry.getStringAttribute("uid"),
                entry.getStringAttribute("cn")
            );
        }
    );
}
~~~

`DirContextOperations` is Spring LDAP's abstraction for operating on an entry's attributes, commonly implemented by `DirContextAdapter`. It provides methods such as `getStringAttribute(...)` and `getDn()`.

**Note on DNs:** the DN held by a context mapper may follow conventions relative to the active base/context. Never assume `entry.getDn().toString()` is always the **full DN** from the LDAP server root. If you need a full DN to store externally, verify your API/version and combine with the base DN properly.

### 7.1. Which Mapper Should You Choose?

**Choose `AttributesMapper`** when mapping `cn`, `mail`, and `uid` into a lightweight DTO for REST APIs or reports.

**Choose `ContextMapper`** when you need the DN, want `DirContextOperations` helpers, or need to work with an entry in context form.

**Choose ODM/repositories** when the same entry type is mapped repeatedly across many places and entity-based access is clear. These are levels of abstraction; not every application needs to use all of them.

## 8. Object-Directory Mapping (ODM): A Different Path from JNDI ObjectFactory

Spring LDAP provides ODM to map entries into annotated objects. Example:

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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;

    // Constructors, getters, and setters as required for mapping.
}
~~~

This is an **entity representing an LDAP entry**, unlike a manually constructed `EmployeeProfile` DTO. The `@Entry`, `@Id`, and `@Attribute` annotations belong to **Spring LDAP ODM**, not JNDI's `ObjectFactory`.

When using Spring Data LDAP, a repository can work with this entity:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);
}
~~~

The repository must be enabled/declared appropriately in the application, such as with `@EnableLdapRepositories`. Spring Data LDAP leverages Spring LDAP's mapping to provide data-access methods; it **does not** require JNDI `DirObjectFactory` to construct beans from a `Reference`.

### 8.1. ODM Does Not Bypass the Schema

`@Attribute(name = "mail")` specifies which attribute populates the field. It does not alter the LDAP schema, equality matching rules, ACLs, or required attributes of `inetOrgPerson`.

`@Id` is a `javax.naming.Name` DN, not an auto-incrementing numeric ID from a relational database. Renaming an RDN or moving an entry to another OU changes its DN. If your business domain needs a stable immutable key, inspect server and schema capabilities—for instance, some servers provide `entryUUID` or `objectGUID`.

Multi-valued fields, binary values, operational attributes, or custom schemas may require dedicated mapping/reading strategies. ODM cannot infer the business semantics of arbitrary LDAP attributes on its own.

## 9. Why Avoid JNDI ObjectFactory as a Default Mechanism?

### 9.1. Lifecycle and Responsibilities Are Less Visible

With `LdapTemplate.search(..., mapper)`, the calling code shows **exactly** how objects are constructed. Tests can supply mock `Attributes` or run against a test LDAP server.

With JNDI `ObjectFactory`, whether a factory is invoked depends on the provider, operation, and JNDI environment. A reader seeing `context.lookup(...)` may not realize which SPI layer constructs the returned object behind the scenes. Differences across providers, versions, and configurations make testing and root-cause analysis harder.

### 9.2. Keep LDAP Data Out of Dynamic Class Execution Mechanisms

Historically, some JNDI/LDAP integrations supported **references** or serialized Java payloads. When a lookup processes untrusted names or references, triggering factories, classloading, or deserialization can introduce severe vulnerabilities, including **JNDI injection** or deserialization exploits.

In modern business applications, follow these safety principles:

- **Never deserialize** Java objects from untrusted LDAP attributes just to construct domain objects.
- **Never** load classes or factories from externally controlled codebases, URLs, or class names.
- Use only **local factories on a trusted classpath** if SPI integration is genuinely required.
- Validate all inputs used in JNDI names, URLs, search bases, and filters; never turn user input into arbitrary JNDI paths.
- Use `AttributesMapper`, `ContextMapper`, or ODM with an explicit allowlist of fields and data types for business entry mapping.

Modern Java runtimes restrict remote classloading via JNDI in several ways, yet you should **never** rely on those defaults to treat objects/references from untrusted LDAP sources as safe. Security behavior still depends on the Java runtime, provider, and configuration.

### 9.3. A Factory Does Not Replace Authentication

An `ObjectFactory` can build a DTO from `cn`/`uid`. That only proves an entry or attribute set was read and converted into an object.

To authenticate users, **Spring Security LDAP** should perform a bind or an appropriate authentication mechanism; to enforce authorization, rely on verified `Authentication`/authorities and application policy. Never treat a successfully mapped Java object as proof that a user is logged in or holds admin privileges.

## 10. Common Errors When Converting Entries to Java Objects

| Error | Symptom | How to Fix |
| --- | --- | --- |
| Casting `SearchResult.getObject()` to an arbitrary DTO | `ClassCastException` or `null` object | Read `Attributes` and map explicitly |
| Assuming every entry triggers `ObjectFactory` | Factory is never called; behavior differs across providers | Verify JNDI path; prefer Spring LDAP mappers |
| Confusing `javax.naming.spi.ObjectFactory` with `org.springframework.beans.factory.ObjectFactory` | Wrong interface, wrong parameters | Distinguish JNDI SPI from Spring's bean provider |
| Calling `attrs.get("cn").get()` without checking | `NullPointerException` when missing or unreadable | Check for null/empty and define a clear fallback policy |
| Casting every attribute to `String` | Fails on `byte[]` or other value types | Understand the schema, check types, and map accordingly |
| Calling `Attribute.get()` on multi-valued attributes | Drops remaining values | Iterate `getAll()` and close the enumeration |
| Storing a relative DN in a DTO as a full DN | Wrong entry identity in multi-base systems | Clarify the exact context of `getDn()` |
| Concatenating LDAP filters from input | LDAP filter injection | Use `EqualsFilter` or an escaping query builder |
| Treating successful mapping as authentication | Unauthorized access granted | Separate data-query flows from authentication |
| Letting a factory deserialize/load classes from LDAP references | Arbitrary code execution or security flaw | Never run untrusted factories or deserialization |
| Ignoring ACLs and hidden attributes | Appears as if the server lacks data | Verify bind account permissions and actual entries |
| Turning mapper exceptions into "user not found" | Hides schema, connection, and mapping bugs | Classify errors and return appropriate responses |

## 11. Testing Object Conversion with LDAP

### 11.1. Testing Mappers Without a Server

For pure `Attributes` mapping logic, you can construct JNDI data in memory:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.Attributes;

Attributes attrs = new BasicAttributes(true);
attrs.put(new BasicAttribute("uid", "lan"));
attrs.put(new BasicAttribute("cn", "Nguyen Lan"));
attrs.put(new BasicAttribute("mail", "lan@example.org"));

String uid = (String) attrs.get("UID").get();
System.out.println(uid); // lan
~~~

`new BasicAttributes(true)` only makes **attribute ID lookup on the Java collection** case-insensitive. It does **not** change the LDAP server's equality matching rules for values.

Extract DTO conversion into a pure function accepting `Attributes`, then test cases such as:

1. Attribute names with differing casing (`cn`/`CN`).
2. Missing required attributes.
3. Multi-valued attributes with arbitrary value order.
4. `byte[]` values when the mapper expects `String`.
5. Attributes with options, such as `cn;lang-vi` versus `cn;lang-en`.

### 11.2. Integration Tests Require a Real or Embedded LDAP Server

To verify that `LdapTemplate.search(...)`, `ContextMapper`, or ODM actually work end-to-end, use a test LDAP server with matching schemas, such as a supported embedded LDAP server in the test environment.

Verify:

- DN, search base, scope, and filter resolve to the expected entry.
- `ContextSource` binds with an appropriately privileged account; schema supplies `uid`/`cn`/`mail`.
- Entries in nested OUs, and responses both with and without `mail`.
- Whether DNs returned by the mapper/ODM are relative or full according to actual configuration.
- Queries involving binary/multi-valued attributes, attribute options, and custom `objectClass`es.
- Server omitting an attribute due to ACLs; application distinguishes missing data from mapping errors.
- Timeouts, TLS connection errors, failed binds, and result limits.
- If using a custom JNDI factory, explicitly verify which provider/operation invokes it, how it returns `null`, and ensure it never processes untrusted references.

**Remember:** unit tests on a mapper only prove conversion **for the given `Attributes`**. They do not prove the LDAP server will return the expected entry, expected attributes, or allow read access.

### 11.3. Mapping Overhead and Resources

Reading thousands of entries into objects incurs CPU, memory allocation, and bandwidth costs. When using Spring LDAP:

- Choose sufficiently narrow bases and scopes.
- Use selective filters backed by appropriate server indexes.
- Request only required attributes, such as `uid`/`cn`, avoiding photos or certificates when unused.
- Configure size/time limits and paging according to server capabilities; never pull the entire directory in one call.
- Manage connections through `ContextSource`, configure LDAPS/StartTLS with certificate validation, and use controlled pooling.

Neither a factory nor a mapper speeds up an LDAP query if the real bottleneck is an overly broad filter or missing server indexes.

## 12. Scenario Exercise

**Scenario:** An employee management application needs to fetch `uid`, `cn`, and `mail` for display, retrieve the DN to update the right entry, and look up the user's groups. The team proposes registering a JNDI `ObjectFactory` to automatically convert every entry into an object and handle authentication as well.

Answer the following:

1. Why is `ObjectFactory` unnecessary just to build a DTO from these three attributes?
2. Which option fits better if the DN is also needed: `AttributesMapper` or `ContextMapper`? What must be verified about the DN?
3. If `mail` may be absent, at which layer and under what policy should it be handled?
4. If a group's `member` attribute holds multiple DNs, can you call `get()` once and treat it as the entire membership?
5. If a user submits `uid=lan*`, how do you ensure the asterisk is treated as a literal character in an exact search?
6. For LDAP login requests, can you rely on the factory-created DTO to grant access to an admin page?
7. In what scenario would `DirObjectFactory` genuinely be worth considering over a mapper?
8. Why must an entry returned as a `Reference` or serialized object be handled with caution?

**Suggested Answers:**

1. `AttributesMapper` builds the DTO cleanly with explicit logic and no dependency on the object-conversion SPI.
2. `ContextMapper`, because it provides `DirContextOperations`; verify whether the DN is relative to the context base and whether a full DN is required.
3. The mapper/service should distinguish required vs. optional attributes rather than crashing the application or fabricating values.
4. No; iterate with `Attribute.getAll()` and close the enumeration.
5. Use `EqualsFilter` or Spring LDAP's safe filter-encoding mechanisms.
6. No; authentication binds and authority mapping belong to Spring Security LDAP.
7. When integrating with a naming/directory provider that has a specific object-conversion contract and you fully control trusted lifecycle/factory boundaries.
8. Conversion metadata can trigger unintended class loading, deserialization, or object instantiation.

## 13. Design Checklist

- [ ] Identify whether the input is actually `Attributes`, `SearchResult`, `DirContextOperations`, or `Reference`.
- [ ] Choose a mapper or ODM when you simply need to represent LDAP entries as business objects.
- [ ] Use JNDI `ObjectFactory`/`DirObjectFactory` only when there is a specific SPI requirement supported by the provider.
- [ ] Account for missing, optional, multi-valued, and binary attributes as well as schema rules.
- [ ] Keep relative DN vs. full DN clear when storing entry identifiers.
- [ ] Escape input for LDAP filters; do not substitute DN escaping for filter escaping.
- [ ] Never use directory data to load classes or deserialize arbitrary objects.
- [ ] Manage credentials, TLS, ACLs, and pooling on `ContextSource`.
- [ ] Separate data queries from authentication and authorization.
- [ ] Test mappers at the unit level and real flows against an LDAP server.

## 14. Summary

**JNDI `ObjectFactory` and `DirObjectFactory` are extension mechanisms for turning naming/directory information into Java objects when supported by the provider and configuration.** They do not run automatically on every LDAP entry and are not the default choice for mapping employee profiles.

In **Spring LDAP**, the choice is usually clearer: use `AttributesMapper` to read attributes, `ContextMapper` when context/DN access is needed, or ODM/Spring Data LDAP when entity models are stable. Mapping must respect the schema, handle types and multiplicity properly, and preserve security boundaries—especially when data from LDAP could be untrusted.

### References

- [Java SE — ObjectFactory (javax.naming.spi)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/spi/ObjectFactory.html)
- [Java SE — DirObjectFactory (javax.naming.spi)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/spi/DirObjectFactory.html)
- [Java SE — NamingManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/spi/NamingManager.html)
- [Java SE — DirectoryManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/spi/DirectoryManager.html)
- [Java SE — SearchControls](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Data LDAP — Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/)
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4515 — LDAP filter string syntax](https://www.rfc-editor.org/rfc/rfc4515)
