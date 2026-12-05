# How Auto-Configuration of ContextSource, LdapTemplate, and Repositories Works

## Lesson Objectives

In **SPRING_DATA_LDAP**, a Java application accesses an LDAP directory via **repositories** or **LdapTemplate**. LDAP data is organized into entries with a **distinguished name (DN)**, **objectClass**, schema, and attributes that can be mapped to Java objects. With Spring Boot, many projects only need to add the starter, put connection details in **application.yml**, and inject a repository without manually instantiating every infrastructure object.

This does not mean Spring Boot "guesses" the entire directory structure. The framework only **creates and wires beans according to configuration conditions**; the directory server still determines whether a DN exists, which objectClasses are valid, whether filters match, what permissions the bind account holds, and whether the TLS connection is secure.

This lesson belongs to the **Setup** chapter and explains **how auto-configuration of ContextSource, LdapTemplate, and Repositories works**. After this lesson, you will be able to:

- Trace the chain **LDAP properties → ContextSource → LdapTemplate → repository factory/proxy → LDAP server**.
- Understand how Spring Boot **auto-configuration** depends on the classpath, configuration, existing beans, and scanned package scope.
- Distinguish between **creating ContextSource**, **creating LdapTemplate**, **scanning repositories**, and **mapping LDAP entries**.
- Use **spring-boot-starter-data-ldap** and **spring.ldap.*** to configure secure connections.
- Use **@EnableLdapRepositories** and **ldapTemplateRef** when you do not want to rely on default package scanning.
- Know when to declare beans manually, especially when working with **multiple directories/ContextSources**.
- Diagnose missing repository beans, duplicate beans, wrong DNs, wrong bind passwords, schema errors, and invalid TLS certificates.
- Write tests that separate **Spring context startup** from **real LDAP access**.

## 1. Three Core Components and Their Separate Responsibilities

An application that reads users can be represented as:

~~~mermaid
flowchart TD
    A["application.yml / trusted config"] --> B["Spring Boot LDAP auto-configuration"]
    B --> C["ContextSource"]
    C --> D["LdapTemplate"]
    B --> E["Repository auto-configuration"]
    E --> F["Repository factory / proxy"]
    D --> F
    G["Application Service"] --> F
    G --> D
    F --> D
    D --> C
    C --> H["JNDI / LDAP connection"]
    H --> I["LDAP server: DN, schema, ACL"]
~~~

| Component | What Does It Do? | What Does It **Not** Do? |
| --- | --- | --- |
| **ContextSource** | Provides LDAP contexts/connections based on URL, base DN, bind DN, password, environment settings, and TLS | Not a DAO; does not map entries to domain objects on its own |
| **LdapTemplate** | Manages LDAP context lifecycles and provides lookup, search, bind, modify, and unbind operations | Does not know business rules for allowed edits, nor does it define the LDAP server schema |
| **Spring Data LDAP repository** | Generates proxy beans from interfaces, maps entries via ODM, and runs CRUD/queries using the LDAP layer | Does not create schemas, route to another server by DN, or guarantee directory reachability |

In Spring LDAP, **ContextSource** is an abstraction supplying LDAP contexts; the common implementation is **LdapContextSource**. **LdapTemplate** uses ContextSource for LDAP operations. **LdapRepository** is a Spring Data LDAP interface for which Spring Data creates a proxy, typically backed by LdapTemplate and **@Entry/@Id/@Attribute** metadata.

Thanks to this separation of layers, a single application can simultaneously use:

- Repositories to look up a **PersonEntry** by uid, save entries, or fetch by DN.
- LdapTemplate to search with a specific **SearchScope**, fetch a small attribute subset, or update a specific group **member** value precisely.
- ContextSource to configure URLs, credentials, TLS, and connection policies for both.

**Do not confuse LDAP ContextSource with Spring's ApplicationContext.** ApplicationContext is the container holding Spring beans; ContextSource is a bean supplying LDAP connection contexts.

## 2. How Does Spring Boot Auto-Configuration Actually Work?

**Auto-configuration** is Spring Boot conditionally adding configuration when matching libraries and environment conditions are present. It does not mean a rigid program unconditionally creates every bean.

When an application uses Spring Boot and the required LDAP libraries:

1. Spring Boot reads configuration and inspects libraries on the **classpath**.
2. If LDAP auto-configuration conditions match, Boot creates or uses an existing **ContextSource**.
3. If the corresponding conditions match, Boot creates or uses an existing **LdapTemplate/LdapOperations**.
4. If the Spring Data LDAP module is available and repository support is enabled, Spring Data infrastructure scans for **repository interfaces** under registered base packages.
5. For each valid interface, Spring Data registers a factory bean and creates a **repository proxy** backed by LdapTemplate, domain metadata, and declared methods.
6. When a service invokes a method, the proxy/template sends the real LDAP operation per configuration (unless some component eagerly checks connectivity early).

