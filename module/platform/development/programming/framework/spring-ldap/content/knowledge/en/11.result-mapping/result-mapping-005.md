# AbstractContextMapper and the Template Method Pattern

## Lesson Objectives

In **SPRING_LDAP**, an `LdapTemplate.search(...)` query can return dozens of LDAP entries, yet the Java application typically only needs a list of DTOs such as `PersonSummary`. The challenge is not simply grabbing `cn` or `mail`: the DTO may also require the **DN**, **multivalued** attributes, missing-field policies, and consistent mapping rules between `search` and `lookup`.

**`AbstractContextMapper<T>`** in Spring LDAP is a base class for writing mappers from an LDAP context to a Java object. It demonstrates a concrete application of the **Template Method** design pattern: the superclass fixes the common part, while the subclass defines the custom data transformation step.

This lesson belongs to the **Result Mapping** chapter. Building on DNs, schemas, filters, and `LdapTemplate` queries, you will implement a reusable mapper, understand the role of `ContextSource`, and avoid pitfalls involving read permissions, TLS, missing values, multivalued fields, and context lifecycles. These principles are also useful when choosing `LdapClient` or LDAP ODM.

After this lesson, you will be able to:

1. Compare `AttributesMapper<T>`, `ContextMapper<T>`, and `AbstractContextMapper<T>`.
2. Explain the exact roles of `final mapFromContext(Object)` and `protected doMapFromContext(DirContextOperations)` in the Template Method pattern.
3. Map DNs, string attributes, optional attributes, and multivalued attributes using `DirContextOperations`.
4. Reuse the same mapper for both `LdapTemplate.search` and `LdapTemplate.lookup`.
5. Identify when a mapper can fail due to a custom `DirObjectFactory` or data violating schemas/ACLs.
6. Write unit tests with `DirContextAdapter` and integration tests against a test LDAP server.

## 1. The Problem: From an LDAP Entry to an Application DTO

Suppose a test directory server has the tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   └── uid=mai
└── ou=Groups
    └── cn=Developers
```

A user entry has the data:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 28 5555 0199
```

This is illustrative data. Attribute names and values must be verified against the schema, limits, and permission policies of the directory server in use.

The application needs to return a DTO:

```java
import java.util.List;

record PersonSummary(
        String relativeDn,
        String uid,
        String displayName,
        String email,
        List<String> phoneNumbers
) {}
```

We want:

- `relativeDn` to store the DN **relative to the `ContextSource` base**, so the entry can be referenced when needed.
- `uid` and `displayName` to be **required by the DTO contract**; if they cannot be read, the mapper must report that the data does not meet requirements.
- `email` may be absent: the DTO uses `null` or an optional type depending on the API contract.
- `phoneNumbers` must store **all readable phone numbers**, not just the first value.
- The mapper must not open LDAP connections on its own or hold onto the context after the operation completes.

Separating responsibilities by layer:

| Layer | Responsibility |
| --- | --- |
| `ContextSource` | Provides LDAP contexts per URL, base DN, identity, and configuration |
| `LdapTemplate` | Executes `search`/`lookup`, coordinates results and resources |
| Query/filter | Specifies base DN, scope, matching entries, and attributes to return |
| `AbstractContextMapper` | Converts **one entry context** into **one DTO** |
| Business service | Defines required fields, 0/1/many results, permissions, and error responses |

**A mapper does not replace an LDAP filter.** If a search returns 10,000 entries and the mapper selects only two attributes, excess data may still travel across the network. To reduce payload, set `attributes(...)` directly on the search request.

## 2. Why Are There Multiple Mapper Types in Spring LDAP?

Spring LDAP supports different ways to transform results:

| Mapping Approach | Input | Best When |
| --- | --- | --- |
| `AttributesMapper<T>` | `javax.naming.directory.Attributes` | Only returned attributes are needed; DN/context is not needed |
| `ContextMapper<T>` | `Object` from the context's object factory | DN and `DirContextOperations` utilities are needed |
| `AbstractContextMapper<T>` | Superclass receives `Object`, subclass receives `DirContextOperations` | You want reusable context mappers without repeating casts in each mapper |
| LDAP ODM | Entries mapped to classes via metadata/annotations | You have a stable domain model and want Spring to manage high-level mapping |

In typical Spring LDAP configurations, `DefaultDirObjectFactory` turns `search`/`lookup` results into `DirContextAdapter`, an implementation of `DirContextOperations`. Therefore a context-based mapper can call:

```java
ctx.getDn();
ctx.getStringAttribute("cn");
ctx.getStringAttributes("telephoneNumber");
ctx.getObjectAttribute("jpegPhoto");
```

The `getObjectAttribute("jpegPhoto")` call merely illustrates the API for potentially binary data; never cast it blindly to `String` or log sensitive contents.

### 2.1. Simplest Option: AttributesMapper

When the DTO only needs name and email, you can map directly from `Attributes`:

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<String> mapper = attrs -> {
    Attribute cn = attrs.get("cn");
    return cn == null ? null : (String) cn.get();
};
```

This example is intentionally brief. In production code, check `cn.size()`, data types, and missing-field handling. More importantly, `AttributesMapper` only receives the attribute set and has no convenient API to retrieve the entry's DN from a universal attribute.

### 2.2. ContextMapper: Casting Manually from Object

If you need the DN, you can use `ContextMapper`:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> mapper = raw -> {
    DirContextOperations ctx = (DirContextOperations) raw;
    return ctx.getDn().toString();
};
```

