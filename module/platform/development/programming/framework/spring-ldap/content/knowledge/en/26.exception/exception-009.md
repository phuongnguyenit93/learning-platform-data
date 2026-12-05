# Preserving DN, Filter, and Operation Context in Error Logs

## 1. Why Do LDAP Errors Need Context?

A Java service using **Spring LDAP** can query users, check groups, authenticate via bind, and modify entries through `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM). Those operations work with LDAP-specific concepts: **Distinguished Name (DN)**, **search filter**, **base DN**, **search scope**, attribute lists, operation types, and bind account identities.

If the log only records:

~~~text
ERROR LDAP operation failed: NamingException
~~~

then on-call engineers cannot easily tell which query, directory branch, server, or operation failed. A `SEARCH` under `ou=people` might fail because of an invalid filter, while a `MODIFY` under `ou=groups` fails due to insufficient permissions; those two failures require completely different investigations.

In the **Exception** chapter, this lesson teaches how to **preserve DN, filter, and operation context when logging errors** so requests can be traced accurately while protecting personal data and LDAP secrets. "Preserving context" does not mean dumping the entire raw request: DNs and filters can contain people's names, emails, phone numbers, employee IDs, or sensitive data. The goal is to **record enough signal to diagnose issues, in a controlled format**.

After this lesson, you will be able to:

- Identify useful log fields for `SEARCH`, `BIND`, `COMPARE`, `ADD`, `MODIFY`, and `DELETE`.
- Preserve **DN and filter structure** by logging allowlisted portions, templates, and redacted states.
- Add trace IDs, logical endpoints, durations, failure stages, and exception categories.
- Write structured logs in Spring LDAP code and rethrow errors so causes are not lost.
- Test that logs remain diagnostic without leaking passwords, sensitive filter values, or personal data.

## 2. Valuable Information for Error Diagnosis

A log event should answer: **what was attempted, where, under what conditions, against which endpoint, at which step did it fail, and which request does it correlate to?**

| Context Field | Controlled Example | Purpose | Security Note |
| --- | --- | --- | --- |
| `event` | `ldap.operation.failed` | Identify a stable event for filtering/counting | Use a fixed constant name |
| `operation` | `SEARCH`, `MODIFY`, `BIND` | Identify which operation type failed | Do not turn credentials into operation names |
| `base_dn` or `dn_shape` | `ou=people,dc=example,dc=org` | Identify the directory branch or object type | Mask RDNs containing names/emails/UIDs if needed |
| `filter_template` | `(uid={value})` | Identify query conditions and matched attributes | This is a **log template**, not a filter to send verbatim to the server |
| `filter_fields` | `uid`, `objectClass` | Distinguish structural/query bugs | Do not log user values unless permitted |
| `scope` | `SUBTREE` | Distinguish single-entry, one-level, and subtree searches | Use labels per application policy |
| `requested_attrs` | `[cn,mail]` | Identify requested attributes | Attribute names can also be sensitive per policy |
| `target` | `primary_directory` | Identify which logical LDAP cluster to investigate | Not required to expose internal hostnames in public logs |
| `auth_identity_kind` | `service_account` | Distinguish service account binds from user binds | Never log passwords or tokens |
| `stage` | `CONNECT`, `TLS`, `BIND`, `SEARCH` | Separate infrastructure failures from query failures | Only log stages the application actually knows |
| `duration_ms` | `84` | Spot latency and timeouts | Numeric value; contains no payload |
| `error_type` | `CommunicationException` | Group root causes | Avoid dumping full messages that embed payloads |
| `trace_id` or `correlation_id` | ID issued by tracing system | Correlate LDAP logs across requests and services | Never use raw unvalidated input directly as an ID |

**Not every operation has a filter.** `BIND`, `ADD`, `MODIFY`, and `DELETE` primarily target a DN; `SEARCH` also involves a base DN, search scope, filter, and requested attributes. Every event should carry an explicit **operation** instead of a generic error string.

### 2.1. Example of Sparse vs. Context-Rich Logs

Too little information:

~~~text
WARN LDAP error
~~~

Traceable log without placing personal data in the message:

~~~text
event=ldap.operation.failed
trace_id=9b20f1d8
operation=SEARCH
target=primary_directory
stage=SEARCH
base_dn=ou=people,dc=example,dc=org
filter_template=(uid={value})
filter_params=[REDACTED]
scope=SUBTREE
duration_ms=84
error_type=CommunicationException
~~~

Fields can be emitted via a structured logger as JSON rather than multiple lines as shown. The exact log format may vary by framework; what matters is **stable field names, safe values, and enough information to link back to the originating operation**.

## 3. Logging Useful DNs Without Leaking Data

A DN identifies an entry in LDAP; for example:

~~~text
uid=an.nguyen,ou=people,dc=example,dc=org
~~~

Components like `ou=people` and `dc=example,dc=org` are usually helpful for locating the failing branch. However, `uid=an.nguyen` is a user identifier and can constitute personal data; RDNs such as `cn=Nguyễn Văn A` or `mail=...` are even more sensitive.

Choose logging granularity according to data policy:

| Scenario | Information to Keep | Information to Mask |
| --- | --- | --- |
| Searching an employee branch | Branch-level base DN `ou=people,dc=example,dc=org` if allowed | UID/email values in RDNs or filters |
| Modifying a specific entry | `operation=MODIFY`, `dn_parent`, `rdn_attribute=uid`, correlation ID | `rdn_value` containing personal identifiers |
| Deleting a group entry | `operation=DELETE`, entry type, and group branch | Sensitive group names or full DNs depending on classification |
| Service account bind | `auth_identity_kind=service_account`, approved alias | Passwords, secrets, sensitive bind DNs |
| End-user bind | `auth_identity_kind=end_user`, trace ID | Full user DN, passwords, and authentication data |

For internal environments with restricted log access, an organization may permit logging certain full DNs for investigation. That decision should be grounded in **data classification, purpose, and retention limits**, never assuming "a DN isn't a password so it can be logged freely".

### 3.1. A DN Is Not a String to Split Arbitrarily by Commas

DNs use special syntax per RFC 4514. An RDN value can contain escaped commas, special characters, or multi-valued components:

~~~text
cn=Doe\, Jane,ou=people,dc=example,dc=org
~~~

Splitting a DN with `split(",")` can corrupt its structure and cause improper log masking. When parsing a DN is required, use a proper parser such as `javax.naming.ldap.LdapName` or Spring LDAP DN utilities, then apply a **field-specific allowlist policy**. Never assume a parser automatically masks PII; redaction is a separate responsibility.

Without a reliable sanitization mechanism, log `dn_kind=person_entry` and an approved `base_dn` instead of printing raw `target_dn`. You can also add a safely generated internal reference ID to look up the corresponding record in an authorized system.

## 4. Preserving Filters and Query Structure Without Exposing Values

LDAP filters are critical when diagnosing `SEARCH` errors: wrong attributes, mismatched parentheses, empty values, overly broad queries, or schema-incompatible filters can all cause failures.

Example filter:

~~~text
(&(objectClass=person)(uid=an.nguyen))
~~~

The structure `(&(objectClass=person)(uid=...))` helps investigators, yet `an.nguyen` can be PII. Therefore, distinguish three types of data:

- **Executed filter:** the filter built or sent to the LDAP server by the library, containing concrete values.
- **Filter template/shape:** the expected structure defined by the application for logging, e.g., `(&(objectClass=person)(uid={value}))`.
- **Parameter values:** `uid`, email, phone number, or user-supplied predicates; masked or processed according to policy.

**A filter template in logs is not a valid LDAP filter for execution.** The `{value}` placeholder simply marks parameter positions in diagnostic records. When needing to verify encoding/escaping bugs, reproduce in a lab with synthetic data and inspect how the API builds the real filter.

### 4.1. Using Safe Filter-Building APIs

Spring LDAP provides `LdapQueryBuilder` to construct filters from attribute names and values. For example:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

ldapTemplate.search(
    query().base("ou=people").where("uid").is(uid),
    (org.springframework.ldap.core.AttributesMapper<String>)
        attrs -> (String) attrs.get("cn").get()
);
~~~

With this API, the application does not manually concatenate `"(uid=" + uid + ")"` from input. **Do not use masked value logging as an excuse to skip escaping/filter validation.** Query-building safety and log data safety are two distinct concerns.

If full filters must be recorded to investigate a specific incident, use a **controlled diagnostic channel** with explicit authorization, data scope, activation window, and retention policy. Never enable raw filter logging by default on systems holding personal data; exception log messages can also accidentally echo raw filters.

### 4.2. Preventing Log Injection and Oversized Logs

DNs, filters, or user-supplied values can contain newlines, control characters, unusual Unicode, or very long strings. Inserted directly into text logs, they allow attackers to forge log lines or inflate log volume.

Use structured loggers, length limits, allowlist-based redaction, and **normalize untrusted identifier fields** before logging. A safe, consistent `[REDACTED]` marker is far better than partial masking that still lets multiple fields correlate to identify a user.

## 5. Operation Context: Knowing Exactly Which Operation Failed

Beyond DNs and filters, log the context known to the application **at the moment of the LDAP call**. Do not rely solely on `Exception#getMessage()` to reconstruct context, since exceptions may be translated or lack detail.

