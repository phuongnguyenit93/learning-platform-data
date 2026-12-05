# Manual Configuration When Multiple Directory Sources or Custom Options Are Needed

In **Spring Data LDAP**, the simplest case is an application connecting to a single LDAP server via Spring Boot's `spring.ldap.*` properties, then using `LdapTemplate` or `LdapRepository` to look up and update entries. However, many real-world systems must integrate **two or more independent directories**: an internal staff directory, a partner directory, Microsoft Active Directory for login, or a dedicated directory for managing groups.

Beyond having multiple sources, each directory may differ in **base DN, bind account, TLS, timeouts, referral policy, connection pooling, and entity mapping**. If every repository is allowed to automatically pick up a default `ldapTemplate` bean, the application may read from the **wrong place**, fail to find entries, or worse, **write data to an unintended directory**.

This topic in the **Setup** chapter walks through layered manual Java configuration:

```text
Directory properties / secrets
             │
             ▼
Dedicated ContextSource per directory
             │
             ▼
Dedicated LdapTemplate per directory
             │
       ┌─────┴─────────┐
       ▼               ▼
LdapRepository      LdapTemplate
scoped package      custom lookups
       │               │
       └───────┬───────┘
               ▼
       Application service
       (explicit source selection)
```

After this lesson, you will be able to:

1. Decide when **Spring Boot auto-configuration** is sufficient and when manual Java configuration is required.
2. Create **two `LdapContextSource` and two `LdapTemplate` beans**, clearly named and wired with `@Qualifier`.
3. Use `@EnableLdapRepositories(ldapTemplateRef = "...")` to bind each repository to its intended LDAP source.
4. Configure `base DN`, bind credentials, TLS, JNDI timeouts, search limits, and referrals according to each directory's policy.
5. Distinguish **multiple failover URLs for one directory** from **multiple independent directories**.
6. Guard against cross-directory risks, wrong DNs, ACLs, consistency issues, pooling pitfalls, and conflicting auto-configuration.
7. Write integration tests proving a request never accidentally reads from or writes to the other source.

## 1. Three Architectures to Distinguish Before Configuring

Seeing two LDAP URLs does not automatically mean you need two `LdapTemplate` beans. You must understand **whether the two URLs represent one logical dataset or two distinct datasets**.

| Scenario | Example | Configuration Approach |
| --- | --- | --- |
| One directory, one endpoint | `ldaps://ldap.example.org:636` | Spring Boot auto-configuration is usually sufficient |
| One directory with multiple replica/failover servers | `ldaps://ldap-a.example.org:636` and `ldaps://ldap-b.example.org:636` | Consider `setUrls(...)` on one `ContextSource` if sharing the same naming context and compatible policy |
| Two independent directories | Staff in `dc=corp,dc=example`, partners in `dc=partners,dc=example` | **Two ContextSources + two LdapTemplates** with explicit routing |
| Two systems for authentication and read-only lookup with different permissions | Bind users on AD, read profiles via an LDAP service account | Separate authentication flow from data queries; consider distinct beans |
| Multiple directories with the same schema but different data | Two tenants with separate LDAP servers | Each tenant has explicit source, credentials, and policy; never select a source from a raw client-supplied URL |

**`LdapContextSource.setUrls(String[])` is not a multi-tenant router.** It supplies multiple URLs so the provider can connect to the same logical source within LDAP/JNDI's mechanisms and limits. Do not put directories with different bases, schemas, or access permissions into `setUrls` expecting repositories to figure out which server holds a user.

### 1.1. Lesson Example: staff and partner

Suppose an application needs to query:

```text
STAFF Directory                       PARTNER Directory
ldaps://staff-ldap.example.org:636    ldaps://partner-ldap.example.org:636
base: dc=corp,dc=example              base: dc=partners,dc=example
  └── ou=people                          └── ou=contacts
      ├── uid=lan                            ├── uid=supplier01
      └── uid=minh                           └── uid=supplier02
```

The two sources have different schemas, ACLs, and user bases. The application can use `PersonRepository` for STAFF and `PartnerContactRepository` for PARTNER; if it needs to combine results for display, the service **intentionally calls each source** and maps into a shared DTO, never treating the two directories as one unified LDAP database.

## 2. When Is Spring Boot Auto-Configuration Not Enough?

Spring Boot supports basic LDAP connection configuration:

```yaml
spring:
  ldap:
    urls: ldaps://staff-ldap.example.org:636
    base: dc=corp,dc=example
    username: uid=app-reader,ou=services,dc=corp,dc=example
    password: ${STAFF_LDAP_PASSWORD}
```

With the right starter, Boot can provide `LdapContextSource`, `LdapTemplate`, and Spring Data LDAP repository support according to your version's auto-configuration conditions. This single centralized configuration path works well when the application uses only **one logical LDAP source**.

When there are **two sources**, you must manage separately:

