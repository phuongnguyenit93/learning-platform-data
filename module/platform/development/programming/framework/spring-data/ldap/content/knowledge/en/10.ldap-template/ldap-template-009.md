# Choosing Template or Repository Based on Needed Control

## Lesson Objectives

In **SPRING_DATA_LDAP**, Java applications can interact with a directory in two common ways: **Spring Data LDAP repositories** and **Spring LDAP's LdapTemplate**. Both help work with entries, DNs, objectClasses, and LDAP attributes, yet they address different levels of need.

**Repositories** fit when business logic revolves around a mapped Java entry type and standard CRUD/finder operations. **LdapTemplate** fits when you need direct control over search base, scope, projection, filters, modifications, renames, or low-level LDAP operation details.

This lesson in the **LdapTemplate** chapter focuses on choosing according to the level of control required. Instead of only memorizing definitions, you will see the same user-lookup use case implemented both ways, then extend into scenarios where Template is needed.

After this lesson, you will be able to:

- Distinguish the roles of **LdapRepository** and **LdapTemplate**.
- Choose repositories for simple CRUD and finders backed by ODM entities.
- Choose Template when you need complex filters, search scopes, projections, multi-valued attributes, or specialized operations.
- Understand **@Entry, @Id Name, @Attribute** and the relationship between DNs and ContextSource base.
- Write the same query using a repository and using LdapQueryBuilder.
- Perform lookup, search, modify, rename, and delete with LdapTemplate.
- Combine Repository and Template in the same application without duplicating business logic.
- Evaluate security, performance, testability, and transaction boundaries before choosing an implementation approach.

## 1. Quick Decision: Choosing the Tool by Use Case

| Need | Usually Appropriate Choice | Reason |
| --- | --- | --- |
| Entry CRUD on a stable Java model | **LdapRepository** | Clear CRUD API with minimal boilerplate |
| Find users by an attribute such as uid or sn | **Repository finder** | Readable derived queries |
| Read an entry by a known DN | Both | Repository `findById`; Template `lookup` |
| Multi-condition combined filters | **Repository or LdapTemplate** | LdapRepository can accept `LdapQuery`; Template fits deeper search/mapping control |
| Fetch only specific attributes as a projection | **LdapTemplate** | Controls returned attributes |
| Read multi-valued or binary attributes | Usually **LdapTemplate** | Works directly with `Attributes`/`DirContextOperations` |
| Modify specific attributes via LDAP Modify | **LdapTemplate** | Explicitly chooses ADD/REMOVE/REPLACE |
| Rename or move an entry by DN | **LdapTemplate** | Provides `rename(oldDn, newDn)` |
| Use LDAP controls, paging, or provider-specific operations | **LdapTemplate** or specialized APIs | Needs direct control over LDAP operations |
| Model many simple CRUD use cases | **Repository** | Focuses on entities and finders |
| Need flexible queries while retaining ODM | **Combine both** | Repository for standard flows, Template for specialized flows |

**Pragmatic rule:** start with a repository when the entry model and simple queries express the use case cleanly. Switch to Template when requirements call for explicit control over operations or returned data. Never pick Template merely because it exposes more methods; every piece of code still requires the right base DN, filter, ACLs, and schema.

## 2. Where Do the Two Abstraction Layers Operate?

~~~mermaid
flowchart TD
    APP["Application service"] --> REPO["Spring Data LDAP<br/>LdapRepository"]
    APP --> TEMPLATE["Spring LDAP<br/>LdapTemplate"]
    REPO --> ODM["ODM mapping<br/>@Entry / @Id / @Attribute"]
    TEMPLATE --> QUERY["LdapQueryBuilder / ContextMapper<br/>Attributes / ModificationItem"]
    ODM --> SOURCE["ContextSource"]
    QUERY --> SOURCE
    SOURCE --> SERVER["LDAP directory<br/>entries, DN, schema, ACL"]
~~~

**LdapRepository** provides an entity- and repository-contract abstraction. Entities are mapped via Spring LDAP ODM, typically using `@Entry`, `@Id`, and `@Attribute`. Finder methods express common property-based queries.

