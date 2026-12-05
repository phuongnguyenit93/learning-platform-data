# Preserving Diagnostic Information While Masking Sensitive DNs or Attributes

In the **Error Handling** chapter of **SPRING_DATA_LDAP**, logs help diagnose root causes when the directory is unresponsive, Bind is rejected, a Search hits a limit, or a write fails due to schema/ACL rules. However, LDAP exceptions often carry far more data than an error code: the DN being accessed, remaining/unresolved names, Search filters, referral URIs, server diagnostic messages, or attribute values. That data can contain names, emails, employee IDs, OU structures, internal hostnames, and security-sensitive details.

For example, a request looking up an employee by email may trigger `NameNotFoundException`. If the entire exception is logged via `log.error("LDAP failed", ex)`, the message/cause may include the entry name, DN, or details returned by the LDAP server. If a raw filter is logged, the user's email also lands in the logging system. Logs then become a replica of directory data, often shipped to multiple systems and accessible to a much broader set of teams.

The goal is not to erase all diagnostic context. The application still needs to know **which operation failed, which error category occurred, which result code was verified, which directory alias was called, how long it took, whether it retried, and which request it belonged to**. The safe approach is allowlist logging, correlation IDs, keyed pseudonymous DN references, keeping exception details within controlled boundaries, and returning standardized public messages.

**Goal:** recognize sensitive data in LDAP diagnostics; understand Spring LDAP's exception hierarchy and RFC 4511 result messages; avoid logging raw DNs, filters, attribute values, `diagnosticMessage`, and exception messages; build traceable structured logs; use HMAC to correlate DNs without exposing DNs; classify errors without relying on message text; separate internal logs from API responses; and test redaction, log injection, retries, and incident investigation.

## 1. Why Can LDAP Errors Leak Data?

An LDAP result can contain multiple fields:

| Field | Meaning | Risk When Logged Verbatim |
| --- | --- | --- |
| `resultCode` | Protocol result code | Usually safe to log when captured structurally |
| `matchedDN` | DN of the last entry matched when resolving target/base in certain errors | Can reveal names, UIDs, OUs, or entry existence |
| `diagnosticMessage` | Optional diagnostic string supplied by the server | Unstandardized; may contain DNs, attribute names, values, or server info |
| `referral` | URI/endpoint of another server | Can expose hostnames, ports, base DNs, and topology |
| Exception message/cause | Details wrapped by JNDI/provider/Spring | May include the fields above or TLS/network details |
| Search filter | LDAP query condition | May contain UIDs, emails, employee IDs, or user data |
| Input DN | Entry the application attempted to access | RDN may contain PII or internal identifiers |
| Attribute values | Values read or written | May be emails, phone numbers, group memberships, account states |

RFC 4511 allows servers to return a textual `diagnosticMessage`, yet its content is not standardized for client processing. The RFC also notes that servers may alter result codes to avoid disclosing information; `matchedDN` and `diagnosticMessage` can reveal the existence or absence of protected data. Therefore, never use server messages as an API contract and never assume those messages are safe to log.

### 1.1. Dangerous Log Example

~~~text
ERROR LDAP search failed:
  dn=uid=nguyen.van.lan,ou=Finance,dc=corp,dc=example
  filter=(&(objectClass=inetOrgPerson)(mail=lan.nguyen@example.org))
  matchedDN=ou=Finance,dc=corp,dc=example
  diagnosticMessage=No such user lan.nguyen@example.org
  exception=javax.naming.NameNotFoundException: ...
~~~

A single log line like this can expose employee names and emails, organizational/naming-context structure, query logic, and whether an account exists. When logs flow to SIEM, APM, cloud logging, or external vendors, the audience able to read that data grows even wider.

### 1.2. Useful Log Example with Data Minimization

~~~text
event=ldap.operation.failed
operation=SEARCH
errorCategory=ENTRY_NOT_RESOLVED
springException=org.springframework.ldap.NameNotFoundException
directory=employee-directory
baseAlias=people
queryId=person-by-email
targetRef=dn-hmac-v3:K4x2Q1p8dA
resultCode=32
durationMs=41
attempt=1
correlationId=01J...
~~~

This log still lets operators investigate the operation, query, directory, base alias, exception class, result code, duration, and associated request. None of that requires storing raw emails, raw DNs, or server messages.

## 2. Classify Data Before Logging

A practical policy divides data into three categories:

| Category | Examples | Handling |
| --- | --- | --- |
| **Allowed to log** | Fixed event name, operation enum, duration, attempt, result code, exception class | Log via allowlist |
| **Must transform** | DN, user identifier, tenant, client-supplied request ID, referral host | Alias, HMAC, pseudonymization, or validation |
| **Never log** | Passwords, `userPassword`, Bind credentials, access tokens, private keys, sensitive raw attribute values | Omit completely |

Do not assume every DN is harmless just because DNs are technical identifiers. For example:

~~~text
cn=Nguyen Van Lan,ou=Finance,dc=corp,dc=example
uid=lan.nguyen,ou=people,dc=corp,dc=example
mail=lan.nguyen@example.org,ou=users,dc=corp,dc=example
~~~

RDNs can contain real names, login names, emails, or employee IDs. OUs can also reveal departments, branches, or tenants. Treat raw DNs as sensitive data under organizational policy.

### 2.1. Fields Excluded from Regular Logs

- User and service account passwords.
- `userPassword` values, even hashed forms.
- SASL credentials, bearer tokens, and client secrets.
- Private keys, keystore passwords, and key material.
- Raw Bind requests or environments containing `SECURITY_CREDENTIALS`.
- Unvetted attribute values in general.
- Raw filters containing user-supplied values.
- Raw DNs or `matchedDN`.
- Unfiltered `diagnosticMessage`.
- Unverified referral URIs.

Never log passwords even if another formatter masks them downstream. End-of-pipeline redaction is no substitute for preventing secrets from entering logs at the source.

### 2.2. Attribute Names and Attribute Values Are Different Data Kinds

You may need to log the operation name or the list of attributes the code intended to read:

~~~text
requestedAttributes=[uid, cn, mail]
~~~

Yet never log the values:

~~~text
uid=lan.nguyen
cn=Nguyen Van Lan
mail=lan.nguyen@example.org
~~~

