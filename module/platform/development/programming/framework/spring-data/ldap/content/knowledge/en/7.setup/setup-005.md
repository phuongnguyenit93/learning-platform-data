# Configuring spring.ldap in application.yml

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of the `spring.ldap` property group in a **Spring Boot** application using Spring LDAP and Spring Data LDAP.
2. Configure **server URLs**, **base DN**, **bind DN**, password, and basic JNDI options in `application.yml`.
3. Understand how Spring Boot creates or configures `ContextSource` / `LdapTemplate`, distinguishing connection configuration from repository and Object-Directory Mapping (ODM) configuration.
4. Use **environment variables**, profiles, and secret managers to separate environment details from source code, while applying LDAPS/StartTLS according to security policy.
5. Recognize common mistakes involving relative DNs, attributes, search permissions, TLS, timeouts, and multiple LDAP beans.
6. Verify an LDAP configuration through connection and query tests against a controlled directory.

This lesson belongs to the **Setup** chapter of the `SPRING_DATA_LDAP` module: accessing directories via repositories and mapping hierarchical LDAP entries to Java objects. Beyond configuration, the module also covers **DNs, objectClasses, schemas, repositories/LdapTemplate, CRUD, safe LDAP filters, security, and directory testing**.

## 1. What Problem Does `spring.ldap` Solve?

Spring Data LDAP enables Java applications to access LDAP entries via repositories and ODM. However, before running `findBy...` or `LdapTemplate.search(...)`, the application needs a **connection source** that knows:

- Where is the LDAP server located, and on which port does it serve LDAP/LDAPS?
- What directory tree root (base DN) does the application operate under?
- Which identity (bind DN) and password does the application use to search/read entries?
- What timeouts or special environment properties apply to the Java LDAP provider?
- Is the connection encrypted and **verifying certificates** properly?

Spring Boot supports declaring most connection parameters via externalized configuration in `application.yml`. These properties bind to Boot's configuration class, which then sets up Spring LDAP components when the appropriate dependencies and auto-configuration conditions are met.

```mermaid
flowchart TD
    A["application.yml / environment variables"] --> B["Spring Boot LDAP configuration"]
    B --> C["ContextSource / LdapContextSource"]
    C --> D["JNDI DirContext"]
    D --> E["LDAP directory server"]
    F["LdapTemplate"] --> C
    G["Spring Data LDAP Repository"] --> H["Spring LDAP / ODM"]
    H --> C
    I["Application Service"] --> F
    I --> G
```

**Distinguishing the two roles:**

- **`spring.ldap.*`** configures **how to connect and authenticate to the directory by default**.
- **Entities/repositories/`LdapTemplate`** determine **which entries to search, how attributes map, and how data is processed**.

A syntactically valid `application.yml` file **does not create** LDAP schemas, OUs, users, or groups; those objects must already exist (or be seeded) in the directory.

## 2. Minimal Configuration in application.yml

Suppose an application wants to read users under `ou=people,dc=example,dc=org` over LDAPS:

```yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

With this configuration:

| Property | Example | Meaning |
| --- | --- | --- |
| `spring.ldap.urls` | `ldaps://ldap.example.org:636` | One or more directory server URLs |
| `spring.ldap.base` | `dc=example,dc=org` | Base DN used by the application as its operational root |
| `spring.ldap.username` | `uid=ldap-reader,ou=service,dc=example,dc=org` | **Bind principal** of the service account |
| `spring.ldap.password` | `${LDAP_BIND_PASSWORD}` | Bind password supplied from external configuration |

**Important notes:**

1. `spring.ldap.urls` is a list; a YAML list fits when there are multiple endpoints. A single URL can also be written as a scalar value. Multiple URLs **do not mean** Spring automatically provides load balancing or high availability in the exact way you expect; actual failover behavior depends on the LDAP provider and deployment design.
2. `spring.ldap.base` is a directory tree DN, **not an LDAP filter** and not a file path.
3. `spring.ldap.username` here is the **technical account used for binding**, usually a full DN; it is **not** a `username` field on an entity and not the end user currently logging into the application.
4. `spring.ldap.password` must come from a secret store. The example contains no real password and intentionally omits a **default value** so the application does not start with invalid credentials.
5. `ldaps://` encrypts from connection setup onward, yet still requires configuring a truststore and verifying hostnames/certificates.