**LdapTemplate** provides a lower-level LDAP operation abstraction. You specify search base, scope, attributes, filter, mapper, and modification types. Template also supports operations such as `lookup`, `bind`, `unbind`, `modifyAttributes`, and `rename`.

Both rely on directory connection configuration through **ContextSource**. Neither replaces schema, ACLs, naming contexts, or security policies enforced by the LDAP server.

### 2.1. A Repository Is Not a JPA Repository

The name repository may remind you of JPA, but LDAP is a hierarchical directory:

- **DN** defines the entry's position in the tree; it is not an auto-incrementing numeric key.
- **objectClass** and schemas govern required and allowed attributes.
- There is no relational model or joins like JPA.
- Built-in `LdapRepository` takes a single entity generic type and defaults ID to `javax.naming.Name`; DN serves as the ID in ODM.
- Spring Data LDAP repositories do not support paging and sorting due to LDAP protocol characteristics.
- Do not assume a persistence context, dirty checking, or cascading like a relational ORM.
- Mutating a Java object in memory does not automatically write back to LDAP; you must invoke the corresponding save operation.
- Multi-entry operations do not become an ACID transaction simply by running inside `@Transactional`.

Repositories make code cleaner, but they do not turn LDAP into a relational database.

## 3. Shared Configuration and Entry Model

Spring Boot example:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Example ContextSource configuration in Spring Boot:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Keep secrets in a secret manager or environment secret mechanism. The JVM must validate the certificate chain and hostname; never disable TLS validation to bypass connection errors.

Enable repository scanning via Java configuration if not already enabled:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(basePackages = "org.example.directory.persistence")
public class LdapRepositoryConfiguration {
}
~~~

Also ensure the application has the appropriate ContextSource/LdapTemplate beans. When using Spring Boot auto-configuration, verify beans are created as configured; with multiple directories or multiple Templates, declare and bind repositories to the right Template using the `ldapTemplateRef` attribute of `@EnableLdapRepositories`.

### 3.1. Mapping a User with ODM

Suppose the entry is:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
~~~

Java entity:

~~~java
package org.example.directory.persistence;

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

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

Meaning:

- **@Entry** declares the base and objectClasses used to map this entry type.
- **@Id Name dn** holds the entry's DN.
- **@Attribute** maps a Java property to its corresponding LDAP attribute.

`@Entry.base` and `ContextSource.base` must align properly. The DN used by repositories/ODM must follow the relative/full convention expected by the application's mapping configuration; never append the `dc=example,dc=org` suffix twice.

## 4. Approach 1 — Repository for Simple CRUD and Finders

Declare the repository:

~~~java
package org.example.directory.persistence;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);

    List<PersonEntry> findBySn(String surname);
}
~~~

These finders express criteria based on entity properties. Repositories save callers from writing `ContextMapper` or handling `Attributes` for every routine query. When a more specific filter is needed while still returning ODM entities, `LdapRepository` also provides methods accepting `LdapQuery` such as `findAll(query)` and `findOne(query)`.

### 4.1. Reading by DN

When you already have an ID/DN following ODM conventions:

~~~java
PersonEntry person = personRepository.findById(dn)
        .orElseThrow(UserNotFoundException::new);
~~~

`findById` uses the DN as the entry identifier. It does not search by `uid` unless `uid` happens to be the DN you pass in, which is usually not the case.

### 4.2. Searching by Attribute

~~~java
List<PersonEntry> matches = personRepository.findByUid("an");

if (matches.isEmpty()) {
    throw new UserNotFoundException();
}
if (matches.size() != 1) {
    throw new AmbiguousDirectoryIdentityException();
}

PersonEntry person = matches.get(0);
~~~

Never call `get(0)` while ignoring uniqueness. LDAP schemas do not guarantee `uid` is unique across the whole directory by default; uniqueness also depends on search base, tenant, naming context, and policy.

### 4.3. Writing and Deleting Entries

Repositories can handle standard CRUD operations:

~~~java
// Create or save entity per repository/ODM semantics
// person is a PersonEntry already created, assigned a DN, and schema-validated.
PersonEntry saved = personRepository.save(person);

// Read back by DN
PersonEntry loaded = personRepository.findById(saved.getDn())
        .orElseThrow(UserNotFoundException::new);

// Delete the identified entry
personRepository.delete(loaded);
~~~

Ensure the entity has a valid DN and attributes satisfying the server schema—for example, `inetOrgPerson` requires `cn` and `sn`. Behavior when saving an existing entry, bind/rebind, and conflict handling depend on implementation/version and DN state; test create/update/conflict explicitly against the target server.

**Repositories do not provide dirty checking.** After mutating a field on `loaded`, changes exist only on the Java object until you invoke `save` or an explicit write operation. Never assume mutating an entity automatically updates LDAP.

### 4.4. When Repository Is a Good Fit

Choose a repository when:

- Each use case operates on an entry type with an existing ODM mapping.
- CRUD is the primary workload.
- Finders rely on a few stable, readable properties.
- The application does not need extensive LDAP control or response-projection customization.
- You want services focused on business logic rather than JNDI details.

## 5. Approach 2 — LdapTemplate for Queries Needing Control

When you need to control search base, scope, filter, and returned attribute list, use **LdapQueryBuilder** with **LdapTemplate**.

### 5.1. Finding the Same User by uid

~~~java
package org.example.directory.service;

import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonSearchService {
    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        return ldapTemplate.search(
                query()
                    .base("ou=people")
                    .searchScope(SearchScope.SUBTREE)
                    .attributes("uid", "cn")
                    .countLimit(100)
                    .timeLimit(2000)
                    .where("objectClass").is("inetOrgPerson")
                    .and("uid").is(uid),
                (ContextMapper<PersonSummary>) raw -> {
                    DirContextOperations entry =
                            (DirContextOperations) raw;
                    return new PersonSummary(
                            entry.getStringAttribute("uid"),
                            entry.getStringAttribute("cn"));
                });
    }

    public record PersonSummary(String uid, String commonName) {}
}
~~~

The query has clear parts:

- **base("ou=people")**: search base relative to the ContextSource base.
- **searchScope(SUBTREE)**: searches inside the `people` branch and child OUs.
- **attributes("uid", "cn")**: requests only the projection needed.
- **countLimit** and **timeLimit**: resource limits for the query.
- **where(...).and(...)**: builds the filter via the query builder without concatenating input into a raw filter.
- **ContextMapper**: transforms each result into the desired Java projection.

### 5.2. Comparing Both Ways to Find the Same User

| Criterion | Repository | LdapTemplate |
| --- | --- | --- |
| Search condition | `findByUid(uid)` | `where("uid").is(uid)` |
| Base DN | Per ODM/repository mapping | Explicitly set via `.base(...)` |
| Scope | Per finder/repository semantics | Choose `OBJECT`/`ONELEVEL`/`SUBTREE` |
| Projection | Returns mapped ODM entity | Specify attributes and mapper |
| Return type | `PersonEntry` | Custom DTO/projection |
| Boilerplate | Low | More verbose, higher control |
| Complex filters | Finder or `findAll`/`findOne` with `LdapQuery`; returns ODM entity | Query builder with arbitrary mapper/projection |

If you only need to look up `uid` and return an entity, a repository is usually easier to maintain. If you only need `uid` and `cn` without the entire entity, or need a specific scope, Template usually expresses it more accurately.

### 5.3. Using LdapQuery with a Repository When You Still Want ODM Entities

Not every multi-condition filter forces you to switch to Template. If the output is still an ODM entity, you can build an `LdapQuery` and pass it to the repository:

~~~java
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);

List<PersonEntry> matches = personRepository.findAll(ldapQuery);
~~~

If business logic requires exactly one entry:

~~~java
PersonEntry person = personRepository.findOne(ldapQuery)
        .orElseThrow(UserNotFoundException::new);
~~~

`findOne` returns `Optional` and throws an exception if more than one result matches. Use it when uniqueness is a use-case invariant; if you need custom handling for 0/1/many results, call `findAll` and inspect the count as in section 4.2.

