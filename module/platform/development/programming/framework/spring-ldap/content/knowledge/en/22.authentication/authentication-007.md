# Handling Passwords Without Logging Them in Spring LDAP Authentication

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user** passwords used for LDAP bind from **service account** passwords used by `ContextSource` for searching; protect both.
2. Recognize credential leakage paths through request logs, DTO `toString()`, `Authentication`, LDAP/JNDI, exceptions, tracing, proxies, and audit servers.
3. Write an authentication flow using Spring Security LDAP or `LdapTemplate.authenticate` without printing, returning, or writing passwords to logs.
4. Configure request logging and audit events following the principle of **not collecting secrets in the first place**.
5. Test using marked dummy passwords (canaries) and respond properly when a secret is found in logs.

> **Rule:** Passwords are used solely to prove identity to the LDAP server. **Never write passwords, tokens, session cookies, bind secrets, or HTTP bodies containing them to logs**, even at `DEBUG` or `TRACE` levels. The system must still record login success/failure events using carefully selected fields for security and operations.

## 1. Which Components Do Passwords Pass Through?

The application handles two kinds of credentials:

- **User password:** Submitted by the user on the login screen. With LDAP simple bind, the application uses this password when binding with the user's real DN. Never put the password inside a search filter and never read the `userPassword` attribute to compare it yourself.
- **Service account password:** Secret configured in `ContextSource`, such as for `cn=directory-reader,ou=service-accounts,dc=example,dc=org`. The application uses this connection to look up user DNs. This secret must be managed and rotated independently of individual user passwords.

Suppose the `ContextSource` base is `dc=example,dc=org`, and users reside in `ou=people`:

```mermaid
sequenceDiagram
    actor U as User
    participant W as HTTPS application
    participant S as Spring Security
    participant L as Spring LDAP
    participant D as LDAP server
    participant O as Audit log
    U->>W: POST username and password over HTTPS
    W->>S: Authentication request
    S->>L: Search DN by uid using reader account
    L->>D: LDAP search using filter with uid
    D-->>L: Candidate DN
    S->>L: Bind with user DN and password
    L->>D: LDAP bind over TLS
    D-->>L: Success or failure
    S-->>W: Authentication result
    W->>O: Event and outcome, without password
    W-->>U: Login response
```

There are **two distinct protection boundaries**. In transit, HTTP requires HTTPS and LDAP simple bind requires LDAPS/StartTLS with server certificate verification. At each endpoint, even though the TLS channel is encrypted, the password still exists in usable form inside request objects, libraries, and memory. Loggers, APMs, or crash dumps can leak data **after TLS decryption**.

TLS cannot restore the confidentiality of a password that has already been written to a log file or shipped to an external observability service.

## 2. Map of Potential Leak Points

| Layer | Dangerous Situation | Prevention |
| --- | --- | --- |
| Client/browser | Password in URL, console, analytics, crash report | Use HTTPS POST body; never put passwords in URLs or telemetry |
| Proxy, gateway, WAF | Access logs capturing query/body/headers or raw requests | Exclude payload on auth paths; protect `Authorization`/`Cookie` |
| Spring MVC | `CommonsRequestLoggingFilter` with `includePayload` enabled | Do not capture request body; exclude authentication endpoints |
| DTO / controller | `log.info("{}", loginRequest)`, Lombok `@Data`, record `toString()` | Never log DTOs carrying secrets; implement safe `toString()` as defense in depth |
| Spring Security | Logging raw `Authentication`, `getCredentials()`, tokens | Log only normalized events; never print sensitive objects |
| Spring LDAP / JNDI | Tracing binds or printing environment containing `java.naming.security.credentials` | Never log bind credentials or protocol dumps; control debug settings |
| Exception | `log.error("LDAP failed", ex)`, `ex.getMessage()` containing DN/filter/credentials | Use approved error categories; sanitize content before logging |
| MDC / tracing / APM | Password in span attributes, baggage, context | Never place secrets into log/trace metadata |
| LDAP server | Overly verbose trace-level bind auditing | Never store password values; keep only authentication outcomes per policy |
| Heap dump / support bundle | Snapshots containing DTOs, secrets, buffers | Restrict creation, storage, access, and sharing of dumps |

A project that merely deletes `log.info("password={}", password)` while leaving **request-body logging** enabled at the gateway has not solved the problem. You must audit the entire pipeline from client, Java process, and log collectors through the directory server.

### What Is Allowed to Be Logged?

