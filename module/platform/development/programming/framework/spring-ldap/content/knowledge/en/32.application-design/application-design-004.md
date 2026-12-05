# Do Not Leak NamingException to the Business API

## 1. The Problem: Business Logic Should Not Have to Understand LDAP Protocol Errors

In **Spring LDAP**, applications typically read users, look up groups, authenticate, or update entries through **LdapTemplate**, **LdapClient**, and sometimes **ODM**. Beneath them sit **ContextSource** and JNDI, which throw exceptions from **javax.naming**, including **javax.naming.NamingException**. Spring LDAP translates many of these errors into runtime exceptions in the **org.springframework.ldap** package.

For example, an HR application reads an identity from **ou=people,dc=example,dc=org** and decides whether that person can join a project. A flawed design pushes infrastructure exceptions straight into the business contract:

~~~java
// NOT RECOMMENDED: business port depends on JNDI.
public interface EmployeeDirectory {
    Employee find(String login)
            throws javax.naming.NamingException;
}
~~~

Even if the port does not declare **throws**, a **domain service** that directly catches **org.springframework.ldap.CommunicationException** or **NameNotFoundException** is tightly coupled to LDAP.

The consequences are: changing schemas or LDAP access APIs can force edits in business classes; network outages can be mistaken for nonexistent accounts; the API can accidentally expose DNs, hostnames, principals, or raw error messages; business tests must mock library-specific exceptions; and retry policies and HTTP status mappings become inconsistent.

**Goal:** handle all JNDI/Spring LDAP exceptions inside the **LDAP adapter**, then translate them into **application-defined results or errors**. The domain service only understands concepts such as *not found*, *directory unavailable*, *invalid data*, or *integration access error*.

## 2. Two Different NamingExceptions

| Layer | Error Type | Technical Meaning |
| --- | --- | --- |
| Raw JNDI | **javax.naming.NamingException** | Checked exception from APIs such as **DirContext** and **Attribute.get()** |
| Spring LDAP | **org.springframework.ldap.NamingException** and subclasses | Runtime exception translated by Spring LDAP from JNDI errors |
| Application | e.g., **DirectoryFailure** | Neutral error with stable codes, decoupled from directory implementation |
| HTTP API | **ProblemDetail** or application-defined error response | Contains only user-appropriate error codes/messages; never serializes raw exceptions |

Several error categories worth distinguishing:

- **CommunicationException**: communication failure, potentially a dropped connection; verify the specific timeout error returned by the server/driver.
- **AuthenticationException**: bind failure; if the principal in use is a *service account*, this is an integration error—not an indication that an end user entered the wrong password.
- **NameNotFoundException**: a DN or search base no longer exists; interpretation depends on the operation.
- **NoPermissionException** and equivalent permission errors: the bind principal lacks the required permissions for the operation.
- DN syntax errors, schema violations, referrals, size limits, or mismatched attribute data: must never be automatically treated as *user not found*.

In Java 17, the standard JNDI package remains **javax.naming**; it does not become **jakarta.naming** simply because a project upgrades to Spring Boot 3.

Spring LDAP provides technical exception translation, but **it cannot decide all business semantics on its own**. The final boundary must be designed in the application's adapter and use cases.

## 3. Where the Error Boundary Sits

~~~mermaid
flowchart TB
    API["REST API"]
    UC["Use case / Application service"]
    PORT["DirectoryAccountReader (port)"]
    DOMAIN["Domain policy"]
    ADAPTER["SpringLdapAccountReader (adapter)"]
    MAP["LdapFailureTranslator"]
    LDAPAPI["LdapTemplate / LdapClient / ODM"]
    SOURCE["ContextSource, TLS, bind, timeout"]
    DIR[("Directory server")]

    API --> UC
    UC --> PORT
    UC --> DOMAIN
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> MAP
    ADAPTER --> LDAPAPI
    LDAPAPI --> SOURCE --> DIR
~~~

Happy path: **directory entry → adapter mapper → DirectoryAccount → use case**.

Error path: **JNDI/Spring LDAP exception → translator → DirectoryFailure or valid result → use case → API response**.

The **domain/application** layers do not import **javax.naming**, **org.springframework.ldap**, **DirContextOperations**, **Attributes**, **Name**, **LdapQuery**, or **LdapTemplate**. All DN, schema, filter, bind, pooling, and TLS handling stays in infrastructure.

## 4. Designing Results and the Error Classification Table

