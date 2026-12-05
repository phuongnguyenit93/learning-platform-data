# Integrated Practice: Configuring ContextSource with Base DN and Bind Account

## 1. Objectives and Context

A Spring Boot application needs to read employee information from an LDAP directory, but it must not access the directory using an administrator account. The development team creates a **bind account** with permission only to search and read the required attributes, configures the **base DN** for the application's data scope, and then uses **Spring LDAP** to look up entries by `uid`.

In the **Integrated Practice** chapter of the **SPRING_LDAP** module, this lab combines knowledge of DNs, schemas, LDAP filters, `LdapTemplate`, `LdapClient`, ODM, `ContextSource`, authentication, TLS, error handling, and safe testing. The direct focus is **configuring `LdapContextSource` with a base DN and a service bind account**, and then proving with real queries that the system uses the right server, the right identity, and the right search scope.

**After this lesson, learners should be able to:**

1. Explain the difference between `ContextSource.setBase(...)`, `setUserDn(...)`, and the DN of a searched entry.
2. Create a Spring-managed `LdapContextSource` bean that connects over LDAPS using a bind account without hard-coding the password.
3. Configure `LdapTemplate` on that context and write a search with a safe filter, an appropriate scope, and only the required attributes.
4. Test success/not-found cases, wrong base, wrong bind, missing ACLs, invalid TLS, and connection failures.
5. Distinguish a service bind used to read the directory from a user bind used to verify a password.
6. Submit redacted test evidence and a pre-operation checklist.

**Demonstrated technologies:** Java 17+, Spring Boot 3.x, Spring LDAP 3.x, JNDI `javax.naming`, and a test LDAP server. Specific package/method names and configuration must be checked against the actual version during integration. This article provides guidance and examples; **it does not claim that the code has been run against a live server**.

## 2. Directory Tree and Lab Parameters

Suppose the DIT (*Directory Information Tree*) of the test environment is as follows:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   │   ├── objectClass: inetOrgPerson
│   │   ├── uid: linh
│   │   ├── cn: Linh Tran
│   │   └── mail: linh@example.org
│   └── ou=engineering
│       └── uid=an
│           ├── objectClass: inetOrgPerson
│           ├── uid: an
│           └── cn: An Nguyen
├── ou=groups
│   └── cn=developers
└── ou=system
    └── cn=svc-reader
```

This is an **illustrative tree**, not complete LDAP/LDIF data. The full DN of sample entries is formed by combining the entry's RDN with its parent levels. For example:

| Concept | Sample Value | Role |
| --- | --- | --- |
| Server URL | `ldaps://directory.example.org:636` | TLS-protected LDAP endpoint |
| Context base DN | `dc=example,dc=org` | Suffix configured in `LdapContextSource` |
| Service bind DN | `cn=svc-reader,ou=system,dc=example,dc=org` | Technical identity used for searching |
| Relative search base | `ou=people` | Search area relative to the context base |
| Full search base DN | `ou=people,dc=example,dc=org` | Base received by the server for the sample query |
| Linh's DN | `uid=linh,ou=people,dc=example,dc=org` | Direct entry under `ou=people` |
| An's DN | `uid=an,ou=engineering,ou=people,dc=example,dc=org` | Entry in a nested OU |
| LDAP filter | `(&(objectClass=inetOrgPerson)(uid=linh))` | Condition matching the entry type and uid |
| Returning attributes | `uid`, `cn`, `mail` | Fields to display |

**Distinguishing the three types of DNs:**

- **Base DN**: root area for operations relative to `ContextSource`; it is **not a login account**.
- **Bind DN**: identity of the account connecting to the LDAP server; access rights are controlled by server ACLs/policies.
- **Entry DN**: unique name of an entry in the DIT; it can be found via a search or used for a direct lookup.

If a real directory uses `dc=corp,dc=example,dc=org` or a different Active Directory schema, replace all parameters accordingly. Do not assume `uid`, `inetOrgPerson`, or `ou=people` exist in every system.

### Request Architecture to Implement

```mermaid
flowchart LR
    A["Application / Test"] --> B["DirectoryPeopleService"]
    B --> C["LdapTemplate"]
    C --> D["LdapContextSource"]
    D -->|"LDAPS + bind svc-reader"| E["LDAP directory"]
    E -->|"SearchResultEntry"| C
    C -->|"AttributesMapper"| B
    B --> F["PersonSummary"]
```