Even attribute names should come from an allowlist in code. Never log arbitrary attribute names taken from a request, as that can enable log injection or reveal internal schema details.

## 3. Spring LDAP Exception Hierarchy

Spring LDAP translates many JNDI errors into runtime exceptions under package `org.springframework.ldap`. The base class `org.springframework.ldap.NamingException` extends `NestedRuntimeException`; many subclasses mirror their JNDI counterparts.

Common types:

| Spring LDAP exception | Error Group It May Indicate | Key Caveat |
| --- | --- | --- |
| AuthenticationException | Bind rejected | Never log DN/password; do not assume wrong password alone |
| CommunicationException | Connection/network/provider | Cause may contain TLS/socket details |
| ServiceUnavailableException | Directory service unavailable | May be transient, yet must consider operation/deadline |
| NameNotFoundException | Failed to resolve name/base/entry | Server may alter code to avoid disclosure |
| NameAlreadyBoundException | DN already exists | Could be conflict or uncertain prior Add outcome |
| NoPermissionException | Insufficient permissions | Do not log rejected entry/attribute |
| SchemaViolationException | Operation violates schema | Do not log raw attribute values |
| InvalidSearchFilterException | Invalid filter | Do not log verbatim filter |
| TimeLimitExceededException | Search exceeded time limit | Log duration, query ID, and limit |
| SizeLimitExceededException | Search exceeded size limit | Do not treat partial results as complete |
| PartialResultException | Partial results received | May relate to referrals/topology |
| ReferralException | Server requested redirection | Referral URI can leak topology |
| UncategorizedLdapException | Not mapped to a specific type | Keep category `UNKNOWN` and inspect by cause class |

Exact exception lists and inheritance depend on your Spring LDAP version. Consult the API/Javadoc of the running dependency. Never classify by searching for substrings like `"invalid credentials"` in `getMessage()`.

### 3.1. Do Not Log Whole Exception Objects Out of Habit

This code can log raw messages, causes, and stack traces:

~~~java
try {
    ldapTemplate.search(query, mapper);
} catch (org.springframework.ldap.NamingException ex) {
    log.error("LDAP operation failed", ex);
    throw ex;
}
~~~

SLF4J accepts the `Throwable`, and the backend typically prints the stack trace along with the message/cause. That message may contain sensitive data from the provider or directory server.

In ordinary application logs, extract only allowlisted fields:

~~~java
catch (org.springframework.ldap.NamingException ex) {
    log.error(
        "event=ldap.operation.failed operation={} category={} exceptionClass={} causeClass={} correlationId={}",
        "SEARCH",
        classify(ex),
        ex.getClass().getName(),
        safeRootCauseClass(ex),
        correlationId
    );
    throw ex;
}
~~~

This example does not pass `ex` as the final logger argument. If stack traces are needed for debugging, send controlled stack frames to a restricted-access diagnostic channel; do not enable raw exception logging broadly.

### 3.2. Accessors That May Contain Sensitive Data

`org.springframework.ldap.NamingException` provides helper accessors such as:

- `getExplanation()`
- `getRemainingName()`
- `getResolvedName()`
- `getResolvedObj()`
- `getCause()`

These values are useful inside a debugger, yet they may carry unresolved names, resolved names, objects, or text from the underlying JNDI exception. Never auto-serialize them into JSON logs or API responses.

`getMessage()`, `getLocalizedMessage()`, `toString()`, and `printStackTrace()` are also not sanitized APIs. Never expose them as detail fields in public responses.

## 4. LDAP Result Codes Are Not the Full Root Cause

RFC 4511 defines `LDAPResult` with `resultCode`, `matchedDN`, `diagnosticMessage`, and optional `referral`. Common codes:

| Code | Name | Initial Classification Direction |
| ---: | --- | --- |
| 3 | timeLimitExceeded | Search timeout/limit |
| 4 | sizeLimitExceeded | Results exceeded limit |
| 8 | strongerAuthRequired | Stronger auth mechanism/level needed |
| 10 | referral | Referral handling needed |
| 11 | adminLimitExceeded | Administrative limit |
| 13 | confidentialityRequired | Confidentiality protection required |
| 32 | noSuchObject | Failed to resolve object/base |
| 34 | invalidDNSyntax | Invalid DN |
| 48 | inappropriateAuthentication | Inappropriate auth mechanism |
| 49 | invalidCredentials | Bind credentials rejected |
| 50 | insufficientAccessRights | Insufficient permissions |
| 51 | busy | Server busy |
| 52 | unavailable | Server unavailable |
| 53 | unwillingToPerform | Server refuses execution |
| 64 | namingViolation | Naming rule violation |
| 65 | objectClassViolation | objectClass/schema violation |
| 66 | notAllowedOnNonLeaf | Operation disallowed on non-leaf entry |
| 68 | entryAlreadyExists | Entry already exists |
| 80 | other | Other error |

### 4.1. Servers May Substitute Result Codes

Do not draw absolute business conclusions from a code alone:

- A server may return `noSuchObject` instead of `insufficientAccessRights` to avoid disclosing that an entry exists.
- A server may return `invalidCredentials` where permission details must not be revealed.
- Different servers may return different diagnostic text for the same code.
- Extensions/vendors may define additional result codes.

Thus, a code is a diagnostic signal, not sole proof of user existence or ACL configuration.

### 4.2. Avoid Parsing Result Codes from Message Text Whenever Possible

Avoid:

~~~java
String message = ex.getMessage();
if (message != null && message.contains("error code 49")) {
    // Assumes wrong password.
}
~~~

Message text has no stable format across providers, servers, locales, and versions. If the application needs a structured result code, obtain it from a verified provider/control/API. If the current abstraction does not expose the code, log `resultCode=UNKNOWN` alongside exception class and cause class instead of guessing from message strings.

## 5. Designing a Safe Diagnostic Event

Instead of logging full LDAP objects or requests, define an event with a fixed schema.