| Operation | Fields to Include | Avoid Logging |
| --- | --- | --- |
| `SEARCH` | Base DN, filter template, scope, allowlisted attribute names, intended limit/timeout | Search values containing PII, full results |
| `BIND` / authentication | Bind kind (service/user), TLS mode, target alias, failure stage, trace ID | User DN/password, bind tokens, or bind passwords |
| `COMPARE` | Sanitized entry DN, compared attribute | Sensitive comparison values |
| `ADD` | Parent DN, object class/entry kind, operation, trace ID | Full input attributes, secrets |
| `MODIFY` | Safe entry DN representation, modified attribute names, modification type, trace ID | Old/new values, passwords, or HR data |
| `DELETE` | Safe DN representation, entry kind, trace ID | PII in full DNs unless authorized |
| `MODIFY DN` / rename | Permitted old/new parent DNs, operation type | Sensitive RDN values on either side |

For `MODIFY`, listing **attribute names** is often enough to diagnose a schema or ACL error without logging the modified contents. For example:

~~~text
event=ldap.operation.failed
operation=MODIFY
target=primary_directory
entry_kind=person
dn_parent=ou=people,dc=example,dc=org
rdn_attribute=uid
rdn_value=[REDACTED]
changed_attributes=[telephoneNumber,displayName]
error_type=NoSuchAttributeException
trace_id=c5e19a40
~~~