This works when `raw` is indeed a `DirContextOperations`. Across many mappers, repeating the cast is both verbose and prone to inconsistency.

**`AbstractContextMapper<T>` eliminates this repetition.** The base class performs the cast once in a fixed method, allowing subclasses to focus on application data.

## 3. The Template Method Pattern in AbstractContextMapper

According to the Spring LDAP Javadoc, the class:

```java
org.springframework.ldap.core.support.AbstractContextMapper<T>
```

is an abstract class implementing `ContextMapper<T>`. It has two key points:

| Method | Characteristic | Implemented By |
| --- | --- | --- |
| `final T mapFromContext(Object ctx)` | Fixed in the superclass; accepts context as `Object`, casts to `DirContextOperations` | `AbstractContextMapper` |
| `protected abstract T doMapFromContext(DirContextOperations ctx)` | Transformation step from the typed context to the DTO | Application-written subclass |

**Conceptually**, its structure resembles the following code (illustrative, **not** a copy of Spring's source):

```java
abstract class ExampleAbstractMapper<T> {
    public final T mapFromContext(Object ctx) {
        return doMapFromContext((DirContextOperations) ctx);
    }

    protected abstract T doMapFromContext(DirContextOperations ctx);
}
```

```mermaid
flowchart TD
    A["LdapTemplate receives entry from LDAP"] --> B["ContextMapper.mapFromContext(Object)"]
    B --> C["AbstractContextMapper: final mapFromContext"]
    C --> D["Cast to DirContextOperations"]
    D --> E["Subclass: doMapFromContext(ctx)"]
    E --> F["Java DTO"]
```

This is the **Template Method** idea:

1. The superclass defines the **algorithm skeleton** and which part cannot be altered.
2. The subclass supplies **one specialized step** to build the DTO.
3. External callers interact with the common `ContextMapper<T>` contract without needing to know the concrete mapper.

The **fixed** part in `AbstractContextMapper` is quite small: primarily **casting the object and invoking the hook**. Do not mistakenly believe this class handles connections, paging, TLS, schemas, or caching. Those belong to `LdapTemplate`, `ContextSource`, the server, and application design.

### 3.1. Two Uses of "Template" Are Not Synonymous

We are using two different reuse mechanisms:

- **`LdapTemplate`:** *template/callback* for LDAP operations; coordinates contexts, iterates and closes resources, and translates exceptions during execution.
- **`AbstractContextMapper`:** class-level *Template Method*; `mapFromContext()` fixes the invocation path and subclasses override `doMapFromContext()`.

The two mechanisms work together but do not perform the same job. `AbstractContextMapper` is **not a miniature `LdapTemplate`**, and `doMapFromContext()` is not a hook to alter filters or connection configuration.

### 3.2. Important Limitation: Custom DirObjectFactory

Per the official Javadoc, `AbstractContextMapper.mapFromContext(Object)` casts the object to `DirContextOperations`. When using Spring LDAP's `DefaultDirObjectFactory`, this assumption is normally satisfied via `DirContextAdapter`.

If a project configures a **custom `DirObjectFactory`** and the factory returns an object **not implementing `DirContextOperations`**, the cast throws a **`ClassCastException`**. That is a limitation of the abstract class, not an indication that the LDAP server returned a bad filter result.

If a custom factory is needed, inspect the actual object produced and consider writing a `ContextMapper<T>` tailored to that type or revising the factory design. Never catch `ClassCastException` and silently skip entries.

## 4. Implementing PersonSummaryMapper with AbstractContextMapper

A reusable mapper can be written as follows. The example uses Java 17 `record`s, which suit many modern Spring Boot applications; older Java projects can replace records with POJOs.

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

record PersonSummary(
        String relativeDn,
        String uid,
        String displayName,
        String email,
        List<String> phoneNumbers
) {}

final class PersonSummaryMapper
        extends AbstractContextMapper<PersonSummary> {

    @Override
    protected PersonSummary doMapFromContext(DirContextOperations ctx) {
        String uid = requiredText(ctx, "uid");
        String displayName = requiredText(ctx, "cn");

        // Email may be absent or unreadable by the bind account.
        String email = ctx.getStringAttribute("mail");

        // telephoneNumber may have multiple values.
        String[] phones = ctx.getStringAttributes("telephoneNumber");
        List<String> phoneNumbers = phones == null
                ? List.of()
                : List.copyOf(Arrays.asList(phones));

        return new PersonSummary(
                ctx.getDn().toString(),
                uid,
                displayName,
                email,
                phoneNumbers
        );
    }

    private static String requiredText(
            DirContextOperations ctx, String attribute) {
        String value = ctx.getStringAttribute(attribute);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Required LDAP attribute missing: " + attribute);
        }
        return value;
    }
}
```

Step-by-step analysis:

1. `extends AbstractContextMapper<PersonSummary>` sets the result type `T` to `PersonSummary`.
2. The subclass **overrides only** `protected doMapFromContext(DirContextOperations ctx)`. It neither needs to nor can override `final mapFromContext(Object)`.
3. `requiredText()` establishes an explicit policy for fields the application requires. If the server does not return them, the mapper **does not silently produce an incomplete DTO**.
4. `getStringAttribute("mail")` retrieves a string value matching the expected mapping. For multivalued attributes, never arbitrarily treat a single value as representing the entire set.
5. `getStringAttributes("telephoneNumber")` retrieves all string values of the attribute. If the attribute is not returned, the example converts `null` into an empty list.
6. `List.copyOf(...)` creates an unmodifiable list for the DTO, avoiding retaining an array that other code could mutate.
7. `ctx.getDn()` retrieves the **DN relative to the `ContextSource` base path** per Spring LDAP's contract. Never assume it is the full DN across the entire directory.

**Limitations of the example:** If `telephoneNumber` contains non-string data or is hidden by ACLs, handle the schema and application policy properly. Not seeing `mail` does not let you conclude the entry has no email; the request might not have asked for it, or the account may lack read permission.

### 4.1. The DTO Shape Can Vary by Requirement

The example uses `String relativeDn` for convenience. If a downstream service needs to perform further LDAP operations on the same entry, using `javax.naming.Name` in an internal model avoids repeated string conversions. Still, document clearly **which base the DN is relative to** and prevent callers from appending suffixes manually.

For public APIs, there is often no need to expose the full DN or even the relative DN. You can keep the DN in an internal model and return only `uid` or an appropriate product identifier in the response, avoiding unnecessary exposure of organizational structure.

### 4.2. Why Keep the Mapper Essentially Stateless?

A `PersonSummaryMapper` does not hold an `LdapContext`, does not use a list field to accumulate results, and does not store `DirContextOperations` inside the DTO. Each invocation simply does:

```text
One input DirContextOperations
    → read permitted attributes/DN
    → construct an independent PersonSummary
    → return result
