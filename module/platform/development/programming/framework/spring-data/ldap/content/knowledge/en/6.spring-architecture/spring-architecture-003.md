# ContextSource and LdapContextSource

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `ContextSource` in the **Spring LDAP / Spring Data LDAP** architecture and distinguish it from the `LdapContextSource` implementation.
2. Describe the path from services and repositories/`LdapTemplate` down to JNDI and the LDAP server.
3. Configure URLs, base DN, bind DN, passwords, timeouts, and connection security mechanisms.
4. Distinguish between `getReadOnlyContext()`, `getReadWriteContext()`, and `getContext(principal, credentials)`; know when a context must be closed.
5. Relate context sources to DNs/RDNs, `objectClass`, mapping entries to Java objects, CRUD operations, and LDAP permissions.
6. Diagnose connection, authentication, and configuration errors and test connectivity against a real directory.

This lesson belongs to the **Spring Architecture** chapter of the `SPRING_DATA_LDAP` module, where Java applications work with LDAP through repositories and Object-Directory Mapping (ODM), `LdapTemplate` queries, CRUD operations, safe filters, secure connections, and directory testing.

## 1. Role of ContextSource in the Spring LDAP Architecture

An application that needs to look up employees from an LDAP directory must know:

- What address is the LDAP server at?
- What identity does the application connect and **bind** with?
- What is the **Base DN** of the data subtree being used?
- Who manages the `DirContext` used for reading, writing, and searching?
- How are connection resources closed or returned to a pool?

JNDI in Java provides the `javax.naming.directory.DirContext` interface to interact with a directory. Spring LDAP provides the `ContextSource` abstraction to centralize **providing configured contexts** to higher layers.

```mermaid
flowchart TD
    A["Service / Controller"] --> B["Spring Data LDAP Repository"]
    A --> C["LdapTemplate"]
    B --> D["Spring LDAP / ODM"]
    D --> E["ContextSource"]
    C --> E
    E --> F["LdapContextSource"]
    F --> G["JNDI DirContext"]
    G --> H["LDAP directory server"]
```

The diagram describes **responsibilities**. It does not mean every repository call creates a new TCP socket; pooling or the JNDI provider may reuse connections.

| Component | Primary responsibility | Example |
| --- | --- | --- |
| Service | Business logic, input validation | Find user by login ID |
| `LdapRepository` | Work with LDAP entities via repository | `findByLoginId`, `save` |
| ODM | Map LDAP entries to Java objects | `@Entry`, `@Id`, `@Attribute` |
| `LdapTemplate` | Perform search, lookup, and CRUD; manage contexts | `search`, `lookup`, `bind` |
| `ContextSource` | Contract for allocating `DirContext` | `getReadOnlyContext` |
| `LdapContextSource` | Implementation connecting via JNDI | Server URL, base DN, bind DN |
| LDAP server | Execute operations and enforce schema/ACLs | OpenLDAP, Active Directory, etc. |

**Remember:** `ContextSource` does not hold directory data, does not instantiate Java entities, and does not execute business logic. It is the **provider of contexts** used by the components above it.

## 2. What Interface is ContextSource?

`org.springframework.ldap.core.ContextSource` is a Spring LDAP interface. Its core methods can be expressed simply:

```java
// Representative signatures; you do not need to declare this interface yourself.
DirContext getReadOnlyContext() throws NamingException;
DirContext getReadWriteContext() throws NamingException;
DirContext getContext(String principal, String credentials)
        throws NamingException;
```

Here `DirContext` belongs to JNDI (`javax.naming.directory`); `NamingException` declared on `ContextSource` is Spring LDAP's runtime exception `org.springframework.ldap.NamingException`. It differs from the checked `javax.naming.NamingException` thrown when calling JNDI methods directly such as `DirContext.close()`. The context-providing methods convey different intents:

| Method | Purpose | What must NOT be inferred |
| --- | --- | --- |
| `getReadOnlyContext()` | Provides a context for reading and searching | Does not guarantee the bind account has read-only permissions |
| `getReadWriteContext()` | Provides a context for operations that may modify entries | Does not prove the account has write/delete permissions on the LDAP server |
| `getContext(principal, credentials)` | Provides a context using the specified principal/password, often to verify a bind | Not equivalent to an entire application login and authorization flow |

Actual permissions are determined by the **LDAP Access Control List (ACL)**, the bound identity, and server policies. In a typical configuration, read and write contexts may use the **same service account**. The method name on the client side is not a safeguard protecting entries from modification.

