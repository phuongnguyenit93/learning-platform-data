# DataAccessException in Spring LDAP

In Spring applications, `DataAccessException` commonly appears when accessing a database via JDBC, JPA, or a repository. Because LDAP is also a data source, developers new to **Spring LDAP** easily assume that all errors from `LdapTemplate`, `LdapClient`, or ODM belong to `org.springframework.dao.DataAccessException`. That assumption leads to catching the wrong type, missing operational failures, or misconfiguring retry mechanisms.

**Core point:** Spring LDAP has its own exception hierarchy, with `org.springframework.ldap.NamingException` as the root class. This class and `org.springframework.dao.DataAccessException` **do not inherit from each other**. When designing the directory access layer, you can preserve the LDAP exception or **explicitly** translate it into an application domain error / DAO error; do not assume this translation happens automatically.

This lesson belongs to the **Exception** chapter and connects to working with DNs, schemas, filters, search and entry operations, `ContextSource` configuration, authentication, TLS, pooling, and safe directory access diagnostics.

## 1. What Is `DataAccessException` Really?

`org.springframework.dao.DataAccessException` is the **abstract** root class of the shared data access exception hierarchy in Spring Framework. It extends `org.springframework.core.NestedRuntimeException`, making it an **unchecked exception** that preserves the root cause via `getCause()`, `getRootCause()`, or `getMostSpecificCause()`.

Some commonly used subclasses in the persistence layer:

| Group / Class | Common Meaning |
| --- | --- |
| `TransientDataAccessException` | Group of transient data errors where retrying may be considered depending on the case |
| `NonTransientDataAccessException` | Group of errors that typically cannot be resolved by repeating the exact same operation |
| `DataAccessResourceFailureException` | Data resource is unavailable, such as a connection failure |
| `DuplicateKeyException` | Unique constraint / duplicate identifier violation in the data source |
| `DataIntegrityViolationException` | Data integrity or constraint violation |
| `DataRetrievalFailureException` | Unable to retrieve data as expected |

This is a **classification system by data access semantics**, widely used in Spring JDBC/JPA and certain Spring Data integrations. It does not require the underlying cause to be SQL, yet **Spring LDAP does not automatically convert every JNDI exception into this DAO hierarchy**.

### 1.1. Three Exception Hierarchies Easily Confused

```text
java.lang.Exception
└── javax.naming.NamingException                  (checked, JNDI)

java.lang.RuntimeException
└── org.springframework.core.NestedRuntimeException
    ├── org.springframework.dao.DataAccessException       (Spring DAO)
    │   ├── DataAccessResourceFailureException
    │   ├── DuplicateKeyException
    │   └── ...
    └── org.springframework.ldap.NamingException         (Spring LDAP)
        ├── CommunicationException
        ├── AuthenticationException
        ├── NameNotFoundException
        ├── SchemaViolationException
        └── ...
```

`DataAccessException` and `org.springframework.ldap.NamingException` share the common ancestor `NestedRuntimeException`, and **have no parent–child relationship with each other**. This directly determines how `try/catch` must be written:

```java
try {
    ldapTemplate.lookup("uid=mai,ou=people");
} catch (org.springframework.dao.DataAccessException ex) {
    // Cannot catch standard LDAP exceptions
    // such as org.springframework.ldap.NameNotFoundException.
}
```

Instead of the snippet above, if you are working directly with Spring LDAP, catch **a specific subclass of `org.springframework.ldap.NamingException`**, or catch this root class when general handling is genuinely needed.

### 1.2. Why Does Documentation Sometimes Show `DataAccessException`?

Some method signature examples in the Spring LDAP guide page on `DirContextProcessor` include `throws DataAccessException`. This is **not evidence** that `org.springframework.ldap.NamingException` extends `org.springframework.dao.DataAccessException`. The current API Javadoc for `LdapTemplate` and `NamingException` defines a separate exception hierarchy; Java methods themselves do not need to declare `throws` for unchecked exceptions either.

When encountering differences between illustrative examples and the API, check **package imports, the inheritance hierarchy, and the Javadoc for the actual library version** before choosing which exception type to catch.

## 2. How Does Spring LDAP Translate Errors?

An LDAP request typically passes through these layers:

```text
Application (service/controller)
         │
         ▼
LdapTemplate / LdapClient / ODM
         │
         ▼
ContextSource → JNDI DirContext
         │
         ▼
LDAP server (bind/search/add/modify/delete)
         │
         ▼
javax.naming.NamingException (if error)
         │
         ▼
Spring LDAP exception translation
         │
         ▼
org.springframework.ldap.NamingException (runtime, appropriate subclass)
```

When working with `LdapTemplate`, JNDI errors such as `javax.naming.CommunicationException` can be translated into `org.springframework.ldap.CommunicationException`. Spring LDAP provides `LdapUtils.convertLdapException(javax.naming.NamingException)` to perform conversion by error type. When no specialized mapping exists, you may receive `UncategorizedLdapException`.

Typical examples:

| During LDAP Operation | Common JNDI Exception / Cause | Common Spring LDAP Exception |
| --- | --- | --- |
| Opening connection, running search, TLS failure | `javax.naming.CommunicationException` | `org.springframework.ldap.CommunicationException` |
| Binding with invalid credentials | `javax.naming.AuthenticationException` | `org.springframework.ldap.AuthenticationException` |
| `lookup` of a non-existent DN | `javax.naming.NameNotFoundException` | `org.springframework.ldap.NameNotFoundException` |
| Creating an entry whose DN already exists | `javax.naming.NameAlreadyBoundException` | `org.springframework.ldap.NameAlreadyBoundException` |
| Creating/modifying an entry violating schema | `javax.naming.directory.SchemaViolationException` | `org.springframework.ldap.SchemaViolationException` |
| Bind account lacks operation permission | `javax.naming.NoPermissionException` | `org.springframework.ldap.NoPermissionException` |
| LDAP server unavailable | `javax.naming.ServiceUnavailableException` | `org.springframework.ldap.ServiceUnavailableException` |

**Important:** not every LDAP outcome is an exception. A `search` with no entries matching the filter typically returns an **empty list**. A `lookup` of a non-existent DN typically throws `NameNotFoundException`. Additionally, `LdapTemplate` has options to ignore specific search errors such as `ignoreNameNotFoundException` and `ignorePartialResultException`. Exact behavior depends on the call path and configuration; do not treat an empty list as definitive proof that an entry does not exist or that the query returned complete results.

Attribute mapping callbacks can throw `javax.naming.NamingException` when reading data; `LdapTemplate` handles and translates them on the appropriate call paths. Business exceptions intentionally thrown by callbacks are not necessarily converted into LDAP exceptions.

## 3. Handling Directly at the Spring LDAP Layer: Prefer Exact Exception Types

