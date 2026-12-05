# Redacting DNs, Filters, and Credentials in Spring LDAP Logs

## 1. Context: What Can a Single LDAP Log Line Reveal?

In a **Spring LDAP** application, user lookup or login errors often happen at the boundary between an HTTP request, service, `ContextSource`, `LdapTemplate` or `LdapClient`, and the directory server. To investigate, developers tend to log the DN, LDAP filter, bind credentials, or the full exception. This can leak personal data, organizational structure, and authentication details even when the API returns only a generic error message to the user.

Example in a simulated environment:

~~~text
# Never use this logging style in production.
operation=search
baseDn=ou=people,dc=example,dc=org
filter=(&(objectClass=person)(mail=student42@example.org))
bindDn=uid=svc-reader,ou=service,dc=example,dc=org
credential=<secret value, redacted>
errorMessage=Lookup failed for cn=Student42,ou=people,dc=example,dc=org
~~~

The `filter` alone already contains an email address; `baseDn` and `bindDn` reveal how the directory is organized; `errorMessage` can expose full names, DNs, or sensitive details. Replacing every password with `[REDACTED]` is still insufficient if exceptions, HTTP tracing, or library logs write raw data on their own.

This lesson in the **Operations** chapter of the **SPRING_LDAP** module focuses on producing logs that aid incident troubleshooting while protecting directory data. Learners will:

1. Classify data inside DNs, filters, credentials, LDAP attributes, and exceptions;
2. Design **allowlist-based log events** instead of logging raw objects or LDAP statements;
3. Use SLF4J/Spring LDAP to log search, bind, and modify operations safely;
4. Control logs emitted by JNDI, TLS, libraries, metrics, traces, and centralized log collectors;
5. Write tests proving sensitive data never appears in logs, even when operations fail.

Examples use Java 17+, Spring Boot 3.x, Spring LDAP, and a test LDAP server with dummy data. Package names, log backends, and exception behavior depend on your deployment version; the examples focus on principles and application-controlled logging paths.

## 2. Classifying Data Before Deciding What to Log

Not every string used with LDAP is harmless technical metadata. DNs and LDAP filters routinely carry direct or indirect identifying information.

| Data Category | Illustrative Example | Risk When Logged Verbatim | Default Policy |
| --- | --- | --- | --- |
| **User DN** | `uid=person-042,ou=people,dc=example,dc=org` | Exposes identity, OU, organization, directory hierarchy | Do not log |
| **Service bind DN** | `uid=svc-reader,ou=service,dc=example,dc=org` | Exposes service account and authentication targets | Do not log verbatim |
| **Search base DN** | `ou=employees,dc=example,dc=org` | Exposes org structure and account placement | Use a fixed query-area code |
| **LDAP filter** | `(mail=student42@example.org)` | Exposes email/uid/groups; may contain escaped values | Do not log raw filters |
| **Bind password / token / secret** | Value from a secret manager | Can enable unauthorized access | Strictly never log, hash, or pseudonymize |
| **Entry attributes** | `cn`, `mail`, `telephoneNumber`, `memberOf` | Personal info, org data, or permissions | Do not log values |
| **Highly sensitive** | `userPassword`, keys, tokens, recovery data | Exposes credentials and auth secrets | Never log in any standard log |
| **Exception message / cause** | Message containing DN, filter, endpoint | Indirect leaks from underlying libraries | Omit by default; classify via error codes |
| **Raw BER/ASN.1 traffic** | LDAP bind/search packets | May include credentials or entry payloads | Disable raw logging in operations |
| **Trace/metric attributes** | `ldap.filter`, `ldap.user_dn` | Creates copies of sensitive data in APM/collectors | Allow only bounded enum-like values |

### 2.1. A DN Is More Than a Technical Address

A DN (Distinguished Name) consists of RDNs (Relative Distinguished Names) that may include `cn`, `uid`, `ou`, `dc`, and schema-specific attributes. For instance, `cn=Nguyen Van A,ou=people,...` directly contains a name; `uid=a001` can link back to a personal profile. Escaped characters inside a DN can still be decoded and tied to an account.

Therefore, never assume masking only `cn` is enough. A DN can contain multi-valued RDNs, escaped commas, quoted values, or binary values; splitting strings on commas or simple regexes cannot reliably parse every DN form.

### 2.2. A Filter Is User Input, Not Just Query Syntax

