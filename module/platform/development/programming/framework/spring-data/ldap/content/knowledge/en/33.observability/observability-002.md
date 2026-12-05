# Tracking Errors by Operation Type and Result Code

In the **Observability** chapter of **SPRING_DATA_LDAP**, a log line like "LDAP error" is rarely enough to resolve an incident. When an application accesses a directory via a Spring Data LDAP repository or `LdapTemplate`, you need to know **which operation failed**, **which result code the LDAP server returned (if any)**, **whether the failure occurred at network/TLS or in data and permissions**, and **what actual functionality is impacted**.

For example, a `search` returning an empty list with LDAP code `0 (success)` is completely different from a `lookup` failing with `32 (noSuchObject)`. Similarly, `49 (invalidCredentials)` during Bind differs from `50 (insufficientAccessRights)` when writing an entry. Lumping all of these into a single error counter makes it hard for operations teams to tell whether to inspect passwords, base DNs, ACLs, schema, directory speed, or network connectivity.

This lesson builds a method for tracking errors **by operation type and result code**, from LDAP fundamentals to log, metric, and trace design, Java application integration, and investigation/testing workflows. The examples apply to a directory with hierarchical entries having DNs, `objectClass`, and schema, connected through Spring LDAP and Spring Data LDAP.

## 1. Observation Model: Operation × Outcome × Context

Every LDAP call should be viewed across three distinct dimensions:

1. **Operation type**: connect/TLS, Bind, Search, Add, Modify, Modify DN (rename/move), Delete; at the application level, `lookup` can be added as a business/client label.
2. **Outcome**: success, an LDAP result code from the server, or a client-side exception when no LDAP response was received.
3. **Safe context**: calling feature, entry type (user/group), logical endpoint, processing duration, retry attempt count, trace ID, and search branch as predefined labels.

```mermaid
flowchart LR
    A["HTTP / Job / Message"] --> B["Directory Service"]
    B --> C["Repository / LdapTemplate"]
    C --> D["ContextSource / JNDI"]
    D --> E[("LDAP server")]
    C -.-> O["Observation: operation, duration, outcome"]
    D -.-> O
    E -. "result code if received" .-> O
    O --> L["Structured logs"]
    O --> M["Metrics"]
    O --> T["Traces"]
```

**Not every error event has an LDAP result code.** An LDAP result code is a field in an **LDAP response**, whereas DNS failures, connection refused, socket timeouts, TLS handshake failures, and certificate errors can happen **before the server sends any response**. These cases need `result_code=unavailable` or `not_applicable` by convention, along with a dedicated `error_family`, rather than fabricating codes like `52` or `80`.

### 1.1. Distinguishing Business Level and Protocol Level

A single call to `personRepository.findByUid("linh")` is a **repository operation**. Underneath, Spring LDAP/JNDI may execute one or more protocol operations depending on connection state and Bind behavior. Thus there are two kinds of telemetry:

| Level | Example | Used to Answer |
| --- | --- | --- |
| **Use case / adapter** | `directory.lookup_user`, `repository.findByUid` | Did the user feature succeed? How long did it take? |
| **LDAP request/response** | `BindResponse(resultCode=49)`, `SearchResultDone(resultCode=0)` | What did the server return for each actual operation? |

Do not assume **one repository call = one LDAP request**. If the system retries or automatically performs a Bind when opening a connection, one use case can generate multiple attempts. Use-case metrics and LDAP-request metrics are both useful, but they must be named differently so they are not double-counted.

## 2. Labeling Operation Types by True LDAP Meaning

Recommended finite set of label values:

| `operation` | Purpose | Common Error Scenarios |
| --- | --- | --- |
| `connect` | Open socket/connection to directory; a client event, not a protocol LDAP operation | DNS, timeout, connection refused |
| `start_tls` | Send StartTLS extended operation then perform TLS handshake | Unsupported by server, invalid certificate, handshake failure |
| `bind` | Authenticate with a Bind identity | Invalid credentials, stronger authentication required |
| `search` | Find entries by base DN, scope, and filter | Nonexistent base, result limits, insufficient permissions |
| `lookup` | Read a single entry by DN at the Spring LDAP layer (usually maps to a Search operation) | Nonexistent DN, insufficient permissions |
| `add` | Create a new entry with valid DN/`objectClass`/attributes | Duplicate DN, missing mandatory attributes, insufficient permissions |
| `modify` | Add/replace/delete attribute values | Schema error, constraint violation, insufficient permissions |
| `modify_dn` | Rename RDN or move parent DN | Target DN already exists, missing target OU, ACL, naming rules |
| `delete` | Delete an entry | Nonexistent entry, non-leaf entry has children, insufficient permissions |
| `unbind` | End an LDAP session; no result response like the operations above | Client-side socket/connection close |

