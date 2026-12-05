# Distinguishing Adapter Mapping from DTO Mapping

## Lesson Objectives

In **SPRING_LDAP**, when calling `LdapTemplate.search()` or `lookup()`, an entry fetched from LDAP is typically represented by Spring using `DirContextAdapter`. The application can then convert that entry into a `PersonDto`, `GroupDto`, or another business object. Both steps are often loosely called "mapping," yet they do **not share the same layer of responsibility**.

In this lesson, **adapter mapping** refers to how LDAP data (**DN + attributes**) is presented via `DirContextAdapter`/`DirContextOperations` for Java to read, edit, and track changes; this is a **role-descriptive term**, not the name of an official `AdapterMapper` interface in Spring LDAP. **DTO mapping** is the process of **converting data read from LDAP into application-defined Java types**, typically through `AttributesMapper<T>`, `ContextMapper<T>`, or `AbstractContextMapper<T>`.

This lesson belongs to the **DirContextAdapter** chapter of the SPRING_LDAP module. Learners will connect mapping with DNs, schemas, LDAP filters, `LdapTemplate`, `LdapClient`/ODM, `ContextSource`, TLS connections, pooling, error handling, and secure directory access testing.

After this lesson, you will be able to:

1. Accurately explain the two layers: **LDAP entry → adapter** and **adapter/attributes → DTO**.
2. Distinguish `DirContextAdapter`, `DirContextOperations`, `AttributesMapper<T>`, `ContextMapper<T>`, and `AbstractContextMapper<T>`.
3. Implement both mapping approaches for the same read requirement, choosing the right one depending on whether the DTO **does or does not need the DN**.
4. Handle missing attributes, multi-valued attributes, binary data, relative DNs, and attribute projections.
5. Understand why **DTOs do not automatically update LDAP** and why returning an adapter as an HTTP/API DTO is usually poor design.
6. Test mappers independently of a server and verify results against an LDAP server with real schema, ACLs, and TLS.

## 1. Same Entry, Two Representation Layers

Suppose the directory uses base `dc=example,dc=org` and contains the entry:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 28 5555 0199
```

LDAP treats this as **an entry in the Directory Information Tree (DIT)**. It has a `dn`, a set of attributes obeying a schema, and can be found via a filter such as `(uid=lan)`. In Java, we might want to expose:

```java
import java.util.List;

record PersonView(
        String uid,
        String displayName,
        String email,
        List<String> phoneNumbers
) {}
```

`PersonView` contains only the data needed for the UI; it is **not an LDAP entry**. It knows nothing about schema, object classes, how to bind LDAP, change DNs, or send Modify requests.

### Data Flow

```mermaid
flowchart LR
    A["LDAP server: entry DN + attributes"] --> B["JNDI SearchResult / lookup"]
    B --> C["DefaultDirObjectFactory"]
    C --> D["DirContextAdapter / DirContextOperations"]
    D --> E["ContextMapper / AbstractContextMapper"]
    B --> F["Attributes"]
    F --> G["AttributesMapper"]
    E --> H["PersonView DTO"]
    G --> H
    H --> I["Service / REST response"]
```

In Spring LDAP's default configuration, `DefaultDirObjectFactory` constructs a `DirContextAdapter` from entries found in compatible `search`/`lookup` calls. Then, **the application-selected mapper** decides which data gets converted into `PersonView`. `AttributesMapper` can receive `Attributes` directly without the application accessing an adapter.

### Two Layers of Responsibility

| Criterion | LDAP Adapter | Application DTO |
| --- | --- | --- |
| Represents | An LDAP entry with DN/attributes | Data per a business/API contract |
| Common types | `DirContextAdapter`, `DirContextOperations` | `record PersonView`, POJO, immutable value object |
| Knows DN? | Has `getDn()` | Only when the app **chooses** to include DN in the DTO |
| Knows how to read attributes? | `getStringAttribute()`, `getStringAttributes()`, `getObjectAttribute()` | Standard Java getters/fields |
| Has LDAP update mechanism? | Can compute `ModificationItem[]` in update mode | Does not generate LDAP Modify; requires separate write service/repository |
| Coupled to schema/ACL? | Reflects **what LDAP returned** per schema, ACL, and projection | Follows business model; may be a narrow subset |
| Suitable for direct REST output? | Usually **no** | Yes, after applying authorization and data-protection policies |
| Reuse scope | Directory access layer | Service, API, UI, or data-exchange layers |

**Takeaway:** An adapter helps you read attributes and track changes, but it does not know which fields may be exposed to clients. A DTO is safer for transporting data, but only when the API enforces appropriate **access permissions and field restrictions**.

## 2. Is DirContextAdapter a "Special DTO"?

No. `DirContextAdapter` is an implementation of `DirContextOperations` and `AttributeModificationsAware`, providing convenience methods to manipulate LDAP attributes.

Typical methods:

| API | Responsibility |
| --- | --- |
| `getDn()` | Returns the DN relative to the context's base path |
| `getStringAttribute("cn")` | Gets a single string value |
| `getStringAttributes("telephoneNumber")` | Gets multiple string values |
| `getObjectAttribute("jpegPhoto")` | Gets an object/binary value if returned |
| `setAttributeValue("mail", value)` | Sets an intended value on the adapter |
| `setAttributeValues(...)` | Sets a multi-valued value set |
| `getModificationItems()` | Retrieves changes usable for LDAP Modify |
| `isUpdateMode()` | Indicates whether the adapter is in update-tracking mode |

When in **update mode** with a proper snapshot, the adapter can compute diffs between read values and application-modified values. That feature serves `LdapTemplate.modifyAttributes(ctx)`, **not JSON serialization**.

`DirContextAdapter` is also not a full `DirContext` object to be used arbitrarily as a live LDAP connection: Spring LDAP documentation notes that many methods outside the adapter's utility scope are not implemented for general use.

### 2.1. Do Directly Created Adapters Differ from Search-Returned Adapters?

Yes, in **business context**:

- `new DirContextAdapter(dn)` is typically used when **building a new entry** to pass to `bind` (adding an entry).
- An adapter from `lookupContext(dn)` is typically used when **reading an existing entry** and subsequently modifying/writing via `modifyAttributes`.
- In a `search(query, mapper)` flow, the adapter is an **intermediate data object for one result**; the mapper should convert it to a DTO if the caller only needs read data.

If the requirement is "display name and email," **do not build a new adapter** from a DTO after searching just to return a response. Simply map directly to the DTO inside the callback.

## 3. Adapter Mapping: An Adaptation Layer Between JNDI and LDAP Access

JNDI provides general types: `Attributes`, `Attribute`, `NamingEnumeration`, and `SearchResult`. They accurately model directory data but can be verbose when handling multiple values:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> phonesFromAttributes(Attributes attrs)
        throws NamingException {
    Attribute attr = attrs.get("telephoneNumber");
    if (attr == null) {
        return List.of();
    }
    List<String> phones = new ArrayList<>();
    NamingEnumeration<?> values = attr.getAll();
    try {
        while (values.hasMore()) {
            Object value = values.next();
            if (value instanceof String text) {
                phones.add(text);
            }
        }
    } finally {
        values.close();
    }
    return phones;
}
```

