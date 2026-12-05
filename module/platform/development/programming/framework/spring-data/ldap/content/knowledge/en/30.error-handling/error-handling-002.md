# Distinguishing CommunicationException from AuthenticationException in Spring Data LDAP

In a directory lookup application built with **Spring Data LDAP**, a call to `personRepository.findByUid("lan")` can fail when the network connection to the directory is interrupted, the TLS handshake fails, or the bind account is rejected. Even though callers simply see that the application cannot return information, **the root causes and handling strategies for these errors are very different**.

The two exception types to distinguish are **`CommunicationException`** (unable to communicate with the directory service) and **`AuthenticationException`** (unable to authenticate the identity used to bind). Spring LDAP provides its own runtime classes with these same two names, mirroring the JNDI exceptions. Correctly identifying the error type helps you choose safe diagnostics, retries, monitoring, and API responses.

This lesson belongs to the **Error Handling** chapter of the `SPRING_DATA_LDAP` module, where a Java application uses repositories or `LdapTemplate` to access LDAP and map DNs, `objectClass`, schemas, and hierarchical entries to Java objects. The goal here is to classify infrastructure and authentication errors accurately, especially when the system uses LDAP over TLS.

## 1. Learning Objectives

After reading this lesson, you will be able to:

- Describe the situations that trigger `CommunicationException` and `AuthenticationException`, and explain why the two error types require different responses.
- Distinguish **JNDI `javax.naming.*`** exceptions from **Spring LDAP `org.springframework.ldap.*`** exceptions.
- Understand LDAP result code **49 (invalidCredentials)**, protocol errors, insufficient-permission errors, and cases that are easily misclassified.
- Write error handling in a service using `LdapRepository` or `LdapTemplate` without turning exceptions into empty search results.
- Choose sensible retry policies, timeouts, and API messages, keeping safety during CRUD operations in mind.
- Design unit tests with Mockito and integration tests against a real directory to verify error scenarios.

## 2. Where in the LDAP Flow Does the Error Occur?

A query from a Spring Data LDAP application typically passes through these steps:

```mermaid
flowchart LR
    A["Repository / LdapTemplate"] --> B["DNS and TCP"]
    B --> C["TLS: LDAPS or StartTLS"]
    C --> D["LDAP bind"]
    D --> E["LDAP search / modify"]
    E --> F["Map entry to Java"]
```

| Step | What Can Go Wrong | Issue Category |
|---|---|---|
| DNS/TCP | Wrong host, closed port, connection reset, timeout | Communication |
| TLS | Untrusted certificate chain, wrong hostname/SAN, handshake closed | Connection security, often surfaced via communication exceptions or other wrappers |
| Bind | Bind DN, password, or account status not accepted | Authentication |
| Search/modify | Base DN does not exist, insufficient permissions, schema violation | Data/authorization error |
| Java mapping | Missing LDAP attribute, incompatible data type | Mapping/application error |

**Key point:** an error occurring during the `bind` call is not necessarily a credential error. For example, `simple bind failed` may have a root cause of `ConnectException` or `SSLHandshakeException`, meaning there was not yet a valid connection session on which to authenticate. Conversely, when the server actually responds with LDAP result code 49, that indicates the bind was rejected.

## 3. Two Exception Sets with the Same Names: JNDI and Spring LDAP

### 3.1. The JNDI Exception Hierarchy

Java supports LDAP through JNDI. Its exception classes are **checked exceptions**:

```text
javax.naming.NamingException
├── javax.naming.CommunicationException
└── javax.naming.NamingSecurityException
    └── javax.naming.AuthenticationException
```

- `javax.naming.CommunicationException`: the JNDI client cannot communicate with the naming/directory service due to network, endpoint, or related issues.
- `javax.naming.AuthenticationException`: authentication against the directory did not succeed; this may be due to invalid credentials.
- They are not direct parent–child classes of each other; both descend from `javax.naming.NamingException`.

Code using JNDI directly can catch checked exceptions:

```java
import javax.naming.AuthenticationException;
import javax.naming.CommunicationException;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

void readEntry(DirContext context) {
    try {
        context.getAttributes("uid=lan,ou=people");
    } catch (AuthenticationException ex) {
        // Directory rejected authentication.
    } catch (CommunicationException ex) {
        // Unable to communicate with the directory.
    } catch (NamingException ex) {
        // Other naming/directory errors.
    }
}
```

### 3.2. The Spring LDAP Exception Hierarchy

In Spring Data LDAP, repositories are built on top of Spring LDAP. The framework translates JNDI checked exceptions into corresponding **runtime exceptions** via utilities such as `LdapUtils.convertLdapException(...)`.

```text
org.springframework.ldap.NamingException       (runtime)
├── org.springframework.ldap.CommunicationException
└── org.springframework.ldap.NamingSecurityException
    └── org.springframework.ldap.AuthenticationException
```

In a service calling `LdapRepository` or `LdapTemplate`, you normally need to catch classes in **`org.springframework.ldap`**:

```java
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;

try {
    repository.findByUid("lan");
} catch (AuthenticationException ex) {
    // LDAP authentication error, such as rejected bind credentials.
} catch (CommunicationException ex) {
    // Error communicating with or establishing a connection to the directory.
}
```

Note also that `org.springframework.security.core.AuthenticationException` is a **different** exception belonging to Spring Security. In a login flow integrated with Spring Security LDAP, errors may be translated into `BadCredentialsException` or another security class. Do not confuse Spring Security, Spring LDAP, and JNDI just because the class names match.

### 3.3. Core Comparison

| Aspect | `CommunicationException` | `AuthenticationException` |
|---|---|---|
| Meaning | Unable to communicate with the LDAP server as expected | Authentication to the LDAP server was rejected |
| Typical cases | Connection refused, timeout, reset, protocol error; TLS errors may be wrapped | Wrong bind DN/password, account not permitted to authenticate |
| Did the server respond to the LDAP bind? | Not necessarily | With result code 49, the server responded that the bind is invalid |
| First checks | DNS, TCP, port, TLS, timeout, server health | Account, bind DN, secret, password policy, locked/disabled status |
| Retry | Can be considered if transient and the operation is safe | Do not retry with unchanged credentials |
| Does it mean "entry not found"? | No | No |
| Consequence of misclassification | Masks infrastructure outages | Can lock accounts due to retries and return 401 in the wrong context |

## 4. When Does CommunicationException Occur?

Suppose an application connects to `ldaps://ldap.example.org:636`. When the server is down or a firewall rejects the socket, the error might look like:

```text
org.springframework.ldap.CommunicationException:
  simple bind failed: ldap.example.org:636
Caused by: javax.naming.CommunicationException:
  simple bind failed: ldap.example.org:636
Caused by: java.net.ConnectException:
  Connection refused
```

Another case is a certificate verification failure when initiating LDAPS:

```text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed
```

Depending on the JDK, JNDI settings, and Spring LDAP configuration, TLS errors may appear inside the `cause` of `CommunicationException` or a related wrapper. The stack trace snippets above are **illustrative**, not a fixed format. You must inspect the exception chain and connection stage before drawing conclusions.

### Common Causes

- The directory server is stopped, restarting, or not listening on the expected port.
- Incorrect DNS/IP, firewall blocks, network partitions, or proxy issues.
- Misconfigured connect/read timeouts or an overloaded server.
- A pooled connection was closed by the server while the client kept using it.
- TLS handshake failures due to an untrusted CA, missing intermediate certificate, wrong SAN/hostname, or incompatible TLS policy.
- Certain protocol errors, such as LDAP result code **2 – protocolError**, are mapped by JNDI to `CommunicationException`.

**Not every infrastructure failure is a `CommunicationException`.** JNDI can map LDAP result codes **51 (busy)** and **52 (unavailable)** to `ServiceUnavailableException`; Spring LDAP has a corresponding runtime class. Catching `CommunicationException` alone does not cover the entire infrastructure error-handling policy.

### Useful Diagnostic Steps

