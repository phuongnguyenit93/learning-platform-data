# JNDI Exceptions and the Spring LDAP Exception Hierarchy

In a Java application accessing LDAP, a search, read, add, modify, or authentication operation can fail for many reasons: nonexistent DN, incorrect bind password, insufficient write permission, schema violation, invalid filter, dropped connection, or search termination due to exceeded limits. If every failure is caught with a single `catch (Exception e)` and turned into "not found", the application hides the real cause and can make flawed business decisions.

This lesson belongs to the **JNDI and Spring** chapter of the **SPRING_LDAP** module. It focuses on the relationship between **the checked exception hierarchy of the Java Naming and Directory Interface (JNDI)** and **Spring LDAP's runtime exception hierarchy**, especially in `LdapTemplate`, `LdapClient`, and `ContextSource`-based operations. This is also the foundation for designing error handling across configuration, authentication, TLS, pooling, and secure directory access.

**After this lesson, you will be able to:**

- Explain why JNDI uses `javax.naming.NamingException` and why Spring LDAP translates it into an unchecked exception hierarchy.
- Recognize common error categories and distinguish "not found", authentication errors, permission errors, network errors, schema violations, and result-limit errors.
- Catch the right exception types in code using `LdapTemplate` or `LdapClient`, preserving the root cause when translating into application errors.
- Distinguish `PartialResultException` caused by referrals from `SizeLimitExceededException` and `TimeLimitExceededException` caused by search limits.
- Design logging, retries, API error responses, and tests around risk levels and result completeness.

## 1. Two API Layers: From JNDI to Spring LDAP

**JNDI** is the Java SE API for accessing naming and directory services, including LDAP. JNDI provides interfaces such as `Context`, `DirContext`, and `LdapContext`, along with checked exceptions under `javax.naming`.

**Spring LDAP** builds on JNDI, providing `ContextSource` to acquire contexts and `LdapTemplate` to execute operations, release resources, process results, and **translate exceptions**. `LdapClient` and other utilities in the Spring LDAP ecosystem simplify similar operations at the application layer.

```text
Java Service / Repository
         |
         | calls LdapTemplate.search(), lookup(), modifyAttributes()...
         v
Spring LDAP: ContextSource + LdapTemplate
         |
         | uses DirContext / LdapContext (JNDI)
         v
JNDI LDAP provider  ────── TLS / network ──────> LDAP server
         ^
         | javax.naming.NamingException (checked)
         |
Spring LDAP translates
         |
         v
org.springframework.ldap.NamingException and subclasses (runtime)
         |
         v
Service handles error per business rules
```

**Both layers use the name `NamingException`, yet they are two distinct Java types**:

| Characteristic | JNDI | Spring LDAP |
| --- | --- | --- |
| Root type | `javax.naming.NamingException` | `org.springframework.ldap.NamingException` |
| Java mechanism | **Checked exception** | **Unchecked exception**; extends `RuntimeException` via Spring's hierarchy |
| Where commonly seen | Calling `DirContext`/`LdapContext` directly | Calling `LdapTemplate`/Spring LDAP APIs |
| How to catch | `catch (javax.naming.NamingException ex)` | `catch (org.springframework.ldap.NamingException ex)` |
| Root cause | Thrown by JNDI/provider | May wrap the JNDI exception as `cause` |
| Who closes context, enumeration? | Direct caller is responsible | `LdapTemplate` normally manages acquiring/closing resources |

**Namespace note:** JNDI remains in the Java SE `javax.naming` package. Using a recent Spring version or Jakarta APIs for other components does not automatically change JNDI to `jakarta.naming`.

## 2. Why Does JNDI Use Checked Exceptions?

Java requires code calling many JNDI methods to either **catch** `NamingException` or **declare** `throws NamingException`.

Example reading `cn` of an entry using direct JNDI:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NameNotFoundException;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

public class DirectJndiExample {

    public String readCommonName() throws NamingException {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
                "ldaps://ldap.example.org:636");

