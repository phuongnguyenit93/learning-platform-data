# Mapping Context with ContextMapper and AbstractContextMapper

When searching entries in LDAP, a Java application often needs to transform directory data into business objects: employee profiles, contact information, group memberships, or a DTO returned by an API. In **Spring Data LDAP**, a repository can automatically map entries to entities using annotations. However, when you need to explicitly read the DN, select attributes, handle multi-valued attributes, or build read-only objects on demand, **Spring LDAP** provides two important tools: `ContextMapper<T>` and `AbstractContextMapper<T>`.

This lesson belongs to the **Result Mapping** chapter and focuses on **mapping an LDAP context to a Java object** and choosing between these two APIs. To follow the examples, you need to know that an LDAP entry has a DN, an `objectClass`, attributes governed by a schema, and that reading entries depends on the URL, base DN, filter, and bind account permissions. The mapping result can then be used in a Spring Data LDAP application alongside repositories and `LdapTemplate`.

## 1. Objectives

After this lesson, you will be able to:

1. Explain why `ContextMapper` receives **the entry's context**, not just an `Attributes` set.
2. Read data via `DirContextOperations`: `getDn()`, `getStringAttribute()`, and `getStringAttributes()`.
3. Implement `ContextMapper<T>` directly via a class or lambda, and extend `AbstractContextMapper<T>`.
4. Attach a mapper to `LdapTemplate.search(...)` and `LdapTemplate.lookup(...)`.
5. Handle optional values, multi-valued attributes, relative DNs, schema errors, and read permissions.
6. Choose the right tool among `AttributesMapper`, `ContextMapper`, and entity mapping with `@Entry`/`LdapRepository`.

## 2. LDAP results do not automatically become Java objects

Suppose a test directory contains this entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84-28-1234-5678
telephoneNumber: +84-90-123-4567
~~~

The LDIF above illustrates an LDAP entry, not the format that `LdapTemplate.search(...)` directly returns. Each entry has:

- **DN:** the distinguished name of the entry in the directory tree.
- **Attributes:** `uid`, `cn`, `mail`, `telephoneNumber`, etc.; an attribute can have one or multiple values.
- **Schema/objectClass:** constraints specifying which attributes may or must be present. For example, `inetOrgPerson` is commonly used for user profiles, though not every directory shares the exact same schema.

The application only needs a DTO:

~~~java
import java.util.List;

public record PersonContact(
        String relativeDn,
        String uid,
        String displayName,
        String email,
        List<String> phoneNumbers) {
}
~~~

The mapper reads each attribute of the entry and constructs `PersonContact`, while retaining the DN to identify the entry. Calling getters on the context **only reads data**; by itself it does not write changes back to LDAP.

### Mapping flow

~~~mermaid
flowchart LR
    A["LDAP server: entry + attributes"] --> B["LdapTemplate search/lookup"]
    B --> C["DirContextOperations"]
    C --> D["ContextMapper or AbstractContextMapper"]
    D --> E["PersonContact / Java DTO"]
~~~

`LdapTemplate` receives the LDAP result, creates a corresponding context adapter, and calls the mapper for each entry. With `search`, each entry is mapped to build a list; with `lookup`, the mapper converts the entry found by DN into a single object.

## 3. What is `ContextMapper<T>`?

`org.springframework.ldap.core.ContextMapper<T>` is an interface defining how to convert **a returned context** into a value of type `T`. Its core method is `mapFromContext(Object ctx)`.

A key point to understand: the parameter is typed as `Object` in the mapper contract, but in Spring LDAP's standard search flow you will handle it as a `DirContextOperations` (typically an adapter created by Spring from the entry result).

`DirContextOperations` provides a convenient API:

| API | Purpose | Example |
| --- | --- | --- |
| `getDn()` | Retrieves the DN held by the context adapter, as a `Name`. | `uid=lan,ou=people` in the base DN example below. |
| `getStringAttribute("uid")` | Retrieves a single string value of the attribute. | `lan`. |
| `getStringAttribute("mail")` | Retrieves a single string value; may be absent. | `lan@example.org` or `null`. |
| `getStringAttributes("telephoneNumber")` | Retrieves the string values of an attribute. | Array of phone numbers. |
| `getObjectAttribute(...)` | Retrieves a value without forcing `String` conversion when another type is needed. | Attribute with binary/special typed value. |
| `getAttributes()` | Accesses the JNDI attribute set for advanced handling. | Inspecting an attribute or metadata. |

