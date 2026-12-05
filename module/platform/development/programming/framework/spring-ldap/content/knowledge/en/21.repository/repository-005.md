# Custom Repositories When Query Methods Are Not Enough

With **Spring Data LDAP**, a repository interface can declare query methods based on entity property names, such as `findByFullName(...)`. This approach is concise when criteria are fixed and simple. However, business requirements often demand **combining optional conditions**, selecting different search scopes, limiting result counts, reading only a subset of attributes, using LDAP controls, or returning DTOs that differ from ODM entities.

In those cases, instead of trying to write an overly long query method name or pushing all queries into the controller layer, you can create a **custom repository fragment**: an interface describing the specialized capability and an implementation class using `LdapTemplate` or an appropriate Spring LDAP API. Spring Data merges this fragment into the main repository so the business layer still calls through **one unified repository interface**.

This lesson belongs to the **Repository** chapter of the **Spring LDAP** module. Its goal is to explain when a custom repository is needed, how to write and compose a fragment, safe dynamic search examples, managing large result sets, testing, and real-world limitations of directory servers.

After this lesson, you will be able to:

- Distinguish derived query methods, declared queries, and custom repositories.
- Design a fragment interface and its implementation class following Spring Data conventions.
- Use `LdapTemplate`, `AndFilter`, `EqualsFilter`, and `SearchControls` to build dynamic search conditions.
- Map LDAP results into a minimal-field DTO instead of forcing a full ODM entity load.
- Explain the relationship between a custom fragment, `@Entry`/`@Attribute`, `ContextSource`, and LDAP filters.
- Manage size/time limits, TLS, ACLs, partial errors, and repository testability.

## 1. Why Are Query Methods Not Enough?

Suppose an LDAP directory has the following tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=branches
│       └── uid=chi
└── ou=groups
    └── cn=developers
```

User entries can contain `uid`, `cn`, `sn`, `employeeType`, and `departmentNumber`. An admin screen needs to search users by **one or more** user-selected criteria: department, employee type, and max results. Either criterion may be left blank, yet **at least one criterion must be provided** to avoid an accidentally broad search.

For simple needs, the repository can declare:

```java
List<DirectoryPerson> findByFullName(String fullName);
```

For more complex conditions, developers easily get pulled into many variants:

```text
findByDepartmentNumber(...)
findByEmployeeType(...)
findByDepartmentNumberAndEmployeeType(...)
... and many more combinations as requirements change
```

The method names may remain valid, but this is not a maintainable approach when conditions are optional and search policies vary.

| Approach | When Appropriate | When It Becomes Awkward |
| --- | --- | --- |
| **Query method** derived from name | Simple, fixed equality/conditions | Many optional criteria or special search policies |
| **Declared query** (e.g. `@Query` within version capabilities) | Relatively fixed, parameterized filter | Dynamic filter construction across many combinations |
| **Custom repository fragment** | Dynamic searches, custom DTOs, scope/timeout/limit/controls | Requires writing an implementation and owning its tests |
| **Service using `LdapTemplate` directly** | Small apps or one-off operations not needing a repository contract | LDAP logic duplicated across multiple services |
| **Lower-level LDAP/JNDI APIs** | Specialized control not easily expressed via template | Boilerplate for managing contexts, enumerations, and exceptions |

**Key decision:** Do not create a custom repository merely because a query method name is a few characters long. It is worth using when you need **a data access capability with its own policies** that derived queries cannot express clearly or maintain cleanly.

## 2. The Repository Is Not the LDAP Server Itself

A Spring Data repository is a data access layer inside your **Java application**. When a repository method is called, the final command must still obey LDAP semantics: DN, search base, scope, filter, schema, ACLs, and server-side limits.

```mermaid
flowchart TD
    A[Controller or service] --> B[DirectoryPersonRepository]
    B --> C[Query methods implemented by Spring Data]
    B --> D[Custom repository fragment]
    D --> E[LdapTemplate]
    C --> F[Spring Data LDAP and mapping]
    E --> G[ContextSource]
    F --> G
    G --> H[LDAP server]
