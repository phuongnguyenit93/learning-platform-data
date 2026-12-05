# Avoiding Sensitive Debug Data in Production

## 1. Why Can Observability Become a Data Leak Vector?

Spring Modulith helps structure Spring Boot applications into clear application modules, generate **module graph** documentation, verify boundaries, and integrate observability to track inter-module interactions. During development, developers often turn on verbose logging, Actuator endpoints, event tracing, or full payload logging to troubleshoot bugs. If those settings reach production, data meant to stay inside the system can leak into logs, traces, metrics, dashboards, or management endpoints.

For example, a system with `ordering`, `payment`, and `notification` modules may publish a `PaymentAuthorized` event. If the event holds a customer email, transaction ID, payment details, or authentication token, `log.debug("event={}", event)` can inadvertently ship all of it to a shared log store. A trace span attaching `customer.email` as an attribute likewise sends that data to a distributed tracing backend. Sampling traces at a lower rate does not make exported data safe.

The goal of **"Avoiding Sensitive Debug Data in Production"** in the **Environment Configuration** chapter is to define safe boundaries for observing live systems. Answer three questions before enabling any debug mechanism:

1. **What data might appear?** Tokens, passwords, personal data, event payloads, HTTP headers, architectural details, package names, or configuration settings.
2. **Who can view it and for how long?** Endpoint callers, operations teams, telemetry vendors, analytics tools, storage systems, and monitoring partners.
3. **Is there a less sensitive way to diagnose the same issue?** Random correlation IDs, event types, processing statuses, source/target modules, latency, and categorized errors.

