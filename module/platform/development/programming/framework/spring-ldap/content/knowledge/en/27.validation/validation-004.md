# Distinguishing Input Errors from Directory Errors

In an application using **Spring LDAP**, an unsuccessful operation can stem from invalid user data, a violated business rule, an LDAP schema rejection, insufficient service account permissions, or an unreachable server. If every failure is turned into a generic "invalid data" message, users will not know what to fix, and operations teams will struggle to diagnose the real issue.

This lesson belongs to the **Validation** chapter of the **SPRING_LDAP** module and focuses on **distinguishing input errors from directory errors** when using `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM. Examples assume an application managing users under base DN `dc=example,dc=org`, using branch `ou=people` and object class `inetOrgPerson`. The Java examples illustrate Spring LDAP with Java 17+ and do not replace the schema rules or access policies of a specific LDAP server.

## 1. Two Questions to Answer When an Error Occurs

Do not only ask "what is the exception name?". Separate two questions:

1. **Where was the error detected?** Before the network call in the application (input/domain validation), or after the call at the LDAP server / transport layer (directory failure)?
2. **Who can fix the error?** Must the API caller fix the request; must developers fix the mapping/schema profile; must administrators fix ACLs/configuration; or must the system wait for the directory to recover?

These two axes **do not completely overlap**. For instance, the server returning `objectClassViolation` is an **error detected at the directory**, yet the root cause might be the application omitting `sn` when building the entry. Similarly, the server returning `invalidCredentials` can mean a user entered the wrong password **in a login flow**, or the service account password is misconfigured **in a directory access flow**.

| Scenario | Where Detected | Root Cause to Analyze | Appropriate Action |
| --- | --- | --- | --- |
| `uid` empty or contains forbidden characters | Application | Input violates API contract | Return error with field name, do not call LDAP |
| Request-supplied DN outside allowed branch | Application | Violates operation scope policy | Reject before I/O; do not accept arbitrary DNs |
| Creating `inetOrgPerson` missing `sn` | Application if validator suffices; otherwise server | Schema/profile contract error | Block early; if caught by server, review entry-building code |
| Target DN already exists | LDAP server | Directory state or duplicate creation request | Handle conflict or idempotency per business rules |
| Service account denied write permission | LDAP server | ACL/authorization policy | Investigate permissions/config; do not ask client to fix `cn` |
| TLS connection error or directory timeout | Connection/server | Infrastructure, certificate, network, or load | Log/monitor; handle transient dependency failure |

**Principle:** LDAP result codes describe what the server observed; errors returned to end users should be based on **operation context** and **actionable root cause**, not mechanically derived from an exception string.

## 2. Processing Flow: Fail Fast Locally, Then Classify Directory Responses

A user creation flow should look like this:

```mermaid
flowchart TD
    A["Receive user creation request"] --> B{"Valid input?"}
    B -- "No" --> C["InputError: fix field / format"]
    B -- "Yes" --> D{"Satisfies business rules?"}
    D -- "No" --> E["BusinessError: fix request or state"]
    D -- "Yes" --> F["Build DN + objectClass + Attributes"]
    F --> G["LdapTemplate.bind / LdapClient / ODM"]
    G --> H{"Directory outcome"}
    H -- "Success" --> I["Done"]
    H -- "Duplicate DN" --> J["Conflict per business rules"]
    H -- "Schema / ACL" --> K["Investigate profile or permissions"]
    H -- "Connection / timeout" --> L["DirectoryUnavailable or uncertain state"]