`ContextSource` manages how contexts are created; `LdapTemplate` manages search/lookup operations and context lifecycle. `LdapClient` is a fluent API in supported versions, and ODM maps LDAP entries to objects. Those APIs **do not automatically create service accounts or ACLs on the server**.

## 3. Prerequisites Before Coding

You need a **lab/test** server that you are authorized to connect to; do not arbitrarily use a production directory for connection-breaking or bad-password tests.

**Inputs to request from the LDAP administrator:**

- Official FQDN, port, and TLS method of the server.
- Actual naming context/base DN.
- Service bind DN with permission to search the `ou=people` subtree and read `uid`, `cn`, and `mail`.
- Corresponding secret, delivered via a secure channel.
- One real test `uid` and one `uid` confirmed not to exist.
- Schema/matching rule details, child groups/OUs, and ACLs to test.
- Trusted CA certificate or truststore for the LDAP server.

Do not use `rootdn` or domain admin in place of a service account just for convenience; prefer **least-privilege read access** and password revocation/rotation capability.

### Verifying the Server via CLI When Permitted

On a machine with the OpenLDAP client and CA trust configured, you can run:

```bash
# -W: prompt for the password; do not pass the password in -w/command line.
ldapwhoami -x \
  -H ldaps://directory.example.org:636 \
  -D "cn=svc-reader,ou=system,dc=example,dc=org" \
  -W

# With the ldapsearch CLI, -b accepts the FULL base DN.
ldapsearch -LLL -x \
  -H ldaps://directory.example.org:636 \
  -D "cn=svc-reader,ou=system,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=linh))" \
  uid cn mail
```

The expected result when the sample data exists is an entry with `uid=linh` and the permitted fields. `invalidCredentials`, `noSuchObject`, and certificate errors must be diagnosed by root cause; do not use options that disable TLS verification.

**Note:** The OpenLDAP CLI has its own CA configuration (e.g., `LDAPTLS_CACERT`), whereas Java uses the JVM's truststore/TLS provider. A working CLI call does not by itself prove the JVM truststore is configured properly.

## 4. Creating the Spring Boot Project

You can use a Java 17+ Spring Boot project that already has dependency management configured, adding the minimal dependencies in Gradle:

```groovy
// dependencies block of build.gradle; the project needs the Spring Boot plugin
// and a compatible dependency management/BOM version.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.ldap:spring-ldap-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

There is no need to create a REST endpoint just to test the connection. If the project includes `spring-boot-starter-data-ldap` and configures `spring.ldap.*`, check existing beans to avoid creating duplicate `LdapTemplate` or `ContextSource` beans. This lab uses **manually configured** beans with the `practice.ldap` prefix.

Illustrative structure:

```text
src/main/java/org/example/ldappractice/
├── LdapPracticeApplication.java
├── DirectoryLdapConfiguration.java
└── DirectoryPeopleService.java