```

A custom fragment **does not invent a new kind of LDAP operation**. For example, when you build a filter out of `EqualsFilter` instances and call `LdapTemplate.search(...)`, Spring LDAP still issues a standard LDAP SearchRequest.

Therefore:

- **The repository** defines the calling interface seen by the business layer.
- **The fragment implementation** decides how complex searches are built and processed.
- **`LdapTemplate`** handles search/lookup/bind/modify and context resource management for standard operations.
- **`ContextSource`** supplies connections, base DN, and authentication configuration.
- **The LDAP server** governs permissions, schema, filter matching, indexes, and result limits.

## 3. ODM Entity Used in the Example

The example uses the `inetOrgPerson` object class with a few common attributes. `employeeType` and `departmentNumber` serve as business criteria in the test directory; verify schema and read permissions on a real server.

```java
package example.directory.model;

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
    private String username;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "employeeType")
    private String employeeType;

    @Attribute(name = "departmentNumber")
    private String departmentNumber;

    public DirectoryPerson() {
    }

    public Name getDn() {
        return dn;
    }

    public String getUsername() {
        return username;
    }

    public String getFullName() {
        return fullName;
    }

    public String getSurname() {
        return surname;
    }

    public String getEmployeeType() {
        return employeeType;
    }

    public String getDepartmentNumber() {
        return departmentNumber;
    }
}
```

**Distinguishing Java names from LDAP names:** A derived query method can use the **Java property name** like `findByFullName(...)`, whereas direct filter code must use the **LDAP attribute name** like `cn`. `@Attribute(name = "cn")` bridges the two worlds, but does not turn `fullName` into an attribute type on the LDAP server.

### Standard repository

```java
package example.directory.repository;

import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

import example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByFullName(String fullName);
}
```

Such a repository is enough for many CRUD tasks and short ODM queries, depending on the query-derivation support of your Spring Data LDAP version. However, it does not yet provide dynamic search or a summary result tailored for an admin screen.

## 4. Repository Fragments: Separating Contract and Implementation

Spring Data's common extension pattern is the **repository fragment**, consisting of:

1. **Custom interface**: declares the additional methods needed.
2. **Implementation**: a Java class implementing the custom interface, typically named **interface + `Impl`**.
3. **Main repository**: extends both the base repository and the custom interface.

Illustrative code layout:

```text
example.directory
├── model
│   └── DirectoryPerson.java
└── repository
    ├── DirectoryPersonRepository.java
    ├── DirectoryPersonRepositoryCustom.java
    ├── DirectoryPersonRepositoryCustomImpl.java
    └── PersonSummary.java
```

The `Impl` suffix is the default convention Spring Data uses to locate implementations; it can be customized in repository configuration. Package placement, component scanning, and fragment registration must match your application's **Spring Data LDAP version**.

### Custom interface

```java
package example.directory.repository;

import java.util.List;

public interface DirectoryPersonRepositoryCustom {

    List<PersonSummary> searchSummaries(
            String departmentNumber,
            String employeeType,
            int maxResults);
}
```

The contract clearly states: search users by two optional criteria and return summary fields, with a controlled maximum result count. It **does not** leak LDAP filter details, `SearchControls`, or bind account specifics to callers.

### Composing into the main repository

```java
package example.directory.repository;

import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

import example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson>,
                DirectoryPersonRepositoryCustom {

    List<DirectoryPerson> findByFullName(String fullName);
}
```

Now the business layer can invoke both `findByFullName(...)` handled by Spring Data and `searchSummaries(...)` provided by the fragment through **a single repository bean**.

### The implementation does not need to extend the main repository

`DirectoryPersonRepositoryCustomImpl` **implements `DirectoryPersonRepositoryCustom`**; it does not need to re-implement all of `LdapRepository`. Spring Data composes the fragments when creating the repository proxy.

This avoids a common mistake: creating a class named `DirectoryPersonRepositoryImpl` and trying to implement all CRUD methods manually just to add one custom method. Splitting by fragment keeps responsibilities cleaner.

## 5. A Small DTO for Search Results

A screen that only needs `uid`, `cn`, and `departmentNumber` does not need to instantiate a full `DirectoryPerson`. We define a compact DTO:

```java
package example.directory.repository;

public final class PersonSummary {
    private final String username;
    private final String fullName;
    private final String departmentNumber;

    public PersonSummary(
            String username,
            String fullName,
            String departmentNumber) {
        this.username = username;
        this.fullName = fullName;
        this.departmentNumber = departmentNumber;
    }

    public String getUsername() {
        return username;
    }