**Regarding the DN:** `getDn()` returns the DN associated with the context and is usually represented relative to the base configured in `ContextSource`. Do not assume this string is always an **absolute DN** or a **DN relative to the search base**. When a full DN is needed to exchange with another system, clearly determine the context base and build/normalize it using the appropriate DN API; avoid unchecked string concatenation.

### Example 1 — implementing `ContextMapper` directly

~~~java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class PersonDirectContextMapper
        implements ContextMapper<PersonContact> {

    @Override
    public PersonContact mapFromContext(Object source) {
        DirContextOperations entry = (DirContextOperations) source;

        String[] phones = entry.getStringAttributes("telephoneNumber");
        List<String> phoneNumbers = phones == null
                ? List.of()
                : List.copyOf(Arrays.asList(phones));

        return new PersonContact(
                entry.getDn().toString(),
                entry.getStringAttribute("uid"),
                entry.getStringAttribute("cn"),
                entry.getStringAttribute("mail"),
                phoneNumbers
        );
    }
}
~~~

On each mapping call, the mapper performs three steps: **reading the context**, **transforming the data**, and **creating the output object**. There is no need to call the LDAP server again just to fetch attributes already returned with the result.

The inconvenience is having to cast `Object` to `DirContextOperations` inside `mapFromContext`. When using mappers frequently, `AbstractContextMapper` eliminates this boilerplate.

### Short form with a lambda

Because `ContextMapper<T>` is a functional interface with a single method, you can use a lambda when the logic is short:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> displayNameMapper = source -> {
    DirContextOperations entry = (DirContextOperations) source;
    return entry.getStringAttribute("cn");
};
~~~

This is a good option when you only need one or a few attributes. If multiple queries share the same mapping rules, extract the mapper into a class for reuse and testing.

## 4. How does `AbstractContextMapper<T>` help?

`org.springframework.ldap.core.support.AbstractContextMapper<T>` is a base class that implements `ContextMapper<T>`. You extend it and override the method:

~~~java
protected T doMapFromContext(DirContextOperations ctx)
~~~

The base class handles casting the context to `DirContextOperations` before invoking `doMapFromContext(...)`. As a result, the method you write receives **the exact type** needed to read the DN and attributes; no manual casting is needed in every mapper.

### Example 2 — reusable mapper with `AbstractContextMapper`

~~~java
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

public final class PersonContextMapper
        extends AbstractContextMapper<PersonContact> {

    @Override
    protected PersonContact doMapFromContext(DirContextOperations entry) {
        String uid = entry.getStringAttribute("uid");
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("Entry is missing required uid");
        }

        String[] phones = entry.getStringAttributes("telephoneNumber");
        List<String> phoneNumbers = phones == null
                ? List.of()
                : List.copyOf(Arrays.asList(phones));

        return new PersonContact(
                entry.getDn().toString(),
                uid,
                entry.getStringAttribute("cn"),
                entry.getStringAttribute("mail"),
                phoneNumbers
        );
    }
}
~~~

There are two deliberate design decisions here:

1. `uid` is treated as required for this DTO. If the server returns an entry without `uid`, the mapper throws an error instead of silently creating a profile without an identifier. In another application, you might use the DN as the primary identifier or mark invalid data according to business rules.
2. `telephoneNumber` may have **multiple values** or none. The code normalizes it to an empty list when the attribute is absent, rather than taking only the first number.

The mapper above uses Java 17+ features (record, `List.of`, `List.copyOf`), suitable for a modern Spring Boot application. If the directory contains blank phone numbers or invalid formats, normalization rules should be clearly defined in the service layer.

### Comparing the approaches

