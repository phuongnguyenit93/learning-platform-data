# Returning API-Contract Errors Without Exposing LDAP Configuration

Applications using **Spring LDAP** typically sit between HTTP API callers and a directory service. When LDAP rejects an operation, exceptions may contain Distinguished Names (DNs), search filters, hostnames, bind details, result codes, or diagnostic messages. If the API returns `exception.getMessage()` directly to the client, the application can inadvertently leak directory structure, service account identities, authorization policies, or user data.

This lesson belongs to the **Validation** chapter of the **SPRING_LDAP** module and addresses **returning errors per the API contract without exposing LDAP configuration**. We will design a stable error contract, separate input errors from directory errors, map exceptions at the `LdapTemplate`/`LdapClient`/ODM boundary, build safe HTTP responses, and test that internal data never appears in responses. Examples use Java 17+, Spring LDAP, and modern Spring Web with `ProblemDetail`; assume `ContextSource` already has base DN `dc=example,dc=org`.

## 1. What Is an API Error Contract?

An API error contract tells the client **what happened at a business level, what the client can do next, and how to contact support**, using fields with stable meanings. It does not force clients to understand LDAP result codes or directory configuration.

For example, when `uid` has an invalid format:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Invalid input data",
  "status": 400,
  "detail": "Please check the indicated fields.",
  "code": "INPUT_INVALID",
  "requestId": "req-7c21",
  "invalidParams": [
    {
      "name": "uid",
      "reason": "Account identifier is not in the allowed format"
    }
  ]
}
```

If the directory is unavailable, the client receives a different message using the same structure:

```json
{
  "type": "about:blank",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Unable to confirm processing result. Check state before retrying a write request.",
  "code": "DIRECTORY_UNAVAILABLE",
  "requestId": "req-7c22"
}
```

`requestId` is purely illustrative; the application must generate/control its own trace ID instead of copying arbitrarily from LDAP error messages. With JSON following `ProblemDetail`, `type`, `title`, `status`, and `detail` are standard fields; `code`, `requestId`, and `invalidParams` are API-defined **extension fields**. Even if an API uses a different JSON format, the same error-separation principles apply.

### 1.1. Distinguishing Publicly Disclosable Data from Internal Details

| Information Type | Safe to Return to Client? | Examples |
| --- | --- | --- |
| Stable API error codes | Yes | `INPUT_INVALID`, `ENTRY_CONFLICT` |
| Controlled business messages | Yes | "Account identifier is not in the allowed format" |
| Allowlisted field names | Yes, if disclosure is permitted | `uid`, `cn`, `sn` |
| Trace ID independent of LDAP config | Yes | `requestId` assigned by the application |
| Hostname, port, LDAP URL | No | `ldaps://directory.internal:636` |
| Base DN, bind DN, sensitive parent DNs | No | `ou=staff,dc=internal,dc=example` |
| Full search filter or parser errors | No | `(&(uid=...)(objectClass=...))` |
| Passwords, bind secrets, tokens, certificate private keys | Never | `userPassword`, service password |
| Raw LDAP/JNDI exception messages | No | `exception.getMessage()`, `rootCause.toString()` |
| LDAP result codes and diagnostic messages | Usually kept internal | `objectClassViolation (65)`, schema details |

Even when a DN or group name looks "non-secret," it can disclose organizational structure, deployment environments, or account existence. Error-disclosure policies must evaluate **what the caller is authorized to know**.

## 2. Separating Error Source from Client Action

It is especially important to separate **errors detected before I/O** from **errors returned by the directory after I/O**. An LDAP result code alone does not dictate the HTTP status; the operation context and active LDAP identity determine the proper interpretation.