Even attribute names can reveal sensitive activity (such as changing privileges or special groups); classify and restrict log access accordingly.

### 5.1. Trace ID, Endpoint, and Timing

A system-generated trace ID correlates LDAP failures with HTTP requests, background jobs, messages, or batch tasks without placing usernames in logs. Adding `target=primary_directory` or a configured alias separates primary LDAP from standby endpoints. If identifying exact physical nodes is necessary, store full hostnames in **restricted infrastructure logs**, while general application logs use aliases.

`duration_ms` highlights timeouts or abnormal slowness. When retries occur, include `attempt` or `retry_count` and the final outcome so multiple attempts are not miscounted as separate incidents.

Never log arbitrary endpoint aliases sourced from user input; use fixed configured names. If a trace ID originates from a client, validate its format and length, or use an internal ID issued by the tracing layer.

## 6. Example: Context-Aware Logging in Spring LDAP

The following code logs **operation name, approved base DN, filter template, redacted parameter state, endpoint alias, latency, and exception type**, then rethrows the exception for upper layers to handle. The example assumes `LdapTemplate` is configured with a secure `LdapContextSource` (enforcing LDAPS or StartTLS).

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectorySearchService {
    private static final Logger LOG =
        LoggerFactory.getLogger(DirectorySearchService.class);

    private static final String LOGGED_BASE_DN =
        "ou=people,dc=example,dc=org";
    private static final String FILTER_TEMPLATE =
        "(uid={value})";

    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        long startNanos = System.nanoTime();

        try {
            return ldapTemplate.search(
                query()
                    .base("ou=people")
                    .where("uid").is(uid),
                (AttributesMapper<String>) attributes ->
                    (String) attributes.get("cn").get()
            );
        } catch (org.springframework.ldap.NamingException ex) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startNanos
            );

            // MDC traceId managed and normalized by the tracing system.
            String traceId = MDC.get("traceId");

            LOG.warn(
                "event={} operation={} target={} base_dn={} " +
                "filter_template={} filter_params={} duration_ms={} " +
                "error_type={} trace_id={}",
                "ldap.operation.failed",
                "SEARCH",
                "primary_directory",
                LOGGED_BASE_DN,
                FILTER_TEMPLATE,
                "[REDACTED]",
                elapsedMs,
                ex.getClass().getSimpleName(),
                traceId
            );

            // Do not swallow the error; preserve original exception/cause.
            throw ex;
        }
    }
}
~~~

Here `LOGGED_BASE_DN` is a **branch approved by logging policy**, not a user-supplied DN string. Likewise, `FILTER_TEMPLATE` is declared in application code and kept in sync with the query structure; the `uid` parameter never appears in logs. In real systems, when filters are complex or built dynamically, maintain a consistent shape/metadata representation so logs never misdescribe the actual query.