| Criterion | Direct `ContextMapper<T>` | `AbstractContextMapper<T>` |
| --- | --- | --- |
| Method to implement | `mapFromContext(Object)` | `doMapFromContext(DirContextOperations)` |
| Need casting in logic? | Yes, if using the `DirContextOperations` API. | No, the base class handles it. |
| Lambda support | Yes, convenient for very short cases. | Not a functional interface; create a subclass. |
| Reusable across queries | Yes. | Yes, usually clearer for multi-step mappers. |
| Result | Object of type `T`. | Object of type `T`. |
| Automatically saves data to LDAP? | No. | No. |

**No difference in purpose:** both are used to convert an LDAP entry into a Java value. `AbstractContextMapper` provides better organization and type safety when the mapping logic involves multiple steps.

## 5. Using the mapper with `LdapTemplate.search(...)`

First, configure Spring Boot to connect to the directory. For example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

`LDAP_BIND_DN` is a service identity with permission to search entries, such as `cn=app-reader,ou=services,dc=example,dc=org`. `spring.ldap.base` is the directory root, while `ou=people` in the query below is a branch relative to that root. The default values in the example are for illustration only; a matching server, entries, and real credentials are required to run it.

Service using `PersonContextMapper`:

~~~java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {
    private final LdapTemplate ldapTemplate;
    private final PersonContextMapper mapper = new PersonContextMapper();

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonContact> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query, mapper);
    }
}
~~~

Execution sequence:

1. `LdapQueryBuilder` builds a search request under `ou=people` and adds filters for `objectClass` and `uid`.
2. `attributes(...)` requests only the attributes needed for `PersonContact`, reducing payload size when entries have many attributes. The DN is stored in the context adapter, not as a regular attribute that needs to be listed like `cn`.
3. `ldapTemplate.search(query, mapper)` invokes the mapper for each matching entry and returns a list of `PersonContact`. An empty list means **no entry was returned** under the current conditions/configuration/permissions; it does not prove the directory has no entries elsewhere.

The `.where("uid").is(uid)` condition handles filter value escaping through the Spring LDAP API; do not concatenate strings like `"(uid=" + uid + ")"` from untrusted input. For queries involving user input, also validate length, format, and result limits at the application layer. Never construct filters directly from unescaped input.

### When only the display name is needed

If the service does not need a full DTO, a short `ContextMapper<String>` suffices:

~~~java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> mapper = source ->
        ((DirContextOperations) source).getStringAttribute("cn");

List<String> names = ldapTemplate.search(
        LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson"),
        mapper);
~~~

This snippet illustrates a method body or code block where `ldapTemplate` is already available. In a real project, place this logic in a service and consider returning a DTO containing only fields allowed to be exposed.

## 6. Using the mapper with `LdapTemplate.lookup(...)`

When you already know **the entry's DN**, use `lookup` to read the target entry directly instead of searching with a filter:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public PersonContact getByKnownUid(String uid) {
    Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

    return ldapTemplate.lookup(relativeDn, mapper);
}
~~~

This example assumes the user's DN **actually** has RDN `uid=<value>` and resides under `ou=people`. With `spring.ldap.base=dc=example,dc=org`, the expected relative DN is `uid=lan,ou=people`.

**Do not mechanically replace search with lookup:** in many directories, the login `uid` is only an attribute, while the user's RDN may be `cn` or another format. In that case, you must **search to find the real DN**, or obtain the DN from an authoritative source, before calling `lookup`. `LdapNameBuilder` handles escaping for DN components; do not directly concatenate `"uid=" + uid + ",ou=people"` from input.

If the DN does not exist, `lookup` may throw the corresponding LDAP exception (translated by Spring into the appropriate `DataAccessException` subclass); the service should have a policy to map that error to HTTP `404` or a business message rather than exposing raw stack traces to clients.

## 7. Single values, multi-values, missing attributes, and special types

A solid mapper does not just read attributes under "happy path" conditions. Real directories vary by schema, ACLs, and data quality.

### 7.1. Single-valued and multi-valued attributes

`getStringAttribute("cn")` is suitable when you only want one value. Conversely, for a multi-valued attribute such as `telephoneNumber` or attributes containing group member DNs, use `getStringAttributes(...)` and store them in a `List<String>` or an appropriate collection. If the value order is not guaranteed by the schema/application, **do not treat the returned order as priority order**.

