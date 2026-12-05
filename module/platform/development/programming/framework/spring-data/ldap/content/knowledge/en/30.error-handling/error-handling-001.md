# Spring LDAP Exception Hierarchy and Underlying JNDI Causes

## 1. Learning Objectives

When an application uses **Spring Data LDAP** to look up or update a directory, errors can occur at multiple layers: network connections and TLS, bind account authentication, DN structure, LDAP filters, schema/`objectClass`, access permissions, or mapping an entry to a Java object. Understanding the **Spring LDAP exception hierarchy** helps distinguish missing data from operational errors; understanding the underlying **JNDI** layer helps trace the root cause when the framework's message is not explicit enough.

After this lesson, you will be able to:

1. Explain why `LdapTemplate` and Spring Data LDAP repositories typically throw **unchecked exceptions** in `org.springframework.ldap`, even though the underlying JNDI operations use `javax.naming` (checked) exceptions.
2. Identify common error categories: DN not found, duplicate entry, authentication, authorization, connectivity, filter, search limits, and schema violations.
3. Inspect the `cause` chain to detect JNDI/TLS/network errors without relying solely on the LDAP server's message string.
4. Choose an appropriate handling strategy: empty result, conflict error, configuration fix, service error, or bounded retry.
5. Write error-handling code and tests against a test directory.

### A Running Scenario

Suppose the application has `spring.ldap.base=dc=example,dc=org` and users live under `ou=people`. Alice's complete entry is:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

If we search for `uid=missing`, the application may receive an empty list or a `NameNotFoundException` **depending on how the query is executed**: searching under an existing `ou=people` branch can return 0 results; directly calling `lookup` on a non-existent DN typically reports not found. You should not assume that every query with no matching data throws an exception.

## 2. Error Layers from LDAP to Java

```text
        Service / Controller
                 |
       Spring Data LDAP Repository
                 |
          LdapTemplate / ODM
           |            |
           |            +-- entity mapping, DN, and data type errors
           v
     ContextSource / JNDI
           |
           +-- LDAP provider: javax.naming.NamingException (checked)
           |        \
           |         +-- may wrap IOException/SSLHandshakeException
           v
      LDAP / LDAPS server
           |
     LDAP result code + server diagnostics

  Spring LDAP translates many JNDI NamingExceptions
  into corresponding runtime exceptions in org.springframework.ldap.
```

There are **two exception classes with easily confused names** here:

- `javax.naming.NamingException` is a **checked** exception from JNDI in Java SE; subclasses such as `javax.naming.NameNotFoundException` and `javax.naming.AuthenticationException` appear when working directly with `DirContext`.
- `org.springframework.ldap.NamingException` is a **runtime** exception from Spring LDAP. Subclasses such as `org.springframework.ldap.NameNotFoundException` and `org.springframework.ldap.AuthenticationException` are used when operating through `LdapTemplate` or repositories.

They are **not the same Java type**. Importing the wrong one can easily cause a `catch` block to miss the expected error. When demonstrating or debugging, you can use fully qualified class names to avoid confusion. `org.springframework.ldap.AuthenticationException` is also not an HTTP authentication exception or a Spring Security exception.

Spring LDAP provides the converter method `org.springframework.ldap.support.LdapUtils.convertLdapException(...)` to translate common `javax.naming.NamingException` instances into the corresponding exceptions in the Spring LDAP hierarchy. `LdapTemplate` handles most JNDI exceptions through this mechanism. Runtime exceptions that do not originate from JNDI—such as programming errors or ODM mapping errors—do **not necessarily** belong to the same exception hierarchy.

> **Log-reading principle:** the Spring LDAP class name only tells you the symptom category. The deeper cause may reside in `getCause()`, the original JNDI exception, a TLS error, or the LDAP server's diagnostic response.

## 3. Common Exception Identification Table

