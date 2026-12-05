# Server URL, Base DN, and Base Package When Configuring Spring LDAP

## 1. Three values easily confused because they all refer to “location”

When integrating a Spring application with an LDAP directory service, developers need to know **which server will receive requests**, **which data branch is used as the access root**, and **which Java code is managed by Spring**. These three questions correspond to **server URL**, **base DN**, and **base package**:

| Concept | Example | What does it specify? | Which system does it belong to? |
| --- | --- | --- | --- |
| **Server URL** | `ldaps://ldap.example.org:636` | Address, protocol, and port of the LDAP service | Network/LDAP connection |
| **Base DN** | `dc=example,dc=org` | DN suffix used as the root for relative LDAP operations | LDAP directory tree |
| **Base package** | `com.example.identity.directory` | Java package scope scanned by Spring to find components/repositories per configuration | Source code and Spring container |

**Base DN and base package are two completely different concepts.** A base DN is an LDAP name composed of RDNs separated by commas. A base package is a Java namespace composed of segments separated by dots. Spring cannot infer `dc=example,dc=org` from `com.example.identity.directory`, nor can it know which Java package to scan based on an LDAP server URL.

This lesson belongs to the **ContextSource Configuration** chapter. The focus is on properly configuring the URL and base DN for `LdapContextSource`, while also specifying the correct base package when using component scanning or Spring Data LDAP repositories. The examples also illustrate the connection to filters, searching, ODM, authentication, TLS, pooling, error handling, and safe LDAP testing.

### Learning Objectives

After this lesson, you will be able to explain the difference between the three types of “base”, configure them in the right places, read the effective DN of a Spring LDAP query, diagnose “entry not found” and “repository bean not found” errors, and verify connections over TLS using least privilege.

## 2. Server URL: the address to open an LDAP connection

### 2.1. The URL specifies protocol, host, and port

Two common endpoint forms are:

```text
ldap://ldap.example.org:389
ldaps://ldap.example.org:636
```

Here:

- `ldap://` indicates a plain LDAP connection at connection establishment time; **it does not mean the connection is encrypted**.
- `ldaps://` requires establishing TLS right from the start of the connection.
- `ldap.example.org` is the hostname; ports `389` and `636` are common values and may vary depending on infrastructure.
- The URL does not determine user DNs, search scope, filters, or read/write permissions.

If the infrastructure uses **StartTLS**, the application can start with `ldap://` and then upgrade the connection to TLS **before sending passwords or sensitive data**. Using `ldap://` in configuration does not automatically enable StartTLS. The StartTLS implementation must be supported by the library/JNDI provider and requires checking context lifecycle, certificates, hostname, and pooling behavior.

In the next example, the application uses LDAPS to clearly illustrate separating the URL from the DN. The server is assumed to have a certificate with a matching name and the application trusts that certificate chain.

### 2.2. Do not confuse URL with DN

The following two components answer two different questions:

```text
URL:     ldaps://ldap.example.org:636
Base DN: dc=example,dc=org
```

The URL answers “**where to connect?**”, while the DN answers “**which region of the directory to search?**”. The same LDAP server may manage multiple naming contexts or multiple OUs; conversely, a data region may be served through multiple endpoints in a replicated infrastructure.

Some standard LDAP URL formats can also include DN and query parts. In the Spring LDAP configuration demonstrated in this lesson, keep `url` in the form **scheme + host + port**, and put the DN in the separate `base` property. Avoid adding `dc=example,dc=org` in the URL and repeating that suffix in `base` without checking how the provider handles it, as this can cause confusion over the effective DN.

### 2.3. Multiple server URLs do not automatically mean data consistency

`LdapContextSource` in certain Spring LDAP versions supports configuring a list of URLs so the provider can choose an endpoint. That does not guarantee every server has instantaneously synchronized data, every server has write permissions, or that a submitted operation can be safely retried. You must clearly determine the replication/failover infrastructure, bind method, timeouts, and behavior when a connection drops mid-operation. If the server has already received an entry creation request and the client loses the response, do not blindly resend the create command without checking the state first.

## 3. Base DN: the logical root of directory operations

### 3.1. DNs and LDAP tree structure

A **Distinguished Name (DN)** locates a unique entry in the LDAP tree under the server's naming context. The **Relative Distinguished Name (RDN)** components typically go from the current entry up to parent entries, for example:

```text
uid=alice,ou=people,dc=example,dc=org
```

Where `uid=alice` is the user's RDN, `ou=people` is the OU containing users, and `dc=example,dc=org` is the suffix of the directory branch in the example.