Example:

~~~java
String displayName = entry.getStringAttribute("cn");
String[] phones = entry.getStringAttributes("telephoneNumber");

List<String> allPhones = phones == null
        ? List.of()
        : List.copyOf(Arrays.asList(phones));
~~~

This snippet assumes `entry` is a `DirContextOperations` and `java.util.Arrays`, `java.util.List` are imported.

### 7.2. Distinguishing missing attributes from empty strings

An attribute may not be returned because it **does not exist**, **ACLs deny read access**, or **the query restricted returned attributes**. Do not assume `mail == null` means the user has no email. In `PersonContact`, a nullable `email` field means "no value was received".

Choose a policy based on business requirements:

- **Required:** if `uid` is missing, fail mapping because the record cannot be identified.
- **Optional:** if `mail` is missing, keep `null` or use `Optional` in the service layer.
- **Multi-valued:** if `telephoneNumber` is missing, return an empty list.
- **Sensitive data:** do not request all attributes just to "fix missing data" if the application does not need them or lacks permission.

If a search returns several hundred entries and just one entry is missing a required field, throwing an exception from the mapper can cause **the entire search call to fail**. Explicitly decide whether the application should fail fast, skip invalid entries with controlled logging, or return an invalid-data status; avoid silently dropping data that the business considers critical.

### 7.3. Do not assume every attribute is a `String`

Most profile examples use text attributes, but LDAP also has binary attributes, timestamps, DNs, and values with specific syntax rules. For photos or certificates, do not handle them as plain UTF-8 strings. Consider `getObjectAttribute(...)`/JNDI `Attributes` and proper JNDI environment configuration to retrieve `byte[]`, converting to specialized Java types in a clear layer.

Similarly, group member DN strings should be parsed with `LdapName`/DN APIs when structural comparison is needed, rather than arbitrary case-sensitive or case-insensitive string comparisons. DN and attribute matching depends on the directory's schema rules.

## 8. Comparing `ContextMapper`, `AttributesMapper`, and ODM repositories

Spring LDAP and Spring Data LDAP offer several result mapping mechanisms. Choose based on the data you need and the desired level of abstraction.

| Tool | What the mapper receives | When it fits |
| --- | --- | --- |
| `AttributesMapper<T>` | `javax.naming.directory.Attributes` | Only entry attributes are needed (e.g., name or email), without DN or context. |
| `ContextMapper<T>` | A context object, usually accessed as `DirContextOperations` | DN, context metadata, and attributes are needed; short logic or lambda. |
| `AbstractContextMapper<T>` | Typed `DirContextOperations` in `doMapFromContext` | Mapper reads DN and multiple attributes, reused across multiple searches/lookups. |
| Spring Data LDAP `@Entry` + `LdapRepository` | Framework automatically maps entries to ODM entities | Repository-style CRUD and queries, working with annotation-managed entities. |

### Quick code comparison

When only `cn` is needed:

~~~java
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<String> cnOnly =
        attrs -> (String) attrs.get("cn").get();
~~~

When both DN and `cn` are needed:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> dnAndCn = source -> {
    DirContextOperations entry = (DirContextOperations) source;
    return entry.getDn() + " | " + entry.getStringAttribute("cn");
};
~~~

With entity mapping:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;
}
~~~

This sample entity illustrates annotations only and omits field accessors or CRUD logic. In Spring Data LDAP, `@Id` must be the LDAP ODM annotation (`org.springframework.ldap.odm.annotations.Id`), not the JPA annotation. If using a repository to manage real entries, ensure `@Entry`, the `objectClass` set, and fields match the server's schema.

**Recommended choice:** start with a repository if the problem is straightforward LDAP entity management. Choose `LdapTemplate` with `AbstractContextMapper` when you need an explicit DTO projection, when the DN and returned data do not match the entity structure, or when custom query/mapping logic is required.

## 9. Testing the mapper without a real LDAP connection