The operation name is an **application constant**. Never use `uid`, DN, full hostname, or user-supplied method names as the `operation` value: they create high-cardinality metric labels and can leak directory information.

In particular, `lookup` is a convenient operation name in the **Spring LDAP API**; at the LDAP wire protocol level, reading a single entry is normally represented as a **Search** whose base DN is that entry and whose scope targets only that entry. If you build dashboards combining client data and server audit logs, agree on a mapping so `lookup` is not mistaken for a distinct LDAP operation code.

## 3. LDAP Result Codes to Track

An LDAP result code is an integer in the server's response, defined primarily by LDAPv3 (RFC 4511 and extensions). `0` indicates success; many other codes describe errors or control conditions that must be handled. The following table selects codes commonly encountered when running Spring Data LDAP:

| Code | LDAP Name | Seen on Operation | Interpretation / Next Check |
| ---: | --- | --- | --- |
| **0** | `success` | Bind, Search, Add, Modify, Modify DN, Delete | Server completed the operation; a Search returning 0 entries can still have code 0 |
| **1** | `operationsError` | Various | Server failed to process due to internal/operational conditions; check server logs |
| **2** | `protocolError` | Various | Malformed protocol request or unsupported server feature |
| **3** | `timeLimitExceeded` | Search | **Server-enforced time limit**, distinct from client socket timeout |
| **4** | `sizeLimitExceeded` | Search | Results exceeded limit; partial entries may have been received |
| **8** | `strongerAuthRequired` | Bind/Search/Write | Server requires a stronger authentication mechanism |
| **10** | `referral` | Search and others | Server redirects to another directory; handling depends on client/referral policy |
| **11** | `adminLimitExceeded` | Search | Exceeded administrative limit such as server resources/query limits |
| **13** | `confidentialityRequired` | Bind/Search/Write | Directory requires transport/data confidentiality protection |
| **16** | `noSuchAttribute` | Modify | Target attribute/value does not exist as requested |
| **19** | `constraintViolation` | Add/Modify | Value violates schema or policy constraints |
| **20** | `attributeOrValueExists` | Modify | Attempted to add an attribute/value that already exists |
| **21** | `invalidAttributeSyntax` | Add/Modify | Value is invalid according to attribute syntax |
| **32** | `noSuchObject` | Search/Lookup/Delete/Modify | Base DN or target DN does not exist or is invisible under access controls |
| **34** | `invalidDNSyntax` | Various DN-based ops | Supplied DN has invalid syntax |
| **49** | `invalidCredentials` | Bind | Incorrect DN/password or equivalent server authentication failure |
| **50** | `insufficientAccessRights` | Search/Add/Modify/Modify DN/Delete | Bind account lacks permission to perform the operation |
| **51** | `busy` | Various | Server is busy; consider controlled retry |
| **52** | `unavailable` | Various | Server reports the LDAP service is currently unavailable |
| **53** | `unwillingToPerform` | Various | Server refuses due to policy or state; needs dedicated logging |
| **64** | `namingViolation` | Add/Modify DN | DN/RDN violates naming rules |
| **65** | `objectClassViolation` | Add/Modify | Invalid `objectClass` or missing mandatory attributes |
| **66** | `notAllowedOnNonLeaf` | Delete | Cannot delete an entry that still has children per server policy |
| **67** | `notAllowedOnRDN` | Modify | Attempted to invalidly modify/delete an attribute value forming the RDN |
| **68** | `entryAlreadyExists` | Add/Modify DN | Target DN is already in use |
| **80** | `other` | Various | Server reported an unclassified error; inspect logs/diagnostics safely |