| Audit Field | Log It? | Conditions |
| --- | --- | --- |
| `event=ldap_login` and `outcome=success/failure` | Yes | Use a fixed event catalog |
| Server-generated request/correlation ID | Yes | Never derive from password or token |
| Duration, status code, normalized error category | Yes | Do not use raw exception messages |
| Search scope or fixed logical branch name | Conditionally | Avoid printing DNs containing personal data |
| Username, full DN, IP | Policy-dependent | Consider personal data rules, access controls, retention |
| User password / bind secret | **No** | Neither plaintext, Base64, partially masked values, nor hashes for debugging |
| Access/refresh token, session cookie | **No** | All are authentication credentials |
| Login request/response body | **No** | May contain passwords, OTPs, tokens, or sensitive data |

Do not "hash the password and log it": even a deterministic hash is sensitive data and aids password guessing. To correlate login attempts, use a request ID or controlled account identifier—never derive a key from the password.

## 3. Anti-Patterns in Java Code

The snippets below are **strictly for spotting bugs during code review**—never use them in production:

```java
// WRONG: prints password directly.
log.info("username={} password={}", username, password);

// WRONG: DTO may print password via toString().
log.debug("login={}", request);

// WRONG: Authentication may still hold credentials in memory.
log.trace("auth={}", authentication);
log.debug("credentials={}", authentication.getCredentials());

// WRONG: tracing/MDC context can propagate secrets.
MDC.put("ldap.password", password);

// WRONG: LDAP context environment may contain bind password.
log.debug("JNDI env={}", contextEnvironment);

// RISK: message/cause may contain request data, DN, or filter.
log.error("LDAP failed", exception);
log.warn("LDAP failed: {}", exception.getMessage());
```

A safer minimal log entry:

```java
// requestId is server-generated and contains no sensitive data.
log.info("event=ldap_login outcome=success request_id={}", requestId);
log.warn(
    "event=ldap_login outcome=failure type={} request_id={}",
    failure.getClass().getSimpleName(), requestId
);
```

Even when `Authentication.toString()` in one Spring Security version prints `[PROTECTED]`, do not rely on it as a security contract. Custom DTOs, JSON serializers, or other versions can still expose credentials.

## 4. Login DTOs and Password Lifecycle

In Java, a `record` auto-generates a `toString()` containing all components; Lombok's `@Data` or `@ToString` can include every field in the string output. A `record LoginRequest(String username, String password) {}` is therefore a leak source if logged.

A defensive DTO:

```java
package example.directory.auth;

public record LoginRequest(String username, String password) {
    @Override
    public String toString() {
        return "LoginRequest[REDACTED]";
    }
}
```

This is only a **supplementary safeguard** for `toString()`: serializers, tracers, or code directly calling `password()` can still read the secret. The primary rule remains **never log DTOs** and never capture login payloads.

For simple logins, reject blank usernames and null/empty passwords before binding. Do not `trim()` or `strip()` passwords, since whitespace may be a valid part of a password; pass the original value to the authentication API.

```java
if (input == null
        || input.username() == null || input.username().isBlank()
        || input.password() == null || input.password().isEmpty()) {
    throw new BadCredentialsException("Invalid credentials");
}
```

Never put the password inside exception messages. Failed login responses should use a generic message that does not reveal whether the username exists in LDAP.

### `String`, `char[]`, and Erasing Credentials After Use

In HTTP/Spring Security flows, passwords are usually represented by immutable `String`s, making it hard to actively wipe every copy on the heap. A `char[]` can be overwritten **if you truly own the buffer**, yet it does not erase `String`s or buffers already created by the framework. Therefore, minimize copies, variable scope, and secret lifetimes rather than promising that `Arrays.fill(...)` wipes passwords completely from the JVM.

Spring Security supports `CredentialsContainer`. `ProviderManager` enables `eraseCredentialsAfterAuthentication = true` by default to erase credentials from the **returned** `Authentication` object if it implements the matching interface. This reduces sensitive data lingering in objects after a successful login, but:

- It does not retract a value already written to logs earlier.
- It does not guarantee every copy in request DTOs, HTTP buffers, heap dumps, or APM is erased.
- When using a custom `Authentication`, ensure it does not stash the password inside `principal`/`details` and implements credential erasure properly.
- Do not disable default credential erasure just for debugging; if your application caches `UserDetails`, check how it interacts with erasure per Spring Security guidance.

## 5. Authenticating via Spring Security LDAP and Writing Safe Audit Logs