| Scenario | Application Classification | Suggested HTTP Status | Appropriate Action |
| --- | --- | --- | --- |
| `uid` empty, `cn` too long | `INPUT_INVALID` | 400 or 422 | Client fixes fields |
| Caller violates business rule | `BUSINESS_RULE_VIOLATION` | 409 or 422 depending on case | Client adjusts request or waits for valid state |
| Creating an existing DN | `ENTRY_CONFLICT` | 409 if disclosure allowed | Coordinate creation; do not overwrite |
| Lookup succeeds with no entry | Business result, possibly `ENTRY_NOT_FOUND` | 404 if appropriate for endpoint | Do not confuse with connection error |
| Server returns `objectClassViolation` | `DIRECTORY_SCHEMA_MISMATCH` | Usually 500 if mapper/profile is wrong | Developers/operations investigate |
| Service account lacks LDAP write permission | `DIRECTORY_PERMISSION_FAILURE` | Usually 500 | Operations checks ACLs/service identity |
| Service account bind has wrong password | `DIRECTORY_AUTHENTICATION_FAILURE` | Usually 500 | Operations fixes credentials |
| Directory busy, disconnected, or timed out | `DIRECTORY_UNAVAILABLE` | Usually 503 | Handle dependency; assess whether write may have completed |
| Unclassified directory error | `DIRECTORY_OPERATION_FAILED` | 500 or 502 per architecture | Investigate using trace ID |

HTTP codes in the table are **design guidelines**. APIs must stay consistent with security and business contracts. For instance, a sensitive endpoint may intentionally prevent outsiders from distinguishing "entry exists" from "entry does not exist."

### 2.1. Same LDAP Result Code, Two Different API Outcomes

LDAP `invalidCredentials` (49) can occur in:

- **Login flow:** the application attempts to authenticate a user via the appropriate LDAP mechanism. The outcome may be HTTP 401 with a neutral message like "Invalid credentials."
- **User creation flow:** `ContextSource` uses a technical account to write an entry, and the service bind fails. This is a service configuration or state problem—**not** a reason to return 401 asking the caller to re-enter the technical account's LDAP password.

Similarly, LDAP `insufficientAccessRights` (50) during a service-account operation is not automatically HTTP 403 for the API user. **HTTP caller permissions and LDAP service account ACLs are two separate authorization domains.**

## 3. Boundaries That Must Not Leak LDAP Details

```mermaid
flowchart TD
    A["HTTP client / caller"] --> B["Controller + input validation"]
    B --> C["Business service + authorization"]
    C --> D["Directory adapter using Spring LDAP"]
    D --> E["LDAP server over TLS"]
    E --> D
    D --> F["Map LDAP exception to internal error code"]
    F --> G["API exception handler"]
    G --> H["Safe ProblemDetail + requestId"]
    F --> I["Controlled internal logs/metrics"]
```

At each boundary:

1. **Controller** validates input data and caller identity; never accepts arbitrary DNs/filters/object classes for a user creation API.
2. **Business service** enforces authorization and business rules before invoking `LdapTemplate`.
3. **Directory adapter** handles I/O with `ContextSource`; understands Spring LDAP exceptions and maps them to meaningful **application error codes**.
4. **API exception handler** selects HTTP status and fixed messages, **without copying exception causes into the response**.
5. **Observability** keeps safe metadata for investigation. If sensitive technical diagnostics must be retained, store them in restricted-access log channels under appropriate data policies.

This structure does not require every project to have exactly five classes. What matters is that controllers **do not** parse `"LDAP: error code 65"` strings themselves, and the LDAP repository layer **does not** dictate user-facing messages directly.

## 4. Example: Translating Spring LDAP Errors into Stable Application Error Codes

The example below creates an `inetOrgPerson` under `ou=people`. The `uid/cn/sn` limits are sample application policies, not LDAP defaults. Assume `ContextSource` has base DN `dc=example,dc=org` and parent `ou=people` already exists.

### 4.1. LDAP Adapter Preserves Internal Cause While Exposing Only Error Codes

