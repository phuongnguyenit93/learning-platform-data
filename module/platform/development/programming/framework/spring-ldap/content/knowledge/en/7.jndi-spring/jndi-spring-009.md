# Separating Directory Configuration from Business Logic in Spring LDAP

An application using LDAP typically needs to connect to a directory server, authenticate a service account, pick a base DN, search entries by filter, and convert data into Java objects. If all of that lives inside a business class, every change to the LDAP server, OU structure, bind credentials, or TLS mechanism risks forcing business-logic edits and retesting the entire feature.

In the **JNDI and Spring** chapter of the **Spring LDAP** module, the goal is to establish a clean boundary: **directory configuration lives in the infrastructure layer, LDAP operations live in an adapter, and business logic depends only on an interface describing the data it needs**. Spring LDAP provides `ContextSource`, `LdapTemplate`, `LdapClient`, and Object-Directory Mapping (ODM) to enforce this boundary on top of JNDI.

After this lesson, you will be able to:

- Distinguish the responsibilities of JNDI, `ContextSource`, `LdapTemplate`, and business services.
- Externalize LDAP addresses, bind DN, password, base DN, and data branches outside code.
- Design an `EmployeeDirectory` interface so business logic does not depend directly on LDAP.
- Write an adapter using `LdapTemplate`, query/filter builders, and data mapping.
- Unit-test services with fakes/mocks without needing an LDAP server, while integration-testing the adapter separately against a test directory.
- Handle environment changes, TLS, bind permissions, connection errors, and DN structures without cluttering business logic.

## 1. Why Separate Directory Configuration?

Suppose an employee profile display feature has a simple requirement: "Look up an account by `uid` and return the display name along with email addresses." In practice, the query also depends on:

| Infrastructure Detail | Example | Change Frequency / Source |
| --- | --- | --- |
| LDAP endpoint | `ldaps://ldap.example.org:636` | Per environment, server migration, or failover |
| Bind DN | `cn=app-reader,ou=service,dc=example,dc=org` | Per service account |
| Bind credential | Password or secret of the service account | Secret rotation, deployment |
| ContextSource base | `dc=example,dc=org` | Per directory structure |
| User search branch | `ou=people` | Per OU organization |
| Connection/TLS | LDAPS or StartTLS, truststore, timeouts | Per operational policy |
| Access permissions | Read access limited to `uid`, `cn`, `displayName`, `mail` | ACLs on the LDAP server |

None of these are **business rules** for "reading an employee profile". Scattering them inside service classes causes several issues:

1. Switching environments requires recompiling or editing code instead of updating configuration.
2. Different classes use different base DNs, leading to missing results or queries against the wrong branch.
3. Passwords and internal URLs easily leak into repositories, logs, or error messages.
4. Services have to open and close `DirContext`, catch `NamingException`, and escape filters, obscuring business logic.
5. Even simple unit tests must spin up an LDAP server or mock low-level infrastructure APIs.

**The goal of layering** is to move these concerns to components with the right responsibility while keeping business requirements clear and expressive, such as `findByUid(uid)`.

## 2. Dividing Roles: JNDI, Spring LDAP, and Business Logic

**JNDI (Java Naming and Directory Interface)** is Java's API for naming and directory services. For LDAP, it supplies classes such as `DirContext`, `SearchControls`, `Attributes`, and `NamingException`. Using JNDI directly forces the application to manage connections/contexts, environment parameters, and low-level query mechanics.

**Spring LDAP** builds higher-level abstractions over JNDI:

| Component | Primary Responsibility | Where Should It Live? |
| --- | --- | --- |
| `ContextSource` / `LdapContextSource` | Configures and creates LDAP contexts; manages base, endpoint, bind, and JNDI environment | Infrastructure configuration |
| `LdapTemplate` | Executes lookup/search/bind/modify; manages context lifecycles and translates errors to Spring LDAP exceptions | LDAP adapter/repository |
| `LdapClient` | Client API in supported Spring LDAP versions for expressing directory operations | LDAP adapter |
| ODM | Maps entries and attributes to Java objects | LDAP adapter / infrastructure model |
| `EmployeeDirectory` | Business contract specifying what data needs to be read | Application interface |
| `EmployeeService` | Business rules operating on employee profiles | Service layer |

One way to organize dependencies:

```mermaid
flowchart TD
    A["API / Job / UI"] --> B["EmployeeService"]
    B --> C["EmployeeDirectory (interface)"]
    D["SpringLdapEmployeeDirectory (adapter)"] -. implements .-> C
    D --> E["LdapTemplate / LdapClient"]
    E --> F["ContextSource"]
    F --> G["JNDI / LDAP server"]
    H["Properties / Environment / Secrets"] --> F
    H --> D
```

**Dependency direction:** the service knows `EmployeeDirectory`; the adapter implements that interface and knows Spring LDAP. Thus the service knows nothing about full DNs, ports, passwords, filters, or `DirContext`.

This does not mean hiding infrastructure errors completely: the application still needs to know when a query fails because the server is unavailable. However, **error translation and handling policies** can be placed at a clean boundary rather than interleaved into every business rule.

## 3. Configuring LDAP with Spring Boot

The example below assumes Spring Boot supports Spring LDAP auto-configuration and the application uses a compatible Spring LDAP version. You need the dependencies providing Spring LDAP and its corresponding auto-configuration (such as the Spring Boot LDAP data starter). For plain Spring Framework without Boot, you can define `LdapContextSource` and `LdapTemplate` via Java configuration.

`application.yml` file:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}

directory:
  people-base: ${LDAP_PEOPLE_BASE:ou=people}
```

Meaning:

- `spring.ldap.urls` is the LDAP server endpoint. The example uses LDAPS; real endpoints are supplied by infrastructure.
- `spring.ldap.base` is the **base context** for LDAP operations in the application.
- `spring.ldap.username` is typically the **full bind DN** used to authenticate the service account; it differs from relative DNs passed to `LdapTemplate.search`.
- `spring.ldap.password` comes from an environment variable or secret store supplied by the deployment environment.
- `directory.people-base` is an **application-specific** setting representing the user branch **relative** to the base context. This is not a standard Spring LDAP property; we bind it into our own class.

With the example above, the effective path queried by the adapter is:

```text
ContextSource base: dc=example,dc=org
Search base:        ou=people
Search base DN:     ou=people,dc=example,dc=org
```

If users move to `ou=staff,dc=example,dc=org` in another environment, the application can update `LDAP_PEOPLE_BASE=ou=staff` in that environment. However, if entry structure, schema, or query needs change, adapter code and integration tests may still require updates. **Separating configuration does not eliminate all code changes.**

> The `example.org` values are for illustration only. Production systems must configure trusted certificates and verify server identity for TLS. Never accept all certificates or fall back to unencrypted LDAP to work around connection errors.

## 4. Organizing Code So Business Logic Stays Independent of LDAP

The Java 17 and Spring Boot 3+ implementation below separates concerns into distinct files/classes to illustrate layer boundaries. It assumes the server holds user entries with `uid`, `displayName`, and `mail`, and the bind account has read permissions.

### 4.1. Defining Data Models and Business Contracts

First is the profile record used by the application:

```java
// DirectoryEmployee.java
package com.example.directory;

import java.util.List;

public record DirectoryEmployee(
    String uid,
    String displayName,
    List<String> emails
) {}
```

Next, define an interface describing the required operation:

```java
// EmployeeDirectory.java
package com.example.directory;

import java.util.Optional;

public interface EmployeeDirectory {
    Optional<DirectoryEmployee> findByUid(String uid);
}
```

This contract contains **no** `LdapTemplate`, `SearchControls`, `LdapName`, or `NamingException`. It expresses what the business needs: finding a profile by login ID. `Optional.empty()` represents "not found"; connectivity or permission failures **must not silently turn into not found**.

### 4.2. Binding Directory Branch Configuration to a Dedicated Class

Keep `directory.people-base` in the integration layer:

```java
// DirectorySettings.java
package com.example.directory;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "directory")
public record DirectorySettings(String peopleBase) {}
```

Register the configuration properties class:

```java
// DirectoryConfiguration.java
package com.example.directory;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(DirectorySettings.class)
public class DirectoryConfiguration {}
```

Spring Boot binds `directory.people-base` into `DirectorySettings.peopleBase()`. Across different environments, this value can vary without touching service classes. In larger systems, add validation to reject missing/blank values or out-of-scope branches before the application accepts traffic.

### 4.3. Writing the LDAP Adapter with `LdapTemplate`

The adapter is where LDAP attributes, relative DNs, filters, and value mapping live:

```java
// SpringLdapEmployeeDirectory.java
package com.example.directory;

