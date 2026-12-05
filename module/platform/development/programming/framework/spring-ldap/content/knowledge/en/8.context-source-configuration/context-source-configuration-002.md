# Bind DN, Bind Password, and Authentication When Creating a Context

A Spring LDAP application may know the exact URL of the LDAP server yet still fail to read the directory because the **bind DN is wrong**, the **password has changed**, or the **connection account lacks permissions**. These issues appear at the boundary between `ContextSource` configuration, JNDI context creation, and the authentication (*bind*) operation performed by the LDAP server.

This lesson is part of the **ContextSource Configuration** chapter of SPRING_LDAP. The focus is on the role of `bind DN` and `bind password`, when those credentials are used for authentication, and how to test the access path safely. Examples use `LdapContextSource`, `LdapTemplate`, the Spring LDAP query builder, and a test HR directory. These concepts are also useful when moving to `LdapClient` or ODM, because those APIs still rely on an identity authorized to access LDAP.

## 1. What is bind and why is it needed?

In LDAP, **bind** is the operation that establishes the authenticated identity on an LDAP connection. With *simple bind*, the client sends an authentication identifier and password; the server verifies them and attaches the corresponding authentication state to the connection. The server uses the authenticated identity and access policy to decide whether subsequent operations are allowed.

Example directory:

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

An HR management application typically runs searches using the service account `cn=app-reader,ou=services,dc=example,dc=org`. This account can be granted **read-only** permission for users under `ou=people` without permission to update passwords or delete entries.

| Concept | Example | Meaning |
| --- | --- | --- |
| **Bind DN** | `cn=app-reader,ou=services,dc=example,dc=org` | The identity the application uses to authenticate the LDAP connection |
| **Bind password** | Secret issued to `app-reader` | Credential used to prove the bind identity |
| **Base DN** | `dc=example,dc=org` | Root that Spring LDAP uses to resolve relative operation DNs |
| **Search base** | `ou=people` | Branch where a search starts, relative to the `ContextSource` base |
| **End user** | `uid=an,ou=people,dc=example,dc=org` | Person logging into the application; may be authenticated with a separate bind |
| **ACL** | App reader only has permission to read certain attributes | Server-side rules controlling which operations the bound identity may perform |

**Bind DN is not the search base**: the service account DN points to the authentication identity, whereas the `ContextSource` base is the naming root for operations. These two DNs can reside in different branches, as shown in the example.

Also distinguish the protocol “LDAP bind” from `ldapTemplate.bind(...)` in the Spring LDAP API: `LdapTemplate`'s `bind(...)` method is used to **create an LDAP entry**, not to authenticate a user with a password.

## 2. Flow from service to LDAP authentication

When a service invokes a read operation through `LdapTemplate`, Spring LDAP uses `ContextSource` to obtain an appropriate context. `LdapContextSource` creates a JNDI context using the configured URL and security credentials; the JNDI provider uses the LDAP connection to perform the bind and the subsequent command.

~~~mermaid
sequenceDiagram
    participant S as Service
    participant T as LdapTemplate
    participant C as LdapContextSource
    participant J as JNDI LDAP provider
    participant L as LDAP server
    S->>T: search(query, mapper)
    T->>C: getReadOnlyContext()
    C->>J: Create/acquire DirContext with bind config
    J->>L: TLS connect and simple bind when needed
    L-->>J: Bind succeeded or LDAP error
    J-->>C: DirContext ready
    C-->>T: DirContext
    T->>J: LDAP search
    J->>L: SearchRequest(base, filter, scope)
    L-->>J: Results per schema and ACL
    J-->>T: SearchResult
    T-->>S: Mapped data
    Note over T,J: Template manages closing/returning context after operation
~~~

The diagram illustrates the **logical flow**. Exactly when sockets are opened, physical binds are performed, or connections are reused depends on the JNDI provider, pooling configuration, and connection mechanism. Do not assume every `search(...)` call opens a new TCP connection, or that as soon as Spring creates the `LdapContextSource` bean, the server has already accepted the bind.

### Two moments easily confused

