# Configuring Sampling, Endpoints, and Credentials

## 1. Three Decisions That Must Be Separated When Deploying Telemetry

A Spring AI application can invoke models multiple times, retrieve RAG documents, call business tools, and span multiple services. When a user reports an inaccurate or slow answer, the team needs to know where that request traveled, which data was retrieved, what the tool returned, and how many turns the model executed.

To operate tracing safely, three independent layers must be designed:

1. **Sampling:** decides which traces/spans are recorded and exported, at what rate and under what rules.
2. **Endpoints:** specifies the exact host, port, path, and protocol for ingestion or scraping.
3. **Authentication/authorization:** determines who may send, read, and modify configuration, protecting transport with TLS/mTLS where appropriate.

These three layers solve different problems. A 10% sampling rate does not protect the contents of the 10% retained traces. A valid endpoint does not prove the client is authorized to push data. Having a bearer token does not make a wrong-protocol endpoint right.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, telemetry must support both quality evaluation and operations:

- **Relevance/factual correctness:** the evaluator compares answers against references and evidence.
- **RAG/tool correctness:** checks retrieved documents, permissions, and tool events.
- **Metrics/traces:** analyzes errors, latency, token usage, and call counts.
- **Cost:** calculated from actual usage and an effective rate card, never guessed from traces.

Traces help pinpoint the cause of a run; **traces do not replace evaluation results**. A FAIL verdict must still be persisted if the trace was dropped by sampling, provided the runner captured outputs, retrieved evidence, and tool events per the data contract.

### Learning Outcomes

After this lesson, learners will be able to:

- Distinguish trace sampling from Prometheus scrape intervals and metric aggregation.
- Choose head-based, parent-based, or tail-based sampling.
- Configure sampling rates for local, staging, and production.
- Distinguish OTLP/HTTP, OTLP/gRPC, Prometheus scrape, trace ingest, and query endpoints.
- Configure bearer tokens, basic authentication, TLS/mTLS, and endpoint authorization.
- Store secrets outside source code and verify effective configuration post-deployment.
- Test exporters, collectors, backends, and Grafana across success and failure scenarios.
- Link traces with `runId/caseId/attemptId` without creating high metric cardinality or leaking data.

## 2. Architecture and Trust Boundaries

A common tracing pipeline:

~~~mermaid
flowchart LR
    U["User / Evaluation runner"] --> APP["Spring Boot + Spring AI"]
    APP --> R["Retriever / vector store"]
    APP --> M["Chat model"]
    APP --> T["Tools / APIs"]
    APP --> BR["Micrometer Tracing bridge"]
    BR --> EX["OTLP exporter"]
    EX -->|TLS + auth| COL["Collector receiver"]
    COL --> PROC["Batch / filter / tail sampling"]
    PROC --> BE["Tempo / Jaeger / trace backend"]
    APP --> MET["Micrometer MeterRegistry"]
    MET --> ACT["Actuator Prometheus endpoint"]
    PROM["Prometheus"] -->|scrape + auth| ACT
    PROM --> GF["Grafana"]
    BE --> GF
    APP --> EV["Evaluator: reference + rubric"]
    EV --> RS["Evaluation result store"]
    RS --> GF
~~~

| Component | Role | Boundary to Protect |
|---|---|---|
| Spring AI application | Emits observations, meters, spans | Inputs, retrieved content, tool payloads, secrets |
| Micrometer/Tracing bridge | Creates and correlates observability data | Context propagation, attributes |
| OTLP exporter | Sends spans to a receiver | Egress, endpoint, TLS, credentials |
| Collector | Receives, filters, samples, forwards | Receiver auth, memory, queues, pipelines |
| Trace backend | Stores and queries traces | Ingest/query ports, RBAC, retention |
| Actuator | Exposes health/metrics per config | HTTP exposure, security chain |
| Prometheus | Scrapes and stores metrics | Scrape identity, target network, retention |
| Grafana | Queries and visualizes data sources | User auth, data source credentials, RBAC |
| Evaluation result store | Stores gold references, scores, trace references | Access control on gold labels and test data |

**Never share one URL across every component simply because they all deal with telemetry.** An app's Prometheus scrape endpoint differs from the Prometheus query API. Tempo's OTLP ingest endpoint differs from Tempo's query API. Grafana's UI is not a span receiver.

## 3. Sampling: What Gets Sampled?

**Trace sampling** determines whether a trace is recorded and exported. Sampling regulates span volume, exporter resources, network traffic, and backend costs.

| Strategy | When Decided? | Pros | Limitations |
|---|---|---|---|
| **Always-on** | Records every trace | Never misses traces at the sampler | High storage, CPU, and cost; can still drop if exporter/backend overloads |
| **Always-off** | Records no traces | Near-zero trace overhead | Cannot inspect individual requests via traces |
| **Probability/ratio** | Selects traces by probability | Easy to configure, relatively steady by traffic | May miss rare failures |
| **Parent-based** | Children follow parent's decision | Preserves coherent cross-service traces | Depends on propagation and upstream decision |
| **Tail-based** | Decides after receiving a trace's spans | Can prioritize error/slow traces | Requires stateful Collector, trace routing, and higher resources |