1. Verify the LDAP URL, DNS resolution, port, and TCP reachability.
2. Distinguish `ldap://`, `ldaps://`, and StartTLS; `ldap://` does not automatically enable TLS.
3. If `SSLHandshakeException` occurs, inspect the truststore, CA chain, SAN, and certificate expiration. Do not disable certificate or hostname verification to bypass the error.
4. Check timeouts, LDAP server health, connection pool settings, and connection limits.
5. Once fixed, run a read-only query with a test account to confirm that connecting, binding, and searching actually work.

## 5. When Does AuthenticationException Occur?

During a simple bind, the server may return LDAP result code **49 – invalidCredentials** when the supplied authentication information is not accepted. Spring LDAP can translate the JNDI error into `org.springframework.ldap.AuthenticationException`:

```text
org.springframework.ldap.AuthenticationException:
  [LDAP: error code 49 - Invalid Credentials]
Caused by: javax.naming.AuthenticationException:
  [LDAP: error code 49 - Invalid Credentials]
```

Do not assume `invalidCredentials` always simply means "the user typed the wrong password." Possible causes include:

- Incorrect bind DN or account identifier.
- The service account secret was rotated, but the application still holds the old one.
- The account is disabled, locked, or expired according to directory policy.
- The account is not allowed to bind using the current method and policy.

You should inspect server-side directory diagnostics with appropriate privileges; do not expose verbatim LDAP diagnostic strings that may contain sensitive account information to clients.

### 5.1. Service Accounts and User Accounts Are Different

**Scenario A – A directory API uses a service account.**

```text
GET /employees/lan
  -> PersonRepository.findByUid("lan")
     -> LDAP bind: uid=svc-directory,...
        -> AuthenticationException
```

This error belongs to the **application's service account**. The user calling `GET /employees/lan` may already be validly authenticated into the application. Therefore, returning **HTTP 401** to them because the service account bind was rejected is the wrong context. The API should return an appropriate server error status (typically `503 Service Unavailable` or another `5xx` per contract), log an operational event, and trigger a secret/account fix.

**Scenario B – The system performs LDAP authentication for a user logging in.**

If the username/password entered by a user is verified through a separate security flow, a rejected bind normally leads to a **login failure**. The login API can return `401` with a neutral message. Let Spring Security LDAP or the appropriate auth layer manage responses and retry limits.

**Important:** finding an entry with `uid=lan` does not mean Lan has been authenticated. Querying LDAP and verifying credentials are two separate tasks.

### 5.2. Do Not Automatically Retry Rejected Credentials

Repeatedly retrying with an incorrect password does nothing if the secret has not changed, and it can lock out the service account. When a bind error occurs, you should:

1. Identify the exact principal attempting to bind (service account or end user).
2. Check the secret source configuration, secret version, rotation timestamp, and account state.
3. Stop automatically retrying with unfixed credentials.
4. After adjusting, verify with a minimal-privilege test request.
5. Protect bind passwords and all secret tokens in logs, CI environments, and error messages.

## 6. Similar Exceptions That Must Be Distinguished

The two classes covered so far are only part of the LDAP error ecosystem. The table below shows several common LDAP result codes and JNDI mappings:

| Code / Scenario | Interpretation | Typical JNDI Exception |
|---|---|---|
| `2 protocolError` | LDAP protocol error | `CommunicationException` |
| `7 authMethodNotSupported` | Authentication method not supported | `AuthenticationNotSupportedException` |
| `8 strongerAuthRequired` | Server requires stronger authentication | `AuthenticationNotSupportedException` |
| `32 noSuchObject` | Requested DN/entry does not exist | `NameNotFoundException` |
| `49 invalidCredentials` | Credentials rejected | `AuthenticationException` |
| `50 insufficientAccessRights` | Account lacks permission for the operation | `NoPermissionException` |
| `51 busy`, `52 unavailable` | Server busy/unavailable | `ServiceUnavailableException` |
| `65 objectClassViolation` | Entry violates schema | `SchemaViolationException` |

This table reflects the **typical LDAP/JNDI mappings described in Oracle documentation**. The exception surfaced to the application also depends on the API, framework/JDK version, and how errors are wrapped.

Concrete example: a valid bind that lacks permission to modify an entry's `mail` attribute may return error **50**, not **49**. A newly created entry missing `sn` as required by the schema may be rejected due to a schema error; changing credentials will not fix it.