| Field | Example | Rule |
| --- | --- | --- |
| event | ldap.operation.failed | Application-defined constant |
| operation | SEARCH, BIND, MODIFY | Allowlist enum |
| errorCategory | TRANSPORT, AUTH_REJECTED, SCHEMA | Allowlist enum |
| exceptionClass | org.springframework.ldap.CommunicationException | Class name, not message |
| causeClass | javax.net.ssl.SSLHandshakeException | Controlled root-cause class name |
| resultCode | 52 or UNKNOWN | Log only when obtained structurally |
| directoryAlias | employee-directory | Configured alias, not arbitrary URL |
| baseAlias | people | Allowlisted alias instead of base DN |
| queryId | person-by-uid | Fixed query identifier |
| targetRef | dn-hmac-v3:K4x2Q1p8dA | HMAC pseudonym, not DN |
| durationMs | 41 | Non-negative number |
| attempt | 1 | Integer |
| correlationId | Validated UUID or trace ID | Contains no PII |
| outcome | FAILED | Enum |

Illustrative JSON event:

~~~json
{
  "event": "ldap.operation.failed",
  "operation": "SEARCH",
  "errorCategory": "TRANSPORT",
  "exceptionClass": "org.springframework.ldap.CommunicationException",
  "causeClass": "javax.net.ssl.SSLHandshakeException",
  "resultCode": "UNKNOWN",
  "directoryAlias": "employee-directory",
  "baseAlias": "people",
  "queryId": "person-by-uid",
  "targetRef": "dn-hmac-v3:K4x2Q1p8dA",
  "durationMs": 41,
  "attempt": 1,
  "correlationId": "8f0a4d2c-...",
  "outcome": "FAILED"
}
~~~

Do not add `dn`, `filter`, `attributes`, `diagnosticMessage`, `referral`, `password`, or `exceptionMessage` to this event.

### 5.1. Aliases Instead of Endpoints and Base DNs

Instead of:

~~~text
url=ldaps://ldap-prod-03.internal.example:636
base=ou=employees,dc=corp,dc=example
~~~

log:

~~~text
directoryAlias=employee-directory
baseAlias=people
~~~

Aliases are configured in the application, never taken from requests. Operators can look up aliases in the configuration system with appropriate access permissions.

### 5.2. Query IDs Instead of Raw Filters

Do not log:

~~~text
filter=(&(objectClass=inetOrgPerson)(uid=lan.nguyen))
~~~

Log:

~~~text
queryId=person-by-uid
filterTemplateVersion=2
scope=SUBTREE
countLimit=2
timeLimitMs=2000
~~~

Query IDs locate the code path and query configuration. Filter template version identifies the template revision without storing assertion values.

## 6. Masking DNs While Keeping Correlation via HMAC

A useful way to track repeated failures for the same entry is generating a pseudonymous reference from the DN via HMAC. HMAC uses a secret key accessible only to the service's logging adapter or KMS. The same DN under the same key version produces the same reference, while log readers cannot reverse the reference back to the DN without the key.

### 6.1. HMAC-SHA-256 Example

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class DirectoryReferenceFactory {
    private final SecretKey hmacKey;
    private final String keyVersion;

    public DirectoryReferenceFactory(
            SecretKey hmacKey,
            String keyVersion) {
        this.hmacKey = hmacKey;
        this.keyVersion = keyVersion;
    }

    public String referenceForDn(String dn)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] digest = mac.doFinal(
            dn.getBytes(StandardCharsets.UTF_8)
        );
        byte[] shortDigest = Arrays.copyOf(digest, 12);
        String token = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(shortDigest);

        return "dn-hmac-" + keyVersion + ":" + token;
    }
}
~~~

This example returns only the reference, never the DN. The secret key must be supplied by a secret manager/KMS; never hardcode keys or share a key used for token signing or other data encryption.

### 6.2. HMAC Is Pseudonymization, Not Data Erasure

HMAC references still allow linking events to the same subject. Therefore:

- Restrict who can read logs.
- Enforce appropriate retention.
- Manage key versions and rotation.
- Never expose a public endpoint that lets callers submit arbitrary DNs and receive HMAC tokens.
- Never use an HMAC reference as an authorization identity.
- Never treat references as fully anonymous data.

If cross-event entry correlation is unnecessary, it is best not to log any reference at all.

### 6.3. Do Not Use Plain Hashes for DNs

Do not use `Integer.toHexString(dn.hashCode())` or unkeyed SHA-256. DNs often have low entropy and can be guessed from username/OU lists. Attackers can run dictionary attacks and match hashes. HMAC ensures dictionary checks require the secret key.

### 6.4. Canonicalization Must Be Clearly Defined

Two DN strings can represent the same name with different escaping, casing, or formatting. Hashing raw input strings directly with HMAC may yield different references. If you need correlation across representations:

- Parse with `LdapName`/`Rdn` according to DN rules.
- Define a canonical form aligned with your naming policy.
- Do not manually lowercase raw DN strings.
- Do not decode/re-encode RDNs unless you fully understand escaping and matching rules.
- Test DNs containing commas, plus signs, backslashes, leading/trailing spaces, and escaped characters.

Without verified canonicalization, treat the reference as stable only for the exact serialized DN string rather than claiming differing strings produce identical tokens.

## 7. Classifying Exceptions Without Reading Messages

A classifier should rely solely on type information and verified metadata. Example:

~~~java
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.InvalidSearchFilterException;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.PartialResultException;

public final class LdapErrorClassifier {
    public String classify(Throwable error) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {

            if (current instanceof AuthenticationException) {
                return "AUTH_REJECTED";
            }
            if (current instanceof NoPermissionException) {
                return "ACCESS_DENIED";
            }
            if (current instanceof NameAlreadyBoundException) {
                return "ENTRY_CONFLICT";
            }
            if (current instanceof NameNotFoundException) {
                return "ENTRY_NOT_RESOLVED";
            }
            if (current instanceof InvalidSearchFilterException) {
                return "INVALID_FILTER";
            }
            if (current instanceof SchemaViolationException) {
                return "SCHEMA_VIOLATION";
            }
            if (current instanceof TimeLimitExceededException) {
                return "TIME_LIMIT";
            }
            if (current instanceof SizeLimitExceededException
                    || current instanceof PartialResultException) {
                return "PARTIAL_OR_LIMITED_RESULT";
            }
            if (current instanceof ServiceUnavailableException) {
                return "SERVICE_UNAVAILABLE";
            }
            if (current instanceof CommunicationException) {
                return "COMMUNICATION";
            }
        }
        return "UNKNOWN";
    }
}
~~~

