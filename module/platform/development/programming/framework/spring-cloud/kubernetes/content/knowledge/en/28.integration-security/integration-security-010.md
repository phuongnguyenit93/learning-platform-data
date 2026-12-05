# Reviewing Logs, Info, and Health Endpoints to Prevent Data Leakage

An application reading Secrets with proper permissions can still leak their values through startup logs, error messages, or an Actuator contributor. Similarly, a health endpoint meant solely for Pod monitoring can end up exposing database addresses, internal paths, and error details if it returns too much detail.

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you on reviewing data leaving Spring applications when integrating ConfigMaps, Secrets, DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher. The goal is to retain sufficient operational signals while limiting data to the intended recipients and purposes.

After this lesson, you will be able to:

- Map every place where configuration data, credentials, and metadata can appear.
- Design logs around allowed fields instead of printing entire objects.
- Restrict `info` contributors and `health` response contents.
- Distinguish value masking, access control, and exposure limits.
- Verify success, error, startup, and refresh paths using synthetic data carrying marker tags.
- Review both log collection systems and read permissions after data leaves the Pod.

Configuration and Java examples use **Spring Boot 3.5 with Spring MVC** as an illustrative baseline; the Secret sanitization section references Spring Cloud Kubernetes 3.3. When using another branch, verify against corresponding dependencies, release trains, and documentation. The hands-on steps below are for test environments; never use real credentials.

## 1. Identify Data That Requires Protection

Not all sensitive data has `password` in its name. A key named `connection`, `credential`, or `payload` can still contain authentication data.

| Data Category | Examples | Typical Handling |
|---|---|---|
| Authentication secrets | Passwords, API keys, bearer tokens, session cookies, private keys | Never write values to logs or diagnostic endpoints |
| User data | Emails, order details, request payloads | Log only minimal fields with clear purpose and proper access control |
| Infrastructure identifiers | Pod IPs, namespaces, hostnames, database addresses | Evaluate recipients; do not assume public exposure is safe |
| Software metadata | Git branches, commits, dependencies, runtime patch levels | Expose only data needed by the target audience |
| Operational signals | Apply outcome, duration, error category, attempt count | Prefer bounded value sets free of payloads |
| Correlation info | Trace IDs, request IDs, safe revisions | Use deliberately; do not treat as verified identity |

Secret names, tenant names, or namespaces can sometimes also reveal organizational details. A revision code might be safe for internal logs yet inappropriate for a public endpoint.

Base64 encoding does not make data safe to publish. Direct hashing of a secret with a small value space can also aid guessing. When linking events, prefer correlation IDs not derived directly from secret contents.

## 2. Map Data Paths Leaving the Application

A value can travel along multiple paths:

```mermaid
flowchart LR
    A[ConfigMap or Secret] --> B[Spring Environment and application objects]
    B --> C[Application logs and library logs]
    B --> D[InfoContributor or HealthIndicator]
    B --> E[Error messages and traces]
    C --> F[stdout stderr or log files]
    F --> G[Collector]
    G --> H[Log store dashboards alerts and exports]
    D --> I[HTTP JMX or monitoring systems]
    E --> H
```

Masking a single endpoint addresses only one branch. For example, `/actuator/env` returning masked values does not stop application code from calling `log.info("{}", properties)`.

Likewise, a collector stripping a field before ingesting into a central store does not remove the original copy written to stdout, local files, or another export branch. Designs must minimize data at the emission point first, then add protections at collection and storage layers.

In Kubernetes, container logs usually pass through the container runtime, node, and centralized collection systems. Replacing a Pod does not mean all log copies have vanished. See [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/).

Inventory at least the following surfaces:

- Application logs, HTTP client, Kubernetes client, and Configuration Watcher logs.
- Access logs from servers, gateways, ingresses, sidecars, or service meshes.
- Actuator over HTTP, JMX, and custom management paths.
- Traces/spans, baggage, metric labels, and alerts sent to external systems.
- Startup logs, previous-run logs, validation errors, and refresh processing errors.
- Support exports, incident attachments, caches, and long-term archives.

## 3. Design Logs Around Operational Questions

### 3.1. Log Events and Outcomes, Not Full Configurations

To investigate a configuration update, operators typically need to know:

```text
What event occurred?
Which component handled it?
Was the outcome succeeded, unchanged, denied, or failed?
How long did it take?
Which category does the error belong to?
Which ID links related events?
```

