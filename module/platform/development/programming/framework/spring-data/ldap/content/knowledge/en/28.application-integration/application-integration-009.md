# Managing Multiple ContextSources, Templates, and Repository Groups

An application may need to access multiple LDAP directories: for instance, an employee directory, a partner directory, or dedicated per-customer directories. Each directory may use a different server, base DN, bind account, schema, and security policy. If every repository shares a single default LDAP configuration, the application can easily query the wrong data source or write data into the wrong directory.

Spring Data LDAP lets you separate configuration per repository group. Each group has a `ContextSource` describing the directory connection, an `LdapTemplate` using that `ContextSource`, and a package containing its repositories. The `ldapTemplateRef` attribute on `@EnableLdapRepositories` binds each repository group to the right template.

## Relationships Among Components

- `ContextSource` supplies the details to create LDAP contexts, including server URL, base DN, and authentication credentials. `LdapContextSource` is a commonly used implementation.
- `LdapTemplate` executes LDAP operations through a specific `ContextSource`, such as searching, reading entries, adding, modifying, or deleting entries.
- `@EnableLdapRepositories` enables repository creation for a package and specifies the `LdapTemplate` bean that repositories in that package use.
- Entities are mapped using ODM annotations such as `@Entry`, `@Id`, and `@Attribute`.

An application with two directories can organize its access flow as follows:

```mermaid
flowchart TD
    A[Application service] --> B[EmployeeRepository]
    A --> C[PartnerRepository]
    B --> D[employeeLdapTemplate]
    C --> E[partnerLdapTemplate]
    D --> F[employeeContextSource]
    E --> G[partnerContextSource]
    F --> H[(Employee LDAP)]
    G --> I[(Partner LDAP)]
```

Each branch has its own configuration and data scope. The service layer can call both repositories when a business feature aggregates data, while each repository still talks only to its assigned directory.

## Declaring Two Configuration Groups

Suppose the application needs access to an employee directory and a partner directory. Place repositories in two separate packages so repository scanning has clear boundaries:

```text
com.acme.directory.employee.repository
com.acme.directory.partner.repository
```

Create a configuration class for the employee directory. The example below uses external properties for the URL, base DN, and bind credentials:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.acme.directory.employee.repository",
    ldapTemplateRef = "employeeLdapTemplate"
)
public class EmployeeDirectoryConfiguration {