```

An **input error** is an error the application's contract can identify **before** the LDAP call. Once the request is dispatched, errors originating from the server, network, or response decoding are captured at the **directory adapter boundary**. The service then assigns business meaning to the failure: for example, an "already exists" error may be returned as a creation conflict, whereas a schema error usually requires developer investigation.

### 2.1. What Does Input Validation Cover?

For an `inetOrgPerson` creation API, local checks might include:

- `uid`, `cn`, and `sn` must be present; length limits and character sets are policies defined by the API.
- Only allow creating users under `ou=people`; the application builds the DN itself using `LdapNameBuilder`.
- `cn` and `sn` must be prepared for the `person` schema; `uid` serves as the RDN per application policy.
- If `mail` is present, it must match format and business domain rules.
- Prevent requests from submitting `objectClass`, arbitrary attribute names, or privileged attributes such as `userPassword` when the endpoint is not meant for that operation.
- When searching, filter values must go through a filter-building API; never concatenate LDAP filter expressions from raw input.

This layer can use Jakarta Bean Validation (`@NotBlank`, `@Size`, `@Pattern`, `@Email`) alongside business validators. **Passing Bean Validation does not guarantee the server will accept the entry**: LDAP schema, ACLs, existing DNs, and concurrent contention are still evaluated afterward.

### 2.2. When Is a Directory Error Not an Input Error?

For example, a valid request asks to create `uid=alice`, but another thread created that entry first. The application cannot guarantee conflict avoidance merely by calling `lookup` before `bind`: two threads can both observe "does not exist" and both attempt to write. This is a **directory state conflict**, not a `uid` formatting error.

Similarly, the server may return a schema violation even though `cn`/`sn` passed local validation: the directory may have an extended schema or the application may have selected the wrong object classes. Do not return "user entered an invalid name" when the evidence points to **application profile drift against the deployed schema**.

## 3. Common LDAP Result Codes and How to Interpret Them

LDAP defines standardized **result codes** for operation responses. Spring LDAP typically translates JNDI/LDAP exceptions into corresponding runtime exceptions; exact exception names and detectability can depend on library version, JNDI provider, server implementation, and how the adapter inspects root causes.

| LDAP result code | Numeric Code | Typical Meaning | Primary Application Classification |
| --- | ---: | --- | --- |
| `invalidDNSyntax` | 34 | DN sent to server has invalid syntax | Bug in DN construction if API validates inputs; check input path if DNs are directly accepted |
| `objectClassViolation` | 65 | Missing MUST, wrong class, or attribute disallowed by schema | Schema profile or entry data mismatch; investigate before blaming the client |
| `constraintViolation` | 19 | Violation of a server-enforced constraint | Inspect specific constraint; may be server policy or data issue |
| `entryAlreadyExists` | 68 | Target DN being created already exists | State conflict; consider HTTP 409 for creation APIs |
| `noSuchObject` | 32 | Target entry or required ancestor does not exist | For lookups, may mean not found; for creation, may indicate missing parent or misconfiguration |
| `insufficientAccessRights` | 50 | LDAP identity lacks permission for the operation | ACL/identity issue; typically a service config bug if binding with a technical account |
| `invalidCredentials` | 49 | Bind rejected | End-user login: authentication failure; service account bind: internal credential/config failure |
| `timeLimitExceeded` | 3 | Server-side time limit exceeded | Query/quota/load issue; do not automatically label as bad input |
| `sizeLimitExceeded` | 4 | Result count limit exceeded | Search/paging design or server policy; partial results may have been returned |
| `busy` / `unavailable` | 51 / 52 | Server busy or unavailable | Dependency/infrastructure error; evaluate retryability |
| `unwillingToPerform` | 53 | Server refuses to execute by policy | Requires specific context; do not default to bad request |

**Note:** `noSuchObject` does not necessarily appear when a search query returns **0 entries**. A successful search yielding an empty list is different from querying a non-existent search base or hitting an LDAP error. When `LdapTemplate.search(...)` returns an empty list, the service should interpret it per business semantics rather than fabricating a directory exception.

### 3.1. One Result Code Can Map to Different API Responses

The `invalidCredentials` case illustrates this most clearly:

```text
POST /login
  -> attempt bind with user identity
  -> LDAP invalidCredentials
  -> user authentication failure (e.g., HTTP 401)