**Remember conditionality:** exact auto-configuration class names, **@ConditionalOnClass** / **@ConditionalOnMissingBean** conditions, repository enablement mechanisms, and registration packages can differ across Spring Boot versions. Inspect the actual setup with the **condition evaluation report** and the docs for your deployed version; do not assume auto-configuration always overrides every user-declared bean.

### 2.1. Key Conditions

| Condition | If Satisfied | If Not Satisfied |
| --- | --- | --- |
| **Spring LDAP** on classpath | Boot can configure ContextSource/Template | Cannot auto-configure LDAP components without the library |
| **Spring Data LDAP** present | Can activate repository infrastructure | Only LdapTemplate/JNDI is available; no module repository proxies |
| Suitable **spring.ldap.*** values present | ContextSource has parameters to open connections | Missing URL/bind parameters; configuration or runtime failure |
| No manual bean triggering back-off | Boot can create default beans | Boot typically **backs off** and lets the declared bean take over |
| Repository scanning enabled with right packages | Repository interfaces are registered | Services may fail with missing repository bean errors |
| Domain class has valid ODM metadata | Mappings can be built for the repository | Metadata/query errors at bootstrap or execution time |

This is a **conceptual condition table**, not a substitute for checking annotations/source in a specific Spring Boot version. In particular, a custom ContextSource you define may affect whether Boot creates the default ContextSource, while LdapTemplate can also be configured manually.

### 2.2. Two Different Kinds of "Scanning"

**Repository scanning** finds **Java interfaces on the classpath** to create beans. It is completely different from an **LDAP search** scanning entries in the directory:

~~~text
Bootstrap:
  org.example.directory.repository.PersonRepository
      -> repository candidate -> factory bean -> proxy bean

Runtime:
  repository.findByUid("an")
      -> LDAP Search in ou=people,dc=example,dc=org
      -> map attributes -> PersonEntry
~~~

**@ComponentScan** discovers component classes such as **@Service**, whereas Spring Data repository infrastructure specifically handles **interfaces**. **@Entry** describes LDAP object-directory mapping; it does not create a repository bean by itself and does not replace **@EnableLdapRepositories** when scan scope needs explicit configuration.

## 3. Bootstrapping a Minimal Application

An example Java 17+ project using Spring Boot has the layout:

~~~text
org.example.directory
├── DirectoryApplication.java
├── entry
│   └── PersonEntry.java
├── repository
│   └── PersonRepository.java
└── service
    └── PersonService.java
~~~

When the **@SpringBootApplication** class resides in **org.example.directory**, the **entry**, **repository**, and **service** packages are subpackages of it. This layout aligns with Spring Boot's default base package discovery.

### 3.1. Dependencies

Gradle (Groovy DSL):

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

The starter provides Spring LDAP/Spring Data LDAP infrastructure managed by the chosen Spring Boot version's BOM. Normally **you do not need to manually pin separate spring-ldap-core and spring-data-ldap versions** when using a tested Spring Boot BOM.

If a project only needs **LdapTemplate** without repositories, you can use the appropriate Spring LDAP dependency instead of the full Data LDAP starter, depending on your build setup and Boot version. This lesson uses the starter to illustrate **all three components**.

### 3.2. Connection Configuration

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

| Property | Meaning | Things to Note |
| --- | --- | --- |
| **spring.ldap.urls** | Permitted LDAP endpoints | **ldaps://** uses TLS from connection start; hostname must match certificate SAN |
| **spring.ldap.base** | Default base DN for relative operations | Not a server URL or bind DN |
| **spring.ldap.username** | DN used by the application to bind/authenticate | Must be full and have least-privilege permissions |
| **spring.ldap.password** | Secret for the bind identity | Supplied from a secret manager/env var; never committed |

In this example:

~~~text
Server URL:     ldaps://ldap.example.org:636
Base DN:        dc=example,dc=org
Bind DN:        uid=svc-directory,ou=service-accounts,dc=example,dc=org
Full Entry:     uid=an,ou=people,dc=example,dc=org
Relative DN:    uid=an,ou=people
~~~

**LDAPS must verify the certificate chain and hostname**; never configure trust-all to bypass TLS errors. If the LDAP server uses a private CA, the JVM must trust that CA via a managed truststore. **StartTLS on ldap:// is not enabled automatically just by changing the URL**: it requires an authentication strategy/ContextSource configuration that genuinely upgrades the connection and rejects simple bind if TLS fails.

