# Extending Repositories with Custom Implementations Using LdapTemplate

## Learning Objectives

After this lesson, you will be able to:

1. Recognize when Spring Data LDAP's built-in CRUD and query methods are insufficient for business requirements.
2. Extend a repository using a **repository fragment** consisting of an interface and its dedicated implementation class.
3. Inject `LdapTemplate` via constructor injection and use the right `ContextSource`.
4. Build dynamic queries with `LdapQueryBuilder`, restrict base/scope/attributes, and avoid LDAP filter injection.
5. Choose how to map results: ODM entity, `AttributesMapper`, or `ContextMapper`.
6. Update a few attributes using `lookupContext()` and `modifyAttributes()` without overwriting the entire entry.
7. Understand how Spring Data discovers fragment implementations, handles multiple `LdapTemplate` beans, and resolves common wiring errors.
8. Test fragments against a real LDAP directory with schema, ACLs, and production-like data structures.

This lesson belongs to the **LDAP Repository** chapter of the `SPRING_DATA_LDAP` module. The module enables Java applications to access LDAP directory services via Spring Data LDAP repositories, map hierarchical entries to Java objects, understand DNs, `objectClass`, schema, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

Repositories allow the application layer to interact with the directory through an API close to the domain model. However, some business cases require specialized queries, returning projections, coordinating multiple LDAP steps, or modifying only a few attributes. In those cases, you can extend the repository with a fragment and use `LdapTemplate` for the specialized work.

## 1. When Is a Custom Repository Implementation Needed?

Suppose an application manages users in the branch:

```text
dc=example,dc=org
└── ou=people
    ├── uid=acct-1001
    ├── uid=acct-1002
    └── uid=acct-1003
```

A basic repository can support saving, lookup by ID, deletion, or declaring query methods:

```java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    Optional<PersonEntry> findByUid(String uid);
}
```

These operations fit when queries can be expressed via query derivation and entity mapping. Real-world requirements can be more complex:

- Finding users in a specific OU while returning only a subset of attributes to build a contact directory.
- Searching by multiple combined conditions with bounded scope and search timeout.
- Adding or removing a single `telephoneNumber` value while keeping remaining values intact.
- Checking whether a user exists within the application's managed scope.
- Executing domain-specific queries whose derived method names would become unreadable.
- Combining LDAP results with another service before returning to the application service.

A fragment groups these operations into the repository itself, keeping the business API clean while still using `LdapTemplate` for specialized LDAP work.

### 1.1. Distinguishing Extension Approaches

| Extension Approach | Scope | When to Use |
| --- | --- | --- |
| Derived query method | One simple query on a repository | When the method can be inferred from its name and mapping |
| Repository fragment | A reusable group of custom behaviors | Ideal for custom business logic on one or more repositories |
| Custom repository base class | Alters base behavior across many repositories | When modifying core operations across all configured repositories |
| Repository factory/customizer | Hooks into proxy creation | When customizing factory, advisors, listeners, or metadata |

In this lesson we use **repository fragments**. This is the model recommended by Spring Data for custom repository implementations. The legacy pattern placing all logic inside a `PersonRepositoryImpl` class can be confusing and has been superseded by the fragment-based model.

### 1.2. Architecture After Extension

```mermaid
flowchart TD
    A["Application Service"] --> B["PersonRepository proxy"]
    B --> C["LdapRepository base fragment"]
    B --> D["PersonDirectoryOperations fragment"]
    D --> E["PersonDirectoryOperationsImpl"]
    E --> F["LdapTemplate"]
    C --> F
    F --> G["ContextSource"]
    G --> H["LDAP Directory"]
```

The repository proxy composes the fragments. Standard CRUD is provided by Spring Data LDAP; custom business operations are routed to the fragment implementation. Both can share the same `LdapTemplate` and `ContextSource`.

## 2. Preparing the Entity and Base Repository

Before writing a fragment, you need an entity managed by Spring LDAP ODM.

### 2.1. Entity Mapping an Entry

Example `PersonEntry`:

```java
package com.example.directory;

import javax.naming.Name;
import java.util.Set;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "departmentNumber")
    private Set<String> departmentNumbers;

    @Attribute(name = "telephoneNumber")
    private Set<String> telephoneNumbers;

    // Constructors, getters, and setters as required by the application.
}
```

Notes:

- `@Entry`, `@Id`, and `@Attribute` in the example are **Spring LDAP ODM** annotations from package `org.springframework.ldap.odm.annotations`.
- `@Id` must map the DN. With Spring Data LDAP, the ODM entity ID has type `javax.naming.Name`.
- `base = "ou=people"` is relative to the base DN configured in `ContextSource`.
- `objectClasses` must match the actual directory's schema. `inetOrgPerson` is commonly used for person entries, though the server still enforces `MUST`/`MAY` attributes and matching rules.
- Java fields must map to the exact LDAP attribute names. For example, `departmentNumber` differs from a property named `department`.
- `departmentNumber` and `telephoneNumber` can hold multiple values under standard schemas; the example maps them as `Set<String>`. The fields `uid`, `commonName`, `surname`, and `email` in the example assume application business rules keep only one primary value.

Never use `org.springframework.data.annotation.Id` instead of ODM `@Id` in a Spring Data LDAP entity. Spring LDAP's mapping layer requires its own annotation.

### 2.2. Repository Interface

Create a repository extending `LdapRepository`:

```java
package com.example.directory;

import java.util.Optional;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {
}
```

`LdapRepository<PersonEntry>` provides CRUD repository support for the entity. The default ID type of an LDAP repository is `Name`, i.e., the DN.

If using `CrudRepository` directly, you must specify `Name` as the ID type. When you need `LdapQuery` parameter support in automatic query methods, use `LdapRepository`.

Spring Data LDAP does not support `Pageable` and `Sort` like some relational repository stores. When business logic requires LDAP pagination, use an appropriate LDAP mechanism such as the RFC 2696 Paged Results Control via LDAP APIs while managing connections/cookies; never add `Pageable` assuming the repository will handle it.

## 3. Creating a Repository Fragment

A fragment consists of an interface declaring business operations and an implementation class supplying the logic. We name the interface `PersonDirectoryOperations`.

### 3.1. Declaring the Fragment Interface

```java
package com.example.directory;

import java.util.List;
import javax.naming.Name;

public interface PersonDirectoryOperations {

    List<PersonEntry> findInDepartment(String departmentNumber);

    List<PersonSummary> findContactSummaries(String departmentNumber);

    void addTelephoneNumber(Name personDn, String telephoneNumber);
}
```

The interface does not need to depend on `LdapTemplate`. It simply exposes the capabilities the application service needs.

`PersonSummary` is a lightweight projection for list screens:

```java
package com.example.directory;

public record PersonSummary(
    String uid,
    String commonName,
    String email
) {
}
```

Projections avoid mapping the entire entry when callers need only a few fields. This is helpful when the directory contains large attributes, binary attributes, or fields unnecessary for the current use case.

### 3.2. Composing the Fragment with the Repository

The main repository extends both the LDAP repository and the fragment:

```java
package com.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry>,
                PersonDirectoryOperations {
}
```

The application service can call all methods through a single `PersonRepository` bean:

```java
List<PersonEntry> people =
    personRepository.findInDepartment("D042");

List<PersonSummary> contacts =
    personRepository.findContactSummaries("D042");

personRepository.addTelephoneNumber(
    personDn,
    "+84-28-5550-0100"
);
```

The caller does not need to know which methods come from the base repository and which are handled by the custom fragment. That is the core benefit of repository composition.

## 4. Implementing the Fragment with `LdapTemplate`

The default implementation class is named `PersonDirectoryOperationsImpl`. The `Impl` suffix is the Spring Data convention for auto-detecting fragment interface implementations.

### 4.1. Constructor Injection

```java
package com.example.directory;

import org.springframework.ldap.core.LdapTemplate;

public class PersonDirectoryOperationsImpl
        implements PersonDirectoryOperations {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryOperationsImpl(
            LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Business methods will be implemented here.
}
```

The implementation can be a regular Spring bean. Spring Data discovers the fragment implementation by package and naming convention, then weaves it into the repository proxy. Constructor injection keeps dependencies explicit and aids testing.

There is no need to instantiate a new `LdapTemplate` inside each method. Inject the template configured in the application context so all operations share the right endpoint, base DN, credentials, TLS, and exception translation.

### 4.2. Package Discovery and Implementation Naming

Suppose the repository interface is at:

```text
com.example.directory.PersonRepository
```

Fragment interface:

```text
com.example.directory.PersonDirectoryOperations
```

Implementation:

```text
com.example.directory.PersonDirectoryOperationsImpl
```

By default, Spring Data LDAP looks for implementations in the repository's package and scanned subpackages using the `Impl` suffix.

If configured as:

```java
@EnableLdapRepositories(
    repositoryImplementationPostfix = "Custom"
)
class DirectoryRepositoryConfiguration {
}
```

then the corresponding fragment implementation must use the `Custom` suffix, e.g., `PersonDirectoryOperationsCustom`.

Place the interface and implementation in an easily discoverable package when starting out. If the implementation sits outside the scan scope, the repository may fail to include the desired fragment or the application context may fail at startup.

### 4.3. Avoid Confusing Fragment Names with Repository Names

Under the fragment-based model:

- Interface `PersonDirectoryOperations` pairs with `PersonDirectoryOperationsImpl`.
- Repository `PersonRepository` extends the fragment interface.
- You do not need to create `PersonRepositoryImpl` just because the repository is named `PersonRepository`.

Using `PersonRepositoryImpl` from the older single-custom-implementation pattern can be misinterpreted as a custom implementation bound directly to the repository. Spring Data recommends fragment interfaces/implementations to avoid ambiguity and improve reusability.

## 5. Custom Queries with `LdapQueryBuilder`

`LdapTemplate` provides the LDAP search API. To build dynamic filters safely, use `LdapQueryBuilder`.

### 5.1. Finding Users by Department

Implementing `findInDepartment`:

```java
import java.util.List;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Override
public List<PersonEntry> findInDepartment(
        String departmentNumber) {

    if (departmentNumber == null || departmentNumber.isBlank()) {
        throw new IllegalArgumentException(
            "departmentNumber must not be blank"
        );
    }

    LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(500)
        .timeLimit(2_000)
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is(departmentNumber);

    return ldapTemplate.find(ldapQuery, PersonEntry.class);
}
```

Explanation:

1. `base("ou=people")` limits the search to the people branch, relative to `ContextSource`'s base.
2. `SearchScope.SUBTREE` searches the OU and child branches.
3. `countLimit(500)` sets a maximum of 500 entries for this use case.
4. `timeLimit(2_000)` sets a 2,000-millisecond search timeout.
5. The filter requires entries with `objectClass=inetOrgPerson` and `departmentNumber` matching the supplied value.
6. `ldapTemplate.find(query, PersonEntry.class)` uses Spring LDAP ODM to map results to the entity annotated with `@Entry` and related annotations.

The limits in the example are illustrative policy choices. If business logic needs complete results, never silently treat a truncated list as complete. Choose appropriate limits, configure explicit size-limit handling, and use paging when supported by the server.

### 5.2. Never Concatenate User Input into an LDAP Filter

Do not write:

```java
// UNSAFE
String filter =
    "(&(objectClass=inetOrgPerson)(departmentNumber="
    + departmentNumber
    + "))";
```

If input contains special filter characters such as `*`, `(`, `)`, backslash, or NUL, it can alter the filter structure. That is LDAP injection.

Use `where(...).is(...)` as shown above so Spring LDAP encodes assertion values properly.

When a fixed filter format is needed, use the parameterized form:

```java
LdapQuery ldapQuery = query()
    .base("ou=people")
    .filter(
        "(&(objectClass={0})(departmentNumber={1}))",
        "inetOrgPerson",
        departmentNumber
    );
```

Parameters are encoded by `LdapQueryBuilder`. By contrast, `filter(String hardcodedFilter)` accepts the filter verbatim without auto-validating or escaping; use it only for developer-controlled static filters, never concatenating external data.

### 5.3. Distinguishing DN Escaping and Filter Escaping

| Data | Example | Appropriate Tool |
| --- | --- | --- |
| DN / RDN | `cn=Nguyen\, Alice,ou=people,...` | `LdapNameBuilder`, `LdapName` |
| LDAP search filter | `(cn=Alice)` | `LdapQueryBuilder`, `LdapEncoder` |
| Attribute name | `departmentNumber` | Application-controlled constant/allowlist |
| Attribute value | `D042` | Encoded assertion value |

Never use DN escaping to make a filter safe, and never use filter escaping to build a DN. Attribute names should also never come straight from user requests; map user selections against a valid attribute allowlist.

