# Data in Debug Logs or Diagnostic Tools

## Learning Objectives

After this lesson, learners can:

- Identify sensitive data that may appear in debug logs and diagnostic artifacts.
- Distinguish application logs, OpenTelemetry internal logs, exported telemetry, and data produced by diagnostic tools.
- Assess risks from Spring Boot Actuator, Java agent debug mode, Collector debug exporter, zpages, pprof, JMX, heap dumps, thread dumps, and JFR.
- Design debug enablement with controlled scope, expiration, and storage locations.
- Apply data minimization, allowlists, and redaction before writing or exporting.
- Protect trace context, baggage, HTTP headers, URLs, exceptions, and business data.
- Restrict access permissions, retention periods, and sharing of diagnostic artifacts.
- Build an incident evidence-collection workflow without leaking secrets.

## 1. Why Does Diagnostic Data Need Protection?

When integrating OpenTelemetry into Java/Spring Boot applications, operations teams often enable verbose logging, open Actuator endpoints, or capture thread dumps or heap dumps to find root causes. These tools provide valuable evidence, but they can also capture data far beyond what is needed for a single diagnosis.

For example, a request may carry:

- `Authorization` headers, cookies, or API keys.
- Query parameters containing tokens, emails, or identifiers.
- Request/response bodies with customer or payment info.
- SQL statements and bind parameters.
- Exception messages containing input values.
- Trace attributes, baggage, and log fields added by the application.

These values can surface in application logs, library debug output, trace/span attributes, Collector debug exporter, heap dumps, or support bundles sent to vendors.

A heap dump file can contain the contents of JVM memory at capture time, including objects holding tokens, sessions, request bodies, or cache data. Thread dumps typically hold less data than heap dumps, yet still disclose class names, methods, paths, task states, and sometimes sensitive details placed into thread names or stacks.

Therefore, debug output and diagnostic artifacts must be treated as operational data that may contain secrets or personal data. Enable, collect, store, and share them strictly within necessary boundaries.

## 2. Distinguish Sources of Diagnostic Data

Not every log line or diagnostic tool carries the same content and risk.

| Source | Common Contents | Risks to Watch For |
|---|---|---|
| Application logs | Business messages, exceptions, request context | PII, tokens, transaction contents |
| Framework/library debug logs | Processing details, retries, protocols, config | Headers, internal endpoints, payloads, or auth info |
| OpenTelemetry Java agent diagnostics | Agent startup, instrumentation, exporter setup | Config, classpath, endpoints, and detailed diagnostic data |
| OpenTelemetry SDK internal logs | Exporter, reader, processor, and SDK errors | Operational metadata; may include configuration details |
| Collector internal logs | Receiver, processor, exporter, and pipeline errors | Endpoints, tenants, auth errors, or operational info |
| Collector debug exporter | Telemetry payloads passing through the exporter | Span attributes, log bodies, metric labels, and resources |
| Spring Boot Actuator | Environment, configuration, loggers, heap/thread dumps | Secrets, internal config, in-memory data |
| JMX, JFR, and profilers | Runtime state, classes/methods, events, and allocations | Application data, task names, and internal details |
| Heap/core dumps | Memory or process snapshots | May contain plaintext secrets and user data |
| Thread dumps | Stacks, locks, thread names, and execution states | Discloses internal architecture and metadata attached to threads/tasks |
| Support bundles | Packaged logs, configs, dumps, and metadata | Combines multiple sensitive data types into a single file |

During investigations, identify precisely which sources are enabled and what data is written. Never assume debug logs contain only technical info or that diagnostic bundles are automatically sanitized.

## 3. Fields Commonly Exposed

### 3.1. HTTP Headers and Cookies

Headers must be considered sensitive unless explicitly assessed:

- `Authorization`
- `Cookie` and `Set-Cookie`
- `Proxy-Authorization`
- `X-API-Key`
- Headers containing session tokens or system-specific credentials
- Custom headers containing email, tenant ID, or user details