```

This lets you reuse **a single mapper instance** across many search calls without mixing results from one request into another. When you need to count entries, detect duplicates, or normalize lists, handle that in the **service** after the search rather than keeping counters or previous DTOs inside the mapper.

## 5. Using the Same Mapper with LdapTemplate.search

Suppose Spring Boot is configured with Spring LDAP using a service account granted read permissions:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

This is an illustrative configuration; a test LDAP server needs an appropriate certificate and the JVM must trust the server. Never put real passwords in `application.properties` or logs. A service account should not have write permissions if it only serves searches.

A repository can receive `LdapTemplate` and the mapper via dependency injection, or hold a stateless mapper created on the class:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

final class PersonDirectoryRepository {
    private final LdapTemplate ldapTemplate;
    private final PersonSummaryMapper mapper = new PersonSummaryMapper();

    PersonDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery request = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes(
                        "uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(request, mapper);
    }
}
```

**Execution flow:**

```mermaid
sequenceDiagram
    participant Repo as PersonDirectoryRepository
    participant Template as LdapTemplate
    participant LDAP as LDAP Server
    participant Mapper as PersonSummaryMapper
    Repo->>Template: search(LdapQuery, mapper)
    Template->>LDAP: SearchRequest (base/scope/filter/attributes)
    LDAP-->>Template: SearchResult entry
    Template->>Mapper: mapFromContext(Object)
    Mapper->>Mapper: doMapFromContext(DirContextOperations)
    Mapper-->>Template: PersonSummary
    Template-->>Repo: List<PersonSummary>
```

Key takeaways:

- `search` can return **0, 1, or many entries**; the mapper does not enforce uniqueness.
- `attributes(...)` is the **attribute projection on the LDAP request**, preventing retrieval of unused attributes.
- `query().where(...).is(uid)` passes dynamic values through the filter builder, avoiding raw filter string concatenation.
- `searchScope(SUBTREE)` makes sense when entries can reside in child OUs; if only direct children exist, `ONELEVEL` may be more appropriate.
- `base("ou=People")` is a **relative DN** to `ContextSource.base = dc=example,dc=org`, without duplicating the base suffix.

If a UID is expected to be unique yet the LDAP search returns two entries in two OUs, the service must **detect the contract violation** instead of picking the first entry. By default, LDAP does not guarantee every `uid` is unique across all search branches.

### 5.1. Query Builder and Mapper Solve Two Different Problems

Example:

```java
var q = query()
        .base("ou=People")
        .attributes("uid", "cn")
        .where("uid").is("lan");

List<PersonSummary> rows =
        ldapTemplate.search(q, new PersonSummaryMapper());
```

This is a **mapping contract bug**: the query only requests `uid` and `cn`, while the mapper also expects `mail` and `telephoneNumber`. The mapper may return `email=null` and `phoneNumbers=[]`, misleading the application into thinking the server lacks those two attributes.

If the DTO needs those fields, add them to the projection. Conversely, if the UI genuinely only needs UID and name, create a smaller mapper/DTO tailored to the query rather than always loading the full profile.

**Never treat the number of fields in a DTO as proof that the server returned fewer attributes.** Reducing payload requires configuring `attributes(...)` properly, not merely dropping fields after receiving the whole entry.

## 6. Using AbstractContextMapper with lookup

When you already know the **exact DN** of an entry, `lookup` is more suitable than re-searching by filter. The mapper can be reused:

```java
import org.springframework.ldap.core.LdapTemplate;

PersonSummary person = ldapTemplate.lookup(
        "uid=lan,ou=People",
        new String[] {"uid", "cn", "mail", "telephoneNumber"},
        new PersonSummaryMapper()
);
```

This example uses the `lookup(String dn, String[] attributes, ContextMapper<T> mapper)` overload available on `LdapTemplate`. `"uid=lan,ou=People"` is a DN **relative** to `dc=example,dc=org` configured on `ContextSource`. If the DN contains special characters from user input, use `LdapNameBuilder` to construct a `Name` rather than concatenating strings.

Differences:

| Case | API | Result Per Contract |
| --- | --- | --- |
| Known DN and want to read that exact entry | `lookup(dn, mapper)` | One entry, or error/not-found path |
| Know only UID, which may reside across OUs | `search(query, mapper)` | List of 0/1/many entries |
| Want actual DN for further processing | Context mapper calls `getDn()` | Entry name per the context's base rules |
| Need to create/modify/delete an entry | Write APIs (`bind`, `modifyAttributes`, `rename`, `unbind`) | Never use a read mapper to hide side effects |

**Template Method does not turn search into lookup**: the mapper still only transforms data, while the service selects the operation type based on business requirements.

## 7. Missing Fields, Multi-Valued Fields, and Non-String Attributes

A reliable mapper must understand **schemas and read permissions**. A given attribute name may:

- Be absent because the entry does not store it.
- Be blocked by LDAP ACLs, preventing the bind account from reading it.
- Not have been requested in the projection.
- Have **multiple values**; calling `getStringAttribute()` returns only one value.
- Have a syntax unsuitable for casting to `String`.

### 7.1. Required and Optional Fields

The example mapper requires `uid` and `cn`. If `uid` is missing, `requiredText()` raises a contextual mapping error. The service must decide:

| Attribute | DTO Contract | When Missing |
| --- | --- | --- |
| `uid` | Required identifier | Report that result data violates contract |
| `cn` | Required display name | Report missing data per policy |
| `mail` | Optional | Return `null` or an appropriate `Optional` |
| `telephoneNumber` | Phone number collection | Empty list if no readable values exist |

**Never assume "missing" always means bad data.** When `cn` exists on the server yet the client cannot read it, the mapper sees it as missing just as if it were absent. Distinguishing causes requires inspecting ACLs, identity, schema, and query; the mapper lacks enough information to decide on its own.

### 7.2. Multi-Valued Attributes: Do Not Silently Drop Values

For a group:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

To read all `member` values, do not call only `getStringAttribute("member")`. Example:

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

record GroupSummary(String relativeDn, List<String> members) {}

final class GroupSummaryMapper
        extends AbstractContextMapper<GroupSummary> {

    @Override
    protected GroupSummary doMapFromContext(DirContextOperations ctx) {
        String[] members = ctx.getStringAttributes("member");
        return new GroupSummary(
                ctx.getDn().toString(),
                members == null
                        ? List.of()
                        : List.copyOf(Arrays.asList(members))
        );
    }
}
```

This is an example for groups using the `groupOfNames` schema. Other directory servers may use `uniqueMember`, `memberUid`, `memberOf`, or other mechanisms. For very large groups, servers may enforce specific limits or support special range retrieval; reading `member` does not guarantee receiving all values in every environment.

### 7.3. Binary Attributes

If an entry contains `jpegPhoto`, many directories return data as `byte[]` or another object type. Use the appropriate API:

```java
Object rawPhoto = ctx.getObjectAttribute("jpegPhoto");
if (rawPhoto instanceof byte[] bytes) {
    // Here you can check size/MIME type per application policy.
    // Do not log or send image data directly in a response without authorization.
}
```

Do not cast `rawPhoto` to `String` and do not request photos from LDAP in a directory query that only needs names/emails. Attribute projection is where you optimize transmitted data types.

## 8. Should You Write an AbstractContextMapper Class or Use a Lambda?

Not every mapping needs a dedicated class. For a simple query, you can write:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> nameMapper = raw -> {
    DirContextOperations ctx = (DirContextOperations) raw;
    return ctx.getStringAttribute("cn");
};
```

Or simply use an `AttributesMapper<String>` if the DN is unnecessary. When mapping involves multiple rules, a reusable class centralizes normalization and testing.

| Situation | Usually Suitable Choice | Why |
| --- | --- | --- |
| Reading a single attribute in a small query | `AttributesMapper` lambda | Minimal code, no context needed |
| Needing the DN in a short mapping | `ContextMapper` lambda | Can cast directly once |
| Multiple repositories needing the same DTO, DN, and missing-field policy | `AbstractContextMapper<T>` | Reuses typed hook, easy to unit-test |
| Complex entry mapping with stable schema/domain | LDAP ODM or appropriate assembler | Structured mapping aligned with the domain model |
| `DirObjectFactory` returns a custom object, not `DirContextOperations` | Direct `ContextMapper<T>` matching that type | Avoids invalid cast from `AbstractContextMapper` |

### 8.1. ContextMapper Differs from ContextAssembler

`ContextMapper<T>` is for the **read path**: taking an LDAP context and producing an object. Some designs also require mapping on the **write path**, transferring Java data into contexts/attributes before creating or modifying an entry.

