# Converting NamingException to the Spring LDAP Exception Hierarchy

The Java Naming and Directory Interface (JNDI) uses `javax.naming.NamingException` to report errors when operating against a directory. This is a **checked exception**: Java code calling `DirContext.lookup`, `search`, or `modifyAttributes` directly must handle or declare the exception. When using Spring LDAP, applications typically operate via `LdapTemplate` or repositories; the framework translates JNDI errors into **Spring LDAP's own runtime exception hierarchy** so business code does not have to repeat `try/catch` blocks around every operation.

The primary conversion API is:

~~~java
org.springframework.ldap.support.LdapUtils
        .convertLdapException(javax.naming.NamingException)
~~~

The result is an exception in the `org.springframework.ldap` package, usually the class corresponding to the original JNDI type; if no specialized class matches, Spring LDAP uses `UncategorizedLdapException`. These Spring LDAP exceptions are **unchecked** and preserve the original cause for diagnostics.

There is a very common point of confusion: `org.springframework.ldap.NamingException` extends `NestedRuntimeException`, **not `org.springframework.dao.DataAccessException`**. Therefore, you should not assume that `catch (DataAccessException)` will catch every LDAP error.

This lesson belongs to the **Spring Architecture** chapter of the `SPRING_DATA_LDAP` module. We will trace an error from JNDI to Spring LDAP, examine the exception hierarchy, see how `LdapTemplate` translates errors automatically, learn when you must call `LdapUtils.convertLdapException` yourself, and build service layers and HTTP error handlers with clear semantics. Examples use DNs, `objectClass`, schemas, repositories/`LdapTemplate`, CRUD, safe filters, and a test directory to place exceptions in proper context.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `javax.naming.NamingException` from `org.springframework.ldap.NamingException`.
2. Explain why JNDI uses checked exceptions while Spring LDAP provides an unchecked exception hierarchy.
3. Describe how `LdapUtils.convertLdapException` maps a JNDI type to its corresponding Spring LDAP type.
4. Recognize common classes such as `NameNotFoundException`, `NameAlreadyBoundException`, `AuthenticationException`, `CommunicationException`, and `SchemaViolationException`.
5. Distinguish Spring LDAP `NamingException` from Spring Framework `DataAccessException`.
6. Know which operations through `LdapTemplate`/repositories already translate exceptions and which direct JNDI calls require manual translation.
7. Preserve the cause/root cause rather than classifying errors by comparing message strings.
8. Handle errors according to business semantics: not found, duplicate DN, invalid schema data, insufficient permissions, and directory temporarily unavailable.
9. Design a `@RestControllerAdvice` that does not leak DNs, Bind DNs, filters, credentials, or internal diagnostics.
10. Write unit tests for exception conversion and integration tests with an LDAP server.
11. Understand the effect of unchecked exceptions on transaction rollback and the limits of transactions over LDAP.

## 2. Context: Same Error, Two Different APIs

Suppose the directory has the tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=engineering
└── ou=service
    └── cn=svc-directory-reader
~~~

Lan's entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
~~~

Suppose the application wants to look up:

~~~text
uid=unknown,ou=people,dc=example,dc=org
~~~

With raw JNDI:

~~~java
DirContext ctx = ...;
try {
    Object entry = ctx.lookup(
            "uid=unknown,ou=people,dc=example,dc=org");
} catch (javax.naming.NamingException ex) {
    // JNDI requires handling the checked exception.
}
~~~

With Spring LDAP:

~~~java
Object entry = ldapTemplate.lookup(
        "uid=unknown,ou=people",
        mapper);
~~~

If the DN does not exist, Spring LDAP can throw `org.springframework.ldap.NameNotFoundException`. Calling code does not need to declare `throws javax.naming.NamingException`, yet it must still decide whether this error is a valid "no data" case in the use case or an error to propagate.

**Changing the exception type does not make the directory handle errors by itself.** It standardizes how Java represents errors so service and API layers can classify and handle them consistently.

## 3. Three Layers to Distinguish

~~~mermaid
flowchart TD
    A["LDAP Server / JNDI provider"] --> B["javax.naming.NamingException<br/>checked"]
    B --> C["Spring LDAP translation<br/>LdapUtils.convertLdapException"]
    C --> D["org.springframework.ldap.*<br/>unchecked hierarchy"]
    D --> E["Application service<br/>domain outcome / domain exception"]
    E --> F["REST / message handler<br/>safe HTTP response"]
~~~

| Layer | Example | Responsibility |
| --- | --- | --- |
| JNDI/provider | `javax.naming.NameNotFoundException` | Represents the error according to the Java Naming API. |
| Spring LDAP | `org.springframework.ldap.NameNotFoundException` | Specialized runtime exception, preserving cause. |
| Business service | `PersonNotFoundException` or `DirectoryUnavailableException` | Translates technical errors into application semantics. |
| API | `404`, `409`, `503` | Returns responses fitting the HTTP contract without exposing directory internals. |

### 3.1. JNDI NamingException is a checked exception

