# Including the Endpoint in Operational Documentation

> **Chapter:** Module Actuator  
> **Context:** Spring Modulith helps describe application module boundaries in a Spring Boot application; Actuator lets the operations team retrieve that model. This lesson explains how to document the endpoint in a runbook for verifying architecture during deployments and incident investigations.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what data the `/actuator/modulith` endpoint provides and how it differs from traces, metrics, and health checks.
2. Enable, expose, and protect the endpoint in a controlled manner within a Spring Boot application.
3. Read the list of application modules, root packages, and dependencies in the response to confirm the architectural diagram.
4. Write an **operational documentation** entry containing the URL, access permissions, verification steps, expected output, troubleshooting, and ownership.
5. Capture snapshots of the module model per deployment version, detect boundary changes, and combine runtime evidence for investigations.

## 1. Why Must the Architectural Endpoint Be in the Runbook?

A Spring Boot application following a modular monolith architecture may contain multiple application modules such as `orders`, `payments`, and `inventory`. When deployed, these modules still run within the **same application process**, so dashboards that only see a single service may not be enough to tell:

- Which business modules are actually present in the running version.
- Which module depends on which, and by what dependency type.
- Whether package/module boundaries changed after a release.
- Whether an alert about a cyclic dependency or wrong module API reference relates to the latest release.

Spring Modulith allows exposing the application module model through an Actuator endpoint, typically at the path:

```http
GET /actuator/modulith
```

This is an **architectural data source published by the running application**. The operations team needs to know how to access, interpret, and compare this information against the approved design.

However, `/actuator/modulith` does not replace:

- `/actuator/health`: configured health/liveness/readiness status.
- `/actuator/metrics`: runtime measurements.
- Micrometer/OpenTelemetry/Brave traces: request paths, spans, and latencies.
- `ApplicationModules.verify()` architecture tests: verifying module constraints before release.

An endpoint returning `200 OK` means the request to that endpoint succeeded; it **does not prove** that every module processes business logic correctly, that event listeners succeeded, or that the application meets performance targets.

## 2. Running Example Model

Suppose the `shop-service` application has three application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   └── internal
│       └── CheckoutService.java
├── payments
│   ├── PaymentService.java
│   └── internal
│       └── DefaultPaymentService.java
└── inventory
    └── internal
        └── InventoryOnOrderPlaced.java
```

Intended business rules:

- `orders` calls the `payments.PaymentService` API to process payments; this is a component dependency between two modules.
- `orders` publishes the `OrderPlaced` event; `inventory` registers a listener for this event type.
- The `payments` module does not depend back on `orders`.

The following diagram shows **static dependency direction**:

```mermaid
flowchart LR
    O["orders"] -->|"USES_COMPONENT"| P["payments"]
    I["inventory"] -->|"EVENT_LISTENER"| O
```

Note: the event travels from `orders` to `inventory`'s listener, yet the dependency in the diagram is `inventory → orders` because the listener uses the **event type** declared by `orders`. Operational documentation must state the arrow convention explicitly to avoid reading graphs backward during comparisons.

## 3. Enabling the Module Actuator Endpoint

### 3.1. Dependencies

In a Spring Modulith project with a compatible BOM/dependency management:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The Insight starter bundles module observability capabilities, including Actuator integration to publish the module model. If not using the all-in-one starter, you can configure individual pieces such as `spring-modulith-actuator` and Spring Boot Actuator as needed.

Do not specify standalone artifact versions if the project already uses a BOM. Only use a Spring Modulith version compatible with the chosen Spring Boot release line.

### 3.2. Exposing the Endpoint

In `application.yml` for the practice environment:

```yaml
spring:
  application:
    name: shop-service

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

With the default `/actuator` base path and application port `8080`, you can access:

```http
GET http://localhost:8080/actuator/modulith
Accept: application/json
```

**Having the endpoint bean** and **exposing the endpoint over HTTP** are two separate conditions. When receiving `404`, first check dependencies, exposure configuration, base path, and management port—do not immediately conclude the application has no application modules.

### 3.3. Endpoint on a Separate Management Port

In some systems, Actuator is served on an internal port separated from the business API port:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,modulith
```

Then the URL is typically `http://<host>:8081/actuator/modulith`. Configuring a separate port makes access routing more convenient, yet **does not automatically secure it**. The system still needs network controls, authentication, and authorization.

If your organization has changed `management.endpoints.web.base-path` or `management.endpoints.web.path-mapping`, record the **effective URL** in the runbook rather than blindly copying the default path.

## 4. Reading the Response to Understand the Architecture