Spring LDAP also provides abstractions like `ContextAssembler` and the update APIs on `DirContextAdapter`. Those address the write path and are not default functionality of `AbstractContextMapper`. Writing `doMapFromContext()` **does not automatically generate** a "mapToContext" method or corresponding update logic.

If you need to modify a user after reading a DTO, design write operations separately—such as `modifyAttributes` or ODM updates—checking ACLs, schemas, concurrency, and DNs. Never assume changes made to a DTO after mapping will be automatically persisted back to the server by Spring LDAP.

### 8.2. A Mapper Is Not the Place to Run New Network Calls

Example of what NOT to put in `doMapFromContext()`:

```java
// Bad practice: each person triggers another LDAP search inside the mapper.
String name = ctx.getStringAttribute("cn");
List<String> groups = anotherLdapService.findGroupsByUid(
        ctx.getStringAttribute("uid"));
```

If a page has 100 users, this can trigger **N+1 queries** or even nested recursive calls. A mapper should transform data **already returned**, while the service coordinates fetching additional data with dedicated, bounded query strategies.

## 9. What to Check When a Mapper Fails?

A mapping error does not necessarily mean the LDAP server is down. Distinguish these cases:

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `ClassCastException` in `mapFromContext` | Custom `DirObjectFactory` returned an object not implementing `DirContextOperations` | Check the factory on `ContextSource` and the received object type |
| `uid` or `cn` missing | Projection did not request it, entry lacks it, or ACL blocked it | Inspect query, schema, and bind account permissions |
| `getDn()` does not match expected full DN | Returned DN is relative to context base | Check `ContextSource` base and `Name` usage rules |
| Phone number list is missing numbers | Used single-value getter or took only the first element | Use `getStringAttributes` and test with multivalued inputs |
| Mapper returns null even though search found entries | Code explicitly returned null or a field is absent | Review mapper contract and actual result data |
| Attribute type is not a string | Schema defines object/binary value | Inspect `getObjectAttribute(s)` and adjust DTO design |
| `IllegalStateException` from missing required field | `requiredText` rule in application | Distinguish mapping contract violation from connection errors |
| Data mismatch after DN change | Mapper/app hardcoded DNs or stored relative DNs incorrectly | Check renames, references, scope, and base |
| Results bleed across requests | Mapper holds mutable state or caches improperly | Make mapper stateless; never retain context outside callback |

### 9.1. Do Not Hide Errors Behind Empty Lists

The code below blurs the distinction between "no entries exist" and "LDAP cannot be read":

```java
// Semantically wrong:
try {
    return repository.findByUid(uid);
} catch (Exception ignored) {
    return List.of();
}
```

A successful search with **0 entries** should return an empty list per contract. However, inability to connect, missing permissions, TLS failures, exceeded limits, or missing required fields in the mapper are **different** conditions. Spring LDAP typically translates JNDI exceptions into corresponding runtime exceptions; the application service must classify, report, and monitor them appropriately.

### 9.2. Preserve Error Context Without Leaking Data

If the mapper rejects an entry for missing `uid`, you can record the **attribute name and operation type** in internal logs, without dumping the full `Attributes` or profile contents.

Some values may be personal/sensitive data, and logs must not become an uncontrolled replica of the directory. In particular, never log `userPassword` or authentication credentials during any mapping step.

## 10. Testing Mappers Without an LDAP Connection

Because `AbstractContextMapper` only converts a context into a DTO, it can be tested directly with a self-constructed `DirContextAdapter`. This is a major benefit of separating mapping from repository and connection logic.

### 10.1. Creating a Mock Context from Attributes

