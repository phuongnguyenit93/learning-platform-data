# Correlating Application Logs with Vault Request IDs and Audit Logs

## 1. Goal: Tracing a Vault Call from Java to the Audit Log

In the **SPRING_VAULT** module, Java applications call HashiCorp Vault via `VaultTemplate` or `VaultOperations` to read KV secrets, generate database credentials, encrypt with Transit, issue PKI certificates, or renew tokens and leases. When a call fails, Spring Boot logs might only show `VaultException` or HTTP 403. Operators still need to answer concrete questions:

- Which business request in `orders-api` triggered the Vault call?
- Which request did Vault receive, and on what mount, namespace, and path?
- Was the request rejected due to ACLs, an expired token, an incorrect KV v2 path, or an engine error?
- How many Vault calls did a single Java request generate, including re-logins and lease renewals?
- Can evidence be correlated between application logs and Vault audit logs **without writing tokens or secrets into logs**?

The solution is connecting identifiers that serve different roles: **application correlation ID**, **trace ID** (if using distributed tracing), and **Vault request ID**. Specifically, Vault generates a distinct identifier for every API request; that identifier allows matching the response on the application side with the `request` / `response` entries in Vault audit logs.

This lesson explains how to structure logs, retrieve request IDs in Spring Vault, query JSON audit logs, and design integration tests. The goal is **observing failure causes and latency** while preserving least-privilege policies and protecting sensitive data.

## 2. Three Different Identifiers and Their Scopes

| Identifier | Created By | Scope | Purpose |
|---|---|---|---|
| `app_request_id` / correlation ID | Trusted API gateway, application, or tracing tool | A single business request execution | Grouping log lines belonging to the same HTTP request / message |
| `trace_id` (OpenTelemetry/Micrometer Tracing) | Distributed tracing system | A distributed trace spanning multiple services/spans | Linking REST, JDBC, Vault client, and other service calls when instrumented |
| `vault_request_id` | **Vault server** for each API request | One specific Vault API call | Joining Java logs with the audit entry having matching `request.id` |

Suppose an HTTP `GET /orders/123` request causes the application to read a secret and perform Transit encryption. You may see:

~~~text
app_request_id = 8fbb9e31-6d3b-4411-82e3-0871454f2464

Java -> Vault GET  secret/data/apps/orders/config
        vault_request_id = 22a8124e-e47f-4fc9-9964-c5623dd66357

Java -> Vault POST transit/encrypt/orders-key
        vault_request_id = 6ba42291-5d46-4a4a-883b-60d79b984833
~~~

The two Vault request IDs above are only **illustrative UUIDs**. Both can belong to the same `app_request_id` and `trace_id`, but they should **not** be expected to share the same Vault request ID.

**Do not try to assign a Vault request ID by sending an application correlation ID in an arbitrary HTTP header.** Vault generates the request ID and returns it according to its protocol. If you attach `X-Request-ID` or `traceparent` to the HTTP request, those headers do not by default replace the `request.id` field in Vault audit logs.

Workload login calls (Kubernetes auth/AppRole), token renewals, lease renewals, and `SecretLeaseContainer` rotations can also create **separate Vault request IDs** outside the scope of the business request currently being handled.

## 3. Three Log Sources to Distinguish

| Source | Where Is It Generated? | Useful Content | Limitations |
|---|---|---|---|
| Spring Boot application logs | JVM / service logging backend | `app_request_id`, `trace_id`, operation, path template, `vault_request_id` when available, outcome, duration | Does not prove Vault actually processed the request if only "about to send" is logged |
| Vault **audit log** | Enabled audit device on the Vault cluster | `request`/`response` entries, `request.id`, operation, path, namespace, auth metadata, error | May HMAC data; complete only for events actually audited by functioning audit devices |
| Vault **operational logs** and telemetry | Vault server / metrics endpoint | Server status, leader, storage, plugins, latency, system error counts | Does not replace audit logs for tracing authorization of a specific request |

A `permission denied` event can appear in all three places with different meanings:

- The application logs an exception when calling a path.
- Vault audit may show operation/path/namespace/auth context along with an `error` field or policy results.
- Operational logs indicate whether server, seal, storage, plugin, or proxy errors occurred around the same time.

Do not confuse reverse-proxy access logs with Vault audit logs. A proxy can log status codes and HTTP routes, but it does not replace policy evaluation or Vault-generated audit data.

## 4. Correlation Flow from Business Request to Audit