**Conceptually illustrative** JSON example for the three modules above:

```json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      {
        "target": "payments",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payments": {
    "displayName": "Payments",
    "basePackage": "com.example.shop.payments",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

**This is not a fixed JSON contract across all versions.** Actual responses may add metadata or change representation depending on the Spring Modulith version. When building automated readers, the operations team must document the supported library version and inspect sample responses from the application itself.

Meaning of fields to include in the guide:

| Component | How to Read | Example |
| --- | --- | --- |
| Module key or identifier | Identifier of the application module | `orders` |
| `displayName` | Human-readable name for operators | `Orders` |
| `basePackage` | Base package forming the module boundary | `com.example.shop.orders` |
| `dependencies` | Modules that the current module depends on | `orders` has a dependency on `payments` |
| `target` | **Target module of the static dependency** | `payments` |
| `types` | Detected dependency types | `USES_COMPONENT`, `EVENT_LISTENER`, `DEFAULT` |

Typical dependency types:

| Type | Interpretation |
| --- | --- |
| `USES_COMPONENT` | The module under inspection depends on a component/bean belonging to the target module. |
| `EVENT_LISTENER` | The module under inspection has a listener referencing an event type defined in the target module. |
| `DEFAULT` | Source-code dependency not belonging to the specialized cases above. |

Dependency types describe **detected structure**, not a guarantee that a specific request traversed that relationship. To know what happened during a single execution, cross-check with traces and logs.

### 4.1. Interpretation Example for On-Call Engineers

Seeing:

```text
orders -> payments      [USES_COMPONENT]
inventory -> orders     [EVENT_LISTENER]
```

Interpretation:

1. The `orders` module uses an API/component provided by `payments`.
2. The `inventory` module registers handling for an event type belonging to `orders`.
3. There is no `payments → orders` edge in the sample; from this data alone you cannot conclude *all runtime behavior* of `payments` is independent of `orders`.

If after a release a new edge `payments → orders` appears, open an architecture review ticket: was that edge approved, or does it create an `orders ↔ payments` cycle? To confirm architectural violations, use `ApplicationModules.verify()` tests and the changed source code, rather than relying solely on visual inspection of the response.

## 5. What Information Should Operational Documentation Record?

A handover document that only says "check `/actuator/modulith`" is insufficient. On-call engineers need to know **when to use it, where to reach it, what permissions are needed, how to interpret results, and when to escalate**.

| Information Group | Fields to Record in Runbook | Purpose |
| --- | --- | --- |
| Identification | Service, environment, owner, app version, Spring Modulith version | Know which system is being inspected and which JSON rules apply. |
| Access | Internal URL, HTTP method, Accept header, management port/base path | Avoid wasting time hunting for paths during an incident. |
| Security | Authorized reader roles, auth method, allowed networks | Prevent leaking architecture diagrams to the Internet. |
| Expected output | HTTP code, expected modules, base packages, key dependencies | Compare running build with approved design. |
| Verification steps | Commands to call the API, how to save snapshots, how to compare | Ensure everyone performs the exact same procedure. |
| Anomaly handling | 401/403, 404, 5xx, missing module, new dependency | Provide concrete diagnostic paths. |
| Change management | Snapshot baseline, release/commit links, graph-diff approvers | Find the cause of boundary changes. |
| Runtime correlation | Trace/metrics dashboards, logs by correlation ID, event registry | Avoid confusing static data with processing status. |

If a service has multiple instances, clarify **which instance's** model the endpoint returns. Instances with identical binaries/configurations typically yield the same structure; during a rolling deployment, two graph versions may coexist simultaneously.

## 6. Applicable Runbook Template

The template below uses **hypothetical** names and addresses; when applying it, replace placeholders with your operations team's real details.

> ### Runbook — Application Module Graph for shop-service
>
> **Purpose:** Verify module boundaries and architectural dependencies on the running version during deployments, rollbacks, or investigations of unexpected changes.
>
> **Service:** `shop-service`  
> **Environment:** `staging` / `production`  
> **Owner:** shop-service development team; on-call SRE/Operations  
> **Internal URL:** `https://<management-host>/actuator/modulith`  
> **Method:** `GET`, Accept: `application/json`  
> **Authorization:** only operations accounts/workstations are permitted to read the graph; access via controlled management network.  
> **Expected result:** `200 OK`, JSON containing `orders`, `payments`, `inventory` with base packages and dependencies matching the approved design.  
> **When to check:** after every deployment/rollback and during incidents showing signs related to module boundaries.  
> **Baseline reference:** JSON snapshot tied to the approved release and architectural tests in CI.  
> **Escalation criteria:** expected module missing, unapproved dependency appears, endpoint unreachable after verifying valid config, or structural response change breaking parsers.  
>
> **Operational steps:** access the endpoint with an operations identity; confirm status code and JSON body; compare module identifiers/base packages/dependencies against the version-matched snapshot; file a change record and link the release tag if discrepancies exist.  
>
> **Initial triage:** see the troubleshooting table in Section 10; when comparing runtime behavior, use traces/logs/metrics instead of inferring from the graph.