## 6. Result Mapping: ODM Entity or Projection?

Not every use case needs to load the entire entity.

| Mapping Method | Input | When Appropriate |
| --- | --- | --- |
| `ldapTemplate.find(query, PersonEntry.class)` | Class ODM metadata | When the full domain entity is needed |
| `AttributesMapper<T>` | Entry `Attributes` | When a projection or simple data is needed |
| `ContextMapper<T>` | Context / entry context | When the DN or `DirContextOperations` access is needed |

### 6.1. Returning a Projection with Only Needed Attributes

Implementing `findContactSummaries`:

```java
import java.util.List;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Override
public List<PersonSummary> findContactSummaries(
        String departmentNumber) {

    if (departmentNumber == null || departmentNumber.isBlank()) {
        throw new IllegalArgumentException(
            "departmentNumber must not be blank"
        );
    }

    LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is(departmentNumber);

    return ldapTemplate.search(
        ldapQuery,
        (AttributesMapper<PersonSummary>) attributes ->
            new PersonSummary(
                readString(attributes, "uid"),
                readString(attributes, "cn"),
                readString(attributes, "mail")
            )
    );
}

private static String readString(
        Attributes attributes,
        String attributeName) throws NamingException {

    Attribute attribute = attributes.get(attributeName);

    if (attribute == null) {
        return null;
    }

    Object value = attribute.get();
    return value == null ? null : value.toString();
}
```

Here:

- `attributes("uid", "cn", "mail")` requests only the needed fields.
- `AttributesMapper` converts each LDAP entry into a `PersonSummary`.
- Attributes may be absent, so the helper checks for null.
- If the schema includes binary or multi-valued attributes, handle the data types accordingly.

Do not overly restrict the returning attributes list when calling `find(query, PersonEntry.class)`. ODM requires the attributes declared on the entity to map accurately. With manual projections, explicitly select the needed attributes.

### 6.2. Why Projection Should Not Be Used Everywhere

Projections reduce transferred data and return exact fields needed by a use case. However, if an application service needs to edit the entity, mapping manually to a projection and then looking up the DN again can introduce extra round trips.

Choose by purpose:

- List screens: projection.
- Entity edit workflows: ODM entity or `lookupContext`.
- Existence check: query limited to 1 entry.
- Large reports: callback/batch or paging, avoiding loading every entry into the heap.

## 7. Modifying Attributes Without Overwriting the Entry

A common reason to use `LdapTemplate` is updating a few attributes per business rules.

### 7.1. Adding a Value via `lookupContext` and `modifyAttributes`

Implementation:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;

@Override
public void addTelephoneNumber(
        Name personDn,
        String telephoneNumber) {

    if (personDn == null || personDn.isEmpty()) {
        throw new IllegalArgumentException(
            "personDn must not be empty"
        );
    }

    if (telephoneNumber == null || telephoneNumber.isBlank()) {
        throw new IllegalArgumentException(
            "telephoneNumber must not be blank"
        );
    }

    DirContextOperations context =
        ldapTemplate.lookupContext(personDn);

    context.addAttributeValue(
        "telephoneNumber",
        telephoneNumber
    );

    ldapTemplate.modifyAttributes(context);
}
```

RFC 4519 defines `telephoneNumber` as a multi-valued attribute. `addAttributeValue` appends the new number and avoids adding a duplicate if that value is already present. If the use case requires replacing the entire set of numbers, use `setAttributeValues` with a validated set.

Process:

1. `lookupContext(personDn)` reads the entry and constructs a context holding DN/attribute tracking state.
2. `addAttributeValue()` adds a `telephoneNumber` value to the existing set.
3. `modifyAttributes(context)` sends the required modification items to the LDAP server.
4. Other attributes are not overwritten by a partial object snapshot.

In the example, `personDn` is a `Name` resolved by the application and compatible with `ContextSource`'s base DN. If an external API receives a stable person ID, resolve that ID to the current DN before modifying. Never let callers submit arbitrary DNs for a privileged service account to modify any entry.

### 7.2. When You Need to Remove One Value

If the use case needs to remove a specific phone number, pass both the attribute name and the value to remove into `removeAttributeValue()`:

```java
DirContextOperations context =
    ldapTemplate.lookupContext(personDn);

context.removeAttributeValue("telephoneNumber", telephoneNumber);