There is no "universal error code for every LDAP failure": this table describes **result codes actually sent by the server**. For instance, on TCP connection refused, there is no `BindResponse` and **you cannot conclude the server returned 52**. Some servers also include proprietary diagnostic messages or Bind subcodes; those can contain sensitive data and are not cross-vendor standard codes suitable for metric labels.

### 3.1. Three Commonly Confused Cases

**Case A – Search finds no results yet still succeeds:**

```text
operation=search
base=ou=people,dc=example,dc=org
filter=(uid=non-existent)
entry_count=0
ldap_result_code=0
outcome=success
```

`findByUid` returns an empty `List` or the business API returns "not found"; this is not an LDAP-level failure. If application rules treat "user not found" as a 404 error, track **business outcome** separately rather than distorting protocol error metrics.

**Case B – Search starts at a nonexistent base DN:**

```text
operation=search
base=ou=missing,dc=example,dc=org
ldap_result_code=32
outcome=error
error_family=directory_data
```

Here, the server reports `noSuchObject`. Check `ContextSource.base`, the relative base of the query/`@Entry`, actual naming contexts, and ACLs; do not automatically blame the filter.

**Case C – Request never reached the server:**

```text
operation=search
ldap_result_code=unavailable
outcome=error
error_family=transport_timeout
```

This may be a socket timeout or dropped connection. It differs from server code `3 timeLimitExceeded` and also differs from `52 unavailable` in an LDAP response.

## 4. Classifying Errors Along Two Axes Instead of a Single Label

Preserve the **exact standard result code** when known accurately. In addition, attach `error_family` for aggregation and alerting:

| `error_family` | Signal Source | Examples / Response |
| --- | --- | --- |
| `none` | Successful response | Code 0; latency and result count still need monitoring |
| `authentication` | LDAP 49, 8, or verified authentication errors | Check credentials, secret rotation, Bind policy |
| `authorization` | LDAP 50 | Check ACLs by operation, target DN/OU, and Bind identity |
| `data_or_schema` | LDAP 16, 19, 20, 21, 32, 34, 64, 65, 66, 67, 68 | Check base DN, entry, schema, naming rules, request |
| `server_limit` | LDAP 3, 4, 11 | Review base/scope/filter, server limits, and paging |
| `server_availability` | LDAP 51, 52; some verified cases of 1/80 | Check server load, listener, directory status |
| `server_policy_or_other` | LDAP 53 or unclassified codes | Check server policy and logs, do not guess |
| `transport` | DNS, connection refused/reset, socket timeout **without LDAP response** | Check network, endpoint, pool, and timeouts |
| `tls` | Handshake failure, certificate/hostname mismatch | Check CA, certificates, TLS, and StartTLS |
| `client_mapping` | Java mapper, attribute type conversion, code bug | Check DTO, `@Entry`/`@Attribute`, multi-valued data |
| `unknown` | Insufficient evidence to determine code and category | Keep safe traces/logs for investigation |

This is an **application-proposed classification**, not a mandatory LDAP taxonomy. A code does not always map to a single cause: for example, `53 unwillingToPerform` can indicate a server policy restriction rather than server overload. Codes such as `10 referral` and `14 saslBindInProgress` have special control semantics; evaluate the complete flow instead of always treating them as terminal errors.

Recommended three separate fields:

- `ldap_result_code`: `0`, `49`, `50`, `68`, etc. if **received and verified** from an LDAP response; `unavailable` when there is no response, `unknown` when the wrapper cannot extract the code.
- `outcome`: `success`, `error`, or `partial` as sensibly defined by the application. A search hitting size/time limits may have received partial entries and should not be marked fully successful.
- `error_family`: operational aggregation group such as `authentication`, `transport`, `data_or_schema`; use `none` for successful operations.

## 5. Shared Event Schema for Logs, Metrics, and Traces

A **structured event** should carry easily correlatable data without exposing LDAP attributes or causing high cardinality:

| Field | Example | Rule |
| --- | --- | --- |
| `service` | `employee-api` | Fixed service name |
| `operation` | `search` | One of the finite label values |
| `resource_kind` | `person`, `group` | Application-defined resource type |
| `endpoint_id` | `ldap-primary` | Fixed endpoint alias; avoid arbitrary IPs/hostnames |
| `outcome` | `error` | `success`/`error`/`partial` |
| `ldap_result_code` | `50`, `unknown`, `unavailable` | Only use standard integers with evidence |
| `error_family` | `authorization` | Value from the finite classification table |
| `duration_ms` | `42` | Latency measured at a defined boundary |
| `attempt` | `1` | Attempt count, preferred in logs/traces; not necessarily a metric label |
| `trace_id` | `f4e...` | Used to correlate logs/traces, **not** as a metric label |
| `result_count` | `0` | Useful for Search; numeric value, **not** a label per number |

Example log when the server **actually returned** `50` for a Modify operation:

```json
{
  "service": "employee-api",
  "operation": "modify",
  "resource_kind": "person",
  "endpoint_id": "ldap-primary",
  "outcome": "error",
  "ldap_result_code": "50",
  "error_family": "authorization",
  "duration_ms": 42,
  "attempt": 1,
  "trace_id": "7b12f8c0ab204eef",
  "message": "LDAP operation rejected"
}
```

Logs must not contain `bindPassword`, user DNs, raw `(uid=...)` filters, `userPassword`, email values, full `member` lists, entry payloads, or unredacted diagnostic messages. That data can be personal information or secrets. If you need to analyze a specific DN, use an **access-controlled internal reference ID** in dedicated security logs rather than placing full DNs in all traces and metrics.

## 6. Instrumenting at the Spring Data LDAP Boundary

Spring Data LDAP does not guarantee automatically publishing a metric with both `operation` **and LDAP result code** for every repository call. Define your instrumentation points clearly:

1. **Adapter/repository-facing layer** measures duration and outcome of use cases such as `findByUid` or `updateGroup`; convenient for understanding business impact.
2. **LDAP protocol layer or server audit logs** capture the exact LDAP code when a response actually carries one; align with the corresponding operation via consistent naming/recording.
3. **Connection/TLS layer** explicitly records failures lacking an LDAP response; do not "fill in" protocol codes on network exceptions.

### 6.1. Measuring Operations with Micrometer

In an application with Micrometer, you can wrap a repository call with a timer and counter. The example below uses only finite-cardinality labels and **does not guess LDAP codes from exceptions**:

```java
import java.util.Locale;
import java.util.function.Supplier;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.NamingException;
import org.springframework.stereotype.Component;

@Component
public class LdapClientMetrics {
    public enum Operation { SEARCH, ADD, MODIFY, MODIFY_DN, DELETE }

    private final MeterRegistry registry;

    public LdapClientMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(Operation operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        String errorFamily = "none";

        try {
            return action.get();
        } catch (NamingException ex) {
            outcome = "error";
            errorFamily = "ldap_client_exception";
            throw ex;
        } catch (RuntimeException ex) {
            outcome = "error";
            errorFamily = "application_exception";
            throw ex;
        } finally {
            String op = operation.name().toLowerCase(Locale.ROOT);

            sample.stop(Timer.builder("directory.ldap.operation.duration")
                    .tag("operation", op)
                    .tag("outcome", outcome)
                    .tag("error_family", errorFamily)
                    .register(registry));

            Counter.builder("directory.ldap.operation")
                    .tag("operation", op)
                    .tag("outcome", outcome)
                    .tag("error_family", errorFamily)
                    .register(registry)
                    .increment();
        }
    }
}
```

Using it at the adapter boundary (e.g., a repository with `findByUid`):

```java
// These two dependencies are injected into the adapter via constructor.
List<PersonEntry> entries = ldapClientMetrics.measure(
    LdapClientMetrics.Operation.SEARCH,
    () -> personRepository.findByUid(uid)
);
```

This example illustrates measuring **one business call from the adapter**. `uid` does not appear in metric labels. `NamingException` here is the exception class published by **Spring LDAP** (`org.springframework.ldap.NamingException`), not `javax.naming.NamingException` from JNDI. Other LDAP/JNDI errors may be translated by Spring into specific exception subclasses or different wrappers; the business classification table should be tuned to your library version and actual code paths.