src/main/resources/application.yml
src/test/java/org/example/ldappractice/
└── DirectoryPeopleIntegrationTest.java
```

Startup class:

```java
package org.example.ldappractice;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LdapPracticeApplication {
    public static void main(String[] args) {
        SpringApplication.run(LdapPracticeApplication.class, args);
    }
}
```

## 5. Configuring Properties and Secrets

In `application.yml`, declare:

```yaml
practice:
  ldap:
    url: ${APP_LDAP_URL:ldaps://directory.example.org:636}
    base-dn: ${APP_LDAP_BASE_DN:dc=example,dc=org}
    bind-dn: ${APP_LDAP_BIND_DN:cn=svc-reader,ou=system,dc=example,dc=org}
    bind-password: ${APP_LDAP_BIND_PASSWORD}
    people-base: ${APP_LDAP_PEOPLE_BASE:ou=people}
```

Meaning:

- `APP_LDAP_URL`: real endpoint, using LDAPS with a hostname matching the certificate.
- `APP_LDAP_BASE_DN`: shared naming context, e.g., `dc=example,dc=org`.
- `APP_LDAP_BIND_DN`: full DN of the **service account**, not the DN of the user logging in.
- `APP_LDAP_BIND_PASSWORD`: required secret, with no default fallback in the lab.
- `APP_LDAP_PEOPLE_BASE`: OU relative to the context base for searching users.

Never put real passwords in `application.yml`, source control, logs, or screenshots. In production, prefer a secret manager and rotation mechanism. Do not use an empty password: depending on the server/JNDI, empty credentials can lead to unintended anonymous bind behavior.

**Example of distinguishing the two bases:**

```text
ContextSource.setBase("dc=example,dc=org")
LdapQueryBuilder.base("ou=people")

=> Corresponding search base:
   ou=people,dc=example,dc=org

Do not repeat the suffix in the query base:
   ou=people,dc=example,dc=org
because it risks producing a duplicated DN:
   ou=people,dc=example,dc=org,dc=example,dc=org
```

## 6. Initializing `LdapContextSource` and `LdapTemplate`

Create `DirectoryLdapConfiguration.java`:

```java
package org.example.ldappractice;

import java.util.HashMap;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryLdapConfiguration {

    @Bean
    public LdapContextSource directoryContextSource(
            @Value("${practice.ldap.url}") String url,
            @Value("${practice.ldap.base-dn}") String baseDn,
            @Value("${practice.ldap.bind-dn}") String bindDn,
            @Value("${practice.ldap.bind-password}") String bindPassword) {

        if (url == null || !url.startsWith("ldaps://")) {
            throw new IllegalArgumentException(
                "Lab requires ldaps:// with a valid certificate");
        }
        if (baseDn == null || baseDn.isBlank()
                || bindDn == null || bindDn.isBlank()
                || bindPassword == null || bindPassword.isEmpty()) {
            throw new IllegalArgumentException(
                "Non-empty base DN, bind DN, and bind password are required");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(baseDn);
        source.setUserDn(bindDn);    // Full service DN.
        source.setPassword(bindPassword);
        source.setPooled(false);    // Baseline: JNDI native pooling is not enabled yet.

        Map<String, Object> environment = new HashMap<>();
        environment.put("com.sun.jndi.ldap.connect.timeout", "3000");
        environment.put("com.sun.jndi.ldap.read.timeout", "5000");
        source.setBaseEnvironmentProperties(environment);

        // Spring calls afterPropertiesSet() during the bean lifecycle.
        return source;
    }

    @Bean
    public LdapTemplate directoryLdapTemplate(
            LdapContextSource directoryContextSource) {
        return new LdapTemplate(directoryContextSource);
    }
}
```

### 6.1. Reading the Key Lines

| Configuration | Effect | When Misconfigured |
| --- | --- | --- |
| `source.setUrl(url)` | Specifies server, protocol, and port | DNS, connection, or TLS handshake failure |
| `source.setBase(baseDn)` | Sets the suffix for relative DN operations | Queries may search the wrong subtree |
| `source.setUserDn(bindDn)` | Identifies the service account used to bind | LDAP bind rejected or wrong permissions |
| `source.setPassword(...)` | Service bind credential | `invalidCredentials`/account policy |
| `source.setPooled(false)` | Excludes native JNDI pooling from the baseline | When enabling pooling, identity and validation must be managed |
| `setBaseEnvironmentProperties` | JNDI connect/read timeouts | Lack of proper network time control |
| `new LdapTemplate(source)` | Search, read, and write API using the above source | Injecting the wrong bean may read the wrong directory |

The timeout values are **examples**; adjust them to your SLO/network latency and server configuration. `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` are JNDI provider properties, distinct from the LDAP search time limit.

**Do not call `afterPropertiesSet()` manually** inside a `@Configuration` bean: Spring manages the object's lifecycle. If you instantiate `LdapContextSource` manually outside the container, initialization steps may differ.

### 6.2. Why a Bean Is Shared Without Sharing a Single `DirContext`

`LdapTemplate` can be a singleton serving many requests. However, that **does not mean every request uses a single mutable `DirContext`**. The template executes operations and manages acquiring/closing/returning contexts. Do not store a `DirContext` obtained from `ContextSource` in a static field or pass it across threads for concurrent calls.

Pooling should be considered once connection/bind correctness is verified and benchmarks are available; never enable a pool that mixes service account identities with logged-in user identities.

## 7. Writing the User Lookup Service

Create `DirectoryPeopleService.java`:

```java
package org.example.ldappractice;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

record PersonSummary(String uid, String name, String email) {}

@Service
public class DirectoryPeopleService {
    private final LdapTemplate ldapTemplate;
    private final String peopleBase;

    public DirectoryPeopleService(
            LdapTemplate ldapTemplate,
            @Value("${practice.ldap.people-base}") String peopleBase) {
        this.ldapTemplate = ldapTemplate;
        this.peopleBase = peopleBase;
    }

    public List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base(peopleBase)
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(3)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<PersonSummary>) attrs -> new PersonSummary(
                firstString(attrs, "uid"),
                firstString(attrs, "cn"),
                firstString(attrs, "mail")
            )
        );
    }

    private static String firstString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
            ? null
            : String.valueOf(attribute.get());
    }
}
```

When `uid=linh`, Spring LDAP sends an equivalent query:

```text
Base:   ou=people,dc=example,dc=org
Scope:  SUBTREE
Filter: (&(objectClass=inetOrgPerson)(uid=linh))
Attrs:  uid, cn, mail
```

With `SUBTREE`, a user under `ou=engineering,ou=people` can also be found. If you use only `ONELEVEL` at `ou=people`, users in child OUs will not appear; that is a change in **search semantics**, not a free optimization.

### 7.1. Design Decisions in the Query

- `.where("uid").is(uid)` expresses an **equality filter** and handles LDAP filter value escaping; never concatenate unvalidated input into filter strings.
- `.attributes("uid","cn","mail")` avoids fetching `jpegPhoto`, certificates, `memberOf`, or large unused attributes.
- `.countLimit(3)` keeps results small for identity lookups, but hitting the server limit can throw an exception; **never treat a partial result as complete**.
- `.timeLimit(2000)` limits the API search processing time and does not replace connect/read timeouts.
- `firstString` checks whether an attribute exists; `null` may mean the attribute has no value or the ACL does not grant read access.
- `LdapTemplate.search` returns `List<PersonSummary>`: for a single-user lookup, the application must distinguish 0, 1, and multiple results instead of arbitrarily picking the first element.

Example of handling results after a search completes successfully:

```java
List<PersonSummary> matches = service.findByUid("linh");