POST /users
  -> service uses application account to bind to LDAP
  -> LDAP invalidCredentials
  -> service credential/configuration issue
     (do not return 401 asking the client to re-enter the service's LDAP password)
```

Classification rules must know **which LDAP identity is being used**, the purpose of the operation, and the API contract. This is especially important when Spring Security or LDAP login flows use per-user binds, while entry CRUD uses a separate service account.

## 4. Designing Application Error Codes: Clear Ownership, No Data Leaks

A helpful practice is defining **business-stable error categories** instead of letting controllers depend directly on numerous LDAP library exceptions:

| Application Error Category | Example Condition | Who Handles Next? | Automatic Retryability |
| --- | --- | --- | --- |
| `INPUT_INVALID` | Malformed `uid`, blank `sn` | Client fixes request | No, if request unchanged |
| `BUSINESS_RULE_VIOLATION` | Email outside allowed domain | Client/business logic | No, if condition unchanged |
| `ENTRY_CONFLICT` | Create hits existing DN | Client or idempotency logic | Do not retry blindly |
| `ENTRY_NOT_FOUND` | API tries to modify/delete a missing entry | Client or business orchestration | Per operation contract |
| `DIRECTORY_SCHEMA_MISMATCH` | LDAP rejects service-built object classes/attributes | Developers/operations | Do not retry with identical payload |
| `DIRECTORY_PERMISSION_DENIED` | Service account lacks write permission | Operations/ACL | Do not retry until permissions change |
| `DIRECTORY_UNAVAILABLE` | Connection/TLS/server busy | Infrastructure/orchestration | Conditional; be especially cautious with writes |
| `DIRECTORY_OPERATION_FAILED` | Unclassified directory error | Operations | Only after understanding the error |

These categories can be represented as an enum, sealed type, or application exceptions. More important than class names is preserving the **root cause** for internal logs alongside a **stable error code** for the API and a **safe message** for users.

Example input error payload:

```json
{
  "code": "INPUT_INVALID",
  "message": "Invalid user information",
  "fieldErrors": [
    { "field": "uid", "message": "Only letters, digits, dots, underscores, and hyphens are allowed" }
  ]
}
```

Example payload when the directory is temporarily unreachable:

```json
{
  "code": "DIRECTORY_UNAVAILABLE",
  "message": "Unable to process the request right now",
  "correlationId": "req-7c21"
}
```

The `correlationId` value above is purely illustrative: the application should generate or propagate its own trace ID rather than extracting it from LDAP error messages. Never send `exception.getMessage()` verbatim to the client, as it may expose DNs, hostnames, bind details, filters, or sensitive internals.

## 5. Java Example: Separating Pre-I/O Validation from LDAP Error Classification

The following example demonstrates a user **creation** API. The limit values are solely **sample application policies**, not universal LDAP rules. Assume `ContextSource` already has base `dc=example,dc=org` and the `ou=people` entry exists.

```java
import java.util.regex.Pattern;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NamingException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectoryService {
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record NewPerson(String uid, String cn, String sn) {}

    public enum FailureKind {
        ENTRY_CONFLICT,
        DIRECTORY_SCHEMA_MISMATCH,
        DIRECTORY_PERMISSION_DENIED,
        DIRECTORY_UNAVAILABLE,
        DIRECTORY_OPERATION_FAILED
    }

    public static final class DirectoryFailure extends RuntimeException {
        private final FailureKind kind;

        public DirectoryFailure(FailureKind kind, Throwable cause) {
            super(kind.name(), cause);
            this.kind = kind;
        }

        public FailureKind kind() {
            return kind;
        }
    }

    public void create(NewPerson input) {
        // Input validation and entry preparation run before any network call.
        validateInput(input);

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
            ldapTemplate.bind(relativeDn, null, attrs);
        } catch (NameAlreadyBoundException ex) {
            throw new DirectoryFailure(FailureKind.ENTRY_CONFLICT, ex);
        } catch (SchemaViolationException ex) {
            throw new DirectoryFailure(
                    FailureKind.DIRECTORY_SCHEMA_MISMATCH, ex);
        } catch (NoPermissionException ex) {
            throw new DirectoryFailure(
                    FailureKind.DIRECTORY_PERMISSION_DENIED, ex);
        } catch (CommunicationException ex) {
            throw new DirectoryFailure(
                    FailureKind.DIRECTORY_UNAVAILABLE, ex);
        } catch (NamingException ex) {
            // Remaining LDAP errors: log/monitor and classify further.
            throw new DirectoryFailure(
                    FailureKind.DIRECTORY_OPERATION_FAILED, ex);
        }
    }

    private static void validateInput(NewPerson input) {
        if (input == null || input.uid() == null
                || !UID.matcher(input.uid()).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }
        requireText(input.cn(), "cn", 128);
        requireText(input.sn(), "sn", 128);
    }

    private static void requireText(
            String value, String field, int maxLength) {
        if (value == null || value.isBlank() || value.length() > maxLength
                || value.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(field + " is invalid");
        }
    }
}
```

This example produces three distinct outcomes:

1. `uid="alice,ou=admins"`: `validateInput` throws `IllegalArgumentException` **before calling `LdapTemplate`**; this is an input error under the API's naming policy.
2. `uid="alice"` already exists: the request may be completely valid, yet `bind` is rejected by the directory; the service translates it into `ENTRY_CONFLICT`.
3. Same valid request, but the service lacks write permission: `NoPermissionException` becomes `DIRECTORY_PERMISSION_DENIED`; the caller cannot fix `uid` to resolve an ACL issue.

**Technical boundary:** The `catch` list illustrates commonly used Spring LDAP exceptions; during implementation, verify your Spring LDAP version, JNDI provider, and how exceptions are translated in your actual environment. Some connection/TLS/timeout errors may be wrapped in different exception types or occur while acquiring a connection; do not assume `CommunicationException` covers every infrastructure failure.

### 5.1. When Input Errors Are Caught Late at the Server

Not every server-returned error is an infrastructure failure. For example, an adapter sending a malformed DN due to string concatenation or omitting `sn` due to a buggy mapper leads to `invalidDNSyntax` or `objectClassViolation`. The right handling is:

- Capture the error at the **directory boundary**, preserving the original cause for analysis.
- Compare the payload constructed by the application against the input contract and the server's real schema.
- If the caller actually supplied that data and the error is fixable, map it to a business validation error with **sanitized** field details.
- If caused by a mapper, object class profile, or configuration bug, classify it as an **integration error** rather than blaming the user.

This is another reason to maintain **integration tests** verifying that entries built by the application are compatible with the deployed directory schema.

## 6. Context-Aware Mapping to HTTP/API Statuses

The following table is a **guideline**, not a mandatory standard for every product. APIs must choose status codes based on contract, security, and whether entry existence can be disclosed.

| Domain/API Error | Typical HTTP Status | Notes |
| --- | --- | --- |
| `INPUT_INVALID` | `400 Bad Request` or `422 Unprocessable Content` | Pick one consistent convention; return field errors if safe |
| `BUSINESS_RULE_VIOLATION` | `409 Conflict` or `422` depending on rule | State-dependent violations often fit 409 |
| `ENTRY_CONFLICT` on create | `409 Conflict` | Do not silently overwrite; watch out for entry-existence enumeration |
| Target entry missing | `404 Not Found` | Only when caller is authorized to know; empty search is not necessarily 404 |
| End-user authentication failed | `401 Unauthorized` | In login flows, avoid detailed messages like "user does not exist" |
| Technical account rejected by LDAP | `500` or `503`, depending on cause | Do not blindly return 401/403 to the client when the issue is service permissions/config |
| Schema mismatch from mapper or config | `500 Internal Server Error` | Monitor and fix integration; discourage retrying the exact same payload |
| Directory temporarily unavailable | `503 Service Unavailable` | Recommend retry only when operation and state permit |
| Timeout or uncertain write result | `503`/`504` depending on gateway design | Must account for the possibility that the server already executed the write |

For example, HTTP `403 Forbidden` from an endpoint typically indicates the **API caller** lacks authorization. LDAP `insufficientAccessRights`, however, can happen on a **service account** with misconfigured ACLs. These are two different identities; directly translating LDAP 50 into HTTP 403 can mislead users and leak internal permission details.

### 6.1. Keep the API Layer Dependent Only on Application Error Codes

Components can be structured as follows:

```text
HTTP / Message Consumer
  -> DTO + Input Validation
  -> Business Service
  -> Directory Adapter (Spring LDAP)
       -> map exception/result code to stable domain error
  -> API Exception Handler
       -> map per HTTP contract + safe message