In the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` learning module, the right approach is **collecting enough signals to detect architectural and operational issues** while keeping sensitive data out of the module graph, Actuator, event metrics, tracing, and context propagation.

## 2. Identifying Information Disclosure Surfaces

Logs are not the only risk. Debug data can leave the application through many channels:

| Surface | Potentially Exposed Data | Primary Controls |
| --- | --- | --- |
| Application logs | Request contents, events, stack traces containing arguments, tokens, personal IDs | Do not log payloads by default; cap log levels; scrub before writing |
| HTTP access/request logs | URLs with query parameters, auth headers, cookies, request bodies | Never log sensitive bodies/headers; design URLs without secrets |
| Actuator `env` / `configprops` | Property names and values, hosts, internal endpoints, occasionally secrets | Never expose publicly; keep values hidden; enforce auth and RBAC |
| Actuator `heapdump` / `logfile` | Memory holding tokens/data; historical logs | Never expose on public management ports; restrict users and time windows |
| Actuator `mappings` / `beans` / module endpoints | Endpoint layouts, Beans, packages/modules, and dependencies | Restrict to teams that need them; enforce network and access controls |
| Metrics/tags | Emails, `orderId`, `requestId`, dynamic URL paths | Use only low-cardinality, non-sensitive labels |
| Traces/spans/baggage | Business parameters, user IDs, tenants, credentials, trace baggage crossing services | Attach only approved attributes; control propagation and export |
| Modulith event publication | Domain event payloads and publication statuses; registry records | Minimal payloads, controlled registry access, appropriate retention |
| Module graph documentation | Module names, packages, classes, internal dependency edges | Store in internal repos/docs; publish externally only after review |
| Debug snapshots/support bundles | Configs, dumps, and logs combined from multiple sources | Sanitize and time-bound sharing |

Risks come in two layers. **Operational secrets** (secrets, internal architecture, hostnames) can aid an attack; **customer data** can violate security commitments and widen incident scope. Do not equate protecting both with merely reducing log volume.

## 3. Setting Safe Defaults per Environment

Keep `local`, `test`, `staging`, and `production` configurations cleanly separated. Production must receive an explicitly declared profile at deploy time, such as `prod` via `SPRING_PROFILES_ACTIVE=prod`.

Example `application-prod.yml`:

~~~yaml
spring:
  config:
    activate:
      on-profile: prod

logging:
  level:
    root: INFO
    org.springframework.modulith: INFO
    org.springframework.web: WARN

management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
    env:
      show-values: never
    configprops:
      show-values: never
  tracing:
    sampling:
      probability: 0.05
~~~

Purpose of this template:

- Exposes only the `health` HTTP Actuator endpoint in the baseline example. Adding `info`, `metrics`, or `prometheus` requires independent evaluation and access restrictions before allowlisting.
- Keeps `health.show-details: never` on endpoints used for public liveness checks; orchestrators only need aggregate status to know whether the app is ready.
- Instructs `env` and `configprops` to hide property values if those endpoints are enabled elsewhere. Still, **hiding values does not replace restricting exposure**.
- Maintains operational log visibility without enabling global DEBUG/TRACE.
- Illustrates trace sampling at 5%. That reduces telemetry volume, **not sensitive data leakage**.

Depending on Spring Boot/Modulith versions, property names and default behaviors can differ. When upgrading frameworks, verify effective runtime configuration and actually exposed management endpoints rather than just reading YAML.

### Avoiding Configuration Precedence Reversals

Spring Boot reads multiple property sources: config files, profiles, environment variables, CLI flags, and external config sources. A variable injected into a pod/container or startup command can override `application-prod.yml`.

Example deployment requiring consistent management:

~~~text
SPRING_PROFILES_ACTIVE=prod
APP_RUNTIME_ENVIRONMENT=production
~~~

`APP_RUNTIME_ENVIRONMENT` is an application-defined variable usable as an independent check to catch production pods launched without the profile enabled. Never assume Spring Boot treats this variable as a built-in security property.

In the pipeline, check **effective configuration after startup**. If a deployment opens `/actuator/env` or turns on TRACE due to an unintended override, correct defaults in Git no longer keep you safe.

### A Profile Sanity Guard

A system wanting to catch misconfiguration at startup can add an illustrative guard:

~~~java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.stereotype.Component;

@Component
class ProductionProfileGuard implements ApplicationRunner {

    private final Environment environment;

    ProductionProfileGuard(Environment environment) {
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        String runtime = environment.getProperty(
                "app.runtime.environment", "unknown");

        if ("production".equalsIgnoreCase(runtime)
                && !environment.acceptsProfiles(Profiles.of("prod"))) {
            throw new IllegalStateException(
                    "Production deployment must activate prod profile");
        }
    }
}
~~~

This guard illustrates one extra check. It relies on an independent `app.runtime.environment` signal and clear deployment conventions; it cannot protect against every environment signal being misconfigured simultaneously. Combine it with CI/CD policies or pre-rollout deployment config checks.

## 4. Keep Local Debug Settings Out of Production

Settings convenient during development are rarely suitable for live data.

| In Local/Dev | Risk in Production | Production Alternative |
| --- | --- | --- |
| `logging.level.root=DEBUG` | Logs excessive parameters, library internals, and error details | `INFO`/`WARN`; narrow time-boxed loggers during incidents |
| `logging.level.org.springframework=TRACE` | Heavy detail on requests, beans, security, or integrations | Enable selectively only after reviewing emitted data |
| `spring.mvc.log-request-details=true` | May leak request data/headers depending on handler and logger | Keep disabled; collect telemetry via field allowlists |
| `spring.codec.log-request-details=true` | May leak request info on reactive stacks | Keep disabled on systems with real data |
| Logging full HTTP bodies | Payloads can carry customer data or credentials | Log only method, route template, status, and duration |
| Exposing `/actuator/*` | Opens operational data and administrative capabilities | Exposure allowlist, private network, RBAC |
| Printing event objects via `toString()` | Emits every field in records/entities | Log event type, outcome, and safe correlation ID |
| Recording all trace attributes | Leaks user identifiers and business data via exporter | Reviewed attribute schema; strip PII/tokens |
| Automated heap/stack dumps to shared storage | May contain secrets and sensitive objects | Use only in approved investigations with secure handling |

These properties are examples of **settings requiring caution**, not guarantees that every property dumps everything in all cases. Exposure depends on framework version, logging config, filters, and instrumentation. Verify using non-sensitive sample requests in a test environment before drawing conclusions.

## 5. Protecting Actuator and Architecture-Exposing Endpoints

Spring Boot Actuator provides health, metrics, and system status. Spring Modulith can add metadata on application modules when its Actuator module is integrated. While valuable operationally, these endpoints can expose package names, Bean wiring, internal endpoints, and dependency graphs.

### 5.1. Allowlist Mindset

Start production with only strictly required endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
~~~

If a monitoring server needs to scrape Prometheus:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
~~~

When adding `prometheus`, ensure it is reachable only from the metrics collection network or through configured authentication—never merely add its name to the allowlist. Likewise, `info`, `loggers`, `env`, `configprops`, `beans`, `mappings`, `heapdump`, `threaddump`, and module-structure endpoints should be enabled only when genuinely required and authorized.

Never use `include: "*"` on an Internet-reachable port. Even when Actuator sanitizes certain defaults, metadata, property names, and internal addresses remain sensitive.

### 5.2. Defense in Depth: Network Limits and Access Control

For internal endpoints, apply layered controls:

1. Restrict exposure inside the application.
2. Place management interfaces/ports on an operations network, off public ingress when unnecessary.
3. Enforce authentication and role-based authorization; separate read-only telemetry permissions from log-level mutation permissions.
4. Ensure TLS, safe access logs, auditing, and appropriate retention.
5. Test actual gateways, ingress rules, service meshes, and Spring Security; never assume an endpoint is unreachable simply because no UI links to it.

Illustrative dedicated security chain for Actuator endpoints in an app using Spring Security:

~~~java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain actuatorChain(HttpSecurity http) throws Exception {

    http.securityMatcher(EndpointRequest.toAnyEndpoint());
    http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasRole("OPS"));

    return http.build();
}
~~~

This is a **reference snippet** for a `@Configuration` class, not a complete security configuration. Your project still needs an authentication provider, an application API security chain, proper CSRF/session rules, and consistent `OPS` role assignment. Defining custom `SecurityFilterChain` beans can alter default Actuator security behavior; test actual routes.

### 5.3. Data in `env` and `configprops`

Property values may be sanitized depending on configuration and framework version. Never leak secrets into outputs by enabling:

~~~yaml
# Example to avoid in production
management:
  endpoint:
    env:
      show-values: always
    configprops:
      show-values: always
~~~

In production, take the cautious option:

~~~yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
~~~

Hiding values alone is not enough if endpoints are exposed unnecessarily. Best practice is omitting them from externally reachable HTTP endpoints altogether.

### 5.4. Separating the Management Port When Appropriate

Deployments can configure a dedicated Actuator port:

~~~yaml
management:
  server:
    port: 9090
~~~

A separate port **is not automatically private**; firewall rules, network policies, ingress rules, and authentication remain mandatory. Where appropriate, bind the management server to an internal address; binding solely to loopback may block off-host monitoring, so design according to actual infrastructure.

## 6. Safe Logging for Inter-Module Interactions

In Spring Modulith, a single user request can invoke multiple modules or publish domain events. Convenient logging like the lines below can be dangerous:

~~~java
// AVOID in production if event contains sensitive data
log.debug("Received event: {}", event);
log.debug("Input payload: {}", request);
log.debug("Authorization: {}", authorizationHeader);
~~~

If `event` or `request` is a record or uses Lombok `@ToString`, its string representation may dump every field. Adding a `customerEmail` or `accessToken` field later silently leaks data in logs without anyone touching the log statement.

### 6.1. Log Only Diagnostic Attributes

Suppose the system has a business event:

~~~java
package com.acme.shop.payment.events;

public record PaymentAuthorized(
        String paymentId,
        String customerEmail,
        long amountInCents,
        String gatewayReference) {
}
~~~

Never use the entire record as a log message. Log the event by type, outcome, and duration, adding only a telemetry-specific correlation code carrying no customer details.

~~~java
void handle(PaymentAuthorized event) {
    long started = System.nanoTime();

    try {
        process(event);
        log.info("module_event type=PaymentAuthorized result=success");
    } catch (RuntimeException ex) {
        log.warn("module_event type=PaymentAuthorized result=failure "
                + "errorCategory=processing");
        throw ex;
    } finally {
        long durationMs =
                java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - started);
        log.debug("module_event_duration type=PaymentAuthorized ms={}",
                durationMs);
    }
}
~~~

This snippet is illustrative, assuming `process` belongs to the business module and `log` is initialized. Never print verbatim exception messages before inspection, as messages can contain tokens, SQL fragments, or user input. When stack traces are needed, restrict them to vetted loggers with tight read access and review for sensitive payloads.

### 6.2. Redaction Rules

Distinguish two strategies:

- **Data minimization:** avoid emitting log/trace fields containing sensitive data in the first place.
- **Redaction/masking:** scrub values when handling potentially sensitive data is unavoidable for a specific reason.

Prefer omitting sensitive data at log creation sites. Regex masking can miss nested JSON, unfamiliar tokens, URL-encoded values, or exception messages. Use an allowlist of permitted log fields rather than a blocklist of a few common keys.

Example safe field set for JSON logs:

~~~json
{
  "service": "shop",
  "module": "payment",
  "event_type": "PaymentAuthorized",
  "outcome": "success",
  "duration_ms": 18,
  "trace_id": "opaque-trace-identifier"
}
~~~

`trace_id` is a correlation identifier generated by tracing, not an email or account ID. Never embed customer info inside correlation IDs. Trace ID size, origin, and retention still require governance.

### 6.3. Right Log Levels for Production

Example:

~~~yaml
logging:
  level:
    root: INFO
    com.acme.shop: INFO
    org.springframework.modulith: INFO
    org.springframework.security: WARN
    org.springframework.web: WARN
~~~

Tune loggers based on the incident category being diagnosed rather than a hunch that "DEBUG shows more." Enabling `DEBUG`/`TRACE` during a production investigation must be treated as a **time-bounded exception**, with scope, viewers, and leak potential approved, then reverted to safe defaults.

## 7. Keeping Sensitive Identifiers and High Cardinality Out of Metrics

In observability setups, metrics typically carry labels like `module`, `operation`, `outcome`, or `status`. Example metric:

~~~text
modulith_module_operation_total{
  module="inventory",
  operation="checkAvailability",
  outcome="success"
} 1840
~~~

This is an **illustrative name**, not a claim that Spring Modulith emits this exact metric automatically. What matters is keeping labels small, stable, and analytically useful.

Avoid doing this:

~~~text
module_calls_total{
  customer_email="person@example.test",
  order_id="ORD-927481",
  jwt="eyJ..."
} 1
~~~

Those fields expose unnecessary data and create massive time-series counts. An `orderId` tag with millions of values inflates storage costs and degrades metrics backend performance.

Selection guide:

| Usually Suitable Labels | Labels to Avoid |
| --- | --- |
| `module=ordering` | `customerEmail=...` |
| `operation=placeOrder` | `paymentToken=...` |
| `outcome=success/failure` | `sessionId=...` |
| `errorCategory=timeout/validation` | `exceptionMessage=<user input>` |
| `integration=erp` | `rawUrl=/orders/<orderId>` |

Use **route templates** such as `/orders/{id}` for HTTP stats instead of recording raw paths containing identifiers. Audit library-emitted dimensions as well as tags added via `ObservationConvention`, `MeterFilter`, or custom instrumentation.

## 8. Tracing: Preserving Diagnostic Value Without Leaking PII

Tracing reveals call flows across modules and services:

~~~mermaid
flowchart LR
    A["HTTP /checkout"] --> B["ordering"]
    B --> C["inventory"]
    B --> D["payment"]
    D --> E["notification listener"]
    E --> F["Telemetry exporter"]
~~~

The diagram illustrates a single flow. In practice, `notification listener` may run asynchronously via events, and exporters collect telemetry from multiple processes or threads.

A useful span might carry:

~~~text
name: ordering.placeOrder
attributes:
  module.name: ordering
  operation: placeOrder
  outcome: success
  error.category: none
duration: 45 ms
~~~

Never attach:

~~~text
attributes:
  customer.email: real-user@example.test
  authorization: Bearer ...
  payment.card_number: ...
  event.payload: {...}
~~~

Traces can traverse third-party systems and persist longer than intended. An attribute is not safe merely because a dashboard UI restricts access; data sent over the network still sits at the destination.

### 8.1. Sampling Is Not Secret Protection

`management.tracing.sampling.probability` adjusts the fraction of recorded traces. Any request carrying a secret can still be sampled and exported. Even at 1%, putting a token on a span remains a design flaw.

Separate these decisions:

1. Is collecting this data type permitted?
2. Is exporting it to the tracing backend permitted?
3. If yes, at what frequency and retention period?

Only after resolving the first two questions should you tune sampling.

### 8.2. Baggage and Context Propagation

**Baggage** is contextual data that can propagate alongside traces across threads or service boundaries depending on configuration. Putting emails, user IDs, tenant secrets, or tokens into baggage can spread them into more services and HTTP headers than intended.

Pass sensitive business fields through mechanisms designed for business payloads and authentication. For telemetry, stick to a small allowlisted key set. If a tenant discriminator is genuinely needed for debugging, consider anonymized group codes or policy-vetted IDs; avoid raw tenant/customer IDs by default.

For async listeners, verify `trace context` and `MDC` propagation:

- Executors may require context propagation configuration depending on your Micrometer/Spring Boot/Modulith stack.
- Thread-bound MDC must be cleaned up properly after each task so context never bleeds across unrelated requests.
- Broken trace linkage does not mean the event went unhandled; correlate outcome logs, event publication status, and traces together.
- Never fix lost context by blindly copying all request headers or security contexts onto every event.

## 9. Domain Events and Event Publication: Bounding Observed Content

Spring Modulith supports inter-module interaction via Spring application events and provides event publication tracking in compatible setups. The event publication registry supports reliability and publication processing; stored data can include event details, status, timestamps, and metadata depending on implementation.

An event can carry essential business data, such as:

~~~java
public record OrderPlaced(
        java.util.UUID orderId,
        java.time.Instant occurredAt) {
}
~~~

When consumers need extra details, query through module APIs or design minimal event contracts. Never stuff debug-only artifacts like full HTTP requests, JWTs, or database entity copies into events. Events delivered to multiple listeners typically have a **wider blast radius** than direct method calls.

Checklist when enabling event observability:

| Question | Recommended Control |
| --- | --- |
| Does the event payload hold customer data? | Include only fields needed by consumers; never log whole objects |
| Do listeners print the event in exceptions? | Use stable error codes; handle exception messages carefully |
| Does the event registry persist payloads? | Review schema, DB access controls, encryption, and retention |
| Can debug/replay tools reload events? | Restrict permissions and audit sensitive actions |
| Which tags are attached to metrics? | Use event type, module, and outcome; avoid dynamic IDs |
| Does tracing propagate context across listeners? | Carry only necessary context; verify propagation and cleanup |

Depending on serialization and store technology, a payload safe for in-process passing still needs protection at rest. Never use logs or traces as a secondary store for full event payloads.

## 10. Module Graphs and Architecture Docs Need Access Control Too

Spring Modulith can use `ApplicationModules` and documentation tooling to generate dependency diagrams. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void writeModuleDocumentation() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        new Documenter(modules).writeDocumentation();
    }
}
~~~

This example assumes a `ShopApplication` class and appropriate documentation dependencies. Output depends on configured version and target directory.

Module graphs help check whether `ordering` calls `payment` via its public API, whether cycles exist, and whether refactored structure matches design. However, they can disclose:

- Sensitive business or integration module names.
- Internal implementation packages and classes.
- Edges to payment providers, legacy adapters, or components handling sensitive data.
- Insights into business domain structure and system capabilities.

Generate documentation inside CI/internal documentation stores, restrict access on a need-to-know basis, and review before publishing externally. Never expose the raw module graph on an unauthenticated endpoint just because "it contains no passwords." When external sharing is required, produce a redacted summary showing only approved components and dependencies.

## 11. Secret Configuration and Environment Variables

Values like database passwords, API keys, private keys, signing secrets, tokens, and telemetry exporter credentials must not sit directly in shared config files:

~~~yaml
# AVOID: example config containing a real secret in Git
payment:
  gateway:
    api-key: "real-secret-here"
~~~

Replace them with your deployment environment's secret manager or injected environment variables:

~~~yaml
payment:
  gateway:
    api-key: "${PAYMENT_GATEWAY_API_KEY}"
~~~

This solves only **where the value comes from**, not whether the value gets logged or exposed via Actuator. Secrets still reside in process memory and can appear in dumps if unprotected. Production must verify secret store access roles, rotation mechanisms, account scopes, and log/trace export policies.

Never print secret values inside configuration validation error messages:

~~~java
// Do not log: "Invalid payment API key: " + suppliedKey
throw new IllegalStateException(
        "Payment gateway credentials are unavailable or invalid");
~~~

When credentials fail, log a non-sensitive error code and rely on secret-management/audit logs to diagnose technical causes.

## 12. Establishing a Temporary Debug Procedure for Production Incidents

Occasionally, production data is the only way to reproduce a bug. Instead of leaving DEBUG/TRACE permanently enabled, use a controlled observability escalation procedure.

### 12.1. Before Enabling

1. Describe the target issue: module, operation, time window, and symptoms.
2. Pick the narrowest logger or observation capable of yielding the signal.
3. Verify the logger does not print bodies, headers, DTOs, event payloads, or sensitive exception messages.
4. Define who is authorized to enable it, who may view outputs, time bounds, and data destinations.
5. Prefer adding a safe metric or error-code log instead of turning on framework-wide TRACE.

### 12.2. While Enabled

Limit scope by instance/module where infrastructure allows. Watch log volume and telemetry costs; inspect scrubbed samples within the investigation window. Never paste logs, dumps, or traces containing real data into unprivileged tickets or chats.

If using the `loggers` endpoint to change log levels at runtime, require authentication, auditing, and stricter permissions than read-only endpoints. Never expose it broadly merely for convenience.

### 12.3. After Resolution

Restore standard log levels; verify config is back to `INFO`/`WARN` with no lingering deployment overrides. Audit collected data, delete or restrict unnecessary artifacts per policy, and turn lessons learned into tests or permanently safe telemetry.

The most maintainable long-term fix is usually **adding structured error-category logs/metrics** rather than keeping TRACE permanently active.

## 13. Verifying Effective Configuration Before Opening Traffic

Reviewing YAML alone is not enough: environment variables, launch flags, Helm charts, ConfigMaps, or gateway policies can override settings. Verify the target deployment using repeatable checks.

### 13.1. Checking Actuator from the Appropriate Network Paths

Illustrative verification commands:

~~~bash
# This address is illustrative only; replace with the deployment under test.
curl --silent --show-error --include "https://shop.example.test/actuator/health"
curl --silent --show-error --include "https://shop.example.test/actuator/env"
curl --silent --show-error --include "https://shop.example.test/actuator/heapdump"
~~~

On public ingress, expect `health` to reveal only permitted data; `env` and `heapdump` must be inaccessible to unauthorized callers. When only `health` is exposed, unexposed endpoints generally have no HTTP route; depending on security/gateway layers, responses may vary (`404`, `401`, or `403`). What matters is **returning zero sensitive data**, tested from both public ingress and management networks where applicable.

Do not download an actual heapdump in production merely to test security; confirming unauthorized requests are rejected suffices without generating unnecessary sensitive dumps.

### 13.2. Verifying Real Telemetry Output

Send a test request using approved synthetic data, then inspect emitted logs and traces. Use easily recognizable mock values such as email `qa-probe@example.test` and marker `TEST-SENSITIVE-MARKER`; neither is real personal data. Run them through the sample workflow, then search logs, traces, and metric labels for the marker.

A useful check answers:

- Did any body, `Authorization` header, cookie, or token appear in logs?
- Did `event.toString()` print every field of the event?
- Did span attributes or baggage carry customer emails or IDs?
- Did metric labels attach dynamic IDs that inflate cardinality?
- Was module metadata/graph exposed publicly?
- Did an async workflow maintain trace correlation without spreading sensitive info?

One clean scan is local evidence, not proof that every code path is safe. Pick fixtures exercising errors, retries, exceptions, and rarely invoked listeners too.

### 13.3. Configuration Gates in CI

Verification gates should include:

| Gate | Check Condition |
| --- | --- |
| Profile | Production deployment enables the designated profile and startup guard |
| Actuator | Exposed endpoint list matches the approved allowlist |
| Log levels | No global DEBUG/TRACE or unapproved overrides |
| HTTP request logging | No sensitive headers or bodies printed |
| Traces/metrics | Only allowlisted fields present; no PII/secrets in attributes or tags |
| Event publication | Payloads/registry enforce permissions, retention, and data minimization |
| Module documentation | Docs/graphs accessible only within intended scope |
| Remote access | Public ingress, management network, and role authorization verified |
| Rollout | Safe config rollback path available if data leakage is detected |

For checks not yet automated, record who verified, which build was tested, which network path was used, and observed results.

## 14. Real-World Scenario: Trace Contains Emails in a Payment Flow

**Context:** `ordering` creates an order and calls `payment`. On payment success, `payment` emits an event for `notification` to send a confirmation email. After an instrumentation update, an engineer adds `customer.email` as a span attribute to make requests easier to search.

**Symptoms:** the tracing dashboard displays real customer emails on every sampled request; the same attribute is exported to centralized observability. Module graph tests still pass because architectural dependencies are valid.

**Analysis:** attaching the email to the span is the root cause. Lowering sampling only reduces how many traces contain emails. Changing `payment` from an open to a closed module will not fix this either, because it is a telemetry data bug, not a module boundary bug.

**Fix:** remove `customer.email` from the instrumenter; use a random correlation ID plus module/operation/outcome names. Handle already-exported traces per data policy, tighten access/retention, and add a CI test with a synthetic marker to reduce recurrence risk. Also check async event listeners to ensure baggage does not keep forwarding the email into `notification`.

This case shows **architecture verification** and **telemetry data safety checks** are two distinct responsibilities that must be performed together.

## 15. What If Sensitive Data Was Already Recorded?

When secrets, personal data, or sensitive payloads are found in logs, traces, or metrics, follow your organization's incident procedure:

1. **Stop the source:** disable the leaking logger/instrumentation, roll deployment back to safe configuration, and block exporters/endpoints if necessary.
2. **Scope the impact:** determine the timeframe, environment, data types, downstream systems (log shippers, object storage, APM, vendors), and potential viewers.
3. **Revoke or rotate secrets:** evaluate any exposed credentials/tokens as compromised and rotate/revoke per policy rather than merely deleting log lines.
4. **Handle copies:** inspect log indexes, trace backends, backups, support bundles, and exports; apply deletion/retention actions per policy and technical capability.
5. **Notify and investigate:** escalate to security/privacy teams per procedure; store evidence in access-controlled locations.
6. **Prevent recurrence:** enforce field allowlists, telemetry tests, profile/exposure checks, and reviews on instrumentation changes.

Never paste leaked values into public issues or open chat channels during investigation. For tokens, sensitivity does not vanish simply because masking is turned on afterward.

## 16. Practice Lab

Build a modular monolith Spring Boot app with `catalog`, `ordering`, and `notification` modules. Have `ordering` publish an event with synthetic data and `notification` handle it. Use tracing/metrics in test or local environments without real customer data.

**Tasks:**

1. Create `application-prod.yml` exposing only `health`, hiding health details, and keeping root logging at `INFO`.
2. Probe public paths to `/actuator/health`, `/actuator/env`, `/actuator/beans`, and Modulith metadata if available; record HTTP status codes and actual responses.
3. Add a synthetic `TEST-SENSITIVE-MARKER` field to the event; intentionally log the full event in a test environment to see the risk, then replace it with event-type/outcome logging.
4. Configure traces with `module`, `operation`, and `outcome` labels; confirm no emails, tokens, or raw payloads appear in attributes or baggage.
5. Test an async listener: do traces link properly, and is MDC isolated from other requests?
6. Use `Documenter` to generate the module graph; decide whether the artifact is suitable for public release or internal docs only.
7. Write a smoke test from a simulated public ingress address verifying sensitive Actuator endpoints return no data to unauthenticated callers.
8. Test overriding the log level via an environment variable in a test environment, and verify whether your pipeline detects and blocks applying that config to production.

**Self-assessment questions:**

- Why does `management.tracing.sampling.probability=0.01` still fail to protect a token if instrumentation attaches it to spans?
- Why do `@NamedInterface` or closed modules not automatically protect event payloads from being logged?
- When can the `health` endpoint be public, and which details should stay hidden?
- Aside from data leakage, what problem does a metric with an `orderId` tag cause?
- Why must you verify both configuration in Git and effective configuration after deployment?

## 17. Pre-Production Release Checklist

- [ ] Production deployment enables the designated profile with a guard against profile mismatch.
- [ ] No global DEBUG/TRACE or unapproved request body/header logging is active.
- [ ] Logs, exception messages, event outputs, and listeners record only safe, necessary fields.
- [ ] No secrets, emails, tokens, raw dynamic URLs, or payloads enter metric tags or span attributes.
- [ ] Trace baggage and MDC are controlled across threads, event listeners, and external services.
- [ ] Sampling, telemetry exporters, retention, and dashboard permissions match policy.
- [ ] Actuator exposes only required endpoints, administered from authorized networks/roles.
- [ ] `env` / `configprops` never display sensitive property values; `heapdump` and `logfile` are not publicly accessible.
- [ ] No module graphs, package metadata, or internal docs are published unintentionally.
- [ ] Event publication registry, storage, and retry/replay access and stored payloads are governed.
- [ ] Tests with synthetic marker data have run to detect leaks into logs, traces, and metrics.
- [ ] Runbooks exist for temporary debug escalation, rollback, data incidents, and secret rotation.

**Acceptance criteria:** production must still yield signals about module health, event failures, latency, and interaction flows for operations, yet **must not emit sensitive data onto debug channels**. Safe configuration must be verified on real deployments, especially whenever Spring Boot, Spring Modulith, Micrometer, Actuator, exporters, or telemetry collection infrastructure change.