Design notes on the example:

- `org.springframework.ldap.NamingException` represents LDAP exceptions translated by Spring LDAP from JNDI; other runtime errors or mapper failures should be classified at appropriate boundaries. Do not assume every `RuntimeException` is an LDAP error.
- Catching at **the site that knows the operation and arguments** avoids generic HTTP-layer logging where context has already been lost.
- `LOG.warn(...)` intentionally omits `ex` as the trailing argument: stack traces and `ex.getMessage()` may contain sensitive data. In restricted diagnostic logs, you may log stack traces after assessing leak risks and access controls.
- `throw ex` preserves the exception so callers can decide handling or translate to domain errors; logging never replaces exception propagation.
- If the project uses structured logging/JSON encoders, emit stably named fields rather than re-parsing message text. Never put unsanitized data into shared request-scoped MDC.

### 6.1. When Filters or DNs Are Built Dynamically

Do not log a static template if a query can vary between `AND`, `OR`, extra group predicates, or tenant-specific base DNs. Build logging metadata in the **exact same place** that constructs the query: operation, validated branch, filter shape, and allowlisted attribute names. When a sensitive field cannot be safely redacted, store `[REDACTED]` alongside an internal trace token. Logs must reflect the actual code path executed rather than guessing from exception messages.

### 6.2. Avoid Logging the Same Failure at Every Layer

If `DirectorySearchService` already logged the event with a trace ID, upper HTTP/service layers can convert the error into an appropriate response **without repeating the full log stack**. Duplicate logging across layers multiplies sensitive data, skews incident counts, and can fire multiple alerts for a single request.

A useful convention is: **the layer with LDAP context logs the technical event**, while outer layers log the business outcome or HTTP status under the same trace ID. Both layers do not need to reprint DNs/filters.

## 7. Preserving Error Cause When Translating Exceptions

Java JNDI defines `javax.naming.NamingException` and its subclasses. Spring LDAP translates many JNDI errors into runtime exceptions within the Spring LDAP exception hierarchy. Consequently, messages at the controller layer may differ from the underlying server error; logging only the outermost error name loses sight of the failing stage.

In logs, alongside `error_type`, you can emit an **application-standardized error code**:

| Incident Group | Common Signals | Helpful Additional Context | Handling Direction |
| --- | --- | --- | --- |
| Entry not found | `NameNotFoundException` | Operation, base DN, filter shape | Check DN/filter; sometimes a normal business outcome |
| Schema or attribute | `NoSuchAttributeException`, schema errors | Operation, entry type, attribute names | Check schema and operation structure |
| Insufficient permissions | `NoPermissionException` or LDAP insufficient access | Operation, target alias, auth identity kind | Check ACLs and bind identity |
| Invalid credentials | `AuthenticationException` / invalid credentials | `stage=BIND`, service/user bind | Check DN, credentials, policies; never log passwords |
| Network or server drop | `CommunicationException`, `ServiceUnavailableException` | `stage=CONNECT/SEARCH`, target, duration, attempt | Inspect network/timeout/server; evaluate retry |
| TLS/certificate | JSSE/PKIX error inside cause chain | `stage=TLS`, TLS mode, target | Inspect truststore, SAN/hostname, chain |
| Invalid filter | LDAP filter parse error or schema-related error | Filter template and field names | Verify filter builder and reproduce with synthetic data |

Exact exception names and errors depend on Spring LDAP version, JNDI provider, and directory server. **Never infer retryability from a class name alone**: you need the operation, connection state, and whether the server may already have executed the operation.

### 7.1. Preserving the Cause Chain While Controlling Log Content

To support proper error handling, **rethrow the original exception** or wrap it in a domain exception with `cause` rather than constructing an empty exception:

~~~java
try {
    performDirectoryOperation();
} catch (org.springframework.ldap.NamingException ex) {
    // Example code: log sanitized context at the LDAP boundary.
    throw new DirectoryUnavailableException(
        "Directory operation failed; use trace ID for diagnostics",
        ex
    );
}
~~~

`DirectoryUnavailableException` and `performDirectoryOperation()` in the snippet are **hypothetical application components**, not built-in Spring LDAP classes/APIs. In production, define domain exception classes and wrap only appropriate errors; errors like entry not found should not be mechanically turned into "directory unavailable".

