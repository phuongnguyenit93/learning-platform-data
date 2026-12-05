# Enabling Actuator and Selecting Essential Management Endpoints

## 1. What Problems Does Actuator Solve in a Spring AI Application?

A Spring AI application may work well in a test environment, yet exhibit hard-to-diagnose symptoms in production: response times increase after switching models, RAG returns irrelevant document chunks, the tool that reads order status repeatedly times out, token counts spike abnormally, or accuracy degrades after each prompt revision.

To distinguish between infrastructure, model, retriever, and tool failures, the development team needs **telemetry**: measurement and monitoring data for system operations. The three common signals are:

| Signal | Question Answered | Example in Spring AI |
|---|---|---|
| **Metrics** | Over a time window, how many times and how fast/slow? | HTTP error rate, p95 latency, model/tool call counts, token counts if instrumented |
| **Traces** | Which steps did a specific request pass through, and where was time spent? | HTTP → retriever → model → tool → model |
| **Logs** | What events occurred, and what did the application report? | API timeout, exception when parsing tool response |

**Spring Boot Actuator** provides management endpoints and integrates with Micrometer to inspect health, view metrics, and connect to monitoring systems. In the **Telemetry Configuration** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, this lesson focuses on **enabling Actuator** and **exposing only the endpoints that are truly necessary**.

This is not an AI quality evaluation suite. The `/actuator/health` endpoint can report `UP` even when the model produces factually incorrect answers. To evaluate relevance, factual correctness, RAG grounding, or tool calling behavior, you still need test cases, reference labels, rubrics, and application traces.

### After This Lesson, Learners Will Be Able To

- Add Actuator and Prometheus registry dependencies to a Spring Boot project using Spring AI.
- Understand the difference between an endpoint being **created**, **exposed over HTTP**, and **authorized for access**.
- Choose `health`, `info`, `metrics`, and `prometheus` according to the environment.
- Design meaningful liveness/readiness probes that avoid continuous pod restarts when an LLM provider fails.
- Verify endpoints via HTTP and identify the root cause when encountering 404/401/403/503.
- Secure management endpoints and avoid leaking prompts, secrets, and customer data in telemetry.
- Combine metrics with traces and evaluation results to diagnose regressions in prompts, models, and pipelines.

## 2. Actuator's Role in the Observability Architecture

Spring Boot Actuator, Micrometer, and Spring AI serve distinct roles:

| Component | Role | Limitation |
|---|---|---|
| **Spring Boot Actuator** | Health, info, metrics, and configurable management endpoints | Does not decide whether a RAG answer is right or wrong |
| **Micrometer Metrics** | Collects meters, aggregates measurements, connects to registries | Does not store the full execution path of each request |
| **Micrometer Observation** | Records observations from code/instrumentation | Does not generate gold labels to score models |
| **Tracing bridge/exporter** | Ships traces/spans to an observability backend | Does not appear merely by opening `/actuator/metrics` |
| **Spring AI** | Chat model, RAG, tool calling, and observations by component/version | Not every model/provider returns full token usage |
| **Evaluation runner** | Runs test cases, compares outputs against references, computes relevance/fact checking/hard gates | Does not replace infrastructure monitoring systems |

```mermaid
flowchart TD
    U["User / Evaluation runner"] --> A["Spring AI Application"]
    A --> R["Retriever / Vector store"]
    A --> M["Chat model"]
    A --> T["Tool / API"]
    A --> O["Micrometer Observation + Metrics"]
    O --> X["Actuator metrics / prometheus"]
    O --> Z["Tracing bridge / exporter"]
    X --> D["Monitoring and alerting"]
    Z --> D
    A --> E["Evaluator: relevance, facts, hard gates"]
    E --> D
```

A meter can help detect rising model latency across many requests. Traces help pinpoint which request had a slow retriever or a tool retry. An evaluator indicates whether an answer is supported by source documents and meets business requirements. **These three perspectives complement one another; they do not replace one another.**

## 3. Adding the Actuator Dependency

