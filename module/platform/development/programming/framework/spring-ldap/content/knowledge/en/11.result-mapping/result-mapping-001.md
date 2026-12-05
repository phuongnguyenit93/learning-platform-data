# ContextMapper and Mapping Entries to Domain Objects

When querying LDAP with **Spring LDAP**, the returned results do not automatically become Java objects with clear data types, validation rules, and business semantics. At the JNDI layer, an entry is primarily represented by **LDAP attributes**; meanwhile, the application wants to use types such as `EmployeeProfile`, `DirectoryGroup`, or `AccountSummary`.

**`ContextMapper<T>`** is a Spring LDAP callback that transforms **an LDAP entry** into **a Java object of type `T`**. Unlike `AttributesMapper`, which only receives the set of attributes, `ContextMapper` provides access to **`DirContextOperations`**, allowing you to read both attributes and the name information (DN) provided by the result context. This is a useful choice when the domain object needs both the **data** and the **entry's location in the LDAP tree**.

This lesson belongs to the **Result Mapping** chapter of the **SPRING_LDAP** module. You will write a mapper yourself, use it with `LdapTemplate.search` and `lookup`, handle required/optional/multivalued attributes, distinguish DNs from LDAP attributes, and understand when to use LDAP ODM or `LdapClient`. The lesson also covers `ContextSource` configuration, access permissions, TLS, and safe mapping testing.

## 1. The Problem: An LDAP Entry Is Not a Domain Object

Suppose the directory has an employee:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
mail: linh.work@example.org
ou: Engineering
~~~

In JNDI, an entry can be viewed as `Attributes`. However, the internal API wants an object with clear semantics:

~~~java
public record EmployeeProfile(
        String uid,
        String displayName,
        String department,
        java.util.List<String> emails,
        String contextDn) {
    public EmployeeProfile {
        emails = java.util.List.copyOf(emails);
    }
}
~~~

In the example, `contextDn` is the **name provided by the mapping callback**, not assumed by default to be a full DN suitable as a system-wide identifier key. The `emails` field is a list because the LDAP `mail` attribute can have **multiple values**. The record creates a data model decoupled from the LDAP connection, and the list is copied to prevent callers from mutating it arbitrarily.

A mapping needs to answer the following questions:

- Which attributes are required, and which can be missing?
- How many values can an attribute have?
- Do the Java data types match the LDAP data types?
- What form is the received DN in, and can it be reused in other APIs?
- If LDAP permissions hide an attribute, what should the mapper do?
- Should the resulting object retain a reference to the JNDI context?

Establishing these rules once in the mapper keeps the service layer more consistent and avoids scattered type casting and null checks everywhere.

## 2. Where Does `ContextMapper<T>` Fit in the Search Flow?

In Spring LDAP, `LdapTemplate` executes queries through `ContextSource`, receives entries, and invokes the mapper for each result:

~~~mermaid
flowchart LR
    A["Service"] --> B["LdapQueryBuilder"]
    B --> C["LdapTemplate.search"]
    C --> D["ContextSource / JNDI"]
    D --> E["LDAP server"]
    E --> D
    D --> F["Entry and DirContextOperations"]
    F --> G["ContextMapper<EmployeeProfile>"]
    G --> H["List<EmployeeProfile>"]
    H --> A
~~~

**The input to `ContextMapper` is `Object`** per the interface contract. In typical Spring LDAP usage, this object implements `DirContextOperations` (for example, `DirContextAdapter`), allowing you to retrieve attributes and the name. When writing a mapper, applications typically cast to `DirContextOperations` rather than depending directly on a specific implementation class.

A typical declaration looks like:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class SimpleEmployeeMapper implements ContextMapper<String> {
    @Override
    public String mapFromContext(Object ctx) {
        DirContextOperations entry = (DirContextOperations) ctx;
        return entry.getStringAttribute("cn");
    }
}
~~~