- The URL or replica set of each directory.
- The corresponding base DN and `ou=people` / `ou=contacts` structure.
- Bind DN/secret and read/write permissions.
- Timeouts, referral policy, and connection pools.
- Bean names for `ContextSource` and `LdapTemplate`.
- Which repositories use which template.

Therefore, we define a **custom application configuration namespace**, such as `app.directories.staff.*` and `app.directories.partner.*`. These are **custom application properties**, not two `spring.ldap.*` sets understood automatically by Boot.

### 2.1. Sample Dependencies

In Spring Boot, the typical dependency setup is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    // Only add spring-security-ldap if the application performs LDAP authentication.
    // implementation 'org.springframework.security:spring-security-ldap'
}
```

The example assumes the project already has the Spring Boot plugin/dependency management and a compatible Java version. Do not manually pin arbitrary Spring LDAP/Spring Data LDAP versions when using the Spring Boot BOM. ODM/LDAP packages remain under `org.springframework.ldap.*` and Spring Data repositories under `org.springframework.data.ldap.*`.

## 3. Defining Dedicated Configuration for Each Directory

Example `application.yml`:

```yaml
app:
  directories:
    staff:
      url: ldaps://staff-ldap.example.org:636
      base: dc=corp,dc=example
      bind-dn: uid=app-reader,ou=services,dc=corp,dc=example
      bind-password: ${STAFF_LDAP_PASSWORD}
    partner:
      url: ldaps://partner-ldap.example.org:636
      base: dc=partners,dc=example
      bind-dn: uid=partner-reader,ou=services,dc=partners,dc=example
      bind-password: ${PARTNER_LDAP_PASSWORD}

# Only use when explicitly configuring @EnableLdapRepositories manually.
spring:
  data:
    ldap:
      repositories:
        enabled: false
```

These addresses and DNs are **illustrative**. Environment variables named `STAFF_LDAP_PASSWORD` and `PARTNER_LDAP_PASSWORD` must be supplied via a secret store or secure deployment mechanism; never commit passwords to source code.

In Spring Boot versions supporting `spring.data.ldap.repositories.enabled`, setting it to `false` **disables Boot's automatic repository scanning**, avoiding duplicate scans when declaring `@EnableLdapRepositories` per group manually. **It does not disable the `@EnableLdapRepositories` annotations we explicitly declare.** Always verify exact property names and auto-configuration conditions for your Spring Boot version.

### 3.1. Why Not Use `spring.ldap.urls` for Both Sources?

`spring.ldap.urls` normally configures **a server list for a single logical `ContextSource`**, not a mapping from STAFF/PARTNER names to distinct beans. To support two bases, two passwords, and separate limits, the application must **explicitly create and name the beans**.

Do not copy `spring.ldap.base` from STAFF into PARTNER out of habit. A wrong base DN does not merely trigger `NameNotFoundException`—it can also cause queries to run against an unintended branch if the server permits it.

## 4. Creating Two LdapContextSource Beans with Java Config

`LdapContextSource` (Spring LDAP) creates `DirContext` instances for executing LDAP operations. Each instance specifies where to connect, bind credentials, and the base DN.

Spring Java configuration example:

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class MultiDirectoryContextConfiguration {

    @Bean("staffContextSource")
    public LdapContextSource staffContextSource(
            @Value("${app.directories.staff.url}") String url,
            @Value("${app.directories.staff.base}") String base,
            @Value("${app.directories.staff.bind-dn}") String bindDn,
            @Value("${app.directories.staff.bind-password}") String password) {

        return contextSource(url, base, bindDn, password);
    }

    @Bean("partnerContextSource")
    public LdapContextSource partnerContextSource(
            @Value("${app.directories.partner.url}") String url,
            @Value("${app.directories.partner.base}") String base,
            @Value("${app.directories.partner.bind-dn}") String bindDn,
            @Value("${app.directories.partner.bind-password}") String password) {

        return contextSource(url, base, bindDn, password);
    }

    private static LdapContextSource contextSource(
            String url, String base, String bindDn, String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false);
        source.setReferral("ignore");
        source.setBaseEnvironmentProperties(Map.of(
                "java.naming.ldap.connect.timeout", "3000",
                "java.naming.ldap.read.timeout", "5000"));
        return source;
    }
}
```

**Intentional choices:**

- `setUrl(...)`: URL of the exact directory. The example uses **`ldaps://`** and requires matching truststore/hostname validation.
- `setBase(...)`: Root DN for operations through this context. For STAFF it is `dc=corp,dc=example`; for PARTNER it is `dc=partners,dc=example`.
- `setUserDn(...)`/`setPassword(...)`: Principal and secret used for **service-side operations** on this context; not an HTTP request user's credentials.
- `setPooled(false)`: Disables native JNDI pooling when no pooling design is active. This is also the documented Spring LDAP default.
- `setReferral("ignore")`: Policy to ignore referrals to a third directory automatically. `follow`/`throw` policies must be designed and tested separately.
- `setBaseEnvironmentProperties(...)`: Supplies JNDI connect/read timeouts as **millisecond** strings.