In real systems, the runbook should live alongside release docs, module architecture docs, and incident response procedures; readers must be able to open the runbook even when the business service is down.

## 7. How to Fetch Data and Save Snapshots per Release

### 7.1. Manual Querying

Example calling the internal endpoint in a lab:

```bash
curl -fsS \
  -H 'Accept: application/json' \
  'http://localhost:8080/actuator/modulith'
```

In a protected environment, use the token/certificate mechanism mandated by your organization; **never embed real tokens** in docs, shared scripts, or snapshots.

Saving a snapshot to attach to release records:

```bash
# Run in an environment permitted to access the endpoint.
curl -fsS \
  -H 'Accept: application/json' \
  'http://localhost:8080/actuator/modulith' \
  -o 'shop-service-module-graph-release-2026-11.json'
```

The filename is illustrative only. In real operations, identify files by **version/build SHA and environment**, not solely by date since multiple releases can occur in a single day.

### 7.2. Snapshots Must Include Metadata

Save alongside the snapshot:

- Service and environment, instance or deployment revision.
- Collection timestamp in UTC.
- Git commit/build version of the running binary.
- Spring Boot and Spring Modulith versions.
- Actual endpoint URL, HTTP status, response body.
- Person/tool performing the collection and change approval trail.

For multi-instance systems, you can inspect one instance for **each binary/configuration version** active during a rollout; do not assume every instance is on the same version.

Snapshots contain package, dependency, and module name info. Store them in an internal repository with appropriate read permissions; do not put raw production snapshots into public sources without review.

### 7.3. Compare Structure, Not JSON Ordering

When detecting changes across releases, normalize:

1. The list of module identifiers and `basePackage` values.
2. The set of `(source, target, sorted dependency types)` edges.
3. Other key architectural properties defined by that response version.

**Do not use** raw string diff as the sole criterion: object/array order can change even when the architecture has not. If building an automated parser, validate the actual response schema and handle additional fields safely.

Example of a readable comparison output:

```diff
  orders -> payments      USES_COMPONENT
  inventory -> orders     EVENT_LISTENER
+ payments -> orders      DEFAULT
```

An added line is a signal to review; it does not by itself prove a production bug. Cross-check the PR, code changes, and architectural requirements. If unapproved, the development team must fix the dependency and add tests before the next release.

### 7.4. Using CI to Block Violations Before the Endpoint Exists

The endpoint observes the architecture of the **running binary**. To catch issues earlier, use tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the example's hypothetical bootstrap class. `verify()` checks module constraints according to Spring Modulith's rules, including cyclic dependencies and invalid cross-boundary API access.

Therefore, a mature workflow typically has both layers:

```mermaid
flowchart LR
    C["Build / Pull Request"] --> V["ApplicationModules.verify()"]
    V --> D["Deploy"]
    D --> A["GET /actuator/modulith"]
    A --> S["Save snapshot by version"]
    S --> R{"Matches approved<br/>architecture?"}
    R -->|Yes| O["Record verification"]
    R -->|No| I["Inspect PR, code, and runtime impact"]
```

## 8. Securing the Endpoint in Production

The returned data can expose package structures, module names, and relationships between parts of the system. While useful for operators, it is also internal information whose disclosure should be restricted.

Measures to record in operational documentation:

1. Expose `modulith` on a **management network** or via a controlled access path; do not make it public merely because the endpoint uses GET.
2. Require authentication and **read-only permissions for operations**; restrict which users and automation systems may fetch snapshots.
3. Log access history appropriately to internal logging systems.
4. Expose only required Actuator endpoints; avoid setting `include: "*"` out of habit.
5. Re-verify URLs and security policies after changing management port, base path, gateway, or Spring Security filter chains.

A Spring Security example **illustrating how to require the OPS role** for the endpoint (assuming the application already has authentication returning authority `ROLE_OPS`):

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ActuatorSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("modulith")).hasRole("OPS")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