**1. Initializing the `LdapContextSource` bean:** Spring reads the URL, base DN, user DN, and password, and prepares the configuration object. Most configurations can be initialized without actually reaching the LDAP server. Successful Spring startup **does not by itself prove that credentials are valid**.

**2. Acquiring and using an LDAP context:** when `LdapTemplate` or another client requests a context, the JNDI provider actually needs a connection, authentication, and execution of the LDAP operation. Errors such as wrong password, unreachable server, or TLS issues may surface at this point. With some providers, the connection may be initialized or checked lazily on the first operation.

If you want to detect errors immediately at deployment time, you need an intentional **startup readiness check**, such as a lightweight read query on an authorized branch. Do not rely on bean instantiation to guarantee the application is ready to serve LDAP queries.

## 3. Configuring `LdapContextSource` with bind DN and password

`LdapContextSource` is the commonly used `ContextSource` implementation in Spring LDAP, allowing you to declare the endpoint, base DN, and default credentials.

Spring Java Configuration example:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfig {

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

Corresponding configuration:

~~~yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=app-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

Where:

- `setUrl(...)`: sets the connection address. `ldaps://` uses TLS from the outset; `ldap://` requires StartTLS configuration if you want to upgrade to a secure connection.
- `setBase(...)`: sets the base DN for relative operations; for instance, a query for `ou=people` is resolved under `dc=example,dc=org`.
- `setUserDn(...)`: sets the default bind identity. The usual value is the **full DN** of the service account; do not automatically append the query's `base` to the bind DN.
- `setPassword(...)`: provides the password of **that exact bind account**.

Spring manages the bean lifecycle and executes the necessary initialization steps of `LdapContextSource`. If you instantiate this object manually outside the Spring container, you must ensure lifecycle/initialization is handled properly before use.

With a Spring Boot version that supports LDAP auto-configuration, you can use the built-in properties:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

A key naming difference worth remembering: **Boot configuration** uses `spring.ldap.username`; the **`LdapContextSource` API** uses `setUserDn(...)`. Both describe the authentication identity, but you should not mix the two configuration paths or create multiple `ContextSource` beans without clearly specifying which bean gets injected.

## 4. What does a valid bind DN look like?

For an LDAP server using standard schemas and DN naming, a bind DN might look like:

~~~text
cn=app-reader,ou=services,dc=example,dc=org
~~~

Where:

- `cn=app-reader`: RDN of the service account entry;
- `ou=services`: branch containing the account;
- `dc=example,dc=org`: suffix/naming context in the example.

To authenticate, the DN or bind identifier format supported by the server must point to a valid identity, and the password must be correct. The mere existence of an entry is not enough to conclude the account is allowed to bind: server policy may lock the account, disallow an authentication method, restrict hours, or apply other security conditions.

Some servers such as Active Directory may allow bind identifiers other than a standard DN, such as UPN format, depending on configuration. Do not assume all LDAP servers permit similar identifier forms. In guides covering multiple LDAP servers, a **full DN accepted by the server** is the clearest choice.

### Why not use a relative DN for the bind DN?

If `ContextSource.base=dc=example,dc=org`, a search base of `ou=people` is processed relative to the base. However, the service account's bind DN is the **authentication identity for creating the context**, not a search starting point: the example still needs `cn=app-reader,ou=services,dc=example,dc=org`.

An incorrect configuration such as:

~~~text
ContextSource base: dc=example,dc=org
Bind user DN:      cn=app-reader,ou=services
~~~

should not be assumed to always be automatically expanded into a full DN. Use the exact bind identity format required by the server and the `ContextSource` API.

**Distinguishing two errors:**

- **Wrong bind DN:** the server cannot authenticate the identity, typically reporting a credential/authentication error.
- **Wrong search base:** the bind may succeed completely, while the search operation goes to a nonexistent branch or returns no results.

Changing `spring.ldap.base` to “fix” a wrong password usually does not address the real cause.

## 5. Bind password and credential security

The service account's bind password is a **secret**. Do not embed real values in code examples, configuration files committed to Git, CI logs, or easily exposed JVM arguments.

Example value in YAML:

~~~yaml
spring:
  ldap:
    password: ${LDAP_BIND_PASSWORD}
~~~

`${LDAP_BIND_PASSWORD}` is a Spring configuration reference to an environment variable or appropriate configuration source. This variable must be provided when running the application. If missing, how the application responds depends on configuration binding and validation mechanisms; validate early instead of letting the application run with unexpected credentials.

**Operational principles:**

1. Create a dedicated service account and grant **least privilege** for only the required scope and attributes.
2. Read the password from a secret manager or managed secret source; restrict read access to this value.
3. Use **LDAPS/StartTLS with certificate verification** before transmitting a simple bind password.
4. Establish a **rotation** process: change the secret on the server, update the application, and properly refresh old contexts/connections.
5. Never write passwords, the full JNDI environment, or URLs containing credentials to logs, error responses, or metrics.
6. Across multiple environments, do not share production service account passwords with test environments.
7. Handle authentication errors without exposing sensitive data or revealing too much about the account.

When incident observability is needed, log the operation, allowed endpoint, correlation ID, error category, and appropriate LDAP result code; avoid logging password values, user authentication tokens, or unnecessary personal data.

## 6. Authentication when acquiring a context: `getReadOnlyContext` and `getReadWriteContext`

The `ContextSource` interface in Spring LDAP provides methods to acquire a context for operations:

- `getReadOnlyContext()`: provides a context according to configuration for read operations.
- `getReadWriteContext()`: provides a context for performing write operations.
- `getContext(String principal, String credentials)`: acquires a context with the specified credentials instead of the default bind configuration, commonly used when authenticating another identity.

**The names `ReadOnly` and `ReadWrite` do not themselves grant or revoke permissions on the LDAP server.** The server enforces ACLs on the actual bound identity; a read-oriented context does not mean the account can read everything, and a write-oriented context does not turn a read-only account into an administrator.

Normally `LdapTemplate` acquires the appropriate context and then closes or returns it to the pool according to the configured mechanism. If the application calls `ContextSource.getContext(...)` directly, the application itself is responsible for closing `DirContext` to avoid resource leaks.

Example illustrating direct context acquisition:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public final class DirectoryConnectionProbe {

    private final ContextSource contextSource;

    public DirectoryConnectionProbe(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void verifyServiceContext() throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            // Perform a small lookup/search on a test entry with read permission
            // to verify both connectivity and access permissions.
        } finally {
            context.close();
        }
    }
}
~~~