### 2.1. Base DN and Search Paths

Suppose the data tree is:

```text
dc=example,dc=org                  <- spring.ldap.base
├── ou=people
│   ├── uid=an.nguyen
│   └── uid=lan.tran
├── ou=groups
│   └── cn=engineering
└── ou=service
    └── uid=ldap-reader
```

Full DN of a user:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

When `ContextSource` already has base `dc=example,dc=org`, many Spring LDAP APIs take DNs or search bases **relative to that base**:

```text
ou=people
uid=an.nguyen,ou=people
```

**Common mistake:** Passing a full DN into an API that appends the base, causing `dc=example,dc=org` to be duplicated in the path. When working with `@Entry(base=...)`, `LdapTemplate.lookup(...)`, or `LdapQueryBuilder.base(...)`, check each API's contract regarding **relative DNs**.

If a directory contains multiple naming contexts such as `dc=example,dc=org` and `dc=partners,dc=org`, do not expect a single fixed base DN to span both. Design your sources/configuration and search scopes accordingly.

## 3. Core Properties and What Lives Outside spring.ldap

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

These are the **standard LDAP connection properties** in Spring Boot. Placing them in `application.yml` avoids having to write a `@Configuration` class for each value manually.

However, several concerns belong to **other layers**:

| Requirement | Where Configured / Responsible |
| --- | --- |
| URL, base DN, bind principal, and password | `spring.ldap.*` |
| JNDI connect/read timeouts | `spring.ldap.base-environment` or equivalent provider configuration |
| Which repositories are scanned and turned into beans | Spring Data LDAP repository configuration, depending on integration style |
| Mapping `uid`/`cn`/`sn` to Java fields | ODM `@Entry`, `@Attribute`, `@Id` |
| Query conditions on `uid` | Derived queries, `@Query`, or `LdapQueryBuilder` |
| Ensuring the bind password is encrypted | Properly configured LDAPS or StartTLS + truststore |
| Whether the user has read/edit/delete permissions on entries | LDAP server ACLs and bind identity |
| LDAP schema and `objectClass` | Directory server/schema |
| Search limits and paging controls | `LdapTemplate`, SearchControls, LDAP server capabilities |
| User login to the application | Spring Security LDAP, not `spring.ldap.username` alone |

Do not confuse connection properties with a complete security solution. **Logging in with Spring Security LDAP** may use a service account to look up a DN and then bind with the user's DN/password; that flow does not happen automatically just because `spring.ldap.username` is set.

## 4. Declaring Connect and Read Timeouts via base-environment

In many applications running on the JDK LDAP provider, you can pass JNDI environment properties to the connection source. Two common keys are:

- `com.sun.jndi.ldap.connect.timeout`: limits connection establishment wait time.
- `com.sun.jndi.ldap.read.timeout`: limits client-side wait time for an LDAP response.

Example:

```yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"

    base-environment:
      "com.sun.jndi.ldap.connect.timeout": "3000"
      "com.sun.jndi.ldap.read.timeout": "5000"
```

The two values above represent **milliseconds** in the corresponding JNDI LDAP provider: 3,000 ms and 5,000 ms. `base-environment` is used by Spring Boot to supply JNDI environment keys; verify actual binding behavior against your Boot version and provider.

### 4.1. Do Not Confuse Different Timeout Types

| Type | Typical Start/End | What It Does Not Cover |
| --- | --- | --- |
| Connect timeout | Waiting to establish the LDAP connection | Does not replace read timeout |
| Read timeout | Waiting for response data from the server | Does not necessarily bound the entire business operation |
| LDAP search time limit | Limits search duration via request/server policy | Not the same concept as a socket timeout |
| HTTP request timeout | Bounds the entire API call | May encompass multiple LDAP calls and other logic |
| Connection pool wait timeout | Waiting to borrow a connection/context from a pool | Different from opening a new socket |

If a search takes 20 seconds, it may be due to connection/TLS/bind overhead, an unselective filter, missing indexes, too many returned entries, or a slow mapper. Simply raising the read timeout does not address the root cause in any of those cases.

**Verify values through controlled testing:** JNDI environment properties are interpreted by the provider. Implementations not backed by the JDK LDAP provider may use different properties or behavior.