import java.util.Arrays;
import java.util.List;
import java.util.Optional;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class SpringLdapEmployeeDirectory implements EmployeeDirectory {
    private final LdapTemplate ldapTemplate;
    private final DirectorySettings settings;

    public SpringLdapEmployeeDirectory(
            LdapTemplate ldapTemplate,
            DirectorySettings settings) {
        this.ldapTemplate = ldapTemplate;
        this.settings = settings;
    }

    @Override
    public Optional<DirectoryEmployee> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        List<DirectoryEmployee> found = ldapTemplate.search(
            query()
                .base(settings.peopleBase())
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (ContextMapper<DirectoryEmployee>) context -> {
                DirContextOperations entry = (DirContextOperations) context;
                String[] mailValues = entry.getStringAttributes("mail");
                List<String> emails = mailValues == null
                    ? List.of()
                    : Arrays.asList(mailValues);

                return new DirectoryEmployee(
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("displayName"),
                    emails
                );
            }
        );

        if (found.size() > 1) {
            throw new IllegalStateException(
                "More than one directory entry matches the uid");
        }
        return found.stream().findFirst();
    }
}
```

Each decision in the adapter is intentional:

1. `settings.peopleBase()` picks the search branch from configuration instead of hardcoding `ou=people` in services.
2. `where(...).is(...)` and `and(...).is(...)` build a filter with values escaped via the query builder API rather than concatenating external `uid` strings.
3. `getStringAttributes("mail")` preserves **all email values** when `mail` is multi-valued, without inferring a "primary email" from return order.
4. `displayName` is a distinct LDAP attribute that may be absent; the adapter preserves `null` so the business/UI layer decides fallback behavior.
5. Returns `Optional.empty()` when no entry exists; if multiple entries match the same `uid` within the search scope, it signals an error instead of silently picking the first item. DNs are unique, whereas `uid` **is not automatically guaranteed unique across an entire subtree**.

This example deliberately keeps filters and mapping inside the adapter. If an LDAP server uses a different people branch or an alternative attribute for `uid`, changes stay localized to the integration layer while the contract remains intact if data semantics do not change.

### 4.4. Business Services Call Only the Interface

The service class knows nothing about servers, bind accounts, DNs, or how filters are built:

```java
// EmployeeProfileService.java
package com.example.directory;

import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class EmployeeProfileService {
    private final EmployeeDirectory employeeDirectory;

    public EmployeeProfileService(EmployeeDirectory employeeDirectory) {
        this.employeeDirectory = employeeDirectory;
    }

    public Optional<DirectoryEmployee> getProfile(String uid) {
        return employeeDirectory.findByUid(uid);
    }

    public boolean hasContactEmail(String uid) {
        return employeeDirectory.findByUid(uid)
            .map(employee -> !employee.emails().isEmpty())
            .orElse(false);
    }
}
```

The logic here cares only about profiles and whether a contact email exists. If the system switches to a different directory backend or swaps in fake data during tests, the service continues working against the exact same `EmployeeDirectory`.

## 5. Key Distinctions: Base Context, Search Base, DN, and Bind DN

This is a very common source of bugs when separating configuration from code. These values serve distinct purposes:

| Value | Example | Meaning |
| --- | --- | --- |
| LDAP URL | `ldaps://ldap.example.org:636` | Server host and connection protocol |
| Bind DN | `cn=app-reader,ou=service,dc=example,dc=org` | Service account identity for authentication |
| ContextSource base | `dc=example,dc=org` | Relative root for client operations |
| Search base | `ou=people` | Target branch for a query, relative to ContextSource base |
| Relative entry DN | `uid=lan,ou=people` | Entry name used for lookup/bind/modify via that ContextSource |

If `ContextSource.base` is already `dc=example,dc=org`, passing the full `uid=lan,ou=people,dc=example,dc=org` to an `LdapTemplate` operation usually causes the base suffix to be applied twice and point to the wrong entry. Conversely, when the configured base is empty, operation DNs must include the full path from that context's root.

**Search base does not mean search scope.** Search base defines where to start, while scope decides whether to search only the base itself, direct children, or the entire subtree. For instance, the adapter uses the query builder with base `ou=people`; if users are organized into multiple child OUs, verify that the query's search scope actually covers those OUs. Never confuse changing `people-base` with changing search depth.

