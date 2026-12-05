# AuthenticationException, InvalidDataAccessApiUsageException, and Bind Errors

When using **Spring LDAP**, the term *bind* appears in two different operations: **binding to authenticate an identity with the LDAP server** and **binding to add an entry to the directory tree**. They have different purposes, parameters, and error groups. Additionally, the class name `AuthenticationException` exists in JNDI, Spring LDAP, and Spring Security, whereas `InvalidDataAccessApiUsageException` belongs to the Spring DAO hierarchy. Looking only at the class name without checking its package easily leads to mishandling login errors, hiding connection outages, or retrying a write command that already succeeded.

This lesson belongs to the **Exception** chapter of the **SPRING_LDAP** module, focusing on classifying authentication errors and bind errors when using `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM, in relation to DNs, schemas, filters, TLS, pooling, and safe directory access testing.

After this lesson, learners will be able to:

- Distinguish `javax.naming.AuthenticationException`, `org.springframework.ldap.AuthenticationException`, `org.springframework.security.core.AuthenticationException`, and `org.springframework.dao.InvalidDataAccessApiUsageException`.
- Distinguish **authentication bind** (verifying principal/password) from `LdapTemplate.bind(...)` (creating an entry).
- Recognize LDAP codes such as `49`, `50`, `68`; determine whether an error stems from password, permissions, schema, DN, connection, or API misuse.
- Design error handling, responses, retries, and safe logging without confusing "login failed" with "LDAP is down".

## 1. Check the Exact Package Before Catching an Exception

### 1.1. Three Classes Named `AuthenticationException`

| Class | Source | Characteristics | When Encountered |
| --- | --- | --- | --- |
| `javax.naming.AuthenticationException` | JNDI / Java Naming and Directory Interface | **Checked exception**; extends `javax.naming.NamingException` | Code using `DirContext` directly, or the root cause created by the LDAP provider when bind fails |
| `org.springframework.ldap.AuthenticationException` | Spring LDAP | **Runtime exception**; extends `org.springframework.ldap.NamingException` | `ContextSource`, `LdapTemplate`, and Spring LDAP APIs translating JNDI errors |
| `org.springframework.security.core.AuthenticationException` | Spring Security | **Runtime exception**; parent class of authentication errors at the Security layer, e.g., `BadCredentialsException` | Filters, authentication managers/providers, Spring Security LDAP integration with the application |

The first two classes represent errors at the directory layer; the third is the error contract at the application's security authentication layer. A Spring LDAP `AuthenticationException` **is not automatically** a Spring Security `AuthenticationException`. Only when an integration component or application code performs the conversion does the Security layer receive the corresponding error type.

In Java, these imports cannot use the simple name `AuthenticationException` simultaneously in the same file:

```java
// These are two different types:
javax.naming.AuthenticationException jndiError;
org.springframework.ldap.AuthenticationException ldapError;

// And this is the third type, from Spring Security:
org.springframework.security.core.AuthenticationException securityError;
```

When tracing a stack trace, inspect the **fully qualified class name**, the active operation, and `cause`; do not draw conclusions from the short name `AuthenticationException` alone.

### 1.2. Where Does `InvalidDataAccessApiUsageException` Live?

`org.springframework.dao.InvalidDataAccessApiUsageException` is a subclass of `NonTransientDataAccessException`, belonging to **Spring DAO**'s `DataAccessException` hierarchy. It indicates that **the caller used the data access API in violation of its contract**, such as passing arguments that violate preconditions of a specific API/adapter.

Placed alongside the LDAP exception hierarchy:

```text
java.lang.Exception
└── javax.naming.NamingException                         (JNDI, checked)
    └── javax.naming.AuthenticationException

java.lang.RuntimeException
├── org.springframework.core.NestedRuntimeException
│   ├── org.springframework.ldap.NamingException
│   │   ├── org.springframework.ldap.AuthenticationException
│   │   ├── org.springframework.ldap.NameNotFoundException
│   │   ├── org.springframework.ldap.CommunicationException
│   │   └── ...
│   └── org.springframework.dao.DataAccessException
│       └── NonTransientDataAccessException
│           └── InvalidDataAccessApiUsageException
└── org.springframework.security.core.AuthenticationException
    └── BadCredentialsException