        // Example illustrates a read only: the server must permit
        // anonymous access, or the app must configure a secure bind.
        DirContext ctx = new InitialDirContext(env);
        try {
            Attributes attrs = ctx.getAttributes(
                "uid=an,ou=People,dc=example,dc=org",
                new String[] {"cn"}
            );
            return (String) attrs.get("cn").get();
        } catch (NameNotFoundException ex) {
            return null; // Example-specific choice when DN does not exist.
        } finally {
            ctx.close();
        }
    }
}
```

Here `new InitialDirContext(env)`, `ctx.getAttributes(...)`, and `ctx.close()` can all throw checked `javax.naming.NamingException`. In production code, you also need to handle cases where `close()` fails without masking the primary error; `LdapTemplate` eliminates much of this resource-management burden.

**There are more specific exceptions than `NamingException`**, such as:

- `javax.naming.NameNotFoundException`: the requested DN was not found according to the server's response.
- `javax.naming.AuthenticationException`: JNDI authentication failure, typically related to bind/credentials.
- `javax.naming.CommunicationException`: communication failure with the naming/directory service.
- `javax.naming.directory.SchemaViolationException`: operation violates the schema.

When using JNDI directly, catch specific cases **before** the general `NamingException`. Returning `null` for every `NamingException` turns network and password failures into "user not found".

## 3. How Does Spring LDAP Translate Exceptions?

`LdapTemplate` wraps many JNDI calls and translates `javax.naming.NamingException` into a corresponding runtime exception under `org.springframework.ldap`. The core translation utility can also be invoked directly:

```java
import org.springframework.ldap.support.LdapUtils;

// Assume jndiEx is a caught javax.naming.NamingException:
org.springframework.ldap.NamingException springEx =
    LdapUtils.convertLdapException(jndiEx);
throw springEx;
```

**Normally you do not need to call this method when using `LdapTemplate`**: the template handles translating JNDI errors in operations it manages. Calling it directly is useful when integrating custom JNDI code into a layer whose contract expects Spring LDAP exceptions.

### 3.1. The Spring LDAP Exception Hierarchy

Spring LDAP has the base class:

```text
org.springframework.ldap.NamingException (runtime)
├── AuthenticationException
├── CommunicationException
├── ServiceUnavailableException
├── NameNotFoundException
├── NameAlreadyBoundException
├── InvalidNameException
├── InvalidSearchFilterException
├── NoPermissionException
├── SchemaViolationException
├── PartialResultException
├── LimitExceededException
│   ├── SizeLimitExceededException
│   └── TimeLimitExceededException
└── UncategorizedLdapException
```

This diagram is an **illustrative subset** of the exception tree and does not list every class or secondary inheritance relationship. Most exceptions above share names with their JNDI counterparts but live in `org.springframework.ldap`.

`UncategorizedLdapException` may be used when a JNDI error does not match a specific translation category. It does not mean the error is unimportant—only that you should inspect its **cause** and provider/server message for diagnosis.

### 3.2. Mapping Table for Common Errors

| JNDI Exception | Spring LDAP Exception | Meaning and Common Scenario |
| --- | --- | --- |
| `javax.naming.AuthenticationException` | `AuthenticationException` | Bind failed authentication |
| `javax.naming.AuthenticationNotSupportedException` | `AuthenticationNotSupportedException` | Authentication mechanism not supported |
| `javax.naming.CommunicationException` | `CommunicationException` | Transport, connection, or data-exchange failure |
| `javax.naming.ServiceUnavailableException` | `ServiceUnavailableException` | Service unavailable |
| `javax.naming.NameNotFoundException` | `NameNotFoundException` | DN or search base does not exist or is inaccessible per server response |
| `javax.naming.NameAlreadyBoundException` | `NameAlreadyBoundException` | Attempted to create an entry at an already occupied DN |
| `javax.naming.InvalidNameException` | `InvalidNameException` | Invalid DN syntax |
| `javax.naming.NoPermissionException` | `NoPermissionException` | Insufficient permissions for the operation |
| `javax.naming.directory.SchemaViolationException` | `SchemaViolationException` | Violates `objectClass`, `MUST`/`MAY`, or schema constraints |
| `javax.naming.directory.InvalidSearchFilterException` | `InvalidSearchFilterException` | Invalid search filter syntax or structure |
| `javax.naming.SizeLimitExceededException` | `SizeLimitExceededException` | Result entry count limit exceeded |
| `javax.naming.TimeLimitExceededException` | `TimeLimitExceededException` | Search time limit exceeded |
| `javax.naming.PartialResultException` | `PartialResultException` | Unable to return complete results due to JNDI/referral handling or related processing |
| `javax.naming.NamingException` without specific mapping | `UncategorizedLdapException` | Inspect the underlying cause |

**Matching class names do not guarantee every application sees the exact same exception in all scenarios.** LDAP result codes, server implementations, JNDI providers, referral policies, and API call paths affect which exception actually surfaces. This table shows common **type pairs**, not a guarantee that every server throws a single fixed class in all cases.

### 3.3. Cause and Stack Trace Are Preserved

When using Spring LDAP, useful diagnostic details often reside in the cause chain:

```java
try {
    ldapTemplate.lookup("uid=an,ou=People");
} catch (org.springframework.ldap.NamingException ex) {
    Throwable cause = ex.getCause();
    // cause may be a specific javax.naming.NamingException.
    // Log with sensitive data stripped, then handle or rethrow.
}
```

Do not rely solely on `ex.getMessage()` to branch error-handling logic. Messages may carry vendor-specific LDAP/Active Directory syntax, change across versions, or contain DNs/account names. **The exception type and root cause** provide a much more stable foundation for branching.

## 4. Reading Entries: Distinguishing "Not Found" from System Errors

Suppose `ContextSource` is configured with a base DN:

```java
contextSource.setBase("dc=example,dc=org");
```

With that base, the DN `uid=an,ou=People` passed to `LdapTemplate.lookup(...)` is **relative**. Spring LDAP operates within the configured namespace.

Example repository reading the display name from a specific DN:

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonNameByUid(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "People")
            .add("uid", uid)
            .build();

        try {
            String name = ldapTemplate.lookup(
                relativeDn,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? null : (String) cn.get();
                }
            );
            return Optional.ofNullable(name);
        } catch (NameNotFoundException ex) {
            return Optional.empty();
        }
    }
}
```