`javax.naming.NamingException` extends `Exception`. Direct JNDI operations typically declare `throws NamingException`:

- `Context.lookup` / `DirContext.lookup`.
- `DirContext.getAttributes`.
- `DirContext.search`.
- `DirContext.bind` / `rebind` / `unbind`.
- `DirContext.modifyAttributes`.
- `Context.rename`.

When calling directly, Java forces you to catch or declare it. This is how JNDI requires callers to consider errors at the directory I/O boundary.

### 3.2. Spring LDAP NamingException is an unchecked exception

`org.springframework.ldap.NamingException` is the base class in Spring LDAP's exception hierarchy. It extends `org.springframework.core.NestedRuntimeException`, making it a **runtime exception**.

Spring LDAP provides subclasses mirroring many common JNDI types. Code using `LdapTemplate` does not have to write a catch block around every operation, while still being able to catch specific types when a use case demands it.

### 3.3. Spring LDAP NamingException is not DataAccessException

These two branches are independent:

~~~text
java.lang.RuntimeException
└── org.springframework.core.NestedRuntimeException
    ├── org.springframework.ldap.NamingException
    │   ├── org.springframework.ldap.NameNotFoundException
    │   ├── org.springframework.ldap.CommunicationException
    │   └── ...
    └── org.springframework.dao.DataAccessException
        └── data access errors belonging to the Spring DAO hierarchy
~~~

`DataAccessException` is the base class in Spring Framework's data access exception hierarchy. Spring LDAP defines a separate hierarchy mirroring JNDI's NamingException. **Do not write logic that only catches `DataAccessException` and assume it catches every error thrown by `LdapTemplate`.**

If an application has a separate adapter that intentionally converts LDAP errors into DAO/domain exceptions, that is an architectural choice of the application and must be explicitly visible in code.

## 4. Structure of the Spring LDAP Exception Hierarchy

The Spring LDAP exception hierarchy mirrors JNDI's parent-child relationships closely so code can catch at either a specific level or the base class.

~~~mermaid
classDiagram
    class RuntimeException
    class NestedRuntimeException
    class SpringLdapNamingException
    class NamingSecurityException
    class LimitExceededException
    class LinkException
    RuntimeException <|-- NestedRuntimeException
    NestedRuntimeException <|-- SpringLdapNamingException
    SpringLdapNamingException <|-- NamingSecurityException
    SpringLdapNamingException <|-- LimitExceededException
    SpringLdapNamingException <|-- LinkException
    NamingSecurityException <|-- AuthenticationException
    NamingSecurityException <|-- AuthenticationNotSupportedException
    NamingSecurityException <|-- NoPermissionException
    LimitExceededException <|-- SizeLimitExceededException
    LimitExceededException <|-- TimeLimitExceededException
    LinkException <|-- LinkLoopException
    LinkException <|-- MalformedLinkException
~~~

The name `SpringLdapNamingException` in the diagram is just a shorthand label to distinguish it from JNDI; the actual Java class is `org.springframework.ldap.NamingException`.

### Common exception classes

| Spring LDAP exception | Close JNDI counterpart | Example situation |
| --- | --- | --- |
| `NamingException` | Base class | LDAP error not handled by a more specific subclass. |
| `NameNotFoundException` | `javax.naming.NameNotFoundException` | Lookup DN does not exist. |
| `NameAlreadyBoundException` | `javax.naming.NameAlreadyBoundException` | Adding an entry at an already existing DN. |
| `AuthenticationException` | `javax.naming.AuthenticationException` | Bind failed according to provider mechanism. |
| `AuthenticationNotSupportedException` | `javax.naming.AuthenticationNotSupportedException` | Server/provider does not support the requested authentication type. |
| `NoPermissionException` | `javax.naming.NoPermissionException` | Insufficient permissions per JNDI result mapped by the provider. |
| `CommunicationException` | `javax.naming.CommunicationException` | Network communication error with the directory. |
| `ServiceUnavailableException` | `javax.naming.ServiceUnavailableException` | Directory/service is unavailable. |
| `InvalidNameException` | `javax.naming.InvalidNameException` | Invalid DN according to parser/provider. |
| `InvalidSearchFilterException` | `javax.naming.directory.InvalidSearchFilterException` | Invalid filter syntax. |
| `SchemaViolationException` | `javax.naming.directory.SchemaViolationException` | Entry/attribute violates schema. |
| `InvalidAttributeValueException` | `javax.naming.directory.InvalidAttributeValueException` | Invalid attribute value. |
| `NoSuchAttributeException` | `javax.naming.directory.NoSuchAttributeException` | Requested attribute does not exist per provider result. |
| `SizeLimitExceededException` | `javax.naming.SizeLimitExceededException` | Search exceeded entry count limit. |
| `TimeLimitExceededException` | `javax.naming.TimeLimitExceededException` | Search exceeded time limit. |
| `PartialResultException` | `javax.naming.PartialResultException` | Only partial results received, often related to referrals/topology. |
| `LdapReferralException` / `ReferralException` | JNDI/LDAP Referral | Server returned a referral requiring a handling policy. |
| `UncategorizedLdapException` | No specialized class found | JNDI NamingException without a specific mapping. |