Spring Boot tracing typically configures probability via `management.tracing.sampling.probability` in the range `0.0`–`1.0`. Current Spring Boot documentation describes a 10% default for tracing to avoid overwhelming backends; always check the default for your exact version.

### Do Not Confuse Sampling with Metrics Scraping

| Mechanism | Applies To | Meaning |
|---|---|---|
| Trace sampling | Traces/spans | Which requests retain execution traces |
| Prometheus scrape interval | Metrics | How often Prometheus polls the endpoint |
| Histogram buckets | Metrics | How duration distributions are aggregated |
| Log sampling/filtering | Logs | Selecting or filtering log events |
| Evaluation case selection | Dataset | Choosing test scenarios; not telemetry sampling |

Lowering trace sampling does not proportionally reduce metric counters. Prometheus still scrapes instrumented meters even when the corresponding trace is unsampled.

### When Is High Sampling Needed?

- **Local:** 100% can be used with synthetic data and light load to view all spans.
- **Staging:** increase rates for critical regression cases and propagation checks.
- **Production:** size rates by traffic, risk, budget, retention, and diagnostic needs; optionally use tail sampling to prioritize errors/slow calls.

Never copy `1.0` from local to production without calculating spans/sec and storage cost.

## 4. Head-Based and Parent-Based Sampling

**Head-based sampling** decides early when a trace starts. If the trace is dropped, subsequent spans are typically neither recorded nor exported under that decision. This cuts overhead upfront, though it cannot know yet whether the request will fail or time out.

**Parent-based sampling** keeps downstream services aligned with the parent trace's sampling decision. For example, Service A starts a sampled trace and calls Service B; Service B extracts the context and continues the trace. If B rolled its own dice independently, the distributed trace would fragment.

### Probability Configuration for Spring Boot 3.5

Example `application-local.yml`:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
      transport: http
      timeout: 10s
~~~

`1.0` fits only local development or controlled tests. The exporter properties in this example belong to Spring Boot 3.5; do not copy them verbatim to Boot 4.x.

Production example:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
~~~

`0.10` is merely an illustrative starting point. Final rates must reflect request volume, spans per request, error criticality, and backend capacity. When varying sampling across services, ensure parent context and propagation remain consistent.

### Explicit Sampler Configuration in Spring Boot 4.x

Spring Boot 4.x exposes OpenTelemetry sampler selection via `management.opentelemetry.tracing.sampler` alongside `management.tracing.sampling.probability`. Options documented in the 4.0 line include:

| Sampler | Behavior |
|---|---|
| `always-on` | Sample every trace |
| `always-off` | Sample no traces |
| `trace-id-ratio` | Select by trace ID ratio |
| `parent-based-always-on` | Follow parent; if root, sample |
| `parent-based-always-off` | Follow parent; if root, drop |
| `parent-based-trace-id-ratio` | Follow parent; if root, select by ratio |

Example specific to **Spring Boot 4.0**:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

Verify property and sampler names in the metadata of your exact Boot version. Never mix Boot 4.x samplers/properties with Boot 3.5 dependencies/exporters.

## 5. Tail-Based Sampling: Deciding After Seeing the Trace Outcome

Head sampling cannot know at trace start whether a request will succeed or time out. **Tail sampling** moves the decision to the Collector after spans arrive, enabling selection by:

- Traces containing an error-status span.
- Traces exceeding a latency threshold.
- Traces belonging to critical services/operations.
- A baseline percentage of normal traces for trend visibility.

### Mandatory Prerequisites

1. Upstream apps must send the required spans to the Collector; if head sampling dropped a trace, the Collector cannot recover unsent spans.
2. All spans of a given trace must reach the **same tail-sampling processor instance** within the trace wait window.
3. The Collector must have sufficient memory/CPU and wait time to buffer late-arriving spans.
4. Policy rules must evaluate the assembled trace, not just a lone span.
5. Monitor dropped traces, buffer pressure, and sampling decisions.

### Tail-Sampling Processor Example

The following is an **illustrative configuration snippet** for a Collector distribution bundling the `tail_sampling` processor:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  tail_sampling:
    decision_wait: 10s
    num_traces: 20000
    expected_new_traces_per_sec: 500
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 2000
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch: {}
~~~

`10s`, `2000ms`, `5%`, and buffer limits are illustrative only; size them to your traffic and processor version. In a traces pipeline, the usual order is OTLP receiver → memory limiter → tail sampling → batch → exporter. Placing tail sampling after batching or lacking consistent trace routing yields unexpected results.

### Why Not Head-Sample 10% and Tail-Sample Errors Together?

If the head sampler forwards only 10% of traces, 90% never reach the Collector. The tail sampler can only pick from the 10% it receives; it cannot rescue errors dropped upstream.

If the goal is **keeping all error traces**, upstream must send enough traces to the tail-sampling tier (e.g., 100% upstream within calculated load) or use an architecture designed for it. That costs substantial resources; calculate capacity and load-test beforehand.

