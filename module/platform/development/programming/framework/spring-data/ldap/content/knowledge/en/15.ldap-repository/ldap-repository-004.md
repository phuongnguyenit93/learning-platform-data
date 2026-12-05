# Repository Scanning and Implementation Generation Mechanism

## Lesson Objectives

In **Spring Data LDAP**, developers typically declare an **interface** extending **LdapRepository** and inject that interface into a service. There is no Java file implementing that class, yet the application can still invoke **findByUid**, **findAll**, **save**, or **deleteById**. This happens thanks to **the repository scanning, FactoryBean registration, and proxy creation mechanism in the Spring container**.

This lesson in the **LDAP Repository** chapter helps you understand the path from source code to actual LDAP commands, rather than merely memorizing how to declare an interface.

After this lesson, you will be able to:

- Explain how **repository scanning** differs from regular component scanning and scanning for ODM entries.
- Describe the steps Spring Data LDAP takes to find valid interfaces, register **LdapRepositoryFactoryBean**, create a **repository proxy**, and attach **LdapTemplate**.
- Use Spring Boot auto-configuration or **@EnableLdapRepositories** to specify packages to scan.
- Understand how CRUD methods, derived queries, **@Query**, and custom fragments are dispatched when invoking a repository.
- Distinguish **@Entry**, **@Id**, **@Attribute**, **@Repository**, and **@NoRepositoryBean** in the LDAP context.
- Diagnose bean-not-found errors, wrong package scanning, wrong DN mapping, wiring to the wrong ContextSource, and query bootstrap failures.
- Design tests covering both Spring bean verification and directory, schema, and connection security verification.

## 1. Does a Repository Work Without an *Impl* Class?

Suppose you need to search LDAP users by the **uid** attribute. You declare:

~~~java
package org.example.directory.repository;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.example.directory.entry.PersonEntry;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

Then the service uses constructor injection:

~~~java
package org.example.directory.service;

import java.util.List;
import org.springframework.stereotype.Service;
import org.example.directory.entry.PersonEntry;
import org.example.directory.repository.PersonRepository;

@Service
public class PersonLookupService {
    private final PersonRepository personRepository;

    public PersonLookupService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public List<PersonEntry> findPeople(String uid) {
        return personRepository.findByUid(uid);
    }
}
~~~

You do not write **PersonRepositoryImpl** for the method above. Spring Data reads the interface metadata, combines it with LDAP configuration, and creates a **Spring bean that is a proxy** capable of receiving method calls. The proxy delegates CRUD calls to the base repository implementation, and delegates matching search methods to Spring Data LDAP's query processor.

Crucial point:

> **A repository proxy is neither an LDAP server nor an in-memory copy of the data.** It is a Java object that dispatches calls to **LdapTemplate**, which then sends LDAP requests to the directory through **ContextSource/JNDI**.

Therefore, **the existence of a repository bean** only proves that Spring configuration created the bean; it **does not prove** that the LDAP endpoint is reachable, the DN is correct, the account has sufficient permissions, or the schema accepts the data.

## 2. Big Picture: From @EnableLdapRepositories to the LDAP Server

~~~mermaid
flowchart TD
    A["Spring Boot auto-config or @EnableLdapRepositories"] --> B["Determine base packages to scan"]
    B --> C["Detect valid repository interfaces"]
    C --> D["Read domain class and method metadata"]
    D --> E["Register LdapRepositoryFactoryBean"]
    E --> F["LdapRepositoryFactory builds repository proxy"]
    F --> G["CRUD: base implementation / Query: query resolver / Fragments"]
    G --> H["LdapTemplate"]
    H --> I["ContextSource -> JNDI"]
    I --> J["LDAP directory: DN, schema, ACL"]
~~~

This can be divided into **two major phases**:

1. **Spring container bootstrap:** detects interfaces, creates bean definitions, wires required components, and initializes proxies at the appropriate lifecycle stage.
2. **Runtime:** a service invokes a method on the proxy; Spring Data chooses the execution branch, builds a query or uses a CRUD method, and then accesses LDAP.

**Do not equate "scanning and creating repositories" with "scanning the LDAP directory."** Repository scanning scans **Java interfaces on the classpath**. LDAP searches occur only when an actual query call is made (or when the application proactively checks connectivity).

