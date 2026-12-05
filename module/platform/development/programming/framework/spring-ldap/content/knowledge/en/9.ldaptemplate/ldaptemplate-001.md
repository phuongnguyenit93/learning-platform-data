# The Role of LdapTemplate in Spring LDAP

## Learning Objectives

After this lesson, you will be able to:

- Explain why `LdapTemplate` is the central API of **Spring LDAP core** when working with LDAP in Java.
- Describe the relationship between `ContextSource`, JNDI `DirContext`, `LdapTemplate`, the LDAP server, and result-mapping objects.
- Use `search`, `lookup`, `modifyAttributes`, and entry management operations properly with respect to DN, filter, schema, and access permissions.
- Choose `AttributesMapper`, `ContextMapper`, `LdapQuery`, or lower-level APIs depending on your needs.
- Distinguish the role of `LdapTemplate` from `LdapClient`, Spring Data LDAP repositories, and Spring Security LDAP.
- Apply filter/DN escaping, search limits, TLS, pooling, error handling, and integration testing principles to operate on a directory safely.

This lesson belongs to the **LdapTemplate** chapter of the **SPRING_LDAP** module. In this module, you progress from DNs, schemas, LDAP filters, and searches to entry operations, `ContextSource` configuration, authentication, TLS, and testing. `LdapTemplate` connects those concepts in a practical Spring LDAP API.

## 1. Why Is LdapTemplate Needed?

LDAP is a directory service that stores data by **Distinguished Name (DN)** and attributes. An employee entry might look like this:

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

Suppose an HR application needs to find an employee by `uid`, read `cn` and `mail`, update `telephoneNumber`, or add the employee to a group. When using **plain JNDI**, a developer typically has to:

1. Prepare the connection environment and credentials.
2. Create a `DirContext`.
3. Build the filter, DN, and `SearchControls`, then execute the operation.
4. Iterate over `NamingEnumeration` if the query returns multiple entries.
5. Convert `Attributes` into a DTO/entity.
6. Close the enumeration and context, and handle `NamingException` even when the operation fails.

These resource management and exception translation steps are repetitive. **`LdapTemplate` encapsulates those repetitive parts into a template**, allowing application code to focus on **which query to run** and **how the results should be mapped**.

Short example:

~~~java
List<String> names = ldapTemplate.search(
    "ou=people",
    "(uid=lan)",
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
~~~

This example assumes the service account is permitted to read the `cn` attribute and that the matching entry has a `cn`. In code handling user input, you should construct filters using `EqualsFilter` or a safe builder, as shown in later examples.

**The main benefit of `LdapTemplate` is not turning LDAP into SQL or hiding DNs completely.** It is a utility layer for LDAP operations that manages contexts and callbacks consistently across a Spring application.

## 2. Where Does LdapTemplate Fit in the Architecture?

~~~mermaid
flowchart TB
    App["Controller / Business Service"]
    Template["LdapTemplate<br/>search · lookup · modifyAttributes · bind · unbind"]
    Mapper["AttributesMapper / ContextMapper<br/>Convert entry to Java object"]
    Context["ContextSource<br/>Configure URL · base DN · credentials"]
    JNDI["JNDI DirContext<br/>Connect and perform LDAP operations"]
    Server[("LDAP server<br/>Entry · schema · ACL · index")]
    App --> Template
    Template --> Mapper
    Template --> Context
    Context --> JNDI
    JNDI <--> Server
    Mapper --> App
~~~

In this flow:

- **Service** expresses the business requirement, such as "find a profile by employee ID".
- **`LdapTemplate`** executes search/read/modify operations using the Spring LDAP API.
- **`ContextSource`** provides a context configured with the server, base DN, and connection account.
- **JNDI LDAP provider** sends requests to the LDAP server.
- **LDAP server** checks the schema, search filter, ACLs, matching rules, and bind permissions.
- **Mapper** determines how directory data is converted into Java values.

The `LdapTemplate` object is usually declared as a **reusable bean** and injected into services. It does not store the "logged-in user" on each `search` call. The identity performing the operation depends on the context obtained via `ContextSource` and how the authentication flow is configured.

### 2.1. Relationship with JNDI

`LdapTemplate` is built on top of the JNDI API, but application code usually does not need to hold a `DirContext` or close it manually for each query. The template manages the resource lifecycle owned by its operations.

With callbacks, application code must still adhere to the API contract: if you create independent resources, streams, or an enumeration outside the template's lifecycle, that code must manage those resources itself. Do not assume Spring will automatically release every Java object created inside a callback.

### 2.2. Relationship with ContextSource

Spring LDAP's `ContextSource` plays a role similar to `DataSource` in JDBC: it provides contexts for accessing the directory. `LdapTemplate` takes a `ContextSource` and uses it when invoking operations.

Misconfiguring the **URL, base DN, bind DN, or credentials** affects template results even if the Java syntax is valid. Therefore, you need to know accurately:

~~~text
LDAP endpoint:       ldaps://ldap.example.org:636
ContextSource base:  dc=example,dc=org
Service bind DN:     uid=directory-reader,ou=services,dc=example,dc=org
Search base:         ou=people
Full target DN:      uid=lan,ou=people,dc=example,dc=org
~~~

When `ContextSource` already sets the base `dc=example,dc=org`, many `LdapTemplate` APIs accept names **relative** to that base. Passing the full DN again where a relative DN is expected can duplicate the path or cause entry-not-found errors.

## 3. Configuring LdapTemplate in Spring Boot

For a Spring Boot application with appropriate LDAP support, connection configuration can look like:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # Provide spring.ldap.password via a secret manager or environment variable.
~~~

A dependency option when you want to use Spring LDAP and Spring Data LDAP infrastructure managed by Boot:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

If you only need Spring LDAP core without repositories, you can use the `org.springframework.ldap:spring-ldap-core` dependency along with compatible Spring dependencies; auto-configuration availability depends on the Spring Boot version and conditions. You do not necessarily need `spring-data-ldap` or `spring-security-ldap` to call `LdapTemplate`.

With the right classpath and configuration, Spring Boot can create `ContextSource` and `LdapTemplate` beans. A service receives the template via its constructor:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class EmployeeDirectoryService {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }
}
~~~

