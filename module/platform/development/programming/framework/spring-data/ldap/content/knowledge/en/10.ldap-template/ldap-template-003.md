# Searching by Base and Filter with LdapTemplate

An enterprise LDAP directory can hold tens of thousands of entries: employees, contractors, groups, devices, and organizational units. When a Java application needs to find an employee by `uid` or list users in a department, the important question is not only **which attributes to filter on** but also **which branch to start searching from and how many levels deep to go**.

In Spring LDAP, `LdapTemplate.search(...)` solves this by combining **search base**, **search scope**, **LDAP filter**, and **mapper**. The `SPRING_DATA_LDAP` module uses Spring Data LDAP for repositories and mapping entries to Java objects, while also needing `LdapTemplate` when direct control over an LDAP query is required. This lesson belongs to the **LdapTemplate** chapter and focuses on **Searching by base and filter**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read an LDAP tree and distinguish between **entry DN**, **connection base DN**, and **per-query search base**.
- Understand search scopes `OBJECT`, `ONELEVEL`, and `SUBTREE` and determine the corresponding entry sets.
- Write LDAP filters using equality, presence, substring, AND, OR, and NOT.
- Use `LdapQueryBuilder` to build queries with base, scope, returned attributes, limits, and filters.
- Call `LdapTemplate.search(query, mapper)` to transform directory data into Java DTOs.
- Prevent LDAP injection when search values come from users, while distinguishing filter escaping from DN escaping.
- Test base/scope/filter behavior against an LDAP directory with deterministic fixtures.

## 2. Mental Model: search = base + scope + filter

In LDAP, entries are stored in a tree, each with a **Distinguished Name (DN)**. For example:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=contractors
│       └── uid=hoa
└── ou=groups
    └── cn=developers
```

Lan's full DN:

```text
uid=lan,ou=people,dc=example,dc=org
```

Hoa's full DN:

```text
uid=hoa,ou=contractors,ou=people,dc=example,dc=org
```

An LDAP search is described by these key components:

| Component | Example | Role |
|---|---|---|
| **Base DN** | `ou=people,dc=example,dc=org` | Starting point for the search in the tree. |
| **Search scope** | `ONELEVEL` | Determines whether to search only the base, direct children, or the entire subtree. |
| **LDAP filter** | `(&(objectClass=inetOrgPerson)(sn=Nguyen))` | Condition an entry must satisfy. |
| **Attributes to return** | `uid`, `cn`, `mail` | Selects the attributes the client needs to read. |
| **Count/time limits** | 100 entries, 3000 ms | Bounds the search work on the client/server side as configured. |

The basic logic can be viewed as:

```text
Evaluated entry set = entries within search base + scope
Results             = entries in the evaluated set matching the LDAP filter
Returned data       = attributes requested by the client and permitted to read
```

The search base and filter handle two different responsibilities. The filter `(uid=lan)` will not find Lan if the search base is only under `ou=groups`. Conversely, a broad base like `dc=example,dc=org` with only `(objectClass=*)` can cause an overly large query and return excessive unnecessary data.

## 3. A Sample LDAP Dataset for Practice

The entries below describe the example tree in LDIF format:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
mail: minh@example.org

dn: ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: contractors

dn: uid=hoa,ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: hoa
cn: Hoa Nguyen
sn: Nguyen
mail: hoa@partner.example.org

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
```

The `inetOrgPerson` entries in the example have inherited object classes and the two required `person` attributes `cn` and `sn`. Real schemas may differ, especially when working with Active Directory or extended schemas.

With the fixture above, a query to "find all `inetOrgPerson` entries with `sn=Nguyen` in the `ou=people` subtree" must return **Lan and Hoa**, because Hoa resides under `ou=contractors`, which is still part of the `ou=people` subtree. Choosing `ONELEVEL` from `ou=people` returns only Lan.

## 4. Base DN: Physical Location and Relative Location

### 4.1. Entry DN vs. Search Base

Three related but distinct values:

- **Entry DN:** `uid=lan,ou=people,dc=example,dc=org`, uniquely identifying the entry in the tree.
- **Connection base DN:** for example `dc=example,dc=org`, the root configured on `ContextSource`.
- **Search base:** for example `ou=people`, the query starting location calculated **relative to the connection base** when using Spring LDAP with a `ContextSource` that sets a base.

If the Spring Boot application uses:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

then for example:

```java
query().base("ou=people")
       .where("uid").is("lan");
```

searches in the physical branch `ou=people,dc=example,dc=org`. Only write `base("ou=people")` when `ContextSource` already has base `dc=example,dc=org` configured.

If the connection **does not configure a base**, the search base must match the directory's naming context, e.g., `ou=people,dc=example,dc=org`. Do not repeat `dc=example,dc=org` in the query when `ContextSource` already sets a base, as that can produce an invalid DN.

### 4.2. An Empty Base Is Not Always the Root of the Entire Directory

In `LdapQueryBuilder`, the default base is an empty DN. If `ContextSource` has base `dc=example,dc=org`, an empty base usually points to **that configured branch itself**. It does not automatically allow querying every naming context in the directory.

In Active Directory or directories with multiple naming contexts, choosing the right base also depends on root DSE, domain partitions, access rights, and topology. Always verify against the real server configuration.

### 4.3. What If the Base Does Not Exist?

Querying under `ou=unknown,dc=example,dc=org` may result in a `noSuchObject`/`NameNotFoundException` error or be handled according to the relevant Spring LDAP configuration. Do not assume **every** search with a wrong base returns an empty list. Test the behavior in the target environment and log errors to distinguish configuration mistakes from filters with no matches.

## 5. Search Scope Controls Depth

Spring LDAP provides the `org.springframework.ldap.query.SearchScope` enum containing:

| Scope | Entries Evaluated When base = `ou=people` | When to Use |
|---|---|---|
| `OBJECT` | Only the `ou=people` entry | Check a single entry at the base against a filter. |
| `ONELEVEL` | **Direct child** entries: Lan, Minh, branch `ou=contractors` | List entries directly under an OU without going deeper. |
| `SUBTREE` | Base, Lan, Minh, `ou=contractors`, and Hoa | Search across the entire subtree. |

Diagram:

```text
ou=people                    <-- OBJECT: only this entry
├── uid=lan                  <-- visible to ONELEVEL
├── uid=minh                 <-- visible to ONELEVEL
└── ou=contractors           <-- visible to ONELEVEL
    └── uid=hoa              <-- visible to SUBTREE, not visible to ONELEVEL
```

Java example:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery directChildren = query()
    .base("ou=people")
    .searchScope(SearchScope.ONELEVEL)
    .where("objectClass").is("inetOrgPerson");