This snippet demonstrates context lifecycle management, but **does not yet perform a read command** in the `try` block. Merely creating a context may not prove the full search path works, depending on when the provider executes the connection/bind. In real applications, `LdapTemplate` is more convenient for testing queries and managing resources.

### Why not create a new context in every controller?

A controller should not create a new `LdapContextSource` on every incoming HTTP request. That duplicates configuration, makes timeouts, pooling, and lifecycle hard to control, and causes credentials to pass through more layers than necessary. It is better to inject an `LdapTemplate` or an LDAP service already configured in the Spring container.

## 7. Application bind and end-user authentication are two different things

A login for employee An typically involves two logical steps:

1. The application uses the **service bind** to look up An's entry by a login attribute such as `uid=an`.
2. If the system chooses to authenticate via LDAP bind, the application attempts to authenticate **An's identity** with the password An entered, returning success or failure based on the server response.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant L as LDAP server
    U->>A: uid and password
    A->>L: Service bind then search uid (safe filter)
    L-->>A: User DN if search is permitted
    A->>L: Authenticate using user bind DN and entered password
    L-->>A: Authentication result
    A-->>U: Login result per application policy
~~~

Configuring the service bind DN/password **does not mean** the application has authenticated user An. Conversely, an end user's password must **never overwrite** the password of the shared `LdapContextSource`.

### Using `LdapTemplate.authenticate(...)`

When a project uses Spring LDAP's authentication mechanism, you can find the user via a query and request credential verification:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryAuthenticationService {

    private final LdapTemplate ldapTemplate;

    public DirectoryAuthenticationService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean authenticate(String username, String password) {
        if (username == null || username.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        return ldapTemplate.authenticate(query, password);
    }
}
~~~