## 7. Error Handling in a Service Using Spring Data LDAP

Suppose the directory contains entries under base DN `dc=example,dc=org`:

```text
dc=example,dc=org
└── ou=people
    └── uid=lan
        objectClass: inetOrgPerson
        cn: Lan Nguyen
        sn: Nguyen
        mail: lan@example.org
```

Java entity:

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

    @Id private Name dn;
    @Attribute(name = "uid") private String uid;
    @Attribute(name = "cn") private String fullName;
    @Attribute(name = "sn") private String surname;
    @Attribute(name = "mail") private String email;

    // Default constructor and getters/setters omitted.
}
```

Repository:

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
```

Choose `Optional<PersonEntry>` only when the query scope is designed so that each `uid` matches at most one entry. The service needs to handle three distinct cases: **no entry**, **no connection**, and **bind rejected**.

```java
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.ServiceUnavailableException;

public class DirectoryLookupService {

    private final PersonRepository repository;

    public DirectoryLookupService(PersonRepository repository) {
        this.repository = repository;
    }

    public PersonEntry findPerson(String rawUid) {
        if (rawUid == null || rawUid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        try {
            return repository.findByUid(rawUid.trim())
                .orElseThrow(() ->
                    new PersonNotFoundException("Person not found")
                );
        } catch (AuthenticationException ex) {
            throw new DirectoryBindFailureException(
                "Directory bind was rejected", ex
            );
        } catch (CommunicationException | ServiceUnavailableException ex) {
            throw new DirectoryUnavailableException(
                "Directory connection unavailable", ex
            );
        }
    }
}

class PersonNotFoundException extends RuntimeException {
    PersonNotFoundException(String message) {
        super(message);
    }
}

class DirectoryBindFailureException extends RuntimeException {
    DirectoryBindFailureException(String message, Throwable cause) {
        super(message, cause);
    }
}

class DirectoryUnavailableException extends RuntimeException {
    DirectoryUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The three business exceptions at the bottom are **application-defined**. This classification has several benefits:

- `Optional.empty()` means the search completed with no results; it is not equated with a directory error.
- `AuthenticationException` in this case reflects a **service bind failure**.
- `CommunicationException`/`ServiceUnavailableException` are treated as the infrastructure failure group.
- Keeping `cause` enables deeper error logging and analysis without needing to expose those details in the HTTP response.
- Do not catch `Exception` and return an empty list or assume "employee not found".

**About catch ordering:** if you catch a superclass such as `org.springframework.ldap.NamingException` or `RuntimeException`, place the more specific subclasses first. Do not accidentally import `javax.naming.AuthenticationException` when the service is handling Spring LDAP exceptions.

### 7.1. HTTP Status Depends on Context

| Scenario | Typical API Status to Consider | Public Message |
|---|---|---|
| Search succeeded, employee does not exist | `404` if the resource is identified by employee | Employee not found |
| Directory disconnected | `503` | Directory service is unavailable |
| Service account bind rejected | `503` or another `5xx` code per contract | Unable to access directory service |
| User entered wrong credentials in login API | `401` at the auth layer | Invalid credentials |
| Authenticated user lacks permission for API | `403` per application security policy | Access denied |

Do not mechanically map `AuthenticationException → 401`. First determine **which principal was rejected during authentication**.

## 8. With LdapTemplate, the Same Distinction Rules Apply

Spring LDAP's `LdapTemplate` can search for entries using an explicit filter:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryNameLookup {
    private final LdapTemplate template;

    public DirectoryNameLookup(LdapTemplate template) {
        this.template = template;
    }

    public List<String> namesForUid(String uid) {
        return template.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }
}
```

- If `ContextSource` cannot establish a connection, the request may fail before the filter is sent.
- If the bind account is invalid, entries cannot be searched yet.
- If TLS, bind, and search succeed but `uid` does not exist, the result is normally an empty list.
- If an entry lacks `cn`, mapper code that unconditionally calls `get()` may throw a Java error; that error is not inherently a communication or authentication failure.

`LdapQueryBuilder` helps handle filter values in a structured way rather than concatenating raw LDAP strings from user input. A malformed filter may cause a syntax or result error of its own, rather than every broken query producing a `CommunicationException`.