LdapQuery allDescendants = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson");
```

On the sample data, `directChildren` finds Lan and Minh; `allDescendants` finds Lan, Minh, and Hoa. The `ou=people` entry itself does not have `objectClass=inetOrgPerson`, so it does not match the filter even though `SUBTREE` evaluates the base.

`LdapQueryBuilder` and `LdapTemplate` use `SUBTREE` as the default scope in common configurations; **explicitly specify the scope** when business logic requires searching only one level or restricting the search area. Searching an entire subtree from the root can be resource-intensive.

## 6. LDAP Filters: Condition Expressions on Entries

LDAP filters per RFC 4515 use parenthesized prefix syntax. Common patterns:

| Filter | Meaning |
|---|---|
| `(uid=lan)` | Attribute `uid` equals `lan`. |
| `(mail=*)` | Entry **has** the `mail` attribute (presence). |
| `(!(mail=*))` | Entry **does not have** the `mail` attribute. |
| `(cn=Lan*)` | `cn` value starts with `Lan`. |
| `(mail=*@example.org)` | `mail` value ends with `@example.org`. |
| `(&(objectClass=inetOrgPerson)(sn=Nguyen))` | Both of class `inetOrgPerson` and has `sn=Nguyen`. |
| `(|(uid=lan)(uid=minh))` | Has `uid=lan` **or** `uid=minh`. |
| `(!(sn=Nguyen))` | Negates condition `sn=Nguyen`; still account for matching rules and missing attributes. |

`&` is AND, `|` is OR, and `!` is NOT. `*` can be a wildcard or part of a presence filter. An LDAP attribute value can be **multi-valued**; an equality condition matches if any of its valid values satisfies the condition.

### 6.1. Filters and Schema Are Tightly Coupled

The filter `(sn=Nguyen)` searches the LDAP attribute `sn`, **not the Java property named `surname`**. If an entity is mapped as:

```java
@Attribute(name = "sn")
private String surname;
```

then a repository can declare `findBySurname("Nguyen")`, whereas when writing an `LdapTemplate` filter directly, you must use the LDAP attribute name `sn`.

`objectClass` helps narrow down entry types, but do not assume every LDAP system uses `inetOrgPerson`. For example, Active Directory typically has a different schema. Each attribute's matching rule determines case sensitivity, whitespace normalization, and other comparison behavior; do not assume SQL rules apply.

## 7. Configuring LdapTemplate for Searching

In a Spring Boot project using Spring Data LDAP, the Maven dependency is typically:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

`LdapTemplate` belongs to **Spring LDAP** and sits underneath Spring Data LDAP's repository mechanism. With appropriate Spring Boot configuration, `LdapTemplate` can be injected to run searches. If the project declares `ContextSource` manually, you can register the bean as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryLdapConfiguration {
    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

The snippet only illustrates manual configuration. If Spring Boot already provides an `LdapTemplate` bean, do not register a duplicate.

In real environments, use LDAPS or StartTLS, verify certificate chains/hostnames, manage bind passwords via a secret manager, and grant least-privilege read permissions. Exact `spring.ldap.*` properties and bean configuration depend on the Boot version and directory setup.

## 8. Your First Query: Searching by Base and uid

A clean and safe way to use `LdapTemplate.search` is to build an `LdapQuery` first and then pass a mapper.

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonSearchService {

    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> namesByUid(String uid) {
        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }
}
```

In this snippet:

1. `base("ou=people")` limits the starting location, relative to the `ContextSource` base.
2. `ONELEVEL` searches only direct child entries of `ou=people`.
3. The filter combines `(objectClass=inetOrgPerson)` and `(uid=<value>)`.
4. `AttributesMapper<String>` reads the `cn` attribute of each matching entry to produce the return data.
5. `search(...)` returns **`List<String>`**: an empty list if there are no matches, or a multi-element list if multiple entries match.

When calling `namesByUid("lan")` against the fixture above, the result is `["Lan Nguyen"]`. Calling `namesByUid("hoa")` returns an empty list because Hoa is one level deeper; changing `ONELEVEL` to `SUBTREE` will include Hoa.

**Note:** the example assumes matching `inetOrgPerson` entries all have `cn`, which is normally true for the `person` schema. With other directories or special data, the mapper must handle attributes hidden by access permissions.

## 9. Combining Base, Scope, Filter, and Attributes in One Query

A real-world requirement often needs more than one attribute: returning employee ID, name, and email for people with surname `Nguyen`.

Using a Java 17+ DTO:

```java
public record PersonSummary(
    String uid,
    String fullName,
    String email
) {}
```