You should not instantiate `new LdapTemplate(...)` on every HTTP request when a managed bean is already available. Reusing the bean keeps connection configuration, exception handling, and access policies consistent.

### 3.1. Manual Configuration in Spring Framework

When not relying on auto-configuration, you can define both beans yourself:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=directory-reader,ou=services,dc=example,dc=org"
        );
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

This is a minimal configuration example. In production, secrets must be provisioned and rotated through a managed mechanism; server certificates must be verified, and the bind account's permissions must be restricted. When the bean is managed by Spring, the container handles the `LdapContextSource` lifecycle. If instantiated outside the container, you must follow the initialization contract of your Spring LDAP version, such as calling `afterPropertiesSet()`.

### 3.2. Do Not Confuse Auto-Configuration with Custom Beans

Some auto-configuration conditions may **back off** when the application already declares a bean of the same type. If a service cannot inject `LdapTemplate`, check your dependencies, configuration properties, existing beans, and the auto-configuration conditions of the version in use. Avoid creating multiple templates pointing to different bases or servers without clear bean qualifiers.

## 4. LdapTemplate Operation Groups

`LdapTemplate` provides APIs for many directory operations. The names below describe typical functional groups, which does not mean every overload is identical across versions:

| Group | Typical API | Purpose |
| --- | --- | --- |
| Search | `search(...)` | Find multiple entries by search base, scope, and filter |
| Read entry by DN | `lookup(...)` | Retrieve an entry with a known DN and map its data |
| Add entry | `bind(...)` | Create a new entry in the directory |
| Modify attributes | `modifyAttributes(...)` | Add, replace, or remove attribute values |
| Delete entry | `unbind(...)` | Delete an entry by DN, subject to directory rules |
| Rename/move | `rename(...)` | Change DN/RDN according to server capabilities and permissions |
| LDAP-level authentication | `authenticate(...)` | Verify credentials in certain LDAP operation flows |
| Lower-level operations | Callbacks/execute depending on API | When finer-grained control over `DirContext` is needed |

**Terminology note:** `bind` in data management can mean **adding an entry**, whereas "LDAP bind authentication" means **authenticating a connection identity** with credentials. Do not confuse these two operations. Adding an entry does not automatically authenticate a web user.

Whether an operation is complete and valid still depends on the server: schemas may require mandatory objectClasses/attributes, ACLs may forbid updates/deletions, and rename/move may have restrictions.