This is a starter classifier; adjust imports and subclasses to match your Spring LDAP version. In production, bound cause-chain depth or use an identity set to avoid self-referential cause loops. If the cause is `SSLHandshakeException`, the classifier can add a TLS category by checking the cause's class type without logging any message.

### 7.1. Subclass Check Order

Some exceptions inherit from more general types. Check specific types before parent types—for example, `ServiceUnavailableException` before `CommunicationException`—so detailed categories are not shadowed.

### 7.2. UNKNOWN Is a Valid Outcome

Do not force every exception into the closest-sounding category. When details are insufficient:

~~~text
errorCategory=UNKNOWN
exceptionClass=org.springframework.ldap.UncategorizedLdapException
causeClass=javax.naming.NamingException
~~~

Keeping `UNKNOWN` avoids wrong assumptions and allows extending the classifier after investigation.

## 8. Logging Policy by Operation and Severity

Not every LDAP failure warrants `ERROR` or a stack trace.

| Scenario | Recommended Log Level | Notes |
| --- | --- | --- |
| Search not found in normal use case | DEBUG or metric | Do not log raw identifier; not necessarily an incident |
| User Bind rejected | INFO/security metric per policy | Prevent account enumeration and log floods |
| Service Bind failed | ERROR/alert | May impact the entire application |
| TLS certificate/hostname failure | ERROR/alert | Never fall back to plaintext |
| LDAP unavailable/communication failure | ERROR or WARN per circuit state | Log duration, retries, and dependency alias |
| Invalid filter/schema violation | ERROR for bug or bad data | Usually do not retry |
| Unexpected access denied | WARN/ERROR and security event | Do not log target DN/attribute |
| Pool exhausted | WARN/ERROR and metric | Monitor active/idle/waiters |
| Duplicate DN on Add | WARN or business conflict | May be idempotent replay or duplicate data |
| Compensation failure | High-severity ERROR/alert | Requires reconciliation |

Log levels should reflect operational impact and required action, not just exception type. Repeated wrong-password logins can be a security signal yet should not generate huge stack traces on every attempt.

### 8.1. Rate Limiting and Preventing Log Flooding

Attackers can trigger bursts of Bind failures or invalid Searches to flood logs. You should:

- Rate-limit repeated events per category/directory.
- Use counters/metrics for high volumes, sampling logs for a subset of events.
- Keep alerts on anomalous thresholds.
- Never drop critical security events completely.
- Avoid using usernames/DNs as high-cardinality metric labels.

## 9. Generating Correlation IDs and Protecting MDC

Correlation IDs tie together logs across controllers, services, LDAP adapters, and downstream components. They do not need to contain usernames or DNs.

### 9.1. Do Not Blindly Trust Client-Supplied Headers

When accepting `X-Correlation-ID` from a request:

- Enforce a maximum length.
- Allow only characters in an allowlist.
- Strip CR, LF, tabs, and control characters.
- If invalid or missing, generate a new UUID.
- Never use this header as user identity or authorization input.

Validator example:

~~~java
import java.util.UUID;
import java.util.regex.Pattern;

public final class CorrelationIds {
    private static final Pattern SAFE =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    public static String resolve(String supplied) {
        if (supplied != null && SAFE.matcher(supplied).matches()) {
            return supplied;
        }
        return UUID.randomUUID().toString();
    }
}
~~~

### 9.2. Clear MDC in finally

~~~java
import org.slf4j.MDC;
import java.util.concurrent.Callable;

public <T> T withCorrelationId(
        String correlationId,
        Callable<T> action) throws Exception {
    MDC.put("correlationId", correlationId);
    try {
        return action.call();
    } finally {
        MDC.remove("correlationId");
    }
}
~~~

Thread pools reuse threads. Without clearing MDC in `finally`, a subsequent request may inherit the previous request's correlation ID. For async execution, propagate trace context via framework instrumentation rather than assuming MDC automatically propagates across every executor.

### 9.3. Correlation IDs Do Not Replace Trace IDs

Distributed tracing provides trace/span IDs. Use trace IDs to link spans across services when tracing is available. Application correlation IDs can be kept as separate business/request references. Neither should contain emails, login names, or DNs.

## 10. Log Structured Fields, Never Concatenate Input Strings

A logger should accept only controlled fields:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ldap.NamingException;

public final class SafeLdapFailureLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SafeLdapFailureLogger.class);

    private static String safeRootCauseClass(Throwable error) {
        Throwable current = error;
        for (int depth = 0;
             depth < 8 && current.getCause() != null;
             depth++) {
            current = current.getCause();
        }
        return current.getClass().getName();
    }

    public void failed(
            String operation,
            String errorCategory,
            String directoryAlias,
            String queryId,
            String targetRef,
            long durationMs,
            int attempt,
            String correlationId,
            NamingException exception) {

        log.error(
            "event=ldap.operation.failed operation={} category={} directory={} queryId={} targetRef={} durationMs={} attempt={} correlationId={} exceptionClass={}",
            operation,
            errorCategory,
            directoryAlias,
            queryId,
            targetRef,
            Math.max(0, durationMs),
            Math.max(1, attempt),
            correlationId,
            exception.getClass().getName()
        );
    }
}
~~~

Parameters `operation`, `directoryAlias`, and `queryId` must come from enums/allowlists or controlled configuration. `targetRef` must be generated by the HMAC adapter. Never pass request objects, `LdapQuery.toString()`, DNs, or filters directly into the logger.

If your logging backend supports structured key-value logging, use a JSON encoder and separate fields. Never build JSON by string concatenation; quotes, backslashes, or newlines can break log structure.

### 10.1. Preventing Log Injection

Never log user-controlled strings directly. An attacker could supply a username containing newlines or control characters to forge log lines:

~~~text
username = "lan
level=INFO event=login.success"
~~~

Prefer not logging usernames at all. If an identifier must appear, validate it against an allowlist or use HMAC. JSON encoders must properly escape control characters; do not rely on manual replacement of only a few characters.

### 10.2. Do Not Log Entire LdapQuery Objects

Avoid:

~~~java
log.debug("LDAP query: {}", query);
~~~

unless you have verified `toString()` contains only safe metadata. Typically, logging `queryId`, `baseAlias`, `scope`, `countLimit`, `timeLimit`, and allowlisted attribute names yourself is sufficient.