```text
dc=example,dc=org                       <-- naming-context root
|
+-- ou=people                           <-- user search base
|   |
|   +-- uid=alice
|   +-- ou=engineering
|       +-- uid=bob
|
+-- ou=groups                           <-- group search base
    +-- cn=developers
```

When setting `base = dc=example,dc=org` in `LdapContextSource`, relative DNs that the application passes to `LdapTemplate` are resolved under that suffix. For example:

```text
ContextSource base: dc=example,dc=org
Query base:         ou=people
DN on server:       ou=people,dc=example,dc=org
```

For an entry lookup call, the relative DN `uid=alice,ou=people` corresponds to `uid=alice,ou=people,dc=example,dc=org` on the server. Do not append `dc=example,dc=org` again to a relative DN if `ContextSource` already has this base.

### 3.2. Base DN does not necessarily equal the naming-context root

An LDAP server may advertise `namingContexts: dc=example,dc=org` in the **Root DSE** (a special entry with an empty DN). That is a naming region provided by the server. An application searching for users can choose a narrower base, such as `ou=people,dc=example,dc=org`, if it only needs to access the users branch. In that case, querying `ou=groups` is no longer a relative DN under the chosen base when using the template normally.

| Location | Role |
| --- | --- |
| `""` | Empty DN of the Root DSE, used for server metadata discovery |
| `dc=example,dc=org` | Example naming-context root advertised by the server |
| `ou=people,dc=example,dc=org` | Example base DN suitable for user lookup business logic |
| `uid=alice,ou=people,dc=example,dc=org` | DN of a specific entry |

**Base DN does not determine search scope.** Even if the root is `ou=people`, a query can examine only the entry at the base, direct children, or the entire subtree, depending on the `SearchScope`/`SearchControls` of the call. The filter `(uid=alice)` determines which entries within the chosen scope are returned.

### 3.3. Base DN should be based on the actual directory

Do not guess the base DN from an email domain or hostname. Directories may use suffixes like `o=example`, `dc=corp,dc=example,dc=org`, `dc=ad,dc=example,dc=org`, or other partitions. Especially with Active Directory, multiple naming contexts may exist for the domain, Configuration, Schema, and application partitions. Root DSE can assist with discovery, but the bind account, entry locations, and ACL policies determine the appropriate business branch.

## 4. Base package: where Spring looks for Java classes

In Java code, a **package** is a namespace, for example:

```text
com.example.identity
├── IdentityApplication.java
├── config
│   └── LdapConfiguration.java
├── service
│   └── DirectoryService.java
└── directory
    ├── model
    │   └── Person.java
    └── repository
        └── PersonRepository.java
```

Here, `com.example.identity` is a convenient root package for **component scanning**. `com.example.identity.directory.repository` is the package containing repository interfaces. Both live in Java code; they are **not** DNs, OUs, or locations searchable on the LDAP server.

### 4.1. Component scanning with Spring Boot

A typical Spring Boot application places the `@SpringBootApplication` class in a parent package so Spring automatically discovers annotated beans in subpackages:

```java
package com.example.identity;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class IdentityApplication {
    public static void main(String[] args) {
        SpringApplication.run(IdentityApplication.class, args);
    }
}
```

If `LdapConfiguration` or `DirectoryService` is outside the package scope scanned by Spring, the expected bean may not be registered, leading to errors such as “No qualifying bean of type ...”. That case relates to **component scanning**. Changing the LDAP `base` or fixing the search filter will not cure an undiscovered bean error.

When the project structure requires scanning multiple different packages, you can specify them explicitly:

```java
@SpringBootApplication(scanBasePackages = {
    "com.example.identity",
    "com.example.shared.directory"
})
public class IdentityApplication { /* ... */ }
```

This illustrates how to configure component scanning; actual code needs imports and the `main` method as in the previous example. `scanBasePackages` controls **component scanning**, and does not automatically replace all Spring Data repository/entity scanning mechanisms of data modules.

### 4.2. Spring Data LDAP repositories have their own scan scope

If the application uses **Spring Data LDAP**, you can enable LDAP repository detection with `@EnableLdapRepositories` and specify `basePackages`:

```java
package com.example.identity.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.identity.directory.repository"
)
public class LdapRepositoryConfiguration {
}
```

To use this annotation, the project needs the **Spring Data LDAP** dependency matching the running Spring version; having `LdapTemplate` from Spring LDAP does not imply the project has Spring Data LDAP repositories. The annotation above instructs Spring to look for repository interfaces in the **specified Java package**, for example:

```java
package com.example.identity.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;
import com.example.identity.directory.model.Person;

public interface PersonRepository extends LdapRepository<Person> {
}
```

This example assumes `Person` is a valid ODM class mapped according to the schema with an identifying DN field, and that the project has the necessary Spring Data LDAP dependencies. The base package on `@EnableLdapRepositories` only affects **repository interface discovery**; it does not turn that package into `ou=people` or an LDAP root. How Spring Boot auto-configures repositories depends on the version and dependencies; avoid enabling multiple configurations simultaneously that create duplicate repository beans.

### 4.3. How do ODM and base package relate?

An ODM class can use `@Entry(base = "ou=people", objectClasses = ...)` to describe the entry type and LDAP branch to which the class maps:

```java
package com.example.identity.directory.model;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {
    "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Getters/setters or property accessors appropriate for the mapper.
}
```

The `@Entry(base = "ou=people")` snippet here describes the **relative base DN for LDAP mapping**, unlike `@EnableLdapRepositories(basePackages = "...")`, which describes a **Java package location**. Both contain the word *base* but serve different functions. Domain classes are not repository interfaces; Spring Data locates repositories via the repository scan scope, and then uses the mapping information of the associated domain class. Mapping behavior, constructor requirements, and repository APIs depend on the project version.

## 5. Configuring `LdapContextSource` with Java Config

The following example configures the LDAP connection and `LdapTemplate` in Spring Framework. Values are read from environment configuration so deployments in local, test, and production do not require code changes:

```java
package com.example.identity.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource contextSource = new LdapContextSource();
        contextSource.setUrl(url);
        contextSource.setBase(base);
        contextSource.setUserDn(bindDn);
        contextSource.setPassword(password);
        return contextSource;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
```

```yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

Spring manages the lifecycle of the `LdapContextSource` bean and initializes the required resources according to the implementation's contract. When using the template, the application does not manually open/close `DirContext` for typical operations. The underlying libraries are still JNDI/LDAP, so server operations can fail due to TLS, bind, schema, or access permissions.

The configuration values have independent meanings:

```text
app.ldap.url           -> which server, protocol, and port?
app.ldap.base          -> which LDAP root for relative DNs?
app.ldap.bind-dn       -> under which identity to connect?
app.ldap.bind-password -> what is the secret for the bind identity?
basePackages           -> which Java classes/repositories are discovered by Spring?
```

The bind account should only have necessary permissions; for example, a service that only looks up users does not need delete or schema modification privileges. A service account is not the same as a user account authenticated during a login flow.

### 5.1. Configuring with Spring Boot properties

With Spring Boot and the appropriate LDAP starter dependency, you can use Boot's LDAP configuration mechanism instead of manual beans, for example:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.urls` and `spring.ldap.base` belong to Boot's connection configuration group, not `scanBasePackages`. Whether Boot creates `ContextSource`/`LdapTemplate` beans as expected depends on dependencies, auto-configuration, user-declared beans, and the version. When using Java Config as in the previous section, the `app.ldap.*` names are **application-defined** properties; they are not automatically standard Spring Boot properties.

Do not mix multiple configuration approaches without knowing which bean gets injected into repositories. If the system has multiple LDAP servers or multiple base DNs, give clear bean names/`@Qualifier` annotations so a repository does not accidentally query the wrong directory.

## 6. From configuration to an actual query

Suppose the following entries exist:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

The application needs to find a user by `uid`. With `LdapTemplate`, we can build a query from a relative DN and the filter builder:

```java
package com.example.identity.directory;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class DirectoryUserLookup {
    private final LdapTemplate ldapTemplate;

    public DirectoryUserLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("uid").is(uid);

        return ldapTemplate.search(ldapQuery,
                (AttributesMapper<String>) attributes -> {
                    if (attributes.get("cn") == null) {
                        return "";
                    }
                    return String.valueOf(attributes.get("cn").get());
                });
    }
}
```

With `ContextSource.base = dc=example,dc=org`, the code above searches inside `ou=people,dc=example,dc=org`. `SearchScope.SUBTREE` traverses the OU itself and its child branches; the filter `.where("uid").is(uid)` selects entries with a matching `uid` value. The query builder handles escaping **filter values**; it does not automatically validate access permissions, schema, or global uniqueness of `uid`.

When there are no results, you typically receive an empty list. When the base DN does not exist, bind is rejected, or the connection/TLS fails, you may receive a Spring LDAP exception. Do not swallow all exceptions and return an empty list, as doing so hides operational errors.