## 5. Configuring LDAPS and StartTLS Properly

### 5.1. Plain LDAP vs. LDAPS

```yaml
# LDAPS example: uses TLS immediately when opening the connection.
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
```

Comparison:

| Mode | Typical URL | Protection Level |
| --- | --- | --- |
| Plain LDAP without TLS upgrade | `ldap://ldap.example.org:389` | No transport encryption by default |
| LDAPS | `ldaps://ldap.example.org:636` | TLS channel from the start; requires certificate verification |
| StartTLS | Starts with `ldap://...` then negotiates StartTLS | Requires an explicit StartTLS flow; not enabled by the URL alone |

**Never send bind credentials over unencrypted LDAP** across an untrusted network. With LDAPS, trusting the server certificate and verifying the hostname are mandatory parts of a secure configuration.

### 5.2. The Truststore Belongs to the JVM, Not Just spring.ldap

In many Java deployments, the LDAP server's CA certificate is configured through the **JVM truststore**. Conceptual JVM options example:

```text
-Djavax.net.ssl.trustStore=/etc/security/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

If the truststore is password-protected, that password must also come from secret management. Never place passwords in source code, command history, logs, or publicly shared deployment guides.

Never use a custom trust manager that accepts all certificates or disable hostname verification to work around connection errors in production. Verify the proper CA, certificate chain, SAN/hostname, validity period, and TLS versions supported by both sides.

### 5.3. StartTLS Is Not Enabled Automatically by ldap://

`spring.ldap.urls: ldap://...` **does not mean** the client is using StartTLS. StartTLS requires sending an LDAP extended operation to negotiate a TLS channel using a supported flow and library; deployment may require dedicated `ContextSource`/provider configuration.

If your organization mandates StartTLS, verify it with integration tests and server logs/telemetry. Do not assume a single URL property satisfies the entire requirement.

## 6. Using Environment Variables, Profiles, and Secrets Safely

### 6.1. Never Put Real Passwords in the Repository

Do not write:

```yaml
# DO NOT DO THIS: anti-pattern example only.
spring:
  ldap:
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "my-real-password"
```

Instead write:

```yaml
spring:
  ldap:
    urls: "${LDAP_URL:ldaps://ldap.example.org:636}"
    base: "${LDAP_BASE_DN:dc=example,dc=org}"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

At deployment time, supply `LDAP_BIND_DN` and `LDAP_BIND_PASSWORD` through an access-controlled configuration/secret system. The default values in the example are solely **illustrative endpoints and base DNs**, with no default password. For production, many teams require explicit URLs and base DNs to prevent accidentally connecting to the wrong environment.

Spring Boot also supports **externalized configuration**; for example, environment variables `SPRING_LDAP_URLS`, `SPRING_LDAP_BASE`, `SPRING_LDAP_USERNAME`, and `SPRING_LDAP_PASSWORD` can override the corresponding properties according to Boot's binding and property source precedence rules. Do not rely on fallback configurations without verifying the effective resolved values.

### 6.2. Separating Development and Production Environments

Suppose `application.yml` holds common settings while local development uses a test directory:

```yaml
# application-dev.yml
spring:
  ldap:
    urls: "ldap://127.0.0.1:1389"
    base: "dc=example,dc=test"
    username: "cn=admin,dc=example,dc=test"
    password: "${DEV_LDAP_BIND_PASSWORD}"