## 11. Separate Internal Logs from API Responses

Clients do not need to know real DNs or matched DNs, OU/naming-context names, LDAP server hostnames/ports, raw filters, internal attribute names, `diagnosticMessage`, exception classes/cause chains, referral URLs, or stack traces.

A stable error response:

~~~json
{
  "code": "DIRECTORY_OPERATION_FAILED",
  "message": "Unable to complete directory operation.",
  "correlationId": "8f0a4d2c-..."
}
~~~

Login failure responses can use a generic message:

~~~json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "Unable to sign in with the provided credentials.",
  "correlationId": "8f0a4d2c-..."
}
~~~

Do not publicly distinguish non-existent username, wrong password, or ACL-hidden entry if doing so enables account enumeration.

### 11.1. Centralized Exception Handler

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.ldap.NamingException;
import org.slf4j.MDC;

@RestControllerAdvice
public class DirectoryExceptionHandler {
    @ExceptionHandler(NamingException.class)
    ProblemDetail handleDirectoryFailure(NamingException exception) {
        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.SERVICE_UNAVAILABLE
        );
        problem.setTitle("Directory operation failed");
        problem.setDetail(
            "Unable to complete directory operation. "
                + "Provide the correlation ID if support is needed."
        );
        problem.setProperty("code", "DIRECTORY_OPERATION_FAILED");
        problem.setProperty("correlationId", MDC.get("correlationId"));
        return problem;
    }
}
~~~

This is an example for generic dependency failures. Do not map every `NamingException` to HTTP 503 if your application has distinct business conflicts, invalid requests, or authentication failures. Classify at the service/adapter layer and return appropriate statuses; the common rule is never putting raw exception messages in responses.

### 11.2. Do Not Turn Technical Errors into Wrong Business Errors

- `AuthenticationException` during user login can become a generic authentication failure response.
- `CommunicationException`/`ServiceUnavailableException` can become dependency unavailable.
- `NameAlreadyBoundException` during entry creation can become conflict after state verification.
- `SchemaViolationException` is typically a data/configuration bug needing investigation, not "user not found."
- `TimeLimitExceededException` is a timeout, not an empty result.

Response mapping must preserve actionable semantics for the client without disclosing directory internals.

## 12. Safely Diagnosing Referrals and matchedDN

### 12.1. Referral URLs

A referral may contain:

~~~text
ldap://ldap-east.internal.example:389/ou=people,dc=corp,dc=example
~~~

Never write this URL to general logs. It can expose hostnames, ports, naming contexts, and topology. Replace it with:

~~~text
referralState=PRESENT
referralTargetAlias=people-replica-east
~~~

Only emit an alias if the referral was verified and maps to an allowlisted endpoint. If it cannot be safely mapped, log `referralState=UNMAPPED` and the appropriate category.

### 12.2. matchedDN

`matchedDN` can be helpful when a DN fails to resolve completely, yet its value can expose parent entries or OUs. Use an HMAC reference if correlation is needed; otherwise log only `matchedDnPresent=true`.

### 12.3. diagnosticMessage

Never use `diagnosticMessage` to build API responses, populate metric labels, decide retries by keyword search, put raw text in alert titles, or log verbatim.

If vendor-specific diagnostics are required, write a dedicated adapter:

1. Accept the exact verified exception/control type from the provider.
2. Extract only structured, allowlisted fields.
3. Strip DNs, attribute values, account names, internal hosts, and control characters.
4. Translate the remainder into a defined category/enum.
5. Test with messages containing PII and CR/LF sequences.

Never assume a single generic regex can sanitize every diagnostic message across OpenLDAP, Active Directory, and other directory servers.

## 13. Retry, Fail-Fast, and Fallback Without Leaking Data

Retry policies must depend on category, operation type, idempotency, and deadlines. Never retry just because a message contains the word `temporary`.

| Category | Auto-Retry? | Action |
| --- | --- | --- |
| AUTH_REJECTED | No | Return generic login failure; prevent repeated password attempts |
| ACCESS_DENIED | No | Check ACLs/service identity |
| INVALID_FILTER | No | Fix query/code; check for injection |
| SCHEMA_VIOLATION | No | Fix schema or payload |
| ENTRY_NOT_RESOLVED | Usually no | Verify base/scope and policy |
| ENTRY_CONFLICT | Not blindly | Read-back to check whether prior Add succeeded |
| TIME_LIMIT | Do not retry identically forever | Narrow query, paginate, or raise limit deliberately |
| PARTIAL_OR_LIMITED_RESULT | Never treat as complete | Handle paging/referrals/size limits |
| COMMUNICATION | Maybe, if operation is safe | Bounded retry with backoff and jitter |
| SERVICE_UNAVAILABLE | Maybe, if operation is safe | Retry within deadline/circuit breaker |
| TLS_FAILURE | Never downgrade | Fail fast and fix certificate/trust/protocol |
| POOL_EXHAUSTED | Never loop borrow calls | Backpressure, sizing, check for context leaks |
| UNKNOWN | Not by default | Investigate before allowing retries |

### 13.1. Search

Searches can usually be retried on transient transport/service failures:

- Cap attempt counts.
- Use exponential backoff with jitter.
- Respect the request deadline.
- Never retry `invalidCredentials`, ACL denials, invalid filters, or TLS trust failures.
- Log `attempt` and `retryReason` as enums.

Search results on a retry may differ from the first attempt because the directory keeps changing or replicas lag. LDAP Search does not automatically provide multi-attempt transactional snapshots.

### 13.2. Add

If the connection drops after sending Add, you cannot know for sure whether the server created the entry. Before retrying:

1. Establish a valid connection.
2. Look up the expected DN within permitted scope.
3. Compare state using non-sensitive fields per policy.
4. If the entry exists and matches the prior operation, treat it as a reconciled outcome / idempotent replay.
5. If the entry exists with different contents, handle the conflict.

Never log entry contents during comparison.

### 13.3. Modify, Delete, and Rename

After a timeout or connection drop, the server may have applied the operation. Re-read state before retrying:

- For Replace attribute, check target values per policy.
- For Add/Remove attribute value, check whether the value is present or already removed.
- For Delete, verify the DN is absent within readable scope.
- For Rename, inspect both the old DN and the new DN.