This code chooses to interpret a **nonexistent DN** as no user found for a profile-reading use case. Other failures, such as dropped connections or missing permissions, continue propagating to the appropriate handler layer.

**Do not conflate these cases:**

- `lookup("uid=an,ou=People")` accesses a specific entry: nonexistence normally produces `NameNotFoundException`.
- `search(...)` with an **existing** search base and **no entries matching the filter**: normally returns an **empty list**, not `NameNotFoundException`.
- `search(...)` where the **search base itself does not exist**: may throw `NameNotFoundException`. Spring LDAP also provides configuration options specifically for this case.
- Entries or attributes hidden by **ACLs**: the application cannot conclusively determine existence from a read result alone.

If you want to prevent users from enumerating accounts, the public UI can return a generic message. Internally, you must still distinguish system failures from not-found cases for accurate monitoring and handling.

## 5. Authentication: Credential Errors vs. Connection Errors

When binding to LDAP fails, applications typically need to distinguish three categories:

| Category | Suggested Exception | Handling Direction |
| --- | --- | --- |
| Authentication failed | `AuthenticationException` or API-specific auth failure return | Do not expose user/password details to clients |
| Unsupported authentication mechanism | `AuthenticationNotSupportedException` | Check bind config, TLS, SASL, and server capabilities |
| Broken connection/service | `CommunicationException`, `ServiceUnavailableException` | Classify as infrastructure incident; bounded retry may apply |

**Not all Spring LDAP authentication APIs share the same error contract.** Some overloads of `LdapTemplate.authenticate(...)` return a `boolean`, while other overloads or Spring Security LDAP components signal authentication failures differently. Check the contract of **the exact API being called**.

Spring LDAP and Spring Security also define classes sharing the name `AuthenticationException` in **different exception hierarchies**, for example:

```text
org.springframework.ldap.AuthenticationException
org.springframework.security.core.AuthenticationException
javax.naming.AuthenticationException
```