The classes below are the pairs that **typically correspond** when the JNDI provider throws the appropriate exception and Spring LDAP converts it. Not every LDAP server or driver maps the same LDAP code to the exact same JNDI class; you may encounter a more generic exception type.

| JNDI Exception (`javax.naming.*`) | Spring LDAP Exception (`org.springframework.ldap.*`) | Typical Meaning | First Action |
| --- | --- | --- | --- |
| `NameNotFoundException` | `NameNotFoundException` | The looked-up DN or LDAP branch does not exist. | Check the relative DN, base DN, and whether the entry actually exists. |
| `NameAlreadyBoundException` | `NameAlreadyBoundException` | Creating an entry whose DN is already in use. | Verify the create/update operation and uniqueness rules. |
| `AuthenticationException` | `AuthenticationException` | Invalid bind DN, password, or authentication policy. | Check the bind identity and the server's security policy. |
| `AuthenticationNotSupportedException` | `AuthenticationNotSupportedException` | The authentication method is not supported. | Check the bind/SASL mechanism and provider configuration. |
| `NoPermissionException` | `NoPermissionException` | The bind account is not permitted to perform the operation. | Check ACLs, permission scope, and the operation being executed. |
| `CommunicationException` | `CommunicationException` | Unable to communicate with the LDAP server; possibly due to network/TLS. | Check host, port, timeout, certificates, and network connectivity. |
| `ServiceUnavailableException` | `ServiceUnavailableException` | The LDAP service is temporarily unresponsive. | Check server status, overload, and retry policy. |
| `InvalidNameException` | `InvalidNameException` | Malformed DN syntax. | Build DNs with the `LdapName`/`LdapNameBuilder` API, not manual string concatenation. |
| `InvalidSearchFilterException` | `InvalidSearchFilterException` | Invalid LDAP filter. | Check filter syntax and parameter escaping. |
| `InvalidSearchControlsException` | `InvalidSearchControlsException` | Invalid search controls configuration. | Check search scope, limits, and search settings. |
| `InvalidAttributeIdentifierException` | `InvalidAttributeIdentifierException` | Invalid attribute name. | Check the attribute name against the schema. |
| `InvalidAttributeValueException` | `InvalidAttributeValueException` | Inappropriate attribute value. | Check attribute syntax, format, and constraints. |
| `SchemaViolationException` | `SchemaViolationException` | Violates directory `objectClass`/schema rules. | Check required attributes and object classes. |
| `SizeLimitExceededException` | `SizeLimitExceededException` | Query exceeded the result count limit. | Narrow the filter and adjust the data-fetching strategy. |
| `TimeLimitExceededException` | `TimeLimitExceededException` | Search exceeded the time limit. | Check the filter, indexes, search scope, and server load. |
| `PartialResultException` | `PartialResultException` | Full results were not received, often related to referrals. | Check the referral handling mechanism and reachability of the target server. |

A JNDI exception that has not been translated into a specialized class may become `org.springframework.ldap.UncategorizedLdapException`. Therefore, `catch (org.springframework.ldap.NamingException ex)` is a suitable general catch-all for LDAP access errors converted by Spring LDAP, though it is not a substitute for classifying critical errors.

### Three Caveats When Using the Table

1. **Same symptom, multiple causes:** `CommunicationException` can stem from DNS, firewall rules, truststore errors, or the server dropping the connection. You cannot conclude it is merely a network issue from the class name alone.
2. **No single mapping fits every server:** the `LDAP: error code ...` message added by the provider may differ between OpenLDAP, Active Directory, and other LDAP implementations.
3. **Not every error is converted by Spring LDAP:** Spring context initialization errors (such as missing beans), configuration parsing errors, ODM errors, or Java programming bugs may surface as `BeanCreationException`, `IllegalArgumentException`, or other runtime types.

## 4. Understanding JNDI Causes and LDAP Response Codes

### 4.1. Protocol-Layer Errors and Result Codes

An LDAP server can return a **result code** describing the cause at the protocol level. Some common LDAPv3 codes include:

| LDAP result code | Common Name | Diagnostic Hint |
| --- | --- | --- |
| `32` | `noSuchObject` | Target DN or parent branch does not exist. |
| `49` | `invalidCredentials` | Bind failed; do not assume it is only due to a wrong password. |
| `50` | `insufficientAccessRights` | Insufficient permissions to perform the operation. |
| `68` | `entryAlreadyExists` | Attempted to create a DN that already exists. |
| `65` | `objectClassViolation` | Schema/objectClass does not allow the entry or attributes as submitted. |
| `19` | `constraintViolation` | Violates directory value/policy constraints. |
| `17` | `undefinedAttributeType` | Attribute does not exist in the schema. |
| `21` | `invalidAttributeSyntax` | Value does not match the attribute syntax. |
| `3` | `timeLimitExceeded` | Search exceeded the time limit. |
| `4` | `sizeLimitExceeded` | Search exceeded the entry count limit. |
| `51` | `busy` | Server is busy. |
| `52` | `unavailable` | Service is unavailable. |
| `53` | `unwillingToPerform` | Server refuses the operation based on policy or state. |

For example, an error message from the provider might contain `[LDAP: error code 49 - ...]`. This is a **diagnostic detail**, not a stable API for the application to parse with regex to drive its entire business flow. Prefer classifying by exception type, operation context, and application policy; use the LDAP code in logs and root-cause investigation.

### 4.2. How to Identify the Deepest Cause

In JNDI, `javax.naming.NamingException` provides `getRootCause()`, `getResolvedName()`, `getRemainingName()`, and `getExplanation()`. On the Spring LDAP side, start from `Throwable.getCause()` to trace backward toward the root cause. For an LDAPS connection failure, the cause chain might look like this:

```text
org.springframework.ldap.CommunicationException
  caused by javax.naming.CommunicationException
    root cause: javax.net.ssl.SSLHandshakeException
      caused by java.security.cert.CertificateException
```

The `javax.net.ssl.SSLHandshakeException` level indicates that the application did not complete the TLS handshake; you need to inspect certificates, the truststore, and the hostname. You should not treat this as an incorrect password error.

A small utility method helps locate the JNDI exception in the cause chain:

```java
import javax.naming.NamingException;

public final class LdapErrorCauses {
    private LdapErrorCauses() {}

    public static NamingException findJndiCause(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof NamingException naming) {
                return naming;
            }
            current = current.getCause();
        }
        return null;
    }
}
```

This example uses Java 17 or later because of pattern matching for `instanceof`. Once the JNDI exception is found, you can inspect `getRootCause()` if further investigation is needed. Do not expose `getExplanation()`, full DNs, or unfiltered stack traces in API responses: these values can leak directory structure or internal operational details.

### 4.3. At Which Step Does the Error Occur?

| Stage | Symptoms | Where to Check |
| --- | --- | --- |
| Spring context initialization | Unable to create repository, missing `LdapTemplate` or bean configuration. | Package scan, `@EnableLdapRepositories`, `ldapTemplateRef`, dependencies, and beans. |
| Connection establishment | `CommunicationException`, DNS errors, timeouts, or TLS errors. | `spring.ldap.urls`, network, port, certificates, timeouts. |
| Bind | `AuthenticationException` or insufficient bind permissions. | Bind DN, secret, authentication type, account permissions. |
| Search/lookup | Missing DN, invalid filter, exceeded limits, or referrals. | Base DN, search scope, filter, indexes, referrals. |
| Add/modify/delete | Duplicate entry, ACL denial, invalid schema, missing parent DN. | Write permissions, schema, objectClass, RDN, relative DN. |
| ODM mapping | Attribute/type mapping errors, entry does not match expected schema. | `@Entry`, `@Attribute`, `@DnAttribute`, `@Id`, Java data types. |

An application may start up successfully yet fail on the first query because LDAP connections are often established on demand. Therefore, checking repository initialization is no substitute for an integration test that actually connects to a directory.