    public String getFullName() {
        return fullName;
    }

    public String getDepartmentNumber() {
        return departmentNumber;
    }
}
```

This DTO has no `@Entry`, `@Id`, or `@Attribute` annotations because the fragment maps directly from JNDI `Attributes` to the DTO. This approach is helpful when you do not need to save or update entries through the DTO.

**Trade-off:** The DTO does not carry the full DN by default. If the application needs to perform follow-up operations on an exact entry—especially when `uid` is not unique across OUs—return the **full DN or an appropriate identifier** as well. Do not use `username` alone as a tree-wide key unless the directory guarantees global uniqueness.

## 6. Implementing the Custom Repository with `LdapTemplate`

Goals for the fragment:

- Search under `ou=people`, relative to the base DN configured in `ContextSource`.
- Accept only 1–200 max results requested by the application.
- Require at least one of the two criteria to have a value.
- Use **`EqualsFilter`** to handle input values; never concatenate LDAP filter strings.
- Request only the attributes needed for the DTO.
- Configure `SUBTREE_SCOPE` and an appropriate time limit.

### Complete implementation

```java
package example.directory.repository;

import java.util.List;

import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonRepositoryCustomImpl
        implements DirectoryPersonRepositoryCustom {

    private static final int MAX_ALLOWED_RESULTS = 200;

    private final LdapTemplate ldapTemplate;

    public DirectoryPersonRepositoryCustomImpl(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public List<PersonSummary> searchSummaries(
            String departmentNumber,
            String employeeType,
            int maxResults) {

        if (maxResults < 1 || maxResults > MAX_ALLOWED_RESULTS) {
            throw new IllegalArgumentException(
                    "maxResults must be between 1 and 200");
        }

        if (!hasText(departmentNumber) && !hasText(employeeType)) {
            throw new IllegalArgumentException(
                    "At least one search criterion is required");
        }

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter(
                "objectClass", "inetOrgPerson"));

        if (hasText(departmentNumber)) {
            filter.and(new EqualsFilter(
                    "departmentNumber", departmentNumber.trim()));
        }

        if (hasText(employeeType)) {
            filter.and(new EqualsFilter(
                    "employeeType", employeeType.trim()));
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {
                "uid", "cn", "departmentNumber"
        });
        controls.setReturningObjFlag(false);
        controls.setCountLimit(maxResults);
        controls.setTimeLimit(5_000);

        Name base = LdapNameBuilder
                .newInstance("ou=people")
                .build();

        return ldapTemplate.search(
                base,
                filter.encode(),
                controls,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                readString(attrs, "uid"),
                                readString(attrs, "cn"),
                                readString(attrs, "departmentNumber")));
    }

    private static boolean hasText(String value) {
        return value != null && !value.trim().isEmpty();
    }

    private static String readString(Attributes attrs, String id)
            throws NamingException {
        Attribute attribute = attrs.get(id);

        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
```

**This code is a self-contained example of writing a fragment.** It assumes the application has compatible Spring Data LDAP and Spring LDAP core dependencies along with a configured `LdapTemplate` bean. The implementation passes filters directly to `LdapTemplate.search`, without requiring Spring Data to derive dynamic method names.

### Analyzing key decisions

| Decision | Effect |
| --- | --- |
| `DirectoryPersonRepositoryCustomImpl` implements the exact custom interface | Spring Data can locate and compose the fragment by convention |
| Constructor accepts `LdapTemplate` | Decouples connection configuration from search logic |
| `AndFilter` + `EqualsFilter` | Builds dynamic criteria and escapes values for LDAP filters |
| Require at least one criterion | Prevents overly broad subtree searches from empty inputs |
| `setCountLimit(maxResults)` | Caps results requested by the client |
| `setTimeLimit(5_000)` | Limits search execution time via the JNDI API |
| `SUBTREE_SCOPE` | Searches child OUs as well when the directory has multiple levels |
| `setReturningAttributes(...)` | Reduces transmitted data and mapping work |
| `AttributesMapper<PersonSummary>` | Returns a tailored projection without loading the full ODM entity |

### How is the filter generated?

If you call:

```java
repository.searchSummaries("D01", "employee", 50);
```

then the logical filter is equivalent to:

```ldap
(&(objectClass=inetOrgPerson)(departmentNumber=D01)(employeeType=employee))
```

If employee type is omitted:

```java
repository.searchSummaries("D01", null, 50);
```

the logical filter is equivalent to:

```ldap
(&(objectClass=inetOrgPerson)(departmentNumber=D01))
```

The application **never concatenates raw input values into the filter string**. The filter objects handle encoding special characters in values for the LDAP filter context.

**Do not confuse escaping contexts:** `LdapNameBuilder` or `Rdn.escapeValue(...)` handles DN/RDN names, while `EqualsFilter` handles values inside filters. The two contexts have different syntax rules and must not be used interchangeably.

## 7. Intentional Limitations in the Example

To stay focused on custom repositories, the implementation above has several deliberate limitations to understand.

**The limit of 200 is an application policy**, not a conclusion about LDAP server capacity. The directory server may enforce lower size or time limits, or reject the search due to ACLs. If the number of returned results equals `maxResults`, you cannot safely conclude that only that many entries matched.

**`setCountLimit` is not LDAP paging.** It provides no cookie, cannot fetch the next page automatically, and does not guarantee result ordering. If the UI needs stable pagination or a job must scan tens of thousands of entries, implement paging/sorting controls and a server-compatible consistency strategy.

**`SearchControls.SUBTREE_SCOPE` is a choice for this example.** If callers only need direct children of `ou=people`, use `ONELEVEL_SCOPE`. If looking up an exact known DN, direct lookup is usually more efficient and clearer than searching.

**`uid` may be absent or multi-valued** depending on schema and data. The sample mapper reads the first `String` value; business flows needing all values or an absolute identifier must extend the DTO and mapper accordingly.

**Selectivity still depends on the server.** Equality filters can be optimized if the LDAP server has appropriate indexes on `departmentNumber` and `employeeType`. The repository layer does not create server indexes automatically.

**Time and count limits are guardrails**, not absolute guarantees that all resources or results are bounded. Server policies, network conditions, and bind account permissions still apply.

## 8. How Does the Application Call the Main Repository?

The service layer does not need to know that the fragment builds an `AndFilter` or configures `SearchControls`:

```java
package example.directory.service;

import java.util.List;

import example.directory.repository.DirectoryPersonRepository;
import example.directory.repository.PersonSummary;

public final class DirectorySearchService {
    private final DirectoryPersonRepository repository;

    public DirectorySearchService(
            DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public List<PersonSummary> findActiveEmployeesInDepartment(
            String departmentNumber) {

        return repository.searchSummaries(
                departmentNumber, "employee", 100);
    }
}
```

The abstraction boundary stays clean: the **service** defines business requirements, while the **repository** owns LDAP query details. This makes it easy to unit-test the service with a mock repository without spinning up a JNDI context.

### What configuration does Spring Data need to compose the fragment?

Typically the project needs repository scanning for the package containing the repository interface, a `ContextSource`, and appropriate template configuration. Illustrative package-location example:

```java
package example.directory.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
        basePackages = "example.directory.repository")
public class DirectoryRepositoryConfiguration {
}
```

To connect to LDAP in a real environment, the application also needs `LdapContextSource` connection settings and an `LdapTemplate` bean as part of Spring LDAP's foundation, or suitable Spring Boot auto-configuration. **Adding `@EnableLdapRepositories` alone does not make LDAP connectivity work.**

For fragments, verify:

1. `DirectoryPersonRepository` extends `DirectoryPersonRepositoryCustom`.
2. `DirectoryPersonRepositoryCustomImpl` implements the exact method signatures from the custom interface.
3. The implementation class resides where Spring Data can discover it based on package, postfix, and repository configuration.
4. A valid `LdapTemplate` bean is available for constructor injection.
5. There are no duplicate implementations with conflicting names or ambiguous bean identifiers.

In certain configurations or Spring Data versions, fragment beans can be registered or named explicitly. **Verify naming rules against your project's Spring Data version** instead of assuming any class ending in `Impl` is wired automatically.

## 9. When Should You Use `@Query` Instead of a Custom Fragment?

A relatively fixed filter can be expressed with a declared query without writing a separate Java class. Before using it, verify **which `@Query` capabilities and parameter syntax your Spring Data LDAP version supports**; do not copy SQL/JPA syntax over to LDAP.

Use a declared query if:

- Conditions are relatively short and stable.
- Only a few parameter values need to be passed.
- You do not need custom `SearchControls`, non-standard DTOs, or specialized controls.
- The team prefers keeping query configuration centralized on the interface.

Use a fragment if:

- Multiple optional criteria require building valid filters dynamically across branches.
- You need to validate inputs and enforce **search-limit policies** in one place.
- You want a custom mapper or need to transform diverse result types.
- You need control over scope, time limit, count limit, or server controls.
- You want to isolate a complex LDAP read strategy into an easily testable module.

A custom repository is **not inherently faster** than a query method or `@Query`. Performance depends on the final LDAP filter, base/scope, indexes, result count, network, and server. The primary benefit of a fragment is **expressiveness and control over logic**.

## 10. When Custom Repositories Must Handle Large Datasets

Searching for 100 results for a UI and scanning 100,000 entries for synchronization are very different problems.

### Do not collect every result into a single `List`

The earlier example returned `List<PersonSummary>` because `maxResults` was tightly bounded. If you need to scan an entire branch, a single list grows in memory linearly with the entry count.

You can use `LdapTemplate`'s **`NameClassPairCallbackHandler`** to process results one at a time:

```java
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.NameClassPairCallbackHandler;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] { "uid" });