For Spring Boot using Gradle Groovy:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Actuator is part of **Spring Boot**. An application using Spring AI still relies on this starter for Spring Boot management endpoints rather than building custom HTTP controllers to return health/metrics.

To allow Prometheus to scrape metrics, add a compatible registry:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

The corresponding Maven dependency:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

**Note:** Having the registry dependency, having the `prometheus` endpoint created, and having that endpoint exposed/accessible are **separate conditions**. Declaring `prometheus` in exposure configuration without the required registry can result in HTTP 404.

The examples focus on commonly used Spring Boot/Micrometer configurations. When a project upgrades Spring Boot or Spring AI, verify compatibility and property/meter names against the deployed version rather than treating all online examples as equivalent.

## 4. Three Layers to Check When an Endpoint Cannot Be Reached

A request to Actuator passes through three decisions:

1. **Does the endpoint exist and is it enabled?** For example, `prometheus` requires its registry. Some endpoints are only present if a supporting bean/dependency exists.
2. **Is the endpoint exposed over the web?** The `management.endpoints.web.exposure.include` property is the HTTP allowlist.
3. **Does the client have permission?** Spring Security, a reverse proxy, a firewall, mTLS, or a network policy can reject the request.

| Common HTTP Status | Likely Causes to Check | Resolution |
|---|---|---|
| `404 Not Found` | Missing starter, wrong path/port, endpoint not present or not exposed | Check dependencies and effective configuration |
| `401 Unauthorized` | Endpoint requires authentication | Use a valid identity; do not disable security |
| `403 Forbidden` | Identity lacks the required role/permission | Check the endpoint's access policy |
| `503 Service Unavailable` | A health status is mapped to an unavailable state | Inspect health indicators and serving conditions |
| `200 OK` | Request processed successfully | Verify whether the response has the expected structure/content |

Actual status codes may also be affected by gateways or security configuration. Do not treat this table as an absolute rule.

### Common Paths

In a standard web configuration, Actuator uses the `/actuator` base path:

```text
GET /actuator/health
GET /actuator/info
GET /actuator/metrics
GET /actuator/prometheus
```

By default, Spring Boot typically exposes only the HTTP health endpoint in a basic setup; do not assume all endpoints in the table are open just because the starter is present. Port, context path, and base path can all be customized.

## 5. Selecting Endpoints by Value and Risk

| Endpoint | Purpose | When Needed? | How to Manage |
|---|---|---|---|
| `health` | Health indicator status | Most environments | Minimal payload; only for authorized probes/clients |
| `info` | Application metadata if a contributor is configured | Looking up build/deployment version | Carefully review published contents |
| `metrics` | Micrometer meter list and measurements | Local, staging, internal operations | Require administrative privileges |
| `prometheus` | Exposes metrics for scraping | When using Prometheus | Restrict to authorized scrapers/monitoring |
| `loggers` | View/adjust log levels when supported | Controlled investigations | Do not expose broadly |
| `env` and `configprops` | Inspect configuration properties | Very restricted | Never open to end users |
| `beans`, `conditions`, `mappings` | View runtime wiring/structure | Deep debugging | Internal network only, temporary |
| `threaddump`, `heapdump` | Thread/memory diagnostics | Special incidents | High privilege; data can be highly sensitive |
| `httpexchanges` | HTTP exchange details when supported | Controlled HTTP debugging | Requires an appropriate repository/conditions |
| `shutdown` | Requests application shutdown if enabled | Almost never needed | Never expose publicly |

Not every endpoint in this table is created in every application. For example, `httpexchanges` may require an appropriate repository; `prometheus` needs a registry; `shutdown` is typically not enabled for access under standard defaults.

**A reasonable starting point:**

- Only need to know if the system is alive: `health`.
- Want to verify the release version: add `info` if metadata is safe.
- Want to inspect metrics interactively: add `metrics`, but lock down access.
- Using Prometheus: add `prometheus` and configure network/identity rules for the scraper.

Do not use `exposure.include: "*"` as a production default. Review the endpoint list whenever adding dependencies or upgrading the framework, as new endpoints may be introduced.