Do not log the entire header map to diagnose HTTP errors. If protocol inspection is required, record only an allowlist of non-sensitive headers such as content type or an approved version header.

With OpenTelemetry instrumentation, do not enable capturing all request/response headers without a filtering policy. Capturing headers in the Java agent or library instrumentation can place header values into span attributes, which are then exported via OTLP.

### 3.2. URLs and Query Parameters

URLs can contain tokens, emails, transaction IDs, or identifying data:

~~~text
/reset-password?token=eyJ...&email=user@example.com
/orders/847291?customer=alice
~~~

Prefer recording route templates such as `/orders/{orderId}` instead of full URLs. If query parameter diagnosis is needed, retain only approved parameter names and omit sensitive values.

Never put raw URLs into exception or log messages when requests might carry credentials in the query string.

### 3.3. Request/Response Bodies

Bodies can contain payment data, personal info, profiles, addresses, login credentials, or business payloads. Logging entire bodies to find bugs generally introduces greater risk than diagnostic value.

Prefer:

- Recording payload size, content type, and processing outcome.
- Recording standardized error codes or reason codes.
- Using synthetic test data in staging environments.
- If sampling production payloads is mandatory, restricting fields, viewers, and retention duration.

Never use logged bodies as a request backup or long-term transaction record.

### 3.4. SQL and Database Data

SQL debug logs may record statements together with bind parameters. Parameters can contain emails, account numbers, tokens, or user content. When diagnosing queries, prefer query templates, execution duration, affected row counts, and normalized query identifiers.

Do not enable global bind-parameter logging in production without determining what data may appear and ensuring the log destination has matching access controls.

### 3.5. Exceptions and Stack Traces

Stack traces help locate failures, yet exception messages can contain input data. For example, parse errors or service call errors sometimes embed raw URLs, payloads, or response bodies in the message.

At the API layer, return safe error codes and correlation IDs; never return stack traces or internal exception details to clients. In internal logs, use exception types, error codes, and filtered information. Store full stack traces only in access-restricted sinks when genuinely necessary.

### 3.6. Trace Attributes, Baggage, and Resource

Span attributes may be created automatically by the agent or added by application code. Resource attributes describe the service, host, container, and environment. Baggage propagates across services and can carry upstream-supplied values.

Never put passwords, tokens, emails, phone numbers, session IDs, or transaction data into:

- Span names or span attributes.
- Resource attributes.
- Baggage.
- Metric dimensions.
- Log fields automatically correlated with traces.

Trace IDs and span IDs are generally not credentials, yet they can still correlate actions of a user or transaction. Protect trace and log query access under the same least-privilege principles.

## 4. Application Debug Logs in Spring Boot

Spring Boot uses a logging facade and implementations such as Logback or Log4j2. Raising the root log level can rapidly inflate recorded data volume, including from third-party libraries.

For example, scope `DEBUG` strictly to the package under investigation:

~~~yaml
logging:
  level:
    root: INFO
    com.example.checkout: DEBUG
    org.springframework: INFO
~~~

Do not enable `DEBUG` across the whole application for long periods. A narrow package reduces volume, lowers the chance of library data exposure, and makes logs easier to read.

### 4.1. Structured Logging and Allowlists

Prefer logging fields with a clear purpose:

~~~java
logger.info(
    "Checkout completed: result={}, paymentMethod={}, durationMs={}",
    "success",
    paymentMethod,
    durationMs
);
~~~

This example records outcome, normalized payment method, and duration. Never pass entire request objects, customer objects, or payment objects to the logger because `toString()` may print more fields than expected.

Avoid logging:

~~~java
logger.debug("Request headers: {}", request.getHeaders());
logger.debug("Request body: {}", requestBody);
logger.error("Payment failed for request: {}", request);
~~~

These statements can send `Authorization` headers, cookies, bodies, or payment data into log sinks.

