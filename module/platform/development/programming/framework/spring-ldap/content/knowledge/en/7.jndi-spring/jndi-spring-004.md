# LdapContextSource and Configuring URL, Base, User, and Password

In an application using **Spring LDAP**, the first step to reading or updating a directory is identifying the **LDAP server**, the **naming root used by the application**, and the **identity used to connect**. This information typically resides in `LdapContextSource`, the component that bridges familiar Spring programming patterns with the JNDI API provided by Java.

This lesson belongs to the **JNDI and Spring** chapter of SPRING_LDAP. The focus is on configuring the four values `URL`, `base`, `user DN`, and `password`; then using that configuration through `LdapTemplate`, understanding what happens during a bind, choosing a secure TLS connection, and diagnosing basic errors. This knowledge forms the foundation before moving on to searching with filters, mapping entries, authenticating users, managing pooling, or testing against a real LDAP server.

## 1. From JNDI to `LdapContextSource`

**JNDI** (*Java Naming and Directory Interface*) is the Java API for working with naming and directory services. When accessing LDAP through JNDI, applications typically work with `DirContext` or `LdapContext`, configure the connection environment, and manage context lifecycles manually.

Example of the direct JNDI approach:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

String passwordFromSecretStore = System.getenv("LDAP_BIND_PASSWORD");
Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(Context.SECURITY_PRINCIPAL,
        "cn=app-reader,ou=services,dc=example,dc=org");
env.put(Context.SECURITY_CREDENTIALS, passwordFromSecretStore);

DirContext context = new InitialDirContext(env);
try {
    // Search, read, or perform LDAP operations here.
} finally {
    context.close();
}
~~~

In this example, the application must initialize the context, close resources, and handle exceptions itself. For a large application, repeating these steps in every service easily leads to inconsistent configurations.

Spring LDAP separates responsibilities:

~~~mermaid
flowchart TD
    A["Business service / Repository"] --> B["LdapTemplate or LdapClient"]
    B --> C["ContextSource"]
    C --> D["LdapContextSource"]
    D --> E["JNDI DirContext"]
    E --> F[("LDAP server")]
    F --> E
    E --> B
    B --> A
~~~

- **`ContextSource`** is the Spring LDAP interface that provides contexts for accessing the directory.
- **`LdapContextSource`** is a commonly used implementation that holds LDAP connection settings and creates appropriate JNDI contexts.
- **`LdapTemplate`** uses `ContextSource` to execute operations, manage resources, and translate JNDI errors into Spring LDAP's exception hierarchy.
- **`LdapClient`**, when available in the library version in use, offers another API style for LDAP operations while still relying on the underlying connection configuration.
- Mappers or **ODM** determine how entries are represented in Java; they do not replace connection configuration.

In a typical application, services should depend on `LdapTemplate` or an LDAP access API rather than constructing a new `InitialDirContext` on every request.

## 2. The Four Core Configuration Properties

Suppose an employee account management system on the server has this structure:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

Example connection configuration:

| Property | Example Value | Purpose |
| --- | --- | --- |
| **URL** | `ldaps://ldap.example.org:636` | Specifies the LDAP server and connection mechanism |
| **base** | `dc=example,dc=org` | Relative DN root for application operations |
| **user DN** | `cn=app-reader,ou=services,dc=example,dc=org` | Identity the application uses when binding |
| **password** | Value read from secret store | Authenticates that bind identity |

Do not equate the **service account's user DN** with the **DN of the user logging in**. The service account is used to look up data according to the LDAP server's ACLs; verifying An's or Binh's password is a separate authentication operation.

Likewise, do not confuse **base DN** with user DN. The base DN governs naming resolution for search/read/write operations; the user DN is the identity used to authenticate the connection.

## 3. Configuring URL: Server and Protocol

`LdapContextSource` accepts URLs such as:

~~~text
ldap://ldap.example.org:389
ldaps://ldap.example.org:636
~~~