## 6. Example application.yml for a Secured Environment

The following example is suitable for an internal or staging application that already has access control in place:

```yaml
spring:
  application:
    name: spring-ai-evaluation-service

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
  metrics:
    tags:
      application: spring-ai-evaluation-service
```

| Configuration Key | Meaning |
|---|---|
| `spring.application.name` | Service name for tracking |
| `management.endpoints.web.base-path` | Base path for Actuator |
| `management.endpoints.web.exposure.include` | List of endpoints accessible over the web |
| `management.endpoint.health.show-details: never` | Do not return health details in the endpoint response |
| `management.endpoint.health.probes.enabled: true` | Enable health groups for liveness/readiness when supported |
| `management.metrics.tags.application` | Low-cardinality application tag for metrics |

**Exposure is not authentication.** If `metrics`/`prometheus` are exposed and the application lacks a protection layer, any client with network reachability to the port can read measurements. Combine this with Spring Security, network policies, or a dedicated operations channel.

If production only needs probes and does not yet have a scraping system, the minimal configuration is:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

When Prometheus is needed, add the registry, exposure, and access restrictions **together in the same reviewed change**. Never open metrics broadly just because a dashboard is not showing data yet.

## 7. Configuring info Safely

The `info` endpoint may return very little data or an empty object if no suitable contributor is active. You can expose non-sensitive metadata:

```yaml
info:
  app:
    name: spring-ai-evaluation-service
    purpose: evaluation-observability
    release: "2026.11"

# Some Spring Boot versions require enabling the env contributor for info.*
management:
  info:
    env:
      enabled: true
```

Only add approved fields: application name, release identifier, and permitted environment tier. **Do not** place model API keys, access tokens, URIs containing credentials, user order counts, or sensitive raw RAG configuration in `info`.

Depending on the version, the property to enable contributors and how `info.*` data is rendered may vary; inspect the actual response instead of guessing.

## 8. Separating Exposure Across Local, Staging, and Production

| Environment | Typical Endpoints Needed | Additional Requirements |
|---|---|---|
| **Local** | `health,info,metrics`; `prometheus` when testing the registry | Bind to localhost, use mock data, do not log secrets |
| **Staging** | `health,info,metrics,prometheus` per monitoring setup | Authentication and internal network, verify security |
| **Production** | Minimal `health`; `prometheus` dedicated to scraper; `metrics` only if needed for diagnostics | ACL/firewall, TLS, authorization, retention |

Spring profiles can be used to vary exposure:

```yaml
# Example content of application-local.yml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

```yaml
# Example content of application-prod.yml if Prometheus is not yet used
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

In real deployments, verify **which profile is active** and check environment variable overrides. A local configuration accidentally applied to production can expose too many endpoints without operators noticing.

When upgrading versions, re-check the list of present endpoints and verify network exposure; do not treat security as finished after the initial setup.

## 9. Distinguishing Health, Liveness, and Readiness

An orchestration platform typically needs to know:

- **Health:** what status are the health indicators reporting?
- **Liveness:** is the process still functioning well enough not to require a restart?
- **Readiness:** is the instance currently ready to receive traffic?

When probes are enabled and the endpoints are present:

```text
GET /actuator/health
GET /actuator/health/liveness
GET /actuator/health/readiness
```

| Group | What It Aims to Determine | Common Mistake |
|---|---|---|
| `health` | Technical health based on configured indicators | Interpreting `UP` as proof the chatbot always answers correctly |
| `liveness` | App is alive and does not need restarting | Letting an external LLM service trigger continuous restarts |
| `readiness` | App can accept traffic under chosen criteria | Treating readiness as a guarantee that all tools/models are available |

If an LLM provider experiences a temporary outage, the application can still handle errors, return appropriate messages, and does not necessarily need to restart. Putting the provider into liveness can cause a **restart loop** across all pods. Design readiness around the dependencies that genuinely govern serving capability and fault isolation; do not automatically include every external system in health groups.