With `DirContextOperations`, the same multi-valued read requirement is much more concise:

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;

static List<String> phonesFromContext(DirContextOperations ctx) {
    String[] values = ctx.getStringAttributes("telephoneNumber");
    return values == null ? List.of() :
            List.copyOf(Arrays.asList(values));
}
```

That is the benefit of the **adapter**: hiding the verbosity of `Attributes`/`NamingEnumeration` while supporting DN handling and update state. Still, only the output of `phonesFromContext` is pure **Java data**; the adapter itself remains an LDAP-coupled abstraction.

### 3.1. The Adapter Only Sees Data the Server Actually Returned

If an LDAP search requests only `uid`, `cn`, and `mail`, the adapter cannot conjure `telephoneNumber` out of thin air. When data is missing from the result:

- The entry may lack that attribute.
- The attribute may not have been requested in the projection.
- An ACL may hide the value from the bind account.
- Certain operational attributes must be explicitly requested.

Therefore, **`null` when reading the adapter does not prove the attribute is absent on the server**. To conclude anything, inspect the query, schema, ACLs, and connection identity—not just the mapper.

## 4. DTO Mapping: Converting an LDAP Entry into a Java Data Contract

The DTO mapping layer answers **"given the entry data we are permitted to read, which fields does the application want to exchange and what are their rules?"** A DTO layer can:

- Rename `cn` to `displayName` to match business terminology.
- Pick `uid` as the public identifier instead of exposing DN structure.
- Convert multi-valued `telephoneNumber` into an unmodifiable `List<String>`.
- Enforce required fields and allow optional fields to be absent.
- Exclude `objectClass`, `userPassword`, binary photos, or administrative attributes from the payload.

**Mapping is not authentication or authorization.** A DTO only selects in-memory data; permission to read entries/attributes must be enforced by the application service and LDAP ACLs. A slim DTO does not prove the server transmitted less data: you must configure **attribute projection** on `LdapQuery` or `SearchControls`.

### 4.1. Using AttributesMapper When DN Is Not Needed

Spring LDAP's `AttributesMapper<T>` receives the `Attributes` of **a single entry**. It fits `PersonView` well because the example DTO needs neither the DN nor dirty tracking.

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

final class PersonAttributesMapper
        implements AttributesMapper<PersonView> {

    @Override
    public PersonView mapFromAttributes(Attributes attrs)
            throws NamingException {
        return new PersonView(
                required(attrs, "uid"),
                required(attrs, "cn"),
                optional(attrs, "mail"),
                allStrings(attrs, "telephoneNumber")
        );
    }

    private static String required(Attributes attrs, String name)
            throws NamingException {
        String value = optional(attrs, name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required LDAP field: " + name);
        }
        return value;
    }

    private static String optional(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        Object value = attr.get();
        return value instanceof String ? (String) value : null;
    }

    private static List<String> allStrings(
            Attributes attrs, String name) throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null) {
            return List.of();
        }
        List<String> result = new ArrayList<>();
        NamingEnumeration<?> values = attr.getAll();
        try {
            while (values.hasMore()) {
                Object item = values.next();
                if (item instanceof String text) {
                    result.add(text);
                }
            }
        } finally {
            values.close();
        }
        return List.copyOf(result);
    }
}
```

In this example:

1. `mapFromAttributes` receives one entry as an attribute collection.
2. `required()` protects the contract: the DTO must have a UID and name. If the server did not return them, the mapper fails rather than creating an object with an empty ID.
3. `optional()` allows `mail` to be missing; this policy is a **business choice**, not a schema conclusion.
4. `allStrings()` retrieves all returned string values, closes `NamingEnumeration`, and builds an independent, unmodifiable list.
5. There is no `getDn()` method because the input is only `Attributes`. That is an intentional boundary, not a limitation bug in the mapper.

**Note:** This example uses Java 17 for `record` and pattern matching `instanceof String text`. Older Java projects can use POJOs and standard casts. If the schema returns binary attributes, do not coerce values to `String`; pick an appropriate mapper.

### 4.2. Using ContextMapper When the DTO Needs Data from the Adapter

`ContextMapper<T>` receives the context object created by `DirObjectFactory` from an LDAP result. With the default factory, you can cast to `DirContextOperations` and read the DN:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

record PersonInternal(
        String relativeDn,
        String uid,
        String displayName
) {}

ContextMapper<PersonInternal> mapper = raw -> {
    DirContextOperations entry = (DirContextOperations) raw;
    return new PersonInternal(
            entry.getDn().toString(),
            entry.getStringAttribute("uid"),
            entry.getStringAttribute("cn")
    );
};
```

`PersonInternal` is an internal model where storing the DN has a genuine business reason (for example, operating on the discovered entry). You should not unnecessarily return `relativeDn` to browser/mobile clients. In real code, required fields should also be validated as in `PersonAttributesMapper`.

Per the Spring LDAP Javadoc, `DirContextAdapter.getDn()` returns a **DN relative to the base path**, not an absolute DN by default. If `ContextSource` is configured with base `dc=example,dc=org`, Lan's values are typically:

```text
Absolute DN in directory: uid=lan,ou=People,dc=example,dc=org
ContextSource.base:       dc=example,dc=org
entry.getDn():            uid=lan,ou=People
```

When passing this DN into `LdapTemplate.lookup()` or `modifyAttributes()`, keep consistent handling of names **relative** to `ContextSource.base`. Do not manually append DN suffixes without knowing which coordinate system a name is in.

### 4.3. AbstractContextMapper: Reducing Repetitive Casts

When multiple repositories need data from `DirContextOperations`, Spring LDAP provides `AbstractContextMapper<T>`. The base class implements `final mapFromContext(Object)`, casts `Object` to `DirContextOperations`, and delegates to a subclass hook:

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

final class PersonContextMapper
        extends AbstractContextMapper<PersonView> {

    @Override
    protected PersonView doMapFromContext(
            DirContextOperations entry) {
        String uid = require(entry, "uid");
        String name = require(entry, "cn");
        String email = entry.getStringAttribute("mail");
        String[] phones = entry.getStringAttributes("telephoneNumber");

        return new PersonView(
                uid,
                name,
                email,
                phones == null ? List.of()
                        : List.copyOf(Arrays.asList(phones))
        );
    }

    private static String require(
            DirContextOperations entry, String field) {
        String value = entry.getStringAttribute(field);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required LDAP field: " + field);
        }
        return value;
    }
}
```

This is the **Template Method** pattern at the mapper layer: Spring fixes dispatch and casting, while you implement `doMapFromContext()`. You cannot override `mapFromContext(Object)` because it is `final`.

A mapper class does not open connections, authenticate, auto-save updates, or paginate. It only transforms **one** entry context into **one** `PersonView`.

### 4.4. Beware of Custom DirObjectFactory Implementations

`AbstractContextMapper` assumes the incoming object is `DirContextOperations`, usually created by `DefaultDirObjectFactory`. If a project replaces `DirObjectFactory` to return a different object type, `mapFromContext(Object)` may throw `ClassCastException`.

When using a custom factory, check the actual received object type and consider using `ContextMapper<T>` directly with the type returned by the factory. Never resolve cast errors by catching exceptions and silently skipping entries; that hides a configuration or mapping-contract bug.

## 5. Same Read Requirement: Which Mapper Should You Choose?

| Situation | Usually appropriate choice |
| --- | --- |
| Need only `uid`, `cn`, `mail` | `AttributesMapper<PersonView>` |
| Need the real DN found via filter | `ContextMapper<PersonInternal>` or `AbstractContextMapper` |
| Want to reuse mapping rules across repositories | A stateless mapper class with dedicated unit tests |
| Entry is accessed to **edit** an attribute | `lookupContext()`/`DirContextOperations` and a dedicated write method |
| Stable LDAP domain model with many annotated fields | Consider LDAP ODM |
| Using the fluent query API | `LdapClient` with version-compatible mapping |

**Do not pick ContextMapper merely because it seems "more powerful."** If the DTO needs neither the DN nor adapter utilities, `AttributesMapper` can be simpler, clearer, and make fewer assumptions about the object factory.

## 6. Integrating Mappers with LdapTemplate.search and lookup

Suppose the application has configured `ContextSource` to a test directory server over TLS. Illustrative Spring Boot configuration:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

In real environments, inject credentials via a secret manager or protected environment variables; configure the JVM truststore properly to verify certificates and hostnames. Never copy real passwords into source code, logs, or documentation.