Usually neither Secret values nor full ConfigMap contents are needed to answer those questions.

Logging patterns prone to leaking data:

```java
log.info("Configuration changed: {}", configurationObject);
log.debug("Request headers: {}", headers);
log.warn("Remote call failed: {}", exception.getMessage());
log.info("Discovered instances: {}", instances);
```

A configuration object may have a `toString()` exposing every field. An exception message may contain a URL with query credentials, remote response snippets, or a value rejected by validation. Instance metadata may hold data unsuitable for shared log stores.

A narrower pattern:

```java
log.info(
    "event=config.apply outcome={} source_alias={} duration_ms={} correlation_id={}",
    outcome.name(),
    approvedSourceAlias,
    durationMillis,
    safeCorrelationId
);
```

In this example, `outcome` is an internal enum; `approvedSourceAlias` is selected from an approved source list; `safeCorrelationId` has controlled format and length. Never take raw URLs, resource names, or headers from a request and merely rename the field to "safe."

Using `{}` placeholders formats log arguments safely, yet does not automatically mask secrets or strip control characters. Untrusted inputs must still be validated and encoded appropriately for the output format.

### 3.2. Use Error Codes with Bounded Value Sets

Examples:

| Scenario | Signal to Log | Data to Omit from General Logs |
|---|---|---|
| Kubernetes API returns 403 | `K8S_READ_FORBIDDEN`, logical source, attempt | ServiceAccount token, full request headers |
| Config payload type mismatch | `CONFIG_VALIDATION_FAILED`, safe rule code | Rejected secret value |
| Dependency call times out | `DEPENDENCY_TIMEOUT`, logical dependency name, duration | Full URL with query string or userinfo |
| Unauthorized refresh | `REFRESH_ACCESS_DENIED`, controlled caller info | Full JWT/cookies |
| No instance found | `NO_INSTANCE_AVAILABLE`, approved service ID | Dump of entire cluster metadata list |

Do not strip all error signals. Preserve enough clarity to distinguish permission errors, payload errors, and connectivity errors. When deeper diagnostics are needed, use a restricted channel with vetted data and bounded access duration.

Principles for keeping credentials out of logs, validating inputs, and protecting log stores are detailed in the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

### 3.3. Treat Exceptions, MDC, and Tracing as Data Sources

Review all of the following:

- Exception messages, causes, and suppressed exceptions.
- MDC fields or correlation contexts.
- Logged headers, query strings, failing URLs, and response bodies.
- HTTP client request/response dumps and wire logging.
- Span/baggage attributes propagated across multiple services.

With thread-based MDC, enforce lifecycle cleanup so data from a previous request never leaks into a subsequent request. In reactive or async flows, manage context according to the execution model rather than assuming one request stays on the same thread.

Do not place tokens or personal data into MDC just for debugging convenience. Structured logging may automatically serialize MDC fields into JSON; changing logs from plain text to JSON does not automatically make data less sensitive.

## 4. Configure Logging Deliberately

An illustrative baseline configuration:

```yaml
logging:
  level:
    root: INFO
    org.springframework.cloud.kubernetes: INFO
  structured:
    format:
      console: logstash
```

Spring Boot 3.5 supports structured logging and JSON customization. See [Spring Boot 3.5 Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html). Also inspect any existing custom logging configs; a custom encoder may behave differently.

`INFO` does not automatically mean safe: a single `INFO` line printing an entire object still causes a leak. Nor is `DEBUG` a tool for dumping everything during an incident.

When higher verbosity is unavoidable:

1. Target the exact logger and issue under investigation.
2. Identify what data that client/library can emit.
3. Bound the workload scope and active duration.
4. Restrict who can read the output.
5. Revert the level and verify impact after diagnosis.

Changing log levels via config or the `loggers` endpoint is also an operational action that can raise data sensitivity. Permissions to alter those settings must be controlled.

A JSON field filter can strip known structured fields, yet cannot automatically locate and scrub secrets embedded inside `message` strings or exceptions. Regex masking at the collector is a supplemental layer; encoding variations, newlines, or new schemas can bypass it.

Truncating stack trace length controls volume, not secret removal. A credential can sit on the very first line of the message.

## 5. Limit Exposure and Keep Diagnostic Values Minimal