**Example body:**

```json
{"status":"UP"}
```

This is solely the status reported by existing health indicators. An `UP` application can still misstate policy terms, fabricate dollar amounts, or invoke tools incorrectly. Those failures must be caught with an evaluation dataset and tracing.

### Health Probes When Using a Separate Management Port

If the management server runs on port 9091 while the API serves on port 8080, a probe against 9091 can succeed even when the main application server is failing. Test your probe design in the actual topology; when necessary, configure the corresponding health path on the application port according to what your Boot version supports.

## 10. Metrics: Inspect Actual Measurements Before Building Dashboards

Through Micrometer, Actuator can expose several categories of metrics:

| Category | Example | Purpose |
|---|---|---|
| HTTP | `http.server.requests` (when instrumented) | Requests, latency, status |
| JVM | `jvm.memory.used` and GC meters | Memory, garbage collection |
| CPU/process | System/process meters depending on platform | Resource monitoring |
| AI model | Model/token observations **if supported by Spring AI/provider** | Call count, usage, latency |
| Retrieval | Meters depending on retriever instrumentation | Retrieval latency, errors |
| Tools | Dedicated meters if instrumentation is present | Tool latency, error, retry |
| Evaluation | PASS/FAIL/hard gates emitted separately by the project if needed | Quality trends, does not replace gold evaluator |

Do not assume every Spring AI version emits the exact same AI meters or tags. A provider might not return token usage, or the framework might only record a subset of operations. **Run sample requests** and inspect the actual list of available metrics before configuring dashboards and alerts.

### Viewing Metrics

Locally with Actuator on port 8080:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/http.server.requests
```

If a meter has not appeared yet, verify that real requests have been made, metrics instrumentation is active, and access is permitted. Some meters are only created after the first execution.

### Avoiding High-Cardinality Metric Tags

Do not attach values such as `promptText`, `userId`, `orderId`, `requestId`, or per-case identifiers as tags on every time series. Doing so causes:

- Rapid explosion in the number of metric time series.
- Increased storage and scraping costs.
- Dashboards that are difficult to aggregate.
- Risk of leaking private data through labels.

Low-cardinality tags such as `application`, `environment`, `operation`, or normalized model families are more appropriate. Per-request IDs, when needed, belong in access-controlled traces or evaluation result stores.

## 11. Prometheus: Requiring Registry, Exposure, and Scrape Permissions

For `/actuator/prometheus` to work, you need:

1. The `micrometer-registry-prometheus` registry present and compatible.
2. The endpoint enabled/available.
3. `prometheus` included in the HTTP exposure allowlist for the target environment.
4. The Prometheus scraper configured with the right host, port, path, and access credentials.
5. Appropriate network policies and authentication to prevent unauthorized clients from reading it.

Testing locally:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

The Prometheus response is plain-text metric output for the scraper to ingest. Metric names in Prometheus format may differ from the meter names shown in `/actuator/metrics` due to naming conversion conventions. Do not guess a universal naming formula across all meter types.

Prometheus is typically configured for periodic scraping according to operational policies and must not be used as a store for raw prompts or completions. To track AI costs, you need actual usage (when available), accurate price mappings for the model/time period, and a verifiable calculation formula; **never fabricate estimated cost figures**.

## 12. Traces and Logs: They Do Not Appear Under a Single Actuator Endpoint

A trace for an AI request might look like:

```text
HTTP request
  -> chat orchestration
     -> retrieval query
     -> chat model call
     -> tool invocation (if any)
     -> chat model response
  -> HTTP response