Repositories still return entities via ODM mapping. Choose Template when you need custom projections, `ContextMapper`/`AttributesMapper`, direct `Attributes` manipulation, or LDAP controls/processors.

## 6. When Do You Need LdapTemplate Instead of a Repository?

### 6.1. Multi-Condition Filters

For example, finding users matching an objectClass, a specific `uid`, and a company email domain:

~~~java
List<PersonSearchService.PersonSummary> results = ldapTemplate.search(
        query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid)
            .and("mail").like("*@example.org"),
        (ContextMapper<PersonSearchService.PersonSummary>) raw -> {
            DirContextOperations entry = (DirContextOperations) raw;
            return new PersonSearchService.PersonSummary(
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"));
        });
~~~

The query builder escapes **filter values** per LDAP filter syntax. If attribute names or operators are selected dynamically, enforce an allowlist; never let callers pass arbitrary attribute names or raw filter expressions.

### 6.2. Differences Between OBJECT, ONELEVEL, and SUBTREE

Given the tree:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=an
    ├── uid=binh
    └── ou=contractors
        └── uid=chi
~~~

| Scope | Result When Base Is `ou=people` |
| --- | --- |
| **OBJECT** | Only the `ou=people` entry |
| **ONELEVEL** | Direct child entries: An, Binh, and OU `contractors` |
| **SUBTREE** | All descendants, including Chi inside `contractors` |

Choosing scope is part of the query contract. `ONELEVEL` can miss users in nested OUs; `SUBTREE` on a broad suffix may include service accounts or groups outside the use case.

### 6.3. Projections to Reduce Data

Repositories return ODM entities according to mapping. For an endpoint needing only username and display name, Template can request just those two attributes:

~~~java
.attributes("uid", "cn")
~~~

Projections reduce network payload and avoid fetching unnecessary attributes. They do not replace ACLs: the service account still needs appropriate permissions and API responses still pass through DTOs and authorization.

### 6.4. Multi-Valued Attributes

An LDAP entry can contain:

~~~ldif
mail: an@example.org
mail: an.tran@example.net
telephoneNumber: +84-28-5550-0101
telephoneNumber: +84-90-555-0101
~~~

When you need all values, LdapTemplate lets you read `Attributes` or `DirContextOperations`:

~~~java
String[] emails = entry.getStringAttributes("mail");
String[] phones = entry.getStringAttributes("telephoneNumber");
~~~

Never map a multi-valued attribute to a single `String` and assume the first value is primary. Define explicitly whether the API/domain needs a `List` or a primary value per policy.

### 6.5. Needing Specific LDAP Operations

These use cases usually suit Template:

- Updating one or more attributes with `modifyAttributes`.
- Adding/removing a single value on a multi-valued attribute.
- Renaming an RDN or moving an entry with `rename`.
- Binding/unbinding entries directly with `Attributes`.
- Looking up and mapping a specific subset of attributes.
- Using Spring LDAP controls or custom processors.

## 7. CRUD with LdapTemplate When Operation Control Matters

Repositories abstract away directory operations. Template lets you explicitly control DN, Attributes, and LDAP modifications.

### 7.1. Creating an Entry with bind

Example creating a new user:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void createPerson(LdapTemplate ldapTemplate) {
    Name dn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", "minh")
            .build();

    Attributes attrs = new BasicAttributes();
    Attribute objectClass = new BasicAttribute("objectClass");
    objectClass.add("top");
    objectClass.add("person");
    objectClass.add("organizationalPerson");
    objectClass.add("inetOrgPerson");
    attrs.put(objectClass);
    attrs.put("uid", "minh");
    attrs.put("cn", "Minh Nguyen");
    attrs.put("sn", "Nguyen");
    attrs.put("mail", "minh@example.org");

    ldapTemplate.bind(dn, null, attrs);
}
~~~

The DN in this example is relative to the configured ContextSource base. If an entry already exists at the same DN, `bind` fails; never treat `bind` as an overwrite. With `inetOrgPerson`, MUST attributes such as `cn` and `sn` must be present per the server schema.