In this `@Bean` example, Spring invokes lifecycle initialization via `LdapContextSource`'s `InitializingBean`. **If instantiating the object outside a Spring context**, call `afterPropertiesSet()` after setting all properties before using it.

### 4.1. Base DN and Relative DNs

For the STAFF source:

```text
ContextSource base = dc=corp,dc=example
DN passed to LdapTemplate = uid=lan,ou=people
DN on LDAP server = uid=lan,ou=people,dc=corp,dc=example
```

For the PARTNER source:

```text
ContextSource base = dc=partners,dc=example
DN passed to LdapTemplate = uid=supplier01,ou=contacts
DN on LDAP server = uid=supplier01,ou=contacts,dc=partners,dc=example
```

Relative DNs **can look identical** across two sources yet represent completely different entries. If code passes a STAFF relative DN directly to the PARTNER template, the application may access an unrelated entry with the same name in the partner directory. Therefore, services must **couple the source and DN together**.

### 4.2. Never Hardcode Bind Passwords, Never Disable TLS Verification

Never write:

```java
source.setPassword("admin123"); // DO NOT DO THIS
```

Never use a trust-all SSL socket factory or a hostname verifier that always returns true. Directory connections carry usernames, DNs, group memberships, and sensitive info; if an impostor server is accepted, both service account credentials and data can be compromised.

## 5. Creating Two LdapTemplate Beans with @Qualifier

`LdapTemplate` wraps JNDI and handles querying, result mapping, closing `DirContext`, and exception translation. Each template binds to a specific `ContextSource`. Name the beans clearly:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration(proxyBeanMethods = false)
public class MultiDirectoryTemplateConfiguration {

    @Bean("staffLdapTemplate")
    public LdapTemplate staffLdapTemplate(
            @Qualifier("staffContextSource") ContextSource source) {

        LdapTemplate template = new LdapTemplate(source);
        template.setDefaultTimeLimit(3_000);
        template.setDefaultCountLimit(200);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }

    @Bean("partnerLdapTemplate")
    public LdapTemplate partnerLdapTemplate(
            @Qualifier("partnerContextSource") ContextSource source) {

        LdapTemplate template = new LdapTemplate(source);
        template.setDefaultTimeLimit(5_000);
        template.setDefaultCountLimit(100);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
```

When injecting multiple beans of the same type, **explicitly specify which bean to use** when there is no single unique candidate:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class StaffDirectoryService {
    private final LdapTemplate staffLdap;

    public StaffDirectoryService(
            @Qualifier("staffLdapTemplate") LdapTemplate staffLdap) {
        this.staffLdap = staffLdap;
    }
}
```

**Do not add `@Primary` just to make `NoUniqueBeanDefinitionException` disappear**, because injection sites that omit a qualifier might silently query the "primary" directory when business logic intended PARTNER. `@Primary` can make sense for a documented default, yet for identity and permission workflows, **explicit `@Qualifier` is generally safer**.

### 5.1. LdapTemplate Limits

The two beans above set:

| Setting | STAFF | PARTNER | Meaning |
| --- | ---: | ---: | --- |
| `setDefaultTimeLimit` | 3,000 ms | 5,000 ms | Spring/JNDI search time limit |
| `setDefaultCountLimit` | 200 | 100 | Maximum returned entries |
| `setIgnoreSizeLimitExceededException` | `false` | `false` | Surface size-limit errors instead of ignoring them by default |

These limits are **illustrative values**, not fixed production recommendations. Distinguish **search time limit** from `java.naming.ldap.read.timeout` and `java.naming.ldap.connect.timeout`.

Per `LdapTemplate`'s Javadoc, `ignoreSizeLimitExceededException=true` is the default. If a query requires a **complete result set** (user sync, full membership calculation), ignoring the exception can cause the service to mistake truncated data for complete data. Setting `false` catches many cases, though **it does not guarantee every server reports an error right at the exact limit**; implement paging and data contract checks as needed.

### 5.2. Never Mutate a Singleton Template Per Request

Do not do this:

```java
// RISK: mutates shared bean configuration across all threads/requests.
staffLdap.setDefaultTimeLimit(request.getTimeoutMs());
```

`LdapTemplate` beans are declared as singletons. For per-use-case timeouts or limits, pass `LdapQueryBuilder.query().countLimit(...).timeLimit(...)` on **individual queries**, or separate templates by policy when appropriate.

## 6. Using Two LdapTemplate Beans in an Application Service

An application can query both STAFF and PARTNER while explicitly picking the source:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate staffLdap;
    private final LdapTemplate partnerLdap;

    public DirectoryLookupService(
            @Qualifier("staffLdapTemplate") LdapTemplate staffLdap,
            @Qualifier("partnerLdapTemplate") LdapTemplate partnerLdap) {
        this.staffLdap = staffLdap;
        this.partnerLdap = partnerLdap;
    }

    public List<String> findStaffNamesByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);
        return staffLdap.search(query, nameMapper());
    }

    public List<String> findPartnerNamesByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=contacts")
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);
        return partnerLdap.search(query, nameMapper());
    }

    private static AttributesMapper<String> nameMapper() {
        return attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null || cn.size() == 0
                    ? null
                    : (String) cn.get();
        };
    }
}
```

**In both methods, choosing the LDAP source is an explicit decision by the service**; never build dynamic contexts from a client-supplied URL or infer the source because a query on the first source returned nothing.

Client `uid` values are passed to `.where("uid").is(uid)`, avoiding string-concatenated filters. DNs and LDAP filters follow **different escaping rules**; when constructing DNs from input, use `LdapNameBuilder.add(type, value)`.

### 6.1. When Combining Both Sources Is Needed

Suppose a business API needs to show both staff and partners. You can call both methods and construct DTOs carrying a **source identifier**:

```text
DirectoryPerson {
  source: STAFF | PARTNER
  fullDn: (DN from the corresponding directory)
  displayName: ...
}
```

Never merge results solely by `uid`: `uid=lan` in STAFF and `uid=lan` in PARTNER **are not guaranteed to be the same person**. When correlating identities, rely on an approved **identity-linking rule**, never ad-hoc matching on mutable names or emails.

## 7. Binding Each Spring Data LDAP Repository Group to Its Template

The key to multi-source configuration is **`ldapTemplateRef`** on `@EnableLdapRepositories`. By default, Spring Data LDAP looks for a bean named **`ldapTemplate`**; if your templates have custom names, you must specify the actual bean name.

### 7.1. Separating Repository Packages

**Illustrative** layout (source organization guide only, not files created in this task):

```text
com.acme.directory
├── config
│   ├── MultiDirectoryContextConfiguration.java
│   ├── MultiDirectoryTemplateConfiguration.java
│   ├── StaffRepositoryConfiguration.java
│   └── PartnerRepositoryConfiguration.java
├── staff
│   ├── model
│   │   └── StaffPerson.java
│   └── repository
│       └── StaffPersonRepository.java
└── partner
    ├── model
    │   └── PartnerContact.java
    └── repository
        └── PartnerContactRepository.java