### 4.2. Parameterized Logging Is Not Redaction

Parameterized logging avoids building strings when the log level is disabled and reduces concatenation cost. It does not mask sensitive data.

~~~java
logger.debug("Customer lookup failed: customerId={}", customerId);
~~~

This snippet still logs `customerId` verbatim. Before logging, decide whether the field is permitted, whether it requires transformation, and whether log viewers are authorized to see it.

Masking or hashing only makes sense when designed for the goal. Unkeyed hashes can be reversed over small value spaces; HMAC using a secret key creates stable pseudonyms, yet still requires protection as linkable data.

## 5. Enable Debugging with Scope and Expiration

When enabling debugging in production, restrict:

- Specific packages or components.
- A single instance or small subset.
- A defined time window.
- One signal type or investigation question.
- An access-controlled log sink.

Recommended workflow:

1. Document the issue under investigation and the minimum evidence required.
2. Select the package/logger or component whose log level will increase.
3. Verify log patterns and redaction before enabling.
4. Enable on one instance or a limited slice of traffic.
5. Monitor volume, latency, disk usage, and sensitive data.
6. Disable debug immediately once evidence is sufficient or the timer expires.
7. Confirm loggers reverted to their baseline levels.
8. Delete or shorten retention of temporary diagnostic files per policy.

Never leave debugging enabled indefinitely just because you are unsure if an error will recur. If long-term observability is needed, design structured metrics, trace attributes, or log fields with an explicit allowlist.

## 6. OpenTelemetry Java Agent and SDK Diagnostics

The Java agent has its own debug mechanism to diagnose startup, instrumentation, and agent configuration. Depending on version, it can be enabled via system property:

~~~bash
-Dotel.javaagent.debug=true
~~~

Debug mode can produce large log volumes and disclose class loading, instrumentation, exporters, or runtime environment details. Enable only briefly, route output to access-restricted storage, and inspect before sharing externally.

Distinguish:

- Spring Boot application log levels control application/framework loggers.
- Java agent debug controls agent diagnostic messages.
- OpenTelemetry SDK internal loggers reflect SDK activity such as exporters or metric readers.
- Application-exported telemetry consists of traces, metrics, and logs flowing through the Collector.

Raising the application log level does not necessarily turn on agent debug. Conversely, enabling agent debug does not automatically write every span attribute into log files. Each source has separate configuration and output targets.

Never send raw JVM stdout/stderr to third parties without inspecting contents. Startup logs can contain JVM arguments, classpath, endpoints, secret reference names, or deployment configuration.

## 7. Spring Boot Actuator as a Diagnostic Surface

Actuator provides endpoints to inspect state and manage applications. Several endpoints are very helpful, yet can disclose runtime configuration or data.

| Endpoint | Purpose | Risk |
|---|---|---|
| `/actuator/health` | Health status | May disclose dependency details if `show-details` is enabled |
| `/actuator/info` | App/build metadata | Leaks version, commit, or internal metadata |
| `/actuator/loggers` | View and change log levels | Can enable `DEBUG` or alter logging behavior |
| `/actuator/env` | Environment and property sources | Leaks variable names, endpoints, or config values if shown |
| `/actuator/configprops` | Configuration properties | Can disclose configuration structure and values |
| `/actuator/heapdump` | Download heap dump | Can contain secrets and in-memory data |
| `/actuator/threaddump` | Thread dump | Leaks stacks, class names, thread names, and runtime state |
| `/actuator/mappings` | Registered routes | Leaks API structure and internal endpoints |
| `/actuator/httpexchanges` | HTTP exchange info if configured | Can contain URLs, headers, or request metadata |
| `/actuator/conditions` | Auto-configuration conditions | Leaks framework structure and app config |

Expose only endpoints that are genuinely necessary. Never expose all endpoints merely for debugging convenience.

### 7.1. Configuring Exposure by Allowlist