```

The diagram shows that **`org.springframework.ldap.AuthenticationException` is not a subclass of `DataAccessException`**. Therefore, the following snippet is not a general bind error handler:

```java
try {
    ldapTemplate.lookup("uid=an,ou=people");
} catch (org.springframework.dao.InvalidDataAccessApiUsageException ex) {
    // Cannot catch standard org.springframework.ldap.AuthenticationException
    // or org.springframework.ldap.CommunicationException.
}
```

**Rule:** if the current API uses Spring LDAP directly, prefer exceptions in `org.springframework.ldap.*`. Only catch `InvalidDataAccessApiUsageException` when a component actually throws it (such as a custom DAO adapter written by the application or a Spring Data API with that contract). Never assume LDAP error `49` is "invalid data access API usage".

## 2. Two Meanings of "Bind" in LDAP

| Criterion | Bind for **Authentication** | Bind for **Entry Creation** |
| --- | --- | --- |
| Goal | Establish an identity for the LDAP connection | Add a new entry to the directory tree |
| LDAP Protocol | **BindRequest** | **AddRequest** |
| Primary Arguments | Principal/bind DN, credentials, authentication mechanism | New DN, objectClass, attributes |
| Common APIs | `ContextSource.getContext(principal, credentials)`; `LdapTemplate.authenticate(...)` | `LdapTemplate.bind(dn, obj, attrs)` |
| Success | Server accepts the identity or `authenticate(...)` returns `true` | Entry is created at the specified DN |
| Typical Errors | `AuthenticationException`; bind method error; TLS/network | `NameAlreadyBoundException`; `SchemaViolationException`; `NoPermissionException`; DN error |

> The method name `LdapTemplate.bind(...)` can be misleading: it creates an entry via LDAP Add and is **not used to verify user passwords**. Conversely, an authentication bind can happen when initializing `ContextSource` or when searching/verifying users, even if the application never calls a method named `bind`.

### 2.1. Typical Login Flow

```text
Client sends username + password
                 │
                 ▼
Application rejects empty password, validates input
                 │
                 ▼
Search connection using service account (if using search-before-bind)
                 │
                 ▼
Find user DN with an escaped filter
                 │
                 ▼
Attempt authentication bind with user DN + password
            ┌────┴─────┐
          Valid       Invalid
            │            │
      Authentication   Authentication
       succeeded       failed (generic message)
```

This outcome also depends on account policies, search permissions, TLS, and connection health. **Failing to find a DN** does not necessarily prove a wrong password: the service account might not see the entry due to ACLs, or the search base/filter might be misconfigured.

### 2.2. Entry Creation Flow

```text
Service with write permission to OU
             │
             ▼
Build relative DN + objectClass + attributes
             │
             ▼
LdapTemplate.bind(dn, null, attrs)
             │
             ▼
Server processes LDAP AddRequest
       ┌─────┼───────────┐
       │     │           │
    Success DN already  Schema / ACL /
             exists     invalid parent DN