**Not found** should only be a normal outcome when a search completes successfully with no matches, not a catch-all label for every LDAP failure.

| Situation | Outcome at Application Port | Reason |
| --- | --- | --- |
| Query succeeds, zero entries | **Optional.empty()** | Valid search with no matching records |
| Query succeeds, one valid entry | **Optional.of(account)** | Data available to process |
| Multiple entries share a key expected to be unique | **AMBIGUOUS_RESULT** | Must not arbitrarily pick the first item |
| Entry missing ID, wrong attribute type, or violates mapper contract | **INVALID_DIRECTORY_DATA** | Schema, data, or read-permission error |
| Connection lost, LDAP unavailable | **UNAVAILABLE** | Potentially transient infrastructure outage |
| Service account cannot bind / lacks permission | **INTEGRATION_ACCESS_DENIED** | Integration credential/ACL issue |
| Other unclassified directory error | **OPERATION_FAILED** | Needs diagnostics; do not fake an empty result |

An **LdapTemplate.search()** call returning an empty list is the "not found" case. However, a **NameNotFoundException** from searching under a deleted or misconfigured **ou=people** may be an integration error. Do not write a blanket rule **NameNotFoundException → Optional.empty()** across all operations.

## 5. An Application Contract Independent of LDAP APIs

The examples below use Java 17, Spring LDAP, an illustrative OpenLDAP directory, and hypothetical packages. Each **public** class or interface must reside in its own appropriately named Java file.

~~~java
// domain/DirectorySubject.java
package com.example.staff.domain;

public record DirectorySubject(String sourceId, String entryId) {}
~~~

~~~java
// domain/DirectoryAccount.java
package com.example.staff.domain;

public record DirectoryAccount(
        DirectorySubject subject,
        String login,
        String displayName
) {}
~~~

~~~java
// application/DirectoryAccountReader.java
package com.example.staff.application;

import com.example.staff.domain.DirectoryAccount;
import java.util.Optional;

public interface DirectoryAccountReader {
    Optional<DirectoryAccount> findByLogin(String login);
}
~~~

The application defines an error type with **stable codes** and no Spring LDAP exception class names:

~~~java
// application/DirectoryFailure.java
package com.example.staff.application;

import java.util.Objects;

public final class DirectoryFailure extends RuntimeException {
    public enum Code {
        UNAVAILABLE,
        INTEGRATION_ACCESS_DENIED,
        INVALID_DIRECTORY_DATA,
        AMBIGUOUS_RESULT,
        OPERATION_FAILED
    }

    private final Code code;

    public DirectoryFailure(Code code, String safeMessage) {
        this(code, safeMessage, null);
    }

    public DirectoryFailure(
            Code code, String safeMessage, Throwable cause) {
        super(safeMessage, cause);
        this.code = Objects.requireNonNull(code);
    }

    public Code code() {
        return code;
    }
}
~~~

**DirectoryFailure** is an application exception. The optional **cause** helps internal diagnostics without forcing callers to import the underlying exception type. **Never include ex.getCause(), stack traces, or raw server messages in API responses.** If the system uses exception subtypes instead of an enum, ensure those types are still defined independently in the application layer.

## 6. A Translator in the Adapter Layer

The **LdapFailureTranslator** class centralizes translating Spring LDAP runtime exceptions into application errors:

~~~java
// infrastructure/ldap/LdapFailureTranslator.java
package com.example.staff.infrastructure.ldap;

import com.example.staff.application.DirectoryFailure;
import com.example.staff.application.DirectoryFailure.Code;

final class LdapFailureTranslator {
    DirectoryFailure translate(org.springframework.ldap.NamingException ex) {
        if (ex instanceof
                org.springframework.ldap.CommunicationException) {
            return new DirectoryFailure(
                    Code.UNAVAILABLE,
                    "Unable to connect to directory service", ex);
        }

        if (ex instanceof
                org.springframework.ldap.AuthenticationException) {
            return new DirectoryFailure(
                    Code.INTEGRATION_ACCESS_DENIED,
                    "Directory rejected system authentication", ex);
        }

        return new DirectoryFailure(
                Code.OPERATION_FAILED,
                "Directory could not complete the request", ex);
    }
}
~~~