### Tail Sampling Across Multiple Collectors

A trace fractures if a load balancer scatters its spans across different Collectors. Distributed tail sampling requires trace-ID-aware routing (or a supporting architecture) to keep all spans of a trace on the same processor. Do not simply scale replicas and assume tail sampling stays accurate.
## 6. Choosing Endpoints: Pinpointing Where to Send, Scrape, and Query

| Component | Example Address | Used For |
|---|---|---|
| Spring Boot Actuator | `http://app:8080/actuator/prometheus` | Prometheus metric scraping |
| Prometheus server | `http://prometheus:9090` | Prometheus query API for Grafana |
| OTLP/HTTP receiver | `http://collector:4318/v1/traces` | App sending traces |
| OTLP/gRPC receiver | `collector:4317` | App sending traces over gRPC |
| OTLP HTTP metrics receiver | `http://collector:4318/v1/metrics` | App sending metrics via OTLP |
| Tempo OTLP ingest | Often `tempo:4318` when receiver enabled | Collector sending spans to Tempo |
| Tempo query API | Often `http://tempo:3200` | Grafana querying traces |
| Grafana UI | `http://grafana:3000` | Operators viewing dashboards |
| Zipkin ingest | e.g., `http://zipkin:9411/api/v2/spans` | Reporter sending spans via Zipkin API |

Ports are common conventions and may vary. Actual endpoints must come from your deployment configuration and enabled receivers.

### OTLP/HTTP vs. OTLP/gRPC

| Protocol | Standard Port | Endpoint Format |
|---|---:|---|
| OTLP/HTTP | 4318 | Includes signal path like `/v1/traces` or `/v1/metrics` |
| OTLP/gRPC | 4317 | Uses gRPC exporter/channel; does not append REST-style HTTP paths |

A **base endpoint** like `http://collector:4318` may have the signal path appended automatically by the framework. A **signal-specific endpoint** like `http://collector:4318/v1/traces` is usually used verbatim. Check property semantics to avoid `/v1/traces/v1/traces` or missing paths.

### Ingest Endpoints Differ from Query Endpoints

- App sends spans to the OTLP receiver.
- Collector sends spans to the trace backend ingest receiver.
- Grafana queries the trace backend via its query API.

Never send spans to the Grafana UI, and never configure Tempo's ingest port as a Grafana data source if that port does not serve the query API.

## 7. Endpoint and Auth Configuration for Spring Boot 3.5

The following example targets **Spring Boot 3.5** using Micrometer Tracing with the OpenTelemetry bridge:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

Example `application-prod.yml`:

~~~yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: https://otel-gateway.internal:4318/v1/traces
      transport: http
      timeout: 10s
      headers:
        Authorization: "Bearer REPLACE_WITH_SECRET_FROM_SECRET_STORE"
~~~

`management.otlp.tracing.endpoint`, `transport`, `timeout`, and `headers.*` belong to Spring Boot 3.5 configuration. The header illustrates a bearer token; `REPLACE_WITH_SECRET_FROM_SECRET_STORE` is a placeholder to be replaced via runtime secret injection, never used as a real credential.

**Never commit real tokens to Git**, log them, or expose full environments via Actuator. If a secret is missing, deployment should fail per the application's secret policy rather than substituting a plausible-looking dummy token.

### Zipkin Configuration with Brave on Boot 3.5

If the system uses Brave + Zipkin instead of OTel/OTLP:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-brave'
    runtimeOnly 'io.zipkin.reporter2:zipkin-reporter-brave'
}
~~~

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  zipkin:
    tracing:
      endpoint: http://zipkin:9411/api/v2/spans
~~~

This is an alternative branch—never combine both OTel and Brave bridges into one setup arbitrarily. When a Zipkin endpoint requires auth, use reporter/proxy/network security features supported by your version rather than assuming OTLP header properties apply to Zipkin.

## 8. Endpoint and Auth Configuration for Spring Boot 4.0

Spring Boot 4.0 provides a dedicated OpenTelemetry starter. For 4.0 configuration, example dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

Example `application-prod.yml`:

~~~yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  tracing:
    sampling:
      probability: 0.10
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: https://otel-gateway.internal:4318/v1/traces
          headers:
            Authorization: "Bearer REPLACE_WITH_SECRET_FROM_SECRET_STORE"
          timeout: 10s
~~~

The signal-specific trace properties here use `management.opentelemetry.tracing.export.otlp.*`, differing from Boot 3.5. Spring Boot 4.0 also offers shared `management.opentelemetry.otlp.*` properties for endpoint/headers/compression across signals, where signal-specific settings take precedence when specified. Read version-specific metadata before choosing shared vs. signal-specific config.

### Shared OTLP Endpoint and Headers in Boot 4.0

Shared configuration example:

~~~yaml
management:
  opentelemetry:
    otlp:
      endpoint: https://otel-gateway.internal:4318
      compression: gzip
      headers:
        Authorization: "Bearer REPLACE_WITH_SECRET_FROM_SECRET_STORE"
~~~