- `ldap://` typically starts with an unencrypted LDAP connection; security can be upgraded with **StartTLS** if supported by both client and server and properly configured by the application.
- `ldaps://` uses LDAP over TLS from the start of the connection; port 636 is the standard port.
- The URL must specify the correct **hostname** and **port** for your infrastructure. When firewalls, DNS, reverse proxies, or load balancers are involved, connection success also depends on their configuration.

**A valid URL alone is not enough to ensure security.** With LDAPS, the application must verify the server certificate, trust chain up to the CA, and hostname in the certificate. Avoid disabling certificate verification as a quick workaround for TLS errors in real environments.

### One or Multiple LDAP Endpoints?

An `LdapContextSource` can be configured with one URL or multiple URLs depending on the API and version in use, such as `setUrl(...)` or `setUrls(...)`. With multiple URLs, retry/failover behavior depends on the JNDI provider and how the servers are configured. Do not treat a URL list as automatic load balancing, health checking, or seamless node switching.

If the system has multiple LDAP servers, verify whether they share the same naming context, schema, data, and access permissions. Otherwise, identical queries can yield different results depending on which endpoint responds.

### TLS and Credentials

A `simple` bind transmits a username and password using LDAP's simple authentication mechanism. **Use simple bind only over a channel protected by trusted TLS** when real passwords are involved. Passwords should be loaded from environment variables or a secret management system; never put them in source code, logs, URLs, or committed files.

When using StartTLS instead of LDAPS, pay attention to JNDI/LDAP provider-specific configuration and connection management; avoid enabling pooling by default without verifying StartTLS compatibility.

## 4. `base`: The DN Root Used by Spring LDAP

`base` allows operations to accept DNs **relative** to the configured root.

For example, when:

~~~text
ContextSource base:
dc=example,dc=org

Query search base:
ou=people

Effective base DN:
ou=people,dc=example,dc=org
~~~

Illustrative table:

| DN Passed to Spring LDAP Operation | Effective DN with `base=dc=example,dc=org` |
| --- | --- |
| `""` | `dc=example,dc=org` |
| `ou=people` | `ou=people,dc=example,dc=org` |
| `uid=an,ou=people` | `uid=an,ou=people,dc=example,dc=org` |
| `ou=groups` | `ou=groups,dc=example,dc=org` |

If `base` is already `dc=example,dc=org` and the application passes `ou=people,dc=example,dc=org` to an API expecting a relative DN, the `dc=example,dc=org` suffix can get appended twice. This is a common cause of `noSuchObject` or missing-entry errors.

Because DNs have specific escaping rules, do not concatenate user strings with commas manually. You can use `LdapNameBuilder`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", userSuppliedUid)
        .build();

// Example with uid=an:
// uid=an,ou=people
// Spring LDAP resolves it beneath the ContextSource base.
~~~

`base` can be set at an OU, such as `ou=people,dc=example,dc=org`, if the application operates exclusively within the people branch. In that case, the DN `uid=an` is relative to that OU. The base convention must stay consistent between configuration and code.

**Base is not an authorization mechanism.** Final read/write permissions are enforced by the LDAP server via ACLs and the bind identity.

## 5. `user DN`: Under What Identity Does the Application Bind?

When using authenticated binds, `LdapContextSource` needs an identity to obtain appropriate contexts. In real systems, a dedicated service account is typically created:

~~~text
cn=app-reader,ou=services,dc=example,dc=org
~~~

That account might only be allowed to read public attributes needed by the application under `ou=people`. If entries must be modified, use a properly governed account with write privileges; do not grant directory-wide admin rights just to run queries.

Key points to keep in mind:

1. **The Bind DN is usually configured as a full DN.** It represents the connection identity and is not a search base.
2. Some directories support non-DN bind identifiers through specific mechanisms, such as UPN format in Active Directory. Choose a configuration compatible with your server rather than assuming every server accepts the same format.
3. The bind account must have permission to access the intended search scope. A valid filter cannot bypass ACLs.
4. If user/password are omitted, behavior may fall back to anonymous access or depend on provider and server settings; do not rely on anonymous binds in production if a feature requires controlled access.
5. For end-user authentication, use a separate bind operation with the user's credentials or integrate Spring Security. Never place a user's password into an LDAP search filter.

