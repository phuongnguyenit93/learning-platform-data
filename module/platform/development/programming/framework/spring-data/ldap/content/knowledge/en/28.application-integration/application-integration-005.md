# Mapping LDAP Errors to Business Outcomes

## Lesson Objectives

In **SPRING_DATA_LDAP**, a Java application can read, search, and update a directory using a **Spring Data LDAP repository** or **`LdapTemplate`**. A directory is organized hierarchically by **DN**, where every entry obeys an **`objectClass`** and schema; queries are affected by the base DN, LDAP filter, bind account permissions, and connection state. Therefore, when an operation fails, a technical exception does not always carry the same business meaning.

For example, the exact same LDAP error **noSuchObject (32)** can mean two very different things: updating a user that has already been deleted, or attempting to create a user under an unconfigured **`ou=people`** branch. The first case may be **USER_NOT_FOUND**; the second is a **directory deployment error**, not an end-user mistake.

This lesson belongs to the **Application Integration** chapter and focuses on turning errors from **LDAP/JNDI/Spring LDAP** into **stable business outcomes**, and then into appropriate HTTP/API responses, job outcomes, or events. After this lesson, you will be able to:

- Distinguish **LDAP result codes**, **Spring LDAP exceptions**, **domain errors**, and **HTTP status codes**.
- Map common codes such as **32, 49, 50, 65, 68, 19, 21, 3, 4, 51, and 52** according to **operation type**.
- Design a **gateway/adapter** layer that hides infrastructure exceptions and returns stable error codes.
- Build REST APIs using **ProblemDetail** without exposing bind DNs, passwords, LDAP diagnostics, or sensitive account existence.
- Distinguish valid empty results, failed writes, incomplete results, and retryable errors.
- Test the translator with unit tests and verify against a real LDAP directory, including TLS, ACLs, schema, and update conflicts.

## 1. Why Not Return Raw LDAP Exceptions to Clients?

Consider the API:

~~~http
PATCH /api/directory/users/an/email
Content-Type: application/json

{"email":"an@example.org"}
~~~

In Java code, the operation might invoke:

~~~java
ldapTemplate.modifyAttributes(
    userDn,
    modificationItems
);
~~~

Different failure scenarios require different outcomes:

| Real Scenario | Observed in LDAP / Spring LDAP | What the Client Should Know |
| --- | --- | --- |
| User **an** was already deleted | **noSuchObject (32)**, typically becoming **NameNotFoundException** | Target object to update does not exist |
| Service account lacks permission to edit email | **insufficientAccessRights (50)** | Service has a configuration/permission error; do not immediately blame the end user |
| Field violates schema | **objectClassViolation (65)** or syntax/constraint error | Check validation, schema, and application configuration |
| LDAP server unresponsive | Connection error or **unavailable (52)** | Backend dependency temporarily unavailable |
| Filter matches 0 entries | Search succeeds and returns an empty list | No matching records; **not an exception** |

If the controller simply does **catch (Exception) → HTTP 500**, clients cannot distinguish fixable request mistakes from operational outages. If it simply does **catch (NamingException) → HTTP 400**, the application blames the client even when a CA certificate expired, the service bind password is wrong, or the LDAP server is down.

**The goal is a business-oriented error contract**, not a mechanical 1-to-1 mapping from every LDAP code to a fixed HTTP status.

## 2. Four Layers to Separate

~~~mermaid
flowchart TD
    A["LDAP server / connection: result code, TLS, referral"] --> B["JNDI + Spring LDAP: runtime exception"]
    B --> C["Directory gateway: map by operation and context"]
    C --> D["Service/domain: stable business error codes"]
    D --> E["Output adapter: HTTP ProblemDetail / job outcome / event"]
    E --> F["Client: handle by error code and contract"]
~~~

**Layer 1 — LDAP protocol.** An LDAP server can return a **resultCode** along with a **diagnosticMessage** in an LDAP response; some connection/TLS errors happen **before any LDAP response is received**, leaving no server resultCode to inspect.

**Layer 2 — JNDI / Spring LDAP.** JNDI generally represents errors via subclasses of **javax.naming.NamingException**. Spring LDAP translates them into a **runtime exception** hierarchy under **org.springframework.ldap**, freeing application code from declaring every checked exception. Exact exception names and outer wrappers can vary across APIs, Spring Data repositories, libraries, or JDK versions.

**Layer 3 — Application gateway.** This layer knows whether it is executing **CREATE_USER**, **UPDATE_EMAIL**, **REMOVE_MEMBER**, or **SEARCH_USERS**. It evaluates the exception in context, maps it to a business code, and preserves the technical cause for internal logs.

**Layer 4 — Client communication.** REST can return **404/409/422/503/500** with machine-readable codes; a batch job can mark a record as **SKIPPED_ALREADY_EXISTS**; an event handler can retry or dead-letter. **Never put raw JNDI/Spring exception objects directly into a JSON response**.

### 2.1. Business Outcomes Should Outlast LDAP Messages

Example application-defined codes:

~~~text
DIRECTORY_USER_NOT_FOUND
DIRECTORY_USER_ALREADY_EXISTS
DIRECTORY_INPUT_INVALID
DIRECTORY_DEPENDENCY_UNAVAILABLE
DIRECTORY_CONFIGURATION_ERROR
DIRECTORY_WRITE_REJECTED
DIRECTORY_OPERATION_FAILED
~~~