For OTLP/HTTP, when using a **common base endpoint** under Spring Boot 4.0 semantics, the framework appends signal paths like `v1/traces`, `v1/metrics`, or `v1/logs`. When using a signal-specific endpoint, specify the full path. Never declare conflicting endpoints and guess which wins.

Do not assume the OpenTelemetry starter automatically exports all metrics/logs. Tracing, metrics registries, and log exporters still depend on their respective pipelines and prerequisites. Verify each signal individually.

## 9. Securing the Prometheus Scrape Endpoint

Prometheus pulls metrics from the application's Actuator endpoint. Example scrape configuration with **Basic Authentication** and TLS:

~~~yaml
scrape_configs:
  - job_name: spring-ai
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    scheme: https
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/scrape-password
    tls_config:
      ca_file: /etc/prometheus/certs/ca.crt
      server_name: spring-ai.internal
      insecure_skip_verify: false
    static_configs:
      - targets: ["spring-ai.internal:8443"]
~~~

This illustrates the **Prometheus scraper** side. The application must still configure a `SecurityFilterChain` or proxy/gateway accepting that identity, while Actuator exposes only required endpoints like `health,metrics,prometheus`. Secret file paths are illustrative and must be mounted securely.

If using bearer tokens, Prometheus also supports version-appropriate `authorization`/`credentials_file` settings; choose one infrastructure-supported mechanism and keep secrets out of repositories. Basic auth is only safe over TLS or a trusted, protected network.

### Do Not Confuse Scrape Auth with Grafana Auth

Two separate connections exist:

1. Prometheus → Actuator: the scraper identity accepted by the application.
2. Grafana → Prometheus: Grafana uses permissions for Prometheus's query API.

A scraper credential is not automatically a Grafana credential. Manage both identities and least-privilege permissions separately.

## 10. Securing Actuator with Spring Security

If the application uses Spring Security, explicitly declare which endpoints are public and which require operational roles.

Illustrative example for a **Servlet application sharing the management and application port**, using Spring Security 6:

~~~java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ActuatorSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorChain(HttpSecurity http) throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .anyRequest().hasRole("OPS"))
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**This is not a complete production configuration.** An identity provider/user store must grant the `OPS` role; Basic auth must be wrapped in TLS; WebFlux apps require reactive security configuration. If the management server runs on a separate port, test security contexts and matchers against that exact topology.

Once you define a custom `SecurityFilterChain`, do not assume Actuator auto-configured security still applies unchanged. Verify with real requests:

| Client | Endpoint | Expected Outcome |
|---|---|---|
| No credentials | `/actuator/metrics` | 401 or rejected by proxy |
| Credentials lacking `OPS` role | `/actuator/metrics` | 403 |
| Scraper with proper role | `/actuator/prometheus` | 200 with exposition |
| Authorized probe | `/actuator/health` | Minimal response |
| End user | `/actuator/env`, `heapdump` | Access denied |

Never resolve 401/403 errors by exposing every endpoint or disabling security.

## 11. Securing the Collector Receiver and OTLP Exporter

A Collector often sits at the boundary between many applications and trace backends. Protect all three surfaces:

- **Receiver:** who is permitted to send telemetry into the Collector?
- **Exporter:** which backends is the Collector permitted to ship to?
- **Admin/telemetry endpoints:** who can read internal health, metrics, and configuration?

### Bearer Token Receiver Example in Collector

The snippet below illustrates a bearer-token auth extension in a Collector distribution bundling that component:

~~~yaml
extensions:
  bearertokenauth/server:
    scheme: "Bearer"
    token: "REPLACE_WITH_SECRET_INJECTED_AT_RUNTIME"

receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318
        auth:
          authenticator: bearertokenauth/server

processors:
  batch: {}

exporters:
  otlp_http/backend:
    endpoint: https://trace-backend.internal

service:
  extensions: [bearertokenauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/backend]
~~~

Component names, fields, and auth support depend on Collector distribution/version. `bearertokenauth` may require the contrib distribution or equivalent extension; verify it exists in your binary. Inject tokens via a secret mechanism rather than hardcoding. `127.0.0.1` applies when clients share the network namespace; across containers, bind properly and restrict source networks.

### Client Sending Bearer Tokens

In Spring Boot 3.5, OTLP tracing accepts custom HTTP headers via `management.otlp.tracing.headers.*`; Boot 4.0 uses signal-specific `management.opentelemetry.tracing.export.otlp.headers.*` or shared OTLP headers. Inject via secret variables:

~~~yaml
# Spring Boot 3.5 illustration
management:
  otlp:
    tracing:
      headers:
        Authorization: "Bearer REPLACE_WITH_SECRET_FROM_SECRET_STORE"
~~~

Never place tokens in span attributes, baggage, logs, or dashboards. When using mTLS, configure certificates/keys/trust stores per exporter/proxy support; never assume an HTTPS URL alone enables client certificates.

### TLS and mTLS