Spring Security provides `LdapBindAuthenticationManagerFactory` for resolving a DN via a search filter and then binding with the user DN and password. When `ContextSource` has base `dc=example,dc=org`, search base `ou=people` is a relative path.

```java
package example.directory.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Configuration
public class LdapAuthenticationConfig {
    @Bean
    AuthenticationManager authenticationManager(
            BaseLdapPathContextSource contextSource) {
        LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);
        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter(
            "(&(objectClass=inetOrgPerson)(uid={0}))"
        );
        return factory.createAuthenticationManager();
    }
}
```

`{0}` is the username injected into the LDAP filter through the framework's substitution mechanism; **the password is not part of the search filter**. The reader account configuration must permit searching `ou=people`, while the user password is used solely for LDAP bind over TLS.

A service illustrating authentication and emitting password-free events:

```java
package example.directory.auth;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.stereotype.Service;

@Service
public class LdapCredentialVerifier {
    private static final Logger LOG =
        LoggerFactory.getLogger(LdapCredentialVerifier.class);

    private final AuthenticationManager manager;

    public LdapCredentialVerifier(AuthenticationManager manager) {
        this.manager = manager;
    }

    public Authentication verify(LoginRequest input) {
        if (input == null
                || input.username() == null || input.username().isBlank()
                || input.password() == null || input.password().isEmpty()) {
            throw new BadCredentialsException("Invalid credentials");
        }

        try {
            Authentication result = manager.authenticate(
                new UsernamePasswordAuthenticationToken(
                    input.username(), input.password()
                )
            );

            LOG.info("event=ldap_login outcome=success");
            return result; // Do not log result or getCredentials().
        } catch (AuthenticationException failure) {
            LOG.warn(
                "event=ldap_login outcome=failure error_type={}",
                failure.getClass().getSimpleName()
            );
            throw new BadCredentialsException("Invalid credentials");
        }
    }
}
```

This is **the credential-verification part in an application already configured with Spring Security**. A complete login endpoint also needs Spring Security to manage `SecurityContext`, sessions/cookies, or tokens; simply calling `verify` does not constitute a complete login mechanism.

In real applications, distinguish **bad credentials** from **directory unavailable/timeout** so monitoring does not conflate infrastructure outages with user errors. Never use `failure.getMessage()`, the raw `failure`, or raw `Authentication` as event content. Client-facing messages should avoid specifics that could leak account existence; add rate limiting and brute-force controls.

## 6. Direct Authentication with `LdapTemplate.authenticate`

If the application does not use Spring Security for the LDAP flow, `LdapTemplate.authenticate(LdapQuery, String password)` is another option. In the current Spring LDAP API, this overload **returns `void` and signals failures via exceptions**. Older overloads accepting base/filter strings may return `boolean`, so do not guess return types when switching between the two APIs.

```java
package example.directory.auth;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class DirectLdapAuthenticator {
    private final LdapTemplate ldap;

    public DirectLdapAuthenticator(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void authenticate(String username, String password) {
        if (username == null || username.isBlank()
                || password == null || password.isEmpty()) {
            throw new IllegalArgumentException("Missing credentials");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(2)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(username);

        // Use password solely for LDAP bind; do not log query + password.
        ldap.authenticate(query, password);
    }
}
```

Key points:

- `where("uid").is(username)` builds an LDAP **search filter** with an escaped value; the password is **not** inside the filter.
- `base("ou=people")` is a relative DN under the configured `ContextSource` root; `SUBTREE` searches nested OUs too. Restrict search base/scope per business requirements.
- `countLimit(2)`/`timeLimit(2000)` bound resource usage and help detect anomalies when multiple entries share a username. They are not pagination; if the server reports a limit error, do not treat partial results as sufficient to authenticate.
- `ContextSource` used for DN lookup may bind with a service reader; check `anonymousReadOnly` and ACLs if searches return unexpected results.
- At the error-handling boundary, map exceptions to defined error categories. Never automatically print `Throwable` or `getMessage()` into logs, especially when content originates from LDAP/JNDI.

This example only demonstrates the **LDAP operation**; a complete login solution also needs session management, HTTPS, appropriate CSRF protection, rate limiting, and authorization checks. For debugging, log operation type, timeout, duration, logical branch name, and normalized error code—never log passwords just to see "what value bind is sending."

## 7. Protecting the Service Account Password in `ContextSource`

Spring Boot can configure LDAP connections through properties as follows. The placeholders below come from the runtime environment/secret manager, **not secrets committed to Git**:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_READER_DN}
    password: ${LDAP_READER_PASSWORD}
