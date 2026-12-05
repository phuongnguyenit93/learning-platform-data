# Separating Internal Error Details from Public Login Responses

When an application uses **Spring Security with Spring Data LDAP**, a login failure can stem from many causes: the user entered the wrong password, no DN was found, the account is locked, the account is disabled, the password expired, the LDAP server is unresponsive, the TLS certificate failed, or the search/bind configuration is wrong. These causes must be classified for operations and incident investigation. However, returning detailed causes to the browser lets the API reveal whether an account exists, lockout status, directory structure, or internal infrastructure details.

This lesson belongs to the **Spring Security** chapter and focuses on **"Separating Internal Error Details from Public Login Responses"**. The goal is to build two separate layers of information: **a consistent, minimal public response** for the logging-in user and **controlled internal diagnostics** for auditing, alerting, and troubleshooting. The lesson also shows where `AuthenticationFailureHandler`, `AuthenticationEntryPoint`, `AccessDeniedHandler`, and authentication events sit in the Spring Security flow.

Within **SPRING_DATA_LDAP**, the application locates DNs, authenticates via LDAP bind, reads attributes, and loads authorities. Directory servers can return different diagnostics depending on product and version; the application should classify them via a verified adapter and never pass raw exceptions or LDAP diagnostics straight into HTTP payloads.

> **Principle:** Users need to know whether login failed or the authentication service is temporarily unavailable. Operators need to know the failure category, which LDAP step failed, and a correlation ID. Those two needs do not have to share the same message.

## 1. Risks of Returning LDAP Error Causes to Clients

A login API can accidentally leak extensive information if its responses rely directly on exceptions:

| Public response | Information leaked |
|---|---|
| "User u1001 not found" | Allows probing which usernames exist in the directory |
| "Account u1002 is locked" | Confirms the account exists and is currently locked |
| "Account has been disabled" | Reveals HR or provisioning state |
| "Password expired on 30/11" | Reveals policy and account lifecycle data |
| "Bind DN cn=manager,dc=example,dc=org wrong password" | Leaks DN structure and service account identity |
| "LDAP server ldap01.internal:636 refused connection" | Leaks internal hostname, topology, and port |
| Returning raw AD/OpenLDAP diagnostics | Leaks vendor error codes, account status, or config details |

Attackers can automatically submit many usernames and compare status codes, bodies, headers, or response times. Whenever each state produces a different response, the login endpoint becomes an **account enumeration oracle**.

Details do not appear only in the body. Also check:

- Different HTTP status codes between a non-existent user and a wrong password.
- Redirecting to an "account locked" page only for valid usernames.
- Distinct headers or error codes per state.
- Noticeable response-time differences between a search miss and a bind failure.
- GraphQL errors, validation errors, or tracing metadata inadvertently embedding exception messages.
- Frontends displaying raw exception messages verbatim.

## 2. Separating Authentication Outcome Categories

Never collapse every failure into a single boolean. Classify internally by cause category:

| Internal category | Example | Operational meaning |
|---|---|---|
| `BAD_CREDENTIALS` | Password mismatch | Invalid credentials |
| `USER_NOT_FOUND` | Search finds no DN | Principal could not be located |
| `ACCOUNT_LOCKED` | Server confirms account is locked | Requires lockout handling per policy |
| `ACCOUNT_DISABLED` | Account disabled by admin | Check lifecycle/provisioning |
| `ACCOUNT_EXPIRED` | Account expired | Requires renewal workflow |
| `PASSWORD_EXPIRED` | Password expired | May require password-change flow |
| `DIRECTORY_UNAVAILABLE` | Timeout, connection refused, server unavailable | Dependency unavailable |
| `TLS_FAILURE` | Trust chain or hostname verification error | Inspect TLS/certificates |
| `DIRECTORY_CONFIGURATION` | Wrong search base, bind identity, or schema | Configuration/deployment error |
| `AMBIGUOUS_PRINCIPAL` | Search returns multiple DNs | Non-unique identifier; requires investigation |
| `UNKNOWN` | Cannot be classified | Requires internal investigation |

This is an application taxonomy, not a standard set of LDAP result codes. Some providers collapse multiple account errors into `BadCredentialsException`; other servers provide detailed diagnostics. Only classify deeply when backed by a trusted data source and a product/version-specific adapter.