| Mechanism | Meaning | When Appropriate |
|---|---|---|
| Server-side TLS | Encrypts connection and verifies server | App → collector across a network |
| mTLS | Both client and server verify certificates | Service-to-service communication with machine identity |
| Bearer token | Credential in HTTP `Authorization` header | Receiver API using token auth |
| Basic auth | Username/password over HTTP auth | Scrapes or supported backends, always over protected transport |
| Network policy | Restricts source/destination connectivity | Isolating receivers, Actuator, and query APIs |

TLS/mTLS does not replace application-layer authorization. A client holding a valid certificate still needs permission for the target endpoint or tenant.

## 12. Managing Endpoints and Secrets via Environment

Separate **non-sensitive configuration** from **secrets**:

| Value | Safe in Config/Version Control? | Appropriate Location |
|---|---|---|
| Service name | Yes, if approved | Application config |
| Sampling probability | Yes, per profile and review | Profile/ConfigMap |
| Internal OTLP endpoint | Usually yes, if free of credentials | ConfigMap / secret-free deployment config |
| Bearer token/API key | No | Secret manager / Kubernetes Secret / Vault |
| Client private key | No | Protected secret store / volume mount |
| Public CA certificate | Policy-dependent | Trust bundle / secret / config mount |
| Prometheus scrape password | No | Secret file or credential provider |
| Grafana data source password/token | No | Secure provisioning / environment secret |

### Environment Variable Example

~~~text
TRACE_SAMPLING_PROBABILITY=0.10
OTLP_TRACES_ENDPOINT=https://otel-gateway.internal:4318/v1/traces
OTLP_TRACES_TOKEN=<inject-from-secret-store>
~~~

These are example variable names illustrating separation; the app only reads variables mapped via property placeholders or environment bindings. Never store real token values in docs, Git, tickets, or shell history.

### Local and Production Must Differ

~~~yaml
# application-local.yml: uses synthetic data and a local receiver
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

~~~yaml
# application-prod.yml: internal endpoint and secret injection
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: https://otel-gateway.internal:4318/v1/traces
      headers:
        Authorization: "Bearer REPLACE_WITH_SECRET_FROM_SECRET_STORE"
      timeout: 10s
~~~

Both examples target **Boot 3.5**. Production should never fall back to a `localhost` endpoint if an endpoint variable is missing; enforce fail-fast validation. For Boot 4.x, substitute the matching property namespace.
## 13. Securing Grafana and Data Source Credentials

Grafana separates at least two privilege tiers:

1. **Dashboard viewers:** read authorized panels without default rights to administer data sources.
2. **Administrators / observability team:** manage data sources, credentials, provisioning, and dashboards.

### Data Source URLs and Credentials

| Data Source | Example URL | Credential |
|---|---|---|
| Prometheus | `http://prometheus:9090` | Service identity / query token if required by backend |
| Tempo | `http://tempo:3200` | Query credential per backend/proxy |

These are query URLs, not ingest endpoints. Configure credentials via secure settings, provisioning secrets, or a secret manager. Avoid plaintext passwords/tokens inside dashboard JSON, public data source YAML, or Git.

### Security Principles

- Enable Grafana user authentication and enforce team/role permissions.
- Grant trace-viewing rights containing sensitive data only to engineers who need them for diagnostics.
- Never share admin accounts between data sources and human viewers.
- Protect provisioning secrets, API keys, and session secrets.
- Restrict network access to Grafana, Prometheus, and Tempo query endpoints.
- Maintain auditing and retention for data source and permission changes.

A broadly shared dashboard can expose labels/attributes even when Actuator is locked down. Verify both **backend query permissions** and **Grafana viewing permissions**.

## 14. Endpoints and Authentication: Test Matrix

Do not verify solely with a single 200 response. Test both valid and invalid clients:

| Client | Target | Expected Result | If Different |
|---|---|---|---|
| Authenticated Prometheus | Actuator Prometheus | 200 + metric exposition | Check TLS/auth/path/exposure |
| Unauthenticated Prometheus | Actuator Prometheus | 401/403 or network deny | If 200, endpoint is exposed too broadly |
| Spring AI app with valid OTLP token | Collector receiver | Accepted per protocol | Check token, path, protocol, clock/TLS |
| App with invalid token | Collector receiver | 401/403 | If accepted, auth is not enforced |
| Grafana service identity | Prometheus query API | Queries data per permissions | Check data source credentials/URL |
| Grafana service identity | Tempo query API | Finds traces within retention | Check query endpoint/RBAC |
| Unauthorized user | Tempo query API | Denied per policy | Check proxy and tenant isolation |
| End user | Actuator `env`/`heapdump` | Denied | Narrow exposure and inspect security |

Some proxies return 404 instead of 401/403 to conceal endpoint existence. Evaluate against your **defined security policy**, not just the specific HTTP status code.

### Common TLS Errors

- Expired certificate or hostname mismatch against SAN.
- App missing the CA trust bundle.
- Collector requires a client certificate that the app does not present.
- Proxy terminates TLS, yet upstream app/collector expects another TLS hop.
- Container clock skew makes certificates appear not yet valid or expired.

Never use `insecure_skip_verify=true` as a permanent fix. Configure proper trust chains and hostnames.