~~~mermaid
sequenceDiagram
    participant U as Client / API gateway
    participant J as Spring Boot service
    participant V as HashiCorp Vault
    participant A as Vault audit device
    participant L as Centralized logging system

    U->>J: HTTP request (app_request_id, trace context)
    J->>J: Set MDC / trace context
    J->>V: Vault API request (workload token)
    V->>A: Audit entry type=request, request.id=V123
    V->>V: Authentication, ACLs, and secrets engine
    V->>A: Audit entry type=response, request.id=V123
    V-->>J: HTTP response (request_id=V123 if available)
    J->>L: App log: app_request_id, vault_request_id=V123
    A->>L: Audit request/response with request.id=V123
    L->>L: Join vault_request_id = request.id
    J-->>U: Business response
~~~

In applications with distributed tracing, `trace_id` locates the flow across services; `vault_request_id` is the **most precise join key** once Vault has processed a request.

If the application fails due to DNS, TLS handshake, or timeout **before Vault receives the request**, there may be **no audit entry**. Conversely, if Vault processed the request but the response was lost on the return path, an audit entry can exist even though Java never received `request_id`. Thus, the absence of an ID in Java **does not automatically prove** Vault never received the request.

## 5. Audit Log Structure and Join Fields

Vault audit logs are typically newline-delimited JSON records (JSON Lines). Each request/response is logged as an entry according to the audit configuration and specific server behavior.

Important fields:

| Audit JSON Path | Meaning | How to Use |
|---|---|---|
| `type` | `request` or `response` | Distinguishes the two phases of the same call |
| `request.id` | Vault-generated ID for the request | **Primary join** with `vault_request_id` from Java |
| `request.operation` | `read`, `update`, `create`, `delete`, `list`, etc. | Classifies the operation type Vault executed |
| `request.path` | API path handled by Vault | Identifies the exact mount and endpoint, e.g., `kv/data/...` |
| `request.namespace` | Namespace / ID if present | Distinguishes environments with identically named mounts/paths |
| `request.mount_type` and `request.mount_accessor` | Mount metadata when recorded | Identifies the secrets engine or auth mount |
| `auth` / `request.policy_results` | Authentication/authorization context if present | Diagnoses ACLs; not every request contains every field |
| `error` | Error reason when present | Helps distinguish denied, invalid request, and backend error |
| `time` | Entry timestamp | Aligns with application timestamps to reconstruct timelines |
| `response` | Response metadata for response entries | Analyzes results when present, noting HMAC hashing |

**The audit field to query is `request.id`**, even when `type=response`. Do not rely on assuming a response audit entry always contains a top-level `request_id` field.

Example of two trimmed entries with sensitive values replaced by placeholders:

~~~json
{"type":"request","time":"2026-11-25T10:30:00.100Z","request":{"id":"22a8124e-e47f-4fc9-9964-c5623dd66357","operation":"read","path":"kv/data/apps/orders/config","namespace":{"id":"root"}},"auth":{"policies":["orders-reader"]}}
{"type":"response","time":"2026-11-25T10:30:00.113Z","request":{"id":"22a8124e-e47f-4fc9-9964-c5623dd66357","operation":"read","path":"kv/data/apps/orders/config","namespace":{"id":"root"}},"response":{"data":{"data":{"api_key":"hmac-sha256:<redacted>"}}}}
~~~

The values in the example are not real audit logs and **not a complete schema**. Which fields appear in each entry depends on the request type, Vault version, audit device type, HMAC exemptions, and audit filters.

Across different audit devices, Vault uses a separate HMAC key per device; **the same secret value can yield different HMAC strings**. Use `request.id` to pair requests and responses; do not attempt to join across two devices by token hash or data hash without understanding the context.

## 6. Enabling and Protecting Audit Devices

Audit devices are the responsibility of the **Vault operator**, not the Java service's runtime token. In a test environment, an operator can enable one:

~~~bash
# Run only on test/staging Vault using an operator-privileged token.
vault audit enable -path=application-audit file \
  file_path=/var/log/vault/application-audit.log

vault audit list -detailed
~~~

The file path here is an example on the Vault host, which must be provisioned with proper OS permissions, volumes, and log rotation. Never run audit enable commands automatically inside `@PostConstruct` or on every Spring Boot startup.

Vault recommends **at least two audit devices** aligned with operational and centralized storage requirements. Vault must successfully write an audit log entry to at least one device to serve a request; audit sink failures can impact Vault's availability. When a cluster has multiple devices, understand your collection pipeline to avoid gaps; the same request ID may appear duplicated across devices.