```

**Exposing `/actuator/metrics` does not automatically create an `/actuator/traces` endpoint containing distributed traces.** To track spans, the application typically needs a tracing bridge/exporter and a properly configured observability backend. Exact configuration details depend on the Spring Boot, Micrometer, and Spring AI versions as well as the ingestion backend.

| Event | Useful Attributes | Data to Avoid Including Verbatim Unless Necessary |
|---|---|---|
| HTTP | Normalized route, status, duration | Cookies, Authorization headers |
| Retriever | Chunk count, elapsed time, index version | Unauthorized private source contents |
| Model | Normalized model identifier, status, duration, usage if available | API keys, raw prompts/completions containing PII |
| Tool | Operation name, status, error, duration | Credentials, full real order payloads |
| Evaluation | `runId`, synthetic `caseId`, rubric version, PASS/FAIL | Gold answers when not needed by telemetry viewers |

In Spring AI, the ability to record observable inputs/outputs can depend on configuration and version. Do not enable collecting **raw prompts and raw completions** by default in production. That data can contain customer questions, retrieved documents, tool outputs, and sensitive values.

Keep metrics for **trends**, traces for analyzing **individual calls**, logs for **events**, and the evaluator for scoring **business correctness**.

## 13. Securing Actuator: Exposure Does Not Replace Security

Recommended defense layers:

1. **Endpoint allowlist:** expose only the required endpoints.
2. **Network boundaries:** firewall, private subnet, Kubernetes NetworkPolicy, or reverse proxy.
3. **Authentication:** only authorized monitoring systems and personnel can access them.
4. **Authorization:** separate read-only metrics permissions from permissions to modify loggers or trigger shutdown.
5. **Data minimization:** restrict health details and information exposed via `info`.
6. **Auditing and retention:** track management operations and protect logs/traces.

If Spring Security is present and the application **does not define its own SecurityFilterChain**, Spring Boot generally provides corresponding default Actuator security behavior. However, once you declare a custom `SecurityFilterChain`, auto-configuration may step back; developers must explicitly verify endpoint protection with their own matchers and permissions.

### Illustrative Authorization Code When Actuator and API Share the Same Port (Servlet)

The example below illustrates a configuration approach with Spring Security 6 in a servlet application. It **does not create users/roles automatically**, is not a complete production configuration, and must be verified against your library versions:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ActuatorAccessConfiguration {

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
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

Notes when applying this:

- The `OPS` role only takes effect if your identity/authentication provider grants that role.
- HTTP Basic in the example is for illustration only; production requires TLS and appropriate authentication/credential management.
- Allowing `health` through the security chain does not mean the endpoint should be exposed to the public Internet; network/proxy restrictions are still required.
- If Actuator runs on a **separate management port**, security contexts and filter chain application may differ. Test against your actual deployment topology.
- For WebFlux applications, reactive security configuration differs from this servlet example.

**Do not fix 401/403 issues by removing all security mechanisms**, and never commit real passwords into configuration examples or `curl` commands.

## 14. Separate Management Port and Associated Risks

When management traffic needs to be isolated, a separate port can be used:

```yaml
server:
  port: 8080

management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

With the corresponding setup, endpoints typically move to the management port:

```bash
curl -i http://localhost:9091/actuator/health
curl -i http://localhost:9091/actuator/prometheus
```

Keep in mind:

- Port 9091 can still be accessed without authorization if firewalls/proxies/auth are not configured.
- How Spring Security applies to the management context must be verified separately.
- Liveness/readiness on the management port does not automatically prove the API server on 8080 is serving properly.
- Kubernetes/Prometheus must be configured with the right port, network policy, and scrape path.
- Verify the effective path when combining non-default context paths and base paths.

Separating ports is a **network isolation mechanism**, not a substitute for access control.

## 15. Post-Deployment Endpoint Verification Procedure

### Step 1 — Verify Startup

Start the application with the added dependencies, watching for configuration errors, port conflicts, and dependency issues. You do not need to enable sensitive endpoints just to confirm startup.

### Step 2 — Check Minimal Health

```bash
curl -i http://localhost:8080/actuator/health
```

Expected with appropriate configuration and environment: the response contains a `status` field and exposes no secrets. If health is not `UP`, inspect status with administrative privileges and investigate the corresponding indicator.

### Step 3 — Check Metrics with an Authorized Identity

```bash
curl -i http://localhost:8080/actuator/metrics
```