LDAP filters support `&`, `|`, `!`, equality, substring, and extensible matching. A filter such as `(&(objectClass=person)(uid=person-042))` mixes query structure with user-supplied input. Properly escaping filters via `EqualsFilter` or `LdapQueryBuilder` prevents injection, **but does not make filters safe to log**.

A filter can contain RFC 4515 hex-escaped values such as `\2a`. Surface-level redaction easily misses escaped sequences, nested filters, or non-email/non-uid values. Never use raw filters as metric tags or trace attributes.

### 2.3. Credentials and Configuration Strings

Credential sources include user passwords, service bind passwords, intermediate access tokens, config secrets, `Authorization` headers, cookies, or login payloads inside DTOs. **Never log passwords even after SHA-256 hashing**, because hashes can be cracked against common password lists; never log password length, prefixes, or trailing characters either.

Store secrets in a secret manager or environment variables per organizational policy; restrict who can read secrets and avoid printing full config via `toString()`, the actuator `env` endpoint, or debug dumps. When verifying rotation, log a **non-sensitive change batch ID** or allowed config version number, never the secret value.

## 3. Protection Strategy: Design Safe Log Events from the Start

Four techniques are often lumped together as "redaction," yet their effectiveness differs sharply:

| Approach | Example | Safety Level for LDAP Logs |
| --- | --- | --- |
| **Allowlist / data minimization** | Log only operation, query kind, outcome, elapsed time | Highest priority; raw data never enters the logger |
| **Masking** | Replace a sensitive field with `[REDACTED]` | Useful when a field is mandatory; must still target the exact field |
| **Controlled pseudonymization** | HMAC the DN with a protected key for a correlation ID | Use only with explicit audit requirements and identity-linkage risk review |
| **Regex redaction at the sink** | Scan log lines for email/DN patterns | Secondary defense; unreliable as the sole protection layer |

**Core principle:** instead of emitting log lines packed with secrets and trying to scrub them before export, emit **log events that contain no secrets in the first place**.

### 3.1. Designing an Allowlisted Field Set

A safe search event can look like this:

~~~json
{
  "event": "ldap.search",
  "operation": "search",
  "query_kind": "find_user_by_uid",
  "backend": "primary",
  "search_scope": "one_level",
  "outcome": "success",
  "result_count": 1,
  "duration_ms": 47,
  "trace_id": "trace-generated-id"
}
~~~

Where:

- `query_kind` is a **code constant**; it contains no actual filter.
- `backend` is a preconfigured logical cluster name, avoiding sensitive hostnames unless needed.
- `search_scope` belongs to `base`, `one_level`, `subtree`.
- `result_count` reports granularity only as needed; in sensitive flows, log buckets like `zero`, `one`, `many`.
- `duration_ms` is measured with a monotonic clock and contains no LDAP data.
- `trace_id` is solely a correlation ID, not an auth token; propagate it only through managed observability channels.

This event provides enough detail to spot slow searches and verify whether entries matched without leaking DNs, `uid`s, emails, or filters.

### 3.2. Encoding Query Intent with `query_kind`

Suppose a service performs three kinds of searches:

| Task | Safe `query_kind` | Do Not Log |
| --- | --- | --- |
| Look up user by uid | `find_user_by_uid` | `uid` value, `(uid=...)` filter |
| Look up groups by member | `find_groups_by_member` | Member DN, group list |
| Read a health-check entry | `health_probe_lookup` | Bind credentials, actual entry attributes |

Developers must define this name set; never let HTTP clients supply arbitrary `query_kind` values. Keep names stable so logs, metrics, and traces stay comparable across releases.

## 4. Spring LDAP Example: Safe Search Logging

A search typically involves a base DN, filter, `SearchControls`, and mapper. Any of these can contain or return private data. Log only **the search kind**, count, outcome category, and duration.

