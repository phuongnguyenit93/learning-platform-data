# Restricting Logging of Attributes, Filters, and Credentials

## Lesson Objectives

In **SPRING_DATA_LDAP**, Java applications access a directory via **Spring Data LDAP repositories**, **LdapTemplate**, and LDAP bind mechanisms. When a query is slow, a bind fails, or an attribute cannot be read, logs help operations teams identify the cause. Yet an LDAP request can contain **DNs, usernames, emails, group memberships, search filters, and credentials**. Writing raw requests, full `Attributes`, or raw exception messages to logs can expose directory data and login secrets.

This lesson belongs to the **Observability** chapter and focuses on restricting what gets logged for **LDAP attributes, search filters, and credentials**. The goal is not to turn off observability, but to design telemetry sufficient for diagnosis without turning logs, metrics, or traces into a copy of the directory.

After this lesson, you will be able to:

- Classify LDAP data by sensitivity level and identify information that must never be logged.
- Design an **allowlist** for log events and a **denylist** for secrets/PII.
- Log operation, directory alias, search scope, attribute names, duration, and outcome without logging raw DNs/filters/attribute values.
- Configure safe Spring Boot/Spring LDAP log levels for production.
- Handle LDAP exceptions without leaking diagnostic messages, bind DNs, or data in the cause chain.
- Design metrics/tracing with low-cardinality labels without using usernames or DNs as labels.
- Distinguish application logs, security audits, metrics, traces, and health checks.
- Test redaction, log access control, retention, and traceability via correlation IDs.

## 1. Why Must LDAP Logging Be Restricted?

A single user lookup can generate observable data such as:

~~~text
Operation: search
Base DN: ou=people,dc=example,dc=org
Filter: (&(objectClass=inetOrgPerson)(uid=an))
Attributes: uid, cn, mail, telephoneNumber
Result:
  dn: uid=an,ou=people,dc=example,dc=org
  mail: an@example.org
  telephoneNumber: +84-28-5550-0101
~~~

These fields help during debugging, yet they also expose:

- **Organizational structure** via OUs, naming contexts, and DNs.
- **Personal identity** via `uid`, `cn`, `mail`, phone, and group membership.
- **Business rules** via filters, base DNs, and attribute names.
- **Login secrets** if full `BindRequest` objects, passwords, tokens, or connection settings are logged.
- **Internal system details** via hostnames, referral URLs, bind identities, and diagnostic messages.

Logs typically flow to many places: container stdout, files, log collectors, SIEMs, APM platforms, search indexes, and backups. People with log-read access may be a broader group than those authorized to read LDAP. Therefore, **directory access controls do not automatically restrict log access**.

### 1.1. Safe Observability Principles

1. **Log operation metadata**, never dump raw LDAP requests/responses.
2. **Allowlist fields** to record; never rely on "remembering to strip" individual sensitive fields.
3. **Never log credentials** at any log level, including DEBUG/TRACE.
4. **Never log raw filters, full DNs, or attribute values** by default.
5. **Never place personal data in metric labels** or trace baggage.
6. **Classify errors before logging**, avoiding logging uncontrolled exception messages directly.
7. Keep a **correlation ID** to link log events of the same request without logging usernames.
8. Restrict access permissions, retention, and exports of logs/traces/metrics.

## 2. Classifying LDAP Data Before Logging

| Data | Example | Risk | Default |
| --- | --- | --- | --- |
| **Bind password / user password** | Password in `BindRequest`, `userPassword`, `unicodePwd` | Account takeover, privilege escalation | **Strictly never log** |
| **Access token / client secret / private key** | Bearer token, bind secret | Unauthorized system access | **Strictly never log** |
| **Raw LDAP filter** | `(&(uid=an)(mail=...))` | Exposes identity, search criteria, and user input | Do not log; log filter category/template |
| **Full DN** | `uid=an,ou=people,dc=example,dc=org` | PII and internal structure | Do not log by default; use directory alias or protected ID |
| **Bind DN / service account DN** | `uid=svc-reader,ou=service,...` | Exposes technical account names and OU structure | Do not log; use `bindProfile`/`directoryAlias` |
| **Attribute values** | `mail`, `telephoneNumber`, `member`, `description` | PII, access rights, internal data | Do not log values |
| **Attribute names** | `uid`, `mail`, `member` | May reveal schema and use case | Log only when needed, via allowlist |
| **Base DN / naming context** | `ou=people,dc=example,dc=org` | Reveals directory topology | Use an alias such as `people-base` |
| **Server hostname / IP** | `ldap01.internal.example` | Reveals network topology | Use alias; details only in restricted ops channel |
| **LDAP result code category** | `INVALID_CREDENTIALS`, `TIMEOUT` | Low risk once normalized | Safe to log |
| **Duration / result count** | `42 ms` / `1 entry` | Low risk | Safe to log |
| **Correlation ID / operation ID** | Random UUID | Links related activity | Safe to log; never embed PII in ID |