```

Controllers do not need to know DN/JNDI details or provider exception class names. Conversely, the adapter should not dictate a single HTTP status because the same LDAP error can surface across endpoints with different semantics.

## 7. Retries, Timeouts, and Uncertain Write States

**A transient directory error does not mean every operation can be retried.** Distinguish reads from writes:

- **Search/lookup**: can generally be retried on transient network failures if within timeout, paging, and load policies; note that results may change between reads.
- **Create via `bind`**: after a timeout, the server may **have already created the entry** while the response was lost. Retrying the exact same operation can return `entryAlreadyExists`; that alone does not prove the existing entry was created by the same request.
- **Modify/Delete/ModifyDN**: after a connection drop, completion status may be unknown; repeating the operation can have unintended effects, especially with multi-valued attribute changes or renames.
- **Schema violation / ACL denied / invalid input**: retrying with the same data will usually fail again unless the underlying cause changes.

For critical write operations, design **business-level idempotency**: use a request identifier, check post-error state under proper authorization, or use synchronization mechanisms supported by the directory. A `lookup` after a timeout only helps **reconcile state**—it does not automatically prove repeating the write is safe in every scenario.

### 7.1. Connection Pooling and TLS Affect Diagnostics

Spring LDAP can combine `ContextSource` with TLS and connection pooling. When an error occurs:

- Determine whether the exception occurred **before bind**, while borrowing a connection, or during the actual LDAP call.
- Certificate errors, hostname verification failures, TLS handshake failures, or truststore issues are connection/security problems, not an invalid user `cn` attribute.
- Closed connections, pool exhaustion, or server failover can cause transient errors and also leave **write outcomes uncertain**.
- Never disable certificate/TLS verification as a "quick fix" for directory errors; doing so alters the connection security model.

## 8. Logging, Observability, and Protecting Sensitive Data

The application needs enough diagnostic detail to analyze root causes without logging sensitive data. A safe log structure might include:

```json
{
  "event": "ldap.operation.failed",
  "operation": "createPerson",
  "failureKind": "DIRECTORY_SCHEMA_MISMATCH",
  "ldapResultCode": 65,
  "correlationId": "req-7c21",
  "retryable": false
}
```

These fields are examples; no automatic API guarantees `ldapResultCode` is always extractable across all versions. When a reliable result code cannot be extracted, record the exception type and sanitized diagnostics instead of guessing a numeric code.

Do not log passwords, bind secrets, raw requests containing PII, or expose LDAP messages containing DNs, filters, hosts, and ACL details externally. For `invalidCredentials` in login flows, messages should remain neutral to avoid disclosing whether an account exists. Use `correlationId` to link client errors with server logs; track error rates by `failureKind` to distinguish spikes in bad input from a directory outage.

## 9. Testing Separation of Input Errors and Directory Errors

### 9.1. Unit Test: Invalid Input Never Touches LDAP

An essential test proves that data validation runs **before I/O**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonDirectoryServiceTest {
    @Test
    void invalidUidDoesNotTouchLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new PersonDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(new PersonDirectoryService.NewPerson(
                        "alice,ou=admins", "Alice", "Nguyen")));

        verifyNoInteractions(template);
    }

    @Test
    void missingSurnameDoesNotTouchLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new PersonDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(new PersonDirectoryService.NewPerson(
                        "alice", "Alice", "")));

        verifyNoInteractions(template);
    }
}
```