### 4.1. Search with LdapTemplate and EqualsFilter

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class SafeDirectorySearchService {
    private static final Logger log =
            LoggerFactory.getLogger(SafeDirectorySearchService.class);

    private static final String QUERY_KIND = "find_user_by_uid";
    private static final String BACKEND = "primary";

    private final LdapTemplate ldap;

    public SafeDirectorySearchService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> findCommonNames(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        // Use input only for the filter; never put uid/filter
        // into logs, traces, MDC, or metrics.
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(10);
        controls.setTimeLimit(1200);

        String filter = new EqualsFilter("uid", uid).encode();
        long started = System.nanoTime();

        try {
            List<String> result = ldap.search(
                    "ou=people", filter, controls,
                    (AttributesMapper<String>) attrs -> {
                        Attribute cn = attrs.get("cn");
                        if (cn == null) {
                            throw new IllegalStateException(
                                    "Required attribute unavailable");
                        }
                        return String.valueOf(cn.get());
                    });

            log.info(
                    "event=ldap.search operation=search query_kind={} " +
                    "backend={} outcome=success result_count={} elapsed_ms={}",
                    QUERY_KIND, BACKEND, result.size(), elapsedMs(started));

            return result;
        } catch (RuntimeException failure) {
            // Do not log failure, failure.getMessage(), or stack trace:
            // the LDAP provider may include sensitive DNs/filters/values.
            log.warn(
                    "event=ldap.search operation=search query_kind={} " +
                    "backend={} outcome=error error_category={} elapsed_ms={}",
                    QUERY_KIND, BACKEND,
                    SafeLdapFailureCategory.from(failure),
                    elapsedMs(started));
            throw failure;
        }
    }

    private static long elapsedMs(long started) {
        return TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
    }
}
~~~

Key verification points:

- `new EqualsFilter("uid", uid).encode()` escapes special characters per LDAP filter syntax, reducing injection risk. **Do not log the resulting filter string.**
- `"ou=people"` is a relative base DN under `ContextSource`'s base. `QUERY_KIND` replaces printing the actual base/filter.
- `SearchControls` restricts scope, attributes, entry count, and time limit; these caps lower both directory load and processed data volume.
- The logger never receives `uid`, `filter`, `result`, `failure`, or `failure.getMessage()` as arguments. Even "query failed" log statements must obey this policy.
- The original exception is still rethrown so higher error-handling layers can classify it and return the proper HTTP status. Never turn directory access errors into empty lists.
- `elapsed_ms` is client-observed latency, which may include borrowing a context, implicit service bind, and mapping. It is not LDAP server internal processing time.
- `result_count` itself may be sensitive in some use cases; replace it with buckets if data policies prohibit logging exact counts.

This snippet demonstrates logging at the service layer; if using `LdapClient` or ODM, apply the exact same principle at the repository/adapter boundary that calls the directory. Avoid duplicate parallel logs across every layer for the same event if that creates noise and inflates log volume.

### 4.2. Why Parameterized Logging Is Not Enough

SLF4J parameterized logging such as `log.info("uid={}", uid)` avoids string concatenation and can reduce formatting overhead, **but does not strip sensitive data**. Most log backends still write out every argument passed to them.

An easy rule of thumb: **any variable originating from user input, an LDAP entry, secret configuration, or an unclassified exception must never be passed directly to a logger**. Use parameters only for approved technical constants, safe numbers, or error enums.

## 5. Classifying LDAP Errors Without Logging Raw Exceptions

Operational logs still need diagnostic value: the system must distinguish wrong credentials, ACL denials, network timeouts, unavailable servers, and invalid DNs. However, `Exception.toString()`, `getMessage()`, nested causes, and stack traces can carry uncontrolled details.

### 5.1. Exception-Type-Based Classifier

The snippet below maps selected JNDI and TLS causes into a bounded set of values. With Spring LDAP, many JNDI failures are translated into Spring exceptions; walk the cause chain and extend the mapper for your actual versions.

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;

import javax.naming.AuthenticationException;
import javax.naming.CommunicationException;
import javax.naming.InvalidNameException;
import javax.naming.NameNotFoundException;
import javax.naming.NoPermissionException;
import javax.naming.ServiceUnavailableException;
import javax.naming.SizeLimitExceededException;
import javax.naming.TimeLimitExceededException;
import javax.net.ssl.SSLHandshakeException;

public final class SafeLdapFailureCategory {
    private SafeLdapFailureCategory() {}

    public static String from(Throwable failure) {
        boolean network = false;
        boolean timeout = false;
        boolean unavailable = false;

        // Cap depth to avoid traversing abnormal cause chains indefinitely.
        Throwable cause = failure;
        for (int depth = 0; cause != null && depth < 16;
             depth++, cause = cause.getCause()) {
            if (cause instanceof AuthenticationException) return "auth";
            if (cause instanceof NoPermissionException) return "access";
            if (cause instanceof SSLHandshakeException) return "tls";
            if (cause instanceof InvalidNameException) return "invalid_dn";
            if (cause instanceof NameNotFoundException) return "not_found";
            if (cause instanceof SizeLimitExceededException) return "size_limit";
            if (cause instanceof TimeLimitExceededException
                    || cause instanceof SocketTimeoutException) {
                timeout = true;
            }
            if (cause instanceof CommunicationException
                    || cause instanceof ConnectException
                    || cause instanceof UnknownHostException) {
                network = true;
            }
            if (cause instanceof ServiceUnavailableException) {
                unavailable = true;
            }
        }

        if (timeout) return "timeout";
        if (unavailable) return "unavailable";
        if (network) return "network";
        return "other";
    }
}
~~~