Example configuration exposing only `health`, `info`, and `loggers`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,loggers
  server:
    port: 8081
~~~

A separate management port separates admin traffic from application traffic, but does not provide security by itself. Restrict network paths via NetworkPolicy/firewalls and enforce authentication/authorization using Spring Security or equivalent controls.

The `loggers` endpoint allows changing log levels at runtime. Grant this permission only to authorized operational roles and audit all changes.

### 7.2. Hiding Environment and Configuration Values

In Spring Boot versions supporting `show-values`, keep values hidden:

~~~yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
~~~

Property names and sanitization behavior depend on the Spring Boot version. For older versions, verify matching sanitization options and endpoint security settings. Do not assume all secrets are automatically masked just because a key contains `password` or `token`.

Even when values are masked, endpoints can still reveal property names, configuration sources, secret names, or system architecture. Treat Actuator access as access to sensitive operational information.

## 8. Heap Dumps, Core Dumps, and Thread Dumps

### 8.1. Heap Dumps

A heap dump captures the JVM heap object graph. It is invaluable when investigating memory leaks, retained objects, or abnormal object growth.

Heap dumps can contain:

- Strings and byte arrays holding request/response bodies.
- Access tokens, refresh tokens, or credentials.
- Sessions and cache entries.
- User or transaction data.
- Runtime configuration and secret-bearing objects.

Store heap dumps in isolated, encrypted storage with restricted readers and short retention. Never attach heap dumps directly to public tickets or unprotected support emails.

### 8.2. Core Dumps

Core dumps can contain OS-level snapshots of process memory. Depending on the runtime and how they are captured, they can contain sensitive data similar to heap dumps alongside additional process state.

Control core dumps like copies of production data. Restrict read permissions on hosts, volumes, and crash-artifact collectors. Do not enable automatic core-dump uploads to external services without evaluating the data flow.

### 8.3. Thread Dumps

Thread dumps are commonly used to diagnose deadlocks, thread starvation, lock contention, or stalled tasks. They are far less likely than heap dumps to contain the full heap, yet can still reveal:

- Internal class, package, and method names.
- URLs or queue names if embedded in thread names.
- Stacks of security, database, and messaging libraries.
- Thread contexts or metadata placed into task names.

Thread dumps often suffice for many performance investigations without collecting heap dumps. Even so, restrict storage locations and viewer permissions.

## 9. Java Flight Recorder and Profilers

Java Flight Recorder (JFR) collects runtime events to analyze CPU, allocations, locks, GC, and JVM behavior. JFR recordings can contain class/method names, thread names, stack traces, event payloads, and application metadata depending on event settings.

When using JFR:

- Choose profiles/settings tailored to the investigation question.
- Never enable custom events containing request bodies or secrets.
- Limit recording duration and file size.
- Store files in protected locations.
- Delete recordings after the defined retention period.
- Inspect files before sharing with other teams or vendors.

Profilers or allocation trackers can increase overhead and generate artifacts holding runtime details. Evaluate cost and risk in staging before enabling continuously in production.

## 10. JMX and Management Endpoints

JMX can expose MBeans to view JVM metrics, threads, memory pools, and library status. If remote JMX is unprotected, unauthorized actors can view internal details or invoke management operations depending on exposed MBeans.

Safe practices:

- Never expose remote JMX directly to the Internet.
- Enable authentication and TLS per environment configuration.
- Restrict network access to management hosts/ports.
- Use least-privilege accounts.
- Never expose custom MBeans that return secrets or user data.
- Audit administrative operations where supported by the platform.

A diagnostic endpoint should be reachable only from a management network or controlled access channel. Changing port numbers is not a security measure.

## 11. Collector Debug Exporter Can Print All Telemetry

The OpenTelemetry Collector has a `debug` exporter to print telemetry to Collector logs. It is helpful when verifying what data receivers and processors produce.

Example:

~~~yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend, debug]
~~~

With `detailed` verbosity, output can include span names, resource attributes, span attributes, events, and status. For metrics/logs, output can include metric attributes, datapoint values, or log bodies.

When enabling the `debug` exporter:

- Use only in staging or on a controlled production instance when truly necessary.
- Limit verbosity and retain only output needed for the investigation.
- Route stdout/stderr to a separate sink with restricted access.
- Verify redaction runs before the `debug` exporter receives data.
- Limit duration and volume.
- Remove the exporter from pipelines once diagnosis finishes.

`debug` is an exporter inside a pipeline. If the pipeline runs redaction processors before the exporter, the `debug` exporter sees data after those processors. However, if redaction is incomplete or sensitive data resides in another field, debug output can still leak data.

### 11.1. Distinguish the Debug Exporter from Collector Internal Debug Logs

The `debug` exporter prints the telemetry payloads it receives. Collector internal debug logs reflect internal Collector activity such as component startup, retries, configuration errors, or exporter connections.

These two sources are not the same:

- Setting the Collector log level to `DEBUG` does not automatically print every span.
- Adding the `debug` exporter can print detailed telemetry payloads.
- Enabling both increases log volume and the surface area of recorded data.

When diagnosing exporter errors, prioritize internal metrics/logs first. Add the `debug` exporter only when inspecting concrete payloads is necessary and data controls are verified.

## 12. Collector `zpages` and `pprof`

The Collector includes extensions for runtime diagnostics:

- `zpages` provides internal pages showing Collector and pipeline activity.
- `pprof` provides profiling endpoints to analyze CPU, heap, and runtime behavior.

Example configuration restricted to loopback:

~~~yaml
extensions:
  zpages:
    endpoint: 127.0.0.1:55679
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [zpages, pprof]
~~~

Ports and schemas can vary by Collector distribution/version. Check documentation for the components in use.

Never expose these endpoints via public Services. `zpages` can reveal pipeline state and diagnostic details; `pprof` can generate profiles containing function names, stacks, and memory allocation details. Permit access only from management machines or controlled tunnels, and disable extensions when not needed.

## 13. Protecting Data Before Writing Logs

The strongest protection is never generating logs containing sensitive data in the first place. Redaction at the Collector provides an additional layer of defense, yet data already written to stdout, files, or debug sinks before reaching the Collector cannot be recalled by the Collector.

Apply in order:

1. Define the diagnostic goal and minimum required fields.
2. Select an allowlist of fields permitted to be logged.
3. Never log secrets, credentials, or full payloads.
4. Normalize dynamic values into categories or error codes.
5. Mask or pseudonymize identifiers when correlation is truly required.
6. Check object `toString()` methods and exception messages.
7. Test with synthetic data containing canary secrets to confirm nothing is logged.

Safer logging example:

~~~java
logger.warn(
    "Payment authorization rejected: provider={}, reasonCode={}, traceId={}",
    providerName,
    reasonCode,
    traceId
);
~~~

This example uses normalized provider and reason codes. `traceId` should be logged only if log policy permits correlation IDs; never log access tokens or full payment provider responses.

## 14. Redaction and Filtering at the Collector

The Collector can add a control layer for telemetry before export. Example `attributes` processor deleting several span/log attributes:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: session.token
        action: delete
~~~

Pipeline:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [otlp/backend]
~~~

This is a skeleton example. Verify the right processors and supported signals, and configure fields that actually appear in your data.

The `attributes` processor does not automatically strip secrets everywhere. Data can live in:

- Resource attributes.
- Span attributes or span events.
- Log record attributes.
- Log bodies.
- Exception messages or stack traces.
- Baggage converted into attributes.
- Metric datapoint attributes.

For complex fields or data inside bodies, use appropriate `transform`/`redaction` processors or strip directly at the source. The `filter` processor drops whole records on condition; it is not a tool to erase a single field.