### 2.1. Why does Spring use an interface?

Using an interface keeps `LdapTemplate` and repositories decoupled from how JNDI contexts are created. The application can swap implementations or add pooling/proxies at the source layer without pushing connection details into services.

In service unit tests, one usually mocks the **repository or directory gateway**. You do not need to construct a full `DirContext`/`NamingEnumeration` to test a business branch. Real connection configuration and mappings are verified through integration tests with an LDAP directory.

## 3. LdapContextSource as a Concrete Implementation

`org.springframework.ldap.core.support.LdapContextSource` is Spring LDAP's standard `ContextSource` implementation built on top of the JNDI LDAP provider.

It holds settings such as:

- **Server URL**: `ldap://ldap.example.org:389` or `ldaps://ldap.example.org:636`.
- **Base DN**: `dc=example,dc=org`, used as the root for relative DNs in Spring LDAP APIs.
- **User DN / bind DN**: for example `uid=ldap-reader,ou=service,dc=example,dc=org`.
- **Password** of the bind account.
- **JNDI provider properties**: connect/read timeouts and appropriate settings.
- **Pooling / authentication options** configured by the application.

`LdapContextSource` does **not** create LDAP schemas, object classes, or branches in the DIT. If the base DN does not exist or the bind account lacks permissions, the server will still reject operations or return results according to policy.

### 3.1. Configuring the bean in Java

Example using Spring Framework `@Configuration` and injecting parameters from application configuration:

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfig {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.user-dn}") String userDn,
            @Value("${directory.ldap.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);

        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "3000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(
            LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

Corresponding configuration:

```yaml
directory:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    user-dn: uid=ldap-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Points to understand:

1. `setUrl(...)` defines the endpoint. `ldaps://` uses TLS from the start; the CA must be trusted and the server certificate verified.
2. `setBase(...)` sets Spring LDAP's relative DN root; it is **not** a filter.
3. `setUserDn(...)` and `setPassword(...)` configure the **service account**, not the account being searched for in the directory.
4. Both JNDI timeout properties take values in milliseconds for the standard JDK LDAP provider. Connect timeout, read timeout, and search time limit are distinct limits.
5. `LdapContextSource` is a Spring bean, so the framework invokes the corresponding initialization callback; normally you do not need to call `afterPropertiesSet()` manually inside a `@Bean` method.

**Security:** Passwords must come from protected configuration/a secret manager, never committed directly to Git and never written to logs. `LDAP_BIND_PASSWORD` in the example is only an environment variable name.

### 3.2. Configuring via Spring Boot

When using Spring Boot with appropriate LDAP auto-configuration, the typical configuration is:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=ldap-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Standard properties are typically named `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password`. When relying on auto-configuration, only declare your own `LdapContextSource` bean if you have a clear reason, to avoid accidentally ending up with two connection sources having different bases or credentials.

Options and auto-configuration behavior can vary by Spring Boot/Spring LDAP version. Always check the **actual dependencies and versions of the project**; do not assume every Spring version automatically creates repositories and templates from a single YAML file alone.

## 4. Base DN, RDN, and Relative DN

Suppose the LDAP tree is:

```text
dc=example,dc=org
└── ou=people
    └── uid=an.nguyen
```

Full DN of the entry:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

If `ContextSource` has `base = "dc=example,dc=org"`, then in Spring LDAP APIs expecting a **relative DN** you use:

```text
uid=an.nguyen,ou=people
```

Distinguish between:

| Component | Value | Meaning |
| --- | --- | --- |
| ContextSource base DN | `dc=example,dc=org` | Client's operational root |
| Relative DN | `uid=an.nguyen,ou=people` | Path beneath the root |
| Full DN | `uid=an.nguyen,ou=people,dc=example,dc=org` | Full name of the entry in the directory |
| RDN | `uid=an.nguyen` | Component identifying the entry relative to its parent |
| Attribute `uid` | `an.nguyen` | Data value usable as a filter condition |

You can build a `Name` with the builder API:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "an.nguyen")
    .build();
```

**Common mistake:** Passing a full DN to an API that interprets its input as a relative DN. When the framework appends `base`, the name becomes duplicated or points to a nonexistent branch. Read the specific API contract on relative vs. absolute DNs; do not guess solely from the string format.

### 4.1. Base DN and the @Entry annotation

Example Java entry mapped by Spring LDAP ODM:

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
    private String fullName;

    @Attribute(name = "sn")
    private String familyName;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getLoginId() { return loginId; }
    public String getFullName() { return fullName; }
}
```