**Example limitations:** this classifier does not guarantee catching every LDAP result code across every directory or Spring version. For instance, codes 49 (`invalidCredentials`), 50 (`insufficientAccessRights`), 51 (`busy`), and 52 (`unavailable`) can appear through distinct exception classes or provider-specific mappings. Extend classification only using **structured** error codes, never by regex-parsing and logging raw error messages.

### 5.2. Exceptions Across Other Layers

An exception can travel through controller advice, AOP, gateways, or error-reporting SDKs. If the lower layer logged safely yet a controller executes `log.error("LDAP failed", exception)`, the entire stack trace and message still get logged. Audit **the entire exception propagation path**, not just repository code.

For example, a web-layer error handler can return a generic error code and correlation ID while logging only the category:

~~~java
// Illustrative logic in a shared error-handling layer.
String category = SafeLdapFailureCategory.from(failure);
log.warn("event=directory.request_failed category={} operation={}",
        category, "find_user");
return genericFailureResponse();  // Project's API contract
~~~

`genericFailureResponse()` is a placeholder helper, not a built-in Spring Boot API. With Spring Security LDAP, never tell the client "uid exists but password was wrong" if your policy guards against account enumeration. Distinguish authentication failures from LDAP unavailability in internal logs while keeping external responses appropriately generic.

### 5.3. Never Log Stack Traces Indiscriminately

In SLF4J, a trailing `Throwable` argument instructs the backend to print the full stack trace. Consequently, calls like `log.warn("LDAP failed", exception)` or `log.error("operation={}", operation, exception)` must be treated as **exporting full exception details**, not logging a simple enum.

When deep debugging is genuinely necessary, use an authorized, time-bound mechanism—strictly in test environments or log pipelines scrubbed **before the sink**—with explicit decisions on whether messages and stacks are retained. Never rely on "viewers don't know the password" or "logs live inside an internal cluster" as a security control.

## 6. Bind and Credentials: Log Outcomes, Never Inputs

In Spring LDAP, authentication can occur via `ContextSource.getContext(userDn, password)`, Spring Security LDAP authentication, or internal binds when `LdapTemplate` opens contexts. Every bind path must follow a consistent secret-handling policy.

Safe example for an explicit bind:

~~~java
import javax.naming.directory.DirContext;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class SafeBindOperation {
    private static final Logger log =
            LoggerFactory.getLogger(SafeBindOperation.class);

    private final ContextSource contextSource;

    public SafeBindOperation(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void verify(String userDn, String credential) {
        long started = System.nanoTime();
        DirContext context = null;

        try {
            // Pass credentials only to the LDAP API; never emit logs containing DN,
            // credentials, DTOs, or context objects.
            context = contextSource.getContext(userDn, credential);
            log.info(
                    "event=ldap.bind purpose=user outcome=success elapsed_ms={}",
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started));
        } catch (RuntimeException ex) {
            log.warn("event=ldap.bind purpose=user outcome=error " +
                    "error_category={} elapsed_ms={}",
                    SafeLdapFailureCategory.from(ex),
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started));
            throw ex;
        } finally {
            LdapUtils.closeContext(context);
        }
    }
}
~~~

Here `started` measures duration via `System.nanoTime()`, and only elapsed milliseconds reach the log. When binding for authentication, verify no web-layer filter logs request bodies, passwords, or DNs on failure. Service bind accounts should follow least privilege, passwords should live in a secret manager, and connections should use LDAPS/StartTLS with certificate verification.

For LDAP URLs, avoid embedding credentials in URLs or command lines. Standard LDAP servers accept credentials via bind operations; never embed credentials inside `ldap://user:pass@host` or pass sensitive data as logged query parameters.

### 6.1. Safe Logging During Secret Rotation

During rotation, operators need to know which instances picked up the new configuration and whether binds succeeded. You can log:

~~~text
event=ldap.service_bind backend=primary
credential_version=config_release_2026_11
outcome=success elapsed_ms=61
~~~

Here `credential_version` is a **secret-free** deployment version tag controlled by your configuration system. Never log secret contents, fast checksums of passwords, lengths, leading/trailing bytes, or tokens to "cross-check," as any of these can help attackers guess credentials.

