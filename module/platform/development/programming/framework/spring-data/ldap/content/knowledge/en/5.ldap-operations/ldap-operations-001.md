# Protocol-Level Bind and Unbind for Managing Authentication Sessions

In LDAP, **Bind** is the operation that establishes the client's identity on an **LDAP connection**, while **Unbind** is the message notifying the termination of that connection. Understanding these two operations helps a Spring Data LDAP application authenticate users properly, distinguish service account permissions from user permissions, and manage connection resources safely.

## 1. Learning Objectives and Context

After this lesson, you will be able to:

- Describe `BindRequest`, `BindResponse`, and `UnbindRequest` at the LDAPv3 protocol level.
- Distinguish Anonymous Bind, Simple Bind, SASL Bind, and Rebind; explain how authentication state is bound to a connection.
- Explain why Unbind has no response and differs from invalidating an HTTP login session.
- Apply the authentication flow via `LdapTemplate` or `LdapContextSource`; close contexts properly and avoid exposing credentials.
- Recognize risks when using unencrypted LDAP, empty passwords, string-concatenated search filters, and connections reused with the wrong identity.

Suppose an enterprise directory has the following entry tree (DIT):

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan,ou=people,dc=example,dc=org
│   └── uid=minh,ou=people,dc=example,dc=org
└── ou=service
    └── cn=svc-reader,ou=service,dc=example,dc=org
~~~

Each entry has a **DN** (Distinguished Name) identifying its position in the tree, such as `uid=lan,ou=people,dc=example,dc=org`. Attributes such as `uid`, `cn`, `objectClass`, and schema constraints help the application locate an entry, but **finding an entry does not mean the user has been authenticated**. Authentication requires an appropriate Bind step.

## 2. What Is Bind at the Protocol Level?

LDAPv3 exchanges `LDAPMessage` messages over a connection with the directory server. When the client sends a **BindRequest**, the server attempts authentication according to the declared mechanism and then sends a **BindResponse**.

Key fields:

| Component | Role |
| --- | --- |
| `messageID` | Correlation ID for messages within a connection; `BindResponse` uses the same `messageID`. |
| `version` | Protocol version; in modern examples, this is LDAPv3 (value 3). |
| `name` | DN of the identity requesting Bind; may be empty in anonymous cases or certain SASL mechanisms. |
| `authentication` | Authentication mechanism: `simple` (password) or `sasl` (mechanism and authentication data). |
| `resultCode` of BindResponse | Indicates the result, e.g., `success` (0), `invalidCredentials` (49), `strongAuthRequired` (8). |

Illustration of the logical content of the messages; this is not directly executable LDAP command syntax:

~~~text
BindRequest {
  messageID: 1,
  version: 3,
  name: "uid=lan,ou=people,dc=example,dc=org",
  authentication: simple("<password must not be logged>")
}

BindResponse {
  messageID: 1,
  resultCode: success (0)
}
~~~

Once Bind succeeds, subsequent operations on **this same connection** (Search, Compare, Add, Modify, Delete, ...) are authorization-checked against the authenticated identity and the server's policy. LDAP does not issue a "session token" that automatically works across all other connections: each connection needs its own authentication context. A new connection does not implicitly inherit a previous Bind.

### Identity State on a Connection

| Event | State/Meaning |
| --- | --- |
| Just connected, not yet authenticated | Usually in an anonymous context; the server may forbid unauthorized operations. |
| Bind succeeds with user DN | The connection is authenticated as that user. |
| Bind succeeds with service account | The connection performs operations with the permissions of the service account. |
| Bind fails | The post-Bind authentication state is not preserved as the previously authenticated identity; in LDAPv3, when processing a Bind, the connection transitions to an anonymous state if authentication fails. |
| Send Bind again (Rebind) | The client requests to re-establish an identity on the same connection; must comply with rules for handling pending operations. |
| Send UnbindRequest and close connection | Terminates the authentication context of that connection. |

**Key takeaway:** Bind is a **connection-level** operation, not a per-entry operation. Do not use a connection bound as user A to perform work assuming user B's permissions, especially when configuring connection pooling.

## 3. Common Ways to Bind

### 3.1. Anonymous Bind

A client may request anonymous access; in Simple Bind, an empty DN and an empty password represent the anonymous case. Directory servers usually heavily restrict the permissions of this identity. Applications should not treat a `success` response from an anonymous Bind as proof that a user has logged in.

### 3.2. Simple Bind

The client sends a DN and password for the server to verify. High-level flow:

1. Determine the DN to authenticate, for example from the `uid` attribute after searching with a service account.
2. Send `BindRequest` with the corresponding DN and password **over a TLS-protected channel**.
3. Consider login successful only when `BindResponse` returns a success result and the bound identity is indeed the identity to be authenticated.

**Empty password pitfall:** Under the LDAP Simple Bind model, a non-empty DN with an empty password may be processed by the server as **unauthenticated authentication**: the server returns `success` while actually granting anonymous privileges. Therefore, the application must reject empty passwords **before calling Bind**, and must not rely solely on `success` to infer that the user is authenticated. It is also necessary to distinguish the case where both the DN and password are empty (anonymous).