**Keeping `cause` on an exception does not mean printing the entire cause chain to general logs.** `NamingException#getMessage()`, `getResolvedName()`, or `getRemainingName()` may contain DNs, entry names, or sensitive values. Broadly accessible logs should stick to allowlisted fields; full stacks/causes belong only in restricted diagnostic channels where policy permits.

## 8. Logging and Retries Must Align with the Operation

The contexts of `SEARCH` and `MODIFY` also differ in retry behavior:

- A read-only `SEARCH` can undergo bounded retries after transient connection failures when policy allows and new connections use valid TLS.
- A `MODIFY`, `ADD`, or `DELETE` may already have been applied by the server before the response was lost. Blind retries can cause duplicate operations, corrupted results, or race failures.
- `invalidCredentials`, insufficient permissions, or invalid filter errors should generally **not** be retried repeatedly.

Accordingly, logs should record `operation`, `attempt`, `duration_ms`, and the processing status the application actually knows. For writes, avoid declaring `applied=false` when only a client-side timeout was observed.

### Example Distinguishing Two Scenarios

~~~text
event=ldap.operation.failed operation=SEARCH target=primary_directory
filter_template=(uid={value}) attempt=1 error_type=CommunicationException
retry_decision=bounded_retry

event=ldap.operation.failed operation=MODIFY target=primary_directory
dn_kind=person_entry attempt=1 error_type=CommunicationException
outcome=unknown retry_decision=manual_or_reconcile
~~~

These are illustrative labels. In production systems, retry decisions must depend on **operation semantics, side-effect risk, connection state, and idempotency policy**, not `error_type` alone.

## 9. Designing Safe and Operationally Useful Logs

### 9.1. Data Tiering and Log Access Control

An organization can separate logs into tiers:

1. **Default application logs:** safe fields such as event, operation, filter shape, approved base DN, endpoint alias, duration, and exception type.
2. **Traces/metrics:** trace ID, error rate by operation/endpoint, p95 latency, timeout/retry rate. Never place UIDs/emails or raw filters into metric labels due to **high cardinality** and PII risk.
3. **Restricted diagnostics:** when analyzing raw DNs/filters is genuinely required, enable only via an approval workflow with restricted viewers, scope, retention window, and redaction. Never enable by default in production.

Raw messages from an LDAP server can include unexpected data; never trust `ex.getMessage()` to be pre-sanitized. If server response content must be logged to investigate a specific incident, treat it as untrusted and potentially sensitive data.

### 9.2. Never Put These Items in Routine Logs

- Simple bind passwords, service account secrets, client certificate private keys, tokens, and end-user credentials.
- `userPassword` values, personal attributes, full `SearchResultEntry` payloads, or sensitive group memberships.
- Raw search filters containing emails, UIDs, employee IDs, phone numbers, or user inputs unless explicitly authorized.
- Full DNs with personal RDNs when tracing needs can be met with base DN and entry kind.
- TLS configuration strings containing truststore/keystore passwords or sensitive fields from exception messages.

Cap field lengths, redact data before writing, and enforce retention and access controls per policy. **Protecting logs is part of protecting LDAP data.**

### 9.3. Standardizing Field Names

Standardize across the module on names like `ldap.operation`, `ldap.target`, `ldap.base_dn`, `ldap.filter_shape`, `ldap.stage`, `ldap.error_type`, and `trace.id`. When using a JSON logger or OpenTelemetry, map to the organization's unified conventions for easy querying. Use bounded enum-like values for operation/stage/target instead of user-controlled strings.

Not every log entry needs every field. `SEARCH` includes a filter, while `MODIFY` includes modified attribute names and a masked target DN; what matters is **consistent field naming and redaction enforcement**.

## 10. Testing That Logs Are Useful Without Leaking Data

A test that merely asserts "`logger.warn` was called" is insufficient. Verify that log contents carry **accurate context**, expose no secrets, propagate exceptions, and cannot be forged via input.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Search fails | Test LDAP server/fake context triggers network error | Contains `operation=SEARCH`, accurate base DN and filter template, plus trace ID |
| Modify fails | Simulate ACL or schema error | Contains `operation=MODIFY` and allowlisted attribute types/names; no old/new values |
| Filter contains email/UID | Test input with fake PII | Log shows filter shape, zero identifying values |
| DN contains sensitive RDN | `cn=Nguyễn Văn A,ou=people,...` | Log shows only branch/entry kind or sanitized DN |
| Input contains newlines/control chars | Fake UID with `\r`, `\n`, and long string | Does not forge log events; content masked/truncated |
| TLS error | Test server presents untrusted certificate | `stage=TLS` if known, trace ID, and error type; no secrets logged |
| LDAP authentication fails | Bind with wrong test password | Password never logged; distinguishes BIND error from SEARCH error |
| Error crossing multiple layers | Invoke service and request handler | Does not repeat raw DN/filter across multiple logs |
| LDAP exception | Simulate exception translated by Spring LDAP | Exception or proper cause reaches handling layer |
| Retried request | Transient read error with attempt count | Accurate attempt/trace ID and outcome; no infinite retry |