## 3. Components Used by Spring Data LDAP

| Component | Role |
| --- | --- |
| **@EnableLdapRepositories** | Enables and configures scanning for LDAP repositories |
| **LdapRepositoriesRegistrar** | Integrates repository bean definition registration into Spring's configuration process |
| **LdapRepositoryFactoryBean** | FactoryBean dedicated to instantiating a Spring Data LDAP repository |
| **LdapRepositoryFactory** | Creates the repository proxy and configures how method invocations are handled |
| **SimpleLdapRepository** | Base implementation for common repository operations |
| **LdapMappingContext / ODM mapping** | Manages metadata mapping Java entry classes to LDAP attributes |
| **LdapTemplate** | Executes LDAP operations such as search, lookup, bind, modify, and unbind |
| **ContextSource** | Provides connections/contexts with URL, base DN, bind DN, credentials, and connection policies |
| **Directory server** | Enforces schema, ACLs, DN scope, filters, and executes the actual operations |

The class names in the table are concrete components of Spring Data LDAP; internal details may vary by version. Typical application development only needs to focus on **@Entry**, the repository interface, **@EnableLdapRepositories** when needed, and **LdapTemplate/ContextSource** configuration.

### 3.1. LdapRepository Is Not Like a JPA Repository

In Spring Data LDAP, **LdapRepository<T>** takes **one** generic parameter for the entry type. The ID of LDAP ODM entities is **javax.naming.Name**, because an entry's identity is its DN.

~~~java
// Valid for Spring Data LDAP:
public interface PersonRepository extends LdapRepository<PersonEntry> {
}

// Not how LdapRepository is declared:
// LdapRepository<PersonEntry, Long> ...
~~~

You may encounter online examples using **CrudRepository<T, ID>**, **JpaRepository<T, ID>**, or **MongoRepository<T, ID>**. Those repositories belong to different infrastructures or datastores; do not copy their generics, identifier annotations, and paging/sorting features verbatim and assume LDAP supports the equivalent.

According to Spring LDAP documentation, **paging and sorting are not supported as general LDAP repository features**; when LDAP server-level paging is needed, study LDAP paged-results controls and choose the corresponding API, typically via LdapTemplate. Do not declare methods returning **Page<PersonEntry>** just because Spring Data Commons has the **Page** type.

## 4. Self-Contained Example: Spring Boot Project with an LDAP Repository

A clean package layout:

~~~text
org.example.directory
├── DirectoryApplication.java
├── entry
│   └── PersonEntry.java
├── repository
│   └── PersonRepository.java
└── service
    └── PersonLookupService.java
~~~

In the example, the application runner class lives in **org.example.directory**; **entry**, **repository**, and **service** are all subpackages. This is a practical choice because Spring Boot typically uses the package of the **@SpringBootApplication** class as the root for auto-configuration scanning.

### 4.1. Dependency and LDAP Connection

Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Example **application.yml**:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The example uses **LDAPS**: the JVM must trust the server's CA and verify the hostname against the certificate; the bind password comes from a secret/environment variable and is never committed to Git. **base** is the root DN for relative operations (for example searching **ou=people** under **dc=example,dc=org**).

### 4.2. Declaring the ODM Entry

~~~java
package org.example.directory.entry;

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

    public PersonEntry() {
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

This is the Java class representing an LDAP entry. The annotations **@Entry**, **@Id**, and **@Attribute** come from **org.springframework.ldap.odm.annotations**, not JPA annotations.

In this model:

- **@Entry** states that the class maps to the LDAP objectClasses and relative base **ou=people**.
- **@Id** holds the DN as **javax.naming.Name**, not an auto-incrementing numeric ID.
- **@Attribute** maps Java field names like **commonName** to LDAP attribute **cn**.
- The LDAP server still validates **inetOrgPerson**, **cn/sn**, schema, and permissions. Annotations do not create schemas.

### 4.3. Declaring the Repository Interface

~~~java
package org.example.directory.repository;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.example.directory.entry.PersonEntry;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);

    List<PersonEntry> findByCommonName(String commonName);
}
~~~

**findByUid** and **findByCommonName** are query-derivation methods: Spring Data parses the method name, finds the property on the entity, and builds a search condition using the LDAP mapping. **findByCommonName** references Java property **commonName**, while the actual mapped LDAP attribute is **cn**.