Do not expose user DNs and passwords in public diagnostic endpoints or log full configuration dumps.

## 6. `password`: Secret of the Bind Account

The `password` on `LdapContextSource` is **the credential of the service account** from Section 5, not the password of every entry found in searches.

Minimum rules:

- Read the password from environment variables, a secret manager, or a managed secret-delivery mechanism.
- Never hardcode it in Java code, committed YAML files, unit tests, or logs.
- Ensure the LDAP channel uses valid TLS before transmitting simple-bind credentials.
- Define procedures for rotating passwords and restarting/refreshing application configuration when needed.
- Restrict who can read the secret and apply least-privilege permissions to the LDAP account.

Example configuration file **referencing** an environment variable:

~~~yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=app-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

`${LDAP_BIND_PASSWORD}` is Spring placeholder syntax once placed in an actual YAML file; it is not the password itself. The runtime infrastructure must supply the `LDAP_BIND_PASSWORD` environment variable to the application.

For systems with distinct read and write privileges, consider separate account policies and credential paths. Do not use an administrative LDAP account as the default for every feature.

## 7. Option 1: Spring Boot Auto-Configuration

When a project uses Spring Boot with appropriate LDAP dependencies and auto-configuration enabled, you can configure `spring.ldap.*` properties:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Keys to distinguish:

| Spring Boot Property | Sample Value | Relation to `LdapContextSource` |
| --- | --- | --- |
| `spring.ldap.urls` | `ldaps://ldap.example.org:636` | List of LDAP URLs |
| `spring.ldap.base` | `dc=example,dc=org` | Base DN |
| `spring.ldap.username` | `cn=app-reader,...` | Bind identity |
| `spring.ldap.password` | `${LDAP_BIND_PASSWORD}` | Bind credential |

Boot can auto-configure `ContextSource` and supporting beans based on dependencies, version, and auto-configuration conditions. To verify exact behavior, inspect the beans and auto-configuration logs of **the running project**. Do not manually declare another `ContextSource` while assuming beans will automatically pick the one you expect.

Services receive `LdapTemplate` provided by Spring or declared as appropriate for the project:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryService {
    private final LdapTemplate ldapTemplate;

    public DirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Search and LDAP operation methods using ldapTemplate.
}
~~~

If the project does not yet have an `LdapTemplate` bean, register it from the appropriate `ContextSource`; whether a bean is pre-created depends on the Spring Boot/LDAP starter and version in use.

## 8. Option 2: Declaring an `LdapContextSource` Bean Manually

In a Spring application not relying on auto-configuration, or when custom connection tuning is needed, you can declare `LdapContextSource` and `LdapTemplate` beans:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfig {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String bindPassword) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

The `application.yml` matching the snippet above is the example in Section 6 with the `app.ldap.*` group.

**Pick one primary configuration path:** either Boot auto-configuration or custom beans suited to your needs. If multiple `ContextSource` beans exist to connect to multiple directories, name them explicitly and qualify injection targets rather than leaving the framework to guess ambiguously.

### Bean Lifecycle

When `LdapContextSource` is managed by Spring, Spring invokes the necessary bean initialization callbacks before dependent beans use it. If you manually instantiate `new LdapContextSource()` outside the Spring container, ensure you run the required initialization step expected by the class before use.

Do not create a new `LdapContextSource` on every HTTP request. It represents configuration and is meant to be reused; individual connections/contexts are acquired as operations require.

## 9. Verifying Configuration with a Safe Read Operation