ldapTemplate.modifyAttributes(context);
```

To delete the entire attribute, use `setAttributeValues("telephoneNumber", new Object[0])` or a `REMOVE_ATTRIBUTE` `ModificationItem` via the appropriate API. Never send an empty string when your intent is to remove the attribute.

### 7.3. Never Use `rebind` for Single-Field Updates

`rebind()` means removing the entry and recreating it at that DN. When you only need to change an attribute, use `modifyAttributes()`.

Misusing `rebind()` can drop attributes not read by the mapper, alter server-managed operational attributes, trigger schema/`objectClass` errors, create a brief window where the entry does not exist, or break referencing/audit systems.

Only use `rebind` when business logic genuinely requires replacing an entry and all recreated attributes are explicitly defined.

## 8. Configuring `LdapTemplate` and Wiring Repositories

Repositories and fragments must use the right `LdapTemplate` bean.

### 8.1. Basic Configuration

Use a properties bean to manage endpoints and credentials:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ldap")
public record LdapProperties(
    String url,
    String base,
    String userDn,
    String password
) {
}
```

Connection configuration:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
@EnableConfigurationProperties(LdapProperties.class)
@EnableLdapRepositories(
    basePackages = "com.example.directory",
    ldapTemplateRef = "ldapTemplate"
)
public class DirectoryConfiguration {

    @Bean
    ContextSource contextSource(LdapProperties properties) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(properties.url());
        source.setBase(properties.base());
        source.setUserDn(properties.userDn());
        source.setPassword(properties.password());
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

Connection values come from environment configuration/secret management; never hardcode passwords in source. Never log the `LdapProperties` object: records auto-generate `toString()` containing all components, including `password`. Production environments should use LDAPS or StartTLS with proper certificate/hostname validation.

With default configuration, Spring Data LDAP looks for an `LdapTemplate` bean named `ldapTemplate`. `ldapTemplateRef` lets you specify another bean when an application connects to multiple directories.

### 8.2. When an Application Has Multiple LDAP Endpoints

For example, an application connects to two directories:

- `employeeDirectoryTemplate` for employees.
- `partnerDirectoryTemplate` for partners.

Repository configuration must specify the right template:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.employee",
    ldapTemplateRef = "employeeDirectoryTemplate"
)
class EmployeeRepositoryConfiguration {
}

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.partner",
    ldapTemplateRef = "partnerDirectoryTemplate"
)
class PartnerRepositoryConfiguration {
}
```

Fragment implementations must also inject the right template. You can use `@Qualifier`:

```java
import org.springframework.beans.factory.annotation.Qualifier;