```java
import java.util.regex.Pattern;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NamingException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

enum DirectoryErrorCode {
    ENTRY_CONFLICT,
    DIRECTORY_SCHEMA_MISMATCH,
    DIRECTORY_PERMISSION_FAILURE,
    DIRECTORY_AUTHENTICATION_FAILURE,
    DIRECTORY_UNAVAILABLE,
    DIRECTORY_OPERATION_FAILED
}

final class DirectoryFailure extends RuntimeException {
    private final DirectoryErrorCode code;

    DirectoryFailure(DirectoryErrorCode code, Throwable cause) {
        super(code.name(), cause); // Cause is for internal use only.
        this.code = code;
    }

    DirectoryErrorCode code() {
        return code;
    }
}

final class InvalidPersonInput extends RuntimeException {
    InvalidPersonInput() {
        super("INPUT_INVALID");
    }
}

public final class PersonDirectoryGateway {
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");
    private final LdapTemplate template;

    public PersonDirectoryGateway(LdapTemplate template) {
        this.template = template;
    }

    public record NewPerson(String uid, String cn, String sn) {}

    public void create(NewPerson input) {
        validate(input); // Performs no I/O at all.

        LdapName relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", input.uid())
                .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", input.uid());
        attrs.put("cn", input.cn());
        attrs.put("sn", input.sn());

        try {
            template.bind(relativeDn, null, attrs);
        } catch (NameAlreadyBoundException ex) {
            throw new DirectoryFailure(
                    DirectoryErrorCode.ENTRY_CONFLICT, ex);
        } catch (SchemaViolationException ex) {
            throw new DirectoryFailure(
                    DirectoryErrorCode.DIRECTORY_SCHEMA_MISMATCH, ex);
        } catch (NoPermissionException ex) {
            throw new DirectoryFailure(
                    DirectoryErrorCode.DIRECTORY_PERMISSION_FAILURE, ex);
        } catch (AuthenticationException ex) {
            // This is a service account bind for CRUD, not a login API.
            throw new DirectoryFailure(
                    DirectoryErrorCode.DIRECTORY_AUTHENTICATION_FAILURE, ex);
        } catch (CommunicationException ex) {
            throw new DirectoryFailure(
                    DirectoryErrorCode.DIRECTORY_UNAVAILABLE, ex);
        } catch (NamingException ex) {
            throw new DirectoryFailure(
                    DirectoryErrorCode.DIRECTORY_OPERATION_FAILED, ex);
        }
    }

    private static void validate(NewPerson input) {
        if (input == null || input.uid() == null
                || !UID.matcher(input.uid()).matches()) {
            throw new InvalidPersonInput();
        }
        validateText(input.cn());
        validateText(input.sn());
    }

    private static void validateText(String value) {
        if (value == null || value.isBlank() || value.length() > 128
                || value.codePoints().anyMatch(Character::isISOControl)) {
            throw new InvalidPersonInput();
        }
    }
}
```

`InvalidPersonInput` represents an error detected by the application **before I/O**. `DirectoryFailure` represents a recognized outcome after calling Spring LDAP; it keeps `cause` for internal diagnostics while exposing only `code` to the web layer.

For timeout, TLS, referral, or connection pool errors, exact exception types depend on the Spring LDAP version and provider. The `catch` block above is only a baseline example: verify other wrapped exceptions in your real environment and classify them by root nature. Never probe `exception.getMessage().contains("error code 49")` because message strings can change and may contain sensitive data.

### 4.2. Calling via `LdapClient` or ODM Still Requires the Same Error Contract

If you replace `LdapTemplate` with `LdapClient` or ODM, business rules and the API error structure remain identical. Only the adapter changes how it reads/writes and catches exceptions. ODM mappers do not automatically turn schema/ACL or connection exceptions into input errors; the application layer must still identify the cause and respond safely.

When authenticating users via LDAP, design a separate path with its own error-disclosure rules, avoiding mixing **user authentication bind** exceptions with **service-account bind** exceptions for CRUD.

## 5. Returning `ProblemDetail` with Spring Web

Spring Web supports `ProblemDetail` for returning structured error payloads. Controllers can use `@Valid` on HTTP DTOs; services must still validate calls coming from jobs or message consumers that bypass controllers.

### 5.1. HTTP DTO and Annotation Validation

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreatePersonRequest(
        @NotBlank
        @Pattern(regexp = "[A-Za-z0-9._-]{1,64}")
        String uid,
        @NotBlank @Size(max = 128) String cn,
        @NotBlank @Size(max = 128) String sn
) {}
```

The controller example below illustrates only the data flow. In a real application, **authentication, authorization, tenant scope**, and business rules must sit at appropriate layers before calling the gateway:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/people")
public final class PeopleController {
    private final PersonDirectoryGateway gateway;

    public PeopleController(PersonDirectoryGateway gateway) {
        this.gateway = gateway;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public void create(@Valid @RequestBody CreatePersonRequest body) {
        gateway.create(new PersonDirectoryGateway.NewPerson(
                body.uid(), body.cn(), body.sn()));
    }
}
```