**Illustrative configuration for the exercise:**

```yaml
server:
  port: 8080
  error:
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    include-exception: false

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include:
          - health
          - info
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
      group:
        liveness:
          show-details: never
          show-components: never
        readiness:
          show-details: never
          show-components: never
    env:
      show-values: never
    configprops:
      show-values: never
  info:
    defaults:
      enabled: false
    env:
      enabled: false
    build:
      enabled: false
    git:
      enabled: false
    java:
      enabled: false
    os:
      enabled: false
    process:
      enabled: false
    ssl:
      enabled: false

spring:
  cloud:
    kubernetes:
      sanitize:
        secrets: true
```

The exposure list here opens only `health` and `info` over HTTP. It does not configure authorization; that requires a separate layer. Port 9090 also does not automatically add TLS or network source restrictions.

`show-values` is a mechanism on endpoints supporting sanitization, such as `env` and `configprops`. It does not automatically scrub data placed by code into `info`, `health`, logs, or a custom controller. See [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Spring Cloud Kubernetes provides `spring.cloud.kubernetes.sanitize.secrets=true` for Secret data in `env`/`configprops`; see [Secrets PropertySource 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html). Do not treat that property as an application-wide secret masker.

`server.error.*` settings apply to Spring Boot's default error mechanism and do not automatically sanitize content returned by custom controllers, exception handlers, gateways, or libraries. You must still verify actual error responses.

Restricting JMX endpoint exposure also does not control all MBeans or separate JVM diagnostic channels. Review which management channels are actually enabled in your environment.

If the application also needs `refresh`, `prometheus`, or other endpoints, add them based on identified requirements and separate permissions. Do not use `include: "*"` as a convenient debugging shortcut.

## 6. Review the Info Endpoint Using an Allowlist of Fields

### 6.1. Do Not Turn Info into an Environment Dump

Contents easily exposed by mistake in `info` include:

| Source | Data to Inspect |
|---|---|
| `info.*` properties | Values referencing Environment, credentials, or internal addresses |
| Build/Git contributors | Branches, commits, artifact names, build timestamps |
| Custom contributors | Configuration objects, instance lists, namespaces, hostnames |
| CI/CD metadata | Workspace paths, repository URLs, internal registry addresses |
| Runtime info | JVM/OS versions, process names, or certificate details |

Not every field in the table must be banned everywhere. The question is which readers need which fields and how access control is enforced.

`management.info.defaults.enabled=false` disables auto-configured default contributors; it is not a content filter for custom `InfoContributor` beans registered by the application. Custom contributors still require review.

Do not assume `info.*` is masked like values in `env`. A property referencing a Secret can place the resolved value into contributor output if code chooses to publish it.

### 6.2. Minimal Contributor for an Explicit Consumer

Example publishing only the service name and an approved public release tag:

```java
import java.util.Map;

import org.springframework.boot.actuate.info.Info;
import org.springframework.boot.actuate.info.InfoContributor;
import org.springframework.stereotype.Component;

@Component
public final class ServiceInfoContributor implements InfoContributor {

    @Override
    public void contribute(Info.Builder builder) {
        builder.withDetail("service", Map.of(
                "name", "order-service",
                "release", "public-r12"
        ));
    }
}
```

Expected response in the example:

```json
{
  "service": {
    "name": "order-service",
    "release": "public-r12"
  }
}
```

This is deliberately curated illustrative data, not raw information pulled straight from a runtime object. If reading release from configuration, validate the source and publish only approved fields.

`InfoContributor` adds data to the builder according to application code; refer to [InfoContributor API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/info/InfoContributor.html). Inspect all registered contributors, including beans brought in by dependencies.

If operations teams need full commit details for investigation, provide them in the release system or an appropriately authorized channel. Do not push all such metadata onto a broadly accessible HTTP endpoint.

## 7. Review Health Both When UP and When DOWN

### 7.1. Return Minimal Status on Probe Paths

Example payload suitable for a probe that only needs status:

```json
{"status":"UP"}
```

When failing, the payload can still be simply:

```json
{"status":"DOWN"}
```

Preserve the exact semantics and HTTP status codes expected by your chosen health mechanism. Hiding details does not mean turning every response into 200 or forcing liveness to always return UP.

Information to avoid returning to unauthorized callers:

- Connection strings, database users, and dependency hostnames.
- File paths, Secret mount directories, or file check contents.
- Stack traces and exception messages from external systems.
- Response bodies from APIs that an indicator just called.
- Lists of endpoints, Pods, or discovery metadata unrelated to determining health.

`show-details: never` and `show-components: never` reduce emitted health content. Also check overrides per health group and per deployment profile. Do not inspect only defaults in one file.

Sub-paths such as `/actuator/health/db` can still reveal a component's existence or state if reachable. Thus, beyond payload content, decide which paths are accessible.

### 7.2. Do Not Put Raw Errors into Custom Indicators

Example design of an indicator returning only a bounded internal reason code:

```java
import java.util.Objects;
import java.util.function.BooleanSupplier;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;

public final class DependencyHealthIndicator implements HealthIndicator {
    private final BooleanSupplier check;

    public DependencyHealthIndicator(BooleanSupplier check) {
        this.check = Objects.requireNonNull(check);
    }

    @Override
    public Health health() {
        try {
            if (check.getAsBoolean()) {
                return Health.up().build();
            }
            return Health.down()
                    .withDetail("reason", "DEPENDENCY_UNAVAILABLE")
                    .build();
        }
        catch (RuntimeException failure) {
            return Health.down()
                    .withDetail("reason", "CHECK_FAILED")
                    .build();
        }
    }
}
```

This is a component template to register as a bean with an appropriate check. `check` must have its own time and load bounds; the example does not add a timeout to a blocking call on its own.

The pattern avoids placing exceptions directly into the health body. Builders allow attaching details/exceptions, so select data deliberately; see [Health.Builder API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/Health.Builder.html).

Reason codes do not replace internal error observability. Emit a safe event on state transitions, logging a classified error type and correlation ID. Avoid logging full stack traces on every probe, which risks leaking data and flooding logs.

With `show-details: never`, indicator details are not published in that response. Still choosing safe details lowers risk if an authorized diagnostic channel is added later.

### 7.3. Protect Data While Keeping Probes Useful

Readiness and liveness have distinct roles. Do not tie liveness to every shared dependency; a single database outage can restart multiple Pods if indicators are misassigned.

If management uses a separate port, probes succeeding there do not prove the business port accepts connections. Choose appropriate verification for the real serving path, and if adding probe paths on the main port, keep the same content-restriction policy.

Overall health status can also be internal operational data. Allowing unauthenticated access in Spring Security does not mean opening that endpoint to every source on the Internet.

## 8. Authorizing Info Reads and Restricting Health Paths

Define an illustrative contract:

```text
GET aggregate health, liveness, readiness:
    return minimal payload; allow only necessary network paths

GET info:
    require operational identity with scope ops.info.read

Other management endpoints/paths:
    not granted merely because caller is authenticated
```

The servlet security example below uses bearer JWTs. It requires OAuth2 Resource Server, issuer, audience, and corresponding TLS/mesh channel protection. The scope below is a custom permission for the example.

```java
import java.util.Set;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.AndRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration(proxyBeanMethods = false)
public class DiagnosticSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain diagnosticEndpoints(HttpSecurity http) throws Exception {
        Set<String> probePaths = Set.of(
                "/actuator/health",
                "/actuator/health/liveness",
                "/actuator/health/readiness");

        RequestMatcher probeGet = request ->
                "GET".equals(request.getMethod())
                && probePaths.contains(request.getServletPath());

        RequestMatcher infoGet = new AndRequestMatcher(
                EndpointRequest.to("info"),
                request -> "GET".equals(request.getMethod()));

        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(probeGet).permitAll()
                .requestMatchers(infoGet)
                    .hasAuthority("SCOPE_ops.info.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain denyUnmatchedRequests(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .anyRequest().denyAll());
        return http.build();
    }
}
```

The sample hardcodes health paths for the `/actuator` base path in the illustrative config. When changing the base path, servlet path, or adding routes like `/livez` on the main port, adjust the matcher and retest. Do not assume all aliases are automatically covered by this rule.

The second chain is a deny-all fallback for an example without business APIs yet. In a real application, merge or replace it with a business chain enforcing complete policies. Never place an overly broad matcher chain earlier where it prevents the diagnostic chain from matching.

This is an access-control layer, not a data-masking layer. Callers authorized for `info` should still receive only necessary fields. Internal networking, gateways, and the application must agree on access paths, including separate management ports and Pod IPs.

## 9. Reviewing Spring Cloud Kubernetes Components Specifically

| Component | Content Prone to Over-Logging or Over-Sharing | How to Restrict |
|---|---|---|
| ConfigMap/Secret PropertySource | Payloads, failed binding values, internal source names | Log logical source and outcome; validate without printing values |
| DiscoveryClient | Pod IPs, namespaces, labels/annotations | Never dump ServiceInstances or full metadata |
| Spring Cloud LoadBalancer | Call targets, URIs with queries, HTTP client errors | Use approved service IDs/route templates and error categories |
| Configuration Watcher | Changed sources, management requests, auth failures | Audit notification runs and outcomes without logging credentials/payloads |
| Health integration | Pod lists, API client info, or dependency errors | Select indicators and detail levels per operational need |

Labels and annotations are not designed as Secret stores. Still, not being Secrets does not mean every piece of metadata belongs in broadly accessible logs.

If enabling DEBUG to inspect Watcher, check underlying HTTP library logs too. A high-level logger not printing bodies does not prove wire logging or interceptors aren't printing headers.

Refresh responses may include changed key names. Do not copy raw responses into every log or alert if recipients do not need those key names.

If you do not use features like API Secret reading, metadata-based discovery, or dynamic refresh, do not enable them just to get extra diagnostic data. Reducing unneeded integrations also reduces data surfaces to review and API permissions to manage.

## 10. Log Read Access Needs Clear Scope Too

Someone barred from reading Secrets via the Kubernetes API can still see their values if the application prints them into logs. Therefore, log read permission is an independent data access path.

In Kubernetes RBAC, `pods/log` is a subresource that can be granted separately from `pods`. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Do not bundle log read permissions across every namespace into a role meant to support a single application. If listing Pods is needed to select logs, evaluate that permission separately rather than granting broad wildcards.

Beyond cluster RBAC, review:

- Permissions of collectors, node agents, and log-holding volumes.
- Search authorization by service/environment in the central log store.
- Who can build dashboards, export logs, or share result links.
- Retention periods, replicas, caches, and export handling policies.
- Transport from agents to collectors and storage.

A dashboard hiding a column does not prove data was removed from the index or query API. Authorization must live at the data-access enforcement layer, not merely in the UI.

## 11. Practice Reviewing with Tagged Dummy Data

### 11.1. Preparing the Test Dataset

Use an isolated namespace and a test application. Create completely synthetic values, such as:

```text
LEAK_TEST_PASSWORD_7f2c
LEAK_TEST_TOKEN_9b41
LEAK_TEST_CONNECTION_2d86
LEAK_TEST_CUSTOM_FIELD_6a03
```

Place them across different paths: a dummy Secret, a property whose name does not contain "password", a test header, and a config value crafted to fail validation intentionally.

These markers are solely test-data identifiers. Never use real credentials to test whether leakage occurs.

Predefine what outputs are allowed to contain. Example:

| Output | Permitted Content in the Exercise |
|---|---|
| Config logs | Outcome, logical source, duration, correlation ID |
| Aggregate health and probes | Minimal status |
| Info for authorized callers | Only the `service` object with two approved fields |
| Error responses | Error code or generic message free of markers |
| Metric labels | Bounded outcome/dependency categories |

### 11.2. Triggering Both Normal and Error Paths

Review across phases:

1. Successful startup with valid configuration.
2. Startup failure due to type mismatch or missing required key.
3. Kubernetes API returning permission errors or timeouts in a simulated environment.
4. Dependency failing and health transitioning to DOWN.
5. Configuration changing, Watcher notifying, and application refreshing.
6. Unauthorized caller invoking management endpoints.
7. A Pod restart to inspect previous-process logs.

Errors should be simulated within controlled test boundaries. Never disrupt shared API servers or shared services just to generate test data.

Search for markers across messages, exceptions, MDC, HTTP responses, gateway/sidecar logs, log stores, and alerts. Also check encoded data or values nested inside JSON fields if the pipeline applies transformations.

### 11.3. Checking Responses and Access Control

Bash examples for practitioners; `ADMIN_URL` is the HTTPS management URL with proper trust configured:

```bash
curl --silent --show-error --include --cacert "$CA_CERT" "$ADMIN_URL/actuator/health"
curl --silent --show-error --include --cacert "$CA_CERT" "$ADMIN_URL/actuator/health/readiness"
curl --silent --show-error --include --cacert "$CA_CERT" "$ADMIN_URL/actuator/info"
curl --silent --show-error --include --cacert "$CA_CERT" --header "@$OPS_HEADER_FILE" "$ADMIN_URL/actuator/info"
```

The header file is prepared by a credential tool for a test identity; never copy real tokens into docs or shared output.

Expectations for the illustrative model:

- Health returns appropriate status without details, components, or markers.
- Info without valid credentials is rejected; valid tokens lacking scope are also rejected.
- Authorized info contains only the approved fields.
- `/actuator/health/db` or unlisted paths are not implicitly opened.
- `env`, `configprops`, and unneeded endpoints do not expose values externally.
- Health DOWN still reflects error status; never mask failures by turning every response into 200.

If infrastructure returns another status code, determine whether the response came from the gateway, Spring Security, or the endpoint. A 404 or 403 does not automatically prove all other access paths are blocked as well.

### 11.4. Collecting Bounded Logs

Example commands for a lab environment:

```bash
kubectl -n leak-lab logs <pod-name> -c order-service --since=15m --timestamps
kubectl -n leak-lab logs <pod-name> -c order-service --previous --timestamps
kubectl -n leak-lab logs <watcher-pod> -c configuration-watcher --since=15m --timestamps
```

`--previous` is meaningful only when the runtime still retains the corresponding prior container's logs. It does not replace checking data ingested into central storage.

When running search tools across collected test artifacts, prefer reporting filenames or match counts instead of printing full matching lines into a new channel:

```bash
rg -l -F -- "LEAK_TEST_PASSWORD_7f2c" "$REVIEW_DIR"
```

Finding no marker proves only that the marker was not observed in the selected dataset and test paths. Combine this with reviewing output schemas, emitting code, effective configuration, and remaining outputs.

### 11.5. Verifying Operational Usability After Data Reduction

After making adjustments, confirm:

- Kubelet can still call required probes.
- Readiness accurately reflects ability to serve.
- Authorized personnel can still classify errors and correlate events.
- Watcher still updates configuration via the authorized path.
- No other logger continues emitting raw records prior to filtering.
- Collectors and log stores still receive needed signals.

The goal is not making every output empty. A system stripped of diagnostic capability tempts operators to re-enable overly broad data dumps.

## 12. Responding When Sensitive Data Exposure Is Found

If a dummy marker appears, trace its path and fix it at the emission source first. For example: remove configuration `toString()` from logs, replace exception messages with error codes, or narrow contributors.

If real credentials are discovered in an operational environment:

1. Stop the source from emitting further data and restrict who can read affected outputs.
2. Assess the scope across logs, indexes, exports, alerts, and copies holding the data.
3. Revoke or rotate credentials following proper procedures; hiding screens does not invalidate credentials.
4. Preserve required evidence within a protected boundary and handle copies per policy.
5. Re-verify success, error, startup, and refresh paths after remediation.

Do not delete logs arbitrarily in ways that destroy investigation evidence, nor paste lines containing credentials into tickets to "illustrate the bug." Report using data category, location, timestamp, and sanitized examples.

## 13. Red Flags for the Next Review

| Signal | What to Examine |
|---|---|
| `show-details: always` or profile overrides | Who receives health components/details? |
| `management.info.git.mode: full` | Is there a real need to expose every Git field to that audience? |
| `info.*` referencing Environment values | Is the resolved data appropriate to publish? |
| Logging full config objects or ServiceInstances | What do `toString()` and metadata actually contain? |
| Root DEBUG/TRACE or HTTP wire logging | Are headers, bodies, or credentials entering logs? |
| Custom HealthIndicator returning exceptions | Is there a raw error leak via responses or logs? |
| Enabling `env`/`configprops` for debugging | Are scope, permissions, sanitization, and active window clear? |
| Dashboards with broad export buttons | Does data leave the original control boundary? |
| Logs putting user IDs, URLs, or request IDs into metric labels | Is there data leakage and cardinality explosion? |

A review succeeds when every published data field has a clear recipient and purpose; sensitive values do not appear in verified outputs; and operations teams can still track Pod health, integration errors, and configuration update outcomes using safe signals.