**A raw filter does not become safe merely because it is properly escaped.** `LdapQueryBuilder` prevents LDAP filter injection; it does not hide user data from logs. Likewise, a syntactically escaped DN can still contain sensitive names and organizational hierarchy.

### 2.1. Allowlisting Beats Denylisting

Example allowed log event:

~~~json
{
  "event": "ldap.operation",
  "operation": "search",
  "directory": "people-primary",
  "baseAlias": "people",
  "scope": "SUBTREE",
  "filterType": "USER_BY_UID",
  "requestedAttributes": ["uid", "cn"],
  "resultCount": 1,
  "durationMs": 24,
  "outcome": "SUCCESS",
  "correlationId": "6c46e5f7-6c68-4f57-83a7-9e6a4b3a9a12"
}
~~~

This event answers: which operation, on which directory, using which scope, which query kind, which requested attributes, how long it took, and whether it succeeded.

Do not add fields such as:

~~~text
filter=(uid=an)
baseDn=ou=people,dc=example,dc=org
bindDn=uid=svc-reader,ou=service-accounts,...
attributes.mail=an@example.org
password=...
~~~

Never build events by serializing an entire request object and running regexes to strip a few keys. When a new field is added to the object, new secrets can silently leak into logs. **Construct log events strictly from approved fields.**

## 3. Never Log Credentials: Mandatory Rule

The following information must never enter logs, traces, metrics, audit events, exception details, or client error responses:

- Service bind passwords and user-entered passwords.
- `userPassword`, `unicodePwd`, password hashes, or credential material retrieved from the directory.
- OAuth access tokens, refresh tokens, API keys, session cookies, private keys, and TLS client certificate secrets.
- Full JNDI environment maps or `ContextSource` configurations containing secrets.
- Raw `BindRequest`s, protocol dumps, unfiltered packet captures, or debug payloads containing credentials.

**Never log hashed passwords assuming they are safe.** Hashes allow offline dictionary guessing, especially for weak passwords or legacy hash schemes. You do not need to log passwords to distinguish bind errors; log the operation and error category instead.

### 3.1. Keep Secrets Out of Source Code and Configuration Logs

Example configuration:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

`LDAP_BIND_PASSWORD` must come from a secret manager or environment secret injection. Never commit `.env` files with real values, and never print `Environment`, `ContextSource`, `LdapContextSource`, or bean configs to logs.

Avoid:

~~~java
log.debug("LDAP config: {}", ldapContextSource);
log.info("LDAP environment: {}", environment.getSystemProperties());
log.debug("Bind user={}, password={}", bindDn, password);
~~~

Even if `toString()` today does not print the password, do not rely on that implementation detail. A wrapper, library upgrade, or custom bean can serialize more fields later.

## 4. Restricting Logging in Spring Boot and Spring LDAP

Spring Boot uses a logging facade; applications typically use **SLF4J** with a backend like Logback. Spring LDAP and JNDI libraries can emit logs at varying levels depending on version and configuration.

If the application needs metrics and health endpoints, you can add:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

The Prometheus registry is needed only if your system actually scrapes with Prometheus; choose the registry matching your organization's observability platform. Manage dependency versions through a compatible Spring Boot dependency management/BOM.

Production should start with low-verbosity log levels:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework.ldap: INFO
    org.springframework.data.ldap: INFO
    org.springframework.security.ldap: INFO
~~~

Exact logger package names may vary by dependency/version. Inspect active loggers in your app and test log output. **Never leave DEBUG/TRACE enabled across entire LDAP packages in production by habit**, especially without knowing everything the library logs.

If temporary debugging is necessary:

1. Use a test environment or canary with synthetic data.
2. Target the exact logger and exact time window.
3. Verify actual output using test data with synthetic secret markers.
4. Ensure appenders do not write requests/responses, filters, passwords, or attribute values.
5. Set an expiration to disable debug and verify log levels revert.

### 4.1. Never Dump Entire `Attributes` or `Context` Objects

Avoid:

~~~java
ldapTemplate.search(query, (ContextMapper<PersonEntry>) context -> {
    log.debug("LDAP result: {}", context);
    return mapper.map(context);
});
~~~

`DirContextOperations`, `Attributes`, `Attribute`, `SearchResult`, and `NamingEnumeration` can hold directory data. Avoid calling `toString()` for debugging or serializing them to JSON.

Log metadata instead:

~~~java
log.debug(
    "LDAP entry mapped operation={} directory={} requestedFields={} outcome={}",
    "user-profile-read",
    "people-primary",
    "uid,cn,mail",
    "SUCCESS");