### 3.3. Application Entry Point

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

You do not need to manually declare **LdapContextSource**, **LdapTemplate**, or **@EnableLdapRepositories** when Spring Boot auto-configuration detects all dependencies, valid connection details are present, and repositories sit inside the default scan scope.

**Verify defaults rather than assuming them:** if the application defines a custom ContextSource/LdapTemplate or explicitly adds **@EnableLdapRepositories**, bean creation and scan scope may change. Use **one clear strategy** for any given repository group.

## 4. From ContextSource to LdapTemplate

### 4.1. ContextSource Manages Connection Details

**org.springframework.ldap.core.ContextSource** is the interface providing **DirContext** instances for LDAP operations. Common implementation:

~~~java
org.springframework.ldap.core.support.LdapContextSource
~~~

With auto-configuration, you normally **inject the bean** instead of calling `new` manually:

~~~java
package org.example.directory.service;

import org.springframework.ldap.core.ContextSource;
import org.springframework.stereotype.Component;

@Component
public class DirectoryConnectionInspector {
    private final ContextSource contextSource;

    public DirectoryConnectionInspector(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public boolean isContextSourceConfigured() {
        return contextSource != null;
    }
}
~~~

The method above only verifies that **a bean was injected**; it **does not check whether the server is online** or whether credentials are valid. Use it to understand DI, **not as a real health check**.

In Spring LDAP, ContextSource supplies contexts for operations using the configured **username/password** or for a specific authentication request. Spring LDAP manages acquiring and closing contexts; normal application code should call **LdapTemplate** rather than manually opening and closing DirContext everywhere in services.

### 4.2. LdapTemplate Eliminates Boilerplate JNDI Code

When using JNDI directly, application code must manually acquire an LDAP context, close search results/NamingEnumerations, and handle exceptions. **LdapTemplate** centralizes these steps into one consistent API:

~~~java
package org.example.directory.service;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        return ldapTemplate.search(
            query().base("ou=people")
                   .attributes("cn")
                   .where("objectClass").is("inetOrgPerson")
                   .and("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
    }
}
~~~

**LdapQueryBuilder** encodes filter values, preventing raw input concatenation into LDAP filters. **attributes("cn")** limits which attributes are retrieved; **base("ou=people")** is a DN relative to the ContextSource base. The filter uses an objectClass matching the entry schema, yet **the server remains responsible for read permissions, matching rules, and data validity**.

In typical Spring Boot setups, the **LdapTemplate bean is injected** from auto-configuration without calling **new LdapTemplate(...)** manually. When you create LdapTemplate manually, it must reference the right **ContextSource**.

### 4.3. LDAP Operations Succeed Only When the Directory Permits Them

LdapTemplate provides these operations:

| Operation Group | Example | Real-World Constraints |
| --- | --- | --- |
| **Read one entry** | **lookup(dn, mapper)** | DN actually exists; account has read permission |
| **Search** | **search(query, mapper)** | Base, scope, filter, indexes, and ACLs affect results |
| **Create** | **bind(dn, null, attrs)** | Parent exists, valid schema, DN not already taken |
| **Modify** | **modifyAttributes(dn, items)** | Attribute write permission, schema constraints, right DN |
| **Delete** | **unbind(dn)** | Delete permission, server policy, no child entries |
| **Rename** | **rename(oldDn, newDn)** | Naming rules, RDN change / move permissions |

Simply having an **LdapTemplate** bean does not mean every CRUD method can execute. The LDAP server always enforces schemas/objectClasses, DNs, ACLs, and directory policies.

## 5. Repository Auto-Configuration: How Interfaces Become Beans

A Java interface cannot be instantiated with **new**; however, Spring Data includes **repository infrastructure** that registers a factory bean and generates a proxy from the interface's metadata.

### 5.1. Domain Class Using LDAP ODM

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
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

Here **@Entry** specifies which LDAP objectClasses are used, **@Id** holds the **DN of type javax.naming.Name**, and **@Attribute** maps a Java property to an LDAP attribute name. **@Entry does not create an LDAP entry**, does not push schemas to the server, and does not register a repository bean.

Matching LDIF example:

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

**cn** and **sn** are required attributes via the **person** objectClass. If the mapping is wrong or an attribute is missing on creation, the LDAP server can return a schema error even though the Spring context started cleanly.

### 5.2. Repository Interface

~~~java
package org.example.directory.repository;

import java.util.List;
import org.example.directory.entry.PersonEntry;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
    List<PersonEntry> findByCommonName(String commonName);
}
~~~