## 7. Redacting DNs and Filters: Picking the Right Technique

When an investigation genuinely needs entity-level correlation, use a safer mechanism than logging raw DNs. Pick the technique based on **investigative purpose and data policy**, not ad-hoc character replacement.

### 7.1. Never Extract RDNs by String Splitting

For example, `cn=Doe\, Jane,ou=people,dc=example,dc=org` has an escaped comma inside `cn`. Code like `dn.split(",")` breaks immediately. DNs can also contain multi-valued RDNs, hex escape sequences, and binary attributes.

If you truly must **parse DNs in business logic**, use a proper parser such as `javax.naming.ldap.LdapName` / `Rdn` or Spring LDAP's DN API; then apply a policy exporting only **non-identifying** segments. Parsing accurately only reveals structure—it does not make the data safe to log.

### 7.2. Use Logical Area Names Instead of DNs

Instead of logging `baseDn=ou=people,dc=example,dc=org`, log a code-defined `search_area=users` or `query_kind=find_user_by_uid`. When troubleshooting path changes, keep the mapping between area names and actual DNs in separately access-controlled admin configuration.

For searches spanning multiple OUs, map them to a fixed vocabulary such as `users`, `groups`, `service_accounts`, `other`; never synthesize tags from raw DNs.

### 7.3. When Cross-Query Correlation Is Genuinely Needed

You can generate a correlation token using **HMAC-SHA256 with a secret key** over a normalized DN per business rules, with explicit key scope and rotation. Keyed HMAC resists dictionary guessing of common DNs far better than an unkeyed hash, yet **that token can still link access events and may be classified as personal data**.

Deploy it only for explicit audit needs; keep the key in a secret manager, never log the key, never log the DN prior to HMAC, and enforce strict retention and access controls. Never apply this HMAC to passwords or credentials. Consider using a request correlation ID or a restricted audit record instead if your goal is simply tracing a single request.

### 7.4. Regex Redaction as a Fallback Layer

Regexes can catch a few known patterns like email addresses or `password=...` strings in third-party logs, yet cannot reliably catch:

- DNs with escaped commas, escaped equals signs, Unicode, or multi-valued RDNs;
- Nested filters, substrings, LDAP hex escaping, or binary attributes;
- Deeply nested exceptions or framework-reformatted logs;
- Base64-encoded, URL-encoded, or JSON-escaped payloads;
- Raw BER bytes, binary payloads, and multi-line logs.

Therefore, **never use collector-side regex redaction as an excuse to let the application log raw DNs, filters, or credentials**. When you must scrub third-party library logs, test against dummy datasets containing varied encodings, monitor scrubber errors, and shut off raw log emission at the source first.

## 8. Controlling Logging from Spring LDAP, JNDI, and TLS

Even when application code logs safely, frameworks and runtime components can emit unexpected logs. When turning on debug logging to troubleshoot LDAP, identify every real log producer.

| Source | Risk | Control |
| --- | --- | --- |
| Application/service logs | DNs, filters, credentials, entry attributes in log arguments | Use allowlisted fields and error categories only |
| Spring LDAP/Spring Security DEBUG | Contexts, DNs, filters, or detailed auth messages depending on version | Raise log levels only after verifying output in a lab |
| JNDI LDAP provider | Network, referral, bind/search logs; some protocol-level tracing | Disable raw protocol tracing in production |
| BER tracing (`com.sun.jndi.ldap.trace.ber`) | Can expose low-level LDAP packets and sensitive payloads | Never enable in production; use only in isolated labs when needed |
| TLS debug (`javax.net.debug`) | Certificates/handshakes and TLS channel details | Bound duration, output destination, and access during troubleshooting |
| HTTP logging/filters/APM | Request bodies, `Authorization`, cookies, query params | Configure exclusions/masking upfront |
| Exception reporting SDKs | Stack traces, breadcrumbs, HTTP context | Minimize captured fields and verify SDK masking |
| Log aggregators/collectors | Copies of sensitive data from every source | Fallback scrubbing pipelines, access controls, retention |

In particular, `com.sun.jndi.ldap.trace.ber` is the JNDI LDAP provider's BER-level packet tracer; never point this property at a production log stream. Protocol traces can expose bind/search values and LDAP payloads that the service logger carefully excluded.

Exact logger names and verbosity vary across Spring LDAP, Spring Security, JDK/JNDI, and logging frameworks. Never assume setting one Logback logger to `WARN` silences Java Util Logging or JNDI output streams. **Verify configuration and actual collected output in every real runtime.**