~~~

Here `requestedFields` is an allowlisted list of attribute names, not attribute values. If schema field names themselves are sensitive in your environment, replace them with a projection alias such as `user-basic`.

### 4.2. Never Log Raw Filters

Avoid:

~~~java
String filter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
log.debug("LDAP search filter={}", filter);
~~~

Even when a filter is built with `LdapQueryBuilder`, never log `query.toString()` or the filter string for convenience. Use a code-defined **`filterType`** instead:

~~~java
log.info(
    "LDAP search started directory={} filterType={} scope={} projection={}",
    "people-primary",
    "USER_BY_UID",
    "SUBTREE",
    "USER_BASIC");
~~~

`USER_BY_UID` describes the query's intent without containing the `uid` value. When investigating a specific request, use the correlation ID and a controlled audit system.

## 5. Designing Log Events for LDAP Operations

A useful log event should include fields such as:

| Field | Meaning | Example |
| --- | --- | --- |
| `event` | Event name | `ldap.operation` |
| `operation` | Operation type | `search`, `lookup`, `bind`, `modify`, `rename`, `delete` |
| `directory` | Configured alias | `people-primary` |
| `baseAlias` | Alias of search base | `people` |
| `filterType` | Query name in code | `USER_BY_UID` |
| `scope` | Search scope | `OBJECT`, `ONELEVEL`, `SUBTREE` |
| `projection` | Approved attribute set | `USER_BASIC` |
| `resultCount` | Result count | `1` |
| `durationMs` | Duration | `24` |
| `outcome` | Normalized outcome | `SUCCESS`, `FAILURE`, `TIMEOUT` |
| `errorCategory` | Error category | `INVALID_CREDENTIALS`, `ACCESS_DENIED` |
| `correlationId` | Link to HTTP request/job | Random UUID |
| `attempt` | Attempt number | `1` |

Not every event needs every field. **Bind** has no search scope; **modify** may record modification type without old/new values; **health checks** use a distinct operation name.

### 5.1. Event for Search

~~~json
{
  "event": "ldap.operation",
  "operation": "search",
  "directory": "people-primary",
  "baseAlias": "people",
  "filterType": "USER_BY_UID",
  "scope": "SUBTREE",
  "projection": "USER_BASIC",
  "resultCount": 1,
  "durationMs": 24,
  "outcome": "SUCCESS"
}
~~~

### 5.2. Event for Bind

~~~json
{
  "event": "ldap.operation",
  "operation": "bind",
  "directory": "people-primary",
  "bindProfile": "end-user-auth",
  "durationMs": 37,
  "outcome": "FAILURE",
  "errorCategory": "INVALID_CREDENTIALS"
}
~~~

Never log the bind DN, username, password, or raw LDAP result diagnostics. `bindProfile` is an application-defined alias, not the principal's DN string.

### 5.3. Event for Modify

~~~json
{
  "event": "ldap.operation",
  "operation": "modify",
  "directory": "people-primary",
  "targetType": "PERSON_ENTRY",
  "changeSet": "CONTACT_FIELDS",
  "attributeNames": ["mail", "telephoneNumber"],
  "durationMs": 18,
  "outcome": "SUCCESS"
}
~~~

`changeSet` is a business label; the event contains no DN, old values, new values, or credentials. For more sensitive data, log only `changeSet` and attribute count, omitting attribute names.

## 6. Safe Logging in a Spring Service

The service example below looks up users by `uid`. It logs only pre-selected metadata:

- Operation is **search**.
- Directory alias is **people-primary**.
- Filter type is **USER_BY_UID**.
- Scope is **SUBTREE**.
- Projection is **USER_BASIC**.
- Duration, result count, outcome, and error category.

It does not log `uid` values, raw filters, DNs, attribute values, or exception messages.

~~~java
package org.example.directory.service;