```

When `bind(...)` for entry creation is rejected, the error is usually a **data constraint, DN, or permission issue**, not a wrong password for the new user. If the service account already failed to authenticate when opening the connection, the Add request does not even reach schema validation.

## 3. `AuthenticationException` and Authentication Bind Errors

### 3.1. LDAP Result Code `49`: Invalid Credentials

An LDAP server usually returns code `49` when a bind is rejected; JNDI typically maps it to `javax.naming.AuthenticationException`, and Spring LDAP translates it to `org.springframework.ldap.AuthenticationException`. However, *invalid credentials* does not always strictly mean "wrong password entered".

Possible causes include:

- Incorrect bind DN or credentials.
- Account is locked, disabled, expired, or restricted by server login policy.
- Identity configuration points to the wrong OU/DN, or a service account is binding with an outdated secret.
- Some servers such as Active Directory include vendor-specific diagnostic subcodes for account status. **These subcodes are not part of the standard LDAP specification** and should not be exposed verbatim in public APIs.

Classification should rely on the **bind context**:

| Context | When Encountering `AuthenticationException` | Handling Approach |
| --- | --- | --- |
| End-user bind to verify password | Authentication attempt failed | Return a neutral response without revealing whether the account exists |
| Service account bind to search/update | Infrastructure secret or DN configuration has an issue | Alert operations, update config/secret; do not blame the end user |
| Bind occurring inside Spring Security LDAP | Provider may translate the error to a Security exception | Check the exception type at the authentication manager boundary and response policy |

Code `49` **should not be retried repeatedly** with the same username/password: it cannot fix invalid credentials and may trigger account lockouts or waste load.

### 3.2. Other Authentication-Related Exceptions

| Spring LDAP Class / Error Group | Common LDAP Code | Operational Meaning |
| --- | --- | --- |
| `AuthenticationException` | `49` | Credentials or account policy caused bind failure |
| `AuthenticationNotSupportedException` | `7`, `8`, `13`, `48` depending on scenario/provider | Authentication method not supported; stronger auth or protected channel required |
| `CommunicationException` | Not necessarily an LDAP code | Socket, DNS, TLS error, closed connection; server response may not have arrived |
| `ServiceUnavailableException` | `51` or `52` when returned by server | Server busy or unavailable |
| `NameNotFoundException` | `32` | DN/search base does not exist; not synonymous with wrong password |
| `NoPermissionException` | `50` | Bind may have succeeded, but the current identity lacks permission to search/read/modify |
| `InvalidNameException` | `34` | Malformed DN syntax; bug in DN construction or input data |

These mappings are **typical** and may vary by server, provider, and failure stage. For example, an untrusted TLS certificate can manifest as `CommunicationException` wrapping an SSL cause; there is no LDAP resultCode because the channel was never established.

### 3.3. Distinguishing "Wrong Password" from "Unable to Authenticate"

A login API has at least three internal states:

1. **Accepted:** server confirms password/identity.
2. **Rejected:** server returns failed authentication or no matching user per configured rules.
3. **Unable to verify:** directory service, TLS, search base, or service account encountered an outage.

In the response to the client, state (2) typically only needs a message like "Invalid login credentials"; state (3) should be logged as an internal service error. **Do not turn (3) into (2)** because doing so causes users to repeatedly reset their passwords while LDAP is down.

## 4. Example: Authenticating with `LdapTemplate.authenticate`

This example assumes `ContextSource` is configured with base DN `dc=example,dc=org` and uses a technical account permitted to search entries under `ou=people`. `LdapTemplate.authenticate` locates the DN via a filter and then verifies the password against the LDAP server.

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.core.LdapTemplate;

public final class LdapLoginVerifier {
    private final LdapTemplate ldapTemplate;

    public LdapLoginVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean verify(String uid, String password) {
        // Never perform a simple bind with an empty password:
        // the server may accept an anonymous/unauthenticated bind.
        if (uid == null || uid.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        try {
            return ldapTemplate.authenticate(
                    query().base("ou=people").where("uid").is(uid),
                    password
            );
        } catch (CommunicationException | ServiceUnavailableException ex) {
            // Do not treat an infrastructure failure as "user entered wrong password".
            throw new IllegalStateException(
                    "Unable to verify credentials against LDAP", ex);
        }
    }
}
```

Key takeaways:

- `authenticate(...)` returns a boolean; in the normal flow, rejected user credentials return `false`. Connection/search/configuration errors may still throw exceptions.
- `query().where("uid").is(uid)` uses the **filter builder** to escape values according to filter syntax. Never build filters via string concatenation `"(uid=" + uid + ")"`: input values can contain special characters causing syntax errors or LDAP injection.
- `query().base("ou=people")` specifies a search base **relative** to the base configured on `ContextSource`. Do not append `dc=example,dc=org` again when the API already handles the base.
- `uid` must be selected/guaranteed to be unique within the search scope; if a filter returns multiple DNs, user selection behavior becomes ambiguous.
- The example uses `IllegalStateException` to illustrate the infrastructure error path. Larger applications can use custom domain exceptions and handle them at the API layer or integrate Spring Security.

