# Custom ContextMapper for Domain Models in Spring LDAP

Applications typically work with domain objects such as `DirectoryPerson`, `Group`, or `Employee`, whereas an LDAP directory service stores data as **entries** consisting of a DN and multiple attributes (`uid`, `cn`, `mail`, `telephoneNumber`, etc.). If service layers constantly manipulate `Attributes`, cast types, and check for `null`, business code becomes harder to read, harder to test, and tightly coupled to LDAP details.

In **Spring LDAP**, `ContextMapper<T>` is the extension point for converting an LDAP context into any Java object. This topic belongs to the **Resolvers and Accessors** chapter: you will build a custom mapper for a domain model, use it in `LdapTemplate.search` and `lookup`, map the DN along with single-valued and multi-valued attributes, define rules for missing data, and test it independently without a server.

## 1. From LDAP Entry to Domain Model

Suppose the directory stores a user as follows:

```ldif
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
```

At the application layer, we want a clearly structured object:

```text
DirectoryPerson
  relativeDn   = "uid=lan,ou=people"
  uid          = "lan"
  displayName  = "Lan Nguyen"
  email        = "lan@example.org"
  phoneNumbers = ["+84-28-1234-5678", "+84-90-123-4567"]
```

In this example, `ContextSource` is configured with base DN `dc=example,dc=org`, so `relativeDn` is the DN relative to that base. If the full DN is needed, it must be joined with the base using valid LDAP syntax or retrieved via the namespace-name API when the context provides that information.

Processing flow:

```text
LDAP server
    │ entry (DN + attributes)
    ▼
LdapTemplate.search(...) / lookup(...)
    │ creates a context for each entry
    ▼
ContextMapper<DirectoryPerson>
    │ reads DirContextOperations
    │ converts and validates data
    ▼
DirectoryPerson (Java domain model)
    │
    ▼
Service / API / UI
```

A mapper reused across multiple methods keeps field naming, `null` handling policies, and multi-valued attribute processing consistent.

## 2. How Do ContextMapper, AttributesMapper, and ODM Differ?

`ContextMapper<T>` defines the method:

```java
T mapFromContext(Object ctx) throws javax.naming.NamingException;
```

With the commonly used default `DefaultDirObjectFactory`, the `ctx` object is a `DirContextAdapter`, implementing `DirContextOperations`. From it, you can read both the attributes and the DN of the entry.

| Mechanism | Data Received by Mapper | When to Use |
| --- | --- | --- |
| `AttributesMapper<T>` | `javax.naming.directory.Attributes` | Only a few attributes are needed; DN/context is not required. |
| `ContextMapper<T>` | Object supplied by `DirObjectFactory`, typically `DirContextAdapter` | Need the **DN** and convenient attribute accessors. |
| `AbstractContextMapper<T>` | `doMapFromContext(DirContextOperations)` after automatically casting the context | Want to create a dedicated, strongly typed, reusable mapper class. |
| Spring LDAP **ODM** | Entity annotated with `@Entry`, `@Id`, `@Attribute`, etc. | Want declarative annotation-based mapping and object-directory management. |

`ContextMapper` gives you explicit control over data mapping, fitting domain models that should not carry LDAP annotations. `AbstractContextMapper` is very convenient with the default object factory; if a project configures a **custom `DirObjectFactory`** returning a different type, casting to `DirContextOperations` can throw `ClassCastException`. In that case, write a mapper matching the actual context type.

> **Design rule:** A mapper's job is to **convert one entry's data into one domain object**. Searching, authentication, authorization, LDAP writes, and orchestration belong in services or repositories.

## 3. Building an LDAP-Independent Domain Model