Assuming `ContextSource.base=dc=example,dc=org`, the query searches for `uid` under `ou=people`. Spring LDAP uses the appropriate authentication mechanism to check the password against the found user DN. The query builder ensures the `username` value cannot turn into LDAP filter syntax.

At the real HTTP layer, you also need to handle TLS between client and application, login attempt rate limiting, account policies, safe logging, not-found/duplicate user cases, and the exception difference between a wrong password and a connection error. Depending on the Spring LDAP version and configuration, exact exception behavior must be verified. If the application uses Spring Security LDAP, place authentication logic in the appropriate security component instead of rebuilding an entire login system from scratch.

**Do not authenticate passwords using an LDAP search filter**, such as constructing `(userPassword=...)`. The password attribute may not be readable or may not store plaintext passwords, and filter comparison is not a reliable standard LDAP authentication mechanism.

### Warning about contexts holding user identities

When calling `getContext(userDn, userPassword)` manually to attempt a bind, you must **close the context in all cases**, even when an exception occurs. Never place a context authenticated as one user into a singleton bean or a pool shared with other users; otherwise, subsequent operations risk running under the wrong identity.

## 8. Common error codes: authentication failure vs. insufficient permissions

When connecting to LDAP, failures can happen at multiple layers:

| Situation | Common symptom | Distinguishing the cause |
| --- | --- | --- |
| Server unreachable | Timeout, connection refused, name resolution | URL, port, DNS, firewall, server down |
| TLS cannot be established | Handshake/certificate/hostname error | Truststore, CA, hostname, LDAPS/StartTLS |
| Wrong bind DN/password | `invalidCredentials (49)` | Credentials or account policy |
| Server requires stronger auth | `strongerAuthRequired (8)` or security policy error | Bind/TLS mechanism required by server |
| Bind succeeded but read denied | `insufficientAccessRights (50)` | ACL or restricted attribute |
| Bind succeeded but search base missing | `noSuchObject (32)` | Wrong base DN/OU, duplicated suffix |
| Valid query but user not found | 0 results or server-dependent error | Filter, search scope, ACL, data, limits |
| Attempted write to read-only branch | `insufficientAccessRights (50)` | Write permission, not wrong password |
| Creating entry missing MUST attribute | `objectClassViolation (65)` | Object class schema, not service bind error |

The same underlying condition may be represented differently depending on the server vendor and policy; for example, a locked or expired account may still result in an invalid credentials message. Do not rely on vendor-specific detailed error text to build authentication logic across all systems.

In Java, JNDI throws the corresponding exception and Spring LDAP usually translates it into its own exception hierarchy. For messages shown to end users, keep wording sufficiently generic (“Unable to authenticate” or an appropriate business message). For internal investigation, use error codes and types stripped of sensitive information.

## 9. Verifying bind and permissions with a small read operation

To test a service account's credentials, run a **lightweight read** instead of modifying real entries. For example:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class ServiceBindProbe {

    private final LdapTemplate ldapTemplate;

    public ServiceBindProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findKnownUsers() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("an");

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("cn").get());
    }
}
~~~

This test can prove several things: the endpoint/TLS works, the service bind is accepted, the base DN is correct, the account has read permission, and mapping receives the `cn` attribute. However, **0 results do not automatically mean a wrong password**: `uid=an` might not exist, might reside under another OU, or might not be visible through ACLs/filters.

To verify permissions, use a **test entry known to exist**, with a bind identity and OU approved by the administrator. Do not “scan broadly” across a production directory just to check connectivity.

### Readiness and health checks

You can build a read-only readiness check against a test area; when LDAP is unavailable, the system records that the LDAP dependency is not ready. However, avoid having every probe from a monitoring system trigger an expensive subtree search. Use timeouts, a reasonable frequency, distinguish temporary LDAP failures from the application being completely down, and never log credentials.

## 10. How do TLS, timeouts, and pooling affect bind?

### TLS: protecting credentials

**Simple bind transmits credentials over the LDAP channel**; if `ldap://` is used without StartTLS enabled, sensitive information may be unprotected on the wire. For production, use `ldaps://` or properly configured StartTLS with certificate and hostname verification.

Do not work around certificate errors by disabling hostname/CA verification, because an encrypted connection alone is not enough to guarantee you are talking to the right LDAP server.