Only query this endpoint from an authorized environment. If you get 404, check exposure/dependencies; if 401/403, check identity and permissions instead of broadening exposure.

### Step 4 — Check Prometheus

```bash
curl -i http://localhost:8080/actuator/prometheus
```

Confirm the registry is present, the response is in metrics text format, and the scraper can read it over a protected channel. Do not place tokens into saved commands or shell history.

### Step 5 — Check Health Groups

```bash
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
```

If they do not exist, check `management.endpoint.health.probes.enabled`, Boot version, and exposure/context path; do not assume all versions share the same defaults.

### Step 6 — Run Simulated Spring AI Requests

Send a policy lookup or order status query using fixtures. Observe:

- Do HTTP metrics increment after the request?
- Are any model/tool/retrieval meters actually produced?
- Are spans linked together in a trace if tracing is configured?
- Do responses and metrics avoid private data and secrets?

### Step 7 — Test Security Boundaries

From an **unprivileged** client, confirm it cannot read `metrics`, `prometheus` when restricted to internal use, `env`, `configprops`, `heapdump`, or `loggers`. Never test state-mutating operations or shutdown in production just to verify security.

## 16. Using Actuator to Analyze Spring AI Regressions

Suppose a team compares two RAG candidates on the **same dataset and rubric**:

- **A:** retrieves 4 chunks, short prompt.
- **B:** retrieves 12 chunks, longer prompt, same chat model.

Illustrative results:

| Metric | A | B | Assessment |
|---|---:|---:|---|
| Factual correctness over 100 cases | 91/100 | 95/100 | B is more accurate on the fixed sample |
| P0 hard gate violations | 0 | 0 | No P0 violations in the hypothetical suite |
| p95 latency | 1.8 s | 3.1 s | B is slower; inspect spans |
| Average tokens | 850 | 1,950 | B uses longer context/prompt |
| Estimated cost | Not calculated | Not calculated | Insufficient pricing/usage data to compute |

This is **example data**, not real measurements. Do not conclude B is universally better when latency increases significantly.

To investigate:

1. **Evaluator:** find FAIL→PASS or PASS→FAIL cases; check relevance, fact checking, citation, and tool correctness.
2. **Actuator metrics:** review HTTP latency, error rate, JVM/CPU/memory, and throughput.
3. **Micrometer/Spring AI observations:** verify actual meters present for model, retrieval, tool, and tokens.
4. **Traces:** identify which span increased in duration and whether retries or timeouts occurred.
5. **Provenance:** confirm that dataset/reference, policy/index/fixture versions, and rubric did not change.
6. **Release decision:** balance quality, hard gates, latency, and cost against predefined thresholds.

Health reporting `UP` for both A and B does not contradict differing fact-checking scores. It measures operational status, not correctness.

## 17. Common Pitfalls and How to Avoid Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| `health` returns 404 | Wrong port/path, missing starter, endpoint not exposed | Check dependencies, base path, and HTTP exposure |
| `metrics` returns 404 | Not exposed or endpoint unavailable | Verify exposure/auto-configuration |
| `prometheus` returns 404 | Missing compatible registry or not exposed | Add registry and verify permissions |
| `metrics` returns 401/403 | Client unauthenticated or missing role | Grant least-privilege access; do not disable security |
| `info` returns `{}` | No suitable contributor/metadata | Intentionally enable contributor without secrets |
| Liveness flips to DOWN when LLM provider fails | Liveness depends on external service | Redesign health groups |
| AI meters missing | No invocations/instrumentation yet or provider omits usage | Run sample requests and check Spring AI version |
| Prometheus labels grow unbounded | Attaching userId, prompt, requestId as tags | Use only low-cardinality tags |
| Inaccurate cost dashboard | Guessing tokens or lacking verified pricing | Rely on verified usage and price mappings |
| Raw prompts or API keys appear in traces | Overly broad instrumentation/logging payload capture | Redact, filter, and audit telemetry exports |
| Management port reachable from Internet | Separate port without network restrictions | Apply ACLs, firewalls, auth/mTLS |
| App UP but RAG gives wrong answers | Confusing health with evaluation | Use dataset + evaluator + traces |