### 10.1. Asserting Real Log Output

In tests, use the logging framework's test appender to inspect **actual emitted events** and assert:

~~~text
contains("operation=SEARCH") = true
contains("filter_template=(uid={value})") = true
contains("trace_id=") = true
contains("nguyen@example.org") = false
contains("secret-test-password") = false
contains("cn=Nguyễn Văn A") = false
~~~

This is a **test assertion pattern**, not code for a specific library. Also verify that the right exception/response propagates and log events are not duplicated. When testing monitoring tools, use synthetic data and test endpoints instead of real passwords or production directories.

## 11. Practice Exercise: Group Lookup Error

**Context:** An internal authorization application uses Spring LDAP. On every login, the service looks up the user by `uid` and reads `memberOf` to determine groups. A network incident causes the LDAP query to fail. Currently, the log only shows:

~~~text
ERROR LDAP failed: CommunicationException
~~~

The query code builds a filter equivalent to:

~~~text
(&(objectClass=person)(uid=an.nguyen))
~~~

The application connects via `ldaps://directory.example.org:636` using a service bind account and search base `ou=people,dc=example,dc=org`. The system includes a gateway-issued trace ID.

**Questions:**

1. Which context fields should be added to distinguish this incident from a group `MODIFY` failure?
2. Should raw `uid=an.nguyen`, the bind password, or `memberOf` values be logged? Why?
3. If someone sets `stage=BIND` solely because both failures throw `CommunicationException`, is that log accurate?
4. Write a sanitized log example that still suffices to locate the exact request and endpoint.
5. If the error occurs right after a `MODIFY` operation loses its response, should it automatically retry immediately?

**Suggested Solutions:**

1. Log `operation=SEARCH`, `target`, approved `base_dn`, `filter_template`, search scope, requested attribute names, `duration_ms`, `error_type`, and `trace_id`.
2. Do not log personal UIDs, bind passwords, or full group lists by default; they can constitute PII, authentication secrets, or sensitive authorization data. Keep `uid={value}` and `filter_params=[REDACTED]`.
3. No. `stage` must reflect the actual failing step. If the stage cannot be determined, log `UNKNOWN` or omit the field rather than guessing.
4. Example:

   ~~~text
   event=ldap.operation.failed trace_id=9b20f1d8 operation=SEARCH
   target=primary_directory stage=SEARCH
   base_dn=ou=people,dc=example,dc=org
   filter_template=(&(objectClass=person)(uid={value}))
   filter_params=[REDACTED] scope=SUBTREE
   requested_attrs=[memberOf] error_type=CommunicationException
   ~~~

5. Do not blindly retry write operations: the server may have already applied the change before the response was lost. Verify actual state and apply appropriate retry/idempotency controls.

## 12. Checklist and Summary

- [ ] Every LDAP error includes **operation** and **trace ID** to link to a request or job.
- [ ] `SEARCH` records **base DN, filter template, scope**, and log-permitted attributes; `MODIFY` records a safe DN representation and modified attribute names.
- [ ] RDN/filter values containing PII, bind passwords, tokens, sensitive attributes, and entry payloads are **redacted** before logging.
- [ ] Endpoint, TLS mode, stage, and duration reflect observed facts rather than guesses.
- [ ] Errors preserve **exception/cause** for upper layers; sensitive stacks/messages are kept out of public channels.
- [ ] Retries are decided by **operation and outcome**, with extra caution for `ADD`, `MODIFY`, and `DELETE`.
- [ ] Loggers guard against CR/LF injection, oversized strings, untrusted inputs, and high-cardinality metric labels.
- [ ] Tests verify both **context-rich logs** and **absence of secrets** in real output.

**Effective Spring LDAP error logging preserves the connection between DN, filter, operation type, and error cause at the LDAP call boundary.** At the same time, it restricts content to approved fields, redacts sensitive data, and maintains exception propagation so operators can investigate accurately without turning logs into a directory data leak.