```

This ensures the two repository scans **do not overlap packages** and never register the same interface twice.

### 7.2. Java Config for the STAFF Repository

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
        basePackages = "com.acme.directory.staff.repository",
        ldapTemplateRef = "staffLdapTemplate")
public class StaffRepositoryConfiguration {
}
```

### 7.3. Java Config for the PARTNER Repository

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
        basePackages = "com.acme.directory.partner.repository",
        ldapTemplateRef = "partnerLdapTemplate")
public class PartnerRepositoryConfiguration {
}
```

With this setup:

- `StaffPersonRepository` is discovered in the STAFF package and bound to `staffLdapTemplate`.
- `PartnerContactRepository` is discovered in the PARTNER package and bound to `partnerLdapTemplate`.
- Both templates are backed by their designated `ContextSource` beans.
- A default `ldapTemplate` bean **is not required** once all repository configurations specify `ldapTemplateRef` properly.
- If `ldapTemplateRef` is omitted, those repositories may try looking for a bean named `ldapTemplate` or fail at startup, depending on the context.

`@EnableLdapRepositories` is not an entity or method annotation: it **enables scanning for repository interfaces in the configured packages**. Do not set `basePackages="com.acme.directory"` in both configurations: overlapping packages can create duplicate beans or bind repositories to the wrong template.

### 7.4. Entities and Repositories Using Spring LDAP ODM

STAFF entity:

```java
package com.acme.directory.staff.model;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=people",
        objectClasses = {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        })
public class StaffPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    public StaffPerson() {}
    // Remaining getters and setters per project convention.
}
```

STAFF repository:

```java
package com.acme.directory.staff.repository;