### Timeouts: avoiding hanging too long when acquiring a context

When DNS, the network, or the server experiences issues, acquiring a context/bind and searching can become slow. Configure connect and read timeouts according to the JNDI provider and business limits; do not assume every environment has sufficiently short defaults. In the application, define appropriate retry/backoff rules and distinguish retrying network errors from retrying a **wrong password**.

Do not run infinite retry loops with invalid credentials, as that can trigger account lockouts or worsen load on the LDAP server.

### Pooling: reusing connections per identity

A context or connection pool helps reduce the overhead of creating connections/binds across many operations. However, pooling requires careful consideration:

- **Identity:** never reuse a connection bound as user A for an operation on behalf of user B.
- **Rotation:** changing a service password requires refreshing connections/contexts using the old credentials; depending on the pool, connections must be invalidated or recycled.
- **TLS:** StartTLS and JNDI pooling mechanisms have compatibility limitations that must be verified; do not enable pooling arbitrarily.
- **Connection errors:** the pool must detect closed or invalid connections and validate them when appropriate.
- **Timeouts and sizing:** cap concurrent connections according to LDAP server capacity to avoid excessive load.

When an operation fails in an application with pooling enabled, do not jump to the conclusion “the newly entered password is wrong” without checking whether the pool is still holding an old context.

## 11. Common scenarios with bind DN/password

### Scenario A: wrong service password

- The application starts up and the `LdapContextSource` bean is created.
- The first search throws an `invalidCredentials` error.
- The query base and filter are still syntactically correct.

**How to handle:** check the provisioned secret, account status, and recent password changes. Do not “fix” the filter or open up ACL permissions before confirming whether the bind succeeded.

### Scenario B: bind succeeds but permissions are lacking

- The `app-reader` account uses valid credentials.
- Searching under `ou=people` succeeds, but `modifyAttributes(...)` is rejected.

**How to handle:** this is an **ACL/operation permission** issue. If the application does not need to write, keeping a read-only account is the right design. If writes are needed, coordinate with the administrator to grant narrow permissions for the specific branch/attributes rather than using a directory-wide admin account.

### Scenario C: wrong base DN

- The app binds successfully using `cn=app-reader,ou=services,dc=example,dc=org`.
- `ContextSource.base` is already `dc=example,dc=org`.
- The query still passes `ou=people,dc=example,dc=org` into the relative search base parameter.

**Consequence:** the base suffix is duplicated, which can cause `noSuchObject`. Set the search base to `ou=people` when the API operates relative to the configured base.

### Scenario D: new credentials but pool has not switched

- The administrator rotated the service account password.
- The secret manager has the new password, but contexts in the pool may still have been created from old credentials or remain on prior authenticated sessions.

**How to handle:** have an appropriate process to refresh runtime configuration and the pool/connections. Check both the current credentials, bind state, and connection reuse mechanism; do not assume from a single still-succeeding search that all contexts are using the new password.

### Scenario E: using user password in a search

- The application receives an employee's username and password.
- A developer wants to write `(&(uid=an)(userPassword=...))`.

**Flawed by design:** LDAP bind is the proper authentication mechanism; `userPassword` may be unreadable, hashed, or absent. Look up the DN using a safe filter and then use the LDAP authentication API or the corresponding Spring Security component.

## 12. Hands-on exercise: configure and verify bind

Assume a lab LDAP server (authorized for use) with:

~~~text
Server:       ldaps://ldap.lab.example.org:636
Naming base:  dc=lab,dc=example,dc=org
User OU:      ou=people,dc=lab,dc=example,dc=org
Service DN:   cn=reader,ou=services,dc=lab,dc=example,dc=org
Known user:   uid=an,ou=people,dc=lab,dc=example,dc=org
~~~

The service account `reader` has read permission for `uid` and `cn` under `ou=people`. `reader`'s password has been provisioned for the lab environment and is not stored in Git.

**Task 1 — Configuration:** write `application.yml` using Spring Boot LDAP properties, setting URL, base, and bind identity; read the password from an environment variable.