// The fragment can accept a Consumer or a dedicated sink interface.
// This illustrates the processing part, assuming ldapTemplate is configured.
ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        (NameClassPairCallbackHandler) pair -> {
            SearchResult result = (SearchResult) pair;
            // Process this entry immediately; do not accumulate into an unbounded list.
            processOneResult(result);
        });
```

In the snippet above, `processOneResult` is a placeholder business function. In real implementations, avoid buffering `SearchResult` or mapped objects in an unbounded queue. If the downstream consumer is slow, use bounded batches and backpressure.

**A callback does not solve the LDAP server's size limit on its own.** It only eliminates client-side accumulation of all results.

### Paged Results Control

For servers supporting Simple Paged Results (RFC 2696), the fragment can coordinate paging through an appropriate Spring LDAP API, such as `PagedResultsDirContextProcessor` when supported by your library version. Each page is processed and released before fetching the next page.

In particular:

- **Page size** is the requested number of entries per page, not a guarantee the server always returns that exact count.
- **The cookie** comes from the server; never fabricate or edit it.
- Paging does not provide a consistent snapshot by default while the directory is changing.
- Avoid unsafely sharing a stateful paging context across multiple requests or threads.
- When a scan is interrupted, report it as **incomplete** and provide an appropriate reconciliation or rerun mechanism.

If the feature is simply a small bounded search, do not overcomplicate the repository with paging before there is a real requirement.

## 11. Security in Custom Repositories

A custom implementation receives inputs from the business layer, yet it must never assume every value is trustworthy.

| Risk | Mitigation |
| --- | --- |
| Concatenating raw input into filters | Use `EqualsFilter`, `AndFilter`, `LdapQueryBuilder`, or parameterized filters |
| Blank inputs triggering full-DIT searches | Validate inputs and restrict base/scope per business rules |
| Excessive count/time limits | Enforce server/client thresholds and reject requests exceeding policy |
| Input is a concatenated DN string | Use `LdapNameBuilder`/`Rdn` and restrict allowed branches |
| Overly broad LDAP account privileges | Grant least-privilege read/write rights for the feature |
| Simple bind without TLS | Use LDAPS/StartTLS and verify certificates/hostnames |
| Logs containing full entries or credentials | Log only diagnostic metadata; minimize personal data |
| Client assumes results are complete | Account for size/time limits, referrals, ACLs, and paging |
| Fragment issues repeated per-entry LDAP searches | Reduce N+1 queries; use indexed filters and appropriate batching |

**Custom repositories do not replace LDAP ACLs.** Both framework-provided query methods and custom methods access the server under the bind identity's permissions. The application must verify who is authorized to invoke the search/read operation, while the server enforces actual permissions on entries and attributes.

### Note on controlling returned data

If the UI only needs `uid` and `cn`, do not automatically return attributes like `memberOf`, `mail`, `telephoneNumber`, or other sensitive data. Compact projections and mappers reduce bandwidth, memory, and exposure of unnecessary information.

## 12. Testing Custom Fragments

A major strength of fragments is that the implementation can be tested **independently of the repository proxy**, while Spring Data's fragment composition can be verified via integration tests.

### Test 1: filters must escape input data

`EqualsFilter` should be used for exact search values. Filter encoding can be unit-tested on its own:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterConstructionTest {
    @Test
    void combinesConditions() {
        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter(
                "objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter(
                "departmentNumber", "D01"));

        assertEquals(
                "(&(objectClass=inetOrgPerson)(departmentNumber=D01))",
                filter.encode());
    }

    @Test
    void escapesSpecialInputAsValue() {
        EqualsFilter filter = new EqualsFilter(
                "uid", "a*)(uid=*)");

        String encoded = filter.encode();

        // The raw injected filter string is no longer present verbatim.
        assertFalse(encoded.contains("a*)(uid=*)"));
    }
}
```