Be careful not to import the wrong class when code handles both LDAP binds and web security. For login errors, prioritize preventing account enumeration, rate-limiting attempts, and keeping error messages free of sensitive details.

### 5.1. TLS and Pooling Can Alter Error Symptoms

Over LDAPS/StartTLS connections, a TLS handshake failure, invalid certificate, closed socket, or read timeout can surface as a communication exception, sometimes with `SSLException`, `SocketTimeoutException`, or `ConnectException` in the cause chain. **Never conclude "wrong password" solely because a bind failed**.

With LDAP connection pooling, connection errors can surface when borrowing a connection or using a stale one. Monitor latency, context creation failures, and pool health, and never blindly auto-retry write operations because the server may have already executed the command before the client lost the response.

## 6. Writing Entries: Recognizing Schema, Naming, and Permission Errors

`bind`, `modifyAttributes`, `rename`, and `unbind` can fail at multiple levels.

| Scenario | Exceptions to Check | What to Inspect |
| --- | --- | --- |
| Adding an entry at an existing DN | `NameAlreadyBoundException` | Duplicate key/RDN? Race condition? |
| Reading/modifying/deleting a nonexistent DN | `NameNotFoundException` | DN, parent DN, `ContextSource.base`, and ACLs |
| Invalid DN syntax | `InvalidNameException` | RDN escaping, DN ordering, using `LdapNameBuilder` |
| ObjectClass or attribute violates schema | `SchemaViolationException`, `InvalidAttributesException`, `InvalidAttributeValueException` | `MUST`/`MAY`, syntax, SINGLE-VALUE, objectClass types |
| Insufficient permission to modify entry | `NoPermissionException` or provider-mapped security error | Bind DN, ACLs, write rights on target branch |
| Unsupported operation | `OperationNotSupportedException` | Server/control/LDAP policy |
| Modifying/removing missing attribute | `NoSuchAttributeException` | Actual attribute set, ADD/REPLACE/REMOVE operation |

### 6.1. Example: Adding a Duplicate DN

Suppose the application executes:

```java
try {
    ldapTemplate.bind(relativeDn, null, attributes);
} catch (org.springframework.ldap.NameAlreadyBoundException ex) {
    // Report business key conflict or handle entry creation collision.
    throw new IllegalStateException("Directory entry already exists", ex);
}
```

Here `relativeDn` and `attributes` are prepared variables; `ldapTemplate.bind` is not idempotent. Do not blindly retry the exact same request when the cause is a duplicate DN.

If a workflow requires "create if not exists", design for concurrency. A naive "check existence then bind" pattern still has a **race condition**: two requests can both see no entry, and one will fail with `NameAlreadyBoundException`.

### 6.2. Distinguishing LDAP Errors from Java Data Errors

Not every exception raised while using Spring LDAP is an `org.springframework.ldap.NamingException`. For example:

```java
(AttributesMapper<String>) attrs -> attrs.get("cn").get().toString()
```

If `cn` is absent from the result, `attrs.get("cn")` can return `null` and trigger a `NullPointerException`. That is a bug in mapping logic or data assumptions—it does not automatically become an LDAP `NameNotFoundException`.

When categorizing failures, inspect **the origin**: did the LDAP operation fail, did the server schema reject it, or did the Java mapper mishandle the returned data?

## 7. Search: Filter Errors, Limits, and Incomplete Results

An LDAP search is affected simultaneously by **search base**, **scope**, **filter**, **requested attributes**, **size limit**, and **time limit**. Therefore, distinguish filter syntax errors from valid queries truncated by limits.

| Symptom | Exception/Behavior | Meaning |
| --- | --- | --- |
| Invalid filter | `InvalidSearchFilterException` or related parse/filter error | Invalid filter syntax or construction |
| No matching entries | Empty list if search base exists and search succeeded | Not an exception by default |
| Result count limit exceeded | `SizeLimitExceededException` | A partial subset of entries may have been returned |
| Time limit exceeded | `TimeLimitExceededException` | A partial subset of entries may have been returned |
| Other administrative limit | `LimitExceededException` / provider-related error | Check result code and server policy |
| Unable to follow/complete referrals | `PartialResultException` | Typically related to referrals and provider handling, not size limit |