import java.util.List;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class ObservableDirectorySearchService {
    private static final Logger log =
            LoggerFactory.getLogger(ObservableDirectorySearchService.class);

    private static final String DIRECTORY = "people-primary";
    private static final long SLOW_QUERY_MS = 500;

    private final LdapTemplate ldapTemplate;
    private final MeterRegistry meterRegistry;

    public ObservableDirectorySearchService(
            LdapTemplate ldapTemplate,
            MeterRegistry meterRegistry) {
        this.ldapTemplate = ldapTemplate;
        this.meterRegistry = meterRegistry;
    }

    public List<UserSummary> findByUid(
            String uid, String correlationId) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("invalid uid");
        }
        String safeCorrelationId =
                correlationId != null
                && correlationId.matches(
                    "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
                    + "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                    + "[0-9a-fA-F]{12}")
                ? correlationId
                : "unavailable";

        long started = System.nanoTime();
        String outcome = "SUCCESS";
        String errorCategory = "NONE";
        int resultCount = 0;

        try {
            List<UserSummary> results = ldapTemplate.search(
                    query()
                        .base("ou=people")
                        .searchScope(SearchScope.SUBTREE)
                        .attributes("uid", "cn")
                        .countLimit(100)
                        .timeLimit(2000)
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid),
                    (ContextMapper<UserSummary>) raw -> {
                        DirContextOperations entry =
                                (DirContextOperations) raw;
                        return new UserSummary(
                                entry.getStringAttribute("uid"),
                                entry.getStringAttribute("cn"));
                    });

            resultCount = results.size();
            return results;
        } catch (RuntimeException ex) {
            outcome = "FAILURE";
            // Never log ex.getMessage(), stack trace, or cause chain.
            errorCategory = "LDAP_OPERATION_FAILED";
            throw ex;
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

            Timer.builder("ldap.operation")
                    .description("Duration of LDAP operations")
                    .tag("operation", "search")
                    .tag("directory", DIRECTORY)
                    .tag("outcome", outcome)
                    .register(meterRegistry)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);

            if ("FAILURE".equals(outcome)) {
                log.warn(
                    "LDAP operation failed operation={} directory={} "
                        + "filterType={} scope={} errorCategory={} "
                        + "durationMs={} correlationId={}",
                    "search", DIRECTORY, "USER_BY_UID", "SUBTREE",
                    errorCategory, elapsedMs, safeCorrelationId);
            } else if (elapsedMs >= SLOW_QUERY_MS) {
                log.warn(
                    "LDAP operation slow operation={} directory={} "
                        + "filterType={} scope={} resultCount={} "
                        + "durationMs={} correlationId={}",
                    "search", DIRECTORY, "USER_BY_UID", "SUBTREE",
                    resultCount, elapsedMs, safeCorrelationId);
            } else {
                log.debug(
                    "LDAP operation completed operation={} directory={} "
                        + "filterType={} scope={} resultCount={} "
                        + "durationMs={} correlationId={}",
                    "search", DIRECTORY, "USER_BY_UID", "SUBTREE",
                    resultCount, elapsedMs, safeCorrelationId);
            }
        }
    }

    public record UserSummary(String username, String displayName) {}
}
~~~

This is an illustrative instrumentation pattern; production apps should pull **`correlationId`** from trusted middleware/tracing context, or generate a UUID if absent. Never accept arbitrary query-string values and log them verbatim. When deep investigation is needed, attach an **internal incident/reference ID** and send redacted diagnostics to a separately authorized operational channel.

### 6.1. Why Not Log Exceptions Directly?

Avoid:

~~~java
catch (RuntimeException ex) {
    log.error("LDAP search failed filter={} uid={}", filter, uid, ex);
    throw ex;
}
~~~

A `Throwable` can carry messages, nested causes, and stack context. Some exceptions/providers attach DNs, URLs, filters, referrals, or server details. Passing the full exception to the logger usually writes both stack trace and message.

Safer pattern:

~~~java
catch (RuntimeException ex) {
    log.warn(
        "LDAP operation failed operation={} directory={} "
            + "errorCategory={} correlationId={}",
        "search",
        "people-primary",
        "LDAP_OPERATION_FAILED",
        correlationId);
    throw ex;
}
~~~

**This does not mean abandoning diagnostics.** You can classify failures into allowlisted exception/result-code categories such as `INVALID_CREDENTIALS`, `ACCESS_DENIED`, `TIMEOUT`, `COMMUNICATION_FAILURE`, `NO_SUCH_OBJECT`, or `SCHEMA_REJECTED`. Log only the normalized category; never log raw diagnostic text returned by the server.

If stack traces are needed for troubleshooting, consider a **restricted diagnostic sink** with narrow read permissions, short retention, tested redaction, and an approved enable/disable workflow. Never route raw exceptions to general logs simply by tagging them "debug."

### 6.2. Never Derive Correlation IDs from Personal Data

Correlation IDs should be random UUIDs or gateway-generated IDs. Never use:

~~~text
correlationId = username
correlationId = fullDn
correlationId = email
correlationId = hash(username)
~~~

Hashes of usernames/emails can be reversed by dictionary attacks when the input space is small. If you need to correlate the same subject across systems, use a purpose-built, access-controlled **opaque identifier**; never hash PII on the fly to put in logs.

## 7. Metrics: Monitoring Health Without Using User Data as Labels

Metrics help answer questions like:

- How is the LDAP operation success/failure rate changing?
- How long do search, bind, and modify calls take?
- How many timeouts, communication failures, or access-denied errors occurred?
- Is the connection pool running out of connections or waiting too long?
- Which directory is experiencing unusual latency?