Building the query:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonDirectorySearch {

    private final LdapTemplate template;

    public PersonDirectorySearch(LdapTemplate template) {
        this.template = template;
    }

    public List<PersonSummary> bySurname(String surname) {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(100)
            .timeLimit(3000)
            .where("objectClass").is("inetOrgPerson")
            .and("sn").is(surname);

        return template.search(
            q,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    text(attrs, "uid"),
                    text(attrs, "cn"),
                    text(attrs, "mail")
                )
        );
    }

    private static String text(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return value == null ? null : value.get().toString();
    }
}
```

Key points to understand:

- `attributes("uid", "cn", "mail")` asks the server to return only the attributes needed for display. The filter is still evaluated on `sn` and `objectClass` even though they are not in the returned attribute list.
- `countLimit(100)` caps the number of entries received within `SearchControls`; the directory may also enforce a lower limit.
- `timeLimit(3000)` specifies the search time limit in milliseconds for this mechanism; it is **not the same** as the TCP connection timeout.
- `text(attrs, ...)` returns `null` when the server omits an attribute, which may happen because it does not exist, due to ACLs, or server policy. DTO/API designs must handle missing values explicitly.
- `SUBTREE` with filter `(sn=Nguyen)` returns Lan and Hoa from the fixture, excluding Minh because `sn=Tran`.

If the application uses an older Java version without `record` support, replace `PersonSummary` with a regular DTO class. `@Entry` mapping is unnecessary when only using `AttributesMapper` to fetch a few attributes.

## 10. Building AND, OR, and Presence Filters

### 10.1. AND Across Multiple Attributes

To find a person with `sn=Nguyen` and `uid=lan`, use:

```java
LdapQuery bySurnameAndUid = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("sn").is("Nguyen")
    .and("uid").is("lan");
```

Semantically equivalent condition:

```text
(&(objectClass=inetOrgPerson)(sn=Nguyen)(uid=lan))
```

### 10.2. OR Between Two Choices

To find a person with `uid=lan` or `uid=minh`:

```java
LdapQuery selectedPeople = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("uid").is("lan")
    .or("uid").is("minh");
```

Equivalent filter:

```text
(|(uid=lan)(uid=minh))
```

When you need complex grouping such as `(A OR B) AND (C OR D)`, do not rely on long repository method names or guessing precedence. Build a structured filter with Spring LDAP's filter API or use a parameterized filter format, and test the boundary cases.

### 10.3. Finding Entries That Have an Attribute

To find entries with `mail`:

```java
LdapQuery withMail = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("mail").isPresent();
```

This is the presence filter `(mail=*)`, **not** a condition that `mail` equals the string `"*"`. To query entries without `mail`, you can use an explicit filter `(!(mail=*))` when appropriate:

```java
LdapQuery withoutMail = query()
    .base("ou=people")
    .filter("(!(mail=*))");
```

In real data, a missing attribute may occur because the server does not store it or because permissions prevent the client from reading it; inspect ACLs and schema to interpret results accurately.

## 11. Searching with Filter Strings: When to Use and Risks

`LdapTemplate` also has overloads accepting a string base and string filter:

```java
List<String> names = ldapTemplate.search(
    "ou=people",
    "(&(objectClass=inetOrgPerson)(uid=lan))",
    (AttributesMapper<String>) attrs ->
        attrs.get("cn").get().toString()
);
```

This is reasonable for **completely static filters**. However, never take user input and concatenate it directly into filter syntax:

```java
// UNSAFE: userInput may contain LDAP syntax characters.
String unsafe = "(uid=" + userInput + ")";
```

Characters such as `*`, `(`, `)`, backslash, and null byte have special roles in LDAP filters (RFC 4515). Direct concatenation can allow input to alter the search meaning or cause **LDAP injection**.

For example, a literal value `"lan*"` should be treated as data in an equality query. If concatenated improperly, `(uid=lan*)` means "every uid starting with lan" instead of matching an exact `uid` containing `*`.

### 11.1. Safe Approach with the Query Builder

```java
LdapQuery safe = query()
    .base("ou=people")
    .where("uid").is(userInput);