**Limitation of this test:** It only tests the filter builder; it does not prove that the server has indexes, that search results match the schema, or that the account has permissions. For specialized filters and server compatibility, LDAP integration tests are required.

### Test 2: validate before sending queries

You can instantiate the fragment with a mock `LdapTemplate` and verify that rejected inputs never call LDAP:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryPersonRepositoryCustomImplTest {

    private final LdapTemplate ldapTemplate = mock(LdapTemplate.class);

    private final DirectoryPersonRepositoryCustomImpl fragment =
            new DirectoryPersonRepositoryCustomImpl(ldapTemplate);

    @Test
    void rejectsEmptyCriteria() {
        assertThrows(
                IllegalArgumentException.class,
                () -> fragment.searchSummaries(null, " ", 20));

        verifyNoInteractions(ldapTemplate);
    }

    @Test
    void rejectsExcessiveLimit() {
        assertThrows(
                IllegalArgumentException.class,
                () -> fragment.searchSummaries("D01", null, 10000));

        verifyNoInteractions(ldapTemplate);
    }
}
```

These tests require no directory server, run fast, and protect limit policies. For the happy path, you can mock `LdapTemplate.search(...)`, capture the filter and `SearchControls`, and verify scope, requested attributes, count limit, and null-safe mapping.

### Test 3: fragment wiring into the repository proxy

Integration tests should boot a Spring context with repository scanning, an `LdapTemplate` bean, and a test LDAP server. Then inject `DirectoryPersonRepository` and call `searchSummaries(...)` **through the main interface**. Verify:

1. Spring discovers and wires `DirectoryPersonRepositoryCustomImpl`.
2. Inputs with two criteria return only entries matching both.
3. Omitting one criterion still builds a valid filter.
4. Search stays within the expected base and scope.
5. DTO results contain valid `uid`, `cn`, and `departmentNumber` values.
6. No results are returned when the account lacks permission to view that data.
7. Size/time limits and connection errors are not misinterpreted as "no users found".

**You do not need to connect to production LDAP for testing.** Use a test server or embedded directory with appropriate schema and ACLs, synthetic data, and safe cleanup.

## 13. Common Project Pitfalls

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Custom method fails saying no implementation exists | Fragment not wired due to wrong name, package, or config | Check `DirectoryPersonRepositoryCustomImpl` and repository scanning |
| Spring fails to instantiate fragment | Missing `LdapTemplate` bean or other dependency | Check Spring context configuration |
| Two identical fragment implementations exist | Bean ambiguity, duplicate names/postfixes | Use distinct naming, packages, and explicit registration |
| Searched by Java property name, but LDAP filter doesn't match | Used `fullName` instead of `cn` in direct filter | Distinguish Java names in entity from LDAP names in filters |
| Unexpected results returned | Missed a condition or used overly broad scope | Inspect `AndFilter`, base, scope, and inputs |
| No results even though entry exists | Wrong base, ACLs, filter, or `objectClass` | Cross-check actual DN and LDAP server |
| Search returns exactly 200 entries even though more exist | `setCountLimit(200)` | Intentional cap; use paging when business needs more |
| Simple query method is slow | Unindexed filter or broad scope | Profile server performance; custom fragments don't automatically speed up queries |
| DTO is missing attributes | Projection didn't request field, ACLs, or entry lacks value | Check `setReturningAttributes`, schema, and permissions |
| Processed several results then failed | Size/time limit or downstream consumer error | Do not report completion; distinguish written vs. unwritten results |
| Used `@Transactional`, yet LDAP does not roll back | Database transactions do not cover LDAP automatically | Design error handling, retry/idempotency, and recovery strategies |

## 14. Practice Exercise

Suppose a test LDAP server has base DN `dc=example,dc=org`, branch `ou=people`, and entries:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
employeeType: employee
departmentNumber: D01

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: binh
cn: Binh Tran
sn: Tran
employeeType: contractor
departmentNumber: D01

dn: uid=chi,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: chi
cn: Chi Le
sn: Le
employeeType: employee
departmentNumber: D02
```