import com.acme.directory.staff.model.StaffPerson;
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface StaffPersonRepository
        extends LdapRepository<StaffPerson> {
    List<StaffPerson> findByUid(String uid);
}
```

The PARTNER entity looks similar, using `@Entry(base = "ou=contacts", ...)` and placing its repository in the PARTNER package. Actual entities must match each server's **schema**: AD, 389 DS, and OpenLDAP may not share the exact same objectClasses or attributes.

**`@Id Name dn` is the entry's DN**, not a UUID or auto-incrementing number. Different directories can hold identical RDNs under different bases. Ensure the DN computed by ODM and `@Entry.base` align with the `ContextSource.base` of the **corresponding source**.

### 7.5. What to Know About Repositories

Spring Data LDAP repositories:

- Use Spring LDAP ODM annotations (`@Entry`, `@Id`, `@Attribute`, `@DnAttribute`); do not substitute JPA ID annotations.
- Support CRUD operations and attribute-derived queries.
- Do not create LDAP server schemas, OUs, users, or indexes from Java entities.
- Per current documentation, **do not support repository-API paging/sorting** as some other datastores do; to retrieve paged LDAP results, use `LdapTemplate` with server-supported controls.

If one directory needs fine-grained control over filters, attribute projections, server controls, or specialized paging, using `LdapTemplate` manually **does not conflict** with using repositories for simpler use cases.

## 8. Configuring Custom Options Per Source

With two separate `LdapContextSource` and `LdapTemplate` beans, each source can enforce a different policy. Still, these options only shape **client-side LDAP behavior**—they do not alter server security requirements or semantics.

| Option | Configuration Level | Purpose |
| --- | --- | --- |
| URL / URLs | `ContextSource` | Choose endpoint or replicas for one logical source |
| `setBase(...)` | `ContextSource` | Root DN for relative operations |
| `setUserDn/setPassword` | `ContextSource` | Service account principal |
| `setReferral(...)` | `ContextSource` | Referral handling policy |
| `setAuthenticationStrategy(...)` | `ContextSource` | Bind mechanism / StartTLS as needed |
| `setBaseEnvironmentProperties(...)` | `ContextSource` | JNDI properties: timeouts, binary attributes, factory, etc. |
| `setDefaultCountLimit(...)` | `LdapTemplate` | Default entry count limit |
| `setDefaultTimeLimit(...)` | `LdapTemplate` | Search time limit (ms) |
| `setDefaultSearchScope(...)` | `LdapTemplate` | Default OBJECT/ONELEVEL/SUBTREE scope |
| `setIgnoreSizeLimitExceededException(...)` | `LdapTemplate` | Policy for handling size-limit exceptions |
| `setIgnorePartialResultException(...)` | `LdapTemplate` | Policy for referral-related `PartialResultException`, not all errors |
| `ldapTemplateRef` | `@EnableLdapRepositories` | Select the exact template for a repository package |

### 8.1. JNDI Connect/Read Timeouts

In the bean example:

```java
source.setBaseEnvironmentProperties(Map.of(
        "java.naming.ldap.connect.timeout", "3000",
        "java.naming.ldap.read.timeout", "5000"));
```

Values are **strings representing milliseconds** for the JDK's JNDI LDAP provider. Connect timeout governs opening the connection; read timeout governs waiting for data over the connection. **Both differ from `LdapTemplate`'s search time limit** and HTTP deadlines.

When designing SLAs, break down latency:

```text
HTTP deadline
├── pool wait / connection creation
├── LDAP bind / TLS handshake
├── LDAP search (server + network)
└── ODM / response mapping
```

Timeouts do not simply add linearly; multiple LDAP operations may run within a single request, each with its own limit. Enforce overall time budgets at the application layer.

### 8.2. Search Scope and Count/Time Limits

```java
import javax.naming.directory.SearchControls;

LdapTemplate template = new LdapTemplate(source);
template.setDefaultSearchScope(SearchControls.ONELEVEL_SCOPE);
template.setDefaultCountLimit(100);
template.setDefaultTimeLimit(2_000);
```

This is a **sample template configuration snippet**, not something to insert into every bean blindly. With nested OUs in a subtree, `ONELEVEL` searches only direct children and may **miss** users in deeper OUs; pick scope according to the actual tree layout.

`2_000` means **2,000 ms** in Spring LDAP/JNDI. The LDAP protocol expresses time limits in seconds, so actual granularity depends on the provider/server. Setting `0` on the template disables the **client-side** default limit, yet cannot override server administrative caps.

### 8.3. Binary Attributes Specific to One Source

Some servers (especially Active Directory or custom schemas) have binary attributes that JNDI must treat as binary:

```java
source.setBaseEnvironmentProperties(Map.of(
        "java.naming.ldap.connect.timeout", "3000",
        "java.naming.ldap.read.timeout", "5000",
        "java.naming.ldap.attributes.binary", "objectGUID customBlob"));
```

This applies only if **that source's schema actually contains `objectGUID` or `customBlob` as binary**. Do not copy these names blindly to every directory. When reading, inspect `byte[]` instead of converting binary values to `String` arbitrarily. In ODM entities, `@Attribute(type = Attribute.Type.BINARY)` also specifies ODM-level mapping, which is **distinct from** the JNDI provider setting.

## 9. LDAPS, StartTLS, and Referral Policy

### 9.1. LDAPS Per Source

The lesson example uses:

```text
ldaps://staff-ldap.example.org:636
ldaps://partner-ldap.example.org:636
```

Each hostname must present a valid certificate trusted by the JVM/client with matching name verification. When each directory uses a different CA, design appropriate truststores/SSLContexts or socket factories according to JNDI/provider capabilities. Never use "trust all certificates" or disable hostname verification. Bind secrets must stay outside source code.

### 9.2. StartTLS as an Alternative

If a server requires StartTLS instead of LDAPS, Spring LDAP provides `DirContextAuthenticationStrategy`. Example:

```java
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldap://directory.example.org:389");
source.setBase("dc=example,dc=org");
source.setUserDn("uid=reader,ou=services,dc=example,dc=org");
source.setPassword(passwordFromSecretStore);
source.setAuthenticationStrategy(
        new DefaultTlsDirContextAuthenticationStrategy());