The code above only produces **outcome and broad error family**, not `ldap_result_code`, because there is no universal mechanism guaranteeing extraction of the numeric code from all Spring LDAP exceptions. An `AuthenticationException` may suggest a Bind failure, but **it is not enough to assert response code 49 was always returned** without inspecting the response. Do not extract codes by parsing provider-specific `getMessage()` strings, and do not log raw messages that may contain sensitive data.

To capture exact codes, you need a source that observes responses (appropriate LDAP client/protocol instrumentation) or directory server audit logs. When using server logs, consider how to correlate request events with client outcomes and traces; **do not assume** HTTP trace IDs are automatically transmitted over the LDAP protocol.

### 6.2. Recording Result Codes When Verified Protocol Data Exists

Suppose the system has a verified response collector from the server (or a directory audit log processor). You can then emit a counter by `operation` and **actually observed** LDAP code:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class LdapResponseMetrics {
    private final MeterRegistry registry;

    public LdapResponseMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    // Call only when resultCode is actually obtained from an LDAP response/audit.
    public void recordResponse(String knownOperation, int resultCode) {
        Counter.builder("directory.ldap.response")
            .tag("operation", knownOperation)
            .tag("result_code", Integer.toString(resultCode))
            .register(registry)
            .increment();
    }
}
```

`recordResponse` is an **application-defined** helper, not a built-in callback automatically invoked by `LdapTemplate`. The external collector must validate that `knownOperation` is one of the allowed names and ensure each response is counted only once. Do not pass arbitrary input into the `operation` label. If no accurate code source exists yet, leave the separate response metric unimplemented instead of fabricating numbers by guesswork.

### 6.3. Level of Automation to Verify in Your Project

In Spring Boot, **Actuator + Micrometer** can provide the registry and metrics endpoint if dependencies/exporters are configured. However:

- `spring-boot-starter-actuator` does not automatically turn every repository method into LDAP result code metrics.
- `@Observed`/Micrometer Observation can create spans and metrics for instrumented call sites, but an LDAP result code label still needs a reliable data source to populate it.
- JNDI LDAP pools or connection factories may issue extra Bind/StartTLS calls when borrowing or creating connections; measure connections separately if needed rather than mixing them into a single Search operation.
- Do not enable full wire logging of LDAP payloads in production to capture result codes when those logs risk containing Bind passwords or personal attributes.

## 7. Example Metric Design and Dashboards

A metric naming schema might include:

| Logical Metric | Type | Labels | Meaning |
| --- | --- | --- | --- |
| `directory.ldap.operation` | Counter | `operation`, `outcome`, `error_family` | Adapter call count by operation type |
| `directory.ldap.operation.duration` | Timer | `operation`, `outcome`, `error_family` | Adapter call latency |
| `directory.ldap.response` | Counter | `operation`, `result_code` | Count of LDAP responses with confirmed result codes |
| `directory.ldap.retry` | Counter | `operation`, `reason` (finite set) | Actual retry count |
| `directory.ldap.pool.active` | Gauge (when supported pool exists) | `pool_id` | Number of active connections |

With the Prometheus registry, names are converted to Prometheus format; for example, counter `directory.ldap.operation` may be exported as `directory_ldap_operation_total`, and Timer `directory.ldap.operation.duration` produces corresponding `_seconds_count` and `_seconds_sum` series. Verify the **actual names at the exporter**, as naming rules, suffixes, and configuration can vary by registry/version.

Illustrative PromQL queries, assuming the metrics above are exported with those names:

**Error rate by operation over 5 minutes:**

```promql
sum by (operation) (
  rate(directory_ldap_operation_total{outcome="error"}[5m])
)
```

**Error ratio for Search operations** (use when request volume is sufficient):

```promql
sum(rate(directory_ldap_operation_total{
  operation="search",outcome="error"}[5m]))
/
clamp_min(
  sum(rate(directory_ldap_operation_total{
    operation="search"}[5m])),
  0.001
)
```

**Rate of LDAP response code 49 on Bind:**

```promql
sum(rate(directory_ldap_response_total{
  operation="bind",result_code="49"}[5m]))