A major advantage of placing mapping logic in a class is that you can test it in pure Java using `DirContextAdapter`. The mapper only needs a mock context with a DN and attributes—no socket connection to a directory is required.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class PersonContextMapperTest {

    @Test
    void mapsDnAndMultiValueAttribute() throws Exception {
        DirContextAdapter entry = new DirContextAdapter(
                new LdapName("uid=lan,ou=people"));
        entry.setAttributeValue("uid", "lan");
        entry.setAttributeValue("cn", "Lan Nguyen");
        entry.setAttributeValue("mail", "lan@example.org");
        entry.setAttributeValues("telephoneNumber",
                new String[] {"+84-28-1234-5678", "+84-90-123-4567"});

        PersonContact actual = new PersonContextMapper()
                .mapFromContext(entry);

        assertEquals("uid=lan,ou=people", actual.relativeDn());
        assertEquals("lan", actual.uid());
        assertEquals("Lan Nguyen", actual.displayName());
        assertEquals("lan@example.org", actual.email());
        assertEquals(List.of(
                "+84-28-1234-5678",
                "+84-90-123-4567"), actual.phoneNumbers());
    }
}
~~~

With `AbstractContextMapper`, the base class's `mapFromContext(...)` invokes `doMapFromContext(...)`. The test ensures the mapping receives the expected DN and preserves multi-valued attributes. A real project needs the JUnit 5 dependency and proper file/package/import organization.

You should add tests for **missing email**, **missing telephoneNumber**, **missing uid**, and **fields with Unicode characters**. These test Java logic; they do not prove that actual queries work properly. Integration tests against a test LDAP server are still required to verify the base DN, filter, schema, ACLs, TLS, and actual data types returned by the server.

### Testing queries against the directory

Suppose a service account has read access to the `ou=people` branch; you can cross-check Spring LDAP results with the `ldapsearch` tool:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn uid cn mail telephoneNumber
~~~

`-W` prompts for the password interactively; avoid recording secrets in shell history. If `ldapsearch` returns `telephoneNumber` but the DTO lacks it, check attribute names and query projections, read permissions, and how the mapper handles multiple values. If LDAP returns no entries, the mapper has nothing to map: check the URL, base, filter, or ACLs first.

## 10. Performance and safety when mapping results

**Request only necessary attributes.** A directory entry can carry many large or sensitive values. Use `attributes(...)` and define clear API DTOs to limit data exposure. Never log entire contexts/entries if they contain personal data, credentials, internal groups, or secret attributes.

**Keep mappers side-effect free.** Do not make network calls, write to LDAP, query a database per entry, or mutate the context inside `doMapFromContext`. For a query returning 1,000 entries, the mapper runs 1,000 times; I/O inside it easily causes N+1 issues and hard-to-handle failures. If data enrichment is needed, collect the records and process them in the service with clear caching/limit policies.

**Do not use mapping as authorization.** `LdapTemplate`/repositories may read using a service account; a successful mapping does not prove the HTTP caller is authorized to view the DTO. Protect controllers/services with Spring Security or an equivalent mechanism, while also applying least-privilege ACLs on the LDAP server.

**Filter and DN safety.** Escape filter values with `LdapQueryBuilder`, and escape RDNs with `LdapNameBuilder`. These are two distinct formats; filter escaping does not handle DNs and vice versa.

**Understand search limits.** Search base, scope, filter, size/time limits, and paging (when needed) heavily impact results. Never pull the entire directory into memory just to find one user; make filters as specific as possible, with load controls for APIs accepting user input.