First, create a Java class representing only the data the application needs. The example below is compatible with Java 8 and later:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class DirectoryPerson {
    private final String relativeDn;
    private final String uid;
    private final String displayName;
    private final String email;
    private final List<String> phoneNumbers;

    public DirectoryPerson(
            String relativeDn,
            String uid,
            String displayName,
            String email,
            List<String> phoneNumbers) {
        this.relativeDn = Objects.requireNonNull(relativeDn);
        this.uid = Objects.requireNonNull(uid);
        this.displayName = displayName;
        this.email = email;
        this.phoneNumbers = Collections.unmodifiableList(
                new ArrayList<>(Objects.requireNonNull(phoneNumbers)));
    }

    public String getRelativeDn() {
        return relativeDn;
    }

    public String getUid() {
        return uid;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }

    public List<String> getPhoneNumbers() {
        return phoneNumbers;
    }
}
```

Characteristics of the model:

- Imports no Spring LDAP or JNDI classes; the business layer works strictly with plain Java types.
- Uses the field `relativeDn` to state clearly that this is a DN relative to the configured base, avoiding confusion with the full DN.
- `uid` is a required attribute under this example's rules; `displayName` and `email` allow `null` to distinguish missing data.
- `phoneNumbers` is an unmodifiable list from the caller's perspective; it does not retain references to temporary arrays or lists created by the mapper.

In a real system, field requirements must be grounded in both the LDAP schema **and** application business rules. For example, `mail` is not always mandatory in `inetOrgPerson`, and should not be assumed to always be present.

## 4. Writing the PersonContextMapper Class

`AbstractContextMapper<T>` implements `mapFromContext(Object)` and casts to `DirContextOperations`; the custom subclass only needs to override `doMapFromContext`.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

public final class PersonContextMapper
        extends AbstractContextMapper<DirectoryPerson> {

    @Override
    protected DirectoryPerson doMapFromContext(DirContextOperations ctx) {
        String uid = ctx.getStringAttribute("uid");
        if (uid == null || uid.trim().isEmpty()) {
            throw new IllegalStateException(
                    "LDAP entry is missing uid: " + ctx.getDn());
        }

        String[] phones = ctx.getStringAttributes("telephoneNumber");
        List<String> numbers = phones == null
                ? Collections.emptyList()
                : Arrays.asList(phones);

        return new DirectoryPerson(
                ctx.getDn().toString(),
                uid,
                ctx.getStringAttribute("cn"),
                ctx.getStringAttribute("mail"),
                numbers);
    }
}
```

With the LDIF above, the mapper produces a `DirectoryPerson` with `uid = "lan"`, `displayName = "Lan Nguyen"`, and two phone numbers.

### 4.1. Role of Each Accessor

| Accessor | Result in Example | Notes |
| --- | --- | --- |
| `ctx.getDn()` | `uid=lan,ou=people` | `Name` relative to the configured base; do not assume it is the full DN. |
| `ctx.getStringAttribute("uid")` | `"lan"` | Single value; returns `null` if the attribute is absent. |
| `ctx.getStringAttribute("cn")` | `"Lan Nguyen"` | Reads a single value; if the attribute is multi-valued, this will not retrieve all values. |
| `ctx.getStringAttributes("telephoneNumber")` | Array of two strings | Returns `null` if the attribute does not exist; an empty array is possible at the API level. |
| `ctx.getObjectAttributes("jpegPhoto")` | Object array, typically containing `byte[]` | Used for non-string data; do not coerce images into text. |
| `ctx.attributeExists("mail")` | `true` or `false` | Indicates whether the attribute is present in the **returned context**; does not confirm server state if the attribute was not requested. |

Converting the `telephoneNumber` array into a `List` is done only when the value is non-`null`. Standard multi-valued LDAP attributes **do not guarantee a business-meaningful order**, so element `[0]` should not be treated as the primary phone number unless the schema specifies it.

### 4.2. Why Validate Required Data?

An entry may lack a value because data is not yet synchronized, the server schema differs from expectations, the attribute was not requested, or ACLs restrict read access. The example chooses a **fail-fast** policy when `uid` is missing so it never silently produces an unidentifiable domain object.

Depending on business rules, you can choose another approach:

- For optional `mail`: allow `null` or model it as `Optional` at the model layer.
- For an absent multi-valued phone number: return an empty list per the API contract.
- For a missing required identifier `uid`: raise a data error; the service layer decides whether to abort the sync job, skip the entry and log the error, or retry after checking permissions.

Never fill in placeholder values like `"unknown"` for critical identifiers; doing so can cause key collisions or mislink users.

## 5. Reusing the Mapper in LdapTemplate.search

A key strength of `ContextMapper` is applying the same mapping rules to every entry returned by `LdapTemplate.search`.

```java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class PersonDirectoryRepository {
    private final LdapTemplate ldapTemplate;
    private final ContextMapper<DirectoryPerson> personMapper =
            new PersonContextMapper();

    public PersonDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findPeople() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .countLimit(100)
                .timeLimit(3_000)
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(query, personMapper);
    }
}
```

Assuming `ContextSource` has base DN `dc=example,dc=org`:

1. `base("ou=people")` selects a subtree **relative** to the configured base.
2. `searchScope(SearchScope.SUBTREE)` searches entries across the entire subtree.
3. `attributes(...)` requests the exact attributes used by the mapper. If `uid` is omitted, the mapper's required-field check can fail even though the entry has `uid` on the server.
4. `countLimit(100)` and `timeLimit(3_000)` cap query cost, though they do not guarantee completeness if there are more people than the limit or if the server enforces stricter quotas.
5. `where("objectClass").is("inetOrgPerson")` builds the filter via the query builder; this is safer than concatenating filters from user input.

The `search(query, personMapper)` method invokes the mapper **once per found entry** and returns `List<DirectoryPerson>`. When a mapper instance holds no internal state, reusing it across calls is recommended.

**Note:** If one entry causes the mapper to throw an exception, the search operation may abort without returning a complete list. For sync jobs requiring per-entry fault tolerance, design error checking, collection, and retry policies at the appropriate layer; do not catch all exceptions and return empty objects.

## 6. Looking Up an Entry by DN with the Same ContextMapper

When `uid` is known, the application can construct the DN of a specific entry using `LdapNameBuilder` and call `lookup`:

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

// Add inside PersonDirectoryRepository:
public DirectoryPerson findByUid(String uid) {
    if (uid == null || uid.trim().isEmpty()) {
        throw new IllegalArgumentException("uid must not be empty");
    }

    Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

    return ldapTemplate.lookup(
            dn,
            new String[] {"uid", "cn", "mail", "telephoneNumber"},
            personMapper);
}
```

For example, `findByUid("lan")` looks up the entry `uid=lan,ou=people,dc=example,dc=org` when `ContextSource` has base `dc=example,dc=org`. `LdapNameBuilder` handles special characters in RDN values; never concatenate `"uid=" + uid + ",ou=people"` directly from input.

Because the **same `personMapper`** is used, the object returned by `lookup` follows the exact same structure and missing-data rules as `search`.

### How Lookup Differs from Search When Nothing Is Found

| Scenario | `ldapTemplate.search(...)` | `ldapTemplate.lookup(dn, ...)` |
| --- | --- | --- |
| No matching entry | Typically returns an empty list. | Typically throws `org.springframework.ldap.NameNotFoundException` if the DN does not exist. |
| One matching entry | Returns a single-element list of domain objects. | Returns a single domain object. |
| Multiple matching entries | Returns a list (within query limits). | Looks up by **a single specific DN**, so multiple matches do not apply. |
| Required attribute missing in found entry | Mapper may throw a data error. | Mapper throws an error under the same rule. |

If you want to find **exactly one result by filter** (without knowing the DN), Spring LDAP also offers `searchForObject(query, mapper)`; it requires the result set to have exactly one element and throws `IncorrectResultSizeDataAccessException` otherwise.

## 7. Lambda ContextMapper or a Dedicated Mapper Class?

`ContextMapper<T>` is a functional interface, so for very simple mappings you can use a lambda:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> uidMapper = context -> {
    DirContextOperations ctx = (DirContextOperations) context;
    return ctx.getStringAttribute("uid");
};
```