With **Micrometer**, a timer can measure operation duration:

~~~java
Timer.builder("ldap.operation")
    .description("Duration of LDAP operations")
    .tag("operation", "search")
    .tag("directory", "people-primary")
    .tag("outcome", "SUCCESS")
    .register(meterRegistry)
    .record(elapsedNanos, TimeUnit.NANOSECONDS);
~~~

These tags have bounded values controlled by the application. The timer can also expose call counts and latency distributions depending on registry settings.

### 7.1. Never Use High-Cardinality Labels

**Do not** create metrics like:

~~~text
ldap.operation{uid="an"}
ldap.operation{dn="uid=an,ou=people,..."}
ldap.search{filter="(uid=an)"}
ldap.bind{username="an"}
ldap.operation{correlationId="..."}
~~~

Every username, DN, filter, or correlation ID spawns a new time series. That bloats the metrics backend, drives up cost, and stores PII. **Never use user values, DNs, filters, emails, exception messages, or request IDs as metric tags.**

Appropriate tags when values are small and controlled:

| Tag | Example Values | Constraint |
| --- | --- | --- |
| `operation` | `search`, `bind`, `modify`, `rename` | Fixed enum in code |
| `directory` | `people-primary`, `groups-read` | Finite configured alias |
| `outcome` | `success`, `failure`, `timeout` | Fixed enum |
| `errorCategory` | `access_denied`, `unavailable` | Normalized categories only, bounded set |
| `scope` | `object`, `onelevel`, `subtree` | LDAP enum |

Do not use `baseDn` or `serverHost` as tags if values vary dynamically per tenant/request. Use finite configured aliases.

### 7.2. Result Counts Can Be Sensitive

Result count is not a login credential, yet in some use cases it can reveal group size or organizational headcount. When count is sensitive, log buckets instead:

~~~text
ZERO
ONE
TWO_TO_TEN
MORE_THAN_TEN
~~~

Never log DN/uid lists to explain why a count had that value. Rely on filter type, base alias, scope, latency, and normalized error codes.

## 8. Distributed Tracing: Trace Operations, Not Payloads

Traces link HTTP requests, application services, and LDAP operations. A span can record:

| Trace Attribute | Safe Value |
| --- | --- |
| Span name | `ldap.search` |
| Operation | `search` |
| Directory alias | `people-primary` |
| Filter type | `USER_BY_UID` |
| Search scope | `SUBTREE` |
| Result count/bucket | `ONE` |
| Duration | Value measured by tracing SDK |
| Error category | `TIMEOUT` or `ACCESS_DENIED` |

Do not attach:

- Raw LDAP filters or base DNs.
- Full DNs, usernames, emails, or group members.
- Bind identities, passwords, or tokens.
- Full attributes/result objects.
- Any of the above inside **trace baggage** or span events.

Traces are often shared across APM tools, operations teams, and external services. Trace permissions may differ from LDAP permissions. **Enabling auto-instrumentation does not mean payloads are automatically redacted**; audit your actual instrumentation agent and exporter.

### 8.1. Correlation IDs and Trace IDs

Prefer middleware-generated trace IDs/correlation IDs to join logs. When propagating correlation IDs across services:

1. Accept only validated formats (such as UUIDs).
2. Never embed usernames, DNs, or emails inside IDs.
3. Never place IDs in metric labels.
4. Never accept arbitrary HTTP header values and log them verbatim if the gateway has not validated them.
5. Enforce scope and retention per observability policy.

When using SLF4J MDC, store only the validated correlation ID in MDC and clear it after the request so context never leaks across pooled threads/reused executors. Never place entire request headers or security principal objects into MDC.

## 9. Distinguishing Application Logs, Audit Logs, and Diagnostic Logs

Three log types serve distinct purposes:

| Type | Question Answered | Appropriate Data | Controls |
| --- | --- | --- | --- |
| **Application log** | Did the operation succeed/run slowly/fail? | Operation, alias, duration, outcome, error category | Ops permissions, environment retention |
| **Security audit** | Who performed which action, when, and with what result? | Controlled actor ID, action, protected target reference, approval/correlation ID | Narrow access, tamper-resistance, policy retention |
| **Restricted diagnostic** | Why did a specific technical failure happen? | Minimal redacted technical info, controlled stack trace | Authorized support group only, time-boxed activation |

Audits may need actor/target identifiers for accountability, yet **even audits must never log passwords, tokens, or full LDAP attributes**. To link targets, prefer opaque IDs or encrypted/key-managed references rather than raw DNs in general logs.

### 9.1. Example Audit Event