Audit log controls:

- Grant read access only to authorized operations and incident-response personnel.
- Store logs on properly permissioned volumes, ship them over TLS to centralized storage, and configure retention per policy.
- Verify the audit sink can create/write files after configuration changes and under disk-full conditions.
- Never enable `log_raw=true` in production just to inspect secret values.
- Restrict HMAC-bypass options such as `audit_non_hmac_request_keys` and `audit_non_hmac_response_keys`; use them only with an explicit security review.
- If using audit filters, know which requests may be **excluded from logs**; never treat filtered absence as proof a request never occurred.

Vault masks most **string values** in audit logs with HMAC-SHA256 by default. Do not assume the entire audit log is completely safe: paths, operations, numbers, booleans, metadata, and HMAC-exempt fields can still carry sensitive information. Never put tokens or plaintext secrets into custom audit fields.

## 7. Retrieving the Vault Request ID in Spring Vault from Responses

Spring Vault provides `VaultResponse` / `VaultResponseSupport`. For read calls returning a standard `VaultResponse`, you can call **`getRequestId()`** to retrieve the `request_id` field from Vault's JSON payload.

Example service reading a KV v2 secret. The code intentionally **logs only metadata**, never `response.getData()` or secret contents:

~~~java
import java.util.Objects;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Service;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrdersVaultReader {

    private static final Logger log =
            LoggerFactory.getLogger(OrdersVaultReader.class);

    private static final String PATH_TEMPLATE =
            "kv/data/apps/orders/{orderId}";

    private final VaultOperations vault;

    public OrdersVaultReader(VaultOperations vault) {
        this.vault = Objects.requireNonNull(vault);
    }

    public VaultResponse readById(String orderId) {
        if (orderId == null || !orderId.matches("[A-Za-z0-9-]{1,64}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        String path = "kv/data/apps/orders/" + orderId;
        long startedAt = System.nanoTime();

        try {
            VaultResponse result = vault.read(path);
            String requestId =
                    result == null ? null : result.getRequestId();

            log.info(
                "vault_call operation=read path_template={} " +
                "vault_request_id={} outcome={} duration_ms={}",
                PATH_TEMPLATE,
                requestId,
                result == null ? "not_found" : "success",
                (System.nanoTime() - startedAt) / 1_000_000
            );
            return result;
        } catch (VaultException exception) {
            log.warn(
                "vault_call operation=read path_template={} " +
                "vault_request_id=unavailable outcome=error " +
                "error_type={} duration_ms={}",
                PATH_TEMPLATE,
                exception.getClass().getSimpleName(),
                (System.nanoTime() - startedAt) / 1_000_000
            );
            throw exception;
        }
    }
}
~~~

What this means:

1. `VaultOperations.read(...)` executes an API GET using the configured Vault client identity/token. The example uses the **actual API path `kv/data/...`** because it calls `read` directly instead of `opsForKeyValue(..., KV_2)`.
2. `result.getRequestId()` retrieves the Vault ID from the response when present. This is the ID for **a single call**; do not substitute the application's correlation ID.
3. `path_template` enables structured operation logging without recording every actual secret key name. For non-sensitive data, specific paths may be logged when security policy allows.
4. When `read` returns `null` (for example, when a secret does not exist depending on version/client) or throws `VaultException`, the code above might not obtain `request_id`. Diagnose errors through the HTTP client/audit logs appropriately.
5. Do not log `exception.getMessage()` or full exceptions by default in the security layer. Messages and stack traces can carry URLs, metadata, or sensitive content depending on client/custom interceptors; apply sanitization rules before logging.
6. `VaultResponse` itself can hold secrets. Never log `result`, `result.getData()`, `toString()`, or raw HTTP payloads.

This snippet illustrates a properly configured `VaultOperations`. Session manager selection, Kubernetes/AppRole auth, timeouts, and TLS live in the application's Spring Vault configuration.

### When Using Specialized APIs

`VaultTemplate.opsForKeyValue(...)`, `opsForTransit()`, and `opsForPki()` return specialized abstractions; methods may return objects other than `VaultResponse` or unwrapped data. Do not assume every return value exposes `getRequestId()`. If you need a request ID for specialized APIs, you can:

- Choose an API returning `VaultResponse` where business logic and safety rules permit.
- Instrument HTTP transport/responses once at the client layer to capture **only verifiable metadata**, with strict response body and error handling controls.
- For failed requests that return no ID, join against audit logs by time/namespace/path and sanitized request metadata; never fabricate an ID.

Never write an interceptor that consumes the response body and discards it: that can starve Spring Vault's deserializer and increase secret-leak risk when buffering/logging raw payloads.

## 8. Safely Adding Application Correlation IDs to MDC

In Spring MVC, you can generate `app_request_id` at the HTTP boundary and store it in SLF4J MDC. Example using an application-generated UUID to avoid putting untrusted client header data into logs:

~~~java
import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class ApplicationCorrelationFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String correlationId = UUID.randomUUID().toString();
        MDC.put("app_request_id", correlationId);
        try {
            response.setHeader("X-Application-Request-ID", correlationId);
            chain.doFilter(request, response);
        } finally {
            MDC.remove("app_request_id");
        }
    }
}
~~~