### 9.2. Testing the Adapter and Exception Mapping

With a mocked `LdapTemplate`, you can simulate `bind` being rejected for a duplicate DN and verify the service returns the **right business failure kind**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryErrorMappingTest {
    @Test
    void existingDnBecomesConflict() {
        LdapTemplate template = mock(LdapTemplate.class);
        doThrow(new NameAlreadyBoundException("already exists"))
                .when(template)
                .bind(any(Name.class), isNull(), any(Attributes.class));

        var service = new PersonDirectoryService(template);
        var failure = assertThrows(
                PersonDirectoryService.DirectoryFailure.class,
                () -> service.create(
                        new PersonDirectoryService.NewPerson(
                                "alice", "Alice", "Nguyen")));

        assertEquals(
                PersonDirectoryService.FailureKind.ENTRY_CONFLICT,
                failure.kind());
    }
}
```

With a separate adapter abstraction, you can fake a `DirectoryWriter` instead of mocking `LdapTemplate` directly. The goal remains verifying that **an LDAP exception preserves its cause and maps to the exact application error**, without being confused with input validation.

### 9.3. Comprehensive Test Scenario Table

| Test Case | Expected Result | Test Type |
| --- | --- | --- |
| Invalid `uid`, blank `sn` | Input error; 0 calls to `LdapTemplate` | Unit |
| Valid DN built from `uid`, complete object classes | `bind` call receives expected DN and attributes | Unit/adapter |
| Server rejects due to duplicate DN | `ENTRY_CONFLICT`, cause preserved | Mock adapter + integration |
| Server rejects due to missing schema MUST | Classified as schema mismatch, not disguised as "wrong password" | Integration with real schema |
| Service bind uses wrong credentials | Service config/auth error, not user HTTP 401 | Integration/config |
| LDAP ACL denies write | `DIRECTORY_PERMISSION_DENIED`, not attributed to input | Integration with test account |
| Server unavailable before request sent | Recorded as transient directory error | Integration/fault injection |
| Server completes create but response lost | Handled as uncertain state, avoids blind write retry | Integration/fault injection |
| Search succeeds with no entries | Empty result, handled per endpoint semantics | Unit + integration |
| Search base does not exist | Distinguishes `noSuchObject` from empty search result | Integration |

Integration tests use a dedicated directory, dummy data, and appropriately scoped accounts. Do not intentionally disrupt or test broken ACLs/schemas against production LDAP. To test network failures, use an isolated environment and suitable fault injection tools.

## 10. Workflow for Diagnosing a Real LDAP Error

Suppose the user creation API fails with `objectClassViolation`:

1. **Identify operation and identity:** Is the API performing `bind` to create an entry or `modify`? Is the LDAP account a service account or an end user?
2. **Check input validation:** Were `uid`, `cn`, `sn`, and business rules validated before constructing `Attributes`?
3. **Inspect the actual payload sent:** Is the DN relative to `ContextSource` in the right branch? Do object classes match the inheritance chain? Is `cn`/`sn` missing, an out-of-schema attribute added, or multiplicity wrong?
4. **Compare against server schema:** Does the directory have additional rules, auxiliary classes, DIT content rules, or custom schema extensions?
5. **Classify root cause:** If the mapper failed to populate a MUST field, fix the application; if the request is allowed to supply a field that broke rules, update validation and messaging; if the server schema changed, coordinate with operations and update the profile.
6. **Add regression tests:** Unit tests for validation and integration tests against the matching LDAP schema to prevent recurrence.

If the error is `insufficientAccessRights` or a TLS handshake failure, pivot diagnostics to identity, ACLs, truststore, and connectivity. Tweaking the `uid` regex will not solve those issues.

## 11. Pre-Production Checklist

- [ ] Distinguished **input errors detected in the application** from **errors returned by the directory/connection**.
- [ ] Always considered **context and ownership**, not merely exception names or LDAP result codes.
- [ ] Validated DNs, attributes, object class profiles, and business rules before I/O.
- [ ] Separated the Spring LDAP adapter from the HTTP/message API error-mapping layer.
- [ ] Defined stable application error categories while preserving internal causes for diagnostics.
- [ ] Explicitly separated user login failures from service account bind failures.
- [ ] Never translated LDAP 50 directly to HTTP 403 when the ACL failure belongs to the technical service account.
- [ ] Never treated empty searches as `noSuchObject`; never assumed schema violations are always user errors.
- [ ] Avoided blind write retries after timeouts; defined handling for uncertain write outcomes.
- [ ] Monitored connection, TLS, pooling, and directory unavailable errors in operations.
- [ ] Never returned raw LDAP error messages or logged sensitive information.
- [ ] Added unit tests stopping before I/O, exception mapping tests, and integration tests with real schemas/ACLs.

**Key takeaway:** Input validation decides whether a request satisfies the contract published by the application. Directory validation and directory errors reflect schema, permissions, directory state, and connectivity at execution time. Spring LDAP connects the application to the directory, while **accurately translating errors into root causes and corrective actions** is the responsibility of service and API design.