### 6.1. Search Returns DTOs, Never Exposing Adapters to Callers

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

final class PersonDirectoryRepository {
    private final LdapTemplate ldapTemplate;
    private final PersonContextMapper mapper = new PersonContextMapper();

    PersonDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<PersonView> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery request = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(request, mapper);
    }
}
```

Data path here:

```mermaid
sequenceDiagram
    participant Repo as Java Repository
    participant Template as LdapTemplate
    participant LDAP as LDAP Server
    participant Mapper as PersonContextMapper
    Repo->>Template: search(LdapQuery, mapper)
    Template->>LDAP: SearchRequest(base, scope, filter, attrs)
    LDAP-->>Template: Entry/attributes result
    Template->>Mapper: mapFromContext(Object)
    Mapper->>Mapper: doMapFromContext(DirContextOperations)
    Mapper-->>Template: PersonView
    Template-->>Repo: List<PersonView>
```

`findByUid` returns `List<PersonView>`, not `List<DirContextAdapter>`. That decouples the service layer from LDAP structure and attribute-mutating methods. Callers cannot receive a context and accidentally invoke setters on the entry.

**The entry set may contain 0, 1, or many elements.** If UID must be unique per business rules, the service must handle all three cases explicitly; do not default to taking the first element. Nor should "search returned no entry" be treated as proof that a user entered a wrong password.

### 6.2. Same Query, Switched to AttributesMapper

If DN is not needed, only the mapper changes:

```java
LdapQuery request = query()
        .base("ou=People")
        .attributes("uid", "cn", "mail", "telephoneNumber")
        .where("uid").is("lan");

List<PersonView> persons = ldapTemplate.search(
        request, new PersonAttributesMapper());
```

Both approaches produce the same DTO set given the same base, filter, scope, projection, data, and permissions. `AttributesMapper` usually makes fewer assumptions when DN is unnecessary; `ContextMapper` helps when you need the DN and adapter utilities.

### 6.3. Lookup When the Exact DN Is Already Known

When an entry's exact name is known, use `lookup` instead of a broad search:

```java
PersonView view = ldapTemplate.lookup(
        "uid=lan,ou=People",
        new String[] {"uid", "cn", "mail", "telephoneNumber"},
        new PersonContextMapper()
);
```

`"uid=lan,ou=People"` is a DN **relative to `ContextSource`'s base**. If the DN is constructed from dynamic input, use `LdapNameBuilder` to avoid escaping errors under RFC 4514.

This is still **DTO mapping**: `lookup` fetches the exact entry, while `PersonContextMapper` selects fields and converts them to Java. When you need the entry as an adapter for updating, `lookupContext(dn)` serves that separate purpose.

### 6.4. Attribute Projection Must Match DTO Needs

An easily overlooked bug:

```java
LdapQuery q = query()
        .base("ou=People")
        .attributes("uid", "cn") // Omitted mail and telephoneNumber.
        .where("uid").is("lan");

List<PersonView> views = ldapTemplate.search(
        q, new PersonContextMapper());
```

The mapper still runs, but `email` will be `null` and `phoneNumbers` empty. You cannot conclude from this that the server entry lacks email or phone numbers—only that **the query result used here did not include those attributes**.

Conversely, if a UI screen only needs UID and name, do not reuse a broad mapper that pulls email and phone numbers. Create a narrower DTO like `PersonListItem(uid, displayName)` with projection `uid, cn` to minimize transferred data.

**Do not fetch every attribute and drop fields in the mapper as a network optimization.** Mapping to a smaller DTO only reduces what downstream layers see; to shrink the server payload, restrict attributes in the `SearchRequest`.

## 7. DTOs Have No Dirty Tracking and Do Not Auto-Write Back to LDAP

The most crucial distinction for the write path: `PersonView` **holds no snapshot capable of generating LDAP Modify operations**. Creating a new `PersonView` with a different email only changes a Java object.

```java
PersonView original = ldapTemplate.lookup(
        "uid=lan,ou=People",
        new String[] {"uid", "cn", "mail", "telephoneNumber"},
        new PersonContextMapper()
);

PersonView edited = new PersonView(
        original.uid(),
        original.displayName(),
        "new@example.org",
        original.phoneNumbers()
);

// edited is Java data. LDAP server has NOT received a Modify command.
```

To modify the real entry, the write layer needs **authorization**, the exact DN, specific change intent, and an LDAP call:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

final class PersonDirectoryUpdater {
    private final LdapTemplate writerLdapTemplate;

    PersonDirectoryUpdater(LdapTemplate writerLdapTemplate) {
        this.writerLdapTemplate = writerLdapTemplate;
    }

    void changeMail(Name relativeDn, String newMail) {
        if (newMail == null || newMail.isBlank()) {
            throw new IllegalArgumentException("mail is required");
        }

        DirContextOperations ctx =
                writerLdapTemplate.lookupContext(relativeDn);
        ctx.setAttributeValue("mail", newMail);
        writerLdapTemplate.modifyAttributes(ctx);
    }
}
```

In this write example, `lookupContext` supplies an adapter for an **existing entry**; the setter computes changes against the snapshot, and `modifyAttributes` sends the operation to the server. `PersonView` is strictly read data and does not participate in dirty tracking.