## 5. Easily Confused Causes

### DN and Base DN

Suppose `ContextSource` already configures the base DN as `dc=example,dc=org`. The path passed to `LdapTemplate` is normally a DN **relative to this base**. To look up Alice, the relative DN is `uid=alice,ou=people`; manually appending `dc=example,dc=org` again can query the wrong location.

In addition, calling `lookup` directly on a missing entry can produce `NameNotFoundException`, whereas `search` under an existing `ou=people` with filter `(uid=missing)` typically returns an empty list. Distinguish **no entry matching the filter** from **the search base DN does not exist**.

### Schema and objectClass

For example, an `inetOrgPerson` entry missing `sn`, using an attribute not permitted by the schema, or having a value with invalid syntax may be rejected by the server with `SchemaViolationException`, `InvalidAttributesException`, or another error type depending on the provider. Check the required attributes for the `objectClass`, attribute syntax, and server policy. Do not fix the issue by catching every exception and ignoring it.

### Unescaped Filters and DNs

User input must not be concatenated directly into a filter:

```java
// Unsafe: uid may contain special LDAP filter characters.
String unsafeFilter = "(uid=" + uid + ")";

// Prefer the query API to encode values for filters.
var query = org.springframework.ldap.query.LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is(uid);
```

For DNs, use `LdapNameBuilder` and the `add("uid", uid)` method to construct RDNs properly. **Filter escaping and DN escaping follow two different sets of rules**; they are not interchangeable. Filter errors caused by unescaped data can manifest as `InvalidSearchFilterException`; more seriously, direct string concatenation can alter the meaning of the query.

### Search Limits and Referrals

`SizeLimitExceededException`, `TimeLimitExceededException`, and `PartialResultException` do not mean the user does not exist. With Active Directory, referrals or searching across multiple naming contexts can return partial results; you need to adjust referral handling, search scope, or the query account after understanding the server's behavior. Do not blindly ignore `PartialResultException`, as doing so can silently drop data.

## 6. Error-Handling Policy in the Service Layer

The goal of the service layer is to translate a technical error into a **stable business meaning**, while preserving the original cause for diagnostics.

| Scenario | Recommended Handling | Retry? |
| --- | --- | --- |
| DN not found when looking up an optional object. | Return `Optional.empty()` or a business `not found` error. | No. |
| Creating an entry whose DN already exists. | Report a conflict / already exists; do not silently overwrite. | No; resolve the duplicate identifier issue. |
| Service account bind rejected. | Report an operational/configuration error; keep bind credentials secret. | Do not repeatedly retry with the same secret. |
| ACL denies the operation. | Check account permissions and caller context; do not escalate privileges automatically. | No. |
| Network/LDAP server temporarily disconnected. | Return a service error and monitor status; short-lived read retries may be appropriate. | Conditionally, with bounded attempt count and duration. |
| Invalid DN/filter/schema. | Fix the logic, data, or configuration; re-test. | Do not retry automatically. |
| Search limit exceeded. | Narrow the filter, optimize the search base/indexes, use an appropriate search mechanism. | Do not loop infinitely on the same query. |

Do not convert a **service account** bind failure into HTTP `401 Unauthorized` for the end user: the user may have already authenticated successfully while the backend directory is what failed. Likewise, an LDAP `NoPermissionException` does not automatically correspond to the user's HTTP access rights; you must check which identity is performing the bind.

### 6.1. Service Code Pattern: Exception Classification

Example of reading the `cn` attribute of an entry by DN, using Spring LDAP and Java 17+:

```java
package com.example.directory;

import java.util.Optional;
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryUserReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryUserReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonName(String uid) {
        // DN relative to ContextSource base = dc=example,dc=org.
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        try {
            DirContextOperations entry = ldapTemplate.lookupContext(relativeDn);
            return Optional.ofNullable(entry.getStringAttribute("cn"));

        } catch (org.springframework.ldap.NameNotFoundException ex) {
            // The looked-up entry does not exist.
            return Optional.empty();

        } catch (org.springframework.ldap.CommunicationException
                 | org.springframework.ldap.ServiceUnavailableException ex) {
            throw new DirectoryUnavailableException(
                "LDAP is temporarily unavailable", ex);

        } catch (org.springframework.ldap.AuthenticationException
                 | org.springframework.ldap.NoPermissionException ex) {
            throw new DirectoryConfigurationException(
                "Authentication failed or insufficient permissions to access LDAP", ex);

        } catch (org.springframework.ldap.NamingException ex) {
            throw new DirectoryOperationException(
                "Unable to perform LDAP operation", ex);
        }
    }

    public static class DirectoryUnavailableException
            extends RuntimeException {
        public DirectoryUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static class DirectoryConfigurationException
            extends RuntimeException {
        public DirectoryConfigurationException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static class DirectoryOperationException
            extends RuntimeException {
        public DirectoryOperationException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Key takeaways:

- Only convert `NameNotFoundException` into `Optional.empty()` because this API performs a `lookup` for an optional entry. Do not apply that rule when a **required base DN** in system configuration is missing.
- The `catch` order goes from specific errors to the general `org.springframework.ldap.NamingException`.
- The DN is built with `LdapNameBuilder` so RDN components follow DN escaping rules, rather than concatenating `"uid=" + uid`.
- Preserve `ex` as the cause when wrapping into a business-layer exception. Dropping the cause deprives operations teams of critical evidence about JNDI/TLS/schema errors.
- If the `cn` attribute is missing, the code returns an empty result; systems where `cn` is mandatory should validate the invariant and handle invalid data more explicitly.

When using `LdapRepository`, you can still apply a similar handling policy in the service wrapping `repository.findBy...()`, `save()`, or `deleteById()`. However, a `findByUid` query returning `Optional.empty()` is normally a valid data state and does not necessarily involve an exception.

### 6.2. Selective Retries

Retrying only makes sense when the error is genuinely **likely to be transient**. For read queries that can be safely repeated, consider short retries with backoff/jitter, a bounded total timeout, and apply them only to `CommunicationException`/`ServiceUnavailableException` after evaluating the system.

Do not automatically retry write operations (`bind` to create an entry, `modify`, or `delete`) after a connection loss without verifying state: the server may have already executed the operation while the response was lost. For example, retrying creation of the same DN may then fail with `NameAlreadyBoundException`; retrying deletion may fail with `NameNotFoundException`. Verify the actual state and design idempotency into the business operation before retrying.

## 7. Logging, Monitoring, and Security

When logging an LDAP error, you should record at minimum the **operation type** (`search`, `lookup`, `add`, `modify`, `delete`), the **exception category**, the request correlation ID, the query duration, which target system the connection is configured for, and whether it occurred in a test or production environment.

SLF4J logging example:

```java
// Do not log passwords, raw filters, or DNs containing personal data.
log.warn("LDAP lookup failed: type={}, requestId={}",
    ex.getClass().getSimpleName(), requestId);