### Three Outcomes to Distinguish

1. **User-driven authentication failure:** credentials or account state forbid binding.
2. **Infrastructure-driven authentication unavailability:** unable to connect to or verify with the directory.
3. **Authorization failure:** user is authenticated but lacks permission to access the resource.

Never turn an infrastructure failure into "wrong password". Doing so misleads users, may trigger password-reset flows, or needlessly increments failure counts.

## 3. Keep Public Responses Consistent

For errors related to an account's credentials or state, return the exact same response:

```json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "Invalid username or credentials."
}
```

Use the same contract across these cases:

- Username does not exist.
- Wrong password.
- Account locked.
- Account disabled.
- Account expired.
- Password expired, if the current login flow does not support a password-change challenge.

Never return `404 User not found`, `423 Locked`, `403 Disabled`, or state-specific codes on a public login endpoint. Those states may be shown inside an authenticated, authorized administrative channel.

A generic response does not mean ignoring the real state. The backend still records the internal category for auditing and supports the user through the appropriate workflow.

### When Can a Different Message Be Returned?

Infrastructure-dependency errors may use a distinct response, for example:

```json
{
  "code": "AUTHENTICATION_UNAVAILABLE",
  "message": "Authentication is currently unavailable. Please try again later."
}
```

This message indicates the service is temporarily unavailable without confirming whether the username exists. Never send hostnames, exception classes, LDAP result codes, or raw diagnostics.

## 4. Choosing HTTP Status Codes by Error Type

A convention suitable for REST APIs:

| HTTP status | Scenario | Public response |
|---|---|---|
| `400 Bad Request` | Request missing required field or malformed | Generic input error, not reflecting directory state |
| `401 Unauthorized` | Credentials or account rejected | `AUTHENTICATION_FAILED` |
| `403 Forbidden` | Authenticated but lacking permission | Access denied message |
| `429 Too Many Requests` | Rate limiting or throttling | Ask caller to retry later |
| `503 Service Unavailable` | LDAP dependency or auth service temporarily down | `AUTHENTICATION_UNAVAILABLE` |
| `500 Internal Server Error` | Unexpected application error | Generic error message and request ID if present |

Never return `401` for every LDAP error regardless of cause. If the LDAP server loses connectivity and the API returns "wrong password", clients may initiate password resets and operators struggle to spot the infrastructure outage.

Conversely, never return `503` for a locked account or non-existent user. Those errors are principal authentication outcomes, not directory outages.

HTTP status codes are part of the public contract. Test the body, status, and headers together; checking the message text alone is insufficient.

## 5. Spring Security Flow: Who Handles Errors Where?

In servlet authentication, the typical flow includes:

```text
HTTP login request
       │
       ▼
Authentication filter
       │
       ▼
AuthenticationManager
       │
       ▼
ProviderManager
       │
       ▼
LdapAuthenticationProvider
       │
       ▼
LdapAuthenticator
(search DN / bind user)
       │
       ├── success → Authentication → SecurityContext
       │
       └── failure → AuthenticationException
                            │
                            ▼
                  AuthenticationFailureHandler
                            │
                            ▼
                  Consistent public response
```

Components have distinct responsibilities:

- `AuthenticationProvider` executes one authentication mechanism.
- `ProviderManager` coordinates providers.
- `LdapAuthenticationProvider` uses `LdapAuthenticator` to authenticate and `LdapAuthoritiesPopulator` to load authorities.
- `AuthenticationFailureHandler` produces the response when an authentication filter fails.
- `AuthenticationEventPublisher` can publish events so listeners record internal outcomes.

**Never scatter LDAP error-presentation logic across repositories, controllers, and mappers.** Providers/services should classify internal causes; the failure handler decides the public response.

## 6. Spring Security LDAP Does Not Read Passwords from the Directory to Compare

With bind authentication, the application sends the user's credentials to the LDAP server over a secured connection. The server performs verification. Spring Security LDAP uses `LdapAuthenticator`; it does not rely on `UserDetailsService` to read passwords or hashes from LDAP and compare them locally.

This has two consequences:

1. The application should not read `userPassword` or similar attributes to verify passwords itself.
2. Some account states or diagnostics are known only from the bind outcome, response controls, or server-specific attributes readable by the service account.