public PersonDirectoryOperationsImpl(
        @Qualifier("employeeDirectoryTemplate")
        LdapTemplate ldapTemplate) {
    this.ldapTemplate = ldapTemplate;
}
```

If a fragment injects the wrong template, queries may appear to succeed yet hit a different directory, a different base DN, or different permissions. This is a wiring bug easily missed if tests only mock `LdapTemplate`.

### 8.3. Do Not Store `DirContext` in a Field

`LdapTemplate` manages context lifecycles per operation. Fragments must not hold `DirContext`, `DirContextOperations`, or `NamingEnumeration` in fields for reuse across requests.

Inject the shared `LdapTemplate`, invoke lookup/search/modify independently per method call, close any resources opened manually via low-level APIs, and never share contexts/enumerations across threads.

## 9. Error Handling and Consistency in Fragments

A custom repository method must preserve LDAP server semantics and translate errors into meaningful business outcomes.

### 9.1. Do Not Turn All Errors into Empty Lists

If a search returns empty, there may simply be no matching entries. However, if the server is unreachable, bind fails, or permissions are missing, that is an operational error.

Do not write:

```java
try {
    return ldapTemplate.find(query, PersonEntry.class);
} catch (Exception ignored) {
    return List.of();
}
```

This turns connection/ACL/schema failures into "no users found", causing the system to make wrong decisions.

Let Spring LDAP's translated exceptions propagate, or catch specific exception types when clear recovery actions exist.

### 9.2. Distinguish Not Found from Not Permitted to Read

Some directories use ACLs to hide entries from callers. A search returning zero results does not necessarily prove the entry does not exist anywhere in the directory.

If the use case must distinguish non-existence, existence hidden by permissions, wrong search base/filter, or directory unavailability, design appropriate permissions, auditing, and verification mechanisms. You cannot infer all of those from an empty list.

### 9.3. Result Limits and Paging

`LdapQueryBuilder` supports `countLimit` and `timeLimit`. A method can intentionally cap result count, but must document its semantics clearly.

For searches requiring complete data:

- Never treat a truncated list as complete results.
- Check `LdapTemplate`'s `SizeLimitExceededException` handling.
- Enforce sensible time-limit policies.
- Use paging when supported by the server.
- Track page numbers, cookies, and completion status.
- Avoid collecting hundreds of thousands of entities into one `List` when batch processing is viable.

Paging/sorting is not directly supported by Spring Data LDAP repositories like some other repository stores. A custom fragment can use Spring LDAP's paging APIs, provided it obeys RFC 2696 cookie and connection lifecycles.

### 9.4. Do Not Assume LDAP and Databases Share One Transaction

If an application service both writes to a database and calls a fragment to update LDAP, a `@Transactional` backed by a database transaction manager does not automatically roll back LDAP changes.

Spring LDAP provides `ContextSourceTransactionManager` to offer **client-side compensating transactions**. The manager records necessary state prior to modifications and attempts to restore previous state on rollback. This is not an ACID transaction managed by the LDAP server: there is no isolation, and if a network outage disconnects the client, rollback may fail to run.

When coordinating JDBC and LDAP, Spring LDAP provides a resource-combining transaction manager, yet this is still not XA/two-phase commit. Thus, do not treat `@Transactional` as an absolute atomic guarantee across database and directory. For critical workflows, rely on outbox patterns, operation journals, controlled retries, and reconciliation.

## 10. When Should You Use a Custom Repository Base Class?

Repository fragments are ideal when only certain repositories need custom behavior or you want to share a group of domain operations.

When you need to alter base behavior for all repositories in a configuration group, Spring Data offers `repositoryBaseClass` on `@EnableLdapRepositories`.

This approach is more complex because it requires extending the store's proper base implementation, matching the constructor expected by the repository factory, and understanding lifecycle/metadata mapping. Changes affect every repository in that configuration.

Do not create a custom base class merely to add one search method or update one attribute. Start with fragments; choose a base class only when a rule applies uniformly to every repository.

Custom repository factories / factory beans represent an even deeper extension level, typically needed only to customize proxy generation, query lookup, advisors, or metadata. Never use them for routine CRUD logic.

## 11. Testing Repository Fragments

A fragment can compile yet fail to be woven into the repository proxy by Spring Data. Therefore, test both wiring and real LDAP behavior.

### 11.1. Testing Discovery and Composition

Verify:

- The repository interface is scanned.
- The fragment interface is extended by the repository.
- The implementation has the exact `Impl` suffix.
- The implementation resides in a discovered package.
- Constructor injection receives the right `LdapTemplate`.
- When multiple templates exist, `ldapTemplateRef` and `@Qualifier` point to the same endpoint.
- The application context starts without missing-fragment or ambiguous-bean errors.

A test that merely instantiates `new PersonDirectoryOperationsImpl(mockTemplate)` directly does not verify that the repository proxy actually wired the fragment.

### 11.2. Testing Against an Isolated LDAP Server

Use a test/embedded LDAP server with matching schema, then load fixtures:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=acct-1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-1001
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
departmentNumber: D042
telephoneNumber: +84-28-5550-0101

dn: uid=acct-1002,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-1002
cn: Bob Tran
sn: Tran
mail: bob@example.org
departmentNumber: D042
telephoneNumber: +84-28-5550-0102

dn: uid=acct-1003,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-1003
cn: Carol Le
sn: Le
mail: carol@example.org
departmentNumber: D051
telephoneNumber: +84-28-5550-0103
```

Fixtures must comply with the running server's schema. If the test server uses a different schema, adjust objectClasses and attributes accordingly instead of disabling schema validation.

### 11.3. Test Matrix