### 7.1. Do Not "Map Every DTO Field into Context" When Updating One Field

A PATCH request changing only email should never do:

```java
// AVOID: missing DTO fields may become null and be edited/deleted.
ctx.setAttributeValue("cn", dto.displayName());
ctx.setAttributeValue("mail", dto.email());
ctx.setAttributeValues(
        "telephoneNumber",
        dto.phoneNumbers().toArray(String[]::new));
```

If the DTO lacks some attributes or the client sent only partial data, "rewriting everything" can wipe unrelated values. For patches, distinguish **absent field**, **field with new value**, and **explicit deletion request**; modify only permitted and requested attributes.

### 7.2. The Adapter Is Not Optimistic Locking

`DirContextAdapter` tracks diffs to avoid sending unchanged attributes, but it does not reject concurrent updates when two clients edit the **same** field from two stale snapshots. If business logic must prevent *lost updates*, implement concurrency controls supported by the directory server (such as assertion controls or an appropriate conditional update mechanism).

When a connection drops after sending Modify, do not assume the operation did not execute. You may need to re-read state and reconcile before retrying.

## 8. Multi-Valued, Binary Attributes, and Data Boundaries to Watch

Choosing an adapter or DTO mapper changes how code is written, not LDAP's underlying nature:

| LDAP data | Mapping risk | How to handle |
| --- | --- | --- |
| Missing `mail` | Throwing unnecessary errors or accidentally creating empty emails | Define whether field is optional or required |
| Multi-valued `telephoneNumber` | Reading only first element, losing remaining numbers | Use `getStringAttributes()` or iterate all `Attribute.getAll()` |
| Group `member` | Treating a single DN as all members | Model a set of DNs and check server limits |
| `jpegPhoto` | Casting binary to `String`, or returning oversized payloads | Use `getObjectAttribute()` and read only when needed |
| Operational attributes | Absent from default responses | Request explicitly if server supports and ACL permits |
| Relative DN | Wrong base concatenation, duplicate suffixes | Clarify base path; use `Name`/`LdapNameBuilder` |
| Attribute hidden by ACL | Misinterpreting as server not storing the field | Separate visibility from data existence |

### 8.1. When a DTO Must Hold Group Member DNs

`groupOfNames` groups typically have `member` as a **multi-valued DN attribute**:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

An internal DTO can use `List<String> memberDns` or `List<Name>` depending on requirements. If returning lists to a public API, consider converting DNs into identifiers that do not expose DIT structure. For **adding/removing members**, `DirContextAdapter` offers `addAttributeValue`/`removeAttributeValue` and can use `Name` to compare DNs by naming semantics; yet that is a separate write path, not something triggered automatically by mutating a collection on a DTO.

### 8.2. Do Not Put Sensitive Attributes into Public DTOs

Even when LDAP ACLs let a service account view extensive data, the API may only be permitted to expose `cn` and `mail`. Designing a public DTO with `userPassword`, `employeeNumber`, photo data, or privileged group names is improper without explicit requirements and authorization.

**Data minimization principle:** Push filtering criteria to the LDAP server, request only required attributes in the `SearchRequest`, and map into a narrow DTO. Avoid "reading everything into the adapter and trimming at serialization"; post-read trimming does not reduce network traffic.

## 9. Lifecycle, Thread Safety, and Resource Management

### 9.1. Do Not Keep an Adapter Long-Term as a DTO

Do not write a repository that returns it directly:

```java
// AVOID for a simple read business API:
DirContextOperations findPersonContext(String uid) {
    // Fetch adapter from LDAP and let controller/serializer use it freely.
    return ...; // Pseudocode: do not expose LDAP abstraction.
}
```

Returning `DirContextOperations` to the controller leaks LDAP structure to callers, invites misuse of setters, and complicates preventing accidental serialization of restricted attributes. It is also a **stateful object**; do not retain it as a shared profile cache across requests.

Instead, the repository should return `PersonView` or an internal model with a clear contract. The mapper constructs **independent Java objects** inside the callback. `LdapTemplate` handles access infrastructure, and the service decides how to return data.

### 9.2. Mappers Should Hold No Mutable State

A clean `PersonContextMapper` takes one entry, builds one DTO, and returns it. Avoid storing a `List<PersonView> result` in a mutable mapper field and accumulating across calls: that mixes data across requests and breaks when multiple threads share the bean.

Returned DTOs should also hold independent collections like `List.copyOf(...)` rather than handing callers mutable arrays/collections from the callback. For binary data, consider defensive array copies if true immutability is required.

### 9.3. Do Not Issue a New LDAP Search per Entry Inside a Mapper

The code below illustrates an **N+1 queries** hazard:

```java
// AVOID inside doMapFromContext() for each user:
String uid = entry.getStringAttribute("uid");
List<String> groups = groupRepository.searchGroupsByUid(uid);
```

If directory results contain 500 people, the mapper could execute 500 extra group searches beyond the main query. Nested network calls also interfere with timeouts and pooling. If a DTO needs group info, design the query or supplementary fetch at the service layer with proper limits and loading strategies.

### 9.4. Mappers Do Not Replace Timeouts and Pooling

`ContextSource` manages identity and connection settings; `LdapTemplate`/`LdapClient` executes operations; the mapper only transforms results. For performance, examine **base/scope/filter/index**, projections, paging, time/size limits, connect/read timeouts, and TLS-compatible pooling. Never assume one mapper type is universally faster when query and connection factors differ.