## 5. Search: The Most Common Operation

A search request consists of:

1. **Search base**: which branch to start from.
2. **Search scope**: whether to inspect the base, immediate children, or the entire subtree.
3. **Filter**: which entries match the condition.
4. **Returning attributes**: which attributes need to be retrieved.
5. **Mapper**: what Java type the result data should be converted into.

Example using `LdapTemplate` to find an employee by `uid`:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class EmployeeSearchService {

    public record EmployeeSummary(
        String uid,
        String commonName,
        String email
    ) {}

    private final LdapTemplate ldapTemplate;

    public EmployeeSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<EmployeeSummary> findByUid(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"}
        );
        controls.setCountLimit(50);
        controls.setTimeLimit(2_000);

        String filter = new EqualsFilter("uid", uid).encode();

        return ldapTemplate.search(
            "ou=people",
            filter,
            controls,
            (AttributesMapper<EmployeeSummary>) attrs ->
                new EmployeeSummary(
                    required(attrs, "uid"),
                    required(attrs, "cn"),
                    optional(attrs, "mail")
                )
        );
    }

    private static String required(Attributes attrs, String name)
            throws javax.naming.NamingException {

        Attribute value = attrs.get(name);
        if (value == null || value.size() == 0) {
            throw new IllegalArgumentException(
                "Missing LDAP attribute: " + name
            );
        }
        return (String) value.get();
    }

    private static String optional(Attributes attrs, String name)
            throws javax.naming.NamingException {

        Attribute value = attrs.get(name);
        if (value == null || value.size() == 0) {
            return null;
        }
        return (String) value.get();
    }
}
~~~

This example assumes `uid` and `cn` are readable strings, `mail` is optional, and `ContextSource.base` is configured as `dc=example,dc=org`. If an attribute is binary or multivalued, you must adapt the mapping logic accordingly.

### 5.1. Why Use EqualsFilter?

A common mistake is concatenating user input:

~~~java
String filter = "(uid=" + username + ")";
~~~

If `username` contains `*`, `(`, `)`, or a backslash, the filter can change meaning or be exploited to broaden the search condition. `EqualsFilter` encodes the **input value** according to LDAP filter syntax:

~~~java
String filter = new EqualsFilter("uid", "lan*").encode();
// The * in the value is escaped so it does not act as a wildcard.
~~~

When you intentionally want a substring/prefix search, use a query builder or encode the data portion separately and add wildcards controlled by your code. **Filter escaping differs from DN escaping**: commas in DNs, DN/RDN values, and filter characters follow different rules.

### 5.2. Why Is SearchControls Important?

`SearchControls` belongs to JNDI (`javax.naming.directory`), not a Spring-specific class. It defines the search scope and limits:

| Scope | Meaning | Example |
| --- | --- | --- |
| `OBJECT_SCOPE` | Only the entry at the search base | Checking a known DN |
| `ONELEVEL_SCOPE` | Only immediate child entries | Listing entries in a flat OU |
| `SUBTREE_SCOPE` | The base and all descendant entries | Finding users across nested OUs |

In the example above, `SUBTREE_SCOPE` is appropriate if users reside in both `ou=people` and sub-OUs such as `ou=engineering,ou=people`. `ONELEVEL_SCOPE` may miss deeper entries even when the filter is right.

`setCountLimit(50)` limits the number of returned entries as requested; it **does not** prove that only 50 entries matched or that the server only inspected 50 entries. `setTimeLimit(2_000)` is a JNDI search time limit, **different** from connection/TLS timeouts. When limits are exceeded, the provider may throw an exception or return partial results depending on server behavior.

### 5.3. Search Is Not Equivalent to a SQL Query

Example LDAP filter:

~~~ldap
(&(objectClass=inetOrgPerson)(|(sn=Nguyen)(cn=Lan*)))
~~~

This means: entries with `objectClass=inetOrgPerson` and either `sn=Nguyen` **or** `cn` starting with `Lan`. Evaluation order, optimization level, attribute matching rules, and indexes are all determined by the server.

Do not mechanically equate `(cn=Lan*)` syntax with SQL `LIKE 'Lan%'`. LDAP is a directory with schemas, DNs, RDNs, scopes, and ACLs; it does not share the same join, relational, or transactional model as an RDBMS.

## 6. Mapper: What Java Object Does Search Output?