if (matches.isEmpty()) {
    // No visible/matching entry within the permitted scope.
} else if (matches.size() == 1) {
    PersonSummary person = matches.get(0);
    // Continue with the authorized business logic.
} else {
    throw new IllegalStateException("UID is not unique within the search scope");
}
```

This snippet does not replace handling `sizeLimitExceeded`/`timeLimitExceeded` exceptions. Those exceptions must be treated as an **incomplete query**, not as a full list.

### 7.2. Filter Escaping vs. DN Escaping

Dangerous example:

```java
// DO NOT use: risk of LDAP injection.
String filter = "(uid=" + uid + ")";
```

If a user inputs `linh*)(objectClass=*)`, string concatenation can alter the filter structure. `LdapQueryBuilder` or `EqualsFilter` ensures values are escaped according to RFC 4515. When building a **DN/RDN** from input, use `LdapName` or `LdapNameBuilder` per RFC 4514 rules; filter escaping and DN escaping **must not be used interchangeably**.

## 8. Integration Testing Against an LDAP Test Server

A unit test with a mocked mapper cannot prove real bind, base DN, TLS, or ACL behavior. This lab requires **intentional integration tests** that only run when the test environment is enabled.

Create `DirectoryPeopleIntegrationTest.java`:

```java
package org.example.ldappractice;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(named = "RUN_LDAP_IT", matches = "true")
class DirectoryPeopleIntegrationTest {
    @Autowired
    private DirectoryPeopleService directory;

    @Test
    void findsKnownTestUser() {
        String uid = System.getenv("APP_LDAP_TEST_UID");
        assertNotNull(uid, "APP_LDAP_TEST_UID is required for the test environment");

        List<PersonSummary> rows = directory.findByUid(uid);

        assertEquals(1, rows.size(), "Expected exactly one known test user");
        assertEquals(uid, rows.get(0).uid());
        assertNotNull(rows.get(0).name());
    }