If ACLs forbid read-back, do not guess the outcome. Mark `OUTCOME_UNKNOWN` and hand off to reconciliation.

### 13.4. Fallback to a Replica

Fallback should occur only when the backup endpoint is allowlisted; TLS certificates and hostnames are verified; credentials/ACLs follow policy; the operation's semantics fit the replica and consistency model; and referrals/failover never leak credentials to untrusted endpoints.

Never fall back from LDAPS/StartTLS to plaintext, from user Bind to anonymous Bind, or from a rejected service account to a higher-privilege account. For writes, understand multi-master/replication conflicts before auto-switching endpoints.

### 13.5. Cache Fallback

Caching can keep certain read features working when LDAP is unavailable, but use it only for data permitted to be stale; check authorization against trusted sources; never use caches to verify passwords or current account status; explicitly mark `dataSource=CACHE` and data age; and never use cache fallback for provisioning/writes.

If LDAP data governs access rights, fail closed per policy rather than granting access from stale cache data.

## 14. Separating Diagnostics, Audits, and Metrics

| Type | Used For | Examples |
| --- | --- | --- |
| Diagnostic log | Troubleshooting technical errors | Operation, exception class, duration, error category |
| Security/business audit | Tracing significant actions | Actor pseudonym, target reference, operation, outcome |
| Metrics | Tracking trends and alerting | Bind failure count, timeouts, pool exhaustion |

Do not use debug logs as an audit trail. Never use metric labels containing DNs/emails due to high cardinality and identifier exposure.

### 14.1. Audit Event for LDAP Changes

~~~json
{
  "event": "directory.account.membership.changed",
  "actorRef": "principal-hmac-v2:9kF...",
  "targetRef": "dn-hmac-v3:K4x...",
  "operation": "ADD_GROUP_MEMBER",
  "directoryAlias": "employee-directory",
  "outcome": "SUCCESS",
  "correlationId": "8f0a4d2c-..."
}
~~~

Audits may need actor/target references for investigation and compliance, yet still require proper retention policies, access controls, key management, and lawful collection basis.

### 14.2. Low-Cardinality Metric Labels

~~~text
ldap_operations_total{operation="SEARCH", outcome="FAILED"}
ldap_failures_total{category="COMMUNICATION"}
ldap_retry_total{category="SERVICE_UNAVAILABLE"}
ldap_pool_exhausted_total{pool="employee-read"}
ldap_operation_duration_seconds{operation="MODIFY"}
~~~

Never use DNs, emails, or usernames as metric labels. Every new identifier creates a new label series, bloating metric storage and leaking data.

## 15. Governing Logs Like a Sensitive Data Store

Proper application-level redaction is only the first step. Logging infrastructure still needs role-based, need-to-know access control, encryption in transit and at rest, retention/deletion policies, log-access auditing, export/download restrictions, separation between production and non-production, controls over data sent to third parties, and monitoring for log pipeline outages or floods.

Never retain logs indefinitely just because they might be useful later. Retention must match business purpose, regulations, and internal policy.

### 15.1. Redaction at the Source

Prefer stripping sensitive data directly at the logger/adapter. Downstream pipelines should serve only as defense-in-depth:

~~~text
LDAP exception
    -> classify by exception type
    -> extract allowlisted metadata
    -> HMAC or alias identifiers when needed
    -> structured event
    -> access-controlled log backend
~~~

If a raw DN is written to a file before the pipeline masks it, file copies, buffers, crash dumps, or backups may still retain that data.

### 15.2. Inspecting Logger Frameworks When DEBUG/TRACE Is Enabled

When raising log levels for Spring LDAP, JNDI providers, or the TLS stack:

- Preview output in a test environment with synthetic data.
- Inspect filters, DNs, attribute values, endpoints, and exception messages.
- Enable logging per package and for a bounded duration.
- Never leave broad `TRACE` enabled in production by default.
- Follow a clear procedure to turn levels back down after investigation.

Never assume a framework logger automatically redacts application data.

## 16. Complete Diagnostic Logging Adapter Example

An adapter can combine the classifier, HMAC references, and allowlisted fields:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ldap.NamingException;

public final class DirectoryDiagnostics {
    private static final Logger log =
        LoggerFactory.getLogger(DirectoryDiagnostics.class);

    private final LdapErrorClassifier classifier;
    private final DirectoryReferenceFactory references;

    public DirectoryDiagnostics(
            LdapErrorClassifier classifier,
            DirectoryReferenceFactory references) {
        this.classifier = classifier;
        this.references = references;
    }

    public void recordFailure(
            String operation,
            String directoryAlias,
            String baseAlias,
            String queryId,
            String rawDn,
            long durationMs,
            int attempt,
            String correlationId,
            NamingException exception) {

        String category = classifier.classify(exception);
        String targetRef = "UNAVAILABLE";

        try {
            if (rawDn != null && !rawDn.isBlank()) {
                targetRef = references.referenceForDn(rawDn);
            }
        } catch (Exception referenceFailure) {
            // Do not log the referenceFailure object or message.
            log.warn(
                "event=ldap.dn_reference.failed directory={} queryId={} correlationId={} failureClass={}",
                directoryAlias,
                queryId,
                correlationId,
                referenceFailure.getClass().getName()
            );
        }

        log.error(
            "event=ldap.operation.failed operation={} category={} directory={} baseAlias={} queryId={} targetRef={} durationMs={} attempt={} correlationId={} exceptionClass={}",
            operation,
            category,
            directoryAlias,
            baseAlias,
            queryId,
            targetRef,
            Math.max(0, durationMs),
            Math.max(1, attempt),
            correlationId,
            exception.getClass().getName()
        );
    }
}
~~~

This is a structural example; add enum/alias validation and key management in real applications. If HMAC generation fails, the adapter still logs the event with `targetRef=UNAVAILABLE`; never fall back to logging the raw DN to compensate for an HMAC error.

### 16.1. Do Not Pass Arbitrary Raw Requests to the Adapter

The adapter should accept an operation enum, `directoryAlias`/`baseAlias` from configuration, a fixed `queryId`, `rawDn` used solely internally to compute the HMAC and discarded, and a validated `correlationId`.

Never pass an arbitrary `Map` containing the entire request or `Attributes`. Doing so makes the allowlist fragile whenever new fields are added in code.