```

`LDAP_READER_DN` holds the DN of a service account with minimal search privileges; `LDAP_READER_PASSWORD` is that account's secret. Depending on the deployment environment, use a secret manager, deployment secrets, or an organization-specific credential provider. Environment variables are convenient yet remain **sensitive information**, exposed via process dumps, container configs, or host access.

When deploying:

1. **Fail startup** when mandatory credentials are missing, instead of falling back to anonymous bind.
2. Never log the full `Environment`, `PropertySource`, `ContextSource` bean, or JNDI environment (especially `java.naming.security.credentials`).
3. Restrict access to management endpoints such as `/actuator/env` and `/actuator/configprops`; verify actual value sanitization in the running version and never expose endpoints just to debug passwords.
4. The reader account must have **minimal LDAP search/read permissions**; never use a directory administrator account for routine DN lookups.
5. Maintain rotation procedures for the reader password, manage secrets securely in CI/CD, and restrict access to log systems. Rotating a secret should never require pasting it into issues or chat.

If a reader password was ever committed to Git, **simply editing the current file is not enough**; rotate the secret and audit repository history, CI artifacts, developer clones, and copied logs.

### LDAPS or StartTLS with Certificate Verification

LDAP simple bind transmits passwords inside an authentication message; never send it over an unencrypted channel. Use LDAPS or StartTLS with a trusted truststore and verify certificates and hostnames. If the handshake fails, never disable certificate validation or downgrade to unencrypted `ldap://...:389` for a "quick check."

TLS protects secrets in transit, while **restricted log access** and **not logging passwords** protect secrets inside the application, LDAP client, and server. Both are mandatory.

When troubleshooting connection pooling or TLS, use metrics such as connection counts, wait times, handshake failures, and timeouts; never print JNDI properties alongside the bind account's password.

## 8. Preventing Request Logging, Proxies, and Tracing from Capturing Passwords

In Spring MVC, `CommonsRequestLoggingFilter` can be configured to record query strings, headers, and request payloads. Those values can contain `password`, `Authorization`, `Cookie`, or tokens. For authentication endpoints, the best practice is **never capturing payloads at all**.

Example when the application genuinely needs request logging for normal endpoints, while excluding `/api/auth/...` paths. This snippet targets Spring Framework 6 / Servlet `jakarta.*`:

```java
package example.directory.auth;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.CommonsRequestLoggingFilter;

@Configuration
public class SafeRequestLoggingConfig {
    @Bean
    CommonsRequestLoggingFilter requestLoggingFilter() {
        CommonsRequestLoggingFilter filter =
            new CommonsRequestLoggingFilter() {
                @Override
                protected boolean shouldLog(HttpServletRequest request) {
                    return !request.getRequestURI()
                        .startsWith("/api/auth/");
                }
            };

        filter.setIncludePayload(false);
        filter.setIncludeQueryString(false);
        filter.setIncludeHeaders(false);
        filter.setIncludeClientInfo(false);
        return filter;
    }
}
```

If using Spring Framework 5 / older Servlet API, the corresponding import is `javax.servlet.http.HttpServletRequest`. If request logging is unnecessary, do not register this filter at all.

**Limitations of the configuration above:** it only governs one `CommonsRequestLoggingFilter`. Gateways, Nginx/Apache, WAFs, API management, service meshes, APMs, HTTP wire loggers, and custom interceptors can capture independently. Audit every real component:

- **Never transmit passwords in URLs/paths/query strings.** Proxy access logs normally record URLs even when the application skips body logging.
- Disable request body capture for login, password reset, password change, OTP, and refresh token endpoints across **all** tiers.
- Exclude `Authorization`, `Cookie`, `Set-Cookie`, tokens, and credentials from logs/traces. If headers are needed for diagnostics, use an allowlist of non-sensitive headers.
- Never place raw requests/responses, parameter maps, DTOs, passwords, or tokens into `MDC`, baggage, or span attributes.
- Never enable HTTP wire logging or JNDI protocol dumps for requests containing real credentials. `TRACE` logging in a library can log far more than expected; check the documentation and configuration for your exact version.
- Use only dummy passwords in test environments to reproduce bugs; never copy real user payloads into tickets or chat channels.

Example of stricter log levels for production:

```yaml
logging:
  level:
    org.springframework.security: INFO
    org.springframework.ldap: WARN
    org.springframework.web: INFO
```