## 18. Practical Exercise

You have a Spring AI application using RAG to answer shipping policy questions, along with a read-only `get_order_status` tool. Objectives:

- Provide health checks for the orchestration platform.
- In staging, the operations team can view `metrics` and test Prometheus.
- Production allows only the internal Prometheus scraper to access the metrics scrape endpoint.
- End users must not see configuration, heapdumps, or tool payloads.
- The evaluation team needs to compare prompt A/B on the same test suite and inspect latency, tokens, and traces.

**Tasks:**

1. Select dependencies and configure local/staging/production environments according to requirements.
2. Decide which endpoints to expose and who may access each endpoint.
3. Choose between sharing the port or using a separate management port, explaining firewall/security implications.
4. Enable and test appropriate health/liveness/readiness probes; explain why a provider outage should not by default be a liveness failure.
5. Run HTTP checks, distinguishing 404 from 401/403.
6. Send two simulated RAG/tool cases and verify actual meters appear after requests.
7. Verify traces contain only approved metadata and do not capture secrets.
8. Compare prompt A/B by evaluation results, p95 latency, and token usage; if pricing is absent, note cost as uncalculated.

### Self-Check Questions

**Question 1:** You added `spring-boot-starter-actuator` and exposed `prometheus`, but get a 404. What should you check?

**Guided Answer:** Prometheus registry, whether the endpoint is available/exposed, correct port/path, and proxy/security rules.

**Question 2:** Does `/actuator/health` reporting `UP` prove the assistant answers policy questions accurately?

**No.** You must use evaluation cases, evidence, and a dedicated evaluator.

**Question 3:** Why shouldn't each request's unique `caseId` be placed in metric labels?

**Because** high cardinality increases time-series costs and risks data leakage. Use access-controlled traces or result stores for specific IDs.

**Question 4:** Should `env` or `heapdump` be opened so Prometheus can measure latency?

**No.** Metrics/Prometheus cover measurements, while those endpoints introduce unnecessary risk.

## 19. Deployment Checklist

- [ ] Added the Actuator starter compatible with the current Spring Boot version.
- [ ] Prometheus registry is present when the `prometheus` endpoint is needed.
- [ ] Distinguished between an endpoint existing, being exposed, and a client having permission.
- [ ] Exposure list is a minimal allowlist, avoiding indiscriminate `*`.
- [ ] `health` does not leak internal details or customer data.
- [ ] Liveness does not arbitrarily depend on external LLM APIs.
- [ ] Readiness meaningfully reflects the instance's serving capability.
- [ ] `metrics`/`prometheus` are protected via appropriate network and identity controls.
- [ ] `env`, `configprops`, `heapdump`, `threaddump`, `loggers`, and `shutdown` are not unintentionally exposed.
- [ ] `SecurityFilterChain` is verified if the application uses custom security configuration.
- [ ] Host/port/base path have been tested in the actual deployment topology.
- [ ] Dashboards only use meters/tags actually emitted by the running version.
- [ ] Metric tags do not include `userId`, `orderId`, raw prompts, or high-cardinality IDs.
- [ ] Traces/logs do not capture raw prompts, completions, secret tokens, or sensitive headers by default.
- [ ] There is a safe identifier linking evaluation results and traces.
- [ ] Token usage and cost rely on verified measurements/pricing sources.
- [ ] Prompt/model/RAG comparisons use the same dataset/rubric while monitoring latency and error rate.
- [ ] Configuration and security are re-verified whenever upgrading Spring Boot/Spring AI.

**Conclusion:** Enabling Actuator does not mean opening every management endpoint. `health` serves orchestration, `metrics/prometheus` serve aggregate monitoring, while tracing and evaluation pinpoint why a particular Spring AI call was slow or inaccurate. By selecting minimal endpoints, locking down access permissions, and linking telemetry to evaluation dataset results, the team establishes a sound basis for comparing quality, latency, and cost across releases without introducing new security risks.