These are **not standard LDAP error codes**. They are application codes, version-controlled and documented for consumers. If you migrate from OpenLDAP to Active Directory or switch from LdapTemplate to repositories, clients can continue handling the exact same set of codes.

## 3. LDAP Result Codes: Reference Map, Not a 1-to-1 Rule

| LDAP Code | Common Name | Typical Protocol Meaning | Context-Dependent Mapping Direction |
| --- | --- | --- | --- |
| **0** | success | Operation succeeded | Return success; search may return 0 entries |
| **3** | timeLimitExceeded | Server search time budget exhausted | Search result is **incomplete**; flag error/truncation; consider 503 |
| **4** | sizeLimitExceeded | Returned entry count exceeded limit | Do not treat returned set as complete; narrow query/paging |
| **8** | strongerAuthRequired | Server requires a stronger auth mechanism | Transport/authentication configuration issue |
| **10** | referral | Server points to another directory/naming context | Handle per referral policy and trusted endpoints |
| **16** | noSuchAttribute | Target attribute does not exist | Could be missing member, invalid request, or contract-defined no-op |
| **19** | constraintViolation | Directory constraint violated | Inspect policy/schema; do not assume client data is wrong |
| **20** | attributeOrValueExists | Attribute/value already exists | Conflict or idempotent success **only after verification** |
| **21** | invalidAttributeSyntax | Value violates attribute syntax | Validation or schema integration error |
| **32** | noSuchObject | Target DN or part of its path does not exist | UPDATE/LOOKUP may be 404; CREATE under bad parent may be 500 |
| **34** | invalidDNSyntax | Malformed request DN | Check DN construction; avoid string concatenation |
| **49** | invalidCredentials | Bind credentials rejected | User login: generic 401; service bind: dependency error |
| **50** | insufficientAccessRights | Bind identity lacks permission | Check who is binding; service account usually means infrastructure error |
| **51** | busy | Server is busy | Bounded retry may apply if operation is safe |
| **52** | unavailable | LDAP service unavailable | 503 / dependency unavailable |
| **53** | unwillingToPerform | Server refuses by policy | Inspect policy; do not guess the cause from this code alone |
| **65** | objectClassViolation | Entry violates objectClass/schema rules | Usually schema/mapping or validation error |
| **68** | entryAlreadyExists | DN already holds an entry | CREATE: 409 conflict unless idempotency rules apply |
| **80** | other | Other server error | Log diagnostics internally; client gets stable code |

These names and codes come from LDAP result codes in RFC 4511. Some libraries also define **client-local error codes** for network/TLS failures; do not confuse them with a resultCode actually received from an LDAP response. **diagnosticMessage is not a public contract**: servers may change wording, subcodes, or language without changing protocol semantics.

### 3.1. Common Spring LDAP Exceptions

| Spring LDAP Exception (**org.springframework.ldap** package) | Common Context |
| --- | --- |
| **NameNotFoundException** | Lookup/modify using a non-existent DN or wrong base/parent |
| **NameAlreadyBoundException** | Bind/create entry at an already-bound DN |
| **AuthenticationException** | LDAP bind failed |
| **NoPermissionException** | Current account lacks rights to perform the operation |
| **SchemaViolationException** | Schema/objectClass violation |
| **InvalidAttributeValueException** | Value fails attribute syntax/constraints |
| **CommunicationException** | Connection drop, network failure, or LDAP communication error |
| **ServiceUnavailableException** | Directory service unavailable |
| **SizeLimitExceededException / TimeLimitExceededException** | Search hit a limit; must not be treated as complete success |
| **PartialResultException** | Partial results/referral or server-dependent provider behavior |

**Do not treat this table as an absolute mapping across every server and operation.** JNDI may produce generic exceptions, Spring Data may wrap or translate exceptions, and TLS failures may sit deep inside the **root cause**. For accurate diagnosis, inspect **exception class + cause chain + LDAP result code when available + operation type**, rather than parsing a single message string.

## 4. Same LDAP Error, Two Different Business Outcomes

### 4.1. noSuchObject (32) in UPDATE vs. CREATE

When calling:

~~~java
ldapTemplate.modifyAttributes(
    personDn,
    modifications
);
~~~

if the service already knows **ou=people,dc=example,dc=org** exists and **personDn** was built from a valid UID, **NameNotFoundException** can be mapped to **DIRECTORY_USER_NOT_FOUND**.

However, when creating:

~~~java
ldapTemplate.bind(personDn, null, attributes);
~~~

if **ou=people** itself does not exist, **noSuchObject (32)** usually signals a **missing parent/container in the directory**, not "user does not exist" (which is expected before CREATE). The appropriate response is a configuration/infrastructure error plus an operator alert.

### 4.2. LDAP 49 in User Login vs. Service Bind

**Case A — a user logging in via LDAP bind.** If the application established secure TLS and tries binding with credentials the user just submitted, credential failure maps to **HTTP 401** with a generic message: "Invalid username or password." Never expose account lock details, whether the DN exists, or internal Active Directory subcodes externally.

**Case B — the application reading the directory with a service account.** Bind fails because the password for **uid=svc-reader** rotated and the app wasn't updated. This is **not an HTTP 401 for the API caller**; do not ask them to re-enter their password. Report a **directory dependency/configuration failure**, return 503 or 500 per system convention, and alert operations.

**Lesson:** LDAP code 49 alone is not enough to choose an HTTP status. You must consider **which identity LDAP is authenticating** and the **business context**.

### 4.3. LDAP 50: LDAP Rights Are Not HTTP 403