**Task 2 — Determine DN:** if `ContextSource.base` is `dc=lab,dc=example,dc=org`, which search base must the query use to search under `ou=people`?

**Task 3 — Find a known entry:** use `LdapQueryBuilder` to build the filter `uid=an` under the base from task 2; explain why a successful test proves more than bean initialization.

**Task 4 — Explain errors:** predict the difference between `invalidCredentials (49)` and `insufficientAccessRights (50)`.

**Task 5 — Rotation:** describe safe steps to handle when the service password changes while the application still holds an old connection pool.

**Task 6 — Security:** why can't `LdapTemplate.search(...)` with `(userPassword=...)` be used instead of binding with user credentials?

### Reference Answers

**1. Boot configuration:**

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.lab.example.org:636
    base: dc=lab,dc=example,dc=org
    username: cn=reader,ou=services,dc=lab,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

**2.** Relative search base: `ou=people`. Full base on the server is `ou=people,dc=lab,dc=example,dc=org`.

**3.** The query can use `LdapQueryBuilder.query().base("ou=people").where("uid").is("an")`; a successful result against an entry known to exist verifies connectivity, credentials, base, filter, and read permissions together. Bean initialization alone does not verify all of those.

**4.** `49` typically relates to credential authentication; `50` typically relates to authorization for a specific operation after a bind identity exists. Do not treat the two error codes as the same.

**5.** Update the secret per procedure, refresh runtime configuration and managed pools/contexts, verify the new connection with a safe read operation, monitor errors, and ensure no secrets leak in logs. Pay attention to the ordering of password change, configuration rollout, and transition-window policy.

**6.** A search filter compares data attributes, not LDAP authentication. The password field may be hidden or hashed; credential verification should go through bind/authentication APIs and a trusted TLS connection.

### Self-assessment questions

| Question | Short answer |
| --- | --- |
| Does successful creation of the `LdapContextSource` bean prove the password is correct? | No; it must be verified in an actual LDAP operation |
| Does `ContextSource.base` determine the bind identity? | No; bind DN is separate authentication info |
| Does `getReadWriteContext()` automatically elevate write permissions? | No; server ACLs decide |
| Is `ldapTemplate.bind(...)` used for user login? | No; that API creates entries |
| Can the service account's bind DN replace the user DN when checking a user's password? | No; these are two different identities |
| Should JNDI pooling be enabled by default for every StartTLS setup? | No; check compatibility and lifecycle |
| What must be done after rotating the service password? | Refresh the runtime secret and connections/contexts per configured strategy |

## 13. Checklist before moving configuration to production

- [ ] LDAP URL has the right endpoint, DNS, and port; LDAPS or StartTLS is configured with **certificate verification**.
- [ ] Base DN matches the naming context and the OUs the application needs to access.
- [ ] Bind DN is a service identity accepted by the LDAP server, separate from the search base.
- [ ] Bind password is supplied via a secret management mechanism with a rotation process.
- [ ] ACLs grant only necessary permissions; read and write operations are clearly separated.
- [ ] There is a lightweight, reliable probe query with a timeout to verify readiness.
- [ ] If pooling is used, identity handling, connection limits, and context refresh mechanisms are verified.
- [ ] End-user authentication flows use proper bind/authentication APIs, without comparing passwords in filters.
- [ ] Logs and health checks do not disclose credentials or sensitive LDAP data.

## 14. Takeaways

- **Bind DN and bind password** are the credentials `LdapContextSource` uses to acquire an authenticated context for LDAP operations. **Base DN** is the naming root for operations, not the bind identity.
- **Bean initialization does not equal a successful bind.** Actual authentication/connection may occur when acquiring or using a context; pooling can alter how often physical connections are created.
- **Service bind** is for application queries; **user bind** is for authenticating end users. Never mix credentials or use a `userPassword` filter as a login mechanism.
- Use `LdapTemplate` to manage operations and context lifecycle. Distinguish `ldapTemplate.bind(...)` (creating an entry) from **LDAP protocol bind** (authentication).
- Protect simple bind with certificate-verified LDAPS/StartTLS, manage secrets and rotation, set timeouts, design controlled pooling, and test permissions on a lab directory before operating.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Boot – LDAP application properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