However, for domain models with multiple fields, validation constraints, and data conversions, a dedicated `PersonContextMapper` class is usually preferable:

- **Reusability:** consistent mapping across searches, lookups, and other read workflows.
- **Isolation:** mapping logic is kept separate from filter construction, retries, and business logic.
- **Testability:** you can pass a mock/in-memory `DirContextAdapter` to test without network access.
- **Extensibility:** add number parsing, code normalization, or specialized conversions without editing every query.

Mappers should be **stateless**: do not store the current `DirContextOperations` in a shared field, retain `NamingEnumeration` instances, or depend on data from a prior entry. This makes the mapper safe when multiple threads share the repository.

## 8. Testing Mapping Without an LDAP Server

One of the clearest benefits of a custom `ContextMapper` is that mapping logic can be verified using in-memory JNDI data. The JUnit 5 example below can be added to a project with Spring LDAP and JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class PersonContextMapperTest {
    private final PersonContextMapper mapper = new PersonContextMapper();

    @Test
    void mapsDnAndMultiplePhoneNumbers() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");
        attrs.put("mail", "lan@example.org");

        BasicAttribute phones = new BasicAttribute("telephoneNumber");
        phones.add("+84-28-1234-5678");
        phones.add("+84-90-123-4567");
        attrs.put(phones);

        DirContextAdapter context = new DirContextAdapter(
                attrs, new LdapName("uid=lan,ou=people"));

        DirectoryPerson result = mapper.mapFromContext(context);

        assertEquals("uid=lan,ou=people", result.getRelativeDn());
        assertEquals("lan", result.getUid());
        assertEquals("Lan Nguyen", result.getDisplayName());
        assertEquals("lan@example.org", result.getEmail());
        assertEquals(2, result.getPhoneNumbers().size());
        assertTrue(result.getPhoneNumbers().containsAll(
                Arrays.asList("+84-28-1234-5678", "+84-90-123-4567")));
    }

    @Test
    void missingOptionalAttributesBecomeNullOrEmptyList() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "minh");

        DirContextAdapter context = new DirContextAdapter(
                attrs, new LdapName("uid=minh,ou=people"));

        DirectoryPerson result = mapper.mapFromContext(context);

        assertNull(result.getEmail());
        assertNull(result.getDisplayName());
        assertTrue(result.getPhoneNumbers().isEmpty());
    }

    @Test
    void missingRequiredUidIsRejected() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("cn", "Missing uid");

        DirContextAdapter context = new DirContextAdapter(
                attrs, new LdapName("cn=missing-uid,ou=people"));

        assertThrows(IllegalStateException.class,
                () -> mapper.mapFromContext(context));
    }
}
```

Notice we verify `phoneNumbers` with `containsAll` or set comparisons where appropriate: LDAP does not guarantee a meaningful ordering of multi-valued attributes, so tests should not hardcode which number comes first.

These are **mapper unit tests**; they do not prove that a real server has the expected schema, ACLs, search scope, or connectivity. Separate integration tests against a test LDAP server are needed to verify those aspects.

## 9. Common Mistakes When Designing a Custom Mapper

| Issue | Cause | Solution |
| --- | --- | --- |
| `ClassCastException` when casting context | Project replaced `DefaultDirObjectFactory` with a custom factory returning a different type. | Verify the context type and write a compatible `ContextMapper`; do not assume every factory returns `DirContextAdapter`. |
| `uid`/`mail` unexpectedly `null` | Attribute not returned by the server, hidden by ACLs, or genuinely absent. | Request the right attributes in the query, check schema and permissions; separate required vs. optional data. |
| Only one phone number retrieved | Used `getStringAttribute` on a multi-valued field. | Use `getStringAttributes` and handle the `null` case. |
| Wrong DN in domain object | Confused `getDn()` with the full DN. | Name the field `relativeDn`; manage the base DN via `ContextSource`. |
| Error when reading `jpegPhoto` | Attempted to coerce binary data into a string. | Use `getObjectAttributes` / `byte[]` and handle separately. |
| Mapper mixes in business logic or triggers extra LDAP calls | Mapping each entry causes additional queries; prone to N+1 and hard to test. | Keep the mapper focused on data transformation; let services decide on related lookups. |
| Using `memberOf` assuming it always exists | Attribute depends on the directory, may be operational/constructed, and depends on ACLs. | Only request/map when supported by the server; set defaults per application contract. |
| Mapper output is consistent but list is incomplete | `countLimit`, time limit, or server quota truncated the search. | Control limits and use pagination when fetching all results; the mapper does not control query completeness. |

### Be Careful with DNs and Attributes Containing Sensitive Values

A DN can contain usernames or internal identifiers; LDAP attributes can hold emails, phone numbers, permission groups, certificates, and credential data. Include only the fields the application genuinely needs in the domain model, and avoid logging the entire context or sensitive attributes. Authentication, LDAPS/StartTLS configuration, and LDAP read authorization belong in the connection layer and server policy, not in the mapper's responsibilities.

## 10. Extended Practice

Suppose an API requirement returns a list of users containing `uid`, `cn`, optional email, and multiple phone numbers.

1. Add an entry `uid=binh` without `mail` and `telephoneNumber` attributes. Use `PersonContextMapper` to confirm the domain object has a `null` email and an empty phone list.
2. Remove `"uid"` from the query's `attributes(...)` list. Observe the mapper detecting the missing required field; restore the attribute and compare.
3. Replace `LdapTemplate.search(...)` with `lookup(...)` when the DN is known, while keeping the same mapper instance. Verify both approaches produce an identical `DirectoryPerson` structure.
4. Test an entry containing two `telephoneNumber` values in reversed order. Assert content rather than element ordering.
5. If supported by the server, add an optional attribute such as `employeeNumber` to the model and mapper, and update the returning attributes. Write tests for both present and missing cases.
6. Simulate an entry missing `uid`. Decide the business policy: fail-fast or collect sync errors; avoid silently creating users without an identity.

**Self-assessment questions:**

- When is `ContextMapper<T>` a better fit than `AttributesMapper<T>`?
- Is `ctx.getDn()` the full DN or relative to the base?
- Why does `getStringAttributes("telephoneNumber")` require a `null` check?
- What happens if a query returns only `cn` while the mapper requires `uid`?
- Why might `AbstractContextMapper` not work with every `DirObjectFactory`?
- Why should a domain object not hold a `DirContextAdapter` directly?
- Can a unit test using `BasicAttributes` verify a real server's ACLs and TLS?

## 11. Key Takeaways

- `ContextMapper<T>` converts **each LDAP context into a domain object**; it is used with `LdapTemplate.search`, `lookup`, and similar retrieval APIs.
- With the default configuration, `ctx` is typically a `DirContextAdapter`; `AbstractContextMapper<T>` and `DirContextOperations` can be used to read the DN as well as single-valued and multi-valued attributes.
- `getDn()` returns a DN relative to the base; clearly distinguish it from the full DN when designing the domain model.
- Define policies for **required**, **optional**, and **multi-valued** fields; never infer server-side data state solely from returned attributes.
- Keep mapping logic in a stateless class, reuse it across search and lookup, and test independently with a mock `DirContextAdapter`.
- Custom mappers focus on transforming read data; authentication, TLS, filters, ACLs, paging, and entry writes belong to other layers of the application.

## References

- [Spring LDAP Javadoc — ContextMapper](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextMapper.html)
- [Spring LDAP Javadoc — AbstractContextMapper](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextMapper.html)
- [Spring LDAP Javadoc — DirContextAdapter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Javadoc — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP FAQ — Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html)