~~~json
{
  "event": "directory.user.contact.updated",
  "actorRef": "actor-opaque-17",
  "targetRef": "directory-object-opaque-42",
  "action": "UPDATE_CONTACT",
  "changedFieldSet": "CONTACT_FIELDS",
  "approvalRef": "approval-2026-041",
  "outcome": "SUCCESS",
  "correlationId": "6c46e5f7-6c68-4f57-83a7-9e6a4b3a9a12"
}
~~~

This is an illustrative audit schema. If organizational policy mandates storing real identities, place the audit store in a correspondingly controlled zone with restricted access. Never use application logs as a substitute for an immutable audit trail.

## 10. Health Checks and Readiness for LDAP

An application process can be alive while unable to reach the directory. Distinguish:

- **Liveness:** JVM/process is running; never restart the app merely because LDAP temporarily loses connectivity.
- **Readiness:** whether the application can serve requests that require LDAP.
- **Dependency health:** whether the directory is reachable via a lightweight, bounded-timeout, rate-limited check.

LDAP health checks should:

1. Use lightweight operations, explicit timeouts, and a least-privilege check account.
2. Never run full subtree searches or bind with real user passwords.
3. Never log DNs/bind credentials in health responses.
4. Never expose health details publicly; restrict endpoints by network/role.
5. Avoid overly frequent polling that adds LDAP load or triggers false alerts.
6. Distinguish transient errors, secret misconfiguration, and certificate/TLS errors.

With Spring Boot Actuator, expose only required endpoints and protect them via network policy/authentication. Never expose endpoints such as `env`, `configprops`, `loggers`, `heapdump`, or endpoints capable of revealing configuration, log levels, or sensitive data. Exact endpoint names/capabilities depend on Actuator version and configuration.

### 10.1. Never Turn Health Checks into User Authentication

Health probes must not use an employee's real username/password to test binds. Use a dedicated service identity with bounded permissions and secret lifecycle. When a probe only needs to verify directory connectivity, use a lightweight check approved by server and operational policy.

## 11. Redaction and Log Normalization

**Redaction must happen before data leaves the application boundary.** Do not wait until the SIEM or log search platform to mask strings, because data may already have been copied to files, queues, backups, or APM tools.

### 11.1. Redaction Approaches That Are Not Safe Enough

- Masking only fields named `password` while leaking `userPassword`, `unicodePwd`, `credentials`, or `authorization`.
- Regex-stripping DNs by commas; DNs support escaping and attribute values can contain commas.
- Hashing usernames/emails and logging them as correlation IDs; values are easy to dictionary-crack.
- Masking raw filters after the filter was already embedded in an exception message or stack trace.
- Stripping sensitive fields from JSON responses while still logging the full raw entity before mapping.
- Enabling TRACE and relying on a downstream log processor to scrub payloads after collection.

### 11.2. Controlled Approach

1. Define a dedicated DTO/event class containing only safe fields.
2. Never pass LDAP objects, raw queries, `Attributes`, or credentials into the event.
3. Use fixed enums/aliases for operation, directory, scope, filter type, and outcome.
4. When a linkable value is required, use an opaque ID generated at the application layer and governed as sensitive data.
5. Test serialized output of log appenders, trace exporters, and metrics endpoints.
6. Use synthetic markers like `SECRET_MARKER_DO_NOT_LOG_42` in tests; verify the marker appears in zero outputs.

### 11.3. Preventing Log Injection

If a caller-supplied field is logged, newline/control characters can forge fake log lines or break parsers. Best practice is **never logging raw user input**. If an input field genuinely must appear, validate against an allowlist, cap length, and encode via structured logging; never concatenate strings directly into log messages.

Correlation IDs, directory aliases, operations, and filter types should be generated or chosen by the application, never copied verbatim from users.

## 12. Actuator Configuration and Observability Endpoints

Example configuration exposing selected required endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when-authorized
~~~

The Prometheus endpoint exists only if the corresponding registry/exporter is added. Even **health**, **info**, and **prometheus** must be protected per your environment's network policy, authentication, and authorization. Never expose all endpoints broadly just for debugging convenience.

Key rules:

- Never make endpoints showing environment, configuration properties, loggers, or heap dumps public.
- Never allow health details to contain hostnames, DNs, bind principals, secrets, or exception diagnostics.
- Never allow regular API users to change log levels.
- If runtime log-level changes are allowed during incidents, restrict to operators, audit the action, and auto-revert after an approved window.
- Never expose metrics endpoints to the Internet without proper authentication/network controls.

## 13. Runbook: Investigating Failures Without Dumping LDAP Payloads

### 13.1. Slow Search

Collect:

- Directory alias and base alias.
- Filter type, search scope, projection alias.
- Duration, result count or count bucket.
- Outcome, error category, connection pool wait time if available.
- Trace/correlation ID.

Investigate:

1. Compare latency across directory aliases and filter types.
2. Verify whether the search scope is broader than the use case requires.
3. Check whether the projection requests too many attributes.
4. Check indexes on searched attributes and LDAP server load via ops dashboards.
5. Check connection pool, DNS, TLS handshakes, and network latency.
6. If specific entry data is required, use an appropriately authorized LDAP tool in the right environment; never demand turning on raw filter logging in production.

### 13.2. Bind Failure

Log the `bind` operation, `bindProfile`, directory alias, duration, and normalized error category. Distinguish:

| Category | Investigation Path |
| --- | --- |
| `INVALID_CREDENTIALS` | Check service bind secret/version or user auth outcome via approved flow |
| `ACCESS_DENIED` | Check ACLs and permissions of the bind identity |
| `TIMEOUT` | Check network, server load, and timeouts |
| `TLS_FAILURE` | Check truststore, certificate chain, hostname, and cert expiration |
| `COMMUNICATION_FAILURE` | Check DNS, routing, connection pool, and server status |

Never ask operators to paste passwords into tickets/chats or screenshot secrets. If a service secret may have leaked, execute secret rotation and inspect all log sinks that ingested the logs.

### 13.3. Entry Not Found

Log only operation, base alias, filter type, scope, and outcome `NO_SUCH_OBJECT`/`NOT_FOUND`. Check:

- Whether the entry was renamed/moved or deleted.
- Whether base alias and naming context are right.
- Whether search scope covers the current OU.
- Whether the service account has permission to read the entry.
- Whether the app is holding a stale cached DN.

Never log old and new full DNs into general application logs. If comparison is needed, use an appropriately authorized directory admin tool and record protected findings in the incident record.

### 13.4. Access Denied or Schema Error

Log error category and operation; inspect ACLs, `objectClass`, `MUST`/`MAY` attributes, operation type, and chosen identity. Never dump the whole entry just to "see which field is missing." When schema inspection is needed, use an admin tool with appropriate permissions and extract only the relevant attribute metadata.

## 14. Retention, Access Control, and Handling Log Exposure Incidents

Logs, traces, and metrics are copies of operational data. Enforce:

1. **Least privilege:** only teams that need it should read LDAP logs; separate permissions across application logs, security audits, and restricted diagnostics.
2. **Encryption:** protect data in transit to collectors and at rest.
3. **Retention:** set purpose-bound TTLs; never retain detailed logs forever.
4. **Access audit:** record who accesses/exports sensitive log data.
5. **Masking:** scrub data at the source and verify copies, archives, alerts, and dashboards.
6. **Integrity:** audit logs require tamper/deletion resistance per governance rules.
7. **Data minimization:** avoid logging payloads in the first place; short retention does not make logging secrets safe.

If passwords/tokens or sensitive LDAP data are discovered in logs:

- Immediately restrict read and export access to the affected log store.
- Identify the time window, services, appenders, collectors, and downstream copies that may have ingested the data.
- Rotate/revoke credentials if any secret could be exposed.
- Purge or expire data per log platform capabilities and policy, including indexes, archives, backups, and exports.
- Check access audits to determine exposure scope.
- Fix the source bug, add regression tests, and re-verify every sink.

Deleting a document from a dashboard does not prove the data vanished from archives or backups. Record decisions and remediation outcomes per your organization's incident process.

## 15. Testing Log Safety

Testing must cover **the entire telemetry pipeline**, not just a single logger assertion:

1. Application logs and console output.
2. File appenders/rolling archives.
3. JSON log encoders and collector agents.
4. Exception handlers and error responses.
5. Metrics endpoints/exporters.
6. Trace exporters, baggage, and span events.
7. Security audits and restricted diagnostic sinks.

### 15.1. Marker Tests

Use synthetic values, never real secrets:

~~~text
uid: secret-marker-user-42
mail: secret-marker-mail@example.invalid
password: SECRET_MARKER_PASSWORD_DO_NOT_LOG
filter: (uid=secret-marker-user-42)
dn: uid=secret-marker-user-42,ou=people,dc=example,dc=org
~~~

Run a search, a failed bind, and a failed modify in a test environment. Capture all log/trace/metric outputs and verify sensitive markers never appear. Check specifically:

- Service-emitted log events.
- Library DEBUG/TRACE logs when exercised in tests.
- Exception messages and nested causes.
- Response bodies returned to HTTP clients.
- JSON-serialized logs.

Never use real passwords in tests just to demonstrate redaction.

### 15.2. Allowlist Event Tests

One check is to serialize the dedicated event class and verify only approved fields exist. Never serialize raw LDAP objects directly:

~~~java
package org.example.directory.observability;

public record LdapOperationEvent(
        String operation,
        String directory,
        String filterType,
        String scope,
        String outcome,
        String errorCategory,
        long durationMs,
        String correlationId) {
}
~~~