```

**Top LDAP result codes by operation:**

```promql
sum by (operation, result_code) (
  rate(directory_ldap_response_total[5m])
)
```

Organize dashboards into panel groups: **request rate + error rate**, **latency (p50/p95/p99 if Timers have appropriate histograms/percentiles configured)**, **top operation × result code**, **transport/TLS failures without response**, **retries**, **per-endpoint status**, and **business API impact**.

Do not use `uid`, DN, filter, email, trace ID, or verbatim error messages as labels. Metrics whose cardinality scales with user data consume excessive resources and can leak personal data into the monitoring system.

## 8. Alerting by Error Category Without False Grouping

Not every non-zero code needs to page on-call. Depending on the function:

| Signal | Suggested Handling Severity | First Action |
| --- | --- | --- |
| `search` returns code 0 and `result_count=0` | Normal business outcome or event to track separately | Check "not found" cases; do not alert as LDAP outage |
| Sudden spike in `bind` code 49 | Credential alert or anomalous authentication event | Separate service-account Bind from user Bind; check secret/policy changes |
| Spike in `modify`/`modify_dn` code 50 | Permission alert or broken update flow | Check Bind identity, target OU, ACLs, and recent deployments |
| Spike in `add`/`modify_dn` code 68 | Track identity conflicts | Review DN generation logic, retries, and idempotency |
| Spike in `search` code 3/4/11 | Query exceeding limits alert | Check search base, scope, filter, result limits, paging |
| Spike in `search` code 32 | Directory structure / base DN change alert | Check base DN, OU, ACLs, and naming context |
| Multiple operations with 51/52 or timeouts | Directory availability incident | Check server load, listener, network, connection pool |
| TLS / hostname mismatch errors | High priority due to risk of halting secure connections | Check certificates, truststore, and DNS; do not disable verification |
| Spike in `modify` code 65 | Schema or deployment code error | Check `objectClass`, `MUST`/`MAY` attributes, payload |

*Reference* alert criterion example (must be calibrated to your real baseline): for an operation with sufficient traffic, an error ratio exceeding **2% continuously for 10 minutes** can be a signal to investigate. Combine **minimum request volume**, API impact, and recurrence; if there was only 1 request in 10 minutes, a 100% error ratio does not automatically carry the same priority as thousands of failing requests.

Distinguish **security alerts** from **availability alerts**: repeated Bind code 49 failures may indicate bad secret rotation, locked accounts, or anomalous access; do not treat them identically to `52 unavailable`. At the same time, avoid putting UIDs/passwords into alert notifications.

## 9. Logs and Traces: Enough to Find Root Causes Without Exposing Data

A request flows through controller → service → repository/`LdapTemplate` → `ContextSource` → directory. You can create spans at the service or adapter boundary to see wait times, retry counts, and where errors occur.

```mermaid
sequenceDiagram
    autonumber
    participant H as HTTP/API
    participant A as LDAP adapter
    participant J as JNDI / ContextSource
    participant S as Directory
    H->>A: findByUid(uid)
    Note over A: Start span: ldap.search
    A->>J: Search(base, scope, filter)
    J->>S: LDAP SearchRequest
    S-->>J: SearchResultDone(resultCode)
    J-->>A: Entries or translated exception
    Note over A: Record duration, outcome, error_family
    A-->>H: DTO / business error