```

The builder constructs the filter from a fixed attribute and handles value encoding properly, without requiring you to manually add parentheses or escape characters.

### 11.2. Parameterized Filter Formatting

When an explicit filter structure is needed, `LdapQueryBuilder.filter(String, Object...)` accepts a parameterized template string and escapes parameter values:

```java
LdapQuery safeFilter = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .filter("(&(objectClass=inetOrgPerson)(uid={0}))", userInput);
```

`{0}` is replaced with the value encoded according to the API's LDAP filter rules. **Pass only data** through parameters; never let users control attribute names, logical parentheses, raw filter fragments, or arbitrary bases.

You can also construct object-based filters using `AndFilter`, `EqualsFilter`, and related Spring LDAP APIs. These work well when there are many optional conditions; design grouping explicitly and avoid passing unencoded input strings into patterns.

### 11.3. Intentional Substring Searches

The LDAP filter `(mail=*@example.org)` is a suffix query with a leading wildcard. This differs from the equality query `(mail=\2a@example.org)` where `*` is part of the value.

If you need to search by a user-supplied suffix, keep the wildcard fixed in **trusted syntax** and pass the suffix as a parameter:

```java
LdapQuery byDomain = query()
    .base("ou=people")
    .filter(
        "(&(objectClass=inetOrgPerson)(mail=*{0}))",
        "@example.org"
    );
```

In this example `*@example.org` implements searching for emails belonging to the specified domain. With arbitrary API input, restrict allowed domains, check length, and enforce access control. Queries with leading wildcards can be difficult to index; evaluate performance before using them on large directories.

### 11.4. Filter Escaping Differs from DN Escaping

Filters use RFC 4515 syntax; DNs use RFC 4514 syntax and rules. When building a DN from dynamic values, use an API like `LdapNameBuilder` rather than substituting a filter-encoding function:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name entryDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", userInput)
    .build();
```

This is an example of building a DN within the same expected hierarchy, not a way to let users choose arbitrary OUs. For searches, keep the base in an allowlist or application configuration, and treat untrusted input strictly as condition values.

## 12. Searching with Name, SearchControls, and ContextMapper

`LdapQueryBuilder` covers most common needs. To understand the underlying API, you can use the `search(base, filter, searchScope, attrs, mapper)` overload:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;

List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    SearchControls.ONELEVEL_SCOPE,
    new String[] {"cn"},
    (AttributesMapper<String>) attrs ->
        attrs.get("cn").get().toString()
);
```

This uses JNDI's `SearchControls.ONELEVEL_SCOPE` directly. `LdapQueryBuilder` is easier to read when there are multiple options and dynamic filter values. When you need access to an entry's DN or context information, consider `ContextMapper<T>` instead of `AttributesMapper<T>`.

| Mapper | Input Data | Best Suited For |
|---|---|---|
| `AttributesMapper<T>` | `javax.naming.directory.Attributes` of the entry | Reading a few attributes into a lightweight DTO. |
| `ContextMapper<T>` | Context/adapter of the matched entry | Needing context information, DN, or more complex mapping. |
| Spring LDAP ODM (`find(query, Entity.class)`) | Entity with `@Entry`, `@Attribute`, `@Id` | Full domain object mapping from LDAP. |

**Important:** `AttributesMapper` does not receive the entry DN as a regular attribute. If you need entry identity, use `ContextMapper` or ODM and understand that the DN returned by the context may be relative to the configured base.

With Spring Data LDAP, a repository like:

```java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findBySurname(String surname);
}
```

fits fixed queries with well-mapped entities. `LdapTemplate` fits when you need to vary search base/scope, select specific attributes, build dynamic filters, or customize directory result handling.

## 13. Performance: Optimize the Base Before Optimizing the Mapper

A query with a narrow filter but an overly broad base can still force the LDAP server to evaluate many entries. Options to improve performance:

1. **Choose a base close to the target data:** `ou=people` instead of all of `dc=example,dc=org` when searching only for employees.
2. **Choose a sufficiently narrow scope:** `ONELEVEL` if users must sit directly under one OU; `SUBTREE` only when traversing child branches is genuinely required.
3. **Filter on suitable attributes:** prefer specific values like `uid`; check indexes/matching rules on the server.
4. **Limit returned attributes:** request only `uid`, `cn`, `mail` if the API does not need the entire profile.
5. **Set count/time limits:** `countLimit` and `timeLimit` are safety guardrails, not substitutes for good filter/base design.
6. **Use paging for large lists:** many servers impose their own result limits; use LDAP paging controls and compatible APIs when scanning large datasets. Do not assume every query supports `Pageable` like Spring Data JPA.
7. **Do not perform tree-wide searches for authentication:** credential verification belongs in a proper flow using Spring Security LDAP, bind permissions, and security policies.

Practical note: `countLimit` can cause results to be **truncated**, which does not mean the directory only contains that many entries. Therefore, never conclude "there are no more people" when a query is bounded by server or client limits.

## 14. Connection Security and Read Permissions

Even with safe filters, the LDAP connection still needs protection:

- Use **LDAPS or StartTLS** per directory policy and validate certificate chains/hostnames.
- Manage bind passwords with a secret manager or environment variables; never store secrets in source code.
- Grant the search account least privilege, avoiding queries against sensitive branches and attributes outside its scope.
- Control who can invoke search endpoints, especially since queries by name or email can expose the directory.
- Do not log full entries, password hashes, sensitive groups, or filters containing personal data.
- Limit input size and search traffic to prevent overloading the directory.

**Finding an LDAP entry is not user authentication.** `LdapTemplate.search` reads data using the currently bound identity; password verification, session creation, and application authorization are separate security flows.

## 15. Testing Base/Scope/Filter Against a Real Directory

Mocking `LdapTemplate` helps test how a service uses returned data, but **does not prove** that base, scope, filter, or matching rules behave correctly. Run integration tests against a dedicated directory loaded with the fixture from section 3.

Example JUnit 5/Spring Boot skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
class PersonSearchIntegrationTest {

    @Autowired
    private PersonSearchService service;

    @Test
    void oneLevelDoesNotReachNestedContractor() {
        assertThat(service.namesByUid("lan"))
            .containsExactly("Lan Nguyen");

        assertThat(service.namesByUid("hoa"))
            .isEmpty();
    }
}
```