```

This example aims to **upgrade the connection to TLS before performing simple bind** via Spring LDAP's strategy. It omits real truststore/secret setup and does not guarantee compatibility with every server. Verify certificates/hostnames per policy and test against the target LDAP product.

Do not casually enable native JNDI pooling (`setPooled(true)`) with TLS; Spring LDAP documentation warns that native pooling **does not work properly with TLS configurations** and lacks rich validation. If pooling is genuinely required, evaluate Spring LDAP's `PoolingContextSource` and configure it carefully.

### 9.3. Referrals Are Not Automatic Cross-Directory Routing

`setReferral("ignore")`, `"follow"`, or `"throw"` controls how JNDI handles referrals depending on provider support. With `follow`, the client may be instructed to continue querying a **different target server**. This affects:

- Whether access permissions and credentials are valid/allowed on the target.
- What data scope the business user is permitted to read.
- Hop counts and referral loops.
- Timeouts, TLS, truststores, and logging on external servers.

**Never use referrals as a substitute for explicit STAFF/PARTNER selection in services.** With multiple independent directories, route queries explicitly in the application and enforce proper authorization.

## 10. Connection Pools: Separating by Source and Principal

Creating two `ContextSource` beans also gives each source its own pooling policy. Keep the options distinct:

| Type | Characteristics | Warning |
| --- | --- | --- |
| Native JNDI pooling via `setPooled(true)` | JVM/provider-level pooling | Limited validation; incompatible with some TLS setups |
| Spring LDAP `PoolingContextSource` | Wraps a context source with managed pooling | Requires proper pool sizing, validation, and context closing |
| No pooling | Each operation may create a new context/connection | Simple; often adequate for low traffic |

If using `PoolingContextSource`:

```text
staffLdapTemplate
    └── staffPoolingContextSource
         └── staffLdapContextSource

partnerLdapTemplate
    └── partnerPoolingContextSource
         └── partnerLdapContextSource
```

**Never share one pool between two directories** with different bind credentials, URLs, or bases. A pool for a fixed service account **differs** from per-user authentication contexts.

Spring LDAP warns that `PoolingContextSource` assumes pooled read-only/read-write contexts have a **consistent authentication environment**. Wrapping a `ContextSource` whose `AuthenticationSource` swaps principals per request can cause a borrowed context to be reused with another request's credentials—a **security vulnerability**. Spring Security LDAP bind flows should use separate authentication configuration and never be mixed into a shared pool.

## 11. Two Sources Do Not Form One Shared LDAP Transaction

A service might execute:

```text
1. Add person to STAFF
2. Add linked contact to PARTNER
3. Return HTTP response
```

If step 1 succeeds and step 2 fails, **the two directories do not have distributed transactions by default** merely because the Java method carries `@Transactional`. Nor does Spring Data LDAP create an XA transaction spanning multiple LDAP servers.

Handle this at the business layer:

- **Read-only:** define partial-failure semantics—whether returning data from one source is allowed and whether the source is indicated.
- **Dual writes:** use workflows with idempotency, controlled retries, reconciliation, and compensation if needed.
- **Identity sync:** define the source of truth, identity mapping, replication lag, and drift handling.
- **DN renames:** never assume renaming a DN in STAFF updates group/manager references in PARTNER.
- **Auditing:** log events with explicit source and status, omitting credentials or unauthorized user data.

Perform cross-directory writes only when the service holds **appropriate permissions on each source** and the business workflow truly requires it.

## 12. Observability and Logging for Multi-Directory Setups

When an error occurs, a message like "LDAP connection failed" is too vague. You need to know which **logical source** failed without leaking secrets.

Service-level logging example:

```text
traceId=... directory=staff operation=search result=success latencyMs=25
traceId=... directory=partner operation=search result=timeout latencyMs=5012
```

Use bounded-cardinality tags:

- `directory=staff/partner` (logical name, not full URL if URLs are sensitive).
- `operation=search/lookup/modify`.
- `result=success/timeout/access-denied/not-found/error`.
- `branch=people/contacts` if allowlisted.
- `durationMs` or an appropriate latency histogram.

**Do not** place bind DNs/passwords, PII-containing LDAP filters, group membership lists, or full DNs into metric tags. With Micrometer Observation in supported Spring LDAP versions, you can instrument each `ContextSource` while ensuring you do not double-wrap it. A trace ID correlates HTTP requests with LDAP client operations, though it is not propagated into the LDAP server via RFC 4511.

## 13. Common Mistakes in Multi-Source Configurations

| Symptom | Likely Cause | How to Resolve |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` when injecting `LdapTemplate` | Multiple beans of same type without qualifier | Add `@Qualifier("staffLdapTemplate")` or explicit bean name |
| Repository looks for bean `ldapTemplate` | Omitted `ldapTemplateRef` | Set the right ref in `@EnableLdapRepositories` |
| Repository registered twice | Two configs scan the same package or Boot auto-scans too | Separate packages; check `spring.data.ldap.repositories.enabled` |
| STAFF repository reads PARTNER | Swapped `ldapTemplateRef` or service uses wrong template | Write cross-source integration tests and review wiring |
| `NameNotFoundException` despite entry existing | Wrong base DN or full DN passed where relative DN is expected | Check `ContextSource.base`, `@Entry.base`, and DN |
| LDAP bind fails | Wrong source bind DN/password, locked account, or ACL | Verify credentials per source without logging passwords |
| LDAPS connection TLS error | Wrong cert, hostname, truststore, or server config | Fix trust chain/hostname validation; never trust-all |
| Slow search on PARTNER | Indexes/filters differ from STAFF; scope too broad | Measure and tune PARTNER directory separately |
| Changing one timeout affects both sources | Shared template or mutated singleton | Use separate templates per source; set limits per query |
| Truncated results unnoticed by service | Size limit and default ignore-exception flag | Review completeness policy and paging |
| `PartialResultException` following referrals | Referral policy mismatches directory | Review referral handling, ACLs/TLS, and intent |
| Pool holds wrong credentials | Pool wraps dynamic AuthenticationSource | Do not pool multi-user authentication contexts that way |
| Partially synced data | Two LDAP servers have no shared transaction | Design idempotency and reconciliation |
| Works in dev, fails in prod | CA, DNS, secrets, firewall, schema, and ACLs differ | Test per environment and target server |
| Two URLs in `setUrls` return strange results | URLs belong to two directories with different logical data | Split into two `ContextSource` beans |