```

Useful conventions:

- **Log at the right boundary:** emit one completion event per attempt or adapter call, including `operation`/`outcome`. Avoid duplicate error logs across controller, service, and repository when unnecessary.
- **Trace ID and request ID:** use them to link events within the application. A client-side span does not automatically prove the LDAP server knows the trace ID; a correlation mechanism is needed to join with directory audit logs.
- **Distinguish timeouts:** log application-level timeouts, socket timeouts, server `timeLimitExceeded(3)`, and queries hitting `sizeLimitExceeded(4)` as distinct cases.
- **Preserve retry information:** one logical request may have attempt 1 and 2. Log `attempt`, backoff, and final outcome; track retry count and post-retry success count separately.
- **Never log secrets:** do not log passwords, Bind request payloads, full DNs/filters, or personal attributes by default. When the server returns a diagnostic message, send only a classified and redacted version to centralized logging.
- **Control access to telemetry:** authentication error codes, top lookup functions, and operation timestamps can be operationally sensitive even without passwords.

### 9.1. Why Not Extract LDAP Codes from Raw Exception Text?

Spring LDAP typically translates `javax.naming.NamingException` from JNDI into Spring LDAP exceptions. Exceptions at this layer are useful for error categorization, but **they do not guarantee exposing a standard integer result code field**.

For example, a message might contain `LDAP: error code 49` in one provider version, while another provider may change the format, append subcodes, or omit the code from the message. Parsing text as a canonical metric source easily causes **misclassification**, information leaks, and breakage across library upgrades. When the mechanism cannot verify the response, setting `ldap_result_code=unknown` and logging a normalized `exception_type` is an auditable choice.

## 10. Investigating Incidents with a Fixed Workflow

When a dashboard shows rising errors, determine step by step:

1. **Which operation is failing?** `bind`, `search`, `modify`, `modify_dn`, or `delete`? Only one operation or all operations?
2. **Was an actual LDAP code received?** If not, check DNS/TCP/TLS/connection pool first. If a code exists, analyze using the result code table.
3. **Which endpoint and `resource_kind` are affected?** Only the `people` branch or also `groups`? Only the primary server or all nodes?
4. **What is the error ratio and blast radius?** How many attempts and logical requests; did it rise alongside a deployment, secret rotation, ACL/schema change, or directory server event?
5. **Did retries or partial results occur?** Was the final outcome success or error; did a search return partial data before being stopped by `3`/`4`?
6. **Verify against the directory:** use a test endpoint and an appropriately authorized account to reproduce. Avoid testing real passwords over unencrypted LDAP; for simple Bind, use LDAPS or verified StartTLS.
7. **Fix at the right layer:** URL/truststore config for TLS, Bind credentials/rights for 49/50, base/scope for 32, schema for 65, filter/paging for 3/4/11.

### 10.1. Three Real-World Scenarios

**Scenario 1 – After rotating the Bind account password, all Search operations fail**

The dashboard shows a spike in `bind/result_code=49` while the server remains up. Check secret rotation, `spring.ldap.username/password` configuration, connection recreation behavior, and account status. Do not relax ACLs or alter search bases to "fix" this error.

**Scenario 2 – Added a feature to search employees under a new OU, but no data appears**

The `search` query can return code `32` if the **new base DN does not exist**, or code `0` with `result_count=0` if the base exists but scope/filter do not match. The two cases have different fixes: check the base first for `32`; check scope, filter, and permissions for code 0 with 0 results.

**Scenario 3 – Renaming a user fails after moving OUs**

`modify_dn/result_code=68` suggests the target DN already exists; `50` suggests the Bind account lacks permissions, `64` suggests naming rules, and `52` means the server reported unavailable. If there is no response and only a timeout, do not conclude with certainty that the rename failed: the operation may have succeeded on the server before the connection dropped ahead of the client receiving the reply. Read the **old DN, new DN, and a stable entry identifier** before retrying to avoid corrupting data.

## 11. Testing the Observability System

Separate **metric collection tests** from **live LDAP tests**. Unit tests can verify counters/timers and finite labels; however, verifying result codes by operation requires a test directory supporting schema, ACLs, and fault configuration.

| Test Case | Data / Condition | Expected Signal |
| --- | --- | --- |
| Search finds 1 entry | Valid base/filter | `operation=search`, `outcome=success`, code 0 if response source exists, `result_count=1` |
| Search finds no entries while base exists | Non-matching filter | Code 0, `result_count=0`; **do not** increment LDAP error metrics |
| Search with nonexistent base | Wrong base DN | Code 32 if server responds accordingly |
| Bind with wrong credentials | Invalid account/password in test env | Code 49 when LDAP response exists; do not log password |
| Modify lacking ACL | Bind with read-only account | Code 50, `operation=modify` |
| Add existing DN | Create duplicate DN entry | Code 68, `operation=add` |
| Add missing MUST attribute | Test directory schema | Code 65 or appropriate schema violation response |
| Delete entry with children | Non-leaf entry, disallowed by server | Code 66 when server returns this error |
| Search exceeding server limit | Create enough entries to exceed limit | Code 3/4/11 per enforced limit; do not mark fully successful |
| Server stopped before connecting | TCP refused | `error_family=transport`, `ldap_result_code=unavailable` |
| Untrusted certificate | Invalid CA/hostname | `error_family=tls`; do not fall back to unencrypted channel |
| Timeout after a Modify DN | Lost response after operation | Record attempt, reconcile DNs before retry, do not assert an LDAP code without response |

With Micrometer, you can use `SimpleMeterRegistry` in unit tests to read back counters and timers after calling `measure(...)`. Test both success and failure paths: there must be **one recording** per measured attempt, no credentials/UIDs written as tags, and no success recorded when the lambda throws an exception.

In integration tests, verify **codes from a source capable of actually reading LDAP responses**; do not make tests pass code "49" by hardcoding it in a mapper from every `AuthenticationException`. If only a Spring LDAP exception is available without a standard code, unit tests should verify `error_family` and `ldap_result_code=unknown`, while explicitly documenting the observation source's limitation.

## 12. Production Implementation Checklist

1. **List operations** the application actually invokes: `bind`, `search`, `add`, `modify`, `modify_dn`, `delete`, plus connect/TLS errors.
2. **Choose clear measurement boundaries:** adapter operations versus protocol requests/responses, giving separate metric names to the two levels.
3. **Preserve standard result codes when evidenced:** distinguish `0`, `32`, `49`, `50`, `52`, `65`, `68`, and related codes; do not infer codes from network exceptions.
4. **Define `outcome` and `error_family`:** separate success with 0 entries, partial results, authentication errors, authorization errors, schema errors, and transport errors.
5. **Bound cardinality:** use only `operation`, `resource_kind`, `endpoint_id`, and finite error groups in metrics; put trace IDs/attempts in logs or traces.
6. **Protect data:** never log passwords, Bind payloads, unredacted DNs/filters/entries, or raw server diagnostics.
7. **Observe retries and timeouts:** measure per-attempt latency and final use-case outcome; track behavior after ambiguous Modify/Modify DN failures.
8. **Build dashboards/alerts by operation × code:** tune thresholds to traffic and impact, distinguishing system outages from normal user input/business outcomes.
9. **Test against a directory:** run cases for 0/0 entries, 32, 49, 50, 65, 68, timeouts, and TLS errors where safely simulatable.
10. **Verify on library or server upgrades:** exception mapping, diagnostics, log formats, referral policies, codes, and metric exporters can change.

## 13. Self-Check Questions

1. **Is `findByUid` returning an empty list an LDAP error 32?** No. If the base is valid and the server completes the Search normally, a 0-entry result usually carries LDAP result code 0.
2. **Is a socket timeout always LDAP result code 3 or 52?** No. `3` and `52` are codes inside server responses; a client-side timeout may have no LDAP response at all.
3. **How do `49` and `50` differ?** `49` normally appears when Bind fails due to credentials; `50` indicates insufficient access rights for a requested operation.
4. **Which code should you investigate when Add fails because the DN already exists?** `68 entryAlreadyExists` if the server returns that code.
5. **Should DN or UID be used as a metric tag to make finding logs easier?** No. They have high cardinality and may be sensitive data; use safe traces/logs for detailed lookups.
6. **Can you guarantee extracting the exact LDAP result code from every `LdapRepository` exception?** No. You must identify the actual response source; when unavailable, mark `unknown` or `unavailable`.
7. **Should you immediately retry Modify DN upon timeout?** Never perform blind automatic retries. Reconcile the old/new DNs and entry identifier first because the server may have already applied the operation.
8. **Why do you need both application-level and LDAP-response-level metrics?** One use case can generate multiple requests/attempts; having both levels lets you measure business impact and pinpoint directory causes.

**Remember:** Effective LDAP error tracking requires **operation**, **real result code when available**, and **error category when there is no response**, along with safe context and elapsed time. In SPRING_DATA_LDAP, place instrumentation at the adapter/`ContextSource` and combine appropriate response/audit sources to distinguish empty searches, bad credentials, insufficient permissions, schema violations, DN conflicts, server limits, and connect/TLS failures. Keep metric labels finite, avoid exposing directory data, and test with realistic failure scenarios.