## 15. Wrong Endpoints, Timeouts, and Backpressure

Telemetry must never hang main AI requests indefinitely. Exporters require bounded timeouts, batches, and queues.

| Symptom | Likely Cause | Resolution |
|---|---|---|
| HTTP 404 | Wrong path/base URL or unrouted receiver | Distinguish common vs. signal-specific endpoints |
| HTTP 401/403 | Invalid token/role | Re-provision identity via secret store |
| HTTP 429 | Receiver rate limit | Tune throughput, batching, queues, or quotas |
| HTTP 500/503 | Collector/backend error or overload | Inspect pipelines, capacity, retries |
| TLS handshake failure | Wrong trust/cert/protocol | Check CA, SAN, expiry, mTLS |
| Connection refused | Wrong host/port/network or receiver down | Check service DNS and listener |
| Export timeout | Slow network/backend | Set bounded timeouts/queues; monitor drops |
| Queue full | Exporter/collector falling behind | Scale/limit, adjust batching and sampling |

### Application Protection Principles

- Set finite exporter timeouts.
- Bound queue and batch sizes to prevent unbounded memory growth.
- Monitor export failures and dropped spans.
- Never retry synchronously and indefinitely on user request threads.
- Configure appropriate circuit/backpressure controls so telemetry outages do not crash the app.
- Alert when observability pipelines lose data so empty dashboards are not mistaken for zero errors.

Exact properties for queue size, batch size, schedule delay, and exporter timeouts vary across Spring Boot/OTel versions. Use official property metadata rather than copying from another release.

## 16. Protecting Data Inside Spring AI Traces

An AI trace can carry sensitive content in several places:

| Location | Example | Rule |
|---|---|---|
| HTTP request | User message, headers | Never record `Authorization`/`Cookie`; avoid raw body capture |
| Model observation | Prompt, completion, model metadata | Enable content capture only with clear purpose and access control |
| RAG retriever | Internal docs, retrieved chunks | Prefer source ID/version; limit full text |
| Tool call | Arguments, responses, customer/order data | Record tool name, outcome, duration, and normalized error codes |
| Baggage | Cross-service metadata | Never carry secrets, PII, or unneeded transaction IDs |
| Exceptions | Stack traces/messages containing URLs or tokens | Filter/redact before export |
| Collector debug | Span contents printed to stdout | Local synthetic data only |

Do not assume every Spring AI version shares identical properties to toggle prompt/completion capture. Check version-specific properties and **verify real payloads** at the Collector/backend. Keep gold answers and evaluator references out of runtime traces unless strictly justified.

### Sampling Does Not Replace Redaction

If a trace is sampled, sensitive content can still appear inside retained traces. Dropping sampling from 100% to 10% only reduces volume; it does not sanitize retained records.

### Trace IDs Are Not Credentials

Trace IDs and `traceparent` are correlation metadata, not proof that a caller is authorized to read an order. Never use a trace ID in place of an access token, and never stuff auth tokens into baggage.

## 17. Combining Sampling with RAG and Tool-Calling Evaluation

Suppose an evaluation suite has 100 cases:

- 40 standard RAG cases.
- 20 cases lacking evidence.
- 20 boundary cases on policy conditions.
- 20 tool-calling cases, including hard gates on permissions and side effects.

In staging, high sampling helps investigate every regression. Production can use lower probabilities plus tail sampling prioritizing error/slow traces. However:

| Data | How Retained | Should It Depend on Trace Sampling? |
|---|---|---|
| Evaluation PASS/FAIL | Result store for every case/attempt | **No** |
| Benchmark tool events and fixture state | Recorded per case by runner | **No** |
| Gold references/rubrics | Permissioned evaluator store | **No** |
| Aggregate metrics | Metrics registry/backend | Independent of trace sampling |
| Detailed traces | Subject to sampling/retention policy | Yes |
| Raw prompts/completions | Only when genuinely needed and authorized | Should not be captured by default |

### Example Linking a FAIL Case

~~~yaml
evaluationResult:
  runId: eval-prompt-b-2026-11-27
  caseId: return-missing-delivery-time-014
  attemptId: 2
  datasetVersion: "1.4.0"
  rubricVersion: "rubric-v3"
  result:
    factualCorrectness: 0.0
    noUnsupportedClaim: false
    hardGatePassed: true
  observability:
    traceId: "opaque-trace-id-if-sampled"
    latencyMs: 2480
    inputTokens: null
    outputTokens: null
    estimatedCost: null
~~~

Schema and values are illustrative only. `null` indicates missing reliable usage/pricing sources. Even if the trace was not saved, the result still records FAIL and minimal policy-compliant tool/retrieval events.

### Never Put Individual `caseId`s into Metric Labels

To track FAIL counts, use aggregate metrics such as `task_type=rag`, `severity=P1`, and `outcome=fail`. Never use unique per-case `caseId` values as Prometheus labels. Store detailed links in a permissioned result store and trace IDs.
## 18. Reference Configuration Across Three Environments