## 14. Testing Configuration to Prevent Cross-Source Mix-Ups

Use **two independent test LDAP servers** with matching schemas and naming contexts. Do not put two OUs on **one** server and assume you have tested multi-server/multi-credential isolation.

### 14.1. Recommended Test Data

```text
STAFF test directory
dc=corp,dc=example
└── ou=people
    ├── uid=lan
    └── uid=shared

PARTNER test directory
dc=partners,dc=example
└── ou=contacts
    ├── uid=supplier01
    └── uid=shared
```

Entry `uid=shared` exists in **both sources** but with different `cn` values. This makes it easy to catch configurations accidentally pointing at the wrong directory.

### 14.2. Basic Tests Per Template

1. Use `staffLdapTemplate` to search `uid=lan` under `ou=people` → returns STAFF entry.
2. Use `partnerLdapTemplate` to search `uid=supplier01` under `ou=contacts` → returns PARTNER entry.
3. Search `uid=shared` in both sources → distinct test data returned, proving contexts are separate.
4. Search `uid=lan` in PARTNER where it does not exist → does not fall back to STAFF.
5. Verify returned DNs carry the right suffix without double-appending the base.
6. Test querying PARTNER using the STAFF service account → runs only if policy/credentials intentionally permit it; never assume shared permissions by default.
7. Test wrong bind password, unavailable server, invalid TLS cert, time limit, and size limit per source.
8. Verify logs contain only `directory=staff/partner` and error codes, without leaking passwords/PII.

### 14.3. Repository Wiring Test

With configured repositories:

```java
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MultiDirectoryRepositoryTest {

    @Autowired
    StaffPersonRepository staffRepository;

    @Autowired
    PartnerContactRepository partnerRepository;

    // In a real test, seed two independent LDAP directories.
    // Assert: staffRepository sees only STAFF;
    //         partnerRepository sees only PARTNER;
    //         uid=shared returns two distinct entities by source.
}
```

This snippet is a **test skeleton**, not a complete test: add the repository classes, entity models, test servers, seed data, and assertions. Do not rely solely on full mocks to prove LDAP wiring. To verify end-to-end, run integration tests launching two independent LDAP servers (e.g., via Testcontainers or appropriate embedded LDAP instances), seed them, and shut them down afterward.

### 14.4. Negative Tests for Write Operations

Using a test account with restricted write permissions:

- Write an entry to STAFF and verify PARTNER **is unchanged**.
- Attempt to write STAFF data through the PARTNER template → must be blocked by policy/schema/base/ACL or caught immediately by tests.
- Modify `uid=shared` in STAFF and verify the PARTNER entry with the same UID is unaffected.
- Stop the PARTNER LDAP server mid-workflow; verify the service does not report full transaction success.
- Test rename/move flows and DN reference updates; never assume the two directories sync automatically.

**Never seed or delete real production data during tests.** Use isolated naming contexts, synthetic data, and least-privilege principals.

## 15. Step-by-Step Practice Exercises

### Exercise 1. Split Two Connection Sources

Starting from an application using `spring.ldap.*`, create four beans:

```text
staffContextSource   -> staffLdapTemplate
partnerContextSource -> partnerLdapTemplate
```