This is a **supplementary measure**, not a guarantee against passwords appearing in logs: a custom `log.info("password={}", password)` statement in application code can still execute, or an APM may capture requests independently of these log levels.

## 9. Writing Sufficient Audit Events Without Storing Credentials

To investigate LDAP bind successes/failures, build an **allowlist event schema**:

```text
event_type: ldap_authentication
outcome: failure
request_id: <server-generated UUID>
authentication_method: ldap_bind
directory_area: people
error_category: invalid_credentials | directory_unavailable | directory_timeout
duration_ms: <measured value>
```

Fields like `password`, `bind_secret`, `raw_request`, and `session_cookie` **do not exist in the schema**, not even with a masked value like `***`. Do not turn masked logging into a habit of emitting every sensitive field.

LDAP error codes can be classified into **no entry**, **invalid credentials**, **multiple matching DNs**, **timeout**, **server unavailable**, and **insufficient search rights**. That is useful operational telemetry without printing full DNs or passwords. When returning errors to clients, use generic messages for conditions that could enable username enumeration; infrastructure failures can use an appropriate status code without exposing LDAP structure.

Illustrative audit logging idea in a service with `LdapTemplate ldap`, `LdapQuery query`, `String password`, and `Logger auditLogger`:

```java
try {
    ldap.authenticate(query, password);
    auditLogger.info("event=ldap_auth outcome=success");
} catch (org.springframework.ldap.AuthenticationException ex) {
    // Do not log ex, ex.getMessage(), query, or password.
    auditLogger.warn(
        "event=ldap_auth outcome=failure category=bad_credentials"
    );
    throw new SecurityException("Invalid credentials");
}
```

This snippet **illustrates logging only**, not complete exception handling. Directory unavailability, timeouts, or configuration errors may raise other exception types and must be classified separately. If a stack trace is ever needed in an exceptional case, evaluate whether it might contain sensitive data, which environments allow it, and who can read it before enabling.

If the application uses Spring Security event listeners, never pass raw `Authentication`/`Principal` objects or raw exceptions straight to an audit system letting a serializer decide which fields to emit. Build a small event DTO containing strictly allowlisted fields.

## 10. Testing That Passwords Never Leak to Logs

Grepping a source file is not enough to prove safety; test with **canary values** against real logs and observability sinks. A canary is a dummy password used strictly in test environments, clearly distinct from strings normally appearing in logs.

### 10.1. Unit Testing the Service Logger

Example with JUnit 5 and Logback Classic, using `ListAppender` to verify that `LdapCredentialVerifier`'s logger does not print the password during a failed login:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;