`LdapTemplate` does not automatically know whether your business logic wants an `EmployeeSummary`, a `GroupView`, or a list of strings. You pass a mapper callback to decide how entries are processed.

### 6.1. AttributesMapper: When You Only Need Attributes

`AttributesMapper<T>` receives the `Attributes` of an entry. It is suitable when converting `cn`, `uid`, and `mail` into lightweight DTOs:

~~~java
List<String> emails = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (AttributesMapper<String>) attrs -> {
        var mail = attrs.get("mail");
        return mail == null ? null : (String) mail.get();
    }
);
~~~

When a mapper can return `null`, define how the application handles that value; returned data may need filtering or representation as an `Optional`/DTO per your contract. Do not treat a missing attribute as impossible just because a common schema includes `mail`.

Some attributes are **binary** or **multivalued**. `Attribute.get()` retrieves only **one** value; to retrieve all values, use `Attribute.getAll()` and close the `NamingEnumeration` if your code owns it directly.

### 6.2. ContextMapper: When You Need the DN

If the result also needs the DN or context manipulation utilities, use `ContextMapper<T>` and `DirContextOperations`:

~~~java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

record DirectoryIdentity(String dn, String uid) {}

public List<DirectoryIdentity> findIdentities(
        LdapTemplate template, String uid) {

    return template.search(
        "ou=people",
        new EqualsFilter("uid", uid).encode(),
        (ContextMapper<DirectoryIdentity>) context -> {
            DirContextOperations entry = (DirContextOperations) context;
            return new DirectoryIdentity(
                entry.getDn().toString(),
                entry.getStringAttribute("uid")
            );
        }
    );
}
~~~

`DirContextOperations` is a Spring LDAP abstraction typically implemented by `DirContextAdapter`. `getDn()` provides the DN relative to the API context; verify whether it is relative or full in your actual configuration before storing it as an external system identifier.

### 6.3. When to Use ODM Instead of a Mapper?

Spring LDAP also includes **Object-Directory Mapping (ODM)** with annotations such as `@Entry`, `@Id`, and `@Attribute`. If multiple services access a stable entry type, ODM reduces manual mappers. Spring Data LDAP can layer `LdapRepository` on top of ODM to provide a repository API.

However, **ODM is not a prerequisite for using `LdapTemplate`**. When queries are flexible, involve multiple objectClasses, or require special control over DNs/filters/attributes, direct mappers can be simpler and clearer.

## 7. Lookup: Reading a Single Entry with a Known DN

`lookup` is used when the application already knows the entry's name, such as:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

If `ContextSource` has base `dc=example,dc=org`, the relative DN is `uid=lan,ou=people`.

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public String readCommonName(LdapTemplate template, String uid) {
    Name dn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", uid)
        .build();

    return template.lookup(
        dn,
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("cn").get()
    );
}
~~~

**Why use `LdapNameBuilder`?** An RDN value can contain commas, plus signs, leading/trailing spaces, or characters that require escaping. The builder works with DN components instead of error-prone string concatenation like `"uid=" + uid + ",ou=people"`. This is **DN escaping**, independent of `EqualsFilter` used for filters.

`lookup` is appropriate when the **DN is already known**. If you only know the username without knowing the DN, or if users are spread across multiple OUs, search by the identifying attribute with an appropriate scope, then use the actual DN of the found entry.

Do not turn every lookup exception into `null` to conclude that a user does not exist. `NameNotFoundException`, permission errors, timeouts, TLS errors, and bind failures have different causes and handling requirements.

## 8. Write Operations: modify, bind, unbind, and rename

`LdapTemplate` is not just a search tool. It also allows managing entries, provided that **the LDAP server accepts the operation and the bind account has appropriate permissions**.

### 8.1. Updating an Attribute with modifyAttributes

Example replacing an employee's `telephoneNumber`:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void updatePhone(
        LdapTemplate template,
        String uid,
        String phone
) {
    Name dn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", uid)
        .build();

    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phone)
        )
    };

    template.modifyAttributes(dn, changes);
}
~~~

This example assumes `uid` is the RDN component in the expected OU, `telephoneNumber` is permitted by the schema and updatable, and the connection account has write permissions. `REPLACE_ATTRIBUTE` replaces the attribute's value; when business logic requires adding or removing a single value in a multivalued attribute, use the appropriate modification operation (`ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE`) to avoid unintentionally overwriting the entire set of values.