Both methods return **List** rather than promising to always find exactly one entry. **uid** is not inherently unique across the entire tree, and **cn** is even more likely to have duplicates. Search scope depends on the base DN, the entry's base, and query options.

### 4.4. Startup Class

~~~java
package org.example.directory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DirectoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(DirectoryApplication.class, args);
    }
}
~~~

If dependencies and packages are arranged properly, Spring Boot can auto-configure **LdapContextSource**, **LdapTemplate**, and **Spring Data LDAP repositories**. With this setup, there is no need to write a **PersonRepositoryImpl** class or add **@Repository** to the interface.

**Note:** automatic activation depends on the classpath, existing beans, auto-configuration conditions, and Spring Boot version. If you declare custom repository configuration or replace ContextSource/LdapTemplate, you must understand how those components interact rather than assuming every auto-config always runs.

## 5. Phase 1: Spring Finds Valid Repository Interfaces

When Spring Data LDAP configuration is active, the infrastructure scans the specified **base packages** and inspects eligible **repository interfaces**.

For example, given the package:

~~~text
org.example.directory.repository
├── PersonRepository.java
├── GroupRepository.java
└── AuditService.java
~~~

If **PersonRepository** and **GroupRepository** extend a valid LDAP repository interface, they are candidates. **AuditService** is a regular class; it does not automatically become a repository just by residing in the same package.

### 5.1. @ComponentScan Is Not the Same as @EnableLdapRepositories

| Mechanism | Primary Target | Result |
| --- | --- | --- |
| **@ComponentScan** | Classes annotated with component stereotypes such as **@Component**, **@Service**, **@Repository** | Creates beans from instantiable classes |
| **Repository scanning** | Interfaces extending repository types supported by a Spring Data module | Registers a FactoryBean to generate a repository proxy |
| **Entity/ODM mapping discovery** | Classes mapped to LDAP entries via **@Entry/@Id** | Collects/builds mapping metadata, not a repository proxy |

Adding **@Repository** to **interface PersonRepository** is not a substitute for **@EnableLdapRepositories** or auto-configuration. Because an interface cannot be instantiated like an ordinary class, Spring Data must scan for it and create a specialized proxy.

Conversely, adding **@Entry** to PersonEntry alone does not create **PersonRepository**: you still must declare a repository interface and enable appropriate repository configuration.

### 5.2. Conditions Affecting Interface Detection

- The interface must belong to a **scanned package** (and normally its subpackages).
- The interface must be recognized as a repository of the configured module. Extending **LdapRepository<PersonEntry>** is the clearest choice.
- The generic domain type must be a valid ODM class with **@Entry** and an **@Id** field of type **Name**.
- Interfaces annotated with **@NoRepositoryBean** are shared base interfaces and are not registered as concrete repositories.
- **includeFilters/excludeFilters**, if configured, can narrow or exclude candidates.
- For repository interfaces nested inside classes, discovery depends on **considerNestedRepositories**; by default, nested repositories are usually not scanned.

In particular, when an application uses multiple Spring Data modules (such as JPA and LDAP), separate scan scopes and use **datastore-specific repository interfaces**. Declaring a generic **CrudRepository** interface without clear identifying metadata may leave Spring Data unable to determine which module owns it or cause duplicate/ambiguous backend errors.

## 6. Phase 2: Spring Registers FactoryBean and Builds the Proxy

For a detected interface, Spring Data **does not instantiate a bean with new PersonRepository()**. The infrastructure registers a bean definition using **LdapRepositoryFactoryBean** and associated metadata.

When the factory initializes, it uses **LdapRepositoryFactory** to assemble:

1. **The base CRUD implementation**, such as the logic in **SimpleLdapRepository**.
2. **Query method resolvers** based on method names, annotations, or declared queries.
3. **Custom repository fragments** if the interface extends handwritten behavior.
4. **LdapTemplate** and mapping information to execute against the directory.

The bean a service receives is a **repository proxy**, not a direct instance of a handwritten PersonRepositoryImpl class. The bean name is typically derived from the interface: **PersonRepository** becomes **personRepository**.

### 6.1. Path of an Invocation

Example:

~~~java
personRepository.findByUid("an");
~~~

Logical flow:

~~~text
PersonLookupService
  -> PersonRepository proxy
      -> recognizes method findByUid(String)
      -> resolves property uid, applies @Entry/@Attribute metadata
      -> builds matching LDAP search query/filter
      -> LdapTemplate.search(...)
      -> ContextSource -> JNDI -> LDAP server
      -> Attributes / ODM mapping -> List<PersonEntry>
~~~

The exact LDAP request is influenced by entity mapping, configured DN/base, and implementation version. You do not need to guess the exact filter string to understand the mechanism: **a Java method is translated into an LDAP operation via the proxy and template**.

For **findById(Name dn)**, logic follows DN lookup; for **save(entity)**, the repository executes corresponding write operations. Whether the write succeeds is still determined by **schema, bind permissions, required data, and directory state**.

### 6.2. Does Spring Connect to LDAP During Scanning?

**Scanning** relies primarily on classpath information and bean definitions. It is not equivalent to scanning LDAP entries. Proxy construction can validate metadata, mappings, and query methods at bean initialization time; **LDAP network I/O usually occurs when the repository is used**, or when a component proactively tests the connection.

Therefore:

- **Successfully creating a repository bean** does not guarantee the **LDAP server is reachable**.
- **Package/mapping mistakes** typically surface at startup or bean creation.
- **Wrong bind password, certificate, or DN** may only surface when an actual LDAP operation executes.
- Depending on bootstrap mode/lazy initialization and configuration version, when an error is detected can vary; do not rely on "the application started" to conclude LDAP integration works.

## 7. Three Ways to Configure Repository Scan Scope

### 7.1. Option A: Using Spring Boot Auto-Configuration

With **@SpringBootApplication** located in **org.example.directory**, child repositories in **org.example.directory.repository** are typically auto-discovered via the auto-configuration package.

~~~text
org.example.directory.DirectoryApplication
org.example.directory.entry.PersonEntry
org.example.directory.repository.PersonRepository
~~~

This is the simplest option when the project is small and the entire LDAP module lives under the root package. Check repository bootstrap logs if the bean does not appear.

Spring Boot also allows configuring repository and domain entry scan locations using **@EnableLdapRepositories** and **@EntityScan** when package structure falls outside the default scope. Do not conflate entity scanning with repository interface scanning: they are two distinct scopes to configure separately.

### 7.2. Option B: Explicitly Enabling via @EnableLdapRepositories

If you want to specify the repository package explicitly, you can configure:

~~~java
package org.example.directory.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.example.directory.repository.PersonRepository;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackageClasses = PersonRepository.class,
    ldapTemplateRef = "ldapTemplate"
)
public class LdapRepositoryConfiguration {
}
~~~

**basePackageClasses** uses the package of the specified class/interface as the scan root (here, the package containing **PersonRepository**). This avoids typos in package strings.

If using the string form:

~~~java
@EnableLdapRepositories(
    basePackages = "org.example.directory.repository"
)
~~~

Spring scans that package and its subpackages. The no-argument form:

~~~java
@EnableLdapRepositories
~~~

uses the package of **the annotated configuration class** as the scan base. If the configuration class sits in **org.example.directory.config**, while repositories sit in a sibling package **org.example.directory.repository**, that default is **not** the right location to find repositories.

**Do not declare multiple scanning configurations for the same group of repositories simultaneously** unless you intentionally partitioned them. Duplicate bean definitions or two modules claiming the same interface cause hard-to-trace errors. With Spring Boot, typically choose **auto-configuration** or an **explicit @EnableLdapRepositories** for the managed scope, rather than accidentally overlapping multiple scans.

### 7.3. Option C: XML Namespace in Legacy Projects

In Spring XML-configured applications, LDAP repositories can be enabled via the **data-ldap:repositories** element, with base package and LdapTemplate bean name attributes:

~~~xml
<data-ldap:repositories
    base-package="org.example.directory.repository"
    ldap-template-ref="ldapTemplate"/>
~~~

The above is an **XML configuration snippet**, which must be placed inside a Spring XML document with the corresponding namespace and schema location. For new Spring Boot projects, JavaConfig is generally easier to maintain. XML and annotations are two ways to enable the same repository infrastructure; do not configure both for the same interfaces.

## 8. Which LdapTemplate Does a Repository Bind To?