class LdapCredentialVerifierTest {
    @Test
    void failureDoesNotWritePasswordToApplicationLog() {
        String canary = "TEST_ONLY_Password_(*)_98765";
        AuthenticationManager manager = auth -> {
            throw new BadCredentialsException("Invalid credentials");
        };
        LdapCredentialVerifier service = new LdapCredentialVerifier(manager);

        Logger logger = (Logger) LoggerFactory.getLogger(
            LdapCredentialVerifier.class
        );
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            assertThrows(BadCredentialsException.class,
                () -> service.verify(new LoginRequest("tester", canary)));

            String renderedLog = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .collect(Collectors.joining("\n"));

            assertFalse(renderedLog.contains(canary));
            assertFalse(renderedLog.contains("98765"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

This test **only** covers logs from a single class; it does not cover HTTP/proxy/APM/JNDI layers. Nor does it test exceptions whose message contains the canary, the successful login path, or loggers used by third-party libraries. End-to-end integration tests in a test environment are also required.

### 10.2. Integration Test Matrix

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Successful login | Send valid canary username/password over HTTPS | Success event emitted, password absent from every log |
| Wrong password | Use another canary, bind fails | Failure event emitted, request body/secret not logged |
| Empty password | Send `password=""` or null | Rejected before bind; no password logged |
| Non-existent username | DN lookup finds nothing | Client receives no info enabling username enumeration |
| LDAP unreachable | Simulate timeout/unavailable | Classified error code logged, raw request not attached |
| Request logging | Enable production config, send POST containing canary | App/proxy/gateway logs do not contain canary |
| Tracing / APM | Inspect trace for canary request | No password in span tags, baggage, or payload |
| Service reader secret | Boot with dummy reader secret | Secret not printed in startup logs, config dumps, or metrics |
| LDAP server audit | Bind with test account | Appropriate event recorded, no password value |
| Special characters | Canary password contains `*`, `(`, `)`, `\`, and Unicode | Not logged, not altered before bind |
| TLS failure | Connect to test server with untrusted certificate | Credentials never sent over downgraded channel |

Inspect both text logs and every pipeline the real application ships to (container stdout, files, syslog, collectors, SIEM, trace backends). Check for the canary both in raw form and in encodings pipelines may apply such as URL-encoded or JSON-escaped. **Never enter real passwords** into search queries or test reports.

### 10.3. Finding Suspicious Spots in Code

Some search keywords to guide code review:

```text
log.*password
log.*credentials
log.*getCredentials
log.*request
log.*authentication
setIncludePayload(true)
includeRequestBody
captureBody
MDC.put(
@Data on login DTO
toString() of DTO containing password
```

These are merely **hints for locating code to review**, not complete regexes or proof that every match is a bug. `@Data` on a class without secrets is normal; the risk lies in passing and printing sensitive data.

## 11. Responding When a Password Is Found in Logs

Even internal logs with limited access must be treated as a potential credential exposure vector:

1. **Stop further leakage:** disable request-body capture or the leaking log statement; update code and collection configs while keeping secret-free audit events.
2. **Assess scope:** identify the secret type, time window, source, hosts, centralized log stores, access permissions, and copies (backups, SIEM, tickets, CI artifacts).
3. **Revoke/rotate credentials:** rotate affected service account secrets; for user passwords, force resets and revoke sessions per incident response policy and actual exposure scope.
4. **Control copies:** restrict access and sanitize/purge logs at source, collector, archive, and replicas per organizational procedure; keep evidence-preservation requirements in mind.
5. **Prevent recurrence:** add canary tests, audit gateway/tracing/JNDI configs, enable secret-leak alerts, and review changes whenever loggers or auth flows are modified.

Never copy raw logs containing passwords into issues, chat, email, or postmortems. Reference them using request IDs, system names, credential types, timestamps, and redacted excerpts.

## 12. Practice Exercise

A Spring Boot application uses Spring Security LDAP and the `directory-reader` account to look up users under `ou=people`. The team discovers an old controller:

```java
@PostMapping("/login")
public void login(@RequestBody LoginRequest input) {
    log.debug("request={}", input);
    log.info("password={}", input.password());
    Authentication result = authenticationManager.authenticate(
        new UsernamePasswordAuthenticationToken(
            input.username(), input.password()
        )
    );
    log.debug("result={}", result);
}
```

In addition, `CommonsRequestLoggingFilter` has `includePayload=true` enabled and a proxy captures the entire HTTP body of `/login`.

**Tasks:**

1. Identify at least **five** possible leak paths, including components outside the controller code.
2. Propose fixes for the controller/service so it only logs `event=ldap_login`, `outcome`, and a server-generated request ID, without logging raw requests or exception messages.
3. Configure request logging for auth endpoints and explain why changing `logging.level...=WARN` does not protect the proxy/APM.
4. Configure `LdapBindAuthenticationManagerFactory` with base `ou=people` and filter `(uid={0})`. Clarify whether the password is ever placed in the search filter.
5. Write at least one test using a canary password, and create a verification plan for real records across the application, proxy, tracing, and LDAP server.
6. Explain why `eraseCredentials()` after authentication does not fix a secret already sitting in the log aggregator.

**Solution hint:** The DN lookup query uses only the username; the password is sent to the LDAP bind step over TLS. DTO `toString` and all request-body capture must be locked down. Audits need outcome, timestamp, and event codes—never passwords. Once a secret has been logged, run incident response and rotate/reset credentials per policy rather than merely deleting the log line.

## References

- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): excluding passwords, tokens, and sensitive data from logs.
- [OWASP ASVS — Log Content](https://cornucopia.owasp.org/taxonomy/asvs-4.0.3/07-error-handling-and-logging/01-log-content): requirement not to log credentials while still recording security events.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): `LdapBindAuthenticationManagerFactory` and search-then-bind.
- [Spring Security — CredentialsContainer](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/credentials-container.html): `eraseCredentials()` and `ProviderManager`.
- [Spring Security — ProviderManager API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/ProviderManager.html): default `eraseCredentialsAfterAuthentication`.
- [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `authenticate(LdapQuery, String)`.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, reader bind, TLS, and `anonymousReadOnly`.
- [Spring Framework — AbstractRequestLoggingFilter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/AbstractRequestLoggingFilter.html): `includePayload`, `includeHeaders`, `includeQueryString`, `shouldLog`.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): simple bind and LDAP channel protection requirements.