Here, `ldap-test` must point to the test directory and fixture; `PersonSearchService` must be declared as a Spring bean or provided via test configuration. Scenarios to expand:

| Scenario | Expectation |
|---|---|
| Base `ou=people`, scope `ONELEVEL`, filter `(uid=lan)` | Returns Lan. |
| Same base/scope, filter `(uid=hoa)` | Does not return Hoa because she is one level deeper. |
| Base `ou=people`, scope `SUBTREE`, filter `(uid=hoa)` | Returns Hoa. |
| Base `ou=groups`, scope `SUBTREE`, filter `(uid=lan)` | Does not return Lan. |
| `(sn=Nguyen)` with `SUBTREE` | Returns Lan and Hoa, not Minh. |
| Filter `(mail=*)` in `SUBTREE` | Only entries having a matching `mail` attribute. |
| Equality search with input `lan*` | Not interpreted as a wildcard matching all UIDs starting with `lan`. |
| Using an account restricted to reading one branch | Results and errors follow server ACLs; do not infer across the whole directory. |
| Nonexistent search base | Confirm exception/empty behavior per actual configuration. |

Use isolated fixtures, deterministic data, clear test account permissions, and cleanup. For write/CRUD tests, do not assume JPA-style transaction rollback exists. Integration test outcomes also depend on schema and server implementation: OpenLDAP, embedded directories, and Active Directory can behave differently.

### 15.1. Testing Security Conditions

A test input set to verify with `where("uid").is(input)` or `filter(..., input)`:

- `lan`: returns Lan accurately.
- `lan*`: must not expand to `(uid=lan*)` when performing an equality search.
- Values containing `(` or `)`: must not inject filter structure.
- Values containing `\`: must not alter filter syntax due to missing escaping.
- Very long strings or strings violating business format: handled according to validation rules and API limits.

For infrastructure tests, simulate wrong certificates or lost connections only against a test directory. Never use production credentials or entries to test error responses or probe sensitive data.

## 16. Troubleshooting When Search Behaves Unexpectedly

| Symptom | Common Cause | What to Check |
|---|---|---|
| Lan is returned, Hoa is missing | `ONELEVEL` does not descend into `ou=contractors` | Check scope and DN tree; switch to `SUBTREE` if required. |
| Nobody returned despite existing data | Wrong search base or wrong attribute in filter | Compare `ContextSource` base and query base, and `sn`/`uid` names. |
| `NameNotFound` error during search | Base does not exist or DN constructed improperly | Check connection base, RDN, and directory path. |
| `AttributesMapper` fails when reading `mail` | Entry lacks `mail` or ACL hides the attribute | Check `attrs.get("mail")` before calling `get()`. |
| Input with `*` returns unexpectedly many people | Filter built by unescaped string concatenation | Use safe query builder/parameter binding and add injection tests. |
| OR/AND filter returns wrong set | Incorrect condition grouping logic | Rewrite explicit parenthesized grouping and test discriminating datasets. |
| Slow query on large tree | Overly broad base, deep `SUBTREE`, leading wildcard | Narrow base/scope, check indexes and filter types. |
| Missing entries in a large directory | Count/time limit or server size limit | Check LDAP results/limits; use paging controls if needed. |
| Search fails completely | TCP/TLS/bind/ACL error | Inspect the exception chain; never convert errors into an empty list. |

An empty search result does not always mean "user does not exist": you may be searching the wrong branch or the bind account may not have visibility under ACLs. Integration tests with thorough fixtures help distinguish many of these causes.

## 17. Practice Exercises

### Exercise 1 — Choosing the Right Scope

Given the tree in section 2, predict the results of three queries with the same filter `(objectClass=inetOrgPerson)` and base `ou=people`, using scopes `OBJECT`, `ONELEVEL`, and `SUBTREE` respectively. Explain why the `ou=people` entry itself does not appear in the results even though `SUBTREE` evaluates it.

### Exercise 2 — Writing Filters

Write filters for the following requirements:

1. People with `sn=Nguyen` and an existing `mail`.
2. People with `uid=lan` or `uid=minh`.
3. People of `inetOrgPerson` whose email ends with `@example.org`.
4. Entries without a `mail` attribute.

Identify which filter uses a wildcard, which is a presence filter, and how the object class condition is applied.

### Exercise 3 — From YAML to Search Base

An application uses `spring.ldap.base: dc=example,dc=org`. You want to find people inside `ou=contractors,ou=people`. Specify the `base(...)` argument to pass when using `LdapQueryBuilder`, and what happens if you repeat `dc=example,dc=org` in that base.

### Exercise 4 — Writing a Java Service

Write a service using `LdapTemplate.search` with the query builder to return `uid`, `cn`, and `mail` for people with surname `Tran`, considering only direct child entries under `ou=people`, with a limit of 50 results. The mapper must handle missing `mail`.

### Exercise 5 — Filter Safety

Analyze the risk of `"(uid=" + userInput + ")"` when input is `"lan*"` or contains parentheses. Refactor it to `query().where("uid").is(userInput)` and write integration tests proving it preserves equality matching.

## 18. Conclusion and References

When searching through `LdapTemplate`, determine **where to start (base)**, **how deep to search (scope)**, **what condition entries must meet (filter)**, and **which attributes to return (attributes)**. The base is normally relative to `ContextSource`; `ONELEVEL` differs importantly from `SUBTREE`; filters must use LDAP attribute names and safely encode input values. `LdapQueryBuilder` expresses these parts clearly, and `LdapTemplate.search` pairs them with a mapper to build a list of Java objects.

For Spring Data LDAP applications, repositories fit fixed entity queries, while `LdapTemplate` fits when you need custom base/scope selection, dynamic filters, and specific returned attributes. Test against a real directory to verify DNs, schema, permissions, query results, and performance.

Official references:

- [Spring LDAP – Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html)
- [Spring LDAP – Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP – `LdapQueryBuilder` API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html)
- [Spring LDAP – `LdapTemplate` API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP – `SearchScope` API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/SearchScope.html)
- [RFC 4515 – LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4511 – LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511)