The LDAP server evaluates ACLs against the **bind identity** used for the operation. HTTP 403 makes sense only when **an authenticated application caller has had their permissions checked and is denied** by application policy.

If an HTTP user is an administrator holding **DIR_USER_WRITE** but the LDAP service account lost permission to write **mail** after an ACL change, LDAP result 50 is an **integration failure**, and the HTTP user should not be blamed with 403. Handle it as a dependency configuration incident, audit it, and alert.

### 4.4. LDAP 65/19/21: Client Error or Mapping Bug?

For example, creating an **inetOrgPerson** without **sn** violates the schema. If the request defines surname as required and the client omitted it, the application should **validate before calling LDAP** and return a stable 400/422 error. If the request supplied complete data but the gateway mapped the wrong objectClass, that is an **internal bug**, fitting 500 plus an alert.

Constraints differ across OpenLDAP, AD DS, or custom schemas. Never hardcode a rule that **every objectClassViolation is HTTP 422**; it may be a software deployment bug.

### 4.5. LDAP 68 and Idempotent CREATE

If a client creates **uid=an** twice, the server may return **entryAlreadyExists (68)**. The default outcome for a creation POST is **409 Conflict**.

If the system supports an **idempotency key**, a repeated call with the same key and identical payload can replay the stored result per contract. **Never blindly treat LDAP 68 as success**: the existing entry might belong to a different request or hold different data.

## 5. Designing a Business Error Contract

Before writing Java code, define **what counts as success**, **which errors the client can fix**, **which errors require operations**, and **which errors are retryable**.

| API Business Code | Short, Safe Description | Typical HTTP Status | Client Retry? |
| --- | --- | --- | --- |
| **DIRECTORY_USER_NOT_FOUND** | Target user to update does not exist | **404** | No, unless client rechecks state |
| **DIRECTORY_USER_ALREADY_EXISTS** | An entry with the requested identifier already exists | **409** | No; change identifier or reconcile |
| **DIRECTORY_INPUT_INVALID** | Request fails application contract validation | **400/422** | No; fix request |
| **DIRECTORY_DEPENDENCY_UNAVAILABLE** | Directory temporarily unable to serve requests | **503** | Conditional, with backoff and retry budget |
| **DIRECTORY_CONFIGURATION_ERROR** | Service bind/ACL/base/schema misconfigured | **500** or **503** per contract | Do not blindly retry; needs ops intervention |
| **DIRECTORY_WRITE_REJECTED** | Directory rejected write due to policy or schema | **500/422** depending on server vs. client fault | Do not blindly retry |
| **DIRECTORY_OPERATION_FAILED** | Unclassified directory error | **500** | No; investigate |

These HTTP statuses are **recommended design choices**, not mandatory statuses in the LDAP RFCs. Keep OpenAPI documentation, services, and consumers consistent. If using **RFC 9457 Problem Details**, always return a stable business error code so clients never have to parse localized prose in **detail**.

**Useful rule:** only disclose **USER_NOT_FOUND/USER_ALREADY_EXISTS** to callers authorized to learn whether an account exists. In login flows or sensitive identity lookups, use **uniform messages** to prevent account enumeration.

## 6. Cross-Layer Example: LDAP Gateway → Domain Errors → HTTP

Example uses Java 17+, Spring Boot 3 / Spring Framework 6, and Spring LDAP. The directory has suffix **dc=example,dc=org** and branch **ou=people**. The service account is granted permissions only within the appropriate business scope and connects over **LDAPS**.

### 6.1. Connection Configuration

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

This setup requires the CA in the JVM truststore and SAN hostname verification. Never disable TLS verification to work around **PKIX** or **SSLHandshakeException** errors. In production, separate **read-only** accounts from writer accounts and manage secrets via a secret manager or protected environment variables.

### 6.2. Defining Application Error Codes and Exceptions

~~~java
package org.example.directory;

public enum DirectoryErrorCode {
    USER_NOT_FOUND,
    USER_ALREADY_EXISTS,
    DEPENDENCY_UNAVAILABLE,
    CONFIGURATION_ERROR,
    WRITE_REJECTED,
    OPERATION_FAILED
}
~~~

~~~java
package org.example.directory;

public final class DirectoryFailure extends RuntimeException {
    private final DirectoryErrorCode code;

    public DirectoryFailure(
            DirectoryErrorCode code, Throwable cause) {
        super(code.name(), cause);
        this.code = code;
    }

    public DirectoryErrorCode code() {
        return code;
    }
}
~~~

~~~java
package org.example.directory;

public final class DirectoryInputException
        extends RuntimeException {
    public DirectoryInputException(String message) {
        super(message);
    }
}
~~~

Here, **DirectoryFailure** is an **application exception**, not from the Spring LDAP package. It keeps the **cause** for operations analysis while exposing only a stable **code** to the HTTP layer. **DirectoryInputException** is reserved for validating client-supplied input; avoid catching every **IllegalArgumentException** globally and defaulting to 400 (an internal programming bug can also throw IllegalArgumentException).