    @Bean("employeeContextSource")
    public LdapContextSource employeeContextSource(
            @Value("${app.ldap.employee.url}") String url,
            @Value("${app.ldap.employee.base}") String base,
            @Value("${app.ldap.employee.user-dn}") String userDn,
            @Value("${app.ldap.employee.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        return source;
    }

    @Bean("employeeLdapTemplate")
    public LdapTemplate employeeLdapTemplate(
            @Qualifier("employeeContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

The partner directory has an independent configuration pointing to the second repository package:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.acme.directory.partner.repository",
    ldapTemplateRef = "partnerLdapTemplate"
)
public class PartnerDirectoryConfiguration {

    @Bean("partnerContextSource")
    public LdapContextSource partnerContextSource(
            @Value("${app.ldap.partner.url}") String url,
            @Value("${app.ldap.partner.base}") String base,
            @Value("${app.ldap.partner.user-dn}") String userDn,
            @Value("${app.ldap.partner.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        return source;
    }

    @Bean("partnerLdapTemplate")
    public LdapTemplate partnerLdapTemplate(
            @Qualifier("partnerContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Both configuration classes can live in the same application context. Spring creates each bean under its own name; `@Qualifier` ensures each `LdapTemplate` receives the right `ContextSource`, and `ldapTemplateRef` binds each repository group to the right template. Separate packages also prevent both configurations from scanning and registering the same repository.

Properties can be declared in `application.yml` or an equivalent configuration source:

```yaml
app:
  ldap:
    employee:
      url: ${LDAP_EMPLOYEE_URL}
      base: dc=corp,dc=example,dc=com
      user-dn: ${LDAP_EMPLOYEE_BIND_DN}
      password: ${LDAP_EMPLOYEE_PASSWORD}
    partner:
      url: ${LDAP_PARTNER_URL}
      base: dc=partners,dc=example,dc=net
      user-dn: ${LDAP_PARTNER_BIND_DN}
      password: ${LDAP_PARTNER_PASSWORD}
```

In production environments, URLs should use LDAPS or StartTLS per system policy. Passwords should come from environment variables or a secret manager; never commit credentials to the source repository.

## Mapping Entities and Creating Repositories per Directory

The employee directory entity can be mapped as follows. `base` in `@Entry` is a relative branch beneath the base DN configured on `ContextSource`:

```java
package com.acme.directory.employee.model;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=employees", objectClasses = {"inetOrgPerson"})
public class Employee {

    @Id
    private Name id;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;

    // Constructors, getters, and setters omitted.
}
```

The corresponding repository resides in the package declared in `EmployeeDirectoryConfiguration`:

```java
package com.acme.directory.employee.repository;

import java.util.List;
import com.acme.directory.employee.model.Employee;
import org.springframework.data.ldap.repository.LdapRepository;

public interface EmployeeRepository extends LdapRepository<Employee> {
    List<Employee> findByCommonName(String commonName);
}
```

The partner directory's entity and repository go in the partner package, mapped to match that directory's schema. For instance, if the partner directory stores contacts under `ou=contacts`, the entity can be declared as:

```java
package com.acme.directory.partner.model;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=contacts", objectClasses = {"inetOrgPerson"})
public class PartnerContact {

    @Id
    private Name id;

    @Attribute(name = "cn")
    private String commonName;

    // Constructors, getters, and setters omitted.
}
```

The corresponding repository extends `LdapRepository<PartnerContact>`:

```java
package com.acme.directory.partner.repository;

import com.acme.directory.partner.model.PartnerContact;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PartnerContactRepository extends LdapRepository<PartnerContact> {
}
```

Avoid reusing a single entity across two directories if `objectClass` structures, attribute names, or DN branches differ. Separating entities ensures each mapping reflects its source's schema accurately and keeps an unexpected schema change from breaking the other repository group.

## Combining Multiple Repositories in the Business Layer

A service can receive repositories via constructor injection and combine their results:

```java
package com.acme.application;

import java.util.List;
import com.acme.directory.employee.model.Employee;
import com.acme.directory.employee.repository.EmployeeRepository;
import com.acme.directory.partner.repository.PartnerContactRepository;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {

    private final EmployeeRepository employeeRepository;
    private final PartnerContactRepository partnerContactRepository;

    public DirectoryLookupService(
            EmployeeRepository employeeRepository,
            PartnerContactRepository partnerContactRepository) {
        this.employeeRepository = employeeRepository;
        this.partnerContactRepository = partnerContactRepository;
    }

    public List<Employee> findEmployees(String commonName) {
        return employeeRepository.findByCommonName(commonName);
    }

    // Other business methods can call the partner repository
    // and map results into a shared DTO for the application.
}
```

When calling `LdapTemplate` directly instead of a repository, inject the exact bean with `@Qualifier`, such as `@Qualifier("partnerLdapTemplate")`. When multiple beans of type `LdapTemplate` or `ContextSource` exist, autowiring by type alone fails with an ambiguous bean error. You may mark one bean `@Primary` if there genuinely is a default directory, but call sites needing a specific source should still use `@Qualifier` or `ldapTemplateRef` explicitly.

A repository only queries the directory configured for it. If a feature must search across multiple directories, the service must invoke each repository and aggregate the results. LDAP does not natively join across two independent servers; define duplicate handling, source precedence, and per-query pagination explicitly.

## Operational Controls to Maintain

| Control Point | How to Implement |
|---|---|
| Selecting the right directory | Name beans clearly, use `@Qualifier`, and configure `ldapTemplateRef` per repository package. |
| DN scope | Configure base DN on `ContextSource`; verify `@Entry.base` is the right relative branch for that directory. |
| Schema | Use separate entities when `objectClass` or attributes differ across directories. |
| Access permissions | Grant bind accounts least-privilege rights; separate read and write accounts if business rules require. |
| Connection security | Use LDAPS or StartTLS, verify server certificates, and keep secrets out of source code. |
| Search filters | Prefer derived queries or `LdapQueryBuilder`; never concatenate raw input directly into LDAP filter strings. |
| Connections and load | Monitor timeouts, bind failures, connection counts, and query latency separately per directory; configure independent pooling if needed. |
| Consistency | Treat operations across directories as independent steps; design retries, idempotency, and compensation when coordinating multiple writes. |

A DN may only be unique within one directory. When aggregating data, avoid using DN as a global key if multiple directories can share identical DN structures. Attach a source identifier or map records into a DTO with an explicit originating directory field.

Writes across two separate LDAP servers do not form a single atomic transaction. If the second write fails after the first succeeds, the business layer must track per-step status and decide whether to retry or execute a compensating action. Never assume a standard `@Transactional` annotation rolls back multiple independent directories together.

## Testing Multi-Directory Configurations

Integration tests should start two independent LDAP servers or two isolated directories. Seed distinct identifying entries in each directory, then verify:

1. `EmployeeRepository` reads and writes only in the employee directory.
2. `PartnerContactRepository` reads and writes only in the partner directory.
3. Identical DNs in both directories are still treated as two records from two distinct sources.
4. Bad URLs, wrong bind credentials, certificate errors, or timeouts are reported under the failing directory.
5. Search operations use attributes and `objectClass` values matching each directory's schema.

Test both read and write paths, because misconfigurations may stay hidden when two directories happen to contain similar test data. Logs and metrics should also tag the directory or template name so troubleshooting never guesses which server a request reached.

## When Should You Separate ContextSource and Template?

Separate them when sources differ in URL, base DN, credentials, schema, access permissions, or operational lifecycle. If multiple repository groups genuinely share the exact same directory, base DN, and access policy, they can share one `ContextSource` and `LdapTemplate` while still being organized into separate repository packages where domain separation helps.

A clean design gives every repository a clear, unambiguous path to its target directory. When onboarding a new directory, add its configuration, template, repository package, and entity mappings, then add tests confirming data never routes to the wrong source.