### 8.1. Auditing Log Configuration Per Environment

Recommended checklist:

1. Inventory loggers across the application, Spring LDAP, Spring Security, JNDI, and HTTP layers; locate where levels are set.
2. Run search and authentication cases using dummy data in a test environment.
3. Inspect **the final log lines landing in the collector**, not just the service's local console.
4. Confirm no DNs, filters, credentials, or entry attributes appear even under WARN/ERROR conditions.
5. Enable DEBUG or protocol tracing only under a time-bound investigation ticket, by authorized staff, with post-investigation log cleanup.
6. Revert log levels before returning to normal operations.

You do not need DEBUG logs printing raw usernames/passwords. Most timeout, ACL, TLS, or pooling issues can be diagnosed from error categories, latency, attempt counts, safe result codes, and server-side metrics.

## 9. Logging, Tracing, and Metrics Must Share One Data Policy

A common mistake is redacting DNs in logs while attaching raw DNs to a **trace span**, **metric tag**, **MDC**, or internal header—leaking the exact same data through telemetry.

### 9.1. Field Mapping by Telemetry Signal

| Field | Application Log | Trace Attribute | Metric Label |
| --- | --- | --- | --- |
| `ldap.operation` | Yes | Yes | Yes |
| `ldap.query_kind` | Yes | Yes | Yes, if cardinality is small |
| `ldap.backend` | Yes, logical name | Yes | Yes |
| `outcome` / `error_category` | Yes | Yes | Yes |
| `duration_ms` | Yes, measurement | Span duration | Histogram/Timer |
| `trace_id` | Yes when correlation is needed | Part of trace metadata | **Do not** create a separate label |
| User DN / service bind DN | No | No | No |
| LDAP filter / search values | No | No | No |
| Password / token | No | No | No |
| Entry attributes / group membership | Not by default | No | No |
| Raw exception message | Not by default | Verify exporter/SDK first | No |

Micrometer, OpenTelemetry, or APM agents may apply auto-instrumentation. Even if your code omits sensitive fields, another library might capture them. Inspect span attributes, log correlation, request/response capture, and exception events in the **final storage backend**.

In distributed tracing, propagate `traceparent` per standard conventions—never use DNs or filters as correlation IDs. A trace ID is not a credential, yet traces still need access control because they can reveal topology.

### 9.2. MDC and Structured Logging

MDC holds logging context across an execution flow. Store only safe values such as `traceId`, application ID, component, or operation kind. **Never store `uid`, `userDn`, `filter`, or `password` in MDC**: they can appear on every single log line emitted by that thread.

When using thread pools or `@Async`, ensure proper context cleanup and propagation; never copy an entire request object into logging context just to make one user's logs easier to grep.

## 10. Security Audits Differ from Standard Operational Logs

Sometimes a system must answer "who modified which entry and when?" That is an **audit** requirement that may justify recording certain identifiers, yet **it does not justify putting DNs or usernames into general application logs**.

| Operational Logs | Security Audit Logs |
| --- | --- |
| Measure latency, error rates, saturation, and troubleshoot systems | Support accountability, change investigations, and security compliance |
| Default to query kind and error categories | May record approved actor/target identifiers as required |
| Readable by broad operations staff and observability tools | Strict access control with read/export audit trails |
| Retention tuned for troubleshooting | Retention governed by audit/legal policies |
| Never store sensitive credentials/DNs/filters | Still **never** store passwords, tokens, or secrets |

If an audit requires the target DN of a modify operation, store it in a dedicated, encrypted, access-controlled, access-audited audit store with bounded retention. Prefer storing internal identifiers or links to restricted records rather than raw DNs. Avoid copying audit records into broad-access metric/trace platforms.

In multi-replica or replicated directory setups, client logs saying "modify sent" and "client received success" do not by themselves prove cluster-wide state; cross-check LDAP server audits, replication status, and verification procedures when responses are lost.

## 11. Testing for Zero Sensitive Data Leakage

Redaction testing must start with **dummy data known to be sensitive**, then verify none of those values appear in logs collected across layers. Unit-testing a masking helper alone never proves frameworks, JNDI, or collectors are safe.

### 11.1. Dummy Test Markers

Create unique lab-only markers, for example:

~~~text
TEST_DN=cn=Audit Fixture,ou=people,dc=example,dc=org
TEST_FILTER=(&(objectClass=person)(mail=fixture42@example.org))
TEST_PASSWORD=TEST_ONLY_SECRET_NEVER_USE_IN_PRODUCTION
TEST_ATTRIBUTE=fixture-sensitive-note
TEST_ESCAPED_DN=cn=Doe\, Jane,ou=people,dc=example,dc=org
~~~