Unlike **JpaRepository<T, ID>**, **LdapRepository<T>** takes only the domain class type; LDAP identity is represented by a DN of type **Name**. Do not mistakenly declare **LdapRepository<PersonEntry, Long>**.

**findByUid** and **findByCommonName** are derived query methods. Spring Data parses the Java property name, uses ODM metadata to translate **commonName** to the LDAP attribute **cn**, and builds the matching search. Return a **List** when data may not be unique within the search scope. **uid** does not automatically carry a directory-wide uniqueness constraint unless enforced by server policy.

### 5.3. Where Does the Proxy Come From?

Conceptually:

~~~mermaid
flowchart LR
    A["Scan PersonRepository interface"] --> B["Register repository bean definition"]
    B --> C["LdapRepositoryFactoryBean"]
    C --> D["LdapRepositoryFactory"]
    D --> E["Repository proxy"]
    F["LdapTemplate + ODM metadata"] --> D
    E --> G["findByUid / save / findById"]
    G --> H["LdapTemplate -> ContextSource -> LDAP"]
~~~

Infrastructure classes such as **LdapRepositoryFactoryBean**, **LdapRepositoryFactory**, and the base CRUD implementation **SimpleLdapRepository** handle everything you do not write by hand. When a service injects **PersonRepository**, Spring supplies a proxy implementing the interface's methods.

**The proxy does not live in the LDAP server.** It is a Java bean inside the Spring container that calls LDAP via LdapTemplate when invoked. Query derivation and ODM do not guarantee an indexed query, do not replace LDAP server validation, and do not grant read/write permissions to the bind account.

## 6. Which Packages Are Scanned Automatically?

Spring Boot typically relies on the package of the **@SpringBootApplication** class and configured **auto-configuration packages**. For example:

~~~text
org.example.directory.DirectoryApplication          <- root package
org.example.directory.repository.PersonRepository    <- scanned
org.example.directory.entry.PersonEntry              <- model
org.example.directory.service.PersonService          <- component
~~~

If changed to:

~~~text
org.example.app.DirectoryApplication
org.example.shared.ldap.PersonRepository
~~~

then **PersonRepository is not under the root package org.example.app**. Normal application startup does not guarantee this interface will be discovered; a service injecting the repository may fail because no such bean exists.

### 6.1. Component Scan and Repository Scan Are Two Separate Mechanisms

| Mechanism | Typically Discovers | Requirements |
| --- | --- | --- |
| **@ComponentScan** (included in @SpringBootApplication) | **@Service**, **@Component**, **@Configuration**, and related stereotypes | Instantiable Spring bean classes |
| **Spring Data repository scanning** | Interfaces extending **LdapRepository** or recognized by the module | Spring Data LDAP infrastructure, proper scan packages |
| **ODM mapping** | **@Entry** classes, **@Id/@Attribute** fields | Valid mapping metadata and domain class |

**Placing @Repository on an interface does not replace repository scanning.** Conversely, placing **@Entry** on a domain class does not cause Spring to create a PersonRepository if you have not declared the interface.

### 6.2. Multiple Spring Data Modules

If the same application includes JPA, MongoDB, and LDAP, Spring Data may need to determine which interface belongs to which datastore. Extending **LdapRepository<PersonEntry>** and using **@Entry** gives an explicit signal for LDAP. Do not assume a generic **CrudRepository** interface will always be claimed by the right module when multiple Spring Data implementations are present.

Keep JPA, MongoDB, and LDAP repositories in **separate packages** in complex systems. Partitioning reduces overlapping scans or ambiguity over which Spring Data module owns an interface.

## 7. When Do You Need @EnableLdapRepositories?

In a simple Spring Boot application, auto-configuration is usually sufficient. **@EnableLdapRepositories** is useful when:

- Repositories reside outside the auto-scanned packages.
- You want to **explicitly specify basePackages** or **basePackageClasses**.
- You need to bind repositories to a named **LdapTemplate**.
- You have multiple directories, multiple ContextSources, or distinct repository zones.
- You are not using Spring Boot auto-configuration or need explicit infrastructure configuration.

JavaConfig example:

~~~java
package org.example.directory.config;

import org.example.directory.repository.PersonRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackageClasses = PersonRepository.class,
    ldapTemplateRef = "ldapTemplate"
)
public class LdapRepositoryConfiguration {
}
~~~

**basePackageClasses** uses the package containing **PersonRepository** as the scan root, avoiding string typos. **ldapTemplateRef** selects the matching LdapTemplate bean by name.

Another form:

~~~java
@EnableLdapRepositories(
    basePackages = "org.example.directory.repository"
)
~~~

**@EnableLdapRepositories with no arguments** scans starting from the package of the annotated configuration class. If the configuration class sits in **org.example.directory.config** while repositories live in **org.example.directory.repository**, the two packages are siblings: scanning will likely miss the repositories you expected it to find.

**Avoid enabling the same repository scope multiple times.** Do not combine auto-scan, a manual @EnableLdapRepositories, and another @Enable annotation scanning the same interface unless intentionally partitioning; overlapping configurations can cause duplicate bean definitions or wire factories to the wrong template.

### 7.1. Disabling Repository Auto-Configuration

Spring Boot provides a mechanism to control repository auto-configuration, such as the common property:

~~~yaml
spring:
  data:
    ldap:
      repositories:
        enabled: false
~~~

This property **disables Boot's repository auto-configuration** when supported by your Boot version; it **is not a switch to disable LdapTemplate or ContextSource**. Moreover, if you explicitly declare **@EnableLdapRepositories**, that annotation can still activate repository scanning independently of disabling Boot's auto-configuration.

Do not treat this property as a fix for missing package scans. First decide whether you want **no repositories** or **repositories scanned in the right scope**.

## 8. When You Declare ContextSource or LdapTemplate Manually

In Spring Boot, auto-configuration normally backs off (**backs off**) when a bean of the same role already exists. The clean pattern for manual configuration is to provide the exact ContextSource and LdapTemplate, then bind repositories to it.

Example of a dedicated directory with its own base DN and service account:

~~~yaml
app:
  directory:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

~~~java
package org.example.directory.config;

import org.example.directory.repository.PersonRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackageClasses = PersonRepository.class,
    ldapTemplateRef = "peopleLdapTemplate"
)
public class PeopleDirectoryConfiguration {