    @Test
    void specialCharactersDoNotBroadenFilter() {
        String suspicious = "linh*)(objectClass=*)";

        List<PersonSummary> rows = directory.findByUid(suspicious);

        // Usually no user has this name; if one exists, only the literal UID may be returned.
        assertTrue(rows.stream().allMatch(
            row -> suspicious.equals(row.uid())));
    }
}
```

**Run conditions:** supply appropriate `APP_LDAP_URL`, `APP_LDAP_BASE_DN`, `APP_LDAP_BIND_DN`, `APP_LDAP_BIND_PASSWORD`, `APP_LDAP_PEOPLE_BASE`, and `APP_LDAP_TEST_UID` variables; set `RUN_LDAP_IT=true`. `APP_LDAP_TEST_UID` must be a test entry approved by the administrator. Before enabling, verify the target is genuinely a test server, not production.

### Required Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | Valid URL, TLS, and service bind | Searching a test user succeeds |
| T02 | User directly under `ou=people` | `SUBTREE` search returns the exact entry |
| T03 | User in child OU `ou=engineering` | `SUBTREE` still finds it; `ONELEVEL` may miss it |
| T04 | Non-existent UID | Does not return the wrong entry; 0 results per contract |
| T05 | UID with special filter characters | Cannot alter filter structure or broaden results |
| T06 | Wrong bind password in lab | Server rejects bind; no anonymous fallback |
| T07 | Non-existent Base DN | `noSuchObject` error or clearly classified result |
| T08 | Service account cannot read `mail` | Does not elevate privileges; handles missing field by design |
| T09 | JVM does not trust CA or hostname mismatch | TLS handshake fails |
| T10 | Server down or connection blocked | Fails within finite timeout, reports infrastructure error |
| T11 | Directory has duplicate UID in scope | Application does not arbitrarily pick the first entry |
| T12 | Bind password omitted | Fails fast, does not attempt anonymous bind |

Tests involving password changes, ACL edits, or connection drops must run **only in a managed lab**; never run disruptive tests against a shared directory.

### Separating Configuration Testing from Business Logic Testing

**Configuration testing:** beans are created, URL/base/bind DN are actually applied, TLS is trusted, bind succeeds, and the service account has least-privilege read access.

**Business logic testing:** filter matches the right UID, handles 0/1/many results, handles present and missing attributes, nested OUs, entry limits, and LDAP errors properly.

Successful application startup **does not by itself prove LDAP connectivity**, because the provider may establish connections only when a search is invoked. At least one real operation must be executed.

## 9. Authentication: Service Bind Is Not User Bind

A service account is typically used to **look up a DN** or read attributes according to granted permissions. During login, the user enters a username/password; the application must verify those credentials using the appropriate LDAP authentication mechanism rather than treating a service account connection as proof of a "correct password".

```mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant LDAP as Directory via Spring LDAP
    U->>App: UID + password
    App->>LDAP: Service search to find DN by UID
    LDAP-->>App: Matching entry/DN if permitted
    App->>LDAP: User bind with DN + entered password
    LDAP-->>App: User authentication result
    App-->>U: Accept or reject per policy
```

An API you can use when extending the lab:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

class LoginCheck {
    private final LdapTemplate ldapTemplate;

    LoginCheck(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    boolean authenticate(String uid, String password) {
        if (uid == null || uid.isBlank()
                || password == null || password.isBlank()) {
            return false;
        }

        EqualsFilter filter = new EqualsFilter("uid", uid);
        return ldapTemplate.authenticate(
            "ou=people",
            filter.encode(),
            password
        );
    }
}
```

This is an **extension example**, not a recommendation to use user bind for every use case. You must distinguish wrong password, non-existent user, duplicate UID, locked account, unreachable server, or a service account lacking permission to look up the DN. Infrastructure errors **must not** be silently turned into "wrong password" in internal monitoring.

**Do not merge dynamic user bind contexts into a shared service account pool.** Different principals have different permissions, and reusing the wrong connection can break both ACLs and authentication when passwords change.

## 10. TLS, Truststore, Permissions, and Logging

The lab uses `ldaps://...:636`. A connection is genuinely secure only if:

1. The DNS hostname matches a SAN in the server certificate.
2. The certificate chain is signed by a CA trusted by the JVM per organizational policy.
3. No `TrustManager` accepting all certificates is installed and hostname verification is not disabled.
4. You do not fall back to unencrypted `ldap://` to avoid certificate errors.
5. The bind account secret is never written to logs, command lines, source control, or exception payloads returned to users.