If the `debug` exporter is added to a pipeline after redaction, it can still print remaining fields. If the application writes its own debug logs before sending OTLP, the Collector has no control over those logs.

## 15. Prevent Baggage from Becoming a Secret-Transmission Channel

Baggage is designed to pass key/value context between services. If upstream puts sensitive information into baggage, values can propagate across multiple hops and be copied into spans or logs by instrumentation depending on configuration.

Never use baggage for:

- Access tokens or session secrets.
- Emails, phone numbers, or direct identifying data.
- Payment data.
- Request bodies or authentication details.
- Values meant to be readable by only one service.

Propagate only necessary metadata with bounded value sets that have been approved. When sending requests across a trust boundary, consider stripping or restricting baggage before propagation.

## 16. Protecting Log Sinks and Diagnostic Artifacts

Even when content has been minimized, log stores and dump destinations still need protection.

| Control | Purpose |
|---|---|
| RBAC/least privilege | Only personnel needing diagnosis can view data |
| TLS in transit | Protects logs and artifacts while transferred across systems |
| Encryption at rest | Reduces risk if storage or backups are accessed without authorization |
| Network segmentation | Separates management endpoints from public traffic |
| Access auditing | Tracks who viewed, downloaded, or shared artifacts |
| Limited retention | Reduces how long sensitive data persists |
| Secure deletion | Cleans up temporary copies and dumps once their purpose ends |
| Redacted support bundles | Shares only portions needed by recipients |

Never assume an internal log sink is automatically safe. Read permissions on logs are often broader than database or business system access, making logs a new potential data leak path.

## 17. Sharing Support Bundles Safely

Support bundles are often created when sending evidence to platform teams or vendors. A bundle may include application logs, Collector logs, configuration, environment metadata, heap/thread dumps, JFR, and profiles.

Before sharing:

1. List files and what generated each file.
2. Identify data that may contain credentials, PII, or internal info.
3. Remove unnecessary files.
4. Redact endpoints, tokens, headers, bodies, and identifiers per policy.
5. Re-inspect contents after redaction.
6. Use an approved sharing channel with recipient-scoped permissions.
7. Set download expiration and delete shared copies upon completion.
8. Record the purpose, recipient, and sharing timestamp.

Never upload heap dumps or core dumps to public tickets. If a vendor requires full artifacts, use an approved secure support channel and verify data processing terms.

## 18. Staging Environments and Synthetic Data

Many instrumentation issues can be reproduced with synthetic data without copying production data.

A safe staging environment should:

- Use simulated accounts and tokens.
- Use synthetic emails, phone numbers, and identifiers.
- Replace payment data with fixtures.
- Preserve production-like payload structures without real data.
- Enable the `debug` exporter and `zpages` only during testing.
- Verify log and telemetry output before applying similar configurations to production.

If reproducing a production bug is necessary, create a minimal copy with sensitive data removed or transformed. Never copy full heaps, request bodies, or log files into staging without clear purpose and authorization.

## 19. Safe Incident Investigation Workflow

A workflow applicable to Spring Boot applications and the Collector:

1. Describe symptoms, timeframe, and affected service scope.
2. Check existing metrics, traces, and logs before enabling debug.
3. Pick one hypothesis and determine the minimum evidence needed.
4. Prefer raising the log level for one specific package or instance.
5. Verify loggers do not write sensitive headers, bodies, tokens, or exception messages.
6. If Actuator is needed, expose only required endpoints over management networks to authorized accounts.
7. If the Collector `debug` exporter is needed, add it briefly and verify payloads after redaction.
8. If heap/thread dumps or JFR are needed, save to storage with restricted permissions and retention.
9. Collect evidence and record which debug settings were changed.
10. Disable debugging, close temporary endpoints, and restore original configuration.
11. Delete or protect artifacts per retention policy.
12. Record the root cause and improve structured metrics/traces/logs so future incidents require less broad collection.