## 10. Common Pitfalls and Diagnostics

| Symptom | Root cause distinction | Resolution |
| --- | --- | --- |
| `ClassCastException` in `ContextMapper` | Factory returns object incompatible with `DirContextOperations` | Check `DefaultDirObjectFactory`/custom factory; pick compatible mapper |
| DTO has `email=null` even though LDAP has email | Missing from projection or ACL forbids reading | Compare query, schema, ACLs, and bind identity |
| DTO shows only one phone number | Used single-value getter on multi-valued field | Switch to getter/mapper reading all values |
| `getDn()` lacks domain suffix | Returns DN relative to base path | Follow consistent DN and `ContextSource` conventions |
| Modified email on DTO, LDAP unchanged | DTO does not send Modify automatically | Use dedicated write service and `modifyAttributes` |
| Sensitive data still fetched despite slim DTO | Query still requests all attributes | Set attribute projection on LDAP search |
| Mapper fails on required field | Entry missing data, hidden by ACL, or wrong projection | Classify as mapping error; do not pretend "entry not found" |
| Empty result treated as mapper failure | Search succeeded with zero matching entries | Handle 0/1/many entries in service |
| Group reads make queries very slow | N+1 queries or huge attributes, unbounded filters | Separate orchestration and constrain queries |
| TLS error returned as empty list | Exception swallowed | Keep connection errors distinct from not-found |

**Avoid**:

```java
try {
    return repository.findByUid(uid);
} catch (Exception ignored) {
    return List.of();  // Wrong: makes schema, ACL, or TLS errors look like "not found".
}
```

A **successful** search returning 0 entries validly returns an empty list; if search/mapping fails, let the service layer handle a distinct error state. When logging, record operation type and error category per policy; never log passwords or full `Attributes` sets.

## 11. Unit Test: Same Entry, Two Mappers

DTO mapping can be tested **without an LDAP server**. Using `BasicAttributes`, unit tests simulate returned attributes; using `DirContextAdapter(attrs, dn)`, they test the adapter and `ContextMapper`.

Example placing `PersonView`, `PersonAttributesMapper`, and `PersonContextMapper` in the same package as the test class:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.DirContextOperations;

class MappingLayersTest {
    private static BasicAttributes fixture() {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");
        attrs.put("mail", "lan@example.org");

        BasicAttribute phones = new BasicAttribute("telephoneNumber");
        phones.add("+84 28 5555 0101");
        phones.add("+84 28 5555 0199");
        attrs.put(phones);
        return attrs;
    }

    @Test
    void bothMapperTypesProduceEquivalentBusinessData()
            throws Exception {
        BasicAttributes attrs = fixture();
        DirContextAdapter adapter = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));

        PersonView fromAttributes =
                new PersonAttributesMapper().mapFromAttributes(attrs);
        PersonView fromContext =
                new PersonContextMapper().mapFromContext(adapter);

        assertEquals(fromAttributes.uid(), fromContext.uid());
        assertEquals(fromAttributes.displayName(),
                fromContext.displayName());
        assertEquals(fromAttributes.email(), fromContext.email());
        assertEquals(Set.copyOf(fromAttributes.phoneNumbers()),
                Set.copyOf(fromContext.phoneNumbers()));
    }

    @Test
    void contextProvidesDnEvenIfPublicDtoDoesNot() throws Exception {
        DirContextAdapter adapter = new DirContextAdapter(
                fixture(), new LdapName("uid=lan,ou=People"));
        ContextMapper<String> dnMapper =
                raw -> ((DirContextOperations) raw).getDn().toString();

        assertEquals("uid=lan,ou=People",
                dnMapper.mapFromContext(adapter));
        PersonView dto =
                new PersonContextMapper().mapFromContext(adapter);
        assertEquals("lan", dto.uid());
        // PersonView intentionally has no DN field.
    }

    @Test
    void missingOptionalAttributesHaveExplicitDefaults()
            throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");
        DirContextAdapter adapter = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));

        PersonView dto =
                new PersonContextMapper().mapFromContext(adapter);

        assertNull(dto.email());
        assertTrue(dto.phoneNumbers().isEmpty());
    }

    @Test
    void missingRequiredUidIsNotSilentlyAccepted()
            throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("cn", "Lan Nguyen");
        DirContextAdapter adapter = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));

        assertThrows(IllegalStateException.class,
                () -> new PersonContextMapper()
                        .mapFromContext(adapter));
    }

    @Test
    void customFactoryResultMustBeCompatibleWithAbstractMapper() {
        assertThrows(ClassCastException.class,
                () -> new PersonContextMapper()
                        .mapFromContext(new Object()));
    }
}
```

**Notable test detail:** Phone numbers are compared as a `Set`, because multi-valued LDAP attribute sets usually have no guaranteed order. Ordered list comparisons can fail spuriously even when the dataset is correct.

The test also demonstrates that **having the DN in the adapter does not require exposing the DN in the DTO**. Field selection is a data-contract decision. If an internal DTO needs the DN, define a separate type such as `PersonInternal` so the public API model stays decoupled from LDAP identifiers.

### 11.1. What Cannot Be Proven by Unit Tests?

The tests above **do not verify**:

- Whether the LDAP server is running or its TLS certificate is valid.
- Whether the account has read permission for `mail` or `telephoneNumber`.
- Whether `LdapTemplate`'s filter, scope, base DN, and attribute projection are correct.
- Product-specific schemas, matching rules, and constraints.
- Whether phone lists are truncated by server size/range limits.
- Operational exceptions caused by referrals, size limits, timeouts, or dead connections.

These factors must be verified via **integration tests** against a suitable directory server, not just mocks or manually constructed adapters.

## 12. Integration Testing Matrix

Prepare a test LDAP server, LDIF fixtures, and a read-only service account. Each test should record base DN, scope, filter, requested attribute list, and the LDAP identity used.

| Case ID | Scenario | Expected outcome to verify |
| --- | --- | --- |
| **MAP-01** | Query finding `uid=lan` | DTO has accurate name and email |
| **MAP-02** | Same query with `AttributesMapper` and `ContextMapper` | Equivalent business data |
| **MAP-03** | ContextMapper needing `getDn()` | DN interpreted correctly relative to base path |
| **MAP-04** | Entry missing `mail` | Optional field represented properly |
| **MAP-05** | Entry with two `telephoneNumber` values | DTO contains both readable values |
| **MAP-06** | Query requesting only `uid, cn` | Do not infer `mail` is absent just because mapper sees null |
| **MAP-07** | Account lacks permission to read an attribute | Value not leaked; mapping contract handled cleanly |
| **MAP-08** | Custom `DirObjectFactory` returns different type | Detects `AbstractContextMapper` incompatibility |
| **MAP-09** | Search matches no entries | Service handles empty result validly |
| **MAP-10** | Multiple entries share UID in different branches | Service does not silently pick first element |
| **MAP-11** | Search hits size/time limit | Do not treat incomplete results as complete data |
| **MAP-12** | TLS handshake fails | Reports connection error; does not downgrade TLS |
| **MAP-13** | LDAP server unavailable | Does not turn infrastructure errors into "not found" |
| **MAP-14** | Read feature uses account without write permission | LDAP ACL genuinely blocks entry edits |
| **MAP-15** | Public DTO uses only two fields | Query does not request sensitive/unrelated attributes |
| **MAP-16** | Large multi-valued group data | Checks server-specific limits/range retrieval if applicable |

### Verifying with ldapsearch

On a test directory with a valid certificate and a read-only account:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn mail telephoneNumber
```