An **LdapTemplate** uses a **ContextSource**, which holds:

- LDAP URL, e.g., **ldaps://ldap.example.org:636**.
- Base DN, e.g., **dc=example,dc=org**.
- Bind DN, password, and connection security policy.
- Timeout, referral, pooling, or authentication strategy options per configuration.

By Spring Data LDAP convention, repositories normally look for an **LdapTemplate** bean named **ldapTemplate**. If your application uses a different bean name, use **ldapTemplateRef** to bind to the right one.

Example:

~~~java
@Configuration
@EnableLdapRepositories(
    basePackages = "org.example.directory.readrepository",
    ldapTemplateRef = "readLdapTemplate"
)
public class ReadRepositoryConfiguration {
}
~~~

And:

~~~java
@Bean("readLdapTemplate")
LdapTemplate readLdapTemplate(
        @Qualifier("readContextSource") ContextSource source) {
    return new LdapTemplate(source);
}
~~~

The second Java snippet assumes imports for **@Bean**, **@Qualifier**, **ContextSource**, **LdapTemplate**, and the **readContextSource** bean already exist in a configuration class; this illustrates the wiring portion, not a complete standalone program.

In a system with **two directories**, such as an HR LDAP and AD DS, create **separate repository scopes**, **separate LdapTemplate beans**, and clear bean names. Never let two `@EnableLdapRepositories` configurations scan overlapping packages. For a repository that needs to read from a GC and write to a domain controller, merely swapping URLs when calling a repository is insufficient; design access to two endpoints and route by role.

## 9. How Are Query Methods Implemented Automatically?

Spring Data typically uses the **CREATE_IF_NOT_FOUND** strategy: look for a declared query first; if none exists, attempt to derive a query from the method name. Other strategies such as **CREATE** or **USE_DECLARED_QUERY** can be configured depending on the module.

### 9.1. Derived Queries

~~~java
public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
    List<PersonEntry> findByCommonName(String commonName);
    List<PersonEntry> findByUidAndSurname(String uid, String surname);
}
~~~

The method parser recognizes the part after **By**, along with operators such as **And/Or** when supported by the module. It uses entity metadata to translate **commonName** to **cn** and **surname** to **sn**. There is no need to create a separate implementation class for each query.

**If the method name does not match an entity property**, or you use a keyword unsupported by the LDAP module, a query creation error may occur during repository bootstrap. This differs from an error caused by the LDAP server containing no matching data.

### 9.2. @Query Declaring an Explicit Filter

For filters needing direct control:

~~~java
package org.example.directory.repository;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;
import org.example.directory.entry.PersonEntry;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);

    @Query("(&(objectClass=inetOrgPerson)(mail=:email))")
    List<PersonEntry> findPeopleByEmail(@Param("email") String email);
}
~~~

**@Query** here comes from **org.springframework.data.ldap.repository.Query**, not the JPA or MongoDB annotation. The **:email** placeholder is bound by Spring Data to the parameter and receives proper value encoding for LDAP filters per module documentation.