This is an **intentionally minimal mapping**. In a real implementation, add classifications for insufficient permissions, timeouts, LDAP result codes, DN/schema errors, referrals, query limits, and write errors tailored to your Spring LDAP and server versions. Only map to **UNAVAILABLE** when there is clear evidence of an availability issue; unclassified errors belong in **OPERATION_FAILED** and should be logged for diagnosis.

Isolating the translator ensures all search, update, delete, and group-lookup methods share the same error contract. When switching from **LdapTemplate** to **LdapClient** or **ODM**, the application service does not need to change how it catches errors.

## 7. Example Adapter with LdapTemplate

Assume **ContextSource.base = dc=example,dc=org** and the user search branch is **ou=people**. The following class uses **LdapQueryBuilder** to escape filters and **ContextMapper** to map entries to the application model:

~~~java
// infrastructure/ldap/SpringLdapAccountReader.java
package com.example.staff.infrastructure.ldap;

import com.example.staff.application.DirectoryAccountReader;
import com.example.staff.application.DirectoryFailure;
import com.example.staff.application.DirectoryFailure.Code;
import com.example.staff.domain.DirectoryAccount;
import com.example.staff.domain.DirectorySubject;
import java.util.List;
import java.util.Optional;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Repository;

@Repository
public final class SpringLdapAccountReader
        implements DirectoryAccountReader {

    private final LdapTemplate ldap;
    private final LdapFailureTranslator translator =
            new LdapFailureTranslator();

    public SpringLdapAccountReader(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    @Override
    public Optional<DirectoryAccount> findByLogin(String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException(
                    "Login must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "entryUUID")
                .where("uid").is(login);

        try {
            List<DirectoryAccount> rows = ldap.search(
                    query, (ContextMapper<DirectoryAccount>) this::mapEntry);

            if (rows.isEmpty()) {
                return Optional.empty();
            }
            if (rows.size() > 1) {
                throw new DirectoryFailure(
                        Code.AMBIGUOUS_RESULT,
                        "Directory has multiple entries with the same identifier");
            }
            return Optional.of(rows.get(0));
        } catch (org.springframework.ldap.NamingException ex) {
            throw translator.translate(ex);
        }
    }

    private DirectoryAccount mapEntry(Object ctx) {
        DirContextOperations entry = (DirContextOperations) ctx;
        String uid = entry.getStringAttribute("uid");
        String uuid = entry.getStringAttribute("entryUUID");
        if (uid == null || uid.isBlank()
                || uuid == null || uuid.isBlank()) {
            throw new DirectoryFailure(
                    Code.INVALID_DIRECTORY_DATA,
                    "Entry is missing required identifier attributes");
        }
        return new DirectoryAccount(
                new DirectorySubject("corp-openldap", uuid),
                uid, entry.getStringAttribute("cn"));
    }
}
~~~

Key takeaways from this design:

1. **Not found** produces **Optional.empty()**, and only after the search returns an empty list.
2. **Connection loss** goes through **LdapFailureTranslator**, rather than turning into an empty result.
3. **Duplicate or invalid entries** produce an application **DirectoryFailure** without needing to throw **NamingException**.
4. **Filters** are built with the query builder instead of concatenating **"(uid=" + login + ")"**, preventing special-character bugs and LDAP injection.
5. **entryUUID** is specific to the assumed OpenLDAP schema. Active Directory typically uses **objectGUID** (binary), requiring a different mapper; do not use DNs or emails as durable identifiers.
6. **Search base** is **ou=people** relative to the base DN in ContextSource; avoid appending **dc=example,dc=org** a second time.

The example focuses on the exception boundary and omits pagination, caching, metrics, timeouts, and multi-directory configuration. Those belong in the adapter/configuration without changing the business interface.

## 8. Handling Checked NamingException When Using JNDI Directly

Some legacy code or specialized mappers still read **javax.naming.directory.Attributes** directly. For example, **Attribute.get()** can throw **javax.naming.NamingException**. Catch it in infrastructure rather than declaring **throws** on the port:

~~~java
// infrastructure/ldap/JndiAttributeReader.java
package com.example.staff.infrastructure.ldap;

import com.example.staff.application.DirectoryFailure;
import com.example.staff.application.DirectoryFailure.Code;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

final class JndiAttributeReader {

    String readOptionalString(Attributes attrs, String attributeName) {
        Attribute attribute = attrs.get(attributeName);
        if (attribute == null) {
            return null;
        }

        try {
            Object raw = attribute.get();
            if (raw == null) {
                return null;
            }
            if (!(raw instanceof String value)) {
                throw new DirectoryFailure(
                        Code.INVALID_DIRECTORY_DATA,
                        "Attribute type does not match schema");
            }
            return value;
        } catch (NamingException ex) {
            throw new DirectoryFailure(
                    Code.INVALID_DIRECTORY_DATA,
                    "Unable to read LDAP entry attribute", ex);
        }
    }
}
~~~

In the example above, the context is **reading an attribute value from an already-fetched entry**, so an error is treated as a data-reading problem. If the operation is **DirContext.search()**, **bind()**, or **modifyAttributes()**, a checked exception may indicate lost connectivity, authentication failure, missing permissions, or schema errors. Classify it by **subtype and operation context**, rather than mapping every **javax.naming.NamingException** to **INVALID_DIRECTORY_DATA**.

General rule: **keep technical details for diagnostics in the infrastructure layer**, and pass only neutral results and error types across the port.

## 9. Why NameNotFoundException Does Not Equal 404

In practice, the exception's class name alone is not enough to conclude that a **business account** does not exist.

| LDAP Operation | What Happened? | Interpretation |
| --- | --- | --- |
| Search under a valid branch | Returns 0 entries | **Optional.empty()** |
| Search with an invalid search base | Throws name-not-found error | Configuration or directory structure error |
| Lookup by specific DN | Entry was deleted | May represent "entry absent" if the lookup contract allows it |
| Modify by a previously found DN | Entry was renamed/moved across OUs before the write | Concurrency/conflict error; may require re-lookup |
| Principal lacks read access to a directory branch | Server hides results or denies the operation | Do not conclude the account was deleted |

Avoid writing this in a shared helper used across all operations:

~~~java
// WRONG if applied without considering context:
catch (org.springframework.ldap.NameNotFoundException ex) {
    return Optional.empty();
}
~~~

If a **direct DN lookup** use case defines nonexistence as a valid result, place that specific exception handling right beside the lookup call and cover it with tests. For **searches**, distinguish valid empty results from search-base or configuration errors.

## 10. Separating End-User Authentication Errors from Service Bind Errors

Two scenarios look similar on the surface yet mean completely different things:

**A. The service account fails to bind.** The backend uses **ContextSource** with a service account to read **uid**, **cn**, and LDAP groups. If credentials expire or ACLs are missing, the failure is an integration outage. Do not return HTTP **401 Unauthorized** as if the end user entered a wrong password.

**B. The end user enters a wrong password.** The application uses a separate authentication port, implemented via user bind or **Spring Security LDAP**. Invalid credentials are a normal authentication outcome and should not reveal whether the account exists. If the server is unavailable, that is an infrastructure failure; do not silently treat it as a bad password.

Keep the two contracts separate:

~~~java
// Illustrates two independent ports, placed in separate files.
public interface DirectoryAccountReader {
    Optional<DirectoryAccount> findByLogin(String login);
}

public interface DirectoryCredentialVerifier {
    boolean verify(String login, char[] password);
}
~~~

This snippet illustrates signatures only, assuming types are imported. In production, **DirectoryCredentialVerifier** may return a richer authentication result type to distinguish *invalid credentials* from *directory unavailable*. Do not store passwords or **userPassword** in domain models, do not log credentials, and manage password memory buffers properly.

## 11. Application Services and REST Receive Only Application Errors

When the adapter works properly, the use case does not need to know which LDAP field failed. It receives either a model or a classified error.

~~~java
// application/AccountNotFound.java
package com.example.staff.application;

public final class AccountNotFound extends RuntimeException {
    public AccountNotFound() {
        super("Account not found");
    }
}
~~~

~~~java
// application/GetAccount.java
package com.example.staff.application;

import com.example.staff.domain.DirectoryAccount;
import org.springframework.stereotype.Service;

@Service
public final class GetAccount {
    private final DirectoryAccountReader directory;

    public GetAccount(DirectoryAccountReader directory) {
        this.directory = directory;
    }

    public DirectoryAccount execute(String login) {
        return directory.findByLogin(login)
                .orElseThrow(AccountNotFound::new);
    }
}
~~~

The HTTP layer can use **ProblemDetail** from Spring Framework 6 / Spring Boot 3:

~~~java
// api/DirectoryErrorAdvice.java
package com.example.staff.api;

import com.example.staff.application.AccountNotFound;
import com.example.staff.application.DirectoryFailure;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public final class DirectoryErrorAdvice {

    @ExceptionHandler(AccountNotFound.class)
    public ResponseEntity<ProblemDetail> notFound(AccountNotFound ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Account does not exist");
        problem.setProperty("code", "ACCOUNT_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(DirectoryFailure.class)
    public ResponseEntity<ProblemDetail> onDirectoryFailure(
            DirectoryFailure ex) {
        HttpStatus status = switch (ex.code()) {
            case UNAVAILABLE -> HttpStatus.SERVICE_UNAVAILABLE;
            case INTEGRATION_ACCESS_DENIED,
                 INVALID_DIRECTORY_DATA,
                 AMBIGUOUS_RESULT,
                 OPERATION_FAILED -> HttpStatus.BAD_GATEWAY;
        };
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                status, "Temporarily unable to process directory data");
        problem.setProperty("code", ex.code().name());
        return ResponseEntity.status(status).body(problem);
    }
}
~~~

Choosing **502 Bad Gateway** or **503 Service Unavailable** here is an **illustrative policy**. Depending on the service type and API conventions, certain integration errors may map to 500 or 503. The invariant is that **HTTP 404 represents only a resource genuinely not found per the contract**, whereas bind errors or server outages are never disguised as 404. Status **401/403** is reserved for end-user authentication/authorization policies, not mechanically applied to service-account failures.

Never return **ex.getCause()**, raw server messages, DNs, filters, bind DNs, or stack traces in responses. Use a **correlation ID** to tie public error messages to internal monitoring records.

## 12. Retries, Timeouts, and Write Operations

Exception classification informs whether to retry or abort, but **it does not make every LDAP operation idempotent**.

| Situation | Suggested Policy |
| --- | --- |
| Search fails with a transient communication error | Bounded retry with backoff/jitter and timeout |
| Search succeeds with an empty list | Handle as absent result; do not retry like an outage |
| Invalid service-account credentials | Do not hammer with retries; alert secret/ACL administrators |
| Entry missing required attribute | Check schema, data, and permissions; do not retry infinitely |
| LDAP write times out | Write may have succeeded; check state before repeating |
| Modify on old DN after rename/move | Re-lookup by stable ID and handle conflict |
| Prolonged outage | Circuit breaker, concurrency limits, and appropriate API messaging |

For example, **LdapTemplate.modifyAttributes()** may have updated the entry before the client lost connection prior to receiving the response. Blindly retrying a group-add or multi-system write can cause unintended side effects. For writes, evaluate **idempotency**, state re-verification, and which data source owns the state.

JPA's **@Transactional** does not automatically open a shared transaction with LDAP. When a use case writes to both SQL and the directory, the application service needs an explicit consistency, retry, or compensation policy.

For LDAP results affecting **access control**, an outage must never turn into "grant access." Depending on sensitivity, apply a fail-closed policy and enforce a maximum cache age.

## 13. ContextSource, TLS, Pooling, and Error Observability

The infrastructure layer should configure connections centrally—for instance, in Spring Boot:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Verify that **LDAPS** or **StartTLS** is configured properly with a truststore, certificate, and hostname validation; never disable TLS verification as a temporary workaround for handshake errors in production. Grant the LDAP read account least privilege and manage secrets outside source code.

Set **connect/read timeouts**, query size limits, referral policies, and **pooling** appropriate for your server and library. Stateful bind connections must be reused safely; never share connections carelessly across different principals. If the application uses multiple **ContextSource** instances, error metrics should include the directory source ID (without logging credentials).

At a minimum, observe:

- Lookup request counts and latency by operation type.
- Rates of **UNAVAILABLE**, **INTEGRATION_ACCESS_DENIED**, **INVALID_DIRECTORY_DATA**, and **OPERATION_FAILED**.
- Retry counts, final outcomes, and alerts when LDAP is slow or unreachable.
- **Correlation ID**, operation name, and source ID sufficient for tracing without logging sensitive data.

Raw LDAP messages sometimes include DNs, filters, or system details. If detailed diagnostics must be logged, enforce log protection and restricted access; client responses must still use only safe messages.

## 14. Strategy for Testing the Error Boundary

**Application service unit tests** require no LDAP server. The port can be replaced with a fake that returns application values or throws **DirectoryFailure**:

~~~java
// Place inside a JUnit 5 @Test method.
DirectoryAccountReader failingDirectory = login -> {
    throw new DirectoryFailure(
            DirectoryFailure.Code.UNAVAILABLE,
            "Unable to connect to directory service");
};
GetAccount useCase = new GetAccount(failingDirectory);

DirectoryFailure error = org.junit.jupiter.api.Assertions.assertThrows(
        DirectoryFailure.class,
        () -> useCase.execute("lan"));
org.junit.jupiter.api.Assertions.assertEquals(
        DirectoryFailure.Code.UNAVAILABLE, error.code());
~~~

**Translator and adapter unit tests** should cover:

| Simulated Scenario | Expected Outcome |
| --- | --- |
| Search returns empty list | **Optional.empty()** |
| Search returns one valid entry | **DirectoryAccount** with ID and login |
| Search returns two entries with duplicate login | **AMBIGUOUS_RESULT** |
| Missing **entryUUID** or **uid** | **INVALID_DIRECTORY_DATA** |
| Spring LDAP **CommunicationException** | **UNAVAILABLE** |
| Spring LDAP **AuthenticationException** from service account | **INTEGRATION_ACCESS_DENIED** |
| **NameNotFoundException** due to invalid search base | Integration failure, not empty |
| **javax.naming.NamingException** raised in JNDI mapper | Translated into application error |
| Login contains asterisks, parentheses, backslashes | Filter properly escaped, no unintended entries matched |

**Integration tests** with a schema-compatible LDAP server (an OpenLDAP test container or test directory) should verify: base/search base configuration, entries with complete and missing attributes, insufficient bind permissions, invalid TLS/certificates, disconnects/timeouts, OU moves, update operations, and error responses at the REST boundary. For Active Directory, separately test **objectGUID**, **sAMAccountName**, and AD-specific attributes/ACLs.

You can add architectural checks via ArchUnit or import reviews: the **domain** and **application** packages must never reference **javax.naming**, **org.springframework.ldap**, or infrastructure mapper/persistence classes.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Port declares **throws NamingException** | Business code depends on JNDI | Port returns only application models and exceptions |
| Domain service catches **CommunicationException** | Infrastructure logic spreads | Keep translator inside the LDAP adapter |
| Catching all errors and returning **Optional.empty()** | Outages look like nonexistent accounts | Return empty only when a completed search has zero results |
| Returning 404 for every **NameNotFoundException** | Misconfigured base/DN errors are hidden | Classify by operation context |
| Returning HTTP 401 on service-account bind errors | End users mistakenly think their password is wrong | Return 5xx integration error per API policy |
| Returning **ex.getMessage()** or raw cause in responses | Leaks internal system information | Stable error codes, safe messages, correlation ID |
| Retrying all errors and all writes | Increases load, causes unsafe duplicate writes | Bounded retries and idempotency checks |
| Mapper ignores wrong attribute type | Inconsistent domain data | Return **INVALID_DIRECTORY_DATA** |
| Swapping LDAP client forces edits to business services | No real architectural boundary | Keep ports/error contracts library-independent |

## 16. Practice Exercise

A system exposes **GET /employees/{login}**, currently catching **Exception** and returning HTTP 404 for any failure. When LDAP times out, active employees appear as "deleted"; when a group update fails, the JSON response exposes the raw JNDI message.

Practice tasks:

1. Design **DirectoryAccountReader** without DNs, **NamingException**, or Spring LDAP classes.
2. Classify directory unavailable, bind failure, missing ACL, entry missing attributes, 0-entry search, and duplicate-login entries.
3. Implement **LdapFailureTranslator** and specify when a **NameNotFoundException** counts as a valid absent result.
4. Build a REST error handler that separates **404** from **5xx** integration failures without leaking technical details.
5. Write application unit tests with a fake port, translator tests, and LDAP integration tests for timeouts, bad certificates, bad ACLs, and filters with special characters.
6. Explain why a timed-out LDAP write should not be blindly retried when the client does not know whether the server committed the change.

When reviewing your design, verify all six criteria: **independent port**, **absence distinct from outage**, **explicit error codes**, **mapping inside adapter**, **safe responses**, and **tests for every error category**.

**Conclusion:** not leaking **NamingException** to the business API means keeping all JNDI/Spring LDAP exception details inside the directory access layer. The adapter translates them into classified application errors, the domain service handles business semantics, and the API returns consistent, safe responses. This design remains resilient across changes to schemas, ContextSource, **LdapTemplate**, **LdapClient**, ODM, or the directory server.