If using a Spring Data LDAP repository or ODM, the base package only determines which classes/objects are discovered by the application; when performing an actual search, you still have to choose the base DN, scope, and filter just as with `LdapTemplate`.

## 7. Verifying URL and base DN with `ldapsearch`

Before running Spring code, test the endpoint and directory branch with a command-line tool. Using a read-only account and a test server:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=alice))" \
  dn cn uid
```

`-H` takes the full URL, `-D` is the bind DN, `-b` is the **full base DN** for the `ldapsearch` command, and `-s sub` specifies a subtree search. `-W` prompts interactively for the password, avoiding putting passwords on the command line. The output should contain the DN of the `alice` entry if the data, permissions, and filter match.

Note the difference between the two ways of expressing the base:

```text
ldapsearch -b "ou=people,dc=example,dc=org"    # Full DN
LdapTemplate .base("ou=people")                # Relative DN if ContextSource.base is dc=example,dc=org
```

If `ldapsearch` succeeds but Spring fails to find the entry, cross-check **the base configured on the bean actually being injected**, the relative DN passed to the template, the filter, the bind account, and the scope. The discrepancy may lie in configuration or permissions, not necessarily in the network.

### 7.1. Using Root DSE to discover naming contexts

When the DN suffix is unknown, you can query the Root DSE using an empty DN and `base` scope:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -b "" -s base \
  "(objectClass=*)" namingContexts
```

For example, it might return `namingContexts: dc=example,dc=org`. The server may restrict attributes visible anonymously; when necessary, use an authorized account with `-W`. Do not assume the first naming context is the primary user branch, especially in directories with schema/configuration partitions or multiple domains.

One important distinction: `ldapTemplate.lookup("")` on a template configured with `base = dc=example,dc=org` normally looks up **the entry at the context's base**, not the Root DSE. To read the absolute Root DSE, you can configure a separate `ContextSource` without a base set, or use a provider-supported access method to reference the empty DN at the server root.

## 8. Verifying base package without accessing LDAP

When the application fails to create a repository or service bean, check the **package structure and scan configuration** first. For example, the application runner class is placed at:

```text
com.example.identity.IdentityApplication
```

By default, Spring component scanning covers this package and its subpackages. A `@Repository` located in `com.example.identity.directory` will be found; a `@Repository` located in `com.other.directory` may not be found unless additional scanning is configured.

If using Spring Data LDAP, `@EnableLdapRepositories(basePackages = "com.example.identity.directory.repository")` instructs Spring to find repository interfaces in that package and its subpackages. If the package name is wrong or the interface lies outside the scan scope, the repository bean may not be created. **This is a Spring container wiring error**, different from LDAP `noSuchObject` when the server cannot find a DN.

### Diagnostic table for the three configuration types

| Symptom | Configuration to check first | Why? |
| --- | --- | --- |
| `UnknownHostException`, connection refused, or TLS handshake error | URL/hostname/port/certificate/truststore | The LDAP server is not yet being reached properly |
| LDAP result `32` / `noSuchObject` | Base DN, relative DN, parent entries, and permissions | The server cannot find the requested DN or cannot reveal it |
| Search returns empty even though the server is working | Base DN, scope, filter, ACLs, and actual data | May be querying the wrong branch or no entry matches |
| `NoSuchBeanDefinitionException` for `LdapTemplate` | Dependencies, auto-configuration, `@Configuration`, and component scan | Bean has not been registered in the Spring container |
| `No qualifying bean` for a Spring Data LDAP repository | `@EnableLdapRepositories`, basePackages, and dependencies | The repository interface has not been discovered/instantiated |
| Multiple `ContextSource` beans and unclear which is selected | Bean names/`@Qualifier`, auto-configuration | May be accessing the wrong server or base DN |
| LDAP result `50` / `insufficientAccessRights` | Bind DN and ACLs | Connection succeeded, but the identity lacks permission to perform the operation |

These error categories can occur simultaneously. For example, after fixing the base package so Spring creates the repository, the query can still fail because of a wrong base DN. Each fix should verify the right layer to avoid changing unrelated parameters.

## 9. Security and environment configuration

### 9.1. TLS and certificates

When using `ldaps://`, the client must verify the certificate chain and hostname. If the truststore is missing a CA or the hostname does not match, fix the certificate, endpoint, or truststore. Do not disable TLS hostname verification just to make an example run at any cost. When using StartTLS, ensure the upgrade happens before sending a simple bind password and evaluate interactions with connection reuse.