Spring LDAP's Javadoc provides `DirContextAdapter(Attributes attrs, Name dn)`. Unit tests can use `BasicAttributes`, `BasicAttribute`, and `LdapName`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class PersonSummaryMapperTest {
    private final PersonSummaryMapper mapper = new PersonSummaryMapper();

    @Test
    void mapsDnRequiredFieldsAndAllPhoneNumbers() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");
        attrs.put("mail", "lan@example.org");

        BasicAttribute phones = new BasicAttribute("telephoneNumber");
        phones.add("+84 28 5555 0101");
        phones.add("+84 28 5555 0199");
        attrs.put(phones);

        DirContextAdapter entry = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));

        PersonSummary result = mapper.mapFromContext(entry);

        assertEquals("uid=lan,ou=People", result.relativeDn());
        assertEquals("lan", result.uid());
        assertEquals("Lan Nguyen", result.displayName());
        assertEquals("lan@example.org", result.email());
        assertEquals(
                Set.of("+84 28 5555 0101", "+84 28 5555 0199"),
                Set.copyOf(result.phoneNumbers()));
    }

    @Test
    void missingOptionalAttributesHaveDefinedRepresentation()
            throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");

        DirContextAdapter entry = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));
        PersonSummary result = mapper.mapFromContext(entry);

        assertNull(result.email());
        assertTrue(result.phoneNumbers().isEmpty());
    }

    @Test
    void missingRequiredAttributeFailsExplicitly() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("cn", "Lan Nguyen");

        DirContextAdapter entry = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=People"));

        assertThrows(IllegalStateException.class,
                () -> mapper.mapFromContext(entry));
    }

    @Test
    void incompatibleFactoryResultCannotBeMapped() {
        assertThrows(ClassCastException.class,
                () -> mapper.mapFromContext(new Object()));
    }
}
```

These tests verify:

- Whether the DN is returned matching the provided context data.
- Whether required/optional attributes are handled according to contract.
- Whether multivalued attributes are read **completely** (comparing value sets without assuming return order).
- That the superclass's `mapFromContext(Object)` cannot work with an arbitrary object not implementing `DirContextOperations`.

The final test confirms the **input type boundary**; it does not mean searches will fail with cast errors in a default environment. When `DefaultDirObjectFactory` operates under standard configuration, the mapper receives a compatible object.

### 10.2. Required-Field Logic Needs Dedicated Testing

For example, testing `new PersonSummaryMapper().mapFromContext(...)` only with a complete entry will fail to catch issues like:

1. `cn` exists in the schema, yet is **omitted due to ACLs**.
2. The query forgot to request `uid` in `attributes(...)`.
3. `telephoneNumber` has multiple values.
4. `mail` is null and the response must not leak the reason if unauthorized.
5. `getDn()` returns a relative name while downstream code mistakes it for a full name.

Not every scenario can be simulated in unit tests. In particular, **ACLs, DIT scope, TLS, and server-specific behavior** require integration tests.

## 11. Integration Testing Against a Test LDAP Server

Set up a dedicated LDAP server for learning, LDIF fixtures, and a read-only account. Never use a production directory to test changes that could affect real user data.

### 11.1. Test Matrix

| Case ID | Scenario | Verification Goal |
| --- | --- | --- |
| **MAP-01** | Search an entry with `uid`, `cn`, `mail` | DTO returns accurate values |
| **MAP-02** | Mapper receives an entry in a child OU | `getDn()` reflects the proper relative name in context |
| **MAP-03** | Lookup the same DN and search the same entry | The same mapper returns consistent results |
| **MAP-04** | Entry lacks `mail` | DTO holds optional value per contract |
| **MAP-05** | Entry has two `telephoneNumber` values | Mapper does not drop the second number |
| **MAP-06** | Query omits `uid` from projection | Mapper reports missing required field; do not assume server deleted UID |
| **MAP-07** | Account lacks read permission on `cn` | Mapping behavior and error reporting align with policy |
| **MAP-08** | Search filter has a literal `*` value | Does not become an unintended wildcard |
| **MAP-09** | Query yields 0 or multiple entries | Service handles not-found / non-unique cases properly |
| **MAP-10** | Custom `DirObjectFactory` returns a different type | Incompatibility with `AbstractContextMapper` is detected |
| **MAP-11** | Search exceeds time/size limit | Truncated results are not treated as complete |
| **MAP-12** | Untrusted LDAPS certificate | Connection fails; certificate validation is not bypassed |
| **MAP-13** | Invalid bind credentials | Authentication error; not converted into an empty DTO |
| **MAP-14** | LDAP server disconnected or timed out | Infrastructure failure distinguished from not found |
| **MAP-15** | Sensitive attribute excluded from projection | Attribute is not fetched/logged via ordinary search paths |

Cases MAP-06/MAP-07 must run against a test server with controllable schema and ACLs. **Never alter production permissions to test a mapper.**

### 11.2. Verifying Search with an Independent Tool

An `ldapsearch` command in a test environment:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" \
  -W \
  -b "ou=People,dc=example,dc=org" \
  -s sub "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn mail telephoneNumber
```

`-W` prompts for the password instead of placing it directly on the command line. Compare the entry count, actual returned attributes, and values against the DTOs produced by Spring LDAP. Returned contents depend on account permissions, data, and the server; the command alone does not prove ACLs/TLS are right unless you also verify connection and certificates.

### 11.3. Checking Mappers with LdapClient and ODM

In versions supporting `LdapClient`, the fluent API also supports mapping entry data with appropriate mappers. When migrating from `LdapTemplate` to `LdapClient`, verify:

- Whether the mapping API expects `AttributesMapper` or `ContextMapper`, and what input the factory actually creates.
- Whether the projection requests all fields used by the mapper.
- Whether DNs are represented relatively or absolutely in context.
- How empty results, multiple results, exceptions, and limits are handled.

With **LDAP ODM**, the framework uses metadata/annotations to map entries to objects. This is a reasonable choice when the domain has many fields and is stable, but avoid mixing ODM and `AbstractContextMapper` in the same processing pipeline without clearly defining who owns mapping, attribute selection, and validation.

## 12. Security and Performance When Mapping Results

A well-written `AbstractContextMapper` gives Java data clear structure, yet by itself it **creates no security boundary** and does not replace query optimization. Combine measures across layers:

| Measure | Enforced Where? | Effect |
| --- | --- | --- |
| LDAP **ACLs** | Directory server | Restricts which entries/attributes an identity can read |
| Application authorization | Service/API | Decides which profiles a caller may view or modify |
| Base DN and scope | SearchRequest/`LdapQuery` | Constrains the DIT region |
| LDAP filter | SearchRequest/`LdapQueryBuilder` | Selects entries before transmission |
| Attribute projection | `attributes(...)` or `SearchControls` | Reduces data types returned per entry |
| DTO mapping | `AbstractContextMapper` | Converts returned data into appropriate Java types |
| TLS | LDAP connection | Protects transport channel and verifies server |
| Count/time limits, paging | Client and server | Controls query scale |
| Connect/read timeouts and pooling | `ContextSource`/provider/infrastructure | Controls connection health and operability |