The LDIF entries above are abbreviated for readability; when loading into a real server, ensure attributes and object classes satisfy the server's schema (such as the `objectClass` inheritance chain and required attributes).

**Exercise A – Initial query method.** Create `DirectoryPersonRepository` with a method searching by `fullName`. Test against the sample data and note the limitations when admins need to search by multiple optional criteria.

**Exercise B – Custom fragment.** Create `DirectoryPersonRepositoryCustom` and `DirectoryPersonRepositoryCustomImpl`. Use `AndFilter` and `EqualsFilter` to build a filter on department and employee type; return only `PersonSummary`.

**Exercise C – Verifying search rules.** Run `searchSummaries("D01", "employee", 20)`, expecting only user `an`. Run `searchSummaries("D01", null, 20)`, expecting `an` and `binh` if ACLs allow.

**Exercise D – Limits.** Try `searchSummaries(null, null, 20)` and `searchSummaries("D01", null, 5000)`; verify the application rejects them before sending an LDAP search.

**Exercise E – Testing.** Write tests for filter escaping, input validation, the repository proxy, and real LDAP data. Check that the search base relative to `ContextSource` does not duplicate `dc=example,dc=org`.

**Exercise F – Extension.** Add conditions for account type and OU branch based on application permissions, without letting arbitrary inputs select base DNs outside allowed branches. If thousands of results are needed, design pagination or streaming rather than raising `maxResults` indefinitely.