**Do not use a raw string DN directly from an HTTP request to modify an entry.** Resolve the entry by an identifier and verify business authorization before constructing the DN or accessing the directory.

### 8.2. Adding an Entry with bind

In Spring LDAP's data management APIs, `bind` can create a new entry. An example using JNDI `Attributes`:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void createPerson(
        LdapTemplate template,
        String uid,
        String commonName,
        String surname
) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();

    Attributes attrs = new BasicAttributes(true);

    Attribute classes = new BasicAttribute("objectClass");
    classes.add("top");
    classes.add("person");
    classes.add("organizationalPerson");
    classes.add("inetOrgPerson");

    attrs.put(classes);
    attrs.put("uid", uid);
    attrs.put("cn", commonName);
    attrs.put("sn", surname);

    template.bind(dn, null, attrs);
}
~~~

This example uses `BasicAttributes(true)` so attribute IDs in the collection are case-insensitive. It **does not change the LDAP server's equality matching rules**. The entry must also comply with objectClasses, RDN rules, required attributes, data validity, and ACLs. Whether a server allows creating an `inetOrgPerson` entry under `ou=people` depends on the directory and deployed schema.

In LDAP, an existing entry name or constraint violation typically causes the server to reject the operation; the template does not automatically turn the operation into an "upsert" like some ORMs.

### 8.3. Deleting and Renaming DNs

- `unbind(...)` deletes an entry by DN. Some servers disallow deleting entries that still have children or apply specific ACLs.
- `rename(...)` changes a DN/RDN according to server capabilities, which can affect naming attributes and references in the directory.
- Do not assume changing `cn` or `uid` via `modifyAttributes` is equivalent to changing the DN. If `uid` is part of the entry's RDN, changing the RDN requires an appropriate rename operation.

**In particular:** LDAP does not provide multi-entry transactions equivalent to relational database transactions by default. If you create an entry and then add it to a group and the second step fails, you must design appropriate compensation, auditing, or idempotency mechanisms.

## 9. LdapTemplate vs. LdapClient, Spring Data LDAP, and Spring Security LDAP

| Tool | When It Fits | What Not to Assume |
| --- | --- | --- |
| **`LdapTemplate`** | Need search, lookup, entry CRUD, mappers/callbacks with JNDI context management | Does not manage HTTP login/sessions by itself |
| **`LdapClient`** | Want a fluent API for LDAP operations in Spring LDAP core | Not a repository, does not provide ODM itself like `LdapTemplate` |
| **Spring LDAP ODM** | Have stable LDAP entities and need annotation-based mapping | Does not change server schema or ACLs |
| **Spring Data LDAP** | Want `LdapRepository` for entities and repository operations | Not `JpaRepository` and not an authentication tool |
| **Spring Security LDAP** | Login/bind authentication, loading authorities, and securing endpoints | Does not provide a general-purpose business entry management API like the template |

### Example Combining Three Purposes

An internal application has three services:

~~~text
SecurityConfiguration
  -> Spring Security LDAP: authentication and authority mapping

EmployeeProfileService
  -> LdapTemplate: read profile attributes by uid/DN

GroupAdministrationService
  -> LdapTemplate or repository: update groups/members
~~~

They may access the same LDAP server while using different **account permissions, search bases, and limits**. An account used to search employee information should have minimal read permissions; group modification operations require appropriate write permissions.

Do not treat the result of `ldapTemplate.search("(uid=lan)")` as proof that a user has authenticated. An entry can exist while the password is wrong, the account is locked, or the user lacks permission to access the application.

### When Is Template authenticate Useful?

`LdapTemplate` provides LDAP-level authentication capabilities for specific flows. However, for web applications using Spring Security, the appropriate approach is usually **Spring Security LDAP** to integrate bind results with `SecurityContext`, login mechanisms, authorities, and endpoint authorization.

The service bind account used by `LdapTemplate` to read entries is also **not synonymous** with the user identity logged into an HTTP session.

## 10. Exception Handling and Resource Management

When using JNDI directly, you typically handle `javax.naming.NamingException`. Spring LDAP translates many JNDI errors into its own exception hierarchy following Spring's pattern, so application code does not have to declare JNDI checked exceptions in every service.

This **does not mean every LDAP error becomes the same exception type**. Distinguish them:

| Error Category | Typical Symptom | Handling Approach |
| --- | --- | --- |
| Entry does not exist | Wrong lookup DN or deleted entry | Handle "not found" per business logic |
| Invalid filter/DN | Cannot parse filter, naming error | Fix filter/DN construction, validate input |
| Schema violation | Missing `sn`, invalid objectClass/attribute type | Check schema and values being written |
| Insufficient permissions | Cannot read or modify entry | Check ACLs and context identity |
| Bind failure | Invalid credentials or account policy | Check configuration or authentication flow |
| Connection/TLS | Server unreachable, timeout, certificate error | Check DNS, port, truststore, and TLS |
| Size/time limits | Partial results or limit exception | Narrow scope/filter, adjust limits/paging |

**Avoid the following pattern:**

~~~java
try {
    return ldapTemplate.search(...);
} catch (Exception ignored) {
    return List.of(); // Wrong if all errors become "no data"
}
~~~

If an operation fails due to TLS or insufficient permissions, returning an empty list can mislead business logic into concluding the user does not exist. Instead, classify errors, return appropriate statuses at the application layer, and log technical details in a controlled manner.

### 10.1. Do Not Log Sensitive Information

- Do not log `userPassword`, bind passwords, or tokens.
- Avoid logging full DNs, phone numbers, emails, and sensitive identifying data unless operationally required.
- Do not log the entire JNDI environment because it may contain `Context.SECURITY_CREDENTIALS`.
- For authentication errors, do not expose account details or internal schemas to clients.

### 10.2. Template Reduces Resource Leaks but Does Not Eliminate Operational Concerns

`LdapTemplate` handles closing and managing contexts/enumerations for the standard operations it provides. However, query performance still depends on the server, schema, and connection pool. If an application mapper opens another connection itself or holds a stream/resource outside the callback lifecycle, the application must still manage those resources.

## 11. Performance: What LdapTemplate Helps With and What It Does Not

`LdapTemplate` reduces JNDI boilerplate, provides an accessible API, and supports mapping. It **does not** automatically make an overly broad filter fast.

Key factors include:

- **Search base and scope**: search under `ou=people` rather than all of `dc=example,dc=org` when only employees are needed.
- **Filters and indexes**: equality on `uid` differs from a substring filter like `(cn=*a*)`; the server must have appropriate indexes for optimization.
- **Number of returned attributes**: request only `uid` and `cn` when the UI does not need photos, certificates, or large attributes.
- **Result limits**: configure `countLimit`, `timeLimit`, and a paging strategy according to the business contract.
- **Mapped data volume**: constructing tens of thousands of DTOs incurs memory and CPU overhead.
- **Concurrency and pooling**: increasing pool size indefinitely can overload the LDAP server rather than improve latency.
- **TLS and networking**: LDAPS/StartTLS requires proper certificate configuration, appropriate timeouts, and controlled connection reuse.

### 11.1. Prefix and Substring Are Not Equivalent

Example:

~~~ldap
(uid=lan)
(cn=Lan*)
(cn=*Lan*)
~~~

The first filter is equality; the subsequent ones are substring filters. They differ in selectivity and index usage. `*` is not "smart search"; `(cn=*)` is a presence check, which can often return a very large number of entries.

For autocomplete screens, limit overly short prefixes, debounce input, set a maximum result count, and measure performance against a representative server. The template cannot automatically detect whether a query risks overloading the server if the application passes an uncontrolled filter.

### 11.2. Paging and Complete Results

When iterating over many entries, LDAP supports Simple Paged Results (RFC 2696) if both server and client support it. Paging manages how results are received; it is **not** a guarantee that the query will be inexpensive or exempt from server-side limits.

Do not treat `countLimit(100)` as pagination. It only caps the number of entries returned for a single request; it neither provides a mechanism to fetch the next page nor proves the full result set has only 100 entries.

## 12. Security When Using LdapTemplate

### 12.1. Protect the Transport Channel

Configure `ldaps://` or StartTLS appropriate for the directory, validate the certificate chain and hostname, and manage the truststore properly. Do not disable certificate verification to "fix" `SSLHandshakeException`.

A secret manager helps protect passwords at rest and during provisioning, but it **does not encrypt data in transit** if the LDAP connection itself is unprotected.

### 12.2. Least Privilege for Service Accounts