## 17. Redaction and Diagnostics Test Matrix

Tests must verify logs **do not contain** sensitive data, not merely that the logger was invoked.

| ID | Input / Scenario | What to Verify |
| --- | --- | --- |
| LOG01 | CommunicationException | Log contains category and exception class |
| LOG02 | AuthenticationException | No password or raw DN |
| LOG03 | Exception message contains email | Email does not appear in logs |
| LOG04 | Cause contains SSLHandshakeException | Cause class classified; message not logged |
| LOG05 | matchedDN has real name | Only target reference or presence flag |
| LOG06 | diagnosticMessage contains UID | Absent from logs/API |
| LOG07 | Referral URL contains internal hostname | Only alias or `UNMAPPED` logged |
| LOG08 | Filter contains email | Log shows only query ID/template version |
| LOG09 | `userPassword` attribute | Value never appears at any log level |
| LOG10 | Attributes contain mail/telephone | Raw values never logged |
| LOG11 | DN has comma/plus/backslash | HMAC hides DN and handles consistently per policy |
| LOG12 | Two events with same DN and key version | Produce identical HMAC reference |
| LOG13 | HMAC key version changes | Reference shows new key version; rotation managed |
| LOG14 | HMAC key unavailable | Logs `targetRef=UNAVAILABLE`, no raw DN fallback |
| LOG15 | Username has CR/LF | Correlation/identifier rejected or replaced with new ID |
| LOG16 | Overly long correlation ID | New ID generated |
| LOG17 | Correlation ID has control characters | No forged log line appears |
| LOG18 | Exception logged at ERROR | Logger does not receive raw `Throwable` |
| LOG19 | DEBUG/TRACE enabled in test | Verify framework/provider emits no raw secrets |
| LOG20 | API receives NamingException | Response lacks message, DN, or stack trace |
| LOG21 | LDAP code 49 | Does not publicly confirm specific username/password |
| LOG22 | LDAP code 32 | Does not claim entry definitely absent from entire directory |
| LOG23 | Unknown result code | Logs `UNKNOWN`; does not crash or parse message |
| LOG24 | Invalid filter | Fails fast, no retry |
| LOG25 | Schema violation | No automatic retry |
| LOG26 | Communication failure on Search | Bounded retry if deadline and policy permit |
| LOG27 | Communication failure after Add | Read-back/reconcile before retrying |
| LOG28 | Timeout after Modify | Outcome unknown until state verified |
| LOG29 | Pool exhausted | Not classified as authentication failure |
| LOG30 | Non-allowlisted referral | Not followed; credentials not forwarded |
| LOG31 | Cache fallback | Used only where stale allowed; source/age marker present |
| LOG32 | Log flood from Bind failures | Rate limiting/metrics preserve signal |
| LOG33 | MDC with thread pool | Correlation ID cleared after request |
| LOG34 | Concurrent requests | Correlation IDs do not bleed across threads |
| LOG35 | Log backend unavailable | Clear fail-open/fail-closed policy without leaking data |

### 17.1. Testing with Captured Log Output

~~~java
@Test
void doesNotLogSensitiveDirectoryDetails() {
    String rawDn =
        "uid=lan.nguyen,ou=Finance,dc=corp,dc=example";
    String rawEmail = "lan.nguyen@example.org";
    String rawPassword = "test-only-secret";

    // Call service with an LDAP test double throwing an exception with a fake message
    // containing the test DN, email, and password.
    invokeFailingDirectoryOperation(rawDn, rawEmail, rawPassword);

    String captured = testLogAppender.contents();

    assertFalse(captured.contains(rawDn));
    assertFalse(captured.contains(rawEmail));
    assertFalse(captured.contains(rawPassword));
    assertTrue(captured.contains("ldap.operation.failed"));
    assertTrue(captured.contains("correlationId"));
}
~~~

`testLogAppender` and `invokeFailingDirectoryOperation` are helpers provided by the test project. Use synthetic secrets dedicated to tests; never put production secrets in fixtures.

### 17.2. Verify Downstream Sinks as Well

Beyond the primary appender, check console output, file appenders, async logging queues, error reporting/exception trackers, APM span attributes, audit streams, and crash/diagnostic dumps if any. Redaction in one logger does not guarantee data will not appear in another sink.

## 18. Incident Investigation Workflow with Masked Logs

Given a `correlationId`, operators can:

1. Search all events by correlation/trace ID.
2. Inspect `directoryAlias`, `baseAlias`, `queryId`, and `operation`.
3. Inspect error category, exception class, cause class, and result code if available.
4. Compare duration, attempt count, and pool metrics.
5. Check deployment/configuration version at the time of the failure.
6. If a specific entry must be located, resolve `targetRef` via an authorized, audited lookup procedure without exposing a public HMAC oracle.
7. If still insufficient, enable controlled diagnostics in an appropriate environment with synthetic data or restricted access.

Never ask operators to paste DNs/emails/passwords into public tickets to investigate. Start with correlation ID, query ID, and directory alias.

### 18.1. Elevated Diagnostics Procedure

Some incidents require deeper visibility. The procedure should require an approver or incident role; enable logging only for a specific directory alias/query; auto-expire after a fixed window; use test accounts or pseudonymized data when possible; never log passwords, private keys, or Bind credentials under any circumstance; store output in a restricted-access sink with short retention; and review/delete artifacts post-incident per policy.

Elevated diagnostics is never a justification for leaving raw LDAP protocol tracing enabled indefinitely in production.