In this model:

- `@Entry(base = "ou=people")` specifies the entry region relative to the `ContextSource` base DN.
- `@Id Name dn` is the DN identifier, **not** an ordinary attribute named `dn`.
- `@Attribute(name = "uid")` maps the `loginId` property to the LDAP attribute `uid`.
- `objectClasses` guides ODM; it does not replace the directory schema.
- For standard `inetOrgPerson`, `cn` and `sn` are required via the `person` superclass.

Repository methods derive queries from **Java property names**, such as `findByLoginId(...)`. The `@Attribute` definition allows mapping it to the LDAP attribute `uid`.

## 5. How ContextSource Is Used by LdapTemplate and Repositories

### 5.1. Querying via LdapTemplate

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class UserLookupService {

    private final LdapTemplate ldapTemplate;

    public UserLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNames(String loginId) {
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

Execution flow:

1. `LdapTemplate` acquires a context via `ContextSource` for the read operation.
2. It constructs the query with search base `ou=people` and a condition on LDAP attribute `uid`.
3. JNDI/provider sends the operation to the server; the server applies matching rules, search scope, and ACLs.
4. Data is mapped to `String` via `AttributesMapper`.
5. `LdapTemplate` handles releasing the context according to the operation lifecycle.

The example assumes results contain the `cn` attribute and the account has read permission. When the server hides attributes via ACLs or the data is inconsistent, the mapper must handle those cases cleanly.

**Safe querying:** `where("uid").is(loginId)` lets the framework encode the filter value. Avoid concatenating `"(uid=" + loginId + ")"` directly from user input.

### 5.2. Querying via Spring Data LDAP Repository

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

Invocation:

```java
List<PersonEntry> people =
    personRepository.findByLoginId("an.nguyen");
```

The repository relies on ODM to convert between LDAP entries and Java objects. Underneath remain the Spring LDAP components and the context source wired into the application. Be careful when the system has **multiple context sources or multiple repository configurations**: verify which connection the repository actually uses.

### 5.3. When performing CRUD operations

For create/update/delete operations:

- The LDAP server checks the bind account's write permissions and the entry's schema.
- DN/RDN determines the entry's location, unlike numeric IDs in JPA.
- Updating a `uid` used as the RDN may require a **rename/ModifyDN**, not merely modifying an attribute.
- Do not assume consecutive LDAP operations form an ACID transaction like in a relational database.
- `LdapContextSource` does not create valid object classes or grant permissions to an account on its own.

## 6. The Three Context-Providing Methods in Practice

### 6.1. getReadOnlyContext()

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public void inspect(ContextSource source)
        throws NamingException {

    DirContext context = source.getReadOnlyContext();
    try {
        // When direct JNDI operations are genuinely needed.
    } finally {
        context.close();
    }
}
```

If you acquire a `DirContext` directly, you must close it to return/release resources; `LdapTemplate` manages this automatically when using the template. Do not store a context in a singleton and share it indiscriminately across threads, as the state and thread safety of JNDI contexts do not have a contract supporting that pattern.

### 6.2. getReadWriteContext()

```java
DirContext context = contextSource.getReadWriteContext();
try {
    // Direct write operations via JNDI when there is a specific reason.
} finally {
    context.close();
}
```

Having a write context does not equate to having permission to modify entries. The directory decides based on ACLs, schema, and target DN. In normal application code, prefer repositories/`LdapTemplate` instead of operating on `DirContext` manually unless specialized behavior is required.

### 6.3. getContext(principal, credentials)

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.core.ContextSource;

public boolean authenticateByDn(
        ContextSource source,
        String userDn,
        String password) throws NamingException {

    DirContext context = null;
    try {
        context = source.getContext(userDn, password);
        return true;
    } catch (AuthenticationException invalidCredentials) {
        return false;
    } finally {
        if (context != null) {
            context.close();
        }
    }
}
```

This is a **demonstration of bind authentication when the user DN is already known**. In an actual login flow, the client may need to look up the DN by `uid` first before binding; leverage Spring Security LDAP or the appropriate `LdapTemplate.authenticate(...)` API rather than building a complete login system from this example alone.

Understand that:

- A wrong password is a negative authentication result, distinct from connection/TLS/directory errors.
- `getContext(...)` uses the credentials passed in, separate from the default service account context.
- Acquiring a context once may involve DNS/TCP/TLS/bind; do not treat the entire call duration as password verification time on the server.
- When JNDI/the provider exhibits lazy connection behavior, verify that a bind was actually attempted before evaluating the outcome.
- Never write credentials, sensitive full DNs, or exceptions containing private data into logs or metrics.
- Arbitrary user-authentication contexts require an appropriate pooling policy to avoid reusing the wrong authenticated context.

## 7. LDAP, LDAPS, StartTLS, and Connection Security

| Connection method | Example | Meaning |
| --- | --- | --- |
| Plain LDAP | `ldap://ldap.example.org:389` | Does not automatically guarantee transport encryption |
| LDAPS | `ldaps://ldap.example.org:636` | Starts with TLS; certificates must be verified |
| StartTLS | LDAP on the appropriate port then StartTLS negotiation | Requires configuring the StartTLS flow; changing the URL alone does not initiate StartTLS |

Configuring `setUrl("ldaps://...")` is insufficient if the JVM does not trust the CA, the server name in the certificate mismatches, or client/server TLS policies disagree. Never disable certificate verification just to get an application "connected".

**Principle of least privilege:** a service account used for searching should only have read access to the necessary branches and attributes. Operations that modify or delete groups or users must go through accounts/workflows granted corresponding permissions, enforced by server ACLs.

### 7.1. Multiple types of timeouts

| Timeout | What it limits |
| --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | Time to wait while establishing a connection for the JNDI LDAP provider |
| `com.sun.jndi.ldap.read.timeout` | Time to wait for a response from the directory over an established connection |
| LDAP search time limit | Search time/limit enforced by the request or server |
| API/service timeout | Maximum time for the entire business operation, which may include multiple LDAP calls |

These timeouts are not interchangeable. When queries are slow, distinguish between connect, bind, search, mapping, and the number of returned entries.

## 8. Pooling and Context Lifecycle

`LdapContextSource` is a **long-lived configuration bean**, whereas `DirContext` is a resource representing a single usage or reused via a pool depending on configuration.

```text
Spring ApplicationContext
└── LdapContextSource bean
    ├── DirContext A (query 1)
    ├── DirContext B (query 2)
    └── ... (reusable via pooling)
```

Pooling can reduce DNS/TCP/TLS/bind overhead; however, it also introduces queueing when connections are exhausted and requires limits, validation, and policies for handling broken connections. Consider separating service-account connection pooling from temporary user-bind operations.

**Lifecycle note:** `afterPropertiesSet()` validates/initializes internal configuration when Spring constructs the bean, but **does not guarantee** the server is reachable or binding succeeds. Certain errors occur only when the first context is used. If readiness verification is needed, build a health check that performs a safe LDAP operation with proper timeouts and permissions.

**Measuring latency:** `getReadOnlyContext()` measures *acquiring a context* from the application's perspective; it does not isolate TCP handshake time. `LdapTemplate.search(...)` measures an end-to-end search from the client side, which may include acquiring a context, connecting, network round-trips, and mapping. Per-phase metrics, error/timeout counts, and pool status are needed when investigating p95/p99 latency.

## 9. Diagnosing Common Configuration Errors

| Symptom | Likely cause | Troubleshooting direction |
| --- | --- | --- |
| Cannot connect to server | Wrong URL/port/DNS/firewall or server is down | Check endpoint, routing, DNS, and server logs |
| TLS handshake fails | Wrong CA/truststore, hostname, or protocol mismatch | Inspect certificate chain and TLS policies |
| `AuthenticationException` when acquiring context | Wrong service account user DN or password | Verify bind identity in the test environment |
| Search returns empty despite successful bind | Wrong base/scope, wrong attribute name in filter, lack of read permission | Compare relative DN, mapping, ACLs, and actual data |
| `NameNotFoundException` | Target DN or base portion does not exist | Inspect the DIT on the server |
| `getReadOnlyContext` can still modify entries | Bind account has write permissions | Reduce account privileges on the LDAP server |
| `getReadWriteContext` rejected on modify | ACL denies permission or schema violation | Check bind DN, `objectClass`, and required attributes |
| Timeout or very slow search | Network, TLS, pooling, filter, or missing index | Measure context/search separately; inspect server metrics and indexes |
| Repository uses wrong LDAP server | Multiple `ContextSource` beans / miswired bean | Check actual source beans and properties |
| Unstable lookup by username | Duplicate `uid` in scope or search base too broad | Clarify uniqueness policy, base, and multi-entry results |

### 9.1. Successful connection does not prove correct mapping

Connecting and binding successfully only shows that the client can communicate and authenticate as a given identity. It does **not** prove that:

- The target entry exists under the base DN.
- `uid`, `cn`, and `sn` are present or readable.
- `@Attribute(name = "...")` matches the LDAP schema.
- The query filter matches the server's matching rules.
- The account has permissions to create, update, delete, or rename entries.

Repositories and `LdapTemplate` must be tested against a directory with controlled data.

## 10. Integration Testing with an LDAP Directory

In test environments, a dedicated/containerized LDAP server or suitable embedded LDAP can be used; avoid create/delete tests against production. A minimal fixture:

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

The fixture assumes the directory supports standard object classes and schemas, and that test accounts are configured separately.

### 10.1. Recommended test matrix

1. **Connect/bind:** `ContextSource` acquires a context successfully against the TLS endpoint and test account.
2. **Base DN:** Queries under `ou=people` find the expected entry; wrong base is handled properly.
3. **Mapping:** `PersonRepository.findByLoginId("an.nguyen")` returns accurate name and DN.
4. **Filter:** Input containing special characters `*`, `(`, `)` is bound/escaped safely.
5. **ACL:** Read-only account can search but is denied writes.
6. **Auth:** Wrong password is classified differently from network or timeout errors.
7. **CRUD:** Test entry has valid `objectClass`, `cn`, `sn`; create/update/delete work with proper DNs.
8. **Resources:** Multiple consecutive requests do not exhaust the pool/contexts; test data is cleaned up after running.

Unit tests with mocked repositories **cannot prove** TLS, bind, ACLs, or server schema compliance. Integration tests are where that contract is verified.

### 10.2. Cross-checking with ldapsearch

If an LDAP client and test account are available:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=an.nguyen)" dn uid cn sn objectClass
```

`-W` prompts for the password interactively. These are **illustrative** endpoints and data; do not put real credentials in documentation or command history.

If `ldapsearch` finds the entry while Spring does not, inspect `ContextSource.base`, `@Entry(base)`, bind identity, search scope, filter, and mapping. If the CLI also cannot connect, investigate network/TLS/bind/server first instead of modifying the repository.

## 11. Practice Exercises

Suppose the configuration is:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.lab.example.org:636
    base: dc=lab,dc=example,dc=org
    username: uid=reader,ou=services,dc=lab,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

And the full DN of a user is:

```text
uid=lan.tran,ou=people,dc=lab,dc=example,dc=org
```

**Question A.** Which DN is relative to the base DN in the configuration?

**Question B.** If `getReadOnlyContext()` succeeds, can we conclude the bind account cannot delete entries?

**Question C.** Why can a service not use a context already bound with the service account to conclude that user `lan.tran`'s password is correct?

**Question D.** The repository returns 0 entries even though the LDAPS connection and bind succeeded: which factors should be checked?

**Question E.** Why does a `getReadOnlyContext()` measurement of 4 ms not prove that every request creates a TLS connection in 4 ms?

### Suggested Answers

- **A:** `uid=lan.tran,ou=people`.
- **B:** No. Write/delete permissions are determined by ACLs and the bound principal on the directory server.
- **C:** The service account context only verifies the service account's own credentials; authenticating a user requires attempting a bind with the user's credentials or an appropriate LDAP authentication flow.
- **D:** Base DN, `@Entry(base)`, search scope, filter/attribute names, matching rules, ACLs, and actual data.
- **E:** Connection pooling may be active or the provider may defer connecting/TLS until a later operation; a metric only measures the interval around which the timer is placed.

## 12. Key Takeaways

- **`ContextSource`** is the interface providing `DirContext`; **`LdapContextSource`** is the standard JNDI-based implementation.
- **`LdapTemplate`/repositories** use contexts to execute LDAP operations and relieve applications from managing JNDI resources manually.
- **Base DN** affects relative DNs; distinguish clearly between base, full DN, RDN, and entry attributes.
- **Read-only/read-write** in API names does not override ACLs; the **bind account and directory schema** dictate permissions and valid data.
- **TLS, timeouts, pooling, and testing** must be verified against a real directory; successful Spring bean initialization does not by itself prove searching and CRUD work.

## References

1. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — architecture, configuration, and operations via Spring LDAP.
2. [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextSource.html).
3. [Spring LDAP — LdapContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/LdapContextSource.html).
4. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
5. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and ODM.
6. [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap).
7. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) and [RFC 4513 — Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html).