Search-filter bind configuration example:

```java
@Bean
AuthenticationManager ldapAuthenticationManager(
        BaseLdapPathContextSource contextSource) {

    LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);

    factory.setUserSearchBase("ou=people");
    factory.setUserSearchFilter(
            "(&(objectClass=inetOrgPerson)(uid={0}))");

    return factory.createAuthenticationManager();
}
```

This snippet configures user search followed by bind. It does not guarantee that all AD/OpenLDAP diagnostics are preserved or mapped to specific exceptions. Behavior depends on the server, client provider, and Spring Security/Spring LDAP versions.

## 7. Distinguishing `AuthenticationFailureHandler`, `AuthenticationEntryPoint`, and `AccessDeniedHandler`

These three components are often confused:

| Component | When does it run? | Responsibility |
|---|---|---|
| `AuthenticationFailureHandler` | Authentication filter received credentials, but authentication failed | Handles login failure response |
| `AuthenticationEntryPoint` | Request requires authentication, but caller is unauthenticated | Requests credentials or returns challenge/401 |
| `AccessDeniedHandler` | Caller is authenticated, but lacks permission | Returns 403 or handles access denied |

Examples:

- `POST /login` with a wrong password: `AuthenticationFailureHandler`.
- `GET /api/private` with no token/session: `AuthenticationEntryPoint`.
- Logged-in user lacking `ROLE_ADMIN`: `AccessDeniedHandler`.

Using `AuthenticationEntryPoint` for every login failure can blur the distinction between credential submission and unauthenticated access to a protected resource.

## 8. Configuring a Failure Handler Returning Consistent JSON