### Self-Check Questions

**Question 1.** When should you create a custom repository instead of a query method?

**Answer:** When a query requires dynamic logic, multiple optional criteria, special scope/limits/controls, custom DTO mapping, or is hard to express and maintain with simple derived methods.

**Question 2.** If `DirectoryPersonRepository` extends `DirectoryPersonRepositoryCustom`, what should the implementation be named under the default fragment convention?

**Answer:** `DirectoryPersonRepositoryCustomImpl` — the fragment interface name plus the `Impl` suffix. Ensure the package and scanning configuration match.

**Question 3.** Between query method `findByFullName` and filter `(cn=An Nguyen)`, how do `fullName` and `cn` differ?

**Answer:** `fullName` is the Java property name on the entity; `cn` is the LDAP server attribute type. The `@Attribute(name = "cn")` annotation maps between them.

**Question 4.** Does `AndFilter` automatically create indexes on the LDAP server?

**Answer:** No. It only constructs a safe LDAP filter. Indexes and query optimization are handled by the directory server.

**Question 5.** Is `setCountLimit(200)` a paging mechanism?

**Answer:** No. It is a client-side result count limit; there is no cookie to fetch the next page. Paging requires protocol controls and server support.

**Question 6.** When a search returns 200 results—exactly equal to the threshold—can you conclude there are only 200 matching entries?

**Answer:** No. More entries may exist, but the client hit the cap. Check business requirements and support paging when needed.

**Question 7.** Can a custom repository read LDAP attributes that the bind account is blocked from viewing by ACLs?

**Answer:** No. Both Spring Data LDAP and `LdapTemplate` remain subject to server ACLs. Custom code cannot bypass LDAP permissions.

**Question 8.** Why should you unit-test a fragment separately from the LDAP server before running integration tests?

**Answer:** Unit tests verify validation, filter construction, and limits rapidly; integration tests verify Spring fragment wiring, schema, ACLs, and real server results.

## Key Takeaways

**Custom repositories are how you extend Spring Data LDAP when query methods can no longer express data access requirements.** Create a fragment interface, a convention-compliant implementation, and have the main repository extend that fragment. Inside the implementation, use `LdapTemplate` and filter builders to construct dynamic conditions safely, apply appropriate base/scope/attributes/count/time limits, and return tailored DTOs. Custom repositories keep code maintainable and testable, yet they do not replace the directory server's LDAP schema, ACLs, TLS, indexes, paging, or error-handling policies.