`mapFromContext` is invoked during the execution of search/lookup. The application should **convert the data into independent Java types right here**, without retaining `DirContextOperations` inside the domain object for access after the operation completes.

## 3. Distinguishing `AttributesMapper` and `ContextMapper`

Both help convert an entry into a Java object, but they differ in input scope:

| Criterion | `AttributesMapper<T>` | `ContextMapper<T>` |
| --- | --- | --- |
| Input | `javax.naming.directory.Attributes` | Context object, typically `DirContextOperations` |
| Read `cn`, `mail`, `uid` | Yes | Yes |
| Read name information provided by context | Not directly via mapper input | Can use `getDn()` |
| When to use? | Only certain attributes are needed | Both attributes and name/context are needed |
| Abstraction level | Concise for simple results | More flexible, but requires understanding context |
| What should be returned? | DTO/domain object decoupled from JNDI | DTO/domain object decoupled from JNDI |

If you only need to retrieve an email:

~~~java
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<String> emailMapper = attributes -> {
    var mail = attributes.get("mail");
    return mail == null ? null : String.valueOf(mail.get());
};
~~~

If you also need the LDAP name associated with the result:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> nameMapper = ctx -> {
    DirContextOperations entry = (DirContextOperations) ctx;
    return entry.getDn().toString();
};
~~~

**Not every mapping problem requires `ContextMapper`.** When only reading attributes, `AttributesMapper` is usually simpler. Conversely, if you need the entry's name, do not infer the DN by concatenating `uid` with a fixed OU: employees may reside in multiple OUs, or an entry may be renamed/moved.

## 4. Building a Complete `EmployeeContextMapper`

A mapper can encapsulate policies for reading required, optional, and multivalued attributes. For example:

~~~java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class EmployeeContextMapper
        implements ContextMapper<EmployeeProfile> {

    @Override
    public EmployeeProfile mapFromContext(Object context) {
        DirContextOperations entry = (DirContextOperations) context;

        String uid = required(entry.getStringAttribute("uid"), "uid");
        String fullName = required(entry.getStringAttribute("cn"), "cn");

        String department = entry.getStringAttribute("ou");

        String[] rawEmails = entry.getStringAttributes("mail");
        List<String> emails = rawEmails == null
                ? List.of()
                : List.copyOf(Arrays.asList(rawEmails));

        String dnFromContext = entry.getDn() == null
                ? ""
                : entry.getDn().toString();

        return new EmployeeProfile(
                uid, fullName, department, emails, dnFromContext);
    }

    private static String required(String value, String attribute) {
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "LDAP entry is missing required attribute: " + attribute);
        }
        return value;
    }
}
~~~

Design points:

1. **`uid` and `cn` are required according to the example API contract.** If they cannot be read, the mapper throws a clear error instead of returning an object missing its identifier.
2. **`ou` is optional.** If the entry lacks this attribute, the domain receives `null`; the application can choose `Optional` or a specialized result type if more appropriate.
3. **`mail` is multivalued.** The mapper reads it using `getStringAttributes(...)` and returns an immutable list. Do not default to reading only a single value and silently dropping other emails.
4. **DNs are not manually concatenated.** The mapper reads the name from the context rather than building `"uid=" + uid + ...`.
5. **No context is retained.** `EmployeeProfile` holds only Java values, not `DirContextOperations`, `Attributes`, or `NamingEnumeration`.

The snippet assumes the corresponding attributes have text values. If the schema allows other data types or values are returned as bytes, appropriate conversion and validation logic must be written.

**Application policies must be distinguished from the LDAP schema.** `cn` and `sn` are commonly tied to the `person` schema; whereas the example API requirement that `uid` is mandatory is an **application convention**. Do not assume every LDAP object class requires the same attributes or has the same number of values.

### 4.1. A Mapper Should Be Pure and Easy to Test

A mapper should perform **data transformation only**:

- Do not issue additional LDAP searches per entry unless truly necessary, as that can cause **N+1 queries**.
- Do not call `modifyAttributes` or mutate entries while mapping read results.
- Do not open network connections, make HTTP calls, or read secrets.
- Do not log entire entries, passwords, tokens, emails, or personal photos.
- Do not enforce authorization rules in place of the service or LDAP ACLs.

The domain model can enforce invariants such as an unmodifiable email list, but the mapper should not become the place where all company business logic lives.

## 5. Using a Mapper in `LdapTemplate.search`

Suppose `ContextSource` has base `dc=example,dc=org` and the user is permitted to query the `ou=people` branch. We build the query with `LdapQueryBuilder` and pass the mapper:

~~~java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeDirectoryRepository {
    private final LdapTemplate template;
    private final EmployeeContextMapper mapper = new EmployeeContextMapper();

    public EmployeeDirectoryRepository(LdapTemplate template) {
        this.template = template;
    }

    public List<EmployeeProfile> findByDepartment(String department) {
        if (department == null || department.isBlank()) {
            throw new IllegalArgumentException("department must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(2000)
                .attributes("uid", "cn", "mail", "ou")
                .where("objectClass").is("inetOrgPerson")
                .and("ou").is(department);

        return template.search(query, mapper);
    }
}
~~~

Meaning of the settings:

| Configuration | Effect |
| --- | --- |
| `base("ou=people")` | Search starts at `ou=people`, relative to the `ContextSource` base |
| `SearchScope.SUBTREE` | Includes the base and descendant levels; use only when business logic truly requires it |
| `countLimit(100)` | Client requests a result limit for the search; the server may still enforce a different limit |
| `timeLimit(2000)` | Search time limit via the Java API in milliseconds; distinct from network timeout |
| `attributes(...)` | Requests only the attributes the mapper needs to read |
| `where(...).is(...)` | Builds a filter with properly encoded input values |
| `template.search(query, mapper)` | Runs the query and maps each entry to `EmployeeProfile` |

Because the mapper requires `uid` and `cn`, the requested attributes list must **include both fields**. Adding a new attribute to the mapper and forgetting to update `attributes(...)` can cause the application to throw a "missing attribute" error even though the entry on the server has that field.

**Important:** `attributes(...)` is the set of attributes *requested to be returned*, not a permission grant. The LDAP server returns only what is allowed by ACLs and policies. If the account lacks permission to read `cn`, the mapper may receive a missing value; data issues and permission issues must be distinguished during diagnosis.

### 5.1. A Valid Filter Does Not Automatically Guarantee Complete Results

When a search encounters a size limit, time limit, referral, or server error, you may receive only partial data or an exception. Do not write code that catches every error and returns `List.of()`; doing so hides the fact that the directory is failing.

In addition, `SUBTREE` under a large OU can return many entries. Narrow the base and scope, request only necessary attributes, set reasonable limits, and use paging when supported by the server if the feature must read across multiple pages. `ContextMapper` processes each result **already returned by the query**; it does not reduce search cost on the server by itself.

### 5.2. When the API Needs to Find a Single Unique Identifier

If business logic looks up a user by `uid`, you can search with a filter:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail", "ou")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);
~~~

However, **do not blindly take `list.get(0)`** and treat it as a unique account. The data may contain two identical `uid` values in different OUs; search results may also be truncated. If the system needs guaranteed uniqueness, there must be a policy on the LDAP server/data source and corresponding validation of the business result.

If the DN is already explicitly known under a reliable naming structure, `lookup` is generally more appropriate than `search` and avoids some ambiguities of filters and search scopes.

## 6. Using `ContextMapper` in `lookup` by DN

`LdapTemplate.lookup` takes the DN of a specific entry; with base `dc=example,dc=org`, the relative DN to retrieve Linh is `uid=linh,ou=people`.

~~~java
import java.util.Optional;
import javax.naming.Name;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeLookupRepository {
    private final LdapTemplate template;
    private final EmployeeContextMapper mapper = new EmployeeContextMapper();

    public EmployeeLookupRepository(LdapTemplate template) {
        this.template = template;
    }

    public Optional<EmployeeProfile> findByUid(String uid) {
        if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            return Optional.of(template.lookup(dn, mapper));
        } catch (NameNotFoundException notFound) {
            return Optional.empty();
        }
    }
}
~~~

Here:

- `LdapNameBuilder` constructs the DN by RDN rather than string concatenation from input.
- `lookup(dn, mapper)` retrieves the entry and applies the same mapping policy as search.
- Spring LDAP's `NameNotFoundException` can be handled as "not found".
- Service account bind failures, TLS, network, ACL, schema, or mapper errors **must not be conflated** with "not found".

The regex `[a-z0-9._-]{1,64}` is an **illustrative input policy**, not a universal LDAP restriction. When Unicode or other identifier formats must be supported, replace it with appropriate validation.

If the application also needs to authenticate users, **a successful lookup is not authentication**. Password verification requires an LDAP bind or an identity mechanism such as an IdP, and business authorization must be checked afterward.

## 7. DNs in `ContextMapper`: Structured Data, Not Arbitrary Strings

An advantage of `ContextMapper` is retrieving the entry's name via `DirContextOperations.getDn()`. However, keep in mind:

1. The provided DN depends on the **`ContextSource` base** and the operation context; do not assume it is a full DN independent of all contexts.
2. For searches, the name representation in the context may differ from raw JNDI `SearchResult.getName()`; do not infer rules by splitting strings.
3. A DN can change when an entry is **renamed/moved**, so do not use a DN string as an immutable business key if a more stable ID exists.
4. If you need to compare DNs, use `javax.naming.ldap.LdapName` or `javax.naming.Name` instead of `endsWith` and `split(",")`.
5. If you need to pass a full DN to another system, determine the name format provided by the current API and combine it with the base **by RDN components**, not by comma-separated string concatenation.

Example of retrieving the name as a `Name`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<Name> dnMapper = context -> {
    DirContextOperations entry = (DirContextOperations) context;
    Name dn = entry.getDn();
    return dn == null ? null : (Name) dn.clone();
};
~~~

Returning a cloned `Name` prevents the resulting object from holding a name instance that could be mutated via a shared reference. If the domain only needs to display a string value, you can use `dn.toString()`, but name the field according to the **meaning of the name in context** rather than defaulting to `fullDn`.

### 7.1. Aliases and Referrals

A successfully parsed DN does not guarantee that the entry is a local record. The LDAP server may use **aliases** or return **referrals**, depending on dereference/chasing configuration. A mapper must map **the exact data actually received** and must not mask partial result errors by creating empty domain objects.

When multiple LDAP servers or naming contexts exist, do not automatically follow referrals to untrusted servers and send credentials. This belongs to client/server configuration and security policy, not `ContextMapper`.

## 8. Multivalued Attributes, Data Types, and Binary Values

An LDAP attribute is not necessarily a single string. Each attribute has a syntax and matching rules defined by the schema; it can have **one or multiple values**.

### 8.1. Multivalued Attributes

For example, an employee has two email addresses:

~~~ldif
mail: linh@example.org
mail: linh.work@example.org
~~~

If the mapper calls `getStringAttribute("mail")`, it usually receives only **one** value, losing the rest. When business logic needs all of them, use:

~~~java
String[] values = entry.getStringAttributes("mail");
List<String> emails = values == null
        ? List.of()
        : List.copyOf(java.util.Arrays.asList(values));
~~~

**Do not rely on the ordering of multivalued attributes** unless the schema/protocol and business rules guarantee it. Standard LDAP attribute values do not have meaningful order. If a "primary email" must be selected, use an explicit rule—such as a dedicated managed attribute—rather than assuming the first element is always primary.

### 8.2. Missing Attributes

Distinguish three cases:

| Status | Recommended Handling |
| --- | --- |
| Required `uid` is not returned | Fail mapping or return a clear data/authorization error |
| Optional `mail` is not returned | Empty list or optional value according to domain contract |
| `cn` is present but has an unexpected data type | Report schema/mapping error; do not cast blindly |

An attribute may be absent from the result because **the entry lacks the attribute**, because the query **did not request that attribute**, or because **ACLs restrict it**. The mapper cannot always tell these three causes apart. Check the query, schema, and permissions together at the diagnostic layer.

### 8.3. Binary Attributes

Some attributes such as `jpegPhoto` may contain binary data rather than `String`. When actually needed, use the object attribute reading API and handle the data type explicitly:

~~~java
import java.util.Arrays;
import org.springframework.ldap.core.DirContextOperations;

public final class BinaryAttributeReader {
    private BinaryAttributeReader() {}

    public static byte[] jpegPhotoOrNull(DirContextOperations entry) {
        Object raw = entry.getObjectAttribute("jpegPhoto");
        if (raw == null) {
            return null;
        }
        if (!(raw instanceof byte[] bytes)) {
            throw new IllegalStateException("jpegPhoto is not of type byte[]");
        }
        return Arrays.copyOf(bytes, bytes.length);
    }
}
~~~

Copying the `byte[]` array avoids directly sharing mutable data. If storing an array in a domain object, make a defensive copy both on input **and** on output. Moreover, photos and binary data can be large; do not include `jpegPhoto` in every search result if the UI only displays a list of names.

### 8.4. Data Type Conversion Is Not a Matching Rule

LDAP has specialized syntaxes for timestamps, integers, binary values, and DNs. `ContextMapper` converts **already-received** data into Java types; it **does not change** how the LDAP server evaluates filters or matches attributes.

If you need to convert a GeneralizedTime string into an `Instant`, verify the exact time syntax, offset, and server rules. Do not blindly call `Instant.parse` on every LDAP value assuming all of them follow the same ISO 8601 format.

## 9. Mapping to Domain Objects or Using LDAP ODM?

`ContextMapper` provides **explicit per-query mapping**. Spring LDAP also offers LDAP ODM (*Object-Directory Mapping*) to map entries to objects via annotations and framework-provided mechanisms.

| Criterion | `ContextMapper` | LDAP ODM |
| --- | --- | --- |
| How mapping works | Write Java directly in the mapper | Declare metadata/annotations and configuration |
| Missing/multivalued rules | Explicitly decided by the mapper | Depends on ODM capabilities and mapped model |
| Read-API-specific DTOs | Very suitable | May require an extra step converting entity to DTO |
| Queries selecting few attributes | Full control over mapper and projection | Requires understanding how ODM loads fields |
| Custom type conversion logic | Written directly | Can use converters/appropriate extension mechanisms |
| When to use | Projections, integration systems, or flexible read models | Entities with stable mappings and repetitive CRUD operations |

There is no single right choice for every problem. If the application only needs an employee list with `uid`, `cn`, and `mail`, an explicit mapper is very readable. If you need to manage many entry types with long-lived structures, ODM can reduce boilerplate, though you still must account for schema, DN, ACLs, TLS, and Spring LDAP version compatibility.

`LdapClient` provides a fluent API in supported versions, but it **does not change the fundamental nature of mapping**: LDAP data still needs a conversion policy to Java, and a readable entry must never be assumed to satisfy authorization requirements by itself.

## 10. Designing Safe Mappers in Real-World Applications

Protection layers should be clearly separated:

~~~mermaid
flowchart TD
    A["Authenticated HTTP request"] --> B["Service: check authorization"]
    B --> C["LdapQueryBuilder: base, scope, filter, projection"]
    C --> D["LdapTemplate over ContextSource"]
    D --> E["LDAP server: bind identity + ACL"]
    E --> F["DirContextOperations"]
    F --> G["ContextMapper: validation and projection"]
    G --> H["Domain DTO decoupled from context"]
    H --> I["Response containing only allowed fields"]
~~~

**Practical guidelines:**

1. **Do not delegate authorization to the mapper.** The mapper runs after the server returns the entry; caller permissions must be decided beforehand and when returning DTOs.
2. **Read only necessary attributes.** Never map `userPassword`, credentials, tokens, or sensitive attributes into display objects by default.
3. **Separate LDAP names from business identifiers.** DNs can change across OUs and should not serve as immutable business keys.
4. **Keep callbacks pure.** Mappers must not retain `DirContextOperations` after the search or make additional network calls per result.
5. **Set base, scope, and limits.** Overly broad queries waste resources and increase the risk of excessive data exposure.
6. **Use TLS.** LDAPS or StartTLS must verify certificates/hostnames, especially when using a bind password.
7. **Classify errors properly.** Mapping failures, missing permissions, lost connections, referrals, or truncated searches must not be turned into "no employees found".
8. **Test against real schemas and ACLs.** A mocked mapper can pass while the production server has different attribute types or access rules.

Pool/ContextSource configuration belongs to the connection layer; each mapper should be stateless and safe for reuse across calls. Never cache contexts inside a mapper, never reuse connections under another user's identity, and never put personal emails/DNs into high-cardinality metric labels.

## 11. Testing Mapping: Unit Tests and Integration Tests

### 11.1. Unit Tests Without an LDAP Server

`DirContextAdapter` is a useful `DirContextOperations` implementation for pure-Java mapper testing.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

class EmployeeContextMapperTest {
    private final EmployeeContextMapper mapper =
            new EmployeeContextMapper();

    @Test
    void mapsMultivaluedMailIntoImmutableDomainData() {
        DirContextAdapter entry = new DirContextAdapter(
                LdapNameBuilder.newInstance("uid=linh,ou=people").build());

        entry.setAttributeValue("uid", "linh");
        entry.setAttributeValue("cn", "Linh Nguyen");
        entry.setAttributeValue("ou", "Engineering");
        entry.setAttributeValues(
                "mail",
                new String[] {"linh@example.org", "linh.work@example.org"});

        EmployeeProfile profile = mapper.mapFromContext(entry);

        assertEquals("linh", profile.uid());
        assertEquals("Linh Nguyen", profile.displayName());
        assertEquals(2, profile.emails().size());
        assertThrows(UnsupportedOperationException.class,
                () -> profile.emails().add("new@example.org"));
    }

    @Test
    void rejectsEntryWithoutRequiredUid() {
        DirContextAdapter entry = new DirContextAdapter(
                LdapNameBuilder.newInstance("uid=unknown,ou=people").build());
        entry.setAttributeValue("cn", "Unknown");

        assertThrows(IllegalStateException.class,
                () -> mapper.mapFromContext(entry));
    }
}
~~~

These tests verify **the mapper's rules**, not that the LDAP server will return all requested attributes. `DirContextAdapter` is constructed in memory and performs no network connections. In specific Spring LDAP versions, ensure that the constructors/setters used are compatible with the project's actual API.

You can add unit tests for missing `mail`, blank `cn`, multiple values, or DNs containing special characters. Whenever the domain record gains a field, update the mapper and tests together to keep the data contract consistent.

### 11.2. Integration Tests with an LDAP Server

Prepare a test LDAP server with the `inetOrgPerson` schema, base `dc=example,dc=org`, and branch `ou=people`. Only create/modify data under the test OU.

| Case | Condition | Expected Result |
| --- | --- | --- |
| A | Search Linh with `uid`, `cn`, `mail`, `ou` | `EmployeeProfile` has accurate attributes |
| B | `mail` has two values | Mapping retains both emails |
| C | Entry lacks `mail` | Empty email list per contract |
| D | Query omits `cn` from requested attributes | Mapper reports missing required field |
| E | Service account restricted from reading `uid` or `cn` | Does not return an identifier-less DTO as success |
| F | `lookup` non-existent DN | `Optional.empty()` only for not found |
| G | Search under child OU | `ContextMapper` receives appropriate entry name in context |
| H | `uid` input contains `*`/parentheses | Filter builder does not expand query structure |
| I | Multiple entries share the same `uid` across different OUs | Service detects anomaly instead of picking the first element |
| J | `sizeLimitExceeded` or timeout | Does not treat partial result set as complete |
| K | Invalid LDAP certificate or bind password | Reports connection/authentication error rather than faking an empty list |
| L | Binary attribute has unexpected type | Mapping produces a clear error instead of blind casting |

**A mocked `LdapTemplate` only proves the mapper is invoked**; it does not prove that DN format, schema, matching rules, ACLs, referrals, or TLS behave like the real server. Test against the actual server type or an environment with behavior equivalent to the target deployment.

### 11.3. Hands-On Exercise

**Requirement:** Write an internal endpoint that finds members of the `Engineering` department under the `ou=people` branch, returning only `uid`, `displayName`, and allowed `email` addresses.

Follow these steps in order:

1. Create `EmployeeProfile` or an equivalent DTO, clearly specifying required/optional/multivalued attributes.
2. Write a `ContextMapper` using `DirContextOperations` to read `uid`, `cn`, `mail`, and `ou`; retrieve the DN from the context if business logic genuinely requires it.
3. Build an `LdapQuery` with `LdapQueryBuilder`: proper base, appropriate scope, equality filter on `ou`, requested attributes, and limits.
4. Use `LdapTemplate.search(query, mapper)` to return the list of DTOs.
5. Add tests for multivalued emails, missing `uid`, and absent emails.
6. Run integration tests against a test LDAP server with a low-privilege account and verified TLS.
7. Simulate an LDAP outage or denied read permission; verify the API does not masquerade the failure as an empty list.

**Expected result:** The controller never sees `DirContextOperations` or `Attributes`; all data is converted into decoupled Java types, and access failures or missing required attributes remain explicit.

## 12. Self-Assessment Questions

**Question 1.** When is `ContextMapper` more useful than `AttributesMapper`?

**Answer:** When, in addition to attributes, you need entry name/context information such as the DN provided by `DirContextOperations`. If you only read a few attributes, `AttributesMapper` is usually more concise.

**Question 2.** Should `DirContextOperations` be stored inside `EmployeeProfile` to read more attributes after `LdapTemplate.search` finishes?

**Answer:** No. Map into independent Java values inside the callback. The context belongs to the operation's lifecycle and should not be retained for arbitrary later access.

**Question 3.** Why can `getStringAttribute("mail")` lose data?

**Answer:** `mail` can be multivalued. If you need to keep all values, use `getStringAttributes("mail")` and map them to a list.

**Question 4.** If `uid` is missing from the result, can we conclude the entry lacks `uid` on the LDAP server?

**Answer:** Not yet. The query might not have requested the attribute, ACLs might restrict it, or the entry might actually lack it. Inspect the query, schema, and permissions before concluding.

**Question 5.** Is `entry.getDn()` always a full, stable DN across all environments?

**Answer:** Do not assume so. The name format depends on the context/base, and a DN can change when an entry is moved/renamed. Understand the API contract and use `Name` to process components.

**Question 6.** Does the mapper automatically protect against LDAP injection or enforce user authorization?

**Answer:** No. The query builder handles filter structure/escaping; the service determines caller authorization, and the LDAP server enforces ACLs. The mapper only transforms already-read data into Java objects.

**Question 7.** Can mapping correctness across all LDAP servers be verified solely with `DirContextAdapter` unit tests?

**Answer:** No. Unit tests verify Java conversion logic; schema, data types, ACLs, referrals, and TLS require integration tests.

**Key takeaway:** **`ContextMapper<T>`** is the bridge from an LDAP entry to a **JNDI-independent** domain object. Use `DirContextOperations` to read attributes and DNs when needed, explicitly define required/optional/multivalued fields, keep the mapper pure, and return only validated DTOs. Combine the mapper with `LdapTemplate`, safe base/scope/filter settings, least privilege, TLS, and integration tests for reliable directory access.