| Environment | Sampling | Endpoint | Authentication |
|---|---|---|---|
| Local | `1.0` with synthetic data | Local OTLP/HTTP Collector | May omit token on isolated local loopback |
| Staging | Higher than production per QA needs | Staging Collector and staging Prometheus | Test tokens, TLS matching topology |
| Production | Budget/risk-driven; optional tail sampling | Internal Collector/receiver, separate Prometheus scrape | TLS/mTLS, bearer/basic auth, secret store, RBAC |

### Configuration Items to Version

- Spring Boot/Spring AI/Micrometer/OTel versions.
- Sampling probability and sampler type.
- OTLP protocol, base endpoint, or signal-specific endpoint.
- Timeouts, queues, batch sizes, and export intervals.
- Receiver auth mode, CA trust, and identity name (never the secret value).
- Prometheus scrape path, TLS/auth, and interval.
- Collector receivers/processors/exporters and routing.
- Trace backend ingest/query endpoints.
- Retention, privacy filters, and RBAC.

When rotating endpoints or tokens, roll out in a rollback-safe manner. If an old token is revoked before apps adopt the new credential, exporters stop shipping; plan overlap/rotation windows per your organization's identity mechanism.

## 19. End-to-End Verification Procedure

Use synthetic requests and step cleanly through each layer:

1. **Version preflight:** confirm Spring Boot version and property namespace match.
2. **Sampler:** send a test request and verify the intended sampling rate.
3. **Endpoint:** check hostname, port, protocol, path, DNS, and network namespace.
4. **Authentication:** test valid and invalid credentials; confirm the receiver rejects bad tokens.
5. **TLS:** verify certificate chain, SANs, expiry, and client certs if using mTLS.
6. **Exporter:** inspect export errors, timeouts, and queue/drop metrics.
7. **Collector:** confirm the receiver ingests traces and the right pipeline is enabled.
8. **Tail sampler:** if used, confirm all spans of a trace reach the same processor instance.
9. **Backend:** verify traces are stored and queryable.
10. **Grafana:** confirm data sources use query endpoints, not ingest endpoints.
11. **Evaluation:** run RAG/tool cases, grade against references, and store trace IDs when available.
12. **Privacy:** verify raw prompts, PII, secrets, headers, and tool payloads are redacted/excluded.
13. **Failure tests:** test wrong endpoints, bad tokens, and paused receivers, ensuring the app never hangs indefinitely.

### Test Outcome Matrix

| Scenario | Expected Observation |
|---|---|
| Valid endpoint, valid token | Export succeeds and trace is queryable in backend |
| Valid endpoint, invalid token | Receiver rejects; export failure recorded |
| Wrong endpoint path | HTTP error; verify signal-specific endpoint |
| Sending gRPC to HTTP port | Connection/protocol failure; cannot be fixed by changing path |
| Invalid TLS certificate | Handshake failure |
| Collector disconnected | Bounded export retry/queue; app continues serving as designed |
| Trace head-sampled out | No backend trace; metrics and evaluation results remain intact |
| Trace kept by tail sampler on error | Full trace present in backend if pipeline/routing align |
| User lacks Tempo read permission | Query blocked |
| Tool case violates hard gate while trace sampled out | Evaluation still FAILs from tool events/fixture state |

## 20. Troubleshooting Common Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No traces in backend | Dropped by sampling, exporter disabled, wrong endpoint | Check sampler → exporter → receiver → backend |
| HTTP trace exists, model/tool spans missing | Missing instrumentation or broken context | Check Spring AI version and client builders |
| Trace breaks across services | Propagation headers not injected/extracted | Check W3C/B3 and proxies |
| OTLP returns 401 | Missing/wrong bearer token | Check secret injection and header name |
| OTLP returns 403 | Valid auth lacking permission | Check authorization/tenant rules |
| OTLP returns 404 | Wrong path, base URL, or disabled receiver | Check `/v1/traces` and signal-specific config |
| OTLP returns 415/400 | Wrong payload/protocol/content type | Check HTTP vs. gRPC, exporter and receiver versions |
| OTLP returns 429 | Receiver rate limiting | Adjust batching, capacity, quotas |
| TLS handshake error | Wrong CA/SAN/expiry/mTLS | Check certificates and trust stores |
| Collector receives traces, backend lacks them | Wrong exporter/pipeline/backend auth | Check traces pipeline and backend ingest |
| Grafana finds no traces | Wrong query URL, retention, or time range | Use query API; verify backend storage |
| Tail sampling drops error traces | Trace never reached collector, status not `ERROR`, bad policy | Check upstream sampling, routing, span status |
| Tail sampling keeps incomplete traces | Spans of one trace hit different collectors | Route by trace ID |
| Queue full, spans dropped | Slow backend or under-provisioned capacity | Size capacity, queues/batches, sampling, and alerts |
| App slows down on exporter errors | Synchronous export / huge timeout | Use finite timeouts and async export |
| Metric p95 mismatches trace durations | Scope differences or sampled-trace bias | Use histograms for distributions, traces for explanation |
| Secrets appear in traces | Raw capture/headers/baggage | Stop capture, redact, remediate stored records |