Do not grant full directory admin rights to a `ContextSource` simply because many operations are needed. If groups must be edited or users managed, consider separate connections/accounts with dedicated ACLs and application-layer authorization checks.

When using `modifyAttributes`, the permissions of the API caller **and** the permissions of the bind account executing the LDAP operation are two separate control layers. A successfully authenticated user is not automatically permitted to modify the entire directory.

### 12.3. Pooling and Context Identity

Connection pooling must be configured appropriately for service account usage, user-identity binds, StartTLS, and server policies. Do not assume all contexts are interchangeable for reuse. In particular, a context bound with a user's identity must have its lifecycle handled properly so permissions do not bleed across requests.

### 12.4. Escape at the Right Layer

| Data | Appropriate Tool/Method | Common Mistake |
| --- | --- | --- |
| Values in search filters | `EqualsFilter`, query builders, filter encoding | Directly concatenating input into `(uid=...)` |
| Values in DN/RDN | `LdapNameBuilder`, `Rdn` | Concatenating `"uid=" + value + ",ou=people"` |
| Attributes written to LDAP | `Attributes`, `ModificationItem`, mapper/ODM | Assuming Java fields automatically satisfy the schema |
| Application access rights | Spring Security / business authorization | Treating a search match as proof of login |

## 13. How to Test LdapTemplate?

### 13.1. Unit Testing the Mapping Logic

If converting `Attributes` to a DTO is complex enough, extract it into a pure function and test it with `BasicAttributes`:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

Attributes attrs = new BasicAttributes(true);
attrs.put("uid", "lan");
attrs.put("cn", "Nguyen Lan");
attrs.put("mail", "lan@example.org");

String cn = (String) attrs.get("CN").get();
System.out.println(cn); // Nguyen Lan
~~~

`BasicAttributes(true)` only specifies that the Java collection looks up attribute IDs case-insensitively; it **does not** change LDAP matching rules on the server.

Unit tests should cover missing attributes, multivalued attributes, binary types, attribute names with options, and how mappers handle unexpected data. However, these tests do not prove that search bases, scopes, filters, or ACLs are correct on the server.

### 13.2. Integration Testing with a Test LDAP Server

Use a test LDAP server (for example, embedded UnboundID or an isolated test directory) with appropriate data and schema. Verify:

1. **Search**: equality filter with `uid=lan`; input values containing `*`, `(`, `)`, `\` do not alter filter meaning.
2. **DN**: names with commas, spaces, and escaped characters; DNs relative to the base resolve properly.
3. **Scope**: `ONELEVEL` skips entries in nested OUs; `SUBTREE` finds them.
4. **Lookup**: existing/non-existing entries; mapper handles missing attributes.
5. **Write**: adding entries, updating phone numbers, renaming DNs, and deleting entries according to schema and ACLs.
6. **Multivalued attributes**: updating group membership does not accidentally erase existing values.
7. **Security**: read-only accounts cannot modify; bind and TLS errors are classified properly.
8. **Limits**: results with many entries, count/time limits, paging, and timeouts.
9. **Pooling**: context reuse does not mix identities or leak connections.
10. **Operational errors**: unreachable server or invalid certificate; application does not falsely return "user not found".

### 13.3. Choosing the Right Testing Level

| Test Type | Verifies Well | Cannot Fully Prove |
| --- | --- | --- |
| Mapper unit test | Rules converting `Attributes` into DTOs | LDAP server schema, search scope, ACLs |
| Embedded LDAP integration test | Many end-to-end operations, DN/filter/schema tests | Full differences of the production server |
| Test against representative server | Actual ACLs, TLS, indexing, and configuration | Production load without load testing |
| Performance test | Latency, throughput, timeouts, impact of indexes/pools | Future scenarios not represented in test data |

There is no need for synthetic benchmarks claiming "`LdapTemplate` is X times faster than JNDI". The template primarily improves **code and resource management**; actual performance depends far more on the LDAP requests themselves and the server.

## 14. Practical Scenario

**Problem:** An employee management application needs to display profiles by `uid`, allow updating `telephoneNumber` after checking HR permissions, and search for users across multiple sub-OUs.

You are given:

~~~text
ContextSource.base = dc=example,dc=org

ou=people
├── uid=lan
└── ou=engineering
    └── uid=minh
~~~

Design:

1. A method to search by `uid` with `SUBTREE_SCOPE`.
2. A mapper that retrieves only `uid`, `cn`, and `mail`, allowing `mail` to be absent if business rules permit.
3. A method to update the phone number using a **verified DN**.
4. A mechanism to protect the update API with authorization before calling the template.
5. A way to distinguish timeouts, ACL errors, and entry-not-found instead of returning empty results for all errors.

**Suggested Solution:**

- Use `EqualsFilter("uid", input).encode()`, search base `ou=people`, and `SearchControls.SUBTREE_SCOPE` to find users in `ou=engineering` as well.
- Limit returned attributes and result counts, then map to a DTO with explicit required/optional fields.
- Obtain the entry's actual DN using `ContextMapper` or a trusted identifier source; use `Name`/`LdapNameBuilder` when performing updates.
- Have Spring Security verify the caller has HR authority before the service modifies the directory; the service bind account must have the required write ACL.
- Separate not-found errors, invalid credentials, schema/permission errors, and connection errors; log safely without exposing credentials.

### Self-Check Questions

1. Which problems of plain JNDI does `LdapTemplate` solve, and which problems does it **not** solve on its own?
2. Why must `ContextSource.base` and the search base passed to `search(...)` be understood together?
3. When do you choose `AttributesMapper` instead of `ContextMapper`?
4. Should you use `String.equalsIgnoreCase()` to compare DNs in permission logic? Why or why not?
5. Why can `modifyAttributes` fail even when the template connects to LDAP successfully?
6. How does `bind` for adding an entry differ from LDAP bind authentication?
7. Why does `setCountLimit(50)` not prove there are exactly 50 matching entries?
8. If you only have `spring-ldap-core`, are you required to use Spring Data LDAP repositories?
9. Once the application finds the `uid=lan` entry, can it conclude the user is logged in?
10. Is testing a mapper with `BasicAttributes` enough to confirm filters and ACLs in production?

**Suggested Answers:** (1) Manages contexts, callbacks, and exception translation; schema/ACL/TLS are still governed by other layers. (2) Many APIs use DNs relative to the configured base. (3) `ContextMapper` when you need the context/DN; `AttributesMapper` when you only need attributes. (4) No, DN comparison rules depend on server syntax and schema. (5) Write permissions, schema, DN, or invalid data. (6) Adding an entry is different from checking credentials. (7) Output limit differs from total match count. (8) No. (9) No. (10) No, integration tests are required.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating `DirContext`/`LdapTemplate` on every request | Repetitive code, hard lifecycle management | Reuse `ContextSource` and template beans |
| Concatenating user input into LDAP filters | Injection or unintended wildcards | `EqualsFilter` / filter builder |
| Concatenating DNs from user input | Escaping bugs with commas, spaces, RDNs | `LdapNameBuilder` |
| Using `ONELEVEL` when sub-OUs exist | Missing entries in deeper branches | `SUBTREE` with an appropriate base |
| Reading all attributes of every entry | Wastes network bandwidth and memory | Request only needed attributes |
| Casting every attribute to `String` | Errors on binary/multivalued attributes | Check schema and inspect types |
| Calling `get()` once for group members | Drops other values | Process `getAll()` when needed |
| Using an overly privileged service account | Expands blast radius | Least-privilege ACLs, separate permissions |
| Treating a successful search as authentication | Broken security architecture | Spring Security LDAP / bind |
| Catching all errors into an empty list | Hides system failures and causes wrong conclusions | Classify exceptions |
| Using paging to fix an overly broad filter | Still puts heavy load on the server | Narrow scope/filter and optimize indexes |
| Assuming the template provides multi-entry transactions | Partial writes during multi-step operations | Design idempotency/compensation |

## 16. Summary

**`LdapTemplate` is the central operational class of Spring LDAP core:** it uses `ContextSource` to access JNDI/LDAP, executes searches and entry modifications, manages resources for standard operations, translates errors, and lets the application map results via callbacks.

To use the template properly, always clarify **DN and base**, **filter**, **scope**, **schema**, **bind permissions**, **returned attributes**, and **resource limits**. Use mappers when flexible DTOs are needed, ODM/repositories when entry models are stable, and Spring Security LDAP when integrating authentication and authorization. In all cases, the LDAP server remains the authority enforcing schemas, matching rules, and ACLs.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Data LDAP — Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/)
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [Java SE 17 — SearchControls](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html)
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