These values are **not real credentials**. Use them only in a test LDAP environment. For synthetic errors, simulate exceptions containing DN/filter strings in their messages to verify catch blocks never log raw exceptions.

### 11.2. Test Matrix

| Case | Scenario | Expected Outcome |
| --- | --- | --- |
| S1 | Successful search with dummy uid | Logs show only query kind, outcome, count, latency |
| S2 | Search returns zero entries | Outcome reflects valid search; no uid/filter logged |
| S3 | Search filter with escaped special characters | Logs contain neither raw input nor encoded filter |
| S4 | DN with escaped comma and Unicode | DN not logged despite special syntax |
| S5 | Bind with valid test credentials | Logs success; no password or user DN |
| S6 | Bind with wrong credentials | Error category `auth`; exception message with DN omitted |
| S7 | LDAP server denies permission | Error category `access` or `other`; no entry DN |
| S8 | TCP reset/timeout | Logs network/timeout error; no sensitive endpoint URL details |
| S9 | TLS certificate error | Logs no private keys, secrets, or raw handshake dumps |
| S10 | Successful modify on dummy entry | Logs operation/outcome; no DN or attribute values |
| S11 | Response lost after modify | Client outcome uncertain; no raw entry logged or blind retry |
| S12 | Multi-cause nested exception containing markers | Total emitted logs contain zero markers |
| S13 | HTTP request fails through controller advice | No request body, credentials, or raw exception logged |
| S14 | Tracing and metrics enabled simultaneously | Spans/labels contain no DN/filter/uid or markers |
| S15 | Log level raised in lab | Surfaces framework/JNDI logs before production |
| S16 | Collector and log archive checked | Zero markers in final stored logs and permitted replicas |

**End-to-end pipeline check:** always inspect data at the **end of the pipeline**, such as the log backend operators actually query. Downstream layers may append exception messages or HTTP context after the application emitted a clean log.

### 11.3. Unit Testing with an Appender

If the project uses Logback in tests, attach a `ListAppender<ILoggingEvent>` to the target logger, invoke the service with mocked dependencies, and assert formatted messages contain zero markers. Follow up with collector integration tests because unit tests do not capture every log producer.

~~~java
// Illustrative test assertion; not production code.
String emitted = capturedEvents.stream()
        .map(event -> event.getFormattedMessage())
        .collect(java.util.stream.Collectors.joining("\n"));

org.junit.jupiter.api.Assertions.assertFalse(
        emitted.contains("TEST_ONLY_SECRET_NEVER_USE_IN_PRODUCTION"));
org.junit.jupiter.api.Assertions.assertFalse(
        emitted.contains("fixture42@example.org"));
org.junit.jupiter.api.Assertions.assertFalse(
        emitted.contains("cn=Audit Fixture"));
~~~

`capturedEvents` represents the events collected by the appender in the test setup; configure the appender, run the use case, detach the appender afterward, and also check `ThrowableProxy` if loggers might emit stack traces. The assertions above are a starting point, not an exhaustive test of every logging path.

### 11.4. Testing Catch Blocks with Errors Containing Sensitive Values

One crucial test throws an exception from the LDAP adapter whose message **contains dummy markers**, passing up through service/controller/loggers. Seeing `error_category=other` emitted without the message is the expected safe behavior. If an error-reporting SDK automatically attaches stack traces/causes, configure filtering or scrubbing **before export**.

Test **successes, failures, retries, timeouts, and authentication rejections** alike. Leaks frequently hide in rarely executed error branches, especially where developers added temporary debug logging.

## 12. Playbook When a Log Leak Is Discovered

If a test or audit finds sensitive DNs, filters, or credentials in logs, respond in sequence according to severity and organizational incident procedures:

1. **Identify the source:** application call site, library debug output, trace exporter, collector, HTTP request logging, or exception reporter.
2. **Stop the leak:** disable unsafe logging or sensitive payload capture, prioritizing fixes where data is first emitted.
3. **Assess scope:** what data was exposed, time window, who had read access, replica count, retention, and affected stores.
4. **If credentials were exposed:** execute secret revocation/rotation, evaluate unauthorized usage, and manage the incident per security policy.
5. **Remediate existing records:** purge/redact wherever possible per policy, address backups/archives, and notify stakeholders as required.
6. **Add regression tests:** create marker tests reproducing the leak, verify blocks at both code and collector layers, and monitor post-deploy.