### 9.2. Passwords and least privilege

Do not store LDAP passwords in a Git repository or in logs. Use environment variables, a secret manager, or a managed secret provisioning mechanism. An account that only looks up users does not need permission to modify entries or schema. If update functionality exists, write permissions should be restricted to the necessary OUs and attributes. The base DN is only a convenient logical scope; **authorization is still enforced by the LDAP server's ACLs**.

### 9.3. Timeouts, pooling, and performance

A correct URL does not guarantee fast queries. Configure connect/read timeouts appropriate for the JNDI provider, limit search scope and result count, and use paging when supported by the server. Pooling can reduce context creation overhead under suitable workloads, but check interactions with TLS/StartTLS and bind identities. Do not share a context bound as one user for requests of another user.

Do not use pooling to mask a query with an overly broad base or an unindexed filter. If the system uses multiple LDAP URLs for failover, define retry policies, replication expectations, and handling for cases where it is unknown whether a write operation succeeded.

## 10. Hands-on exercise: configure and verify the three “locations”

**Scenario:** A Spring Boot application needs to look up a user's `uid` in the `ou=people` branch of a test LDAP directory. The Java code is in `com.example.identity`; the LDAP server provides the naming context `dc=example,dc=org`.

1. **Determine the URL:** configure `ldaps://ldap.example.org:636`, verify DNS, port, certificate, and truststore. Never send passwords over an unprotected connection.
2. **Determine the base DN:** read the Root DSE or administration documentation; choose `dc=example,dc=org` for `ContextSource` and `ou=people` as the relative search base. Write down the full DN of the query to verify.
3. **Set configuration:** use `app.ldap.url`, `app.ldap.base`, `app.ldap.bind-dn`, `app.ldap.bind-password` with Java Config beans, or the `spring.ldap.*` group under Boot configuration accordingly; avoid accidentally creating duplicate beans.
4. **Run the query:** create `LdapTemplate` from `ContextSource`, use `query().base("ou=people").where("uid").is("alice")`, and compare with `ldapsearch -b "ou=people,dc=example,dc=org"`.
5. **Check base package:** place the `DirectoryUserLookup` class in a subpackage of the application class. Confirm Spring creates the bean and injects `LdapTemplate` successfully.
6. **Check repository scanning:** if using Spring Data LDAP, place the repository interface in `com.example.identity.directory.repository` and configure `@EnableLdapRepositories` accordingly. Intentionally misconfigure the package name in a test environment to observe the missing bean error; restore the correct configuration.
7. **Distinguish errors:** try a nonexistent LDAP base, an unreachable URL, and a base package that contains no repository. Record the symptoms and confirm they belong to three different layers.
8. **Check permissions:** run the query with a read-only account and attempt a write operation on a test entry following an authorized procedure; observe how the LDAP server responds with ACLs.
9. **Environment testing:** run the same code configuration with separate URL/base/credentials values for testing, without using real account data; ensure logs contain no passwords or sensitive information.

### Self-check questions

1. Why does `ldaps://ldap.example.org:636` not tell you which OU to search for users under?
2. When `ContextSource.base = dc=example,dc=org`, what full DN does `.base("ou=people")` correspond to?
3. Why does `@EnableLdapRepositories(basePackages = "com.example.identity.directory.repository")` not replace `ContextSource.setBase("dc=example,dc=org")`?
4. If Spring reports that the `PersonRepository` bean cannot be found while `ldapsearch` still runs fine, what should you check first?
5. Why might `ldapTemplate.lookup("")` on a context with a base set fail to read the Root DSE?
6. Is a server URL with valid TLS enough to confirm the application has permission to read and write every entry? Why or why not?
7. When using two `ContextSource` beans pointing to two different servers, what should you do so a repository always receives the right bean?

## 11. Takeaways

**Server URL** specifies the address and method for connecting to LDAP; **base DN** specifies the logical root for relative DNs in queries; **base package** specifies the Java code scope that Spring scans to register components or repositories. All three must be configured properly, yet they belong to **independent layers**. `LdapContextSource` combines URL, base DN, and bind identity to provide contexts; `LdapTemplate`, `LdapClient`, or ODM uses that context for LDAP operations. When connections and searches fail, diagnose accurately whether the issue is in the network/TLS layer, the DN tree/filter/ACL layer, or the bean/repository scanning mechanism. Combining verification via `ldapsearch`, Spring bean checks, secure secret configuration, and least-privilege permissions yields a clear, maintainable, and reliable Spring LDAP setup.