Suppose `ContextSource` is configured with base DN `dc=example,dc=org` and users live under `ou=people`. The following code reads `cn` by `uid`, using `LdapNameBuilder` to properly escape the RDN value:

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonService {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonName(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            String commonName = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs -> {
                        Attribute cn = attrs.get("cn");
                        return cn == null ? null : cn.get().toString();
                    }
            );
            return Optional.ofNullable(commonName);
        } catch (NameNotFoundException ex) {
            // Only when lookup finds no entry at this DN.
            return Optional.empty();
        } catch (CommunicationException | ServiceUnavailableException ex) {
            // Distinguish directory unavailability from non-existent data.
            throw new IllegalStateException("LDAP service is unavailable", ex);
        } catch (NoPermissionException ex) {
            // Bind may succeed, but account lacks permission to read the entry.
            throw new IllegalStateException("Insufficient permissions to read LDAP information", ex);
        }
    }
}
```

Notes:

1. `Optional.empty()` expresses a single business outcome: *the looked-up DN has no entry*; it does not include connection, authentication, or ACL errors.
2. `NoPermissionException` is an authorization issue and should not be blindly retried.
3. `IllegalStateException` is only a wrapper to keep the example concise. Real applications typically use custom domain exceptions or let the LDAP exception propagate to a centralized handler.
4. `LdapTemplate` accepts a DN **relative** to the base configured in `ContextSource`. Do not manually append `dc=example,dc=org` if `ContextSource` already defines the base.
5. If the application requires `cn` to be mandatory, a missing `cn` should become an explicit data error instead of `Optional.empty()`; the example only illustrates the case where a missing `cn` value is allowed.

### 3.1. Where Should You Catch the Base Class?

Catching `org.springframework.ldap.NamingException` is suitable at **system boundaries** for logging, metrics, and returning general errors:

```java
try {
    return directoryPersonService.findCommonName(uid);
} catch (org.springframework.ldap.NamingException ex) {
    // Translate at the API or service boundary.
    // Log operation type, error category, correlation ID;
    // do not log bind password, token, or sensitive attributes.
    throw ex;
}
```

However, if the service has already converted the error into `IllegalStateException` or a domain exception, this `catch` block will not catch it. **Establish a clear handling policy at a single layer**, avoiding repeated re-translation that loses cause information.

## 4. When Should You Translate LDAP Exceptions to `DataAccessException`?

A system may have both relational data sources and LDAP, and the business layer may want a **unified DAO contract**. In that case, you can write an **intentional translation adapter** from LDAP error types to the closest semantic DAO error types.

Illustrative translation rules:

| Spring LDAP Exception | If Represented by Spring DAO | Notes |
| --- | --- | --- |
| `CommunicationException`, `ServiceUnavailableException` | `DataAccessResourceFailureException` | LDAP source unavailable; conditional retry |
| `NameAlreadyBoundException` when creating entry | `DuplicateKeyException` | Entry DN already exists; map only when it truly represents a uniqueness conflict |
| `SchemaViolationException` on write | `DataIntegrityViolationException` | Data or schema fix required, not a transient error |
| `NameNotFoundException` on lookup | Usually converted to `Optional.empty()` or business `NotFound` error | "Not found" must be decided per API contract, not mapped mechanically |
| `NoPermissionException` | Can be translated to an application authorization exception | Do not equate with end-user authentication failure |
| `AuthenticationException` | Can be a service account config error or end-user auth failure | Classify based on the **bind flow** and context |
| `InvalidNameException` / filter error | Request/configuration error, handle separately | Should not be treated as a retryable connection error |

There is no **single default mapping table** applicable to every LDAP workflow. For example, `NameNotFoundException` when looking up a person by DN means "data not found"; the same exception when the search base `ou=people` does not exist indicates a configuration error. Turning both into a `DataRetrievalFailureException` can erase critical meaning.

### 4.1. Sample Adapter: Translate System Errors Only at a Clear Boundary

Suppose a repository exposes an interface using Spring DAO's `DataAccessException`. The adapter translates only the errors that need unification for callers, preserving `cause` for diagnostics:

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.DataRetrievalFailureException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class LdapPersonDaoAdapter {
    private final LdapTemplate ldapTemplate;

    public LdapPersonDaoAdapter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> loadCommonName(Name dn) {
        try {
            String commonName = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attributes -> {
                        Attribute cn = attributes.get("cn");
                        return cn == null ? null : cn.get().toString();
                    }
            );
            return Optional.ofNullable(commonName);
        } catch (NameNotFoundException ex) {
            return Optional.empty();
        } catch (CommunicationException | ServiceUnavailableException ex) {
            throw new DataAccessResourceFailureException(
                    "Unable to connect to LDAP data source", ex);
        } catch (org.springframework.ldap.NamingException ex) {
            // General example: use only when the DAO interface requires a generic error.
            // Real applications can separate ACL, schema, DN errors...
            throw new DataRetrievalFailureException(
                    "Unable to read data from LDAP", ex);
        }
    }
}
```

At this point, the layer using the **adapter** can catch `org.springframework.dao.DataAccessException`:

```java
try {
    Optional<String> cn = personDaoAdapter.loadCommonName(userDn);
    // Process data if present.
} catch (org.springframework.dao.DataAccessException ex) {
    // Caught because the adapter translated the LDAP exception to the DAO hierarchy.
    // Decide on error response, metrics, or retry depending on specific type.
    throw ex;
}
```

This is an **architectural design decision**, not an automatic conversion by `LdapTemplate`. Only build such an adapter when callers genuinely require a DAO contract; many applications are simpler and more accurate if they keep Spring LDAP exceptions and map them to domain errors in the service layer.

### 4.2. Does `@Repository` Automatically Translate LDAP Errors?