### 7.2. Reading an Entry with lookup

When the DN is known, `lookup` reads that exact entry:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public PersonSearchService.PersonSummary lookupPerson(
        LdapTemplate ldapTemplate, Name dn) {
    return ldapTemplate.lookup(
            dn,
            new String[]{"uid", "cn"},
            (AttributesMapper<PersonSearchService.PersonSummary>) attrs ->
                    new PersonSearchService.PersonSummary(
                            (String) attrs.get("uid").get(),
                            (String) attrs.get("cn").get()));
}
~~~

**lookup** fits when the DN is known. If you only know `uid` or `email`, search first to locate the entry/DN. Never construct a DN from a username unless the RDN is guaranteed to match the username.

### 7.3. Updating an Attribute with Modify

Example changing an email:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public void updateEmail(
        LdapTemplate ldapTemplate, Name dn, String email) {
    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", email))
    };
    ldapTemplate.modifyAttributes(dn, changes);
}
~~~

Commonly used operations:

| Operation | Meaning | Scenario |
| --- | --- | --- |
| **ADD_ATTRIBUTE** | Add attribute or value | Add an email to a multi-valued attribute |
| **REMOVE_ATTRIBUTE** | Remove attribute or a single value | Remove an old phone number |
| **REPLACE_ATTRIBUTE** | Replace existing values with new value | Update primary email |

For multi-valued attributes, explicitly decide whether to add one value or replace the entire value set. `REPLACE` can unintentionally wipe other values. Schemas and servers may also reject removing the last value of a required attribute.

### 7.4. Deleting an Entry with unbind

~~~java
ldapTemplate.unbind(dn);
~~~

`unbind` deletes the entry at the DN. The server may reject it if the entry still has children (non-leaf), ACLs disallow it, or another policy blocks deletion. Deleting an entry does not automatically purge references in databases, caches, or groups on other servers.

### 7.5. Renaming or Moving with rename

~~~java
Name oldDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "minh")
        .build();

Name newDn = LdapNameBuilder
        .newInstance("ou=contractors")
        .add("uid", "minh")
        .build();

ldapTemplate.rename(oldDn, newDn);
~~~

`rename` can change the RDN or parent DN according to operation and server rules. It does not automatically guarantee all references, caches, or data in external systems are updated. Before using it, check naming contexts, permissions, target entry, children, and directory referential integrity.

### 7.6. Equivalents in Repository and Template

| Operation | Repository | LdapTemplate |
| --- | --- | --- |
| Create/save entity | `save(entity)` | `bind(dn, object, attributes)` |
| Read by DN | `findById(dn)` | `lookup(dn, mapper)` |
| Find by property | `findByUid(uid)` | `search(query, mapper)` |
| Update | `save(entity)` per ODM semantics | `modifyAttributes(dn, changes)` |
| Delete | `delete(entity)`/`deleteById(dn)` | `unbind(dn)` |
| Rename/move | Not the primary abstraction for this case | `rename(oldDn, newDn)` |

The two columns are not always semantically identical. Repositories operate on entities via mapping; Template expresses concrete LDAP operations. Read the documentation for your version and test create/update/delete/conflict against the target server.

## 8. Combining Repository and Template in the Same Application

You do not need to pick a single tool for an entire module. A practical organization:

| Layer / Use Case | Tool | Example |
| --- | --- | --- |
| Standard user profile CRUD | `PersonRepository` | Find by uid, read entity, save changes |
| Lightweight list for API | `LdapTemplate` | Read only `uid`/`cn` and map summary |
| Multi-condition searches | `LdapTemplate` | `objectClass` + `uid` + status |
| Simple email update | Repository or Template | Choose per ODM semantics and field-level update needs |
| Edit one `group.member` value | `LdapTemplate` | ADD/REMOVE a single DN |
| Rename/move user | `LdapTemplate` | Explicit Modify DN |

For example, a service can use a repository to locate an entity, then use Template for an operation requiring tight control:

~~~java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import org.example.directory.persistence.PersonEntry;
import org.example.directory.persistence.PersonRepository;
import org.example.directory.application.UserNotFoundException;
import org.example.directory.application.AmbiguousDirectoryIdentityException;

@Service
public class DirectoryProfileService {
    private final PersonRepository repository;
    private final LdapTemplate ldapTemplate;

    public DirectoryProfileService(
            PersonRepository repository,
            LdapTemplate ldapTemplate) {
        this.repository = repository;
        this.ldapTemplate = ldapTemplate;
    }

    public void replacePrimaryEmail(String uid, String email) {
        List<PersonEntry> matches = repository.findByUid(uid);
        if (matches.isEmpty()) {
            throw new UserNotFoundException();
        }
        if (matches.size() != 1) {
            throw new AmbiguousDirectoryIdentityException();
        }

        Name dn = matches.get(0).getDn();
        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", email))
        };
        ldapTemplate.modifyAttributes(dn, changes);
    }
}
~~~

The repository handles finding the entry per the domain model; Template handles modifying the exact attribute. Business rules, authorization, validation, and error mapping remain in the application service.

**Avoid inconsistent dual write paths.** If one use case uses `repository.save` and another uses `modifyAttributes` on the same field, clearly define semantics and test both to avoid overwrites or lost multi-values.

## 9. Decision Tree for Choosing

~~~mermaid
flowchart TD
    A["Start from use case"] --> B{"Stable ODM entity already exists?"}
    B -->|No| C["Use LdapTemplate<br/>lookup/search and mapper"]
    B -->|Yes| D{"Simple CRUD/finders sufficient?"}
    D -->|Yes| E["Use LdapRepository"]
    D -->|No| F{"Need control over filter, scope,<br/>projection, or LDAP operation?"}
    F -->|Yes| G["Use LdapTemplate"]
    F -->|No| H["Check finder capabilities<br/>of repository/version"]
    E --> I{"Any specialized use cases?"}
    G --> I
    H --> I
    I -->|Yes| J["Combine Repository + Template"]
    I -->|No| K["Keep one consistent abstraction"]
~~~

Ask yourself:

1. Does the result need to be a full entity or a small projection?
2. Are the search base and scope fixed by ODM mapping?
3. Do simple finders express all filter conditions?
4. Do you need to edit a specific attribute/value without rewriting the whole entity?
5. Do you need rename, LDAP controls, paging, or server-specific behavior?
6. Do you need to control returned attribute sets and result limits?

If the answer to questions 4–6 is yes, Template is usually the better fit.

## 10. Security When Using Both Abstractions

Repositories are not automatically safer than Template, and Template is not automatically riskier than repositories. Both execute under the bind identity's privileges and must obey directory policies.

Principles:

- **Filters:** use the query builder or Filter API; never concatenate raw input into filters.
- **Attribute names:** if selected dynamically, use an allowlist; query builders mainly protect values, not arbitrary attribute names.
- **DNs:** use `Name`/`LdapNameBuilder`/`Rdn`; never concatenate strings from client data.
- **Search base/scope:** fix or allowlist per use case; never let clients search the entire suffix arbitrarily.
- **Projections:** request only necessary attributes.
- **ACLs:** grant the service account least-privilege read/write permissions.
- **Credentials:** obtain from a secret manager/environment; never hardcode or log passwords.
- **TLS:** verify CA and hostname when using LDAPS/StartTLS.
- **Authorization:** verify the caller is allowed to act on the target user/group; broad service bind permissions do not replace application-level authorization.
- **Errors:** never return raw LDAP diagnostic messages, internal DNs, or stack traces to clients.

Unsafe example:

~~~java
import javax.naming.directory.SearchControls;

String filter = "(uid=" + request.getParameter("uid") + ")";
ldapTemplate.search(
        "ou=people",
        filter,
        SearchControls.SUBTREE_SCOPE,
        mapper);
~~~

Example using the query builder:

~~~java
ldapTemplate.search(
        query().base("ou=people")
               .where("uid").is(validatedUid),
        mapper);
~~~

The query builder escapes filter values; you still need business validation, base/scope restrictions, and authorization.