Example JVM options for a properly managed truststore:

```text
-Djavax.net.ssl.trustStore=/secure/config/directory-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

The path is only an example. If the truststore has a password, supply it via a secure secret mechanism rather than placing the password directly in shell commands or public files. **LDAPS** and **StartTLS** protect connections differently; changing the URL to `ldap://` **does not automatically negotiate StartTLS**. For StartTLS, you must choose a strategy and lifecycle appropriate for your Spring LDAP version.

### Least-Privilege Permissions for the Service Bind

The service account for this lab only needs:

- Bind/search permission within the valid user branch.
- Read permission on `uid`, `cn`, and `mail` for the business purpose.
- No `add`, `modify`, `delete`, or `userPassword` read permissions.
- No directory administrator roles.

In a multi-tenant application, narrowing the base in the query **does not replace ACLs and authorization**. An account with broader permissions than the caller must have returned data controlled by the application layer; never return full entries/attributes for the client to filter.

### Never Log Sensitive Data When Debugging

You may log `operation=searchByUid`, duration, success/not-found/error outcome, and low-cardinality error categories. Do not log passwords, raw inputs, full DNs containing personal data, filters containing identifiers, photos, certificates, or entire `Attributes`. When an exception contains a server URL or DN, consider the log level and access controls of your observability system.

## 11. Layer-by-Layer Diagnostics

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Cannot open connection | DNS, port, firewall, server down | Endpoint/network from where the app runs |
| `SSLHandshakeException`/`PKIX path building failed` | JVM truststore, certificate chain, or hostname | Approved CA, SAN, and truststore |
| LDAP 49 / `AuthenticationException` | Wrong bind DN or credentials; account policy | Verify bind on test server, do not log password |
| LDAP 32 / `NameNotFoundException` | Non-existent base, duplicated suffix, or wrong OU | Compare context base against query base |
| Search returns empty despite successful bind | Wrong filter/schema, user missing, wrong scope, or ACL hides entry | Check DIT, test user, scope, and ACLs |
| `mail` is null | Missing value, no ACL grant, or not requested | Check attribute projection and read permissions |
| LDAP 50 / insufficient access | Account lacks permissions | Work with admin to grant least privilege |
| Invalid LDAP filter | Raw input concatenation or invalid syntax | Use `LdapQueryBuilder`/`EqualsFilter` |
| Intermittent timeouts | Server, network, DNS/TLS handshake, pooling | Measure connect/read/search times separately |
| User in child OU not found | `ONELEVEL` when entry is deeper | Switch to `SUBTREE` if business logic requires it |
| Service fails after secret rotation | Stale secret, stale connection, out-of-sync update | Safe rotation procedure and context recycling |
| Partial results despite returning some entries | `sizeLimitExceeded` or `timeLimitExceeded` | Do not swallow errors or report complete results |

Java exceptions and LDAP result codes may be mapped differently by Spring LDAP/JNDI depending on the provider. This table is a **diagnostic guide**, not a guarantee that every server throws the exact same exception.

**Distinguish accurately:** a wrong bind is an identity/credential issue; a wrong base is a search area issue; a wrong filter is an entry selection condition issue; an ACL is data visibility permission. Replacing everything with an admin account or `(objectClass=*)` at the root masks errors and increases security risk.

## 12. Three Controlled Extension Exercises

### Exercise A — Returning the DN Alongside Attributes

If you need the DN to read another entry, use `ContextMapper` with `DirContextOperations` instead of looking up a `dn` attribute via `attrs.get("dn")`:

```java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

class DnLookup {
    private final LdapTemplate ldapTemplate;

    DnLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<String> findDnByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("uid").is(uid);

        return ldapTemplate.search(
            query,
            (ContextMapper<String>) context ->
                ((DirContextOperations) context).getDn().toString()
        );
    }
}
```

`getDn()` may return a DN relative to the context base. If you need the full DN, use the `LdapName` API with proper composition/escaping rules; never concatenate strings from user input.

### Exercise B — Trying Spring Boot's `spring.ldap.*` Configuration

Some projects can use `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` so Spring Boot auto-creates the beans when auto-configuration conditions apply. Compare with manual configuration:

- Which URL/base/bind DN does the source actually use?
- Does the service inject the right `LdapTemplate`?
- Are there two `ContextSource` beans causing connections to the wrong directory?
- After switching configurations, do integration tests still run with the right permissions?

Choose **one** configuration model as the source of truth. Do not let auto-configuration and manual beans accidentally point to two different servers.

### Exercise C — Measuring Before Enabling Pooling

Run the same valid lookup under light and moderate load; record p50/p95, connect/bind errors, and server resource usage. When enabling pooling supported by your Spring LDAP/JNDI version, measure again with the **same base, filter, scope, ACLs, and TLS**. Keep service bind and user bind separate; do not blindly use native JNDI pooling for stateful StartTLS connections.

## 13. Deliverables and Grading Rubric

**Learner deliverables:**

1. `application.yml` configuration using environment variable placeholders, strictly containing no real passwords.
2. `DirectoryLdapConfiguration` clearly specifying URL, base DN, bind account, connect/read timeouts, and `LdapTemplate`.
3. `DirectoryPeopleService` looking up `uid` with a safe filter, proper scope, and only required attributes.
4. Test result table for T01–T12 in the lab environment; expected errors clearly noted and outputs redacted of sensitive identifiers.
5. A written explanation distinguishing base DN, bind DN, entry DN, service bind, and user bind.
6. A security checklist covering TLS, ACLs, and secrets; not an LDAP dump or passwords.

| Criterion | Suggested Weight | Passing Standard |
| --- | ---: | --- |
| `ContextSource` with correct naming context and bind identity | 25% | No wrong base concatenation; account has correct DN |
| TLS, secrets, and least privilege | 25% | No hard-coded secrets, no TLS bypass, no admin account |
| Functional Spring LDAP query | 20% | Correct scope/filter/projection; handles 0/1/many |
| Testing and error classification | 20% | Includes happy path and realistic negative tests |
| Explanation and evidence presentation | 10% | Includes diagram, redacted results, and clear reasoning |

**Short defense questions:**

- Is `setBase("dc=example,dc=org")` a login username? **No**, it is the context suffix.
- Why does the query use `.base("ou=people")`? **Because the context already has the suffix**, so the query uses a relative base.
- If bind succeeds but `mail` is not returned, is it a network error? **Not necessarily**; it could be due to ACLs, schema, or the entry lacking the field.
- Why not use the service account to verify a user's password? **Because service bind and user bind have different identities and purposes**.
- Why not disable TLS verification to get running faster? **Because it removes server authentication and opens the door to MITM attacks**.
- Why is `SUBTREE` suitable for the sample tree? **Because there are user entries in child OUs**.
- Why should a result list interrupted by `sizeLimitExceeded` not be treated as success? **Because the search may be incomplete**.

## 14. Lab Completion Checklist

- [ ] Authorized lab server and test user available.
- [ ] Exact naming context, base DN, and full bind DN known.
- [ ] `LdapContextSource` configured with a valid LDAPS endpoint.
- [ ] Bind account password provided via secret/env, never hard-coded.
- [ ] JVM trusts the CA and verifies the directory server's hostname.
- [ ] No unauthorized changes to production certificates, ACLs, or accounts.
- [ ] `LdapTemplate` uses the configured `ContextSource`.
- [ ] Relative query base does not duplicate the suffix.
- [ ] Filter uses builder/escaping, appropriate scope, and minimal projection.
- [ ] Distinguishes 0, 1, multiple entries, and incomplete search errors.
- [ ] Tests cover child OU users, non-existent users, and special-character inputs.
- [ ] Wrong password/bind DN, truststore, base DN, and read permissions tested in lab.
- [ ] Service bind does not replace user bind in the login flow.
- [ ] Timeouts, safe logging, and clear diagnostic guidance in place.
- [ ] Report redacts secrets and omits unnecessary employee data.

## 15. References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, `LdapClient`, ODM, and directory access APIs.
- [Spring LDAP – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): configuring context source, URL, base, account, and connections.
- [Spring LDAP – Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): `LdapTemplate`, search/lookup, and mapping.
- [Spring LDAP – Building Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, scope, filter, and returning attributes.
- [RFC 4511 – LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): bind/search, results, and error codes.
- [RFC 4514 – String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4515 – String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter value escaping.