If you need direct access to the **`AuthenticationException` cause**, you can call `ContextSource.getContext(principal, credentials)` with a full DN. For example:

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class DirectBindVerifier {
    private final ContextSource contextSource;

    public DirectBindVerifier(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public boolean verifyFullDn(String fullUserDn, String password) {
        if (fullUserDn == null || fullUserDn.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        DirContext ctx = null;
        try {
            // Example DN: uid=an,ou=people,dc=example,dc=org
            // DN must be safely built/validated, never concatenated directly from input.
            ctx = contextSource.getContext(fullUserDn, password);
            return true;
        } catch (AuthenticationException ex) {
            // Server was reached, but authentication was rejected.
            return false;
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }
}
```

Note: this approach **does not automatically look up the DN from the username**. Callers must supply a DN built with `LdapNameBuilder` or retrieved from a trusted search result. When receiving TLS/network/permission/configuration errors, the method must not arbitrarily return `false`; other runtime exceptions continue propagating for upper layers to handle. The `DirContext` resource must be closed after use.

## 5. Errors When Creating Entries with `LdapTemplate.bind(...)`

`LdapTemplate.bind(...)` performs an LDAP AddRequest. It is completely different from password verification: the arguments are not principal/password, but **the new entry's DN and attributes**.

Example creating an `inetOrgPerson` entry; `ContextSource` is configured with base `dc=example,dc=org`:

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class LdapPersonWriter {
    private final LdapTemplate ldapTemplate;

    public LdapPersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(String uid, String cn, String sn) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");

        Attributes attributes = new BasicAttributes(true);
        attributes.put(classes);
        attributes.put("uid", uid);
        attributes.put("cn", cn);
        attributes.put("sn", sn);

        try {
            ldapTemplate.bind(relativeDn, null, attributes);
        } catch (NameAlreadyBoundException ex) {
            throw new IllegalStateException("User DN already exists", ex);
        } catch (SchemaViolationException ex) {
            throw new IllegalStateException(
                    "Invalid attributes or objectClass", ex);
        } catch (NoPermissionException ex) {
            throw new IllegalStateException(
                    "LDAP account is not permitted to create entries", ex);
        }
    }
}
```

**Design note:** `uid` is added via `LdapNameBuilder` to escape the RDN; `cn` and `sn` are mandatory attributes of `person` in common schemas. The example does not yet include business input validation, duplicate checks, or server-specific additional attributes. The `ContextSource` account must have Add permission under `ou=people`. Do not include user passwords in logs during write operations.

Common errors when creating entries:

| LDAP Code | Typical Spring LDAP Exception | Scenario |
| --- | --- | --- |
| `68` | `NameAlreadyBoundException` | Entry at target DN already exists |
| `65` | `SchemaViolationException` | Missing `sn` / `cn`, inappropriate objectClass, or schema rule violation |
| `50` | `NoPermissionException` | Technical account lacks Add permission in the OU |
| `32` | `NameNotFoundException` | Parent DN or target directory branch does not exist |
| `34` | `InvalidNameException` | Target DN has invalid syntax |
| `19` / `21` | `InvalidAttributeValueException` | Value violates attribute constraint/syntax |
| `51` / `52` | `ServiceUnavailableException` | Server busy or unavailable |

When the connection drops **after sending the Add command**, the application may not know whether the server created the entry. Never blindly repeat `bind(...)`; first verify the DN or use a duplicate-controlled creation workflow. If a retry returns `NameAlreadyBoundException`, that may indicate the previous write succeeded, though you must inspect the actual data before assuming so.

## 6. `InvalidDataAccessApiUsageException`: API Misuse, Not Invalid Credentials

The purpose of `InvalidDataAccessApiUsageException` is to distinguish **caller misuse of the data access API** from server errors. It usually indicates that caller logic or arguments must be fixed. For example:

- A custom data access adapter requires the `personDn` parameter to be non-`null`, and the caller violates that contract.
- A repository API is invoked with parameters or operation combinations it does not support, and **the implementation itself** chooses to throw `InvalidDataAccessApiUsageException`.
- Application code intentionally translates a contract violation into a Spring DAO exception because its adapter commits to using the `DataAccessException` hierarchy.

**Do not assign** `InvalidDataAccessApiUsageException` by default to LDAP scenarios such as wrong password (`49`), duplicate DN (`68`), missing search base (`32`), or invalid schema (`65`). These must be classified using LDAP exceptions and context, not by the word "DataAccess".

Example where *the application itself designs* an adapter whose contract only accepts non-`null` DNs:

```java
import javax.naming.Name;
import org.springframework.dao.InvalidDataAccessApiUsageException;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonDirectoryDao {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryDao(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Object findByDn(Name personDn) {
        if (personDn == null) {
            // Exception thrown by the adapter itself per its own contract.
            throw new InvalidDataAccessApiUsageException(
                    "personDn must not be null");
        }

        // LDAP errors here still belong to org.springframework.ldap.*.
        return ldapTemplate.lookup(personDn);
    }
}
```

This code **does not prove `LdapTemplate` itself throws** `InvalidDataAccessApiUsageException`. It demonstrates that an application *may choose* to use Spring DAO exceptions when building an adapter layer so callers share a common data access contract.

In most simple services, when caller arguments are invalid, `IllegalArgumentException` or validating parameters before calling LDAP is also a clear option. If input comes from an HTTP request, validate it and return `400` at the API layer rather than treating every `InvalidDataAccessApiUsageException` as a default `400` response: it can represent an internal programming bug.

### 6.1. How to Catch Exceptions Properly

```java
try {
    personDirectoryDao.findByDn(personDn);
} catch (org.springframework.dao.InvalidDataAccessApiUsageException ex) {
    // Applies only when the adapter/caller violates the defined contract.
    throw ex;
} catch (org.springframework.ldap.AuthenticationException ex) {
    // Bind of the current account was rejected.
    throw ex;
} catch (org.springframework.ldap.CommunicationException ex) {
    // LDAP/connection error, not equivalent to invalid API usage.
    throw ex;
}
```

If a system uses **Spring Data LDAP repository** or another integration component, check the Javadoc and exception hierarchy of the exact version in use. Do not infer from `@Repository` that all exceptions from `LdapTemplate` are automatically converted to `DataAccessException`.

## 7. Classifying for Reasonable and Safe Error Handling

| Error Group | Should Retry? | Application Response |
| --- | --- | --- |
| `AuthenticationException` on user bind | Not with the same credentials | Report invalid login, rate-limit failed attempts |
| `AuthenticationException` on service account bind | Not with the same configuration | Check secret, principal, account policy; alert ops |
| `AuthenticationNotSupportedException` | Not with the old configuration | Fix auth method/TLS/StartTLS per server policy |
| `InvalidDataAccessApiUsageException` | No | Fix API call or data contract |
| `InvalidNameException` / `SchemaViolationException` | No | Fix DN, objectClass, attributes, or schema |
| `NameAlreadyBoundException` | Not by default | Check duplicates and entry state; handle conflict |
| `NoPermissionException` | No | Review ACLs and bind identity |
| `CommunicationException` / `ServiceUnavailableException` | Conditionally, bounded | Check network/server issue; retry with backoff and overall timeout |
| Timeout/connection loss after write operation | Do not retry immediately | Check whether the change was already applied |

**HTTP responses are business mappings**, not directly derived from LDAP codes:

- For user authentication flows, invalid credentials usually correspond to `401 Unauthorized` or a generic login error response.
- If the caller lacks permission for an application resource, `403 Forbidden` may be appropriate. However, a technical account lacking an LDAP ACL is usually a **backend infrastructure/configuration error**, not proof that the HTTP caller is forbidden.
- If querying/inserting an entry encounters an identifier conflict, `409 Conflict` may be used.
- If LDAP is temporarily unavailable, `503 Service Unavailable` may be returned depending on the API contract.
- If internal code misuses an API, investigate the programming bug; do not automatically surface it as an end-user error.

### 7.1. TLS, Pooling, and Credentials

Because simple bind sends credentials over the wire, prefer **LDAPS or StartTLS configured with certificate verification** per environment policy. Never disable server certificate verification as a quick fix for `CommunicationException`; doing so creates a credential exposure risk.

When using pooling, separate the **service account** connections from temporary **user** bind contexts. Never retain a `DirContext` authenticated with a user's credentials in a singleton, custom cache, or share it across requests. For direct bind verification approaches, always close the context after use; ensure each verification never accidentally reuses the authentication state of another identity.

Connection diagnostics can rely on exception type, `cause`, timeouts, logical server name, operation, and correlation ID. **Never log passwords, tokens, credentials, or sensitive attribute values**, and never send full DNs or server diagnostic messages back to clients. Certain Active Directory subcodes can reveal account status and should only be used internally when strictly necessary.

## 8. Practical Diagnostic Scenarios

### Scenario A: User Enters the Right Password but Login Still Fails

Observed: `LdapTemplate.authenticate(...)` returns `false` or throws `AuthenticationException`. Do not immediately conclude the password is wrong. Check search base, search filter, uniqueness of `uid`, search permissions of the service account, account status, and bind/TLS policy. If the search cannot see the user due to ACLs, the user bind step will not occur as expected.

### Scenario B: All Logins Fail Simultaneously After Rotating the Service Secret

Observed: the error occurs when opening `ContextSource` to look up users, before binding with the user DN. This may be an `AuthenticationException` for the **service account**. Check the configured secret/principal instead of forcing end users to reset passwords or returning the same wrong-password message for everything.

### Scenario C: After Enabling LDAPS, All Binds Report Connection Errors

Observed: `CommunicationException` with a TLS/SSL cause. Check the certificate chain, hostname verification, truststore, certificate expiration, and endpoint/port. Do not retry infinitely and do not disable certificate verification.

### Scenario D: Creating a User Returns Error `68`

Observed: `NameAlreadyBoundException` in `LdapTemplate.bind(...)`; this means the **entry DN already exists**, not `AuthenticationException`. Check the DN structure, `uid`, duplicate requests, and the state of the previous Add operation.

### Scenario E: Creating a User Reports `65` or `50`

- `65` → `SchemaViolationException`: check objectClass, required attributes (e.g., `cn`, `sn`), and schema definitions.
- `50` → `NoPermissionException`: the technical account is not permitted to Add in that OU; the bind itself may have succeeded.

### Scenario F: Service Receives `InvalidDataAccessApiUsageException` Before Contacting LDAP

Observed: the stack trace points into an adapter/repository validator. Check the parameter contract, `null` values, and API usage; fix the caller or adapter code. This is **not** an LDAP bind error code and should not be fixed by changing passwords or TLS.

## 9. Testing Critical Cases

Tests should distinguish **authentication results**, **directory access exceptions**, **API misuse exceptions**, and **Add results**. Use mocks to test handling policy in unit tests; use an LDAP test server or controlled integration environment for schema, ACL, certificate, and real server behavior.

| Test Case | Expectation |
| --- | --- |
| `authenticate` with valid password | `true`; no secret logged |
| `authenticate` with wrong password | `false` in normal auth flow, neutral external message |
| Empty username / password | Rejected **before** attempting simple bind |
| `ContextSource` uses wrong service-account secret | Infrastructure error, not attributed to end-user wrong password |
| LDAP connection lost | Infrastructure error distinguished from `false`/not found |
| Entry creation DN already exists | `NameAlreadyBoundException`, conflict handled |
| Entry creation missing required `sn` | Schema/validation error received, same payload not retried |
| Service account lacks Add permission | ACL error received, user credentials not blamed |
| Adapter receives `personDn == null` | `InvalidDataAccessApiUsageException` from adapter per its own contract |
| Connection error immediately after Add | Write request not resent before checking state |

For login tests, ensure dedicated test users and DNs are created; never use real passwords or share logs containing credentials. In pooling tests, observe that every verification request is independent and does not leak user state across threads.

## 10. Self-Assessment Questions

1. **Is `LdapTemplate.bind(...)` a password verification API?** No. It is an Add operation to create an entry. Authentication can use `LdapTemplate.authenticate(...)` or `ContextSource.getContext(principal, credentials)`.
2. **Does LDAP `49` always mean the end user entered the wrong password?** No. It may involve the service account bind, wrong principal, or account policy; it depends on which step is running.
3. **Can `catch (InvalidDataAccessApiUsageException)` catch `org.springframework.ldap.AuthenticationException`?** No. They reside in different exception branches unless an adapter explicitly translates the error.
4. **Does LDAP `50` during entry creation indicate the account logged in with bad credentials?** No. It indicates insufficient permissions to perform the operation; the account may have bound successfully.
5. **Why must empty passwords be rejected before simple bind?** Some servers may permit anonymous/unauthenticated bind mechanisms; the application must not treat that result as successful user authentication.
6. **Should `LdapTemplate.bind(...)` be retried immediately after losing a network response?** Not by default. The server may have already created the entry; state re-read or an idempotent workflow is needed.
7. **Is an `InvalidDataAccessApiUsageException` thrown by a custom adapter an LDAP error code?** No. It is the application's way of representing that the caller violated a data access contract.

## 11. References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, querying, and authentication.
- [Spring LDAP API — `AuthenticationException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/AuthenticationException.html): runtime LDAP exception type.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `authenticate`, `bind`, lookup, and exception translation.
- [Spring LDAP API — `ContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html): creating a context with principal and credentials.
- [Spring Framework API — `InvalidDataAccessApiUsageException`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/InvalidDataAccessApiUsageException.html): invalid API usage error in the Spring DAO hierarchy.
- [Java SE JNDI — `javax.naming.AuthenticationException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/AuthenticationException.html): authentication exception at the JNDI layer.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): integrating LDAP authentication into Spring Security.

**Remember:** Always distinguish **authentication bind** from **adding an entry via `LdapTemplate.bind`**, verify the exact exception package and bind context. `AuthenticationException` signals authentication issues, `InvalidDataAccessApiUsageException` signals API contract misuse when genuinely thrown by the appropriate component; LDAP errors for ACLs, schema, DN, or infrastructure require their own handling strategies.