This table is a mapping by **Java exception type**, not a fixed conversion table from every LDAP result code to a single Java class. How the provider interprets responses depends on the JNDI implementation and directory server.

## 5. What Does LdapUtils.convertLdapException Do?

The method:

~~~java
import javax.naming.NamingException;
import org.springframework.ldap.support.LdapUtils;

org.springframework.ldap.NamingException converted =
        LdapUtils.convertLdapException(original);
~~~

takes a `javax.naming.NamingException` and returns its **Spring LDAP runtime equivalent**.

Conceptually:

1. Inspects the original JNDI exception type.
2. Selects the corresponding Spring LDAP subclass if a mapping exists.
3. Creates the Spring LDAP exception and retains the JNDI exception as its cause.
4. If no specialized mapping exists, uses `UncategorizedLdapException`.

### Mapping example

~~~java
javax.naming.NameNotFoundException original =
        new javax.naming.NameNotFoundException(
                "uid=missing,ou=people");

org.springframework.ldap.NamingException translated =
        LdapUtils.convertLdapException(original);

assert translated
        instanceof org.springframework.ldap.NameNotFoundException;
assert translated.getCause() == original;
~~~

Not every detail returned by an LDAP server is turned into a standardized field readable the exact same way. Never manually parse `getMessage()` looking for strings like `"49"`, `"50"`, or `"32"`.

### Preserving the cause

`NestedRuntimeException` preserves the cause and provides utilities for accessing the root cause. Depending on the root cause, `org.springframework.ldap.NamingException` also exposes methods such as `getExplanation()`, `getRemainingName()`, `getResolvedName()`, and `getResolvedObj()`.

This information is helpful for internal diagnostics, yet may contain DNs or directory data. Never include it directly in public responses.

## 6. Does LdapTemplate Already Translate Exceptions?

**Operations through `LdapTemplate` are designed to handle JNDI plumbing and convert NamingException into the Spring LDAP hierarchy.** Callers typically receive Spring LDAP runtime exceptions rather than checked JNDI exceptions.

Example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public DirectoryPerson findByUid(
        LdapTemplate ldapTemplate, String uid) {

    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    return ldapTemplate.lookup(
            dn,
            attrs -> new DirectoryPerson(
                    (String) attrs.get("uid").get(),
                    (String) attrs.get("cn").get()
            )
    );
}
~~~

This is a lookup via `LdapTemplate`; if the entry does not exist, the error will be represented by the corresponding Spring LDAP exception. Code does not need to catch `javax.naming.NamingException`.

### Why can LdapTemplate do this?

`LdapTemplate` wraps the repetitive steps:

- Acquires a context from `ContextSource`.
- Executes the JNDI operation.
- Iterates and closes `NamingEnumeration` during Search.
- Closes the context per lifecycle rules.
- Converts JNDI exceptions encountered during the operation via `LdapUtils.convertLdapException`.

This is a key reason to use `LdapTemplate` for routine LDAP access code.

### Search and Lookup do not share the same "not found" semantics

An easily overlooked point in the `LdapOperations` Javadoc:

- `lookup(dn, mapper)` looks up **a specific DN**. A nonexistent DN is typically represented by Spring LDAP's `NameNotFoundException`.
- Some `search(...)` overloads treat a `NameNotFoundException` at the search base as **no results**, returning an empty list instead of throwing an error.

Therefore, do not apply the exact same "NameNotFound = 404" handler to every operation without considering semantics. A search returning `[]` may be a normal outcome; looking up a DN that must exist may need to be translated into "person not found".

## 7. When Calling JNDI Directly, Translate Exceptions Manually

There are cases where you must work directly with `DirContext`: using specialized JNDI APIs, request/response controls, or integrating a library without a Spring LDAP adapter.

In those cases, JNDI calls still throw checked `javax.naming.NamingException`. You can translate it into the Spring LDAP hierarchy at the adapter boundary.

~~~java
package com.example.directory.adapter;