The event class has no properties for password, bind DN, raw filter, full DN, or attribute values. Whenever adding a new field, code review must confirm its purpose, sensitivity level, and cardinality first.

### 15.3. Test Matrix

| Case | Data / Condition | Outcome to Verify |
| --- | --- | --- |
| Successful search | Synthetic `uid` and basic projection | Logs show only `filterType`, alias, scope, count, duration |
| Slow search | Simulated latency | Slow-operation event emitted, no raw filter |
| Failed bind | Synthetic password marker | Marker never appears in logs/traces/responses |
| Service bind error | Invalid test secret | Accurate error category, no bind DN/password logged |
| LDAP timeout | Fault injection test | Timeout classified, no exception message dump |
| Entry missing | Nonexistent test DN | Logs `NOT_FOUND`/`NO_SUCH_OBJECT` and base alias |
| ACL denied | Service account lacks rights | Logs `ACCESS_DENIED`, no `Attributes` dump |
| Multi-valued attribute | `mail`/`phone` with multiple values | Values never logged |
| DEBUG/TRACE in tests | Controlled library logger enabled | Verify payloads contain no markers |
| Metrics | Many distinct `uid` values | Time-series count does not grow with `uid` |
| Traces | Many distinct requests | No DN/filter/credential in spans/baggage |
| Correlation ID | Malformed header | Replaced/rejected; raw header never logged |
| Actuator | Under-privileged caller request | Endpoint details/metrics not leaked |
| Log injection | Input with newlines/control chars | No forged log lines |
| Secret incident | Marker detected in test sink | Alert/remediation identifies sink and retention |

## 16. Production Deployment Checklist

- [ ] Default log levels are appropriate; DEBUG/TRACE is not enabled across whole LDAP packages.
- [ ] Passwords, tokens, keys, JNDI environments, and raw `BindRequest`s are never logged.
- [ ] Raw filters, full DNs, bind DNs, and attribute values are not logged by default.
- [ ] Log events are built from an allowlist rather than serializing LDAP objects.
- [ ] Exceptions are classified; unredacted messages/cause chains are never written to general logs.
- [ ] Correlation IDs are validated and contain no PII.
- [ ] Metric labels have low cardinality; never include `uid`, DN, filter, or request ID.
- [ ] Trace spans have no payloads, credentials, or PII in baggage.
- [ ] Health/readiness operations are lightweight, bounded by timeouts, and never use user credentials.
- [ ] Actuator/metrics endpoints are secured; configuration/secrets are never exposed.
- [ ] Log stores enforce access control, encryption, retention, and access auditing.
- [ ] Marker tests cover logs, traces, metrics, error responses, and archives.
- [ ] Runbook exists for leaked secrets in logs along with rotate/revoke procedures.

## 17. Summary and Practice Exercises

LDAP observability needs enough signal to determine **which operation was slow, which step failed, which directory was affected, and what happened**. That information normally comes from **operation name, directory alias, filter type, search scope, projection, duration, outcome, error category, and correlation ID**. You do not need to log passwords, raw filters, full DNs, or full LDAP attributes to achieve strong diagnostic power.

**Credentials must never be logged.** Raw filters, DNs, and attribute values must also be treated as sensitive data. Use allowlisted events, exception classification, low-cardinality metric labels, payload-free traces, bounded health checks, and restricted audit/diagnostic sinks when genuinely required. Protect logs with access controls, encryption, retention, and marker tests across the whole telemetry pipeline.

**Exercises:**

1. List fields that can appear in an LDAP `SearchRequest` and classify which may be logged and which must not.
2. Design a log event for searching by `uid` without containing `uid`, raw filter, or DN.
3. Why can logging exceptions by passing the whole `Throwable` to a logger leak directory data?
4. Write timer metrics for search, bind, and modify using low-cardinality tags.
5. Explain why hashing a username is not a safe correlation ID.
6. Distinguish application logs, security audit logs, and restricted diagnostic logs.
7. Design an LDAP health check with timeouts and a least-privilege account; explain why apps should not restart when the directory is temporarily unavailable.
8. Write a marker test verifying a synthetic password never appears in logs, traces, metrics, or HTTP responses.
9. When DEBUG must be enabled to investigate an issue, how will you constrain scope, duration, and access?
10. If a bind password is discovered in log archives, which copies and remediation actions must be reviewed?

### References

- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — logging configuration and log levels.
- [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — endpoint exposure and protection.
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer integration and metrics.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/) — `Timer`, `MeterRegistry`, tags, and cardinality.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, query builder, and LDAP operations.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data not to log, access controls, and log handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret storage, access, and rotation.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — LDAP Bind/Search requests and responses.