Compare the returned attributes and value counts with the `PersonView` produced by the application. `-W` prompts for the password instead of putting secrets on the command line. Never include real credentials in reports or print unnecessary sensitive personal data.

**Scope of conclusions:** If `ldapsearch` sees email while the repository DTO does not, check whether **the exact same identity, server, base, filter, and projection** were used. Do not blame the mapper when two checks actually ran under different permission contexts.

## 13. Read-Side DTO Mapping vs. Write-Side Assemblers and ODM

A mapper like `PersonContextMapper` implements only the **read side**:

```text
LDAP entry -> DirContextAdapter -> PersonView
```

If the application needs a **write side** from a domain object down to a context, you can organize a dedicated assembler or update service:

```text
Validated command
  -> application authorization
  -> lookupContext(existing DN)
  -> set only intended LDAP attributes
  -> LdapTemplate.modifyAttributes(context)
```

Spring LDAP offers the `ContextAssembler` abstraction with `mapToContext(Object obj, Object ctx)` in addition to `mapFromContext`. However, **having `mapToContext` does not mean data has been written**. Issuing `bind` to create an entry or `modifyAttributes` to edit an entry still belongs to the directory access path.

**LDAP ODM** can use metadata/annotations to represent entries as higher-level domain objects. It fits well when an application has a stable LDAP model, but should not be confused with public API DTOs: ODM objects may contain internal fields or metadata that must not be exposed externally.

When using `LdapClient` (the fluent API), query/write syntax changes and you use version-compatible mappers or projections. **The separation of responsibilities stays the same**: LDAP connection and operations, entry representation, conversion into a business model, and finally authorization for returning data or performing updates.

## 14. Comprehensive Exercise: Designing a Repository Without Leaking Adapters

**Context:** A Spring LDAP application uses base `dc=example,dc=org` and branch `ou=People`. Users browse the directory but must not see internal DN structures or read unrelated attributes. A separate admin feature can update emails when authorized.

### Requirements

1. Create an `inetOrgPerson` fixture with `uid`, `cn`, `mail`, and two `telephoneNumber` values.
2. Design `PersonView` containing only UID, display name, email, and phone list, **without DN**.
3. Write `PersonAttributesMapper` mapping `Attributes` to the DTO; handle missing `mail` and multiple phone numbers.
4. Write `PersonContextMapper extends AbstractContextMapper<PersonView>` following the same DTO contract with no mutable state.
5. Use `LdapTemplate.search(LdapQuery, mapper)` with builder-escaped filter values, accurate base/scope, and explicit attribute projection.
6. Try `LdapTemplate.lookup(dn, attributes, mapper)` when an entry's DN is known, and compare results with search.
7. Write unit tests for both mappers using `BasicAttributes` and `DirContextAdapter`; verify missing fields, multi-valued fields, and `getDn()`.
8. Prove that `PersonView` has no dirty tracking and constructing a new DTO **does not update LDAP**.
9. Write a separate `PersonDirectoryUpdater` using `lookupContext` and `modifyAttributes` to update **only email**, with permission checks.
10. Integration test against a test server with certificate-verified LDAPS and appropriately scoped read-only/write service accounts.
11. Verify that the public API returns no DNs, passwords, or unapproved attributes, and that queries do not request them either.
12. Document the differences between mapper errors, permission errors, empty results, network timeouts, and certificate errors.

### Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| **Proper layering** | Read repository returns `PersonView`, never exposing `DirContextOperations` to controllers |
| **Accurate mapping** | Equivalent business data via `AttributesMapper` and `ContextMapper` |
| **Clear DNs** | Distinguishes the adapter's relative DN from the server's absolute DN |
| **Multi-valued** | Reads all phone numbers without relying on order |
| **Projection** | Requests only attributes actually used by the DTO |
| **Separated writes** | Mutating DTO triggers no LDAP Modify; updates use dedicated service and permissions |
| **Security** | ACLs, TLS, authorization, and no secret logging |
| **Testing** | Includes mapper unit tests and real LDAP integration tests |

### Self-Check Questions

**1. Is `DirContextAdapter` a REST API DTO?**

No. It is an abstraction representing an LDAP context/entry with DN, attributes, and modification tracking. DTOs should be designed separately according to the public data contract.

**2. How do `AttributesMapper` and `ContextMapper` differ in their inputs?**

`AttributesMapper` receives `Attributes`, whereas `ContextMapper` receives the object from `DirObjectFactory`—with Spring LDAP defaults, typically a `DirContextAdapter` implementing `DirContextOperations`.

**3. Why is `ContextMapper` useful when you need the DN?**

Because `DirContextOperations.getDn()` supplies the entry's DN relative to the context base. The DN is not a universal attribute inside `Attributes`.

**4. Does `AbstractContextMapper` map a DTO back to LDAP?**

No. It helps implement the read side `mapFromContext()`. Writing requires an assembler/service and appropriate `bind` or `modifyAttributes` operations.

**5. Why doesn't a two-field DTO prove the query saves network bandwidth?**

Because LDAP may have returned many attributes before the mapper discarded them. Only a `SearchRequest` with an explicit projection limits what the server sends back.

**6. Is `getStringAttribute("telephoneNumber")` enough to build a list of all phone numbers?**

No. LDAP attributes can be multi-valued. Use `getStringAttributes()` or iterate all values from `Attributes`.

**7. If the mapper receives `mail=null`, does the entry definitely lack an email?**

No. The field might not have been requested, may be hidden by ACLs, or may genuinely be absent. Check the query, identity, and schema.

**8. Why can `AbstractContextMapper` throw `ClassCastException` after replacing `DirObjectFactory`?**

Because the base class casts the received object to `DirContextOperations`. A custom factory might return an incompatible type.

**9. Does updating the `email` field in a `record PersonView` change data on the LDAP server?**

No. A record is a Java value; you must run a write operation through an authorized repository to update LDAP.

**10. Should a mapper perform a new group search for each person inside `doMapFromContext()`?**

No, because that can cause N+1 queries, heavy server load, and hard-to-handle errors. The service should orchestrate fetching additional data with an appropriate query plan.

## Summary

**Distinguishing adapter mapping from DTO mapping** means separating two layers of SPRING_LDAP:

```text
LDAP server / JNDI
    -> DirContextAdapter / DirContextOperations
       (DN, attributes, manipulation utilities, and dirty tracking)
    -> ContextMapper / AttributesMapper / AbstractContextMapper
    -> Java DTO per business contract
       (minimal required fields, independent data, does not auto-write to LDAP)
```

Choose `AttributesMapper` when you only need attributes; choose `ContextMapper` or `AbstractContextMapper` when you need the DN or adapter utilities. When modifying entries, use a separate write path and the `modifyAttributes` API—do not treat DTO mapping as a persistence mechanism.

To keep the system secure and data-accurate, always account for **base DN, schema, filter escaping, attribute projections, ACLs, TLS, timeouts, pooling, multi-valued data, and error handling**. Test mappers with Java fixtures, then verify those assumptions against a properly authorized directory server.

### References

- **Spring LDAP Reference — Simplifying Attribute Access and Manipulation with DirContextAdapter**: https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html.
- **Spring LDAP Javadoc — DirContextAdapter**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html.
- **Spring LDAP Javadoc — DirContextOperations**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html.
- **Spring LDAP Javadoc — AttributesMapper**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html.
- **Spring LDAP Javadoc — ContextMapper**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextMapper.html.
- **Spring LDAP Javadoc — AbstractContextMapper**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextMapper.html.
- **Spring LDAP Javadoc — ContextAssembler**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextAssembler.html.
- **Spring LDAP Javadoc — LdapTemplate**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html.
- **Java SE JNDI**: `javax.naming.directory.Attributes`, `Attribute`, `BasicAttributes`, `NamingEnumeration`.
- **RFC 4511 / 4512**: LDAP protocol, Directory Information Models, schema, and attributes.
- **RFC 4514 / 4515**: DN/RDN representation and LDAP search filters.