import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public class RawJndiDirectoryAdapter {

    private final ContextSource contextSource;

    public RawJndiDirectoryAdapter(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public Object lookup(String relativeDn) {
        DirContext context = null;
        try {
            context = contextSource.getReadOnlyContext();
            return context.lookup(relativeDn);
        } catch (NamingException ex) {
            // Convert checked JNDI exception into Spring LDAP runtime exception.
            throw LdapUtils.convertLdapException(ex);
        } finally {
            // Release context whether operation succeeds or fails.
            LdapUtils.closeContext(context);
        }
    }
}
~~~

In this example:

- `ContextSource` is Spring LDAP's abstraction.
- `getReadOnlyContext()` uses the source's configured default Bind settings.
- `context.lookup(...)` is a JNDI API, so it throws `javax.naming.NamingException`.
- `convertLdapException` translates errors from the JNDI call into Spring LDAP exceptions.
- `closeContext` releases the context on every execution path.

If `getReadOnlyContext()` fails, it may already throw a Spring LDAP runtime exception from ContextSource; the JNDI catch block above only catches checked exceptions from direct JNDI calls. There is no need to catch and re-convert an already translated Spring LDAP exception.

### Do not convert every exception into UncategorizedLdapException

Do not write:

~~~java
try {
    return context.lookup(dn);
} catch (Exception ex) {
    throw new UncategorizedLdapException(ex);
}
~~~

Doing so erases the distinction between:

- Nonexistent DN.
- Bind failure.
- TLS/network error.
- Insufficient permissions.
- Invalid schema.
- Programming bugs such as NullPointerException.

Convert only **JNDI NamingException** using the method designed for that purpose. Programming bugs or business errors should retain their type and be handled at the appropriate layer.

## 8. When Do You Not Need to Call convertLdapException Yourself?

| Access path | What does the caller receive? | Need to call converter manually? |
| --- | --- | --- |
| `LdapTemplate.lookup/search/bind/modifyAttributes` | Spring LDAP runtime exceptions | **No**. |
| Spring Data LDAP repository using Spring LDAP operations | Usually exceptions from the Spring LDAP hierarchy along the execution path | Normally **no**. Check API/version if another adapter wraps errors. |
| `ContextSource.getReadOnlyContext()` | Spring LDAP exception when the source cannot create a context | **Do not** re-convert. |
| Direct `DirContext.lookup` call | Checked JNDI exception | **Yes** if normalizing to Spring LDAP at an adapter boundary. |
| Direct `DirContext.search` call | Checked JNDI exception | **Yes** if your application adapter wants the Spring LDAP hierarchy. |
| An external library returning JNDI NamingException | Depends on library contract | Translate at the integration adapter if needed. |
| A service already throwing a domain exception | Application domain exception | Do not convert back into a Spring LDAP exception. |

### Repositories are not an "error-immune zone"

Example:

~~~java
public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

Repositories assist with entity queries and CRUD; they do not turn server errors into successful results. If a repository operation fails due to a duplicate DN, invalid schema, ACL denial, or unavailable directory, the error must still be handled at the service/API layer.

Do not write a blanket catch for all `RuntimeException` simply because the repository does not declare `throws NamingException`.

## 9. Inspecting the Root Cause Instead of Reading Message Strings

An LDAP error may travel through multiple layers:

~~~text
HTTP Controller
    |
    v
Application Service
    |
    v
LdapTemplate
    |
    v
JNDI provider
    |
    v
LDAP server
~~~

When the server returns an error, the provider creates a JNDI exception; Spring LDAP translates it to a runtime wrapper; the service may translate it further into a domain exception.

Example cause chain:

~~~text
org.springframework.ldap.NameAlreadyBoundException
  caused by:
javax.naming.NameAlreadyBoundException
  (provider diagnostic / server response)
~~~

Safe way to inspect:

~~~java
catch (org.springframework.ldap.NamingException ex) {
    Throwable root = ex.getMostSpecificCause();

    // Record exception type, operation, and request ID.
    // Do not log passwords, full Attributes, or diagnostics
    // that may contain personal data.
    throw ex;
}
~~~

`getMostSpecificCause()` is a utility from Spring's base exception class; if you need compatibility with a specific API, `getCause()` also lets you walk the cause chain. Do not parse message strings to deduce LDAP codes because providers may change wording or locale.

### LDAP resultCode is not a Java exception type

The LDAP protocol defines resultCode values such as:

| Result code | Name | Semantics |
| ---: | --- | --- |
| 0 | `success` | Operation succeeded. |
| 32 | `noSuchObject` | Specified entry/base not found. |
| 34 | `invalidDNSyntax` | Syntactically invalid DN. |
| 49 | `invalidCredentials` | Bind credentials rejected by the server. |
| 50 | `insufficientAccessRights` | Insufficient permissions. |
| 65 | `objectClassViolation` | Entry violates objectClass/schema rules. |
| 68 | `entryAlreadyExists` | Entry with that DN already exists. |
| 3 | `timeLimitExceeded` | Search exceeded time limit. |
| 4 | `sizeLimitExceeded` | Search exceeded entry count limit. |
| 10 | `referral` | Server instructs client to follow a referral. |
| 52 | `unavailable` | Directory is unavailable. |

These are **LDAP protocol codes**. The JNDI provider is responsible for mapping responses into Java exceptions; exact mappings can vary by provider, operation, and server. Thus, the resultCode table helps clarify semantics—it is not a guarantee that every server throws the exact same JNDI class.

## 10. Mapping Spring LDAP Exceptions to Business Semantics

A service should avoid coupling controllers too tightly to JNDI or Spring LDAP. Instead, adapters/services translate expected cases into domain outcomes or domain exceptions.

Examples:

| Spring LDAP exception | Meaning in service | Potentially appropriate business decision |
| --- | --- | --- |
| `NameNotFoundException` | DN does not exist | Return Optional.empty when lookup is optional; if required, throw PersonNotFound. |
| `NameAlreadyBoundException` | DN is already in use | PersonAlreadyExists/Conflict. |
| `AuthenticationException` | Bind failed | Invalid user credentials or service credential error, depending on context. |
| `NoPermissionException` | ACL denied operation | DirectoryAccessDenied or permission configuration error. |
| `SchemaViolationException` | Entry does not satisfy schema | Invalid input data or mapping error. |
| `InvalidAttributeValueException` | Invalid attribute value | Validation/Domain error. |
| `CommunicationException` | Network communication failed | DirectoryUnavailable; bounded retry if the operation is safe. |
| `ServiceUnavailableException` | Directory is not ready | DirectoryUnavailable. |
| `TimeLimitExceededException` | Search timed out | DirectorySearchTimeout. |
| `SizeLimitExceededException` | Search hit entry count limit | SearchIncomplete/TooBroad; do not treat partial data as complete. |
| `PartialResultException` | Only partial results | Incomplete result; handle referral/topology. |
| `UncategorizedLdapException` | Unclassified JNDI error | Internal directory failure; preserve cause for investigation. |

**Do not mechanically map every `AuthenticationException` to HTTP 401.** If the error occurs when the application binds using its service account, it may be an internal credential configuration error, not an HTTP caller entering a wrong password. Operation context matters greatly.

## 11. Service Example: Turning Technical Errors into Business Outcomes

`PersonDirectoryService.java`:

~~~java
package com.example.directory.service;

import java.util.Optional;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<PersonSummary> findByUid(String uid) {
        validateUid(uid);

        var dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            PersonSummary person = ldapTemplate.lookup(
                    dn,
                    attrs -> new PersonSummary(
                            (String) attrs.get("uid").get(),
                            (String) attrs.get("cn").get(),
                            (String) attrs.get("sn").get()
                    )
            );
            return Optional.of(person);
        } catch (NameNotFoundException missing) {
            // Lookup by specific DN: absence is a state
            // that can be represented with Optional.empty().
            return Optional.empty();
        } catch (CommunicationException unavailable) {
            throw new DirectoryUnavailableException(
                    "Directory lookup is temporarily unavailable",
                    unavailable);
        }
    }

    public void create(PersonEntry entry) {
        try {
            ldapTemplate.bind(
                    entry.getDn(),
                    null,
                    entry.toAttributes());
        } catch (NameAlreadyBoundException duplicate) {
            throw new PersonAlreadyExistsException(
                    "The requested UID is already in use",
                    duplicate);
        }
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

`PersonSummary`, `PersonEntry`, `DirectoryUnavailableException`, and `PersonAlreadyExistsException` are the example's DTO/domain types, declared per the application model. `entry.getDn()` must be constructed with `LdapNameBuilder` from a validated UID; never accept arbitrary DNs from HTTP.

### Points to keep in mind

- Catch `NameNotFoundException` only for a lookup where a missing entry means "user does not exist".
- A Search returning an empty list may be a normal outcome; do not catch `NameNotFoundException` if the Search API already handles a nonexistent base according to its own semantics.
- `CommunicationException` can result from network failure; never convert it into "user not found".
- `NameAlreadyBoundException` when creating an entry is a business conflict, not a server error to blindly retry.
- Uncaught errors continue propagating as Spring LDAP runtime exceptions.

## 12. REST Error Handler: Do Not Expose LDAP Diagnostics

The web layer should return stable errors that do not depend on JNDI provider message text.

`DirectoryExceptionHandler.java`:

~~~java
package com.example.directory.web;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import com.example.directory.service.DirectoryUnavailableException;
import com.example.directory.service.PersonAlreadyExistsException;

@RestControllerAdvice
public class DirectoryExceptionHandler {

    public record ApiError(String code, String message) {}

    @ExceptionHandler(PersonAlreadyExistsException.class)
    public ResponseEntity<ApiError> duplicate() {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(
                new ApiError(
                        "PERSON_ALREADY_EXISTS",
                        "The requested person already exists"));
    }

    @ExceptionHandler(DirectoryUnavailableException.class)
    public ResponseEntity<ApiError> unavailable() {
        return ResponseEntity.status(
                HttpStatus.SERVICE_UNAVAILABLE).body(
                new ApiError(
                        "DIRECTORY_UNAVAILABLE",
                        "Directory service is temporarily unavailable"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalidInput() {
        return ResponseEntity.badRequest().body(
                new ApiError(
                        "INVALID_REQUEST",
                        "The request parameters are invalid"));
    }
}
~~~

The domain exceptions in the example:

~~~java
public class DirectoryUnavailableException extends RuntimeException {
    public DirectoryUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PersonAlreadyExistsException extends RuntimeException {
    public PersonAlreadyExistsException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

In real applications, there may be a general handler for domain errors. Only add direct handlers for `org.springframework.ldap.*` when defining a clear application-wide policy; never return `ex.getMessage()` or `ex.getExplanation()` externally.

### Suggested HTTP status codes

| Business semantics | Potentially appropriate HTTP | Notes |
| --- | ---: | --- |
| Required person not found by DN | 404 | Only when the caller is allowed to know whether the target exists. |
| DN already in use | 409 | Identifier conflict. |
| Invalid request/filter/DN | 400 | Validation at the application boundary. |
| Caller forbidden by HTTP policy | 403 | Distinct from a misconfigured service account ACL. |
| Directory temporarily unavailable | 503 | May be paired with an appropriate retry policy. |
| Search timed out | 504 or domain-specific error | Depends on gateway/API contract. |
| Search hit limit with incomplete results | 422/503 or explicit partial status per contract | Do not return a truncated list as complete data. |
| End-user bind failed | 401 in login flow | Do not use this code for service account Bind errors. |

There is no mandatory universal table mapping LDAP resultCodes to HTTP statuses. HTTP statuses must reflect **application semantics** and information-disclosure policies.

## 13. Catch Exceptions by Type, Not by Message

Never write:

~~~java
catch (org.springframework.ldap.NamingException ex) {
    if (ex.getMessage().contains("error code 68")) {
        // Duplicate?
    }
}
~~~

Do not rely on:

- Diagnostic strings from OpenLDAP or Active Directory.
- Localized message text.
- Hostnames/DNs appearing inside messages.
- Wording differences across JDK/JNDI providers.

Catch the concrete class when the exception type accurately reflects the state to handle:

~~~java
try {
    ldapTemplate.bind(dn, null, attributes);
} catch (org.springframework.ldap.NameAlreadyBoundException duplicate) {
    // Translate into business conflict.
}
~~~

If a provider returns a different class for the same resultCode, inspect the cause and write an integration test against the deployed server. Do not add a chain of string-parsing if/else checks to "support every server".

## 14. Testing LdapUtils.convertLdapException

Conversion can be tested without running an LDAP server:

`LdapExceptionConversionTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapUtils;

class LdapExceptionConversionTest {

    @Test
    void convertsNameNotFoundToSpringLdapRuntimeType() {
        javax.naming.NameNotFoundException original =
                new javax.naming.NameNotFoundException(
                        "uid=missing,ou=people");

        org.springframework.ldap.NamingException converted =
                LdapUtils.convertLdapException(original);

        assertInstanceOf(
                org.springframework.ldap.NameNotFoundException.class,
                converted);
        assertSame(original, converted.getCause());
    }

    @Test
    void convertsNameAlreadyBoundToSpringLdapRuntimeType() {
        javax.naming.NameAlreadyBoundException original =
                new javax.naming.NameAlreadyBoundException(
                        "uid=lan,ou=people");

        org.springframework.ldap.NamingException converted =
                LdapUtils.convertLdapException(original);

        assertInstanceOf(
                org.springframework.ldap.NameAlreadyBoundException.class,
                converted);
        assertSame(original, converted.getCause());
    }

    @Test
    void convertsCommunicationFailureWithoutLosingCause() {
        javax.naming.CommunicationException original =
                new javax.naming.CommunicationException(
                        "Directory connection failed");

        org.springframework.ldap.NamingException converted =
                LdapUtils.convertLdapException(original);

        assertInstanceOf(
                org.springframework.ldap.CommunicationException.class,
                converted);
        assertSame(original, converted.getCause());
    }
}
~~~

These tests verify three things:

1. The result has the expected Spring LDAP type.
2. The original cause is preserved.
3. Callers can catch using the unchecked hierarchy.

**Do not** use these tests to conclude that the LDAP server returns the right resultCode; they only test the Java conversion function.

### Testing the fallback when no specific mapping exists

To test the fallback, create a JNDI `NamingException` subclass with no specific mapping and verify the result is `UncategorizedLdapException`. The subclass name should avoid types already handled by Spring LDAP. This is a test for the fallback converter, not an encouragement for applications to invent fake JNDI exceptions in production.

## 15. Integration Testing: Verifying Exceptions Come from the Directory

Use a test directory with the `inetOrgPerson` schema and service accounts with appropriate permissions.

### Fixture

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
~~~

### Test matrix

| Test case | Operation | Expectation |
| --- | --- | --- |
| Existing DN | `lookup` | Returns entity/DTO. |
| Nonexistent DN | `lookup` | Spring LDAP `NameNotFoundException`. |
| Valid search filter, no match | `search` | Empty list; not necessarily an exception. |
| Add new DN | `bind` | Succeeds. |
| Re-add same DN | `bind` | Spring LDAP `NameAlreadyBoundException` or provider equivalent. |
| Bind with wrong password | Authenticate | Spring LDAP `AuthenticationException` if provider maps it that way. |
| Reader bind, Modify without ACL | `modifyAttributes` | Appropriate permission error; no automatic privilege escalation. |
| Missing mandatory `sn` attribute | Add `inetOrgPerson` | Schema violation or provider equivalent. |
| Server down | Lookup/Search | Communication/Service unavailable, not "not found". |
| Invalid TLS certificate | Bind/Search | TLS/network error; no plaintext retry. |
| Search exceeds size limit | Search | Limit exception or partial behavior per config; do not treat partial as complete. |
| Unhandled referral | Search | Referral/partial exception per provider. |
| Direct JNDI lookup | `DirContext.lookup` | Checked JNDI exception; adapter translates with `LdapUtils`. |
| LdapTemplate lookup | `ldapTemplate.lookup` | Already translated Spring LDAP unchecked exception. |

### A test distinguishing direct JNDI from LdapTemplate

In the test environment:

1. Call `DirContext.lookup` on a nonexistent DN and catch `javax.naming.NameNotFoundException`.
2. Call `LdapTemplate.lookup` on the same DN and catch `org.springframework.ldap.NameNotFoundException`.
3. Verify both reflect the same directory state, while belonging to exception types from different APIs.
4. Ensure all contexts and enumerations are closed.
5. Re-run with the application's actual Bind DN/ACL, never using rootdn just to make tests pass.

## 16. Exceptions and Transactions: Runtime Does Not Mean LDAP Automatically Rolls Back

Because Spring LDAP exceptions are unchecked, they can trigger **Spring transaction's default rollback rules** when escaping a transaction-managed method.

However, distinguish carefully:

- **Exception translation:** changing the Java error type.
- **Transaction interception:** Spring detecting that a transactional method failed.
- **LDAP operation semantics:** the directory server executing Add/Modify/Delete/Rename.
- **Compensating transactions:** Spring LDAP provides a mechanism to record operations and attempt to undo certain operations if configured.

A runtime exception does not turn multiple LDAP operations into an atomic transaction. If a service already Added an entry and then fails while updating a group, you cannot assume the server automatically reverts the Add just because the method threw `NameAlreadyBoundException` or another exception.

For multi-step workflows, design compensating actions, conditional retries, and state reconciliation against the directory. Treat LDAP transactions as a distinct topic, and never rely on database `@Transactional` to assume LDAP rolls back alongside it.

## 17. Common Mistakes in Spring LDAP Architecture

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Importing `javax.naming.NamingException` to catch `LdapTemplate` errors | Fails to catch the expected Spring LDAP runtime exception. | Use `org.springframework.ldap.*` for Spring LDAP APIs. |
| Catching `DataAccessException` to catch all LDAP errors | Misses Spring LDAP's separate hierarchy. | Catch `org.springframework.ldap.NamingException` or a specific subclass. |
| Calling converter manually after `LdapTemplate` | Redundant translation or wrong exception type. | Let the template handle it. |
| Not translating JNDI exceptions in a custom adapter | Checked exceptions leak upward, creating boilerplate. | Call `LdapUtils.convertLdapException` at the adapter boundary. |
| Catching `Exception` and returning an empty list | Hides network, ACL, schema, and missing-data errors. | Catch only error types the use case genuinely understands. |
| Parsing `getMessage()` to find LDAP resultCode | Fragile when providers/servers change diagnostics. | Rely on exception class/cause and telemetry. |
| Mapping every AuthenticationException to HTTP 401 | Misleading semantics when service account Bind fails. | Inspect which identity performed the Bind and operation. |
| Mapping every NameNotFoundException to 404 | Nonexistent search base may carry different semantics. | Check whether the operation is lookup or search. |
| Returning raw exception messages in REST | Can expose DNs, servers, ACLs, filters, and internal details. | Return domain errors and stable public messages. |
| Dropping cause when creating domain exceptions | Loses ability to investigate root cause. | Preserve cause in constructors. |
| Retrying every LDAP exception | Can repeat non-idempotent operations or amplify load. | Retry only transient errors and safe operations. |
| Assuming runtime exceptions auto-rollback LDAP | Data may already be partially written. | Design transactions/compensation and reconciliation. |
| Using raw JNDI without closing contexts/enumerations | Leaks connection resources. | Use try/finally or LdapTemplate. |

## 18. Exception Handling Design Checklist

| Question | Passing criterion |
| --- | --- |
| Which API is being called? | Clear whether it is direct JNDI or Spring LDAP template/repository. |
| Which package does the exception belong to? | No confusion between `javax.naming` and `org.springframework.ldap`. |
| Has it already been translated? | `LdapTemplate`/operations already translate; direct JNDI needs an adapter conversion. |
| Is the cause preserved? | Domain exceptions retain the original cause. |
| Are errors classified by exception type? | No string parsing of messages/resultCodes. |
| Are operation semantics understood? | Missing lookup differs from empty search. |
| Are service Bind and user Bind distinguished? | Never mis-mapped to HTTP 401. |
| Are permission errors handled at the right layer? | Service account ACL differs from caller HTTP authorization. |
| Is sensitive information masked? | No diagnostics/DNs/credentials returned via API. |
| Are retries reasonable? | Only transient errors and idempotent/controlled operations are retried. |
| Are partial results handled? | Incomplete results are never treated as complete success. |
| Is the JNDI converter tested? | Unit tests check exception type and cause. |
| Is a real server tested? | Integration tests use a real directory, Bind DN, and ACLs. |
| Are transaction limits understood? | Never assume unchecked exceptions auto-rollback LDAP. |

## 19. Practice Exercises

**Exercise 1 — Comparing two exception types.** Write a direct JNDI function calling `DirContext.lookup` and a function using `LdapTemplate.lookup` on the same nonexistent DN. Note the exception types and explain why the second function does not need to catch a checked JNDI exception.

**Exercise 2 — Using the converter.** Call `LdapUtils.convertLdapException` with `javax.naming.NameNotFoundException`, `NameAlreadyBoundException`, and `CommunicationException`. Confirm the Spring LDAP class and that the original cause is preserved.

**Exercise 3 — Empty search or error?** Create two cases: a Search filter matching no entries and a Search base that does not exist. Observe whether `LdapTemplate` returns an empty list or throws an exception; explain the difference.

**Exercise 4 — Domain exceptions.** Create `PersonAlreadyExistsException` and `DirectoryUnavailableException`, preserve the cause, and write a service mapping the appropriate Spring LDAP exceptions.

**Exercise 5 — REST mapping.** Write a `@RestControllerAdvice` returning 409 for duplicates, 503 for directory unavailable, and 400 for validation; verify responses contain no LDAP diagnostics.

**Exercise 6 — DataAccessException.** Write a test proving `org.springframework.ldap.NameNotFoundException` is not a subclass of `org.springframework.dao.DataAccessException`. Explain why catching the wrong hierarchy lets errors escape the handler.

**Exercise 7 — ACL.** Bind with a reader service account and attempt to Modify an entry. Handle the exception by operation/identity without turning an ACL error into a user authentication failure.

**Exercise 8 — Partial results.** Produce a Search with a referral or size limit in the test directory. Demonstrate that the service does not return a partial list as complete results.

**Exercise 9 — Transactions.** Build a workflow that Adds a user and Adds group membership. Intentionally fail the second step, inspect the LDAP state after the exception, and propose a compensating action.

## 20. Self-Assessment Questions

1. Is `javax.naming.NamingException` a checked or unchecked exception?
2. Which class does `org.springframework.ldap.NamingException` extend?
3. Why does Spring LDAP have its own unchecked exception hierarchy?
4. What type does `LdapUtils.convertLdapException` accept and what type does it return?
5. What happens if no matching Spring LDAP subclass exists?
6. Why should you not catch `DataAccessException` to handle all LDAP errors?
7. How do `LdapTemplate.lookup` and `DirContext.lookup` differ regarding exception translation?
8. Why do you not need to call the converter manually after an `LdapTemplate` operation?
9. When is manual translation of JNDI exceptions necessary?
10. How does a `NameNotFoundException` on Lookup differ from an empty Search result?
11. Why should you not parse `getMessage()` to infer an LDAP resultCode?
12. How does preserving the cause/root cause assist investigation?
13. Does `AuthenticationException` always equate to HTTP 401?
14. When a service account lacks an ACL, does the fault belong to the HTTP caller or directory configuration?
15. Why should `getExplanation()` not be returned directly in REST responses?
16. How can `SizeLimitExceededException` or `PartialResultException` result in incomplete data?
17. Why should you not retry every LDAP exception?
18. Does an unchecked exception cause the LDAP server to automatically roll back multiple operations?
19. When are compensating transactions/reconciliation needed?
20. What tests are required to prove exceptions are translated properly between JNDI and Spring LDAP?

**Remember:** JNDI throws checked `javax.naming.NamingException`; Spring LDAP converts it into the unchecked `org.springframework.ldap.*` hierarchy. `LdapTemplate` already performs this translation for normal operations; when calling JNDI directly, use `LdapUtils.convertLdapException` at the adapter boundary. Preserve causes, handle errors according to operation semantics, distinguish the Spring LDAP hierarchy from `DataAccessException`, and never expose directory diagnostics over HTTP.

### References

- [Spring LDAP — Exception package summary](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/package-summary.html): list of the Spring LDAP exception hierarchy and description of JNDI runtime exception mirrors.
- [Spring LDAP — NamingException API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/NamingException.html): `NestedRuntimeException` base class and utilities for reading cause/explanation.
- [Spring LDAP — LdapUtils API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapUtils.html): `convertLdapException` converting checked JNDI exceptions to Spring LDAP runtime exceptions.
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html): how Search/Lookup operations handle NamingException and `NameNotFoundException` semantics.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): LDAP operations and context/exception handling utilities.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): architecture, ContextSource, LdapTemplate, and Spring integration.
- [Spring Framework — NestedRuntimeException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/NestedRuntimeException.html): mechanism for preserving and accessing root causes.
- [Spring Framework — DataAccessException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html): Spring DAO's data access exception hierarchy.
- [Java SE — javax.naming.NamingException API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NamingException.html): JNDI's checked NamingException.
- [Java SE — javax.naming.directory.DirContext API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): lookup/search/modify operations and NamingException declarations.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP resultCode, Bind, Search, Modify, and protocol responses.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, DNs, objectClass, and schemas.