```

**This is strictly an isolated local environment example**, not a recommendation to use unencrypted LDAP in real environments. If the local directory supports TLS, prefer LDAPS or StartTLS with a valid test certificate.

Activating a profile in the runtime environment, such as `SPRING_PROFILES_ACTIVE=dev`, causes Spring Boot to apply that profile's configuration according to externalized configuration rules. Never enable the `dev` profile in production, and never point an application at a real directory using test credentials.

### 6.3. Do Not Expose Secrets When Inspecting Configuration

When inspecting effective configuration:

- Log only the **host, scheme, allowed base DN**, and connection status; never log the bind password.
- Check which configuration sources are active: files, profiles, environment variables, or secret store.
- If enabling Actuator `env`/`configprops`, restrict access and keep sensitive value masking active. Never expose config endpoints publicly just to debug.
- Do not put personal full DNs, emails, or passwords into metric tags, as this risks data exposure and high cardinality.

## 7. What Does Spring Boot Auto-Configure?

When the application has the appropriate dependencies, **Spring Boot LDAP auto-configuration** can create and configure `LdapContextSource` (or `ContextSource`) and `LdapTemplate` from `spring.ldap.*`.

Example of a service using an injected `LdapTemplate`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonSearchService {

    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String loginId) {
        return ldapTemplate.search(
            query()
                .base("ou=people")
                .attributes("cn")
                .where("uid").is(loginId),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

In this example:

- `query().base("ou=people")` specifies the search branch relative to `spring.ldap.base`.
- `where("uid").is(loginId)` builds a filter on an **LDAP attribute** with built-in value escaping; do not concatenate raw input into `"(uid=" + loginId + ")"`.
- `AttributesMapper` reads the `cn` attribute. The example assumes the entry has `cn` and the bind account is permitted to read it.
- `LdapTemplate` manages context lifecycles during search execution; the service does not need to open or close `DirContext` manually.

**Limitation:** Auto-configuration depends on the version and existing beans in the Spring context. If you define your own `ContextSource` or `LdapTemplate`, Boot may back off creating the default bean or wiring conditions may change. When debugging, inspect the actual injected bean rather than assuming every call uses the `spring.ldap.urls` you read.

### 7.1. Spring Data LDAP Repositories Require Additional Entity Setup

When using Spring Data LDAP, an entity can be mapped as follows:

```java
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
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getLoginId() { return loginId; }
    public String getCommonName() { return commonName; }
}
```

A minimal repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

Because `@Attribute(name = "uid")` maps `loginId` to `uid`, the derived query is named **`findByLoginId`**, not `findByUid` (unless the entity has a Java property named `uid`).

For Spring Data to create repository beans, you need the Spring Data LDAP dependency and proper **repository scanning** configuration. Depending on the Spring Boot version and package placement, auto-configuration may handle repository scanning; if it must be enabled explicitly, you can use:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(basePackageClasses = PersonRepository.class)
public class LdapRepositoryConfig {
}
```

Add `@EnableLdapRepositories` **only when needed** and verify that duplicate repository beans are not registered by another active auto-configuration mechanism. This lesson does not assume every Boot version enables Spring Data LDAP repositories solely from the four connection properties.

### 7.2. Do Not Confuse @Id Name with spring.ldap.base

- `spring.ldap.base`: overall client root.
- `@Entry(base = "ou=people")`: entry branch for the `PersonEntry` model.
- `@Id Name dn`: DN of **a specific entry**.
- `@Attribute(name = "uid")`: data attribute name used for searching or mapping.

These concepts are related but not interchangeable. Changing `spring.ldap.base` can cause relative paths to point to different entries or find nothing, even when repository code has not changed.

### 7.3. Should You Create LdapContextSource Manually?