### 12.1. A Mapper Does Not Remove Data from the Wire

Suppose code builds a DTO containing only `uid` and `cn`, while the LDAP search still requests all attributes:

```text
LDAP server
  -> returns full profile (may include jpegPhoto, telephoneNumber, other attributes)
  -> ContextMapper reads uid, cn
  -> DTO contains only uid, cn
```

This only trims data **after the mapping step**. To limit data on the wire and in layers prior to the mapper, request `uid` and `cn` directly in the SearchRequest.

If information was returned by the server even though the mapper ignores it, still audit **logging, telemetry, and memory** in layers before mapping. Never treat a slim DTO as sufficient protection for sensitive data.

### 12.2. A Context Is Not a DTO with an Independent Lifecycle

`DirContextOperations` is an abstraction tied to an LDAP result with attribute read/modify methods. Once `LdapTemplate` finishes a search, never retain and return the raw context for other layers to use as if it were a live connection object.

A mapper should produce **independent values**: strings, immutable collections, and appropriate domain types. If the DN must be stored, copy the required representation per contract. Never store objects holding resources/contexts in singletons or caches carelessly.

### 12.3. Filter Injection and DN Escaping

The query builder and mapper solve **two different problems**:

```java
// Unsafe: input may carry LDAP filter syntax.
String filter = "(uid=" + rawUid + ")";
```

```java
// Safer: value is represented in context by the builder.
var q = query()
        .base("ou=People")
        .where("uid").is(rawUid);
```

If you need to construct a DN/RDN from a value, use `LdapNameBuilder` instead of concatenating `"uid=" + rawUid + ",ou=People"`. Filter escaping under **RFC 4515** differs from DN escaping under **RFC 4514**. Having a mapper call `getDn()` cannot fix a filter that was already injected during the search step.

### 12.4. TLS and Bind Identity

Connections to the directory server should use **LDAPS or StartTLS** with certificate and hostname verification, especially when transmitting credentials or non-public data. Service accounts require **least privilege**, typically read-only access to only the branches and attributes a feature needs. Avoid enabling uncontrolled pooling when contexts use different identities or StartTLS, as it can mix up permissions or connection lifecycles.

**A search returning results is not proof of a successful login.** User authentication requires a dedicated authentication flow (an LDAP bind with valid credentials or SSO). In particular, never treat a simple bind with an empty password as user verification: some servers allow *unauthenticated simple bind* for anonymous states.

## 13. Common Mistakes with AbstractContextMapper

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Overriding `mapFromContext(Object)` | This method is **`final`** in `AbstractContextMapper` | Override `doMapFromContext(DirContextOperations)` |
| Casting `Object` manually in every subclass mapper | Wastes the benefit of the abstract class | Use the already-typed `DirContextOperations` parameter |
| Using `AbstractContextMapper` with an incompatible custom factory | The superclass casts to `DirContextOperations` and may throw `ClassCastException` | Verify `DirObjectFactory` and use a compatible mapper interface |
| Treating `ctx.getDn()` as an absolute DN | By API contract, it returns a DN relative to the base path | Document the base and identifier contract |
| Using `getStringAttribute` to read all `member` entries | Reads only a single value | Use `getStringAttributes` or an appropriate multivalued API |
| Reading `jpegPhoto` with a String getter | Attribute may be binary | Use controlled object/binary mapping |
| Mapper requires `mail` while query omits it | Projection lacks required fields | Keep query projection and DTO contract in sync |
| Treating a missing field as a non-existent entry | May be caused by ACLs or unrequested attribute | Distinguish schema, projection, and permissions |
| Running another search inside the mapper for each entry | Causes N+1 queries and unpredictable latency | Move query orchestration to the service |
| Mapper stores mutable lists in a singleton | Leaks/mixes data across requests | Keep stateless; return independent objects/lists |
| Editing a DTO and expecting the server to update | Read-side mapping does not write automatically | Design explicit write APIs with ACL/concurrency controls |
| Catching all exceptions and returning empty | Hides LDAP and mapper errors | Classify errors per business contract |

## 14. Comprehensive Exercise: One Mapper, Two Read Operations

**Context:** A Spring LDAP application has `ContextSource.base=dc=example,dc=org`, and accounts sit under `ou=People`. A directory page needs names, emails, phone numbers, and an internal identifier. Some accounts have no `mail`, while others have two phone numbers.

**Hands-on requirements:**