### 7.1. Catching Limit-Exceeded Errors Properly

Example query with result limits searching users in `ou=People`:

```java
import java.util.List;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<String> searchPeople(
        LdapTemplate ldapTemplate, String departmentCode) {
    LdapQuery ldapQuery = query()
        .base("ou=People")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(50)
        .timeLimit(5000)
        .attributes("uid")
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is(departmentCode);

    try {
        return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("uid").get())
        );
    } catch (SizeLimitExceededException | TimeLimitExceededException ex) {
        // Do not treat data read before the error as a complete result set.
        throw new IllegalStateException(
            "Directory search did not complete", ex
        );
    }
}
```

This example assumes `ContextSource.base = dc=example,dc=org`. `.countLimit(50)` and `.timeLimit(5000)` pass limits through the Spring LDAP/JNDI query API; `5000` here is in **milliseconds** per `SearchControls` (equivalent to 5 seconds).

**Why not catch the exception and return `Collections.emptyList()`?** Because an empty list means **"the search completed successfully and no entries matched"**, whereas a limit error may mean **"not all data was traversed"**. In a synchronization job, conflating these could cause the program to mistakenly delete or deactivate accounts.

### 7.2. `PartialResultException` Does Not Mean Size/Time Limit

The name `PartialResultException` is easily mistaken for "incomplete results due to exceeding `sizeLimit`". In JNDI and Spring LDAP, this exception usually occurs **because of referrals** or how the JNDI provider handles references to other parts of the directory.

For example, Active Directory may return referrals during searches. Some JNDI configurations do not follow or handle referrals as expected, triggering `PartialResultException`.

`LdapTemplate` provides several related flags:

- `setIgnorePartialResultException(true)`: ignores this exception during searches when appropriate, often considered in AD environments with referral issues.
- `setIgnoreSizeLimitExceededException(true)`: can ignore size-limit exceeded errors during searches.
- `setIgnoreNameNotFoundException(true)`: can ignore nonexistent search-base errors during searches.

**Enable these only after understanding their impact.** Suppressing errors can cause callers to proceed with incomplete or empty results without realizing the query failed its objective. For full directory syncs, permission reconciliation, or tasks requiring completeness, ignoring these exceptions may be unacceptable.

Also distinguish `ReferralException` and `PartialResultException`: an error involving referrals to another server does not automatically indicate a result-limit issue.

## 8. Designing Exception Handling by Root Cause

A directory-access layer should define **which errors are handled locally, which are translated into business errors, and which propagate**. Controllers do not need to depend directly on every LDAP exception, yet root-cause information should not be discarded.

| Error Group | Should Retry? | Appropriate Response |
| --- | --- | --- |
| Nonexistent DN on optional read | No | May return `Optional.empty()` |
| Wrong user password | Never auto-retry | Generic login message; apply rate-limiting policy |
| Service account bind failure | Never retry indefinitely | Report config/credential issue, alert operations |
| Insufficient permissions | Never retry with same identity | Check ACLs, principal, and use case |
| Invalid DN/filter syntax | No | Fix DN/filter construction, validate input |
| Schema violation | No | Fix payload, mapping logic, or schema |
| NameAlreadyBound on create | Do not blindly repeat | Handle conflict or controlled idempotency |
| Communication/ServiceUnavailable | Possibly, in some cases | Bounded retry with backoff if operation is safe to repeat |
| SizeLimitExceeded | Usually do not retry verbatim | Narrow search, paginate, adjust quotas appropriately |
| TimeLimitExceeded | May retry if transient | Optimize filter/indexes and bound retries |
| PartialResult from referral | Depends on configuration | Verify referral policy and completeness requirements |

### 8.1. Establishing Error Boundaries in the Service Layer

Illustrative example classifying common errors while preserving `cause` across application layers:

```java
import java.util.List;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PeopleService {
    private final LdapTemplate ldapTemplate;

    public PeopleService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> listNames() {
        try {
            return ldapTemplate.search(
                "ou=People",
                "(objectClass=inetOrgPerson)",
                (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get()
            );
        } catch (SizeLimitExceededException
                 | TimeLimitExceededException ex) {
            throw new DirectoryQueryIncompleteException(
                "LDAP search was incomplete", ex
            );
        } catch (CommunicationException
                 | ServiceUnavailableException ex) {
            throw new DirectoryUnavailableException(
                "LDAP service unavailable", ex
            );
        } catch (NoPermissionException ex) {
            throw new DirectoryAccessDeniedException(
                "LDAP access denied", ex
            );
        }
    }

    public static class DirectoryQueryIncompleteException
            extends RuntimeException {
        public DirectoryQueryIncompleteException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static class DirectoryUnavailableException
            extends RuntimeException {
        public DirectoryUnavailableException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static class DirectoryAccessDeniedException
            extends RuntimeException {
        public DirectoryAccessDeniedException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

This snippet primarily illustrates an **error-translation policy**. In real systems, place domain exceptions in separate classes with centralized API-boundary handlers. Also, mappers must guard against missing attributes to avoid unintended `NullPointerException`s.

If the search finds nothing, the method returns an empty list. If connectivity fails, it surfaces `DirectoryUnavailableException`. If the query is truncated, the application receives `DirectoryQueryIncompleteException` and avoids treating partial data as complete.

### 8.2. Retries Must Distinguish Reads from Writes

For **search/lookup**, bounded retries with backoff and an overall deadline may be used on transient network errors. Never retry infinitely or flood the LDAP server with concurrent retries.

For **bind/modify/rename/unbind**, if the network drops right after the server applies the update but before the client receives the response, the client **cannot know whether the operation succeeded**. Blindly resending write commands can cause conflicts or unintended side effects. Establish state-verification flows, idempotency keys, or compensation logic before retrying.

### 8.3. Mapping to HTTP/API Without Leaking LDAP Internals

If a web API calls LDAP, one reference mapping is:

| Service-Layer Scenario | Reference Response |
| --- | --- |
| Optional profile read finds no entry | `404 Not Found` if confirming existence is permitted |
| Creating entry with duplicate key | `409 Conflict` if appropriate for business flow |
| Payload violates application rules | `400 Bad Request` after input validation |
| LDAP temporarily unavailable | `503 Service Unavailable` |
| Search timed out from downstream service | `504 Gateway Timeout` or appropriate application error code |
| Invalid login credentials | Generic message, HTTP status per authentication flow |
| LDAP ACL denies service account | Do not assume end-user lacks permissions; classify as internal config/authz issue |

These are **design guidelines**, not a mandatory 1:1 mapping rule. Specifically, an LDAP `NoPermissionException` caused by an under-privileged bind account does not automatically mean the HTTP client should receive `403`; it may indicate an application misconfiguration.

## 9. Diagnostics by Cause Chain and Context

When production logs "LDAP unavailable", engineers need to know **which operation** failed without logging sensitive data.

Information worth capturing:

| Detail | Helps Identify |
| --- | --- |
| Operation `bind` / `search` / `lookup` / `modify` | Stage that failed |
| Spring LDAP exception class | Application-layer error category |
| JNDI exception type in `getCause()` | Root or provider-level cause |
| LDAP result code if available | Distinguishes size/time limit, auth, schema, permission |
| Sanitized search base, scope, filter type | Query scope/breadth |
| Connect/bind/search latency | Whether slowness came from connect, auth, or search execution |
| LDAP system/endpoint identifier (redacted of secrets) | Which server failed |
| Request/correlation ID | Correlates logs across services |
| Retry count and final status | Evaluates recovery policy |

**Never log passwords, credentials, tokens, full employee records, or filters containing unredacted sensitive data.** Log the filter type, error code, and correlation ID instead of raw search values.

For TLS errors, check the root cause for `SSLHandshakeException` or `SSLException` and inspect the truststore/certificate properly. **Never disable certificate validation just to make queries work**. For network errors, distinguish connect timeouts from read timeouts and assess "did the server already receive the operation?".

### 9.1. Practical Diagnostic Sequence

```mermaid
flowchart TD
    A[Spring LDAP operation failed] --> B{Exception type?}
    B -->|NameNotFound| C[Check DN, base, scope, and ACLs]
    B -->|Authentication| D[Check bind principal and auth mechanism]
    B -->|Communication / ServiceUnavailable| E[Check network, TLS, and pool]
    B -->|Schema / InvalidName / InvalidFilter| F[Check schema and input construction]
    B -->|SizeLimit / TimeLimit| G[Check filter, indexes, limits, and paging]
    B -->|PartialResult| H[Check referrals and AD/JNDI policy]
    B -->|Other| I[Inspect cause and provider logs]
    C --> J[Apply handling per error category]
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
```

This flowchart guides investigation, though **specific context** always matters: the same network error can appear while acquiring a context, while a not-found result can be affected by read permissions or referrals.

## 10. Testing Exceptions in Spring LDAP

Tests should cover **application behavior on errors**, not just exception class names. Important scenarios:

| Scenario | How to Reproduce in Test Env | Expectation |
| --- | --- | --- |
| Lookup nonexistent DN | Query an uncreated entry | Returns `Optional.empty()` per design |
| Valid filter with no matches | Query existing branch with unmatched filter | Empty list, not confused with error |
| Invalid search base | Query nonexistent branch | Handle `NameNotFoundException` or ignore flag per policy |
| Wrong credentials | Bind test account with wrong password | Auth path fails without leaking password |
| ACL denies modification | Bind read-only account and attempt modify | Preserve permission error, no infinite retry |
| Wrong objectClass/attribute | Create entry violating MUST/MAY | Report schema error, not network outage |
| Create duplicate entry | Bind repeatedly to same DN | Handle conflict explicitly |
| Search exceeds size limit | Large test dataset with small limit | Never treat partial results as complete |
| Search exceeds time limit | Use limits/test env capable of reproducing | Properly recognize timeout/limit error |
| Referrals on AD or supporting server | Query branch returning referrals | Verify referral policy |
| Dropped connection/SSL handshake fail | Simulate invalid endpoint or certificate | Classify as infrastructure failure, protect sensitive data |

**Unit tests** are suited for verifying how services handle exceptions returned by Spring LDAP (e.g., mocking `LdapOperations` or wrapping a directory adapter). **Integration tests** are required to verify real JNDI/provider/server behavior: result codes, ACLs, referrals, time/size limits, and TLS.

An embedded test LDAP server may not reproduce every quirk of Active Directory or production LDAP servers. Choose fixtures and test environments close to the behaviors you need to guarantee.

### 10.1. Meaningful Unit Testing Mindset

For the `findCommonNameByUid` repository in Section 4, verify:

1. When `ldapTemplate.lookup(...)` returns a name, the repository returns `Optional.of(name)`.
2. When `lookup` throws `org.springframework.ldap.NameNotFoundException`, the repository returns `Optional.empty()`.
3. When `lookup` throws `org.springframework.ldap.CommunicationException`, the repository **does not** return `Optional.empty()`; the error propagates or is translated into a system error.

These three tests verify **the policy distinguishing "no data" from "LDAP is down"**, rather than merely mirroring code structure.

## 11. Common Mistakes

| Mistake | Harm | Fix |
| --- | --- | --- |
| Importing `javax.naming.NamingException` in a `catch` around `LdapTemplate` | Catches the wrong exception family, missing runtime errors | Use `org.springframework.ldap.NamingException` or specific subclasses |
| Treating every exception as `NameNotFoundException` | Turns connectivity/auth outages into empty data | Catch by specific cause |
| Catching `Exception` and returning an empty list | Hides incomplete searches | Distinguish success, no match, and incomplete/error |
| Unconditionally ignoring `PartialResultException` | Risk of silent data loss from referrals | Evaluate referral policy and completeness needs |
| Ignoring `SizeLimitExceededException` during sync | Treats truncated set as complete | Paginate and check completion status |
| Parsing every error via `getMessage()` | Fragile across servers/locales/providers | Rely on exception class, cause, and standard result codes |
| Retrying all writes on network loss | Risk of duplicating or corrupting already-applied server writes | Check state / enforce idempotency |
| Disabling TLS validation on errors | Breaks transport security | Fix certificates/truststore properly |
| Exposing raw LDAP exceptions to the UI | Leaks DNs, directory structure, principals | Map safe messages, keep details in internal logs |
| Mistaking mapper bugs for LDAP errors | Overlooks Java bugs or missing attributes | Validate and map attributes defensively |

## 12. Scenario Practice

Suppose a Spring LDAP system uses `ContextSource.base = dc=example,dc=org`. All Spring LDAP class names below belong to `org.springframework.ldap` unless noted otherwise.

**Exercise 1.** When calling `ldapTemplate.lookup("uid=an,ou=People")`, the API throws `NameNotFoundException`. For an optional profile-read endpoint, what handling is reasonable? Why shouldn't the same handling apply to `CommunicationException`?

**Exercise 2.** A `search` returns 50 entries and then throws `SizeLimitExceededException`. Can a synchronization job treat those 50 entries as the entire directory?

**Exercise 3.** Operations sees `PartialResultException` on Active Directory when searching a branch with referrals. Can you conclude the cause is an expired `timeLimit`? State what to check.

**Exercise 4.** In code using `LdapTemplate`, why is `catch (javax.naming.NamingException ex)` usually wrong for catching LDAP errors translated by the template?

**Exercise 5.** The application submits an entry addition missing the schema-required `sn`, and the server rejects it. Which exception group should you check? Should you retry the exact same request 3 times?

**Exercise 6.** A write request returns `CommunicationException` after the client sends a modify command. Can you be sure the server did not modify the data? Propose a handling strategy.

**Exercise 7.** Name three Spring LDAP exception types you must distinguish when designing a user-search API, and describe the corresponding action for each.

### Suggested Answers

1. You can translate `NameNotFoundException` into `Optional.empty()` or a 404 response per endpoint policy. `CommunicationException` is an infrastructure failure; returning empty hides the outage and misleads the business layer.
2. **No.** The query was truncated, with no proof all results were traversed. Paginate or split the query and verify completion status.
3. **No.** `PartialResultException` typically relates to referral handling; inspect JNDI referral policy, server configuration, `ignorePartialResultException`, and data completeness requirements.
4. Because Spring LDAP throws **runtime exceptions under `org.springframework.ldap`**. `javax.naming.NamingException` is JNDI's checked exception, typically present as the **cause** of the translated Spring exception.
5. You may see `SchemaViolationException` or an attribute-related exception depending on provider. Fix the payload/schema first; retrying identically will not resolve the cause.
6. **No.** The server may have applied the modification before the response was lost. Verify actual state before retrying and design idempotent operations where possible.
7. For example, `NameNotFoundException` (does not exist), `CommunicationException` (infrastructure outage), and `SizeLimitExceededException` (incomplete query). Each leads to a different decision.

## 13. Key Takeaways

- **JNDI:** LDAP access errors originate from **checked** `javax.naming.NamingException`.
- **Spring LDAP:** `LdapTemplate` translates many JNDI errors into **runtime** subclasses of `org.springframework.ldap.NamingException`. Inspect `cause` to trace the origin, while catching the exception types aligned with the API in use.
- **Not found**, **invalid credentials**, **connection/TLS errors**, **insufficient permissions**, **schema violations**, **filter errors**, and **search limits** require distinct handling.
- **`PartialResultException` typically involves referrals; `SizeLimitExceededException` and `TimeLimitExceededException` involve search limits.** Never treat data returned prior to an error as a complete result set.
- **Retries, logging, and API responses must stay safe:** never expose credentials, never blindly retry writes, and never automatically turn every error into empty data.

### References

- [Spring LDAP — Exception package `org.springframework.ldap`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/package-summary.html): list of runtime exceptions provided by Spring LDAP.
- [Spring LDAP — `LdapUtils.convertLdapException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapUtils.html): converts checked JNDI exceptions into Spring LDAP runtime exceptions.
- [Spring LDAP — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): resource handling, exceptions, and search/referral ignore settings.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, searching, authentication, and entry operations.
- [Java SE — `javax.naming.NamingException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NamingException.html): JNDI's checked exception hierarchy.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): search operations, bind, result codes, and referrals.