### 6.3. Gateway for CREATE and UPDATE

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryUserGateway {
    private final LdapTemplate ldapTemplate;

    public DirectoryUserGateway(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private enum Operation { CREATE, UPDATE }

    public void createUser(
            String uid, String commonName, String surname) {
        validateUid(uid);
        requireText(commonName, "commonName", 200);
        requireText(surname, "surname", 100);

        Name dn = userDn(uid);
        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", commonName);
        attrs.put("sn", surname);

        execute(Operation.CREATE,
                () -> ldapTemplate.bind(dn, null, attrs));
    }

    public void updateEmail(String uid, String email) {
        validateUid(uid);
        requireText(email, "email", 254);
        // Validate email format per product policy at the validation
        // layer; length check alone is insufficient.

        Name dn = userDn(uid);
        ModificationItem[] modifications = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", email))
        };
        execute(Operation.UPDATE,
                () -> ldapTemplate.modifyAttributes(dn, modifications));
    }

    private void execute(Operation operation, Runnable action) {
        try {
            action.run();
        } catch (org.springframework.ldap.NamingException ex) {
            throw translate(ex, operation);
        }
    }

    private DirectoryFailure translate(
            org.springframework.ldap.NamingException ex,
            Operation operation) {

        DirectoryErrorCode code;
        if (ex instanceof org.springframework.ldap.NameAlreadyBoundException
                && operation == Operation.CREATE) {
            code = DirectoryErrorCode.USER_ALREADY_EXISTS;

        } else if (ex instanceof org.springframework.ldap.NameNotFoundException
                && operation == Operation.UPDATE) {
            code = DirectoryErrorCode.USER_NOT_FOUND;

        } else if (ex instanceof org.springframework.ldap.CommunicationException
                || ex instanceof org.springframework.ldap.ServiceUnavailableException) {
            code = DirectoryErrorCode.DEPENDENCY_UNAVAILABLE;

        } else if (ex instanceof org.springframework.ldap.AuthenticationException
                || ex instanceof org.springframework.ldap.NoPermissionException) {
            // Here LDAP bind uses the service account, not
            // the HTTP caller's credentials.
            code = DirectoryErrorCode.CONFIGURATION_ERROR;

        } else if (ex instanceof org.springframework.ldap.SchemaViolationException
                || ex instanceof org.springframework.ldap.InvalidAttributeValueException) {
            code = DirectoryErrorCode.WRITE_REJECTED;

        } else if (ex instanceof org.springframework.ldap.NameNotFoundException) {
            // CREATE failed because the parent DN does not exist;
            // must not return USER_NOT_FOUND.
            code = DirectoryErrorCode.CONFIGURATION_ERROR;

        } else {
            code = DirectoryErrorCode.OPERATION_FAILED;
        }
        return new DirectoryFailure(code, ex);
    }

    private static Name userDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new DirectoryInputException("Invalid uid");
        }
    }

    private static void requireText(
            String value, String field, int maxLength) {
        if (value == null || value.isBlank()
                || value.length() > maxLength) {
            throw new DirectoryInputException(
                    field + " is invalid");
        }
    }
}
~~~

**Significance of the gateway pattern:**

1. **Keep Spring LDAP exception classes hidden from controllers.** Controllers only know **DirectoryInputException** and **DirectoryFailure**.
2. **Operation context decides how to interpret NameNotFoundException.** UPDATE can mean missing user; CREATE can mean missing parent.
3. **LDAP bind uses the service account.** Codes 49/50 are classified as configuration/permission failures rather than turning into 401/403 for the HTTP caller.
4. **`LdapNameBuilder`** builds DNs safely without concatenating UID strings. In this setup, the DN passed to the template is **uid=...,ou=people** relative to **dc=example,dc=org**.
5. **Schema still lives on the LDAP server.** CREATE requires **cn** and **sn** per the objectClass chain and an existing parent; the account must have adequate rights.
6. **WRITE_REJECTED** in this sample reflects a general integration error. In a real system, only map it to an invalid-input code once confirmed that caller data caused it, rather than guessing from the exception name alone.

This sample focuses on common exceptions. If the application adds retries, auditing, tracing, or receives exceptions through another wrapper layer, add translation right at the **gateway boundary** rather than catching **RuntimeException** and pretending every error came from LDAP.

### 6.4. Mapping to HTTP ProblemDetail

Spring Framework 6 provides **ProblemDetail**, well suited for structured error responses:

~~~java
package org.example.directory;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DirectoryErrorHandler {

    @ExceptionHandler(DirectoryInputException.class)
    public ResponseEntity<ProblemDetail> badInput(
            DirectoryInputException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Invalid request data");
        problem.setTitle("Invalid directory request");
        problem.setProperty("code", "DIRECTORY_INPUT_INVALID");
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(DirectoryFailure.class)
    public ResponseEntity<ProblemDetail> directoryFailure(
            DirectoryFailure ex) {

        HttpStatus status = switch (ex.code()) {
            case USER_NOT_FOUND -> HttpStatus.NOT_FOUND;
            case USER_ALREADY_EXISTS -> HttpStatus.CONFLICT;
            case DEPENDENCY_UNAVAILABLE -> HttpStatus.SERVICE_UNAVAILABLE;
            case CONFIGURATION_ERROR, WRITE_REJECTED, OPERATION_FAILED ->
                    HttpStatus.INTERNAL_SERVER_ERROR;
        };

        String publicCode = switch (ex.code()) {
            case USER_NOT_FOUND -> "DIRECTORY_USER_NOT_FOUND";
            case USER_ALREADY_EXISTS -> "DIRECTORY_USER_ALREADY_EXISTS";
            case DEPENDENCY_UNAVAILABLE ->
                    "DIRECTORY_DEPENDENCY_UNAVAILABLE";
            case CONFIGURATION_ERROR, WRITE_REJECTED, OPERATION_FAILED ->
                    "DIRECTORY_OPERATION_FAILED";
        };

        String detail = switch (ex.code()) {
            case USER_NOT_FOUND -> "User not found";
            case USER_ALREADY_EXISTS ->
                    "User identifier already exists";
            default -> "Unable to complete directory operation";
        };

        ProblemDetail problem =
                ProblemDetail.forStatusAndDetail(status, detail);
        problem.setTitle("Directory operation failed");
        problem.setProperty("code", publicCode);

        // Do not use ex.getMessage() or LDAP diagnostics
        // as public content.
        return ResponseEntity.status(status).body(problem);
    }
}
~~~

In this example, granular infrastructure failures such as bind configuration, ACLs, and schema errors are **collapsed into the public code DIRECTORY_OPERATION_FAILED**, minimizing internal detail exposure. Internal logs can record the fuller **DirectoryErrorCode**. Production systems should attach a **traceId/correlationId** to ProblemDetail if tracing is configured, rather than generating arbitrary strings.

Example response when creating an already existing UID:

~~~json
{
  "type": "about:blank",
  "title": "Directory operation failed",
  "status": 409,
  "detail": "User identifier already exists",
  "code": "DIRECTORY_USER_ALREADY_EXISTS"
}
~~~

This response is appropriate only when the caller is **authorized to know that the identifier already exists**. On public self-registration endpoints, consider non-disclosing responses and dedicated anti-enumeration protections.

### 6.5. A REST Controller Using the Gateway

~~~java
package org.example.directory;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/directory/users")
public class DirectoryUserController {

    private final DirectoryUserGateway gateway;

    public DirectoryUserController(DirectoryUserGateway gateway) {
        this.gateway = gateway;
    }

    public record CreateUserRequest(
            String uid, String commonName, String surname) {}

    public record EmailRequest(String email) {}

    @PostMapping
    public ResponseEntity<Void> create(
            @RequestBody CreateUserRequest request) {
        gateway.createUser(
                request.uid(), request.commonName(), request.surname());
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }

    @PatchMapping("/{uid}/email")
    public ResponseEntity<Void> changeEmail(
            @PathVariable String uid,
            @RequestBody EmailRequest request) {
        gateway.updateEmail(uid, request.email());
        return ResponseEntity.noContent().build();
    }
}
~~~

**This example controller does not yet include HTTP authentication/authorization.** In real integration, enforce Spring Security or gateway policies allowing only properly authorized callers to invoke CREATE/UPDATE, and handle CSRF appropriately per client type. **LDAP ACLs and HTTP permissions are two separate layers**: a service account having LDAP write rights does not mean every HTTP API caller has those rights.

Never expose a public POST for account provisioning without identity rules, approvals, and abuse protections.

## 7. Search and Lookup: Is Not Found Always an Error?

### 7.1. Successful List Search Returning Empty

~~~java
List<String> names = ldapTemplate.search(
        query().base("ou=people")
                .where("uid").is("unknown"),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

If an LDAP search executes successfully and no entries match, the result is normally an **empty list**. This is a valid business outcome: a search API can return **200 OK** with **items: []**.

Do not throw **USER_NOT_FOUND** whenever a list query matches nothing. Distinguishing **GET a specific resource** from **GET a filtered list** should be part of the API contract.

### 7.2. Looking Up a Valid DN Whose Entry Does Not Exist

When calling **`ldapTemplate.lookup(dn, mapper)`** to fetch a specific resource, **NameNotFoundException** usually maps to **404** once the base DN is verified. If clients pass an arbitrary DN, validate scope and permissions first rather than letting LDAP errors decide whether the client may learn of an entry's existence.

### 7.3. Search Limits Are Not Empty Results

**TimeLimitExceededException**, **SizeLimitExceededException**, or **PartialResultException** must be handled differently from a completed search:

- The server may have scanned only a subset of entries or returned partial data.
- Result pages may remain unfetched, referrals may be unhandled, or the directory may impose its own limits.
- Never turn these errors into **Collections.emptyList()** and return 200 "nothing found", because consumers could draw wrong business conclusions.

If an API needs at most 50 results, design **explicit limits up front** and return metadata like **truncated** when the app actually detects truncation. Never assume **truncated=false** merely because no exception was thrown.

## 8. Group Membership Errors and Repeatable Operations

In **groupOfNames** groups, the **member** attribute holds multiple DNs; in **groupOfUniqueNames**, it is **uniqueMember**. Suppose we need to add:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

to **cn=backend,ou=groups,dc=example,dc=org**.

Possible outcomes:

| Situation | Common LDAP Error | API-Dependent Business Outcome |
| --- | --- | --- |
| Add member DN not yet present | success | **MEMBER_ADDED** |
| Add member DN already present | **attributeOrValueExists (20)** | **MEMBER_ALREADY_PRESENT** or no-op success if contract specifies |
| Remove DN not in group | **noSuchAttribute (16)** or server-specific outcome | **MEMBER_NOT_PRESENT** or no-op success |
| Remove last member of groupOfNames | **objectClassViolation (65)** since member is MUST | **CANNOT_REMOVE_LAST_MEMBER** once confirmed |
| Group does not exist | **noSuchObject (32)** | **GROUP_NOT_FOUND** if parent/base is valid |
| Server rejects due to ACL | **insufficientAccessRights (50)** | Bind identity permission issue or authorization error depending on context |

**Idempotency is not "swallowing every exception".** For an API like **ensureMember(group, person)**, if LDAP reports **attributeOrValueExists**, the service can read back to confirm the member DN is present and then return success. For **addMember** meaning "must establish a new membership", **MEMBER_ALREADY_PRESENT** may be more appropriate.

DN-typed LDAP values are compared per the directory's matching rules; do not compare members using raw Strings alone. When removing the last member, remember the schema disallows empty groups; never insert dummy DNs to bypass the rule if the group grants permissions.

## 9. Retries: Distinguishing Transient Errors from Uncertain Write Outcomes

Not every LDAP error is suitable for automatic retry:

| Error Group | Auto-Retry? | Rationale |
| --- | --- | --- |
| **busy (51)**, **unavailable (52)** | Possible, with backoff/jitter and cap | Server temporarily busy or unavailable |
| **CommunicationException / timeout** on reads | Possible within bounded time budget | Reads are usually safe to repeat, though they still add load |
| **CommunicationException** after a write | **Do not blindly retry** | Server may have applied the request before the response was lost |
| **entryAlreadyExists (68)** | Do not retry as-is | State conflict, unless inside a verified idempotency flow |
| **invalidCredentials (49)** for service account | No | Fix secret/account; retries can trigger account lockout |
| **insufficientAccessRights (50)** | No | Retrying without fixing LDAP permissions is futile |
| **objectClassViolation (65)** | No | Fix schema/mapping/data |
| **invalidDNSyntax (34)** | No | Fix DN construction/request |

### 9.1. The "Unknown Outcome" Problem on Writes

~~~mermaid
sequenceDiagram
    participant App as Spring service
    participant LDAP as LDAP server
    App->>LDAP: Add uid=an
    LDAP->>LDAP: Entry created successfully
    LDAP--xApp: Connection lost before response
    Note over App: Client sees CommunicationException
    Note over LDAP: Entry may already exist
~~~

If App immediately resends **Add**, LDAP may return **entryAlreadyExists (68)**. That **does not prove the first attempt failed**. For writes with significant side effects, consider:

1. Using an application-level **idempotency key** if the API supports it, persisting request state and recorded outcome.
2. On a network error after a write, **read back the state** by DN/attribute to verify expectations, if permissions and consistency policies permit.
3. Distinguishing **"completed"**, **"not completed"**, and **"unknown"**, especially when data will sync to external systems.
4. Retrying only per explicit policies for safely repeatable operations with **backoff, jitter, and max attempts/time**.
5. Never assuming JDBC **`@Transactional`** automatically spans LDAP and a relational database in a distributed transaction.

For multi-entry workflows or combined LDAP + database writes, design **compensation/outbox/reconciliation** per business needs. LDAP Modify atomicity on one entry does not make cross-system steps atomic.

## 10. Authentication Errors and Preventing Information Leakage

Applications may handle credentials in two distinct ways:

- **Service bind:** the application uses a technical DN/password to read or write LDAP.
- **User bind/authentication:** the application validates credentials submitted by an end user.

### 10.1. Service Bind Failure

LDAP **invalidCredentials (49)** on a service bind is a dependency/configuration failure and must not return 401 simply because the HTTP request was authenticated. Log a safe alert and fix the secret, password expiration, account status, or auth mechanism.

### 10.2. User Bind Failure

For login APIs, returning **401** or a generic authentication failure is common, provided it **never leaks enough detail to enumerate accounts**. Some Active Directory servers embed **subcodes inside diagnosticMessage** describing password state, lockouts, or policies. Those subcodes can assist internal operations per policy, yet **are not portable LDAP contracts** and must not be forwarded straight to public APIs.

Additional safeguards:

- Apply rate limiting, anti-brute-force controls, and account lockout protections.
- Never log passwords, raw LDAP simple-bind credentials, Authorization headers, or full exception messages that may contain secrets.
- Always perform password binds over **LDAPS / StartTLS with certificate verification**; never fall back to unencrypted simple bind.
- Keep caller API permissions distinct from LDAP ACLs; never assume an ACL error equals an HTTP authorization error.

## 11. Logging, Observability, and Operability

A useful incident log provides enough context for tracing without leaking secrets. Fields to consider:

| Internal Field | Example | Why Needed |
| --- | --- | --- |
| **operation** | UPDATE_USER_EMAIL | Identifies the business action underway |
| **errorCode** | CONFIGURATION_ERROR | Stable root-cause category |
| **ldapResultCode** if available | 50 | Correlates with LDAP server |
| **exceptionType** | NoPermissionException | Identifies failing layer |
| **directoryAlias** | people-primary | Identifies which ContextSource was used without exposing sensitive endpoints |
| **correlationId/traceId** | An ID from tracing | Ties together request, service, and LDAP logs |
| **durationMs** | Measured operation duration | Detects timeouts/degradation |
| **resourceRef** | Hash or masked identifier | Locates target entry without printing full DN/PII |

Never log **passwords**, raw bind requests, certificate private keys, access tokens, or full LDAP attributes. DNs, search filters, and diagnosticMessages may contain personal data; classify data before logging.

**Operational metrics** should include: error rates by business code/operation type, timeouts, connection failures, service account bind failures, common LDAP result codes, p95/p99 latency, and retry counts. Sudden spikes in **CONFIGURATION_ERROR** or **WRITE_REJECTED** after a deployment should alert operations rather than waiting for client reports.

## 12. Testing Error Mapping with Unit Tests

You do not need a live directory for **every translator test case**. Because outcomes depend on **exception + operation type**, you can use **Mockito** to make `LdapTemplate` throw errors and verify **DirectoryUserGateway** directly. Example using JUnit Jupiter and Mockito (typically included in **spring-boot-starter-test**):

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class DirectoryFailureMappingTest {
    @Test
    void mapsCreateDuplicateToConflict() {
        LdapTemplate template = mock(LdapTemplate.class);
        doThrow(new NameAlreadyBoundException(
                new javax.naming.NameAlreadyBoundException("exists")))
                .when(template)
                .bind(any(Name.class), isNull(), any(Attributes.class));

        DirectoryFailure error = assertThrows(
                DirectoryFailure.class,
                () -> new DirectoryUserGateway(template)
                        .createUser("an", "An Tran", "Tran"));

        assertEquals(DirectoryErrorCode.USER_ALREADY_EXISTS,
                error.code());
    }

    @Test
    void mapsUpdateMissingToNotFound() {
        LdapTemplate template = mock(LdapTemplate.class);
        doThrow(new NameNotFoundException(
                new javax.naming.NameNotFoundException("missing")))
                .when(template)
                .modifyAttributes(
                        any(Name.class), any(ModificationItem[].class));

        DirectoryFailure error = assertThrows(
                DirectoryFailure.class,
                () -> new DirectoryUserGateway(template)
                        .updateEmail("missing", "test@example.org"));

        assertEquals(DirectoryErrorCode.USER_NOT_FOUND, error.code());
    }

    @Test
    void doesNotMistakeMissingCreateParentForMissingUser() {
        LdapTemplate template = mock(LdapTemplate.class);
        doThrow(new NameNotFoundException(
                new javax.naming.NameNotFoundException("no parent")))
                .when(template)
                .bind(any(Name.class), isNull(), any(Attributes.class));

        DirectoryFailure error = assertThrows(
                DirectoryFailure.class,
                () -> new DirectoryUserGateway(template)
                        .createUser("an", "An Tran", "Tran"));

        assertEquals(DirectoryErrorCode.CONFIGURATION_ERROR,
                error.code());
    }
}
~~~

This example tests the **actual gateway written in Section 6**, rather than inventing a separate mapping algorithm just for testing. It illustrates the principle: **same NameNotFoundException, different operation → different code**. Strings like **"exists"**, **"missing"**, or **"no parent"** are dummy messages in the JNDI cause; the translator inspects **exception type and operation context**, never parsing message text. These tests do not replace integration tests against a real server.

### 12.1. Testing the REST Contract Layer

At the HTTP layer, unit-test **DirectoryErrorHandler** with `DirectoryFailure` and verify:

- **USER_NOT_FOUND** → 404 + **DIRECTORY_USER_NOT_FOUND**.
- **USER_ALREADY_EXISTS** → 409 + **DIRECTORY_USER_ALREADY_EXISTS**.
- **DEPENDENCY_UNAVAILABLE** → 503 + **DIRECTORY_DEPENDENCY_UNAVAILABLE**.
- **CONFIGURATION_ERROR/WRITE_REJECTED** → 500 + generic public code.
- **DirectoryInputException** → 400 + **DIRECTORY_INPUT_INVALID**.
- **No LDAP password, full DN, or ex.getMessage()** appears in `ProblemDetail`.

If the backend supports user login, also test the **generic 401** flow and confirm no account-existence leakage, separate from this example's user-update gateway.

## 13. Integration Testing with an LDAP Directory

An integration test must use a **real LdapTemplate/Repository** against a server with matching schema. Prepare the branch:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
~~~

Separate test bind accounts into **writer** and **reader**, using test data isolated from production. Before running network or certificate failure cases, isolate the test environment so shared directories are unaffected.

| Test Case | Setup / Action | Expected Business Outcome |
| --- | --- | --- |
| **CREATE succeeds** | Create uid=an with valid cn/sn and schema | Success; entry exists |
| **CREATE duplicate DN** | Create uid=an again | **USER_ALREADY_EXISTS**, no overwrite |
| **UPDATE non-existent user** | Update uid=missing under valid parent | **USER_NOT_FOUND** |
| **CREATE missing parent** | Misconfigured base/OU in fixture | **CONFIGURATION_ERROR**, not 404 |
| **Service bind wrong password** | Use invalid test credentials | **CONFIGURATION_ERROR** or infrastructure error per policy |
| **Writer lacks ACL** | Bind with read-only account | Service permission failure; do not blindly return HTTP 403 |
| **Missing cn/sn** | Send blank data to validation | **DIRECTORY_INPUT_INVALID**, no LDAP Add sent |
| **Schema/mapping mismatch** | Attempt creating entry violating objectClass on test server | **WRITE_REJECTED**, integration alert |
| **LDAP unavailable** | Stop test LDAP server or block connection | **DEPENDENCY_UNAVAILABLE** when properly classified |
| **TLS bad CA/SAN** | Use untrusted test certificate | Connection fails safely; never disable verification |
| **Search with no matches** | Search absent uid under valid OU | Valid empty list |
| **Search size/time limit** | Query hits limit in fixture | Must not return false-success with incomplete result set |
| **Add existing member** | Repeat LDAP Modify ADD with existing value | Conflict or verified no-op per contract |
| **Network failure after write** | Simulate lost response after server applies write | "Unknown" state; reconcile before retrying |

**Watch out when testing error 32:** a **noSuchObject** can come from either a missing entry or a wrong base DN/parent. Fixtures must separate these two cases; otherwise unit tests may suggest the translator works while integration still falsely returns 404.

### 13.1. Verifying Directory Compatibility

With **OpenLDAP**, attribute uniqueness, indexing, and schema policies depend on configuration. With **Active Directory**, user creation, password updates, objectClass behavior, and permissions follow specific rules; **unwillingToPerform (53)** or **constraintViolation (19)** may cover diverse causes under AD policies. Never normalize every vendor message into one business code using regex alone.

For Spring Data LDAP repositories, the same error may surface through a different exception wrapper than when calling `LdapTemplate` directly. Tests must exercise the **actual API used by the service**, not just simulated exceptions.

## 14. Common Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| **catch (Exception) → HTTP 500** | Loses 404, 409, and retry semantics | Operation-aware translator + domain errors |
| **catch (NamingException) → HTTP 400** | Blames client when LDAP server/TLS fails | Separate client validation from dependency errors |
| **LDAP 49 → HTTP 401** in every API | Service bind mistakes look like user errors | Distinguish service bind vs. user bind |
| **LDAP 50 → HTTP 403** in every API | Exposes ACL config and wrong permission semantics | Map by bind identity and HTTP policy |
| **LDAP 32 → 404** for every operation | CREATE missing parent is misclassified | Use operation context |
| **LDAP 65 → 422** unconditionally | Schema mapping bugs blamed on clients | Validate up front; check who caused the mismatch |
| **Search exception → []** | Returns false-success on timeout/size limit | Return error/partial status per explicit contract |
| **Retry every LDAP error** | Amplifies load, causes lockouts or duplicates | Classify retryable errors; use backoff and idempotency |
| **Putting LDAP diagnosticMessage in JSON** | Leaks account state, DNs, or topology | Stable public codes; restricted internal logs |
| **Logging passwords in exceptions** | Exposes secrets and PII | Redact logs; enforce retention and read controls |
| **String concatenation for DNs/filters** | LDAP injection, out-of-scope queries | Use `LdapNameBuilder` and `LdapQueryBuilder` |
| **Confusing Spring bean startup with healthy LDAP** | Bind/TLS failures surface only at runtime | Appropriate health checks and integration tests |

## 15. Production Checklist

1. **Define business operations:** CREATE, UPDATE, GET single entry, LIST, ADD/REMOVE member, and AUTHENTICATE each have distinct error contracts.
2. **Document LDAP context:** which URL/ContextSource, base DN, schema, and bind identity are used.
3. **Validate before sending:** attribute allowlist, business schema, characters, lengths, and DN/filter escaping.
4. **Use a translator at the gateway:** classify exception/cause + operation; retain cause internally, never expose it in the API.
5. **Define public codes:** stable across directory implementations, independent of diagnostic messages.
6. **Distinguish HTTP 401/403 from LDAP 49/50:** caller identity and bind identity can differ.
7. **Handle incomplete results:** search time/size limits, referrals, paging, and network errors are not empty lists.
8. **Conditional retries:** only safe operations, with budget, backoff/jitter, and verification of uncertain writes.
9. **Security:** TLS with CA/SAN verification, least-privilege bind accounts, no credentials/PII in logs.
10. **Measure and test:** unit-test the translator and HTTP contract, integration-test LDAP schema/ACL/TLS, and alert operations on config errors.

## 16. Summary and Self-Study Questions

**Mapping LDAP errors to business outcomes** is an essential part of application integration. LDAP result codes and Spring LDAP exceptions tell you **what the directory operation encountered**; only by combining them with **operation intent, who is binding, and the application contract** can you decide whether an error is **404, 409, 400/422, 503, or 500**.

With **Spring Data LDAP repositories / `LdapTemplate`**, keep the error-translation boundary inside the **gateway/adapter**, using **domain error codes** so services and consumers stay decoupled from vendor exception hierarchies. Apply the same discipline to searches, CRUD, group membership updates, DN/schema/filter validation, and TLS/ACL infrastructure handling. **Never mark a request successful when only partial results were received or write state remains uncertain**.

**Self-study questions:**

1. When a user UPDATE encounters **noSuchObject (32)**, what should you verify before returning 404? How should CREATE under a non-existent parent respond?
2. Why does **invalidCredentials (49)** on a service bind not mean the HTTP caller must log in again?
3. Distinguish LDAP **insufficientAccessRights (50)** from HTTP 403. When is a caller permitted to learn about ACL status?
4. Why can **objectClassViolation (65)** be an application bug rather than a client request mistake?
5. Build a mapping table for **addMember**: success, member already present, group missing, removing last member, and lacking write rights.
6. Why must you distinguish **search returning []** from **timeLimitExceeded/sizeLimitExceeded**?
7. When an LDAP Add succeeds on the server and the response is lost, what can unconditional retries break? Design a reconciliation flow.
8. Propose a `ProblemDetail` structure with stable error codes that leaks no passwords, full DNs, LDAP diagnostics, or account information.
9. If migrating from OpenLDAP to AD DS, which layer is responsible for keeping the consumer error contract unchanged?

### References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — LDAP operations, result codes, referrals, and error conditions.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513) — LDAP bind, connection protection requirements, and authentication.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — structured HTTP error response contract.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, exception translation, `ContextSource`, and LDAP operations.
- [Spring LDAP API](https://docs.spring.io/spring-ldap/docs/current/api/) — exceptions and `LdapTemplate`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories, ODM, and integration patterns.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — `ProblemDetail` and `@ExceptionHandler` in Spring MVC.