## 19. Common Design Mistakes

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| `log.error("LDAP failed", ex)` for every error | Cause/message may contain DN/diagnostics | Log exception class and allowlisted fields |
| Logging `getMessage()` | Unstable text; may contain PII | Use error categories |
| Logging `getResolvedName()`/`getRemainingName()` | Leaks DNs | Use HMAC reference or omit |
| Logging `matchedDN` | Leaks parent entry/OU | Log presence flag or HMAC |
| Logging `diagnosticMessage` | Unstandardized server text; may be sensitive | Never log raw text |
| Logging raw Search filters | Leaks usernames/emails and query values | Log query ID/template version |
| Logging entire `Attributes` | Leaks PII, group membership, password hashes | Log allowlisted metadata only |
| Unkeyed SHA-256 for DNs | Vulnerable to dictionary guessing | Use HMAC with secret key |
| Hardcoding HMAC key | Breaks reference protection | Use secret manager/KMS and rotation |
| Logging unvalidated correlation IDs | Log injection or forged entries | Allowlist, length cap, regenerate |
| Returning LDAP exception messages in APIs | Enumeration and topology disclosure | Standardized response codes/messages |
| Parsing result codes from messages | Fragile across providers/locales | Use structured results or `UNKNOWN` |
| Retrying every exception | Lockouts, load amplification, duplicate writes | Policy per category/operation |
| Retrying Add/Modify right after timeout | Operation may already have applied | Read-back/reconciliation |
| Plaintext/anonymous fallback | Credential exposure or ACL bypass | Fail closed |
| Cache fallback for authorization checks | Stale data grants wrong permissions | Fail closed per auth policy |
| Using DN/email as metric labels | High cardinality and data leak | Enums/categories/aliases |
| Masking only in log backend | Raw data already hit other sources/sinks | Redact before logging |

## 20. Implementation Checklist

1. **Inventory data:** identify what DNs, filters, attributes, diagnostics, referrals, and causes can contain.
2. **Define allowlists:** operation, error category, exception class, result code, duration, attempt, alias, and correlation ID.
3. **Never log secrets:** passwords, `userPassword`, tokens, private keys, and Bind credentials.
4. **Mask DNs:** omit raw DNs or generate HMAC references with securely managed keys.
5. **Never log raw filters:** use query IDs/template versions and controlled scope/limits.
6. **Never log attribute values:** log only allowlisted attribute names if genuinely needed.
7. **Never log raw diagnostics:** strip `diagnosticMessage`, `matchedDN`, and referral URIs.
8. **Classify by type:** use Spring LDAP exception classes and cause classes rather than parsing messages.
9. **Allow `UNKNOWN`:** never guess result codes or root causes.
10. **Isolate API responses:** never return exception messages, DNs, referrals, or stack traces.
11. **Safe correlation:** validate headers, bound length, and clear MDC in `finally`.
12. **Prevent log injection:** use a JSON encoder and allowlists for all request-derived values.
13. **Policy-driven retries:** retry only safe transient operations with backoff/jitter/deadlines.
14. **Read-back on uncertain outcomes:** never retry writes blindly.
15. **Conditional fallback:** allowlisted endpoints, TLS, and matching consistency; never downgrade.
16. **Low-cardinality metrics:** never use DNs, emails, or usernames as labels.
17. **Protect log storage:** access controls, encryption, auditing, and retention.
18. **Check all sinks:** console, files, APM, error trackers, audits, and async queues.
19. **Test redaction:** inject fake DNs/emails/passwords into exception messages and assert they never appear.
20. **Time-bounded elevated diagnostics:** authorized, audited, and auto-expiring.

## 21. Self-Check Questions

1. **Why can a DN be sensitive data?** RDNs can contain names, UIDs, emails, or employee IDs; OUs reveal organizational structure.
2. **Should you log whole `NamingException`s as `Throwable` in production?** Not by default; messages/causes may carry DNs or sensitive diagnostics.
3. **Is `diagnosticMessage` a stable API to parse?** No; RFC 4511 does not standardize its contents.
4. **What can `matchedDN` expose?** Parent entries, OUs, or the existence/absence of data.
5. **Why is a result code not complete proof?** Servers may substitute codes to avoid disclosure and extensions can add new codes.
6. **Which class does Spring LDAP's `NamingException` extend?** `org.springframework.core.NestedRuntimeException`.
7. **Is `getResolvedName()` safe to log?** Not by default; it can contain resolved DNs.
8. **Why should you not parse code 49 from exception messages?** Messages depend on provider/server/locale and have no stable contract.
9. **What is an HMAC DN used for?** Producing a key-versioned pseudonymous reference to correlate events without logging DNs.
10. **Does HMAC make data completely anonymous?** No; it still links events and requires access and retention controls.
11. **Why is a plain hash weaker than HMAC?** DNs are often guessable; unkeyed hashes are vulnerable to dictionary lookups.
12. **Should raw Search filters be logged?** No; log query ID, scope, and limits.
13. **Do attribute names carry the same risk as attribute values?** No; values are usually more sensitive, though attribute names should also be allowlisted.
14. **Must client-supplied correlation IDs be validated?** Yes; bound length/characters and strip control characters to prevent log injection.
15. **Why must MDC be cleared in `finally`?** Thread pools reuse threads and could leak correlation IDs across requests.
16. **Should `AuthenticationException` be retried?** Not automatically; it can increment lockout counters.
17. **What do you do if Add times out after sending the request?** Read-back to check whether the entry was created before retrying.
18. **Is pool exhaustion a wrong password?** No; it is a resource/borrow error and must be classified separately.
19. **Should you fall back from LDAPS to plaintext on TLS errors?** No; always fail closed.
20. **Can stale caches verify permissions when LDAP is unavailable?** Only where policy permits stale data; never use stale caches to grant sensitive permissions.
21. **What should be logged when no structured LDAP result code is available?** `resultCode=UNKNOWN`, plus controlled exception class and cause class.
22. **Can a log backend replace redaction at the source?** No; raw data may already have reached files, queues, or other sinks before masking.

## References

- [Spring LDAP — Exception package summary](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/package-summary.html)
- [Spring LDAP — NamingException API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/NamingException.html)
- [Spring LDAP — AuthenticationException API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/AuthenticationException.html)
- [Spring LDAP — CommunicationException API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/CommunicationException.html)
- [RFC 4511 — LDAP Protocol, Result Message and Result Codes](https://datatracker.ietf.org/doc/html/rfc4511)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/how-to/logging.html)

**Key takeaway:** Preserve troubleshooting power using event names, operations, error categories, exception classes, verified result codes, directory/base aliases, query IDs, durations, attempt counts, and correlation IDs. DNs can contain PII; when correlation is needed, use key-versioned HMAC references with managed secrets rather than plain hashes. Never log raw filters, attribute values, `matchedDN`, referral URIs, `diagnosticMessage`, exception messages, or Bind credentials. Classify errors by exception type and structured metadata; when details are insufficient, use `UNKNOWN` instead of guessing. Standardize API responses, base retries on category and idempotency, and enforce access controls, retention, and redaction tests across every log sink.