If a trusted API gateway already issued a correlation ID, the application can accept that ID **after validating its format/length and trust model**, instead of generating another ID. Never pass an arbitrary client-supplied `X-Request-ID` straight into MDC because of log injection risks, excessive length, or spoofing meant to mislead investigations.

The logging pattern configuration should include the corresponding MDC key, for example:

~~~yaml
logging:
  pattern:
    level: "%5p [app_request_id=%X{app_request_id:-}]"
~~~

With JSON structured logging, define distinct fields `app_request_id`, `trace_id`, and `vault_request_id`. This is an application-defined schema, not mandatory Spring Vault standard field names.

If you already use **Micrometer Tracing/OpenTelemetry**, the system can inject `traceId`/`spanId` into MDC or the log encoder; verify the actual configuration. Never generate a random trace ID and label it as a real trace.

**Asynchronous execution note:** MDC is typically thread-bound. `@Async`, schedulers, message listeners, and reactive pipelines can switch execution threads. Ensure proper context propagation and clear MDC in `finally` or an equivalent hook to prevent mixing identifiers across requests. Do not assume a Spring MVC filter covers background token renewals.

## 9. A Queryable Structured Log Format

Example record from `orders-api` (all values are illustrative):

~~~json
{
  "timestamp": "2026-11-25T10:30:00.116Z",
  "level": "INFO",
  "service": "orders-api",
  "environment": "staging",
  "app_request_id": "8fbb9e31-6d3b-4411-82e3-0871454f2464",
  "trace_id": "e6758c9f632fc1177b07a9d04ae0b0ed",
  "event": "vault_call",
  "operation": "read",
  "engine": "kv",
  "path_template": "kv/data/apps/orders/{orderId}",
  "vault_request_id": "22a8124e-e47f-4fc9-9964-c5623dd66357",
  "outcome": "success",
  "duration_ms": 16
}
~~~

Recommended fields to log when **each Vault call completes**:

| Field | Log It? | Explanation |
|---|---|---|
| `event=vault_call` | Yes | Easy log filtering |
| `app_request_id` | Yes, if generated | Links to the business request |
| `trace_id`, `span_id` | Yes, when tracing is active | Links to the distributed trace |
| `vault_request_id` | Yes, when response has an ID | Primary join key to Vault audit |
| `operation`, `engine` | Yes | Groups read/write/encrypt/decrypt/issue/renew |
| `path_template` | Yes, if validated | Classifies API without exposing secret/tenant names |
| `outcome`, `duration_ms` | Yes | Error and performance diagnosis |
| `http_status` | Only when known accurately | Do not guess 403/404 from exception classes |
| `token`, `private_key`, `secret_value` | **No** | Data that must be protected |
| `VaultResponse.toString()` or body | **No** | May contain secrets or authentication material |

For failed calls, keep `vault_request_id` as `null` or omit the field if no real ID was observed. Never substitute a random string as an ID, as that breaks audit joins. `app_request_id` still helps trace application logs and pinpoint when the failure occurred.

## 10. Querying Audit Logs by Vault Request ID

With access to a test environment's audit file, search for every entry sharing the same `request.id`. Example using `jq` on JSON Lines:

~~~bash
AUDIT_FILE=/var/log/vault/application-audit.log
REQUEST_ID=22a8124e-e47f-4fc9-9964-c5623dd66357