### 8.1. Note on authenticate Overloads

Spring LDAP provides multiple `LdapTemplate.authenticate(...)` methods with **different contracts**:

- Some overloads accept base/filter/password and **return a boolean**, returning `false` when authentication fails.
- Some overloads accept an `LdapQuery` and **throw an exception on failure**, rather than merely returning `false`.
- Error callbacks and the Spring Security LDAP layer may process or translate errors before the service sees them.

Therefore, you cannot rely on the assumption that "every failed login throws `org.springframework.ldap.AuthenticationException`" without checking the exact API. In particular, **connection loss** must be classified separately from **wrong password**.

## 9. Retries and Timeouts: Key Differences

### 9.1. Communication Errors Can Be Transient

If an LDAP node restarts, a stale connection drops, or the network blips, a **read-only** query can be retried a bounded number of times—for example 1–2 times with backoff and jitter. At the same time, you need:

- Connect and read timeouts aligned with your SLA.
- A cap on retry attempts, avoiding multiple layers retrying on top of one another.
- A circuit breaker or rate limit when the directory is failing.
- Root-cause verification: for a missing CA or wrong hostname, retrying repeatedly will not help.
- Cache/fallback only when you have a clear policy on freshness, data source, and access control.

JNDI LDAP provider timeout configuration commonly uses these environment properties:

```text
com.sun.jndi.ldap.connect.timeout
com.sun.jndi.ldap.read.timeout
```

These are timeouts in milliseconds when applied by the JNDI provider; how they are passed to `ContextSource` depends on your Spring LDAP/Boot version and application configuration. Here is an example (when the application manages the bean itself):

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class LdapConnectionConfig {
    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=svc-directory,ou=service-accounts,dc=example,dc=org"
        );
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "3000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source;
    }
}
```

The 3/5-second values are illustrative only; choose them based on real operational needs. If Spring Boot auto-configures `ContextSource`, make sure you do not create duplicate bean definitions. Truststores and TLS certificates still need to be configured separately.

### 9.2. Authentication Errors Should Not Retry the Same Credentials

When the server reports invalid bind credentials, repeatedly sending the same DN/password usually only increases errors and can lock the account. Identify the account/secret, fix the configuration, and retry **only after a valid change has been made**. For user logins, retry attempts belong to the user and the security layer's login throttling policy.

### 9.3. Do Not Blindly Retry CRUD Operations

For `save`, `modify`, or `delete`, the connection may drop **after the server has applied the change but before the client receives the response**:

```text
Application              LDAP server
   |---- modify --------->|
   |                       | (data may have been written)
   X--- connection lost --X|
   |      no response received
```

In this situation, repeating the write request is not guaranteed to be safe. Verify the entry's state by DN, design operations to be idempotent where appropriate, and retry only under an explicit policy. `CommunicationException` does not prove that the operation was **not** executed.

## 10. System Observability: Logs, Metrics, Alerts

The two errors must be distinguished in monitoring, even when the API returns a neutral message:

| Signal | Communication Error | Authentication Error |
|---|---|---|
| Log error label | `ldap.communication` | `ldap.authentication` |
| Details to record | Connect/read timeout, refused, TLS, node, request ID | Type of binding account, bind rejected, request ID |
| Metrics | Connection error count, timeout rate, latency, circuit breaker | Failed bind count and service account health |
| Alerts | Directory unreachable, widespread node/port errors | Faulty secret rotation, consecutive service bind rejections |
| Action | Check infrastructure and TLS | Check account and secret |

Example log with sensitive data stripped:

```text
level=ERROR component=DirectoryLookup
category=ldap.communication
operation=findByUid requestId=abc123 reason=connect_timeout