## 11. Diagnosing mapping errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ClassCastException` casting `Object` to `DirContextOperations` | Mapper invoked with an incompatible context or wrong API used. | Use the mapper in the proper `LdapTemplate` overload; consider `AbstractContextMapper`. |
| `NullPointerException` reading `cn`/`mail` | Attribute not returned, named differently, hidden by ACL, or mapper assumed it is always present. | Cross-check LDIF, projection, and schema; handle nulls deliberately. |
| Only one phone number received | Used `getStringAttribute(...)` for a multi-valued attribute. | Use `getStringAttributes(...)` and a list. |
| DN looks shorter than expected | The DN on the adapter is relative to the context base. | Check `spring.ldap.base` and keep the DN as a `Name` for further operations. |
| `search` returns an empty list | Wrong base/filter/scope, or LDAP hides entries due to ACLs. | Run `ldapsearch` with the same criteria, inspect schema and read permissions. |
| Mapper reports missing `uid` | Entry actually lacks `uid`, query omitted the attribute, or bind account lacks read access. | Check the `attributes(...)` projection, mapping, and schema. |
| Binary attribute value unreadable | Used a string getter on a non-string data type. | Read as object/bytes and configure binary attributes for JNDI if needed. |
| LDAP result code `49`, `50`, or TLS error | Bind/ACL/TLS error occurring before or outside mapper logic. | Check credentials, certificates, and server permissions; a mapper cannot fix connection errors. |

Mapping errors may be propagated by Spring as runtime exceptions; LDAP errors may be translated into an appropriate `DataAccessException`. When exposing an API, the service/controller layer should normalize responses and avoid leaking internal DNs, passwords, or stack traces.

## 12. Practice exercise

A directory has the structure:

~~~text
dc=company,dc=internal
└── ou=employees
    ├── uid=an
    └── uid=binh
~~~

Entry `uid=an` has `uid=an`, `cn=An Tran`, `mail=an@company.internal`, and two `telephoneNumber` values. Entry `uid=binh` has `uid=binh`, `cn=Binh Le`, and no `mail`/`telephoneNumber`. The application is configured with `spring.ldap.base=dc=company,dc=internal`.

**Tasks:**

1. Write a `ContextMapper<PersonContact>` using a lambda that receives an entry and returns `uid`, `cn`, `mail`, and the list of phone numbers.
2. Refactor the logic into a class extending `AbstractContextMapper<PersonContact>`; explain why casting `Object` to `DirContextOperations` is no longer needed in `doMapFromContext`.
3. Build an `LdapQueryBuilder` query to find `uid=an` under base `ou=employees`, fetching only the attributes used by the DTO.
4. If `spring.ldap.base` is changed to `ou=employees,dc=company,dc=internal`, what needs to change in the query base to avoid duplicating the branch?
5. For entry `uid=binh`, choose a policy for `mail` and `telephoneNumber`; distinguish between a null field and an empty list.
6. State when you should choose `AttributesMapper`, `AbstractContextMapper`, or `LdapRepository`.
7. Indicate whether a mapper can grant user permissions or write updates back to the server simply because it can read the context.

**Answer hints:**

- Direct `ContextMapper` receives `Object` and casts to `DirContextOperations`; `AbstractContextMapper` uses `doMapFromContext(DirContextOperations)`.
- With directory base `dc=company,dc=internal`, the relative search base is `ou=employees`; if `spring.ldap.base=ou=employees,dc=company,dc=internal` is already configured, the search base can be the empty relative root without repeating `ou=employees`.
- Use `getStringAttribute("mail")` and allow `null` when email is absent; use `getStringAttributes("telephoneNumber")` and default to `List.of()` when absent.
- `AttributesMapper` fits projections needing only attributes; `AbstractContextMapper` suits DTOs needing DN and custom logic; `LdapRepository` is for ODM entities/CRUD.
- A mapper does not perform authentication, authorization, or automatically persist context changes. Access permissions are enforced by the application and by the bind account's ACLs in the directory.

## 13. Remember

`ContextMapper<T>` maps **the context of an LDAP entry** to a Java object. `AbstractContextMapper<T>` provides `doMapFromContext(DirContextOperations)` to perform the same task more conveniently, with stronger typing and better reusability.

When only attributes are needed, consider `AttributesMapper`; when **DN and detailed mapping logic** are needed, use `ContextMapper`/`AbstractContextMapper`; when managing entries using an entity model, use `@Entry` with `LdapRepository`. Always verify the base DN, projection, schema, multi-valued attributes, and ACLs, and test both the mapper in isolation and queries against a real or test directory.

### References

- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP Reference — DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dircontextadapter.html)
- [Spring LDAP Reference — LDAP Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Java JNDI — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