Do not assume that annotating a class calling `LdapTemplate` with `@Repository` turns `org.springframework.ldap.NamingException` into `org.springframework.dao.DataAccessException`. The annotation marks the repository role, but Spring's persistence exception translation mechanism only works when a suitable translator exists and is configured. If using a Spring Data LDAP repository or another integration library, verify the **API and exception contract of that specific class**. The `LdapTemplate` handling rules in this lesson remain based on the `org.springframework.ldap.*` exception hierarchy.

## 5. Retry and Error Classification: `DataAccessException` Alone Is Not Enough to Decide

In Spring Framework's DAO hierarchy, `TransientDataAccessException` represents potentially transient data errors. With Spring LDAP, `CommunicationException` or `ServiceUnavailableException` are **not** subclasses of `TransientDataAccessException`. Therefore, retry policies configured on DAO exception types may **fail to trigger** when LDAP errors pass through directly.

To handle this properly:

- If **keeping LDAP exceptions**: retry policies must target the appropriate LDAP exceptions and inspect `cause`, timeout, and the current operation.
- If **translating to DAO exceptions**: the adapter decides the error type, preserves `cause`, and configures the retry policy based on the translated types.
- Only retry potentially transient issues with a bounded retry count, backoff, jitter, and overall timeout. Wrong TLS truststore, invalid DN, missing permissions, and schema errors usually **cannot** be fixed by retrying.
- For `bind`, `modifyAttributes`, `unbind`, losing the response after sending the request can happen when the server **has already applied the operation**. Before retrying, re-read the state or design idempotent operations protected against duplicate updates.
- For `search`, check whether results were truncated by size limit, time limit, or referrals. Ignoring exceptions and returning partial results can mislead users into assuming the query returned everything.

Examples distinguishing results from errors:

| Scenario | How Should the Outcome Be Interpreted? |
| --- | --- |
| `search` with valid base, no matching entries | Empty list; not necessarily an exception |
| `lookup` of a non-existent DN | Not-found scenario per contract; typically `NameNotFoundException` |
| LDAP server connection lost | Infrastructure failure; do not mechanically return `Optional.empty()` or `404` |
| Bind with service account wrong password | Infrastructure config/secret error; do not blame the end user for entering a wrong password |
| Bind checking user password fails | User authentication error; respond safely without leaking account existence |
| Adding an entry with an existing DN | Conflict; may return `409` if that matches business semantics |
| Modifying entry fails with `SchemaViolationException` | Fix payload/objectClass/schema; do not retry the same payload |

## 6. Exposing Errors to APIs, Logs, and Monitoring Systems

An API layer should not expose full LDAP stack traces or server messages to end users. DNs, filters, principals, attributes, and Active Directory subcodes can contain identifying or internal details.

Suggested interpretations at the HTTP boundary:

| LDAP Source / Application Outcome | Example Response If Business-Appropriate |
| --- | --- |
| Entry does not exist when accessing resource by ID | `404 Not Found` |
| Adding an entry with duplicate DN | `409 Conflict` |
| Client-supplied invalid DN or filter input | `400 Bad Request` |
| End-user authentication failed | `401 Unauthorized` according to the active auth mechanism |
| Caller lacks permission | `403 Forbidden` if the caller's identity genuinely lacks permission |
| Service account lacks permission to read/modify LDAP | `500` or `502` depending on architecture; this is an application infrastructure error |
| LDAP directory unavailable | `503 Service Unavailable` if the error causes a temporary outage |

These are **conditional mapping suggestions**, not rigid rules for every endpoint. For example, a `NoPermissionException` on the technical bind account does not prove the HTTP caller is forbidden, and a service account's `AuthenticationException` should not be turned into a `401` for the end user.

When logging, record **operation name**, logical endpoint or system code, exception type, duration, retry count, correlation ID, and root cause category. Mask or redact DNs and filters when sensitive data is present. Never log bind passwords, tokens, credentials, or sensitive attribute values. You can track metrics such as `CommunicationException` rate, bind/search latency, schema errors, and incomplete result rate.

## 7. Testing Exception Handling Strategies

Even when only learning `LdapTemplate`, define test cases at the DAO/service boundary. Mock necessary LDAP calls to test **behavior**, then use an LDAP test server (or controlled integration environment) to verify differences across clients, TLS, ACLs, and schemas.