After configuring the connection, verify it with a **read-only** query against a test OU. For example:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class DirectoryProbe {
    private final LdapTemplate ldapTemplate;

    public DirectoryProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
~~~

In this example:

- `ContextSource` has base `dc=example,dc=org`.
- The query uses relative base `ou=people`.
- The fixed filter searches only for `inetOrgPerson` entries.
- Results return `cn`, a required attribute inherited from `person` in the standard schema.

If the result is an empty list, **the configuration is not necessarily wrong**: there may simply be no matching entries, the search scope may not reach child OUs, or the bind account may lack permission to see them. Check the effective DN, filter, scope, permissions, and what the server returns.

When the filter incorporates user input, use `LdapQueryBuilder`/filter builders to escape assertion values rather than raw string concatenation. A read-only `search` like this example is preferable to a write `bind` creating an entry when testing connectivity for the first time.

## 10. How Does Basic Configuration Relate to Search Scope?

An `LdapContextSource` does not by itself decide whether a query inspects entries at **one level** or **all levels**. Search scope belongs to each individual search command.

| Search Scope | Meaning When Search Base Is `ou=people` |
| --- | --- |
| **Object** | Inspects only the `ou=people` entry itself |
| **One level** | Inspects direct child entries |
| **Subtree** | Inspects `ou=people` and all descendants |

Example for finding users in deeper nested OUs:

~~~java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.query.LdapQuery;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchControls.SUBTREE_SCOPE)
        .where("objectClass").is("inetOrgPerson");
~~~

The choice of search base, scope, and filter affects both the data scope evaluated and the load placed on the LDAP server. A base set too high combined with subtree scope can make searches expensive or hit result-count limits. In production systems, target specific OUs, set appropriate limits, and restrict accounts to only the data they need.

## 11. Common Configuration Errors and How to Distinguish Them

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Cannot resolve hostname | Wrong DNS/URL or unreachable hostname | Hostname, DNS, network, URL |
| `Connection refused`, timeout | Port, firewall, server down, or connection limit | URL, port, reachability, timeouts |
| TLS/SSL handshake error | CA, certificate chain, hostname mismatch, TLS protocol | Truststore, certificate, endpoint, TLS mode |
| `invalidCredentials (49)` | Bind DN or password rejected by server | Bind identity, rotated secret, account policy |
| `noSuchObject (32)` | Base DN/search base does not exist or suffix duplicated | `ContextSource.base`, search base, DIT tree |
| `insufficientAccessRights (50)` | Valid bind but missing permissions | ACLs, bind account, target attributes/subtree |
| Filter returns 0 results | Wrong OU/scope/filter, or no matching data yet | Effective base DN, filter, scope, and data |
| Read succeeds, write fails | Read-only account or schema/ACL error | Write privileges, object class, MUST attributes |
| Two environments differ | Different base, URL, or schema configuration | Endpoints, naming context, and profile config |

**Connecting successfully does not mean an operation is authorized.** For example, `app-reader` may be able to bind and search `ou=people` yet fail when modifying `mail` due to ACLs.

LDAP exceptions are typically translated by Spring LDAP into framework exception classes. When handling them, distinguish connectivity, authentication, naming, and permission errors rather than converting every case into "user not found".

### Recommended Diagnostic Flow

1. Verify URL, port, DNS, and server reachability from the application environment.
2. Verify the proper TLS mode, trusted certificates, and valid hostname.
3. Check bind identity and password securely; avoid printing passwords to logs or terminal history.
4. Confirm `ContextSource.base` and the query's search base; construct the expected full DN.
5. Test search scope and filter against a known test entry.
6. Inspect ACLs, schema, and time/size limits when queries succeed without returning expected results.
7. Only after reads are stable should you test authorized write operations in a test area.

## 12. Pooling and Timeouts: Configure After Correct Connection Setup

Under high load, an application may need to manage context and connection creation. JNDI has connection pooling mechanisms, and Spring LDAP provides pooling integrations depending on the library version; however, **pooling is not required for `LdapContextSource` to work**.

Practical notes:

- Verify URL, base, bind, and TLS before optimizing pooling.
- With StartTLS, be especially careful about pooling support; some JNDI pooling mechanisms are incompatible with connection upgrades or per-session TLS states.
- Never mix different bind identities/credentials in the same pool in a way that violates authentication boundaries.
- Configure connect and read timeouts according to your JNDI provider/LDAP stack capabilities, and adopt appropriate network error handling and retry policies.
- Monitor connection counts, timeouts, and authentication failures without exposing passwords or sensitive data in metrics/logs.

Do not blindly enable `setPooled(true)` just because request volume grows. Verify compatibility with TLS, authentication mechanisms, server behavior, library version, and realistic load.

## 13. Practice Exercise: Connecting and Explaining DNs

Suppose a test LDAP server is available at:

~~~text
URL:      ldaps://ldap.lab.example.org:636
Tree:     dc=lab,dc=example,dc=org
OU:       ou=people,dc=lab,dc=example,dc=org
Service:  cn=reader,ou=services,dc=lab,dc=example,dc=org
Users:    uid=an,ou=people,dc=lab,dc=example,dc=org
          uid=binh,ou=people,dc=lab,dc=example,dc=org
~~~

The service account has **read** permission on the people OU. Learners should only use the assigned test server and credentials; never use production administrative accounts.

### Tasks

1. Write a Spring Boot configuration using `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` (with the password read from an environment variable).
2. When `ContextSource.base = dc=lab,dc=example,dc=org`, which search base searches only under the people OU?
3. If `ContextSource.base` is changed to `ou=people,dc=lab,dc=example,dc=org`, which search base points directly to that OU?
4. If the service account's user DN lives under `ou=services`, does the user DN need to change when `base` changes from the naming context to `ou=people`?
5. Why is querying LDAP over an unencrypted non-TLS connection inappropriate when sending passwords via simple bind?
6. Describe at least three causes that can lead to "bind succeeds, but search returns empty".

### Suggested Answers

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.lab.example.org:636
    base: dc=lab,dc=example,dc=org
    username: cn=reader,ou=services,dc=lab,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

| Question | Answer |
| --- | --- |
| 2 | Search base `ou=people` |
| 3 | Search base `""` (empty relative DN within the new base context) |
| 4 | Do not change the user DN just because the operation base changed; the bind identity remains the service account identity unless the account/config itself actually changed |
| 5 | Simple-bind passwords are not adequately protected if transport is unencrypted; use LDAPS/StartTLS with certificate verification |
| 6 | Wrong search base, insufficient scope depth, filter mismatch, restrictive ACLs, no matching entries, or server-imposed limits |

### Additional Verification Exercise

Create two test configurations pointing to **the same people OU**:

~~~text
Configuration A:
  ContextSource base: dc=lab,dc=example,dc=org
  Query search base:  ou=people

Configuration B:
  ContextSource base: ou=people,dc=lab,dc=example,dc=org
  Query search base:  ""

Effective search base in both:
ou=people,dc=lab,dc=example,dc=org
~~~

Run the same `(objectClass=inetOrgPerson)` filter and scope using an account with read access. If the results differ, inspect environment and server settings further rather than immediately blaming or editing the filter.

## 14. Key Takeaways

- `LdapContextSource` bridges Spring LDAP and JNDI, supplying contexts so `LdapTemplate` or LDAP access APIs can execute operations.
- **URL** identifies the LDAP endpoint and connection mode; **base** sets the root for interpreting operation DNs; **user DN/password** binds with the chosen identity.
- `base` is combined per DN semantics with a query's **relative search base**; avoid duplicating suffixes and do not confuse an empty search base with Root DSE when `base` is non-empty.
- The application's bind account is distinct from the user logging in. Effective permissions are enforced by server ACLs; applications should only be granted necessary privileges.
- You can use **Spring Boot `spring.ldap.*`** or declare `LdapContextSource`/`LdapTemplate` beans directly. Keep track of which beans are injected.
- Use **LDAPS or StartTLS** with verified certificates, manage passwords in a secret store, and verify timeouts and pooling against your infrastructure before production use.
- Test with a read-only query having explicit base/scope/filter before implementing write operations or user authentication.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Boot LDAP Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4513 – LDAP: Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