1. Create DTO `PersonSummary` with `relativeDn`, `uid`, `displayName`, `email`, and a `phoneNumbers` list.
2. Write `PersonSummaryMapper extends AbstractContextMapper<PersonSummary>`, overriding only `doMapFromContext(DirContextOperations)`.
3. Define rules: `uid` and `cn` required; `mail` optional; `telephoneNumber` potentially multivalued.
4. Use the mapper in `LdapTemplate.search(query, mapper)` by UID, requesting only the attributes needed by the DTO.
5. Reuse **that exact mapper** for `lookup(dn, attributes, mapper)` when the DN is known.
6. Create unit tests from `BasicAttributes` and `DirContextAdapter` covering complete fields, missing optional fields, missing required fields, and two phone numbers.
7. Verify with the default `DirObjectFactory`; if the project uses a custom factory, prove the received object is compatible or select another mapper.
8. Run integration tests on a test directory with a read-only account, constrained base/scope/attributes, and TLS with valid certificates.
9. Document the differences between **no entry**, **no attribute**, **cannot read attribute**, and **cannot connect to LDAP**.
10. Compare an `AttributesMapper` lambda with an `AbstractContextMapper` class: which is clearer when you need the DN and want to apply the same policy across multiple repositories?

**Acceptance criteria:**

- Mapper code overrides **the exact hook method**, without attempting to override `final mapFromContext`.
- DTOs contain accurate names/DNs per readable data, with optional fields handled safely.
- No `telephoneNumber` values are dropped when an entry has multiple values.
- The query requests the exact attributes used by the mapper; filters handle dynamic input through safe APIs.
- Unit tests cover all mapping cases; integration tests verify real schema/ACLs/connectivity.
- Directory failures are never hidden as empty data, nor are raw contexts leaked to the API layer.

### Self-Check

**Question 1.** Why does a subclass of `AbstractContextMapper<T>` not implement `mapFromContext(Object)` directly?

**Answer:** The superclass already provides a `final` method that casts to `DirContextOperations` and invokes the `doMapFromContext` hook. Subclasses only implement custom mapping logic.

**Question 2.** Is this the Template Method pattern even though the superclass skeleton only does a cast and a single call?

**Answer:** Yes. The superclass fixes the algorithm/entry point, and the subclass implements the specialized step. Distinguish this pattern from how `LdapTemplate` coordinates LDAP operations via template/callback.

**Question 3.** When should you choose `AttributesMapper` over `AbstractContextMapper`?

**Answer:** When you only need attributes and do not need the DN/context, an `AttributesMapper` is usually sufficient and more concise.

**Question 4.** Why is `getStringAttributes("member")` generally better than `getStringAttribute("member")` when mapping groups?

**Answer:** `member` is typically multivalued. Reading a single value can drop other members. Also check server limits/range retrieval if groups are very large.

**Question 5.** Is `ctx.getDn()` necessarily an absolute DN like `uid=lan,ou=People,dc=example,dc=org`?

**Answer:** No. Per the Spring LDAP API, `getDn()` returns a DN relative to the context's base path. Understand the configured base and the contract of the consuming code.

**Question 6.** Is a mapper sufficient to ensure clients never receive unused sensitive attributes?

**Answer:** No. Restrict returned attributes directly in the SearchRequest/`SearchControls`, while also enforcing LDAP ACLs and application authorization.

**Question 7.** Why can a mapper that works with `DefaultDirObjectFactory` fail when switching to a custom `DirObjectFactory`?

**Answer:** `AbstractContextMapper` casts `Object` to `DirContextOperations`. If a custom factory returns an object not implementing that interface, a `ClassCastException` occurs.

**Question 8.** Does a mapper returning `email=null` mean the entry definitely has no email on the server?

**Answer:** No. The entry might lack `mail`, the bind account might lack read permission, or the query might not have requested that attribute.

**Question 9.** After modifying a field on `PersonSummary`, does the LDAP server update automatically?

**Answer:** No. The DTO is the output of read-side mapping; writes must be executed explicitly using appropriate, controlled LDAP APIs.

## Summary

**`AbstractContextMapper<T>`** is a Spring LDAP base class for `ContextMapper<T>`, applying the **Template Method** pattern by keeping `mapFromContext(Object)` fixed and letting subclasses implement `doMapFromContext(DirContextOperations)`. Its practical benefits are eliminating repetitive casts, encapsulating entry mapping into strongly typed code, and making mappers easy to reuse across `LdapTemplate.search` and `lookup`.

For a resilient design, use `DirContextOperations` to read DNs and attributes cleanly, handle missing and multivalued fields, keep mappers stateless, align projections with DTOs, and test with both unit tests and real directory servers. The mapper layer **does not automatically handle** permissions, TLS, schemas, timeouts, pooling, filters, or business rules; those responsibilities must still be designed across the appropriate layers of **SPRING_LDAP**.

### References

- **Spring LDAP Javadoc — AbstractContextMapper<T>**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextMapper.html.
- **Spring LDAP Javadoc — ContextMapper<T>**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextMapper.html.
- **Spring LDAP Reference — Simplifying Attribute Access and Manipulation with DirContextAdapter**: https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html.
- **Spring LDAP Javadoc — LdapTemplate**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html.
- **Spring LDAP Javadoc — DirContextAdapter and DirContextOperations**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html.
- **Java SE JNDI API**: `javax.naming.Name`, `javax.naming.directory.Attributes`, `BasicAttributes`, `javax.naming.ldap.LdapName`.
- **RFC 4511**: Lightweight Directory Access Protocol (LDAP): The Protocol.
- **RFC 4512**: LDAP: Directory Information Models (entries, attributes, and schemas).
- **RFC 4514 / RFC 4515**: String representation of DNs and LDAP search filters.