## 6. When Should `ContextSource` Be Configured in Java?

When using Spring Boot with straightforward LDAP settings, `spring.ldap.*` properties are usually sufficient for Boot to create the corresponding beans when auto-configuration is enabled. When you need fine-grained control over the JNDI environment, multiple directories, distinct authentication strategies, or custom lifecycles, define an `LdapContextSource` bean manually.

Standalone example independent of Boot auto-configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class ManualLdapConfiguration {
    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=app-reader,ou=service,dc=example,dc=org");
        source.setPassword("replace-through-external-configuration");
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

This example shows **wiring** between the two beans; **never use a literal password** in real deployments. If using Java configuration, inject values loaded from the environment or secret store into the bean, and configure TLS, truststore, and timeouts accordingly. Also avoid accidentally creating **two competing `ContextSource` or `LdapTemplate` beans** by mixing Boot auto-configuration with manual configuration.

The core takeaway is not YAML vs. Java config: **only the configuration layer creates/specifies `ContextSource`**; business services never construct `InitialDirContext` or touch JNDI `Hashtable` environments.

## 7. Separating Configuration for Clean Multi-Environment Deployment

A common design keeps default config files free of secrets and supplies per-environment values via environment variables or configuration management:

| Property | Development | Staging | Production |
| --- | --- | --- | --- |
| `LDAP_URL` | Test/embedded LDAP server | Staging server | Production endpoint |
| `LDAP_BASE` | Isolated test tree | Staging tree | Production base DN |
| `LDAP_BIND_DN` | Read-only test account | Staging account | Least-privilege production service account |
| `LDAP_BIND_PASSWORD` | Test secret | Staging secret | Secret from secret management system |
| `LDAP_PEOPLE_BASE` | Demo OU | Staging OU | Production users OU |

**Operational principles:**

- Manage configuration outside application artifacts; never commit passwords or keys into Git, error messages, or traces.
- Use LDAPS or StartTLS appropriately and verify server certificates, hostnames, and trusted CAs; avoid disabling certificate checks.
- Grant the bind account only necessary LDAP permissions; read-only accounts must not have entry-modification rights.
- Set sensible connect/read timeouts at the JNDI/LDAP client layer per library capabilities and system requirements. Two commonly used JNDI provider properties are `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` (in milliseconds), configured according to how `ContextSource` is created.
- Validate pooling policies for your exact library version and setup. Connection reuse can affect bind or TLS lifecycles; do not blindly enable a JNDI pooling option without testing against LDAPS/StartTLS and your authentication design.
- When rotating credentials, ensure the application has a mechanism to reload configuration or restart appropriately; updating a secret in infrastructure does not always refresh existing open connections automatically.

In multi-tenant LDAP systems, you can build multiple adapters backed by separately configured `ContextSource` instances. Avoid letting the business layer pick URLs or bind credentials directly from unvalidated request data.

## 8. Distinguishing Directory Errors from Business States

With `findByUid(uid)`, there are at least four scenarios:

| Scenario | Interpretation | Handling Direction |
| --- | --- | --- |
| Exactly one entry | Query succeeded | Return `Optional.of(profile)` |
| No matching entry | Search completed with no match | Return `Optional.empty()` |
| Multiple matching entries | `uid` is not unique in scope or filter is too broad | Report data/query-design error; do not pick the first item silently |
| Connection, TLS, permission, or schema error | Query did not complete as expected | Preserve infrastructure error state and handle appropriately |

Spring LDAP translates many JNDI errors into runtime exceptions in Spring's LDAP exception hierarchy. Adapters should catch **only specific errors the application can genuinely handle** (such as not-found on a lookup or specific permission checks), letting the rest flow to the application's global error-handling policy. **Never** write `catch (Exception ex) { return Optional.empty(); }`: that turns an LDAP outage into "no employee found".

Where retries live is also an architectural decision. Transient timeouts may warrant bounded retries with backoff; certificate errors, missing permissions, or schema violations are generally not fixed by retrying. When retrying, control concurrency to avoid amplifying load on an already struggling LDAP server.

For entry-update operations, distinguishing data/schema errors, permission failures, and network errors is even more critical. Never blindly replay a write command without knowing whether the server already applied it. The integration layer is responsible for managing this and surfacing clear states to business logic.

## 9. Testing Layers Independently

Splitting out the interface enables two distinct testing strategies:

### 9.1. Unit-Testing Services Without an LDAP Server

Test services using a fake implementation of `EmployeeDirectory` or a mock. Example with JUnit 5 using a simple fake:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Optional;

class EmployeeProfileServiceTest {
    @Test
    void hasContactEmailDependsOnDirectoryContract() {
        EmployeeDirectory fake = uid ->
            Optional.of(new DirectoryEmployee(
                uid, "Lan Nguyen", List.of("lan@example.org")
            ));

        EmployeeProfileService service = new EmployeeProfileService(fake);

        assertTrue(service.hasContactEmail("lan"));
    }

    @Test
    void missingEmployeeHasNoContactEmail() {
        EmployeeDirectory fake = uid -> Optional.empty();
        EmployeeProfileService service = new EmployeeProfileService(fake);

        assertFalse(service.hasContactEmail("unknown"));
    }
}
```

Both tests verify business behavior through the interface, independent of endpoints, DNs, TLS, or bind accounts.

### 9.2. Integration-Testing the Adapter Against Real or Embedded LDAP

To verify `SpringLdapEmployeeDirectory`, you need a test directory with matching schemas and data. Key test cases:

1. **Configuration:** base DN and `people-base` combine properly; queries do not duplicate suffixes.
2. **Results:** matching `uid` is found, missing `uid` returns empty, and multiple entries with the same `uid` are handled explicitly.
3. **Mapping:** optional `displayName` and multi-valued `mail` are read completely without relying on value order.
4. **Escaping:** `uid` containing `*`, `(`, `)`, or backslashes does not alter filter semantics.
5. **Paths and permissions:** a read-only bind account can query but cannot modify entries; permission failures surface properly.
6. **Connectivity:** invalid TLS/truststore settings trigger connection authentication errors; fixing certificates restores connectivity.
7. **Environment switching:** the same application build works with different test bases, URLs, and credentials via configuration changes alone.

When testing LDAP, distinguish **logic unit tests** from **adapter integration tests**. Mocking `LdapTemplate` alone does not prove filters, mapping, schemas, or DNs work against a real directory server. Embedded LDAP may differ from production in schemas, ACLs, indexes, paging, or pooling; test those risks in a representative environment whenever they affect functionality.

## 10. Common Design Mistakes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Every service creates `InitialDirContext` | Connection and bind mixed into business logic | Move directory ops into an adapter using `ContextSource` and `LdapTemplate` |
| Code contains hostnames, DNs, and passwords | Config not separated from build | Use properties, environment variables, and secret stores |
| Queries pass full DNs despite `spring.ldap.base` | Base duplicated, invalid target name | Use DNs/search bases relative to `ContextSource` |
| Business interface returns `DirContextOperations` directly | Infrastructure leaks into business API | Return application-tailored DTOs/records |
| Calling `search` with concatenated filter strings | Escaping bugs and filter injection risk | Use `LdapQueryBuilder`/filter builders |
| Always picking the first result | `uid` is not guaranteed unique across all branches | Enforce uniqueness or handle multiple results explicitly |
| All LDAP errors turned into "not found" | Masks outages/ACL/schema failures | Distinguish infrastructure errors from `Optional.empty()` |
| Service tests must start an LDAP server | Business service depends directly on LDAP library | Abstract behind an interface and test the adapter separately |
| Changing `ou=people` forces edits across many services | Hardcoded DNs scattered throughout code | Centralize paths in configuration and adapter |
| Disabling TLS verification in live environments | Fixing connection errors by lowering security | Configure trusted certificates and valid server hostnames |

## 11. Real-World Scenario: Directory Restructures Its OUs

Initially, the application uses:

```text
ContextSource base: dc=example,dc=org
People search base: ou=people
Entry: uid=lan,ou=people,dc=example,dc=org
```

Following a reorganization, employees move under a new branch:

```text
ContextSource base: dc=example,dc=org
People search base: ou=employees
Entry: uid=lan,ou=employees,dc=example,dc=org
```

If all business components simply call `employeeDirectory.findByUid("lan")`, the change is localized to `LDAP_PEOPLE_BASE` and adapter-layer tests. Services like `EmployeeProfileService` need not know the new OU.

However, if the new structure becomes:

```text
uid=lan,ou=hanoi,ou=employees,dc=example,dc=org
uid=hoa,ou=hochiminh,ou=employees,dc=example,dc=org
```

then you must verify that the **search scope** covers child OUs. If each request knows the location, the adapter can target a specific branch from an allowlist; if location is unknown, a subtree search with selective filters and limits may be needed. Changing an OU name in configuration alone may not suffice if tree depth or data models have changed.

If the organization later migrates to an entirely different data source, the `EmployeeDirectory` implementation can be swapped out. That remains straightforward only if the business interface models **data semantics** without coupling to JNDI classes.

## 12. Self-Check Practice Exercise

Given an application configured with:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.test.example.org:636
    base: dc=example,dc=org
    username: cn=test-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
directory:
  people-base: ou=people
```

Entries:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
displayName: Lan Nguyen
mail: lan@example.org
mail: lan.work@example.org
```

**Questions:**

1. In the configuration above, which value is the bind DN, which is the base context, and which is the relative search base?
2. For looking up `uid=lan`, should the service layer know `ou=people` or the bind password? Why?
3. If the LDAP service moves to a different endpoint while keeping the same schema, where should changes be made?
4. When `mail` has two values, should the adapter use `getStringAttribute("mail")` to build `List<String>`?
5. If the LDAP server drops the connection, should `Optional.empty()` be returned as if the user were not found?
6. If `uid=lan` can exist under two OUs, is taking the first result from `search` safe?
7. Does a unit test of `EmployeeProfileService` require a real LDAP server? Which test verifies DNs and schemas?

**Answers:**

1. Bind DN is `cn=test-reader,ou=service,dc=example,dc=org`; base context is `dc=example,dc=org`; relative search base is `ou=people`.
2. No. The service should only call `EmployeeDirectory`, while DNs, bind info, and queries stay in the adapter/configuration. This allows swapping infrastructure with minimal impact on business logic.
3. Update `spring.ldap.urls` or the corresponding environment variable, along with TLS certificates/trust settings if needed, then re-verify connectivity.
4. No. For multi-valued attributes, use `getStringAttributes("mail")` to retrieve all values and handle absent cases.
5. No. A dropped connection is an infrastructure error, not proof that the account does not exist.
6. No. Either enforce uniqueness within scope or handle multiple matching entries explicitly.
7. Not for the service unit test; use a fake/mock `EmployeeDirectory`. An adapter integration test against a test LDAP server verifies DNs, search filters, schemas, and mapping.

## 13. Project Adoption Checklist

Before promoting LDAP integration into live environments, verify:

| Question | Expected Condition |
| --- | --- |
| Does the service depend on `DirContext` or `LdapTemplate`? | Service knows only application interfaces/DTOs |
| Where are endpoint, bind DN, and password stored? | Externalized config outside code, secrets protected |
| Are base context and search base cleanly separated? | Consistent relative DN conventions |
| Are filters accepting dynamic input safe? | Uses query/filter builders and controlled attribute names |
| Does the bind account have exact least-privilege rights? | Follows least privilege, ACLs enforced by server |
| Are TLS and certificates configured properly? | LDAPS/StartTLS with proper server verification |
| Are "not found" and infrastructure errors separated? | Distinct handling states, never swallowing exceptions |
| Are optional and multi-valued attributes handled? | Explicit mapping, not relying on value order |
| Are both unit tests and integration tests present? | Isolated business tests, adapter tested against representative LDAP |
| Are timeouts, large results, and environment changes controlled? | Query limits/observability, config, and clear operational plan |

## 14. Key Takeaways and References

**Separating directory configuration from business logic** is an essential architectural pattern when working with Spring LDAP. `ContextSource` manages connectivity and context; `LdapTemplate` or `LdapClient` executes directory operations; adapters map entries into application-meaningful data; and services call only a business interface. Endpoints, binds, base contexts, search branches, TLS, and access permissions are governed in their proper layers.

This structure establishes clear boundaries for environment switching, testing, and troubleshooting. Whenever schemas, OU layouts, or business requirements evolve, still assess impacts on the adapter and data contract rather than assuming a single configuration variable solves every case.

Further reading:

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, `LdapClient`, and ODM.
- [Spring Boot LDAP integration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap): LDAP configuration and auto-configuration in Spring Boot.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP bind, search, scope, and results.
- [RFC 4515 — String Representation of LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
- [JNDI API — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): Java's directory API upon which Spring LDAP builds.