### 5.2. Exception Handler: HTTP Sees Only Pre-Selected Error Codes

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public final class DirectoryApiExceptionHandler {

    @ExceptionHandler(InvalidPersonInput.class)
    public ResponseEntity<ProblemDetail> invalid(
            InvalidPersonInput ex, HttpServletRequest request) {
        return respond(HttpStatus.BAD_REQUEST, "Invalid input data",
                "Please check the submitted information.",
                "INPUT_INVALID", request);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> invalidDto(
            MethodArgumentNotValidException ex,
            HttpServletRequest request) {
        var response = respond(
                HttpStatus.BAD_REQUEST,
                "Invalid input data",
                "Please check the indicated fields.",
                "INPUT_INVALID", request);

        // Only expose application-defined field/reason; never include
        // rejectedValue or provider messages containing sensitive input.
        List<Map<String, String>> invalidParams = new ArrayList<>();
        ex.getBindingResult().getFieldErrors().forEach(fieldError -> {
            String field = fieldError.getField();
            String safeReason = switch (field) {
                case "uid" -> "Account identifier is not in the allowed format";
                case "cn" -> "Invalid display name";
                case "sn" -> "Invalid surname";
                default -> null;
            };
            if (safeReason != null) {
                invalidParams.add(
                        Map.of("name", field, "reason", safeReason));
            }
        });
        response.getBody().setProperty("invalidParams", invalidParams);
        return response;
    }

    @ExceptionHandler(DirectoryFailure.class)
    public ResponseEntity<ProblemDetail> directory(
            DirectoryFailure ex, HttpServletRequest request) {
        return switch (ex.code()) {
            case ENTRY_CONFLICT -> respond(
                    HttpStatus.CONFLICT,
                    "Unable to create item",
                    "Identifier is already in use.",
                    "ENTRY_CONFLICT", request);
            case DIRECTORY_UNAVAILABLE -> respond(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Service temporarily unavailable",
                    "Unable to confirm processing result. "
                        + "Check state before retrying a write request.",
                    "DIRECTORY_UNAVAILABLE", request);
            case DIRECTORY_SCHEMA_MISMATCH,
                 DIRECTORY_PERMISSION_FAILURE,
                 DIRECTORY_AUTHENTICATION_FAILURE,
                 DIRECTORY_OPERATION_FAILED -> respond(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "Unable to process request",
                    "An error occurred while processing the request.",
                    "DIRECTORY_OPERATION_FAILED", request);
        };
    }

    private static ResponseEntity<ProblemDetail> respond(
            HttpStatus status,
            String title, String detail, String code,
            HttpServletRequest request) {
        ProblemDetail problem =
                ProblemDetail.forStatusAndDetail(status, detail);
        problem.setTitle(title);
        problem.setProperty("code", code);

        // Only read IDs generated/verified by trusted middleware.
        Object trustedRequestId =
                request.getAttribute("verifiedRequestId");
        if (trustedRequestId instanceof String requestId
                && !requestId.isBlank()) {
            problem.setProperty("requestId", requestId);
        }
        return ResponseEntity.status(status).body(problem);
    }
}
```

The handler never reads `ex.getCause()`, `ex.getMessage()`, `DN`, `LDAP URL`, or diagnostic response text to build the body. `DirectoryFailure` still retains the internal cause so the adapter or middleware can observe it via a secure channel. For errors not covered by this handler, configure global application error handling to ensure it **never automatically exposes stack traces, exception messages, or binding values**.

In this example, `ENTRY_CONFLICT` returns `409` because the account creation endpoint is assumed to **have already checked permissions and be allowed to disclose identifier existence**. For login endpoints, account lookups, or multi-tenant resources, different messaging or hiding existence may be required.

## 6. Classifying LDAP Result Codes Without Broadcasting Them

LDAP provides result codes useful for diagnostics. They help the adapter understand what happened, yet are generally not meant for clients.

| LDAP result code | Numeric Code | Technical Meaning | How the API Should View It |
| --- | ---: | --- | --- |
| `invalidDNSyntax` | 34 | DN has invalid syntax | May be unvalidated input or DN construction bug; check source before returning error |
| `objectClassViolation` | 65 | Entry violates class/MUST/MAY | Usually investigate service mapper or schema profile |
| `constraintViolation` | 19 | Violates server constraint | Insufficient detail to automatically blame an input field |
| `entryAlreadyExists` | 68 | New DN already exists | May be a business conflict, depending on disclosure policy |
| `noSuchObject` | 32 | Target DN/ancestor does not exist | May be 404 or parent DN misconfiguration |
| `insufficientAccessRights` | 50 | LDAP identity lacks permission | If service identity, internal error; do not automatically turn into HTTP 403 |
| `invalidCredentials` | 49 | Invalid bind | Depends on whether user login or service bind |
| `busy`, `unavailable` | 51, 52 | Server busy/unavailable | Consider 503; avoid uncontrolled write retries |
| `timeLimitExceeded`, `sizeLimitExceeded` | 3, 4 | Server-side query limits | Tune query/paging; do not assume invalid input |

These codes depend on actual server responses; TLS handshake, DNS, TCP, or connection pool errors can happen **before receiving an LDAP result code**. When no reliable LDAP code is available, do not guess by scanning digits in exception messages. Record the normalized error category and appropriate observability data.

### 6.1. Empty Search Results Differ from `noSuchObject`

An `LdapTemplate.search(...)` returning an empty list can be a successful query that matched no entries. That **differs from** an LDAP `noSuchObject` result code caused by a non-existent search base. For a lookup API, an empty result may become `404` or an empty list per contract, without misleadingly logging a directory error.

### 6.2. Schema Violations Are a Cue to Strengthen Application Validation

If the server rejects an `inetOrgPerson` for missing `sn`, the bug may come from the DTO, mapper, or a changed directory schema. After investigating the cause, add:

- Input validation for caller-supplied fields.
- `objectClass` profile and required attribute checks before the LDAP call.
- Integration tests against the real schema to catch drift.

Before confirming the root cause, **do not** blindly convert `objectClassViolation` into `400 INPUT_INVALID` and return raw diagnostics to the client.

## 7. Preventing Configuration and User Data Leaks

### 7.1. Fields That Commonly Leak by Accident

| Source | Data That Can Leak | Mitigation |
| --- | --- | --- |
| `exception.getMessage()` | DN, hostname, provider message, filter | Return fixed messages keyed off application error codes |
| Stack trace in JSON | Internal classes/packages, execution path, directory endpoints | Disable stack traces in production responses |
| Validation error exposing `rejectedValue` | Email, phone number, even secrets | Return only field name and safe reason |
| Logging full `Attributes` | `userPassword`, mail, member DNs, personal data | Never log full attributes; use an allowlist |
| Logging raw search filters | Identifiers, query inputs, directory structure | Log operation name and query kind instead of raw filter |
| Headers/errors containing LDAP URLs | `ldap://...` or `ldaps://...` | Never include internal endpoints in public responses |
| Different errors for existing vs. missing users | Enables account enumeration | Use neutral responses in sensitive flows |

When configuring Spring Boot, check default error-handling settings and ensure exception messages, binding errors, and stack traces are never exposed. Example settings (verify against your framework version and error-handling setup):

```properties
server.error.include-message=never
server.error.include-binding-errors=never
server.error.include-stacktrace=never
```

Those settings do not rescue a custom `@ExceptionHandler` that explicitly returns `ex.getMessage()`. Audit the **entire response generation path**, including security filters, gateways, controllers, and global error handlers.

### 7.2. What to Log for Investigation While Keeping Secrets Safe

Structured logs can contain:

```json
{
  "event": "directory.operation.failed",
  "operation": "createPerson",
  "failureCode": "DIRECTORY_SCHEMA_MISMATCH",
  "requestId": "req-7c21",
  "ldapResultCode": 65
}
```

`ldapResultCode` should **only be logged when reliably extracted** and logs are access-controlled; never copy it to the HTTP response. For deep troubleshooting, causes/stack traces can go to a protected internal log channel with retention limits and sensitive-data scrubbing. Never assume all traces are safe: provider exceptions may carry DNs, filters, hostnames, or concrete values.

`requestId` should be an identifier generated or verified by trusted middleware. If accepting a header from clients, bound length, characters, and log formatting to prevent log injection. Never use passwords, emails, or DNs as correlation IDs.

## 8. Handling Special Cases: Login, Authorization, Conflicts, and Timeouts

### 8.1. Authentication Must Not Disclose Account Existence

For login APIs, publicly distinguishing "account does not exist" from "wrong password" enables account enumeration. Messages should remain neutral, such as "Invalid credentials." Depending on architecture, side channels like response timing, HTTP codes, or login attempt throttling must also be reviewed to avoid leaking state. Never log raw passwords or filters containing secrets.

### 8.2. HTTP Caller Permissions Differ from LDAP ACLs

If a caller lacks authorization under API policy, the service can return `403` or `404` per security design. However, if the **service account** lacks permission to write `jpegPhoto` or `member`, returning `403` tricks callers into thinking their own account was denied. That is an application-to-directory integration failure and must be handled as an internal configuration/permission incident.

### 8.3. Duplicate DN Creation and Existence Disclosure Risk

`entryAlreadyExists` can map to `409 ENTRY_CONFLICT` when the caller is authorized to manage that account. On endpoints where probing user existence is disallowed, consider a neutral response. If idempotency is needed, design a deterministic way to identify repeated requests rather than assuming every `entryAlreadyExists` means "the prior command succeeded."

### 8.4. After a Write Timeout, Outcome May Be Uncertain

If the connection drops after sending `bind`, `modify`, or `modifyDN`, the server **may have completed the operation** even though the client never received acknowledgment. The API should convey the uncertain state and advise checking state per system workflow. Do not automatically attach `Retry-After` or blindly retry writes without idempotency/state reconciliation. Conversely, many read operations can be retried within defined limits.

## 9. Testing Error Contracts and Leak Prevention

### 9.1. Unit Test: Invalid Input Never Calls LDAP

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonDirectoryGatewayTest {
    @Test
    void invalidUidRejectedBeforeIo() {
        LdapTemplate template = mock(LdapTemplate.class);
        var gateway = new PersonDirectoryGateway(template);

        assertThrows(InvalidPersonInput.class, () ->
                gateway.create(
                        new PersonDirectoryGateway.NewPerson(
                                "alice,ou=admins", "Alice", "Nguyen")));

        verifyNoInteractions(template);
    }
}
```

### 9.2. Unit Test: LDAP Exceptions Map to Stable Codes

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryExceptionMappingTest {
    @Test
    void duplicateDnMapsToConflictAndPreservesCause() {
        LdapTemplate template = mock(LdapTemplate.class);
        var ldapCause = new NameAlreadyBoundException(
                "Simulated internal message: dc=secret,dc=internal");
        doThrow(ldapCause).when(template).bind(
                any(Name.class), isNull(), any(Attributes.class));

        var gateway = new PersonDirectoryGateway(template);
        DirectoryFailure failure = assertThrows(
                DirectoryFailure.class,
                () -> gateway.create(
                        new PersonDirectoryGateway.NewPerson(
                                "alice", "Alice", "Nguyen")));

        assertEquals(DirectoryErrorCode.ENTRY_CONFLICT, failure.code());
        assertSame(ldapCause, failure.getCause());
    }
}
```

The test above only verifies that the **adapter** retains the cause and produces the right error code. Test the web layer separately to guarantee causes, DNs, and raw messages **never appear in JSON**. A correct domain error code still becomes a security bug if a handler returns `failure.getCause().getMessage()`.

### 9.3. Testing the Handler with Exceptions Containing Fake Sensitive Data

Within the handler's package, you can directly inspect the `ProblemDetail` produced from a mapped failure:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;

class DirectoryApiExceptionHandlerTest {
    @Test
    void rawLdapMessageNeverAppearsInPublicError() {
        var handler = new DirectoryApiExceptionHandler();
        var request = new MockHttpServletRequest();
        request.setAttribute("verifiedRequestId", "req-test-42");

        var cause = new IllegalStateException(
                "ldaps://secret.internal:636 "
                    + "cn=service,dc=internal,dc=example");
        var failure = new DirectoryFailure(
                DirectoryErrorCode.DIRECTORY_PERMISSION_FAILURE, cause);

        var response = handler.directory(failure, request);
        var body = response.getBody();

        assertEquals(HttpStatus.INTERNAL_SERVER_ERROR,
                response.getStatusCode());
        assertEquals("DIRECTORY_OPERATION_FAILED",
                body.getProperties().get("code"));
        assertEquals("req-test-42",
                body.getProperties().get("requestId"));
        assertFalse(body.getDetail().contains("secret.internal"));
        assertFalse(body.getDetail().contains("cn=service"));
        assertTrue(body.getDetail().contains("processing the request"));
    }
}
```

In full `MockMvc` tests, verify the **actual serialized JSON** and headers, not just `getDetail()`: every field in the body (including extensions) must be free of hostnames, DNs, filters, or fake secrets. Also assert `Content-Type` and HTTP status.

### 9.4. Recommended Test Matrix

| Scenario | Expected API Response | Evidence to Verify |
| --- | --- | --- |
| Malformed `uid` | `400 INPUT_INVALID` | Zero LDAP I/O; does not echo sensitive input |
| Request missing `sn` | `400 INPUT_INVALID` | Only safe field name/reason |
| Duplicate DN create when disclosure permitted | `409 ENTRY_CONFLICT` | No DN or raw diagnostics in response |
| Mapper builds schema-invalid entry | `500 DIRECTORY_OPERATION_FAILED` externally | Internal logs may capture cause code; response stays neutral |
| Wrong service account bind | Internal operational error | Never returns 401 asking client to change password |
| Service account lacks LDAP permission | Internal operational error | Never turns into caller HTTP 403 |
| Directory disconnected / TLS failure | `503 DIRECTORY_UNAVAILABLE` if classified | Never exposes hostname, port, truststore |
| Search succeeds with 0 results | Empty/404 per API | Does not fabricate `noSuchObject` error |
| Timeout after write request | Uncertain state | Does not promise rollback; avoids blind retry |
| Account unauthorized to learn entry existence | Neutral response | No enumeration via error code or timing |
| Error with cause containing `ldaps://...` or `dc=internal` | JSON omits those strings | Verify serialized body in web tests |

## 10. Pre-Release Checklist

- [ ] Defined a stable API error code set independent of LDAP providers and exception names.
- [ ] Separated pre-I/O input/domain validation from post-I/O directory errors.
- [ ] Determined HTTP statuses from **operation context and caller authorization**.
- [ ] Separated user login bind errors from technical service account bind errors.
- [ ] Stripped or suppressed exception messages, DNs, filters, LDAP URLs, bind DNs, stack traces, and sensitive data before responses.
- [ ] Returned only allowlisted field names and API-controlled reasons; never returned `rejectedValue`.
- [ ] Used `ProblemDetail` or a consistent error JSON schema; extension fields have stable semantics.
- [ ] Used trace IDs generated by trusted middleware and sanitized data written to logs.
- [ ] Avoided disclosing account/entry existence on sensitive endpoints.
- [ ] Never assumed write timeouts imply rollback; avoided uncontrolled retries.
- [ ] Monitored failures internally by code/operation/correlation ID, protecting and restricting logs that retain causes.
- [ ] Tested adapter exception mapping, JSON handler output, and integration against target directory schema/ACLs.

**Key takeaway:** LDAP exceptions are a source of **technical diagnostics**; API errors are a **communication and security contract** with clients. Spring LDAP connects to the directory, while the application must actively classify root causes, error codes, and safe messages. A well-designed error response tells callers what to do next without revealing DNs, search filters, service accounts, TLS setup, or internal directory details.