level=ERROR component=DirectoryLookup
category=ldap.authentication
principalType=service_account
requestId=abc124 reason=bind_rejected
```

Do not log passwords, tokens, LDAP bind secrets, or full diagnostics containing sensitive account information. If you need to enable TLS/JNDI/Spring LDAP debug logging for investigation, use it only in a controlled scope and turn it off afterward.

## 11. Unit Testing with Mockito

Unit tests let you verify that the service classifies exceptions properly, even without an LDAP server. Example using JUnit 5 and Mockito for `DirectoryLookupService` from section 7:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class DirectoryLookupServiceTest {
    PersonRepository repository;
    DirectoryLookupService service;

    @BeforeEach
    void setUp() {
        repository = mock(PersonRepository.class);
        service = new DirectoryLookupService(repository);
    }

    @Test
    void communicationFailureIsInfrastructureError() {
        javax.naming.CommunicationException jndiCause =
            new javax.naming.CommunicationException(
                "Connection refused"
            );

        when(repository.findByUid("lan")).thenThrow(
            new org.springframework.ldap.CommunicationException(jndiCause)
        );

        assertThrows(DirectoryUnavailableException.class,
            () -> service.findPerson("lan"));
    }

    @Test
    void authenticationFailureIsBindError() {
        javax.naming.AuthenticationException jndiCause =
            new javax.naming.AuthenticationException(
                "Bind rejected"
            );

        when(repository.findByUid("lan")).thenThrow(
            new org.springframework.ldap.AuthenticationException(jndiCause)
        );

        assertThrows(DirectoryBindFailureException.class,
            () -> service.findPerson("lan"));
    }
}
```

These two tests verify the service's policy. You can add a case where `findByUid("unknown")` returns `Optional.empty()`, expecting `PersonNotFoundException` to ensure that a missing entry is not classified as an infrastructure error.

**Limitation:** mocking the repository does not verify the actual exceptions thrown by JNDI or Spring LDAP against a failing directory. That is the job of integration tests.

## 12. Integration Testing with an LDAP Server

Use a dedicated directory (embedded server or container) with a minimal fixture:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Scenarios worth testing:

1. **Success:** valid LDAPS, correct bind account, repository returns the expected entry for `uid=lan`.
2. **Wrong bind:** keep endpoint and TLS valid, but use an incorrect test password; observe the actual LDAP result code and runtime exception class.
3. **Unreachable server:** connect to a test port that is not listening, or simulate network interruption; inspect the infrastructure exception and timeout.
4. **TLS error:** use an untrusted CA or mismatched hostname SAN in the test environment; verify that the client rejects the connection rather than falling back to cleartext bind.
5. **Insufficient permissions:** valid bind, but the account cannot modify `mail`; verify the difference between an ACL error and a credential error.
6. **Missing entry:** repository returns an empty result when searching for `uid=unknown`, with no connection or bind exception.

Actual exception classification can vary across JDKs, libraries, and directory servers. When writing integration assertions, inspect the **root cause and response code**; do not force every TLS or network error into one fixed class if the target implementation wraps them differently.

Do not test wrong passwords, account lockouts, or schema changes against a production directory. All test fixtures and accounts must be isolated, and write operations must clean up their data explicitly.

## 13. Diagnostic Workflow When LDAP Fails

```mermaid
flowchart TD
    A["Unable to return LDAP data"] --> B{"Exception thrown?"}
    B -->|No| C["Check filter, base DN, data, objectClass"]
    B -->|Yes| D{"TCP, TLS, CommunicationException?"}
    D -->|Yes| E["Check network, host, port, timeout, truststore"]
    D -->|No| F{"AuthenticationException / LDAP 49?"}
    F -->|Yes| G["Identify bind account, DN, secret, and account state"]
    F -->|No| H["Check ACLs, schema, DN, other LDAP codes"]
    E --> I["Verify recovery with a test query"]
    G --> I
    H --> I
```

Some signs for quick triage:

| Log / Symptom | Investigation Direction |
|---|---|
| `Connection refused` | Host/port, firewall, whether directory server is running |
| `SocketTimeoutException` | Network, timeout, server load, slow LDAP operation |
| `SSLHandshakeException: PKIX path building failed` | Truststore, intermediate CA, certificate chain |
| `LDAP error code 49 - Invalid Credentials` | Bind DN, secret, account state |
| `LDAP error code 50 - Insufficient Access Rights` | ACLs and post-bind operation permissions |
| `LDAP error code 32 - No Such Object` | Actual base/DN and directory tree |
| `LDAP error code 65 - Object Class Violation` | `objectClass`, required attributes, and schema |