Do not concatenate request data directly into filter strings, such as appending raw input after **(mail=**. For **SpEL expressions** or property placeholders in filters, escaping behaves differently: **SpEL/property expression values are not automatically LDAP-escaped like regular parameter bindings**; use them only when inputs are understood and controlled. Automatic queries also do not replace ACL permissions and search base limits.

### 9.3. Default Methods, Custom Fragments, and Impl Classes

Not every method in a repository interface is handled by query derivation:

- **CRUD methods** from LdapRepository route to the base implementation.
- **Derived queries** and **@Query** route to the LDAP query processor.
- **default methods** in a Java interface have their own method body.
- **Custom fragments** have an interface and implementation class written by you, woven into the repository proxy when configured/named appropriately.

For example, checking **direct membership** in a **groupOfNames** group can use a fragment. Suppose ContextSource has base **dc=example,dc=org**, users are under **ou=people**, and groups are under **ou=groups**:

~~~java
package org.example.directory.repository;

public interface PersonDirectoryOperations {
    boolean isDirectMemberOfGroup(String groupCn, String uid);
}
~~~

~~~java
package org.example.directory.repository;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonDirectoryOperationsImpl
        implements PersonDirectoryOperations {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryOperationsImpl(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public boolean isDirectMemberOfGroup(String groupCn, String uid) {
        validateIdentifier(groupCn);
        validateIdentifier(uid);

        String fullUserDn = LdapNameBuilder
                .newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", uid)
                .build().toString();

        List<String> matchedGroups = ldapTemplate.search(
                query().base("ou=groups")
                        .attributes("cn")
                        .where("objectClass").is("groupOfNames")
                        .and("cn").is(groupCn)
                        .and("member").is(fullUserDn),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
        return !matchedGroups.isEmpty();
    }

    private static void validateIdentifier(String value) {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid identifier");
        }
    }
}
~~~

~~~java
package org.example.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;
import org.example.directory.entry.PersonEntry;

public interface PersonRepository extends
        LdapRepository<PersonEntry>, PersonDirectoryOperations {
}
~~~

By fragment convention, **PersonDirectoryOperationsImpl** is the developer-supplied implementation for **PersonDirectoryOperations**. Spring Data finds and weaves this fragment when it is within the proper discovery scope; the default suffix is typically **Impl**, and can be configured. In the example, **LdapTemplate.search** combines **objectClass**, **cn**, and **member** conditions using the filter builder, avoiding direct concatenation of request data into filters. The check applies only to **direct membership** in groupOfNames; it does not resolve nested group memberships or effective permissions. Adapt the base DN, group model, and identifier constraints to your actual directory, then test against the corresponding ACLs/schema.

**Do not confuse a custom fragment with a mandatory PersonRepositoryImpl class.** For simple CRUD methods and findByUid, an Impl class is **not needed**; custom fragments are only for custom behavior not provided by the repository infrastructure.

## 10. @NoRepositoryBean for Shared Interfaces

Suppose a module wants to declare a base interface for LDAP repositories:

~~~java
package org.example.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseDirectoryRepository<T> extends LdapRepository<T> {
    // Shared conventions, not a repository for a concrete entry.
}
~~~

~~~java
package org.example.directory.repository;

import org.example.directory.entry.PersonEntry;

public interface PersonRepository
        extends BaseDirectoryRepository<PersonEntry> {
}
~~~

**@NoRepositoryBean** marks **BaseDirectoryRepository** as a base interface, avoiding creating a separate proxy from the unresolved generic **T**. **PersonRepository** remains a concrete repository and is discovered normally. Do not misuse this annotation on interfaces that services need to inject directly.

## 11. Common Scanning/Bootstrap Errors

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| **No qualifying bean of type PersonRepository** | Repository outside scan scope; repository support not enabled; missing dependency | Check @SpringBootApplication package, @EnableLdapRepositories, and dependencies |
| **Found 0 LDAP repository interfaces** | Base package too narrow/wrong; interface does not extend a valid repository | Check actual package path and generic/interface declaration |
| **BeanDefinitionOverrideException / duplicate bean** | Scanning the same repository multiple times or bean name collision | Set one clear scan region, avoid overlapping configs |
| **Not a managed type / mapping error** | Entity missing @Entry/@Id, wrong Id annotation used, or DN is not Name | Verify Spring LDAP ODM annotations |
| **PropertyReferenceException** | findBy... method name does not match a property on the entity | Check Java property names and @Attribute mappings |
| **No bean named ldapTemplate / wiring error** | FactoryBean looks for default LdapTemplate but bean is missing or named differently | Declare LdapTemplate and set ldapTemplateRef properly |
| Multiple templates exist but queries hit wrong server | Repository wired to a different ContextSource than expected | Verify ldapTemplateRef, URL/base of the actual bean |
| Repository bean exists but **PKIX/SSLHandshakeException** | Invalid LDAPS certificate chain/SAN | Check truststore, hostname, endpoint, and TLS |
| Bean exists but **LDAP result 49** | Wrong bind DN/password or restricted account | Test connection/authentication separately |
| **No such object (32)** on findById | Wrong relative DN/base DN; entry or parent does not exist | Compare full DN with ContextSource base; inspect LDAP tree |
| **Object class violation (65)** on save | Missing cn/sn or schema rejects objectClasses/attributes | Check MUST/MAY attributes, schema, and entry data |
| **Insufficient access rights (50)** | Account not allowed to read/write | Check ACLs and separate read/write permissions |

**Three error levels to distinguish**:

1. **Scan/bean-definition:** Spring has not created the repository bean yet.
2. **Mapping/query bootstrap:** bean or query cannot be built due to invalid Java/ODM metadata.
3. **LDAP runtime:** connection, TLS, bind, search base, ACL, or directory schema causes the call to fail.

Do not change an LDAP DN or password to fix a **No qualifying bean** error; conversely, adding **@EnableLdapRepositories** cannot fix an expired certificate or a missing mandatory attribute.

## 12. Debugging: Observing Repository Creation and Correct Bean Wiring

### 12.1. Reading Bootstrap Logs

In development environments, you can enable appropriate log levels:

~~~yaml
logging:
  level:
    org.springframework.data.repository.config: DEBUG
    org.springframework.data.ldap: DEBUG
    org.springframework.ldap: INFO
~~~

Verify the number of discovered repositories, scanned packages, query creation errors, and registered bean names. When diagnosing TLS, enable JSSE logging temporarily in a controlled environment rather than leaving sensitive directory logging enabled permanently.

**Never log credentials**, confidential attribute values, or LDAP filters containing personal data in production. Debug logs must have proper retention limits and access controls.

### 12.2. Checking the Bean in the Spring Context

A test for repository scanning can verify the bean was registered:

~~~java
package org.example.directory;

import org.example.directory.repository.PersonRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
class RepositoryBootstrapTest {
    @Autowired
    ApplicationContext context;

    @Autowired
    PersonRepository personRepository;

    @Test
    void repositoryBeanIsRegisteredOnce() {
        assertNotNull(personRepository);
        assertEquals(
            1,
            context.getBeanNamesForType(PersonRepository.class).length
        );
    }
}
~~~

This test verifies **Spring created the repository bean**; it does not prove the LDAP server accepts queries. Depending on configuration, the Spring context may require a valid ContextSource bean and could trigger early connection checks. To verify LDAP end-to-end, a separate integration test is needed.

### 12.3. Testing Against a Real or Embedded Directory

Prepare a valid LDIF fixture:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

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

If using an embedded LDAP server via Spring Boot test support, consult your version's documentation on **spring.ldap.embedded.base-dn** and LDIF initialization; never test against a production directory. Embedded directories and real OpenLDAP/AD DS may differ in schema, ACLs, referrals, and naming rules, so also run integration tests against a server matching the target environment.

Example test with an actual LDAP connection:

~~~java
package org.example.directory;

import java.util.List;
import org.example.directory.entry.PersonEntry;
import org.example.directory.repository.PersonRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

@SpringBootTest
class PersonRepositoryIntegrationTest {
    @Autowired
    PersonRepository repository;

    @Test
    void findsPersonByUidThroughGeneratedProxy() {
        List<PersonEntry> people = repository.findByUid("an");

        assertFalse(people.isEmpty());
        assertEquals("an", people.get(0).getUid());
    }
}
~~~

This test requires the **uid=an** data to be seeded properly and the test profile to configure an appropriate ContextSource. Use isolated fixtures per case; when running CRUD tests, remember to clean up test data after completion. Do not grant test accounts permissions to modify the entire directory.

### 12.4. Scanning and Implementation Generation Test Matrix

| Case | Intentional Change | Expected Outcome to Verify |
| --- | --- | --- |
| Repo in scanned package | PersonRepository placed under base package | Exactly one PersonRepository bean exists |
| Repo outside package | Move package outside scan scope in fixture | Bean is not registered or injection fails as expected |
| @EnableLdapRepositories with right package | Specify basePackageClasses | Repo is discovered |
| Config in sibling package without basePackages | Use no-arg @EnableLdapRepositories | Repo in other package is not found |
| Base interface | BaseDirectoryRepository has @NoRepositoryBean | No separate bean for base; child repo still works |
| Entity missing @Entry or @Id | Test entity fixture missing ODM metadata | Mapping/bootstrap error is caught |
| Wrong derived query name | Define findByUnknownProperty | Query fails to build cleanly |
| Multiple LdapTemplates | Select different ldapTemplateRef for scan regions | Queries route to the right directory |
| Success via real LDAP | Seed user, call findByUid | Receives properly mapped entity |
| Wrong base DN | Configure base different from fixture | Query misses entry or returns LDAP error |
| TLS / ACL error | Bad server certificate or wrong account permissions | Directory call fails safely |

## 13. Common Misconceptions

**"Putting @Repository on the interface makes Spring create an LDAP repository."** Not sufficient. Spring Data LDAP infrastructure must scan the interface and register the appropriate factory/proxy; the reliable approach is extending **LdapRepository** and configuring scanning properly.

**"@Entry automatically creates a repository bean."** No. **@Entry** only describes an LDAP entity for mapping; you must declare a repository interface to access it through a repository.

**"Spring Boot always scans the entire classpath."** No. Spring Boot uses auto-configuration packages or explicit configuration. Repositories outside that scope may go undiscovered.

**"The class must be named PersonRepositoryImpl for Spring Data to work."** No. The base implementation and queries are generated automatically. The **Impl** suffix primarily relates to custom implementations/fragments you write.

**"Bean creation means the LDAP connection succeeded."** No. Repository bootstrap and LDAP network I/O are two distinct stages; test actual connect/bind/query behavior.

**"LdapRepository<PersonEntry, Long> works like JPA."** No. Spring Data LDAP's LdapRepository takes the entity type and uses **Name** as the ID under the ODM model.

**"Scanning the wrong package can be fixed by adding an LDAP filter."** No. Scanning is a Spring classpath mechanism, unrelated to LDAP filter syntax.

**"Using the same repository proxy will automatically switch between two LDAP servers."** No. A repository is bound to its configured template/context, unless an active routing mechanism is explicitly designed.

## 14. Summary and Practice Questions

**The repository scanning and implementation generation mechanism** of Spring Data LDAP consists of: **detecting repository interfaces in configured packages → registering FactoryBeans → instantiating repository proxies → assembling CRUD/queries/custom fragments → using LdapTemplate/ContextSource to call LDAP**. As a result, developers can declare **LdapRepository<PersonEntry>** without manually writing all CRUD or finder methods.

For this mechanism to work properly, you must understand **package scanning**, **@Entry/@Id** metadata, **Name**-typed IDs, **ldapTemplateRef** configuration, query method naming, and the difference between bootstrap errors and directory runtime errors. Security practices still apply as usual: **LDAPS/StartTLS** connections with certificate verification, least-privilege bind accounts, safe DNs/filters, and schema/ACL testing.

**Exercises:**

1. Diagram the path from **@SpringBootApplication** to the **PersonRepository** bean, and from **findByUid** to the LDAP server.
2. Move **PersonRepository** to a sibling package of the configuration class. Predict what happens if using no-arg **@EnableLdapRepositories**; then fix it with **basePackageClasses**.
3. Explain the distinct roles of **@Entry**, **@Id**, **LdapRepositoryFactoryBean**, and **LdapTemplate**.
4. Create a base interface using **@NoRepositoryBean** and a child repository. Why should Spring not create a bean for the generic base interface?
5. Add **findByUnknownProperty** to the repository. Which phase does the error belong to: classpath scan, mapping/query bootstrap, or LDAP runtime?
6. Declare two **LdapTemplate** beans for two different ContextSources. Design two non-overlapping repository scan packages and set **ldapTemplateRef** properly.
7. Build an integration test with **uid=an**, proving both that the repository bean exists and **findByUid** executes, and explain how to check ACLs/schema when switching to a real server.
8. Why should you not use **Page<PersonEntry>** in Spring Data LDAP merely because the Page type is available in Spring Data Commons?

### References

- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html) — @EnableLdapRepositories, LdapTemplate, ODM, and bean wiring.
- [Spring Data LDAP — Creating Repository Instances](https://docs.spring.io/spring-data/ldap/reference/repositories/create-instances.html) — package scanning, FactoryBean, and proxy.
- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html) — derived queries, @Query, and parameter encoding rules.
- [Spring Data LDAP — Custom Repository Implementations](https://docs.spring.io/spring-data/ldap/reference/repositories/custom-implementations.html) — how custom fragments are woven in.
- [Spring Data LDAP — EnableLdapRepositories Javadoc](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html) — basePackages, basePackageClasses, and ldapTemplateRef.
- [Spring Boot — Working with NoSQL Technologies: LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html) — auto-configuration and repository scan scope.
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html) — characteristics of LdapRepository, Name-typed IDs, and LDAP protocol limitations.