## 11. Performance and Scalability

### 11.1. Read Only What You Need

Repositories typically return full entities per ODM mapping. Template can request only:

~~~java
.attributes("uid", "cn")
~~~

Projections reduce read volume, especially when entries hold binaries/photos, certificates, or many attributes unneeded by the use case.

### 11.2. Bound Searches

With Template, set a narrow search base, appropriate scope, and count/time limits within the request budget. Never use `SUBTREE` across a broad naming context when only one OU is needed. **Spring Data LDAP repositories do not support paging/sorting**; when LDAP paging is needed, use Spring LDAP's paging/control mechanisms such as `DirContextProcessor` appropriate for your server and version. Never load an entire directory into memory.

### 11.3. Avoid N+1 Searches

If a group has thousands of member DNs, do not look up each member sequentially one by one. Consider batch resolution, grouped search conditions, TTL-bounded caching, and response size limits. Handle stale member DNs, referrals, ACLs, and members located in other naming contexts.

### 11.4. Do Not Assume Multiple Operations Form a Transaction

A service might run:

1. Search user.
2. Modify user.
3. Modify group membership.
4. Write audit log to database.

These operations do not automatically form an ACID transaction across LDAP and the database. If step 3 or 4 fails after step 2, you need checkpointed workflows, conditional retries, or reconciliation. Spring's `@Transactional` does not turn multiple LDAP operations into a distributed transaction.

## 12. Testing: Testing the Abstraction and Testing the Server

Split testing into layers:

| Test Type | What to Verify | Approach |
| --- | --- | --- |
| Service unit tests | Repository/Template selection rules, handling 0/1/many results | Mock repository/Template |
| Repository integration | ODM mapping, finders, CRUD, and DNs | Real test LDAP server or suitable embedded LDAP |
| Template integration | Base, scope, filter, projection, modify, rename | Test directory with matching schema |
| Security tests | ACLs, TLS, bind identity, filter escaping | Configure test server with restricted permissions |
| Compatibility tests | Vendor/version differences | Run on the same server type as production |

### 12.1. Testing a Repository Finder

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class PersonRepositoryIntegrationTest {
    @Autowired PersonRepository repository;

    @Test
    void findsPersonByUid() {
        List<PersonEntry> results = repository.findByUid("test-user");

        assertEquals(1, results.size());
        assertEquals("test-user", results.get(0).getUid());
    }
}
~~~

Fixtures must be seeded before tests and cleaned up afterward. This test verifies the finder against a real directory, not just that a method was called.

### 12.2. Testing Template Scope and Projection

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class PersonSearchIntegrationTest {
    @Autowired PersonSearchService searchService;

    @Test
    void findsUserWithinConfiguredSubtree() {
        List<PersonSearchService.PersonSummary> results =
                searchService.findByUid("test-user");

        assertEquals(1, results.size());
        assertEquals("test-user", results.get(0).uid());
    }
}
~~~

To verify projection, add a test fixture containing a sensitive attribute and verify the DTO does not contain that field. LDAP query projection and API DTOs serve as two distinct protective layers.

### 12.3. Selection Test Matrix

| Case | Repository | LdapTemplate |
| --- | --- | --- |
| Simple finder by uid | Verify derived query and uniqueness | Verify equivalent filter |
| Nonexistent username | Returns empty/not found per contract | Search returns empty |
| Duplicate username | Service detects multiple results | Search returns multiple results |
| Nested OUs | Verify base/finder behavior | Verify `OBJECT`/`ONELEVEL`/`SUBTREE` |
| Multi-valued attribute | ODM collection mapping if configured | Read all values from `Attributes` |
| Attribute absent in schema | Mapping/write rejected by server per schema | Modify rejected by server per schema |
| DN with special characters | ID `Name` mapped properly | `LdapNameBuilder` builds valid DN |
| Update one attribute | Verify save semantics | Correct `ModifyAttribute` type |
| Rename/move | Check abstraction limits | Rename and re-read old/new DN |
| Missing ACL permission | Repository returns appropriate error | Template returns appropriate error |
| Special filter input | Derived finder safe per implementation | Query builder escapes value |