jq -c --arg id "$REQUEST_ID" \
  'select(.request.id == $id) |
   {time, type,
    vault_request_id: .request.id,
    operation: .request.operation,
    path: .request.path,
    namespace: .request.namespace,
    error: (.error // null)}' \
  "$AUDIT_FILE"
~~~

Example output:

~~~json
{"time":"2026-11-25T10:30:00.100Z","type":"request","vault_request_id":"22a8124e-e47f-4fc9-9964-c5623dd66357","operation":"read","path":"kv/data/apps/orders/config","namespace":{"id":"root"},"error":null}
{"time":"2026-11-25T10:30:00.113Z","type":"response","vault_request_id":"22a8124e-e47f-4fc9-9964-c5623dd66357","operation":"read","path":"kv/data/apps/orders/config","namespace":{"id":"root"},"error":null}
~~~

**Incident investigation workflow:**

1. Locate the error in application logs by `app_request_id` or `trace_id`.
2. Locate the exact `vault_call` event and extract `vault_request_id` if available.
3. Query audit logs by `request.id`, retrieving both `request` and `response` entries.
4. Inspect `request.operation`, `request.path`, namespace, audit `error`, and permitted auth/policy context.
5. Cross-check application/Vault timestamps, related calls, and metrics.
6. Conclude the root cause from evidence: ACL, path, workload auth, engine, timeout, or another condition.

In centralized log stores such as Elasticsearch, Loki, or Splunk, index `request.id` as a queryable field; if the format does not support dots in field names, normalize the field name consistently at parse time. **Never copy entire audit responses containing secrets into application logs** just for convenient querying.

### When There Are Multiple Audit Devices or Vault Instances

Multiple audit devices can log the same request and response. When counting **unique requests**, deduplicate by `request.id` within the appropriate cluster/time window. When reconstructing request/response pairs, keep both `type=request` and `type=response`; deduplicating solely by ID and dropping `type` discards half the story.

In multi-cluster systems, only use a request ID after confirming which Vault cluster/namespace served the workload. The ID is unique per Vault-generated request, but it does not replace routing information and incident context.

## 11. When the Request ID Is Absent in the Application

Not every request produces a response body that Spring Vault converts into a `VaultResponse`. Common situations:

| Situation | Why Does Java Lack a Vault ID? | How to Handle |
|---|---|---|
| TLS handshake or DNS failure | Request never reached Vault | Check network/TLS on client, proxy, and Vault operational logs |
| HTTP timeout | Vault may or may not have received the request | Use timestamps, path, namespace, audit, and reverse proxy logs; do not conclude from timeout alone |
| HTTP 403 | Error handler may throw an exception before code gets a response | Capture status safely; search audit logs by time/identity/path |
| HTTP 404 / missing secret | Client may return `null` or throw depending on API | Distinguish missing secret from wrong mount/KV version |
| High-level Transit/PKI APIs | Return object may not expose request ID | Instrument transport safely or use metadata-returning APIs when truly needed |
| Background token renewal | Not tied to an application request/thread | Log dedicated lifecycle events, timestamps, and IDs if returned by the API |
| Client via Vault Agent / proxy | Intermediate network or auth hop exists | Check how the agent/proxy handles requests, responses, and actual identity |

When an ID is missing, you can only **narrow down candidates** using operation, path, namespace, timestamp, actor, and proxy route. If multiple similar requests occurred concurrently, that match is **not an exact join**. Explicitly note the confidence level instead of guessing a `request.id`.

If you need request IDs even on errors, consider HTTP client-layer instrumentation aligned with your Spring Vault version and Vault contract: interceptors/error handlers must handle data safely, preserve the response body for decoders, and distinguish transport errors from HTTP responses. Test in a staging environment before deploying.

## 12. Relating to SPRING_VAULT Operation Types

A business request can trigger different Vault operations. Each type has distinct signals to inspect:

| Operation | Illustrative API Path | Investigation Signals |
|---|---|---|
| KV v2 get | `kv/data/apps/orders/config` | Wrong `data`/`metadata`, missing `read`, secret does not exist |
| KV v2 list | `kv/metadata/apps/orders` | Missing `list`, list path differs from GET |
| Transit encrypt | `transit/encrypt/orders-key` | Missing `update`, invalid input/context, key version policy error |
| Transit decrypt | `transit/decrypt/orders-key` | Missing `update`, mismatched ciphertext/key/context |
| PKI issue | `pki/issue/orders-server` | Token lacks `update` or PKI role rejects CN/SAN/TTL |
| Database dynamic creds | `database/creds/orders-readonly` | Vault ACL, DB plugin, SQL creation, credential lease |
| Token lookup/renew | `auth/token/lookup-self`, `auth/token/renew-self` | Token TTL, permissions, session manager state |
| Lease renew/revoke | `sys/leases/renew`, `sys/leases/revoke` | Lease ID, TTL, backend cleanup; protect lease identifying data |

Path examples assume mounts match the names shown here. If an engine is mounted under a different name, request paths and audit paths change to match the actual configuration.

**Special context for renewals:** `SessionManager` can re-login/renew tokens; `SecretLeaseContainer` can renew or rotate secrets outside HTTP request threads. To track these, log `vault_token_renewal`, `vault_secret_renewal`, and `vault_secret_rotation` events with outcome and duration if available, but **never log tokens, secret IDs, passwords, or private keys**.

A failure that breaks a connection pool may appear **minutes after** a lease renewal error; analyze the timeline of events rather than only looking for Vault audit requests at the exact moment JDBC fails.

## 13. Correlating with Metrics and Distributed Tracing

Logs answer "which specific request?", metrics answer "is the issue widespread?", and tracing shows "where is the latency?".

### Metrics to Measure

| Application-Defined Metric | Type | Safe Labels |
|---|---|---|
| `vault_client_requests_total` | Counter | `engine`, `operation`, `outcome` |
| `vault_client_request_duration_seconds` | Timer/histogram | `engine`, `operation`, `outcome` |
| `vault_client_errors_total` | Counter | normalized `error_class`, `engine` |
| `vault_token_renew_failures_total` | Counter | `auth_method` or non-sensitive environment |
| `vault_secret_lease_renew_failures_total` | Counter | categorized `secret_type` |
| `vault_db_credentials_rotations_total` | Counter | fixed `role_category` instead of generated usernames |

**Do not put `vault_request_id`, `app_request_id`, `trace_id`, raw secret paths, high-cardinality tenant IDs, or lease IDs into metric labels.** They have high cardinality, bloat the metric store, and can leak metadata. Keep request IDs in logs/traces with appropriate retention and access controls.

When measuring latency from Java with `System.nanoTime()`, the result is total client-side time (including pooling, networking, and retries if the method performs them). Do not assume it equals the difference between the two server-side Vault audit timestamps. That difference helps isolate network and client overhead, but requires synchronized clocks and understanding how measurements are taken before interpreting.

### Traces and Spans

When Spring Boot uses Micrometer Tracing/OpenTelemetry, you can create a span for a Vault call if properly instrumented. Attach sanitized attributes such as:

~~~text
span.name = "vault.kv.read"
vault.engine = "kv"
vault.operation = "read"
vault.path_template = "kv/data/apps/orders/{id}"
vault.request_id = "22a8124e-e47f-4fc9-9964-c5623dd66357"  # if available
~~~

Never add secrets, paths containing sensitive tenants, or tokens as span attributes. One application trace ID can correlate with multiple Vault request IDs; therefore each Vault span should record its own ID when known for accurate audit correlation.

## 14. Integration Testing Correlation Mechanisms

Mocking `VaultOperations` can test logging code, but **does not prove** Vault audit recorded the matching ID. Use a test Vault instance with an audit device and a test Spring Boot application with a scoped workload token.

### Test Matrix

| Case | Operation | Expected Evidence |
|---|---|---|
| C01 | GET an existing KV v2 secret | `VaultResponse.getRequestId()` is non-empty and an audit entry pair shares that `request.id` |
| C02 | Two independent GETs on the same path | Two distinct Vault request IDs, even under the same application correlation ID |
| C03 | HTTP request making two Vault operations | Two `vault_request_id` values tied to the same `app_request_id`/`trace_id` |
| C04 | Token lacks read permission on secret | Java logs safe error outcome; audit shows request and rejection reason if Vault received it |
| C05 | Wrong path or nonexistent secret | Distinguishes 404/missing secret from ACL errors via appropriate result sources |
| C06 | Vault connection down / DNS failure | App log has transport error and correlation ID; audit entry is not required |
| C07 | Background token/lease renewal | Dedicated lifecycle logs emitted, not misattributed to an active app request |
| C08 | Audit files collected from two devices | Retains both request/response, deduplicates events by proper logic |
| C09 | Reading a secret with sensitive values | Log scan confirms no tokens, passwords, plaintext, or private keys appear |
| C10 | Asynchronous request / thread reuse | MDC propagated/cleared properly, no mixing of correlation IDs |

### JUnit 5 Example Reading the Vault Response ID

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@SpringBootTest
class VaultRequestIdIntegrationTest {

    @Autowired
    private VaultOperations vault;

    @Test
    void vaultProvidesRequestIdsForTwoIndependentReads() {
        // Fixture: KV v2 mount "kv", this key already exists before the test.
        String path = "kv/data/apps/orders/it-config";

        VaultResponse first = vault.read(path);
        VaultResponse second = vault.read(path);

        assertNotNull(first);
        assertNotNull(second);
        assertNotNull(first.getRequestId());
        assertNotNull(second.getRequestId());
        assertNotEquals(first.getRequestId(), second.getRequestId());

        // Next step in the integration harness:
        // query the test audit sink for both received IDs and verify
        // each ID has both request/response; never read/log secret data.
    }
}
~~~

Prerequisites to run:

1. `@SpringBootTest` must connect to a **real Vault or compatible test Vault**, with Vault authentication and policies properly provisioned.
2. The key must exist before the test runs; calling `read` on a nonexistent key fails to isolate missing request IDs from not-found errors.
3. The test audit sink must be configured by an operator and allow the harness to read sanitized entries; the test workload itself **must not require audit device management permissions**.
4. Finding the matching audit entry pair must account for log shipping latency to centralized storage; use bounded retries rather than assuming logs appear instantaneously.
5. Never assert IDs against hardcoded UUID values. Only verify real IDs are unique across requests and can be looked up in audit logs.
6. For 403 and network-failure scenarios, test them separately; do not expect a `VaultResponse` object after an exception is thrown.

### Checking Against Secret Leakage

Create a test-fixture-only canary value, write it to KV, and execute a valid read request. Then scan **application logs**, **trace attributes**, and **metric labels** to confirm the canary never appears. Never use a production password or real token as the canary. In Vault audit logs, expect HMAC/masked metadata; verify no plaintext appears due to `log_raw` or HMAC exemptions.

## 15. Investigation Runbook: Java App Encounters 403 or Timeout

Scenario: `orders-api` fails while reading configuration after a deployment.

**Step 1 — Identify the business call.** Find the failed request using `app_request_id` or trace; note the timestamp, service instance, and running release/version.

**Step 2 — Identify the Vault call.** Locate the `vault_call` log with operation `read`, `engine=kv`, `path_template`, and `vault_request_id` if received. Check client-side duration and error category; do not expect raw exceptions or bodies in logs.

**Step 3 — Match Vault audit logs.** If an ID is available, find audit entries with matching `request.id`. Cross-check operation, path, namespace, auth/policy context, and `error`.

**Step 4 — Classify the failure.**

| Evidence | Top Hypothesis | Action |
|---|---|---|
| Audit shows `permission denied` on `kv/data/...` | Token lacks `read`, wrong policy path, or wrong token/namespace | Check auth role, token capabilities, and KV version |
| Audit path is `kv/apps/...` on a KV v2 engine | Client is using a KV v1 path | Fix code/config to use the `data` API |
| Audit shows a secrets engine/plugin error | Transient backend failure or engine misconfiguration | Check Vault operational logs and backend health |
| No ID in app; Vault audit has a matching request nearby | Response lost or exception thrown before decoding | Analyze by timestamp/path/identity and document confidence level |
| No audit event, TLS handshake error before HTTP | Request likely never reached Vault | Check CA trust, network, proxy, DNS, and timeouts |
| High client duration but tiny audit gap | Bottleneck likely in client, network, or retries | Check connection pool, TCP, TLS, DNS, and instrumentation |
| Large gap between Vault request and response audit timestamps | Bottleneck likely on Vault or backend | Check telemetry, storage, plugins, and server logs |

**Step 5 — Remediate at the right layer.** Fix workload ACLs or API paths when proven, address Vault health/DB plugins for backend errors, and fix client timeouts/TLS when requests never reach Vault. Never grant `sys/*` privileges or use a root token just to make failing requests pass.

**Step 6 — Verify after fix.** Re-run positive and negative tests with the workload token, verify new request IDs correlate properly, and ensure no secrets were written to logs.

## 16. Common Pitfalls in Correlation

| Symptom | Mistake | Fix |
|---|---|---|
| No audit entry found when searching by `trace_id` | Trace ID is app-generated; Vault audit does not store it by default | Find `vault_request_id` and join on `request.id` |
| 2 audit entries for 1 request | Vault logs both `type=request` and `type=response` | This pair is expected; keep both for investigation |
| 4 entries for 1 request | Two audit devices log the same request/response | Deduplicate by device/source, request ID, and type when counting |
| App log contains secret values | Logging raw `VaultResponse` or HTTP body | Strip payloads from logs, use metadata allowlists, and scrub log history per policy |
| Audit token hashes differ between two devices | Per-device HMAC key/salt | Join by `request.id`, not by token HMAC |
| Missing `vault_request_id` on HTTP 403 | Error handler throws before capturing response | Instrument failure metadata safely; correlate audit by timestamp if needed |
| `app_request_id` collides across requests | MDC not cleared or untrusted client header accepted | Clear in `finally` and validate ID format/source |
| App logs and audit timestamps skew | Clock skew, timezone mismatch, or ingestion delay | Standardize on UTC/NTP and distinguish event time from ingest time |
| Dashboard suffers extreme cardinality | Adding request IDs as metric tags | Keep IDs in logs/traces; use low-cardinality labels on metrics |
| Lease revocation fails silently in business traces | Renewal/revocation runs in the background | Emit dedicated events for the lease-management component |
| Too many Vault request IDs for one request | Client retries, auth refreshes, or repeated secret reads | Log operation, span, and timing per call; inspect actual retry behavior |

## 17. Implementation Checklist and Self-Check Questions

Before shipping logging/correlation to production:

- [ ] Every Vault call logs a metadata event with `operation`, `engine`, outcome, and duration.
- [ ] `app_request_id` and `trace_id` are generated/propagated properly with length and trust validation.
- [ ] When responses include `request_id`, Spring Vault extracts and logs `vault_request_id` without fabricating values.
- [ ] A documented query/schema maps `vault_request_id` in app logs to `request.id` in audit logs.
- [ ] Audit devices are enabled by operators, verified to write, monitored for errors, and governed by retention.
- [ ] HMAC settings, non-HMAC exceptions, filters, and audit read permissions have been reviewed.
- [ ] No tokens, passwords, KV values, PKI private keys, Transit plaintext, or full responses are logged.
- [ ] Metrics use low-cardinality labels; IDs live only in appropriate logs/traces.
- [ ] Tests cover success, ACL denial, transport failure, multiple Vault calls, and background renewals.
- [ ] Log cleanup/MDC propagation is verified for async/reactive execution.

Review questions:

1. A user HTTP request calls Vault three times. How many `vault_request_id`s and how many `app_request_id`s are expected in the standard model?
2. Which audit field pairs `request` and `response` entries together? Should you look for `response.request_id`?
3. Why does `VaultResponse.getRequestId()` work on a successful GET, while an HTTP 403 might leave no ID in Java logs?
4. When audit logs contain a token's HMAC, can you use that hash to join directly across two different audit devices?
5. Why should `vault_request_id` never be added as a Prometheus metric label?
6. If there is no audit entry and Java reports a TLS handshake failure, can you conclude Vault's ACL rejected the request?

## 18. Summary

**Correlating application logs with Vault audit logs** relies on keeping identifiers in their proper roles: `app_request_id` groups business events, `trace_id` links distributed spans, and **`vault_request_id`** pinpoints a single Vault call. In Vault audit logs, the `request`/`response` pair shares **`request.id`**. Where appropriate APIs are used, Spring Vault exposes `VaultResponse.getRequestId()` so the application can log this value.

Traceability is most useful when combining **sanitized metadata logs**, **protected audit devices**, **metrics free of high-cardinality labels**, and **integration tests** covering both successful and failed calls. Always distinguish a request Vault received whose response was lost from a request that failed before reaching Vault; a missing ID does not automatically prove no audit entry exists.

When practicing KV, token/lease management, Transit, PKI, and dynamic database credentials in **SPRING_VAULT**, this approach helps isolate failures to the right component, measure latency, understand effective ACLs, and support investigations without broadening permissions or leaking secrets.

### References

- [HashiCorp Vault — Audit Log Entry Schema](https://developer.hashicorp.com/vault/docs/audit/schema)
- [HashiCorp Vault — Audit Devices](https://developer.hashicorp.com/vault/docs/audit)
- [HashiCorp Vault — Audit Logging Best Practices](https://developer.hashicorp.com/vault/docs/audit/best-practices)
- [HashiCorp Vault — Troubleshoot Vault](https://developer.hashicorp.com/vault/tutorials/monitoring/troubleshooting-vault)
- [Spring Vault — VaultResponse API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html)
- [Spring Vault — VaultResponseSupport API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponseSupport.html)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