The snippet shows the **policy**; it does not provide a user store and does not replace the `SecurityFilterChain` configuration for business APIs. In real applications, use SSO/OAuth2/mTLS or your organization's policy, and verify both the endpoint and application security chains. Defining a custom `SecurityFilterChain` can cause Spring Boot not to apply default Actuator security as before; test both allowed and denied requests.

When serving management over HTTPS, avoid storing credentials in URLs, logs, or shared shell commands. For production, `localhost` in lab examples must be replaced with the real internal address suited to how networks/containers route traffic.

## 9. Integrating the Endpoint into Operational Workflows

### 9.1. Before Deployment

The release owner confirms the build ran `ApplicationModules.verify()` tests. If a PR changes package/module APIs or event contracts, clearly note the expected graph impact. The baseline snapshot must be tagged with the **version identifier** being released.

### 9.2. Immediately After Deployment

The on-call operator confirms:

- `/actuator/modulith` is reachable via the management path.
- The response is valid for the running library version.
- The module list and dependencies match the approved release.
- Other checks such as health, startup logs, and business smoke tests also pass.

If using a rolling deployment, note which version the request hit. Do not compare an old instance's snapshot against a new version's snapshot and prematurely report drift.

### 9.3. During an Incident

For example, users report "order placed successfully but stock was not updated."

1. Use the module graph to confirm `inventory` is still an application module and its listener, per design, depends on `orders`'s `OrderPlaced` type.
2. Check code/event contracts if the graph changed after release.
3. Move to **runtime data**: was the event published, did the producer transaction commit, is there a span entering the listener, does the registry show incomplete publications, and are there errors in logs?
4. Inspect business data state and retry/idempotency mechanisms.

The presence of an `EVENT_LISTENER` edge in the graph **does not confirm** the event was processed successfully. This is why the runbook must link Module Actuator to tracing/metrics dashboards and business outcome checks.

### 9.4. During a Rollback

After rolling back, fetch the graph again from an instance reverted to the old version and compare against the snapshot corresponding to **the old version**, not the new graph as the baseline. Record the rollback reason, dependency impact, and post-rollback business checks to run.

## 10. Troubleshooting Endpoint Access

| Symptom | Possible Causes | Check / Fix |
| --- | --- | --- |
| `404 Not Found` | Missing required starter/Actuator; endpoint not exposed; wrong base path/port; proxy not forwarding path | Check dependencies, `management.endpoints.web.exposure.include`, port, gateway routes; inspect published endpoint list. |
| `401 Unauthorized` | Missing or invalid credentials | Use the authentication method specified by the runbook; check for expired tokens/certificates. |
| `403 Forbidden` | Authenticated identity lacks permission to read module graph | Check roles/scopes, `SecurityFilterChain`, and gateway policies. |
| `5xx` | App/Actuator failed processing the request or proxy error to upstream | Check application logs, health, proxy, and compatible version config. |
| Timeout, connection failed | Wrong host/port, firewall, network policy, or instance not ready | Check DNS, management network, readiness, and actual management address. |
| Response has fewer modules than expected | Package changes, discovery configuration, or hitting a different instance/version | Identify the build SHA, code layout, and module metadata for that version. |
| Graph differs after rollout | Legitimate code change, instances running mismatched versions, or unintended boundary change | Compare snapshots, PRs, and versions; re-run architecture tests on the exact source/build. |
| Automated parser reports schema error | JSON changed across versions or parser hardcoded unguaranteed fields | Save actual response, check release notes, and update parser/tests for the supported schema. |
| Endpoint returns 200 yet no events/traces appear | Endpoint only provides the module model, does not guarantee instrumentation/exporter/event listeners are working | Check Micrometer, tracing backend, sampling, event publications, and business logic separately. |

Do not fix 401/403 by disabling all Actuator security. If access permission is missing, follow the approved authorization request process or management route.

## 11. Distinguishing Architectural Evidence from Runtime Evidence

In Spring Modulith, observability spans multiple layers:

```mermaid
flowchart TB
    X["Spring Boot Application"] --> G["Module graph<br/>GET /actuator/modulith"]
    X --> T["Module entry spans<br/>Micrometer Tracing"]
    X --> E["Event publish metrics<br/>Micrometer Metrics"]
    X --> R["Event publication registry<br/>if configured"]
    G --> A["Check modules and dependencies"]
    T --> B["Runtime paths and latencies"]
    E --> C["Event publication counts"]
    R --> D["Track incomplete publications"]
```

Example operational report:

| Evidence | Can Conclude | Cannot Yet Conclude |
| --- | --- | --- |
| `GET /actuator/modulith` shows `orders → payments` | The application has a detected static dependency | The last request called `payments` or payment succeeded. |
| Module entry span into `payments` | An instrumented runtime interaction occurred in a sampled request | The entire payment process reached the desired business state. |
| `module.events.published` increases | Events were published per the measurement mechanism | Listeners received and committed successfully. |
| Publication registry has incomplete entries | There are publications needing inspection/handling per registry config | All root causes of failure have been identified. |
| Business smoke test passes | The tested path returned expected output for that test case | Every edge case and every instance behaves properly. |

A quality runbook places Actuator data in its **proper scope of proof**. When investigating performance or inter-module latency, use spans and metrics; when checking boundaries, use the module graph and architectural tests.

## 12. Operations Handover Checklist

The development team should complete the following items before considering the endpoint ready for operations:

- [ ] Document service name, owner, environment, build SHA, and Spring Boot / Spring Modulith versions.
- [ ] Confirm `/actuator/modulith` works at the documented management path and port.
- [ ] Verify authorized reader roles and unauthorized roles; confirm the endpoint is not exposed beyond its intended scope.
- [ ] Attach sample JSON for the released version and the approved module dependency diagram.
- [ ] Document how to distinguish `USES_COMPONENT`, `EVENT_LISTENER`, and `DEFAULT`.
- [ ] Document the snapshot comparison procedure after deployments and rollbacks, accounting for rolling upgrades.
- [ ] Define escalation thresholds when unexpected modules or dependencies appear.
- [ ] Link to trace dashboards, event metrics, logs, and the event publication registry (if enabled).
- [ ] Include `ApplicationModules.verify()` in the pre-release test suite.
- [ ] Provide guidance for 401/403, 404, timeouts, 5xx, and schema changes.

## 13. Scenario Exercises

### Scenario A: Endpoint Works Locally but Missing in Production

Calling `/actuator/modulith` at `localhost:8080` returns `200 OK`. Production returns `404` after moving Actuator to an internal port.

**Question:** Name the first three areas to check and why you should not immediately conclude the module graph disappeared.

**Hint:** Check `management.server.port`, base path/path mapping, and gateway routing; check exposure and dependencies; then identify the exact instance/version being called. `404` is an endpoint routing/registration result, not proof that modules do not exist.

### Scenario B: Graph Changes After Release

Previous release snapshot had:

```text
orders -> payments      USES_COMPONENT
inventory -> orders     EVENT_LISTENER
```

New release snapshot adds:

```text
payments -> orders      DEFAULT
```

**Question:** Who needs to be notified, what evidence should be gathered, and should this be concluded to be a runtime failure?

**Hint:** Notify the service/architecture owners; gather build SHA, approved snapshot, PR diff, and `ApplicationModules.verify()` results. The new edge may violate architecture or be an approved change; you cannot confirm it caused a runtime failure from the graph alone.

### Scenario C: Inventory Listener Not Running

`/actuator/modulith` still shows `inventory → orders` with `EVENT_LISTENER`, yet after several orders, stock is not updated.

**Question:** What does the graph confirm? What additional data must be opened?

**Hint:** The graph confirms the static dependency between the listener module and the event type. You also need listener traces/logs, event publishing evidence, commit status, metrics, publication registry (if enabled), and actual order/inventory data.

### Scenario D: Discrepancy During Rolling Deployment

During a 5-minute rollout, two instances of the same service return 6 and 7 modules respectively.

**Question:** Can this immediately be treated as architectural drift?

**Hint:** Check each instance's build SHA and version first. If two versions are simultaneously serving during a rolling update, the difference may be temporary and valid; compare each only against its corresponding version's snapshot. After rollout, verify all instances share the intended deployment revision.

## 14. Takeaways

- `/actuator/modulith` is the **lookup point for the running application's module model**. It adds operational evidence for the designed architecture and does not replace health checks or tracing.
- The runbook must provide **access URLs, read permissions, expected outputs, snapshot storage instructions, comparison methods, and anomaly handling procedures**.
- Dependency edges point from the module under inspection to the module it depends on; `EVENT_LISTENER` can point opposite to runtime event flow.
- Compare graphs by **actual version/revision**, not by JSON field ordering or release date alone.
- Protect the endpoint as internal architectural information; when investigating business incidents, combine the module graph with traces, metrics, logs, and data state.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): application module model via Actuator, Insight starter, observability.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module boundaries, APIs, and dependencies.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying architectural constraints.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, security, and Actuator endpoints.
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): base path and management port.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners and publication registry.