### 3.3. SASL Bind

SASL is an authentication framework that can use mechanisms such as GSSAPI or EXTERNAL, depending on the server and infrastructure. Unlike Simple Bind, some SASL mechanisms require **multiple rounds** of BindRequest/BindResponse exchanges; the server may return `saslBindInProgress` (14) and challenge data before completion. SASL does not mean all mechanisms automatically encrypt the connection: channel security requirements and mechanism configuration must be checked separately.

### 3.4. Rebind

A client may send a new Bind on an already-used connection to switch the authentication context. When processing a new Bind, LDAPv3 has rules regarding operations still in flight and temporary authentication state. In typical applications, **using a separate connection/context for each user authentication** is easier to control than actively rebinding a shared connection.

## 4. Bind and Unbind in the Connection Lifecycle

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Java Application
    participant Server as LDAP Server
    App->>Server: Open TCP connection, establish TLS
    App->>Server: BindRequest (DN, auth mechanism)
    Server-->>App: BindResponse (success)
    App->>Server: SearchRequest (base DN, filter)
    Server-->>App: SearchResultEntry / SearchResultDone
    App->>Server: UnbindRequest
    Note over App,Server: No UnbindResponse
    Note over App,Server: Connection is terminated
~~~

**UnbindRequest** is an LDAPv3 operation with tag `[APPLICATION 2]` and `NULL` payload; it **requires no re-authentication and has no UnbindResponse**. After sending Unbind, the client must not continue issuing commands on that connection; the server terminates handling of the connection. Unfinished operations may be aborted or receive no response, so the application must complete any necessary work before closing.

Three concepts need to be distinguished:

| Action | Meaning |
| --- | --- |
| LDAP Bind | Establishes the authentication context on the LDAP connection. |
| LDAP Unbind / closing connection | Terminates the connection and its associated authentication context. |
| Logging out of a web application | Invalidates the application's HTTP session, cookie, or token; requires a separate mechanism and is not performed by LDAP Unbind. |

When a Java application calls `DirContext.close()`, it releases the context's resources. Depending on the JNDI library, provider, and pooling mechanism, this operation **does not guarantee** that each call emits exactly one Unbind packet on the network: the underlying physical connection may be closed or returned to the pool. In Spring LDAP, borrowing and releasing contexts is usually managed by the framework; there is no need to manually issue `UnbindRequest` when using `LdapTemplate`.

## 5. Protecting Credentials Before Binding

Simple Bind can expose passwords if transmitted over plaintext LDAP. Therefore:

- Prefer **LDAPS** (for example `ldaps://ldap.example.org:636`) or connect to `ldap://...:389` and **complete StartTLS successfully before Bind**.
- Verify the certificate chain and hostname; do not disable TLS verification to "fix" connection errors.
- Manage service account passwords via a secret manager or environment variables; do not hardcode them in source code or logs.
- Block empty passwords and never include passwords in search filters, error messages, metric tags, or traces.
- Grant the account used for DN lookup only the minimum read permissions required; the Search permissions of the service account differ from the permissions of the newly bound user.
- Limit connection resources and timeouts; do not share a user-bound context across requests from different users.

**Note:** LDAPS and StartTLS are two ways to protect the transport channel. StartTLS must be negotiated and verified successfully **before** sending a Simple Bind; merely opening a connection on port 389 does not automatically encrypt data.

## 6. Performing Authentication in Spring Data LDAP

In Spring applications, `LdapTemplate` and Spring Data LDAP repositories usually abstract away raw LDAP packets. `LdapContextSource` manages context/connection creation; `LdapTemplate.authenticate(...)` helps look up the DN and then authenticate with the user's password. The example uses Spring Boot with `spring-boot-starter-data-ldap`.

### 6.1. Configuring the Service Account to Look Up Entries

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The `spring.ldap.username`/`password` values represent the **service account** identity used to perform necessary queries, not the account of the user logging in. Grant just enough read permissions to look up DNs and run the application with a valid truststore/TLS configuration.