```

In an appropriately secured logging environment, stack traces and causes can be stored for investigation; control access permissions and retention periods carefully. Avoid exposing `ex.getMessage()` in API error responses returned to users if the message could contain internal addresses, bind account names, DNs, or filters.

Tracking error counts by category is more useful than a single total error count: a spike in `CommunicationException` may reflect network trouble, whereas a spike in `SchemaViolationException` after a deployment may reflect mapping or schema changes. Configure connection and search timeouts to prevent threads from hanging indefinitely when the server runs into trouble.

**Connection security:** for LDAP directories holding user information, use LDAPS or StartTLS and verify the server certificate. Do not disable TLS verification to "fix" `CommunicationException` or `SSLHandshakeException`. Inspect the hostname, truststore, and certificate chain instead of bypassing validation.

## 8. Testing Errors Against a Real or Test Directory

Unit tests can verify that the service classifies exceptions according to the chosen rules by mocking `LdapTemplate`. Integration tests need a **test LDAP server** (for example, an embedded server or container) with schema and sample data to verify the actual mapping from LDAP response → JNDI → Spring LDAP.

### Test Case Matrix

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| Lookup existing entry | Create `uid=alice` in `ou=people`. | Returns the expected `cn`. |
| Lookup non-existent DN | `ou=people` exists, but `uid=missing` does not. | Spring LDAP throws `NameNotFoundException` or the service converts it to `Optional.empty()`. |
| Create duplicate DN | Bind entry `uid=alice` a second time. | Duplicate entry error; does not overwrite existing data. |
| Bind with wrong password | Use a test account with an incorrect secret. | Authentication fails during connection/bind; classified under the right error category. |
| Write with read-only account | Use a bind account restricted by ACLs. | Insufficient permissions; write is not performed. |
| Entry violates schema | Attempt to create an `inetOrgPerson` entry missing `sn`. | Operation rejected according to schema. |
| Invalid search filter | Submit an invalid filter via the appropriate API. | Identified as a filter error per provider; not replaced with "not found". |
| Stop LDAP / change port in test env | Server is unreachable. | Connectivity/service error; not treated as an empty result. |

Example of an integration test reading a non-existent DN with `LdapTemplate`. Assumes base DN `dc=example,dc=org`, `ou=people` has been created, and the test server is ready:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class LdapErrorIT {
    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void lookupMissingDnIsNotFound() {
        Name missingDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "missing")
            .build();

        assertThatThrownBy(() -> ldapTemplate.lookupContext(missingDn))
            .isInstanceOf(org.springframework.ldap.NameNotFoundException.class);
    }
}
```

This test requires dedicated test data and an isolated test connection. If `ou=people` is deleted, the test may still throw `NameNotFoundException`, but it no longer proves the intended scenario. When testing bind, network, TLS, or ACL errors, use an isolated configuration and **do not disrupt** any shared directory.

### Incident Investigation Workflow

1. Identify the failing operation (`lookup`, `search`, or write) and environment; avoid jumping to conclusions from an isolated message.
2. Confirm whether the exception comes from `org.springframework.ldap`, JNDI, or the Spring context; check the full package name.
3. Inspect `getCause()`, and if a `javax.naming.NamingException` is present, check `getRootCause()`, the LDAP code, and safe diagnostics.
4. Cross-check the full DN, base DN, filter, schema, account permissions, and TLS connection according to the error category.
5. Reproduce against a test directory with the minimal operation, verify the fix, and add a regression integration test.

## 9. Self-Study Questions

1. Why is catching `javax.naming.NameNotFoundException` directly around `LdapTemplate.lookupContext(...)` usually not the right way to catch the error? State the exception package you should catch.
2. A `findByUid("missing")` query returns `Optional.empty()`, whereas `lookup("uid=missing,ou=people")` throws `NameNotFoundException`. Why do these two results not contradict each other?
3. The application receives a `CommunicationException` with cause `SSLHandshakeException`. What should you check before considering a retry?
4. Why should a service account LDAP bind failure not automatically be turned into an HTTP 401 for the user?
5. After a `save` fails with a connection error, was the operation actually written or not? How do you verify before retrying?
6. An `inetOrgPerson` entry is rejected with result code `65`. Which parts of the schema and ODM entity should you inspect?

## 10. References

- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): working with `LdapTemplate`, DNs, filters, ODM, and exception behavior.
- [Spring LDAP — API: `LdapUtils`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapUtils.html): methods for converting JNDI exceptions.
- [Spring LDAP — API: `NamingException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/NamingException.html): Spring LDAP's base runtime exception.
- [Java SE — `javax.naming.NamingException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NamingException.html): cause chains, `getRootCause()`, and DN details.
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): meaning of LDAP result codes and protocol-level behavior.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, query methods, and integration with Spring LDAP.