**Note:** fixing the logger today does not erase data already written to log archives, tracing backends, or incident copies. Handle already-persisted data according to retention, security, and compliance obligations.

## 13. Hands-On Exercise: Designing a Safe Logging Policy for the Directory

**Scenario:** A Spring Boot application looks up employees via `LdapTemplate`, authenticates via LDAP bind, and occasionally updates `description` in a test environment. Operations needs to analyze timeout and access-control errors without exposing DNs, filters, or credentials.

### 13.1. Exercise Requirements

1. Prepare a test LDAP server with valid TLS, a least-privilege service account, and dummy entries.
2. Implement `SafeDirectorySearchService` with a fixed `query_kind` and bounded scope/attributes/size limits.
3. Add safe logging for bind and modify: emit only operation, purpose, outcome, error category, and elapsed time as needed.
4. Write an error mapper using structured causes/result codes without printing exception objects or messages.
5. Enable Micrometer/tracing if available in the environment; verify `uid`, DN/filter, and passwords never appear in tags or attributes.
6. Run cases S1–S16 and inspect end-of-pipeline logs using dummy markers.
7. Trigger one `invalidCredentials` failure and one network timeout; compare both in metrics/logs without ever seeing credential values.
8. Document the procedure for short-lived DEBUG activation in the lab and post-investigation teardown/verification.

### 13.2. Sample Results Table

| Field | What to Record |
| --- | --- |
| `test_id` | Case ID, e.g., `S6` |
| `operation` | Search/bind/modify |
| `input_class` | Simulated DN/filter/credential/attribute |
| `expected_log_fields` | Query kind, outcome, elapsed time, error category |
| `forbidden_markers_found` | Count of sensitive markers found |
| `collector_checked` | Yes/no and which backend was inspected |
| `status` | PASS/FAIL with cause notes |

The exercise passes only when **zero forbidden markers** appear across all tested log/trace/metric backends while operators can still identify the error category and correlated request via trace IDs or event correlation.

### 13.3. Self-Assessment Questions

1. Why can `log.info("filter={}", filter)` still leak data despite using SLF4J parameterized logging?
2. Why is `dn.split(",")` not a valid way to parse DNs?
3. What should an `invalidCredentials` exception log to aid operations without enabling account enumeration?
4. Why should `uid`, email, or DN never be used as metric labels?
5. Is HMACing a DN "total anonymization"? Under what conditions does this correlation ID still carry risk?
6. When service logs are clean yet the collector still receives credentials, which producers should you inspect?
7. If `LdapTemplate.modifyAttributes` hits a network timeout, does an `outcome=error` log line prove the entry remained unmodified?

## 14. Pre-Production Checklist

- [ ] Inventoried sensitive LDAP data types: DNs, filters, passwords, tokens, entry attributes, and exception messages.
- [ ] Enforced **allowlist** operational logging: operation, query kind, logical backend, outcome, error category, latency, and safe counts.
- [ ] Excluded raw DNs/filters and credentials from logs, even when search/bind/modify fails.
- [ ] Avoided calling `toString()` on LDAP contexts, request DTOs, entry objects, or secret-bearing configs.
- [ ] Kept unapproved exception objects/messages/stack traces out of general logs.
- [ ] Used structured, stable error categories instead of exception messages; avoided regex-parsing messages to determine error codes.
- [ ] Built filters with proper builders/encoders; never treated encoding as log redaction.
- [ ] Applied the same data policy to MDC, span attributes, metric labels, and baggage.
- [ ] Disabled raw BER traces, JNDI protocol dumps, and verbose debug logs in normal operations.
- [ ] Audited Spring LDAP, Spring Security, HTTP logging, and APM in every environment.
- [ ] Separated operational event logs from security audit logs by access scope and retention policy.
- [ ] Executed marker tests covering success, error, retry, timeout, and escaping, verifying collectors and archives.
- [ ] Established clear incident procedures for credential rotation and exposed log remediation.
- [ ] Avoided relying on sink-side regex scrubbing as the sole protection layer.
- [ ] Provided developers with safe logger examples and code-review rules banning direct request/body/filter/exception logging.

**Closing principle:** the most effective redaction in **Spring LDAP** is **never placing DNs, filters, and credentials into telemetry in the first place**. What operations truly need is operation type, a fixed query identifier, duration, outcome, and error category. From there, teams can diagnose timeouts, TLS, pooling, ACLs, and directory access incidents while safeguarding user data and authentication secrets.