| Scenario | Action | Expected Outcome |
| --- | --- | --- |
| Fragment discovered | Retrieve `PersonRepository` from Spring context | Bean exposes custom methods |
| Query by department | Search `D042` | Alice and Bob are returned |
| Query with no matches | Search `D999` | Empty list |
| Filter with special characters | Pass `D0*)(uid=*)` | Treated as assertion value, does not expand filter |
| Search scope | Entries exist outside `ou=people` | Entries outside base are not returned |
| Count limit | Seed more entries than the limit | Results do not exceed configured limit |
| Time limit | Simulate slow search | Timeout/limit handled cleanly |
| Projection | Fetch contact summaries | Returns only `uid`, `cn`, `mail` |
| Absent attribute | Entry lacks `mail` | Mapper returns `null` per contract |
| Add a `telephoneNumber` value | Call `addTelephoneNumber` | New value present, existing values preserved |
| Non-existent DN | Call `addTelephoneNumber` with invalid DN | Error is not masked as success |
| ACL denies write | Use read-only bind identity | Method throws permission error |
| Schema violation | Write disallowed attribute | Server rejects per schema |
| Multiple templates | Configure two directories | Fragment hits the right endpoint |
| Connection lost | Stop LDAP server | Connection error propagates/is observed |
| Entity mapping | `find(query, PersonEntry.class)` | DN and mapped attributes accurate |
| Context restart | Restart context | No stale `DirContext` retained in fragment |

### 11.4. Testing Filter Injection

Test an input intentionally crafted to break filter structure:

```java
String maliciousDepartment = "D042*)(|(objectClass=*))";

List<PersonEntry> result =
    personRepository.findInDepartment(maliciousDepartment);

assertTrue(result.isEmpty());
```

With the fixtures above, that value is not turned into a new OR branch. It is encoded as an assertion value for `departmentNumber`.

This test must execute through the real fragment implementation and a test LDAP server. Mocking `LdapTemplate` alone does not verify the final filter sent to the server.

### 11.5. Testing Updates Without Losing Attributes

After calling `addTelephoneNumber`:

1. Look up the entry again by DN.
2. Verify `telephoneNumber` includes the new value.
3. Verify `mail`, `cn`, and `departmentNumber` remain intact.
4. Verify server-managed operational attributes were not overwritten.
5. Check auditing/ACLs per policy if enabled in the environment.

This confirms the method executes an attribute Modify scoped strictly to the intended change.

## 12. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Repository lacks custom methods | Repository does not extend fragment interface | Add fragment interface to `extends` |
| Fragment implementation not found | Wrong suffix name or outside scanned package | Name as `FragmentNameImpl` in a scanned package |
| Spring creates wrong custom implementation | Using legacy `PersonRepositoryImpl` naming | Switch to the fragment-based model |
| Cannot inject `LdapTemplate` | Missing bean or multiple beans without qualifier | Declare template and use `@Qualifier` |
| Repository hits wrong directory | Wrong `ldapTemplateRef` | Explicitly specify template in repository config |
| Query returns too many entries | Base/scope/filter too broad | Restrict base, scope, filter, and attributes |
| Input alters filter | Raw string concatenation of user input | Use `LdapQueryBuilder.where().is()` or parameterized filter format |
| ODM entity missing fields | Returning attributes narrowed too far | Do not strip attributes needed for ODM mapping |
| Projection throws error on absent attribute | Mapper assumes attribute always exists | Check `Attributes.get()` for null before reading |
| Update loses data | Used `rebind` or saved incomplete snapshot | Use `lookupContext`/`modifyAttributes` for partial edits |
| Update succeeds yet wrong data modified | Wrong DN base or wrong endpoint | Verify relative/full DN and active template |
| Search returns empty on server error | Swallowing exceptions into empty list | Distinguish no-match from connection, ACL, and schema failures |
| Truncated results treated as complete | Unhandled size/time limit | Surface completion status, configure limits and paging |
| `@Transactional` does not roll back LDAP | Using database transaction manager | Configure LDAP transaction manager if suitable, or use outbox/reconciliation |

## 13. Hands-On Exercise

An application has `PersonRepository` managing users in `ou=people`. New requirements:

- Find all users in a `departmentNumber`.
- Return a projection containing only `uid`, `cn`, and `mail`.
- Add a phone number without overwriting existing stored numbers.
- Inputs arrive from an API and may contain special characters.

**Question A.** Why should you use a repository fragment instead of putting all logic into a single `PersonRepositoryImpl` class?

**Question B.** How should the fragment interface and default implementation be named?

**Question C.** Why does `LdapRepository<PersonEntry>` require an entity with a `Name` DN and ODM annotations?

**Question D.** Why is `LdapQueryBuilder.where("departmentNumber").is(value)` safer than filter string concatenation?