Practical troubleshooting order:

1. Inspect the **exception class**, **root cause**, and failure point across connect/bind/search.
2. Identify **who is binding**: a service account or a user account.
3. Inspect the appropriate layer: network/TLS, credentials, permissions, or DN/schema structure.
4. Determine the impact and API response; do not convert infrastructure errors into "not found".
5. If a retry is needed, verify transience and operation safety; cap retry attempts.
6. Keep an integration test reproducing the error to confirm after the fix.

## 14. Common Mistakes

**"If there is an `AuthenticationException`, every API should return 401."** Wrong for a service account in a directory lookup API; the API caller did not supply those LDAP credentials.

**"`CommunicationException` means the LDAP server rejected the password."** No. Execution may not even have reached the LDAP bind step; the root cause is often in TCP/TLS.

**"Entry not found and LDAP disconnected are the same case."** No. An empty search is a business result, whereas a communication exception means no reliable result was obtained.

**"Retrying will make LDAP recover."** Wrong credentials, misconfigured truststores, and wrong hostnames usually do not change just by retrying. For write requests, the state may already have been applied before the network dropped.

**"The service uses Spring LDAP so it should catch `javax.naming.AuthenticationException`."** Spring LDAP has usually already translated the exception into a runtime class in `org.springframework.ldap`.

**"A successful bind means permission to modify every entry."** No. Operation permissions are governed by ACLs; lack of permission is usually represented by a different exception type.

**"`LdapTemplate.authenticate` always throws an exception when authentication fails."** Different overloads have different contracts—returning a boolean or throwing an error; check the specific API.

## 15. Practice Exercises

### Exercise 1 – Error Classification

Suppose an employee lookup application encounters six situations: port 636 refused; internal CA missing from truststore; bind returns LDAP 49; valid bind account but modifying an entry returns LDAP 50; query completes with no `uid=lan`; entry missing a schema-required attribute. Classify them into **communication/TLS**, **authentication**, **authorization**, **missing data**, and **schema**, and propose an action for each.

### Exercise 2 – API Design

A `GET /employees/lan` API uses an internal service account. When this account's secret expires, why is `401` a misleading status code? Which status code and message should be returned? How should operational alerts be sent?

### Exercise 3 – Root Cause Analysis

The top-level log shows `CommunicationException`, while the deepest cause is `SSLHandshakeException`. Would you check DNS or the truststore first? Contrast this with a case where the deepest cause is `ConnectException`.

### Exercise 4 – Writing Unit Tests

Use Mockito to mock `PersonRepository.findByUid("lan")` to return `Optional.empty()`, throw Spring LDAP `CommunicationException`, and throw Spring LDAP `AuthenticationException` in turn. Assert three distinct domain outcomes, ensuring the service does not turn all errors into 404.

### Exercise 5 – CRUD Retries

The application just sent `deleteById` and lost connection before receiving a response. Why can you not tell whether the entry has already been deleted? Propose a way to check by DN and design a safe operation before deciding whether to retry.

## 16. Key Takeaways and References

`CommunicationException` reflects **the ability to communicate with the LDAP server**, while `AuthenticationException` reflects **the ability to authenticate the bind identity**. In Spring Data LDAP, prefer catching **Spring LDAP** runtime classes, combined with checking the cause chain and LDAP result codes. Distinguish service accounts from user accounts to pick the right API response; only retry communication errors with good reason and when operations are safe; and test against a real directory to verify behavior.

References you can consult when updating the JDK, Spring LDAP, and directory server:

- [Spring LDAP – Exception package](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/package-summary.html)
- [Spring LDAP – LdapUtils.convertLdapException](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapUtils.html)
- [Spring LDAP – LdapTemplate.authenticate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Java JNDI – CommunicationException](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/CommunicationException.html)
- [Java JNDI – AuthenticationException](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/AuthenticationException.html)
- [Oracle – LDAP Result Codes and JNDI Exceptions](https://docs.oracle.com/javase/tutorial/jndi/ldap/exceptions.html)
- [RFC 4511 – Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511)