**Question:** Why are two `ContextSource` beans needed rather than two `LdapTemplate` beans sharing one context?

*Hint:* URLs, base DNs, bind credentials, and policies differ at the **context source** level. Two templates sharing one context still point to the same logical directory.

### Exercise 2. Pin Repositories to Sources

Create two repository packages and configure:

```java
@EnableLdapRepositories(
    basePackages = "com.acme.directory.staff.repository",
    ldapTemplateRef = "staffLdapTemplate")
```

and the matching configuration for PARTNER. **Question:** What happens if you omit `ldapTemplateRef`?

*Hint:* Spring Data LDAP looks for a template named `ldapTemplate` by default. With multiple beans, that can fail or resolve to an unintended source.

### Exercise 3. Tune Search Policies

STAFF searches by exact `uid`, while PARTNER searches `cn` by prefix. Implement:

- Correct relative search bases per source.
- Input escaping via `LdapQueryBuilder`.
- Use-case-specific `countLimit`/`timeLimit`.
- Explicit handling of whether results are guaranteed complete.

**Hint:** Both use `LdapTemplate.search`, yet filters, indexes, and selectivity may differ between directories.

### Exercise 4. Spot DN Confusion

Are `uid=shared,ou=people,dc=corp,dc=example` and `uid=shared,ou=contacts,dc=partners,dc=example` the same entry?

*Answer:* No. They have different naming contexts and live in two independent directories. Identical UIDs do not prove identical identities.

### Exercise 5. Diagnose TLS and Timeouts

One source normally responds in 50 ms, while the other times out after 5 seconds. What details should you inspect?

*Hint:* Check URL/hostname/TLS, principal, JNDI read timeout, search time limit, filter/indexes, network latency, server health, pool wait, and load. Never tweak timeouts on both sources when only one is failing.

### Exercise 6. Test Miswiring

Temporarily change PARTNER's `ldapTemplateRef` to `staffLdapTemplate` in a **test configuration**, run the integration test, and observe the `uid=shared` assertion.

*Goal:* The test must catch that the PARTNER repository is pointing at STAFF; never test only with a user whose data is identical in both sources.

### Exercise 7. Pool Boundaries

If you use a fixed service account to read STAFF while authentication uses dynamic bind DNs per employee, should both share the same `PoolingContextSource`?

*Answer:* No. Separate authentication flows and pools per Spring LDAP policy; `PoolingContextSource` is not safe for principals changing per request.

### Exercise 8. Combining Data from Two Sources

An API must return a combined list, yet PARTNER is temporarily unavailable. What should it do?

*Hint:* The API contract must specify whether a **partial response** is acceptable. If not, return an appropriate error. If yes, explicitly mark which source failed and never use an incomplete list for authorization or compliance decisions.

## 16. Key Takeaways

- One logical LDAP source can use Spring Boot auto-configuration; **two independent directories require explicit configuration**.
- Create **one `LdapContextSource` per source**, bind **one `LdapTemplate` per source**, and use `@Qualifier` to prevent mis-injection.
- For Spring Data LDAP repositories, separate packages and use **`@EnableLdapRepositories(basePackages = "...", ldapTemplateRef = "...")`**. The default `ldapTemplate` name is not enough to route sources.
- **`spring.data.ldap.repositories.enabled=false`** can disable Spring Boot's repository auto-scan when you declare explicit repository configs; check your framework version.
- `ContextSource.setBase(...)` defines the root DN; Spring LDAP operations normally take **DNs relative** to that base to avoid appending the suffix twice.
- A URL list for **replicas of the same directory** is not a router across directories with different schemas or credentials.
- Connections require **LDAPS/StartTLS, trust validation, separate credentials, least-privilege ACLs, and sensible timeouts**. Connection pools must not be shared with dynamic per-request principals unless safely designed.
- Search limits, server caps, and paging are separate mechanisms; never use truncated data for workflows requiring complete results.
- Two directories **do not share transactions and do not sync DNs or identities automatically**. Design reconciliation, source-tagged logging, and negative cross-source tests.

**Official Reference Documentation:**

- [Spring Boot — LDAP configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): starter, `spring.ldap.*`, and auto-configuration.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `@EnableLdapRepositories` and template association.
- [Spring Data LDAP API — EnableLdapRepositories](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html): `basePackages` and `ldapTemplateRef`.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): ContextSource, LdapTemplate, authentication, and custom JNDI env.
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setBase`, `setUrls`, `setBaseEnvironmentProperties`, `setReferral`, and pooling flag.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): query defaults, count/time limits, and ignore exceptions.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource`, validation, and limitations with dynamic authentication.
- [Spring LDAP API — DefaultTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/DefaultTlsDirContextAuthenticationStrategy.html): StartTLS before simple bind.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`.
- [Spring Data LDAP — Repository support](https://docs.spring.io/spring-data/ldap/reference/ldap/repositories.html): repository capabilities and limitations.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations and results.
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514), [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515): DN/filter syntax and escaping.