| Test Case | Expectation |
| --- | --- |
| Successful `lookup` | Receives mapped data |
| `lookup` missing DN | Returns `Optional.empty()` / not found per contract |
| `CommunicationException` | Not treated as not found; if routed through adapter, preserves `cause` under `DataAccessResourceFailureException` |
| `NoPermissionException` | Does not silently return empty list; distinguishes system ACL from caller permissions |
| `SchemaViolationException` on write | Does not retry exact payload; provides accurate internal diagnostics |
| Network error after sending update | Does not blindly repeat write command |
| `search` with size limit/referral | Verifies data completeness, does not implicitly accept partial results |
| TLS error due to truststore | Signals configuration error, does not retry continuously |

Verify the **exact exception type** where it is actually owned: `org.springframework.ldap.*` around `LdapTemplate` or `org.springframework.dao.*` **after the translation adapter**. This also prevents tests from falsely assuming the two hierarchies inherit from each other.

## 8. Common Design Mistakes

1. **`catch (DataAccessException)` directly around `LdapTemplate`** assuming all LDAP errors are handled. Standard Spring LDAP runtime exceptions belong to the `org.springframework.ldap.NamingException` branch.
2. **`catch (Exception)` and returning an empty list.** Connection or authorization failures get disguised as "no users found", harming both correctness and security.
3. **Mistakenly catching `javax.naming.NamingException`** in code using `LdapTemplate` and assuming it is always thrown as a checked exception. Spring LDAP normally converts it to a runtime exception.
4. **Mapping every LDAP error to `DataAccessResourceFailureException`.** DN conflicts, schema errors, authentication errors, and non-existence are distinct cases.
5. **Assuming Spring Retry catching `TransientDataAccessException` covers LDAP.** Retry depends on the actual exception type or the type produced after adapter translation.
6. **Retrying write operations without checking state.** This can cause duplicate creation or multiple data modifications when a response is lost.
7. **Using `@Repository` as proof of translation.** You must check the implementation and the configured translator.
8. **Returning server diagnostic messages in HTTP responses.** Easily leaks details about DNs, users, security mechanisms, and directory structure.

## 9. Self-Check

**Question 1.** If `ldapTemplate.lookup(...)` throws `org.springframework.ldap.NameNotFoundException`, will `catch (org.springframework.dao.DataAccessException ex)` catch it?

**Answer:** No. The two classes belong to different inheritance branches.

**Question 2.** When can `catch (DataAccessException)` handle errors originating from LDAP?

**Answer:** When an adapter/integration layer **has explicitly translated** LDAP exceptions to the DAO hierarchy or a specific API contracts to throw this type. You must verify the actual API and translator.

**Question 3.** Should every `NameNotFoundException` be converted to `DataRetrievalFailureException`?

**Answer:** No. A `lookup` on a non-existent DN may mean "not found"; a missing search base may indicate a configuration error.

**Question 4.** Can the same payload be immediately retried when `CommunicationException` occurs after `modifyAttributes`?

**Answer:** Not by default. The server may already have applied the change; state verification or an idempotency mechanism is required.

**Question 5.** For which scenario is `DataAccessResourceFailureException` most appropriate in the adapter example?

**Answer:** Scenarios where the LDAP source cannot be reached due to connection issues or server unavailability, while preserving the original cause.

## 10. References

- [Spring Framework API — `DataAccessException`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html): role, inheritance hierarchy, and runtime exception characteristics.
- [Spring LDAP API — `org.springframework.ldap.NamingException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/NamingException.html): root class of the LDAP exception hierarchy; relationship with `NestedRuntimeException`.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): lookup/search behavior and conversion of `javax.naming.NamingException`.
- [Spring LDAP API — package `org.springframework.ldap`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/package-summary.html): list of specific exceptions.
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor` example, note comparison against the API.
- [Spring LDAP API — `LdapUtils`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapUtils.html): `convertLdapException` utility.

**Conclusion:** `DataAccessException` is useful when an application wants a unified DAO contract, but **Spring LDAP directly uses the `org.springframework.ldap.NamingException` hierarchy**. Only translate exceptions at a designed boundary, preserve the root cause, and retain the distinct meanings of "not found", authentication errors, missing permissions, data errors, and infrastructure failures.