Mocking tests application logic, but does not prove the LDAP server enforces schemas, ACLs, controls, or rename semantics identically to production.

## 13. Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Repository does not find user | Finder searches wrong base or `uid` missing from ODM mapping | Check `@Entry.base`, `ContextSource` base, and attribute mapping |
| `findById` receives username and finds nothing | `findById` expects a DN, not `uid` | Use a `uid` finder or Template search |
| Template search misses child OUs | Used `ONELEVEL` instead of `SUBTREE` | Choose the scope matching business rules |
| Search returns too many entries | Base DN too broad or filter under-constrained | Narrow base/filter and set limits |
| Attribute missing from result | Projection omitted it or ACL hides it | Check `attributes(...)` and permissions |
| `save` overwrites/loses values | Misunderstood ODM or multi-value semantics | Test create/update and use `modifyAttributes` for field-level edits |
| `bind` reports entry exists | DN already has an entry | Handle conflict; do not treat `bind` as upsert |
| `modify` fails with schema violation | Missing MUST attribute or wrong `objectClass`/syntax | Verify schema and attributes |
| `rename` fails | Wrong DN/base, target DN exists, ACL, or server restriction | Inspect result code and check server policy |
| Multiple operations leave partial data | No multi-entry transactions | Design journal/reconciliation |
| Raw filter suffers injection | Concatenated input into filter string | Use `LdapQueryBuilder`/Filter API |

## 14. Practice Exercises

1. Write a `PersonEntry` and `PersonRepository` with finder `findByUid`. State your assumptions about base DN and uniqueness.
2. Write the same query with `LdapTemplate` using `SUBTREE` and a projection of only `uid`/`cn`. Compare line count and control.
3. Find a user with `uid` across two different OUs. Why must you handle multi-entry results?
4. Use `lookup` when the DN is known and `search` when only the email is known. Compare the two operations.
5. Create an `inetOrgPerson` entry using `bind`. Which MUST attributes are required by the schema?
6. Update a `mail` value using `modifyAttributes`. When should you use ADD, REMOVE, and REPLACE?
7. Move a user to another OU with `rename`. What should you check regarding naming contexts, ACLs, and DN references?
8. Design a use case combining a repository and Template without duplicating business logic.
9. Write an integration test proving `ONELEVEL` scope does not find a user in a grandchild OU while `SUBTREE` does.
10. Explain why `@Transactional` does not guarantee rollback across multiple LDAP operations.

## 15. Summary

**LdapRepository** suits simple CRUD and finders on ODM entities. It keeps code entry-oriented, reduces repetitive mapping, and makes services easier to read. **LdapTemplate** suits use cases requiring explicit control over search base, scope, filters, projections, multi-valued attributes, or LDAP operations such as `modify`, `rename`, and `unbind`.

Both abstractions can coexist in the same application. Use repositories for common entity-centric flows and Template for operations needing explicit LDAP control. Whichever you choose, the application must still manage DNs, schemas, ACLs, TLS, filter escaping, query limits, and directory errors. Repositories do not provide JPA-style dirty checking or ACID transactions, and Template does not make queries safe if bases, filters, and permissions are left unchecked.

### References

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — `LdapRepository`, ODM mapping, and query methods.
- [Spring Data LDAP — LDAP Repositories](https://docs.spring.io/spring-data/ldap/reference/ldap.html) — `Name` IDs, `LdapQuery`, paging/sorting limits, and repository support.
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html) — `findAll(LdapQuery)`, `findOne(LdapQuery)`, and CRUD contract.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, query builder, `ContextMapper`, and LDAP operations.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — base, scope, projection, count/time limits, and `LdapQueryBuilder` filter criteria.
- [Spring LDAP — LdapTemplate Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `lookup`, `search`, `bind`, `modifyAttributes`, `rename`, and `unbind`.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — LDAP Search, Modify, Modify DN, and result codes.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — DN, entry, attribute types, and `objectClass`.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — LDAP filter syntax and escaping.