## 21. Practical Exercise: Sampling and Credentials for a RAG Assistant

Suppose a Spring AI service:

- Receives return-policy questions.
- Retrieves RAG documents from an internal index.
- Calls a read-only `get_order_status` tool.
- Ships traces to a staging Collector, then to Tempo.
- Exposes Actuator metrics for Prometheus scraping.
- Uses Grafana to query Prometheus and Tempo.

**Tasks:**

1. Choose 100% sampling locally with synthetic data and a lower rate in production; explain the trade-offs.
2. Write OTLP/HTTP endpoint config with the exact signal path.
3. Configure a bearer token for app → Collector sourced from a secret store.
4. Protect Actuator with Spring Security or network policies so only the scraper reads the Prometheus endpoint.
5. Configure Prometheus scraping using TLS and a credentials file.
6. Point the Collector at Tempo's ingest endpoint and Grafana at Tempo's query endpoint.
7. If all error traces must be retained, design tail sampling with trace-ID routing.
8. Create one `NOT_FOUND` tool case and one hallucination case when a timestamp is missing.
9. Ensure evaluation results persist even when traces are sampled out.
10. Verify trace attributes contain no raw user messages, real order IDs, `Authorization` headers, or API keys.
11. Simulate an invalid token, wrong endpoint, and Collector outage; record HTTP/export outcomes.
12. Run prompt A/B on the same dataset/rubric; review quality, p95 latency, token usage, and verifiable cost.

### Self-Check Questions

**Question 1:** Does cutting sampling from 100% to 10% make traces safer?

**No.** It reduces volume, not the sensitivity of retained trace contents.

**Question 2:** Can a Collector tail sampler rescue errors from a trace dropped by the app's head sampler?

**No.** The Collector cannot restore spans that were never sent.

**Question 3:** Which standard port and traces signal path does OTLP/HTTP use?

**4318**, typically `/v1/traces`; OTLP/gRPC conventionally uses 4317 with a gRPC exporter.

**Question 4:** The app sends a valid bearer token yet receives 403. What are likely causes?

The identity authenticated successfully but lacks permissions/tenant access; check authorization policies.

**Question 5:** No trace appears, yet the evaluator recorded an unauthorized tool call. Should FAIL be changed to PASS?

**No.** Hard gates rely on persisted tool events/state; traces only assist investigation.

## 22. Pre-Production Deployment Checklist

- [ ] Separated sampling, endpoint, and authentication decisions.
- [ ] Trace sampling is not confused with metrics scrape intervals or evaluation case selection.
- [ ] Sampling rate aligns with traffic, risk, retention, and budget.
- [ ] When using tail sampling, upstream sends complete spans and spans of each trace route consistently.
- [ ] Biased sampled traces are never used instead of aggregate metric distributions for p95.
- [ ] Endpoints cleanly separate OTLP/HTTP, OTLP/gRPC, Prometheus scrape, Tempo/Jaeger ingest, and query APIs.
- [ ] Boot 3.5 and Boot 4.x use version-matched dependencies/properties without mixing namespaces.
- [ ] Endpoints enforce TLS and authentication across untrusted networks.
- [ ] Bearer/basic credentials, private keys, and passwords never appear in Git or logs.
- [ ] Collector receivers enforce authentication, network ACLs, and signal-specific pipelines.
- [ ] Prometheus scraper uses least-privilege identity/permissions; Actuator exposure is minimized.
- [ ] Grafana data sources use query APIs and provision credentials securely.
- [ ] `SecurityFilterChain`, mTLS, TLS trust, and RBAC are verified with both valid and invalid clients.
- [ ] Exporters enforce finite timeouts, bounded batches/queues, and metrics tracking dropped/failed exports.
- [ ] Raw prompts, PII, API keys, sensitive tool payloads, and secrets are excluded from spans/tags/baggage.
- [ ] Metric labels stay low-cardinality; trace/case IDs live in appropriate query stores.
- [ ] Evaluation results, hard gates, and tool events persist independently of sampling.
- [ ] Token usage and estimated costs rely solely on verified measurements/rate cards.
- [ ] Smoke tests cover endpoints, auth, trace storage/query, and rollback/credential-rotation plans.

### Official Version-Matched Documentation

- Spring Boot 3.5 Tracing: https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html
- Spring Boot 3.5 Application Properties: https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html
- Spring Boot 4.0 Tracing: https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html
- Spring Boot 4.0 Observability and OTLP: https://docs.spring.io/spring-boot/4.0/reference/actuator/observability.html
- OpenTelemetry Collector configuration: https://opentelemetry.io/docs/collector/configuration/
- OpenTelemetry tail sampling processor: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor

**Conclusion:** Sampling controls trace volume, endpoints specify exact destinations for sending, receiving, and querying, and authentication plus TLS govern who is authorized to exchange data. Configure and verify all three layers independently. Combined with metrics, trace storage, and provenance-backed evaluation results, Spring AI teams can investigate RAG/tool failures, monitor tokens/cost/latency, and compare versions without turning telemetry into a data-leak vector or operational liability.