### 6.2. Finding the DN and Authenticating with the User Password

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class LdapLoginService {
    private final LdapTemplate ldapTemplate;

    public LdapLoginService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean verifyCredentials(String uid, String password) {
        // Prevent Simple Bind with an empty password.
        if (uid == null || uid.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        // ou=people is resolved relative to base dc=example,dc=org.
        LdapQuery userQuery = LdapQueryBuilder.query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.authenticate(userQuery, password);
    }
}
~~~

Typical flow of the code above:

1. `LdapTemplate` uses the configured context to search for the entry with the matching `uid` under `ou=people`.
2. After determining the DN, the framework attempts authentication with the user's password (an appropriate Bind).
3. Returns the authentication result to the application and releases the context according to Spring LDAP's connection management mechanism.
4. The application decides whether to create an HTTP session/token; these application sessions have a lifecycle separate from the LDAP connection.

`LdapQueryBuilder.where("uid").is(uid)` helps build the LDAP filter and handles escaping of input values. Avoid manual string concatenation such as `"(uid=" + uid + ")"` because special characters entered by the user can alter the meaning of the filter. Ensure the identifying attribute has a uniqueness policy within the search scope; when multiple entries match, the application must define how to handle it rather than arbitrarily picking one person.

**Limitations of the example:** The method above demonstrates LDAP authentication and does not replace a full application login policy (rate limiting, MFA if required, role mapping, secure logging, HTTP sessions, and infrastructure error handling). In practice, distinguish invalid credential errors from directory/TLS unavailability errors; do not interpret every exception as "wrong password".

### 6.3. When Using a Context Directly, Close the Context

There are cases where you need to obtain a context directly to operate with the permissions of a specific DN:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.support.LdapContextSource;

public class UserContextExample {
    private final LdapContextSource contextSource;

    public UserContextExample(LdapContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void runAsUser(String userDn, String password) throws NamingException {
        if (userDn == null || userDn.isBlank()
                || password == null || password.isEmpty()) {
            throw new IllegalArgumentException("Missing DN or password");
        }

        DirContext context = contextSource.getContext(userDn, password);
        try {
            // JNDI operations here run within the bound context.
            // Only perform operations within userDn's permissions.
        } finally {
            context.close();
        }
    }
}
~~~

`getContext(userDn, password)` attempts to create an authenticated context using the provided DN and password; if authentication fails, the operation may throw an exception. The `finally` block ensures the context is closed even if operations inside raise an error. In typical Spring Data LDAP usage, prefer `LdapTemplate`/repository APIs so the framework handles resource lifecycles and exceptions consistently.

## 7. Common Mistakes

| Situation | Consequence | Resolution |
| --- | --- | --- |
| Simple Bind over `ldap://` without StartTLS | Passwords may travel across the network unencrypted. | Use LDAPS or StartTLS verified successfully before Bind. |
| Sending an empty password and trusting `success` | May result only in anonymous authentication. | Reject empty passwords at the application layer. |
| Treating service account Bind as user authentication | The user has not proven possession of their own password. | Look up the DN with the service account, then Bind to verify user credentials. |
| Directly concatenating strings to build an LDAP filter | Risk of LDAP filter injection or incorrect queries. | Use `LdapQueryBuilder` / safe escaping APIs. |
| Sharing a context bound to user A for user B | Risk of ACL checks under the wrong identity. | Use dedicated context lifecycles, configure pooling properly, and release resources. |
| Equating `DirContext.close()` with "application logout" | HTTP cookies/sessions may still remain active. | Handle web-layer logout separately. |
| Sending Unbind amid incomplete operations | Pending results may be lost. | Intentionally complete/cancel operations before closing the connection. |

## 8. Testing the Authentication Flow with a Directory

Use an LDAP test server with a schema and mock data, containing test entries under `ou=people`; do not use real passwords in test data. Minimum verification matrix:

| Case | Expected Result |
| --- | --- |
| `uid` exists, password correct, valid TLS | Bind succeeds; application confirms the correct identity. |
| `uid` exists, password incorrect | Bind fails, typically with `invalidCredentials` (49); no login session created. |
| Empty password | Application returns `false` before sending a user Bind. |
| `uid` does not exist | Does not authenticate; does not leak details enabling external account enumeration. |
| Service account lacks permission to search DN | Access/directory error is logged separately, not mislabeled as "incorrect user password". |
| TLS or certificate error | Do not fall back to sending a Simple Bind containing a password over a plaintext connection. |
| Multiple consecutive user logins | No identity/permission leakage across contexts; resources are released after the operation. |
| Closing context after operation | Do not reuse a closed context; if needed, inspect logs/server traces to understand whether the pool emits `UnbindRequest`. |

For protocol-level labs, you can enable LDAP tracing on the **test server** to observe the sequence `BindRequest → BindResponse → SearchRequest → ... → UnbindRequest`. Mask passwords and sensitive data in traces. If using pooling, change one configuration parameter at a time to observe the difference between "closing a context" and "closing a network connection".

## 9. Self-Check

1. Two LDAP requests use the same DN on two different connections: does a successful Bind on the first connection automatically authenticate the second connection? Why?
2. Why should a non-empty DN with an empty password be rejected even if a server returns a successful `BindResponse`?
3. In `LdapTemplate.authenticate(...)`, what role does the service account play and at which step is the user's password used?
4. After sending `UnbindRequest`, what kind of response should the client wait for? Why?
5. Does `DirContext.close()` always emit an `UnbindRequest` packet when connection pooling is enabled?
6. A user "logs out" of a website, yet the LDAP pool still holds active connections. Is this necessarily a bug, and what state must be cleared to log out of the website?

**Remember:** Bind authenticates the **LDAP connection**, Unbind terminates the **LDAP connection**, whereas application login state must be managed **separately**. With Spring Data LDAP, use `LdapTemplate` for common operations, validate inputs, and protect connections with TLS.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Bind Operation and Unbind Operation sections.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513) — Simple Bind, unauthenticated authentication, and security requirements.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, `ContextSource`, and authentication APIs.