If you have specialized needs not met by auto-configuration, you can define the beans manually:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class CustomLdapConfig {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${spring.ldap.urls}") String url,
            @Value("${spring.ldap.base}") String base,
            @Value("${spring.ldap.username}") String userDn,
            @Value("${spring.ldap.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

**This is an alternative to auto-configuration**, not something to copy into every project. The `@Value("${spring.ldap.urls}")` example above assumes **a single scalar URL**; if `urls` is a list, bind `LdapProperties` or use an appropriate API rather than forcing a list into one string. Furthermore, when creating a context source manually, you are responsible for ensuring all extra settings (timeouts, TLS options, pooling, credentials) are applied consistently.

If you only need standard URL/base/credentials, start with `spring.ldap.*` and avoid unnecessary manual beans.

## 8. Configuring Multiple URLs and Failover Risks

An example with two endpoints:

```yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap-primary.example.org:636"
      - "ldaps://ldap-secondary.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

In practice, verify:

1. Do both servers share the same schema, naming context, and required user dataset?
2. Do the bind account and password work on both endpoints?
3. Are the TLS certificates of both endpoints properly verified by the client?
4. Does replication introduce lag or differing read visibility?
5. How does the provider select servers on disconnect, timeout, or stale pooled contexts?

Simply listing two URLs does not guarantee instant failover or strong consistency. Those depend on the JNDI LDAP provider, directory topology, DNS/load balancers, and connection management.

## 9. Verifying Configuration Against a Test Directory

A configuration successfully parsed by Boot does not prove that connecting, binding, filtering, and mapping actually work. You must test against a dedicated LDAP server (container/embedded/test instance) with synthetic data, explicit permissions, and, if using LDAPS, verified certificates.

### 9.1. Illustrative LDIF Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

The fixture only describes entry structure; the test server must also be seeded with the bind account, mock password, and appropriate ACLs. Never use a production directory or real user data in test suites.

### 9.2. Verifying Bind and Search with Standalone Tools

Example `ldapsearch` with LDAPS and interactive password prompt:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=an.nguyen)" dn uid cn sn objectClass
```

If the standalone tool fails to connect, check the endpoint, CA/hostname, firewall, bind account, and LDAP server first. If `ldapsearch` returns the expected entry while Spring does not, compare `spring.ldap.base`, the actual `ContextSource` bean, `@Entry(base=...)`, search scope, filter, and credentials.

**Never log passwords** and avoid passing passwords in command arguments or shell history. `-W` prompts for the password interactively.

### 9.3. Integration Testing in Spring Boot

An integration test can verify that the service finds the seeded entry:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonSearchIntegrationTest {

    @Autowired
    PersonSearchService service;

    @Test
    void findsSeededPersonInTestDirectory() {
        List<String> names = service.findCommonNames("an.nguyen");
        assertEquals(List.of("An Nguyen"), names);
    }
}
```

This test is only reliable when the application context runs with **configuration dedicated to the test directory** and the sample entry exists. Never point `@SpringBootTest` at production LDAP just to test connectivity. You can use a `test` profile, an LDAP test server started in CI, and controlled LDIF loading.

Also test these scenarios:

- Wrong bind password → connection/authentication failure is classified properly.
- Wrong base DN or missing `ou=people` → semantically accurate error or result, never conflating an error with "user not found."
- Filter input containing `*`, `(`, `)`, and `\` → query builder escapes properly.
- Server denies reading `cn` → mapping is handled according to application policy.
- Untrusted LDAPS certificate → connection is securely rejected without bypassing TLS.
- Read-only account → finds entries, yet write operations are rejected by the LDAP server.
- Configured timeouts → application does not hang indefinitely when the server/network stops responding.

### 9.4. Measuring and Monitoring at the Right Boundaries

When the application is slow, measure or compare separately:

| Metric | Interpretation Hint |
| --- | --- |
| `context_acquire` | Acquiring a context; may include pool wait, connect/TLS, and bind |
| `ldap_search_e2e` | End-to-end client-side `LdapTemplate.search` operation |
| `ldap_authentication_e2e` | User authentication flow, potentially DN lookup followed by bind |
| `ldap_errors` by category | Network, TLS, credentials, ACL, timeout, or mapping |
| `request_count` and p95/p99 | Tail latency distribution under changing load |

Do not infer from a `getReadOnlyContext()` timer that it always isolates the TCP handshake, and do not assume from `LdapTemplate.search(...)` that all elapsed time occurred on the server. Pooling or the JNDI provider can shift where network I/O actually happens.

## 10. Common Configuration Troubleshooting Table

| Symptom | Possible Cause | How to Resolve |
| --- | --- | --- |
| Failed to connect to server | Wrong `urls`, port, DNS, firewall, or endpoint | Check address, port, network, and server logs |
| LDAPS handshake error | Truststore, CA, expired certificate, hostname/SAN mismatch | Verify proper certificate; never disable verification |
| `AuthenticationException` on bind | Wrong DN/password, or restricted account | Check bind account and directory policies |
| Search empty despite successful bind | Wrong `base`/`@Entry(base)`, filter, ACL, or data | Cross-check DIT, search base, attributes, and permissions |
| `NameNotFoundException` | OU/base DN does not exist or wrong relative DN | Check full DN and base composition |
| Repository `findByUid` fails bean creation | Entity only defines Java property `loginId` | Use `findByLoginId`, mapped via `@Attribute(name = "uid")` |
| `LdapTemplate` bean not created | Missing dependency/auto-config not applied, or custom bean wiring | Check classpath, auto-config conditions, and `@Bean` definitions |
| Connects fine, but write fails | Bind account lacks write ACL or violates schema | Check permissions and `objectClass` |
| Requests hang for a long time | Missing timeouts, slow server, or exhausted pool | Set timeouts, measure by phase, check indexes and pool |
| Config file looks right, but app hits different endpoint | Active profile, environment override, or multiple `ContextSource` beans | Inspect effective configuration and actual beans |
| Password environment variable is empty | Secret not mounted/propagated properly | Fail startup safely and verify secret deployment |
| Two servers return different results | Replication lag, different schemas/ACLs, or different base DNs | Verify data and topology; do not assume instant consistency |

### 10.1. Pre-Production Checklist

- [ ] URL, port, and base DN match the environment and are controlled via config.
- [ ] Bind account has least-privilege permissions, with password supplied by a secret manager.
- [ ] LDAP channel uses LDAPS or StartTLS per policy; certificates and hostnames are verified.
- [ ] Connect/read timeouts and failure behavior are tested against the actual provider.
- [ ] `ContextSource`/`LdapTemplate` beans and repositories point to the right connection source.
- [ ] `@Entry`, `@Id`, and `@Attribute` match the schema/OU and relative DNs.
- [ ] Filter inputs are safely escaped; search bases/scopes are bounded.
- [ ] Tested on an isolated mock directory; never test writes/deletes against production.
- [ ] Logs/metrics do not leak passwords, sensitive full DNs, or personal data.

## 11. Practice Exercises

Suppose the application uses:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.lab.example.org:636"
    base: "dc=lab,dc=example,dc=org"
    username: "uid=reader,ou=service,dc=lab,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

An entry has the DN:

```text
uid=lan.tran,ou=people,dc=lab,dc=example,dc=org
```

**Question A.** When calling `LdapTemplate.search(...)` with the base configured above, what does `base("ou=people")` mean?

**Question B.** Is `spring.ldap.username` the end user logging into the application or the default bind account?

**Question C.** Does simply changing `urls` from `ldap://...:389` to `ldaps://...:636` guarantee that the client trusts the certificate?

**Question D.** After adding `spring.ldap.base-environment` with a read timeout, why do you still need to evaluate search time limits and business timeouts?

**Question E.** An entity has `@Attribute(name = "uid") private String loginId;`. Should the repository method be named `findByUid` or `findByLoginId`?

**Question F.** When Boot auto-configuration already provides an `LdapTemplate` bean, should you always create manual `LdapContextSource`/`LdapTemplate` beans anyway?

### Suggested Answers

- **A:** `ou=people` is a search base **relative to `dc=lab,dc=example,dc=org`**, so it searches under `ou=people,dc=lab,dc=example,dc=org`.
- **B:** It is the application's **default bind principal**. Authenticating an end user's password is a separate workflow, typically handled by Spring Security LDAP.
- **C:** No. You need an appropriate truststore/CA and certificate/hostname verification, and the server must support LDAPS.
- **D:** The JNDI read timeout only bounds part of the network wait time. Server-side search limits and total request duration belong to other layers.
- **E:** `findByLoginId`, because derived queries are generated from the **Java property name**; the annotation maps it to the LDAP `uid` attribute.
- **F:** No. Only declare manual beans when an intentional override is required, and check auto-configuration/wiring conditions to avoid targeting the wrong source.

## 12. Key Takeaways

**`spring.ldap` in `application.yml`** is where a Spring Boot application declares its LDAP connection settings: **URLs, base DN, bind DN, password**, and optional JNDI properties. It serves as the foundation for `LdapContextSource`/`ContextSource` to supply contexts to `LdapTemplate` and Spring Data LDAP repositories.

Configuration is only truly correct when all three layers align: **the application receives the right properties**, **the client connects and binds securely**, and **repositories query and map the directory's entries accurately**. Keep secrets in a secret manager, verify TLS, enforce least privilege, avoid duplicating base DNs, and test against a controlled directory before deploying.

## References

1. [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap) — LDAP configuration and Spring Data LDAP integration.
2. [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, `spring.ldap.password`, and related properties.
3. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — `application.yml`, profiles, environment variables, and property precedence.
4. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `ContextSource`, `LdapTemplate`, security, and queries.
5. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and ODM.
6. [Oracle JNDI LDAP Service Provider — Connection and Read Timeouts](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/config.html) — JNDI provider properties.
7. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) and [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html).