**Question E.** When returning `PersonSummary`, why should you request only the needed attributes?

**Question F.** Why should `rebind()` not be used to update a phone number?

**Question G.** If the application has two `LdapTemplate` beans, how do you ensure the fragment targets the right directory?

**Question H.** Can an LDAP repository use `Pageable`/`Sort` like a JPA repository?

**Question I.** Why is a test mocking `LdapTemplate` insufficient for testing LDAP injection?

**Question J.** If a database transaction rolls back after LDAP already committed, does default `@Transactional` automatically roll back LDAP?

### Suggested Answers

- **A:** The fragment-based model separates behaviors cleanly, promotes reuse, and is Spring Data's recommended approach; the single custom implementation named after the repository has been deprecated.
- **B:** For example, `PersonDirectoryOperations` and `PersonDirectoryOperationsImpl`.
- **C:** Spring Data LDAP uses the DN as the ODM entity's ID; `LdapRepository` defaults the ID type to `javax.naming.Name`, and mapping requires Spring LDAP ODM annotations.
- **D:** The query builder encodes assertion values, preventing input from turning into filter structure.
- **E:** Reduces data transfer, avoids mapping unnecessary attributes, and enforces a clear projection.
- **F:** `rebind()` replaces the entire entry; `modifyAttributes()` updates only the target attributes.
- **G:** Use `@EnableLdapRepositories(ldapTemplateRef=...)` and `@Qualifier` in the fragment constructor.
- **H:** No. Spring Data LDAP repositories do not support relational-style paging/sorting; dedicated LDAP paging mechanisms are required.
- **I:** Mocks do not send filters to an LDAP server; integration tests are needed to verify encoding behavior and actual outcomes.
- **J:** No. A database transaction manager does not enlist LDAP automatically. Use an appropriate LDAP transaction manager/extension or a coordination workflow such as outbox and reconciliation.

## 14. Key Takeaways

- **Use repository fragments to extend custom behavior.** Pair a fragment interface with an `Impl`-suffixed implementation.
- `PersonRepository` extends `LdapRepository<PersonEntry>` and the fragment interface to expose one repository proxy with both CRUD and business methods.
- Inject `LdapTemplate` via constructor; never create templates manually per call or store `DirContext` in fields.
- Use `LdapQueryBuilder` for dynamic filters; never concatenate raw user input into LDAP filters.
- Use `ldapTemplate.find(query, Entity.class)` when ODM entities are needed; use `AttributesMapper` when only projections are needed.
- Use `lookupContext()` and `modifyAttributes()` for targeted attribute edits; avoid `rebind()` unless intentionally replacing the entry.
- Verify package discovery, implementation suffix, `ldapTemplateRef`, and `@Qualifier` when connecting to multiple directories.
- LDAP repositories have no built-in paging/sorting; use LDAP paging controls and manage cookies/connections when needed.
- Never turn LDAP errors into empty lists; distinguish no-match from ACL, schema, timeout, and connection failures.
- Test through the Spring repository proxy and an isolated LDAP server rather than mocking `LdapTemplate` alone.

## References

1. [Spring Data LDAP — Custom Repository Implementations](https://docs.spring.io/spring-data/ldap/reference/repositories/custom-implementations.html) — repository fragments, discovery, naming postfix, and custom base classes.
2. [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html) — `@EnableLdapRepositories`, `LdapRepository`, ODM IDs, and `LdapTemplate` configuration.
3. [Spring Data LDAP — EnableLdapRepositories API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html) — `ldapTemplateRef`, `repositoryImplementationPostfix`, and `repositoryBaseClass`.
4. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `find`, `search`, `lookupContext`, `modifyAttributes`, `bind`, and `rename`.
5. [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — `LdapQueryBuilder`, query parameters, and filter criteria.
6. [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html) — query builder, filter parameter encoding, and search limits.
7. [Spring LDAP — Object Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `@Entry`, `@Id`, `@Attribute`, and ODM mapping.
8. [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — LDAP Search, Modify, Add, Delete, and result codes.
9. [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — filter syntax and escaping.
10. [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html) — testing LDAP with test directories and fixtures.
11. [Spring LDAP — ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html) — client-side compensating transactions and rollback/isolation limits.
12. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — standard schema, including multi-valued `telephoneNumber`.