    @Bean("peopleContextSource")
    LdapContextSource peopleContextSource(
            @Value("${app.directory.url}") String url,
            @Value("${app.directory.base}") String base,
            @Value("${app.directory.bind-dn}") String bindDn,
            @Value("${app.directory.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        // Spring manages bean lifecycles; no need to call
        // afterPropertiesSet() manually inside a @Bean method.
        return source;
    }

    @Bean("peopleLdapTemplate")
    LdapTemplate peopleLdapTemplate(
            @Qualifier("peopleContextSource") ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

**This snippet is an ALTERNATIVE** to the default auto-configuration example in section 3, not something to stack on top of the minimal project as-is. If you use it, check which beans auto-configuration is creating, whether default ContextSource/LdapTemplate beans still exist, and whether repositories are scanned exactly once.

Here:

- **@Bean("peopleContextSource")** declares the LDAP connection infrastructure.
- **@Bean("peopleLdapTemplate")** specifies which ContextSource the template uses.
- **@EnableLdapRepositories(ldapTemplateRef=...)** binds repository proxies to that template.
- **@Qualifier** prevents ambiguity when multiple ContextSources exist.

The **bind DN** is the service account's full DN, while **base** is the suffix for relative DNs in operations. Manual configuration does not make TLS certificates valid on its own; the JVM still requires a managed truststore and matching certificate SAN/hostname.

### 8.1. One Application with Two Directories

Suppose an organization has:

~~~text
People LDAP  -> ldaps://people-ldap.example.org:636
Groups LDAP  -> ldaps://groups-ldap.example.org:636
~~~

In that case, do not inject an undifferentiated **LdapTemplate** into all repositories expecting it to route endpoints automatically. One approach:

~~~text
org.example.directory.people.repository  -> peopleLdapTemplate
org.example.directory.groups.repository  -> groupsLdapTemplate
~~~

Each zone gets a separate **@EnableLdapRepositories** configuration with distinct **basePackages** and **ldapTemplateRef**, paired with its corresponding ContextSource. Never let two annotations scan overlapping packages.

With Active Directory, you may need GC on **3269** for forest-wide read searches and a DC on **636** for detailed reads/writes to a domain. A repository bound to a GC template **does not automatically switch to a DC when calling save**. Separate permissions and routing clearly in your service/gateway layer; do not design CRUD flows assuming GC behaves like a writable domain DC.

### 8.2. Be Careful When Multiple Beans Share the Same Type

When multiple ContextSources or LdapTemplates exist:

~~~java
public PersonService(
        @Qualifier("peopleLdapTemplate") LdapTemplate template) {
    this.template = template;
}
~~~

Ensure the **@Qualifier name matches** the actual bean. If a repository needs a specific template, set **ldapTemplateRef** on that repository zone; putting @Qualifier on a service **does not change which template a repository proxy is bound to**.

Declaring manual beans can cause parts of auto-configuration to **skip creating default beans** under @ConditionalOnMissingBean rules; document clearly **which beans are the source of truth** and avoid unintended configuration mixing.

## 9. Separating Application Startup from Successful LDAP Connectivity

A common misconception is: "The application started, so LDAP must be working." In reality, look at each stage:

| Stage | What Can Be Verified | What Remains Unproven |
| --- | --- | --- |
| **Property binding** | URL, base, bean names bind validly | Whether server is online or offline |
| **ContextSource creation** | Bean and configuration details exist | Whether TLS/bind succeeded |
| **LdapTemplate creation** | ContextSource injected | Whether all LDAP operations can run |
| **Repository scanning** | Interfaces discovered | Whether entries match or schemas are valid |
| **Repository proxy build** | Metadata/queries can be constructed | Whether account has permissions or DNs exist |
| **Executing a real query** | Network, TLS, bind, scope/filter, and mapping | Whether other write operations are also permitted |

During bean auto-configuration, the framework **usually does not need to contact LDAP over the network immediately**. Custom code, connection pools, health checks, or eager initialization can trigger connectivity at startup. Thus, there is neither a rule that "all LDAP errors appear only after startup" nor a rule that "a passing startup proves the directory is healthy."

### 9.1. Do Not Send Arbitrary LDAP Requests in Constructors

Avoid placing broad searches or test binds against production data inside a **constructor/@PostConstruct** just to "be sure the repository is ready." Doing so can:

- Cause every instance to fail startup when LDAP is slow or under maintenance.
- Spike load on the directory when many pods start simultaneously.
- Introduce circular bean dependencies or hard-to-diagnose startup errors.

If a readiness/health check is needed, define a **lightweight, time-bounded, least-privilege** operation and separate application **liveness** from LDAP-dependent **readiness**. Never expose personal data in health responses.

## 10. Debugging Auto-Configuration Layer by Layer

### 10.1. Inspecting the Condition Evaluation Report

When it is unclear why Boot did or did not create a bean, run the application in development with the auto-configuration report:

~~~text
--debug
~~~

Or enable controlled logging:

~~~yaml
logging:
  level:
    org.springframework.boot.autoconfigure: DEBUG
    org.springframework.data.repository.config: DEBUG
    org.springframework.data.ldap: DEBUG
    org.springframework.ldap: INFO
~~~

Inspect **positive/negative matches** for LDAP auto-configuration and repository auto-configuration, the count of discovered repositories, and any query/mapping errors. These logs diagnose **configuration conditions**, not network integration tests.

**Do not turn on overly verbose LDAP debugging in production** if it prints DNs, filters, sensitive attributes, or passwords; always enforce proper redaction and retention policies.

### 10.2. Observing Beans Through ApplicationContext

Example test verifying that ContextSource, template, and repository beans all exist:

~~~java
package org.example.directory;

import org.example.directory.repository.PersonRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
class LdapBootstrapTest {

    @Autowired ContextSource contextSource;
    @Autowired LdapTemplate ldapTemplate;
    @Autowired PersonRepository repository;

    @Test
    void springCreatesLdapInfrastructure() {
        assertNotNull(contextSource);
        assertNotNull(ldapTemplate);
        assertNotNull(repository);
    }
}
~~~

**This test requires a profile with valid bean configuration**, yet it only verifies DI and bootstrap. It does not prove LDAP connectivity actually works, nor does it guarantee only one bean exists if you configured multiple ContextSources/Templates.

If multiple beans exist, add **@Qualifier** and verify specific bean names rather than injecting by type alone and relying on accidental configuration precedence.

## 11. Testing Against a Real LDAP Directory After Bootstrapping

An integration test requires a **configured directory**, schemas, and seeded data. Example test LDAP with suffix **dc=example,dc=org**:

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

If the LDAP server already has the suffix and OU, do not load duplicate entries for them. The test directory can use an appropriate container or embedded server, but **embedded LDAP schemas/ACLs/TLS do not always match production**.

Repository test:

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
class LdapRepositoryIntegrationTest {
    @Autowired PersonRepository repository;

    @Test
    void findByUidReachesDirectory() {
        List<PersonEntry> users = repository.findByUid("an");

        assertFalse(users.isEmpty());
        assertEquals("an", users.get(0).getUid());
    }
}
~~~

**This test has prerequisites:** a running test LDAP server, ContextSource configuration, and the **uid=an** fixture. If LDAP uses LDAPS, the CA/SAN must be valid in the test environment's truststore. Never use production accounts or disable TLS verification just to make tests pass.

An LdapTemplate test:

~~~java
package org.example.directory;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class LdapTemplateIntegrationTest {
    @Autowired LdapTemplate template;

    @Test
    void readsKnownDnUsingConfiguredBase() {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an").build();

        String cn = template.lookup(
                relativeDn,
                (AttributesMapper<String>) attributes ->
                    (String) attributes.get("cn").get());

        assertEquals("An Tran", cn);
    }
}
~~~

Both tests use the **same directory/fixture** through different APIs. If the repository test fails while the LdapTemplate test succeeds, investigate **repository scanning, ODM metadata, and query derivation** before changing URLs or bind passwords.

### 11.1. Setup Test Matrix

| Case | Setup | Expected Observation |
| --- | --- | --- |
| Starter and packages right | Complete classpath, repository under root package | ContextSource, LdapTemplate, and repository proxy exist |
| Missing Spring Data LDAP | Only Spring LDAP APIs present | LdapTemplate works; no auto-generated repositories |
| Repository outside scan scope | Interface sits in another package | Repository bean is not registered |
| EnableLdapRepositories right package | Uses **basePackageClasses** | Interface is discovered |
| Duplicate scans | Two configs target the same interface | Bean conflict / wrong template detected; fix scope |
| Custom ContextSource | Manual bean declared | Verify Boot back-off and template uses the right source |
| Two directories | Two templates and two repository zones | Each repository hits its designated endpoint and base |
| Invalid bind password | Wrong service credentials used | LDAP operation fails; not confused with scan error |
| Wrong CA/SAN certificate | Invalid LDAPS certificate | Connection securely rejected |
| Wrong Base DN | ContextSource base mismatches tree | Search/lookup errors or returns empty |
| Missing objectClass/required attribute | Test entry violates schema | Write rejected even though beans exist |
| Read-only ACL | Account lacks write permissions | Reads succeed; writes rejected |
| Repo query wrong property | Declares **findByUnknownField** | Query/metadata error at bootstrap or invocation |
| Directory temporarily unavailable | Test server stopped after startup | Context still holds beans, but LDAP operations fail |

## 12. Mistakes Easily Confused in Real Projects

| Symptom | Layer to Inspect | How to Handle |
| --- | --- | --- |
| **No qualifying bean of type ContextSource** | Auto-config classpath or custom beans | Check dependencies, config conditions, and @Bean definitions |
| **No qualifying bean of type LdapTemplate** | Template auto-config/back-off | Check ContextSource bean, template bean, and config ordering |
| **No qualifying bean of type PersonRepository** | Repository scanning | Check package, Spring Data LDAP dependency, @EnableLdapRepositories |
| **Found 0 LDAP repository interfaces** | Incorrect scan base | Place @SpringBootApplication in a covering package or specify basePackageClasses |
| **Duplicate bean / bean override conflict** | Overlapping scan zones | Use one scanning strategy per repository |
| **No bean named ldapTemplate** | ldapTemplateRef or bean name | Fix the template name referenced by the repository factory |
| **NoUniqueBeanDefinitionException** | Multiple templates/context sources of same type | Use @Qualifier or explicit bean names |
| **PropertyReferenceException** | Derived query references property absent from ODM entity | Fix Java property name or @Attribute mapping |
| **No such object (32)** | LDAP DN/base or parent does not exist | Compare relative DN, full DN, and actual subtree |
| **Invalid credentials (49)** | Bind identity/password | Check secret and service account status |
| **Insufficient access rights (50)** | LDAP ACL | Grant least-privilege permissions for needed operations |
| **Object class violation (65)** | Schema/objectClass | Check cn/sn, MUST/MAY attributes, and entry type |
| **SSLHandshakeException/PKIX** | TLS truststore/certificate | Fix CA/hostname; never disable verification |
| **Directory unavailable / timeout** | Network, server, DNS, firewall | Check endpoint and controlled timeout/retry settings |

### 12.1. Ordered Diagnostic Workflow

1. **Do the beans exist?** Check the condition report and scan logs to confirm ContextSource/Template/Repositories.
2. **Are the beans configured rightly?** Verify URL, base DN, template name, and ldapTemplateRef, without logging passwords.
3. **Is TLS valid?** Check CA, SAN, hostname, protocol/port, and JVM policy.
4. **Is Bind using the right identity?** Check the service account and specific permissions.
5. **Is the LDAP tree right?** Compare root/suffix, DN, RDN, objectClass, and actual attributes.
6. **Are repository mapping/queries right?** Check @Entry/@Id/@Attribute, property names, and filters.
7. **Have you tested against a real directory?** Seed a fixture, run lookup/search, verify results, and clean up.

Layering errors this way prevents changing an **LDAP password** to fix a **missing repository scan**, or adding **@EnableLdapRepositories** to fix an **expired server certificate**.

## 13. Security and Operations for the Configuration Layer

Auto-configuring ContextSource makes connectivity convenient, yet still brings operational control responsibilities:

- **TLS:** use LDAPS or StartTLS; always verify the certificate chain and hostname.
- **Secrets:** store bind passwords in a secrets system; avoid hardcoding and never print Environment or full configs to logs.
- **Least privilege:** readers and writers need different permissions; ContextSources for distinct roles can use separate accounts.
- **Endpoint allowlist:** never accept an LDAP URL, base DN, bind DN, or password from an external request and turn it directly into a ContextSource.
- **Filters/DNs:** build DNs with **LdapNameBuilder** and filters with **LdapQueryBuilder**; never concatenate untrusted input.
- **Query bounds:** restrict base/scope, attributes, count/time limits, paging where needed, and API rate limiting.
- **Connections/pooling:** if pooling is enabled, control pool size, timeouts, idle eviction, and recreation when TLS certificates/credentials rotate.
- **Dependency monitoring:** track latency, bind/TLS errors, and timeouts, triggering alerts by severity.
- **Consistency:** LDAP and relational databases do not automatically share a single transaction just because a Spring @Transactional wraps methods.

In multi-user applications, **never instantiate a new ContextSource per HTTP request** using client-supplied URLs/credentials. ContextSource is application-owned infrastructure whose lifecycle is managed by Spring; if you need to authenticate an LDAP user, use a dedicated authentication mechanism with proper security controls.

## 14. Summary and Self-Practice Questions

**Spring Boot auto-configures ContextSource, LdapTemplate, and Repositories** by combining **classpath dependencies**, **auto-configuration conditions**, **properties**, **developer-declared beans**, and **repository scan scope**. ContextSource is the connection foundation; LdapTemplate executes LDAP operations; Spring Data LDAP generates proxies for **LdapRepository** and uses ODM to map entries to Java.

Understanding this dependency chain lets you decide **when to rely on Boot defaults**, and when to use **@EnableLdapRepositories**, **ldapTemplateRef**, or manual multi-directory configuration. Successful bean creation in the Spring container does not mean the directory has accepted the connection, authentication, schema, or CRUD operations: those are only verified through real LDAP operations and tests.

**Self-practice questions:**

1. Trace the path from **spring.ldap.urls** and **spring.ldap.base** to **PersonRepository.findByUid("an")**. Which beans depend on which?
2. Why doesn't **@Entry** automatically create PersonRepository? Why isn't **@ComponentScan** completely equivalent to repository scanning?
3. If **DirectoryApplication** resides in **org.example.app** and the repository is in **org.example.shared.ldap**, how would you change the scan configuration?
4. Two **LdapTemplate** beans are declared for two ContextSources. How do **@Qualifier** on a service and **ldapTemplateRef** on @EnableLdapRepositories differ?
5. What happens when an application-declared ContextSource causes auto-configuration to back off? How do you verify it via the condition report?
6. Why can Spring Boot start cleanly yet return **invalidCredentials (49)** or **SSLHandshakeException** on the first repository call?
7. Distinguish **full DN**, **relative DN**, **base DN**, and **bind DN** in the example **uid=an,ou=people,dc=example,dc=org**.
8. Write a bootstrap test and a real LDAP test. Which test proves the repository bean exists, and which proves the LDAP server returned `uid=an`?
9. Why shouldn't a repository pointing at an Active Directory Global Catalog be used by default to write to any domain?
10. If an application connects over LDAPS using a service account, what controls are still required beyond configuring the URL and password?

### References

- [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html) — configuring Spring LDAP and Spring Data LDAP repositories in Boot (check against your version).
- [Spring Boot Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — reference for **spring.ldap.*** and **spring.data.ldap.***.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — ContextSource, LdapTemplate, and LDAP connectivity/queries.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repository configuration, ODM, and query methods.
- [Spring Data LDAP — Creating Repository Instances](https://docs.spring.io/spring-data/ldap/reference/repositories/create-instances.html) — repository scanning, factory beans, and proxies.
- [Spring Data LDAP — EnableLdapRepositories Javadoc](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html) — basePackages, basePackageClasses, and ldapTemplateRef.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) and [RFC 4513 — Authentication and Security](https://www.rfc-editor.org/rfc/rfc4513) — LDAP operations, bind, and transport security.