The following example uses `AuthenticationFailureHandler` to return JSON for form login or a matching authentication filter:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.authentication.AuthenticationFailureHandler;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Component
public final class PublicLoginFailureHandler
        implements AuthenticationFailureHandler {

    private final ObjectMapper objectMapper;
    private final LoginFailureClassifier classifier;

    public PublicLoginFailureHandler(
            ObjectMapper objectMapper,
            LoginFailureClassifier classifier) {
        this.objectMapper = objectMapper;
        this.classifier = classifier;
    }

    @Override
    public void onAuthenticationFailure(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception)
            throws IOException, ServletException {

        boolean unavailable =
                classifier.isDirectoryUnavailable(exception);

        response.setStatus(unavailable
                ? HttpServletResponse.SC_SERVICE_UNAVAILABLE
                : HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setHeader("Cache-Control", "no-store");

        LoginFailureResponse body = unavailable
                ? new LoginFailureResponse(
                        "AUTHENTICATION_UNAVAILABLE",
                        "Authentication is currently unavailable. Please try again later.")
                : new LoginFailureResponse(
                        "AUTHENTICATION_FAILED",
                        "Invalid username or credentials.");

        objectMapper.writeValue(response.getOutputStream(), body);
    }

    public record LoginFailureResponse(String code, String message) {}
}
```

Key points:

- The handler never returns `exception.getMessage()`.
- The handler never reads raw LDAP diagnostics to build messages.
- All user-level states return the exact same body and status.
- Dependency outages are classified as `503` through a controlled classifier.
- `Cache-Control: no-store` prevents login responses from being stored in standard caches.

If the endpoint is a custom REST login controller rather than a form-login filter, enforce the exact same policy in that endpoint's authentication flow. Never call `AuthenticationFailureHandler` arbitrarily from every controller; use a filter or a shared, well-tested response mapper/service.

## 9. Classifying Infrastructure Failures via a Cause Allowlist

A classifier must not infer errors from message strings. Inspect known exception types/causes and the exceptions actually thrown by the provider in your target version.

Illustrative example for common transport errors:

```java
import javax.naming.CommunicationException;
import javax.naming.ServiceUnavailableException;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import javax.net.ssl.SSLException;

import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.stereotype.Component;

@Component
public final class LoginFailureClassifier {

    public boolean isDirectoryUnavailable(
            AuthenticationException exception) {

        if (exception instanceof AuthenticationServiceException) {
            return true;
        }

        for (Throwable cause = exception;
                cause != null;
                cause = cause.getCause()) {

            if (cause instanceof CommunicationException
                    || cause instanceof ServiceUnavailableException
                    || cause instanceof ConnectException
                    || cause instanceof SocketTimeoutException
                    || cause instanceof SSLException) {
                return true;
            }
        }

        return false;
    }
}
```

This is a starting point, not a turnkey classifier for every system. Some providers wrap exceptions in different types; some TLS errors are configuration incidents that need immediate remediation rather than retries. Inspect the cause chain of your exact client/provider, write tests for each scenario, and expand the allowlist based on evidence.

Never do this:

```java
// Unsafe and unstable across versions/servers.
if (exception.getMessage().contains("49")) {
    return false;
}
```

Messages can be localized, altered, truncated by providers, or contain sensitive data. Rely on exception types, structured LDAP result codes/controls, or vendor-specific adapters; without clear evidence, classify as `UNKNOWN`.

## 10. Never Let Detailed Exceptions Reach HTTP Directly

Common anti-patterns:

```java
// Never return the internal message directly to the client.
return ResponseEntity.status(401)
        .body(exception.getMessage());
```

```java
// Never put the raw cause into JSON.
return ResponseEntity.status(401)
        .body(Map.of(
                "error", exception.toString(),
                "cause", exception.getCause()));
```

```java
// Never turn LDAP diagnostics directly into public codes.
return ResponseEntity.status(401)
        .body(Map.of("ldapError", ldapResult.getDiagnosticMessage()));
```

Instead, introduce an allowlisted translation layer:

- Accepts the exception or internal failure category.
- Classifies into `AUTHENTICATION_FAILED`, `AUTHENTICATION_UNAVAILABLE`, or a defined public contract error.
- Picks status codes and messages strictly from constants.
- Generates or binds a request/correlation ID from trusted middleware.
- Writes internal diagnostics to a protected sink.

Never serialize full `AuthenticationException`, `Authentication`, `DirContext`, `NamingException`, or `LdapResult` objects into responses.

## 11. Keeping Internal Diagnostics Structured

An internal record can capture what operations need:

```java
public enum DirectoryFailureCategory {
    BAD_CREDENTIALS,
    USER_NOT_FOUND,
    ACCOUNT_LOCKED,
    ACCOUNT_DISABLED,
    ACCOUNT_EXPIRED,
    PASSWORD_EXPIRED,
    DIRECTORY_UNAVAILABLE,
    TLS_FAILURE,
    DIRECTORY_CONFIGURATION,
    AMBIGUOUS_PRINCIPAL,
    UNKNOWN
}

public record AuthenticationDiagnostic(
        DirectoryFailureCategory category,
        String operation,
        String directoryAlias,
        String requestId,
        String causeType
) {}
```

These fields help answer:

- Did the failure occur during DN search, user bind, or group lookup?
- Which logical directory alias encountered the issue?
- Was it transport, TLS, account state, or credentials?
- Which request corresponds to the log/trace?
- Which adapter classified the failure?

You do not need to stuff the entire LDAP diagnostic into the record. For deep investigation, store normalized result codes or verified vendor codes in a separately access-controlled log store.

## 12. Mapping Diagnostics by Server and Version

Directory servers may expose proprietary codes or controls. For instance, Active Directory can return result code `invalidCredentials` alongside a diagnostic `data` code; OpenLDAP can return a Password Policy response control when the `ppolicy` overlay is active.

The classification process should follow:

1. Identify the directory product and version.
2. Verify real diagnostics/controls with integration tests.
3. Build a dedicated adapter for that server.
4. Map verified signals onto internal failure categories.
5. Keep `UNKNOWN` if diagnostics are missing, invalid, or unexposed.
6. Never let the adapter alter the public response directly.

Conceptual mapping example:

| Verified internal signal | Internal category |
|---|---|
| Verified AD diagnostic code for locked | `ACCOUNT_LOCKED` |
| Verified AD diagnostic code for disabled | `ACCOUNT_DISABLED` |
| Ppolicy response confirming password expired | `PASSWORD_EXPIRED` |
| Connection timeout to LDAP | `DIRECTORY_UNAVAILABLE` |
| TLS certificate/hostname validation failure | `TLS_FAILURE` |
| Unrecognized response | `UNKNOWN` |

Vendor codes are not portable LDAP result codes. Never copy a code table from an AD environment to OpenLDAP or another product. In particular, never parse diagnostic strings with generic regexes inside controllers.

## 13. Using Authentication Events for Internal Observability

Spring Security provides authentication events for both successes and failures. Common failure events include:

- `AuthenticationFailureBadCredentialsEvent`.
- `AuthenticationFailureLockedEvent`.
- `AuthenticationFailureDisabledEvent`.
- `AuthenticationFailureExpiredEvent`.
- `AuthenticationFailureCredentialsExpiredEvent`.
- `AuthenticationFailureServiceExceptionEvent`.
- `AuthenticationFailureProviderNotFoundEvent`.

These events support metrics, auditing, and alerting. They reflect the exception types emitted by `AuthenticationManager`; they do not guarantee the provider already distinguished every vendor-specific LDAP diagnostic.

To publish events, configure `DefaultAuthenticationEventPublisher` with Spring's `ApplicationEventPublisher` per Spring Security documentation:

```java
@Bean
AuthenticationEventPublisher authenticationEventPublisher(
        ApplicationEventPublisher applicationEventPublisher) {

    return new DefaultAuthenticationEventPublisher(
            applicationEventPublisher);
}
```

Ensure the publisher is attached to the application's actual `AuthenticationManager`/`ProviderManager`. Exact wiring depends on how your manager is built (auto-configuration, DSL, or custom factory).

## 14. Audit Listeners That Do Not Leak Credentials

A listener can record failure events:

```java
import org.springframework.context.event.EventListener;
import org.springframework.security.authentication.event.AbstractAuthenticationFailureEvent;
import org.springframework.stereotype.Component;

@Component
public final class AuthenticationAuditListener {

    private final SubjectReferenceHasher subjectHasher;
    private final AuditLogger auditLogger;

    public AuthenticationAuditListener(
            SubjectReferenceHasher subjectHasher,
            AuditLogger auditLogger) {
        this.subjectHasher = subjectHasher;
        this.auditLogger = auditLogger;
    }

    @EventListener
    public void onFailure(AbstractAuthenticationFailureEvent event) {
        String subjectRef = subjectHasher.hmac(
                event.getAuthentication().getName());

        auditLogger.authenticationFailed(
                event.getClass().getSimpleName(),
                subjectRef);
    }
}
```

This example uses a keyed HMAC to build a stable subject reference for audits. Never use an unsalted plain hash of a username if dictionary reversal is possible. Protect the HMAC key and rotate it periodically.

In production systems, add the request ID, logical directory alias, operation, and timestamp. Never log `event.toString()`, the entire `Authentication`, or `event.getException().getMessage()`, as these objects may hold credentials or sensitive data.

## 15. What Must Never Be Written to Logs, Traces, or Metrics

| Data | How to handle |
|---|---|
| User password | Strictly never log |
| Service account password | Strictly never log |
| `Authentication.getCredentials()` | Never log or attach to traces |
| Raw LDAP filter containing user input | Never log verbatim; redact or log normalized template |
| Full DN | Log only when strictly required, with restricted access and retention |
| Raw vendor diagnostics | Store only scrubbed values in restricted sinks; prefer normalized codes |
| Username/email | Minimize; use keyed pseudonymous references where suitable |
| Internal LDAP hostname/IP | Use logical aliases in general logs |
| Exception message | Inspect and scrub before logging |
| Session ID/token | Never log raw tokens; log safe identifiers if needed |

### Metrics Must Have Low Cardinality

Never use usernames, DNs, emails, IPs, or request IDs as metric labels. They create huge cardinality and can leak personal data.

Better labels:

- `outcome=success|failure|unavailable`.
- `category=bad_credentials|locked|directory_unavailable|unknown`.
- `operation=search|bind|group_lookup`.
- `directory=primary|secondary`.

Metrics detect rising error rates; audit logs investigate individual requests. The two datasets have different purposes and retention periods.

## 16. Correlation IDs Linking Public Responses to Internal Logs

When a response needs to help users contact a helpdesk, return a server-generated request ID:

```json
{
  "code": "AUTHENTICATION_UNAVAILABLE",
  "message": "Authentication is currently unavailable. Please try again later.",
  "requestId": "01JQ..."
}
```

This ID is strictly a lookup reference containing no username, DN, host, or error code. The server writes the exact same ID to structured logs, traces, and audit events.

Never trust an arbitrary client-supplied correlation ID as the sole identifier. If accepting a request ID from a gateway, verify the gateway is trusted and normalize the value; otherwise generate it server-side.

Never put exception messages into the request ID or error code fields.

## 17. Preventing Account Enumeration and Timing Side-Channels

Identical response bodies and status codes are necessary but insufficient. Attackers can also compare response times.

For example:

- Non-existent user: search returns immediately.
- Existing user: search completes and then bind runs, taking longer.
- Locked user: server returns a diagnostic early.
- Directory unavailable: times out after several seconds.

You cannot guarantee identical wall-clock timing for every request because of network, server load, and policies. Still, you can reduce exploitable signals:

1. Use the same message/status for user-not-found, bad-password, and account-state failures.
2. Never run extra status queries solely to produce a different response for a given username.
3. Avoid branching public details by exception subtype.
4. Apply rate limiting by IP, client, and normalized subject reference.
5. Monitor latency distributions to spot glaring discrepancies.
6. Never add huge fixed sleeps mechanically; that creates DoS vectors and inflates load.
7. Never confirm account existence via a public "check username" endpoint.

Rate limiting must coordinate with LDAP's lockout policy. A single mistyped password must not trigger multiple automatic retries; the application must never amplify lockouts with retry loops.

## 18. Expired Passwords and Locked Accounts Need Dedicated Support Flows

Public login responses stay neutral, yet products still need to assist legitimate users:

- Password expired: provide a password-change workflow after verifying identity over an approved channel.
- Must change password: do not issue a full session until the policy password change finishes.
- Account locked: instruct users to contact the helpdesk or wait out the lockout duration per policy, without confirming lockout status from the public login response alone.
- Account disabled/expired: handled by HR/IAM or directory admin workflows.
- Directory unavailable: advise retrying later without prompting for a password change.

A password-reset endpoint must likewise never return "this username does not exist". Use a generic response such as "If the account is eligible, instructions will be sent via the registered channel." Notification delivery and abuse prevention must be designed separately.

## 19. Separating Authentication Errors from Authorization Errors

After a successful bind, Spring Security can create an `Authentication` and place it into `SecurityContext`. Authorities usually come from group lookup or a mapper.

If a logged-in user accesses a feature without permission:

- This is an authorization failure.
- Do not record it as a wrong password.
- Do not increment login failure counters.
- Use `AccessDeniedHandler` for HTTP 403.
- Audit the denied resource/action per policy.

Conversely, unauthenticated requests hitting protected resources go through `AuthenticationEntryPoint`. Keeping these two cases distinct prevents logs and metrics from distorting authentication failure rates.

## 20. Testing the Public Contract and Internal Diagnostics

Tests must prove both sides: clients receive no sensitive details, while operations still receive actionable categories.

### 20.1 Public Response Matrix

| Scenario | HTTP | Public code | Leaks account state? |
|---|---:|---|---|
| User does not exist | 401 | `AUTHENTICATION_FAILED` | No |
| Wrong password | 401 | `AUTHENTICATION_FAILED` | No |
| Account locked | 401 | `AUTHENTICATION_FAILED` | No |
| Account disabled | 401 | `AUTHENTICATION_FAILED` | No |
| Account expired | 401 | `AUTHENTICATION_FAILED` | No |
| Password expired | 401 or verified challenge flow | Per common contract | Not leaked before verification |
| LDAP timeout | 503 | `AUTHENTICATION_UNAVAILABLE` | No |
| TLS trust failure | 503 or service error per policy | `AUTHENTICATION_UNAVAILABLE` | No |
| Logged-in user missing role | 403 | `ACCESS_DENIED` | Unrelated to account state |
| Rate limit | 429 | `TOO_MANY_REQUESTS` | No |

### 20.2 Unit Tests for the Handler

Assertions should cover:

- Responses for bad credentials and locked accounts have identical bodies.
- Responses for user-not-found and disabled accounts have identical bodies.
- No `exception.getMessage()` appears in JSON.
- No raw DN, hostname, LDAP result code, or diagnostic appears.
- `Cache-Control` is `no-store`.
- Directory unavailable returns the chosen contract status/body.
- Unrecognized cause chains fall back safely without guessing from message strings.

### 20.3 Integration Tests with an LDAP Server

Provision active, locked, disabled, and expired test users in a suitable lab:

1. Test non-existent user and wrong password; compare status, body, and headers.
2. Test locked and disabled accounts; verify public responses are indistinguishable.
3. Induce a timeout or stop the test directory; verify dependency errors are not reported as wrong passwords.
4. Test TLS with an invalid truststore/hostname; verify no credentials are logged.
5. Configure a service account lacking search permissions; verify the internal category is a configuration/ACL issue while the public response leaks nothing.
6. Verify the event publisher emits events when configured.
7. Verify listeners never log credentials, raw authentication objects, or raw diagnostics.
8. Exercise rate limits and lockout policies to confirm retries do not amplify failures.
9. Compare response-time distributions; check for obvious gaps usable for enumeration.
10. Verify the request ID appears in both the response and internal logs without embedding user data.

### 20.4 Contract Test Example

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class PublicLoginResponsePolicyTest {

    @Test
    void userSpecificFailuresUseSamePublicCode() {
        var badCredentials = new LoginFailureResponse(
                "AUTHENTICATION_FAILED",
                "Invalid username or credentials.");

        var lockedAccount = new LoginFailureResponse(
                "AUTHENTICATION_FAILED",
                "Invalid username or credentials.");

        assertEquals(badCredentials, lockedAccount);
    }
}
```

This test illustrates the contract object. In a real project, test the failure handler's HTTP response directly and verify status, body, and headers.

## 21. Implementation Checklist

Before releasing the LDAP login flow:

- [ ] Separated credential/account failures, directory unavailability, and authorization failures.
- [ ] Used the identical public response for user-not-found, bad-password, locked, disabled, and expired.
- [ ] Never returned `exception.getMessage()`, raw LDAP diagnostics, or full DNs.
- [ ] Used `AuthenticationFailureHandler` for login filter failures.
- [ ] Used `AuthenticationEntryPoint` for unauthenticated requests and `AccessDeniedHandler` for authorization failures.
- [ ] Never confused web login failures with directory dependency outages.
- [ ] Classified infrastructure errors via verified exceptions/controls, never arbitrary message parsing.
- [ ] Built server-specific adapters for AD/OpenLDAP with an `UNKNOWN` fallback.
- [ ] Published authentication events if needed for audits/metrics; verified the publisher is wired to the active manager.
- [ ] Ensured listeners never log raw `Authentication`, credentials, or exception messages.
- [ ] Used structured logs with request ID, operation, and internal category.
- [ ] Restricted usernames/DNs; used keyed pseudonymous references where appropriate.
- [ ] Avoided PII/request IDs in metric labels.
- [ ] Configured rate limiting and retry controls to prevent lockout amplification.
- [ ] Established verified, authorized password-reset/unlock/enable workflows.
- [ ] Added response-equality tests across account states.
- [ ] Added integration tests with a directory server, TLS, ACLs, and outages.
- [ ] Verified logs, traces, and metrics contain no passwords, raw filters, or tokens.
- [ ] Evaluated timing side-channels and avoided username-enumeration endpoints.
- [ ] Defined retention/access policies for audit logs and internal diagnostics.

### References

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — bind authentication and `LdapAuthenticator`.
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html) — `AuthenticationManager`, filters, and failure handlers.
- [Spring Security — Authentication Events](https://docs.spring.io/spring-security/reference/servlet/authentication/events.html) — publishing and listening to authentication events.
- [Spring Security API — AbstractAuthenticationFailureEvent](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/event/AbstractAuthenticationFailureEvent.html).
- [Spring Security API — AuthenticationFailureServiceExceptionEvent](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/event/AuthenticationFailureServiceExceptionEvent.html).
- [Spring Security API — LdapAuthenticationProvider](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/authentication/LdapAuthenticationProvider.html).
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513).

**Conclusion:** detailed error classification belongs on the backend, while public login responses must stay consistent and minimal. Use `AuthenticationFailureHandler` to emit generic responses, distinguish credential errors from directory availability failures, use authentication events and structured auditing for operations, and keep passwords, DNs, and raw diagnostics out of logs and traces. With these layers cleanly separated, the application supports thorough LDAP incident investigation while curbing account enumeration and internal data leaks.