Do not collect every artifact type at once. Start with less intrusive data such as metrics and filtered logs; escalate diagnostic depth only when existing evidence is insufficient.

## 20. Testing for Data Leaks in Debug Output

Synthetic canary values can verify sensitive data does not appear in logs or artifacts.

Example fixture:

~~~text
Authorization: Bearer CANARY_SECRET_DO_NOT_LOG
Cookie: session=CANARY_SESSION_DO_NOT_LOG
email: canary-user@example.invalid
request-body: CANARY_PRIVATE_PAYLOAD
~~~

Send the fixture through a test flow and search for canary values in:

- Application stdout/stderr.
- Log files and log aggregators.
- OpenTelemetry spans, events, and attributes.
- Collector internal logs and `debug` exporter output.
- Actuator responses.
- Generated support bundles.

Expected results:

- Secrets and payloads do not appear.
- Permitted fields appear in normalized or pseudonymized form.
- Trace/log correlation still works using approved IDs.
- Redaction does not strip all information needed for diagnosis.

Never use real production secrets as canaries. Use synthetic, easily searchable strings with no system access privileges.

## 21. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Log volume spikes suddenly | Root logger or multiple packages set to `DEBUG` | Narrow logger scope, limit duration and instances |
| Token appears in logs | Logging full headers or request objects | Use allowlists and source-side redaction |
| Actuator exposes configuration | Exposing `env`/`configprops` or overly broad `show-values` | Narrow exposure, sanitize, and enforce RBAC |
| Users can change log levels | `/actuator/loggers` is unprotected | Restrict network access and admin permissions |
| Debug exporter prints user data | `detailed` verbosity and incomplete pipeline redaction | Remove exporter, check sink, and fix redaction |
| Heap dump contains credentials | Secrets or request data still in heap | Protect artifact as sensitive data; restrict sharing |
| Exemplars/logs link to users | Attributes or baggage contain identifiers | Minimize data and use approved correlation IDs |
| Support bundle rejected | Contains prohibited data | Build minimal bundle and verify after redaction |
| `zpages`/`pprof` reachable externally | Endpoints bound publicly or missing NetworkPolicy | Bind loopback and restrict management network |
| Debug mode remains on after incident | No expiration or rollback step | Restore log levels and add expiration controls |

## 22. Principles for Protecting Diagnostic Data

Debug logs and diagnostic artifacts must be treated as data that may contain secrets. Start by defining the investigation goal, collect as little as possible, and avoid directly recording unreviewed credentials, headers, bodies, query parameters, or exception messages. Use allowlists and source-side redaction; treat Collector redaction as an additional defense layer.

Spring Boot Actuator, Java agent debug, Collector `debug` exporter, `zpages`, `pprof`, JMX, heap dumps, thread dumps, and JFR all require clear access scope, expiration, and storage locations. Enable targeted debugging, disable it immediately once evidence is gathered, and protect artifacts with RBAC, encryption, auditing, and limited retention. Before sharing support bundles, inspect every file and remove unnecessary data.

## References

- [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot Actuator — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Collector — Debug Exporter](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/debugexporter)
- [OpenTelemetry Collector Contrib — zPages Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/zpagesextension)
- [OpenTelemetry Collector Contrib — pprof Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/pprofextension)
- [OpenTelemetry Baggage Specification](https://opentelemetry.io/docs/specs/otel/baggage/)
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf)

## Conclusion

Debug logs and diagnostic tools can capture far more data than ordinary telemetry, including credentials, request/response bodies, exceptions, configuration, and memory state. Minimize data at the source, enable only needed loggers or endpoints, and protect Actuator and tools such as the `debug` exporter, `zpages`, `pprof`, JMX, heap dumps, and JFR. Diagnostic artifacts must be encrypted, access-restricted, audited, and deleted per retention. Good investigation workflows gather minimum evidence, test for leaks using canaries, and turn off all debug modes upon completion.